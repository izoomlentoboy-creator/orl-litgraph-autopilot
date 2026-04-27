-- ORL-LitGraph Autopilot SQLite schema (v1)

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT OR IGNORE INTO schema_meta(key, value) VALUES ('version', '1');

CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_file TEXT,
    pmid TEXT,
    pmcid TEXT,
    doi TEXT,
    title TEXT NOT NULL,
    abstract TEXT,
    full_text_available INTEGER DEFAULT 0,
    full_text_extracted INTEGER DEFAULT 0,
    language TEXT,
    journal TEXT,
    publication_date TEXT,
    year INTEGER,
    authors_json TEXT,
    mesh_terms_json TEXT,
    keywords_json TEXT,
    url TEXT,
    local_path TEXT,
    license TEXT,
    title_hash TEXT,
    content_hash TEXT,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_papers_pmid ON papers(pmid);
CREATE INDEX IF NOT EXISTS idx_papers_pmcid ON papers(pmcid);
CREATE INDEX IF NOT EXISTS idx_papers_doi ON papers(doi);
CREATE INDEX IF NOT EXISTS idx_papers_source ON papers(source);
CREATE INDEX IF NOT EXISTS idx_papers_year ON papers(year);
CREATE INDEX IF NOT EXISTS idx_papers_publication_date ON papers(publication_date);
CREATE INDEX IF NOT EXISTS idx_papers_title_hash ON papers(title_hash);
CREATE INDEX IF NOT EXISTS idx_papers_content_hash ON papers(content_hash);

CREATE TABLE IF NOT EXISTS paper_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    section TEXT,
    text TEXT NOT NULL,
    token_count INTEGER DEFAULT 0,
    char_count INTEGER DEFAULT 0,
    embedding_ref TEXT,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_chunks_paper ON paper_chunks(paper_id);

CREATE TABLE IF NOT EXISTS extractions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    disease_area TEXT,
    ent_subfield TEXT,
    study_type TEXT,
    population TEXT,
    intervention TEXT,
    comparator TEXT,
    outcomes TEXT,
    ai_method TEXT,
    dataset_size TEXT,
    metrics_json TEXT,
    limitations TEXT,
    evidence_level TEXT,
    extraction_confidence REAL DEFAULT 0,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_extractions_paper ON extractions(paper_id);
CREATE INDEX IF NOT EXISTS idx_extractions_subfield ON extractions(ent_subfield);
CREATE INDEX IF NOT EXISTS idx_extractions_study_type ON extractions(study_type);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    keywords_json TEXT,
    paper_count INTEGER DEFAULT 0,
    first_seen_at TEXT,
    last_seen_at TEXT
);

CREATE TABLE IF NOT EXISTS paper_topics (
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    score REAL DEFAULT 0,
    PRIMARY KEY (paper_id, topic_id)
);

CREATE TABLE IF NOT EXISTS knowledge_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_node TEXT NOT NULL,
    source_type TEXT NOT NULL,
    relation TEXT NOT NULL,
    target_node TEXT NOT NULL,
    target_type TEXT NOT NULL,
    paper_id INTEGER REFERENCES papers(id) ON DELETE SET NULL,
    confidence REAL DEFAULT 0.5,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_edges_source ON knowledge_edges(source_node);
CREATE INDEX IF NOT EXISTS idx_edges_target ON knowledge_edges(target_node);
CREATE INDEX IF NOT EXISTS idx_edges_relation ON knowledge_edges(relation);

CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_text TEXT NOT NULL,
    claim_type TEXT DEFAULT 'general',
    status TEXT DEFAULT 'needs_manual_review',
    evidence_strength REAL DEFAULT 0,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS claim_sources (
    claim_id INTEGER NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    chunk_id INTEGER REFERENCES paper_chunks(id) ON DELETE SET NULL,
    support_type TEXT DEFAULT 'supports',
    confidence REAL DEFAULT 0.5,
    PRIMARY KEY (claim_id, paper_id, chunk_id)
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL,
    title TEXT NOT NULL,
    path TEXT NOT NULL,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    source_paper_ids_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_reports_type ON reports(report_type);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_name TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    error TEXT,
    stats_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_started ON jobs(started_at);

CREATE TABLE IF NOT EXISTS source_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    event_type TEXT NOT NULL,
    details_json TEXT,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_source_events_source ON source_events(source);
