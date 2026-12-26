import os
import unittest
import json
import importlib
from pathlib import Path
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["APP_ENV"] = "test"
os.environ.setdefault("JWT_SECRET_KEY", "mcp-deployment-test-key")
os.environ.setdefault("GEMINI_API_KEY", "mock-gemini-key-no-network")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.pool import StaticPool

from app.database import Base
from app import main, mcp_server
from app.auth import create_access_token
from app.services import data_loader


class MCPDeploymentTests(unittest.TestCase):
    def test_startup_creates_shared_schema_and_runs_streamable_http(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        try:
            with (
                patch.object(mcp_server, "engine", engine),
                patch.object(mcp_server.mcp, "run") as run_server,
            ):
                mcp_server.run_mcp_server()

            table_names = set(inspect(engine).get_table_names())
            self.assertTrue(
                {"users", "carts", "orders", "order_consents"} <= table_names
            )
            run_server.assert_called_once_with(transport="streamable-http")
        finally:
            engine.dispose()

    def test_fastapi_mount_serves_mcp_with_auth_and_lifespan(self):
        token = create_access_token({"sub": "1"})
        with TestClient(
            main.app,
            base_url="http://127.0.0.1:8001",
        ) as client:
            self.assertEqual(client.get("/health").status_code, 200)

            missing_token = client.post(
                "/mcp",
                json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                headers={"Accept": "application/json, text/event-stream"},
            )
            invalid_token = client.post(
                "/mcp",
                json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Authorization": "Bearer not-a-valid-token",
                },
            )
            initialized = client.post(
                "/mcp",
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "deployment-test", "version": "1"},
                    },
                },
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            listed_tools = client.post(
                "/mcp",
                json={
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/list",
                    "params": {},
                },
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "MCP-Protocol-Version": "2025-03-26",
                },
            )

        self.assertEqual(missing_token.status_code, 401)
        self.assertEqual(invalid_token.status_code, 401)
        self.assertEqual(initialized.status_code, 200, initialized.text)
        self.assertEqual(listed_tools.status_code, 200, listed_tools.text)
        for tool_name in (
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        ):
            self.assertIn(tool_name, listed_tools.text)

    def test_production_app_import_does_not_create_database_schema(self):
        with (
            patch.dict(os.environ, {"APP_ENV": "production"}),
            patch.object(Base.metadata, "create_all") as create_all,
        ):
            importlib.reload(main)

        create_all.assert_not_called()

    def test_backend_catalog_copies_match_source_data_and_can_be_loaded(self):
        for filename in ("restaurants.json", "dishes.json"):
            with self.subTest(filename=filename):
                source_path = data_loader.PROJECT_DATASET_DIR / filename
                packaged_path = data_loader.PACKAGED_DATASET_DIR / filename
                self.assertTrue(packaged_path.is_file())
                self.assertEqual(
                    json.loads(source_path.read_text(encoding="utf-8")),
                    json.loads(packaged_path.read_text(encoding="utf-8")),
                )

        with patch.object(
            data_loader,
            "PROJECT_DATASET_DIR",
            Path("missing-project-dataset"),
        ):
            self.assertEqual(
                data_loader._catalog_path("restaurants.json"),
                data_loader.PACKAGED_DATASET_DIR / "restaurants.json",
            )


if __name__ == "__main__":
    unittest.main()
