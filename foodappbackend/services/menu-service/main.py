import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import traceback
from sqlalchemy import text
from database import Base, SessionLocal, engine
from models import MenuCategory, MenuItem, Restaurant
from routes import router

SEED_RESTAURANTS = [
    ("RST-001", "Royal Biryani House", "Biryani", "Authentic Hyderabadi & Lucknowi dum biryanis", 4.6, 28, False, "Indiranagar, Bengaluru", "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=600"),
    ("RST-002", "Spice Garden", "North Indian", "Slow-cooked curries, tandoor & buttery naans", 4.5, 32, False, "Koramangala, Bengaluru", "https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=600"),
    ("RST-003", "Dosa Plaza", "South Indian", "Crisp golden dosas, idlis & filter coffee", 4.7, 20, True, "Jayanagar, Bengaluru", "https://images.unsplash.com/photo-1630383249896-424e482df921?w=600"),
    ("RST-004", "Wok Express", "Chinese", "Sizzling noodles, dim sum & Indo-Chinese bowls", 4.3, 25, False, "HSR Layout, Bengaluru", "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=600"),
    ("RST-005", "Burger Craft", "Burgers", "Smoked smash burgers, loaded fries & shakes", 4.4, 22, False, "MG Road, Bengaluru", "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=600"),
    ("RST-006", "Napoli Pizza Co.", "Pizza", "Wood-fired sourdough pizzas & fresh pastas", 4.6, 30, True, "Whitefield, Bengaluru", "https://images.unsplash.com/photo-1513104890138-7c749659a591?w=600"),
    ("RST-007", "Chaat & Street", "Chaat & Street Food", "Crispy rolls, golgappe & Mumbai street classics", 4.5, 18, True, "BTM Layout, Bengaluru", "https://images.unsplash.com/photo-1601050690597-df0568f70950?w=600"),
    ("RST-008", "Sweet Cravings", "Desserts", "Artisanal gulab jamun, brownies & cold beverages", 4.8, 16, True, "JP Nagar, Bengaluru", "https://images.unsplash.com/photo-1551024601-bec78aea704b?w=600"),
]


def _seed_restaurants() -> None:
    """Idempotent seed: create 8 restaurants and link existing menu items by category."""
    with SessionLocal() as db:
        if db.query(Restaurant).count() == 0:
            for rid, name, cuisine, desc, rating, eta, veg_only, addr, img in SEED_RESTAURANTS:
                db.add(Restaurant(
                    restaurant_id=rid, name=name, cuisine=cuisine, description=desc,
                    rating=rating, delivery_time=eta, is_veg_only=veg_only,
                    is_open=True, address=addr, image_url=img,
                ))
            db.commit()

        # Link unlinked menu items to the closest matching restaurant by category name
        categories = {str(c.category_id): c.name.lower() for c in db.query(MenuCategory).all()}
        unlinked = db.query(MenuItem).filter(MenuItem.restaurant_id.is_(None)).all()
        if unlinked:
            for item in unlinked:
                cname = categories.get(str(item.category_id), "")
                if "biryani" in cname:
                    item.restaurant_id = "RST-001"
                elif "north" in cname:
                    item.restaurant_id = "RST-002"
                elif "south" in cname:
                    item.restaurant_id = "RST-003"
                elif "chinese" in cname:
                    item.restaurant_id = "RST-004"
                elif "burger" in cname:
                    item.restaurant_id = "RST-005"
                elif "pizza" in cname or "pasta" in cname or "italian" in cname:
                    item.restaurant_id = "RST-006"
                elif "dessert" in cname or "beverage" in cname:
                    item.restaurant_id = "RST-008"
                else:
                    item.restaurant_id = "RST-007"
            db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text(
            "ALTER TABLE menu_items ADD COLUMN IF NOT EXISTS restaurant_id VARCHAR(64)"
        ))
    try:
        _seed_restaurants()
    except Exception as exc:
        print(f"Restaurant seed warning: {exc}")
    yield


app = FastAPI(title="Food App - Menu Service", version="1.0.0", lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    print(f"ERROR: {traceback.format_exc()}")
    return JSONResponse(status_code=500, content={"error": "Internal server error"})

app.include_router(router)

@app.get("/health")
def health():
    return {"status": "healthy", "service": "menu-service"}
