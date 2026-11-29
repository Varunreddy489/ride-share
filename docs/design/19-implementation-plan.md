# 19 — Implementation Plan (execution roadmap)

> **Audience:** the developer writing the code, starting now.
> **Purpose:** an ordered, ticket-level build plan. It does **not** redefine architecture. Every
> design decision is referenced back to docs 01–20. When this plan and a design doc disagree, the
> **Decisions** table in §1.3 explains why and which one wins.
> **Replaces:** the previous "core-first" stage plan in this file. Doc 18 is still the long-term
> skill roadmap. Doc 20 is still the deployment design.

---

## 0. How to use this plan

### 0.1 Legend

| Tag | Meaning |
|---|---|
| **MVP** | Required for a usable rider ↔ driver product: solo + pool rides, priced, paid. |
| **Post-MVP** | Required before calling the system production-ready (docs 16, 17). |
| **Nice-to-Have** | Learning or optimisation value. Skip it without blocking anything else. |
| **L / M / H** | Complexity: **Low** (≤ 1 day, well-understood), **Medium** (2–4 days, some design inside the ticket), **High** (≥ 1 week, or correctness-critical with concurrency or algorithms). |

Ticket IDs: `FND` foundation, `AUTH`, `GEO`, `DRV` drivers, `RIDE`, `FARE`, `POOL`, `PAY`, `EVT` events,
`CICD`, `HARD` hardening. A ticket is the unit of one PR.

### 0.2 Order of work inside every ticket

Follows the layer direction in doc 03 §2.3. Pure logic first, because that's where the bugs are and it
needs no database:

1. `src/schemas/` DTOs and value objects
2. `src/services/` pure logic + **unit tests**
3. `src/repositories/` / `src/clients/` + **integration tests** (real PostGIS via testcontainers)
4. `src/controller/` use case (transaction boundary)
5. `src/api/` router + **API tests** (httpx `ASGITransport`)

One file per feature, same name across layers (`api/rides.py`, `controller/rides.py`, `services/rides.py`, …), doc 03 §2.2.

### 0.3 Definition of Done (applies to every ticket)

- [ ] Code follows the layer rules; `lint-imports` passes (from FND-16 onward).
- [ ] `ruff check`, `black --check`, and `mypy` pass (strict on `src/services` and `src/schemas`).
- [ ] The tests listed in the ticket exist and pass locally (`pytest tests/unit tests/integration`).
- [ ] New endpoints appear in OpenAPI with request/response models, error responses, and an example.
- [ ] No secrets, tokens, passwords, or precise addresses in logs (doc 13 §2.3).
- [ ] Any decision not already made by docs 01–20 is written as a short ADR in `docs/adr/`.

### 0.4 Definition of Done for a phase

A phase is done when **all MVP tickets are done**, its **exit demo** runs from a clean
`docker compose up`, and its **phase DoD checklist** is ticked. Post-MVP and Nice-to-Have tickets may
roll over to later phases. Record that in the phase's "Carry-over" line.

---

## 1. Baseline and review findings

### 1.1 Already complete (out of scope for this plan)

| Item | Where | Notes for implementers |
|---|---|---|
| Database schema design | doc 04, `src/alembic/versions/rev1.py` | 22 tables, all in the **`public`** schema (not schema-per-module as doc 04 shows). Keep the "a feature's repository touches only its own tables" rule by convention (doc 03 §2.2). |
| SQLAlchemy models | `src/models/*.py` | Timestamp columns use the `_datetime` suffix (`requested_datetime`, `expires_datetime`, …). Contact column is `users.phone_number`, plate is `vehicles.number_plate`. Model PK defaults are `uuid4`. Repositories must pass explicit UUIDv7 ids (FND-14). |
| Alembic migrations | `rev0`, `rev1` | Extensions `citext`, `postgis`, `btree_gist`, the `rate_cards` EXCLUDE constraint, the deferrable `(trip_id, stop_sequence)` unique constraint, partial unique indexes (`ix_one_active_ride_per_rider`, `ix_one_active_trip_per_driver`, `ix_one_active_vehicle_per_driver`), the `shared_rides` view. |
| Initial project setup | `pyproject.toml`, `src/` layer folders, `src/enums.py` | `src/app.py` is a single `/healthz` route today. |
| Docker environment | `Dockerfile`, `docker-compose.yml`, `scripts/init.sh` | Compose runs `postgres` (PostGIS 16-3.4) and `app`. `init.sh` runs `create_migration.py` (creates the DB only, despite the name) and `alembic upgrade head` on every start. |

### 1.2 Gaps found while reviewing docs 01–20 against the code

| # | Finding | Impact | Handled in |
|---|---|---|---|
| G1 | **`08-api-design.md` is a byte-identical copy of `07-fare-allocation.md`.** The API design doc is missing. | No written API conventions. | FND-10 writes the conventions into a restored doc 08. Until then, this plan's §3 is the source. |
| G2 | `rides.quote_id` is `NOT NULL` and `fare_quotes` requires a `rate_card_id`. | Ride creation (Phase 5) can't happen before quote creation (Phase 6). | Phase 6 milestone **M6.1 is pulled forward** and built before Phase 5 (§2). |
| G3 | The requested ride states (`SEARCHING`, `DRIVER_ACCEPTED`, `RIDE_STARTED`) don't exist in the `RideStatus` enum. | Renaming = migration and diverges from doc 02's ubiquitous language. | Mapped to existing values (D3, Phase 5 §5.0). |
| G4 | `tracking.driver_locations` has no H3 column. | "H3-based filtering" in Phase 4 can't be a SQL equality filter. | DRV-07 uses H3 k-rings to drive radius expansion with PostGIS as the exact filter. Schema gap S2 (§15) for the equality version. |
| G5 | `drivers` has no approval `status`/`approved_at` (doc 04 has them). | No driver approval workflow. | Out of scope (RBAC/admin deferred). `drivers.availability` is used as profile activation (D5). |
| G6 | `users` has no `token_version`. | "Logout all devices" (doc 14) can't invalidate access tokens. | AUTH-09 revokes refresh-token families. Access-token invalidation waits for schema gap S1. |
| G7 | No `driver_offers` table (old doc 19 assumed one). | Offer state must live elsewhere. | Offer = `trips` row in `DISPATCHING` + ride `DRIVER_OFFERED` + `scheduled_jobs` `EXPIRE_DRIVER_OFFER` (RIDE-07). |
| G8 | Outbox `EventType` enum lacks `DRIVER_ARRIVED`, `RIDE_CANCELLED`, `PAYMENT_FAILED`, `PAYMENT_REFUNDED`, `TRIP_STOPS_CHANGED`. | Some events requested for Phase 9 can't be written. | Schema gap S3. EVT-02 maps what exists. |
| G9 | No test tooling (`pytest`, `hypothesis`, `testcontainers`) in `pyproject.toml`; `isort`/`flake8` present but doc 12 replaces them with ruff. | Can't satisfy any testing requirement. | FND-02, FND-16. |
| G10 | `requires-python = ">=3.15"` and base image `python:3.15-slim`. Doc 12 §1 flags missing wheels for `asyncpg`, `psycopg`, `h3`, `confluent-kafka`, `shapely`. | Docker build may fail or compile from source. | FND-01 (first ticket, blocking). |
| G11 | No service-area / city configuration (doc 05 §2 assumes a cities config with a UTM SRID). | Can't validate "outside service area" or choose rate cards and SRIDs. | GEO-06. |
| G12 | Driver-facing "what is my current offer / trip?" endpoint missing. WebSockets come later (Phase 9). | Drivers can't learn about offers. | RIDE-10 (polling endpoints). |
| G13 | `DRIVER_ARRIVED` state has no API in the requested list; history/active-ride reads and location pings are also unlisted. | Lifecycle can't complete; doc 01 R-13/D-3 unmet. | RIDE-09, RIDE-11, DRV-05. |
| G14 | Refund (Phase 8) is normally a support/admin action, but RBAC is deferred. | No safe caller for `POST /payments/refund`. | PAY-07 guards it with an internal ops token until RBAC (HARD-21). |
| G15 | Writing outbox rows only in Phase 9 means retrofitting every use case. | Large, risky refactor later. | RIDE-15 writes outbox rows from Phase 5. Phase 9 adds the relay and Kafka. |
| G16 | The README index doesn't list doc 20, and its filename is `20-deployement-plan-and-decisions.md` (typo). | Minor discoverability issue. | FND-10 (docs touch-up). |

### 1.3 Decisions this plan makes (where the request and the docs diverge)

| # | Decision | Reason | Reference |
|---|---|---|---|
| D1 | Password hashing uses **bcrypt** via `pwdlib`'s `BcryptHasher` behind a `PasswordHasher` port. | Requested explicitly. Doc 14 §2.4 prefers argon2id. The port and `pwdlib`'s multi-hasher verify make a later switch a config change with rehash-on-login. | doc 14 §2.4 |
| D2 | Refresh tokens are **signed JWTs** (`typ=refresh`, `jti` = `refresh_tokens.id`, `fam` = `family_id`) **and** stored as a SHA-256 hash. Verification checks the signature *and* the DB row. | Requested "JWT refresh tokens". Keeps doc 14's rotation, reuse detection, and server-side revocation. | doc 14 §2.1–2.3 |
| D3 | API `status` fields expose the **stored `RideStatus` values**. The requested lifecycle names are aliases documented in Phase 5 §5.0. | One vocabulary (doc 02 §7). Renaming needs a migration. | doc 02 §3.2, doc 04 §3.3 |
| D4 | All routes are mounted under **`/v1`**. Paths in this plan omit the prefix in prose but include it in API tables. | Docs 03, 14, 15 use `/v1`. | doc 03 §4 |
| D5 | `drivers.availability` (`ACTIVE`/`INACTIVE`) = **profile activated/deactivated**. Online/offline = presence of a `driver_locations` row (`AVAILABLE`/`ON_TRIP`); going offline deletes the row. | The implemented schema has no approval status, and two separate flags are needed. | doc 04 §3.2, §3.6 |
| D6 | **Black** is the formatter of record, **ruff** is the linter (lint + import sort, `ruff format` not used). | Requested Black. Doc 12 suggests `ruff format`. Running both formatters causes churn. | doc 12 §1 |
| D7 | "Account type" checks (rider-only, driver-only) are done in a `require_account(UserRole.DRIVER)` dependency. This is **not RBAC**. The permission matrix of doc 14 §3 is HARD-21. | Requested: no RBAC now, but driver endpoints must not be callable by riders. | doc 14 §3 |
| D8 | Dispatch is **synchronous inside `POST /rides`** until Phase 9. It still returns `202` with the ride's current status. Clients poll `GET /rides/{id}`. | Keeps the async contract (doc 03 §1 decision 3) without Kafka yet. | doc 03 §1, §4.1 |
| D9 | `GET /rides/fare-estimate` is a **stateless estimate** (no row). `POST /fare-quotes` **persists** a quote with expiry. `POST /rides` accepts a `quote_id`, or pickup/dropoff and creates the quote inline. | GET must be safe and cacheable. The ride needs a persisted quote (G2). | doc 01 §1.7, doc 04 §3.7 |
| D10 | No DI framework. Singletons (engine, httpx client, OSRM client, PSP adapter) live in an `AppContainer` created in the FastAPI lifespan; per-request objects come from `Depends` providers in `src/api/deps.py`. Tests override with `app.dependency_overrides`. | Minimal moving parts, idiomatic FastAPI. | doc 03 §2.3 |

---

## 2. Phase map and dependencies

```mermaid
flowchart LR
  P1[P1 Foundation] --> P2[P2 Auth]
  P1 --> P3[P3 Geo]
  P1 -.recommended pull-forward.-> C1[P10 M10.1 PR checks]
  P2 --> P4[P4 Drivers]
  P3 --> P4
  P3 --> F1[P6 M6.1 Fare core + quotes]
  P4 --> P5[P5 Rides]
  F1 --> P5
  P5 --> P6[P6 M6.2+ Final fares]
  P5 --> P7[P7 Pool]
  P6 --> P7
  P6 --> P8[P8 Payments]
  P5 --> P9[P9 Events]
  P7 --> P9
  P8 --> P9
  C1 --> P10[P10 CI/CD full]
  P9 --> P11[P11 Hardening]
  P10 --> P11
```

**Execution order:** P1 → (P10 M10.1, optional but recommended) → P2 ∥ P3 → P4 → **P6 M6.1** → P5 → P6 (rest) → P7 → P8 → P9 → P10 → P11.
P2 and P3 have no dependency on each other and can be interleaved.

### 2.1 Milestone summary

| Phase | Milestone | Tag | Complexity | Depends on |
|---|---|---|---|---|
| 1 | M1.1 Toolchain and dependencies | MVP | L | — |
| 1 | M1.2 App skeleton, config, DI, DB session | MVP | M | M1.1 |
| 1 | M1.3 API standards: errors, logging, request context, pagination, OpenAPI | MVP | M | M1.2 |
| 1 | M1.4 Shared value objects and utilities | MVP | M | M1.1 |
| 1 | M1.5 Docker Compose: FastAPI + PostgreSQL + OSRM | MVP | M | M1.2 |
| 1 | M1.6 Test harness and local quality gate | MVP | M | M1.2 |
| 2 | M2.1 Registration and password security | MVP | M | P1 |
| 2 | M2.2 JWT access/refresh, rotation, current user | MVP | H | M2.1 |
| 2 | M2.3 Logout and reuse-detection grace window | Post-MVP | L | M2.2 |
| 3 | M3.1 H3 and geometry helpers | MVP | L | M1.4 |
| 3 | M3.2 OSRM client, oracle, route/distance/ETA | MVP | M | M1.5, M3.1 |
| 3 | M3.3 Service area config and estimate APIs | MVP | M | M3.2 |
| 3 | M3.4 Route cache and OSRM resilience | Post-MVP | M | M3.2 |
| 4 | M4.1 Driver profile and vehicle | MVP | M | P2 |
| 4 | M4.2 Availability and location ingestion | MVP | M | M4.1, P3 |
| 4 | M4.3 Eligible driver discovery | MVP | H | M4.2 |
| 4 | M4.4 Driver bot | MVP | L | M4.2 |
| 6 | **M6.1 Fare calculator, rate cards, quotes (pulled forward)** | MVP | M | P3 |
| 5 | M5.1 Ride/Trip domain core | MVP | H | M6.1 |
| 5 | M5.2 Ride creation and dispatch | MVP | H | M5.1, M4.3 |
| 5 | M5.3 Offer accept/reject/timeout | MVP | H | M5.2 |
| 5 | M5.4 Arrive, start, complete, cancel | MVP | M | M5.3 |
| 5 | M5.5 Idempotency, outbox writes, reads | MVP | M | M5.2 |
| 6 | M6.2 Final fare, cancellation fee, receipt | MVP | M | M5.4 |
| 6 | M6.3 Pricing extensibility: surge/dynamic/regional hooks | Post-MVP | M | M6.1 |
| 6 | M6.4 Driver pay engine | Post-MVP | M | M6.2 |
| 7 | M7.1 Insertion planner (pure) | MVP | H | M5.1 |
| 7 | M7.2 Candidate filtering and repositories | MVP | M | M7.1 |
| 7 | M7.3 Matching worker and optimistic commit | MVP | H | M7.2 |
| 7 | M7.4 Shared-ride APIs: request, join, leave | MVP | H | M7.3 |
| 7 | M7.5 Pool pricing and fare allocation | MVP | M | M7.3, M6.2 |
| 7 | M7.6 Proposal mode saga | Nice-to-Have | H | M7.4 |
| 7 | M7.7 Hungarian assignment and simulator | Nice-to-Have | H | M7.3 |
| 8 | M8.1 Payment abstraction and fake PSP | MVP | M | M6.2 |
| 8 | M8.2 Initiate, verify, status, ledger | MVP | H | M8.1 |
| 8 | M8.3 Refunds | MVP | M | M8.2 |
| 8 | M8.4 Real PSP adapter, webhooks, reconciliation | Post-MVP | H | M8.3 |
| 9 | M9.1 Kafka infra, envelope, contracts | Post-MVP | M | P5 |
| 9 | M9.2 Outbox relay | Post-MVP | M | M9.1 |
| 9 | M9.3 Consumer framework: inbox, retries, DLQ | Post-MVP | H | M9.2 |
| 9 | M9.4 Move workflows to consumers | Post-MVP | H | M9.3 |
| 9 | M9.5 WebSocket tracking and notifications | Nice-to-Have | H | M9.4 |
| 10 | M10.1 PR pipeline: lint, types, unit | MVP | L | M1.6 |
| 10 | M10.2 Integration, migration, security, coverage gates | Post-MVP | M | M10.1 |
| 10 | M10.3 Build, scan, publish image | Post-MVP | M | M10.2 |
| 10 | M10.4 Deploy (Helm + ArgoCD, doc 20) | Post-MVP | H | M10.3 |
| 11 | M11.1 Security hardening | Post-MVP | H | P10 |
| 11 | M11.2 Database hardening | Post-MVP | H | M10.4 |
| 11 | M11.3 Observability | Post-MVP | H | P9 |
| 11 | M11.4 Reliability | Post-MVP | H | P9 |
| 11 | M11.5 Redis hot paths and RBAC | Post-MVP | H | M11.4 |
| 11 | M11.6 Performance and production readiness review | Post-MVP | M | M11.1–M11.5 |

---

## 3. Cross-cutting conventions (apply from Phase 1)

These fill the gap left by the missing doc 08 (G1) and collect rules spread over docs 03, 14, 15, 16.

| Area | Convention | Source |
|---|---|---|
| Base path | `/v1/...`; tags per feature (`auth`, `routes`, `drivers`, `rides`, `pricing`, `shared-rides`, `payments`). | D4 |
| Success bodies | The resource itself, no envelope. Lists: `{"items": [...], "next_cursor": "..."\|null}`. | doc 15 §B1 (client code) |
| Errors | RFC 9457 `application/problem+json`: `type`, `title`, `status`, `detail`, `instance`, plus `code` (stable `UPPER_SNAKE`), `request_id`, and `errors[]` for validation. | doc 19 (old), doc 14 §9 |
| Not yours | Another user's resource returns **404**, never 403. | doc 14 §1, §3 |
| Money | `{"amount_minor": 34000, "currency": "INR"}`. Never floats. | doc 02 §4, doc 04 §1 |
| Coordinates | `{"lat": 17.44, "lng": 78.35}` validated by `GeoPoint`. Never WKT from clients. | doc 14 §5 |
| Time | ISO-8601 UTC with `Z`. Server time from an injected `Clock`. | doc 15 §4 |
| IDs | UUIDv7 generated in the app (`uuid.uuid7()` from the stdlib). | doc 04 §1 |
| Idempotency | `Idempotency-Key` required on `POST /rides`, `/cancel`, `/accept`, `/start`, `/complete`, `/shared-rides/*`, `/payments*`. Stored in `idempotency_keys`. | doc 16 §7 |
| Pagination | Keyset (cursor) only, default 20, max 100. | doc 04 §3.3 |
| Transactions | Opened only in `controller/`. Conditional updates (`WHERE status = :expected`) or `version` checks on contended aggregates. | doc 03 §2.3, doc 04 §4 |
| Ownership | Enforced in the repository query (`WHERE rider_id = :principal`), not in Python after loading. | doc 14 §3 |
| Domain errors | Raised in `services/`/`controller/` as `DomainError(code=...)`, mapped to HTTP in `api/` only. | doc 03 §2.3 |
| Events | From Phase 5, every state change writes its outbox row in the same transaction (G15). | doc 16 §5 |

---

## Phase 1 — Foundation & Application Infrastructure

**Objective.** Turn the scaffold into an application every later feature can plug into, without
revisiting infrastructure: configuration, DI, DB sessions, error and response standards, logging,
request context, pagination, OpenAPI, test harness, and a compose stack with FastAPI + PostgreSQL + OSRM.

**Depends on:** nothing. **Design refs:** doc 03 §2.2–2.5, doc 12 §1, doc 13 §2.3, doc 14 §5–6, §9, doc 15 §4–5, doc 16 §3 (timeouts).

### Features

- App factory with lifespan-managed resources, router registration, `/v1` prefix.
- Typed settings (`pydantic-settings`, `SecretStr`), per-environment behaviour (`APP_ENV=local|test|dev|prod`).
- Async SQLAlchemy engine (asyncpg), session factory, `UnitOfWork`.
- `DomainError` hierarchy → problem+json; validation errors → 422 problem+json; unknown errors → generic 500.
- structlog JSON logging with request context and secret scrubbing.
- Request ID middleware, timing, contextvars.
- Keyset pagination helper and `Page[T]` response model.
- OpenAPI standards: tags, operation IDs, error schemas, examples, export script.
- `Money`, `GeoPoint`, `Clock`, UUIDv7 id generator.
- Liveness/readiness endpoints.
- Compose: `app`, `postgres`, `osrm` (+ one-shot `osrm-prepare`).
- Test harness: unit, integration (testcontainers PostGIS), API tests; pre-commit; import-linter.

### APIs

| Method | Path | Auth | Response | Notes |
|---|---|---|---|---|
| GET | `/healthz/live` | none | `200 {"status":"ok"}` | No dependency checks (doc 16 §8). |
| GET | `/healthz/ready` | none | `200` or `503` problem+json | `SELECT 1` on DB with a 1 s timeout. OSRM reported but not gating (fallback exists). |
| GET | `/healthz` | none | `200` | Kept as an alias of live for current users of the route. |

### Services / use cases

| Module | Contents |
|---|---|
| `src/utils/settings.py` | `Settings` (DB URL parts from existing env vars, `OSRM_URL`, `APP_ENV`, `LOG_LEVEL`, JWT keys from Phase 2, `DOCS_ENABLED`). |
| `src/utils/db.py` | `create_engine(settings)`, `session_factory`, `statement_timeout=2s`, `idle_in_transaction_session_timeout=10s`, explicit `pool_size`/`max_overflow`. |
| `src/controller/uow.py` | `UnitOfWork` async context manager: begin, commit, rollback, `retry_on_serialization(3)` for `40001`/`40P01` (doc 16 §1). |
| `src/utils/errors.py` | `DomainError(code, message, http_status_hint)`, `NotFound`, `Conflict`, `ValidationFailed`, `Unauthorized`, `Forbidden`, `UpstreamUnavailable`. |
| `src/api/errors.py` | Exception handlers → problem+json. |
| `src/utils/logging.py` | structlog config, `scrub_processor` (keys: `password`, `token`, `authorization`, `refresh_token`, `otp`, `card`). |
| `src/api/middleware.py` | `RequestContextMiddleware` (request id, user id slot, timing, access log event `http.request`). |
| `src/schemas/pagination.py`, `src/utils/cursor.py` | `Page[T]`, `encode_cursor(sort_key, id)`, `decode_cursor`, limit clamp. |
| `src/schemas/money.py` | `Money` with currency check, `+`, `-`, comparisons, `allocate(weights)` (largest remainder). doc 02 §4. |
| `src/schemas/geo.py` | `GeoPoint(lat, lng)` with range validation, frozen. |
| `src/utils/clock.py`, `src/utils/ids.py` | `Clock` protocol + `SystemClock` + `FrozenClock`; `new_id() -> UUID` (UUIDv7). |
| `src/api/deps.py` | `get_settings`, `get_uow`, `get_clock`, `get_ids`, container accessors (D10). |

### Repositories

None yet. Add `src/repositories/base.py` with a small `BaseRepository(session)` helper only if a second repository needs it.

### Database interactions

Readiness probe `SELECT 1`. No schema changes (migrations are complete).

### External integrations

- **OSRM** container: `ghcr.io/project-osrm/osrm-backend` with MLD pipeline (`osrm-extract` → `osrm-partition` → `osrm-customize` → `osrm-routed --algorithm mld`).
- OSM extract: Telangana/Hyderabad, cut with `osmium extract --bbox` (doc 05, doc 20 §6.1). A full India extract needs ~16 GB RAM.

### Tickets

Milestones: **M1.1** = FND-01, 02 · **M1.2** = FND-03, 04, 05, 06, 13 · **M1.3** = FND-07, 08, 09, 10, 11, 12 · **M1.4** = FND-14 · **M1.5** = FND-15 · **M1.6** = FND-16.

| ID | Ticket | Tag | Cx | Depends | Key files |
|---|---|---|---|---|---|
| FND-01 | Verify wheels for `asyncpg`, `psycopg[binary]`, `h3`, `orjson`, `bcrypt` on Python 3.15 (Docker build). If any fail, pin `>=3.13,<3.16` and `python:3.13-slim` in both `pyproject.toml` and `Dockerfile` (doc 12 §1). Write ADR-0001. | MVP | L | — | `pyproject.toml`, `Dockerfile` |
| FND-02 | Add runtime deps `h3`, `orjson`, `structlog`; dev deps `pytest`, `pytest-asyncio`, `pytest-cov`, `pytest-xdist`, `hypothesis`, `testcontainers[postgres]`, `respx`, `mypy`, `ruff`, `black`, `import-linter`. Remove `isort`, `flake8`. Configure tools in `pyproject.toml` (D6). | MVP | L | FND-01 | `pyproject.toml`, `poetry.lock` |
| FND-03 | Project structure: add `src/clients/`, `src/workers/`, `tests/{unit,integration,api,contract,e2e,load}/`, `contracts/{openapi,events}/`, `docs/adr/`. App factory `create_app()` in `src/app.py`, `app = create_app()` kept for `init.sh`. | MVP | L | FND-02 | `src/app.py` |
| FND-04 | Configuration management: `Settings`, `.env.example` additions (`APP_ENV`, `OSRM_URL`, `LOG_LEVEL`, `DOCS_ENABLED`), refuse to start in `prod` with default passwords. | MVP | L | FND-03 | `src/utils/settings.py` |
| FND-05 | DB engine, session factory, `UnitOfWork`, readiness check. | MVP | M | FND-04 | `src/utils/db.py`, `src/controller/uow.py` |
| FND-06 | Dependency injection: `AppContainer` in lifespan (engine, `httpx.AsyncClient` with explicit timeouts, clients), `Depends` providers, override hooks for tests (D10). | MVP | M | FND-05 | `src/api/deps.py`, `src/app.py` |
| FND-07 | Centralised exception handling: `DomainError` hierarchy, problem+json handlers for domain, validation, HTTP, and unhandled errors; no stack traces in responses. | MVP | M | FND-03 | `src/utils/errors.py`, `src/api/errors.py` |
| FND-08 | Logging infrastructure: structlog JSON to stdout, uvicorn log routing, `event=` naming convention, scrub processor + unit test that a password field never reaches output. | MVP | M | FND-03 | `src/utils/logging.py` |
| FND-09 | Request context: `X-Request-ID` accept/generate, contextvars (`request_id`, `user_id`), response header, request duration log. | MVP | L | FND-08 | `src/api/middleware.py` |
| FND-10 | API response standards: `ORJSONResponse` default, `Money`/`GeoPoint` serialization, problem schema; **restore doc 08** with the §3 conventions (G1); add doc 20 to the docs README (G16). | MVP | L | FND-07 | `docs/design/08-api-design.md` |
| FND-11 | Pagination helpers: cursor encode/decode (opaque, base64url JSON), `Page[T]`, limit clamp, invalid-cursor → 422. | MVP | L | FND-10 | `src/schemas/pagination.py`, `src/utils/cursor.py` |
| FND-12 | OpenAPI standards: tags, `operation_id` = function name, `responses=` with problem schema for 4xx/5xx, examples, `DOCS_ENABLED=false` in prod (doc 14 §9), `scripts/export_openapi.py` → `contracts/openapi/openapi.json`. | MVP | L | FND-10 | `src/app.py`, `scripts/export_openapi.py` |
| FND-13 | Health endpoints `/healthz/live`, `/healthz/ready`, `/healthz` alias. | MVP | L | FND-05 | `src/api/health.py` |
| FND-14 | Value objects and utilities: `Money` (+ Hypothesis tests: allocation sums exactly, non-negative, deterministic), `GeoPoint`, `Clock`, UUIDv7 `new_id()`. | MVP | M | FND-02 | `src/schemas/{money,geo}.py`, `src/utils/{clock,ids}.py` |
| FND-15 | Docker Compose: `osrm-prepare` one-shot service + `osrm` service (profile `routing`, healthcheck on `/nearest`), `scripts/osrm/prepare.sh` (download, `osmium extract`, MLD build, idempotent), `OSRM_URL` for `app`, `.gitignore` for `data/osrm/`. App starts without OSRM. | MVP | M | FND-04 | `docker-compose.yml`, `scripts/osrm/prepare.sh` |
| FND-16 | Test harness: `pytest.ini` options, markers (`unit`, `integration`, `api`, `e2e`), session-scoped PostGIS testcontainer running `alembic upgrade head`, per-test transaction rollback (`join_transaction_mode="create_savepoint"`), async API client fixture, factories. `.importlinter` with the contracts in doc 03 §2.4. Fill `.pre-commit-config.yaml` (black, ruff, mypy, gitleaks, end-of-file-fixer, check-yaml). | MVP | M | FND-05 | `tests/conftest.py`, `.importlinter`, `.pre-commit-config.yaml` |

### Testing requirements

| Level | What |
|---|---|
| Unit | `Money` property tests (Hypothesis): `sum(allocate(w)) == total`, all parts ≥ 0, deterministic, currency mismatch raises. `GeoPoint` range validation. Cursor round trip. Scrub processor. |
| Integration | `/healthz/ready` against testcontainers PostGIS. `alembic upgrade head` → `downgrade base` → `upgrade head` succeeds. |
| API | Problem+json shape for a 404 route, a 422 validation error, and a forced 500 (no traceback leaked). `X-Request-ID` echoed. |
| Manual | `docker compose --profile routing up`, then `curl "localhost:5000/route/v1/driving/78.48,17.38;78.44,17.44"` returns a route. |

### Deliverables

- Running app with `/v1` routing, standards, and health checks.
- Compose stack (FastAPI + PostgreSQL + OSRM) that starts from a clean clone.
- Test harness with green example tests; pre-commit and import-linter configured.
- ADR-0001 (Python version), restored doc 08.

### Definition of Done

- [ ] `docker compose --profile routing up` → `/healthz/ready` 200, OSRM answers a route query.
- [ ] `docker compose up` (no routing profile) still starts the app.
- [ ] `pytest -m "unit or integration or api"` green; `lint-imports` green; `pre-commit run --all-files` green.
- [ ] Every error path returns problem+json with `code` and `request_id`.
- [ ] `contracts/openapi/openapi.json` exported and committed.

---

## Phase 2 — Basic Authentication

**Objective.** Riders and drivers can register, log in, refresh sessions with rotation, and read
their profile. **No RBAC**: only an account-type guard (D7).

**Depends on:** Phase 1. **Design refs:** doc 14 §2 (tokens, rotation, reuse detection), §2.4 (password rules), §6 (secrets), doc 04 §3.1–3.2 (`users`, `riders`, `refresh_tokens`).

### Features

- **Registration**: rider (`role=USER`, plus a `riders` row in the same transaction) and driver (`role=DRIVER`; the `drivers` profile is created in Phase 4). Unique email (citext) and unique phone, enforced by DB constraints, with friendly pre-checks.
- **Password security**: bcrypt via `pwdlib` behind `PasswordHasher` (D1); min 10 chars; constant-time verify; dummy-hash verify for unknown users to equalise timing; identical error for unknown user and wrong password.
- **Tokens**: ES256 access JWT (15 min, claims per doc 14 §2.2: `iss`, `aud`, `sub`, `roles`, `jti`, `iat`, `exp`) and refresh JWT (D2: 30 days sliding, stored hashed). Rotation on every refresh. Reuse of a revoked refresh token revokes its whole family.
- **Validation**: `alg` pinned, `aud`/`iss`/`exp` required, 30 s leeway, user must be `ACTIVE`.
- **Current user**: `get_principal` dependency returning `Principal(user_id, role)`. `require_account(role)` guard (D7).

### APIs

| Method | Path | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/v1/auth/register` | none | `{account_type: RIDER\|DRIVER, full_name, email?, phone_number?, password}` (at least one of email/phone) | `201 {user}` | 409 `EMAIL_TAKEN` / `PHONE_TAKEN`, 422 `WEAK_PASSWORD` |
| POST | `/v1/auth/login` | none | `{email\|phone_number, password}` | `200 {access_token, refresh_token, token_type:"bearer", expires_in}` | 401 `INVALID_CREDENTIALS`, 403 `ACCOUNT_SUSPENDED` |
| POST | `/v1/auth/refresh` | none | `{refresh_token}` | `200` same as login (new pair) | 401 `INVALID_REFRESH_TOKEN`, 401 `REFRESH_TOKEN_REUSED` |
| GET | `/v1/auth/me` | bearer | — | `200 {id, account_type, full_name, email, phone_number, status, rider_profile?, driver_profile?}` | 401 |
| POST | `/v1/auth/logout` | bearer | `{refresh_token}` | `204` (revokes that family) | 401 — **Post-MVP (AUTH-09)** |

`account_type` `RIDER` maps to stored `UserRole.USER`. `ADMIN` can't be self-registered.

### Services / use cases

| Layer | Module | Functions |
|---|---|---|
| services (pure) | `services/auth.py` | `validate_password_policy`, `normalize_email`, `normalize_phone` (E.164 regex), `build_access_claims`, `build_refresh_claims`, `is_refresh_reuse(row)` |
| clients | `clients/password_hasher.py` | `PasswordHasher` protocol, `BcryptPasswordHasher` (`pwdlib`) |
| clients | `clients/jwt_codec.py` | `JwtCodec.encode(claims)`, `.decode(token, typ)`; keys from `Settings` (`JWT_PRIVATE_KEY`, `JWT_PUBLIC_KEY` as `SecretStr` PEM), `kid` header |
| controller | `controller/auth.py` | `register(cmd)`, `login(cmd)`, `refresh(token, user_agent)`, `get_me(principal)`, `logout(token)` |
| api | `api/auth.py`, `api/deps.py` | routers; `get_principal`, `require_account` |

### Repositories

| Module | Methods |
|---|---|
| `repositories/users.py` | `add_user`, `add_rider`, `get_by_email`, `get_by_phone`, `get_by_id`, `exists_email`, `exists_phone` |
| `repositories/refresh_tokens.py` | `add(id, user_id, family_id, token_hash, expires, user_agent)`, `get_for_update(id)`, `revoke(id, replaced_by)`, `revoke_family(family_id)` |

### Database interactions

- `INSERT users` (+ `riders`) in one transaction; catch `UniqueViolation` on the email/phone constraints → 409 (race-safe, the constraint is the source of truth).
- Refresh: `SELECT ... FROM refresh_tokens WHERE id = :jti FOR UPDATE` → compare `token_hash` → `UPDATE revoked_datetime, replaced_by` → `INSERT` new row, same `family_id`. Reuse → `UPDATE ... SET revoked_datetime = now() WHERE family_id = :f AND revoked_datetime IS NULL`.
- Indexes relied on: active-tokens-by-user, by-family (doc 04 §3.1).

### External integrations

None. Local key pair generated by `scripts/dev/gen_jwt_keys.py` into `.env` (gitignored).

### Tickets

Milestones: **M2.1** = AUTH-01, 02, 03, 04 · **M2.2** = AUTH-05, 06, 07, 08, 10 · **M2.3** = AUTH-09.

| ID | Ticket | Tag | Cx | Depends |
|---|---|---|---|---|
| AUTH-01 | Auth schemas (register/login/refresh/token/me DTOs, `extra="forbid"`), E.164 + email normalisation, password policy (pure + unit tests). | MVP | L | FND-14 |
| AUTH-02 | `PasswordHasher` port + bcrypt adapter; dummy-hash timing equaliser. | MVP | L | AUTH-01 |
| AUTH-03 | `repositories/users.py` + integration tests (unique email case-insensitive, unique phone, concurrent duplicate registration → one wins). | MVP | M | FND-16 |
| AUTH-04 | `register` use case + `POST /v1/auth/register` (rider creates `riders` row; driver creates user only). | MVP | M | AUTH-02, AUTH-03 |
| AUTH-05 | `JwtCodec` (ES256, `kid`, pinned alg/aud/iss, required claims) + key generation script + settings. | MVP | M | FND-04 |
| AUTH-06 | `login` use case + endpoint: issue access + refresh, persist hashed refresh, `ACCOUNT_SUSPENDED` check. | MVP | M | AUTH-04, AUTH-05 |
| AUTH-07 | `refresh` use case + endpoint: rotation, reuse detection → family revoke, expiry, user status re-check. | MVP | H | AUTH-06 |
| AUTH-08 | `get_principal`, `require_account`, `GET /v1/auth/me`; bearer security scheme in OpenAPI. | MVP | M | AUTH-05 |
| AUTH-09 | `POST /v1/auth/logout` (revoke family) and the 10 s benign-race grace window (doc 14 §2.3). | Post-MVP | L | AUTH-07 |
| AUTH-10 | Replace token bodies in logs with `jti` only; scrub test covering `Authorization` header. | MVP | L | AUTH-08 |

### Testing requirements

| Level | What |
|---|---|
| Unit | Password policy; normaliser edge cases; claims builder; `JwtCodec` rejects `alg=none`, HS256-signed tokens, wrong `aud`/`iss`, expired tokens, refresh token used as access (and vice versa). |
| Integration | Duplicate email differing only in case → 409; concurrent registrations with the same phone → exactly one 201; refresh rotation writes `replaced_by`; reuse revokes the family. |
| API | Full flow: register → login → me → refresh → old refresh reused → 401 and new refresh now also 401. Unknown user and wrong password return byte-identical bodies. Rider calling a `require_account(DRIVER)` test route → 403 `ACCOUNT_TYPE_NOT_ALLOWED`. |
| Security | No password/token appears in captured logs during the API flow test. |

### Deliverables

Users can register (rider/driver), log in, refresh sessions with rotation, and view their profile.

### Definition of Done

- [ ] All MVP tickets done; API flow test green.
- [ ] Reuse-detection test green.
- [ ] OpenAPI shows the bearer scheme and every auth error code.
- [ ] Secrets are `SecretStr`; `.env.example` has placeholders only.

**Carry-over:** RBAC permission matrix → HARD-21. Login rate limiting (needs Redis) → HARD-03. Logout-all with access-token invalidation → schema gap S1.

---

## Phase 3 — Geospatial Foundation

**Objective.** Pure H3 and geometry helpers, an OSRM-backed routing adapter with a deterministic
fallback, and estimate APIs. This is everything later phases need to reason about location.

**Depends on:** Phase 1 (M1.4, M1.5). Independent of Phase 2 (estimate endpoints add auth once Phase 2 lands).
**Design refs:** doc 05 (all), doc 06 §3 Phase 1–2, doc 10 §3.6 (ETA cache keys), doc 16 §1, §3 (OSRM retry/breaker/fallback), doc 20 §6.1, §6.3.

### Features

- **H3 helpers** (h3 v4 API): `to_cell(point, res)`, `k_ring(cell, k)`, `neighbors(cell)`, `expanding_rings(cell, k_max)` (yields ring-by-ring for radius expansion), `ring_radius_m(res, k)`, `region_of(cell)` (res-5 parent; Kafka key later), `cell_center(cell)`.
- **Geometry**: haversine distance, initial bearing, bearing difference with 0/360 wraparound.
- **OSRM client** behind `TravelTimeOracle`: `route(a, b)` → `Route(distance_m, duration_s, polyline)`, `table(sources, destinations)` → duration/distance matrices (one call, doc 05 §4.3).
- **`HaversineOracle`**: straight-line × 1.35 at 25 km/h, used in unit tests and as the fallback (doc 16 §3).
- **Distance calculator** and **ETA calculator** (pure): road vs straight-line distance, ETA = route duration + configurable pickup buffer, `eta_quality = "routed" | "estimated"`.
- **Route service** (controller): choose OSRM, fall back on timeout/5xx, return quality flag.
- **Service area** config: cities with bbox, UTM SRID (HYD 32644), currency, default vehicle category (G11).

### APIs

| Method | Path | Auth | Query | Response | Errors |
|---|---|---|---|---|---|
| GET | `/v1/routes/estimate` | bearer | `pickup_lat, pickup_lng, dropoff_lat, dropoff_lng` | `200 {distance_m, duration_s, polyline, eta_quality, pickup_h3_r9, dropoff_h3_r9, city_code}` | 422 invalid coords, 422 `OUT_OF_SERVICE_AREA`, 422 `SAME_PICKUP_DROPOFF` |
| GET | `/v1/distance/estimate` | bearer | `from_lat, from_lng, to_lat, to_lng` | `200 {road_distance_m, straight_line_m, duration_s, eta_quality}` | same as above |

Both are rate-limited in HARD-03 (scraping, doc 01 §1.5).

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/geo.py` | haversine, bearing, bearing delta, H3 helpers, `ring_radius_m` |
| services | `services/routing.py` | `DistanceCalculator`, `EtaCalculator`, `TravelTimeOracle` protocol, `HaversineOracle`, `Route`/`Matrix` dataclasses |
| clients | `clients/osrm.py` | `OsrmClient(httpx.AsyncClient)`: `/route/v1/driving`, `/table/v1/driving`; 150 ms per attempt, 400 ms total, 2 attempts (tenacity, doc 16 §1); `asyncio.Semaphore` bulkhead (doc 16 §3) |
| utils | `utils/cities.py` | `City(code, bbox, srid, currency, timezone, default_vehicle_category)`; `resolve_city(point)` |
| controller | `controller/routes.py` | `estimate_route(pickup, dropoff)`, `estimate_distance(a, b)` with fallback |
| api | `api/routes.py` | the two GET endpoints |

### Repositories

None (stateless). Route cache in Redis comes in M3.4/HARD.

### Database interactions

None.

### External integrations

OSRM `osrm-routed` (MLD) from FND-15. Coordinates are sent as `lng,lat`. Test the order explicitly.

### Tickets

Milestones: **M3.1** = GEO-01, 02 · **M3.2** = GEO-03, 04, 05, 08 · **M3.3** = GEO-06, 07 · **M3.4** = GEO-09, 10.

| ID | Ticket | Tag | Cx | Depends |
|---|---|---|---|---|
| GEO-01 | `services/geo.py`: haversine, bearing, wraparound delta + unit tests (known city pairs, antipodal and 359°/1° cases). | MVP | L | FND-14 |
| GEO-02 | H3 helpers: cell, k-ring, neighbors, expanding rings, ring radius, region parent + unit tests (ring sizes 1, 7, 19, 37; parent resolution). | MVP | L | FND-14 |
| GEO-03 | `TravelTimeOracle` protocol, `HaversineOracle`, `DistanceCalculator`, `EtaCalculator` + unit tests. | MVP | L | GEO-01 |
| GEO-04 | `OsrmClient` route + table with timeouts, retries, bulkhead; `respx` tests for success, timeout, 5xx, `NoRoute`, lng/lat ordering. | MVP | M | GEO-03, FND-06 |
| GEO-05 | `controller/routes.py` with OSRM-then-fallback policy and `eta_quality`; register client in `AppContainer`. | MVP | M | GEO-04 |
| GEO-06 | Service-area config (`utils/cities.py`) for HYD; `OUT_OF_SERVICE_AREA`, `SAME_PICKUP_DROPOFF` validation (doc 01 §1.3). | MVP | L | GEO-01 |
| GEO-07 | `GET /v1/routes/estimate`, `GET /v1/distance/estimate` + API tests (OSRM faked via dependency override). | MVP | M | GEO-05, GEO-06 |
| GEO-08 | One smoke test against the real OSRM container (`@pytest.mark.osrm`, skipped when not running). | MVP | L | GEO-07 |
| GEO-09 | ETA/route cache keyed on H3 cells (doc 10 §3.6), in-process LRU first and Redis later (HARD-17). | Post-MVP | M | GEO-05 |
| GEO-10 | Circuit breaker around OSRM, `circuit_breaker_state` gauge, Pool offering disabled while open (doc 16 §3). | Post-MVP | M | GEO-05 |

### Testing requirements

| Level | What |
|---|---|
| Unit | All pure helpers; `HaversineOracle` determinism; ETA calculator with buffer; bearing wraparound. Property: `haversine(a,b) == haversine(b,a)`, `≥ 0`, triangle inequality. |
| Integration | `OsrmClient` against `respx` recorded responses (doc 15 §4). Real-OSRM smoke test (opt-in marker). |
| API | Estimate endpoints: happy path, fallback path (`eta_quality="estimated"`), outside service area, same pickup/dropoff. |

### Deliverables

The application can calculate routes, estimate distance and ETA, and generate H3 indexes, with a
deterministic fallback when OSRM is unavailable.

### Definition of Done

- [ ] Both endpoints work against the compose OSRM, and fall back when the `osrm` service is stopped.
- [ ] `services/geo.py` and `services/routing.py` ≥ 95% coverage; no I/O imports (import-linter).
- [ ] lng/lat ordering covered by a test.

---

## Phase 4 — Driver Registration & Eligible Driver Discovery

**Objective.** Driver accounts get a profile and an active vehicle, go online/offline, stream
locations, and the system can find eligible nearby drivers, ranked by road ETA.

**Depends on:** Phase 2 (driver accounts, guard), Phase 3 (H3, OSRM table, service area).
**Design refs:** doc 04 §3.2, §3.6; doc 05 §3, §4.1, §4.3, §8; doc 06 §3 Phase 1; doc 10 §3.1 (future Redis path); doc 14 §1 (driver GPS tampering), doc 01 §1.5 (don't expose driver positions).

### Features

- **Driver profile**: create (`city_code`, `license_number`, first vehicle), update (vehicle details, city), **activate/deactivate** = `drivers.availability` `ACTIVE`/`INACTIVE` (D5). Activation requires exactly one active vehicle (`ix_one_active_vehicle_per_driver`).
- **Vehicle**: `number_plate` unique, `seats` 1–8 (default 4; rider capacity = `seats − 1` per doc 20 §6.1 — confirm in DRV-01), `category`.
- **Availability**: `ONLINE` upserts `driver_locations` with `AVAILABLE` and the current location; `OFFLINE` deletes the row. Refused while `ON_TRIP`. Only `ACTIVE` profiles can go online.
- **Location ingestion**: batched pings, coordinate validation, out-of-order guard (`recorded_datetime` monotonic), impossible speed rejection (> 50 m/s from the previous ping), `driver_locations_rejected` counter.
- **H3 index**: computed per ping (`h3_r8`, `h3_r9`) and returned/logged. Persisted only after schema gap S2 is resolved. Until then, H3 drives the search schedule (below).
- **Eligible driver search** (`find_eligible_drivers`, a controller function also used by dispatch):
  1. `cell = to_cell(pickup, 8)`; for `k = 1..K_MAX` (default 1..4) compute `radius = ring_radius_m(8, k)`.
  2. PostGIS query per step: `availability = 'AVAILABLE'`, `city_code = :city`, `received_datetime > now() - 30 s`, `ST_DWithin(location, :pickup, :radius)`, joined to `drivers.availability = 'ACTIVE'` and an active vehicle with `seats - 1 >= :seats`, excluding `:excluded_driver_ids`, `ORDER BY location <-> :pickup LIMIT :k`. Stop expanding once ≥ `MIN_CANDIDATES` (default 5) are found.
  3. Rank the top N (≤ 20) by **OSRM `table` ETA** (one call), tie-break on distance (doc 05 §4.3). Fallback: haversine ETA.
  4. Return `EligibleDriver(driver_id, vehicle_id, seats, distance_m, eta_s, h3_r8)`.

### APIs

| Method | Path | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/v1/drivers` | driver | `{city_code, license_number, vehicle:{number_plate, make, model, seats, category}}` | `201 {driver}` | 409 `DRIVER_PROFILE_EXISTS`, `LICENSE_TAKEN`, `PLATE_TAKEN`; 422 |
| PATCH | `/v1/drivers` | driver | any of `{city_code, vehicle:{...}, availability: ACTIVE\|INACTIVE}` | `200 {driver}` | 404 `DRIVER_PROFILE_NOT_FOUND`, 409 `NO_ACTIVE_VEHICLE`, 409 `DRIVER_ON_TRIP` |
| GET | `/v1/drivers/me` | driver | — | `200 {driver, vehicle, online_status}` | 404 |
| POST | `/v1/drivers/availability` | driver | `{status: ONLINE\|OFFLINE, location?:GeoPoint, heading_deg?, accuracy_m?}` | `200 {online_status, h3_r9}` | 409 `PROFILE_INACTIVE`, 409 `DRIVER_ON_TRIP`, 422 `OUT_OF_SERVICE_AREA` |
| POST | `/v1/drivers/locations` | driver | `{pings:[{lat,lng,heading_deg?,speed_mps?,accuracy_m?,recorded_at}]}` (≤ 10) | `202 {accepted, rejected}` | 409 `DRIVER_OFFLINE` |
| GET | `/v1/drivers/eligible` | bearer | `lat, lng, seats=1, limit=5` | `200 {count, nearest_eta_s, cells:[h3_r8...]}` | 422 |

`GET /drivers/eligible` returns **no driver ids or exact positions** to clients (doc 01 §1.5).
A `debug=true` flag returning full candidates is honoured only when `APP_ENV in (local, test)`.
Dispatch calls the controller function directly, not the HTTP endpoint.

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/drivers.py` | `can_activate(profile, vehicles)`, `can_go_online(profile, location_row)`, rider capacity from seats |
| services | `services/tracking.py` | `validate_ping(prev, ping, clock)` → accept/reject reason (speed, monotonic time, accuracy, future timestamp) |
| services | `services/dispatch_ranking.py` | `rank_candidates(candidates, etas)` (pure, deterministic tie-breaks) |
| controller | `controller/drivers.py` | `create_profile`, `update_profile`, `get_my_profile` |
| controller | `controller/tracking.py` | `set_availability`, `ingest_locations`, `find_eligible_drivers(pickup, seats, city, exclude)` |
| api | `api/drivers.py` | endpoints above |

### Repositories

| Module | Methods |
|---|---|
| `repositories/drivers.py` | `add_driver`, `get(user_id)`, `update`, `add_vehicle`, `get_active_vehicle`, `set_vehicle_active` |
| `repositories/tracking.py` | `upsert_location` (`ON CONFLICT (driver_id) DO UPDATE ... WHERE excluded.recorded_datetime > driver_locations.recorded_datetime`), `delete_location`, `get_location`, `set_location_availability`, `nearest_available(pickup, radius_m, city, seats, exclude, limit)` |

### Database interactions

- `drivers`, `vehicles`: inserts in one transaction; unique violations → 409.
- `driver_locations`: upsert with out-of-order guard; partial GiST `WHERE availability = 'AVAILABLE'` (doc 04 §3.6). **Run `EXPLAIN (ANALYZE, BUFFERS)` on `nearest_available` and save the plan in `docs/notes/driver-knn-plan.md`** (index scan expected; doc 05 §4.1).
- Never cast the column (`location::geography` is already the column type; doc 05 §2 "#1 PostGIS bug").

### External integrations

OSRM `table` for ETA ranking (Phase 3 client).

### Tickets

Milestones: **M4.1** = DRV-01, 02, 03, 04 · **M4.2** = DRV-05, 06, 11 · **M4.3** = DRV-07, 08, 09 · **M4.4** = DRV-10.

| ID | Ticket | Tag | Cx | Depends |
|---|---|---|---|---|
| DRV-01 | Driver/vehicle schemas; pure activation rules; confirm and document `rider_capacity = seats - 1`. | MVP | L | AUTH-08 |
| DRV-02 | `repositories/drivers.py` + integration tests (unique plate/licence, one active vehicle). | MVP | M | DRV-01 |
| DRV-03 | `POST /v1/drivers`, `GET /v1/drivers/me` (driver guard; one profile per user). | MVP | M | DRV-02 |
| DRV-04 | `PATCH /v1/drivers` incl. activate/deactivate (deactivate refused while on trip; deactivation also takes the driver offline). | MVP | M | DRV-03 |
| DRV-05 | Ping validation (pure) + `POST /v1/drivers/locations` + out-of-order upsert. | MVP | M | DRV-03, GEO-02 |
| DRV-06 | `POST /v1/drivers/availability` (online/offline, D5). | MVP | M | DRV-05 |
| DRV-07 | `nearest_available` repository query with H3-driven radius expansion + `EXPLAIN` note. | MVP | H | DRV-06, GEO-02 |
| DRV-08 | `find_eligible_drivers` controller: expansion, OSRM table ranking, fallback, exclusions. | MVP | H | DRV-07, GEO-05 |
| DRV-09 | `GET /v1/drivers/eligible` (fuzzed public response, debug mode in local/test only). | MVP | L | DRV-08 |
| DRV-10 | `scripts/driver_bot.py`: register/login a seeded driver, create profile, go online, drive along an OSRM route posting pings every 4 s. Seed script `scripts/seed_drivers.py`. | MVP | L | DRV-06 |
| DRV-11 | Stale-driver sweep is implicit (30 s filter). Add an hourly cleanup deleting `driver_locations` rows older than 1 h. | Post-MVP | L | DRV-06 |

### Testing requirements

| Level | What |
|---|---|
| Unit | Ping validation (speed > 50 m/s rejected, older timestamp rejected, future timestamp > 30 s rejected); activation rules; ranking determinism. |
| Integration | KNN ordering; stale driver (> 30 s) excluded; inactive profile excluded; insufficient seats excluded; excluded ids excluded; out-of-order ping ignored; radius expansion stops at `MIN_CANDIDATES`; plan uses the partial GiST index (assert on `EXPLAIN` text). |
| API | Rider calling driver endpoints → 403; going online while `INACTIVE` → 409; eligible endpoint never returns driver ids outside local/test. |
| Manual / E2E | Two `driver_bot`s; `GET /v1/drivers/eligible?debug=true` returns the nearer one first. |

### Deliverables

Drivers can create profiles, activate, go online, and stream locations. The system efficiently
finds eligible nearby drivers, ranked by road ETA.

### Definition of Done

- [ ] All MVP tickets done; KNN plan note committed.
- [ ] Two-bot demo returns the nearest driver first.
- [ ] `find_eligible_drivers` has integration coverage for every filter.

**Carry-over:** Redis GEO hot path + benchmark ADR → HARD-17. H3 equality filter → schema gap S2.

---

## Phase 5 — Ride Creation & Ride Lifecycle

**Objective.** Riders create solo rides, the system dispatches to an eligible driver who accepts or
rejects, and the ride moves through arrival, start, completion, or cancellation, with every
transition guarded, idempotent, and event-emitting.

**Depends on:** Phase 4 (eligible drivers), **Phase 6 M6.1** (quotes, G2), Phase 2 (principal).
**Design refs:** doc 02 §1 (Ride ≠ Trip), §3.1–3.2 (aggregates, invariants, transition table), doc 03 §4.1 (sequence), doc 04 §3.3–3.4, §3.9, doc 06 §7 step 1 (solo dispatch), doc 10 §3.1 (offer lock rationale), doc 14 §3 (ownership), doc 16 §4 (dispatch saga), §7 (idempotency).

### 5.0 State model (requested names → stored values, D3)

| Requested lifecycle state | Stored `RideStatus` | `TripStatus` | Stop status |
|---|---|---|---|
| REQUESTED | `REQUESTED` (transient, same tx) | — | — |
| SEARCHING | `MATCHING` | — | — |
| DRIVER_ASSIGNED (offer sent) | `DRIVER_OFFERED` | `DISPATCHING` | pickup/dropoff `PLANNED` |
| DRIVER_ACCEPTED | `DRIVER_ASSIGNED` | `EN_ROUTE` | `PLANNED` |
| DRIVER_ARRIVED | `DRIVER_ARRIVED` | `EN_ROUTE` | pickup `ARRIVED` |
| RIDE_STARTED | `IN_PROGRESS` | `IN_PROGRESS` | pickup `COMPLETED` |
| COMPLETED | `COMPLETED` | `COMPLETED` (when no stops remain) | dropoff `COMPLETED` |
| CANCELLED | `CANCELLED` | `CANCELLED` (solo) | remaining `SKIPPED` |
| *(terminal, extra)* | `NO_DRIVERS` | — | — |
| *(terminal, Post-MVP)* | `NO_SHOW` | — | — |

**Allowed ride transitions** (implemented as an explicit set in `services/ride_state.py`; anything else raises `InvalidStateTransition` → 409):

```
REQUESTED       → MATCHING | CANCELLED
MATCHING        → DRIVER_OFFERED | NO_DRIVERS | CANCELLED        (+ PROPOSED in M7.6)
DRIVER_OFFERED  → DRIVER_ASSIGNED | MATCHING (reject/timeout) | CANCELLED
DRIVER_ASSIGNED → DRIVER_ARRIVED | MATCHING (driver cancels) | CANCELLED
DRIVER_ARRIVED  → IN_PROGRESS | CANCELLED | NO_SHOW (Post-MVP)
IN_PROGRESS     → COMPLETED
```

**Offer model without a `driver_offers` table (G7):** an offer is a `trips` row in `DISPATCHING`
for that driver + the ride in `DRIVER_OFFERED` + a `scheduled_jobs` row `EXPIRE_DRIVER_OFFER`
(run at +15 s). Previously tried drivers = drivers of `CANCELLED` trips that have stops for this
ride, so exclusions and attempt counts are derived from data. `ix_one_active_trip_per_driver`
(which includes `DISPATCHING`) guarantees **one offer per driver at a time**.

### Features

- **Ride creation**: pickup, dropoff, seats (1–2), product `SOLO_RIDE` (`POOL_RIDE` returns 422 `POOL_NOT_AVAILABLE` until Phase 7). Uses a `quote_id`, or creates a quote inline (D9). Service-area check, quote ownership/expiry/point match (≤ 50 m), `pickup_h3_r9`, `solo_distance_m`/`solo_duration_s` from the quote, `max_pickup_datetime` (now + 10 min).
- **Dispatch** (D8): `find_eligible_drivers` → for each candidate try to create a `DISPATCHING` trip with two stops (savepoint; a unique violation on the driver → next candidate) → set driver location `ON_TRIP` → ride `DRIVER_OFFERED` → schedule expiry. Max attempts 3, max wait 5 min → `NO_DRIVERS`.
- **Accept/Reject/Timeout**: accept → trip `EN_ROUTE`, ride `DRIVER_ASSIGNED`. Reject or expiry → trip `CANCELLED`, stops `SKIPPED`, driver `AVAILABLE`, ride `MATCHING`, re-dispatch excluding tried drivers.
- **Arrive/Start/Complete**: stop transitions. Each completion writes a `trip_segments` row: deadhead (from `NULL` → pickup, onboard `[]`) on start, pickup → dropoff (onboard `[ride]`) on complete. Uses planned distance/duration for now (doc 07 §4 notes the real path comes later).
- **Cancellation**: rider (any pre-`IN_PROGRESS` state) or driver (after accept → ride back to `MATCHING` and re-dispatch). `CancellationPolicy` decides `FREE` vs `FEE` (fee amount in Phase 6, FARE-07).
- **Reads**: ride by id (rider owner or assigned driver), active ride, history (keyset), driver's current offer and active trip (G12).
- **Idempotency**: `Idempotency-Key` on all ride POSTs (doc 16 §7).
- **Outbox**: every transition writes its event row in the same transaction (G15, relay in Phase 9).
- **Scheduler worker** for `scheduled_jobs` (`FOR UPDATE SKIP LOCKED`).

### APIs

| Method | Path | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/v1/rides` | rider + Idempotency-Key | `{pickup, dropoff, seats=1, product="SOLO_RIDE", quote_id?}` | `202 {ride}` (status after dispatch attempt) | 409 `ACTIVE_RIDE_EXISTS`, 410 `QUOTE_EXPIRED`, 422 `QUOTE_MISMATCH`, `OUT_OF_SERVICE_AREA`, `POOL_NOT_AVAILABLE` |
| GET | `/v1/rides/{id}` | rider owner or trip driver | — | `200 {ride, trip?, driver?, vehicle?, stops[]}` | 404 |
| GET | `/v1/rides` | rider | `cursor, limit` | `200 Page[RideSummary]` | 422 |
| GET | `/v1/rides/active` | rider | — | `200 {ride}` / `204` | — |
| POST | `/v1/rides/{id}/accept` | driver (offered) + Idempotency-Key | — | `200 {ride, trip}` | 404, 409 `OFFER_EXPIRED`, `INVALID_STATE` |
| POST | `/v1/rides/{id}/reject` | driver (offered) | `{reason?}` | `200 {status:"REJECTED"}` | 404, 409 `OFFER_EXPIRED` |
| POST | `/v1/rides/{id}/arrive` | trip driver | `{location?}` | `200 {ride}` | 404, 409 `INVALID_STATE` |
| POST | `/v1/rides/{id}/start` | trip driver + Idempotency-Key | — | `200 {ride}` | 404, 409 |
| POST | `/v1/rides/{id}/complete` | trip driver + Idempotency-Key | `{location?}` | `200 {ride}` (fare added in Phase 6) | 404, 409 |
| POST | `/v1/rides/{id}/cancel` | rider owner or trip driver + Idempotency-Key | `{reason}` | `200 {ride, cancellation:{policy, fee?}}` | 404, 409 `INVALID_STATE` |
| GET | `/v1/drivers/me/offer` | driver | — | `200 {ride_id, pickup, dropoff, eta_s, expires_at}` / `204` | — |
| GET | `/v1/drivers/me/trip` | driver | — | `200 {trip, stops[]}` / `204` | — |

"Not yours" → 404 in every row (doc 14 §3). Idempotent replays return the original status and body.

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/ride_state.py` | `ALLOWED_RIDE`, `ALLOWED_TRIP`, `ALLOWED_STOP`; `transition(entity, to)`; domain errors |
| services | `services/trip_plan.py` | `TripPlan` with ordered stops (written for N riders now, solo uses 2): `insert`, `remove_ride`, `seats_occupied_after(i)`, `check_invariants()` (pickup before dropoff, capacity, completed stops frozen) — doc 02 §3.1 |
| services | `services/cancellation.py` | `CancellationPolicy.decide(ride_status, actor, accepted_at, now) -> FREE \| FEE` |
| services | `services/events.py` | Builders for integration event payloads (doc 09 §6 shapes), `event_id` = UUIDv7 |
| controller | `controller/rides.py` | `request_ride`, `get_ride`, `list_rides`, `get_active_ride`, `cancel_ride` |
| controller | `controller/dispatch.py` | `dispatch_ride`, `accept_offer`, `reject_offer`, `expire_offer` |
| controller | `controller/trips.py` | `arrive`, `start_ride`, `complete_ride`, `get_driver_offer`, `get_driver_trip` |
| controller | `controller/idempotency.py` | `run_idempotent(user_id, key, request_hash, handler)` (doc 16 §7 sketch) |
| workers | `workers/scheduler.py` | job loop + handler registry (`EXPIRE_DRIVER_OFFER` now, `EXPIRE_MATCH_PROPOSAL` in M7.6) |
| api | `api/rides.py`, `api/drivers.py` (offer/trip reads) | |

### Repositories

| Module | Methods |
|---|---|
| `repositories/rides.py` | `add`, `get_for_rider(id, rider_id)`, `get_for_driver(id, driver_id)`, `get_for_update(id)`, `update_status(id, expected, new, **fields)` (conditional update, bumps `version`), `list_history(rider_id, cursor, limit)`, `get_active(rider_id)`, `tried_driver_ids(ride_id)` |
| `repositories/trips.py` | `add_trip`, `add_stops`, `get_for_update(id)`, `update_status(id, expected_version, ...)`, `get_active_for_driver`, `add_segment`, `set_stop_status` |
| `repositories/scheduled_jobs.py` | `schedule(type, payload, run_at)`, `claim_due(limit)` (SKIP LOCKED), `complete`, `fail` |
| `repositories/idempotency.py` | `try_insert_in_progress`, `get`, `complete` |
| `repositories/outbox.py` | `add(event)` |
| `repositories/pricing.py` (from M6.1) | `get_quote_for_rider` |

### Database interactions

| Table | Operation | Guarantee relied on |
|---|---|---|
| `rides` | insert, conditional status updates, keyset history | `ix_one_active_ride_per_rider` → 409; `ix_rides_rider_history` for pagination |
| `trips` | insert `DISPATCHING`, `version` bump on every change | `ix_one_active_trip_per_driver` → one offer/trip per driver |
| `trip_stops` | insert 2 stops, status updates | `uq_trip_stops_ride_stop_type`, deferrable `(trip_id, stop_sequence)` |
| `trip_segments` | insert on stop completion | `UNIQUE (trip_id, seq)` makes retries safe |
| `driver_locations` | `availability` `AVAILABLE` ↔ `ON_TRIP` in the **same transaction** as the trip change (doc 10 §3.1) | |
| `fare_quotes` | read (ownership, expiry) | |
| `scheduled_jobs` | insert on offer; claim with `FOR UPDATE SKIP LOCKED` | `ix_scheduled_jobs_pending_run_at` |
| `idempotency_keys` | insert/complete, ideally in the handler's transaction | PK `(user_id, key)` |
| `outbox` | insert per transition | `event_id` unique |

Isolation: `READ COMMITTED` + `SELECT ... FOR UPDATE` on the ride for transitions + `version` on trips (doc 04 §4).

### External integrations

OSRM (`table` via `find_eligible_drivers`, `route` for inline quotes). No Kafka yet.

### Tickets

Milestones: **M5.1** = RIDE-01, 02, 03, 04 · **M5.2** = RIDE-05, 06, 07 · **M5.3** = RIDE-08, 10 · **M5.4** = RIDE-09, 12, 14, 17 · **M5.5** = RIDE-11, 13, 15, 16.

| ID | Ticket | Tag | Cx | Depends |
|---|---|---|---|---|
| RIDE-01 | `services/ride_state.py` transition tables + Hypothesis `RuleBasedStateMachine` test (no illegal state reachable, terminal states absorbing). | MVP | M | FND-14 |
| RIDE-02 | `services/trip_plan.py` (N-stop plan, invariants) + unit/property tests. Reused by Phase 7. | MVP | H | FND-14 |
| RIDE-03 | `services/cancellation.py` policy + tests. | MVP | L | RIDE-01 |
| RIDE-04 | Repositories `rides`, `trips`, `outbox` + integration tests (active-ride uniqueness under two concurrent inserts, active-trip uniqueness, conditional update returns 0 rows on stale status). | MVP | H | RIDE-01 |
| RIDE-05 | `request_ride` (quote validation or inline quote, D9) + `POST /v1/rides`. | MVP | H | RIDE-04, FARE-04 |
| RIDE-06 | `dispatch_ride`: candidate loop with savepoints, driver `ON_TRIP`, `DRIVER_OFFERED`, schedule expiry, `NO_DRIVERS` after max attempts/max wait. | MVP | H | RIDE-05, DRV-08 |
| RIDE-07 | `workers/scheduler.py` + `scheduled_jobs` repository; `init.sh` gets `SERVICE_MODE=WORKER`; compose `scheduler` service (same image). | MVP | M | RIDE-04 |
| RIDE-08 | `accept_offer`, `reject_offer`, `expire_offer` (idempotent no-op when the trip already moved on) + endpoints. | MVP | H | RIDE-06, RIDE-07 |
| RIDE-09 | `arrive`, `start_ride`, `complete_ride` with stop/segment writes, trip completion, driver back to `AVAILABLE`. | MVP | M | RIDE-08 |
| RIDE-10 | `GET /v1/drivers/me/offer`, `GET /v1/drivers/me/trip` (G12). | MVP | L | RIDE-08 |
| RIDE-11 | `GET /v1/rides/{id}` (ownership in query), `GET /v1/rides` (keyset), `GET /v1/rides/active`. | MVP | M | RIDE-04, FND-11 |
| RIDE-12 | `cancel_ride` for rider and driver paths; pending offer job becomes a no-op. | MVP | M | RIDE-09, RIDE-03 |
| RIDE-13 | Idempotency (`controller/idempotency.py` + repository), wired to every ride POST; same key + different body → 409 `IDEMPOTENCY_KEY_REUSED`; in-progress duplicate → 409 + `Retry-After: 1`. | MVP | M | RIDE-05 |
| RIDE-14 | `scripts/rider_bot.py` (quote → request → poll) and driver bot offer handling (poll offer → accept → arrive → start → complete). | MVP | M | RIDE-09, DRV-10 |
| RIDE-15 | Outbox writes for `RIDE_REQUESTED`, `RIDE_MATCHED` (offer committed), `RIDE_ACCEPTED`, `RIDE_STARTED`, `RIDE_COMPLETED` using `services/events.py` payload builders (doc 09 §6). Missing types (arrived, cancelled) logged as `event=outbox.unmapped` until S3. | MVP | M | RIDE-04 |
| RIDE-16 | Reconciliation job: rides stuck in `MATCHING` or `DRIVER_OFFERED` past max wait → `NO_DRIVERS`, driver availability restored (doc 16 §8). | Post-MVP | M | RIDE-07 |
| RIDE-17 | No-show: wait timer after `DRIVER_ARRIVED` (pool 1–2 min, solo configurable) → `NO_SHOW` + fee (doc 01 §1.2). | Post-MVP | M | RIDE-09 |

### Testing requirements

| Level | What |
|---|---|
| Unit | State machine property test; `TripPlan` invariants (capacity at every index, pickup before dropoff, completed stops frozen); cancellation policy table; event payload builders match JSON examples in doc 09 §6. |
| Integration | Two simultaneous `request_ride` calls by one rider → exactly one ride. Two rides racing for one driver → one offer, the other ride goes to the next candidate. Accept after expiry → 409. Expiry job runs twice → second is a no-op. Scheduler with two workers never processes one job twice. Every transition writes exactly one outbox row in the same transaction (rollback → no row). |
| API | Full lifecycle via HTTP with fakes for OSRM: request → accept → arrive → start → complete. Ownership matrix: rider B gets 404 on rider A's ride; another driver gets 404. Idempotent replay of `POST /rides` returns the identical body. |
| E2E | `rider_bot` + 2 × `driver_bot` against compose: first driver rejects, second accepts, ride reaches `COMPLETED` with 2 segments recorded. |

### Deliverables

Complete solo ride lifecycle: creation, dispatch, accept/reject/timeout, arrival, start, completion,
cancellation, history. Idempotent and event-emitting.

### Definition of Done

- [ ] Bot-driven E2E solo ride completes from a clean compose stack.
- [ ] Concurrency integration tests green and run in CI (Phase 10).
- [ ] No code outside `services/ride_state.py` assigns a status directly (grep check in review).
- [ ] Every ride POST honours `Idempotency-Key`.

**Carry-over:** async dispatch via Kafka → EVT-12. WebSocket push → EVT-15.

---

## Phase 6 — Fare Calculation Engine

**Objective.** Deterministic, auditable pricing: a pure fare calculator behind a strategy
abstraction, persisted quotes with expiry, final fares with line items when a ride completes, and
hooks for surge, dynamic, and regional pricing.

> **Scheduling note.** **M6.1 is built before Phase 5** (G2: `rides.quote_id` is mandatory).
> M6.2 is built after Phase 5 M5.4. M6.3/M6.4 can follow later.

**Depends on:** Phase 3 (routes) for M6.1; Phase 5 for M6.2.
**Design refs:** doc 07 §0 (two prices), §6 (Algorithm 5 upfront), §8 (receipt rules), §9 (interfaces), doc 04 §3.7, doc 10 §3.3 (surge fail-open), doc 20 §6.2 (surge later, no schema change), doc 02 §5 (`FareQuoteService` pure).

### Features

- **Fare calculator** (pure): `base + per_km × km + per_min × min` → surge on the ride component only → pool discount (bps) before fees → booking fee per rider → minimum fare → tax (`tax_bps`) on the subtotal → explicit rounding line to the nearest ₹1. Σ line items == total, always (doc 07 §8).
- **Pricing strategy abstraction**: `PricingStrategy.price(PricingInput) -> FareBreakdown`. First implementation `RateCardPricing` (`upfront_v1`). Inputs carry `surge_multiplier`, `discount_bps`, and `region` so future strategies plug in without changing callers.
- **Fare breakdown object**: `FareBreakdown(lines: tuple[FareLine], subtotal, tax, total, currency, algorithm, inputs)` where `FareLine(item_type: FareItemType, amount: Money, description)`.
- **Rate cards**: active card lookup by `(city_code, product, vehicle_category, at)` using `effective_from/to_datetime` (EXCLUDE constraint guarantees uniqueness). Seed script for HYD solo + pool.
- **Quotes**: persisted with route snapshot (`route_distance_m`, `route_duration_s`, `route_polyline`), `surge_multiplier = 1.00`, `solo_total_minor`, `pool_total_minor` (null when pool not offered), expiry 3 min.
- **Final fare on completion** (M6.2): `upfront_v1` → final total = quoted total; write `fares` + `fare_breakdowns` in the **same transaction** as `complete_ride`. `UNIQUE(ride_id)` makes it idempotent.
- **Cancellation fee** fare (`CANCELLATION_FEE` line) when the policy says `FEE`.
- **Receipt** endpoint (doc 01 R-12).
- **Extensibility (M6.3)**: `SurgeProvider` port (`NoSurge` returns 1.0; Redis-backed later, fail-open per doc 10 §3.3), `DiscountProvider` port (constant now; `P(match)` lookup in M7.5), regional pricing = rate card per `city_code` (already in schema) + `City.default_vehicle_category`.

### APIs

| Method | Path | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/v1/rides/fare-estimate` | bearer | `pickup_lat, pickup_lng, dropoff_lat, dropoff_lng, seats=1` | `200 {options:[{product, total:Money, lines[]}], distance_m, duration_s, eta_quality}` (not persisted, D9) | 422 `OUT_OF_SERVICE_AREA`, 503 `NO_RATE_CARD` |
| POST | `/v1/fare-quotes` | rider | `{pickup, dropoff, seats=1}` | `201 {quote_id, expires_at, options:[{product, total, lines[]}]}` | same |
| GET | `/v1/rides/{id}/receipt` | rider owner | — | `200 {ride_id, fare_id, lines[], subtotal, tax, total, algorithm}` | 404, 409 `FARE_NOT_READY` |

Pricing is **always server-side from the quote**. Clients never send prices (doc 14 §1).

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/pricing.py` | `PricingInput`, `FareLine`, `FareBreakdown`, `PricingStrategy` protocol, `RateCardPricing`, rounding rules |
| services | `services/pricing_providers.py` | `SurgeProvider`/`NoSurge`, `DiscountProvider`/`ConstantDiscount` |
| controller | `controller/pricing.py` | `estimate_fare`, `create_quote`, `finalize_fare(ride, uow)` (called from `complete_ride`), `charge_cancellation_fee(ride, uow)`, `get_receipt` |
| api | `api/pricing.py` | estimate, quote, receipt |

### Repositories

| Module | Methods |
|---|---|
| `repositories/pricing.py` | `get_active_rate_card(city, product, category, at)`, `add_quote`, `get_quote_for_rider(id, rider_id)`, `add_fare_with_breakdowns`, `get_fare_by_ride(ride_id)`, `delete_expired_quotes(before, batch)` |

### Database interactions

- `rate_cards`: read; seeded by `scripts/seed_rate_cards.py` (idempotent upsert by `(city, product, category, version)`).
- `fare_quotes`: insert; read with ownership; `ix_fare_quotes_expires_at` for cleanup.
- `fares` + `fare_breakdowns`: insert in the ride-completion transaction; `UNIQUE(ride_id)` conflict → return the existing fare (idempotent).
- `algorithm_inputs` jsonb stores rate card id/version, distance, duration, surge, discount bps, so the fare is reproducible (doc 01 §1.2 "Audit").

### External integrations

OSRM via `controller/routes.py` for the route snapshot (fallback route is allowed for estimates; quotes from a fallback route are flagged `eta_quality="estimated"` in `algorithm_inputs`).

### Tickets

| ID | Ticket | Milestone | Tag | Cx | Depends |
|---|---|---|---|---|---|
| FARE-01 | `FareLine`, `FareBreakdown`, `PricingInput`, `PricingStrategy` + `RateCardPricing` (pure). | M6.1 | MVP | M | FND-14 |
| FARE-02 | Golden tests from doc 07: ₹50 + ₹22/km + ₹1/min for 12 km / 26 min → ride component ₹340; full receipt with surge 1.2, 18% pool discount, ₹15 booking fee, 5% GST → **₹367.00** with a −₹0.04 rounding line. Hypothesis: Σ lines == total, total ≥ minimum, monotone in distance and time, pool ≤ solo. | M6.1 | MVP | M | FARE-01 |
| FARE-03 | Rate card repository + seed script + integration test that the EXCLUDE constraint rejects overlapping cards. | M6.1 | MVP | L | FND-16 |
| FARE-04 | `create_quote` + `POST /v1/fare-quotes` (route snapshot, 3 min expiry, solo + pool options). | M6.1 | MVP | M | FARE-01, FARE-03, GEO-05 |
| FARE-05 | `estimate_fare` + `GET /v1/rides/fare-estimate` (stateless). | M6.1 | MVP | L | FARE-04 |
| FARE-06 | `finalize_fare` called inside `complete_ride`; idempotent on `UNIQUE(ride_id)`; outbox `FARE_CALCULATED`. | M6.2 | MVP | M | RIDE-09 |
| FARE-07 | Cancellation fee: policy `FEE` → fare with `CANCELLATION_FEE` line (amount from rate card config / settings). | M6.2 | MVP | M | RIDE-12, FARE-06 |
| FARE-08 | `GET /v1/rides/{id}/receipt`. | M6.2 | MVP | L | FARE-06 |
| FARE-09 | Expired quote cleanup job (scheduler, batched deletes). | M6.2 | Post-MVP | L | RIDE-07 |
| FARE-10 | `SurgeProvider` / `DiscountProvider` ports wired through `create_quote` (surge stays 1.0). | M6.3 | Post-MVP | L | FARE-04 |
| FARE-11 | Regional pricing: second city in `utils/cities.py` + rate cards; quotes pick the city's default category; test that a BLR pickup never uses HYD cards. | M6.3 | Post-MVP | L | FARE-10 |
| FARE-12 | Redis-backed surge per H3 res-7 cell with fail-open default (doc 10 §3.3) and a surge job (supply/demand per cell, EWMA smoothing). | M6.3 | Nice-to-Have | H | FARE-10, HARD-17 |
| FARE-13 | `services/driver_pay.py` (doc 07 §6: per-km/per-min from actual segments + pool pickup bonus) + golden test ₹256.80 for the doc example. Feeds the ledger split in PAY-06. | M6.4 | Post-MVP | M | FARE-06 |

### Testing requirements

| Level | What |
|---|---|
| Unit | Golden doc 07 numbers to the paisa; Hypothesis invariants (Σ lines == total; non-negative except discount lines; minimum fare applied; surge never applied to fees or tax; pool ≤ solo). Determinism: the same input gives the same breakdown. |
| Integration | EXCLUDE constraint; active-card lookup at a boundary timestamp; quote ownership; duplicate `finalize_fare` → one row. |
| API | Estimate and quote endpoints; expired quote → 410 on `POST /rides`; receipt for a completed ride equals the quote total. |

### Deliverables

Reliable fare estimates, persisted quotes, and final immutable fares with line items for every completed or fee-charged ride.

### Definition of Done

- [ ] Doc 07 golden tests pass to the paisa.
- [ ] Every completed ride in the E2E run has exactly one `fares` row whose `total_minor` equals its quote.
- [ ] `algorithm_inputs` is enough to recompute the fare offline (replay test).

---

## Phase 7 — Ride Sharing / Pooling

**Objective.** Multiple riders share one Trip: pool requests are matched in short batches into new
pairs or into active trips (en-route insertion), within capacity and detour guarantees, with
race-safe commits, explicit join/leave, and upfront pool pricing.

**Depends on:** Phase 5 (Trip aggregate, dispatch, scheduler), Phase 6 (quotes with `pool_total_minor`, final fares).
**Design refs:** doc 01 §1.1 (opt-in pool is the default, proposal mode behind a flag), doc 02 §3.1 (Trip invariants, `version`), doc 05 §5–§7 (nearby riders, corridor test, H3), doc 06 (all; §4 pseudocode, §7 build order), doc 07 §5–§7 (Shapley, upfront, shadow mode), doc 04 §3.3–3.5 (`trips.planned_route`, deferrable stop sequence, `ride_matches`), doc 16 §4 (pool cancellation saga).

### Model recap (no new concepts)

A **shared ride is a Trip with `mode = POOL_RIDE`** (the `shared_rides` view). `{id}` in
`/shared-rides/{id}` is a **trip id**. Each rider still has their own Ride, price, and payment
(doc 02 §1). Opt-in matching is automatic. `join` is an explicit insertion of an already-requested pool ride.

### Features

- **Insertion planner** (pure, doc 06 §3 Phase 3): `best_insertion(plan, request, oracle) -> Insertion | None`; naive O(n³) first, then slack times (O(n²)); checks capacity at every index, pickup before dropoff, every rider's `max_dropoff_datetime`, completed stops frozen.
- **Pair planner**: two waiting requests + an idle driver → best 4-stop order.
- **Route overlap detection / route similarity** (doc 05 §6, doc 06 §3 Phase 2): bearing delta ≤ 60°, corridor test (pickup and dropoff within 400–800 m of the trip's remaining route **and** in order via `ST_LineLocatePoint`), detour lower bound (haversine × 1.3 vs budget).
- **Pickup compatibility**: pickup within the H3 k-ring of the trip's next stops / vehicle position, pickup wait ≤ `max_wait`.
- **Vehicle capacity constraints**: `rider_capacity = seats − 1`, party size 1–2, max riders per pool 2 now (design for 3).
- **Detour budget**: `max_dropoff_datetime = requested + max_pickup_wait + solo_duration + min(8 min, 0.4 × solo_duration)` (doc 06 §1), set at request time.
- **Shared ride grouping**: batch window per H3 res-5 region (`MATCH_BATCH_WINDOW_MS`, default 3 s), greedy assignment over options (insert / pair / solo fallback), scoring per doc 06 §4.
- **Optimistic commit**: `UPDATE trips ... SET version = version + 1 WHERE id = :id AND version = :expected`; 0 rows → re-plan (max 3) → fall back to pairing or solo dispatch. Re-sequencing stops relies on the deferrable unique constraint.
- **`planned_route` maintenance**: OSRM route through remaining stops, `ST_Simplify(…, 10 m)`, updated on every stop change (doc 05 §8).
- **Leave**: remove the ride's stops (only if not yet picked up), re-plan, never raise any remaining rider's price (doc 01 §1.3).
- **Pool pricing**: upfront `pool_total_minor` from the quote is what the rider pays, matched or not (doc 07 §6). Shapley + the other allocations run in **shadow mode** into `fares.algorithm_inputs`.

### APIs

| Method | Path | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/v1/shared-rides` | rider + Idempotency-Key | `{pickup, dropoff, seats=1, quote_id?}` | `202 {ride}` (`product=POOL_RIDE`, status `MATCHING`) | 409 `ACTIVE_RIDE_EXISTS`, 422 `POOL_NOT_OFFERED` (no pool price on the quote / OSRM breaker open), 410 `QUOTE_EXPIRED` |
| GET | `/v1/shared-rides/{trip_id}` | rider on the trip or trip driver | — | `200 {trip_id, status, capacity, seats_free, stops:[{sequence, type, is_mine, eta}], co_riders:[{first_name}]}` | 404 |
| GET | `/v1/shared-rides/candidates` | rider | `ride_id` | `200 {items:[{trip_id, added_duration_s, pickup_eta}]}` (no co-rider PII) | 404, 409 `INVALID_STATE` |
| POST | `/v1/shared-rides/{trip_id}/join` | rider + Idempotency-Key | `{ride_id}` (ride must be `MATCHING`, `POOL_RIDE`) | `200 {ride, trip}` | 404, 409 `POOL_INSERTION_INFEASIBLE`, 409 `TRIP_VERSION_CONFLICT` (after retries), 409 `TRIP_FULL` |
| POST | `/v1/shared-rides/{trip_id}/leave` | rider + Idempotency-Key | `{ride_id, reason}` | `200 {ride, cancellation}` | 404, 409 `ALREADY_PICKED_UP` |

Co-riders see first name and stop **order** only, never addresses (doc 14 §1). `POST /v1/rides` with `product=POOL_RIDE` delegates to the same controller.

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/matching/insertion.py` | `best_insertion`, `compute_slack`, `prefix_load`, `splice_cost` (doc 06 §4) |
| services | `services/matching/pairing.py` | `best_pair_plan(req_a, req_b, driver, oracle)` |
| services | `services/matching/filters.py` | `direction_ok`, `corridor_ok` (from repository fractions), `detour_lower_bound`, `dropoff_close` |
| services | `services/matching/assignment.py` | option scoring, greedy conflict-free selection (Hungarian later) |
| services | `services/fare_engines/{base,distance_weighted,distance_time,segment_based,shapley}.py` | `FareAllocationStrategy` + `TripCostInput` (doc 07 §9) |
| services | `services/pool_pricing.py` | `pool_discount_bps(cell, hour)` constant lookup (doc 07 §6, Algorithm 5 hook via `DiscountProvider`) |
| controller | `controller/matching.py` | `match_batch(region)`, `commit_insertion(trip_id, expected_version, plan)`, `commit_pair(...)`, `fallback_solo(ride)` |
| controller | `controller/shared_rides.py` | `request_pool_ride`, `get_shared_ride`, `list_candidates`, `join`, `leave` |
| workers | `workers/matching_worker.py` | loop every batch window: claim `MATCHING` pool rides per region (`FOR UPDATE SKIP LOCKED`), call `match_batch`, requeue or fall back after `max_wait` |
| api | `api/shared_rides.py` | endpoints above |

### Repositories

| Module | Methods |
|---|---|
| `repositories/matching.py` | `open_pool_trips_near(pickup, radius_m, min_free_seats)` (partial GiST `ix_trips_open_pool_route_gist`), `corridor_fractions(trip_id, pickup, dropoff, srid)` (`ST_LineLocatePoint` on `ST_Transform(planned_route, 32644)`), `waiting_pool_rides_near(pickup, dropoff, exclude)` (`ix_rides_matching_pickup_gist`), `claim_matching_batch(region, limit)` |
| `repositories/trips.py` (extend) | `load_plan(trip_id)` (stops + version), `save_plan_if_version(trip_id, expected_version, stops, planned_route)`, `remove_ride_stops` |

### Database interactions

- `trips`: `mode=POOL_RIDE`, `accepts_insertions=true` until full or closed; `version` compare-and-swap on every plan change; `planned_route` updates.
- `trip_stops`: insert/re-sequence in one transaction (deferrable `uq_trip_stops_trip_stop_sequence`), `planned_eta_datetime` recomputed.
- `rides`: `MATCHING` → `DRIVER_OFFERED` (new pair) or `DRIVER_ASSIGNED` (insertion into an accepted trip; the driver is notified via `GET /drivers/me/trip` changes).
- `trip_segments`: `onboard_ride_ids` per leg on stop completion (input to segment/Shapley allocation).
- `fares`: pool rides charged `pool_total_minor` (`upfront_v1`), shadow results in `algorithm_inputs`.
- `matching.ride_matches` / participants / proposal lock: **only** for proposal mode (M7.6).

### External integrations

OSRM `table` (one call per candidate trip, ≤ n+3 points) and `route` (planned route refresh). Concurrency ≤ 20 in flight (doc 06 §5).

### Tickets

| ID | Ticket | Milestone | Tag | Cx | Depends |
|---|---|---|---|---|---|
| POOL-01 | Naive `best_insertion` with `HaversineOracle`. | M7.1 | MVP | H | RIDE-02 |
| POOL-02 | **Brute-force oracle test** (Hypothesis, ≤ 4 existing stops): planner result is optimal and feasible, or `None` iff none exists. Non-negotiable. | M7.1 | MVP | H | POOL-01 |
| POOL-03 | Slack-time optimisation; POOL-02 re-run unchanged. | M7.1 | MVP | M | POOL-02 |
| POOL-04 | `best_pair_plan` + oracle test for 2-rider orders. | M7.1 | MVP | M | POOL-01 |
| POOL-05 | Filters (direction, corridor, detour lower bound) + unit tests incl. the opposite-direction-same-road case (doc 05 §6.1). | M7.2 | MVP | M | GEO-01 |
| POOL-06 | `repositories/matching.py` queries + integration tests (partial-index use via `EXPLAIN`, corridor fractions order). | M7.2 | MVP | H | POOL-05 |
| POOL-07 | `planned_route` refresh on every plan change (OSRM through remaining stops, simplified). | M7.2 | MVP | M | GEO-05 |
| POOL-08 | `commit_insertion` / `commit_pair` with version CAS, re-sequencing, ETA recompute, outbox `RIDE_MATCHED`; conflict → `VersionConflict`. | M7.3 | MVP | H | POOL-03, POOL-06 |
| POOL-09 | `match_batch` (candidate funnel → options → greedy assignment → commit with ≤ 3 re-plans → solo fallback keeping the pool price) + `workers/matching_worker.py` (compose service, `SERVICE_MODE=WORKER`). | M7.3 | MVP | H | POOL-08, RIDE-06 |
| POOL-10 | `POST /v1/shared-rides` and `GET /v1/shared-rides/{trip_id}` (privacy-filtered view). | M7.4 | MVP | M | POOL-09 |
| POOL-11 | `GET /v1/shared-rides/candidates` + `POST /v1/shared-rides/{trip_id}/join` (planner-validated, version-checked). | M7.4 | MVP | H | POOL-08 |
| POOL-12 | `POST /v1/shared-rides/{trip_id}/leave`: remove stops, re-plan, re-route, remaining fares never increase, cancellation fee per policy (doc 16 §4 pool cancellation saga, steps idempotent). | M7.4 | MVP | H | POOL-08, FARE-07 |
| POOL-13 | Pool `max_dropoff_datetime` computed at request time; onboard riders' deadlines enforced on insertion. | M7.3 | MVP | M | POOL-01 |
| POOL-14 | Fare allocation strategies (distance-weighted, distance+time, segment-based, Shapley) + doc 07 golden tests (A=₹284.21/B=₹165.79; ₹280.09/₹169.91; ₹305.36/₹144.64; detour case Shapley ₹353.57/₹192.86) + Hypothesis (sum exact, non-negative, symmetric, Shapley IR). | M7.5 | MVP | M | FND-14 |
| POOL-15 | Pool fare finalisation: charge `pool_total_minor`; store shadow allocations in `algorithm_inputs`; `fare_allocation_delta_minor` metric later. | M7.5 | MVP | M | POOL-14, FARE-06 |
| POOL-16 | `DiscountProvider` with a `P(match)` lookup by H3 cell × hour (constant table first). | M7.5 | Post-MVP | L | FARE-10 |
| POOL-17 | Proposal mode behind `POOL_PROPOSAL_MODE_PERCENT`: `ride_matches` + participants + `ride_proposal_lock`, 20 s TTL via `EXPIRE_MATCH_PROPOSAL`, accept/decline endpoints, compensation (doc 06 Phase 6). | M7.6 | Nice-to-Have | H | POOL-11 |
| POOL-18 | Hungarian assignment option + offline simulator comparing greedy vs Hungarian and window sizes; report in `docs/perf/`. | M7.7 | Nice-to-Have | H | POOL-09 |

### Testing requirements

| Level | What |
|---|---|
| Unit | Brute-force oracle (POOL-02/03); capacity: 2-seat + 2-seat party in a 4-rider-seat car OK, third party rejected; onboard rider's detour violation rejects insertion; pair planner orders; all allocation golden tests and properties. |
| Integration | Two concurrent `commit_insertion` calls on one trip → exactly one wins, no double-booked seat. Opposite-direction rider on the same road rejected by `corridor_fractions`. Re-sequencing 4 stops in one transaction succeeds (deferrable constraint). Matching worker with two instances never claims the same ride. |
| API | Join infeasible → 409 without side effects; leave after pickup → 409; co-rider view exposes no addresses. |
| E2E | 2 × `rider_bot` with overlapping routes + 1 `driver_bot`: both rides on one trip, stop order `P_A, P_B, D_A, D_B` (or the cheaper valid order), both fares ≤ their solo quotes. Leave by rider B before pickup: driver's stop list shrinks, rider A's fare unchanged. |

### Deliverables

Ride sharing operational: automatic pool matching (pairs and en-route insertion), explicit join/leave, capacity and detour guarantees, upfront pool prices with shadow fairness data.

### Definition of Done

- [ ] Oracle test green with ≥ 1,000 Hypothesis examples in CI.
- [ ] Concurrent insertion test green.
- [ ] Pool E2E demo passes from a clean compose stack.
- [ ] No pool rider is ever charged more than their quote (asserted in E2E and by a DB check query in the test).

---

## Phase 8 — Payments

**Objective.** Completed rides (and cancellation fees) can be paid, confirmed, tracked, and
refunded through a provider-agnostic abstraction, with every money movement recorded in a
double-entry ledger.

**Depends on:** Phase 6 M6.2 (fares). M6.4 (driver pay) is needed for the settlement split (PAY-06).
**Design refs:** doc 02 §2 (Payments ACL around the PSP), doc 04 §3.8 (payments, attempts, ledger), doc 07 §0 (rider price vs driver pay), doc 14 §7 (never store cards; PSP tokenisation), doc 16 §1 (PSP retries), §3 (PSP fallback), §4 (completion → payment saga), §7 (idempotency keys, webhook dedupe), doc 20 §6.1 (ledger accounts, wallet later).

### Features

- **Payment abstraction (ACL)**: `PaymentProvider` protocol — `create_order(payment) -> ProviderOrder`, `verify(payload) -> VerifiedPayment`, `capture(psp_payment_id, amount, idem_key)`, `refund(psp_payment_id, amount, idem_key)`, `get_status(psp_payment_id)`, `verify_webhook(headers, body)`. Provider types never leak past `clients/payments/`.
- **`FakePaymentProvider`** (default in local/test): deterministic ids, HMAC-signed confirmations, scriptable failures (timeout, decline, duplicate, delayed success) per doc 15 §4.
- **Initiation**: for a ride with a `FINALIZED` fare and no captured payment → `payments` row `PENDING`, `idempotency_key = "{fare_id}:charge"`, provider order created, client gets what it needs to complete the payment.
- **Confirmation (verify)**: verify the provider signature, then capture → `CAPTURED`; each provider call recorded in `payment_attempts` (operation, status, latency, request id).
- **Status tracking**: `PENDING → AUTHORIZED → CAPTURED | FAILED`, `CAPTURED → REFUNDED | PARTIALLY_REFUNDED`, guarded transitions with `version`.
- **Ledger**: on capture post `rider:{id}` → `platform:clearing`; settlement splits clearing → `driver:{id}` (driver pay, FARE-13) and `platform:revenue`. On refund, reversing entries. Every `txn_id` sums to zero (checked by a deferred check in code + test).
- **Refund workflow**: full or partial refund of a captured payment, idempotent per `(payment_id, refund_request_id)`, bounded by the remaining captured amount.
- **Cash**: `method=CASH` → marked `CAPTURED` when the driver completes the ride (Post-MVP, PAY-10).

### APIs

| Method | Path | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/v1/payments` | rider owner + Idempotency-Key | `{ride_id, method: CARD\|UPI\|WALLET}` | `201 {payment_id, status, amount, provider:{name, order_id, client_payload}}` | 404, 409 `FARE_NOT_READY`, 409 `ALREADY_PAID` |
| POST | `/v1/payments/verify` | rider owner + Idempotency-Key | `{payment_id, psp_payment_id, signature}` | `200 {payment_id, status:"CAPTURED"}` | 404, 400 `INVALID_SIGNATURE`, 402 `PAYMENT_DECLINED`, 503 `PSP_UNAVAILABLE` (retryable) |
| GET | `/v1/payments/{id}` | rider owner | — | `200 {payment, attempts_summary}` | 404 |
| GET | `/v1/payments` | rider | `cursor, limit` | `200 Page[Payment]` (doc 01 R-13) | — |
| POST | `/v1/payments/refund` | **internal ops token** (G14) + Idempotency-Key | `{payment_id, amount_minor?, reason}` | `200 {payment_id, status, refunded:Money}` | 404, 409 `NOT_REFUNDABLE`, 422 `REFUND_EXCEEDS_CAPTURED` |
| POST | `/v1/webhooks/payments/{provider}` | provider signature | provider body | `204` | 400 `INVALID_SIGNATURE` — **Post-MVP (PAY-09)** |

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/payments.py` | payment state transitions, refundable amount, ledger posting builders (`charge_entries`, `settlement_entries`, `refund_entries`) with Σ = 0 assertion |
| clients | `clients/payments/base.py`, `fake.py`, `razorpay.py` (PAY-08), `stripe.py` (Nice-to-Have) | provider adapters; timeouts, tenacity retries with the same idempotency key (doc 16 §1) |
| controller | `controller/payments.py` | `initiate_payment`, `verify_payment`, `get_payment`, `list_payments`, `refund_payment`, `settle_payment` |
| api | `api/payments.py`, `api/deps.py` (`require_internal_token`) | |

### Repositories

| Module | Methods |
|---|---|
| `repositories/payments.py` | `add`, `get_for_rider`, `get_for_update`, `update_status_if_version`, `add_attempt`, `get_by_idempotency_key`, `list_history(rider_id, cursor)` |
| `repositories/ledger.py` | `post(txn_id, entries)`, `balance(account)` (read from primary only, doc 20 §5) |
| `repositories/pricing.py` (read) | `get_fare_by_ride` |

### Database interactions

- `payments`: `UNIQUE(idempotency_key)` and `UNIQUE(psp, psp_payment_id)` (doc 04 §3.8) are the storage-level duplicate guards.
- `payment_attempts`: one row per provider call (append-only).
- `ledger_entries`: inserted in the same transaction as the status change; the ledger transaction runs at `SERIALIZABLE` (doc 04 §4), retried by `UnitOfWork` on `40001`.
- `idempotency_keys` for the HTTP layer; outbox `PAYMENT_COMPLETED` on capture (refund/failed events wait for S3).

### External integrations

FakePSP (MVP). Razorpay test mode (Post-MVP), Stripe (Nice-to-Have). Keys via settings `SecretStr`; never log provider payloads that include card or VPA data.

### Tickets

| ID | Ticket | Milestone | Tag | Cx | Depends |
|---|---|---|---|---|---|
| PAY-01 | `PaymentProvider` protocol + `FakePaymentProvider` with scriptable failure modes + unit tests. | M8.1 | MVP | M | FND-06 |
| PAY-02 | `services/payments.py` state machine + ledger posting builders + Hypothesis (Σ = 0 per txn, refunds never exceed captured). | M8.1 | MVP | M | FND-14 |
| PAY-03 | Repositories `payments`, `ledger` + integration tests (unique idempotency key, unique psp id, serializable retry). | M8.2 | MVP | M | PAY-02 |
| PAY-04 | `initiate_payment` + `POST /v1/payments` (ownership, fare ready, already paid). | M8.2 | MVP | M | PAY-01, PAY-03, FARE-06 |
| PAY-05 | `verify_payment` + `POST /v1/payments/verify` (signature, capture, attempts, ledger, outbox). | M8.2 | MVP | H | PAY-04 |
| PAY-06 | Settlement split clearing → driver / platform using driver pay (FARE-13). | M8.2 | Post-MVP | M | PAY-05, FARE-13 |
| PAY-07 | `refund_payment` + `POST /v1/payments/refund` behind `require_internal_token`; partial refunds; reversing ledger entries. | M8.3 | MVP | M | PAY-05 |
| PAY-08 | Razorpay adapter (orders, signature verification, capture, refund) against test mode. | M8.4 | Post-MVP | H | PAY-07 |
| PAY-09 | Webhook endpoint: HMAC verify, dedupe by provider event id, async processing (doc 16 §7). | M8.4 | Post-MVP | M | PAY-08 |
| PAY-10 | Cash payments marked captured on completion; driver cash ledger account. | M8.4 | Post-MVP | L | PAY-05 |
| PAY-11 | Reconciliation job: `PENDING`/`AUTHORIZED` older than N minutes → `get_status` → settle or fail; nightly ledger Σ check → alert (doc 16 §8). | M8.4 | Post-MVP | M | PAY-08 |
| PAY-12 | Block new rides for riders with unpaid completed rides beyond a threshold (doc 16 §3 PSP fallback). | M8.4 | Post-MVP | L | PAY-05 |

### Testing requirements

| Level | What |
|---|---|
| Unit | State transitions; ledger builders sum to zero; refund bounds; fake provider failure scripts. |
| Integration | Capture retried with the same key never double-charges (fake counts captures); concurrent verify calls → one `CAPTURED`, one replayed response; serializable conflict retried. |
| API | Pay → verify → status → refund (partial then full); refund without ops token → 401; another rider's payment → 404. |
| E2E | Completed ride → pay → verify → receipt + payment history; FakePSP fails twice then succeeds → captured exactly once (doc 15 §7 scenario 6). |

### Deliverables

Completed rides can be paid for and refunded; every rupee is traceable in the ledger.

### Definition of Done

- [ ] E2E pay flow green; duplicate-capture test green.
- [ ] `SELECT txn_id FROM ledger_entries GROUP BY txn_id HAVING SUM(amount_minor) <> 0` returns no rows after the full test suite.
- [ ] No provider-specific type is imported outside `src/clients/payments/`.

---

## Phase 9 — Event-Driven Processing

**Objective.** Publish the outbox to Kafka and move secondary workflows to idempotent consumers,
once the synchronous core flows are stable.

**Depends on:** Phases 5–8 (outbox rows already written since RIDE-15).
**Design refs:** doc 09 (all), doc 16 §5 (outbox relay, leader election), §6 (DLQ), §7 (inbox), doc 03 §2.5 (one image, many deployments), doc 10 §3.2 (event-driven cache invalidation), doc 13 §2.1 (trace propagation).

### Event catalogue (what exists vs gaps)

| Business event | Outbox `EventType` | Topic | Key | Emitted by | Status |
|---|---|---|---|---|---|
| Ride created | `RIDE_REQUESTED` | `ride-requested` | H3 res-5 region of pickup | `request_ride`, `request_pool_ride` | Ready |
| Driver assigned (trip committed / offer sent) | `RIDE_MATCHED` | `ride-matched` | `ride_id` | `dispatch_ride`, `commit_insertion` | Ready |
| Driver accepted | `RIDE_ACCEPTED` | `ride-accepted` | `ride_id` | `accept_offer` | Ready |
| Driver arrived | — | `ride-driver-arrived` | `ride_id` | `arrive` | **Gap S3** |
| Ride started | `RIDE_STARTED` | `ride-started` | `ride_id` | `start_ride` | Ready |
| Ride completed | `RIDE_COMPLETED` | `ride-completed` | `ride_id` | `complete_ride` | Ready |
| Ride cancelled | — | `ride-cancelled` | `ride_id` | `cancel_ride`, `leave` | **Gap S3** |
| Fare calculated | `FARE_CALCULATED` | `fare-calculated` | `ride_id` | `finalize_fare` | Ready |
| Payment completed | `PAYMENT_COMPLETED` | `payment-completed` | `ride_id` | `verify_payment` | Ready |
| Payment failed / refunded | — | `payment-failed`, `payment-refunded` | `ride_id` | payments | **Gap S3** |
| Driver location updated | `DRIVER_LOCATION_UPDATED` (not via outbox) | `driver-location-updated` | `driver_id` | location ingest (direct, acks=1) | Post-MVP |
| Match proposed | `MATCH_PROPOSED` | `match-proposed` | `ride_id` | proposal mode | Nice-to-Have |

The relay translates uppercase enum values to `ce_type` `rideshare.<entity>.<verb>.v1` (doc 04 §1 note, doc 09 §3).

### Features

- Kafka (KRaft, single broker) in compose; topics created by `scripts/kafka/create_topics.py` (`auto.create.topics.enable=false`).
- Envelope: CloudEvents headers (`ce_id`, `ce_type`, `ce_source`, `ce_time`, `ce_subject`, `traceparent`, `schema_version`); JSON payloads validated against `contracts/events/*.v1.json`.
- **Outbox relay**: single active instance via `pg_try_advisory_lock`, batch `SELECT … LIMIT 500 FOR UPDATE SKIP LOCKED`, idempotent producer (`enable.idempotence=true`, `acks=all`), mark `published_datetime`, `outbox_lag_seconds`.
- **Consumer framework**: inbox dedupe in `processed_events` in the handler's transaction, error classification (transient → in-process retry → retry topics `.retry.30s`/`.retry.5m`; permanent → `.dlq`), manual offset commit after processing, state-machine-aware handlers (ignore/park out-of-order events, doc 09 §5).
- DLQ replay CLI `scripts/dlq_replay.py` (filters, dry run).
- **Workflow moves** (each behind a feature flag so the synchronous path stays as fallback):
  - `ride-completed` → **pricing consumer** computes the fare (replaces the synchronous call in `complete_ride`).
  - `fare-calculated` → **payments consumer** auto-captures for saved methods (when a tokenised method exists).
  - `ride-requested` → **matching worker** consumes instead of DB polling (pool batches by region).
  - `payment-completed` → rides consumer marks the receipt ready.
- Housekeeping: delete published outbox rows older than 3 days in batches.

### APIs

No new public endpoints. Internal: `GET /healthz/ready` of workers reports consumer status. (WebSocket gateway in M9.5.)

### Services / use cases

| Layer | Module | Contents |
|---|---|---|
| services | `services/events.py` (extend) | envelope builder, `ce_type` mapping, error classes `TransientError`/`PermanentError` |
| clients | `clients/kafka.py` | producer/consumer factories (`confluent-kafka`), header helpers, OTel context inject/extract |
| workers | `workers/outbox_relay.py`, `workers/consumers.py` (`--group pricing,payments,rides,matching`) | |
| controller | `controller/pricing.py`, `controller/payments.py`, `controller/rides.py` | handler functions `on_ride_completed`, `on_fare_calculated`, `on_payment_completed` reusing existing use cases |

### Repositories

`repositories/outbox.py` (`claim_unpublished`, `mark_published`, `purge_published`), `repositories/processed_events.py` (`try_mark(group, event_id)`).

### Database interactions

`outbox` (`ix_outbox_unpublished`), `processed_events` (PK `(consumer_group, event_id)`), `fares UNIQUE(ride_id)` and `payments UNIQUE(idempotency_key)` as second-line dedupe.

### External integrations

Kafka (KRaft) in compose (`bitnami/kafka` or `apache/kafka`), optional Kafka UI for learning.

### Tickets

| ID | Ticket | Milestone | Tag | Cx | Depends |
|---|---|---|---|---|---|
| EVT-01 | Kafka in compose (profile `events`), topic creation script with partitions/retention from doc 09 §4. | M9.1 | Post-MVP | L | — |
| EVT-02 | Envelope + `ce_type` mapping + JSON Schemas for every ready event in the catalogue; contract tests validating producer payloads. | M9.1 | Post-MVP | M | RIDE-15 |
| EVT-03 | `clients/kafka.py` with idempotent producer and consumer factories. | M9.1 | Post-MVP | M | EVT-01 |
| EVT-04 | Outbox relay with advisory-lock leader election, batching, delivery reports, lag metric. | M9.2 | Post-MVP | M | EVT-02, EVT-03 |
| EVT-05 | Crash test: kill the relay between produce and mark → event re-published → consumers dedupe. | M9.2 | Post-MVP | M | EVT-04, EVT-07 |
| EVT-06 | Outbox housekeeping job. | M9.2 | Post-MVP | L | EVT-04 |
| EVT-07 | Consumer framework: inbox dedupe, error classification, in-process retries with jitter. | M9.3 | Post-MVP | H | EVT-03 |
| EVT-08 | Retry topics + DLQ routing + DLQ metadata headers (doc 09 §5). | M9.3 | Post-MVP | M | EVT-07 |
| EVT-09 | DLQ replay CLI. | M9.3 | Post-MVP | M | EVT-08 |
| EVT-10 | Pricing consumer on `ride-completed` (flag `FARE_ASYNC`). | M9.4 | Post-MVP | M | EVT-07, FARE-06 |
| EVT-11 | Payments consumer on `fare-calculated` (auto-capture with saved method; idempotency key = `fare_id`). | M9.4 | Post-MVP | M | EVT-10, PAY-05 |
| EVT-12 | Matching worker consumes `ride-requested` (region-keyed batching) instead of DB polling (flag `MATCHING_SOURCE=kafka`). | M9.4 | Post-MVP | H | EVT-07, POOL-09 |
| EVT-13 | Rides consumer on `payment-completed` (receipt state). | M9.4 | Post-MVP | L | EVT-07 |
| EVT-14 | Trace propagation API → outbox headers → relay → consumer verified in a single trace (doc 17 Monitoring P1). | M9.4 | Post-MVP | M | HARD-11 |
| EVT-15 | WebSocket tracking gateway (`src/app_tracking.py`): pushes ride status and driver location to riders on active trips (doc 03 §2.5, §4.4). | M9.5 | Nice-to-Have | H | EVT-12 |
| EVT-16 | Notification consumer with a log-based fake notifier; TTL-expired notifications dropped (doc 09 §5). | M9.5 | Nice-to-Have | M | EVT-07 |
| EVT-17 | `driver-location-updated` produced directly by location ingest (acks=1), history sink to a partitioned table or Parquet (doc 04 §3.6). | M9.5 | Nice-to-Have | H | EVT-03 |

### Testing requirements

| Level | What |
|---|---|
| Unit | Envelope builder, `ce_type` mapping, error classification table. |
| Integration (testcontainers Kafka) | Outbox row → relay → topic with correct key and headers; duplicate delivery → one fare row; poison message → DLQ with metadata; transient error → retry topic → success; ordering per `ride_id` preserved with one relay. |
| Contract | Every producer payload validates against its JSON Schema; every historical schema example parses with the current consumer (doc 15 §6). |
| E2E | Full solo ride with `FARE_ASYNC=true`: fare appears within 60 s of completion (SLO 6, doc 13 §4). |

### Deliverables

Critical workflows emit domain events through the outbox; fare calculation, payment capture, and matching run as idempotent consumers with retries and DLQ.

### Definition of Done

- [ ] Killing the relay, a consumer, or the broker during an E2E run loses no rides and creates no duplicate fares or payments.
- [ ] DLQ replay tested once end-to-end.
- [ ] Flags can switch each moved workflow back to the synchronous path.

---

## Phase 10 — CI/CD

**Objective.** Automated quality gates on every PR and a build-once, promote-everywhere pipeline
to the in-repo Helm/ArgoCD deployment from doc 20.

**Depends on:** Phase 1 (M1.6 test harness). **M10.1 should be pulled forward right after Phase 1**
so every later phase is gated. The rest follows Phase 9.
**Design refs:** doc 12 (pipelines, principles, rollback), doc 20 §2–§4 (in-repo `deploy/`, Helm chart, ArgoCD, `deploy.yml`), doc 15 §2 (coverage goals), doc 14 §6 (gitleaks, OIDC), doc 17 Deployment.

### Features / pipeline stages

| Stage | Workflow | Jobs | Gate |
|---|---|---|---|
| **Lint** | `pr.yml` | `ruff check`, `black --check` (D6), `mypy src`, `lint-imports` | Required |
| **Unit Tests** | `pr.yml` | `pytest tests/unit -n auto --cov --cov-branch`, Hypothesis CI profile | Coverage ≥ 85% overall, ≥ 95% `src/services` (doc 15 §2) |
| **Integration Tests** | `pr.yml` | `pytest tests/integration tests/api` (testcontainers PostGIS, Kafka from M9), contract tests | Required |
| **Migrations** | `pr.yml` | upgrade → downgrade → upgrade, `alembic check` (no drift), `squawk` lint | Required |
| **Security** | `pr.yml` | gitleaks, bandit (SARIF), `pip-audit --strict`, Trivy fs (vuln, misconfig, secret) | HIGH/CRITICAL fail |
| **API contract** | `pr.yml` | export OpenAPI, `oasdiff breaking` vs `contracts/openapi/openapi.json` | ERR fails |
| **Build** | `main.yml` | buildx with GHA cache, Trivy image scan | HIGH/CRITICAL unfixed fail |
| **Publish** | `main.yml` | push `ghcr.io/<owner>/ride-share:sha-<7>`, SBOM, provenance, cosign keyless sign | — |
| **Deploy** | `deploy.yml` (doc 20 §2) | `workflow_dispatch(environment)` → verify signature → bump `image.tag` in `deploy/envs/<env>/ride-share-values.yaml` → ArgoCD sync → smoke test | Manual approval for `prod` |

Supporting files: `.github/dependabot.yml`, `.github/pull_request_template.md` (migration safety, rollback plan), `CODEOWNERS`, branch protection on `main` (required checks, linear history).

### APIs / services / repositories / database

No application APIs. Tooling only: `scripts/export_openapi.py` (FND-12), `scripts/smoke.sh` (health → register → login → quote → request → cancel), `scripts/ci/` helpers. The migration job uses a disposable `postgis/postgis:16-3.4` service container.

### External integrations

GitHub Actions, GHCR, Sigstore (cosign), Trivy, gitleaks, oasdiff, ArgoCD, a `kind` cluster (`deploy/kind/`) or the doc 20 §3 RKE2 option.

### Tickets

| ID | Ticket | Milestone | Tag | Cx | Depends |
|---|---|---|---|---|---|
| CICD-01 | `pr.yml` lint + unit jobs, Poetry cache, concurrency group, actions pinned by SHA. | M10.1 | MVP | L | FND-16 |
| CICD-02 | Integration + API + contract test job (Docker available on runners). | M10.2 | Post-MVP | M | CICD-01 |
| CICD-03 | Migration reversibility + `alembic check` + `squawk`. | M10.2 | Post-MVP | M | CICD-01 |
| CICD-04 | Security job (gitleaks, bandit SARIF upload, pip-audit, Trivy fs). | M10.2 | Post-MVP | M | CICD-01 |
| CICD-05 | Coverage reporting: XML artifact, PR summary comment, `diff-cover` so coverage can't drop. | M10.2 | Post-MVP | L | CICD-02 |
| CICD-06 | OpenAPI breaking-change gate (`oasdiff`). | M10.2 | Post-MVP | L | FND-12 |
| CICD-07 | `main.yml`: build, Trivy image scan, publish to GHCR with SBOM + provenance, cosign sign. Dockerfile hardening (non-root already; add `HEALTHCHECK`, read-only friendly paths). | M10.3 | Post-MVP | M | CICD-04 |
| CICD-08 | Helm chart `deploy/helm-chart` for `api` + `migrate-job` (pre-sync hook) + `scheduler` + `matching-worker` (+ relay/consumers after Phase 9), values per env (doc 20 §2). | M10.4 | Post-MVP | H | CICD-07 |
| CICD-09 | `deploy/kind/` local cluster script; ArgoCD `Application` (doc 20 §4); `deploy.yml` with signature verify, tag bump, smoke test, rollback by reverting the tag commit. | M10.4 | Post-MVP | H | CICD-08 |
| CICD-10 | E2E job on kind (`tests/e2e` bot scenarios) before publish (doc 12 §3). | M10.4 | Nice-to-Have | H | CICD-09 |
| CICD-11 | Dependabot, PR template, CODEOWNERS, branch protection documented in `docs/notes/ci.md`. | M10.2 | Post-MVP | L | CICD-01 |

### Testing requirements

- Each workflow is validated by a throwaway PR that intentionally fails each gate once (lint error, failing test, breaking API change, leaked fake secret, non-reversible migration) and passes once.
- `deploy.yml` dry run against `kind`; a deliberately broken image (failing readiness) must not become the synced version (smoke test fails → tag reverted).

### Deliverables

Automated quality gates on every PR; signed, scanned images on every merge; one-click deploy to dev (kind) with rollback.

### Definition of Done

- [ ] Required checks enforced on `main`.
- [ ] A merge produces a signed image digest that deploys to the dev environment through ArgoCD.
- [ ] Rollback procedure exercised once and documented.

---

## Phase 11 — Production Hardening

**Objective.** Make the platform production-ready: security, database resilience, observability,
reliability patterns, the deferred Redis hot paths and RBAC, and a performance baseline,
verified against the doc 17 checklist.

**Depends on:** Phase 9 (event pipeline to observe and harden), Phase 10 (deploy target).
**Design refs:** doc 13 (observability), doc 14 (security), doc 16 (reliability), doc 17 (checklist), doc 20 §3 (Istio mTLS), §5 (CNPG replicas), doc 10 (Redis), doc 04 §4 (pooling, backups), doc 15 Part B (Locust).

### Features by area

**Security (M11.1)**
- **mTLS between services**: Istio sidecar mTLS, `PeerAuthentication` STRICT, `DestinationRule` `ISTIO_MUTUAL`, one ServiceAccount per workload, default-deny `AuthorizationPolicy` with the caller allow-list in doc 20 §3. App code doesn't handle certificates.
- **Rate limiting**: Redis fixed-window/GCRA limits from doc 14 §4 (`/auth/login` 5/min per IP+account, quotes 30/min, rides 5/min, locations 30/min per driver); `429` + `Retry-After` + `RateLimit-*`; fail-open except `/auth/*` (in-process fallback).
- **Security headers** middleware: HSTS, `nosniff`, `Referrer-Policy: no-referrer`, CSP for docs, strict CORS allow-list, 1 MB body limit.
- **Secret management**: External Secrets Operator → secret store (Sealed Secrets on kind), JWT key rotation via JWKS `kid`, separate DB roles `app_rw` / `migrator` / `readonly`.
- **RBAC** (deferred from Phase 2): permission matrix (doc 14 §3), admin role, route-by-role authz matrix test for every route (BOLA).

**Database (M11.2)**
- **Read replicas**: CloudNativePG 1 primary + 2 replicas; `DATABASE_READ_URL`; `get_read_session()` for history/receipt/payment-history reads; read-your-writes window after writes (doc 20 §5).
- **Connection pooling**: PgBouncer (transaction mode) with `statement_cache_size=0` for asyncpg; documented `pods × pool_size < max_connections` budget.
- **Backup strategy**: CNPG barman/WAL archiving + daily base backups to object storage; **timed PITR restore drill** (RTO ≤ 30 min, RPO ≤ 5 min).

**Observability (M11.3)**
- **OpenTelemetry**: FastAPI, SQLAlchemy (sqlcommenter), httpx, Redis instrumentation + custom spans (`match_batch`, `osrm.table`, `fare.allocate`, `outbox.publish`); OTLP to the Collector; tail sampling keeps errors and slow traces.
- **Prometheus**: RED metrics per route template, business metrics (doc 13 §2.2: `ride_match_latency_seconds`, `pool_match_rate`, `match_commit_conflicts_total`, `fare_calculation_total`, `outbox_lag_seconds`, `dlq_messages_total`, `circuit_breaker_state`, …) with cardinality discipline.
- **Grafana**: the 7 dashboards in doc 13 §3, provisioned from Git; `docker-otel-lgtm` for compose, kube-prometheus-stack + Loki + Tempo on K8s.
- **Structured logging**: `trace_id`/`span_id` in every log line, Loki labels limited to `namespace`, `app`, `level`, `env`.
- SLOs for the 9 SLIs (doc 13 §4) with multi-window burn-rate alerts (Sloth/Pyrra) and a runbook per alert.

**Reliability (M11.4)**
- **Health checks / readiness probes**: liveness dependency-free; readiness checks DB and drains on SIGTERM; startup probe for slow starts; K8s probes wired in the chart.
- **Circuit breakers** with fallbacks from doc 16 §3: OSRM → haversine + Pool disabled; Redis → PostGIS KNN / surge 1.0 / in-process limiter; PSP → deferred capture; Postgres → fail fast 503.
- **Retry policies**: one layer only, full-jitter backoff, bounded by attempts and deadline (doc 16 §1 table); transaction retry on `40001`/`40P01`.
- Timeouts everywhere, bulkheads (`asyncio.Semaphore`), graceful shutdown, reconciliation jobs (stuck rides, missing fares, ledger Σ), load shedding by priority.

**Redis hot paths (M11.5)**
- Redis in compose/chart; Redis GEO driver index (doc 10 §3.1) behind the same repository interface as PostGIS, stale sweeper (Lua), benchmark both at 300 and 3,000 updates/s → ADR with numbers (doc 05 §1).
- ETA/route cache on H3 keys (GEO-09), trip plan cache with version guard (doc 10 §3.2).

**Performance & readiness (M11.6)**
- Locust small-scale (1k users) run against compose/kind with the doc 15 workload mix; report in `docs/perf/`.
- Production readiness review against doc 17 [P1] and [P2] items; record evidence links.

### APIs

| Method | Path | Notes |
|---|---|---|
| — | All routes | Now return `429` with `Retry-After` when limited; security headers on every response. |
| GET | `/metrics` | Prometheus exposition (not routed through ingress). |
| GET | `/.well-known/jwks.json` | Public keys with `kid` for rotation (doc 14 §2.1). |

### Services / repositories / database interactions

| Area | Modules | DB / store |
|---|---|---|
| Rate limiting | `src/api/middleware.py` (`RateLimitMiddleware`), `clients/redis.py` | Redis `rl:*` keys |
| Security headers | `src/api/middleware.py` | — |
| Read replicas | `src/utils/db.py` (`read_engine`), repository `read_only=True` paths | CNPG `-ro` service |
| Telemetry | `src/utils/telemetry.py`, `src/utils/metrics.py` | — |
| Breakers | `src/clients/breaker.py` wrapping OSRM, Redis, PSP clients | — |
| Redis GEO | `repositories/tracking.py` (`RedisDriverIndex` implementing the same protocol), `workers/geo_sweeper.py` | Redis `geo:drivers:avail:{city}`, `drivers:lastseen:{city}` |
| Reconciliation | `workers/reconciler.py` | rides, fares, payments, ledger |

### External integrations

Istio, CloudNativePG, PgBouncer, External Secrets / Sealed Secrets, Redis/Valkey, OTel Collector, Prometheus, Grafana, Loki, Tempo, Alertmanager, Locust.

### Tickets

| ID | Ticket | Milestone | Tag | Cx | Depends |
|---|---|---|---|---|---|
| HARD-01 | Istio on kind; namespaces with injection; `PeerAuthentication` STRICT; `DestinationRule`; per-workload ServiceAccounts. | M11.1 | Post-MVP | H | CICD-09 |
| HARD-02 | Default-deny `AuthorizationPolicy` + allow-list (doc 20 §3 table); migration Job sidecar exit handling. | M11.1 | Post-MVP | H | HARD-01 |
| HARD-03 | Redis rate limiting middleware + limits from doc 14 §4 + fail-open/closed policy + `rate_limited_total`. | M11.1 | Post-MVP | M | HARD-16 |
| HARD-04 | Security headers, CORS allow-list, body size limit, docs disabled in prod. | M11.1 | Post-MVP | L | FND-12 |
| HARD-05 | Secret management: External Secrets (or Sealed Secrets), JWKS endpoint + `kid` rotation procedure, separate DB roles. | M11.1 | Post-MVP | M | CICD-08 |
| HARD-06 | CNPG cluster with 2 replicas; `DATABASE_READ_URL`; read session for history/receipts/payment history; read-your-writes; lag experiment with `recovery_min_apply_delay`. | M11.2 | Post-MVP | H | CICD-08 |
| HARD-07 | PgBouncer (transaction mode) + asyncpg prepared-statement settings + connection budget doc. | M11.2 | Post-MVP | M | HARD-06 |
| HARD-08 | Backups (WAL archive + base backups, encrypted) + timed PITR restore drill report. | M11.2 | Post-MVP | H | HARD-06 |
| HARD-09 | Autovacuum tuning for `driver_locations`, `outbox`; `pg_stat_statements` + `postgres_exporter`. | M11.2 | Post-MVP | L | HARD-06 |
| HARD-10 | structlog ↔ OTel correlation (`trace_id`, `span_id` in every log line). | M11.3 | Post-MVP | L | FND-08 |
| HARD-11 | OpenTelemetry SDK + auto-instrumentation + custom spans; Collector with tail sampling. | M11.3 | Post-MVP | M | HARD-10 |
| HARD-12 | Prometheus metrics (RED + business + infra exporters) with a cardinality test (no ids in labels). | M11.3 | Post-MVP | M | HARD-11 |
| HARD-13 | Grafana dashboards (7, as JSON in Git) and `docker-otel-lgtm` in compose. | M11.3 | Post-MVP | M | HARD-12 |
| HARD-14 | SLOs + burn-rate alerts + runbooks (`docs/runbooks/`). | M11.3 | Post-MVP | M | HARD-12 |
| HARD-15 | Health/readiness/startup probes in the chart; graceful shutdown (drain, commit offsets, close pools) verified by a rolling deploy under load. | M11.4 | Post-MVP | M | CICD-08 |
| HARD-16 | Redis in compose/chart + `clients/redis.py` (timeouts 200 ms, pool). | M11.4 | Post-MVP | L | — |
| HARD-17 | Redis GEO driver index + sweeper + PostGIS fallback + Locust benchmark ADR (300 vs 3,000 updates/s). | M11.5 | Post-MVP | H | HARD-16, DRV-08 |
| HARD-18 | Circuit breakers + fallbacks (OSRM, Redis, PSP), `circuit_breaker_state` metric, bulkheads. | M11.4 | Post-MVP | M | HARD-16 |
| HARD-19 | Retry policy audit: one layer per call site per doc 16 §1 table; tests for retry-on-`40001`. | M11.4 | Post-MVP | M | HARD-18 |
| HARD-20 | Reconciliation worker (stuck rides, missing fares, unpaid payments, ledger Σ) with alerts. | M11.4 | Post-MVP | M | RIDE-16, PAY-11 |
| HARD-21 | RBAC: roles/permissions (doc 14 §3), admin account seeding, replace the internal ops token on refunds, authz matrix test for every route × (anon, rider A, rider B, driver, admin). | M11.5 | Post-MVP | H | AUTH-08 |
| HARD-22 | Locust small-scale run + report; fix the first bottleneck found (doc 15 Part B §4 loop). | M11.6 | Post-MVP | M | HARD-13 |
| HARD-23 | Chaos drills: kill Redis, a Kafka broker, an api pod under load; no data loss; postmortem written. | M11.6 | Nice-to-Have | M | HARD-22 |
| HARD-24 | Production readiness review against doc 17 [P1]/[P2] with evidence links. | M11.6 | Post-MVP | L | all above |

### Testing requirements

| Area | Tests |
|---|---|
| Security | Authz matrix (every route × principal); rate-limit tests (fixed window boundary, `Retry-After`); headers present; ZAP baseline scan (Nice-to-Have). mTLS: a pod without a sidecar can't reach Postgres. |
| Database | Replica-lag experiment shows read-your-writes routing works; restore drill timed and documented. |
| Observability | One trace spans API → outbox → relay → consumer; metric cardinality test; alerts fire in a staged failure. |
| Reliability | Toxiproxy/`respx` tests: OSRM timeout → breaker opens → fallback quality flag; Redis down → PostGIS fallback; PSP outage → deferred capture; SIGTERM during requests → zero 5xx. |
| Performance | Locust 1k-user run meets p99 < 200 ms sync APIs and p95 solo match < 2 s (doc 01 §3.1). |

### Deliverables

A production-ready platform: mTLS mesh, rate limits, secrets management, replicated and backed-up database, full telemetry with SLOs and alerts, breakers and retries with tested fallbacks, Redis hot paths, RBAC, and a documented performance baseline.

### Definition of Done

- [ ] Doc 17 [P1] items all checked with evidence; [P2] items checked or ticketed with owners.
- [ ] Restore drill and one chaos drill performed and written up.
- [ ] Locust small-scale report meets the doc 01 §3.1 targets.

---

## 12. Recommended testing strategy by phase (summary)

Pyramid and tooling per doc 15: many fast unit tests on `services/`, real PostGIS for repositories,
a thin layer of API/E2E tests driven by bots.

| Phase | Unit (pure) | Integration (real deps) | API / contract | E2E / other | Must-have test |
|---|---|---|---|---|---|
| 1 | Money (Hypothesis), cursor, scrubber | readiness, migration round trip | problem+json shapes | compose smoke | Money allocation sums exactly |
| 2 | password policy, JWT codec negatives | unique email/phone races, rotation | auth flow, identical login errors | — | Refresh reuse revokes family |
| 3 | geo/H3 helpers, oracle, calculators | OSRM via `respx`; real OSRM (opt-in) | estimate endpoints, fallback | — | lng/lat ordering |
| 4 | ping validation, ranking | KNN order, filters, `EXPLAIN` index use | driver guards, fuzzed eligible output | two driver bots | Stale and out-of-order pings ignored |
| 5 | state machine (stateful Hypothesis), trip plan | active-ride race, driver race, job idempotency, outbox atomicity | lifecycle + ownership + idempotent replay | rider + driver bots | One active ride per rider under concurrency |
| 6 | doc 07 golden numbers, invariants | EXCLUDE constraint, fare idempotency | estimate/quote/receipt | receipt == quote in E2E | ₹367.00 receipt to the paisa |
| 7 | **brute-force oracle**, capacity, allocation goldens | concurrent insertion CAS, corridor order, deferrable re-sequence | join/leave conflicts, privacy | 2 riders + 1 driver pool demo | Oracle test |
| 8 | ledger Σ = 0, refund bounds | duplicate capture, serializable retry | pay/verify/refund, ops guard | flaky PSP captured once | No double charge |
| 9 | envelope, classification | relay → Kafka → consumer, dedupe, DLQ | event schema contracts | async fare within 60 s | Relay crash re-publish deduped |
| 10 | — | — | oasdiff gate | deliberately failing PRs | Every gate fails once and passes once |
| 11 | breaker state machine | replica lag, PgBouncer, Redis fallback | authz matrix (all routes) | Locust, restore drill, chaos | Authz matrix 100% of routes |

Fakes at the port boundary only (doc 15 §4): `HaversineOracle`, `FakePaymentProvider`, `FrozenClock`, in-memory event bus. Never mock SQLAlchemy.

---

## 13. Backlog (intentionally not scheduled)

Designed in docs 01–20 but outside the requested phases. Pick up after Phase 11 or as Nice-to-Have.

| Item | Design ref | Tag |
|---|---|---|
| Phone OTP login, MFA for admins, breached-password check | doc 14 §2.4 | Post-MVP |
| Admin/ops APIs (search, suspend, approve drivers, rate card management, feature flags UI) | doc 01 §2.3 | Post-MVP (needs RBAC + schema gap S4) |
| Ratings (Bayesian driver score as matching tie-break) | doc 20 §6.1 | Nice-to-Have |
| Saved places, payment methods (tokenised) | doc 01 R-3 | Post-MVP |
| Wallet, multi-currency, FX ledger transactions | doc 20 §6.1 | Nice-to-Have |
| DPDP: retention jobs, `DELETE /v1/me` anonymisation saga, PII field encryption | doc 14 §7–§8 | Post-MVP |
| Driver documents and approval workflow | doc 01 D-1, doc 04 §3.2 | Post-MVP (schema gap S4) |
| Intercity corridor indexing with `h3.grid_path_cells` | doc 20 §6.3 | Nice-to-Have |
| Service extraction (Tracking, Matching), Schema Registry, Debezium CDC | doc 03 §3, doc 18 P7 | Nice-to-Have |
| Temporal for the proposal saga | doc 16 §4 | Nice-to-Have |

---

## 14. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Python 3.15 wheels missing (G10) | FND-01 first; pin 3.13 if needed. |
| OSRM preprocessing too slow or memory-hungry | City bbox extract only; `HaversineOracle` for all unit tests; real OSRM only for smoke/E2E. |
| Planner bugs under unusual stop orders | Brute-force oracle test (POOL-02) is mandatory before any optimisation. |
| Dispatch races (double offers, double seats) | DB constraints first (`ix_one_active_*`), conditional updates, trip `version` CAS, explicit concurrency tests. |
| Synchronous dispatch makes `POST /rides` slow | OSRM `table` with 400 ms budget and fallback; measure in Phase 11; Kafka path in EVT-12. |
| Pool never matches in manual testing | Bots with overlapping routes; simulator (POOL-18). |
| Schema gaps block tickets (§15) | Decide before the dependent phase starts; workarounds are listed per ticket. |
| `init.sh` runs migrations on every start | Fine for compose; the Helm chart runs migrations as a pre-sync Job (CICD-08). |
| Scope creep into admin/UI | Bots + Swagger only until Phase 11. |
| Missing API design doc (G1) | FND-10 restores doc 08 before feature work starts. |

---

## 15. Schema gaps found during review (outside this plan's scope)

Migrations are marked complete, so this plan doesn't create them. Each gap blocks or degrades a
specific ticket. Decide whether to add a follow-up migration before the dependent phase starts.

| # | Gap | Blocks / degrades | Workaround used in this plan |
|---|---|---|---|
| S1 | `users.token_version` missing | Logout-all invalidating access tokens (doc 14 §2.1) | AUTH-09 revokes refresh families; access tokens expire in 15 min |
| S2 | `driver_locations` has no `h3_r8`/`h3_r9` column + btree index | H3 equality filtering (DRV-07) | H3 k-rings drive PostGIS radius expansion; Redis H3 sets later (HARD-17) |
| S3 | `EventType` lacks `DRIVER_ARRIVED`, `RIDE_CANCELLED`, `PAYMENT_FAILED`, `PAYMENT_REFUNDED`, `TRIP_STOPS_CHANGED` | Those events in Phase 9 (RIDE-15, EVT-02) | Logged as `outbox.unmapped`; consumers rely on available events |
| S4 | `drivers.status` / `approved_at` missing | Driver approval workflow, admin approval APIs | `drivers.availability` = profile activation (D5) |
| S5 | No `audit_log` table (doc 04 §3.9) | Admin action audit (doc 14 §1) | Structured audit log events until RBAC/admin work |
| S6 | No `driver_location_history` table (doc 04 §3.6) | Location history, GPS fraud analysis | Deferred to EVT-17 (Parquet sink is an alternative) |
| S7 | `payment_attempts` has no amount column | Per-attempt partial refund amounts | Amounts recorded in ledger entries keyed by `txn_id` |

---

## 16. First two weeks, concretely

1. **FND-01** Python/wheel check → ADR-0001. This blocks everything.
2. **FND-02, FND-03, FND-04, FND-05, FND-06** (skeleton, config, DB, DI).
3. **FND-16** test harness, then **CICD-01** so every later PR is gated.
4. **FND-07 … FND-13** standards (errors, logging, context, pagination, OpenAPI, health) and restore doc 08 (FND-10).
5. **FND-14** `Money` with Hypothesis tests, `GeoPoint`, clock, ids.
6. **FND-15** OSRM in compose with the Hyderabad extract; confirm a route query works.
7. Start **AUTH-01 … AUTH-04** and **GEO-01 … GEO-03** in parallel (no shared files).
