import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.cart import Cart
from app.models.user import User
from app.services.data_loader import get_all_dishes
from app.services.order_security import dietary_violation
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/cart", tags=["Cart"])


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1)


@router.post("/add")
def add_to_cart(
    data: AddToCartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    dishes = get_all_dishes()

    dish = next(
        (d for d in dishes if d["id"] == data.dish_id),
        None
    )

    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")

    violation = dietary_violation(current_user, dish)
    if violation:
        raise HTTPException(status_code=400, detail=violation)

    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "active"
    ).first()

    if not cart:
        cart = Cart(
            user_id=current_user.id,
            restaurant_id=dish["restaurant_id"],
            items="[]"
        )
        db.add(cart)
        db.commit()
        db.refresh(cart)

    if cart.restaurant_id != dish["restaurant_id"]:
        raise HTTPException(
            status_code=400,
            detail="You can order from only one restaurant per cart"
        )

    items = json.loads(cart.items)

    existing_item = next(
        (item for item in items if item["dish_id"] == data.dish_id),
        None
    )

    if existing_item:
        existing_item["quantity"] += data.quantity
    else:
        items.append({
            "dish_id": data.dish_id,
            "quantity": data.quantity
        })

    cart.items = json.dumps(items)
    db.commit()
    db.refresh(cart)

    return {
        "message": "Dish added to cart successfully",
        "cart_id": cart.id,
        "items": items
    }
@router.get("/view")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "active"
    ).first()

    if not cart:
        return {
            "message": "Your cart is empty",
            "items": [],
            "total_price": 0
        }

    items = json.loads(cart.items)
    dishes = get_all_dishes()

    cart_details = []
    total_price = 0

    for item in items:
        dish = next(
            (d for d in dishes if d["id"] == item["dish_id"]),
            None
        )

        if dish:
            subtotal = dish["price"] * item["quantity"]
            total_price += subtotal

            cart_details.append({
                "dish_name": dish["name"],
                "quantity": item["quantity"],
                "price": dish["price"],
                "subtotal": subtotal
            })

    return {
        "cart_id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "items": cart_details,
        "total_price": total_price
    }