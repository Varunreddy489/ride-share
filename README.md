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
| `/api/v1/...` | Versioned API routes. The `/api` prefix is `API_PREFIX` in `src/api/rest/register.py` and applies to every version. |

With the default Compose mapping, check the app with `curl http://localhost:8000/health`.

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

Only `/health` and error handling are implemented so far; the `auth` router has no
endpoints yet.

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
