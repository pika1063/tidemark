# Security notes

| Area | Control |
|---|---|
| Authentication | `X-API-Key` on all `/api/v1/*` routes, compared with `hmac.compare_digest`; the API **refuses to start** without a key of at least 24 characters (except `TIDEMARK_ENV=dev`) |
| Abuse protection | Per-client sliding-window rate limit (`TIDEMARK_RATE_LIMIT_PER_MIN`, default 120) returning 429 |
| Input validation | Dates parsed as `date`; `granularity`, `rule`, `kind` are closed enums; `limit` bounded 1-2000; `start <= end` enforced. SQL uses bound parameters only |
| Output hygiene | Unhandled errors return a generic 500 with a request id; stack traces go to logs only; API keys are never logged |
| HTTP headers | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, restrictive CSP |
| Docs/schema | `/docs` and `/openapi.json` are disabled unless `TIDEMARK_ENV=dev` |
| CORS | Off by default; explicit origin allow-list only, GET only, no credentials |
| Data access | SQLite opened **read-only** (`mode=ro`); database is rebuilt atomically by the pipeline, never by the API |
| Containers | Non-root UID 10001, read-only root filesystem, `cap_drop: ALL`, `no-new-privileges`, pid/memory limits, ports bound to 127.0.0.1 |
| Supply chain | Version ranges in `requirements.txt`; CI runs `pip-audit` and `ruff`. For production, lock with `pip-compile --generate-hashes` |
| Secrets | `.env` is git- and docker-ignored; only `.env.example` is committed |
| Privacy | The dataset contains only aggregate daily counts, no personal data about any child |

**Not included (deliberately out of scope, add before public exposure):** TLS termination (use a reverse proxy such as Caddy/nginx or a cloud load balancer), per-user identity/SSO for the dashboard (Streamlit has no built-in auth; put it behind an authenticating proxy), a shared rate-limit store (the in-memory limiter is per-process), and key rotation tooling.
