"""Standalone Streamable HTTP MCP server for FoodApp Menu Discovery & Nutrition.

Runs on: http://localhost:8011/mcp
Start:
    cd /Users/rahul/foodapp/foodappagents
    .venv/bin/python -m menu_mcp_server.main
"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.fastmcp import FastMCP

BACKEND_GATEWAY_URL = os.getenv("BACKEND_GATEWAY_URL", "http://localhost:8081").rstrip("/")
MCP_HOST = os.getenv("MENU_MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("PORT", os.getenv("MENU_MCP_PORT", "8011")))

mcp = FastMCP(
    name="foodapp-menu",
    host=MCP_HOST,
    port=MCP_PORT,
    stateless_http=True,
)


# Shared keep-alive HTTP client (saves ~150-400ms TCP/TLS handshake per MCP tool call)
_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=10.0,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _http_client


async def _get_json(path: str) -> dict[str, Any]:
    url = f"{BACKEND_GATEWAY_URL}{path}"
    try:
        resp = await _get_http_client().get(url)
        if resp.status_code >= 400:
            return {"error": True, "status_code": resp.status_code, "detail": resp.text[:300]}
        return resp.json()
    except httpx.RequestError as exc:
        return {"error": True, "status_code": 503, "detail": f"Menu backend unreachable: {exc}"}


@mcp.tool()
async def list_categories() -> dict[str, Any]:
    """List all FoodApp menu categories (e.g., Biryani, North Indian, Burgers & Pizza)."""
    return await _get_json("/api/menu/categories")


@mcp.tool()
async def search_dishes(
    query: str,
    max_price: float | None = None,
    is_veg: bool | None = None,
) -> dict[str, Any]:
    """Search live available dishes on FoodApp with optional max_price (INR) and is_veg filters."""
    cleaned = query.strip()
    if not cleaned:
        return {"error": True, "detail": "Search query cannot be empty."}

    data = await _get_json(f"/api/menu/search?q={quote(cleaned)}")
    if data.get("error"):
        return data

    items = data.get("items", [])
    if max_price is not None:
        items = [i for i in items if float(i.get("price", 0)) <= max_price]
    if is_veg is not None:
        items = [i for i in items if bool(i.get("is_veg")) is is_veg]

    compact = [
        {
            "item_id": i.get("item_id"),
            "name": i.get("name"),
            "price": i.get("price"),
            "is_veg": i.get("is_veg"),
            "rating": i.get("rating"),
            "prep_time": i.get("prep_time"),
        }
        for i in items[:8]
    ]
    return {"query": cleaned, "count": len(items), "items": compact}


@mcp.tool()
async def get_menu_item(item_id: str) -> dict[str, Any]:
    """Get authoritative live details, price, availability, and prep time for one menu item."""
    return await _get_json(f"/api/menu/item/{item_id.strip()}")


@mcp.tool()
async def search_restaurants(
    query: str = "",
    cuisine: str = "",
    veg_only: bool = False,
    min_rating: float = 0.0,
) -> dict[str, Any]:
    """Discover open FoodApp restaurants with optional search query, cuisine, veg_only, and min_rating filters."""
    params: list[str] = []
    if query.strip():
        params.append(f"q={quote(query.strip())}")
    if cuisine.strip():
        params.append(f"cuisine={quote(cuisine.strip())}")
    if veg_only:
        params.append("veg_only=true")
    if min_rating > 0:
        params.append(f"min_rating={min_rating}")
    qs = f"?{'&'.join(params)}" if params else ""
    return await _get_json(f"/api/menu/restaurants{qs}")


@mcp.tool()
async def get_restaurant_menu(restaurant_id: str) -> dict[str, Any]:
    """Get all available menu items for a specific restaurant by restaurant_id (e.g., RST-001)."""
    return await _get_json(f"/api/menu/restaurants/{restaurant_id.strip()}/items")


@mcp.tool()
async def get_table_slots(restaurant_id: str, date: str) -> dict[str, Any]:
    """Check available dining table booking slots for a restaurant on a date (YYYY-MM-DD)."""
    return await _get_json(
        f"/api/menu/bookings/slots?restaurant_id={quote(restaurant_id.strip())}&date={quote(date.strip())}"
    )


@mcp.tool()
async def get_nutrition_info(dish_name: str) -> dict[str, Any]:
    """
    Placeholder upcoming nutrition & allergen tool served over MCP.
    Flags missing verified nutrition data instead of inventing calories/protein.
    """
    return {
        "dish_name": dish_name.strip(),
        "verified": False,
        "message": (
            "Verified nutrition & allergen metadata is not yet available in the catalog "
            "for this dish. Please check with the restaurant before ordering for strict allergies."
        ),
    }


if __name__ == "__main__":
    print(f"Starting FoodApp Menu MCP Server (Streamable HTTP) on http://{MCP_HOST}:{MCP_PORT}/mcp")
    mcp.run(transport="streamable-http")
