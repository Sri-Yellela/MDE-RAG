from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import health, tailor, company

app = FastAPI(
    title="MDE RAG — Market Data Engine",
    description="Company intelligence and resume tailoring service",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://resumemaster.one", "http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(tailor.router, prefix="/api")
app.include_router(company.router, prefix="/api")
