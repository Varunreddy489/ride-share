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
- The application entry point (`src.app:app`) has not been implemented yet.
- Alembic's `sqlalchemy.url` is still a placeholder, and the current migration has
  unresolved schema issues. The application container and migrations are therefore
  not ready for a complete out-of-the-box startup.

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

HTTP errors use RFC 9457 `application/problem+json` responses. Existing application
exceptions and HTTP errors use `about:blank`; request validation errors include an
`errors` list. For a specific business error, raise `ProblemError` from
`src.api.errors` with a stable type URI, title, HTTP status, and safe detail message.
Unhandled errors return a generic 500 response and are logged with a traceback.
Handlers log the request method and path, but not request bodies or query strings.
Avoid including sensitive data in exception or validation messages.

The Compose file includes an `app` service, and the container entrypoint is intended
to run Alembic migrations before starting Uvicorn. At present, a complete API startup
is blocked because:

1. `src.app:app` does not exist yet.
2. `alembic.ini` still contains a placeholder database URL; `src/alembic/env.py` reads
   that URL rather than constructing one from the Compose environment variables.
3. The current migration has a contact check referring to `phone_e164`, while its
   user table defines `phone_number`.

Until these are resolved, use `docker compose up -d postgres` rather than
`docker compose up --build` and do not rely on the app container to create or migrate
the database.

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
