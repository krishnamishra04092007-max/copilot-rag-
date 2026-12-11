-- =============================================================================
-- RBAC Audit Logging Schema for Policy Enforcement Point (PEP)
-- Records every ALLOW and DENY decision across SQL templates and RAG queries.
-- =============================================================================

CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id       BIGSERIAL PRIMARY KEY,
    event_ts       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actor_role     VARCHAR(20) NOT NULL CHECK (actor_role IN ('intern', 'analyst', 'manager')),
    action         VARCHAR(40) NOT NULL,
    resource       TEXT NOT NULL,
    decision       VARCHAR(10) NOT NULL CHECK (decision IN ('ALLOW', 'DENY')),
    reason         TEXT NOT NULL,
    request_detail TEXT,
    result_count   INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_ts ON audit_logs(event_ts DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_role_decision ON audit_logs(actor_role, decision);
