# A7 Profile, Session and Cache

## Specification

A0/A1 and the existing Z7/Z8 clients on main are the dependencies. A7 owns the internal M2 interfaces and persistence. A8 owns trusted Gateway identity, JWT, public routing and SSE.

| Scope | Acceptance |
|---|---|
| M2-1/3/6, DATA-2/9 | Scoped repeatable Alembic upgrade, relational ownership, real PostgreSQL through M3, restart and failed write evidence |
| U1/U9 | Versioned profiles, ordered idea history, latest stored verdict comparison, missing/foreign records return 404 |
| M2-2/4/5 | Actual M3 key and Redis hit/miss/expiry, isolated owner keys, caller degradation rules, cache metric and no false hit |
| S4 preparation | Existing caller and A1 fixture continue to work. Scoped Compose, strict Kubernetes validation and separate cluster status |

## Plan

1. Implement migrations and repository ownership primitives.
2. Implement typed routes, transactional operations and Redis. Retain the explicit A1 fixture.
3. Exercise the actual M3 client against disposable stores, then package and record evidence.

## Implementation and acceptance

| Requirement | Implementation | Evidence |
|---|---|---|
| M2-1, DATA-2/9 | `profile_0001` provisions the app tables and scoped Alembic ledger. SQL keys enforce idea/version, run/parent, approval and verdict ownership. Checkpoints and score lists use their existing JSON contract shapes. | `test_real_m3_peer_restart_ownership_and_cache`, `test_concurrent_versions_and_cross_parent_rollback`, `test_initial_version_failure_rolls_back_idea_and_retry`. The integration fixture also runs the KB and Ops migrations and checks their ledgers and a sentinel row after two Profile upgrades. |
| M2-3 | Compose waits for the migration container; the Kubernetes A7 overlay runs it as an init container. Readiness checks that the expected revision and Redis are available. | Disposable Compose migration, `test_postgres_outage_returns_shared_error_and_unready`, and strict manifest validation. |
| M2-6, D-016 | Internal FastAPI routes use the shared error envelope, Profile service rules, and PostgreSQL transactions. Owned routes require the trusted `X-User-Id`; mismatched owners and missing records return 404. Anonymous internal credential operations store and verify Argon2id hashes. | Integration tests through the actual M3 Profile client with two owners, idempotent retries, stale checkpoint rejection, and transaction rollback. |
| U1, U9, API-P7 | An edited profile increments its server-managed version. History lists owned ideas newest first with ascending versions. Compare uses the latest verdict on each idea and returns all dimensions. | `test_real_m3_peer_restart_ownership_and_cache` and `test_validate_workflow_uses_real_cache_and_profile_version`. Public authentication and routes are A8 work. |
| M2-2/4/5 | M3 generates the documented digest. Profile isolates Redis storage by verified owner, uses a seven-day TTL, emits hit/miss/unavailable counters, and returns 503 when Redis is unavailable. M3 emits the verdict cache-hit event and keeps running through outages. | `test_validate_workflow_uses_real_cache_and_profile_version`, the real-client TTL and rubric-version assertions, `test_redis_outage_fails_readiness_and_never_returns_hit`, common key tests for every dimension, and M3 `test_cache.py` for degradation and outage behavior. The UI badge belongs to A9. |
| S4 preparation | Normal Compose starts the real Profile service; the A1 smoke override skips migrations and enables the fixture. The A7 Kubernetes overlay keeps Profile internal and permits data-store traffic through the existing backend policies. | A1 UI-proxy smoke, Compose integration, and static manifest checks. Calico and public S4 checks remain pending. |

### A8 handoff

- Call `POST /internal/users` and `POST /internal/users/verify` from Gateway. Registration returns an opaque UUID and normalized email, with duplicate email returning 409. Invalid credentials return 401. Gateway owns token issuance, rate limiting and the public response.
- Derive the trusted identity from the authenticated Gateway session. Forward it as `X-User-Id` on Profile and Orchestrator calls. Profile and idea requests with body user IDs must match this identity. Keep Profile off public Ingress.
- Use `GET/PUT /internal/profiles/{user_id}`, `GET /internal/ideas` (also `/internal/history`), `GET /internal/ideas/{id}/versions` and `GET /internal/compare?a=…&b=…`. A compare member without a verdict returns 404. Profile PUT accepts an `Idempotency-Key` for retries.
- Run checkpoints remain private to M3. The history response uses the existing `Idea` shape and comparisons use `CompareResponse`. No shared contract schema changed.

### Runtime evidence

- **Real Compose.** The disposable `idea-validator-a7-recovery` project started PostgreSQL 16 with pgvector and authenticated Redis 7. The migration container exited 0 and Profile reached readiness on port 8002. The HTTP integration suite restarts the Profile container twice while retaining its data stores. It checks checkpoint, conversation, approval and verdict persistence, stale-state rejection, ownership, rollback, cache TTL and outage behavior. A full Validate cycle writes a real verdict cache entry, emits a cache-hit event on repeat, and misses after a saved profile change.
- **A1 fixture.** `A1_SMOKE_IMAGE_TAG=a7-recovery scripts/smoke_a1.sh` passed in project `idea-validator-a1-b7284e5fcf`. The UI proxy accepted the run (202), returned owned status (200) and rejected foreign status (404). M3 finished with a schema-validated, six-dimension `INSUFFICIENT_EVIDENCE` verdict and successful `input_rail`, `search_kb` and `final_verdict` traces. The Profile image contained the final source layered on the recovered dependency image because the local fresh build timed out reaching PyPI. The hosted workflow builds from the tracked Dockerfiles.
- **Kubernetes static.** The dev, seed and A7 overlays passed strict schema validation for 121 resources. The A7 Profile remains a backend ClusterIP. Existing policy selectors match Profile and allow TCP 5432 to PostgreSQL and TCP 6379 to Redis. Public Ingress has no Profile backend.
- **Calico runtime pending.** This workspace has no Kubernetes context or Minikube profile. On the dedicated Calico host, load the A7 image as described in setup and apply the A7 overlay. Verify the `deployment/profile` rollout and `db-migrate` init exit status, then request `http://profile:8000/ready` from the Orchestrator pod. From a frontend pod, confirm DNS succeeds but the Profile TCP connection is denied. Confirm `/internal/ideas` is unavailable via public Ingress. Repeat the owned checkpoint read and Redis hit after a Profile rollout restart. A8 owns the subsequent public S4 workflow.
