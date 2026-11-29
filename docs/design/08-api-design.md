# 08 — REST API Design

> Covers prompt section 10.

---

## 1. API conventions (decide once, apply everywhere)

| Convention | Decision | Why |
|---|---|---|
| Versioning | URL prefix `/v1` | Simple, cache-friendly, visible in logs. Header versioning is cleaner in theory but harder to operate. |
| Resource naming | Plural nouns; actions as sub-resources (`/rides/{id}/cancel`) | State transitions are *commands*, not field patches. `PATCH status=CANCELLED` hides business rules. |
| IDs | UUIDv7 strings | No enumeration (IDOR); time-ordered. |
| Money | `{"amount_minor": 28421, "currency": "INR", "display": "₹284.21"}` | Never floats in JSON. |
| Time | RFC 3339 UTC (`2026-11-13T10:15:00Z`) | |
| Coordinates | `{"lat": 17.385, "lng": 78.4867}` | Explicit names. GeoJSON's `[lng, lat]` order is a bug factory in APIs. Use GeoJSON for geometry *outputs* (routes). |
| Pagination | Cursor (keyset): `?limit=20&cursor=<opaque>` → `next_cursor` | Offset pagination is O(offset) and shifts under inserts. |
| Errors | **RFC 9457 Problem Details** (`application/problem+json`) | Standard, machine-readable. |
| Idempotency | `Idempotency-Key` header **required** on all non-idempotent POSTs that create things or move money | Mobile networks retry. |
| Concurrency | `ETag` / `If-Match` on admin updates; internal version checks on aggregates | Lost-update prevention. |
| Async operations | `202 Accepted` + resource URL + WebSocket events | Matching, payments. |
| Auth | `Authorization: Bearer <JWT>`; role checks per route | Doc 14. |
| Rate limit headers | `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`; `429` + `Retry-After` | IETF draft standard. |
| Tracing | Accept/propagate W3C `traceparent`; return `X-Request-Id` | Correlate client reports with traces. |

### Standard error body

```json
{
  "title": "Fare quote has expired",
  "status": 409,
  "message": "Quote 01933c3e-... expired at 2026-11-13T10:18:00Z. Request a new quote.",
  "code": "QUOTE_EXPIRED",
  "errors": []
}
```

### Standard error codes

| HTTP | `code` examples | When |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Malformed input (FastAPI's 422 remapped to 400 + field list, or keep 422; pick one and document it) |
| 401 | `UNAUTHENTICATED`, `TOKEN_EXPIRED` | Missing/invalid JWT |
| 403 | `FORBIDDEN`, `DRIVER_NOT_APPROVED` | Authenticated but not allowed |
| 404 | `RIDE_NOT_FOUND` | Also used for resources the caller doesn't own (don't leak existence) |
| 409 | `QUOTE_EXPIRED`, `ACTIVE_RIDE_EXISTS`, `INVALID_STATE_TRANSITION`, `IDEMPOTENCY_KEY_REUSED`, `VERSION_CONFLICT` | Business-state conflicts |
| 422 | `OUTSIDE_SERVICE_AREA`, `POOL_UNAVAILABLE` | Semantically invalid |
| 429 | `RATE_LIMITED` | |
| 503 | `NO_ROUTING_AVAILABLE`, `DEPENDENCY_UNAVAILABLE` | Degraded dependency (with `Retry-After`) |

---

## 2. Endpoint catalog

### 2.1 Auth and users

| Method | URL | Role | Purpose |
|---|---|---|---|
| POST | `/v1/auth/register` | public | Create account |
| POST | `/v1/auth/login` | public | Get token pair |
| POST | `/v1/auth/refresh` | public (refresh token) | Rotate tokens |
| POST | `/v1/auth/logout` | any | Revoke the current refresh token family |
| POST | `/v1/auth/logout-all` | any | Bump `token_version` |
| GET | `/v1/me` | any | Profile |
| PATCH | `/v1/me` | any | Update profile |

```http
POST /v1/auth/register
Content-Type: application/json

{ "full_name": "Arjun Rao", "email": "arjun@example.com", "phone_e164": "+919876543210",
  "password": "correct horse battery staple", "role": "RIDER" }
```
```http
201 Created
Location: /v1/me
{ "id": "01933c3e-7a2b-7c1e-9f00-1c2d3e4f5a6b", "full_name": "Arjun Rao", "roles": ["RIDER"] }
```
Errors: `400 VALIDATION_ERROR` (weak password), `409 EMAIL_TAKEN` / `PHONE_TAKEN` (consider a
generic message to resist account enumeration), `429`.

```http
POST /v1/auth/login
{ "email": "arjun@example.com", "password": "..." }

200 OK
{ "access_token": "eyJ...", "token_type": "Bearer", "expires_in": 900,
  "refresh_token": "rt_9b2c...opaque", "refresh_expires_in": 2592000 }
```
Errors: `401 INVALID_CREDENTIALS` (same message for unknown user and wrong password), `429`.

### 2.2 Drivers

| Method | URL | Role | Purpose |
|---|---|---|---|
| POST | `/v1/drivers` | DRIVER | Create driver profile (license, city) |
| POST | `/v1/drivers/me/vehicles` | DRIVER | Register vehicle |
| PUT | `/v1/drivers/me/vehicles/{id}/activate` | DRIVER | Set active vehicle |
| POST | `/v1/drivers/me/availability` | DRIVER | Go online/offline |
| POST | `/v1/drivers/me/locations` | DRIVER | Batched location pings |
| GET | `/v1/drivers/me/offers/current` | DRIVER | Fallback poll for the current offer |
| POST | `/v1/drivers/me/offers/{offer_id}/accept` | DRIVER | Accept ride offer |
| POST | `/v1/drivers/me/offers/{offer_id}/decline` | DRIVER | Decline |
| GET | `/v1/drivers/me/trips/current` | DRIVER | Current trip with stop list |
| POST | `/v1/trips/{trip_id}/stops/{stop_id}/arrive` | DRIVER | Arrived at stop |
| POST | `/v1/trips/{trip_id}/stops/{stop_id}/complete` | DRIVER | Pickup done / drop-off done |
| POST | `/v1/trips/{trip_id}/stops/{stop_id}/no-show` | DRIVER | After wait timer |
| GET | `/v1/drivers/me/earnings?from=&to=` | DRIVER | Earnings |

```http
POST /v1/drivers/me/availability
{ "status": "AVAILABLE", "location": { "lat": 17.4401, "lng": 78.3489 } }

200 OK
{ "driver_id": "...", "availability": "AVAILABLE", "since": "2026-11-13T10:00:00Z" }
```
Errors: `403 DRIVER_NOT_APPROVED`, `409 NO_ACTIVE_VEHICLE`, `409 ON_TRIP` (can't go offline mid-trip).

```http
POST /v1/drivers/me/locations
{ "pings": [
    { "lat": 17.4401, "lng": 78.3489, "heading_deg": 92, "speed_mps": 8.4,
      "accuracy_m": 6.0, "recorded_at": "2026-11-13T10:00:04Z" },
    { "lat": 17.4403, "lng": 78.3497, "heading_deg": 90, "speed_mps": 8.9,
      "accuracy_m": 5.0, "recorded_at": "2026-11-13T10:00:08Z" } ] }

202 Accepted
{ "accepted": 2, "rejected": 0 }
```
Errors: `400` (more than 20 pings, coordinates out of range), `409 NOT_ONLINE`, `429`.
High-volume, so this endpoint is served by the **location-ingest** deployment. In a real app,
prefer a persistent WebSocket/MQTT/gRPC stream from the driver app, which saves TLS and header
overhead per ping. REST batching is the simple first step.

```http
POST /v1/trips/{trip_id}/stops/{stop_id}/complete
Idempotency-Key: 6c1f...
{ "location": { "lat": 17.43, "lng": 78.40 }, "odometer_m": 12450 }

200 OK
{ "trip_id": "...", "stop_id": "...", "kind": "DROPOFF", "ride_id": "...",
  "ride_status": "COMPLETED", "next_stop": { "id": "...", "kind": "DROPOFF", "rider_first_name": "Priya", "eta": "..." } }
```
Errors: `409 INVALID_STATE_TRANSITION` (e.g. complete a drop-off before its pickup), `409 STOP_OUT_OF_ORDER`, `403` (not your trip).

### 2.3 Fare estimation

```http
POST /v1/fare-quotes
{ "pickup": { "lat": 17.4401, "lng": 78.3489 },
  "dropoff": { "lat": 17.4126, "lng": 78.4482 },
  "seats": 1 }

200 OK
{ "quote_id": "01933c40-...", "expires_at": "2026-11-13T10:18:00Z",
  "route": { "distance_m": 12040, "duration_s": 1560, "polyline": "y`wjB...", "format": "polyline6" },
  "surge_multiplier": "1.2",
  "options": [
    { "product": "SOLO", "price": { "amount_minor": 44400, "currency": "INR", "display": "₹444" },
      "pickup_eta_s": 240 },
    { "product": "POOL", "price": { "amount_minor": 36700, "currency": "INR", "display": "₹367" },
      "pickup_eta_s": 420, "max_added_duration_s": 480,
      "savings": { "amount_minor": 7700, "currency": "INR", "display": "₹77" } } ] }
```
Errors: `422 OUTSIDE_SERVICE_AREA`, `422 ROUTE_NOT_FOUND`, `503 NO_ROUTING_AVAILABLE`, `429`.
`POOL` is omitted when not offered (dynamic offering, doc 01 §1.7).

### 2.4 Ride requests

| Method | URL | Role | Purpose |
|---|---|---|---|
| POST | `/v1/rides` | RIDER | Request a ride from a quote |
| GET | `/v1/rides/{ride_id}` | RIDER (owner) / ADMIN | Current state |
| POST | `/v1/rides/{ride_id}/cancel` | RIDER (owner) | Cancel |
| GET | `/v1/rides/active` | RIDER | Current active ride, if any |
| POST | `/v1/rides/{ride_id}/rating` | RIDER | Rate the driver |
| GET | `/v1/rides/{ride_id}/receipt` | RIDER | Fare breakdown |

```http
POST /v1/rides
Idempotency-Key: 2f0e4b6a-1b0c-4a9e-9f3d-6e8b7c5d4a21
{ "quote_id": "01933c40-...", "product": "POOL", "seats": 1, "payment_method_id": "pm_01..." }

202 Accepted
Location: /v1/rides/01933c41-...
{ "ride_id": "01933c41-...", "status": "MATCHING", "product": "POOL",
  "price": { "amount_minor": 36700, "currency": "INR", "display": "₹367" },
  "events_url": "wss://api.rideshare.dev/v1/ws?ride_id=01933c41-..." }
```
Errors: `409 QUOTE_EXPIRED`, `409 ACTIVE_RIDE_EXISTS`, `409 IDEMPOTENCY_KEY_REUSED` (same key,
different body), `422 POOL_UNAVAILABLE`, `402 PAYMENT_METHOD_DECLINED` (pre-authorization failed).

```http
GET /v1/rides/01933c41-...

200 OK
{ "ride_id": "...", "status": "DRIVER_ASSIGNED", "product": "POOL",
  "pickup": {...}, "dropoff": {...},
  "driver": { "first_name": "Ravi", "rating": 4.87, "phone_masked": "+91 80 4000 1234" },
  "vehicle": { "make": "Maruti", "model": "Dzire", "color": "White", "plate": "TS09 AB 1234" },
  "trip": { "id": "...", "mode": "POOL",
            "co_riders": [ { "first_name": "Priya", "pickup_order": 2, "dropoff_order": 3 } ],
            "your_pickup_eta": "2026-11-13T10:22:00Z", "your_dropoff_eta": "2026-11-13T10:51:00Z" },
  "price": {...}, "updated_at": "..." }
```

```http
POST /v1/rides/{ride_id}/cancel
{ "reason": "CHANGED_MIND" }

200 OK
{ "ride_id": "...", "status": "CANCELLED",
  "cancellation_fee": { "amount_minor": 5000, "currency": "INR", "display": "₹50" } }
```
Errors: `409 INVALID_STATE_TRANSITION` (already completed).

### 2.5 Ride sharing (proposal mode)

| Method | URL | Role |
|---|---|---|
| GET | `/v1/rides/{ride_id}/share-proposals/current` | RIDER (participant) |
| POST | `/v1/share-proposals/{proposal_id}/accept` | RIDER (participant) |
| POST | `/v1/share-proposals/{proposal_id}/decline` | RIDER (participant) |

```http
GET /v1/rides/01933c41-.../share-proposals/current

200 OK
{ "proposal_id": "01933c42-...", "status": "PENDING", "expires_at": "2026-11-13T10:16:20Z",
  "co_rider": { "first_name": "James", "rating": 4.9 },
  "savings": { "amount_minor": 9500, "currency": "INR", "display": "₹95" },
  "new_price": { "amount_minor": 31300, "currency": "INR", "display": "₹313" },
  "added_duration_s": 240,
  "message": "Ride with James and save ₹95" }
```
```http
POST /v1/share-proposals/01933c42-.../accept
Idempotency-Key: ...

200 OK
{ "proposal_id": "...", "your_response": "ACCEPTED", "status": "PENDING",
  "waiting_for": 1 }
```
Errors: `404` (not a participant), `409 PROPOSAL_EXPIRED`, `409 PROPOSAL_RESOLVED`.

### 2.6 Live tracking (WebSocket)

`GET /v1/ws` (upgrade) with `Sec-WebSocket-Protocol: bearer.<jwt>` or a short-lived
ticket: `POST /v1/ws-tickets` → `{ticket}` → `wss://.../v1/ws?ticket=...`.
**Prefer tickets**: browsers can't set auth headers on WebSockets, and JWTs in query strings
end up in access logs.

Server → client messages:

```json
{ "type": "driver.location", "ride_id": "...", "lat": 17.43, "lng": 78.39, "heading_deg": 88, "eta_s": 180, "seq": 1043 }
{ "type": "ride.status",     "ride_id": "...", "status": "DRIVER_ARRIVED", "at": "..." }
{ "type": "trip.stops_changed", "trip_id": "...", "your_dropoff_eta": "...", "reason": "POOL_PICKUP_ADDED" }
{ "type": "share.proposal",  "proposal_id": "...", "expires_at": "..." }
{ "type": "driver.offer",    "offer_id": "...", "expires_at": "...", "pickup": {...}, "est_earnings": {...} }
```

`seq` lets the client drop out-of-order messages. On reconnect the client calls
`GET /v1/rides/{id}` to resync. **Events are hints; REST is the source of truth.** That rule
makes WebSocket delivery best-effort, which simplifies the gateway enormously.

### 2.7 Trip history and payments

```http
GET /v1/me/rides?limit=20&cursor=eyJyZXF1ZXN0ZWRfYXQiOi...

200 OK
{ "items": [ { "ride_id": "...", "requested_at": "...", "product": "POOL", "status": "COMPLETED",
               "pickup_label": "Hitech City", "dropoff_label": "Banjara Hills",
               "total": { "amount_minor": 36700, "currency": "INR", "display": "₹367" } } ],
  "next_cursor": "eyJyZXF1ZXN0ZWRfYXQiOi..." }
```

| Method | URL | Purpose |
|---|---|---|
| GET | `/v1/me/payments?limit=&cursor=` | Payment history |
| GET | `/v1/payments/{payment_id}` | Payment detail |
| POST | `/v1/me/payment-methods` | Add a method (tokenized by the PSP SDK; the raw card never touches us) |
| POST | `/v1/webhooks/psp` | PSP callbacks (HMAC-verified, idempotent by PSP event id) |

### 2.8 Admin

| Method | URL | Purpose |
|---|---|---|
| GET | `/v1/admin/users?query=&role=&status=` | Search users |
| POST | `/v1/admin/users/{id}/suspend` | Suspend (audited) |
| POST | `/v1/admin/drivers/{id}/approve` | Approve driver |
| GET | `/v1/admin/rides?status=&city=&from=&to=` | Monitor rides |
| GET | `/v1/admin/rides/{id}/timeline` | Full event timeline (from outbox/audit) |
| POST | `/v1/admin/rides/{id}/refunds` | Refund (Idempotency-Key, audited) |
| GET | `/v1/admin/analytics/summary?city=&from=&to=` | KPIs: rides, match rate, avg detour, cancellation rate, GMV |
| GET/POST | `/v1/admin/rate-cards` | Versioned rate cards |
| GET/PUT | `/v1/admin/feature-flags/{key}` | Flags (with `If-Match`) |

```http
GET /v1/admin/analytics/summary?city=HYD&from=2026-11-01&to=2026-11-13

200 OK
{ "city": "HYD", "rides_completed": 18234, "pool_share": 0.31, "pool_match_rate": 0.64,
  "avg_pool_added_duration_s": 262, "rider_cancel_rate": 0.071,
  "gmv": { "amount_minor": 612345600, "currency": "INR" },
  "p95_match_latency_ms": 1430 }
```

Analytics queries hit the **read replica** or a precomputed rollup table, never the primary.

### 2.9 Health and ops

| URL | Purpose |
|---|---|
| `GET /healthz/live` | Process is up (no dependency checks; used by the liveness probe) |
| `GET /healthz/ready` | Can serve traffic (DB pool, Redis reachable; used by the readiness probe) |
| `GET /metrics` | Prometheus (internal port only, not exposed through Ingress) |

**Liveness must not check dependencies.** If Postgres blips and liveness fails, Kubernetes
restarts *every* pod at once and turns a 5-second DB hiccup into a full outage.

---

## 3. OpenAPI

FastAPI generates OpenAPI from Pydantic models. Make it *good*:

```python
class Money(BaseModel):
    model_config = ConfigDict(frozen=True, json_schema_extra={
        "examples": [{"amount_minor": 36700, "currency": "INR", "display": "₹367"}]})
    amount_minor: int = Field(ge=0, description="Amount in minor units (paise).")
    currency: Literal["INR"] = "INR"
    display: str

@router.post(
    "/v1/rides",
    status_code=202,
    response_model=RideAccepted,
    responses={
        409: {"model": Problem, "description": "QUOTE_EXPIRED | ACTIVE_RIDE_EXISTS | IDEMPOTENCY_KEY_REUSED"},
        422: {"model": Problem, "description": "POOL_UNAVAILABLE"},
    },
    operation_id="createRide",
    tags=["rides"],
)
async def create_ride(body: CreateRide, idempotency_key: Annotated[str, Header(alias="Idempotency-Key")], ...): ...
```

Exported spec (excerpt):

```yaml
openapi: 3.1.0
info: { title: RideShare API, version: 1.0.0 }
servers: [ { url: https://api.rideshare.dev } ]
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer, bearerFormat: JWT }
  parameters:
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      schema: { type: string, minLength: 16, maxLength: 64 }
  schemas:
    LatLng:
      type: object
      required: [lat, lng]
      properties:
        lat: { type: number, minimum: -90, maximum: 90 }
        lng: { type: number, minimum: -180, maximum: 180 }
    Money:
      type: object
      required: [amount_minor, currency, display]
      properties:
        amount_minor: { type: integer, minimum: 0 }
        currency: { type: string, enum: [INR] }
        display: { type: string }
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
        request_id: { type: string }
    CreateRide:
      type: object
      required: [quote_id, product, payment_method_id]
      properties:
        quote_id: { type: string, format: uuid }
        product: { type: string, enum: [SOLO, POOL] }
        seats: { type: integer, minimum: 1, maximum: 2, default: 1 }
        payment_method_id: { type: string }
    RideAccepted:
      type: object
      required: [ride_id, status, product, price]
      properties:
        ride_id: { type: string, format: uuid }
        status: { type: string, enum: [MATCHING] }
        product: { type: string, enum: [SOLO, POOL] }
        price: { $ref: '#/components/schemas/Money' }
        events_url: { type: string, format: uri }
paths:
  /v1/rides:
    post:
      operationId: createRide
      tags: [rides]
      security: [ { bearerAuth: [] } ]
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/CreateRide' } } }
      responses:
        '202':
          description: Ride accepted for matching
          headers: { Location: { schema: { type: string } } }
          content: { application/json: { schema: { $ref: '#/components/schemas/RideAccepted' } } }
        '409': { description: Conflict, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { description: Unprocessable, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
```

**Contract discipline:** export `openapi.json` to `contracts/openapi/` in CI and fail the PR on
**breaking changes** using `oasdiff breaking`. Run **Schemathesis** against the running app to
fuzz every endpoint from the spec (doc 15).
