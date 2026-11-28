import enum


class UserRole(enum.StrEnum):
    USER = "USER"
    DRIVER = "DRIVER"
    ADMIN = "ADMIN"


class DriverAvailability(enum.StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class RideType(enum.StrEnum):
    SOLO_RIDE = "SOLO_RIDE"
    POOL_RIDE = "POOL_RIDE"


class VehicleCategory(enum.StrEnum):
    HATCHBACK = "HATCHBACK"
    SEDAN = "SEDAN"
    SUV = "SUV"


class StopType(enum.StrEnum):
    PICKUP = "PICKUP"
    DROPOFF = "DROPOFF"


class UserStatus(enum.StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DELETED = "DELETED"


class DriverApprovalStatus(enum.StrEnum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SUSPENDED = "SUSPENDED"
    REJECTED = "REJECTED"


class TripStatus(enum.StrEnum):
    DISPATCHING = "DISPATCHING"
    EN_ROUTE = "EN_ROUTE"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class RideStatus(enum.StrEnum):
    REQUESTED = "REQUESTED"
    MATCHING = "MATCHING"
    PROPOSED = "PROPOSED"
    DRIVER_OFFERED = "DRIVER_OFFERED"
    DRIVER_ASSIGNED = "DRIVER_ASSIGNED"
    DRIVER_ARRIVED = "DRIVER_ARRIVED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"
    NO_DRIVERS = "NO_DRIVERS"


class CancellationActor(enum.StrEnum):
    RIDER = "RIDER"
    DRIVER = "DRIVER"
    SYSTEM = "SYSTEM"
    ADMIN = "ADMIN"


class StopStatus(enum.StrEnum):
    PLANNED = "PLANNED"
    ARRIVED = "ARRIVED"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"


class MatchStatus(enum.StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"
    EXPIRED = "EXPIRED"
    SUPERSEDED = "SUPERSEDED"


class MatchResponse(enum.StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"


class MatchAlgorithm(enum.StrEnum):
    INSERTION_V1 = "insertion_v1"
    INSERTION_V2 = "insertion_v2"


class LocationAvailability(enum.StrEnum):
    AVAILABLE = "AVAILABLE"
    ON_TRIP = "ON_TRIP"


class FareStatus(enum.StrEnum):
    FINALIZED = "FINALIZED"
    ADJUSTED = "ADJUSTED"
    VOIDED = "VOIDED"


class FareAlgorithm(enum.StrEnum):
    UPFRONT_V1 = "upfront_v1"
    SEGMENT_SHAPLEY_V1 = "segment_shapley_v1"


class FareItemType(enum.StrEnum):
    BASE = "BASE"
    DISTANCE = "DISTANCE"
    TIME = "TIME"
    SURGE = "SURGE"
    POOL_DISCOUNT = "POOL_DISCOUNT"
    BOOKING_FEE = "BOOKING_FEE"
    CANCELLATION_FEE = "CANCELLATION_FEE"
    WAIT_TIME = "WAIT_TIME"
    TAX = "TAX"
    PROMO = "PROMO"
    ADJUSTMENT = "ADJUSTMENT"
    ROUNDING = "ROUNDING"


class PaymentMethod(enum.StrEnum):
    CARD = "CARD"
    UPI = "UPI"
    WALLET = "WALLET"
    CASH = "CASH"


class PaymentStatus(enum.StrEnum):
    PENDING = "PENDING"
    AUTHORIZED = "AUTHORIZED"
    CAPTURED = "CAPTURED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"


class PaymentOperation(enum.StrEnum):
    AUTHORIZE = "AUTHORIZE"
    CAPTURE = "CAPTURE"
    REFUND = "REFUND"
    VOID = "VOID"


class PaymentAttemptStatus(enum.StrEnum):
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"


class IdempotencyStatus(enum.StrEnum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class EventType(enum.StrEnum):
    RIDE_REQUESTED = "RIDE_REQUESTED"
    RIDE_MATCHED = "RIDE_MATCHED"
    RIDE_ACCEPTED = "RIDE_ACCEPTED"
    RIDE_STARTED = "RIDE_STARTED"
    RIDE_COMPLETED = "RIDE_COMPLETED"
    DRIVER_LOCATION_UPDATED = "DRIVER_LOCATION_UPDATED"
    FARE_CALCULATED = "FARE_CALCULATED"
    PAYMENT_COMPLETED = "PAYMENT_COMPLETED"
    NOTIFICATION_CREATED = "NOTIFICATION_CREATED"
    MATCH_PROPOSED = "MATCH_PROPOSED"


class JobType(enum.StrEnum):
    EXPIRE_DRIVER_OFFER = "EXPIRE_DRIVER_OFFER"
    EXPIRE_MATCH_PROPOSAL = "EXPIRE_MATCH_PROPOSAL"


class JobStatus(enum.StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
