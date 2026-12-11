"""FastAPI RBAC Role Verification Gateway & RAG Testing Backend.

Exposes:
  - GET  /                   -> Institutional Gateway & Active Workspace UI
  - GET  /api/health         -> PostgreSQL pgvector + Ollama readiness status
  - GET  /api/auth/captcha   -> Distorted 6-char SVG CAPTCHA + HMAC challenge token
  - POST /api/auth/verify    -> Validates CAPTCHA, role, and PIN; issues HMAC-SHA256 token
  - GET  /api/auth/session   -> Validates active Bearer session token
  - GET  /api/matrix         -> Full RBAC matrix (roles, RAG scopes, SQL templates)
  - POST /api/ask            -> PEP-enforced pgvector retrieval + Ollama answer
  - POST /api/rag/search     -> PEP-enforced pgvector similarity search
  - POST /api/sql            -> PEP-enforced SQL template execution
  - GET  /api/audit-logs     -> Recent RBAC audit_logs entries
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from backend import pdp_rbac, pep
import rag

STATIC_INDEX = Path(__file__).resolve().parent.parent / "static" / "index.html"

app = FastAPI(
    title="Enterprise Data Gateway — RBAC & RAG Portal",
    version="1.0.0",
)


class AuthVerifyRequest(BaseModel):
    role: str
    operator_id: str = ""
    pin: str = ""
    captcha_input: str = ""
    captcha_token: str = ""
    quick_switch: bool = False


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    doc_type: str | None = None
    top_k: int = Field(default=4, ge=1, le=8)
    model: str | None = None
    think: bool = False
    session_token: str | None = None


class RagSearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    doc_type: str | None = None
    top_k: int = Field(default=4, ge=1, le=8)
    session_token: str | None = None


class SqlRequest(BaseModel):
    query_id: str = Field(..., min_length=1)
    limit: int | None = Field(default=None, ge=1, le=200)
    session_token: str | None = None


def _extract_session(authorization: str | None, fallback_token: str | None = None) -> dict[str, Any]:
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif fallback_token:
        token = fallback_token.strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing RBAC session token. Please verify role first.")
    try:
        return pep.verify_session_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get("/", response_class=HTMLResponse)
def serve_gateway() -> HTMLResponse:
    if not STATIC_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Frontend static/index.html not found.")
    return HTMLResponse(content=STATIC_INDEX.read_text(encoding="utf-8"))


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    pg_ok = False
    chunk_count = 0
    ollama_ok = False
    try:
        conn = rag.get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM rag_chunks")
            chunk_count = int(cur.fetchone()[0])
            cur.close()
            pg_ok = True
        finally:
            conn.close()
    except Exception:
        pg_ok = False

    try:
        with rag._ollama_session() as session:
            resp = session.get(f"{rag.OLLAMA}/api/tags", timeout=2)
            ollama_ok = resp.status_code == 200
    except Exception:
        ollama_ok = False

    return {
        "pep": "active",
        "postgres_pgvector": pg_ok,
        "indexed_chunks": chunk_count,
        "ollama": ollama_ok,
    }


@app.get("/api/auth/captcha")
def get_captcha() -> dict[str, str]:
    return pep.generate_captcha_challenge()


@app.post("/api/auth/verify")
def verify_auth(payload: AuthVerifyRequest) -> dict[str, Any]:
    try:
        result = pep.verify_role_credentials(
            role=payload.role,
            operator_id=payload.operator_id,
            pin=payload.pin,
            captcha_input=payload.captcha_input,
            captcha_token=payload.captcha_token,
            quick_switch=payload.quick_switch,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not result["verified"]:
        raise HTTPException(status_code=401, detail=result)
    return result


@app.get("/api/auth/session")
def check_session(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    return _extract_session(authorization)


@app.get("/api/matrix")
def get_matrix() -> dict[str, Any]:
    return pdp_rbac.get_role_matrix()


@app.post("/api/ask")
def ask_rag(
    payload: AskRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    session = _extract_session(authorization, payload.session_token)
    return pep.enforce_rag_ask(
        role=session["role"],
        question=payload.question.strip(),
        top_k=payload.top_k,
        doc_type=payload.doc_type or None,
        model=payload.model or None,
        think=payload.think,
        operator_id=session["operator_id"],
    )


@app.post("/api/rag/search")
def search_rag(
    payload: RagSearchRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    session = _extract_session(authorization, payload.session_token)
    return pep.enforce_rag_search(
        role=session["role"],
        query=payload.query.strip(),
        top_k=payload.top_k,
        doc_type=payload.doc_type or None,
        operator_id=session["operator_id"],
    )


@app.post("/api/sql")
def run_sql_template(
    payload: SqlRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    session = _extract_session(authorization, payload.session_token)
    return pep.enforce_sql_query(
        role=session["role"],
        query_id=payload.query_id.strip(),
        limit=payload.limit,
        operator_id=session["operator_id"],
    )


@app.get("/api/audit-logs")
def get_audit_logs(limit: int = Query(default=40, ge=1, le=200)) -> dict[str, Any]:
    return {"logs": pep.list_recent_audit_logs(limit=limit)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host=os.getenv("RBAC_UI_HOST", "127.0.0.1"),
        port=int(os.getenv("RBAC_UI_PORT", "8000")),
        reload=False,
    )
