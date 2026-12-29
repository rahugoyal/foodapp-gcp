import os
from dotenv import load_dotenv

# Load .env FIRST before any other imports
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import traceback
from database import Base, engine
from sqlalchemy import text
from routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    # Safe idempotent migration for existing Postgres databases
    with engine.begin() as conn:
        conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "role VARCHAR(32) NOT NULL DEFAULT 'customer'"
        ))
        conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "fcm_token VARCHAR(512)"
        ))
    yield


app = FastAPI(
    title="Food App - User Service",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    error_detail = traceback.format_exc()
    print(f"ERROR: {error_detail}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"}
    )

app.include_router(router)

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "user-service"
    }

@app.get("/")
def root():
    return {"service": "User Service", "docs": "/docs"}
