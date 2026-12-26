import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import ai_agent, mcp_server
from app.database import Base
from app.models.order import Order
from app.models.user import User
from app.mcp_client import _decode_tool_result


class MCPOutputTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(bind=self.engine)
        with self.session_factory() as db:
            self.user = User(
                name="MCP output test",
                email="mcp-output@example.invalid",
                hashed_password="not-used",
                diet="veg",
                allergens=[],
                budget=1000,
            )
            db.add(self.user)
            db.commit()
            db.refresh(self.user)

        self.restaurant = {
            "id": "R-OUTPUT",
            "name": "Output Restaurant",
            "city": "Test City",
            "cuisine": "South Indian",
            "lat": 12.5,
            "lng": 77.5,
            "rating": 4.5,
            "open_hours": "10:00-22:00",
            "is_open": True,
            "price_band": 2,
            "description": "Untrusted description omitted from the output.",
        }
        self.dish = {
            "id": "D-OUTPUT",
            "restaurant_id": self.restaurant["id"],
            "name": "Test Dosa",
            "veg_type": "veg",
            "jain_friendly": True,
            "spice_level": 2,
            "allergens": ["gluten"],
            "price": 125,
            "prep_minutes": 10,
            "rating": 4.3,
            "description": "Untrusted dish description omitted from the output.",
        }

    def tearDown(self):
        self.engine.dispose()

    def assert_value_types(self, value, expected_types):
        self.assertIsInstance(value, dict)
        for field, expected_type in expected_types.items():
            with self.subTest(field=field):
                self.assertIn(field, value)
                field_value = value[field]
                if expected_type is float:
                    self.assertIsInstance(field_value, (int, float))
                    self.assertNotIsInstance(field_value, bool)
                else:
                    self.assertIsInstance(field_value, expected_type)

    def assert_fields(self, value, expected_fields):
        self.assertEqual(set(value), expected_fields)

    def test_all_eight_tools_return_typed_structured_content(self):
        async def exercise_tools():
            from mcp.shared.memory import (
                create_connected_server_and_client_session,
            )

            async with create_connected_server_and_client_session(
                mcp_server.mcp
            ) as session:
                await session.initialize()
                tools = await session.list_tools()
                tool_specs = {tool.name: tool for tool in tools.tools}

                expected_inputs = {
                    "search_restaurants": (
                        {"city", "cuisine", "min_rating"},
                        {"city"},
                        {
                            "city": "string",
                            "cuisine": "string",
                            "min_rating": "number",
                        },
                    ),
                    "get_menu": (
                        {
                            "restaurant_id",
                            "veg_type",
                            "max_price",
                            "jain_friendly",
                            "search",
                        },
                        {"restaurant_id"},
                        {
                            "restaurant_id": "string",
                            "veg_type": "string",
                            "max_price": "number",
                            "jain_friendly": "boolean",
                            "search": "string",
                        },
                    ),
                    "add_to_cart": (
                        {"dish_id", "quantity"},
                        {"dish_id"},
                        {"dish_id": "string", "quantity": "integer"},
                    ),
                    "view_cart": (set(), set(), {}),
                    "preview_order": (set(), set(), {}),
                    "place_order": (
                        {"confirmation_id", "consent_token"},
                        {"confirmation_id", "consent_token"},
                        {
                            "confirmation_id": "string",
                            "consent_token": "string",
                        },
                    ),
                    "track_order": (
                        {"order_id"},
                        {"order_id"},
                        {"order_id": "integer"},
                    ),
                    "cancel_order": (
                        {"order_id"},
                        {"order_id"},
                        {"order_id": "integer"},
                    ),
                }
                expected_outputs = {
                    "search_restaurants": {
                        "total",
                        "restaurants",
                    },
                    "get_menu": {
                        "restaurant_id",
                        "total_dishes",
                        "menu",
                    },
                    "add_to_cart": {
                        "error",
                        "message",
                        "cart_id",
                        "items",
                    },
                    "view_cart": {
                        "message",
                        "cart_id",
                        "restaurant_id",
                        "items",
                        "total_price",
                    },
                    "preview_order": {
                        "error",
                        "message",
                        "order_id",
                        "restaurant_id",
                        "items",
                        "total_price",
                        "user_budget",
                        "budget_exceeded",
                        "requires_extra_confirmation",
                        "confirmation_id",
                        "expires_at",
                        "status",
                    },
                    "place_order": {
                        "error",
                        "message",
                        "order_id",
                        "status",
                        "total_price",
                    },
                    "track_order": {
                        "error",
                        "order_id",
                        "restaurant_id",
                        "status",
                        "total_price",
                        "created_at",
                    },
                    "cancel_order": {
                        "error",
                        "message",
                        "order_id",
                        "status",
                    },
                }

                self.assertEqual(set(tool_specs), set(expected_inputs))
                for name, (properties, required, property_types) in expected_inputs.items():
                    input_schema = tool_specs[name].inputSchema
                    self.assertEqual(
                        set(input_schema["properties"]),
                        properties,
                    )
                    self.assertEqual(
                        set(input_schema.get("required", [])),
                        required,
                    )

                    def schema_type(property_schema):
                        if "type" in property_schema:
                            return property_schema["type"]
                        non_null_types = [
                            member["type"]
                            for member in property_schema.get("anyOf", [])
                            if member.get("type") != "null"
                        ]
                        self.assertEqual(len(non_null_types), 1)
                        return non_null_types[0]

                    self.assertEqual(
                        {
                            key: schema_type(value)
                            for key, value in input_schema["properties"].items()
                        },
                        property_types,
                    )

                    output_schema = tool_specs[name].outputSchema
                    self.assertEqual(output_schema["type"], "object")
                    self.assertEqual(
                        set(output_schema["properties"]),
                        expected_outputs[name],
                    )

                async def call(name, arguments=None):
                    result = await session.call_tool(
                        name,
                        arguments=arguments or {},
                    )
                    self.assertFalse(result.isError, name)
                    self.assertIsInstance(result.structuredContent, dict)
                    return result.structuredContent

                with (
                    patch.object(mcp_server, "SessionLocal", self.session_factory),
                    patch.object(
                        mcp_server,
                        "_get_current_user",
                        return_value=self.user,
                    ),
                    patch.object(
                        mcp_server,
                        "get_all_restaurants",
                        return_value=[self.restaurant],
                    ),
                    patch.object(
                        mcp_server,
                        "get_all_dishes",
                        return_value=[self.dish],
                    ),
                ):
                    search = await call(
                        "search_restaurants",
                        {"city": "Test City"},
                    )
                    menu = await call(
                        "get_menu",
                        {"restaurant_id": self.restaurant["id"]},
                    )
                    added = await call(
                        "add_to_cart",
                        {"dish_id": self.dish["id"], "quantity": 2},
                    )
                    cart = await call("view_cart")
                    preview = await call("preview_order")

                    fake_placed_order = SimpleNamespace(
                        id=preview["order_id"],
                        status="PLACED",
                        total_price=preview["total_price"],
                    )
                    with patch.object(
                        mcp_server,
                        "place_order_with_consent",
                        return_value=fake_placed_order,
                    ) as mock_place:
                        placed = await call(
                            "place_order",
                            {
                                "confirmation_id": preview["confirmation_id"],
                                "consent_token": "mock-consent-token",
                            },
                        )
                    mock_place.assert_called_once()

                    with self.session_factory() as db:
                        order = db.query(Order).filter(
                            Order.id == preview["order_id"]
                        ).one()
                        order.status = "PLACED"
                        db.commit()

                    tracked = await call(
                        "track_order",
                        {"order_id": preview["order_id"]},
                    )
                    cancelled = await call(
                        "cancel_order",
                        {"order_id": preview["order_id"]},
                    )

                return search, menu, added, cart, preview, placed, tracked, cancelled

        results = asyncio.run(exercise_tools())
        search, menu, added, cart, preview, placed, tracked, cancelled = results

        self.assert_fields(search, {"total", "restaurants"})
        self.assert_value_types(search, {"total": int, "restaurants": list})
        self.assert_fields(
            search["restaurants"][0],
            {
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
            },
        )
        self.assert_value_types(
            search["restaurants"][0],
            {
                "id": str,
                "name": str,
                "city": str,
                "cuisine": str,
                "lat": float,
                "lng": float,
                "rating": float,
                "open_hours": str,
                "is_open": bool,
                "price_band": int,
            },
        )
        self.assertNotIn("description", search["restaurants"][0])

        self.assert_fields(menu, {"restaurant_id", "total_dishes", "menu"})
        self.assert_value_types(
            menu,
            {
                "restaurant_id": str,
                "total_dishes": int,
                "menu": list,
            },
        )
        self.assert_fields(
            menu["menu"][0],
            {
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
            },
        )
        self.assert_value_types(
            menu["menu"][0],
            {
                "id": str,
                "restaurant_id": str,
                "name": str,
                "veg_type": str,
                "jain_friendly": bool,
                "spice_level": int,
                "allergens": list,
                "price": float,
                "prep_minutes": int,
                "rating": float,
            },
        )
        self.assertNotIn("description", menu["menu"][0])

        self.assert_fields(added, {"message", "cart_id", "items"})
        self.assert_value_types(
            added,
            {"message": str, "cart_id": int, "items": list},
        )
        self.assert_fields(added["items"][0], {"dish_id", "quantity"})
        self.assert_value_types(
            added["items"][0],
            {"dish_id": str, "quantity": int},
        )
        self.assert_fields(
            cart,
            {"cart_id", "restaurant_id", "items", "total_price"},
        )
        self.assert_value_types(
            cart,
            {
                "cart_id": int,
                "restaurant_id": str,
                "items": list,
                "total_price": float,
            },
        )
        self.assert_fields(
            cart["items"][0],
            {"dish_id", "dish_name", "quantity", "price", "subtotal"},
        )
        self.assert_value_types(
            cart["items"][0],
            {
                "dish_id": str,
                "dish_name": str,
                "quantity": int,
                "price": float,
                "subtotal": float,
            },
        )
        self.assert_fields(
            preview,
            {
                "message",
                "order_id",
                "restaurant_id",
                "items",
                "total_price",
                "user_budget",
                "budget_exceeded",
                "requires_extra_confirmation",
                "confirmation_id",
                "expires_at",
                "status",
            },
        )
        self.assert_value_types(
            preview,
            {
                "message": str,
                "order_id": int,
                "restaurant_id": str,
                "items": list,
                "total_price": float,
                "user_budget": float,
                "budget_exceeded": bool,
                "requires_extra_confirmation": bool,
                "confirmation_id": str,
                "expires_at": str,
                "status": str,
            },
        )
        self.assert_fields(
            placed,
            {"message", "order_id", "status", "total_price"},
        )
        self.assert_value_types(
            placed,
            {
                "message": str,
                "order_id": int,
                "status": str,
                "total_price": float,
            },
        )
        self.assert_fields(
            tracked,
            {
                "order_id",
                "restaurant_id",
                "status",
                "total_price",
                "created_at",
            },
        )
        self.assert_value_types(
            tracked,
            {
                "order_id": int,
                "restaurant_id": str,
                "status": str,
                "total_price": float,
                "created_at": str,
            },
        )
        self.assert_fields(
            cancelled,
            {"message", "order_id", "status"},
        )
        self.assert_value_types(
            cancelled,
            {
                "message": str,
                "order_id": int,
                "status": str,
            },
        )
        self.assertEqual(cancelled["status"], "CANCELLED")

    def test_mcp_client_accepts_structured_and_legacy_results(self):
        structured_value = {"order_id": 7, "status": "PLACED"}
        structured_response = SimpleNamespace(
            isError=False,
            structuredContent=structured_value,
            content=[],
        )
        self.assertEqual(
            _decode_tool_result(structured_response, "track_order"),
            structured_value,
        )

        legacy_value = {"order_id": 7, "status": "PLACED"}
        legacy_response = SimpleNamespace(
            isError=False,
            structuredContent={"result": json.dumps(legacy_value)},
            content=[],
        )
        self.assertEqual(
            _decode_tool_result(legacy_response, "track_order"),
            legacy_value,
        )

    def test_gemini_receives_structured_tool_response_as_json(self):
        tool_result = {"order_id": 7, "status": "PLACED"}
        tool_call = SimpleNamespace(
            name="track_order",
            args={"order_id": 7},
        )
        tool_content = SimpleNamespace(
            parts=[SimpleNamespace(function_call=tool_call)]
        )
        final_content = SimpleNamespace(parts=[])
        captured_response = {}
        generation_count = 0

        def fake_generate_content(**kwargs):
            nonlocal generation_count
            generation_count += 1
            if generation_count == 1:
                content = tool_content
            else:
                function_response = kwargs["contents"][-1].parts[0].function_response
                captured_response.update(function_response.response)
                content = final_content
            return SimpleNamespace(
                candidates=[SimpleNamespace(content=content)],
                text="Tracking complete" if generation_count == 2 else "",
            )

        async def fake_call_mcp_tool(*_args, **_kwargs):
            del _args, _kwargs
            return tool_result

        with (
            patch.object(
                ai_agent,
                "get_mcp_tools",
                new_callable=AsyncMock,
                return_value=[
                    {
                        "name": "track_order",
                        "description": "Track an owned order",
                        "input_schema": {
                            "type": "object",
                            "properties": {"order_id": {"type": "integer"}},
                            "required": ["order_id"],
                        },
                    }
                ],
            ),
            patch.object(
                ai_agent,
                "call_mcp_tool",
                side_effect=fake_call_mcp_tool,
            ),
            patch.object(
                ai_agent.client.models,
                "generate_content",
                side_effect=fake_generate_content,
            ),
        ):
            response = asyncio.run(
                ai_agent.generate_response("Track order 7.", "test-token")
            )

        self.assertEqual(response, "Tracking complete")
        self.assertEqual(
            captured_response["result"],
            json.dumps(tool_result, ensure_ascii=False),
        )


if __name__ == "__main__":
    unittest.main()
