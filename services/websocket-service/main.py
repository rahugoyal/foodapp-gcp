import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import router
from connections import active_connections
import asyncio
from pubsub_listener import start_pubsub_listener

app = FastAPI(
    title="Food App - WebSocket Service",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(router)

@app.on_event("startup")
async def startup_event():
    print("🚀 WebSocket service starting...")
    asyncio.create_task(start_pubsub_listener())
    print("✅ Pub/Sub listener started!")

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "websocket-service",
        "connections": len(active_connections)
    }

@app.get("/")
def root():
    return {"service": "WebSocket Service", "docs": "/docs"}
