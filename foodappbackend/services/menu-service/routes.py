from pathlib import Path
import sys

SERVICE_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVICE_DIR.parent.parent
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(1, str(ROOT_DIR))

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from uuid import UUID

from database import get_db
from models import MenuCategory, MenuItem, Restaurant
from schemas import AddItemRequest, UpdateItemRequest

router = APIRouter()


def get_cached_categories():
    try:
        from shared.utils.redis_client import get_cached_menu_categories
        return get_cached_menu_categories()
    except Exception as e:
        print(f"Redis warning: {e}")
        return None

def set_cached_categories(data):
    try:
        from shared.utils.redis_client import cache_menu_categories
        cache_menu_categories(data)
    except Exception as e:
        print(f"Redis warning: {e}")

def get_cached_items(category_id):
    try:
        from shared.utils.redis_client import get_cached_menu_items
        return get_cached_menu_items(category_id)
    except Exception as e:
        print(f"Redis warning: {e}")
        return None

def set_cached_items(category_id, data):
    try:
        from shared.utils.redis_client import cache_menu_items
        cache_menu_items(category_id, data)
    except Exception as e:
        print(f"Redis warning: {e}")

def clear_cache():
    try:
        from shared.utils.redis_client import invalidate_menu_cache
        invalidate_menu_cache()
    except Exception as e:
        print(f"Redis warning: {e}")


@router.get("/menu/categories")
def get_categories(db: Session = Depends(get_db)):
    cached = get_cached_categories()
    if cached:
        return {"source": "cache", "categories": cached}

    categories = db.query(MenuCategory)        .filter(MenuCategory.is_active == True)        .order_by(MenuCategory.display_order)        .all()

    data = [
        {
            "category_id":   str(c.category_id),
            "name":          c.name,
            "description":   c.description,
            "image_url":     c.image_url,
            "is_active":     c.is_active,
            "display_order": c.display_order
        }
        for c in categories
    ]

    set_cached_categories(data)
    return {"source": "database", "categories": data}


@router.get("/menu/items/{category_id}")
def get_items_by_category(category_id: UUID, db: Session = Depends(get_db)):
    cached = get_cached_items(str(category_id))
    if cached:
        return {"source": "cache", "items": cached}

    items = db.query(MenuItem)        .filter(
            MenuItem.category_id  == category_id,
            MenuItem.is_available == True
        ).all()

    if not items:
        raise HTTPException(status_code=404, detail="No items found for this category")

    data = [
        {
            "item_id":      str(i.item_id),
            "category_id":  str(i.category_id),
            "name":         i.name,
            "description":  i.description,
            "price":        i.price,
            "image_url":    i.image_url,
            "is_veg":       i.is_veg,
            "is_available": i.is_available,
            "rating":       i.rating,
            "prep_time":    i.prep_time
        }
        for i in items
    ]

    set_cached_items(str(category_id), data)
    return {"source": "database", "items": data}


@router.get("/menu/search")
def search_items(q: str = Query(..., min_length=1, max_length=100), db: Session = Depends(get_db)):
    items = db.query(MenuItem).filter(
            MenuItem.name.ilike(f"%{q}%"),
            MenuItem.is_available == True
        ).limit(50).all()

    return {
        "query": q,
        "count": len(items),
        "items": [
            {
                "item_id":     str(i.item_id),
                "name":        i.name,
                "description": i.description,
                "price":       i.price,
                "is_veg":      i.is_veg,
                "rating":      i.rating,
                "prep_time":   i.prep_time
            }
            for i in items
        ]
    }


@router.get("/menu/item/{item_id}")
def get_item(item_id: UUID, db: Session = Depends(get_db)):
    item = db.query(MenuItem).filter(MenuItem.item_id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return {
        "item_id":      str(item.item_id),
        "category_id":  str(item.category_id),
        "name":         item.name,
        "description":  item.description,
        "price":        item.price,
        "image_url":    item.image_url,
        "is_veg":       item.is_veg,
        "is_available": item.is_available,
        "rating":       item.rating,
        "prep_time":    item.prep_time
    }


@router.post("/menu/admin/item")
def add_item(request: AddItemRequest, db: Session = Depends(get_db)):
    category = db.query(MenuCategory).filter(
        MenuCategory.category_id == request.category_id
    ).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    new_item = MenuItem(
        category_id = request.category_id,
        name        = request.name,
        description = request.description,
        price       = request.price,
        image_url   = request.image_url,
        is_veg      = request.is_veg,
        prep_time   = request.prep_time
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    clear_cache()
    return {
        "message": f"Item {new_item.name} added!",
        "item_id": str(new_item.item_id),
        "success": True
    }


@router.put("/menu/admin/item/{item_id}")
def update_item(item_id: UUID, request: UpdateItemRequest, db: Session = Depends(get_db)):
    item = db.query(MenuItem).filter(MenuItem.item_id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    if request.name         is not None: item.name         = request.name
    if request.description  is not None: item.description  = request.description
    if request.price        is not None: item.price        = request.price
    if request.is_veg       is not None: item.is_veg       = request.is_veg
    if request.is_available is not None: item.is_available = request.is_available
    if request.prep_time    is not None: item.prep_time    = request.prep_time

    db.commit()
    db.refresh(item)
    clear_cache()
    return {"message": f"Item {item.name} updated!", "success": True}


# ─── Restaurant Discovery Endpoints ──────────────────────────────

@router.get("/menu/restaurants")
def list_restaurants(
    q: str | None = Query(None, max_length=100),
    cuisine: str | None = Query(None, max_length=80),
    veg_only: bool = Query(False),
    min_rating: float = Query(0.0, ge=0.0, le=5.0),
    db: Session = Depends(get_db),
):
    query = db.query(Restaurant).filter(Restaurant.is_open == True)
    if q:
        query = query.filter(
            (Restaurant.name.ilike(f"%{q}%")) | (Restaurant.cuisine.ilike(f"%{q}%"))
        )
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if veg_only:
        query = query.filter(Restaurant.is_veg_only == True)
    if min_rating > 0:
        query = query.filter(Restaurant.rating >= min_rating)

    restaurants = query.order_by(Restaurant.rating.desc()).all()
    return {
        "count": len(restaurants),
        "restaurants": [
            {
                "restaurant_id": r.restaurant_id,
                "name":          r.name,
                "cuisine":       r.cuisine,
                "description":   r.description,
                "rating":        r.rating,
                "delivery_time": r.delivery_time,
                "is_veg_only":   r.is_veg_only,
                "is_open":       r.is_open,
                "address":       r.address,
                "image_url":     r.image_url,
            }
            for r in restaurants
        ],
    }


@router.get("/menu/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: str, db: Session = Depends(get_db)):
    r = db.query(Restaurant).filter(Restaurant.restaurant_id == restaurant_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return {
        "restaurant_id": r.restaurant_id,
        "name":          r.name,
        "cuisine":       r.cuisine,
        "description":   r.description,
        "rating":        r.rating,
        "delivery_time": r.delivery_time,
        "is_veg_only":   r.is_veg_only,
        "is_open":       r.is_open,
        "address":       r.address,
        "image_url":     r.image_url,
    }


@router.get("/menu/restaurants/{restaurant_id}/items")
def get_restaurant_items(restaurant_id: str, db: Session = Depends(get_db)):
    r = db.query(Restaurant).filter(Restaurant.restaurant_id == restaurant_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    items = db.query(MenuItem).filter(
        MenuItem.restaurant_id == restaurant_id,
        MenuItem.is_available == True,
    ).all()
    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": r.name,
        "count": len(items),
        "items": [
            {
                "item_id":       str(i.item_id),
                "category_id":   str(i.category_id),
                "restaurant_id": i.restaurant_id,
                "name":          i.name,
                "description":   i.description,
                "price":         i.price,
                "image_url":     i.image_url,
                "is_veg":        i.is_veg,
                "is_available":  i.is_available,
                "rating":        i.rating,
                "prep_time":     i.prep_time,
            }
            for i in items
        ],
    }
