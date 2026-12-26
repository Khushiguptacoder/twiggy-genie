import os
from urllib.parse import urlsplit

from dotenv import load_dotenv
from mcp.server.transport_security import TransportSecuritySettings

load_dotenv()

DEFAULT_DATABASE_URL = "sqlite:///./twiggy_genie.db"
DEFAULT_MCP_HOST = "127.0.0.1"
DEFAULT_MCP_PORT = 8001
DEFAULT_MCP_URL = "http://127.0.0.1:8001/mcp"
DEFAULT_MCP_ISSUER_URL = "http://127.0.0.1:8001"
DEFAULT_MCP_RESOURCE_SERVER_URL = "http://127.0.0.1:8001/mcp"
DEFAULT_MCP_ALLOWED_HOSTS = (
    "127.0.0.1:*",
    "localhost:*",
    "[::1]:*",
)
DEFAULT_MCP_ALLOWED_ORIGINS = (
    "http://127.0.0.1:*",
    "http://localhost:*",
    "http://[::1]:*",
)
DEVELOPMENT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "").strip() or DEFAULT_DATABASE_URL


def get_mcp_host() -> str:
    return os.getenv("MCP_HOST", "").strip() or DEFAULT_MCP_HOST


def get_mcp_port() -> int:
    configured_port = os.getenv("MCP_PORT", "").strip() or os.getenv(
        "PORT", ""
    ).strip()
    if not configured_port:
        return DEFAULT_MCP_PORT

    try:
        port = int(configured_port)
    except ValueError as error:
        raise ValueError("MCP_PORT or PORT must be an integer") from error

    if not 1 <= port <= 65535:
        raise ValueError("MCP_PORT or PORT must be between 1 and 65535")
    return port


def get_cors_allowed_origins() -> list[str]:
    configured = os.getenv("CORS_ALLOWED_ORIGINS", "")
    configured_origins = [
        origin.strip().rstrip("/")
        for origin in configured.split(",")
        if origin.strip()
    ]
    if "*" in configured_origins:
        raise ValueError("CORS_ALLOWED_ORIGINS must not contain a wildcard")

    return list(dict.fromkeys((*DEVELOPMENT_CORS_ORIGINS, *configured_origins)))


def is_eval_token_endpoint_enabled() -> bool:
    explicit_setting = os.getenv("ENABLE_EVAL_TOKEN_ENDPOINT")
    if explicit_setting is not None:
        normalized = explicit_setting.strip().lower()
        if normalized in {"1", "true", "yes"}:
            return True
        if normalized in {"0", "false", "no"}:
            return False
        raise ValueError(
            "ENABLE_EVAL_TOKEN_ENDPOINT must be set to true or false"
        )

    environment = os.getenv("APP_ENV", "development").strip().lower()
    return environment not in {"prod", "production"}


def get_mcp_url() -> str:
    configured_url = os.getenv("MCP_URL", "").strip()
    if configured_url:
        return configured_url

    public_url = get_mcp_public_url()
    if public_url:
        return f"{public_url}/mcp"
    return DEFAULT_MCP_URL


def get_mcp_public_url() -> str:
    configured_url = (
        os.getenv("MCP_PUBLIC_URL", "").strip()
        or os.getenv("VERCEL_URL", "").strip()
    )
    if not configured_url:
        return ""
    if "://" not in configured_url:
        configured_url = f"https://{configured_url}"

    parsed = urlsplit(configured_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("MCP_PUBLIC_URL or VERCEL_URL must be an HTTP(S) URL or host")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("MCP_PUBLIC_URL must not include a path, query, or fragment")
    return configured_url.rstrip("/")


def get_mcp_issuer_url() -> str:
    configured_url = os.getenv("MCP_ISSUER_URL", "").strip()
    if configured_url:
        return configured_url
    return get_mcp_public_url() or DEFAULT_MCP_ISSUER_URL


def get_mcp_resource_server_url() -> str:
    configured_url = os.getenv("MCP_RESOURCE_SERVER_URL", "").strip()
    if configured_url:
        return configured_url
    public_url = get_mcp_public_url()
    if public_url:
        return f"{public_url}/mcp"
    return DEFAULT_MCP_RESOURCE_SERVER_URL


def _configured_values(variable_name: str) -> list[str]:
    return [
        value.strip()
        for value in os.getenv(variable_name, "").split(",")
        if value.strip()
    ]


def get_mcp_allowed_hosts() -> list[str]:
    configured_hosts = _configured_values("MCP_ALLOWED_HOSTS")
    public_url = get_mcp_public_url()
    if public_url:
        configured_hosts.append(urlsplit(public_url).netloc)
    mcp_url = os.getenv("MCP_URL", "").strip()
    if mcp_url:
        parsed_mcp_url = urlsplit(mcp_url)
        if parsed_mcp_url.scheme not in {"http", "https"} or not parsed_mcp_url.netloc:
            raise ValueError("MCP_URL must be an absolute HTTP(S) URL")
        configured_hosts.append(parsed_mcp_url.netloc)

    if not configured_hosts:
        if os.getenv("APP_ENV", "development").strip().lower() in {
            "prod",
            "production",
        }:
            raise ValueError(
                "Configure MCP_ALLOWED_HOSTS or MCP_PUBLIC_URL in production"
            )
        configured_hosts.extend(DEFAULT_MCP_ALLOWED_HOSTS)

    if any("*" in host and not host.endswith(":*") for host in configured_hosts):
        raise ValueError(
            "MCP_ALLOWED_HOSTS supports exact hosts and a wildcard port only"
        )
    return list(dict.fromkeys(configured_hosts))


def get_mcp_allowed_origins() -> list[str]:
    configured_origins = _configured_values("MCP_ALLOWED_ORIGINS")
    public_url = get_mcp_public_url()
    if public_url:
        configured_origins.append(public_url)

    if not configured_origins:
        if os.getenv("APP_ENV", "development").strip().lower() in {
            "prod",
            "production",
        }:
            raise ValueError(
                "Configure MCP_ALLOWED_ORIGINS or MCP_PUBLIC_URL in production"
            )
        configured_origins.extend(DEFAULT_MCP_ALLOWED_ORIGINS)

    for origin in configured_origins:
        parsed = urlsplit(origin)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("MCP_ALLOWED_ORIGINS entries must be HTTP(S) origins")
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError("MCP_ALLOWED_ORIGINS entries must be origins only")
        if "*" in origin and not origin.endswith(":*"):
            raise ValueError(
                "MCP_ALLOWED_ORIGINS supports exact origins and a wildcard port only"
            )

    return list(dict.fromkeys(configured_origins))


def get_mcp_transport_security() -> TransportSecuritySettings:
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=get_mcp_allowed_hosts(),
        allowed_origins=get_mcp_allowed_origins(),
    )


def is_production_environment() -> bool:
    return os.getenv("APP_ENV", "development").strip().lower() in {
        "prod",
        "production",
    }
