# A10 delivery hardening

| Field | Value |
|---|---|
| Branch | `feat/a10-delivery-hardening` |
| Base | A9 PR #43 at `1d396b4251f3cf88d56911e8984480133de05ed5` |
| Requirements | M14-1–5, JEN-1–4, K8S-1–12, DOCK-4 |
| Review | Separate draft |

## Dependencies and scope

A10 delivers the real A9 UI, the A8 Gateway, and the A7 Profile initialize-and-serve path. The release renderer inherits `k8s/overlays/a9` through the A10 overlay and retags source workloads throughout Deployments, init containers and CronJobs. External store, llama.cpp and model artifact pins retain their own lifecycle. GitHub reported `main` as protected. The integration token received HTTP 403 for the full branch protection settings, so individual enforcement settings were outside this verification.

Z10 PR #23 is outside the A9 stack. Nightly evaluation requires its Job and image source, resolved human labels, a real approved baseline, and an evaluator compatible with A7. The reviewed Z10 branch still passes synthetic `u_eval_…` identities to Profile. Before a live run, Z10 needs to create or verify disposable A7 accounts, persist their profiles and use their server-issued identities. A10 leaves label decisions and evaluator ownership with Z10.

## Pipeline and acceptance

| Area | Implementation |
|---|---|
| JEN-1/4 and DOCK-4 | Main-only Jenkins release, SCM polling every two minutes and a nightly timer. Build all tracked images at SHA, scan with the pinned Trivy revision, and publish only after the scans pass. Use a short-lived Docker credential directory. GitHub separately builds and scans every source image. |
| JEN-2 and K8S-8 | Dedicated context and namespace guard, candidate integrity check, TLS Secret check and server dry-run before mutation. Capture the inventory, wait for rollouts and model import, and run same-origin TLS smoke before recording the accepted SHA. A failure attempts explicit Deployment undo and restoration of saved object definitions. A failed restoration invalidates the release marker. PVCs, namespace and model import Job are retained. Database schema changes require their own compatibility strategy. |
| JEN-1 nightly | Reject missing inputs and fake baselines before cluster writes. Verify the checkout matches the accepted release. Launch a unique Z10 Job with the accepted app ConfigMap and the real baseline. Archive its report and distinguish metric regression (1) from prerequisites or infrastructure failure (2). The timer does not publish or deploy. |
| K8S-1–7/9/11–12 | A10 preserves the inherited workload security, persistent stores, network policies, probes, resources, scheduled ingestion, HPA and AgentOps. A10 adds TLS Ingress wiring and zero-unavailable Profile rolling updates. Requests and limits retain their prior values pending `kubectl top` on the dedicated cluster. |
| K8S-8/10 and evidence | Guarded live driver records Tools allow and non-Tools deny, frontend-to-Profile deny and Orchestrator readiness, Gateway bad-image pull and undo, real CPU-backed HPA scale-up, and per-container resource measurements. |

## Observed local results

- `.venv/bin/python -m unittest discover -s ci/delivery/tests -v` passed all 16 delivery tests. These exercise release integrity, destination and dry-run guards, rollback and PVC preservation, stopped publication on critical scan failure, and nightly preflight and regression exit codes.
- `docker build --network=host -f ci/jenkins/Dockerfile -t idea-validator-jenkins:a10-verify .` built successfully. Jenkins 2.580.3 ran the actual Jenkinsfile in an isolated local controller without a Docker socket, GHCR credentials or kubeconfig. Builds #1 and #2 returned SUCCESS and intentional FAILURE, respectively. The failing run skipped GHCR publication and deploy/smoke. Both ran the 16 tests and rendered the source release. The temporary worker's disk monitor was disabled for the rehearsals because the executor had less than its default free-space threshold.
- `scripts/push_images.sh --dry-run` produced 14 source-image tags.
- `python -m ci.delivery.release render` rendered the intended release. Strict validation passed for 304 overlay resources and 61 resources in the candidate artifact. Ruff, mypy, Compose configuration, registry (17 entries) and contract export passed.
- `python -m ci.delivery.nightly` on the checked-out stack returned exit 2 and named four absent paths, `k8s/base/eval-job.yaml`, `jobs/evaluation/Dockerfile`, `eval/labelled/resolved.csv` and `eval/results/baseline.json`. The run made no cluster requests.

## Pending live checks

This executor still has two CPUs, no kubeconfig current context, and less than 1 GiB free before the Jenkins rehearsal. The prior disposable Calico attempt exhausted Docker storage. There was no new Minikube attempt.

The live acceptance sequence is authenticated GHCR publication, a server dry-run and real release, Profile init and storage/restart proof, a trusted TLS Ingress smoke, a Gateway rollout with the deliberately unavailable image followed by undo, Tools/KB and frontend policy enforcement, HPA CPU metrics and added ready replicas under bounded load, and `kubectl top pods --containers` paired with observed request/limit measurements. A full nightly run also depends on the Z10 inputs and identity handoff above. Jenkins local rehearsals, manifest validation and hosted CI provide independent evidence.
