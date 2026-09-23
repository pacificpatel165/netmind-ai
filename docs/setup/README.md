# Setup docs — start here

Canonical entry point for standing up NetMind AI from a bare machine.
If this is your first time cloning this repo, start at **01** and work
down in order — each doc assumes every one before it is already done,
same convention `01-network-lab-environment.md` itself uses internally.

## Before any of this

You need a fresh Windows laptop with WSL2, and the repo cloned. That's
covered by **01**'s own sections 0 (Prerequisites) and 1 (Repository) —
don't do it separately, just start there.

## Build order

| # | Doc | What it stands up | Depends on |
|---|---|---|---|
| 1 | [`01-network-lab-environment.md`](01-network-lab-environment.md) | WSL2 + Containerlab distro, this repo, Ansible, Docker Engine, the Nokia SR Linux lab, gnmic, k3s, Cilium (CNI + BGP) — the substrate everything else runs on | Nothing — this is the actual starting point |
| 2 | [`02-telemetry-collector.md`](02-telemetry-collector.md) | `gnmic` streaming interface telemetry off the lab | 1 |
| 3 | [`03-metrics-store.md`](03-metrics-store.md) | Prometheus, scraping #2's output | 2 |
| 4 | [`04-dashboards.md`](04-dashboards.md) | Grafana on top of Prometheus | 3 |
| 5 | [`05-anomaly-detection.md`](05-anomaly-detection.md) | Rolling z-score baseline anomaly detector | 3 |
| 6 | [`06-retrieval-index.md`](06-retrieval-index.md) | Chroma vector store, seeded from this repo's own docs | 1 (independent of #2–#5) |
| 7 | [`07-diagnosis-assistant.md`](07-diagnosis-assistant.md) | Ollama (local LLM) + retrieval-grounded diagnosis assistant | 3, 6 |
| 8 | [`08-remediation-proposal.md`](08-remediation-proposal.md) | Turns a diagnosis into a concrete NETCONF/JSON-RPC config-change proposal | 7 |
| 9 | [`09-security-gate.md`](09-security-gate.md) | Human approval gate + append-only audit log every proposal passes through | 8 |
| 10 | [`10-config-push-executor.md`](10-config-push-executor.md) | Applies an *approved* change to the real device, verifies against live state | 9 |
| 11 | [`11-ci-cd-and-helm.md`](11-ci-cd-and-helm.md) | Helm + self-hosted GitHub Actions runner — moves the anomaly detector off containerlab onto the real k3s cluster via CI | 1 (k3s/Cilium), 5 |

Components #2–#6 branch off #1 directly and can be done in any order
relative to each other; #7 needs both #3 (metrics) and #6 (retrieval)
in place; #8→9→10 is a strict chain (each one's input is the previous
one's output); #11 is a later, optional deployment-path upgrade for
#5, not required to have the core pipeline working end to end.

## Not part of NetMind itself

| Doc | What it stands up | Depends on |
|---|---|---|
| [`12-aws-networking.md`](12-aws-networking.md) | LocalStack + Terraform — a 2-tier AWS VPC, run against a simulated AWS API, not the SR Linix lab | 1 (Docker CE only) |

A separate exercise (`BACKLOG.md` item 29) closing the public-cloud-networking resume gap — unrelated to the detect→diagnose→propose→approve→execute pipeline above, included here because it shares this repo, this WSL2 distro, and the same setup-doc convention.

## After all 11

- **One-table overview — every component, why it's that technology, one link each, in build order**: [`../roadmap/COMPONENT-SUMMARY.md`](../roadmap/COMPONENT-SUMMARY.md). Start here if you just want the whole picture without reading 12 docs.
- **Consolidated test steps** (all components, one place): `docs/testing/TESTING.md`. Automated tests: `scripts/run-all-tests.sh`.
- **Why each decision was made**, not just how: each doc points to its own component's `README.md` (`telemetry/`, `metrics/`, `grafana/`, `intelligence/<component>/`) and the relevant `PROGRESS_LOG.md` entries.
- **The full exit criterion for the whole pipeline**: a real anomaly on the lab traced through detect → diagnose → propose → approve → execute → audit log, both write-back protocols (NETCONF and JSON-RPC) — see `docs/journal/2026-09-phase2-ai-layer-security-gate.md`.

## If something breaks

Each doc's own **Troubleshooting notes** subsections cover known,
previously-hit issues — check the relevant component's doc first
rather than guessing. Doc **01** in particular is written per-tool
(Ansible, Docker Engine, Containerlab, gnmic, Kubernetes, Cilium), each
with its own Setup/Configuration/Test/Troubleshooting Notes/Teardown —
if you're stuck early in the build order, that's almost always where
the answer is.
