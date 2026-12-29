import os
import asyncio
from contextlib import asynccontextmanager
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import router
from connections import active_connections

EVENT_BUS = os.getenv("EVENT_BUS", "log").lower()


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if EVENT_BUS == "pubsub":
        from pubsub_listener import start_pubsub_listener
        print("WebSocket service starting with Pub/Sub listener...")
        task = asyncio.create_task(start_pubsub_listener())
    else:
        print(f"WebSocket service starting in local mode (EVENT_BUS={EVENT_BUS}, no Pub/Sub)")
    yield
    if task:
        task.cancel()


app = FastAPI(
    title="Food App - WebSocket Service",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(router)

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
