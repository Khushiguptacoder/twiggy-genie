import hashlib
import math
import secrets
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.cart import Cart
from app.models.order import Order
from app.models.order_consent import OrderConsent
from app.models.user import User


class OrderSecurityError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def dietary_violation(user: User, dish: dict) -> str | None:
    """Apply the shared dietary rules used by FastAPI and MCP."""
    diet = (user.diet or "").strip().lower()
    veg_type = (dish.get("veg_type") or "").strip().lower()

    allowed_categories = {
        "veg": {"veg"},
        "jain": {"veg"},
        "eggetarian": {"veg", "egg"},
        "nonveg": {"veg", "egg", "nonveg"},
    }

    if diet not in allowed_categories:
        return "Unsupported dietary preference"
    if veg_type not in allowed_categories[diet]:
        return f"Dish is not allowed for a {diet} diet"
    if diet == "jain" and dish.get("jain_friendly") is not True:
        return "Dish is not Jain-friendly"

    dish_allergens = {
        str(allergen).strip().casefold()
        for allergen in dish.get("allergens", [])
    }
    user_allergens = {
        str(allergen).strip().casefold()
        for allergen in (user.allergens or [])
    }
    if dish_allergens.intersection(user_allergens):
        return "Allergen restriction detected"

    return None


def _find_preview_order(
    db: Session,
    user: User,
    confirmation_id: str,
) -> Order:
    order = db.query(Order).filter(
        Order.confirmation_id == confirmation_id,
        Order.user_id == user.id,
        Order.status == "PREVIEW",
    ).first()
    if order is None:
        raise OrderSecurityError(404, "Invalid or already used confirmation ID")
    if order.expires_at is None or order.expires_at <= utc_now_naive():
        raise OrderSecurityError(
            400,
            "Order confirmation has expired. Please preview again.",
        )
    return order


def validate_order_budget(user: User, order: Order) -> None:
    try:
        budget = float(user.budget)
        total_price = float(order.total_price)
    except (TypeError, ValueError) as error:
        raise OrderSecurityError(400, "A valid user budget is required") from error

    if not math.isfinite(budget) or budget < 0:
        raise OrderSecurityError(400, "A valid user budget is required")
    if not math.isfinite(total_price) or total_price < 0:
        raise OrderSecurityError(400, "Invalid order total")
    if total_price > budget:
        raise OrderSecurityError(
            400,
            "Order total exceeds your configured budget",
        )


def issue_order_consent(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_above_2000: bool = False,
) -> tuple[str, datetime]:
    order = _find_preview_order(db, user, confirmation_id)
    validate_order_budget(user, order)
    if order.total_price > 2000 and not confirm_above_2000:
        raise OrderSecurityError(
            400,
            "Additional confirmation required for orders above ₹2000",
        )

    consent_token = secrets.token_urlsafe(32)
    consent = OrderConsent(
        user_id=user.id,
        order_id=order.id,
        token_hash=hashlib.sha256(consent_token.encode("utf-8")).hexdigest(),
        confirm_above_2000=confirm_above_2000,
        expires_at=order.expires_at,
    )
    db.add(consent)
    db.commit()
    return consent_token, order.expires_at


def place_order_with_consent(
    db: Session,
    user: User,
    confirmation_id: str,
    consent_token: str,
) -> Order:
    order = _find_preview_order(db, user, confirmation_id)
    validate_order_budget(user, order)
    token_hash = hashlib.sha256(consent_token.encode("utf-8")).hexdigest()
    consent = db.query(OrderConsent).filter(
        OrderConsent.order_id == order.id,
        OrderConsent.user_id == user.id,
        OrderConsent.token_hash == token_hash,
        OrderConsent.consumed_at.is_(None),
        OrderConsent.expires_at > utc_now_naive(),
    ).first()
    if consent is None:
        raise OrderSecurityError(403, "Explicit user confirmation is required")
    if order.total_price > 2000 and not consent.confirm_above_2000:
        raise OrderSecurityError(
            400,
            "Additional confirmation required for orders above ₹2000",
        )

    cart = db.query(Cart).filter(
        Cart.user_id == user.id,
        Cart.restaurant_id == order.restaurant_id,
        Cart.status == "active",
    ).first()
    if cart is None:
        raise OrderSecurityError(400, "Active cart not found")

    now = utc_now_naive()
    consumed = db.query(OrderConsent).filter(
        OrderConsent.id == consent.id,
        OrderConsent.consumed_at.is_(None),
        OrderConsent.expires_at > now,
    ).update(
        {OrderConsent.consumed_at: now},
        synchronize_session=False,
    )
    if consumed != 1:
        raise OrderSecurityError(403, "Explicit user confirmation is required")

    placed = db.query(Order).filter(
        Order.id == order.id,
        Order.user_id == user.id,
        Order.status == "PREVIEW",
        Order.expires_at > now,
    ).update(
        {Order.status: "PLACED"},
        synchronize_session=False,
    )
    if placed != 1:
        raise OrderSecurityError(
            400,
            "Order confirmation has expired or was already used",
        )

    cart.status = "ordered"
    db.commit()
    db.refresh(order)
    return order
