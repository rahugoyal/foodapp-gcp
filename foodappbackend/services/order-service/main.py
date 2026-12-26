from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from database import Base, engine
from routes import router

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup (replace with Alembic migrations for production)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Food App - Order Service",
    description="Handles order placement and tracking",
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
        "status":  "healthy",
        "service": "order-service"
    }
