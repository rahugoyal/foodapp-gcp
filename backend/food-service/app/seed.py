"""Seed database with sample food data."""

from sqlalchemy.orm import Session
from app.models import Category, FoodItem


def seed_data(db: Session) -> None:
    if db.query(Category).count() > 0:
        return

    categories = [
        Category(
            name="Pizza",
            description="Delicious handcrafted pizzas",
            image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=400",
        ),
        Category(
            name="Burger",
            description="Juicy burgers with fresh ingredients",
            image_url="https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=400",
        ),
        Category(
            name="Ice Cream",
            description="Cool and creamy ice cream treats",
            image_url="https://images.unsplash.com/photo-1497034825429-c343d7c6a68f?w=400",
        ),
        Category(
            name="Cold Drinks",
            description="Refreshing cold beverages",
            image_url="https://images.unsplash.com/photo-1461023058943-07fcbe16d735?w=400",
        ),
        Category(
            name="Biryani",
            description="Aromatic and flavorful biryanis",
            image_url="https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=400",
        ),
        Category(
            name="Chinese",
            description="Popular Indo-Chinese dishes",
            image_url="https://images.unsplash.com/photo-1585032226651-759b368d7246?w=400",
        ),
    ]
    db.add_all(categories)
    db.commit()

    food_items = [
        # Pizza
        FoodItem(
            name="Margherita Pizza",
            description="Classic cheese pizza with fresh basil and tomato sauce",
            price=249.0,
            category_id=1,
            is_veg=True,
            rating=4.5,
            image_url="https://images.unsplash.com/photo-1574071318508-1cdbab80d002?w=400",
        ),
        FoodItem(
            name="Pepperoni Pizza",
            description="Loaded with spicy pepperoni and mozzarella",
            price=349.0,
            category_id=1,
            is_veg=False,
            rating=4.7,
            image_url="https://images.unsplash.com/photo-1628840042765-356cda07504e?w=400",
        ),
        FoodItem(
            name="BBQ Chicken Pizza",
            description="Smoky BBQ sauce with grilled chicken",
            price=399.0,
            category_id=1,
            is_veg=False,
            rating=4.6,
            image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=400",
        ),
        FoodItem(
            name="Veggie Supreme Pizza",
            description="Loaded with fresh vegetables and cheese",
            price=299.0,
            category_id=1,
            is_veg=True,
            rating=4.3,
            image_url="https://images.unsplash.com/photo-1571407970349-bc81e7e96d47?w=400",
        ),
        # Burger
        FoodItem(
            name="Classic Chicken Burger",
            description="Crispy chicken patty with lettuce and mayo",
            price=179.0,
            category_id=2,
            is_veg=False,
            rating=4.4,
            image_url="https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=400",
        ),
        FoodItem(
            name="Veggie Burger",
            description="Plant-based patty with fresh vegetables",
            price=149.0,
            category_id=2,
            is_veg=True,
            rating=4.2,
            image_url="https://images.unsplash.com/photo-1585238342024-78d387f4a707?w=400",
        ),
        FoodItem(
            name="Double Cheese Burger",
            description="Double patty with extra cheese",
            price=249.0,
            category_id=2,
            is_veg=False,
            rating=4.6,
            image_url="https://images.unsplash.com/photo-1553979459-d2229ba7433b?w=400",
        ),
        FoodItem(
            name="Spicy Paneer Burger",
            description="Spicy paneer patty with jalapenos",
            price=169.0,
            category_id=2,
            is_veg=True,
            rating=4.3,
            image_url="https://images.unsplash.com/photo-1572802419224-296b0aeee0d9?w=400",
        ),
        # Ice Cream
        FoodItem(
            name="Chocolate Sundae",
            description="Rich chocolate ice cream with fudge sauce",
            price=129.0,
            category_id=3,
            is_veg=True,
            rating=4.5,
            image_url="https://images.unsplash.com/photo-1497034825429-c343d7c6a68f?w=400",
        ),
        FoodItem(
            name="Mango Delight",
            description="Fresh mango ice cream with mango chunks",
            price=149.0,
            category_id=3,
            is_veg=True,
            rating=4.7,
            image_url="https://images.unsplash.com/photo-1501443762994-82bd5dace89a?w=400",
        ),
        FoodItem(
            name="Vanilla Shake",
            description="Creamy vanilla milkshake",
            price=99.0,
            category_id=3,
            is_veg=True,
            rating=4.1,
            image_url="https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=400",
        ),
        FoodItem(
            name="Butterscotch Scoop",
            description="Butterscotch ice cream with crunchy bits",
            price=89.0,
            category_id=3,
            is_veg=True,
            rating=4.4,
            image_url="https://images.unsplash.com/photo-1560008581-09826d1de69e?w=400",
        ),
        # Cold Drinks
        FoodItem(
            name="Fresh Lime Soda",
            description="Refreshing lime soda with mint",
            price=59.0,
            category_id=4,
            is_veg=True,
            rating=4.2,
            image_url="https://images.unsplash.com/photo-1513558161293-cdaf765ed514?w=400",
        ),
        FoodItem(
            name="Mango Lassi",
            description="Traditional mango yogurt drink",
            price=79.0,
            category_id=4,
            is_veg=True,
            rating=4.6,
            image_url="https://images.unsplash.com/photo-1527661591475-527312dd65f5?w=400",
        ),
        FoodItem(
            name="Cold Coffee",
            description="Iced coffee with cream",
            price=99.0,
            category_id=4,
            is_veg=True,
            rating=4.3,
            image_url="https://images.unsplash.com/photo-1461023058943-07fcbe16d735?w=400",
        ),
        FoodItem(
            name="Fresh Orange Juice",
            description="Freshly squeezed orange juice",
            price=89.0,
            category_id=4,
            is_veg=True,
            rating=4.5,
            image_url="https://images.unsplash.com/photo-1534353473418-4cfa6c56fd38?w=400",
        ),
        # Biryani
        FoodItem(
            name="Chicken Biryani",
            description="Fragrant basmati rice with tender chicken",
            price=299.0,
            category_id=5,
            is_veg=False,
            rating=4.8,
            image_url="https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=400",
        ),
        FoodItem(
            name="Veg Biryani",
            description="Aromatic rice with mixed vegetables",
            price=199.0,
            category_id=5,
            is_veg=True,
            rating=4.3,
            image_url="https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=400",
        ),
        FoodItem(
            name="Mutton Biryani",
            description="Rich and flavorful mutton biryani",
            price=399.0,
            category_id=5,
            is_veg=False,
            rating=4.7,
            image_url="https://images.unsplash.com/photo-1642821373181-696a54913e93?w=400",
        ),
        FoodItem(
            name="Egg Biryani",
            description="Spiced rice with boiled eggs",
            price=229.0,
            category_id=5,
            is_veg=False,
            rating=4.2,
            image_url="https://images.unsplash.com/photo-1631515243349-e0cb75fb8d3a?w=400",
        ),
        # Chinese
        FoodItem(
            name="Veg Manchurian",
            description="Crispy vegetable balls in spicy sauce",
            price=179.0,
            category_id=6,
            is_veg=True,
            rating=4.4,
            image_url="https://images.unsplash.com/photo-1585032226651-759b368d7246?w=400",
        ),
        FoodItem(
            name="Chicken Fried Rice",
            description="Wok-fried rice with chicken and vegetables",
            price=199.0,
            category_id=6,
            is_veg=False,
            rating=4.3,
            image_url="https://images.unsplash.com/photo-1603133872878-684f208fb84b?w=400",
        ),
        FoodItem(
            name="Hakka Noodles",
            description="Stir-fried noodles with vegetables",
            price=159.0,
            category_id=6,
            is_veg=True,
            rating=4.2,
            image_url="https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=400",
        ),
        FoodItem(
            name="Chilli Chicken",
            description="Spicy Indo-Chinese chilli chicken",
            price=229.0,
            category_id=6,
            is_veg=False,
            rating=4.6,
            image_url="https://images.unsplash.com/photo-1525755662778-989d0524087e?w=400",
        ),
    ]
    db.add_all(food_items)
    db.commit()
