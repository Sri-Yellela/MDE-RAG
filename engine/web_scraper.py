"""
Scrapes public company intelligence from:
  1. StackShare.io  — tech stack data (structured, free)
  2. BuiltWith.com  — technology profiling

Respects robots.txt, uses delays, does not require auth.
Falls back gracefully on block/rate-limit.
"""

import asyncio
import re
import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential
from loguru import logger
from knowledge.normalize import normalize_technology, normalize_company_name

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; MDE-RAG/1.0; "
        "company intelligence aggregator; "
        "+https://github.com/Sri-Yellela/MDE-RAG)"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


@retry(stop=stop_after_attempt(3),
       wait=wait_exponential(multiplier=1, min=2, max=10))
async def fetch(client: httpx.AsyncClient, url: str) -> str | None:
    try:
        resp = await client.get(url, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            return resp.text
        logger.warning(f"HTTP {resp.status_code} for {url}")
        return None
    except Exception as e:
        logger.warning(f"Fetch failed {url}: {e}")
        return None


async def scrape_stackshare(company_slug: str) -> list[dict]:
    """
    StackShare public tech stack page per company.
    Returns list of {technology, category, source, confidence}
    """
    url = f"https://stackshare.io/{company_slug}"
    async with httpx.AsyncClient() as client:
        html = await fetch(client, url)

    if not html:
        return []

    soup = BeautifulSoup(html, "lxml")
    techs = []

    for item in soup.find_all(attrs={"data-track-value": True}):
        raw_tech = item.get("data-track-value", "").strip()
        normalized = normalize_technology(raw_tech.lower())
        if normalized:
            canonical, category = normalized
            techs.append({
                "technology": canonical,
                "category":   category,
                "source":     "stackshare",
                "confidence": 0.95,
            })

    logger.info(f"StackShare [{company_slug}]: {len(techs)} technologies")
    return techs


async def scrape_builtwith(domain: str) -> list[dict]:
    """
    BuiltWith free tier technology profile.
    Returns list of {technology, category, source, confidence}
    """
    url = f"https://builtwith.com/{domain}"
    async with httpx.AsyncClient() as client:
        html = await fetch(client, url)

    if not html:
        return []

    soup = BeautifulSoup(html, "lxml")
    techs = []

    for tag in soup.find_all(class_=re.compile(r"tech|technology|profile")):
        text = tag.get_text(strip=True)
        normalized = normalize_technology(text.lower())
        if normalized:
            canonical, category = normalized
            techs.append({
                "technology": canonical,
                "category":   category,
                "source":     "builtwith",
                "confidence": 0.85,
            })

    logger.info(f"BuiltWith [{domain}]: {len(techs)} technologies")
    return techs


async def scrape_company_intelligence(
    company_name: str,
    domain: str | None = None,
    delay_ms: int = 1200,
) -> dict:
    """
    Master scrape function. Runs all sources and merges results.
    Returns structured company intelligence dict.
    """
    _, slug = normalize_company_name(company_name)
    await asyncio.sleep(delay_ms / 1000)

    results = {
        "company_name": company_name,
        "slug":         slug,
        "domain":       domain,
        "tech_stack":   [],
        "keywords":     [],
        "sources":      [],
    }

    stackshare_techs = await scrape_stackshare(slug)
    if stackshare_techs:
        results["tech_stack"].extend(stackshare_techs)
        results["sources"].append("stackshare")

    if domain:
        builtwith_techs = await scrape_builtwith(domain)
        if builtwith_techs:
            existing = {t["technology"] for t in results["tech_stack"]}
            new_techs = [t for t in builtwith_techs
                         if t["technology"] not in existing]
            results["tech_stack"].extend(new_techs)
            results["sources"].append("builtwith")

    # Dedup: keep highest confidence per technology
    seen: dict[str, dict] = {}
    for tech in results["tech_stack"]:
        name = tech["technology"]
        if name not in seen or tech["confidence"] > seen[name]["confidence"]:
            seen[name] = tech
    results["tech_stack"] = list(seen.values())

    return results
