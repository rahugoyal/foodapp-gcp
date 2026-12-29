from langchain_core.tools import tool

from app.tools.backend_client import backend_request


@tool
async def get_profile() -> dict:
    """Get the currently logged-in customer's profile (name, email, phone, saved address)."""
    return await backend_request("GET", "/api/users/profile")


@tool
async def get_my_preferences() -> dict:
    """Get the customer's consented long-term food preferences (diet, allergens, cuisines, spice, budget)."""
    return await backend_request("GET", "/api/users/preferences")


@tool
async def update_my_preferences(
    dietary_type: str | None = None,
    allergens: str | None = None,
    favorite_cuisines: str | None = None,
    spice_level: str | None = None,
    budget_inr: str | None = None,
) -> dict:
    """Save or update the customer's explicit food preferences (call only when the customer asks)."""
    return await backend_request(
        "PUT",
        "/api/users/preferences",
        json_body={
            "dietary_type": dietary_type,
            "allergens": allergens,
            "favorite_cuisines": favorite_cuisines,
            "spice_level": spice_level,
            "budget_inr": budget_inr,
            "consent_given": True,
        },
    )


@tool
async def delete_my_preferences() -> dict:
    """Delete the customer's saved food preferences (opt-out / privacy control)."""
    return await backend_request("DELETE", "/api/users/preferences")


@tool
async def get_my_rewards() -> dict:
    """Check the customer's loyalty points balance, tier (BRONZE/SILVER/GOLD), and recent reward history."""
    return await backend_request("GET", "/api/users/rewards")


USER_TOOLS = [get_profile, get_my_preferences, update_my_preferences, delete_my_preferences, get_my_rewards]
