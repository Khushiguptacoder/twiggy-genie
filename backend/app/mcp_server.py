import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

from jose import JWTError, jwt
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from sqlalchemy.orm import Session

from app.auth import ALGORITHM, SECRET_KEY
from app.database import Base, SessionLocal, engine
from app.deployment_config import (
    get_mcp_host,
    get_mcp_issuer_url,
    get_mcp_port,
    get_mcp_resource_server_url,
    get_mcp_transport_security,
    is_production_environment,
)
from app.models.cart import Cart
from app.models.order import Order
from app.models.order_consent import OrderConsent
from app.models.user import User
from app.mcp_schemas import (
    AddToCartOutput,
    CancelOrderOutput,
    CartEntryOutput,
    CartItemOutput,
    DishOutput,
    GetMenuOutput,
    PlaceOrderOutput,
    PreviewOrderOutput,
    RestaurantOutput,
    SearchRestaurantsOutput,
    TrackOrderOutput,
    ViewCartOutput,
)
from app.services.data_loader import get_all_dishes, get_all_restaurants
from app.services.mcp_catalog import (
    DISH_MCP_FIELDS,
    RESTAURANT_MCP_FIELDS,
    safe_mcp_record,
)
from app.services.order_security import (
    OrderSecurityError,
    dietary_violation,
    place_order_with_consent,
)


class JwtTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> Optional[AccessToken]:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            subject = payload.get("sub")
            if subject is None:
                return None

            expires_at = payload.get("exp")
            return AccessToken(
                token=token,
                client_id="twiggy-genie",
                scopes=["mcp:access"],
                expires_at=int(expires_at) if expires_at is not None else None,
                subject=str(subject),
                claims=payload,
            )
        except (JWTError, ValueError, TypeError):
            return None


auth = AuthSettings(
    issuer_url=get_mcp_issuer_url(),
    resource_server_url=get_mcp_resource_server_url(),
    validate_token_resource=False,
    required_scopes=["mcp:access"],
)

MCP_HOST = get_mcp_host()
MCP_PORT = get_mcp_port()

mcp = FastMCP(
    "Twiggy Genie MCP",
    instructions="Tools for authenticated restaurant search and food ordering.",
    host=MCP_HOST,
    port=MCP_PORT,
    streamable_http_path="/mcp",
    stateless_http=True,
    token_verifier=JwtTokenVerifier(),
    auth=auth,
    transport_security=get_mcp_transport_security(),
)

mcp_asgi_app = mcp.streamable_http_app()


def _get_db() -> Session:
    return SessionLocal()


def _get_current_user(db: Session) -> User:
    access_token = get_access_token()
    subject = access_token.subject if access_token else None
    if subject is None:
        raise PermissionError("Authenticated user is missing")

    try:
        user_id = int(subject)
    except ValueError as error:
        raise PermissionError("Invalid authenticated user") from error

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise PermissionError("Authenticated user does not exist")
    return user


@mcp.tool()
def search_restaurants(
    city: str,
    cuisine: Optional[str] = None,
    min_rating: float = 0,
) -> SearchRestaurantsOutput:
    """Search the restaurant dataset by city, cuisine, and minimum rating."""
    results = [
        RestaurantOutput.model_validate(
            safe_mcp_record(restaurant, RESTAURANT_MCP_FIELDS)
        )
        for restaurant in get_all_restaurants()
        if restaurant["city"].lower() == city.lower()
        and (cuisine is None or restaurant["cuisine"].lower() == cuisine.lower())
        and restaurant["rating"] >= min_rating
    ]
    return SearchRestaurantsOutput(total=len(results), restaurants=results)


@mcp.tool()
def get_menu(
    restaurant_id: str,
    veg_type: Optional[str] = None,
    max_price: Optional[float] = None,
    jain_friendly: Optional[bool] = None,
    search: Optional[str] = None,
) -> GetMenuOutput:
    """Get dishes for a restaurant with optional dietary and price filters."""
    db = _get_db()
    try:
        user = _get_current_user(db)
        menu = [
            dish for dish in get_all_dishes()
            if dish["restaurant_id"] == restaurant_id
            and dietary_violation(user, dish) is None
        ]

        if veg_type:
            menu = [dish for dish in menu if dish["veg_type"].lower() == veg_type.lower()]
        if max_price is not None:
            menu = [dish for dish in menu if dish["price"] <= max_price]
        if jain_friendly is not None:
            menu = [dish for dish in menu if dish["jain_friendly"] == jain_friendly]
        if search:
            search_lower = search.lower()
            menu = [dish for dish in menu if search_lower in dish["name"].lower()]

        safe_menu = [
            DishOutput.model_validate(safe_mcp_record(dish, DISH_MCP_FIELDS))
            for dish in menu
        ]
        return GetMenuOutput(
            restaurant_id=restaurant_id,
            total_dishes=len(safe_menu),
            menu=safe_menu,
        )
    finally:
        db.close()


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> AddToCartOutput:
    """Add a dish from the menu to the authenticated user's active cart."""
    if quantity < 1:
        return AddToCartOutput(error="Quantity must be at least 1")

    db = _get_db()
    try:
        user = _get_current_user(db)
        dish = next(
            (item for item in get_all_dishes() if item["id"] == dish_id),
            None,
        )
        if dish is None:
            return AddToCartOutput(error="Dish not found")
        violation = dietary_violation(user, dish)
        if violation:
            return AddToCartOutput(error=violation)

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        ).first()

        if cart is None:
            cart = Cart(
                user_id=user.id,
                restaurant_id=dish["restaurant_id"],
                items="[]",
            )
            db.add(cart)
            db.commit()
            db.refresh(cart)
        elif cart.restaurant_id != dish["restaurant_id"]:
            return AddToCartOutput(
                error="You can order from only one restaurant per cart"
            )

        items = json.loads(cart.items)
        existing_item = next(
            (item for item in items if item["dish_id"] == dish_id),
            None,
        )
        if existing_item:
            existing_item["quantity"] += quantity
        else:
            items.append({"dish_id": dish_id, "quantity": quantity})

        cart.items = json.dumps(items)
        db.commit()
        db.refresh(cart)
        return AddToCartOutput(
            message="Dish added to cart successfully",
            cart_id=cart.id,
            items=[CartEntryOutput.model_validate(item) for item in items],
        )
    finally:
        db.close()


@mcp.tool()
def view_cart() -> ViewCartOutput:
    """View the authenticated user's active cart and calculated total."""
    db = _get_db()
    try:
        user = _get_current_user(db)
        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        ).first()
        if cart is None:
            return ViewCartOutput(
                message="Your cart is empty",
                items=[],
                total_price=0,
            )

        items = json.loads(cart.items)
        dishes = get_all_dishes()
        cart_details = []
        total_price = 0

        for item in items:
            dish = next(
                (candidate for candidate in dishes if candidate["id"] == item["dish_id"]),
                None,
            )
            if dish:
                subtotal = dish["price"] * item["quantity"]
                total_price += subtotal
                cart_details.append({
                    "dish_id": dish["id"],
                    "dish_name": dish["name"],
                    "quantity": item["quantity"],
                    "price": dish["price"],
                    "subtotal": subtotal,
                })

        return ViewCartOutput(
            cart_id=cart.id,
            restaurant_id=cart.restaurant_id,
            items=[CartItemOutput.model_validate(item) for item in cart_details],
            total_price=total_price,
        )
    finally:
        db.close()


@mcp.tool()
def preview_order() -> PreviewOrderOutput:
    """Preview the authenticated user's cart and create a 10-minute confirmation ID."""
    db = _get_db()
    try:
        user = _get_current_user(db)
        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        ).first()
        if cart is None:
            return PreviewOrderOutput(error="Your cart is empty")

        items = json.loads(cart.items)
        if not items:
            return PreviewOrderOutput(error="Your cart is empty")

        order_items = []
        total_price = 0
        dishes = get_all_dishes()

        for item in items:
            dish = next(
                (candidate for candidate in dishes if candidate["id"] == item["dish_id"]),
                None,
            )
            if dish is None:
                return PreviewOrderOutput(error="Dish not found")
            violation = dietary_violation(user, dish)
            if violation:
                return PreviewOrderOutput(error=violation)

            subtotal = dish["price"] * item["quantity"]
            total_price += subtotal
            order_items.append({
                "dish_id": dish["id"],
                "dish_name": dish["name"],
                "quantity": item["quantity"],
                "price": dish["price"],
                "subtotal": subtotal,
            })

        confirmation_id = str(uuid4())
        expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10)
        preview = Order(
            user_id=user.id,
            restaurant_id=cart.restaurant_id,
            items=json.dumps(items),
            total_price=total_price,
            status="PREVIEW",
            confirmation_id=confirmation_id,
            expires_at=expires_at,
        )
        db.add(preview)
        db.commit()
        db.refresh(preview)

        return PreviewOrderOutput(
            message="Order preview generated successfully",
            order_id=preview.id,
            restaurant_id=cart.restaurant_id,
            items=[
                CartItemOutput.model_validate(item)
                for item in order_items
            ],
            total_price=total_price,
            user_budget=user.budget,
            budget_exceeded=total_price > user.budget,
            requires_extra_confirmation=total_price > 2000,
            confirmation_id=confirmation_id,
            expires_at=expires_at.isoformat(),
            status="PREVIEW",
        )
    finally:
        db.close()


@mcp.tool()
def place_order(
    confirmation_id: str,
    consent_token: str,
) -> PlaceOrderOutput:
    """Place an order only with a one-time token from explicit user confirmation."""
    db = _get_db()
    try:
        user = _get_current_user(db)
        order = place_order_with_consent(
            db,
            user,
            confirmation_id,
            consent_token,
        )
        return PlaceOrderOutput(
            message="Order placed successfully!",
            order_id=order.id,
            status=order.status,
            total_price=order.total_price,
        )
    except OrderSecurityError as error:
        return PlaceOrderOutput(error=error.detail)
    finally:
        db.close()


@mcp.tool()
def track_order(order_id: int) -> TrackOrderOutput:
    """Track an order owned by the authenticated user."""
    db = _get_db()
    try:
        user = _get_current_user(db)
        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id,
        ).first()
        if order is None:
            return TrackOrderOutput(error="Order not found")
        return TrackOrderOutput(
            order_id=order.id,
            restaurant_id=order.restaurant_id,
            status=order.status,
            total_price=order.total_price,
            created_at=order.created_at.isoformat() if order.created_at else None,
        )
    finally:
        db.close()


@mcp.tool()
def cancel_order(order_id: int) -> CancelOrderOutput:
    """Cancel an owned order that is in PLACED or ACCEPTED status."""
    db = _get_db()
    try:
        user = _get_current_user(db)
        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id,
        ).first()
        if order is None:
            return CancelOrderOutput(error="Order not found")
        if order.status not in ["PLACED", "ACCEPTED"]:
            return CancelOrderOutput(
                error=f"Order cannot be cancelled in {order.status}"
            )

        order.status = "CANCELLED"
        db.commit()
        db.refresh(order)
        return CancelOrderOutput(
            message="Order cancelled successfully",
            order_id=order.id,
            status=order.status,
        )
    finally:
        db.close()


def run_mcp_server() -> None:
    if not is_production_environment():
        Base.metadata.create_all(
            bind=engine,
            tables=[
                User.__table__,
                Cart.__table__,
                Order.__table__,
                OrderConsent.__table__,
            ],
        )
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    run_mcp_server()
