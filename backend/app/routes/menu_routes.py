from fastapi import APIRouter, HTTPException
from typing import Optional
from app.services.data_loader import get_all_dishes

router = APIRouter(prefix="/api", tags=["Menu"])


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    veg_type: Optional[str] = None,
    max_price: Optional[float] = None,
    jain_friendly: Optional[bool] = None,
    search: Optional[str] = None
):

    dishes = get_all_dishes()

    restaurant_menu = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]

    if veg_type:
        restaurant_menu = [
            dish for dish in restaurant_menu
            if dish["veg_type"].lower() == veg_type.lower()
        ]

    if max_price is not None:
        restaurant_menu = [
            dish for dish in restaurant_menu
            if dish["price"] <= max_price
        ]

    if jain_friendly is not None:
        restaurant_menu = [
            dish for dish in restaurant_menu
            if dish["jain_friendly"] == jain_friendly
        ]

    if search:
        restaurant_menu = [
            dish for dish in restaurant_menu
            if search.lower() in dish["name"].lower()
        ]

    return {
        "restaurant_id": restaurant_id,
        "total_dishes": len(restaurant_menu),
        "menu": restaurant_menu
    }