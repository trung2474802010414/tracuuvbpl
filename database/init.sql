-- ============================================================================
-- SMART LEGAL SEARCH & RESEARCH PLATFORM - POSTGRESQL INITIALIZATION
-- Extensions: pgvector (vector similarity) + unaccent (Vietnamese FTS)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- 1. Bảng văn bản quy phạm pháp luật (Legal Documents - Chuẩn lược đồ thuộc tính Thư Viện Pháp Luật)
CREATE TABLE IF NOT EXISTS legal_documents (
    id SERIAL PRIMARY KEY,
    doc_number VARCHAR(100) UNIQUE NOT NULL,
    title TEXT NOT NULL,
    doc_type VARCHAR(50) NOT NULL,
    field_sector VARCHAR(150) DEFAULT 'Tổng hợp',
    issuing_body VARCHAR(255) NOT NULL,
    signer_name VARCHAR(150),
    signer_title VARCHAR(150),
    issued_date DATE NOT NULL,
    effective_date DATE NOT NULL,
    expiration_date DATE,
    gazette_number VARCHAR(100),
    gazette_date DATE,
    status VARCHAR(50) NOT NULL DEFAULT 'Còn hiệu lực',
    replaced_documents TEXT[] NOT NULL DEFAULT '{}',
    related_documents TEXT[] NOT NULL DEFAULT '{}',
    source_url TEXT,
    summary TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Bảng điều khoản pháp luật (Legal Clauses)
CREATE TABLE IF NOT EXISTS legal_clauses (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES legal_documents(id) ON DELETE CASCADE,
    chapter_number VARCHAR(50),
    chapter_title TEXT,
    article_number INTEGER NOT NULL,
    article_title TEXT NOT NULL,
    clause_number INTEGER NOT NULL DEFAULT 1,
    content_raw TEXT NOT NULL,
    content_html TEXT NOT NULL,
    previous_version_text TEXT,
    embedding vector(1024),
    search_tsv tsvector,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (document_id, article_number, clause_number)
);

-- 4. Trigger tự động cập nhật search_tsv không dấu (setweight A cho tiêu đề Điều, B cho nội dung Khoản)
CREATE OR REPLACE FUNCTION update_legal_clauses_search_tsv()
RETURNS trigger AS $$
BEGIN
    NEW.search_tsv :=
        setweight(
            to_tsvector(
                'simple',
                unaccent(
                    coalesce(NEW.chapter_number, '') || ' ' ||
                    coalesce(NEW.chapter_title, '') || ' ' ||
                    'Dieu ' || coalesce(NEW.article_number::text, '') || ' ' ||
                    coalesce(NEW.article_title, '')
                )
            ),
            'A'
        ) ||
        setweight(
            to_tsvector(
                'simple',
                unaccent(coalesce(NEW.content_raw, ''))
            ),
            'B'
        );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_legal_clauses_search_tsv ON legal_clauses;

CREATE TRIGGER trg_legal_clauses_search_tsv
BEFORE INSERT OR UPDATE OF chapter_number, chapter_title, article_number, article_title, content_raw
ON legal_clauses
FOR EACH ROW
EXECUTE FUNCTION update_legal_clauses_search_tsv();

-- 5. Indexes phục vụ Hybrid Search (GIN cho Full-Text Search & HNSW cho Vector Cosine Similarity)
CREATE INDEX IF NOT EXISTS idx_legal_clauses_search_tsv
    ON legal_clauses USING GIN (search_tsv);

CREATE INDEX IF NOT EXISTS idx_legal_clauses_embedding_hnsw
    ON legal_clauses USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE INDEX IF NOT EXISTS idx_legal_clauses_doc_article_clause
    ON legal_clauses (document_id, article_number, clause_number);

-- 5. Bảng phiên hội thoại Chatbox Tư vấn AI & Kết nối Chuyên gia trực tiếp
CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id VARCHAR(64) PRIMARY KEY,
    visitor_name VARCHAR(120) NOT NULL DEFAULT 'Khách truy cập',
    visitor_contact VARCHAR(160),
    assigned_lawyer_name VARCHAR(120),
    mode VARCHAR(24) NOT NULL DEFAULT 'ai',
    unread_for_expert INTEGER NOT NULL DEFAULT 0,
    unread_for_visitor INTEGER NOT NULL DEFAULT 0,
    last_message_preview TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated_at
    ON chat_sessions (updated_at DESC);

CREATE TABLE IF NOT EXISTS chat_messages (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
    sender_role VARCHAR(24) NOT NULL,
    sender_name VARCHAR(120),
    content TEXT NOT NULL,
    citations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    suggest_expert BOOLEAN NOT NULL DEFAULT FALSE,
    model_used VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id
    ON chat_messages (session_id, id ASC);
