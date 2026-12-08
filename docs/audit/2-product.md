# Product audit (U, WF, M1, M2, M3, M8, DATA, API, AVOID)

Static read of code/config plus kubectl get/logs. Tests and builds not run: MET means wired on the code path.

Counts: MET 74, PARTIAL 7, NOT MET 0, DRIFT 2, UNVERIFIABLE 0 (total 83)

| ID | Verdict | Severity | Evidence | Requirement / note |
|---|---|---|---|---|
| U1 | MET |  | services/gateway/src/gateway/api/routes.py:178-230; services/profile/src/profile_service/services.py (save_profile bumps version); services/orchestrator/src/orchestrator/services/validate.py:119-134; services/ui/src/Profile.tsx |  |
| U2 | PARTIAL | Med | services/orchestrator/src/orchestrator/services/discover.py:179-221,605-636; services/analyst/src/analyst/main.py matching() | 'A ranked list of ideas is returned, each with a verdict and a short reason.' Wired end to end, but 'in general' yields no niche (so no ideas) unless profile skills/interests share a word with niche terms. Live at audit time: analyst pod 0/1, no ready endpoint (readiness 503, recompute jobs hit statement timeout), so Discover would fail. |
| U3 | MET |  | services/gateway/src/gateway/events.py; services/orchestrator/src/orchestrator/services/run.py emit/tool_event; services/ui/src/Workflows.tsx (agent, spend, event feed) |  |
| U4 | PARTIAL | Med | services/orchestrator/src/orchestrator/services/validate.py:321-374,654-669; services/critic/src/critic/services/policy.py; config/budgets.yaml; orchestrator/settings.py deep_search_pages=15; docs/testing/uat-2026-12-08.md:50 | 'The system states the cost and waits before going over budget.' Code and UI panel exist, but shipped values (15 pages, $0.0075 vs 20 pages/$0.10 left, cap 30/$0.05) auto-approve the search. UAT: panel never appeared in any run. Reachable only when the run budget is nearly spent. Discover children never ask (validate.py:347, declared D-018). |
| U5 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:782-817 (asks only if M11 label differs between answers); Workflows.tsx clarify form | declared B-008 |
| U6 | MET |  | services/ui/src/VerdictCard.tsx; services/gateway/src/gateway/api/routes.py cited_evidence |  |
| U7 | MET |  | services/orchestrator/src/orchestrator/services/revise.py proposals()/apply(); VerdictCard.tsx 'What would make this GO?' |  |
| U8 | MET |  | services/orchestrator/src/orchestrator/services/revise.py challenge()/_check(); VerdictCard.tsx Challenge button |  |
| U9 | MET |  | services/ui/src/History.tsx; services/gateway/src/gateway/api/routes.py history/versions/compare; profile services.compare |  |
| U10 | MET |  | libs/common/src/common/contracts/core.py Verdict validator (missing required); VerdictCard.tsx 'Missing evidence' |  |
| WF-D1 | MET |  | services/gateway/src/gateway/api/routes.py discover; services/orchestrator/src/orchestrator/services/discover.py:153-176 |  |
| WF-D2 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:179-221 | declared D-031 (lexical profile match). See U2 for live analyst state. |
| WF-D3 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:231-269; services/ideation/src/ideation/services/agents.py:219-269 |  |
| WF-D4 | DRIFT | Med | agents.py:285-339 produces complaints/missing_features; services/orchestrator/src/orchestrator/services/discover.py:287-297 keeps only their evidence ids | 'Gap Analyst adds complaints and missing features (from the KB).' The claim texts are discarded: they never reach the idea, the Ideator, the Skeptic or the student. Only extra evidence ids survive, as Skeptic input. |
| WF-D5 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:387-417 |  |
| WF-D6 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:420-450 | code filters also drop ideas without the Critic (hours objection cites no evidence), declared D-018 |
| WF-D7 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:453-472; state_machine.py MAX_ROUNDS=3 |  |
| WF-D8 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:489-602 (child Validate runs, same state machine) | children skip clarify questions and approval, declared D-018 |
| WF-D9 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:608-636; results.py ranked/reason_line |  |
| WF-V1 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:193-244,782-831 |  |
| WF-V2 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:301-424 | deep search: see U4; also triggered from SCORING (declared D-036) |
| WF-V3 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:598-641 asyncio.gather | model calls serialised inside M9 (declared D-010) |
| WF-V4 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:444-449; services/validators/src/validators/services/features.py | declared B-006: features computed inside scorers |
| WF-V5 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:739-750,913 |  |
| WF-V6 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:858-907 |  |
| WF-V7 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:934-980 |  |
| WF-V8 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:1015-1055; run.py sync_spend |  |
| WF-V9 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:739-750 (verdict only from M11) |  |
| M1-1 | PARTIAL | Med | services/ui/src/App.tsx, Workflows.tsx (forms only) | 'UI: chat, live progress, verdict card, approval prompt, history.' No chat interface anywhere; input is forms. Stored conversations are never shown. All other listed parts exist. |
| M1-2 | MET |  | services/ui/start.sh writes /config.js at runtime; main.tsx | only a same-origin path prefix is configurable; upstream gateway:8000 is fixed in nginx.conf |
| M1-3 | MET |  | services/gateway/src/gateway/session.py; api/routes.py register/login/signed_in |  |
| M1-4 | MET |  | services/gateway/src/gateway/session.py limit(); api/routes.py signed_in/auth_attempt | note: FORWARDED_ALLOW_IPS empty on live cluster, so the 20/min auth limit is likely shared by all clients behind ingress |
| M1-5 | MET |  | libs/common/src/common/contracts/gateway.py; api/routes.py path/query patterns |  |
| M1-6 | MET |  | services/ui/tests/components.test.tsx (5 tests), api.test.ts | not run in this audit |
| M1-7 | MET |  | k8s/base/ingress.yaml; k8s/base/netpol-platform.yaml; services/ui/src/api.ts same-origin only |  |
| M1-8 | MET |  | services/gateway/src/gateway/api/routes.py |  |
| M2-1 | MET |  | services/profile/src/profile_service/migrations/versions/v0001_app.py | column shape: see DATA-9 |
| M2-2 | MET |  | profile_service/cache.py (verdict TTL); orchestrator repositories/memo.py + validate.py:255-281 (retrieval memo, 24h TTL) | retrieval is cached by M3 in Validate only; common retrieval_key is unused |
| M2-3 | MET |  | profile_service/migrate.py, migrations/; k8s/overlays/a7/profile.yaml initContainer |  |
| M2-4 | MET |  | libs/common/src/common/cache_keys.py verdict_key; validate.py:119-134 | extra key parts declared D-001 |
| M2-5 | MET |  | validate.py:163-214 (trace cache_hit, event); cache.py counter; VerdictCard.tsx 'Cached verdict' |  |
| M2-6 | PARTIAL | Med | profile_service/services.py register/verify/save_profile/create_idea/create_run etc. run raw SQL; repositories.py holds only part | 'Layered backend (routes -> services -> repositories).' Service layer contains most of the SQL, so the repository layer is not a real boundary. |
| M3-1 | MET |  | services/orchestrator/src/orchestrator/services/state_machine.py transition tables; runner.py _steps; services/orchestrator/tests/unit/ |  |
| M3-2 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:622-627 |  |
| M3-3 | MET |  | services/orchestrator/src/orchestrator/services/downstream.py PEERS timeouts/retries; validate.py:503-548 |  |
| M3-4 | PARTIAL | Low | services/orchestrator/src/orchestrator/services/run.py spend_steps raises BudgetStoppedError; validate.py:660-666 | 'Stop at budget and ask the user.' Stops at budget, but asks only for the deep search; every other overrun ends BUDGET_STOPPED without asking, and the ask is practically never triggered with default budgets (U4). |
| M3-5 | MET |  | services/orchestrator/src/orchestrator/services/validate.py:452-468 memo keys; runner.py apply_answers pops only affected scorers |  |
| M3-6 | MET |  | services/orchestrator/src/orchestrator/services/run.py decision/call; runner.py step decisions |  |
| M8-1 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:231-472; agents.py | weak spot: Gap Analyst text unused (WF-D4) |
| M8-2 | MET |  | services/orchestrator/src/orchestrator/services/state_machine.py MAX_ROUNDS; contracts/agents.py IdeateRequest round<=3 |  |
| M8-3 | MET |  | agents.py:251-266; discover.py:361-371; GeneratedIdea gap_evidence_ids min_length=1 |  |
| M8-4 | MET |  | services/orchestrator/src/orchestrator/services/discover.py:453-461 |  |
| M8-5 | PARTIAL | Med | services/orchestrator/src/orchestrator/services/discover.py:314-337,340-354; orchestrator/settings.py duplicate_similarity=0.9; libs/common/src/common/idea_rules.py:30-32,54-56 | 'No renamed copies of existing products; ideas respect the student's hours.' Copy check needs cosine >= 0.9 AND every word of the card's customer field in the idea. The UAT-11 near-duplicate scored 0.69-0.76, so a reworded copy will pass. Hours check is a keyword-band heuristic (present). |
| DATA-1 | MET |  | libs/common: core.py IdeaCard: all 13 fields |  |
| DATA-2 | MET |  | libs/common: core.py StudentProfile: all 8 fields + version |  |
| DATA-3 | MET |  | libs/common: core.py EvidenceItem: all 6 fields |  |
| DATA-4 | MET |  | libs/common: core.py DimensionScore: all 8 fields (score nullable for abstain) |  |
| DATA-5 | MET |  | libs/common: core.py Verdict: all fields incl. gates, weights, thresholds, sensitivity, versions + missing/gate_details/flips |  |
| DATA-6 | MET |  | libs/common: core.py TraceRecord: all 17 fields + prompt_version, reply |  |
| DATA-7 | MET |  | libs/common: contracts/agents.py FineTuneExample |  |
| DATA-8 | MET |  | libs/common: rubrics/*.yaml: six files, anchors 0-5, example per level; contracts/agents.py Rubric |  |
| DATA-9 | DRIFT | Med | profile v0001_app.py (jsonb bodies); services/kb/src/kb/migrations/versions/v0001_index.py; services/analyst/src/analyst/store.py:87 | Minimum tables/columns: no dimension_scores table; profiles/ideas/verdicts/approvals columns live in JSONB; no card_sources, niches, niche_stats tables (raw_items + analyst.snapshot JSON); ingestion_runs lacks source/added/dropped columns; chunks has no date. App side declared D-032, analyst snapshot D-031; KB table differences not declared. traces_index and Redis TTL fine. |
| API-P1 | MET |  | services/gateway/src/gateway/api/routes.py /api/auth/register, /login |  |
| API-P2 | MET |  | services/gateway/src/gateway/api/routes.py GET/PUT /api/profile |  |
| API-P3 | MET |  | services/gateway/src/gateway/api/routes.py /api/discover, /api/validate |  |
| API-P4 | MET |  | services/gateway/src/gateway/api/routes.py /api/runs/{id}, /events (SSE) |  |
| API-P5 | MET |  | services/gateway/src/gateway/api/routes.py /answer, /approve |  |
| API-P6 | MET |  | services/gateway/src/gateway/api/routes.py /challenge, /whatif |  |
| API-P7 | MET |  | services/gateway/src/gateway/api/routes.py /api/ideas, /versions, /compare |  |
| API-P8 | MET |  | services/gateway/src/gateway/api/routes.py /api/metrics (bearer required) |  |
| API-I1 | MET |  | services/tools/src/tools/main.py:73 |  |
| API-I2 | MET |  | services/kb/src/kb/main.py:64 |  |
| API-I3 | MET |  | services/scorer/src/scorer/api/routes.py:13 |  |
| API-I4 | MET |  | services/verdict/src/verdict/api/routes.py:26,31 (config from ConfigMap) |  |
| API-I5 | MET |  | services/critic/src/critic/api/routes.py:37 |  |
| API-I6 | MET |  | services/agentops/src/agentops/api/routes.py:64,78 |  |
| API-I7 | MET |  | libs/common/src/common/service.py:207-213; services/ui/nginx.conf |  |
| AVOID-1 | MET |  | MAX_ROUNDS=3, MAX_SCORER_RETRIES=2, config/budgets.yaml, run.py spend_steps |  |
| AVOID-2 | MET |  | cache_keys.py verdict_key |  |
| AVOID-3 | MET |  | validate.py:739-750; agents.py schemas have no verdict field |  |
| AVOID-4 | MET |  | contracts DimensionScore validator; validate.py:551-595; DuplicateCandidate needs card_id |  |
| AVOID-5 | MET |  | ui/src/api.ts same-origin only |  |
| AVOID-7 | PARTIAL | Med | see M8-5 | 'Ideas that are renamed copies of existing products, or that ignore the student's hours.' Copy filter threshold too strict to catch rewordings. |

## Outside the ID list

- High: README.md quick start applies k8s/overlays/dev, which includes component dev/a1 setting GATEWAY_DEMO_MODE=true and PROFILE_DEMO_MODE=true. The demo gateway (gateway/fixture.py) serves only health, validate, run read and approve: no login, profile, discover, history, challenge or what-if. The real product needs overlays a7-a10 with locally built images (docs/setup.md). Anyone following the README cannot reach U1, U2, U7-U9. The live cluster runs non-demo mode.
- Med (live state): analyst deployment 0/1 at audit time.
