from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from shared.database import engine, get_db, Base
from shared.auth import get_current_user
from shared.schemas import CategoryResponse, FoodItemResponse, FoodItemCreate
from app.models import Category, FoodItem
from app.seed import seed_data

app = FastAPI(title="FoodieApp Food Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    try:
        seed_data(db)
    finally:
        db.close()


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "food-service"}


@app.get("/food/categories", response_model=List[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    return db.query(Category).all()


@app.get("/food/categories/{category_id}", response_model=CategoryResponse)
def get_category(category_id: int, db: Session = Depends(get_db)):
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return category


@app.get("/food/items", response_model=List[FoodItemResponse])
def get_food_items(
    category_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    is_veg: Optional[bool] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(FoodItem).filter(FoodItem.is_available.is_(True))

    if category_id:
        query = query.filter(FoodItem.category_id == category_id)
    if search:
        query = query.filter(FoodItem.name.ilike(f"%{search}%"))
    if is_veg is not None:
        query = query.filter(FoodItem.is_veg == is_veg)
    if min_price is not None:
        query = query.filter(FoodItem.price >= min_price)
    if max_price is not None:
        query = query.filter(FoodItem.price <= max_price)

    items = query.all()
    result = []
    for item in items:
        r = FoodItemResponse(
            id=item.id,
            name=item.name,
            description=item.description,
            price=item.price,
            image_url=item.image_url,
            category_id=item.category_id,
            category_name=item.category.name if item.category else None,
            is_available=item.is_available,
            is_veg=item.is_veg,
            rating=item.rating,
        )
        result.append(r)
    return result


@app.get("/food/items/{item_id}", response_model=FoodItemResponse)
def get_food_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(FoodItem).filter(FoodItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found")
    return FoodItemResponse(
        id=item.id,
        name=item.name,
        description=item.description,
        price=item.price,
        image_url=item.image_url,
        category_id=item.category_id,
        category_name=item.category.name if item.category else None,
        is_available=item.is_available,
        is_veg=item.is_veg,
        rating=item.rating,
    )


@app.post("/food/items", response_model=FoodItemResponse, status_code=status.HTTP_201_CREATED)
def create_food_item(
    request: FoodItemCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    category = db.query(Category).filter(Category.id == request.category_id).first()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    item = FoodItem(
        name=request.name,
        description=request.description,
        price=request.price,
        image_url=request.image_url,
        category_id=request.category_id,
        is_veg=request.is_veg,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    return FoodItemResponse(
        id=item.id,
        name=item.name,
        description=item.description,
        price=item.price,
        image_url=item.image_url,
        category_id=item.category_id,
        category_name=category.name,
        is_available=item.is_available,
        is_veg=item.is_veg,
        rating=item.rating,
    )
