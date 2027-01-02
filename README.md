# RideShare

RideShare is a learning project for designing and building a ride-hailing platform
with shared (pooled) trips. The design treats a **Ride** as a passenger's journey and
a **Trip** as the driver's route, which can serve one or more rides.

The target is a FastAPI modular monolith backed by PostgreSQL/PostGIS, with the
architecture designed to evolve toward independently deployable services. The
repository currently contains substantial system-design documentation and early
infrastructure/migration scaffolding; it is not yet a complete, runnable API.

## Project status

- The design docs describe the intended product, architecture, schema, APIs,
  matching, fares, reliability, and operations.
- Docker Compose can start the PostGIS database.
- Python dependencies, database setup helpers, and Alembic migration files are present.
- The application entry point (`src.app:app`) exists and exposes `GET /health`.
- Alembic builds its database URL from the `PG_*`/`DB_*` environment variables, and
  the current migration has unresolved schema issues. The application container and
  migrations are therefore not ready for a complete out-of-the-box startup.

Start with the database-only setup below. Do not treat the planned services in the
design docs as implemented features.

## Technology

- Python 3.15 or newer
- FastAPI and Uvicorn (planned API runtime)
- PostgreSQL 16 with PostGIS 3.4
- SQLAlchemy and Alembic
- Redis, WebSockets, and other dependencies are included or discussed for planned
  capabilities; they are not currently started by Docker Compose.

## Prerequisites

- Python 3.15+
- [Poetry](https://python-poetry.org/) 2.x
- Docker Engine with the Docker Compose plugin
- Git

## Set up the development environment

Clone the repository and install its locked dependencies:

```bash
git clone https://github.com/Varunreddy489/ride-share.git
cd ride-share
poetry env use python3.15
poetry install
```

If Poetry cannot find `python3.15`, install Python 3.15 and make its executable
available on your `PATH` first.

## Start PostgreSQL/PostGIS

Create a local environment file from the supplied example:

```bash
cp .env.example .env
```

The example values are for local development only. Change the password before using
this configuration anywhere shared or public.

Start just the database service:

```bash
docker compose up -d postgres
docker compose ps
```

Compose starts `postgis/postgis:16-3.4`, creates the `ride_share` database by default,
and publishes PostgreSQL on port `5432`. The defaults can be changed through `.env`:

| Variable | Default | Purpose |
|---|---|---|
| `PG_HOST` | `localhost` | Host used by local scripts |
| `DB_PORT` | `5432` | PostgreSQL port |
| `PG_USER` | `postgres` | Database user |
| `PG_PASSWORD` | `postgresdb` | Local database password |
| `DB_NAME` | `ride_share` | Database name |
| `APP_PORT` | `8000` | Host port reserved for the planned API container |

The application and migration scripts use these same database variables. In Compose,
the app connects to the `postgres` service on container port `5432`; `DB_PORT` above
controls the database port published on the host.

Check that PostgreSQL is accepting connections:

```bash
docker compose exec postgres pg_isready -U postgres -d ride_share
```

Stop the database without removing its data:

```bash
docker compose down
```

To delete the local database volume as well, use `docker compose down -v`. This
permanently removes the database data stored by this Compose project.

## Running the API and migrations

Fresh databases use the default PostgreSQL schema (normally `public`) for the
application tables and types. Databases that already applied the earlier `rev1`
still have those objects in separate schemas and need a separate migration to move
them; do not use the revised `rev1` downgrade against those databases.

## API endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Returns `200 {"status": "ok"}`. It confirms the app is responding; it does not check the database. |
| `POST /api/v1/user` | Register a user (email, phone, password and name are validated; see below). |
| `POST /api/v1/auth/login` | Verify email and password and return an access and refresh token. |
| `POST /api/v1/auth/refresh` | Rotate a refresh token and return a new token pair. |
| `POST /api/v1/auth/logout` | Revoke the session a refresh token belongs to (`204`). |
| `GET /api/v1/auth/me` | Return the profile of the authenticated user (bearer token). |
| `/api/v1/...` | Versioned API routes. The `/api` prefix is `API_PREFIX` in `src/api/rest/register.py` and applies to every version. |

With the default Compose mapping, check the app with `curl http://localhost:8000/health`.

## Functional tests

Run the registration and login tests against an already migrated PostgreSQL database:

```bash
poetry run python -m unittest discover -s tests -p 'test_*functional.py' -v
```

The tests use the configured `PG_*` and `DB_*` settings, exercise the API in-process
and roll back their database transactions. A dedicated test database is recommended.
They generate temporary signing keys and do not require the API container to run.
Failed HTTP assertions include the API's error response.

## Authentication

Login returns an ES256-signed access JWT (15 minutes) and a signed refresh JWT
(30 days sliding, 90 days absolute), following the
[security design](docs/design/14-security.md):

```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_expires_in": 2592000
}
```

- Access tokens carry `iss`, `aud`, `sub`, `roles`, `typ`, `jti`, `iat` and `exp`. Verification pins
  the algorithm, issuer and audience and requires `typ`, so a refresh token cannot be used
  as an access token.
- Only the SHA-256 hash of each refresh token is stored (`refresh_tokens`). Every
  `/auth/refresh` revokes the presented token and issues a replacement in the same
  chain (the tokens issued for one login session). Presenting an already-revoked
  token revokes the whole chain and returns `401`; `/auth/logout` revokes it too.
- Unknown email, wrong password and over-long passwords all return the same `401`.
  Accounts that are not `ACTIVE` get `403`.

Install the signing dependency and create a key pair once (the keys are secrets;
`.env` is gitignored):

```bash
poetry add 'pyjwt[crypto]'
python scripts/gen_jwt_keys.py >> .env
```

`JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY` are passed to the app container by
`docker-compose.yml`. Optional settings: `JWT_ISSUER`, `JWT_AUDIENCE`, `JWT_KEY_ID`,
`ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `REFRESH_TOKEN_ABSOLUTE_DAYS`
and `JWT_LEEWAY_SECONDS`. Rebuild the image after adding the dependency.

### Getting the current user and protecting routes

There is no auth middleware. Routes declare what they need with the dependencies in
`src/api/deps.py`, so public routes (`/health`, registration, login, refresh) need nothing
extra. The caller comes from the verified access token, so no database lookup is needed:

```python
from src.api.deps import CurrentAuthenticatedUser, require_permission, require_roles
from src.enums import Permission

@router.get("/rides")
async def my_rides(authenticated_user: CurrentAuthenticatedUser, session=Depends(get_db_session)):
    # authenticated_user.user_id and authenticated_user.role come from the token
    return await RideController(session).list_for_rider(authenticated_user.user_id)

@router.get("/driver/trips", dependencies=[Depends(require_roles(UserRole.DRIVER))])
async def driver_trips(): ...

@router.get("/rider/rides", dependencies=[Depends(require_permission(Permission.RIDE_READ_OWN))])
async def rider_rides(): ...
```

A missing, malformed, expired or wrong-type token returns `401` with
`WWW-Authenticate: Bearer`; a valid token without the required role or permission returns
`403`. For ownership, filter by `authenticated_user.user_id` in the query (for example
`WHERE rider_id = :user_id`) and return `404` for another user's resource, rather than
checking after loading it.

Roles and permission names are defined in `src/enums.py`; their mapping is in
`src/schemas/auth.py`:

| Role | Permissions |
|---|---|
| `USER` (rider) | `ride:read:own` |
| `DRIVER` | `trip:operate:own` |

The revised `rev1` creates the account role enum without `ADMIN` on fresh databases.
It does not change databases where `rev1` was already applied or convert existing
admin users. Previously issued admin access tokens are rejected.
Access tokens are verified without a database lookup, so a suspended user keeps access until the token
expires (15 minutes); `GET /auth/me`, login and refresh do check that the account is active.

### Registration and login validation

Invalid input returns `422` with an `errors` list. Registration rejects unknown fields and
applies these rules:

| Field | Rule |
|---|---|
| `email` | Valid address, at most 254 characters; trimmed and lowercased. |
| `phone_number` | International E.164 format (`+` then 8 to 15 digits, no leading zero); spaces, hyphens, dots and brackets are removed. |
| `password_hash` | The plaintext password: 10 or more characters, at most 72 bytes (bcrypt limit), with at least one letter and one digit. |
| `full_name` | Trimmed, 1 to 100 characters. |
| `role` | `USER` or `DRIVER` (defaults to `USER`). |

An email or phone number that is already registered returns `409`. Login validates the email
format and that the password is 1 to 128 characters, but does not apply the registration
password policy.

## Error responses

Errors use RFC 9457 `application/problem+json` and always include a `code` member
for clients to branch on:

```json
{
  "type": "urn:rideshare:problem:invalid-state-transition",
  "title": "Conflict",
  "status": 409,
  "detail": "Ride is already completed.",
  "code": "INVALID_STATE_TRANSITION"
}
```

Raise the exceptions in `src/exceptions.py`; each has a default `code` and accepts a
more specific one:

| Exception | Status | Default `code` |
|---|---|---|
| `DuplicateResourceException` | 409 | `DUPLICATE_RESOURCE` |
| `InvalidStateTransitionError` (status changes that are not allowed) | 409 | `INVALID_STATE_TRANSITION` |
| `ResourceNotFoundException` | 404 | `RESOURCE_NOT_FOUND` |
| `ValidationException` | 422 | `VALIDATION_ERROR` |

For example, `raise InvalidStateTransitionError("Quote expired.", code="QUOTE_EXPIRED")`.
The `type` is derived from the code. Other HTTP errors use `type` `about:blank` and a
code derived from the status, such as `NOT_FOUND`. Request validation errors return
422 with `VALIDATION_ERROR` and an `errors` list. Unhandled errors return a generic
500 with `INTERNAL_SERVER_ERROR` and are logged with a traceback. Handlers log the
request method and path, but not request bodies or query strings. Avoid including
sensitive data in exception messages.

The Compose file includes an `app` service. Its entrypoint creates the database if
needed, runs `alembic upgrade head`, then starts Uvicorn on container port 8000
(published as `APP_PORT`, default `8000`):

```bash
docker compose up -d --build
docker compose logs app
curl http://localhost:8000/health
```

Only `/health`, user registration, token authentication and error handling are
implemented so far.

## Repository layout

| Path | Purpose |
|---|---|
| `src/api/`, `src/controller/` | Planned HTTP endpoints and request coordination |
| `src/services/` | Planned business rules and ride/matching workflows |
| `src/repositories/` | Planned persistence access |
| `src/models/`, `src/schemas/` | Planned database models and API/domain schemas |
| `src/alembic/` | Alembic environment and database revisions |
| `scripts/` | Database creation and container initialization helpers |
| `docs/design/` | Product, domain, architecture, database, and operational design |
| `docker-compose.yml` | Local PostGIS database and planned app services |
| `pyproject.toml`, `poetry.lock` | Python project metadata and dependency lock |

## Design documentation

The design documentation is the best place to understand the intended system before
working on a feature. Start with the [design documentation index](docs/design/README.md)
and [implementation plan](docs/design/19-implementation-plan.md). Key references:

- [Product requirements](docs/design/01-product-requirements.md)
- [Domain model](docs/design/02-domain-model.md)
- [Architecture](docs/design/03-architecture.md)
- [Database design](docs/design/04-database.md)
- [Matching algorithm](docs/design/06-matching-algorithm.md)
- [API design](docs/design/08-api-design.md)
- [Testing and performance](docs/design/15-testing-and-performance.md)

## Contributing

The codebase is under active development. Before implementing a feature, check the
design docs and the current migration state; some documented components are plans,
not working code yet. Keep `.env` and other credentials local, and avoid committing
secrets.
