import os
from fastapi import FastAPI, HTTPException
from contextlib import asynccontextmanager
from graph_db import (
    create_constraints, close_driver,
    sync_order_to_graph, sync_status_transition,
    get_recommendations, get_pairs_for_item, get_order_trace
)
from models import OrderEvent, StatusTransitionEvent

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_constraints()
    yield
    close_driver()

app = FastAPI(title="Graph Service", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok", "service": "graph-service"}

@app.post("/graph/sync-order")
def sync_order(event: OrderEvent):
    try:
        sync_order_to_graph(event.model_dump())
        return {"status": "synced", "order_id": event.order_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/graph/sync-status")
def sync_status(event: StatusTransitionEvent):
    try:
        sync_status_transition(event.model_dump())
        return {"status": "synced", "order_id": event.order_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/graph/recommend/{user_id}")
def recommend(user_id: str):
    items = get_recommendations(user_id)
    return {
        "user_id": user_id,
        "recommended_items": items,
        "reason": "Users with similar order history also ordered these"
    }

@app.get("/graph/pairs/{item_id}")
def pairs(item_id: str):
    items = get_pairs_for_item(item_id)
    return {"item_id": item_id, "pairs_well_with": items}

@app.get("/graph/trace/{order_id}")
def trace(order_id: str):
    steps = get_order_trace(order_id)
    if not steps:
        raise HTTPException(status_code=404, detail="Order not found in graph")
    return {"order_id": order_id, "trace": steps}

from graph_db import get_trending_items, get_flash_deals, get_user_context_bundle

@app.get("/graph/trending")
def trending():
    try:
        items = get_trending_items()
        return {"trending_items": items, "window": "last_1_hour"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/graph/flash-deals")
def flash_deals():
    try:
        items = get_flash_deals()
        return {"flash_deals": items, "window": "last_1_hour"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/graph/context/{user_id}")
def user_context_bundle(user_id: str):
    try:
        context = get_user_context_bundle(user_id)
        return {"user_id": user_id, "context": context}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
