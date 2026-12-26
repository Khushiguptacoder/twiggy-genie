from pydantic import BaseModel, ConfigDict, model_serializer


class MCPOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_serializer(mode="wrap")
    def omit_none_fields(self, handler):
        return {
            key: value
            for key, value in handler(self).items()
            if value is not None
        }


class RestaurantOutput(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class DishOutput(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_minutes: int
    rating: float


class CartEntryOutput(BaseModel):
    dish_id: str
    quantity: int


class CartItemOutput(CartEntryOutput):
    dish_name: str
    price: float
    subtotal: float


class SearchRestaurantsOutput(MCPOutput):
    total: int
    restaurants: list[RestaurantOutput]


class GetMenuOutput(MCPOutput):
    restaurant_id: str
    total_dishes: int
    menu: list[DishOutput]


class AddToCartOutput(MCPOutput):
    error: str | None = None
    message: str | None = None
    cart_id: int | None = None
    items: list[CartEntryOutput] | None = None


class ViewCartOutput(MCPOutput):
    message: str | None = None
    cart_id: int | None = None
    restaurant_id: str | None = None
    items: list[CartItemOutput]
    total_price: float


class PreviewOrderOutput(MCPOutput):
    error: str | None = None
    message: str | None = None
    order_id: int | None = None
    restaurant_id: str | None = None
    items: list[CartItemOutput] | None = None
    total_price: float | None = None
    user_budget: float | None = None
    budget_exceeded: bool | None = None
    requires_extra_confirmation: bool | None = None
    confirmation_id: str | None = None
    expires_at: str | None = None
    status: str | None = None


class PlaceOrderOutput(MCPOutput):
    error: str | None = None
    message: str | None = None
    order_id: int | None = None
    status: str | None = None
    total_price: float | None = None


class TrackOrderOutput(MCPOutput):
    error: str | None = None
    order_id: int | None = None
    restaurant_id: str | None = None
    status: str | None = None
    total_price: float | None = None
    created_at: str | None = None


class CancelOrderOutput(MCPOutput):
    error: str | None = None
    message: str | None = None
    order_id: int | None = None
    status: str | None = None
