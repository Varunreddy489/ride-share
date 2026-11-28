# 20 — Deployment Plan (in-repo, Istio mTLS) and Decisions on Open Questions

Supersedes the Kubernetes/CI sections of docs 11 and 12 where they conflict.

---

## 1. Findings from the reference repos

| Repo | What it does | What we reuse |
|---|---|---|
| `derms-pte` | Env provisioning. `envs/<env>/<module>-values.yaml`, one ArgoCD `Application` per module (`*-manifests/`), GitHub Actions per module, `terraform/` + Ansible for RKE2 clusters. | The **pattern**: values per env, ArgoCD multi-source app, workflow_dispatch with an environment input. |
| `mo/deployment` | Helm chart for one product. `templates/istio/` has `PeerAuthentication` (STRICT), `DestinationRule` (`ISTIO_MUTUAL`) and `AuthorizationPolicy` keyed on service-account principals. DB access goes through Istio too (`database.istioInjection`). | The **mTLS design**, copied almost verbatim. |

mTLS here is **Istio sidecar mTLS**, not app-level certificates. The app code does not
handle certs. The mesh does, and identity is the Kubernetes ServiceAccount
(`cluster.local/ns/<ns>/sa/<sa>`).

---

## 2. Deployment layout: no separate repo

Everything lives in `ride-share/deploy/`. `derms-pte` is a reference and a possible
cluster provider. We do not add ride-share to it.

```
ride-share/
├── deploy/
│   ├── helm-chart/
│   │   ├── Chart.yaml
│   │   ├── values.yaml                 # env-independent defaults
│   │   └── templates/
│   │       ├── api/ worker/ location-ingest/ tracking-ws/   # Deployment, Service, ServiceAccount, HPA, PDB
│   │       ├── migrate-job.yaml                              # Alembic as a pre-sync hook
│   │       ├── istio/
│   │       │   ├── peer-authentication.yaml   # STRICT
│   │       │   ├── destination-rules.yaml     # ISTIO_MUTUAL for *.ride-share.svc and for postgres/redis/kafka
│   │       │   ├── authorization-policy.yaml  # per-caller SA principals (see §3)
│   │       │   └── gateway-virtualservice.yaml
│   │       └── secrets/                       # ExternalSecret refs, no secret values
│   ├── envs/
│   │   ├── dev/    ride-share-values.yaml
│   │   ├── qa/     ride-share-values.yaml
│   │   └── prod/   ride-share-values.yaml     # replicas, resources, replica count, currency list
│   ├── argocd/
│   │   └── ride-share-app.yaml                # Application, see §4
│   ├── data/                                  # CloudNativePG Cluster, Redis, Strimzi Kafka CRs (see §5)
│   └── kind/                                  # local kind + Istio, for learning
└── .github/workflows/
    ├── pr.yml            # lint, unit, import-linter, helm lint + kubeconform
    └── deploy.yml        # workflow_dispatch(environment) → build image → bump tag in envs/<env>
```

This replaces the "separate deployments repo" idea in docs 11 and 12. The cost is that
app and deploy changes share one history. That is fine for a learning project, and a PR can
change code and config together.

---

## 3. mTLS plan (based on `mo/deployment`)

1. Namespaces `ride-share` and `ride-share-data` get `istio-injection=enabled`.
2. `PeerAuthentication` is `STRICT` in both namespaces. Plaintext is rejected.
3. Each workload has its **own ServiceAccount** (`api`, `matching-worker`, `location-ingest`,
   `tracking-ws`, `outbox-relay`). Without that, AuthorizationPolicy can't tell callers apart.
4. A namespace-wide `DestinationRule` with `ISTIO_MUTUAL`, as in `destination-rules.yaml`.
5. Default-deny `AuthorizationPolicy`, then allow-lists using principals. Mirror
   `markets-orchestration-internal-to-database`:

   | Target | Allowed callers (SA) | Port |
   |---|---|---|
   | Postgres primary (`cluster-name: ride-pg`) | api, matching-worker, outbox-relay | 5432 |
   | Postgres replicas | api (read-only) | 5432 |
   | Redis | api, location-ingest, matching-worker, tracking-ws | 6379 |
   | Kafka | outbox-relay, location-ingest, matching-worker, consumers | 9092 |
   | OSRM | api, matching-worker | 5000 |

6. Edge: Istio ingress gateway terminates external TLS. JWT validation uses
   `RequestAuthentication` + `AuthorizationPolicy`, as in the MO chart's `request-authentication.yaml`.
7. Caveats to learn about: Istio-injected Postgres/Kafka pods need `holdApplicationUntilProxyStarts`,
   and migration Jobs need the sidecar to exit (`quitquitquit`). `mo/deployment/.../migrate.yaml` shows how it is handled there.

**Prerequisite:** a cluster with Istio. Two options:
- (a) A `kind` cluster plus `istioctl install` for local learning (`deploy/kind/`).
- (b) A namespace on an existing RKE2 cluster provisioned by `derms-pte/terraform`. Istio, ArgoCD and
  the CNPG operator already exist there. Check with the platform owners before using shared clusters.

---

## 4. ArgoCD (same repo for chart and values)

`derms-pte` uses a multi-source Application: chart from Artifactory, values from the git repo.
For ride-share both come from one repo, so no Artifactory is needed:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: ride-share-<env>, namespace: argocd }
spec:
  project: default
  destination: { server: https://kubernetes.default.svc, namespace: ride-share }
  sources:
    - repoURL: https://github.com/<you>/ride-share.git
      targetRevision: main
      path: deploy/helm-chart
      helm:
        valueFiles: [ $values/deploy/envs/<env>/ride-share-values.yaml ]
    - repoURL: https://github.com/<you>/ride-share.git
      targetRevision: main
      ref: values
  syncPolicy:
    automated: { prune: false, selfHeal: true }
```

`deploy.yml` builds the image, pushes it, commits the new `image.tag` to
`deploy/envs/<env>/ride-share-values.yaml`, and ArgoCD syncs it. That is the same
"workflow picks env, git holds desired state" approach as `derms-pte`.

---

## 5. Postgres primary + read replicas (req 15)

Use **CloudNativePG**: 1 primary + 2 streaming replicas. It provides `-rw` and `-ro`
Services and automatic failover.

- Config: `DATABASE_URL` (the `-rw` service) and `DATABASE_READ_URL` (the `-ro` service).
- Code: a repository-level `get_read_session()` for read-only endpoints (quote history, trip
  history, wallet statement). Writes, and any read that must see your own write, use the primary.
- **Replication lag is the lesson.** After a ride is created, an immediate `GET /rides/{id}`
  on a replica can return 404. Handle it with read-your-writes: route to the primary for N seconds
  after a write, or compare LSNs. Do **not** read the wallet balance or the ledger from replicas
  when deciding whether a payment is allowed.
- Test it by adding artificial lag (`recovery_min_apply_delay`) and watching the app misbehave.
- Postgres is "primary/replica". "Master/slave" is the older term.

---

## 6. Answers to your questions

### 6.1 Requirements (doc 01)

| # | Decision |
|---|---|
| Async booking / fare split | Matches the design: a rider books alone and gets the solo fare quote. If a co-passenger is merged later, the fare engine re-allocates by shared segments (doc 07, `trip_segments`). Your 10,000 → 7,000 + 4,000 example works only if the total is **less than** the solo total (a pool discount). Ledger-wise, the rider is charged the solo price up front, and the **difference is refunded** when the merge happens. Decide whether the platform or the drivers absorb the discount. Driver pay stays time+distance (req 3). |
| 1. Google Maps or OSM? | **Use OSRM on OSM data.** Matching makes hundreds of ETA calls per request. Google Distance Matrix is billed per element, and its terms restrict caching and storing results (you cache H3-cell durations, doc 05). OSRM is free, self-hosted and fits the Kubernetes learning goal. Google is the better choice for traffic-aware ETAs and geocoding in a real product. Put routing behind a `RoutingClient` interface so a `GoogleRoutingClient` can be added for comparison. **Delhi→Chennai is ~2,200 km, which is a big OSM extract.** Preprocessing all of India (Geofabrik) needs ~16 GB RAM for OSRM-MLD. Start with a Hyderabad/Telangana extract. |
| 4. 4 seats | Default `vehicles.seat_capacity = 4`, so 3 rider seats. Confirm the driver seat is excluded. |
| 6. No cancellation | Remove cancellation states and refund paths from doc 02's state machine. A "no driver found" expiry still has to release the payment hold. |
| 10. Multi-currency | Already in the schema (`bigint` minor units + `char(3)`). Add `pricing.exchange_rates` and keep one currency per wallet account. **Make an explicit FX conversion a ledger transaction** instead of silently converting. Currency exponents differ (JPY=0, KWD=3), so store them in a `currencies` table. |
| 11. Wallet + ledger | Use double-entry (`payments.ledger_entries`). Accounts: `rider_wallet:<id>`, `driver_earnings:<id>`, `platform_revenue`, `platform_clearing`, `external_psp`. Top-up debits `external_psp` and credits the rider wallet. Fare capture moves rider wallet → clearing. Settlement splits clearing → driver earnings and platform revenue. Rules: append-only, one transaction's entries sum to zero per currency, balance = derived (with a cached `balance` row for speed, locked with `SELECT ... FOR UPDATE`), and idempotency keys on every top-up and charge. |
| 12. Ratings | Driver score is a Bayesian average of rider ratings (prior mean 4.5, weight ~20 trips), with recent trips weighted more. Use it as a matching tie-break, and suspend drivers below a threshold. |
| 14. Notifications | After the lifecycle works. The outbox + Kafka design means it is just one more consumer, so nothing needs redesigning. |
| 15. Replicas | See §5. |

### 6.2 Doc 04 — database

**"Why is there no schema?"** There are two causes:
1. The SQL in doc 04 **does** use Postgres schemas (`identity.`, `drivers.`, `rides.`, `pricing.`,
   `payments.`, `tracking.`, `platform.`). The ER diagram (section 2) is mermaid and shows bare table
   names with a reduced column list, so it reads as schema-less. Fix: label the entities
   `identity_users`, `tracking_driver_locations`, etc., or group them by module in the diagram.
2. For the five tables you listed, the SQL exists but the ER diagram is incomplete:
   `DRIVER_LOCATIONS` (§3.6, in `tracking`), `DRIVER_LOCATION_HISTORY` (§3.6, in `tracking`, day-partitioned),
   `REFRESH_TOKENS` (§3.1, in `identity`), `PAYMENT_ATTEMPTS` (§3.8, in `payments`),
   `RATE_CARDS` (§3.7, in `pricing`). Add them to the ER diagram.

If you meant "there is no schema *migration*", the Alembic setup in `src/alembic` doesn't yet
create these schemas. The first migration needs `CREATE SCHEMA ...; CREATE EXTENSION postgis, citext, btree_gist;`
and the `search_path`/`version_table_schema` config.

**"Why does users have no name?"** It does: `identity.users.full_name text NOT NULL`. The ER diagram
omits it. Fix the diagram. One real design issue: a name belongs to the person, but riders and drivers
may want different display names. Keep `full_name` on `users` and add `display_name` only if needed.

**"What are `trip_segments` for?"** Each row is one realized leg between two consecutive stops
(distance, duration, **which riders were on board**). It is the **input to the fare split**.
Example: driver picks up A, then B, drops A, drops B. That gives three legs: A alone, A+B together,
B alone. Each leg's cost is divided among the riders on board. That is how A and B get a fair
split (doc 07), and why the fare can be **reproduced and audited** later without re-running the routing engine.
It is also the basis for driver pay (time + distance of all segments, including the empty
leg to the first pickup, which `from_stop_id = NULL` models).

**Surge later:** already prepared. `fare_quotes.surge_multiplier numeric(4,2) >= 1` is stored per quote,
so adding surge is a pricing-service change and not a schema change. To make it cleaner: add
`pricing.surge_zones(h3_r8, multiplier, valid_until)` fed from demand/supply counts per H3 res-8 cell,
default multiplier 1.0 until then. Driver pay must **not** apply the surge unless you decide it should.

### 6.3 Doc 06 — how to use H3

Install `h3` (v4 API: `latlng_to_cell`, `grid_disk`). It is pure index math and needs no database.
Three uses, in order of when you need them:

1. **Candidate lookup (Phase 1).** On every driver location update, compute
   `cell = h3.latlng_to_cell(lat, lng, 8)` and keep `dict[cell] → set[driver_id/trip_id]` in Redis
   (`SADD h3:8:<cell> trip_id`; move the member when the cell changes). For a pickup, fetch
   `grid_disk(pickup_cell, k)` cells (k=2–3 ≈ 1–2 km), union the sets, and only then run the
   exact PostGIS/OSRM checks. This is the "μs filter before ms filter" step.
2. **Sharding key.** Kafka partition key = `h3.cell_to_parent(cell, 5)`, so all requests in one
   region reach one matcher. Rides near a region boundary need the neighbor region's pool too
   (query `grid_disk` at res 5 and read, but not own, the neighbor).
3. **Surge/ETA cache keys.** `(from_cell_r9, to_cell_r9, hour_bucket) → duration` in Redis.

For **long-distance rides (Delhi→Chennai)** a single pickup cell is not enough. Index the **route
corridor**: take the route polyline, run `h3.grid_path_cells` or sample points every ~5 km, and
store the set of res-6/7 cells it crosses with `SADD`. A Hyderabad→Chennai request then finds
Delhi→Chennai trips by checking whether its pickup cell, or a neighbor, is in a trip's corridor set and
whether the drop-off cell comes after it in sequence. Then confirm with the detour bound (doc 06)
using OSRM. This is the main change needed for intercity pooling, and the docs currently
assume intra-city.

---

## 7. Implementation order

1. Fix doc 04 ER diagram, add the schema-creating migration (§6.2).
2. `deploy/kind/` with Istio, then `deploy/helm-chart` for the API only, with mTLS STRICT on.
3. CNPG cluster with replicas, and `DATABASE_READ_URL` plumbing (§5).
4. ArgoCD Application + `deploy.yml` (§4).
5. Workers, Redis, Kafka, and the AuthorizationPolicy allow-list per §3.
6. Application phases from doc 19 (wallet/ledger first, since it is the most self-contained learning target).
