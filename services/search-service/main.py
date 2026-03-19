import os
import httpx
from fastapi import FastAPI, HTTPException
from contextlib import asynccontextmanager
from pydantic import BaseModel
from typing import Optional
from es_client import create_index, index_item, search_items, delete_item, get_suggestions
from dotenv import load_dotenv

load_dotenv()

MENU_SERVICE_URL = os.getenv(
    "MENU_SERVICE_URL",
    "https://menu-service-r2kti67b4a-el.a.run.app"
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_index()
    yield

app = FastAPI(title="Search Service", lifespan=lifespan)

class IndexItemRequest(BaseModel):
    item_id      : str
    name         : str
    description  : Optional[str] = ""
    category     : str
    category_name: str
    price        : float
    is_veg       : bool
    is_available : bool = True
    tags         : Optional[str] = ""

@app.get("/health")
def health():
    return {"status": "ok", "service": "search-service"}

# ── SEARCH ────────────────────────────────────────────────
@app.get("/search")
def search(
    q         : str,
    is_veg    : Optional[bool]  = None,
    max_price : Optional[float] = None,
    category  : Optional[str]   = None,
    size      : int = 10
):
    """
    Full-text search with fuzzy matching
    Handles typos automatically!
    """
    results = search_items(
        query     = q,
        is_veg    = is_veg,
        max_price = max_price,
        category  = category,
        size      = size
    )
    return {
        "query":   q,
        "count":   len(results),
        "results": results
    }

@app.get("/search/suggest")
def suggest(q: str):
    """Autocomplete as user types"""
    suggestions = get_suggestions(q)
    return {"query": q, "suggestions": suggestions}

# ── INDEXING ──────────────────────────────────────────────
@app.post("/search/index")
def index_menu_item(item: IndexItemRequest):
    """Add/update item in search index"""
    try:
        index_item(item.model_dump())
        return {"status": "indexed", "item_id": item.item_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/search/index/{item_id}")
def remove_from_index(item_id: str):
    """Remove item from search index"""
    delete_item(item_id)
    return {"status": "deleted", "item_id": item_id}

# ── SEED FROM MENU SERVICE ────────────────────────────────
@app.post("/search/seed")
async def seed_from_menu():
    """
    Fetch all items from menu-service
    and index them in Elasticsearch
    One-time operation!
    """
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            # Get categories
            cats_resp = await client.get(f"{MENU_SERVICE_URL}/menu/categories")
            categories = cats_resp.json().get("categories", [])

            indexed = 0
            for cat in categories:
                # Get items per category
                items_resp = await client.get(
                    f"{MENU_SERVICE_URL}/menu/items/{cat['category_id']}"
                )
                items = items_resp.json().get("items", [])

                for item in items:
                    index_item({
                        "item_id":       item["item_id"],
                        "name":          item["name"],
                        "description":   item.get("description", ""),
                        "category":      cat["category_id"],
                        "category_name": cat["name"],
                        "price":         item["price"],
                        "is_veg":        item["is_veg"],
                        "is_available":  item.get("is_available", True),
                        "tags":          item.get("tags", "")
                    })
                    indexed += 1

        return {
            "status":  "seeded",
            "indexed": indexed,
            "message": f"Successfully indexed {indexed} items!"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
