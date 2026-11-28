import sqlalchemy as sa
from geoalchemy2 import Geography, Geometry
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "rev1"
down_revision = "rev0"
branch_labels = None
depends_on = None

USER_ROLES_ENUM = postgresql.ENUM(
    "USER",
    "DRIVER",
    "ADMIN",
    name="user_roles_enum",
    schema="identity",
    create_type=False,
)
DRIVER_STATUS_ENUM = postgresql.ENUM(
    "ACTIVE",
    "INACTIVE",
    name="driver_status_enum",
    schema="drivers",
    create_type=False,
)
RIDE_TYPE_ENUM = postgresql.ENUM(
    "SOLO_RIDE",
    "POOL_RIDE",
    name="ride_type_enum",
    schema="rides",
    create_type=False,
)
VEHICLE_CATEGORY_ENUM = postgresql.ENUM(
    "HATCHBACK",
    "SEDAN",
    "SUV",
    name="vehicle_category_enum",
    schema="drivers",
    create_type=False,
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    for schema in (
        "identity",
        "drivers",
        "rides",
        "matching",
        "tracking",
        "pricing",
        "payments",
        "platform",
    ):
        op.execute(f"CREATE SCHEMA {schema}")

    bind = op.get_bind()
    USER_ROLES_ENUM.create(bind)
    DRIVER_STATUS_ENUM.create(bind)
    RIDE_TYPE_ENUM.create(bind)
    VEHICLE_CATEGORY_ENUM.create(bind)

    # Stores user identity, contact details, account role, and lifecycle state.
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", postgresql.CITEXT()),
        sa.Column("phone_number", sa.Text()),
        sa.Column("password_hash", sa.Text()),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("role", USER_ROLES_ENUM, nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("phone_number", name="uq_users_phone_number"),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'DELETED')",
            name="ck_users_status",
        ),
        sa.CheckConstraint(
            "email IS NOT NULL OR phone_number IS NOT NULL",
            name="ck_users_contact",
        ),
        schema="identity",
    )
    # Stores refresh-token hashes and rotation/revocation metadata.
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("identity.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("expires_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_datetime", sa.DateTime(timezone=True)),
        sa.Column("replaced_by", sa.Uuid()),
        sa.Column("user_agent", sa.Text()),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="identity",
    )
    op.create_index(
        "ix_refresh_tokens_active_user",
        "refresh_tokens",
        ["user_id"],
        schema="identity",
        postgresql_where=sa.text("revoked_datetime IS NULL"),
    )
    op.create_index(
        "ix_refresh_tokens_family",
        "refresh_tokens",
        ["family_id"],
        schema="identity",
    )
    # Holds rider-specific ratings and preferences for an identity.
    op.create_table(
        "riders",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("identity.users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "rating",
            sa.Numeric(3, 2),
            server_default="5.00",
            nullable=False,
        ),
        sa.Column("rating_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "preferences",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_riders_rating"),
        schema="identity",
    )

    # Stores driver onboarding, approval, availability, and rating information.
    op.create_table(
        "drivers",
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("city_code", sa.Text(), nullable=False),
        sa.Column("license_number", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default="PENDING_APPROVAL",
            nullable=False,
        ),
        sa.Column("availability", DRIVER_STATUS_ENUM, nullable=False),
        sa.Column(
            "rating",
            sa.Numeric(3, 2),
            server_default="5.00",
            nullable=False,
        ),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("license_number", name="uq_drivers_license_number"),
        sa.CheckConstraint(
            "status IN ('PENDING_APPROVAL', 'APPROVED', 'SUSPENDED', 'REJECTED')",
            name="ck_drivers_status",
        ),
        sa.CheckConstraint(
            "availability = 'INACTIVE' OR status = 'APPROVED'",
            name="ck_drivers_approved_availability",
        ),
        schema="drivers",
    )
    op.create_index(
        "ix_drivers_city_availability",
        "drivers",
        ["city_code", "availability"],
        schema="drivers",
    )
    # Stores each driver's vehicle details and active-vehicle selection.
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "driver_id",
            sa.Uuid(),
            sa.ForeignKey("drivers.drivers.user_id"),
            nullable=False,
        ),
        sa.Column("number_plate", sa.Text(), nullable=False),
        sa.Column("make", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("seats", sa.SmallInteger(), server_default="4", nullable=False),
        sa.Column("category", VEHICLE_CATEGORY_ENUM, nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("plate", name="uq_vehicles_plate"),
        sa.CheckConstraint("seats BETWEEN 1 AND 8", name="ck_vehicles_seats"),
        schema="drivers",
    )
    op.create_index(
        "ix_one_active_vehicle_per_driver",
        "vehicles",
        ["driver_id"],
        unique=True,
        schema="drivers",
        postgresql_where=sa.text("is_active"),
    )

    # Represents a driver's solo or pooled trip, route, capacity, and current state.
    op.create_table(
        "trips",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("driver_id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("city_code", sa.Text(), nullable=False),
        sa.Column("mode", RIDE_TYPE_ENUM, nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("capacity", sa.SmallInteger(), nullable=False),
        sa.Column(
            "accepts_insertions",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "planned_route", Geometry("LINESTRING", srid=4326, spatial_index=False)
        ),
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_datetime", sa.DateTime(timezone=True)),
        sa.Column("completed_datetime", sa.DateTime(timezone=True)),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('DISPATCHING', 'EN_ROUTE', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_trips_status",
        ),
        sa.CheckConstraint("capacity BETWEEN 1 AND 8", name="ck_trips_capacity"),
        schema="rides",
    )
    op.create_index(
        "ix_trips_planned_route",
        "trips",
        ["planned_route"],
        schema="rides",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_one_active_trip_per_driver",
        "trips",
        ["driver_id"],
        unique=True,
        schema="rides",
        postgresql_where=sa.text(
            "status IN ('DISPATCHING', 'EN_ROUTE', 'IN_PROGRESS')"
        ),
    )
    op.create_index(
        "ix_trips_open_pool_route_gist",
        "trips",
        ["planned_route"],
        schema="rides",
        postgresql_using="gist",
        postgresql_where=sa.text("mode = 'POOL_RIDE' AND accepts_insertions"),
    )
    op.execute(
        "CREATE VIEW rides.shared_rides AS "
        "SELECT * FROM rides.trips WHERE mode = 'POOL_RIDE'"
    )
    # Represents each rider's requested journey, locations, and matching lifecycle.
    op.create_table(
        "rides",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("rider_id", sa.Uuid(), nullable=False),
        sa.Column("trip_id", sa.Uuid(), sa.ForeignKey("rides.trips.id")),
        sa.Column("quote_id", sa.Uuid(), nullable=False),
        sa.Column("city_code", sa.Text(), nullable=False),
        sa.Column("product", RIDE_TYPE_ENUM, nullable=False),
        sa.Column("seats", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "pickup", Geography("POINT", srid=4326, spatial_index=False), nullable=False
        ),
        sa.Column(
            "dropoff",
            Geography("POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("pickup_h3_r9", sa.Text(), nullable=False),
        sa.Column("solo_distance_m", sa.Integer(), nullable=False),
        sa.Column("solo_duration_s", sa.Integer(), nullable=False),
        sa.Column("max_pickup_datetime", sa.DateTime(timezone=True)),
        sa.Column("max_dropoff_datetime", sa.DateTime(timezone=True)),
        sa.Column("cancelled_by", sa.Text()),
        sa.Column("cancel_reason", sa.Text()),
        sa.Column(
            "requested_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("picked_up_datetime", sa.DateTime(timezone=True)),
        sa.Column("dropped_off_datetime", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "updated_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("seats BETWEEN 1 AND 2", name="ck_rides_seats"),
        sa.CheckConstraint(
            "status IN ('REQUESTED', 'MATCHING', 'PROPOSED', 'DRIVER_OFFERED', "
            "'DRIVER_ASSIGNED', 'DRIVER_ARRIVED', 'IN_PROGRESS', 'COMPLETED', "
            "'CANCELLED', 'NO_SHOW', 'NO_DRIVERS')",
            name="ck_rides_status",
        ),
        sa.CheckConstraint(
            "cancelled_by IS NULL OR cancelled_by IN ('RIDER', 'DRIVER', 'SYSTEM', 'ADMIN')",
            name="ck_rides_cancelled_by",
        ),
        sa.CheckConstraint(
            "NOT ST_Equals(pickup::geometry, dropoff::geometry)",
            name="ck_rides_distinct_endpoints",
        ),
        schema="rides",
    )
    op.create_index(
        "ix_rides_pickup", "rides", ["pickup"], schema="rides", postgresql_using="gist"
    )
    op.create_index(
        "ix_rides_dropoff",
        "rides",
        ["dropoff"],
        schema="rides",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_one_active_ride_per_rider",
        "rides",
        ["rider_id"],
        unique=True,
        schema="rides",
        postgresql_where=sa.text(
            "status NOT IN ('COMPLETED', 'CANCELLED', 'NO_SHOW', 'NO_DRIVERS')"
        ),
    )
    op.create_index(
        "ix_rides_rider_history",
        "rides",
        ["rider_id", sa.text("requested_datetime DESC")],
        schema="rides",
    )
    op.create_index("ix_rides_trip", "rides", ["trip_id"], schema="rides")
    op.create_index(
        "ix_rides_matching_pickup_gist",
        "rides",
        ["pickup"],
        schema="rides",
        postgresql_using="gist",
        postgresql_where=sa.text("status = 'MATCHING'"),
    )
    # Defines the ordered pickup and dropoff stops planned for a trip.
    op.create_table(
        "trip_stops",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "trip_id",
            sa.Uuid(),
            sa.ForeignKey("rides.trips.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "ride_id",
            sa.Uuid(),
            sa.ForeignKey("rides.rides.id"),
            nullable=False,
        ),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("seq", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.Text(), server_default="PLANNED", nullable=False),
        sa.Column(
            "location",
            Geography("POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("planned_eta_datetime", sa.DateTime(timezone=True)),
        sa.Column("arrived_datetime", sa.DateTime(timezone=True)),
        sa.Column("completed_datetime", sa.DateTime(timezone=True)),
        sa.CheckConstraint("kind IN ('PICKUP', 'DROPOFF')", name="ck_trip_stops_kind"),
        sa.CheckConstraint(
            "status IN ('PLANNED', 'ARRIVED', 'COMPLETED', 'SKIPPED')",
            name="ck_trip_stops_status",
        ),
        sa.UniqueConstraint("ride_id", "kind", name="uq_trip_stops_ride_kind"),
        sa.UniqueConstraint(
            "trip_id",
            "seq",
            name="uq_trip_stops_trip_seq",
            deferrable=True,
            initially="DEFERRED",
        ),
        schema="rides",
    )
    op.create_index(
        "ix_trip_stops_location",
        "trip_stops",
        ["location"],
        schema="rides",
        postgresql_using="gist",
    )
    # Records each realized trip leg, its measurements, path, and onboard riders.
    op.create_table(
        "trip_segments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "trip_id",
            sa.Uuid(),
            sa.ForeignKey("rides.trips.id"),
            nullable=False,
        ),
        sa.Column("seq", sa.SmallInteger(), nullable=False),
        sa.Column("from_stop_id", sa.Uuid()),
        sa.Column(
            "to_stop_id",
            sa.Uuid(),
            sa.ForeignKey("rides.trip_stops.id"),
            nullable=False,
        ),
        sa.Column("distance_m", sa.Integer(), nullable=False),
        sa.Column("duration_s", sa.Integer(), nullable=False),
        sa.Column(
            "onboard_ride_ids",
            postgresql.ARRAY(sa.Uuid()),
            nullable=False,
        ),
        sa.Column("path", Geometry("LINESTRING", srid=4326, spatial_index=False)),
        sa.CheckConstraint("distance_m >= 0", name="ck_trip_segments_distance"),
        sa.CheckConstraint("duration_s >= 0", name="ck_trip_segments_duration"),
        sa.UniqueConstraint("trip_id", "seq", name="uq_trip_segments_trip_seq"),
        schema="rides",
    )
    op.create_index(
        "ix_trip_segments_path",
        "trip_segments",
        ["path"],
        schema="rides",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_trip_segments_onboard_ride_ids",
        "trip_segments",
        ["onboard_ride_ids"],
        schema="rides",
        postgresql_using="gin",
    )

    # Stores ride-matching proposals with their plans and resolution deadlines.
    op.create_table(
        "ride_matches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trip_id", sa.Uuid()),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("plan", postgresql.JSONB(), nullable=False),
        sa.Column("algorithm", sa.Text(), nullable=False),
        sa.Column("score", sa.Numeric(), nullable=False),
        sa.Column("expires_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_datetime", sa.DateTime(timezone=True)),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'EXPIRED', 'SUPERSEDED')",
            name="ck_ride_matches_status",
        ),
        schema="matching",
    )
    op.create_index(
        "ix_pending_matches_expiry",
        "ride_matches",
        ["expires_datetime"],
        schema="matching",
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    # Records each ride's response and pricing impact within a matching proposal.
    op.create_table(
        "ride_match_participants",
        sa.Column(
            "match_id",
            sa.Uuid(),
            sa.ForeignKey("matching.ride_matches.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("ride_id", sa.Uuid(), primary_key=True),
        sa.Column("response", sa.Text(), server_default="PENDING", nullable=False),
        sa.Column("savings_minor", sa.BigInteger(), nullable=False),
        sa.Column("added_duration_s", sa.Integer(), nullable=False),
        sa.Column("responded_datetime", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "response IN ('PENDING', 'ACCEPTED', 'DECLINED')",
            name="ck_ride_match_participants_response",
        ),
        sa.CheckConstraint(
            "savings_minor >= 0",
            name="ck_ride_match_participants_savings",
        ),
        sa.CheckConstraint(
            "added_duration_s >= 0",
            name="ck_ride_match_participants_duration",
        ),
        schema="matching",
    )
    # Prevents a ride from being included in multiple pending proposals at once.
    op.create_table(
        "ride_proposal_lock",
        sa.Column("ride_id", sa.Uuid(), primary_key=True),
        sa.Column(
            "match_id",
            sa.Uuid(),
            sa.ForeignKey("matching.ride_matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        schema="matching",
    )

    # Holds each driver's latest location for dispatch and operational queries.
    op.create_table(
        "driver_locations",
        sa.Column("driver_id", sa.Uuid(), primary_key=True),
        sa.Column("city_code", sa.Text(), nullable=False),
        sa.Column(
            "location",
            Geography("POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("heading_deg", sa.SmallInteger()),
        sa.Column("speed_mps", sa.REAL()),
        sa.Column("accuracy_m", sa.REAL()),
        sa.Column("availability", sa.Text(), nullable=False),
        sa.Column("recorded_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "received_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "heading_deg IS NULL OR heading_deg BETWEEN 0 AND 359",
            name="ck_driver_locations_heading",
        ),
        schema="tracking",
        postgresql_with={"fillfactor": "70"},
    )
    op.create_index(
        "ix_driver_locations_location",
        "driver_locations",
        ["location"],
        schema="tracking",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_driver_locations_available_gist",
        "driver_locations",
        ["location"],
        schema="tracking",
        postgresql_using="gist",
        postgresql_where=sa.text("availability = 'AVAILABLE'"),
    )
    # Stores append-only, time-partitioned driver location history.
    op.create_table(
        "driver_location_history",
        sa.Column("driver_id", sa.Uuid(), nullable=False),
        sa.Column("trip_id", sa.Uuid()),
        sa.Column(
            "location",
            Geography("POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("speed_mps", sa.REAL()),
        sa.Column("recorded_datetime", sa.DateTime(timezone=True), nullable=False),
        schema="tracking",
        postgresql_partition_by="RANGE (recorded_datetime)",
    )
    op.create_index(
        "ix_driver_location_history_location",
        "driver_location_history",
        ["location"],
        schema="tracking",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_driver_location_history_driver_recorded",
        "driver_location_history",
        ["driver_id", "recorded_datetime"],
        schema="tracking",
    )
    op.create_index(
        "ix_driver_location_history_recorded_brin",
        "driver_location_history",
        ["recorded_datetime"],
        schema="tracking",
        postgresql_using="brin",
    )

    # Defines versioned city/product pricing and prevents overlapping effective periods.
    op.create_table(
        "rate_cards",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("city_code", sa.Text(), nullable=False),
        sa.Column("product", RIDE_TYPE_ENUM, nullable=False),
        sa.Column("vehicle_category", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("base_minor", sa.BigInteger(), nullable=False),
        sa.Column("per_km_minor", sa.BigInteger(), nullable=False),
        sa.Column("per_min_minor", sa.BigInteger(), nullable=False),
        sa.Column("minimum_minor", sa.BigInteger(), nullable=False),
        sa.Column("booking_fee_minor", sa.BigInteger(), nullable=False),
        sa.Column(
            "pool_discount_bps",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("tax_bps", sa.Integer(), server_default="500", nullable=False),
        sa.Column(
            "effective_from_datetime", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column("effective_to_datetime", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "pool_discount_bps BETWEEN 0 AND 9000",
            name="ck_rate_cards_pool_discount",
        ),
        sa.UniqueConstraint(
            "city_code",
            "product",
            "vehicle_category",
            "version",
            name="uq_rate_cards_version",
        ),
        postgresql.ExcludeConstraint(
            ("city_code", "="),
            ("product", "="),
            ("vehicle_category", "="),
            (
                sa.text("tstzrange(effective_from_datetime, effective_to_datetime)"),
                "&&",
            ),
            using="gist",
            name="no_overlap",
        ),
        schema="pricing",
    )
    # Captures a rider's estimated fare and the route/pricing snapshot used.
    op.create_table(
        "fare_quotes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("rider_id", sa.Uuid(), nullable=False),
        sa.Column("city_code", sa.Text(), nullable=False),
        sa.Column(
            "rate_card_id",
            sa.Uuid(),
            sa.ForeignKey("pricing.rate_cards.id"),
            nullable=False,
        ),
        sa.Column(
            "pickup", Geography("POINT", srid=4326, spatial_index=False), nullable=False
        ),
        sa.Column(
            "dropoff",
            Geography("POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("route_distance_m", sa.Integer(), nullable=False),
        sa.Column("route_duration_s", sa.Integer(), nullable=False),
        sa.Column("route_polyline", sa.Text(), nullable=False),
        sa.Column("surge_multiplier", sa.Numeric(4, 2), nullable=False),
        sa.Column("solo_total_minor", sa.BigInteger(), nullable=False),
        sa.Column("pool_total_minor", sa.BigInteger()),
        sa.Column(
            "currency",
            sa.CHAR(3),
            server_default="INR",
            nullable=False,
        ),
        sa.Column("expires_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "surge_multiplier >= 1",
            name="ck_fare_quotes_surge_multiplier",
        ),
        schema="pricing",
    )
    op.create_index(
        "ix_fare_quotes_pickup",
        "fare_quotes",
        ["pickup"],
        schema="pricing",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_fare_quotes_dropoff",
        "fare_quotes",
        ["dropoff"],
        schema="pricing",
        postgresql_using="gist",
    )
    op.create_index(
        "ix_fare_quotes_expires_datetime",
        "fare_quotes",
        ["expires_datetime"],
        schema="pricing",
    )
    # Stores the finalized fare totals and calculation inputs for a ride.
    op.create_table(
        "fares",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ride_id", sa.Uuid(), nullable=False),
        sa.Column("trip_id", sa.Uuid(), nullable=False),
        sa.Column("quote_id", sa.Uuid(), nullable=False),
        sa.Column("algorithm", sa.Text(), nullable=False),
        sa.Column("algorithm_inputs", postgresql.JSONB(), nullable=False),
        sa.Column("subtotal_minor", sa.BigInteger(), nullable=False),
        sa.Column("tax_minor", sa.BigInteger(), nullable=False),
        sa.Column("total_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("ride_id", name="uq_fares_ride_id"),
        sa.CheckConstraint("total_minor >= 0", name="ck_fares_total"),
        sa.CheckConstraint(
            "status IN ('FINALIZED', 'ADJUSTED', 'VOIDED')",
            name="ck_fares_status",
        ),
        schema="pricing",
    )
    # Breaks a fare into ordered, auditable charge and adjustment line items.
    op.create_table(
        "fare_breakdowns",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "fare_id",
            sa.Uuid(),
            sa.ForeignKey("pricing.fares.id"),
            nullable=False,
        ),
        sa.Column("item_type", sa.Text(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("seq", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "item_type IN ('BASE', 'DISTANCE', 'TIME', 'SURGE', 'POOL_DISCOUNT', "
            "'BOOKING_FEE', 'CANCELLATION_FEE', 'WAIT_TIME', 'TAX', 'PROMO', "
            "'ADJUSTMENT', 'ROUNDING')",
            name="ck_fare_breakdowns_item_type",
        ),
        sa.UniqueConstraint("fare_id", "seq", name="uq_fare_breakdowns_fare_seq"),
        schema="pricing",
    )

    # Tracks payment state, provider references, and idempotent payment requests.
    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("fare_id", sa.Uuid(), nullable=False),
        sa.Column("ride_id", sa.Uuid(), nullable=False),
        sa.Column("rider_id", sa.Uuid(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("psp", sa.Text()),
        sa.Column("psp_payment_id", sa.Text()),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("amount_minor >= 0", name="ck_payments_amount"),
        sa.CheckConstraint(
            "method IN ('CARD', 'UPI', 'WALLET', 'CASH')",
            name="ck_payments_method",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'AUTHORIZED', 'CAPTURED', 'FAILED', "
            "'REFUNDED', 'PARTIALLY_REFUNDED')",
            name="ck_payments_status",
        ),
        sa.UniqueConstraint("idempotency_key", name="uq_payments_idempotency_key"),
        sa.UniqueConstraint("psp", "psp_payment_id", name="uq_payments_psp_payment"),
        schema="payments",
    )
    op.create_index(
        "ix_payments_rider_history",
        "payments",
        ["rider_id", sa.text("created_datetime DESC")],
        schema="payments",
    )
    # Records individual authorization, capture, refund, and void attempts.
    op.create_table(
        "payment_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "payment_id",
            sa.Uuid(),
            sa.ForeignKey("payments.payments.id"),
            nullable=False,
        ),
        sa.Column("operation", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_code", sa.Text()),
        sa.Column("request_id", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "operation IN ('AUTHORIZE', 'CAPTURE', 'REFUND', 'VOID')",
            name="ck_payment_attempts_operation",
        ),
        sa.CheckConstraint(
            "status IN ('SUCCEEDED', 'FAILED', 'TIMEOUT')",
            name="ck_payment_attempts_status",
        ),
        schema="payments",
    )
    # Provides an append-only double-entry record of money movements.
    op.create_table(
        "ledger_entries",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            primary_key=True,
        ),
        sa.Column("txn_id", sa.Uuid(), nullable=False),
        sa.Column("account", sa.Text(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("ride_id", sa.Uuid()),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="payments",
    )
    op.create_index(
        "ix_ledger_entries_account_created",
        "ledger_entries",
        ["account", "created_datetime"],
        schema="payments",
    )

    # Persists events transactionally until they are published to the event bus.
    op.create_table(
        "outbox",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            primary_key=True,
        ),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("partition_key", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column(
            "headers",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("published_datetime", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("event_id", name="uq_outbox_event_id"),
        schema="platform",
    )
    op.create_index(
        "ix_outbox_unpublished",
        "outbox",
        ["id"],
        schema="platform",
        postgresql_where=sa.text("published_datetime IS NULL"),
    )
    # Deduplicates events already processed by each consumer group.
    op.create_table(
        "processed_events",
        sa.Column("consumer_group", sa.Text(), primary_key=True),
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column(
            "processed_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="platform",
    )
    # Stores HTTP idempotency keys and their cached response for each user.
    op.create_table(
        "idempotency_keys",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("request_hash", sa.LargeBinary(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("response_code", sa.Integer()),
        sa.Column("response_body", postgresql.JSONB()),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('IN_PROGRESS', 'COMPLETED')",
            name="ck_idempotency_keys_status",
        ),
        schema="platform",
    )
    # Persists delayed jobs such as offer and proposal expiration work.
    op.create_table(
        "scheduled_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("run_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), server_default="PENDING", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        schema="platform",
    )
    op.create_index(
        "ix_scheduled_jobs_pending_run_datetime",
        "scheduled_jobs",
        ["run_datetime"],
        schema="platform",
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    # Audits actor actions and before/after state for operational review.
    op.create_table(
        "audit_log",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            primary_key=True,
        ),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Uuid()),
        sa.Column("before", postgresql.JSONB()),
        sa.Column("after", postgresql.JSONB()),
        sa.Column("ip", postgresql.INET()),
        sa.Column(
            "created_datetime",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="platform",
    )


def downgrade() -> None:
    op.drop_table("audit_log", schema="platform")
    op.drop_index(
        "ix_scheduled_jobs_pending_run_datetime",
        table_name="scheduled_jobs",
        schema="platform",
    )
    op.drop_table("scheduled_jobs", schema="platform")
    op.drop_table("idempotency_keys", schema="platform")
    op.drop_table("processed_events", schema="platform")
    op.drop_index("ix_outbox_unpublished", table_name="outbox", schema="platform")
    op.drop_table("outbox", schema="platform")

    op.drop_index(
        "ix_ledger_entries_account_created",
        table_name="ledger_entries",
        schema="payments",
    )
    op.drop_table("ledger_entries", schema="payments")
    op.drop_table("payment_attempts", schema="payments")
    op.drop_index("ix_payments_rider_history", table_name="payments", schema="payments")
    op.drop_table("payments", schema="payments")

    op.drop_table("fare_breakdowns", schema="pricing")
    op.drop_table("fares", schema="pricing")
    op.drop_index(
        "ix_fare_quotes_expires_datetime", table_name="fare_quotes", schema="pricing"
    )
    op.drop_index("ix_fare_quotes_dropoff", table_name="fare_quotes", schema="pricing")
    op.drop_index("ix_fare_quotes_pickup", table_name="fare_quotes", schema="pricing")
    op.drop_table("fare_quotes", schema="pricing")
    op.drop_table("rate_cards", schema="pricing")

    op.drop_index(
        "ix_driver_location_history_recorded_brin",
        table_name="driver_location_history",
        schema="tracking",
    )
    op.drop_index(
        "ix_driver_location_history_driver_recorded",
        table_name="driver_location_history",
        schema="tracking",
    )
    op.drop_index(
        "ix_driver_location_history_location",
        table_name="driver_location_history",
        schema="tracking",
    )
    op.drop_table("driver_location_history", schema="tracking")
    op.drop_index(
        "ix_driver_locations_available_gist",
        table_name="driver_locations",
        schema="tracking",
    )
    op.drop_index(
        "ix_driver_locations_location", table_name="driver_locations", schema="tracking"
    )
    op.drop_table("driver_locations", schema="tracking")

    op.drop_table("ride_proposal_lock", schema="matching")
    op.drop_table("ride_match_participants", schema="matching")
    op.drop_index(
        "ix_pending_matches_expiry", table_name="ride_matches", schema="matching"
    )
    op.drop_table("ride_matches", schema="matching")

    op.drop_index(
        "ix_trip_segments_onboard_ride_ids", table_name="trip_segments", schema="rides"
    )
    op.drop_index("ix_trip_segments_path", table_name="trip_segments", schema="rides")
    op.drop_table("trip_segments", schema="rides")
    op.drop_index("ix_trip_stops_location", table_name="trip_stops", schema="rides")
    op.drop_table("trip_stops", schema="rides")
    op.drop_index("ix_rides_matching_pickup_gist", table_name="rides", schema="rides")
    op.drop_index("ix_rides_trip", table_name="rides", schema="rides")
    op.drop_index("ix_rides_rider_history", table_name="rides", schema="rides")
    op.drop_index("ix_one_active_ride_per_rider", table_name="rides", schema="rides")
    op.drop_index("ix_rides_dropoff", table_name="rides", schema="rides")
    op.drop_index("ix_rides_pickup", table_name="rides", schema="rides")
    op.drop_table("rides", schema="rides")
    op.execute("DROP VIEW rides.shared_rides")
    op.drop_index("ix_trips_open_pool_route_gist", table_name="trips", schema="rides")
    op.drop_index("ix_one_active_trip_per_driver", table_name="trips", schema="rides")
    op.drop_index("ix_trips_planned_route", table_name="trips", schema="rides")
    op.drop_table("trips", schema="rides")

    op.drop_index(
        "ix_one_active_vehicle_per_driver",
        table_name="vehicles",
        schema="drivers",
    )
    op.drop_table("vehicles", schema="drivers")
    op.drop_index(
        "ix_drivers_city_availability", table_name="drivers", schema="drivers"
    )
    op.drop_table("drivers", schema="drivers")
    VEHICLE_CATEGORY_ENUM.drop(op.get_bind(), checkfirst=True)
    DRIVER_STATUS_ENUM.drop(op.get_bind(), checkfirst=True)

    op.drop_table("riders", schema="identity")
    op.drop_index(
        "ix_refresh_tokens_family", table_name="refresh_tokens", schema="identity"
    )
    op.drop_index(
        "ix_refresh_tokens_active_user",
        table_name="refresh_tokens",
        schema="identity",
    )
    op.drop_table("refresh_tokens", schema="identity")
    op.drop_table("users", schema="identity")
    USER_ROLES_ENUM.drop(op.get_bind(), checkfirst=True)
    RIDE_TYPE_ENUM.drop(op.get_bind(), checkfirst=True)

    for schema in (
        "platform",
        "payments",
        "pricing",
        "tracking",
        "matching",
        "rides",
        "drivers",
        "identity",
    ):
        op.execute(f"DROP SCHEMA {schema}")
