\# 19 — Implementation Plan (execution roadmap)
\

\
\> \*\*Audience:\*\* the developer writing the code, starting now.
\
\> \*\*Purpose:\*\* an ordered, ticket-level build plan. It does \*\*not\*\* redefine architecture. Every
\
\> design decision is referenced back to docs 01–21. When this plan and a design doc disagree, the
\
\> \*\*Decisions\*\* table in §1.3 explains why and which one wins.
\
\> \*\*Replaces:\*\* the previous "core-first" stage plan in this file. Doc 18 is still the long-term
\
\> skill roadmap. Doc 20 is still the Kubernetes/mesh design (now exercised on \*\*minikube\*\*).
\
\> \*\*Deployment target:\*\* production is \*\*Docker Compose on one \~$12 VPS\*\* (\`caddy\` + \`app\` +
\
\> \`postgres\`). Kafka, OSRM, Kubernetes, Istio, Redis and the observability stack are \*\*not\*\* deployed
\
\> there; they are built behind adapters and exercised on a \*\*local minikube\*\* cluster for learning.
\
\> The full rationale, memory budget, and compose contract are in
\
\> [doc 21 — Deployment profiles]\(21-deployment-profiles.md). Read it before Phase 1.
\

\
\---
\

\
\## 0. How to use this plan
\

\
\### 0.1 Legend
\

\
\| Tag | Meaning |
\
\|---|---|
\
\| \*\*MVP\*\* | Required for a usable rider ↔ driver product: solo + pool rides, priced, paid. |
\
\| \*\*Post-MVP\*\* | Required before calling the system production-ready (docs 16, 17). |
\
\| \*\*Nice-to-Have\*\* | Learning or optimisation value. Skip it without blocking anything else. |
\
\| \*\*L / M / H\*\* | Complexity: \*\*Low\*\* (≤ 1 day, well-understood), \*\*Medium\*\* (2–4 days, some design inside the ticket), \*\*High\*\* (≥ 1 week, or correctness-critical with concurrency or algorithms). |
\

\
Ticket IDs: \`FND\` foundation, \`AUTH\`, \`GEO\`, \`DRV\` drivers, \`RIDE\`, \`FARE\`, \`POOL\`, \`PAY\`, \`EVT\` events,
\
\`CICD\`, \`HARD\` hardening. A ticket is the unit of one PR.
\

\
\### 0.2 Order of work inside every ticket
\

\
Follows the layer direction in doc 03 §2.3. Pure logic first, because that's where the bugs are and it
\
needs no database:
\

\
1\. \`src/schemas/\` DTOs and value objects
\
2\. \`src/services/\` pure logic + \*\*unit tests\*\*
\
3\. \`src/repositories/\` / \`src/clients/\` + \*\*integration tests\*\* (real PostGIS via testcontainers)
\
4\. \`src/controller/\` use case (transaction boundary)
\
5\. \`src/api/\` router + \*\*API tests\*\* (httpx \`ASGITransport\`)
\

\
One file per feature, same name across layers (\`api/rides.py\`, \`controller/rides.py\`, \`services/rides.py\`, …), doc 03 §2.2.
\

\
\### 0.3 Definition of Done (applies to every ticket)
\

\
\- [ ] Code follows the layer rules; \`lint-imports\` passes (from FND-16 onward).
\
\- [ ] \`ruff check\`, \`black --check\`, and \`mypy\` pass (strict on \`src/services\` and \`src/schemas\`).
\
\- [ ] The tests listed in the ticket exist and pass locally (\`pytest tests/unit tests/integration\`).
\
\- [ ] New endpoints appear in OpenAPI with request/response models, error responses, and an example.
\
\- [ ] No secrets, tokens, passwords, or precise addresses in logs (doc 13 §2.3).
\
\- [ ] Any decision not already made by docs 01–20 is written as a short ADR in \`docs/adr/\`.
\

\
\### 0.4 Definition of Done for a phase
\

\
A phase is done when \*\*all MVP tickets are done\*\*, its \*\*exit demo\*\* runs from a clean
\
\`docker compose up\`, and its \*\*phase DoD checklist\*\* is ticked. Post-MVP and Nice-to-Have tickets may
\
roll over to later phases. Record that in the phase's "Carry-over" line.
\

\
\---
\

\
\## 1. Baseline and review findings
\

\
\### 1.1 Already complete (out of scope for this plan)
\

\
\| Item | Where | Notes for implementers |
\
\|---|---|---|
\
\| Database schema design | doc 04, \`src/alembic/versions/rev1.py\` | 22 tables, all in the \*\*\`public\`\*\* schema (not schema-per-module as doc 04 shows). Keep the "a feature's repository touches only its own tables" rule by convention (doc 03 §2.2). |
\
\| SQLAlchemy models | \`src/models/\*.py\` | Timestamp columns use the \`\_datetime\` suffix (\`requested_datetime\`, \`expires_datetime\`, …). Contact column is \`users.phone_number\`, plate is \`vehicles.number_plate\`. Model PK defaults are \`uuid4\`. Repositories must pass explicit UUIDv7 ids (FND-14). |
\
\| Alembic migrations | \`rev0\`, \`rev1\` | Extensions \`citext\`, \`postgis\`, \`btree_gist\`, the \`rate_cards\` EXCLUDE constraint, the deferrable \`(trip_id, stop_sequence)\` unique constraint, partial unique indexes (\`ix_one_active_ride_per_rider\`, \`ix_one_active_trip_per_driver\`, \`ix_one_active_vehicle_per_driver\`), the \`shared_rides\` view. |
\
\| Initial project setup | \`pyproject.toml\`, \`src/\` layer folders, \`src/enums.py\` | \`src/app.py\` is a single \`/healthz\` route today. |
\
\| Docker environment | \`Dockerfile\`, \`docker-compose.yml\`, \`scripts/init.sh\` | Compose runs \`postgres\` (PostGIS 16-3.4) and \`app\`. \`init.sh\` runs \`create_migration.py\` (creates the DB only, despite the name) and \`alembic upgrade head\` on every start. |
\

\
\### 1.2 Gaps found while reviewing docs 01–20 against the code
\

\
\| # | Finding | Impact | Handled in |
\
\|---|---|---|---|
\
\| G1 | \*\*\`08-api-design.md\` is a byte-identical copy of \`07-fare-allocation.md\`.\*\* The API design doc is missing. | No written API conventions. | FND-10 writes the conventions into a restored doc 08. Until then, this plan's §3 is the source. |
\
\| G2 | \`rides.quote_id\` is \`NOT NULL\` and \`fare_quotes\` requires a \`rate_card_id\`. | Ride creation (Phase 5) can't happen before quote creation (Phase 6). | Phase 6 milestone \*\*M6.1 is pulled forward\*\* and built before Phase 5 (§2). |
\
\| G3 | The requested ride states (\`SEARCHING\`, \`DRIVER_ACCEPTED\`, \`RIDE_STARTED\`) don't exist in the \`RideStatus\` enum. | Renaming = migration and diverges from doc 02's ubiquitous language. | Mapped to existing values (D3, Phase 5 §5.0). |
\
\| G4 | \`tracking.driver_locations\` has no H3 column. | "H3-based filtering" in Phase 4 can't be a SQL equality filter. | DRV-07 uses H3 k-rings to drive radius expansion with PostGIS as the exact filter. Schema gap S2 (§15) for the equality version. |
\
\| G5 | \`drivers\` has no approval \`status\`/\`approved_at\` (doc 04 has them). | No driver approval workflow. | Out of scope (RBAC/admin deferred). \`drivers.availability\` is used as profile activation (D5). |
\
\| G6 | \`users\` has no \`token_version\`. | "Logout all devices" (doc 14) can't invalidate access tokens. | AUTH-09 revokes refresh-token families. Access-token invalidation waits for schema gap S1. |
\
\| G7 | No \`driver_offers\` table (old doc 19 assumed one). | Offer state must live elsewhere. | Offer = \`trips\` row in \`DISPATCHING\` + ride \`DRIVER_OFFERED\` + \`scheduled_jobs\` \`EXPIRE_DRIVER_OFFER\` (RIDE-07). |
\
\| G8 | Outbox \`EventType\` enum lacks \`DRIVER_ARRIVED\`, \`RIDE_CANCELLED\`, \`PAYMENT_FAILED\`, \`PAYMENT_REFUNDED\`, \`TRIP_STOPS_CHANGED\`. | Some events requested for Phase 9 can't be written. | Schema gap S3. EVT-02 maps what exists. |
\
\| G9 | No test tooling (\`pytest\`, \`hypothesis\`, \`testcontainers\`) in \`pyproject.toml\`; \`isort\`/\`flake8\` present but doc 12 replaces them with ruff. | Can't satisfy any testing requirement. | FND-02, FND-16. |
\
\| G10 | \`requires-python = ">=3.15"\` and base image \`python:3.15-slim\`. Doc 12 §1 flags missing wheels for \`asyncpg\`, \`psycopg\`, \`h3\`, \`confluent-kafka\`, \`shapely\`. | Docker build may fail or compile from source. | FND-01 (first ticket, blocking). |
\
\| G11 | No service-area / city configuration (doc 05 §2 assumes a cities config with a UTM SRID). | Can't validate "outside service area" or choose rate cards and SRIDs. | GEO-06. |
\
\| G12 | Driver-facing "what is my current offer / trip?" endpoint missing. WebSockets come later (Phase 9). | Drivers can't learn about offers. | RIDE-10 (polling endpoints). |
\
\| G13 | \`DRIVER_ARRIVED\` state has no API in the requested list; history/active-ride reads and location pings are also unlisted. | Lifecycle can't complete; doc 01 R-13/D-3 unmet. | RIDE-09, RIDE-11, DRV-05. |
\
\| G14 | Refund (Phase 8) is normally a support/admin action, but RBAC is deferred. | No safe caller for \`POST /payments/refund\`. | PAY-07 guards it with an internal ops token until RBAC (HARD-21). |
\
\| G15 | Writing outbox rows only in Phase 9 means retrofitting every use case. | Large, risky refactor later. | RIDE-15 writes outbox rows from Phase 5. Phase 9 adds the in-process dispatcher (VPS) and the Kafka publisher (minikube). |
\
\| G16 | The README index doesn't list doc 20, and its filename is \`20-deployement-plan-and-decisions.md\` (typo). | Minor discoverability issue. | FND-10 (docs touch-up). |
\
\| G17 | The \~2 GB VPS cannot run OSRM, Kafka, Kubernetes, or an observability stack (docs 03, 09, 11, 13 assume them). | Plan as first written would be undeployable on the target host. | Doc 21 profiles; adapters in FND-06/FND-18; phases 3, 9, 10, 11 re-scoped below. |
\
\| G18 | \`docker-compose.yml\` publishes Postgres on \`0.0.0.0:5432\`, and \`init.sh\` runs \`uvicorn --reload\` when \`WORKER_COUNT=1\`. | Unsafe on a public host. | FND-17 adds \`docker-compose.prod.yml\` and gates \`--reload\` on \`APP_ENV != prod\`. |
\
\| G19 | Without OSRM, ETAs are haversine estimates, which cannot prove a pool detour guarantee. | Pool must not be enabled on the VPS by default. | D12/D13: \`POOL_ENABLED\` derived from \`ROUTING_PROVIDER\`; solo rides work with flagged estimates. |
\

\
\### 1.3 Decisions this plan makes (where the request and the docs diverge)
\

\
\| # | Decision | Reason | Reference |
\
\|---|---|---|---|
\
\| D1 | Password hashing uses \*\*bcrypt\*\* via \`pwdlib\`'s \`BcryptHasher\` behind a \`PasswordHasher\` port. | Requested explicitly. Doc 14 §2.4 prefers argon2id. The port and \`pwdlib\`'s multi-hasher verify make a later switch a config change with rehash-on-login. | doc 14 §2.4 |
\
\| D2 | Refresh tokens are \*\*signed JWTs\*\* (\`typ=refresh\`, \`jti\` = \`refresh_tokens.id\`, \`fam\` = \`family_id\`) \*\*and\*\* stored as a SHA-256 hash. Verification checks the signature \*and\* the DB row. | Requested "JWT refresh tokens". Keeps doc 14's rotation, reuse detection, and server-side revocation. | doc 14 §2.1–2.3 |
\
\| D3 | API \`status\` fields expose the \*\*stored \`RideStatus\` values\*\*. The requested lifecycle names are aliases documented in Phase 5 §5.0. | One vocabulary (doc 02 §7). Renaming needs a migration. | doc 02 §3.2, doc 04 §3.3 |
\
\| D4 | All routes are mounted under \*\*\`/v1\`\*\*. Paths in this plan omit the prefix in prose but include it in API tables. | Docs 03, 14, 15 use \`/v1\`. | doc 03 §4 |
\
\| D5 | \`drivers.availability\` (\`ACTIVE\`/\`INACTIVE\`) = \*\*profile activated/deactivated\*\*. Online/offline = presence of a \`driver_locations\` row (\`AVAILABLE\`/\`ON_TRIP\`); going offline deletes the row. | The implemented schema has no approval status, and two separate flags are needed. | doc 04 §3.2, §3.6 |
\
\| D6 | \*\*Black\*\* is the formatter of record, \*\*ruff\*\* is the linter (lint + import sort, \`ruff format\` not used). | Requested Black. Doc 12 suggests \`ruff format\`. Running both formatters causes churn. | doc 12 §1 |
\
\| D7 | "Account type" checks (rider-only, driver-only) are done in a \`require_account(UserRole.DRIVER)\` dependency. This is \*\*not RBAC\*\*. The permission matrix of doc 14 §3 is HARD-21. | Requested: no RBAC now, but driver endpoints must not be callable by riders. | doc 14 §3 |
\
\| D8 | Dispatch is \*\*synchronous inside \`POST /rides\`\*\* until Phase 9. It still returns \`202\` with the ride's current status. Clients poll \`GET /rides/{id}\`. | Keeps the async contract (doc 03 §1 decision 3) without Kafka yet. | doc 03 §1, §4.1 |
\
\| D9 | \`GET /rides/fare-estimate\` is a \*\*stateless estimate\*\* (no row). \`POST /fare-quotes\` \*\*persists\*\* a quote with expiry. \`POST /rides\` accepts a \`quote_id\`, or pickup/dropoff and creates the quote inline. | GET must be safe and cacheable. The ride needs a persisted quote (G2). | doc 01 §1.7, doc 04 §3.7 |
\
\| D10 | No DI framework. Singletons (engine, httpx client, routing client, PSP adapter) live in an \`AppContainer\` created in the FastAPI lifespan; per-request objects come from \`Depends\` providers in \`src/api/deps.py\`. Tests override with \`app.dependency_overrides\`. | Minimal moving parts, idiomatic FastAPI. | doc 03 §2.3 |
\
\| D11 | \*\*Three deployment profiles\*\*: \`local\`, \`vps\` (production, Compose), \`minikube\` (learning). One image; behaviour chosen by settings (\`ROUTING_PROVIDER\`, \`EVENT_TRANSPORT\`, \`CACHE_BACKEND\`, \`RATE_LIMIT_BACKEND\`, \`DRIVER_INDEX\`, \`RUN_BACKGROUND_WORKERS\`). | The $12 host can't run the full target stack. | doc 21 §1, §3 |
\
\| D12 | Infrastructure beyond Postgres is \*\*behind ports\*\*: \`TravelTimeOracle\`, \`EventPublisher\`, \`Cache\`, \`RateLimiter\`, \`DriverIndex\`. Default adapters need nothing but Postgres and the process. Kafka, Redis and OSRM adapters are built and tested, and run on minikube. | Learn them without making production depend on them. | doc 21 §3 |
\
\| D13 | \*\*Pool requires road-accurate routing.\*\* \`POOL_ENABLED\` is forced \`false\` when \`ROUTING_PROVIDER=haversine\`. Solo rides work with \`eta_quality="estimated"\`. | Straight-line estimates cannot prove a detour guarantee. | doc 16 §3, doc 21 §2.8 |
\
\| D14 | \*\*Redis is not deployed on the VPS initially.\*\* If added, it is a separate container behind a compose profile. It is deployed on minikube from the start. | PostGIS and in-process equivalents suffice; fewer things to run and back up. | doc 21 §2.2 |
\
\| D15 | \*\*Background loops (scheduler, matching, outbox dispatcher) run inside the app process\*\* on the VPS (\`RUN_BACKGROUND_WORKERS=true\`) and as separate Deployments on minikube. Each loop takes a Postgres advisory lock, so it is safe in either layout. | Saves a container's RAM; same code in both profiles. | doc 21 §3 rule 3 |
\
\| D16 | \*\*Kubernetes is learned on minikube\*\*, not deployed to AWS. Doc 20's \`deploy/kind/\` becomes \`deploy/minikube/\`. Istio mTLS and ArgoCD are optional learning steps there. | Learning goal without cloud cost. | doc 21 §5 |
\
\| D17 | Production deploy = GitHub Actions builds/scans/pushes the image to GHCR, then SSH + \`docker compose pull && up -d\`. Never build images on the VPS. | 2 GB host; keeps CI as the only build path. | doc 21 §2.7 |
\

\
\---
\

\
\## 2. Phase map and dependencies
\

\
\`\`\`mermaid
\
flowchart LR
\
&#x20; P1[P1 Foundation] --> P2[P2 Auth]
\
&#x20; P1 --> P3[P3 Geo]
\
&#x20; P1 -.recommended pull-forward.-> C1[P10 M10.1 PR checks]
\
&#x20; P2 --> P4[P4 Drivers]
\
&#x20; P3 --> P4
\
&#x20; P3 --> F1[P6 M6.1 Fare core + quotes]
\
&#x20; P4 --> P5[P5 Rides]
\
&#x20; F1 --> P5
\
&#x20; P5 --> P6[P6 M6.2+ Final fares]
\
&#x20; P5 --> P7[P7 Pool]
\
&#x20; P6 --> P7
\
&#x20; P6 --> P8[P8 Payments]
\
&#x20; P5 --> P9[P9 Events]
\
&#x20; P7 --> P9
\
&#x20; P8 --> P9
\
&#x20; C1 --> P10[P10 CI/CD full]
\
&#x20; P9 --> P11[P11 Hardening]
\
&#x20; P10 --> P11
\
\`\`\`
\

\
\*\*Execution order:\*\* P1 → (P10 M10.1, optional but recommended) → P2 ∥ P3 → P4 → \*\*P6 M6.1\*\* → P5 → P6 (rest) → P7 → P8 → P9 → P10 → P11.
\
P2 and P3 have no dependency on each other and can be interleaved.
\

\
\### 2.0 Where each phase runs (profiles, doc 21)
\

\
\| Phase | \`vps\` (production) | \`minikube\` (learning) |
\
\|---|---|---|
\
\| 1 Foundation | Yes (prod compose, FND-17) | — |
\
\| 2 Auth | Yes | — |
\
\| 3 Geo | H3, haversine oracle, estimate APIs (flagged \`estimated\`); optional hosted routing | OSRM client against the OSRM pod |
\
\| 4 Drivers | Yes (PostGIS KNN) | Redis GEO adapter (HARD-17) |&#x20;
\
\| 5 Rides | Yes (in-process scheduler) | Separate \`scheduler\` Deployment |
\
\| 6 Fares | Yes | Redis surge (FARE-12) |
\
\| 7 Pool | \*\*Code complete, disabled\*\* unless road-accurate routing is configured (D13) | Enabled with OSRM |
\
\| 8 Payments | Yes, \`FakePaymentProvider\` (RPO 24 h; no real card money) | — |
\
\| 9 Events | Outbox + in-process dispatcher | Outbox relay + \*\*Kafka\*\* + consumers |
\
\| 10 CI/CD | Build → GHCR → SSH Compose deploy | Helm on minikube, optional ArgoCD |
\
\| 11 Hardening | \*\*11A\*\* single-host hardening (security, backups, logs, resilience) | \*\*11B\*\* learning track (Istio, Prometheus/Grafana/OTel, Redis, CNPG, PgBouncer) |
\

\
\### 2.1 Milestone summary
\

\
\| Phase | Milestone | Tag | Complexity | Depends on |
\
\|---|---|---|---|---|
\
\| 1 | M1.1 Toolchain and dependencies | MVP | L | — |
\
\| 1 | M1.2 App skeleton, config, DI, DB session | MVP | M | M1.1 |
\
\| 1 | M1.3 API standards: errors, logging, request context, pagination, OpenAPI | MVP | M | M1.2 |
\
\| 1 | M1.4 Shared value objects and utilities | MVP | M | M1.1 |
\
\| 1 | M1.5 Docker Compose: dev stack (FastAPI + PostgreSQL), optional OSRM/Redis/Kafka profiles, \*\*VPS prod compose\*\* | MVP | M | M1.2 |
\
\| 1 | M1.6 Test harness and local quality gate | MVP | M | M1.2 |
\
\| 2 | M2.1 Registration and password security | MVP | M | P1 |
\
\| 2 | M2.2 JWT access/refresh, rotation, current user | MVP | H | M2.1 |
\
\| 2 | M2.3 Logout and reuse-detection grace window | Post-MVP | L | M2.2 |
\
\| 3 | M3.1 H3 and geometry helpers | MVP | L | M1.4 |
\
\| 3 | M3.2 Routing ports: haversine oracle (default), OSRM client, route/distance/ETA | MVP | M | M1.5, M3.1 |
\
\| 3 | M3.3 Service area config and estimate APIs | MVP | M | M3.2 |
\
\| 3 | M3.4 Route cache, OSRM resilience, optional hosted routing adapter | Post-MVP | M | M3.2 |
\
\| 4 | M4.1 Driver profile and vehicle | MVP | M | P2 |
\
\| 4 | M4.2 Availability and location ingestion | MVP | M | M4.1, P3 |
\
\| 4 | M4.3 Eligible driver discovery | MVP | H | M4.2 |
\
\| 4 | M4.4 Driver bot | MVP | L | M4.2 |
\
\| 6 | \*\*M6.1 Fare calculator, rate cards, quotes (pulled forward)\*\* | MVP | M | P3 |
\
\| 5 | M5.1 Ride/Trip domain core | MVP | H | M6.1 |
\
\| 5 | M5.2 Ride creation and dispatch | MVP | H | M5.1, M4.3 |
\
\| 5 | M5.3 Offer accept/reject/timeout | MVP | H | M5.2 |
\
\| 5 | M5.4 Arrive, start, complete, cancel | MVP | M | M5.3 |
\
\| 5 | M5.5 Idempotency, outbox writes, reads | MVP | M | M5.2 |
\
\| 6 | M6.2 Final fare, cancellation fee, receipt | MVP | M | M5.4 |
\
\| 6 | M6.3 Pricing extensibility: surge/dynamic/regional hooks | Post-MVP | M | M6.1 |
\
\| 6 | M6.4 Driver pay engine | Post-MVP | M | M6.2 |
\
\| 7 | M7.1 Insertion planner (pure) | MVP | H | M5.1 |
\
\| 7 | M7.2 Candidate filtering and repositories | MVP | M | M7.1 |
\
\| 7 | M7.3 Matching worker and optimistic commit | MVP | H | M7.2 |
\
\| 7 | M7.4 Shared-ride APIs: request, join, leave | MVP | H | M7.3 |
\
\| 7 | M7.5 Pool pricing and fare allocation | MVP | M | M7.3, M6.2 |
\
\| 7 | M7.6 Proposal mode saga | Nice-to-Have | H | M7.4 |
\
\| 7 | M7.7 Hungarian assignment and simulator | Nice-to-Have | H | M7.3 |
\
\| 8 | M8.1 Payment abstraction and fake PSP | MVP | M | M6.2 |
\
\| 8 | M8.2 Initiate, verify, status, ledger | MVP | H | M8.1 |
\
\| 8 | M8.3 Refunds | MVP | M | M8.2 |
\
\| 8 | M8.4 Real PSP adapter, webhooks, reconciliation | Post-MVP | H | M8.3 |
\
\| 9 | M9.1 Event transport port, envelope, contracts (Kafka infra on minikube) | Post-MVP | M | P5 |
\
\| 9 | M9.2 Outbox dispatcher: in-process (VPS) and Kafka relay (minikube) | Post-MVP | M | M9.1 |
\
\| 9 | M9.3 Consumer framework: inbox, retries, DLQ | Post-MVP | H | M9.2 |
\
\| 9 | M9.4 Move workflows to consumers (in-process handlers; Kafka consumers on minikube) | Post-MVP | H | M9.3 |
\
\| 9 | M9.5 WebSocket tracking and notifications (minikube only) | Nice-to-Have | H | M9.4 |
\
\| 10 | M10.1 PR pipeline: lint, types, unit | MVP | L | M1.6 |
\
\| 10 | M10.2 Integration, migration, security, coverage gates | Post-MVP | M | M10.1 |
\
\| 10 | M10.3 Build, scan, publish image | Post-MVP | M | M10.2 |
\
\| 10 | M10.4 Deploy to the VPS (SSH + Compose) | Post-MVP | M | M10.3 |
\
\| 10 | M10.5 Minikube deploy (Helm; optional ArgoCD) | Nice-to-Have | H | M10.3 |
\
\| 11 | M11.1 VPS security hardening | Post-MVP | M | M10.4 |
\
\| 11 | M11.2 VPS database: pool sizing, backups, restore drill | Post-MVP | M | M10.4 |
\
\| 11 | M11.3 VPS logging, health, uptime monitoring | Post-MVP | L | M10.4 |
\
\| 11 | M11.4 In-process reliability: timeouts, retries, breakers, reconciliation | Post-MVP | M | P9 |
\
\| 11 | M11.5 RBAC and abuse controls | Post-MVP | H | M11.1 |
\
\| 11 | M11.6 Load baseline and VPS readiness review | Post-MVP | M | M11.1–M11.5 |
\
\| 11 | M11.7 \*(minikube)\* Istio mTLS, secrets operator | Nice-to-Have | H | M10.5 |
\
\| 11 | M11.8 \*(minikube)\* Observability: OTel, Prometheus, Grafana, Loki | Nice-to-Have | H | M10.5 |
\
\| 11 | M11.9 \*(minikube)\* Redis hot paths, CNPG replica, PgBouncer | Nice-to-Have | H | M10.5 |
\
\| 11 | M11.10 \*(minikube)\* Chaos drills and k8s readiness review | Nice-to-Have | M | M11.7–M11.9 |
\

\
\---
\

\
\## 3. Cross-cutting conventions (apply from Phase 1)
\

\
These fill the gap left by the missing doc 08 (G1) and collect rules spread over docs 03, 14, 15, 16.
\

\
\| Area | Convention | Source |
\
\|---|---|---|
\
\| Base path | \`/v1/...\`; tags per feature (\`auth\`, \`routes\`, \`drivers\`, \`rides\`, \`pricing\`, \`shared-rides\`, \`payments\`). | D4 |
\
\| Success bodies | The resource itself, no envelope. Lists: \`{"items": [...], "next_cursor": "..."\\|null}\`. | doc 15 §B1 (client code) |
\
\| Errors | RFC 9457 \`application/problem+json\`: \`type\`, \`title\`, \`status\`, \`detail\`, \`instance\`, plus \`code\` (stable \`UPPER_SNAKE\`), \`request_id\`, and \`errors[]\` for validation. | doc 19 (old), doc 14 §9 |
\
\| Not yours | Another user's resource returns \*\*404\*\*, never 403. | doc 14 §1, §3 |
\
\| Money | \`{"amount_minor": 34000, "currency": "INR"}\`. Never floats. | doc 02 §4, doc 04 §1 |
\
\| Coordinates | \`{"lat": 17.44, "lng": 78.35}\` validated by \`GeoPoint\`. Never WKT from clients. | doc 14 §5 |
\
\| Time | ISO-8601 UTC with \`Z\`. Server time from an injected \`Clock\`. | doc 15 §4 |
\
\| IDs | UUIDv7 generated in the app (\`uuid.uuid7()\` from the stdlib). | doc 04 §1 |
\
\| Idempotency | \`Idempotency-Key\` required on \`POST /rides\`, \`/cancel\`, \`/accept\`, \`/start\`, \`/complete\`, \`/shared-rides/\*\`, \`/payments\*\`. Stored in \`idempotency_keys\`. | doc 16 §7 |
\
\| Pagination | Keyset (cursor) only, default 20, max 100. | doc 04 §3.3 |
\
\| Transactions | Opened only in \`controller/\`. Conditional updates (\`WHERE status = :expected\`) or \`version\` checks on contended aggregates. | doc 03 §2.3, doc 04 §4 |
\
\| Ownership | Enforced in the repository query (\`WHERE rider_id = :principal\`), not in Python after loading. | doc 14 §3 |
\
\| Domain errors | Raised in \`services/\`/\`controller/\` as \`DomainError(code=...)\`, mapped to HTTP in \`api/\` only. | doc 03 §2.3 |
\
\| Events | From Phase 5, every state change writes its outbox row in the same transaction (G15). | doc 16 §5 |
\

\
\---
\

\
\## Phase 1 — Foundation & Application Infrastructure
\

\
\*\*Objective.\*\* Turn the scaffold into an application every later feature can plug into, without
\
revisiting infrastructure: configuration, DI, DB sessions, error and response standards, logging,
\
request context, pagination, OpenAPI, test harness, and Docker Compose stacks: a dev stack
\
(FastAPI + PostgreSQL, with optional OSRM/Redis/Kafka profiles) and a \*\*production VPS stack\*\*
\
(\`caddy\` + \`app\` + \`postgres\`, doc 21 §2).
\

\
\*\*Depends on:\*\* nothing. \*\*Design refs:\*\* doc 03 §2.2–2.5, doc 12 §1, doc 13 §2.3, doc 14 §5–6, §9, doc 15 §4–5, doc 16 §3 (timeouts).
\

\
\### Features
\

\
\- App factory with lifespan-managed resources, router registration, \`/v1\` prefix.
\
\- Typed settings (\`pydantic-settings\`, \`SecretStr\`), per-environment behaviour (\`APP_ENV=local|test|prod\`) and the \*\*profile switches\*\* from doc 21 §3 (\`ROUTING_PROVIDER\`, \`EVENT_TRANSPORT\`, \`CACHE_BACKEND\`, \`RATE_LIMIT_BACKEND\`, \`DRIVER_INDEX\`, \`RUN_BACKGROUND_WORKERS\`, \`POOL_ENABLED\`).
\
\- Async SQLAlchemy engine (asyncpg), session factory, \`UnitOfWork\`; small pool for the VPS (\`pool_size=5\`, \`max_overflow=5\`).
\
\- Ports with default adapters that need only Postgres and the process: \`Cache\` (in-memory), \`RateLimiter\` (in-process), \`EventPublisher\` (in-process dispatcher, Phase 9), \`TravelTimeOracle\` (haversine). Other adapters arrive in later phases.
\
\- Background-loop runner: starts registered loops as lifespan tasks when \`RUN_BACKGROUND_WORKERS=true\`; each loop holds a Postgres advisory lock (D15).
\
\- \`DomainError\` hierarchy → problem+json; validation errors → 422 problem+json; unknown errors → generic 500.
\
\- structlog JSON logging with request context and secret scrubbing.
\
\- Request ID middleware, timing, contextvars.
\
\- Keyset pagination helper and \`Page[T]\` response model.
\
\- OpenAPI standards: tags, operation IDs, error schemas, examples, export script.
\
\- \`Money\`, \`GeoPoint\`, \`Clock\`, UUIDv7 id generator.
\
\- Liveness/readiness endpoints.
\
\- Compose (dev): \`app\`, \`postgres\`; optional profiles \`routing\` (\`osrm-prepare\`, \`osrm\`), \`redis\`, \`events\` (Kafka), \`obs\`.
\
\- Compose (VPS): \`docker-compose.prod.yml\` with \`caddy\`, \`app\`, \`postgres\` (memory limits, no published DB port, log rotation, secrets), per doc 21 §2.3.
\
\- Test harness: unit, integration (testcontainers PostGIS), API tests; pre-commit; import-linter.
\

\
\### APIs
\

\
\| Method | Path | Auth | Response | Notes |
\
\|---|---|---|---|---|
\
\| GET | \`/healthz/live\` | none | \`200 {"status":"ok"}\` | No dependency checks (doc 16 §8). |
\
\| GET | \`/healthz/ready\` | none | \`200\` or \`503\` problem+json | \`SELECT 1\` on DB with a 1 s timeout. OSRM reported but not gating (fallback exists). |
\
\| GET | \`/healthz\` | none | \`200\` | Kept as an alias of live for current users of the route. |
\

\
\### Services / use cases
\

\
\| Module | Contents |
\
\|---|---|
\
\| \`src/utils/settings.py\` | \`Settings\` (DB URL parts from existing env vars, \`APP_ENV\`, \`LOG_LEVEL\`, JWT keys from Phase 2, \`DOCS_ENABLED\`, and the doc 21 §3 profile switches incl. \`OSRM_URL\`). |
\
\| \`src/utils/db.py\` | \`create_engine(settings)\`, \`session_factory\`, \`statement_timeout=2s\`, \`idle_in_transaction_session_timeout=10s\`, explicit \`pool_size\`/\`max_overflow\`. |
\
\| \`src/controller/uow\.py\` | \`UnitOfWork\` async context manager: begin, commit, rollback, \`retry_on_serialization(3)\` for \`40001\`/\`40P01\` (doc 16 §1). |
\
\| \`src/utils/errors.py\` | \`DomainError(code, message, http_status_hint)\`, \`NotFound\`, \`Conflict\`, \`ValidationFailed\`, \`Unauthorized\`, \`Forbidden\`, \`UpstreamUnavailable\`. |
\
\| \`src/api/errors.py\` | Exception handlers → problem+json. |
\
\| \`src/utils/logging.py\` | structlog config, \`scrub_processor\` (keys: \`password\`, \`token\`, \`authorization\`, \`refresh_token\`, \`otp\`, \`card\`). |
\
\| \`src/api/middleware.py\` | \`RequestContextMiddleware\` (request id, user id slot, timing, access log event \`http.request\`). |
\
\| \`src/schemas/pagination.py\`, \`src/utils/cursor.py\` | \`Page[T]\`, \`encode_cursor(sort_key, id)\`, \`decode_cursor\`, limit clamp. |
\
\| \`src/schemas/money.py\` | \`Money\` with currency check, \`+\`, \`-\`, comparisons, \`allocate(weights)\` (largest remainder). doc 02 §4. |
\
\| \`src/schemas/geo.py\` | \`GeoPoint(lat, lng)\` with range validation, frozen. |
\
\| \`src/utils/clock.py\`, \`src/utils/ids.py\` | \`Clock\` protocol + \`SystemClock\` + \`FrozenClock\`; \`new_id() -> UUID\` (UUIDv7). |
\
\| \`src/api/deps.py\` | \`get_settings\`, \`get_uow\`, \`get_clock\`, \`get_ids\`, container accessors (D10). |
\

\
\### Repositories
\

\
None yet. Add \`src/repositories/base.py\` with a small \`BaseRepository(session)\` helper only if a second repository needs it.
\

\
\### Database interactions
\

\
Readiness probe \`SELECT 1\`. No schema changes (migrations are complete).
\

\
\### External integrations
\

\
\- \*\*OSRM\*\* (dev \`routing\` profile and minikube only, \*\*never on the VPS\*\*): \`ghcr.io/project-osrm/osrm-backend\` with MLD pipeline (\`osrm-extract\` → \`osrm-partition\` → \`osrm-customize\` → \`osrm-routed --algorithm mld\`).
\
\- OSM extract: Hyderabad/Telangana, cut with \`osmium extract --bbox\` (doc 05, doc 20 §6.1). A full India extract needs \~16 GB RAM to preprocess.
\
\- \*\*VPS\*\*: Caddy (automatic HTTPS), GHCR (image source), S3 (backups, Phase 11A).
\

\
\### Tickets
\

\
Milestones: \*\*M1.1\*\* = FND-01, 02 · \*\*M1.2\*\* = FND-03, 04, 05, 06, 13, 18 · \*\*M1.3\*\* = FND-07, 08, 09, 10, 11, 12 · \*\*M1.4\*\* = FND-14 · \*\*M1.5\*\* = FND-15, 17 · \*\*M1.6\*\* = FND-16.
\

\
\| ID | Ticket | Tag | Cx | Depends | Key files |
\
\|---|---|---|---|---|---|
\
\| FND-01 | Verify wheels for \`asyncpg\`, \`psycopg[binary]\`, \`h3\`, \`orjson\`, \`bcrypt\` on Python 3.15 (Docker build). If any fail, pin \`>=3.13,<3.16\` and \`python:3.13-slim\` in both \`pyproject.toml\` and \`Dockerfile\` (doc 12 §1). Write ADR-0001. | MVP | L | — | \`pyproject.toml\`, \`Dockerfile\` |
\
\| FND-02 | Add runtime deps \`h3\`, \`orjson\`, \`structlog\`; dev deps \`pytest\`, \`pytest-asyncio\`, \`pytest-cov\`, \`pytest-xdist\`, \`hypothesis\`, \`testcontainers[postgres]\`, \`respx\`, \`mypy\`, \`ruff\`, \`black\`, \`import-linter\`. Remove \`isort\`, \`flake8\`. Configure tools in \`pyproject.toml\` (D6). | MVP | L | FND-01 | \`pyproject.toml\`, \`poetry.lock\` |
\
\| FND-03 | Project structure: add \`src/clients/\`, \`src/workers/\`, \`tests/{unit,integration,api,contract,e2e,load}/\`, \`contracts/{openapi,events}/\`, \`docs/adr/\`. App factory \`create_app()\` in \`src/app.py\`, \`app = create_app()\` kept for \`init.sh\`. | MVP | L | FND-02 | \`src/app.py\` |
\
\| FND-04 | Configuration management: \`Settings\`, \`.env.example\` additions (\`APP_ENV\`, \`OSRM_URL\`, \`LOG_LEVEL\`, \`DOCS_ENABLED\`, profile switches from doc 21 §3), derive \`POOL_ENABLED=false\` when \`ROUTING_PROVIDER=haversine\` (D13), refuse to start in \`prod\` with default passwords or docs enabled. | MVP | L | FND-03 | \`src/utils/settings.py\` |
\
\| FND-05 | DB engine, session factory, \`UnitOfWork\`, readiness check. | MVP | M | FND-04 | \`src/utils/db.py\`, \`src/controller/uow\.py\` |
\
\| FND-06 | Dependency injection: \`AppContainer\` in lifespan (engine, \`httpx.AsyncClient\` with explicit timeouts, clients), \`Depends\` providers, override hooks for tests (D10). | MVP | M | FND-05 | \`src/api/deps.py\`, \`src/app.py\` |
\
\| FND-07 | Centralised exception handling: \`DomainError\` hierarchy, problem+json handlers for domain, validation, HTTP, and unhandled errors; no stack traces in responses. | MVP | M | FND-03 | \`src/utils/errors.py\`, \`src/api/errors.py\` |
\
\| FND-08 | Logging infrastructure: structlog JSON to stdout, uvicorn log routing, \`event=\` naming convention, scrub processor + unit test that a password field never reaches output. | MVP | M | FND-03 | \`src/utils/logging.py\` |
\
\| FND-09 | Request context: \`X-Request-ID\` accept/generate, contextvars (\`request_id\`, \`user_id\`), response header, request duration log. | MVP | L | FND-08 | \`src/api/middleware.py\` |
\
\| FND-10 | API response standards: \`ORJSONResponse\` default, \`Money\`/\`GeoPoint\` serialization, problem schema; \*\*restore doc 08\*\* with the §3 conventions (G1); add doc 20 to the docs README (G16). | MVP | L | FND-07 | \`docs/design/08-api-design.md\` |
\
\| FND-11 | Pagination helpers: cursor encode/decode (opaque, base64url JSON), \`Page[T]\`, limit clamp, invalid-cursor → 422. | MVP | L | FND-10 | \`src/schemas/pagination.py\`, \`src/utils/cursor.py\` |
\
\| FND-12 | OpenAPI standards: tags, \`operation_id\` = function name, \`responses=\` with problem schema for 4xx/5xx, examples, \`DOCS_ENABLED=false\` in prod (doc 14 §9), \`scripts/export_openapi.py\` → \`contracts/openapi/openapi.json\`. | MVP | L | FND-10 | \`src/app.py\`, \`scripts/export_openapi.py\` |
\
\| FND-13 | Health endpoints \`/healthz/live\`, \`/healthz/ready\`, \`/healthz\` alias. | MVP | L | FND-05 | \`src/api/health.py\` |
\
\| FND-14 | Value objects and utilities: \`Money\` (+ Hypothesis tests: allocation sums exactly, non-negative, deterministic), \`GeoPoint\`, \`Clock\`, UUIDv7 \`new_id()\`. | MVP | M | FND-02 | \`src/schemas/{money,geo}.py\`, \`src/utils/{clock,ids}.py\` |
\
\| FND-15 | Dev Docker Compose profiles: \`routing\` (\`osrm-prepare\` one-shot + \`osrm\`, healthcheck on \`/nearest\`, \`scripts/osrm/prepare.sh\` download → \`osmium extract\` → MLD build, idempotent, \`.gitignore\` for \`data/osrm/\`), \`redis\`, \`events\` (placeholders enabled by their phases). \`app\` starts without any of them. | MVP | M | FND-04 | \`docker-compose.yml\`, \`scripts/osrm/prepare.sh\` |
\
\| FND-17 | \*\*VPS production stack\*\* (doc 21 §2.3): \`deploy/vps/docker-compose.prod.yml\` (\`caddy\`, \`app\`, \`postgres\`; memory limits, no published DB port, json-file log rotation, Docker secrets, healthchecks, optional \`redis\` profile), \`Caddyfile\`, \`.env.prod.example\`. \`scripts/init.sh\` runs \`uvicorn --reload\` only when \`APP_ENV != prod\`. Validate with \`docker compose -f … config\`, and run it locally with \`docker stats\` to record real memory use in \`docs/notes/vps-memory.md\`. | MVP | M | FND-05, FND-13 | \`deploy/vps/\*\`, \`scripts/init.sh\` |
\
\| FND-18 | Port interfaces and default adapters: \`Cache\`/\`InMemoryCache\`, \`RateLimiter\`/\`InProcessRateLimiter\`, background-loop runner with advisory-lock leadership (D15), adapter selection in \`AppContainer\` from settings. Unit test: two runners, one lock → one active loop. | MVP | M | FND-06 | \`src/services/ports.py\`, \`src/clients/\`, \`src/workers/runner.py\` |
\
\| FND-16 | Test harness: \`pytest.ini\` options, markers (\`unit\`, \`integration\`, \`api\`, \`e2e\`), session-scoped PostGIS testcontainer running \`alembic upgrade head\`, per-test transaction rollback (\`join_transaction_mode="create_savepoint"\`), async API client fixture, factories. \`.importlinter\` with the contracts in doc 03 §2.4. Fill \`.pre-commit-config.yaml\` (black, ruff, mypy, gitleaks, end-of-file-fixer, check-yaml). | MVP | M | FND-05 | \`tests/conftest.py\`, \`.importlinter\`, \`.pre-commit-config.yaml\` |
\

\
\### Testing requirements
\

\
\| Level | What |
\
\|---|---|
\
\| Unit | \`Money\` property tests (Hypothesis): \`sum(allocate(w)) == total\`, all parts ≥ 0, deterministic, currency mismatch raises. \`GeoPoint\` range validation. Cursor round trip. Scrub processor. |
\
\| Integration | \`/healthz/ready\` against testcontainers PostGIS. \`alembic upgrade head\` → \`downgrade base\` → \`upgrade head\` succeeds. |
\
\| API | Problem+json shape for a 404 route, a 422 validation error, and a forced 500 (no traceback leaked). \`X-Request-ID\` echoed. |
\
\| Manual | \`docker compose --profile routing up\`, then \`curl "localhost:5000/route/v1/driving/78.48,17.38;78.44,17.44"\` returns a route. \`docker compose -f deploy/vps/docker-compose.prod.yml config\` validates; running it locally shows \`app\` + \`postgres\` + \`caddy\` within the doc 21 §2.1 memory budget and Postgres \*\*not\*\* reachable from the host. |
\

\
\### Deliverables
\

\
\- Running app with \`/v1\` routing, standards, and health checks.
\
\- Dev Compose stack (FastAPI + PostgreSQL, optional OSRM) and the \*\*VPS production Compose stack\*\* that starts from a clean clone.
\
\- Test harness with green example tests; pre-commit and import-linter configured.
\
\- ADR-0001 (Python version), restored doc 08.
\

\
\### Definition of Done
\

\
\- [ ] \`docker compose --profile routing up\` → \`/healthz/ready\` 200, OSRM answers a route query.
\
\- [ ] \`docker compose up\` (no routing profile) still starts the app.
\
\- [ ] The prod compose file passes \`config\`, publishes only 80/443, has memory limits on every service, and \`app\` does not start with \`--reload\`.
\
\- [ ] \`pytest -m "unit or integration or api"\` green; \`lint-imports\` green; \`pre-commit run --all-files\` green.
\
\- [ ] Every error path returns problem+json with \`code\` and \`request_id\`.
\
\- [ ] \`contracts/openapi/openapi.json\` exported and committed.
\

\
\---
\

\
\## Phase 2 — Basic Authentication
\

\
\*\*Objective.\*\* Riders and drivers can register, log in, refresh sessions with rotation, and read
\
their profile. \*\*No RBAC\*\*: only an account-type guard (D7).
\

\
\*\*Depends on:\*\* Phase 1. \*\*Design refs:\*\* doc 14 §2 (tokens, rotation, reuse detection), §2.4 (password rules), §6 (secrets), doc 04 §3.1–3.2 (\`users\`, \`riders\`, \`refresh_tokens\`).
\

\
\### Features
\

\
\- \*\*Registration\*\*: rider (\`role=USER\`, plus a \`riders\` row in the same transaction) and driver (\`role=DRIVER\`; the \`drivers\` profile is created in Phase 4). Unique email (citext) and unique phone, enforced by DB constraints, with friendly pre-checks.
\
\- \*\*Password security\*\*: bcrypt via \`pwdlib\` behind \`PasswordHasher\` (D1); min 10 chars; constant-time verify; dummy-hash verify for unknown users to equalise timing; identical error for unknown user and wrong password.
\
\- \*\*Tokens\*\*: ES256 access JWT (15 min, claims per doc 14 §2.2: \`iss\`, \`aud\`, \`sub\`, \`roles\`, \`jti\`, \`iat\`, \`exp\`) and refresh JWT (D2: 30 days sliding, stored hashed). Rotation on every refresh. Reuse of a revoked refresh token revokes its whole family.
\
\- \*\*Validation\*\*: \`alg\` pinned, \`aud\`/\`iss\`/\`exp\` required, 30 s leeway, user must be \`ACTIVE\`.
\
\- \*\*Current user\*\*: \`get_principal\` dependency returning \`Principal(user_id, role)\`. \`require_account(role)\` guard (D7).
\

\
\### APIs
\

\
\| Method | Path | Auth | Request | Response | Errors |
\
\|---|---|---|---|---|---|
\
\| POST | \`/v1/auth/register\` | none | \`{account_type: RIDER\\|DRIVER, full_name, email?, phone_number?, password}\` (at least one of email/phone) | \`201 {user}\` | 409 \`EMAIL_TAKEN\` / \`PHONE_TAKEN\`, 422 \`WEAK_PASSWORD\` |
\
\| POST | \`/v1/auth/login\` | none | \`{email\\|phone_number, password}\` | \`200 {access_token, refresh_token, token_type:"bearer", expires_in}\` | 401 \`INVALID_CREDENTIALS\`, 403 \`ACCOUNT_SUSPENDED\` |
\
\| POST | \`/v1/auth/refresh\` | none | \`{refresh_token}\` | \`200\` same as login (new pair) | 401 \`INVALID_REFRESH_TOKEN\`, 401 \`REFRESH_TOKEN_REUSED\` |
\
\| GET | \`/v1/auth/me\` | bearer | — | \`200 {id, account_type, full_name, email, phone_number, status, rider_profile?, driver_profile?}\` | 401 |
\
\| POST | \`/v1/auth/logout\` | bearer | \`{refresh_token}\` | \`204\` (revokes that family) | 401 — \*\*Post-MVP (AUTH-09)\*\* |
\

\
\`account_type\` \`RIDER\` maps to stored \`UserRole.USER\`. \`ADMIN\` can't be self-registered.
\

\
\### Services / use cases
\

\
\| Layer | Module | Functions |
\
\|---|---|---|
\
\| services (pure) | \`services/auth.py\` | \`validate_password_policy\`, \`normalize_email\`, \`normalize_phone\` (E.164 regex), \`build_access_claims\`, \`build_refresh_claims\`, \`is_refresh_reuse(row)\` |
\
\| clients | \`clients/password_hasher.py\` | \`PasswordHasher\` protocol, \`BcryptPasswordHasher\` (\`pwdlib\`) |
\
\| clients | \`clients/jwt_codec.py\` | \`JwtCodec.encode(claims)\`, \`.decode(token, typ)\`; keys from \`Settings\` (\`JWT_PRIVATE_KEY\`, \`JWT_PUBLIC_KEY\` as \`SecretStr\` PEM), \`kid\` header |
\
\| controller | \`controller/auth.py\` | \`register(cmd)\`, \`login(cmd)\`, \`refresh(token, user_agent)\`, \`get_me(principal)\`, \`logout(token)\` |
\
\| api | \`api/auth.py\`, \`api/deps.py\` | routers; \`get_principal\`, \`require_account\` |
\

\
\### Repositories
\

\
\| Module | Methods |
\
\|---|---|
\
\| \`repositories/users.py\` | \`add_user\`, \`add_rider\`, \`get_by_email\`, \`get_by_phone\`, \`get_by_id\`, \`exists_email\`, \`exists_phone\` |
\
\| \`repositories/refresh_tokens.py\` | \`add(id, user_id, family_id, token_hash, expires, user_agent)\`, \`get_for_update(id)\`, \`revoke(id, replaced_by)\`, \`revoke_family(family_id)\` |
\

\
\### Database interactions
\

\
\- \`INSERT users\` (+ \`riders\`) in one transaction; catch \`UniqueViolation\` on the email/phone constraints → 409 (race-safe, the constraint is the source of truth).
\
\- Refresh: \`SELECT ... FROM refresh_tokens WHERE id = :jti FOR UPDATE\` → compare \`token_hash\` → \`UPDATE revoked_datetime, replaced_by\` → \`INSERT\` new row, same \`family_id\`. Reuse → \`UPDATE ... SET revoked_datetime = now() WHERE family_id = :f AND revoked_datetime IS NULL\`.
\
\- Indexes relied on: active-tokens-by-user, by-family (doc 04 §3.1).
\

\
\### External integrations
\

\
None. Local key pair generated by \`scripts/dev/gen_jwt_keys.py\` into \`.env\` (gitignored).
\

\
\### Tickets
\

\
Milestones: \*\*M2.1\*\* = AUTH-01, 02, 03, 04 · \*\*M2.2\*\* = AUTH-05, 06, 07, 08, 10 · \*\*M2.3\*\* = AUTH-09.
\

\
\| ID | Ticket | Tag | Cx | Depends |
\
\|---|---|---|---|---|
\
\| AUTH-01 | Auth schemas (register/login/refresh/token/me DTOs, \`extra="forbid"\`), E.164 + email normalisation, password policy (pure + unit tests). | MVP | L | FND-14 |
\
\| AUTH-02 | \`PasswordHasher\` port + bcrypt adapter; dummy-hash timing equaliser. | MVP | L | AUTH-01 |
\
\| AUTH-03 | \`repositories/users.py\` + integration tests (unique email case-insensitive, unique phone, concurrent duplicate registration → one wins). | MVP | M | FND-16 |
\
\| AUTH-04 | \`register\` use case + \`POST /v1/auth/register\` (rider creates \`riders\` row; driver creates user only). | MVP | M | AUTH-02, AUTH-03 |
\
\| AUTH-05 | \`JwtCodec\` (ES256, \`kid\`, pinned alg/aud/iss, required claims) + key generation script + settings. | MVP | M | FND-04 |
\
\| AUTH-06 | \`login\` use case + endpoint: issue access + refresh, persist hashed refresh, \`ACCOUNT_SUSPENDED\` check. | MVP | M | AUTH-04, AUTH-05 |
\
\| AUTH-07 | \`refresh\` use case + endpoint: rotation, reuse detection → family revoke, expiry, user status re-check. | MVP | H | AUTH-06 |
\
\| AUTH-08 | \`get_principal\`, \`require_account\`, \`GET /v1/auth/me\`; bearer security scheme in OpenAPI. | MVP | M | AUTH-05 |
\
\| AUTH-09 | \`POST /v1/auth/logout\` (revoke family) and the 10 s benign-race grace window (doc 14 §2.3). | Post-MVP | L | AUTH-07 |
\
\| AUTH-10 | Replace token bodies in logs with \`jti\` only; scrub test covering \`Authorization\` header. | MVP | L | AUTH-08 |
\

\
\### Testing requirements
\

\
\| Level | What |
\
\|---|---|
\
\| Unit | Password policy; normaliser edge cases; claims builder; \`JwtCodec\` rejects \`alg=none\`, HS256-signed tokens, wrong \`aud\`/\`iss\`, expired tokens, refresh token used as access (and vice versa). |
\
\| Integration | Duplicate email differing only in case → 409; concurrent registrations with the same phone → exactly one 201; refresh rotation writes \`replaced_by\`; reuse revokes the family. |
\
\| API | Full flow: register → login → me → refresh → old refresh reused → 401 and new refresh now also 401. Unknown user and wrong password return byte-identical bodies. Rider calling a \`require_account(DRIVER)\` test route → 403 \`ACCOUNT_TYPE_NOT_ALLOWED\`. |
\
\| Security | No password/token appears in captured logs during the API flow test. |
\

\
\### Deliverables
\

\
Users can register (rider/driver), log in, refresh sessions with rotation, and view their profile.
\

\
\### Definition of Done
\

\
\- [ ] All MVP tickets done; API flow test green.
\
\- [ ] Reuse-detection test green.
\
\- [ ] OpenAPI shows the bearer scheme and every auth error code.
\
\- [ ] Secrets are \`SecretStr\`; \`.env.example\` has placeholders only.
\

\
\*\*Carry-over:\*\* RBAC permission matrix → HARD-21. Login rate limiting (in-process limiter) → HARD-03. Logout-all with access-token invalidation → schema gap S1.
\

\
\---
\

\
\## Phase 3 — Geospatial Foundation
\

\
\*\*Objective.\*\* Pure H3 and geometry helpers, a routing port with a deterministic haversine default
\
(the VPS runs on this), an OSRM adapter for dev/minikube, an optional hosted-routing adapter, and
\
estimate APIs. This is everything later phases need to reason about location.
\

\
\*\*Depends on:\*\* Phase 1 (M1.4, M1.5). Independent of Phase 2 (estimate endpoints add auth once Phase 2 lands).
\
\*\*Design refs:\*\* doc 05 (all), doc 06 §3 Phase 1–2, doc 10 §3.6 (ETA cache keys), doc 16 §1, §3 (routing retry/breaker/fallback), doc 20 §6.1, §6.3, \*\*doc 21 §2.8–2.9, §3 (profiles, routing options)\*\*.
\

\
\### Features   &#x20;
\

\
\- \*\*H3 helpers\*\* (h3 v4 API): \`to_cell(point, res)\`, \`k_ring(cell, k)\`, \`neighbors(cell)\`, \`expanding_rings(cell, k_max)\` (yields ring-by-ring for radius expansion), \`ring_radius_m(res, k)\`, \`region_of(cell)\` (res-5 parent; Kafka key later), \`cell_center(cell)\`.
\
\- \*\*Geometry\*\*: haversine distance, initial bearing, bearing difference with 0/360 wraparound.
\
\- \*\*\`TravelTimeOracle\` port\*\* with three adapters selected by \`ROUTING_PROVIDER\` (doc 21 §3): \`haversine\` (default), \`osrm\`, \`hosted\`.
\
\- \*\*\`HaversineOracle\`\*\*: straight-line × 1.35 at 25 km/h. Default on the VPS; also used by unit tests and as the fallback (doc 16 §3). Always yields \`eta_quality="estimated"\`.
\
\- \*\*OSRM client\*\* (\`route(a, b)\` → \`Route(distance_m, duration_s, polyline)\`, \`table(sources, destinations)\` → matrices, one call, doc 05 §4.3). Used on dev \`routing\` profile and minikube.
\
\- \*\*Hosted routing client\*\* (optional, Post-MVP): same port, backed by a third-party routing API chosen by ADR, with a hard per-day call budget.
\
\- \*\*Distance calculator\*\* and \*\*ETA calculator\*\* (pure): road vs straight-line distance, ETA = route duration + configurable pickup buffer, \`eta_quality = "routed" | "estimated"\`.
\
\- \*\*Route service\*\* (controller): use the configured oracle, fall back to haversine on timeout/5xx, return the quality flag. \`POOL_ENABLED\` is false while the effective quality is \`estimated\` (D13).
\
\- \*\*Service area\*\* config: cities with bbox, UTM SRID (HYD 32644), currency, default vehicle category (G11).
\

\
\### APIs
\

\
\| Method | Path | Auth | Query | Response | Errors |
\
\|---|---|---|---|---|---|
\
\| GET | \`/v1/routes/estimate\` | bearer | \`pickup_lat, pickup_lng, dropoff_lat, dropoff_lng\` | \`200 {distance_m, duration_s, polyline, eta_quality, pickup_h3_r9, dropoff_h3_r9, city_code}\` | 422 invalid coords, 422 \`OUT_OF_SERVICE_AREA\`, 422 \`SAME_PICKUP_DROPOFF\` |
\
\| GET | \`/v1/distance/estimate\` | bearer | \`from_lat, from_lng, to_lat, to_lng\` | \`200 {road_distance_m, straight_line_m, duration_s, eta_quality}\` | same as above |
\

\
Both are rate-limited in HARD-03 (scraping, doc 01 §1.5).
\

\
\### Services / use cases
\

\
\| Layer | Module | Contents |
\
\|---|---|---|
\
\| services | \`services/geo.py\` | haversine, bearing, bearing delta, H3 helpers, \`ring_radius_m\` |
\
\| services | \`services/routing.py\` | \`DistanceCalculator\`, \`EtaCalculator\`, \`TravelTimeOracle\` protocol, \`HaversineOracle\`, \`Route\`/\`Matrix\` dataclasses |
\
\| clients | \`clients/osrm.py\` | \`OsrmClient(httpx.AsyncClient)\`: \`/route/v1/driving\`, \`/table/v1/driving\`; 150 ms per attempt, 400 ms total, 2 attempts (tenacity, doc 16 §1); \`asyncio.Semaphore\` bulkhead (doc 16 §3) |
\
\| clients | \`clients/hosted_routing.py\` (GEO-11) | provider adapter; API key as \`SecretStr\`; per-day call budget; result caching only where the provider's terms allow |
\
\| utils | \`utils/cities.py\` | \`City(code, bbox, srid, currency, timezone, default_vehicle_category)\`; \`resolve_city(point)\` |
\
\| controller | \`controller/routes.py\` | \`estimate_route(pickup, dropoff)\`, \`estimate_distance(a, b)\` with fallback |
\
\| api | \`api/routes.py\` | the two GET endpoints |
\

\
\### Repositories
\

\
None (stateless). The route/ETA cache is in-process (GEO-09); a Redis-backed cache is a minikube exercise (HARD-17).
\

\
\### Database interactions
\

\
None.
\

\
\### External integrations
\

\
\- OSRM \`osrm-routed\` (MLD) from FND-15, \*\*dev \`routing\` profile and minikube only\*\*. Coordinates are sent as \`lng,lat\`; test the order explicitly.
\
\- Optional hosted routing API (GEO-11) for the VPS if road ETAs/Pool are wanted without self-hosting OSRM.
\

\
\### Tickets
\

\
Milestones: \*\*M3.1\*\* = GEO-01, 02 · \*\*M3.2\*\* = GEO-03, 04, 05, 08 · \*\*M3.3\*\* = GEO-06, 07 · \*\*M3.4\*\* = GEO-09, 10, 11.
\

\
\| ID | Ticket | Tag | Cx | Depends |
\
\|---|---|---|---|---|
\
\| GEO-01 | \`services/geo.py\`: haversine, bearing, wraparound delta + unit tests (known city pairs, antipodal and 359°/1° cases). | MVP | L | FND-14 |
\
\| GEO-02 | H3 helpers: cell, k-ring, neighbors, expanding rings, ring radius, region parent + unit tests (ring sizes 1, 7, 19, 37; parent resolution). | MVP | L | FND-14 |
\
\| GEO-03 | \`TravelTimeOracle\` protocol, \`HaversineOracle\`, \`DistanceCalculator\`, \`EtaCalculator\` + unit tests. | MVP | L | GEO-01 |
\
\| GEO-04 | \`OsrmClient\` route + table with timeouts, retries, bulkhead; \`respx\` tests for success, timeout, 5xx, \`NoRoute\`, lng/lat ordering. | MVP | M | GEO-03, FND-06 |
\
\| GEO-05 | \`controller/routes.py\`: oracle selected by \`ROUTING_PROVIDER\`, fall back to haversine on error, set \`eta_quality\`; derive \`POOL_ENABLED\` (D13); register in \`AppContainer\`. | MVP | M | GEO-04 |
\
\| GEO-06 | Service-area config (\`utils/cities.py\`) for HYD; \`OUT_OF_SERVICE_AREA\`, \`SAME_PICKUP_DROPOFF\` validation (doc 01 §1.3). | MVP | L | GEO-01 |
\
\| GEO-07 | \`GET /v1/routes/estimate\`, \`GET /v1/distance/estimate\` + API tests (OSRM faked via dependency override). | MVP | M | GEO-05, GEO-06 |
\
\| GEO-08 | One smoke test against the real OSRM container (\`@pytest.mark.osrm\`, skipped when not running). | MVP | L | GEO-07 |
\
\| GEO-09 | In-process ETA/route LRU keyed on H3 cells (doc 10 §3.6). Redis backing is a later minikube step (HARD-17). | Post-MVP | M | GEO-05 |
\
\| GEO-10 | In-process circuit breaker around OSRM/hosted routing, Pool offering disabled while open (doc 16 §3). Metric exposure is a minikube step (HARD-12). | Post-MVP | M | GEO-05 |
\
\| GEO-11 | Hosted routing adapter behind the port (provider chosen by ADR, with terms-of-use review on caching, call budget, kill switch). Enables Pool on the VPS without OSRM. | Post-MVP | M | GEO-04 |
\

\
\### Testing requirements
\

\
\| Level | What |
\
\|---|---|
\
\| Unit | All pure helpers; \`HaversineOracle\` determinism; ETA calculator with buffer; bearing wraparound. Property: \`haversine(a,b) == haversine(b,a)\`, \`≥ 0\`, triangle inequality. |
\
\| Integration | \`OsrmClient\` against \`respx\` recorded responses (doc 15 §4). Real-OSRM smoke test (opt-in marker). |
\
\| API | Estimate endpoints: happy path, fallback path (\`eta_quality="estimated"\`), outside service area, same pickup/dropoff. |
\

\
\### Deliverables
\

\
The application can calculate routes, estimate distance and ETA, and generate H3 indexes. On the VPS
\
this works with haversine estimates (flagged \`estimated\`); with OSRM or a hosted provider it returns
\
road-accurate values, with a deterministic fallback when the provider is unavailable.
\

\
\### Definition of Done
\

\
\- [ ] Both endpoints work with \`ROUTING_PROVIDER=haversine\` (no external service) and with the compose OSRM, and fall back to haversine when the \`osrm\` service is stopped.
\
\- [ ] \`ROUTING_PROVIDER=haversine\` yields \`POOL_ENABLED=false\` (test).
\
\- [ ] \`services/geo.py\` and \`services/routing.py\` ≥ 95% coverage; no I/O imports (import-linter).
\
\- [ ] lng/lat ordering covered by a test.
\

\
\---
\

\
\## Phase 4 — Driver Registration & Eligible Driver Discovery
\

\
\*\*Objective.\*\* Driver accounts get a profile and an active vehicle, go online/offline, stream
\
locations, and the system can find eligible nearby drivers, ranked by road ETA.
\

\
\*\*Depends on:\*\* Phase 2 (driver accounts, guard), Phase 3 (H3, OSRM table, service area).
\
\*\*Design refs:\*\* doc 04 §3.2, §3.6; doc 05 §3, §4.1, §4.3, §8; doc 06 §3 Phase 1; doc 10 §3.1 (future Redis path); doc 14 §1 (driver GPS tampering), doc 01 §1.5 (don't expose driver positions).
\

\
\### Features
\

\
\- \*\*Driver profile\*\*: create (\`city_code\`, \`license_number\`, first vehicle), update (vehicle details, city), \*\*activate/deactivate\*\* = \`drivers.availability\` \`ACTIVE\`/\`INACTIVE\` (D5). Activation requires exactly one active vehicle (\`ix_one_active_vehicle_per_driver\`).
\
\- \*\*Vehicle\*\*: \`number_plate\` unique, \`seats\` 1–8 (default 4; rider capacity = \`seats − 1\` per doc 20 §6.1 — confirm in DRV-01), \`category\`.
\
\- \*\*Availability\*\*: \`ONLINE\` upserts \`driver_locations\` with \`AVAILABLE\` and the current location; \`OFFLINE\` deletes the row. Refused while \`ON_TRIP\`. Only \`ACTIVE\` profiles can go online.
\
\- \*\*Location ingestion\*\*: batched pings, coordinate validation, out-of-order guard (\`recorded_datetime\` monotonic), impossible speed rejection (> 50 m/s from the previous ping), \`driver_locations_rejected\` counter.
\
\- \*\*H3 index\*\*: computed per ping (\`h3_r8\`, \`h3_r9\`) and returned/logged. Persisted only after schema gap S2 is resolved. Until then, H3 drives the search schedule (below).
\
\- \*\*Eligible driver search\*\* (\`find_eligible_drivers\`, a controller function also used by dispatch):
\
&#x20; 1\. \`cell = to_cell(pickup, 8)\`; for \`k = 1..K_MAX\` (default 1..4) compute \`radius = ring_radius_m(8, k)\`.
\
&#x20; 2\. PostGIS query per step: \`availability = 'AVAILABLE'\`, \`city_code = :city\`, \`received_datetime > now() - 30 s\`, \`ST_DWithin(location, :pickup, :radius)\`, joined to \`drivers.availability = 'ACTIVE'\` and an active vehicle with \`seats - 1 >= :seats\`, excluding \`:excluded_driver_ids\`, \`ORDER BY location <-> :pickup LIMIT :k\`. Stop expanding once ≥ \`MIN_CANDIDATES\` (default 5) are found.
\
&#x20; 3\. Rank the top N (≤ 20) by \*\*OSRM \`table\` ETA\*\* (one call), tie-break on distance (doc 05 §4.3). Fallback: haversine ETA.
\
&#x20; 4\. Return \`EligibleDriver(driver_id, vehicle_id, seats, distance_m, eta_s, h3_r8)\`.
\

\
\### APIs
\

\
\| Method | Path | Auth | Request | Response | Errors |
\
\|---|---|---|---|---|---|
\
\| POST | \`/v1/drivers\` | driver | \`{city_code, license_number, vehicle:{number_plate, make, model, seats, category}}\` | \`201 {driver}\` | 409 \`DRIVER_PROFILE_EXISTS\`, \`LICENSE_TAKEN\`, \`PLATE_TAKEN\`; 422 |
\
\| PATCH | \`/v1/drivers\` | driver | any of \`{city_code, vehicle:{...}, availability: ACTIVE\\|INACTIVE}\` | \`200 {driver}\` | 404 \`DRIVER_PROFILE_NOT_FOUND\`, 409 \`NO_ACTIVE_VEHICLE\`, 409 \`DRIVER_ON_TRIP\` |
\
\| GET | \`/v1/drivers/me\` | driver | — | \`200 {driver, vehicle, online_status}\` | 404 |
\
\| POST | \`/v1/drivers/availability\` | driver | \`{status: ONLINE\\|OFFLINE, location?:GeoPoint, heading_deg?, accuracy_m?}\` | \`200 {online_status, h3_r9}\` | 409 \`PROFILE_INACTIVE\`, 409 \`DRIVER_ON_TRIP\`, 422 \`OUT_OF_SERVICE_AREA\` |
\
\| POST | \`/v1/drivers/locations\` | driver | \`{pings:[{lat,lng,heading_deg?,speed_mps?,accuracy_m?,recorded_at}]}\` (≤ 10) | \`202 {accepted, rejected}\` | 409 \`DRIVER_OFFLINE\` |
\
\| GET | \`/v1/drivers/eligible\` | bearer | \`lat, lng, seats=1, limit=5\` | \`200 {count, nearest_eta_s, cells:[h3_r8...]}\` | 422 |
\

\
\`GET /drivers/eligible\` returns \*\*no driver ids or exact positions\*\* to clients (doc 01 §1.5).
\
A \`debug=true\` flag returning full candidates is honoured only when \`APP_ENV in (local, test)\`.
\
Dispatch calls the controller function directly, not the HTTP endpoint.
\

\
\### Services / use cases
\

\
\| Layer | Module | Contents |
\
\|---|---|---|
\
\| services | \`services/drivers.py\` | \`can_activate(profile, vehicles)\`, \`can_go_online(profile, location_row)\`, rider capacity from seats |
\
\| services | \`services/tracking.py\` | \`validate_ping(prev, ping, clock)\` → accept/reject reason (speed, monotonic time, accuracy, future timestamp) |
\
\| services | \`services/dispatch_ranking.py\` | \`rank_candidates(candidates, etas)\` (pure, deterministic tie-breaks) |
\
\| controller | \`controller/drivers.py\` | \`create_profile\`, \`update_profile\`, \`get_my_profile\` |
\
\| controller | \`controller/tracking.py\` | \`set_availability\`, \`ingest_locations\`, \`find_eligible_drivers(pickup, seats, city, exclude)\` |
\
\| api | \`api/drivers.py\` | endpoints above |
\

\
\### Repositories
\

\
\| Module | Methods |
\
\|---|---|
\
\| \`repositories/drivers.py\` | \`add_driver\`, \`get(user_id)\`, \`update\`, \`add_vehicle\`, \`get_active_vehicle\`, \`set_vehicle_active\` |
\
\| \`repositories/tracking.py\` | \`upsert_location\` (\`ON CONFLICT (driver_id) DO UPDATE ... WHERE excluded.recorded_datetime > driver_locations.recorded_datetime\`), \`delete_location\`, \`get_location\`, \`set_location_availability\`, \`nearest_available(pickup, radius_m, city, seats, exclude, limit)\` |
\

\
\### Database interactions
\

\
\- \`drivers\`, \`vehicles\`: inserts in one transaction; unique violations → 409.
\
\- \`driver_locations\`: upsert with out-of-order guard; partial GiST \`WHERE availability = 'AVAILABLE'\` (doc 04 §3.6). \*\*Run \`EXPLAIN (ANALYZE, BUFFERS)\` on \`nearest_available\` and save the plan in \`docs/notes/driver-knn-plan.md\`\*\* (index scan expected; doc 05 §4.1).
\
\- Never cast the column (\`location::geography\` is already the column type; doc 05 §2 "#1 PostGIS bug").
\

\
\### External integrations
\

\
Routing port \`table\` for ETA ranking (Phase 3). On the VPS this is the haversine oracle (estimated ETAs); with OSRM/hosted it is a road-accurate matrix.
\

\
\### Tickets
\

\
Milestones: \*\*M4.1\*\* = DRV-01, 02, 03, 04 · \*\*M4.2\*\* = DRV-05, 06, 11 · \*\*M4.3\*\* = DRV-07, 08, 09 · \*\*M4.4\*\* = DRV-10.
\

\
\| ID | Ticket | Tag | Cx | Depends |
\
\|---|---|---|---|---|
\
\| DRV-01 | Driver/vehicle schemas; pure activation rules; confirm and document \`rider_capacity = seats - 1\`. | MVP | L | AUTH-08 |
\
\| DRV-02 | \`repositories/drivers.py\` + integration tests (unique plate/licence, one active vehicle). | MVP | M | DRV-01 |
\
\| DRV-03 | \`POST /v1/drivers\`, \`GET /v1/drivers/me\` (driver guard; one profile per user). | MVP | M | DRV-02 |
\
\| DRV-04 | \`PATCH /v1/drivers\` incl. activate/deactivate (deactivate refused while on trip; deactivation also takes the driver offline). | MVP | M | DRV-03 |
\
\| DRV-05 | Ping validation (pure) + \`POST /v1/drivers/locations\` + out-of-order upsert. | MVP | M | DRV-03, GEO-02 |
\
\| DRV-06 | \`POST /v1/drivers/availability\` (online/offline, D5). | MVP | M | DRV-05 |
\
\| DRV-07 | \`nearest_available\` repository query with H3-driven radius expansion + \`EXPLAIN\` note. | MVP | H | DRV-06, GEO-02 |
\
\| DRV-08 | \`find_eligible_drivers\` controller: expansion, OSRM table ranking, fallback, exclusions. | MVP | H | DRV-07, GEO-05 |
\
\| DRV-09 | \`GET /v1/drivers/eligible\` (fuzzed public response, debug mode in local/test only). | MVP | L | DRV-08 |
\
\| DRV-10 | \`scripts/driver_bot.py\`: register/login a seeded driver, create profile, go online, drive along an OSRM route posting pings every 4 s. Seed script \`scripts/seed_drivers.py\`. | MVP | L | DRV-06 |
\
\| DRV-11 | Stale-driver sweep is implicit (30 s filter). Add an hourly cleanup deleting \`driver_locations\` rows older than 1 h. | Post-MVP | L | DRV-06 |
\

\
\### Testing requirements
\

\
\| Level | What |
\
\|---|---|
\
\| Unit | Ping validation (speed > 50 m/s rejected, older timestamp rejected, future timestamp > 30 s rejected); activation rules; ranking determinism. |
\
\| Integration | KNN ordering; stale driver (> 30 s) excluded; inactive profile excluded; insufficient seats excluded; excluded ids excluded; out-of-order ping ignored; radius expansion stops at \`MIN_CANDIDATES\`; plan uses the partial GiST index (assert on \`EXPLAIN\` text). |
\
\| API | Rider calling driver endpoints → 403; going online while \`INACTIVE\` → 409; eligible endpoint never returns driver ids outside local/test. |
\
\| Manual / E2E | Two \`driver_bot\`s; \`GET /v1/drivers/eligible?debug=true\` returns the nearer one first. |
\

\
\### Deliverables
\

\
Drivers can create profiles, activate, go online, and stream locations. The system efficiently
\
finds eligible nearby drivers, ranked by road ETA.
\

\
\### Definition of Done
\

\
\- [ ] All MVP tickets done; KNN plan note committed.
\
\- [ ] Two-bot demo returns the nearest driver first.
\
\- [ ] \`find_eligible_drivers\` has integration coverage for every filter.
\

\
\*\*Carry-over:\*\* Redis GEO hot path + benchmark ADR → HARD-17. H3 equality filter → schema gap S2.
\

\
\---
