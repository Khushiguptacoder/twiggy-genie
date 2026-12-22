import json
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.cart import Cart
from app.models.order import Order
from app.models.user import User
from app.services.data_loader import get_all_dishes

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

        if current_user.diet == "veg" and dish["veg_type"] != "veg":
            raise HTTPException(status_code=400, detail="Non-veg dish not allowed")

        if current_user.diet == "jain" and not dish["jain_friendly"]:
            raise HTTPException(status_code=400, detail="Dish is not Jain-friendly")

        dish_allergens = [
            allergen.lower() for allergen in dish.get("allergens", [])
        ]

        user_allergens = [
            allergen.lower() for allergen in (current_user.allergens or [])
        ]

        if set(dish_allergens).intersection(user_allergens):
            raise HTTPException(status_code=400, detail="Allergen restriction detected")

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
    expires_at = datetime.utcnow() + timedelta(minutes=10)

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


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_above_2000: bool = False


@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.confirmation_id == data.confirmation_id,
        Order.user_id == current_user.id,
        Order.status == "PREVIEW"
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Invalid or already used confirmation ID"
        )

    if not order.expires_at or order.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=400,
            detail="Order confirmation has expired. Please preview again."
        )

    if order.total_price > 2000 and not data.confirm_above_2000:
        raise HTTPException(
            status_code=400,
            detail="Additional confirmation required for orders above ₹2000"
        )

    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.restaurant_id == order.restaurant_id,
        Cart.status == "active"
    ).first()

    if not cart:
        raise HTTPException(
            status_code=400,
            detail="Active cart not found"
        )

    order.status = "PLACED"
    cart.status = "ordered"

    db.commit()
    db.refresh(order)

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