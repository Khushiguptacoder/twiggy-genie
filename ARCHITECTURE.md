# Twiggy Genie Architecture

## Vercel deployment

The repository is deployed as one Vercel Services project with two services:

- **Frontend (`frontend/`):** React/Vite static site. In production the API base
  is same-origin, so it requests `/api/...`.
- **Backend (`backend/`):** FastAPI Python ASGI service. It serves the existing
  REST API and mounts the existing FastMCP server at `/mcp`.

The root [vercel.json](vercel.json) routes `/api` and `/mcp` paths to FastAPI
and sends other paths to the Vite frontend. Vercel terminates HTTPS; the public
MCP endpoint is `https://<deployment-domain>/mcp`.

```text
Browser
   | HTTPS same-origin
   +-- /api/... ---> Vercel FastAPI service
   |                   |-- REST routes
   |                   |-- mounted Streamable HTTP MCP at /mcp
   |                   |-- MCP client calls configured MCP_URL with user JWT
   |                   +-- Gemini API
   |
   +-- /mcp ------> Vercel FastAPI service
                       |
                       +-- Neon PostgreSQL
```

FastAPI and MCP run in the same Vercel Python function service. There is no
separate listener or background MCP process in production. The MCP SDK's
`streamable_http_app()` is mounted after the existing FastAPI routes. Because a
mounted application's own lifespan is not entered by Starlette, FastAPI's
lifespan explicitly runs `mcp.session_manager.run()`.

## MCP transport and auth

FastMCP remains configured for Streamable HTTP and `stateless_http=True`. Each
request is handled independently; the deployment does not rely on an in-memory
session surviving across function invocations. Vercel's Python runtime supports
ASGI and streaming, but the platform's function duration limit applies to
responses and streams.

All existing eight tools and their typed Pydantic input/output schemas remain
registered on the same FastMCP object. The MCP bearer-token verifier still
checks the application's signed JWT. Tool handlers resolve the authenticated
subject to a database user and preserve user ownership, diet/allergen,
budget, explicit consent, and high-value confirmation checks.

MCP transport Host and Origin validation is enabled. Exact production
`MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` values are accepted; the active
Vercel hostname is derived from `VERCEL_URL` when present. Configure
`MCP_PUBLIC_URL` or explicit allowlist values for a custom domain. Broad
wildcard hosts/origins are rejected.

For Vercel Deployment Protection on preview deployments, the optional
`VERCEL_AUTOMATION_BYPASS_SECRET` adds the platform's bypass header to
FastAPI-to-MCP requests only. It does not replace or bypass the MCP JWT verifier.

## Database and secrets

FastAPI and MCP use the same `DATABASE_URL` for Neon PostgreSQL. The existing
`postgresql://` SQLAlchemy URL scheme is supported by the declared
`psycopg2-binary` driver. Prefer Neon’s pooled connection URL for serverless
invocations. `JWT_SECRET_KEY` must be stable and shared by all backend
invocations. `GEMINI_API_KEY` is backend-only and must not be exposed through
Vite's `VITE_*` variables.

Set `APP_ENV=production` and keep `ENABLE_EVAL_TOKEN_ENDPOINT=false`. The
production frontend signs users in or registers them through the existing
`/api/auth/login` and `/api/auth/signup` endpoints; it does not create public
evaluation users. Automatic table creation is skipped in production. The Neon
schema must already exist before deploying; no migration is run by a request.

Restaurant and dish catalogs are read-only JSON data. Their Vercel-bundled
copies live under `backend/app/data/`; the original repository dataset remains
the local/evaluation source. Tests compare the packaged catalog data to the
repository copies to detect drift.

## Local development and evaluation

Local development retains the SQLite fallback and the original catalogs under
root `dataset/`. `python -m app.mcp_server` remains available for running MCP
standalone locally. Tests use isolated in-memory SQLite databases and mocked
external integrations; they do not need Neon, Gemini API access, or real order
placement.

Refer to [README.md](README.md#deployment-configuration) and the secret-free
environment examples in `backend/.env.example` and `frontend/.env.example`.
