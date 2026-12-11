"""Policy Enforcement Point (PEP) for Auth, SQL templates, and pgvector RAG.

Provides:
  - Server-side CAPTCHA challenge generation & verification (HMAC-SHA256)
  - Demo credential verification & signed HMAC-SHA256 session tokens bound to role
  - Pre-execution PEP checks for SQL templates and pgvector/Ollama RAG queries
  - Persistent audit logging to PostgreSQL `audit_logs`
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from backend import pdp_rbac
import rag

SESSION_SECRET = os.getenv("RBAC_SESSION_SECRET", "local-onprem-rbac-gateway-dev-secret-2026").encode("utf-8")
SESSION_TTL_SECONDS = int(os.getenv("RBAC_SESSION_TTL", "3600"))
CAPTCHA_TTL_SECONDS = 300
CAPTCHA_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

DEMO_CREDENTIALS: dict[str, dict[str, Any]] = {
    "intern": {
        "operator_ids": {"intern_01@company.local", "intern_01", "intern"},
        "display_id": "intern_01@company.local",
        "pin": "INT-2026",
    },
    "analyst": {
        "operator_ids": {"analyst_ops@company.local", "analyst_ops", "analyst"},
        "display_id": "analyst_ops@company.local",
        "pin": "ANL-2026",
    },
    "manager": {
        "operator_ids": {"manager_lead@company.local", "manager_lead", "manager"},
        "display_id": "manager_lead@company.local",
        "pin": "MGR-2026",
    },
}


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


def _sign_payload(payload: dict[str, Any]) -> str:
    body = _b64u_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = _b64u_encode(hmac.new(SESSION_SECRET, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def _verify_signed_payload(token: str) -> dict[str, Any]:
    if not token or "." not in token:
        raise ValueError("Invalid token format.")
    body, sig = token.split(".", 1)
    expected = _b64u_encode(hmac.new(SESSION_SECRET, body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise ValueError("Token signature verification failed.")
    payload = json.loads(_b64u_decode(body).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token has expired.")
    return payload


def _serialize_cell(value: Any) -> Any:
    """Convert PostgreSQL column values into JSON-safe Python primitives."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def log_audit_event(
    *,
    role: str,
    action: str,
    resource: str,
    decision: str,
    reason: str,
    request_detail: str | None = None,
    result_count: int = 0,
) -> int:
    """Insert an RBAC decision record into PostgreSQL `audit_logs`."""
    conn = rag.get_db_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO audit_logs (
                    actor_role, action, resource, decision, reason, request_detail, result_count
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING audit_id
                """,
                (
                    role,
                    action,
                    resource,
                    decision,
                    reason,
                    (request_detail or "")[:1000],
                    result_count,
                ),
            )
            audit_id = int(cur.fetchone()[0])
            conn.commit()
            return audit_id
        finally:
            cur.close()
    finally:
        conn.close()


def generate_captcha_challenge() -> dict[str, str]:
    """Generate a 6-char distorted SVG CAPTCHA and an HMAC-signed challenge token."""
    code = "".join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(6))
    exp = int(time.time()) + CAPTCHA_TTL_SECONDS
    token = _sign_payload({"kind": "captcha", "code": code, "exp": exp})

    chars_svg = []
    for idx, ch in enumerate(code):
        x = 22 + idx * 32
        y = 30 + (secrets.randbelow(9) - 4)
        rot = secrets.randbelow(21) - 10
        chars_svg.append(
            f'<text x="{x}" y="{y}" transform="rotate({rot} {x} {y})" '
            f'font-family="monospace" font-size="23" font-weight="700" '
            f'fill="#0F172A" letter-spacing="2">{ch}</text>'
        )

    noise_lines = [
        f'<line x1="8" y1="{14 + secrets.randbelow(22)}" x2="216" y2="{14 + secrets.randbelow(22)}" '
        f'stroke="#64748B" stroke-width="1.3" stroke-opacity="0.65" />'
        for _ in range(3)
    ]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 224 46" width="224" height="46">'
        '<rect width="224" height="46" rx="8" fill="#E2E8F0"/>'
        '<path d="M0 24 Q 56 12, 112 24 T 224 24" fill="none" stroke="#94A3B8" stroke-width="1.2" opacity="0.5"/>'
        + "".join(chars_svg)
        + "".join(noise_lines)
        + "</svg>"
    )
    return {
        "captcha_token": token,
        "captcha_svg": svg,
        "spoken_hint": " ".join(code),
    }


def verify_role_credentials(
    *,
    role: str,
    operator_id: str = "",
    pin: str = "",
    captcha_input: str = "",
    captcha_token: str = "",
    quick_switch: bool = False,
) -> dict[str, Any]:
    """Validate operator credentials + CAPTCHA (or quick switch), issue HMAC token, and audit."""
    normalized_role = pdp_rbac.validate_role(role)
    cred_spec = DEMO_CREDENTIALS[normalized_role]

    if quick_switch:
        resolved_operator = cred_spec["display_id"]
    else:
        op_clean = operator_id.strip().lower()
        pin_clean = pin.strip()
        cap_clean = captcha_input.strip().upper()

        try:
            cap_payload = _verify_signed_payload(captcha_token)
            if cap_payload.get("kind") != "captcha":
                raise ValueError("Invalid CAPTCHA challenge.")
            expected_cap = str(cap_payload.get("code", "")).upper()
            if not cap_clean or not hmac.compare_digest(cap_clean, expected_cap):
                raise ValueError("Security verification code (CAPTCHA) does not match.")
        except ValueError as exc:
            audit_id = log_audit_event(
                role=normalized_role,
                action="auth_verify",
                resource=f"gateway:{normalized_role}",
                decision="DENY",
                reason=str(exc),
                request_detail=f"operator={operator_id.strip() or 'blank'}",
                result_count=0,
            )
            return {"verified": False, "decision": "DENY", "audit_id": audit_id, "reason": str(exc)}

        if op_clean not in cred_spec["operator_ids"] or not hmac.compare_digest(pin_clean, cred_spec["pin"]):
            reason = f"Invalid Operator ID or Security PIN for role '{normalized_role}'."
            audit_id = log_audit_event(
                role=normalized_role,
                action="auth_verify",
                resource=f"gateway:{normalized_role}",
                decision="DENY",
                reason=reason,
                request_detail=f"operator={operator_id.strip() or 'blank'}",
                result_count=0,
            )
            return {"verified": False, "decision": "DENY", "audit_id": audit_id, "reason": reason}

        resolved_operator = operator_id.strip()

    now = int(time.time())
    exp = now + SESSION_TTL_SECONDS
    session_token = _sign_payload(
        {
            "kind": "session",
            "sub": resolved_operator,
            "role": normalized_role,
            "iat": now,
            "exp": exp,
        }
    )
    mode_note = "Quick Test Switcher" if quick_switch else "Role ID / PIN + CAPTCHA"
    reason = f"Verified '{resolved_operator}' as '{normalized_role}' via {mode_note}."
    audit_id = log_audit_event(
        role=normalized_role,
        action="auth_verify",
        resource=f"gateway:{normalized_role}",
        decision="ALLOW",
        reason=reason,
        request_detail=f"operator={resolved_operator}; mode={mode_note}",
        result_count=1,
    )
    return {
        "verified": True,
        "decision": "ALLOW",
        "audit_id": audit_id,
        "session_token": session_token,
        "operator_id": resolved_operator,
        "role": normalized_role,
        "expires_at": exp,
        "reason": reason,
        "allowed_doc_types": list(pdp_rbac.RAG_DOC_TYPES_BY_ROLE[normalized_role]),
        "allowed_relations": list(pdp_rbac.SCHEMA_RELATIONS_BY_ROLE[normalized_role]),
    }


def verify_session_token(token: str) -> dict[str, Any]:
    """Decode and validate an HMAC-SHA256 RBAC session token."""
    payload = _verify_signed_payload(token)
    if payload.get("kind") != "session":
        raise ValueError("Invalid session token type.")
    role = pdp_rbac.validate_role(str(payload.get("role", "")))
    return {
        "operator_id": str(payload.get("sub", "")),
        "role": role,
        "expires_at": int(payload.get("exp", 0)),
        "allowed_doc_types": list(pdp_rbac.RAG_DOC_TYPES_BY_ROLE[role]),
        "allowed_relations": list(pdp_rbac.SCHEMA_RELATIONS_BY_ROLE[role]),
    }


def enforce_sql_query(
    role: str,
    query_id: str,
    limit: int | None = None,
    operator_id: str | None = None,
) -> dict[str, Any]:
    """Enforce RBAC before executing a predefined SQL query template."""
    decision = pdp_rbac.evaluate_sql_access(role, query_id)
    detail_prefix = f"operator={operator_id}; " if operator_id else ""
    if not decision.allowed:
        audit_id = log_audit_event(
            role=decision.role,
            action="sql_query",
            resource=decision.resource,
            decision="DENY",
            reason=decision.reason,
            request_detail=f"{detail_prefix}query_id={query_id}",
            result_count=0,
        )
        return {
            "allowed": False,
            "decision": "DENY",
            "audit_id": audit_id,
            "role": decision.role,
            "query_id": query_id,
            "resource": decision.resource,
            "reason": decision.reason,
            "columns": [],
            "rows": [],
            "sql": None,
        }

    sql, columns = pdp_rbac.build_projected_sql(decision.role, query_id, limit=limit)
    conn = rag.get_db_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql)
            raw_rows = cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()

    rows = [
        {col: _serialize_cell(val) for col, val in zip(columns, raw_row)}
        for raw_row in raw_rows
    ]
    audit_id = log_audit_event(
        role=decision.role,
        action="sql_query",
        resource=decision.resource,
        decision="ALLOW",
        reason=decision.reason,
        request_detail=f"{detail_prefix}query_id={query_id}; columns={','.join(columns)}",
        result_count=len(rows),
    )
    return {
        "allowed": True,
        "decision": "ALLOW",
        "audit_id": audit_id,
        "role": decision.role,
        "query_id": query_id,
        "resource": decision.resource,
        "reason": decision.reason,
        "columns": columns,
        "rows": rows,
        "sql": sql,
    }


def enforce_rag_search(
    role: str,
    query: str,
    top_k: int = 6,
    doc_type: str | None = None,
    operator_id: str | None = None,
) -> dict[str, Any]:
    """Enforce RBAC before running pgvector similarity search."""
    decision = pdp_rbac.evaluate_rag_access(role, query, requested_doc_type=doc_type)
    detail = f"[{operator_id}] {query}" if operator_id else query
    if not decision.allowed:
        audit_id = log_audit_event(
            role=decision.role,
            action="rag_search",
            resource=decision.resource,
            decision="DENY",
            reason=decision.reason,
            request_detail=detail,
            result_count=0,
        )
        return {
            "allowed": False,
            "decision": "DENY",
            "audit_id": audit_id,
            "role": decision.role,
            "resource": decision.resource,
            "reason": decision.reason,
            "allowed_doc_types": [],
            "hits": [],
        }

    hits = rag.search_vectors(
        query,
        top_k=top_k,
        doc_type=doc_type,
        allowed_doc_types=list(decision.allowed_doc_types),
        allowed_schema_relations=list(decision.allowed_schema_relations),
    )
    audit_id = log_audit_event(
        role=decision.role,
        action="rag_search",
        resource=decision.resource,
        decision="ALLOW",
        reason=decision.reason,
        request_detail=detail,
        result_count=len(hits),
    )
    return {
        "allowed": True,
        "decision": "ALLOW",
        "audit_id": audit_id,
        "role": decision.role,
        "resource": decision.resource,
        "reason": decision.reason,
        "allowed_doc_types": list(decision.allowed_doc_types),
        "hits": hits,
    }


def enforce_rag_ask(
    role: str,
    question: str,
    top_k: int = 4,
    doc_type: str | None = None,
    model: str | None = None,
    think: bool = False,
    operator_id: str | None = None,
) -> dict[str, Any]:
    """Enforce RBAC before pgvector retrieval AND before calling the local LLM."""
    decision = pdp_rbac.evaluate_rag_access(role, question, requested_doc_type=doc_type)
    detail = f"[{operator_id}] {question}" if operator_id else question
    if not decision.allowed:
        audit_id = log_audit_event(
            role=decision.role,
            action="rag_ask",
            resource=decision.resource,
            decision="DENY",
            reason=decision.reason,
            request_detail=detail,
            result_count=0,
        )
        return {
            "allowed": False,
            "decision": "DENY",
            "audit_id": audit_id,
            "role": decision.role,
            "operator_id": operator_id,
            "resource": decision.resource,
            "reason": decision.reason,
            "allowed_doc_types": [],
            "answer": f"ACCESS DENIED [{decision.role}]: {decision.reason}",
            "hits": [],
        }

    answer, hits = rag.answer_question(
        question,
        top_k=top_k,
        doc_type=doc_type,
        model=model,
        think=think,
        allowed_doc_types=list(decision.allowed_doc_types),
        allowed_schema_relations=list(decision.allowed_schema_relations),
        role_label=decision.role,
    )
    audit_id = log_audit_event(
        role=decision.role,
        action="rag_ask",
        resource=decision.resource,
        decision="ALLOW",
        reason=decision.reason,
        request_detail=detail,
        result_count=len(hits),
    )
    return {
        "allowed": True,
        "decision": "ALLOW",
        "audit_id": audit_id,
        "role": decision.role,
        "operator_id": operator_id,
        "resource": decision.resource,
        "reason": decision.reason,
        "allowed_doc_types": list(decision.allowed_doc_types),
        "answer": answer,
        "hits": hits,
    }


def list_recent_audit_logs(limit: int = 40) -> list[dict[str, Any]]:
    """Fetch recent audit_logs rows for the testing console observability panel."""
    safe_limit = max(1, min(int(limit), 200))
    conn = rag.get_db_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                SELECT audit_id, event_ts, actor_role, action, resource,
                       decision, reason, request_detail, result_count
                FROM audit_logs
                ORDER BY event_ts DESC, audit_id DESC
                LIMIT %s
                """,
                (safe_limit,),
            )
            cols = [
                "audit_id",
                "event_ts",
                "actor_role",
                "action",
                "resource",
                "decision",
                "reason",
                "request_detail",
                "result_count",
            ]
            return [
                {k: _serialize_cell(v) for k, v in zip(cols, row)}
                for row in cur.fetchall()
            ]
        finally:
            cur.close()
    finally:
        conn.close()
