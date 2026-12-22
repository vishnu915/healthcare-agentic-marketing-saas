from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import models  # noqa: F401
from app.api import router
from app.core.config import settings
from app.db import Base, engine

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="CarePilot AI Healthcare Marketing API", version="0.1.0", description="Tenant-scoped, approval-led assessment prototype. Demonstration data is synthetic.", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "Last-Event-ID"])
app.include_router(router, prefix=settings.api_prefix)

@app.get("/health/live", tags=["health"])
def live(): return {"status": "ok"}

@app.get("/health/ready", tags=["health"])
def ready():
    with engine.connect() as connection: connection.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}
