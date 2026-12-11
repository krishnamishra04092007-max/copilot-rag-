"""Entrypoint to run the FastAPI RBAC Role Verification Gateway & RAG Frontend."""

from __future__ import annotations

import os
import uvicorn


def main() -> None:
    host = os.getenv("RBAC_UI_HOST", "127.0.0.1")
    port = int(os.getenv("RBAC_UI_PORT", "8000"))
    uvicorn.run("backend.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
