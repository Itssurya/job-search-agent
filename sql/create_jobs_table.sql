-- Neon PostgreSQL: jobs table
-- Run this manually if not using Alembic or SQLAlchemy create_table()

CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    title TEXT,
    company TEXT,
    location TEXT,
    link TEXT NOT NULL UNIQUE,
    description TEXT,
    applied BOOLEAN NOT NULL DEFAULT FALSE,
    date_found TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_jobs_link ON jobs (link);
CREATE INDEX IF NOT EXISTS ix_jobs_applied ON jobs (applied);
