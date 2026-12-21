from fastapi import APIRouter, HTTPException
from app.services.data_loader import get_all_dishes

router = APIRouter(prefix="/api", tags=["Menu"])


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(restaurant_id: str):

    dishes = get_all_dishes()

    restaurant_menu = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]

    if not restaurant_menu:
        raise HTTPException(
            status_code=404,
            detail="Restaurant menu not found"
        )

    return {
        "restaurant_id": restaurant_id,
        "total_dishes": len(restaurant_menu),
        "menu": restaurant_menu
    }