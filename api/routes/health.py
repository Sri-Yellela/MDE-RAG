from fastapi import APIRouter
from datetime import datetime
from pathlib import Path

router = APIRouter()


@router.get("/health")
def health_check():
    db_ok = Path("data/mde.db").exists()
    return {
        "status":    "ok",
        "service":   "mde-rag",
        "db":        "connected" if db_ok else "not initialized",
        "timestamp": datetime.utcnow().isoformat(),
    }
