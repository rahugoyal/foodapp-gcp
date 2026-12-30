from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import BASE_DIR, get_settings
from app.core.logging import get_logger, setup_logging
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from app.agents.deep_support_agent import get_deep_support_agent
from app.mcp.client import load_menu_mcp_tools

CHECKPOINT_DB = str(BASE_DIR / "checkpoints.db")
logger = get_logger(__name__)


@asynccontextmanager
async def _open_checkpointer(database_url: str):
    """Use durable Neon AsyncPostgresSaver with auto-reconnecting pool when available."""
    if database_url:
        try:
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
            from psycopg_pool import AsyncConnectionPool

            async with AsyncConnectionPool(
                conninfo=database_url,
                min_size=1,
                max_size=5,
                kwargs={"autocommit": True, "prepare_threshold": 0},
                check=AsyncConnectionPool.check_connection,
            ) as pool:
                saver = AsyncPostgresSaver(pool)
                await saver.setup()
                logger.info(
                    "checkpointer_backend_selected",
                    extra={"extra_data": {"backend": "postgres_pool"}},
                )
                yield saver
                return
        except Exception as exc:
            logger.warning(
                "checkpointer_postgres_fallback",
                extra={"extra_data": {"error": str(exc)}},
            )

    async with AsyncSqliteSaver.from_conn_string(CHECKPOINT_DB) as saver:
        logger.info("checkpointer_backend_selected", extra={"extra_data": {"backend": "sqlite"}})
        yield saver


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging("INFO")
    settings = get_settings()
    async with _open_checkpointer(settings.database_url) as checkpointer:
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