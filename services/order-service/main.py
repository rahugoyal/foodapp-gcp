from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from database import Base, engine
from routes import router

load_dotenv()

# Create tables automatically
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Food App - Order Service",
    description="Handles order placement and tracking",
    version="1.0.0"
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
