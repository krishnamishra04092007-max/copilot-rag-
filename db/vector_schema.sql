-- =============================================================================
-- Vector Store Schema (pgvector) for E-Commerce RAG
-- Stores chunked database knowledge, catalog descriptions, reviews, and sales
-- summaries along with 768-dim Ollama (nomic-embed-text) embeddings.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS rag_chunks (
    chunk_id       BIGSERIAL PRIMARY KEY,
    doc_key        TEXT NOT NULL,
    doc_type       VARCHAR(40) NOT NULL,
    source_table   VARCHAR(60) NOT NULL,
    chunk_index    INTEGER NOT NULL CHECK (chunk_index >= 0),
    total_chunks   INTEGER NOT NULL CHECK (total_chunks >= 1),
    content        TEXT NOT NULL,
    content_hash   CHAR(64) NOT NULL,
    metadata       JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding      vector(768) NOT NULL,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (doc_key, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_rag_chunks_doc_type ON rag_chunks(doc_type);
CREATE INDEX IF NOT EXISTS idx_rag_chunks_source_table ON rag_chunks(source_table);
CREATE INDEX IF NOT EXISTS idx_rag_chunks_metadata ON rag_chunks USING gin (metadata);
CREATE INDEX IF NOT EXISTS idx_rag_chunks_embedding_hnsw
    ON rag_chunks USING hnsw (embedding vector_cosine_ops);
