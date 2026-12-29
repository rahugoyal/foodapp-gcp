from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import BASE_DIR, get_settings
from app.core.logging import setup_logging
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from app.agents.deep_support_agent import get_deep_support_agent
from app.mcp.client import load_menu_mcp_tools

CHECKPOINT_DB = str(BASE_DIR / "checkpoints.db")

@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging("INFO")
    async with AsyncSqliteSaver.from_conn_string(CHECKPOINT_DB) as checkpointer:
        menu_tools = await load_menu_mcp_tools()
        app.state.agent = get_deep_support_agent(checkpointer, menu_tools=menu_tools)
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="FoodApp AI Support Agent",
        version=settings.service_version,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()