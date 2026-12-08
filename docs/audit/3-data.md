# Audit 3: data side (M4, M5, M6, M6i, M7, M12, ETH, related AVOID)

Read-only. Live namespace `idea-validator` observed 2026-12-08 about 18:30 UTC. Paths are relative to the repo root.
Live KB: 17,424 cards (github 10,540; hackernews 5,138; yc 1,128; stackexchange 618), 32,952 chunks, 148 ingestion runs.

| ID | Verdict | Sev | Evidence / gap |
|----|---------|-----|----------------|
| M4-1 | MET | | 4 sources in live kb.cards; services/scouts/src/scouts/connectors.py |
| M4-2 | MET | | k8s/base/scout-cronjobs.yaml (hn, github, yc); on demand orchestrator validate.py:404 calls scouts /scout. Note: last github Job failed (receiver 503, 128 records lost, backoffLimit 0) |
| M4-3 | MET | | scouts/collect.py:242-249 (rpm pacing), :283-289 (circuit breaker), :357-369 (429 defer). Live hn runs show 504s handled as partial |
| M4-4 | MET | | scouts post only to TOOLS_URL (collect.py:255); netpol |
| M5-1 | MET | | config/sources.yaml connectors; Reddit/Product Hunt optional, absent |
| M5-2 | MET | | tools/policy.py Sources.check (exact host, path, query); public-IP check in PublicHttps._get |
| M5-3 | MET | | tools/state.py Rate, WindowRate; process memory, single replica |
| M5-4 | PARTIAL | Low | "robots.txt respected": enforced in fetch.py allow_robots, but `robots: false` for HN, GitHub, Stack Exchange (config/sources.yaml); only yc checked. Defensible for official APIs; API-I1 says /fetch applies robots.txt |
| M5-5 | MET | | fetch.py Cache(32, 900s); chat.py cache |
| M5-6 | MET | | tools/fetch.py sanitise(); common/injection.py |
| M5-7 | MET | | k8s/base/netpol-platform.yaml default-deny + netpol-tools-egress.yaml; live policies match (only app=tools has ipBlock). No other service has internet egress code in use; LLM_BACKEND=gateway to tools; KB models baked in image, HF_HUB_OFFLINE=1. docs/evidence/netpol-test-20261206.txt |
| M5-8 | MET | | tools/main.py POST /fetch |
| M6-1 | MET | | kb/store.py; /search, /evidence, /cards |
| M6-2 | MET | | pgvector + FTS, RRF, MiniLM rerank, store.py search/rankings; rerank default True. Note: keyword arm returned zero hits for 23 of 24 eval queries (eval/retrieval/results/README.md), so hybrid is mostly vector-only; embeddings use first 480 chars of a chunk, reranker 256 (kb/models.py) |
| M6-3 | MET | | store.py date, source, niche predicates; validators engine.py:135 uses them |
| M6-4 | MET | | chunk ids `card_x#cN`, store.py write_card |
| M6-5 | MET | | /stats store.py; used by jobs/evaluation/drift.py |
| M6-6 | PARTIAL | Med | "Retrieval quality measured on >= 20 hand-written queries": 24 queries, but labels are ChatGPT's (reviewed by Zain, eval/retrieval/README.md), and only 12 queries are scorable (12 zero_relevant in baseline.json). Effective measurement is on 12 |
| M6-7 | MET | | kb/main.py POST /search |
| M6i-1 | MET | | records.py prepare/excerpts, store.py dedupe/embed/index. Runs inside the KB service; jobs/ingestion/ holds only .gitkeep (no own image) |
| M6i-2 | MET | | unique (source, external_id), request_key replay; live 0 duplicate canonical_url |
| M6i-3 | MET | | live 17,424 cards, 4 sources; committed snapshot 1,648 from 3 |
| M6i-4 | PARTIAL | Low | "Records each run in ingestion_runs (added, dropped)": added/dropped in result jsonb, but no source column or field (migrations/v0001_index.py); Guide Fig.1 lists run_id, source, added, dropped |
| M7-1 | MET | | analyst/compute.py KMeans + term names; live 20 niches (names are weak, e.g. "ask / job / work") |
| M7-2 | MET | | compute.py series_for; live 12 monthly points |
| M7-3 | PARTIAL | Med | "Classifies niches rising, flat, saturated": code exists (compute.py trend) but live output is 20/20 "rising" (slopes 0.052-0.344, threshold 0.05). Series counts follow recency-biased collection, so the classification does not discriminate |
| M7-4 | MET | | compute.py gap_groups (live 2,806 gaps); M3 discover.py:183-199 and validators competition.py:68 consume |
| M7 runtime (affects M7-1..4, WF-D2, U2) | PARTIAL | High | analyst/store.py read() returns 503 unless snapshot version == kb version; every ingestion bumps it. Recompute runs every 15 min, takes ~2m53s of a 240s deadline, and fails with "canceling statement due to statement timeout" (20s, store.py Settings/Store). Observed: pod 0/1 Ready, snapshot 205 vs kb 206 since the 18:01 ingest, 4,635 readiness failures in 31h (about 6h). discover.py:200 then fails the Discover run with ANALYST_UNAVAILABLE. D-031 declares the snapshot design, not this outage |
| M12-1 | MET | | critic/api/routes.py /check; called by validate.py:890, discover.py:436, revise.py:226 |
| M12-2 | MET | | common/injection.py applied in tools sanitise, critic /scan, validators engine.py:245, ideation agents.py:133. English regex rules only (declared limit, D-013) |
| M12-3 | PARTIAL | Low | "Input rail on user input": idea, answers, niche wish pass critic /rail/input (validate.py:219, runner.py:341, discover.py:166). Profile free text (skills, interests) goes into ideator prompts without the rail (ideation/services/agents.py:213,238) |
| M12-4 | MET | | critic /policy/approval + validate.py _ask_for_deep_search; child runs skip instead of asking |
| ETH-1 | DRIFT (declared D-029) | Low | "Hacker News (Firebase API)": scouts use hn.algolia.com (connectors.py). YC data comes from yc-oss.github.io, a third-party mirror, not an official YC API; D-029 names it as an anonymous public read |
| ETH-2 | MET | | per-host rpm/rph, User-Agent IdeaValidatorBot (policy.py), cache, retry with delay, 429 defer |
| ETH-3 | MET | | anonymous reads; records.py CONTACT drops items with emails (one live regex hit is a Java annotation, false positive) |
| ETH-4 | MET | | 0 cards without url; VerdictCard.tsx:112-124 links sources (after "Load source links") |
| ETH-5 | MET | | see M12-2 |
| ETH-6 | MET | | data/snapshots/cards-20261129.jsonl.gz (checksum OK), seed job. Note: stale, 1,648 of 17,424 live cards, no stackexchange |
| Guide §5 sources/volumes | MET | | §5 sets no volume; volume rule is M6i-3. Reddit/Product Hunt not used (optional) |
| AVOID-1 (scouts, tools, critic) | MET | | bounded pages, retries, deadlines, budgets |
| AVOID-4 (critic, KB) | MET | | check.py rejects uncited/unknown ids and unmentioned names; code writes reasons |
| AVOID-5 | MET | | no localhost URL in images except self healthchecks; UI calls /api only |
| AVOID-6 | MET | | chunks keep card_id; metrics + CI gate (pr-checks.yml:42-83); see M6-6 caveat |

Outside this scope but seen: DATA-9 KB tables card_sources, niches, niche_stats do not exist (analyst keeps one JSON blob in analyst.snapshot; raw_items stands in for card_sources). Not counted here.
