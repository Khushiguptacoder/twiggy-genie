import os
import json
import unittest
from unittest.mock import patch
from pathlib import Path

os.environ.setdefault("JWT_SECRET_KEY", "deployment-config-test-key")

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import _log_jwt_environment_diagnostic
from app.database import Base, get_db
from app.deployment_config import (
    DEFAULT_DATABASE_URL,
    DEFAULT_MCP_HOST,
    DEFAULT_MCP_ISSUER_URL,
    DEFAULT_MCP_PORT,
    DEFAULT_MCP_RESOURCE_SERVER_URL,
    DEFAULT_MCP_URL,
    DEVELOPMENT_CORS_ORIGINS,
    get_mcp_allowed_hosts,
    get_mcp_allowed_origins,
    get_cors_allowed_origins,
    get_database_url,
    get_mcp_host,
    get_mcp_issuer_url,
    get_mcp_port,
    get_mcp_public_url,
    get_mcp_resource_server_url,
    get_mcp_url,
    get_mcp_transport_security,
    is_eval_token_endpoint_enabled,
    is_production_environment,
)
from app.models.user import User
from app.mcp_client import _build_mcp_headers
from app.routes.eval_routes import router as eval_router


class JwtEnvironmentDiagnosticTests(unittest.TestCase):
    def test_diagnostic_logs_only_presence_state_and_app_environment(self):
        dummy_secret = "dummy-secret-must-not-be-logged"
        dummy_test_secret = "dummy-test-secret-must-not-be-logged"
        with patch.dict(
            os.environ,
            {
                "JWT_SECRET_KEY": dummy_secret,
                "JWT_SECRET_KEY_TEST": dummy_test_secret,
                "APP_ENV": "production",
            },
        ):
            with self.assertLogs("app.auth", level="WARNING") as captured:
                _log_jwt_environment_diagnostic()

        message = "\n".join(captured.output)
        self.assertIn("JWT_SECRET_KEY exists=True", message)
        self.assertIn("non_empty=True", message)
        self.assertIn("JWT_SECRET_KEY_TEST exists=True", message)
        self.assertIn("JWT_SECRET_KEY_TEST exists=True non_empty=True", message)
        self.assertIn("APP_ENV='production'", message)
        self.assertNotIn(dummy_secret, message)
        self.assertNotIn(dummy_test_secret, message)

    def test_diagnostic_distinguishes_unset_from_empty_secret(self):
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            with self.assertLogs("app.auth", level="WARNING") as captured:
                _log_jwt_environment_diagnostic()
        self.assertIn("JWT_SECRET_KEY exists=False", captured.output[0])
        self.assertIn("non_empty=False", captured.output[0])
        self.assertIn("JWT_SECRET_KEY_TEST exists=False", captured.output[0])
        self.assertIn("JWT_SECRET_KEY_TEST exists=False non_empty=False", captured.output[0])
        self.assertIn("APP_ENV='production'", captured.output[0])

        with patch.dict(
            os.environ,
            {
                "JWT_SECRET_KEY": "",
                "JWT_SECRET_KEY_TEST": "",
                "APP_ENV": "production",
            },
            clear=True,
        ):
            with self.assertLogs("app.auth", level="WARNING") as captured:
                _log_jwt_environment_diagnostic()
        self.assertIn("JWT_SECRET_KEY exists=True", captured.output[0])
        self.assertIn("non_empty=False", captured.output[0])
        self.assertIn("JWT_SECRET_KEY_TEST exists=True", captured.output[0])
        self.assertIn("JWT_SECRET_KEY_TEST exists=True non_empty=False", captured.output[0])


class DeploymentConfigurationTests(unittest.TestCase):
    def test_vercel_services_route_api_and_mcp_to_the_asgi_backend(self):
        repository_root = Path(__file__).resolve().parents[2]
        config = json.loads(
            (repository_root / "vercel.json").read_text(encoding="utf-8")
        )

        services = config["services"]
        self.assertEqual(services["frontend"]["root"], "frontend/")
        self.assertEqual(services["backend"]["root"], "backend/")
        self.assertEqual(services["backend"]["entrypoint"], "app.main:app")
        rewrites = config["rewrites"]
        self.assertEqual(rewrites[0]["source"], "/api")
        self.assertEqual(rewrites[1]["source"], "/api/(.*)")
        self.assertEqual(rewrites[2]["source"], "/mcp")
        self.assertEqual(rewrites[3]["source"], "/mcp/(.*)")
        self.assertEqual(rewrites[-1]["source"], "/(.*)")

    def test_database_url_uses_environment_override_and_local_fallback(self):
        with patch.dict(os.environ, {"DATABASE_URL": "sqlite:///isolated-test.db"}):
            self.assertEqual(get_database_url(), "sqlite:///isolated-test.db")

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_database_url(), DEFAULT_DATABASE_URL)

    def test_database_url_preserves_configured_neon_postgresql_url(self):
        neon_url = "postgresql://test-user:test-password@neon.invalid/twiggy?sslmode=require"
        with patch.dict(os.environ, {"DATABASE_URL": neon_url}, clear=True):
            self.assertEqual(get_database_url(), neon_url)

    def test_postgresql_default_driver_is_declared_without_connecting(self):
        dummy_url = make_url(
            "postgresql://test-user:test-password@localhost/test_database"
        )
        self.assertEqual(dummy_url.get_driver_name(), "psycopg")

        requirements_path = Path(__file__).resolve().parents[1] / "requirements.txt"
        requirements = requirements_path.read_text(encoding="utf-8").splitlines()
        self.assertIn("psycopg[binary]>=3,<4", requirements)

    def test_vercel_url_supplies_public_mcp_urls_and_exact_transport_allowlists(self):
        with patch.dict(
            os.environ,
            {"VERCEL_URL": "twiggy-preview.vercel.app"},
            clear=True,
        ):
            self.assertEqual(
                get_mcp_public_url(),
                "https://twiggy-preview.vercel.app",
            )
            self.assertEqual(
                get_mcp_url(),
                "https://twiggy-preview.vercel.app/mcp",
            )
            self.assertEqual(
                get_mcp_issuer_url(),
                "https://twiggy-preview.vercel.app",
            )
            self.assertEqual(
                get_mcp_resource_server_url(),
                "https://twiggy-preview.vercel.app/mcp",
            )
            self.assertEqual(
                get_mcp_allowed_hosts(),
                ["twiggy-preview.vercel.app"],
            )
            self.assertEqual(
                get_mcp_allowed_origins(),
                ["https://twiggy-preview.vercel.app"],
            )
            security = get_mcp_transport_security()

        self.assertTrue(security.enable_dns_rebinding_protection)
        self.assertEqual(security.allowed_hosts, ["twiggy-preview.vercel.app"])
        self.assertEqual(
            security.allowed_origins,
            ["https://twiggy-preview.vercel.app"],
        )

    def test_mcp_host_and_origin_allowlists_accept_explicit_custom_domain(self):
        with patch.dict(
            os.environ,
            {
                "MCP_PUBLIC_URL": "https://food.example.com",
                "MCP_ALLOWED_HOSTS": "food.example.com,api.example.com",
                "MCP_ALLOWED_ORIGINS": "https://food.example.com,https://app.example.com",
            },
            clear=True,
        ):
            self.assertEqual(
                get_mcp_allowed_hosts(),
                ["food.example.com", "api.example.com"],
            )
            self.assertEqual(
                get_mcp_allowed_origins(),
                ["https://food.example.com", "https://app.example.com"],
            )
            self.assertEqual(
                get_mcp_url(),
                "https://food.example.com/mcp",
            )

    def test_production_mcp_security_requires_exact_host_and_origin_configuration(self):
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            with self.assertRaises(ValueError):
                get_mcp_allowed_hosts()
            with self.assertRaises(ValueError):
                get_mcp_allowed_origins()
            self.assertTrue(is_production_environment())

    def test_mcp_allowlists_reject_broad_wildcards(self):
        with patch.dict(
            os.environ,
            {"MCP_ALLOWED_HOSTS": "*.vercel.app"},
            clear=True,
        ):
            with self.assertRaises(ValueError):
                get_mcp_allowed_hosts()

        with patch.dict(
            os.environ,
            {"MCP_ALLOWED_ORIGINS": "https://*.vercel.app"},
            clear=True,
        ):
            with self.assertRaises(ValueError):
                get_mcp_allowed_origins()

    def test_vercel_deployment_protection_bypass_is_optional_and_server_side(self):
        with patch.dict(
            os.environ,
            {"VERCEL_AUTOMATION_BYPASS_SECRET": "test-bypass-only"},
            clear=True,
        ):
            headers = _build_mcp_headers("test-user-jwt")
        self.assertEqual(headers["Authorization"], "Bearer test-user-jwt")
        self.assertEqual(
            headers["x-vercel-protection-bypass"],
            "test-bypass-only",
        )

        with patch.dict(os.environ, {}, clear=True):
            headers = _build_mcp_headers("test-user-jwt")
        self.assertEqual(headers, {"Authorization": "Bearer test-user-jwt"})

    def test_mcp_bind_settings_support_render_and_local_defaults(self):
        with patch.dict(
            os.environ,
            {"MCP_HOST": "0.0.0.0", "PORT": "10000"},
            clear=True,
        ):
            self.assertEqual(get_mcp_host(), "0.0.0.0")
            self.assertEqual(get_mcp_port(), 10000)

        with patch.dict(
            os.environ,
            {"PORT": "10000", "MCP_PORT": "8100"},
            clear=True,
        ):
            self.assertEqual(get_mcp_port(), 8100)

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_mcp_host(), DEFAULT_MCP_HOST)
            self.assertEqual(get_mcp_port(), DEFAULT_MCP_PORT)

    def test_mcp_bind_port_rejects_invalid_values(self):
        for value in ("not-a-port", "0", "65536"):
            with self.subTest(value=value), patch.dict(
                os.environ, {"MCP_PORT": value}, clear=True
            ):
                with self.assertRaises(ValueError):
                    get_mcp_port()

    def test_cors_origins_keep_localhost_and_add_configured_origins(self):
        production_origin = "https://twiggy.example"
        with patch.dict(
            os.environ,
            {"CORS_ALLOWED_ORIGINS": f"{production_origin}, http://localhost:5173/"},
            clear=True,
        ):
            origins = get_cors_allowed_origins()

        self.assertIn(production_origin, origins)
        for origin in DEVELOPMENT_CORS_ORIGINS:
            self.assertIn(origin, origins)
        self.assertEqual(len(origins), len(set(origins)))

    def test_cors_rejects_wildcard_with_credentials_enabled(self):
        with patch.dict(
            os.environ, {"CORS_ALLOWED_ORIGINS": "*"}, clear=True
        ):
            with self.assertRaises(ValueError):
                get_cors_allowed_origins()

    def test_mcp_urls_use_environment_overrides_and_local_defaults(self):
        with patch.dict(
            os.environ,
            {
                "MCP_URL": "http://mcp.internal:8001/mcp",
                "MCP_ISSUER_URL": "https://twiggy.example",
                "MCP_RESOURCE_SERVER_URL": "https://twiggy.example/mcp",
            },
            clear=True,
        ):
            self.assertEqual(get_mcp_url(), "http://mcp.internal:8001/mcp")
            self.assertEqual(get_mcp_issuer_url(), "https://twiggy.example")
            self.assertEqual(
                get_mcp_resource_server_url(),
                "https://twiggy.example/mcp",
            )

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_mcp_url(), DEFAULT_MCP_URL)
            self.assertEqual(get_mcp_issuer_url(), DEFAULT_MCP_ISSUER_URL)
            self.assertEqual(
                get_mcp_resource_server_url(),
                DEFAULT_MCP_RESOURCE_SERVER_URL,
            )

    def test_eval_endpoint_defaults_local_and_fails_closed_in_production(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(is_eval_token_endpoint_enabled())
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            self.assertFalse(is_eval_token_endpoint_enabled())
        with patch.dict(
            os.environ,
            {
                "APP_ENV": "production",
                "ENABLE_EVAL_TOKEN_ENDPOINT": "true",
            },
            clear=True,
        ):
            self.assertTrue(is_eval_token_endpoint_enabled())


class EvaluationTokenEndpointTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine, tables=[User.__table__])
        self.session_factory = sessionmaker(bind=engine)
        self.engine = engine
        self.app = FastAPI()
        self.app.include_router(eval_router)

        def override_get_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()
        self.engine.dispose()

    def _user_count(self):
        with self.session_factory() as db:
            return db.query(User).count()

    def test_production_default_denies_without_creating_a_user(self):
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            response = self.client.post(
                "/api/eval/token",
                json={"diet": "veg", "city": "Delhi"},
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self._user_count(), 0)

    def test_local_mode_preserves_evaluation_token_creation(self):
        with patch.dict(os.environ, {"APP_ENV": "development"}, clear=True):
            response = self.client.post(
                "/api/eval/token",
                json={"diet": "veg", "city": "Delhi"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["token"])
        self.assertEqual(self._user_count(), 1)

    def test_explicit_production_override_can_enable_evaluation(self):
        with patch.dict(
            os.environ,
            {
                "APP_ENV": "production",
                "ENABLE_EVAL_TOKEN_ENDPOINT": "true",
            },
            clear=True,
        ):
            response = self.client.post(
                "/api/eval/token",
                json={"diet": "veg", "city": "Delhi"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._user_count(), 1)


if __name__ == "__main__":
    unittest.main()
