from fastapi import FastAPI

import app.domains.models  # noqa: F401  (register ORM models on Base.metadata)
from app.api.router import router as api_router

app = FastAPI(title="API Starter")

app.include_router(api_router, prefix="/api")


@app.get("/")
def root():
    return {"message": "API Starter", "docs": "/docs", "api": "/api"}
