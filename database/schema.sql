-- =========================================================
-- SCIENCEHUB ALECSO - SCHEMA COMPLET AGENT 1-3
-- =========================================================

-- ─────────────────────────────────────────────
-- TABLE 1 : ARTICLES (DOIT ÊTRE CRÉÉE EN PREMIER)
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    external_id VARCHAR(255) NOT NULL,
    source VARCHAR(50) NOT NULL,
    pillar VARCHAR(50) NOT NULL,

    title TEXT NOT NULL,
    abstract TEXT,
    authors TEXT,
    keywords TEXT,

    publication_date DATE,
    publication_year INTEGER,

    academic_year INTEGER,

    is_arabic_focused BOOLEAN DEFAULT FALSE,
    primary_topic VARCHAR(100),
    secondary_topics TEXT[],
    region VARCHAR(50),
    country_affiliations TEXT[],

    citations_count INTEGER DEFAULT 0,
    citation_velocity FLOAT,
    num_authors INTEGER,

    publication_type VARCHAR(50),
    venue VARCHAR(255),

    url TEXT,
    doi VARCHAR(255),
    pdf_url TEXT,
    pdf_local_path TEXT,
    pdf_downloaded BOOLEAN DEFAULT FALSE,

    metadata JSONB,

    collected_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    enriched_at TIMESTAMP,

    UNIQUE(source, external_id)
);

-- INDEX ARTICLES
CREATE INDEX IF NOT EXISTS idx_articles_source_pillar
ON articles(source, pillar);

CREATE INDEX IF NOT EXISTS idx_articles_publication_year
ON articles(publication_year);

CREATE INDEX IF NOT EXISTS idx_articles_arabic
ON articles(is_arabic_focused);

CREATE INDEX IF NOT EXISTS idx_articles_topic
ON articles(primary_topic);

CREATE INDEX IF NOT EXISTS idx_articles_metadata
ON articles USING GIN(metadata);

-- FULL TEXT SEARCH
CREATE INDEX IF NOT EXISTS idx_articles_title_tsv
ON articles USING GIN(to_tsvector('english', COALESCE(title, '')));

CREATE INDEX IF NOT EXISTS idx_articles_abstract_tsv
ON articles USING GIN(to_tsvector('english', COALESCE(abstract, '')));


-- ─────────────────────────────────────────────
-- TABLE 2 : EXTRACTED ENTITIES (Agent 1)
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS extracted_entities (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,

    text TEXT NOT NULL,
    normalized_text TEXT,
    entity_type VARCHAR(50) NOT NULL,
    source_field VARCHAR(50) NOT NULL,

    start_char INTEGER,
    end_char INTEGER,

    confidence FLOAT NOT NULL,
    model_used VARCHAR(100),
    language VARCHAR(10),

    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_entities_article
ON extracted_entities(article_id);

CREATE INDEX IF NOT EXISTS idx_entities_type
ON extracted_entities(entity_type);

CREATE INDEX IF NOT EXISTS idx_entities_text
ON extracted_entities(normalized_text);


-- ─────────────────────────────────────────────
-- TABLE 3 : EXTRACTED RELATIONS
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS extracted_relations (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,

    source_entity_id INTEGER REFERENCES extracted_entities(id) ON DELETE SET NULL,
    target_entity_id INTEGER REFERENCES extracted_entities(id) ON DELETE SET NULL,

    source_text TEXT NOT NULL,
    target_text TEXT NOT NULL,

    relation_type VARCHAR(50) NOT NULL,
    confidence FLOAT NOT NULL,
    source_field VARCHAR(50),

    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_relations_article
ON extracted_relations(article_id);

CREATE INDEX IF NOT EXISTS idx_relations_type
ON extracted_relations(relation_type);


-- ─────────────────────────────────────────────
-- TABLE 4 : EXTRACTION LOGS
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS extraction_logs (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,

    status VARCHAR(20) NOT NULL,
    depth_used VARCHAR(20),
    pdf_parsed BOOLEAN DEFAULT FALSE,
    ocr_used BOOLEAN DEFAULT FALSE,

    entities_found INTEGER DEFAULT 0,
    relations_found INTEGER DEFAULT 0,

    duration_ms INTEGER,
    error_message TEXT,

    agent_version VARCHAR(20) DEFAULT '1.0.0',

    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_logs_article
ON extraction_logs(article_id);

CREATE INDEX IF NOT EXISTS idx_logs_status
ON extraction_logs(status);


-- ─────────────────────────────────────────────
-- TABLE 5 : COLLECTION HISTORY
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS collection_history (
    id SERIAL PRIMARY KEY,

    source VARCHAR(50) NOT NULL,
    pillar VARCHAR(50) NOT NULL,

    collection_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    articles_collected INTEGER DEFAULT 0,
    articles_saved INTEGER DEFAULT 0,

    status VARCHAR(20) NOT NULL,
    duration_seconds INTEGER
);

CREATE INDEX IF NOT EXISTS idx_collection_date
ON collection_history(collection_date DESC);