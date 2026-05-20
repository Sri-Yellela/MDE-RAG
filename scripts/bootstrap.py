"""
First-run setup. Creates DB, seeds schema, runs tech stack extraction
against a JD export from Resume Master, and optionally triggers web
scraping for the top N most-seen companies.

Usage:
  python scripts/bootstrap.py
  python scripts/bootstrap.py --web-enrich --top 50
"""

import argparse
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

from loguru import logger

sys.path.insert(0, str(Path(__file__).parent.parent))

from knowledge.builder import init_db, batch_ingest, get_db
from engine.web_scraper import scrape_company_intelligence


def load_jd_export(path: str) -> list[dict]:
    """
    Load JD export from Resume Master.
    Accepts JSON array or newline-delimited JSON.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"JD export not found: {path}")

    content = p.read_text()
    if content.strip().startswith("["):
        jds = json.loads(content)
    else:
        jds = [json.loads(line) for line in content.splitlines() if line.strip()]

    normalized = []
    for jd in jds:
        normalized.append({
            "external_id": jd.get("id") or jd.get("external_id"),
            "company":     jd.get("company") or jd.get("company_name", "Unknown"),
            "title":       jd.get("title", ""),
            "bucket_role": jd.get("bucket_role", "other"),
            "location":    jd.get("location", ""),
            "description": jd.get("description") or jd.get("body", ""),
            "domain":      jd.get("domain", ""),
            "source":      "resume_master",
        })
    return normalized


async def enrich_top_companies(db: sqlite3.Connection, top_n: int = 50) -> None:
    top = db.execute(
        "SELECT slug, name, domain FROM companies ORDER BY jd_count DESC LIMIT ?",
        (top_n,)
    ).fetchall()

    logger.info(f"Web enriching top {len(top)} companies...")
    for row in top:
        logger.info(f"  Scraping: {row['name']}")
        result = await scrape_company_intelligence(row["name"], row["domain"])

        for tech in result["tech_stack"]:
            db.execute(
                """INSERT INTO company_tech_stack
                   (company_id, technology, category, confidence, source, mention_count)
                   SELECT id, ?, ?, ?, ?, 1 FROM companies WHERE slug = ?
                   ON CONFLICT(company_id, technology)
                   DO UPDATE SET
                     confidence = MAX(confidence, excluded.confidence),
                     source = CASE WHEN confidence < excluded.confidence
                                   THEN excluded.source ELSE source END""",
                (tech["technology"], tech["category"],
                 tech["confidence"], tech["source"], row["slug"])
            )
        db.commit()


def print_stats(db: sqlite3.Connection) -> None:
    companies = db.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    jds       = db.execute("SELECT COUNT(*) FROM job_descriptions").fetchone()[0]
    techs     = db.execute("SELECT COUNT(DISTINCT technology) FROM company_tech_stack").fetchone()[0]
    keywords  = db.execute("SELECT COUNT(*) FROM company_keywords").fetchone()[0]

    print("\n" + "\u2501" * 50)
    print("  MDE RAG \u2014 Bootstrap Complete")
    print("\u2501" * 50)
    print(f"  Companies indexed:   {companies:>6,}")
    print(f"  Job descriptions:    {jds:>6,}")
    print(f"  Unique technologies: {techs:>6,}")
    print(f"  Keyword entries:     {keywords:>6,}")
    print("\u2501" * 50)

    print("\n  Top 10 Companies by JD Coverage:")
    top = db.execute(
        """SELECT name, jd_count,
             (SELECT COUNT(DISTINCT technology)
              FROM company_tech_stack cts
              WHERE cts.company_id = companies.id) as tech_count
           FROM companies ORDER BY jd_count DESC LIMIT 10"""
    ).fetchall()
    for r in top:
        print(f"    {r['name']:<30} {r['jd_count']:>4} JDs  "
              f"{r['tech_count']:>3} technologies")

    print("\n  Top 15 Technologies in Market:")
    top_tech = db.execute(
        """SELECT technology, category, SUM(mention_count) as total
           FROM company_tech_stack
           GROUP BY technology ORDER BY total DESC LIMIT 15"""
    ).fetchall()
    for r in top_tech:
        print(f"    {r['technology']:<25} {r['category']:<12} "
              f"{r['total']:>4} mentions")
    print()


async def main():
    parser = argparse.ArgumentParser(description="MDE RAG Bootstrap")
    parser.add_argument("--jd-export", default="data/jd_export.json",
                        help="Path to Resume Master JD export (JSON)")
    parser.add_argument("--web-enrich", action="store_true",
                        help="Also scrape StackShare/BuiltWith for top companies")
    parser.add_argument("--top", type=int, default=50,
                        help="How many top companies to web-enrich")
    args = parser.parse_args()

    Path("data").mkdir(exist_ok=True)
    logger.info("Initializing database...")
    init_db()

    jd_path = args.jd_export
    if not Path(jd_path).exists():
        logger.warning(
            f"No JD export found at {jd_path}.\n"
            f"Export from Resume Master first:\n"
            f"  node scripts/export_jds.js > data/jd_export.json"
        )
    else:
        logger.info(f"Loading JD export: {jd_path}")
        jds = load_jd_export(jd_path)
        logger.info(f"Ingesting {len(jds):,} job descriptions...")
        stats = batch_ingest(jds)
        logger.success(
            f"Ingested: {stats['new']} new, "
            f"{stats['duplicates']} dupes, "
            f"{stats['errors']} errors"
        )

    if args.web_enrich:
        db = get_db()
        await enrich_top_companies(db, args.top)
        db.close()

    db = get_db()
    print_stats(db)
    db.close()


if __name__ == "__main__":
    asyncio.run(main())
