# twiggy-genie
AI-powered food ordering agent using MCP

## Reproducible evaluation

From the `backend` directory, run:

```powershell
python evaluate.py
```

The evaluator loads every record from `dataset/intents.json`, calls the configured
Gemini model when `GEMINI_API_KEY` is available, and writes
`backend/reports/evaluation.json` and `backend/reports/evaluation.md`.
`python evaluate.py --offline` runs the isolated MCP/API feature probes without
calling Gemini; intent-level natural-language checks are then reported as
inconclusive rather than passed.
`python evaluate.py --mock` runs the 40 prompts through a mocked Gemini response
loop without making API calls; natural-language behavior metrics remain unscored.

All probes use a fresh in-memory SQLite database. The evaluator exercises the MCP
SDK in-memory client/server transport, not the Streamable HTTP listener. MCP order
placement is forced to reject and the API placement function is mocked, so no real
orders are placed and the application's configured database is not used. Gemini
token counts are recorded when available. Set
`GEMINI_INPUT_USD_PER_MILLION_TOKENS` and
`GEMINI_OUTPUT_USD_PER_MILLION_TOKENS` to calculate a cost estimate; without both,
the report leaves dollar cost unset.

## Order status simulation

The demo endpoint `POST /api/orders/simulate/{order_id}` advances an owned order
through delivery statuses. It is disabled by default; enable it only in an isolated
development environment by setting `ENABLE_ORDER_STATUS_SIMULATION=true`.

## MCP tool outputs

The eight MCP tools publish typed object output schemas and return structured
`structuredContent` values. Their response payloads retain the existing field names;
Gemini receives these objects as JSON tool results.

## Deployment configuration

Deploy the repository as a single **Vercel Services** project. Services are
currently Beta (available on all Vercel plans per Vercel's docs). The project
root must be the repository root so Vercel can read [vercel.json](vercel.json).
That file defines separate Vite and FastAPI services and routes `/api` and
`/mcp` to FastAPI, with other paths going to the React app.

### Vercel project setup

1. Import the repository in Vercel and set the project root to the repository
   root. Select the **Services** framework/preset if Vercel does not detect it
   from `vercel.json`.
2. Keep the frontend service root as `frontend/`; Vercel detects Vite and uses
   `frontend/package-lock.json` to install dependencies and build `dist`.
3. Keep the backend service root as `backend/`; it uses
   `backend/requirements.txt` and the ASGI entrypoint `app.main:app`.
4. Add the environment variables below in Vercel's Environment settings. Add
   secret values only there; do not put them in `.env.example`, source control,
   or any `VITE_*` variable.
5. Add the production domain to the exact MCP host/origin allowlists. Vercel's
   deployment hostname can be derived from its system `VERCEL_URL` variable;
   enable system environment variables or set the corresponding deployment
   hostname explicitly.
6. The public MCP URL is `https://<your-vercel-domain>/mcp`. Browser API calls
   use same-origin `/api/...`; `VITE_API_URL` is optional and should not be set
   to localhost in production.

### Vercel environment variables

| Variable | Scope / value |
| --- | --- |
| `DATABASE_URL` | Backend runtime secret: the existing Neon PostgreSQL connection URL. Prefer Neon’s pooled `-pooler` hostname for serverless use. Keep the URL private. |
| `JWT_SECRET_KEY` | Backend runtime secret: stable key used to sign and verify user tokens. |
| `GEMINI_API_KEY` | Backend runtime secret only; never use a `VITE_` prefix. |
| `APP_ENV` | Set to `production`; this prevents automatic schema creation at function import. |
| `ENABLE_EVAL_TOKEN_ENDPOINT` | Set to `false`. The frontend now uses the existing signup/login API; do not enable unrestricted evaluation account creation publicly. |
| `MCP_PUBLIC_URL` | Optional public origin, e.g. `https://your-domain.vercel.app`; used to derive the MCP URL and metadata when `VERCEL_URL` is unavailable. |
| `MCP_URL` | Optional override. Otherwise derived as `https://$VERCEL_URL/mcp` (or from `MCP_PUBLIC_URL`). The FastAPI chat integration calls this endpoint with the user's bearer token. |
| `MCP_ISSUER_URL` | Optional override; otherwise derived from the public Vercel URL. |
| `MCP_RESOURCE_SERVER_URL` | Optional override; otherwise the public Vercel URL plus `/mcp`. |
| `MCP_ALLOWED_HOSTS` | Optional comma-separated exact hostnames for custom production domains; Vercel deployment hostname is also derived when available. Do not use wildcards. |
| `MCP_ALLOWED_ORIGINS` | Optional comma-separated exact `https://` origins for custom domains; Vercel deployment origin is derived when available. Do not use wildcards. |
| `VERCEL_AUTOMATION_BYPASS_SECRET` | Optional backend-only Vercel Deployment Protection secret for FastAPI's server-side MCP requests to protected preview deployments. Keep it secret; MCP JWT authentication remains required. |
| `CORS_ALLOWED_ORIGINS` | Needed only if the browser frontend is served from a different origin; list exact frontend origins. |
| `VITE_API_URL` | Public frontend build value. Leave unset for same-origin `/api` calls; do not place secrets here. |

`backend/.env.example` and `frontend/.env.example` contain safe local-development
examples only. The MCP host/origin validation stays enabled in production to
protect against DNS rebinding; JWT bearer verification and user-specific tool
authorization remain active as well.

### Database and runtime notes

The Neon schema must already be provisioned before deployment. FastAPI and MCP
do not run `create_all()` in production requests; no migration is run
automatically. Local development retains schema creation. `psycopg[binary]` is
declared for SQLAlchemy 2.1's default `postgresql://` driver and Neon PostgreSQL.

The MCP server is mounted into FastAPI as an ASGI application with
`stateless_http=True`; it is not launched as a second persistent process. The
FastAPI lifespan starts the MCP session manager as required by the MCP SDK.
Vercel Functions support Python ASGI and response streaming, but function
duration limits apply: this setup is intended for short stateless MCP tool
requests, not persistent MCP sessions or indefinitely open event streams.

Vercel Deployment Protection on preview deployments may block the backend's
server-to-server request to its own public `/mcp` URL. For protected previews,
configure an approved automation bypass secret in
`VERCEL_AUTOMATION_BYPASS_SECRET`; the MCP call still also carries the user's
JWT. Never weaken the MCP bearer-token verifier to work around deployment
protection.

See [ARCHITECTURE.md](ARCHITECTURE.md) for request routing, component lifecycle,
and trust boundaries.
