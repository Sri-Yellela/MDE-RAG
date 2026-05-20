"""
Core knowledge base builder.
Ingests job descriptions, extracts structured data,
deduplicates, and writes to company intelligence DB.
"""

import json
import re
import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from knowledge.normalize import (
    normalize_company_name, fuzzy_match_company,
    normalize_technology, extract_keywords, TECH_CANONICAL
)

logger = logging.getLogger("mde.builder")
DB_PATH = Path("data/mde.db")


def get_db() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    return db


def init_db():
    """Initialize schema from schema.sql"""
    db = get_db()
    schema = Path("knowledge/schema.sql").read_text()
    db.executescript(schema)
    db.commit()
    db.close()
    logger.info("DB initialized")


def extract_tech_from_text(text: str) -> list[tuple[str, str, float]]:
    """
    Returns list of (canonical_tech, category, confidence).
    Scans text for all known technology keywords.
    """
    found = []
    lower_text = text.lower()
    seen = set()

    for raw_key, (canonical, category) in TECH_CANONICAL.items():
        pattern = r'\b' + re.escape(raw_key) + r'\b'
        if re.search(pattern, lower_text) and canonical not in seen:
            seen.add(canonical)
            confidence = 1.0 if raw_key in lower_text[:500] else 0.8
            found.append((canonical, category, confidence))

    return found


def upsert_company(db: sqlite3.Connection,
                   raw_name: str,
                   domain: str | None = None) -> int:
    """
    Upsert company by normalized slug. Returns company_id.
    """
    canonical, slug = normalize_company_name(raw_name)

    row = db.execute(
        "SELECT id FROM companies WHERE slug = ?", (slug,)
    ).fetchone()
    if row:
        return row["id"]

    existing = [r["slug"] for r in
                db.execute("SELECT slug FROM companies").fetchall()]
    fuzzy_slug = fuzzy_match_company(raw_name, existing)
    if fuzzy_slug:
        row = db.execute(
            "SELECT id FROM companies WHERE slug = ?", (fuzzy_slug,)
        ).fetchone()
        if row:
            logger.debug(f"Fuzzy matched '{raw_name}' -> '{fuzzy_slug}'")
            return row["id"]

    cursor = db.execute(
        """INSERT INTO companies (slug, name, domain, last_updated)
           VALUES (?, ?, ?, ?)""",
        (slug, canonical, domain, datetime.utcnow())
    )
    db.commit()
    logger.info(f"New company: {canonical} (slug={slug})")
    return cursor.lastrowid


def ingest_job_description(db: sqlite3.Connection, jd: dict) -> bool:
    """
    Ingest a single JD dict. Returns True if new, False if duplicate.

    Expected jd keys:
      external_id, company, title, bucket_role,
      location, description, domain (optional)
    """
    existing = db.execute(
        "SELECT id FROM job_descriptions WHERE external_id = ?",
        (str(jd.get("external_id", "")),)
    ).fetchone()
    if existing:
        return False

    company_id = upsert_company(
        db, jd.get("company", "Unknown"),
        jd.get("domain")
    )

    description = jd.get("description", "") or ""
    title = jd.get("title", "") or ""
    full_text = f"{title}\n{description}"

    tech_stack = extract_tech_from_text(full_text)
    keywords = extract_keywords(description, top_n=25)

    db.execute(
        """INSERT INTO job_descriptions
           (external_id, company_id, title, bucket_role,
            location, description, raw_tech_stack, raw_keywords, source)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            str(jd.get("external_id", "")),
            company_id,
            title,
            jd.get("bucket_role", "other"),
            jd.get("location", ""),
            description,
            json.dumps([t[0] for t in tech_stack]),
            json.dumps(keywords),
            jd.get("source", "resume_master"),
        )
    )

    for tech, category, confidence in tech_stack:
        db.execute(
            """INSERT INTO company_tech_stack
               (company_id, technology, category, confidence, source, mention_count)
               VALUES (?, ?, ?, ?, ?, 1)
               ON CONFLICT(company_id, technology)
               DO UPDATE SET
                 mention_count = mention_count + 1,
                 confidence = MAX(confidence, excluded.confidence),
                 source = CASE WHEN confidence < excluded.confidence
                               THEN excluded.source ELSE source END""",
            (company_id, tech, category, confidence, "jd")
        )

    for kw in keywords:
        db.execute(
            """INSERT INTO company_keywords (company_id, keyword, frequency)
               VALUES (?, ?, 1)
               ON CONFLICT(company_id, keyword)
               DO UPDATE SET frequency = frequency + 1""",
            (company_id, kw)
        )

    db.execute(
        """UPDATE companies SET jd_count = jd_count + 1, last_updated = ?
           WHERE id = ?""",
        (datetime.utcnow(), company_id)
    )
    db.commit()
    return True


def batch_ingest(jd_list: list[dict]) -> dict:
    """Ingest a list of JD dicts. Returns stats."""
    db = get_db()
    stats = {"total": len(jd_list), "new": 0, "duplicates": 0, "errors": 0}

    for jd in jd_list:
        try:
            if ingest_job_description(db, jd):
                stats["new"] += 1
            else:
                stats["duplicates"] += 1
        except Exception as e:
            stats["errors"] += 1
            logger.error(f"Error ingesting JD {jd.get('external_id')}: {e}")

    db.close()
    return stats
