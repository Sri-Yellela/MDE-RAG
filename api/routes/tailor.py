import os
import time

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel

from knowledge.builder import get_db
from knowledge.normalize import normalize_company_name

router = APIRouter()


class TailorRequest(BaseModel):
    bullet:      str
    company:     str
    role:        str
    jd_keywords: list[str] = []
    bucket_role: str = "other"


class TailorResponse(BaseModel):
    tailored:      str
    confidence:    float
    source:        str           # "local_model" | "openai" | "anthropic"
    company_stack: list[str]
    latency_ms:    int


@router.post("/tailor", response_model=TailorResponse)
async def tailor_bullet(
    req: TailorRequest,
    x_mde_secret: str | None = Header(default=None),
):
    expected = os.getenv("MDE_SECRET", "")
    if expected and x_mde_secret != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")

    start = time.time()
    _, slug = normalize_company_name(req.company)

    db = get_db()
    stack_rows = db.execute(
        """SELECT technology FROM company_tech_stack
           WHERE company_id = (SELECT id FROM companies WHERE slug = ?)
           ORDER BY confidence DESC, mention_count DESC
           LIMIT 10""",
        (slug,)
    ).fetchall()
    db.close()

    company_stack = [r["technology"] for r in stack_rows]

    # STUB: API fallback until local model is loaded (Phase 2)
    tailored = await _call_api_fallback(req, company_stack)

    latency = int((time.time() - start) * 1000)
    return TailorResponse(
        tailored=tailored,
        confidence=0.85,
        source="openai",
        company_stack=company_stack,
        latency_ms=latency,
    )


async def _call_api_fallback(req: TailorRequest,
                              company_stack: list[str]) -> str:
    from openai import AsyncOpenAI
    client = AsyncOpenAI()

    stack_str = ", ".join(company_stack[:8]) if company_stack else "unknown"
    kw_str    = ", ".join(req.jd_keywords[:10]) if req.jd_keywords else "none"

    prompt = f"""You are an expert resume writer. Tailor the resume bullet \
for a {req.role} role at {req.company}.

Company tech stack: {stack_str}
Key JD terms: {kw_str}

Original bullet:
{req.bullet}

Rewrite the bullet to naturally incorporate relevant company technologies \
and JD terms. Keep it one sentence, quantified where possible, action verb first.
Do not invent metrics that weren't in the original.

Tailored bullet:"""

    resp = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=120,
        temperature=0.4,
    )
    return resp.choices[0].message.content.strip()
