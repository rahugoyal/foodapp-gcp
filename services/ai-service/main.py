import asyncio
import os
import httpx
import time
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

GITHUB_TOKEN = os.getenv(
    "GITHUB_COPILOT_TOKEN",
    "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"
)

class SupportRequest(BaseModel):
    order_id : str
    user_id  : str
    question : str

class RecommendRequest(BaseModel):
    user_id : str
    budget  : float = 500.0

class AnalyzeRequest(BaseModel):
    user_id : str

async def ask_copilot(prompt: str) -> str:
    start = time.time()

    # Set all possible token env vars
    os.environ["COPILOT_GITHUB_TOKEN"]    = GITHUB_TOKEN
    os.environ["COPILOT_SDK_AUTH_TOKEN"]  = GITHUB_TOKEN
    os.environ["GH_TOKEN"]                = GITHUB_TOKEN
    os.environ["GITHUB_TOKEN"]            = GITHUB_TOKEN

    client = CopilotClient({
        "cli_path":           "/usr/local/bin/copilot",
        "use_logged_in_user": True,
        "env": {
            **dict(os.environ),
            "COPILOT_GITHUB_TOKEN":   GITHUB_TOKEN,
            "COPILOT_SDK_AUTH_TOKEN": GITHUB_TOKEN,
            "GH_TOKEN":               GITHUB_TOKEN,
            "GITHUB_TOKEN":           GITHUB_TOKEN,
            "HOME":                   "/root"
        }
    })
    await client.start()
    print(f"⏱️ Client started: {time.time() - start:.1f}s")

    session = await client.create_session({
        "model": "gpt-4o",
        "on_permission_request": PermissionHandler.approve_all,
        "provider": {
            "type": "github-copilot",
            "bearer_token": GITHUB_TOKEN,
            "base_url": "https://api.githubcopilot.com"
        }
    })
    print(f"⏱️ Session created: {time.time() - start:.1f}s")

    result = {"response": ""}
    done   = asyncio.Event()

    def on_event(event):
        print(f"⏱️ Event: {event.type.value} at {time.time() - start:.1f}s")
        if event.type.value == "assistant.message":
            result["response"] = event.data.content
        elif event.type.value == "session.error":
            error_type = getattr(event.data, 'error_type', 'unknown')
            message    = getattr(event.data, 'message', 'unknown')
            status     = getattr(event.data, 'status_code', 'unknown')
            print(f"❌ error_type={error_type} message={message} status={status}")
            result["response"] = f"Error: {error_type} - {message}"
            done.set()
        elif event.type.value == "session.idle":
            done.set()

    session.on(on_event)
    await session.send({"prompt": prompt})
    print(f"⏱️ Prompt sent: {time.time() - start:.1f}s")

    try:
        await asyncio.wait_for(done.wait(), timeout=110.0)
        print(f"⏱️ Done at: {time.time() - start:.1f}s")
    except asyncio.TimeoutError:
        print(f"⏱️ TIMEOUT at: {time.time() - start:.1f}s")
        result["response"] = "I'm processing your request. Please ask again in a moment! 🙏"

    await session.disconnect()
    await client.stop()

    return result["response"]

async def get_order_trace(order_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{GRAPH_SERVICE_URL}/graph/trace/{order_id}")
        return r.json() if r.status_code == 200 else {}

async def get_user_context(user_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{GRAPH_SERVICE_URL}/graph/context/{user_id}")
        return r.json() if r.status_code == 200 else {}

async def get_recommendations(user_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{GRAPH_SERVICE_URL}/graph/recommend/{user_id}")
        return r.json() if r.status_code == 200 else {}

@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-service"}

@app.post("/ai/support")
async def support(request: SupportRequest):
    try:
        trace   = await get_order_trace(request.order_id)
        context = await get_user_context(request.user_id)

        prompt = f"""
        You are a helpful food delivery support agent.
        Be empathetic, brief and solution-focused.
        Always end with a positive note.
        
        ORDER TRACE: {trace}
        USER CONTEXT:
        - Top items: {context.get('context', {}).get('top_items', [])}
        - Order pattern: {context.get('context', {}).get('time_patterns', [])}
        
        CUSTOMER QUESTION: {request.question}
        
        Reply in 2-3 sentences max.
        """

        response = await ask_copilot(prompt)
        return {"order_id": request.order_id, "answer": response, "source": "copilot"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ai/recommend")
async def recommend(request: RecommendRequest):
    try:
        context = await get_user_context(request.user_id)
        recs    = await get_recommendations(request.user_id)

        prompt = f"""
        You are a friendly food recommendation assistant.
        USER PROFILE: {context.get('context', {}).get('top_items', [])}
        Budget: ₹{request.budget}
        OTHERS ORDERED: {recs.get('recommended_items', [])}
        Suggest 3 items within budget. Use emojis. Max 3 sentences.
        """

        response = await ask_copilot(prompt)
        return {"user_id": request.user_id, "answer": response, "source": "copilot"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ai/analyze")
async def analyze(request: AnalyzeRequest):
    try:
        context = await get_user_context(request.user_id)
        ctx     = context.get('context', {})

        prompt = f"""
        Analyze this food ordering data and give 3 fun insights with emojis.
        Top items: {ctx.get('top_items', [])}
        Order times: {ctx.get('time_patterns', [])}
        Weekly: {ctx.get('weekly', [])}
        """

        response = await ask_copilot(prompt)
        return {"user_id": request.user_id, "insights": response, "source": "copilot"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
