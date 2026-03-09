import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import traceback
from routes import router

app = FastAPI(title="Food App - Menu Service", version="1.0.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    print(f"ERROR: {traceback.format_exc()}")
    return JSONResponse(status_code=500, content={"error": str(exc)})

app.include_router(router)

@app.get("/health")
def health():
    return {"status": "healthy", "service": "menu-service"}
