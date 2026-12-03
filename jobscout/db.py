from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from . import filters
from .config import db_path, profile_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id              TEXT PRIMARY KEY,      -- source:company:job_id
    source          TEXT NOT NULL,
    company         TEXT NOT NULL,
    title           TEXT NOT NULL,
    location        TEXT,
    url             TEXT,
    apply_url       TEXT,
    description     TEXT,
    posted_at       TEXT,
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL,
    location_bucket TEXT,                  -- priority_city | home | authorised | remote | abroad
    filter_ok       INTEGER NOT NULL DEFAULT 0,
    filter_reason   TEXT,
    score           INTEGER,
    verdict         TEXT,
    analysis        TEXT,                  -- JSON from the scorer
    scored_at       TEXT,
    status          TEXT NOT NULL DEFAULT 'new',  -- new | shortlisted | rejected | applied
    notes           TEXT
);
CREATE TABLE IF NOT EXISTS scores (        -- every score, per resume + preferences version
    job_id       TEXT NOT NULL,
    profile_hash TEXT NOT NULL,
    analysis     TEXT NOT NULL,
    scored_at    TEXT NOT NULL,
    PRIMARY KEY (job_id, profile_hash)
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(score);
"""

STATUSES = ("new", "shortlisted", "rejected", "applied")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(cfg: dict) -> sqlite3.Connection:
    path = db_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def sync(cfg: dict) -> sqlite3.Connection:
    """Open the database and bring it in line with the current resume and preferences.

    Filters are re-applied to every stored job, and the visible scores are switched to the ones
    made for this resume/preferences version (jobs without one show as unscored).
    """
    conn = connect(cfg)
    for r in conn.execute("SELECT id, title, location, description FROM jobs").fetchall():
        bucket, ok, reason = filters.evaluate(dict(r), cfg["preferences"])
        conn.execute("UPDATE jobs SET location_bucket = ?, filter_ok = ?, filter_reason = ? WHERE id = ?",
                     (bucket, int(ok), reason, r["id"]))
    current = profile_hash(cfg)
    row = conn.execute("SELECT value FROM meta WHERE key = 'profile_hash'").fetchone()
    if not row or row["value"] != current:
        conn.execute("UPDATE jobs SET score = NULL, verdict = NULL, analysis = NULL, scored_at = NULL")
        for s in conn.execute("SELECT * FROM scores WHERE profile_hash = ?", (current,)).fetchall():
            a = json.loads(s["analysis"])
            conn.execute("UPDATE jobs SET score = ?, verdict = ?, analysis = ?, scored_at = ? WHERE id = ?",
                         (a["score"], a["verdict"], s["analysis"], s["scored_at"], s["job_id"]))
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('profile_hash', ?)", (current,))
    conn.commit()
    return conn


def upsert_job(conn: sqlite3.Connection, job: dict, bucket: str | None, ok: bool, reason: str) -> bool:
    """Insert a job or refresh last_seen. Returns True if the job is new."""
    ts = now()
    cur = conn.execute("SELECT id FROM jobs WHERE id = ?", (job["id"],))
    if cur.fetchone():
        conn.execute("UPDATE jobs SET last_seen = ? WHERE id = ?", (ts, job["id"]))
        return False
    conn.execute(
        """INSERT INTO jobs (id, source, company, title, location, url, apply_url, description,
                             posted_at, first_seen, last_seen, location_bucket, filter_ok, filter_reason)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (job["id"], job["source"], job["company"], job["title"], job["location"], job["url"],
         job["apply_url"], job["description"], job["posted_at"], ts, ts, bucket, int(ok), reason),
    )
    return True


def save_score(conn: sqlite3.Connection, job_id: str, analysis: dict) -> None:
    ts, blob = now(), json.dumps(analysis)
    conn.execute(
        "UPDATE jobs SET score = ?, verdict = ?, analysis = ?, scored_at = ? WHERE id = ?",
        (analysis["score"], analysis["verdict"], blob, ts, job_id),
    )
    conn.execute(
        "INSERT OR REPLACE INTO scores SELECT ?, value, ?, ? FROM meta WHERE key = 'profile_hash'",
        (job_id, blob, ts),
    )
    conn.commit()


def set_status(conn: sqlite3.Connection, job_id: str, status: str) -> None:
    if status not in STATUSES:
        raise ValueError(status)
    conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
    conn.commit()
