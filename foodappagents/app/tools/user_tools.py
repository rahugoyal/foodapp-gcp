from langchain_core.tools import tool

from app.tools.backend_client import backend_request


@tool
async def get_profile() -> dict:
    """Get the currently logged-in customer's profile (name, email, phone, saved address)."""
    return await backend_request("GET", "/api/users/profile")


USER_TOOLS = [get_profile]