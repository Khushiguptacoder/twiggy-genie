from fastapi import APIRouter, Query
from app.services.data_loader import get_all_restaurants

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("/search")
def search_restaurants(
    city: str = Query(..., description="City name"),
    cuisine: str = None,
    min_rating: float = 0
):
    restaurants = get_all_restaurants()

    results = []

    for restaurant in restaurants:

        if restaurant["city"].lower() != city.lower():
            continue

        if cuisine and restaurant["cuisine"].lower() != cuisine.lower():
            continue

        if restaurant["rating"] < min_rating:
            continue

        results.append(restaurant)

    return {
        "total": len(results),
        "restaurants": results
    }