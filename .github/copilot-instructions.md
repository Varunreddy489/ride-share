# RideShare Copilot Instructions

These instructions apply to all work in this repository. Preserve the existing
layered Python monolith, distinguish implemented behavior from design targets,
and keep changes limited to the requested feature.

## Repository at a glance

```text
.
├── .github/
│   └── copilot-instructions.md
├── .claude/                         # Existing PR-review agent guidance
├── docs/
│   ├── design/                      # Product, domain, API, data, operations designs
│   └── implementation/              # Present in this checkout; currently Git-ignored
├── scripts/                         # Database creation, container startup, key generation
├── src/
│   ├── api/                         # FastAPI routers, dependencies, error handlers
│   │   └── rest/v1/                 # Versioned user and auth routers
│   ├── controller/                  # Use-case orchestration
│   ├── models/                      # SQLAlchemy mappings and persistence metadata
│   ├── repositories/                # SQLAlchemy persistence access
│   ├── schemas/                     # Pydantic request/response models
│   ├── services/                    # Business and token/RBAC logic
│   ├── utils/                       # Database, validation, password and JWT helpers
│   ├── alembic/                     # Migration environment and revisions
│   ├── app.py                       # FastAPI application factory and entry point
│   ├── config.py                    # Pydantic settings
│   ├── enums.py                     # Shared domain/persistence enumerations
│   └── exceptions.py                # Current application exception types
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── pyproject.toml                   # Poetry project and dependency declaration
└── poetry.lock
```

`tests/`, `src/clients/`, `src/workers/`, deployment manifests, and
`.github/workflows/` are not present in the inspected tree. Design documents
discuss some of these as future work; do not describe them as implemented or
create them unless the task calls for them.

## Architecture and ownership

The target is a **layered modular monolith**, not a set of microservices. A
feature should be implemented as a vertical slice across the existing layers.
Keep each layer focused and follow this dependency direction:

| Layer | May depend on | Must not do |
|---|---|---|
| `api/` | Controllers, Pydantic schemas, FastAPI dependencies, HTTP error mapping | Query or mutate the database directly; own business workflows or transaction boundaries |
| `controller/` | Services, repositories, approved clients, schemas, and the unit-of-work/session mechanism | Define routes, duplicate business rules, or make external calls while holding a database transaction open |
| `services/` | Framework-independent domain values and pure helpers | Import FastAPI, SQLAlchemy, repositories, clients, or perform I/O |
| `repositories/` | SQLAlchemy session and models; persistence-specific helpers | Orchestrate use cases, make HTTP calls, decide HTTP status codes, or independently commit a multi-step use case |
| `models/` | SQLAlchemy and shared enums/types | Define API contracts, perform queries, or call services/integrations |
| `schemas/` | Pydantic and domain enums/types | Import ORM models for persistence, query the database, or call integrations |
| `utils/` | Small, stateless, genuinely shared technical helpers | Become a home for domain workflows, persistence, or unrelated helpers |
| `clients/` (planned) | External protocol libraries and configuration | Own business policy or database workflows |
| `workers/` (planned) | Application/use-case entry points and approved infrastructure adapters | Reimplement business rules or HTTP request handling |

Use the existing API dependency pattern for authentication and request context.
An API dependency may use a narrowly scoped service such as token verification;
it must not bypass controllers to perform persistence. Keep shared components
small and avoid circular imports. Cross-feature calls must use the owning
feature's public use-case/controller interface; do not reach into another
feature's repository or ORM internals.

### Folder-specific rules

- **`src/api/rest/`** defines routers and HTTP contracts. Keep handlers thin:
  validate a schema, obtain dependencies, call a use case, and return a
  response. Use explicit response models and status codes. Health is the
  single `GET /health` endpoint outside the API prefix; it is not a dependency
  check.
- **`src/controller/`** coordinates a use case and its persistence/integration
  steps. The intended transaction owner is the controller or explicit
  unit-of-work, not an individual repository.
- **`src/services/`** holds business rules and calculations. Keep fare,
  allocation, state-transition and matching logic pure where possible, using
  explicit inputs and outputs.
- **`src/repositories/`** contains database reads/writes, filters, locks and
  persistence optimizations. Use bound SQLAlchemy expressions/parameters;
  flush as needed, and keep transaction boundaries at the use-case level.
- **`src/models/`** contains persistence mappings, relationships, indexes and
  constraints. `src/models/__init__.py` imports model classes so
  `Base.metadata` includes them for Alembic.
- **`src/schemas/`** contains separate Pydantic request and response DTOs.
  Reject unknown request fields where that matches the established API pattern;
  never pass a request object wholesale into an ORM constructor.
- **`src/config.py`** is the settings boundary. Use the existing
  `get_settings()`/Pydantic Settings pattern; do not scatter direct environment
  reads or hardcode environment-specific secrets.
- **`src/utils/`** has technical helpers such as database/session management,
  password hashing, token encoding and input normalization. Put business rules
  in services, SQL in repositories, and external HTTP adapters in `clients/`
  when that folder is introduced.
- **`src/alembic/`** owns schema evolution. Use additive, reviewed revisions;
  never silently edit an already-applied revision or use a destructive
  downgrade/reset to repair a database.
- **`scripts/`** is for explicit operational/development commands, not
  application business logic. Scripts must fail visibly on errors and must not
  print secrets.
- **`docs/design/`** is the tracked design reference. Update it only when
  explicitly requested; this task does not authorize architecture changes.

## Domain and data invariants

- A **Ride** is one rider party's journey; a **Trip** is the driver's ordered
  journey serving one or more Rides. Do not merge these into a special
  `SharedRide` model.
- The Trip is the consistency boundary for stop order, vehicle capacity and
  concurrent insertion. Preserve completed stops and use version checks for
  concurrent plan updates.
- Money is integer minor units (paise for INR), never binary floating point.
  Preserve the guaranteed upfront quote; shared cost allocation and driver
  compensation are separate, auditable calculations.
- Persist state constraints in both use-case logic and database constraints
  where appropriate. Make state transitions explicit and idempotent.
- PostgreSQL/PostGIS is the current system of record. Use geography for
  point-distance queries and PostGIS for spatial analysis. Road distance/ETA
  requires OSRM or another approved routing provider; straight-line estimates
  are not proof that a detour guarantee is satisfied.
- Redis GEO, Kafka, H3, replicas, Kubernetes, Istio and separate workers are
  designed or proposed capabilities, not current runtime dependencies.
  Introduce them only when a task and the applicable design decision call for
  them. Business events must be written with state changes through a
  transactional outbox when event processing is implemented.
- Prefer database constraints and transactional/locking guarantees for
  uniqueness, idempotency, ownership and concurrent updates; caches must not
  become the source of truth.

## API, errors and security

- Existing versioned routes are mounted under `/api/v1` by
  `src/api/rest/register.py`. The design docs and newer local implementation
  notes also use `/v1`; do not change the existing prefix or mix prefixes
  silently. Resolve the intended prefix before defining a conflicting API.
- Preserve existing request/response contracts and compatibility unless a
  change is explicitly requested. Use Pydantic schemas for validation and
  serialization, and keep request schemas separate from ORM models.
- Authentication currently uses ES256 JWTs with pinned algorithm, issuer,
  audience and token type. Store only a hash of each refresh token and retain
  rotation/reuse protections. Do not change token format, role names, password
  hashing, expiry or claims without an approved migration/contract plan.
- Apply authorization to every protected resource. Scope ownership in the
  persistence query where possible; return a non-disclosing not-found result
  for another user's private resource.
- Never log passwords, access/refresh tokens, signing keys, full request
  bodies, or precise rider/driver location unnecessarily. Keep `.env`
  credentials local; use `SecretStr` and environment/secret-manager
  configuration.
- Use parameterized SQL only. Never interpolate user input into SQL, identifiers,
  shell commands, or routing-provider URLs.
- Map errors centrally and do not swallow unexpected exceptions. The intended
  API error contract is RFC 9457 `application/problem+json` with a stable
  `code`; unexpected errors must not expose stack traces or sensitive details.
  Keep HTTP-specific translation at the API boundary as the architecture is
  brought into alignment.

## Database and migrations

- PostgreSQL 16/PostGIS is used locally through Docker Compose. SQLAlchemy
  async sessions are provided by `src/utils/db_manager.py`; keep blocking
  database or network I/O out of async request paths.
- A controller/use-case owns the atomic transaction. Do not commit midway
  through a workflow spanning multiple repositories. Do not hold a transaction
  open across OSRM/provider calls. On failure, roll back and surface the
  failure; never report success-shaped fallback data.
- Use row locks or optimistic version checks for token rotation, wallet/ledger
  operations, driver assignment and Trip insertion when required by the
  invariant. Make replayed commands safe.
- Models and migrations currently use unqualified table names (normally the
  `public` schema); per-module PostgreSQL schemas in older design docs are not
  implemented in the current migrations. Do not add or move schemas without
  an approved, data-preserving migration plan.
- For any existing database, inspect its actual objects and revision before
  changing migration behavior. A revision marker alone may not reveal whether
  objects live in an older named schema. Never drop volumes, stamp revisions,
  or edit a deployed migration as a shortcut.

## Technology and coding conventions

- Use Python **3.15+** as declared in `pyproject.toml`, Poetry for dependency
  management, FastAPI, Pydantic v2, SQLAlchemy 2 async APIs, Alembic, and
  PostgreSQL/PostGIS. Do not add or replace dependencies without explicit need
  and approval.
- Follow existing Python naming, import and formatting patterns. Add type
  annotations to new public functions and methods; keep async functions
  nonblocking. Use `async` SQLAlchemy APIs in application code and synchronous
  database access only in appropriate scripts/migration tooling.
- Keep code straightforward and cohesive. Avoid speculative abstractions,
  generic utility dumping grounds, unnecessary design patterns, duplicated
  business logic, and unrelated refactors.
- Settings and API schemas should validate input at boundaries. Normalize
  values once at the boundary and pass typed values inward.
- Use Python logging as currently configured, with actionable context and no
  secrets. Do not introduce a logging or observability stack just because it
  appears in future design documents.

## Testing and verification

- Do **not** automatically add unit or functional test suites or coverage gates
  unless the task explicitly asks for them. The current tree has no `tests/`
  directory or configured application test suite.
- For code changes, use the smallest applicable existing static checks. The
  repository has pre-commit hooks for Ruff, Ruff format and mypy; do not claim
  checks passed unless they were run. For documentation-only changes, no test
  run is required.
- Performance work is separate from ordinary feature implementation. Follow
  the performance-engineering plan when present, use synthetic data and a
  dedicated explicitly authorized environment, preserve business invariants,
  and report measurements rather than claiming targets from design documents.

## Copilot implementation workflow

Before changing code:

1. Read the relevant design documents and inspect the current route, controller,
   service, repository, schema, model and migration patterns.
2. Verify whether the capability exists; model or migration scaffolding alone
   does not mean a business workflow is implemented.
3. Identify the owning feature and layers, transaction boundary, API contract,
   data constraints, authorization checks and failure/retry behavior.
4. Reuse existing helpers and preserve behavior outside the requested scope.
5. Add only the files and logic needed for the requested vertical slice. Do not
   modify dependencies, schemas, migrations or architecture documents unless
   the request requires it.
6. Run the smallest relevant validation and state exactly what was and was not
   checked.

If requirements conflict with an established contract or make an architectural
decision that is not already approved, report the conflict and ask for
clarification rather than silently choosing a new pattern.

## Documentation precedence and known mismatches

Use this order when sources conflict:

1. Explicit current task requirements and this repository instruction file.
2. The latest **tracked and approved** decision documentation. The tracked
   `docs/design/20-deployement-plan-and-decisions.md` supersedes docs 11 and 12
   on deployment/Istio where they conflict.
3. Relevant tracked product, domain, API, database and reliability designs.
4. Existing code and migrations as evidence of current behavior—not proof that
   behavior is the intended target.

`docs/implementation/` exists in this checkout but is ignored by the root
`.gitignore` (`/docs`); it is not guaranteed to be present for collaborators.
Consult it as local context only. Do not make a change depend on an
untracked/ignored decision without asking for confirmation or having that
decision added to the shared repository in a separately authorized change.

Known conflicts to check before touching the affected area:

- The code mounts routes at `/api/v1`; API and implementation designs show
  `/v1`.
- Current refresh tokens are signed JWTs; the security design specifies opaque
  random refresh tokens.
- Current account roles include `USER` and `DRIVER`; security design
  examples use `RIDER`, `DRIVER`, `SUPPORT` and `ADMIN`.
- Password hashing currently uses bcrypt; the security design recommends
  Argon2id.
- The application exception base class currently inherits FastAPI's
  `HTTPException`; the target architecture separates domain errors from HTTP.
  Current invalid-state errors also use 405, while the API/implementation
  decisions call for 409.
- Current error handlers do not consistently include the required `code`
  member, despite the intended RFC 9457 contract.
- Current repository/controller code commits transactions directly in some
  paths; the implementation architecture assigns transaction ownership to the
  controller/unit-of-work. Do not propagate this inconsistency to new
  multi-step use cases or perform an unrelated transaction refactor.

Do not silently reconcile these mismatches. Preserve an existing public or
persistent contract during unrelated work; for a change that touches one,
identify the discrepancy and follow the approved decision or request
clarification.
