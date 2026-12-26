RESTAURANT_MCP_FIELDS = (
    "id",
    "name",
    "city",
    "cuisine",
    "lat",
    "lng",
    "rating",
    "open_hours",
    "is_open",
    "price_band",
)

DISH_MCP_FIELDS = (
    "id",
    "restaurant_id",
    "name",
    "veg_type",
    "jain_friendly",
    "spice_level",
    "allergens",
    "price",
    "prep_minutes",
    "rating",
)


def safe_mcp_record(record: dict, fields: tuple[str, ...]) -> dict:
    return {field: record[field] for field in fields if field in record}
