import os
from dotenv import load_dotenv

# Load .env FIRST before any other imports
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import traceback
from routes import router

app = FastAPI(
    title="Food App - Payment Service",
    version="1.0.0"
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
        content={"error": str(exc)}
    )

app.include_router(router)

@app.get("/health")
def health():
    return {
        "status":  "healthy",
        "service": "payment-service",
        "db_host": os.environ.get("DB_HOST", "not set"),
        "razorpay_configured": bool(os.environ.get("RAZORPAY_KEY_ID"))
    }

@app.get("/")
def root():
    return {"service": "Payment Service", "docs": "/docs"}
