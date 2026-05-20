from fastapi import APIRouter, HTTPException
from knowledge.builder import get_db
from knowledge.normalize import normalize_company_name

router = APIRouter()


@router.get("/company/{name}")
def get_company_intelligence(name: str):
    _, slug = normalize_company_name(name)
    db = get_db()

    company = db.execute(
        "SELECT * FROM companies WHERE slug = ?", (slug,)
    ).fetchone()
    if not company:
        db.close()
        raise HTTPException(status_code=404, detail="Company not found")

    stack = db.execute(
        """SELECT technology, category, confidence, mention_count
           FROM company_tech_stack WHERE company_id = ?
           ORDER BY confidence DESC, mention_count DESC""",
        (company["id"],)
    ).fetchall()

    keywords = db.execute(
        """SELECT keyword, frequency FROM company_keywords
           WHERE company_id = ? ORDER BY frequency DESC LIMIT 20""",
        (company["id"],)
    ).fetchall()

    db.close()
    return {
        "company":    dict(company),
        "tech_stack": [dict(r) for r in stack],
        "keywords":   [dict(r) for r in keywords],
    }
