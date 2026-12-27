import os
import uuid
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from pydantic import BaseModel, SecretStr

load_dotenv(override=True)

app = FastAPI(title="FoodApp Remote Restaurant Agent", version="1.0.0")

# Mock live kitchen status (later replaced by real Restaurant Partner DB / POS API)
KITCHEN_DATA: dict[str, dict[str, Any]] = {
    "biryani": {
        "in_stock": True,
        "prep_time_mins": 32,
        "status": "HIGH_DEMAND",
        "note": "Dum pot batch finishing in 12 mins; slight 7-min delay.",
    },
    "mutton": {
        "in_stock": False,
        "prep_time_mins": None,
        "status": "OUT_OF_STOCK",
        "note": "Sold out for this slot. Next batch at 8:00 PM.",
    },
    "butter chicken": {
        "in_stock": True,
        "prep_time_mins": 22,
        "status": "NORMAL",
        "note": "Kitchen operating normally.",
    },
    "paneer": {
        "in_stock": True,
        "prep_time_mins": 18,
        "status": "NORMAL",
        "note": "Fresh batch ready.",
    },
    "dosa": {
        "in_stock": True,
        "prep_time_mins": 15,
        "status": "FAST",
        "note": "Tawa station is clear; ready quickly.",
    },
    "pizza": {
        "in_stock": True,
        "prep_time_mins": 28,
        "status": "BUSY",
        "note": "Wood-fired oven queue has 4 orders ahead.",
    },
}


# ── Internal kitchen tool (only this remote agent owns it!) ──
@tool
def check_kitchen_status(dish_name: str) -> dict[str, Any]:
    """Check live stock, prep time, and delay note for a dish in the partner kitchen."""
    q = dish_name.lower()
    for keyword, info in KITCHEN_DATA.items():
        if keyword in q:
            return {"matched_item": keyword, **info}
    return {
        "matched_item": None,
        "in_stock": True,
        "prep_time_mins": 20,
        "status": "NORMAL",
        "note": "Kitchen is open with standard 20-minute preparation time.",
    }


# ── Remote agent's own LLM (fast 20b model) ──
_restaurant_llm = ChatGroq(
    api_key=SecretStr(os.getenv("GROQ_API_KEY", "")),
    model=os.getenv("GROQ_FAST_MODEL", "openai/gpt-oss-20b"),
    temperature=0.0,
)

_restaurant_agent = create_agent(
    model=_restaurant_llm,
    tools=[check_kitchen_status],
    system_prompt=(
        "You are FoodApp's remote Restaurant Kitchen Agent. "
        "Always call check_kitchen_status for any dish mentioned. "
        "Reply in 1-2 factual sentences with stock status, prep time, and any delay note."
    ),
    name="remote_restaurant_agent",
)


# ── A2A JSON-RPC Request Schema ──
class A2ARequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str
    method: str
    params: dict[str, Any]


# ── 1. Discovery Endpoint: A2A Agent Card ──
@app.get("/.well-known/agent.json")
def agent_card() -> dict[str, Any]:
    return {
        "name": "FoodApp Restaurant Kitchen Agent",
        "description": (
            "Remote partner kitchen agent. Checks live dish stock, "
            "current oven/station load, and real-time preparation delays."
        ),
        "version": "1.0.0",
        "protocol": "a2a-jsonrpc-2.0",
        "skills": [
            {
                "id": "kitchen_status",
                "description": "Check live stock, prep time, and kitchen delay for any dish.",
            }
        ],
        "endpoint": "/a2a",
    }


# ── 2. A2A Task Execution Endpoint ──
@app.post("/a2a")
async def handle_a2a_task(
    req: A2ARequest,
    x_request_id: str | None = Header(None),
) -> dict[str, Any]:
    if req.method != "tasks/send":
        raise HTTPException(status_code=400, detail=f"Unsupported A2A method: {req.method}")

    task_id = req.params.get("id") or f"task-{uuid.uuid4().hex[:8]}"
    parts = req.params.get("message", {}).get("parts", [])
    user_text = " ".join(p.get("text", "") for p in parts if p.get("type") == "text").strip()

    if not user_text:
        raise HTTPException(status_code=400, detail="A2A message text is empty")

    print(f"[RESTAURANT_AGENT] trace_id={x_request_id or '-'} task_id={task_id} query={user_text!r}")

    res = await _restaurant_agent.ainvoke(
        {"messages": [{"role": "user", "content": user_text}]}
    )
    answer = str(res["messages"][-1].content).strip()

    return {
        "jsonrpc": "2.0",
        "id": req.id,
        "result": {
            "id": task_id,
            "status": {
                "state": "completed",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            "message": {
                "role": "agent",
                "parts": [{"type": "text", "text": answer}],
            },
            "metadata": {"agent": "remote_restaurant_agent"},
        },
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "restaurant-agent"}