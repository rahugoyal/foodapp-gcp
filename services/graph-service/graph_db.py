import os
from neo4j import GraphDatabase
from datetime import datetime

URI      = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")
DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

driver = None

def get_driver():
    global driver
    if driver is None:
        driver = GraphDatabase.driver(URI, auth=(USERNAME, PASSWORD))
    return driver

def close_driver():
    global driver
    if driver:
        driver.close()
        driver = None

def create_constraints():
    d = get_driver()
    with d.session(database=DATABASE) as session:
        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (i:Item) REQUIRE i.item_id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (o:Order) REQUIRE o.order_id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Category) REQUIRE c.category_id IS UNIQUE",
        ]
        for c in constraints:
            session.run(c)
    print("✅ Neo4j constraints created")

def sync_order_to_graph(event: dict):
    d = get_driver()
    now = datetime.utcnow().isoformat()
    created_at = event.get("created_at", now)

    hour = datetime.fromisoformat(created_at).hour
    if 6 <= hour < 12:
        time_of_day = "morning"
    elif 12 <= hour < 16:
        time_of_day = "lunch"
    elif 16 <= hour < 20:
        time_of_day = "evening"
    else:
        time_of_day = "dinner"

    day_of_week = datetime.fromisoformat(created_at).strftime("%A")

    with d.session(database=DATABASE) as session:
        session.run("""
            MERGE (u:User {user_id: $user_id})
            ON CREATE SET u.created_at = $now
        """, user_id=event["user_id"], now=now)

        session.run("""
            MERGE (o:Order {order_id: $order_id})
            SET o.total_amount = $total,
                o.status       = $status,
                o.created_at   = $created_at,
                o.time_of_day  = $time_of_day,
                o.day_of_week  = $day_of_week,
                o.delivery_address = $delivery_address
        """,
            order_id=event["order_id"],
            total=event["total_amount"],
            status=event["status"],
            created_at=created_at,
            time_of_day=time_of_day,
            day_of_week=day_of_week,
            delivery_address=event.get("delivery_address", "")
        )

        session.run("""
            MATCH (u:User {user_id: $user_id})
            MATCH (o:Order {order_id: $order_id})
            MERGE (u)-[:PLACED {time_of_day: $time_of_day, day_of_week: $day_of_week, at: $created_at}]->(o)
        """,
            user_id=event["user_id"],
            order_id=event["order_id"],
            time_of_day=time_of_day,
            day_of_week=day_of_week,
            created_at=created_at
        )

        items = event.get("items", [])
        for item in items:
            session.run("""
                MERGE (c:Category {category_id: $category_id})
                ON CREATE SET c.name = $category_name
            """,
                category_id=item.get("category_id", "unknown"),
                category_name=item.get("category_name", "Unknown")
            )

            session.run("""
                MERGE (i:Item {item_id: $item_id})
                SET i.name = $name, i.price = $price, i.is_veg = $is_veg
            """,
                item_id=item["item_id"],
                name=item["name"],
                price=item["price"],
                is_veg=item.get("is_veg", True)
            )

            session.run("""
                MATCH (i:Item {item_id: $item_id})
                MATCH (c:Category {category_id: $category_id})
                MERGE (i)-[:BELONGS_TO]->(c)
            """,
                item_id=item["item_id"],
                category_id=item.get("category_id", "unknown")
            )

            session.run("""
                MATCH (o:Order {order_id: $order_id})
                MATCH (i:Item {item_id: $item_id})
                MERGE (o)-[:CONTAINS {quantity: $quantity, price_at_time: $price}]->(i)
            """,
                order_id=event["order_id"],
                item_id=item["item_id"],
                quantity=item.get("quantity", 1),
                price=item["price"]
            )

            session.run("""
                MATCH (u:User {user_id: $user_id})
                MATCH (i:Item {item_id: $item_id})
                MERGE (u)-[r:ORDERED]->(i)
                ON CREATE SET r.count = 1, r.first_ordered = $now, r.last_ordered = $now
                ON MATCH  SET r.count = r.count + 1, r.last_ordered = $now
            """,
                user_id=event["user_id"],
                item_id=item["item_id"],
                now=now
            )

        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                session.run("""
                    MATCH (a:Item {item_id: $id_a})
                    MATCH (b:Item {item_id: $id_b})
                    MERGE (a)-[r:PAIRS_WITH]-(b)
                    ON CREATE SET r.strength = 1
                    ON MATCH  SET r.strength = r.strength + 1
                """,
                    id_a=items[i]["item_id"],
                    id_b=items[j]["item_id"]
                )

        session.run("""
            MATCH (o:Order {order_id: $order_id})
            MERGE (s:OrderStatus {value: 'PLACED', order_id: $order_id})
            SET s.entered_at = $now
            MERGE (o)-[:HAD_STATUS]->(s)
        """, order_id=event["order_id"], now=now)

    print(f"✅ Synced order {event['order_id']} to graph")

def sync_status_transition(event: dict):
    d = get_driver()
    now = event.get("at", datetime.utcnow().isoformat())

    with d.session(database=DATABASE) as session:
        session.run("""
            MATCH (o:Order {order_id: $order_id})
            SET o.status = $to_status
        """, order_id=event["order_id"], to_status=event["to_status"])

        session.run("""
            MATCH (o:Order {order_id: $order_id})
            MATCH (prev:OrderStatus {value: $from_status, order_id: $order_id})
            SET prev.exited_at = $now
            MERGE (next:OrderStatus {value: $to_status, order_id: $order_id})
            SET next.entered_at   = $now,
                next.triggered_by = $triggered_by
            MERGE (prev)-[:TRANSITIONED_TO {at: $now, triggered_by: $triggered_by}]->(next)
            MERGE (o)-[:HAD_STATUS]->(next)
        """,
            order_id=event["order_id"],
            from_status=event["from_status"],
            to_status=event["to_status"],
            now=now,
            triggered_by=event.get("triggered_by", "system")
        )

    print(f"✅ Status transition synced")

def get_recommendations(user_id: str) -> list:
    d = get_driver()
    with d.session(database=DATABASE) as session:
        result = session.run("""
            MATCH (u:User {user_id: $user_id})-[:ORDERED]->(i:Item)
            WITH u, collect(i.item_id) AS already_ordered
            MATCH (u)-[:ORDERED]->(i:Item)<-[:ORDERED]-(other:User)
            WHERE other.user_id <> $user_id
            WITH u, other, already_ordered, count(i) AS shared_items
            ORDER BY shared_items DESC
            LIMIT 5
            MATCH (other)-[:ORDERED]->(rec:Item)
            WHERE NOT rec.item_id IN already_ordered
            RETURN rec.item_id AS item_id, rec.name AS name,
                   rec.price AS price, rec.is_veg AS is_veg,
                   count(other) AS recommended_by_count
            ORDER BY recommended_by_count DESC
            LIMIT 10
        """, user_id=user_id)
        return [dict(r) for r in result]

def get_pairs_for_item(item_id: str) -> list:
    d = get_driver()
    with d.session(database=DATABASE) as session:
        result = session.run("""
            MATCH (i:Item {item_id: $item_id})-[r:PAIRS_WITH]-(other:Item)
            RETURN other.item_id AS item_id, other.name AS name,
                   other.price AS price, r.strength AS pair_strength
            ORDER BY pair_strength DESC
            LIMIT 5
        """, item_id=item_id)
        return [dict(r) for r in result]

def get_order_trace(order_id: str) -> list:
    d = get_driver()
    with d.session(database=DATABASE) as session:
        result = session.run("""
            MATCH (o:Order {order_id: $order_id})-[:HAD_STATUS]->(s:OrderStatus)
            OPTIONAL MATCH (s)-[t:TRANSITIONED_TO]->(next:OrderStatus)
            RETURN s.value AS status, s.entered_at AS entered_at,
                   s.exited_at AS exited_at, s.duration_mins AS duration_mins,
                   s.triggered_by AS triggered_by, next.value AS next_status
            ORDER BY s.entered_at ASC
        """, order_id=order_id)
        return [dict(r) for r in result]

# ── TRENDING NOW (last 1 hour) ────────────────────────────
def get_trending_items() -> list:
    d = get_driver()
    from datetime import datetime, timedelta
    one_hour_ago = (datetime.utcnow() - timedelta(hours=1)).isoformat()

    with d.session(database=DATABASE) as session:
        result = session.run("""
            MATCH (o:Order)-[:CONTAINS]->(i:Item)
            WHERE o.created_at > $one_hour_ago
            RETURN i.item_id   AS item_id,
                   i.name      AS name,
                   i.price     AS price,
                   i.is_veg    AS is_veg,
                   count(o)    AS order_count
            ORDER BY order_count DESC
            LIMIT 5
        """, one_hour_ago=one_hour_ago)
        return [dict(r) for r in result]

# ── FLASH DEALS (most ordered last 1hr) ──────────────────
def get_flash_deals() -> list:
    d = get_driver()
    from datetime import datetime, timedelta
    one_hour_ago = (datetime.utcnow() - timedelta(hours=1)).isoformat()

    with d.session(database=DATABASE) as session:
        result = session.run("""
            MATCH (o:Order)-[c:CONTAINS]->(i:Item)
            WHERE o.created_at > $one_hour_ago
            RETURN i.item_id      AS item_id,
                   i.name         AS name,
                   i.price        AS price,
                   i.is_veg       AS is_veg,
                   sum(c.quantity) AS total_ordered
            ORDER BY total_ordered DESC
            LIMIT 3
        """, one_hour_ago=one_hour_ago)
        return [dict(r) for r in result]

# ── FULL CONTEXT BUNDLE ───────────────────────────────────
def get_user_context_bundle(user_id: str) -> dict:
    d = get_driver()
    from datetime import datetime, timedelta
    one_hour_ago  = (datetime.utcnow() - timedelta(hours=1)).isoformat()
    one_week_ago  = (datetime.utcnow() - timedelta(days=7)).isoformat()

    with d.session(database=DATABASE) as session:

        top_items = session.run("""
            MATCH (u:User {user_id: $user_id})-[r:ORDERED]->(i:Item)
            RETURN i.name AS name, i.is_veg AS is_veg,
                   r.count AS count
            ORDER BY r.count DESC
            LIMIT 5
        """, user_id=user_id)

        time_patterns = session.run("""
            MATCH (u:User {user_id: $user_id})-[:PLACED]->(o:Order)
            WITH o.time_of_day AS time_of_day,
                 o.day_of_week AS day_of_week,
                 count(o) AS order_count
            ORDER BY order_count DESC
            LIMIT 3
            RETURN time_of_day, day_of_week, order_count
        """, user_id=user_id)

        todays_result = session.run("""
            MATCH (u:User {user_id: $user_id})-[:PLACED]->(o:Order)
            WHERE o.created_at > $one_hour_ago
            RETURN count(o) AS count
        """, user_id=user_id, one_hour_ago=one_hour_ago)
        todays_record = todays_result.single()
        todays_orders = todays_record["count"] if todays_record else 0

        trending = session.run("""
            MATCH (o:Order)-[:CONTAINS]->(i:Item)
            WHERE o.created_at > $one_hour_ago
            WITH i.name AS name, count(o) AS count
            ORDER BY count DESC
            LIMIT 3
            RETURN name, count
        """, one_hour_ago=one_hour_ago)

        weekly = session.run("""
            MATCH (u:User {user_id: $user_id})-[:PLACED]->(o:Order)
            WHERE o.created_at > $one_week_ago
            WITH o.day_of_week AS day,
                 collect(DISTINCT o.time_of_day) AS times,
                 count(o) AS cnt
            ORDER BY cnt DESC
            LIMIT 3
            RETURN day, times
        """, user_id=user_id, one_week_ago=one_week_ago)

        return {
            "top_items":     [dict(r) for r in top_items],
            "time_patterns": [dict(r) for r in time_patterns],
            "todays_orders": todays_orders,
            "trending":      [dict(r) for r in trending],
            "weekly":        [dict(r) for r in weekly]
        }
