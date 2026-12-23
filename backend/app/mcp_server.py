from mcp.server.fastmcp import FastMCP, Context
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

from jose import jwt, JWTError
from typing import Optional
import httpx

from app.auth import SECRET_KEY, ALGORITHM


# ==========================================
# JWT TOKEN VERIFICATION
# ==========================================

class JWTTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> Optional[AccessToken]:
        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM]
            )

            user_id = payload.get("sub")
            expires_at = payload.get("exp")

            if not user_id or not expires_at:
                return None

            return AccessToken(
                token=token,
                client_id=f"twiggy-user-{user_id}",
                scopes=[],
                expires_at=int(expires_at)
            )

        except (JWTError, ValueError, TypeError):
            return None


# ==========================================
# MCP SERVER CONFIGURATION
# ==========================================

mcp = FastMCP(
    "Twiggy Genie",
    host="0.0.0.0",
    port=8001,
    token_verifier=JWTTokenVerifier(),
    auth=AuthSettings(
        issuer_url="http://127.0.0.1:8000",
        resource_server_url="http://127.0.0.1:8001/mcp",
        required_scopes=[],
        validate_token_resource=False
    )
)


# ==========================================
# GET AUTHENTICATED USER TOKEN
# ==========================================

def get_user_token(ctx: Context) -> str:

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Authentication required")

    return access_token.token


# ==========================================
# TEST CONNECTION
# ==========================================

@mcp.tool()
def test_connection() -> str:
    """Check whether Twiggy Genie MCP server is working."""

    return "Twiggy Genie MCP Server is running successfully!"


# ==========================================
# 1. SEARCH RESTAURANTS
# ==========================================

@mcp.tool()
async def search_restaurants(
    city: str,
    cuisine: str = "",
    min_rating: float = 0
) -> dict:
    """Search restaurants by city, cuisine and minimum rating."""

    params = {
        "city": city,
        "min_rating": min_rating
    }

    if cuisine:
        params["cuisine"] = cuisine

    async with httpx.AsyncClient() as client:

        response = await client.get(
            "http://127.0.0.1:8000/api/restaurants/search",
            params=params
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 2. GET MENU
# ==========================================

@mcp.tool()
async def get_menu(
    restaurant_id: str,
    veg_type: Optional[str] = None,
    max_price: Optional[float] = None,
    jain_friendly: Optional[bool] = None,
    search: Optional[str] = None
) -> dict:
    """Get restaurant menu with dietary and price filters."""

    params = {}

    if veg_type:
        params["veg_type"] = veg_type

    if max_price is not None:
        params["max_price"] = max_price

    if jain_friendly is not None:
        params["jain_friendly"] = jain_friendly

    if search:
        params["search"] = search

    async with httpx.AsyncClient() as client:

        response = await client.get(
            f"http://127.0.0.1:8000/api/restaurants/{restaurant_id}/menu",
            params=params
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 3. ADD TO CART
# ==========================================

@mcp.tool()
async def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    ctx: Context = None
) -> dict:
    """Add a dish to the authenticated user's cart."""

    if quantity < 1:
        raise ValueError("Quantity must be at least 1")

    token = get_user_token(ctx)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    payload = {
        "dish_id": dish_id,
        "quantity": quantity
    }

    async with httpx.AsyncClient() as client:

        response = await client.post(
            "http://127.0.0.1:8000/api/cart/add",
            json=payload,
            headers=headers
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 4. VIEW CART
# ==========================================

@mcp.tool()
async def view_cart(ctx: Context) -> dict:
    """View the authenticated user's shopping cart."""

    token = get_user_token(ctx)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient() as client:

        response = await client.get(
            "http://127.0.0.1:8000/api/cart/view",
            headers=headers
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 5. PREVIEW ORDER
# ==========================================

@mcp.tool()
async def preview_order(ctx: Context) -> dict:
    """Preview the user's order before placing it."""

    token = get_user_token(ctx)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient() as client:

        response = await client.post(
            "http://127.0.0.1:8000/api/orders/preview",
            headers=headers
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 6. PLACE ORDER
# ==========================================

@mcp.tool()
async def place_order(
    confirmation_id: str,
    confirm_above_2000: bool = False,
    ctx: Context = None
) -> dict:
    """Place an order using a valid preview confirmation ID."""

    token = get_user_token(ctx)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    payload = {
        "confirmation_id": confirmation_id,
        "confirm_above_2000": confirm_above_2000
    }

    async with httpx.AsyncClient() as client:

        response = await client.post(
            "http://127.0.0.1:8000/api/orders/place",
            json=payload,
            headers=headers
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 7. TRACK ORDER
# ==========================================

@mcp.tool()
async def track_order(
    order_id: int,
    ctx: Context
) -> dict:
    """Track the status of an order."""

    token = get_user_token(ctx)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient() as client:

        response = await client.get(
            f"http://127.0.0.1:8000/api/orders/track/{order_id}",
            headers=headers
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# 8. CANCEL ORDER
# ==========================================

@mcp.tool()
async def cancel_order(
    order_id: int,
    ctx: Context
) -> dict:
    """Cancel an eligible order."""

    token = get_user_token(ctx)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"http://127.0.0.1:8000/api/orders/cancel/{order_id}",
            headers=headers
        )

        response.raise_for_status()

        return response.json()


# ==========================================
# START MCP SERVER
# ==========================================

if __name__ == "__main__":
    mcp.run(transport="streamable-http")