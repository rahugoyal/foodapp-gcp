"""Official langchain-mcp-adapters client for FoodApp's Streamable HTTP MCP server."""

from __future__ import annotations

import os
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.core.logging import get_logger

logger = get_logger(__name__)

MENU_MCP_URL = os.getenv("MENU_MCP_URL", "http://localhost:8011/mcp")


async def load_menu_mcp_tools() -> list[Any]:
    """Discover menu tools from the standalone Streamable HTTP MCP server (:8011/mcp)."""
    try:
        client = MultiServerMCPClient(
            {
                "foodapp_menu": {
                    "url": MENU_MCP_URL,
                    "transport": "streamable_http",
                }
            }
        )
        tools = await client.get_tools()
        logger.info(
            "mcp_tools_loaded",
            extra={
                "extra_data": {
                    "url": MENU_MCP_URL,
                    "count": len(tools),
                    "tools": [t.name for t in tools],
                }
            },
        )
        return tools
    except Exception as exc:
        logger.warning(
            "mcp_server_unavailable",
            extra={"extra_data": {"url": MENU_MCP_URL, "error": str(exc)}},
        )
        return []
