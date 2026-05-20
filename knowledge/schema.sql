-- MDE RAG — Company Intelligence Schema
-- SQLite / WAL mode

CREATE TABLE IF NOT EXISTS companies (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  slug             TEXT NOT NULL UNIQUE,          -- "stripe", "openai"
  name             TEXT NOT NULL,                 -- "Stripe"
  domain           TEXT,                          -- "stripe.com"
  industry         TEXT,                          -- "fintech"
  size_range       TEXT,                          -- "1000-5000"
  hq_location      TEXT,
  description      TEXT,
  founded_year     INTEGER,
  jd_count         INTEGER DEFAULT 0,
  data_quality     REAL DEFAULT 0.0,              -- 0.0-1.0 confidence score
  last_updated     DATETIME DEFAULT CURRENT_TIMESTAMP,
  created_at       DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS company_tech_stack (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  company_id    INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  technology    TEXT NOT NULL,                    -- "React", "Go", "Kubernetes"
  category      TEXT NOT NULL,                    -- "language","framework","infra","tool"
  confidence    REAL DEFAULT 1.0,                -- how sure we are (1.0=JD mention, 0.6=inferred)
  source        TEXT,                            -- "jd","stackshare","builtwith","glassdoor"
  mention_count INTEGER DEFAULT 1,
  UNIQUE(company_id, technology)
);

CREATE TABLE IF NOT EXISTS company_keywords (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  company_id  INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  keyword     TEXT NOT NULL,
  frequency   INTEGER DEFAULT 1,
  context     TEXT,                              -- "culture","technical","values"
  UNIQUE(company_id, keyword)
);

CREATE TABLE IF NOT EXISTS company_values (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  company_id  INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  value_text  TEXT NOT NULL,                     -- "ownership", "bias for action"
  source      TEXT,
  UNIQUE(company_id, value_text)
);

CREATE TABLE IF NOT EXISTS job_descriptions (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  external_id    TEXT UNIQUE,                    -- scraped_jobs.id from Resume Master
  company_id     INTEGER REFERENCES companies(id),
  title          TEXT,
  bucket_role    TEXT,
  location       TEXT,
  description    TEXT,
  raw_tech_stack TEXT,                           -- JSON extracted from this JD
  raw_keywords   TEXT,                           -- JSON top-20 keywords
  ingested_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
  source         TEXT DEFAULT 'resume_master'
);

CREATE TABLE IF NOT EXISTS training_pairs (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  company_id      INTEGER REFERENCES companies(id),
  job_id          INTEGER REFERENCES job_descriptions(id),
  original_bullet TEXT NOT NULL,
  tailored_bullet TEXT NOT NULL,
  model_used      TEXT,                          -- "local","openai","anthropic"
  confidence      REAL,
  user_rating     INTEGER,                       -- NULL until user rates 1-5
  got_interview   INTEGER,                       -- NULL until outcome known (0/1)
  created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ingestion_log (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  source      TEXT NOT NULL,
  records_in  INTEGER DEFAULT 0,
  records_new INTEGER DEFAULT 0,
  duplicates  INTEGER DEFAULT 0,
  errors      INTEGER DEFAULT 0,
  started_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  finished_at DATETIME,
  status      TEXT DEFAULT 'running'             -- running, complete, failed
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_companies_slug   ON companies(slug);
CREATE INDEX IF NOT EXISTS idx_companies_domain ON companies(domain);
CREATE INDEX IF NOT EXISTS idx_tech_company     ON company_tech_stack(company_id);
CREATE INDEX IF NOT EXISTS idx_jd_company       ON job_descriptions(company_id);
CREATE INDEX IF NOT EXISTS idx_jd_external      ON job_descriptions(external_id);
CREATE INDEX IF NOT EXISTS idx_pairs_company    ON training_pairs(company_id);
