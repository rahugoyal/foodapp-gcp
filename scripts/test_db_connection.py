import os
from dotenv import load_dotenv
import psycopg2

load_dotenv()

def test_connection():
    print("Testing PostgreSQL connection...")

    try:
        # Connect to database
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            sslmode="require"
        )

        cursor = conn.cursor()

        # Test 1: Check connection
        cursor.execute("SELECT version();")
        version = cursor.fetchone()
        print(f"✅ Connected! PostgreSQL version: {version[0][:50]}")

        # Test 2: Count tables
        cursor.execute("""
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'public'
        """)
        table_count = cursor.fetchone()[0]
        print(f"✅ Tables found: {table_count}")

        # Test 3: Read menu items
        cursor.execute("""
            SELECT m.name, m.price, c.name as category
            FROM menu_items m
            JOIN menu_categories c
              ON m.category_id = c.category_id
            ORDER BY m.price
        """)
        items = cursor.fetchall()
        print(f"✅ Menu items found: {len(items)}")
        print("\n--- Menu ---")
        for item in items:
            veg = "🟢" if True else "🔴"
            print(f"  {item[2]:10} | {item[0]:25} | ₹{item[1]}")

        cursor.close()
        conn.close()
        print("\n✅ Database Phase 2 Complete!")

    except Exception as e:
        print(f"❌ Connection failed: {e}")

if __name__ == "__main__":
    test_connection()
