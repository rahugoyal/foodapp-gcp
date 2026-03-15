import asyncio
import os
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from copilot import CopilotClient, PermissionHandler
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="AI Service - Food App")

GRAPH_SERVICE_URL = os.getenv(
    "GRAPH_SERVICE_URL",
    "https://graph-service-r2kti67b4a-el.a.run.app"
)

# ── Request Models ─────────────────────────────────────────

class SupportRequest(BaseModel):
    order_id : str
    user_id  : str
    question : str

class RecommendRequest(BaseModel):
    user_id : str
    budget  : float = 500.0

class AnalyzeRequest(BaseModel):
    user_id : str

# ── Copilot Helper ─────────────────────────────────────────

# Change ask_copilot function timeout
async def ask_copilot(prompt: str) -> str:
    client  = CopilotClient()
    await client.start()

    session = await client.create_session({
        "model": "gpt-4.1",
        "on_permission_request": PermissionHandler.approve_all
    })

    result = {"response": ""}
    done   = asyncio.Event()

    def on_event(event):
        if event.type.value == "assistant.message":
            result["response"] = event.data.content
        elif event.type.value == "session.idle":
            done.set()

    session.on(on_event)
    await session.send({"prompt": prompt})

    # ← Change timeout to 30 seconds
    try:
        await asyncio.wait_for(done.wait(), timeout=30.0)
    except asyncio.TimeoutError:
        result["response"] = "Sorry, I'm taking too long. Please try again!"

    await session.disconnect()
    await client.stop()

    return result["response"]

# ── Graph Helpers ──────────────────────────────────────────

async def get_order_trace(order_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{GRAPH_SERVICE_URL}/graph/trace/{order_id}"
        )
        return r.json() if r.status_code == 200 else {}

async def get_user_context(user_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{GRAPH_SERVICE_URL}/graph/context/{user_id}"
        )
        return r.json() if r.status_code == 200 else {}

async def get_recommendations(user_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{GRAPH_SERVICE_URL}/graph/recommend/{user_id}"
        )
        return r.json() if r.status_code == 200 else {}

# ── Endpoints ──────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-service"}


@app.post("/ai/support")
async def support(request: SupportRequest):
    """
    Customer asks about their order
    Copilot answers with full context
    """
    try:
        # Get order trace from graph
        trace   = await get_order_trace(request.order_id)
        context = await get_user_context(request.user_id)

        # Build intelligent prompt
        prompt = f"""
        You are a helpful food delivery support agent.
        Be empathetic, brief and solution-focused.
        Always end with a positive note.
        
        ORDER TRACE:
        {trace}
        
        USER CONTEXT:
        - Top items: {context.get('context', {}).get('top_items', [])}
        - Order pattern: {context.get('context', {}).get('time_patterns', [])}
        
        CUSTOMER QUESTION:
        {request.question}
        
        Reply in 2-3 sentences max.
        If order is delayed, acknowledge and apologize.
        If order is on time, reassure the customer.
        """

        response = await ask_copilot(prompt)
        return {
            "order_id": request.order_id,
            "answer":   response,
            "source":   "copilot"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ai/recommend")
async def recommend(request: RecommendRequest):
    """
    Personalized menu recommendations with budget
    """
    try:
        context = await get_user_context(request.user_id)
        recs    = await get_recommendations(request.user_id)

        top_items = context.get('context', {}).get('top_items', [])
        rec_items = recs.get('recommended_items', [])

        prompt = f"""
        You are a friendly food recommendation assistant.
        
        USER PROFILE:
        - Favourite items: {top_items}
        - Budget: ₹{request.budget}
        
        ITEMS OTHERS ORDERED:
        {rec_items}
        
        Suggest 3 items within budget ₹{request.budget}.
        Be specific with item names and prices.
        Use emojis. Max 3 sentences.
        """

        response = await ask_copilot(prompt)
        return {
            "user_id":  request.user_id,
            "answer":   response,
            "source":   "copilot"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ai/analyze")
async def analyze(request: AnalyzeRequest):
    """
    Analyze user's order patterns and give insights
    """
    try:
        context = await get_user_context(request.user_id)
        ctx     = context.get('context', {})

        prompt = f"""
        You are a food ordering analyst.
        Analyze this user's ordering patterns and give
        3 interesting insights.
        
        DATA:
        - Top items: {ctx.get('top_items', [])}
        - Order times: {ctx.get('time_patterns', [])}
        - Weekly pattern: {ctx.get('weekly', [])}
        - Today's orders: {ctx.get('todays_orders', 0)}
        
        Give 3 short insights with emojis.
        Be fun and engaging!
        """

        response = await ask_copilot(prompt)
        return {
            "user_id": request.user_id,
            "insights": response,
            "source":   "copilot"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
