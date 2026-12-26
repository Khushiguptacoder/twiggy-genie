import json
import os
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.cart import Cart
from app.models.order import Order
from app.models.user import User
from app.services.data_loader import get_all_dishes
from app.services.order_security import (
    OrderSecurityError,
    dietary_violation,
    issue_order_consent,
    place_order_with_consent,
    utc_now_naive,
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "active"
    ).first()

    if not cart:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    items = json.loads(cart.items)

    if not items:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    dishes = get_all_dishes()
    order_items = []
    total_price = 0

    for item in items:
        dish = next(
            (d for d in dishes if d["id"] == item["dish_id"]),
            None
        )

        if not dish:
            raise HTTPException(status_code=404, detail="Dish not found")

        violation = dietary_violation(current_user, dish)
        if violation:
            raise HTTPException(status_code=400, detail=violation)

        subtotal = dish["price"] * item["quantity"]
        total_price += subtotal

        order_items.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "quantity": item["quantity"],
            "price": dish["price"],
            "subtotal": subtotal
        })

    confirmation_id = str(uuid.uuid4())
    expires_at = utc_now_naive() + timedelta(minutes=10)

    preview = Order(
        user_id=current_user.id,
        restaurant_id=cart.restaurant_id,
        items=json.dumps(items),
        total_price=total_price,
        status="PREVIEW",
        confirmation_id=confirmation_id,
        expires_at=expires_at
    )

    db.add(preview)
    db.commit()
    db.refresh(preview)

    return {
        "message": "Order preview generated successfully",
        "order_id": preview.id,
        "restaurant_id": cart.restaurant_id,
        "items": order_items,
        "total_price": total_price,
        "user_budget": current_user.budget,
        "budget_exceeded": total_price > current_user.budget,
        "requires_extra_confirmation": total_price > 2000,
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "status": "PREVIEW"
    }
from pydantic import BaseModel


class ConfirmOrderRequest(BaseModel):
    confirmation_id: str
    confirm_above_2000: bool = False


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    consent_token: str = Field(min_length=43, max_length=128)


@router.post("/confirm")
def confirm_order(
    data: ConfirmOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        consent_token, expires_at = issue_order_consent(
            db,
            current_user,
            data.confirmation_id,
            data.confirm_above_2000,
        )
    except OrderSecurityError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error

    return {
        "message": "Explicit order confirmation recorded",
        "confirmation_id": data.confirmation_id,
        "consent_token": consent_token,
        "expires_at": expires_at.isoformat(),
    }


@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        order = place_order_with_consent(
            db,
            current_user,
            data.confirmation_id,
            data.consent_token,
        )
    except OrderSecurityError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error

    return {
        "message": "Order placed successfully!",
        "order_id": order.id,
        "status": order.status,
        "total_price": order.total_price
    }
@router.get("/track/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return {
        "order_id": order.id,
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total_price": order.total_price,
        "created_at": order.created_at
    }
@router.post("/cancel/{order_id}")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled in {order.status} status"
        )

    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }
@router.post("/simulate/{order_id}")
def simulate_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if os.getenv("ENABLE_ORDER_STATUS_SIMULATION", "").strip().lower() != "true":
        raise HTTPException(status_code=404, detail="Not found")

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    stages = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status not in stages:
        raise HTTPException(
            status_code=400,
            detail="Order cannot be simulated in current status"
        )

    current_index = stages.index(order.status)

    if current_index < len(stages) - 1:
        order.status = stages[current_index + 1]

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully",
        "order_id": order.id,
        "status": order.status
    }