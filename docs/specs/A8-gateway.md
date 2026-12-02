# A8 Gateway

| Field | Value |
|---|---|
| Owner | Ahmad |
| Branch | `feat/a8-gateway` |
| Base | A7 PR #41 head `21dec01a83e919eed51f7162c90383ca2d9d8d9c` |
| Requirements | M1-2..5/7/8, API-P1..8, AO-6 gateway route, K8S-6 |

## Scope and plan

The existing `/api` ingress and UI runtime address stay the browser entry point. Gateway owns public request validation, authentication, JWT issuance, distributed request limits, event delivery and public route mapping. Implement the public routes against the existing shared contracts, exercise them against the A7 and M3 applications and real stores, then package and render the A8 deployment. The A1 fixture remains opt-in.

A8 depends on the unmerged Profile routes and storage in A7. The A1 Profile on `main` cannot create or verify users, persist student profiles or serve production history and comparison. A7's live Calico check is a prerequisite to claiming the combined cluster S4 result. Local A8 implementation and runtime tests can use disposable stores.

## Interfaces and acceptance

| Requirement | Implementation and verification |
|---|---|
| M1-2/7 | UI resolves the existing runtime `/api` address. A1 smoke exercises it through the UI proxy. The A8 overlay has only UI and Gateway ingress backends. |
| M1-3, API-P1/2 | Profile verifies Argon2id credentials. Gateway signs issuer- and audience-bound HS256 JWTs that expire after at most 60 minutes. It derives trusted peer identity from the verified UUID subject. Real-store tests exercise register, duplicates, invalid credentials, profile versioning, forged headers, corrupt and expired JWTs, and two users. |
| M1-4 | Redis fixed windows share state across Gateway replicas. Limits are 60 authenticated requests per user, 10 run starts per user, and 20 auth attempts per client IP in 60 seconds. Rejection supplies 429 and `Retry-After`. Redis failure yields 503 before dispatch. Real Redis and the simulated outage test cover these outcomes. |
| M1-5, API-P3/5/6 | Validate and Discover return 202 through the actual Orchestrator. Typed answer and approval routes preserve 202 and 409. Challenge and what-if exercise the real runner, including an applied second idea version. An existing Validate idea ID must identify an owned idea and the supplied title/text must match a stored version. |
| API-P4 | An owned run status check precedes every SSE connection. Redis stream IDs are SSE IDs, and reconnect starts strictly after `Last-Event-ID`. The integration suite covers replay, blocking delivery of a new event, terminal closure, bad cursors and cross-owner denial. |
| API-P7/8, AO-6 | Profile supplies scoped idea history, latest/per-version verdicts and comparison scores. Gateway proxies AgentOps summary and exposes authenticated public Prometheus metrics. Local tests exercise response shapes and owner isolation. |
| K8S-6 | The A8 overlay references existing JWT and Redis Secrets, uses a rolling Gateway deployment, disables proxy buffering and configures an `autoscaling/v2` Gateway HPA targeting 70% CPU (one to four replicas). Strict manifest validation is local. Live HPA and Ingress checks require the cluster. |

### A9 handoff

The browser uses the existing runtime API base. Send the login token in the `Authorization: Bearer` header, including for SSE. A fetch-based SSE client can carry that header and persist the latest event ID across reconnects. History and versions use the exported `IdeaWithVerdict` and `IdeaVersionWithVerdict` schemas. Use `ProfileUpdate` to omit server-managed identity and version fields.

### Cluster acceptance pending

Apply the A8 overlay on the dedicated Calico host after verifying A7's migration, dependency access and Profile restart. Enable TLS on the ingress and configure trusted proxy source CIDRs for client IP attribution. Verify public registration and a signed Validate run through ingress, timed SSE delivery and reconnect, foreign-run denial, the absence of internal Profile routes on ingress, and HPA metrics and replica changes under load. This workspace has no Kubernetes context or Minikube profile.

A9 may resolve public source links through
`GET /api/ideas/{id}/versions/{version}/evidence`. Gateway first loads the
owned stored verdict and resolves only its cited IDs through KB. A missing
or foreign verdict returns 404. The response uses the existing common
`EvidenceResponse` shape. This read path uses `KB_URL` when needed and has
no effect on Gateway readiness.
