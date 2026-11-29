# 04 — Database Design (PostgreSQL + PostGIS)

> Covers prompt section 6. The prompt's table list is kept, with two renames that
> follow the Ride/Trip split from doc 02:
> `shared_rides` → **`trips`** (a shared ride *is* a trip with `mode = 'POOL_RIDE'`; a view
> named `shared_rides` is provided for readability), and `route_segments` → **`trip_stops`**
> plus **`trip_segments`**.

---

## 1. Cross-cutting conventions (and why)

The migration names timestamp columns with a `_datetime` suffix. The examples below
use historical design names such as `created_at`; use the migration's corresponding
`created_datetime` name when querying the implemented schema. The same convention
applies to `planned_eta_datetime`, `effective_from_datetime`, and
`effective_to_datetime`.

| Convention | Rationale |
|---|---|
| **Schema per module** (`identity`, `drivers`, `rides`, `matching`, `pricing`, `payments`, `tracking`, `platform`) | Ownership boundary; a schema can be moved to its own DB at extraction time. |
| **UUID v7 primary keys** (`uuid` type, generated in app) | Time-ordered → B-tree-friendly inserts (unlike v4). Globally unique → safe across services and events. Not guessable → no IDOR enumeration. |
| **Object names:** `ix_` for indexes, `uq_` for unique constraints, `ck_` for checks | Names identify each object's purpose; unique indexes also use `ix_`. |
| **`timestamptz` everywhere**, stored in UTC | Never `timestamp without time zone`. |
| **Money as `bigint` minor units + `char(3)` currency** | Exact, fast, no `numeric` rounding surprises. |
| **PostgreSQL enums for finite table-specific values** | Enums enforce allowed states, types and methods; adding values requires a schema change. |
| **`created_at`, `updated_at`, `version`** on mutable aggregates | Auditing and optimistic locking. |
| **No cross-schema FKs** except to `identity.users(id)` | Cross-module FKs block future extraction. Integrity across modules is maintained by events + reconciliation jobs. *Within* a module, use FKs aggressively. |
| **`geography(Point, 4326)`** for points; `geometry(LineString, 4326)` for routes | See doc 05 for the geography vs. geometry tradeoff. |
| **Soft delete only where legally needed** (users) | Soft delete everywhere pollutes every query and every index. |

---

The SQL examples below show the original text-based design. The migration now uses
enums for finite values, including statuses, cancellation actors, stop kinds, match
responses, payment operations, and fare items. It also limits matching algorithms to
`insertion_v1` and `insertion_v2`, fare algorithms to `upfront_v1` and
`segment_shapley_v1`, and location availability to `AVAILABLE` and `ON_TRIP`.
The outbox enum uses uppercase identifiers for the event types illustrated in doc 09;
the dotted lowercase payload names shown there require translation. Scheduled jobs use
`EXPIRE_DRIVER_OFFER` or `EXPIRE_MATCH_PROPOSAL` and statuses `PENDING`, `RUNNING`,
`COMPLETED`, or `FAILED`; additional values require a migration.

## 2. ER Diagram

Entity names are `<schema>_<table>` (mermaid doesn't allow dots). Schemas: `identity`,
`drivers`, `rides`, `matching`, `tracking`, `pricing`, `payments`, `platform`.
**Dashed lines are logical references** (no DB foreign key, because of the "no cross-schema FKs" rule
	in section 1). Solid lines are real FKs within a schema.x

```mermaid
erDiagram
  %% ---------- identity ----------
  identity_users ||--o| identity_riders : "is a"
  identity_users ||--o{ identity_refresh_tokens : has

  %% ---------- drivers ----------
  identity_users ||..o| drivers_drivers : "is a (logical)"
  drivers_drivers ||--o{ drivers_vehicles : owns

  %% ---------- tracking ----------
  drivers_drivers ||..o| tracking_driver_locations : "latest position (logical)"
  drivers_drivers ||..o{ tracking_driver_location_history : "pings (logical)"

  %% ---------- rides ----------
  identity_riders ||..o{ rides_rides : "books (logical)"
  drivers_drivers ||..o{ rides_trips : "drives (logical)"
  drivers_vehicles ||..o{ rides_trips : "used in (logical)"
  rides_trips ||--o{ rides_rides : serves
  rides_trips ||--|{ rides_trip_stops : "ordered stops"
  rides_trips ||--o{ rides_trip_segments : "realized legs"
  rides_rides ||--|{ rides_trip_stops : "pickup + dropoff"
  rides_trip_stops ||--o{ rides_trip_segments : "leg ends at"

  %% ---------- matching ----------
  matching_ride_matches ||--|{ matching_ride_match_participants : has
  matching_ride_matches ||--o{ matching_ride_proposal_lock : locks
  rides_rides ||..o{ matching_ride_match_participants : "offered in (logical)"
  rides_rides ||..o| matching_ride_proposal_lock : "at most one pending (logical)"
  rides_trips ||..o{ matching_ride_matches : "insertion into (logical)"

  %% ---------- pricing ----------
  pricing_rate_cards ||--o{ pricing_fare_quotes : "priced with"
  identity_riders ||..o{ pricing_fare_quotes : "requests (logical)"
  pricing_fare_quotes ||..o| rides_rides : "used by (logical)"
  rides_rides ||..o| pricing_fares : "charged by (logical)"
  pricing_fares ||--|{ pricing_fare_breakdowns : "line items"

  %% ---------- payments ----------
  pricing_fares ||..o{ payments_payments : "settled by (logical)"
  payments_payments ||--o{ payments_payment_attempts : tries
  payments_payments ||..o{ payments_ledger_entries : "posts (logical)"

  identity_users {
    uuid id PK
    citext email UK
    text phone_e164 UK
    text password_hash
    text full_name
    user_roles_enum role
    text status
    int token_version
    timestamptz created_at
    timestamptz updated_at
    timestamptz deleted_at
  }
  identity_refresh_tokens {
    uuid id PK "jti"
    uuid user_id FK
    uuid family_id "rotation family"
    bytea token_hash
    timestamptz expires_at
    timestamptz revoked_at
    uuid replaced_by
    text user_agent
    inet ip
    timestamptz created_at
  }
  identity_riders {
    uuid user_id PK, FK
    numeric rating
    int rating_count
    jsonb preferences
  }

  drivers_drivers {
    uuid user_id PK "logical ref to users"
    text city_code
    text license_number UK
    text status
    driver_status_enum availability
    numeric rating
    timestamptz approved_at
    timestamptz created_at
    timestamptz updated_at
  }
  drivers_vehicles {
    uuid id PK
    uuid driver_id FK
    text plate UK
    text make
    text model
    text color
    smallint seats
    vehicle_category_enum category
    bool is_active "one active per driver"
    timestamptz created_at
  }

  tracking_driver_locations {
    uuid driver_id PK
    text city_code
    geography location
    smallint heading_deg
    real speed_mps
    real accuracy_m
    text availability
    timestamptz recorded_at
    timestamptz received_at
  }
  tracking_driver_location_history {
    uuid driver_id
    uuid trip_id
    geography location
    real speed_mps
    timestamptz recorded_at "partitioned by day"
  }

  rides_trips {
    uuid id PK
    uuid driver_id
    uuid vehicle_id
    text city_code
    ride_type_enum mode
    text status
    smallint capacity
    bool accepts_insertions
    geometry planned_route
    int version
    timestamptz started_at
    timestamptz completed_at
  }
  rides_rides {
    uuid id PK
    uuid rider_id
    uuid trip_id FK
    uuid quote_id "logical ref"
    text city_code
    ride_type_enum product
    smallint seats
    text status
    geography pickup
    geography dropoff
    text pickup_h3_r9
    int solo_distance_m
    int solo_duration_s
    timestamptz max_pickup_at
    timestamptz max_dropoff_at
    timestamptz requested_at
    timestamptz picked_up_at
    timestamptz dropped_off_at
    int version
  }
  rides_trip_stops {
    uuid id PK
    uuid trip_id FK
    uuid ride_id FK
    stop_kind_enum stop_type "PICKUP or DROPOFF"
    smallint stop_sequence "unique per trip, deferrable"
    text status
    geography location
    timestamptz planned_eta
    timestamptz arrived_at
    timestamptz completed_at
  }
  rides_trip_segments {
    uuid id PK
    uuid trip_id FK
    smallint seq
    uuid from_stop_id "null for deadhead leg"
    uuid to_stop_id FK
    int distance_m
    int duration_s
    uuid_array onboard_ride_ids "riders in car on this leg"
    geometry path
  }

  matching_ride_matches {
    uuid id PK
    uuid trip_id "null for a new pair"
    text status
    jsonb plan
    text algorithm
    numeric ride_match_score
    timestamptz expires_at
    timestamptz resolved_at
  }
  matching_ride_match_participants {
    uuid match_id PK, FK
    uuid ride_id PK
    text response
    bigint savings_minor
    int added_duration_s
    timestamptz responded_at
  }
  matching_ride_proposal_lock {
    uuid ride_id PK
    uuid match_id FK
  }

  pricing_rate_cards {
    uuid id PK
    text city_code
    ride_type_enum product
    text vehicle_category
    int version
    bigint base_minor
    bigint per_km_minor
    bigint per_min_minor
    bigint minimum_minor
    bigint booking_fee_minor
    int pool_discount_bps
    int tax_bps
    timestamptz effective_from
    timestamptz effective_to "no overlap per key"
  }
  pricing_fare_quotes {
    uuid id PK
    uuid rider_id
    text city_code
    uuid rate_card_id FK
    geography pickup
    geography dropoff
    int route_distance_m
    int route_duration_s
    text route_polyline
    numeric surge_multiplier "1.00 until surge exists"
    bigint solo_total_minor
    bigint pool_total_minor
    char currency
    timestamptz expires_at
  }
  pricing_fares {
    uuid id PK
    uuid ride_id UK
    uuid trip_id
    uuid quote_id
    text algorithm
    jsonb algorithm_inputs
    bigint subtotal_minor
    bigint tax_minor
    bigint total_minor
    char currency
    text status
  }
  pricing_fare_breakdowns {
    uuid id PK
    uuid fare_id FK
    text item_type
    bigint amount_minor
    text description
    smallint seq
  }

  payments_payments {
    uuid id PK
    uuid fare_id
    uuid ride_id
    uuid rider_id
    bigint amount_minor
    char currency
    text method
    text status
    text psp
    text psp_payment_id
    text idempotency_key UK
    int version
  }
  payments_payment_attempts {
    uuid id PK
    uuid payment_id FK
    text operation
    text status
    text error_code
    text request_id
    int latency_ms
    timestamptz created_at
  }
  payments_ledger_entries {
    bigint id PK
    uuid txn_id "entries sum to zero"
    text account
    bigint amount_minor "debit +, credit -"
    char currency
    uuid ride_id
    timestamptz created_at
  }
```

`platform.*` tables (`outbox`, `processed_events`, `idempotency_keys`, `scheduled_jobs`, `audit_log`)
are deliberately left out. They reference no business tables by FK and would clutter the diagram (see 3.9).

---

## 3. Tables

### 3.1 `identity.users`

```sql
CREATE SCHEMA identity;

CREATE TYPE identity.user_roles_enum AS ENUM ('USER', 'DRIVER', 'ADMIN');

CREATE TABLE identity.users (
    id              uuid PRIMARY KEY,
    email           citext UNIQUE,
    phone_e164      text UNIQUE,
    password_hash   text,                         -- argon2id via pwdlib
    full_name       text NOT NULL,
    role            identity.user_roles_enum NOT NULL,
    status          text NOT NULL DEFAULT 'ACTIVE'
                    CHECK (status IN ('ACTIVE','SUSPENDED','DELETED')),
    token_version   int  NOT NULL DEFAULT 0,      -- bump → invalidates all refresh tokens
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    deleted_at      timestamptz,
    CHECK (email IS NOT NULL OR phone_e164 IS NOT NULL)
);

CREATE TABLE identity.refresh_tokens (
    id           uuid PRIMARY KEY,               -- the token's jti
    user_id      uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
    family_id    uuid NOT NULL,                  -- rotation family (reuse detection)
    token_hash   bytea NOT NULL,                 -- sha256 of the opaque token, never the token
    expires_at   timestamptz NOT NULL,
    revoked_at   timestamptz,
    replaced_by  uuid,
    user_agent   text,
    ip           inet,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_refresh_tokens_active_user ON identity.refresh_tokens (user_id) WHERE revoked_at IS NULL;
CREATE INDEX ix_refresh_tokens_family ON identity.refresh_tokens (family_id);
```

- `citext` email avoids case-variant duplicates (needs `CREATE EXTENSION citext`).
### 3.2 `riders` and `drivers`, `vehicles`

```sql
CREATE TABLE identity.riders (
    user_id      uuid PRIMARY KEY REFERENCES identity.users(id),
    rating       numeric(3,2) NOT NULL DEFAULT 5.00 CHECK (rating BETWEEN 1 AND 5),
    rating_count int NOT NULL DEFAULT 0,
    preferences  jsonb NOT NULL DEFAULT '{}'      -- e.g. {"pool_gender_pref": "SAME"}
);

CREATE SCHEMA drivers;

CREATE TYPE drivers.driver_status_enum AS ENUM ('ACTIVE', 'INACTIVE');
CREATE TYPE drivers.vehicle_category_enum AS ENUM ('HATCHBACK', 'SEDAN', 'SUV');

CREATE TABLE drivers.drivers (
    user_id         uuid PRIMARY KEY,             -- references identity.users logically
    city_code       text NOT NULL,                -- 'HYD', 'BLR'
    license_number  text NOT NULL UNIQUE,
    status          text NOT NULL DEFAULT 'PENDING_APPROVAL'
                    CHECK (status IN ('PENDING_APPROVAL','APPROVED','SUSPENDED','REJECTED')),
    availability    drivers.driver_status_enum NOT NULL,
    rating          numeric(3,2) NOT NULL DEFAULT 5.00,
    approved_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (availability = 'INACTIVE' OR status = 'APPROVED')
);
CREATE INDEX ix_drivers_city_availability ON drivers.drivers (city_code, availability);

CREATE TABLE drivers.vehicles (
    id          uuid PRIMARY KEY,
    driver_id   uuid NOT NULL REFERENCES drivers.drivers(user_id),
    plate       text NOT NULL UNIQUE,
    make        text NOT NULL,
    model       text NOT NULL,
    color       text NOT NULL,
    seats       smallint NOT NULL CHECK (seats BETWEEN 1 AND 8),
    category    drivers.vehicle_category_enum NOT NULL,
    is_active   boolean NOT NULL DEFAULT false,
    created_at  timestamptz NOT NULL DEFAULT now()
);
-- One active vehicle per driver, enforced by the DB, not just app code:
CREATE UNIQUE INDEX ix_one_active_vehicle_per_driver
    ON drivers.vehicles (driver_id) WHERE is_active;
```

**Partial unique indexes** are the pattern to learn here: they encode business invariants
("at most one active X per Y") that application code alone can't enforce under concurrency.

### 3.3 `rides.trips` (= shared_rides) and `rides.rides`

```sql
CREATE SCHEMA rides;

CREATE TYPE rides.ride_type_enum AS ENUM ('SOLO_RIDE', 'POOL_RIDE');

CREATE TABLE rides.trips (
    id              uuid PRIMARY KEY,
    driver_id       uuid NOT NULL,
    vehicle_id      uuid NOT NULL,
    city_code       text NOT NULL,
    mode            rides.ride_type_enum NOT NULL,
    status          text NOT NULL CHECK (status IN
                    ('DISPATCHING','EN_ROUTE','IN_PROGRESS','COMPLETED','CANCELLED')),
    capacity        smallint NOT NULL CHECK (capacity BETWEEN 1 AND 8),
    accepts_insertions boolean NOT NULL DEFAULT false,   -- Pool and not closed for matching
    planned_route   geometry(LineString, 4326),          -- current remaining plan (from OSRM)
    version         int NOT NULL DEFAULT 0,              -- optimistic locking
    started_at      timestamptz,
    completed_at    timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
-- A driver can be on at most one active trip:
CREATE UNIQUE INDEX ix_one_active_trip_per_driver ON rides.trips (driver_id)
    WHERE status IN ('DISPATCHING','EN_ROUTE','IN_PROGRESS');
-- Pool candidate search: only open pool trips, spatially indexed.
CREATE INDEX ix_trips_open_pool_route_gist ON rides.trips USING gist (planned_route)
    WHERE mode = 'POOL_RIDE' AND accepts_insertions;

CREATE VIEW rides.shared_rides AS
    SELECT * FROM rides.trips WHERE mode = 'POOL_RIDE';

CREATE TABLE rides.rides (
    id                uuid PRIMARY KEY,
    rider_id          uuid NOT NULL,
    trip_id           uuid REFERENCES rides.trips(id),
    quote_id          uuid NOT NULL,                -- pricing.fare_quotes (logical ref)
    city_code         text NOT NULL,
    product           rides.ride_type_enum NOT NULL,
    seats             smallint NOT NULL DEFAULT 1 CHECK (seats BETWEEN 1 AND 2),
    status            text NOT NULL CHECK (status IN
                      ('REQUESTED','MATCHING','PROPOSED','DRIVER_OFFERED','DRIVER_ASSIGNED',
                       'DRIVER_ARRIVED','IN_PROGRESS','COMPLETED','CANCELLED','NO_SHOW','NO_DRIVERS')),
    pickup            geography(Point, 4326) NOT NULL,
    dropoff           geography(Point, 4326) NOT NULL,
    pickup_h3_r9      text NOT NULL,                -- precomputed cell for bucketing/surge
    solo_distance_m   int NOT NULL,                 -- from quote's route snapshot
    solo_duration_s   int NOT NULL,
    max_pickup_at     timestamptz,                  -- service guarantees for the matcher
    max_dropoff_at    timestamptz,
    cancelled_by      text CHECK (cancelled_by IN ('RIDER','DRIVER','SYSTEM','ADMIN')),
    cancel_reason     text,
    requested_at      timestamptz NOT NULL DEFAULT now(),
    picked_up_at      timestamptz,
    dropped_off_at    timestamptz,
    version           int NOT NULL DEFAULT 0,
    updated_at        timestamptz NOT NULL DEFAULT now(),
    CHECK (NOT ST_Equals(pickup::geometry, dropoff::geometry))
);
-- One active ride per rider (business rule + abuse prevention):
CREATE UNIQUE INDEX ix_one_active_ride_per_rider ON rides.rides (rider_id)
    WHERE status NOT IN ('COMPLETED','CANCELLED','NO_SHOW','NO_DRIVERS');
CREATE INDEX ix_rides_rider_history ON rides.rides (rider_id, requested_at DESC);  -- trip history
CREATE INDEX ix_rides_trip ON rides.rides (trip_id);
-- Matcher backlog (small, hot): partial index keeps it tiny.
CREATE INDEX ix_rides_matching_pickup_gist ON rides.rides USING gist (pickup)
    WHERE status = 'MATCHING';
```

**Index rationale:**
- `ix_rides_rider_history (rider_id, requested_at DESC)` serves `WHERE rider_id = ? ORDER BY requested_at DESC LIMIT 20` with keyset pagination, an index-only range scan.
- Partial GiST on `MATCHING` rides: the full table grows forever, but at most a few hundred rides are in MATCHING at once. A partial index stays tiny and hot in memory.

### 3.4 `rides.trip_stops` and `rides.trip_segments` (= route_segments)

```sql
CREATE TABLE rides.trip_stops (
    id            uuid PRIMARY KEY,
    trip_id       uuid NOT NULL REFERENCES rides.trips(id) ON DELETE CASCADE,
    ride_id       uuid NOT NULL REFERENCES rides.rides(id),
    stop_type     rides.stop_kind_enum NOT NULL,
    stop_sequence smallint NOT NULL,
    status        text NOT NULL DEFAULT 'PLANNED'
                  CHECK (status IN ('PLANNED','ARRIVED','COMPLETED','SKIPPED')),
    location      geography(Point, 4326) NOT NULL,
    planned_eta   timestamptz,
    arrived_at    timestamptz,
    completed_at  timestamptz,
    CONSTRAINT uq_trip_stops_ride_stop_type UNIQUE (ride_id, stop_type),
    -- stop_sequence is deferrable so a re-sequence can swap values in one tx:
    CONSTRAINT uq_trip_stops_trip_stop_sequence UNIQUE (trip_id, stop_sequence) DEFERRABLE INITIALLY DEFERRED
);

-- Immutable record of each realized leg between consecutive stops. The fare engine's input.
CREATE TABLE rides.trip_segments (
    id                uuid PRIMARY KEY,
    trip_id           uuid NOT NULL REFERENCES rides.trips(id),
    seq               smallint NOT NULL,
    from_stop_id      uuid,                         -- null for the deadhead leg to the first pickup
    to_stop_id        uuid NOT NULL REFERENCES rides.trip_stops(id),
    distance_m        int NOT NULL CHECK (distance_m >= 0),
    duration_s        int NOT NULL CHECK (duration_s >= 0),
    onboard_ride_ids  uuid[] NOT NULL,              -- riders in the car during this leg
    path              geometry(LineString, 4326),   -- map-matched actual path
    UNIQUE (trip_id, seq)
);
CREATE INDEX ix_trip_segments_onboard_ride_ids ON rides.trip_segments USING gin (onboard_ride_ids);
```

Why `DEFERRABLE` on `(trip_id, stop_sequence)`: inserting B between existing stops means shifting
`stop_sequence` values. With an immediate unique constraint, `UPDATE ... SET stop_sequence = stop_sequence + 1` can collide
mid-statement. Deferring the check to commit time makes the re-sequence atomic.

Why segments are stored rather than recomputed: the fare must be **reproducible** from
immutable facts even if the routing engine's map data changes next month.

### 3.5 `matching.ride_matches` (proposal mode)

```sql
CREATE SCHEMA matching;

CREATE TABLE matching.ride_matches (
    id              uuid PRIMARY KEY,
    trip_id         uuid,                          -- existing trip (insertion) or null (new pair)
    status          text NOT NULL CHECK (status IN ('PENDING','ACCEPTED','DECLINED','EXPIRED','SUPERSEDED')),
    plan            jsonb NOT NULL,                -- proposed stop sequence + ETAs (snapshot)
    algorithm       text NOT NULL,                 -- 'insertion_v2', for experiments
    ride_match_score numeric NOT NULL,
    expires_at      timestamptz NOT NULL,
    resolved_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_pending_matches_expiry ON matching.ride_matches (expires_at) WHERE status = 'PENDING';

CREATE TABLE matching.ride_match_participants (
    match_id         uuid NOT NULL REFERENCES matching.ride_matches(id) ON DELETE CASCADE,
    ride_id          uuid NOT NULL,
    response         text NOT NULL DEFAULT 'PENDING' CHECK (response IN ('PENDING','ACCEPTED','DECLINED')),
    savings_minor    bigint NOT NULL CHECK (savings_minor >= 0),
    added_duration_s int NOT NULL CHECK (added_duration_s >= 0),
    responded_at     timestamptz,
    PRIMARY KEY (match_id, ride_id)
);
-- A ride can be in at most one PENDING proposal at a time. Enforced via a tiny lock table:
CREATE TABLE matching.ride_proposal_lock (
    ride_id   uuid PRIMARY KEY,
    match_id  uuid NOT NULL REFERENCES matching.ride_matches(id) ON DELETE CASCADE
);
```

`ix_pending_matches_expiry` is what the expiry sweeper polls (`WHERE status='PENDING' AND expires_at < now() FOR UPDATE SKIP LOCKED`).

### 3.6 `tracking.driver_locations` (latest) and history

```sql
CREATE SCHEMA tracking;

-- One row per driver: the "last known position". UPSERT target. Kept small on purpose.
CREATE TABLE tracking.driver_locations (
    driver_id    uuid PRIMARY KEY,
    city_code    text NOT NULL,
    location     geography(Point, 4326) NOT NULL,
    heading_deg  smallint CHECK (heading_deg BETWEEN 0 AND 359),
    speed_mps    real,
    accuracy_m   real,
    availability text NOT NULL,
    recorded_at  timestamptz NOT NULL,    -- device time
    received_at  timestamptz NOT NULL DEFAULT now()
) WITH (fillfactor = 70);                 -- room for HOT updates
CREATE INDEX ix_driver_locations_available_gist ON tracking.driver_locations
    USING gist (location) WHERE availability = 'AVAILABLE';

-- History: append-only, partitioned by day, dropped after retention.
CREATE TABLE tracking.driver_location_history (
    driver_id    uuid NOT NULL,
    trip_id      uuid,
    location     geography(Point, 4326) NOT NULL,
    speed_mps    real,
    recorded_at  timestamptz NOT NULL
) PARTITION BY RANGE (recorded_at);
CREATE INDEX ix_driver_location_history_driver_recorded ON tracking.driver_location_history (driver_id, recorded_at);
CREATE INDEX ix_driver_location_history_recorded_brin ON tracking.driver_location_history USING brin (recorded_at);
-- Partitions are created ahead of time by pg_partman (or a cron job):
-- CREATE TABLE tracking.driver_location_history_20261113 PARTITION OF ... FOR VALUES FROM ('2026-11-13') TO ('2026-11-14');
```

**Important design point:** in production, the *hot* nearest-driver query should be served
from **Redis GEO**, not this table (doc 10). This table exists so you can (a) compare
PostGIS KNN vs. Redis GEO in a benchmark, which is an excellent learning exercise, (b) serve as
the durable fallback if Redis is lost, and (c) power admin queries.

- `fillfactor = 70`: each update is a new tuple version in Postgres (MVCC). Leaving free
  space in each page allows **HOT (heap-only tuple) updates** when no indexed column changes.
  Since `location` *is* indexed, HOT won't apply to location updates. That's precisely why
  high-frequency location writes belong in Redis. Measure it: watch `n_tup_hot_upd` vs
  `n_tup_upd` in `pg_stat_user_tables`.
- History uses **BRIN** on time: tiny index, perfect for append-only time-correlated data.
- Dropping a day partition is O(1) vs. `DELETE` of 100M rows (which causes vacuum hell).

### 3.7 Pricing: `rate_cards`, `fare_quotes`, `fares`, `fare_breakdowns`

```sql
CREATE SCHEMA pricing;

CREATE TABLE pricing.rate_cards (
    id                 uuid PRIMARY KEY,
    city_code          text NOT NULL,
    product            rides.ride_type_enum NOT NULL,
    vehicle_category   text NOT NULL,
    version            int NOT NULL,
    base_minor         bigint NOT NULL,
    per_km_minor       bigint NOT NULL,
    per_min_minor      bigint NOT NULL,
    minimum_minor      bigint NOT NULL,
    booking_fee_minor  bigint NOT NULL,
    pool_discount_bps  int NOT NULL DEFAULT 0 CHECK (pool_discount_bps BETWEEN 0 AND 9000),
    tax_bps            int NOT NULL DEFAULT 500,          -- 5% GST
    effective_from     timestamptz NOT NULL,
    effective_to       timestamptz,
    UNIQUE (city_code, product, vehicle_category, version)
);
-- No overlapping active rate cards for the same key (needs btree_gist):
ALTER TABLE pricing.rate_cards ADD CONSTRAINT no_overlap EXCLUDE USING gist (
    city_code WITH =, product WITH =, vehicle_category WITH =,
    tstzrange(effective_from, effective_to) WITH &&);

CREATE TABLE pricing.fare_quotes (
    id                 uuid PRIMARY KEY,
    rider_id           uuid NOT NULL,
    city_code          text NOT NULL,
    rate_card_id       uuid NOT NULL REFERENCES pricing.rate_cards(id),
    pickup             geography(Point, 4326) NOT NULL,
    dropoff            geography(Point, 4326) NOT NULL,
    route_distance_m   int NOT NULL,
    route_duration_s   int NOT NULL,
    route_polyline     text NOT NULL,             -- encoded polyline snapshot
    surge_multiplier   numeric(4,2) NOT NULL CHECK (surge_multiplier >= 1),
    solo_total_minor   bigint NOT NULL,
    pool_total_minor   bigint,                    -- null if pool not offered here/now
    currency           char(3) NOT NULL DEFAULT 'INR',
    expires_at         timestamptz NOT NULL,
    created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_fare_quotes_expires_at ON pricing.fare_quotes (expires_at);   -- cleanup job

CREATE TABLE pricing.fares (
    id               uuid PRIMARY KEY,
    ride_id          uuid NOT NULL UNIQUE,          -- one final fare per ride (idempotency!)
    trip_id          uuid NOT NULL,
    quote_id         uuid NOT NULL,
    algorithm        text NOT NULL,                 -- 'upfront_v1', 'segment_shapley_v1'
    algorithm_inputs jsonb NOT NULL,                -- segments, weights: makes it reproducible
    subtotal_minor   bigint NOT NULL,
    tax_minor        bigint NOT NULL,
    total_minor      bigint NOT NULL CHECK (total_minor >= 0),
    currency         char(3) NOT NULL,
    status           text NOT NULL CHECK (status IN ('FINALIZED','ADJUSTED','VOIDED')),
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE pricing.fare_breakdowns (
    id            uuid PRIMARY KEY,
    fare_id       uuid NOT NULL REFERENCES pricing.fares(id),
    item_type     text NOT NULL CHECK (item_type IN
                  ('BASE','DISTANCE','TIME','SURGE','POOL_DISCOUNT','BOOKING_FEE',
                   'CANCELLATION_FEE','WAIT_TIME','TAX','PROMO','ADJUSTMENT','ROUNDING')),
    amount_minor  bigint NOT NULL,                  -- negative for discounts
    description   text,
    seq           smallint NOT NULL,
    UNIQUE (fare_id, seq)
);
```

`UNIQUE (ride_id)` on `fares` is an **idempotency guarantee at the storage layer**: if the
`ride-completed` consumer processes a message twice, the second insert fails cleanly.
Defense in depth on top of the consumer inbox table.

The `EXCLUDE` constraint is an advanced Postgres feature worth learning: it guarantees no two
rate cards are active at the same time for the same key, a correctness rule that's
nearly impossible to enforce safely in app code.

### 3.8 Payments

```sql
CREATE SCHEMA payments;

CREATE TABLE payments.payments (
    id                uuid PRIMARY KEY,
    fare_id           uuid NOT NULL,
    ride_id           uuid NOT NULL,
    rider_id          uuid NOT NULL,
    amount_minor      bigint NOT NULL CHECK (amount_minor >= 0),
    currency          char(3) NOT NULL,
    method            text NOT NULL CHECK (method IN ('CARD','UPI','WALLET','CASH')),
    status            text NOT NULL CHECK (status IN
                      ('PENDING','AUTHORIZED','CAPTURED','FAILED','REFUNDED','PARTIALLY_REFUNDED')),
    psp               text,                         -- 'razorpay' | 'stripe' | 'fake'
    psp_payment_id    text,
    idempotency_key   text NOT NULL UNIQUE,
    version           int NOT NULL DEFAULT 0,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (psp, psp_payment_id)
);
CREATE INDEX ix_payments_rider_history ON payments.payments (rider_id, created_at DESC);   -- payment history

CREATE TABLE payments.payment_attempts (
    id             uuid PRIMARY KEY,
    payment_id     uuid NOT NULL REFERENCES payments.payments(id),
    operation      text NOT NULL CHECK (operation IN ('AUTHORIZE','CAPTURE','REFUND','VOID')),
    status         text NOT NULL CHECK (status IN ('SUCCEEDED','FAILED','TIMEOUT')),
    error_code     text,
    request_id     text NOT NULL,
    latency_ms     int,
    created_at     timestamptz NOT NULL DEFAULT now()
);

-- Double-entry ledger: the "real" source of truth for money movement.
CREATE TABLE payments.ledger_entries (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    txn_id        uuid NOT NULL,                 -- groups debit+credit legs
    account       text NOT NULL,                 -- 'rider:{id}', 'driver:{id}', 'platform:revenue', 'psp:clearing'
    amount_minor  bigint NOT NULL,               -- +debit / -credit
    currency      char(3) NOT NULL,
    ride_id       uuid,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_ledger_entries_account_created ON payments.ledger_entries (account, created_at);
-- Invariant (checked by a nightly job and a deferred constraint trigger): SUM(amount) per txn_id = 0
```

A double-entry ledger is the industry standard (Uber's "Gulfstream", Stripe, every bank).
It turns "where did ₹95 go?" into a query. Implement it, even simplified.

### 3.9 Platform tables: outbox, inbox, idempotency, audit

```sql
CREATE SCHEMA platform;

CREATE TABLE platform.outbox (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id        uuid NOT NULL UNIQUE,
    topic           text NOT NULL,
    partition_key   text NOT NULL,
    event_type      text NOT NULL,
    payload         jsonb NOT NULL,
    headers         jsonb NOT NULL DEFAULT '{}',   -- traceparent, schema version
    created_at      timestamptz NOT NULL DEFAULT now(),
    published_at    timestamptz
);
CREATE INDEX ix_outbox_unpublished ON platform.outbox (id) WHERE published_at IS NULL;

CREATE TABLE platform.processed_events (            -- consumer-side "inbox" dedupe
    consumer_group  text NOT NULL,
    event_id        uuid NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE platform.idempotency_keys (             -- HTTP Idempotency-Key storage
    key             text NOT NULL,
    user_id         uuid NOT NULL,
    request_hash    bytea NOT NULL,                  -- reject same key + different body
    status          text NOT NULL CHECK (status IN ('IN_PROGRESS','COMPLETED')),
    response_code   int,
    response_body   jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, key)
);

CREATE TABLE platform.scheduled_jobs (               -- durable timers (offer/proposal expiry)
    id          uuid PRIMARY KEY,
    job_type    text NOT NULL,
    payload     jsonb NOT NULL,
    run_at      timestamptz NOT NULL,
    status      text NOT NULL DEFAULT 'PENDING',
    attempts    int NOT NULL DEFAULT 0
);
CREATE INDEX ix_scheduled_jobs_pending_run_at ON platform.scheduled_jobs (run_at) WHERE status = 'PENDING';

CREATE TABLE platform.audit_log (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id    uuid NOT NULL,
    action      text NOT NULL,
    entity      text NOT NULL,
    entity_id   uuid,
    before      jsonb,
    after       jsonb,
    ip          inet,
    created_at  timestamptz NOT NULL DEFAULT now()
);
```

---

## 4. Operational database concerns

| Concern | Recommendation |
|---|---|
| **Connection pooling** | Async SQLAlchemy pool per pod (size 5–10) + **PgBouncer** in transaction mode in front of Postgres. Total pods × pool size must stay below `max_connections`. With asyncpg + PgBouncer transaction mode, disable prepared statement caching (`statement_cache_size=0`) or use PgBouncer ≥ 1.21 with `max_prepared_statements`. |
| **Isolation level** | `READ COMMITTED` (default) + explicit `SELECT ... FOR UPDATE` / version checks on contended aggregates. Use `SERIALIZABLE` only for the ledger. |
| **Migrations** | Alembic, **expand → migrate → contract** pattern for zero-downtime: add nullable column → backfill in batches → deploy code using it → add constraint `NOT VALID` → `VALIDATE CONSTRAINT`. Always `CREATE INDEX CONCURRENTLY` (needs `autocommit_block()` in Alembic). Set `lock_timeout = '5s'` in migrations. |
| **Read replicas** | Trip history, admin analytics, payment history → replica. Anything followed by a write → primary (read-your-writes). |
| **Vacuum** | Tune autovacuum per hot table (`autovacuum_vacuum_scale_factor = 0.01` on `driver_locations`, `outbox`). |
| **Observability** | `pg_stat_statements` enabled; export via `postgres_exporter`; log queries > 100 ms (`log_min_duration_statement`). |
| **Backups** | Base backups + WAL archiving (pgBackRest or a cloud-native operator like CloudNativePG) → point-in-time recovery. **Test restores monthly.** |
| **On Kubernetes** | Use the **CloudNativePG** operator (primary + replicas, failover, backups to S3). Or a managed DB (RDS/Cloud SQL), which is what most companies do. Running stateful DBs on K8s is a learning goal here, not a production recommendation for a small team. |
