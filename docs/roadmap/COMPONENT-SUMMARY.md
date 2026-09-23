# Component & technology summary

The "why" companion to `docs/roadmap/BACKLOG.md`'s Installation index (the
*where*) and `docs/setup/README.md`'s Build order (the *how*, step by
step). This table is neither — it's the one place that says, for every
piece built so far, why that technology and what problem it's solving,
in the order things actually got built/depended on each other. Not
random order, and not the order the user's question happened to list
them in.

| # | Category | Technology | Status | Why this / what it solves | Doc |
|---|---|---|---|---|---|
| 1 | IaC (Ansible) | Host-bootstrap playbook (idempotent) | Built, live — first-time-install paths still unverified until item 41's rebuild test | Automates repeatable host bootstrap (SSH key, facts) instead of manual per-machine setup — the resume story is "reproducible infra," not "I clicked through it once." | [`01-network-lab-environment.md`](../setup/01-network-lab-environment.md) §2 |
| 2 | Lab environment | Containerlab, Nokia SR Linux (2-node) | Built, live | Gives every downstream component a real, disposable network device to point at — telemetry, config-push, and diagnosis are all proven against actual SR OS/CLI, not a mock. | [`01-network-lab-environment.md`](../setup/01-network-lab-environment.md) §3–4 |
| 3 | Kubernetes | k3s + Cilium, BGP-peered to the lab underlay, real workloads | Built, live | The explicit cloud-native depth gap the plan calls out — and it's genuinely network-integrated (BGP-peered to the lab) rather than a Kubernetes cluster sitting off on its own. | [`01-network-lab-environment.md`](../setup/01-network-lab-environment.md) §6–7 |
| 4 | Telemetry collection | gNMI / gRPC (`gnmic`) | Built, live | gNMI is the modern streaming-telemetry standard over legacy SNMP polling — this is the "gNMI telemetry" half of NetMind's flagship design. | [`02-telemetry-collector.md`](../setup/02-telemetry-collector.md) |
| 5 | Metrics store | Prometheus | Built, live | Industry-standard time-series store for the scraped telemetry — gives anomaly detection a real historical baseline to compute against, not just point-in-time reads. | [`03-metrics-store.md`](../setup/03-metrics-store.md) |
| 6 | Dashboards | Grafana | Built, live | Makes the telemetry actually visible and human-verifiable — the "personal site / web design" instinct applied to real operational data instead of a demo. | [`04-dashboards.md`](../setup/04-dashboards.md) |
| 7 | Anomaly detection | Rolling z-score baseline; deployed via Helm/CI onto k3s (item 44) | Built, live | The core "AI-augmented" detection layer — an explainable statistical baseline first, before an LLM sits on top of it, so a flagged anomaly is never a black box. | [`05-anomaly-detection.md`](../setup/05-anomaly-detection.md) |
| 8 | Retrieval | Chroma (vector store) | Built, live | Grounds the LLM's diagnosis in this repo's own docs (RAG) instead of letting it guess a fix — deliberate for a tool where a wrong answer has real consequences. | [`06-retrieval-index.md`](../setup/06-retrieval-index.md) |
| 9 | AI / diagnosis | Local LLM via Ollama (Llama 3.1 8B), with a Groq/Gemini provider abstraction | Built, live | The natural-language layer of the flagship project — local-first by default (no API cost/dependency), with a swappable provider so it isn't locked to one vendor. | [`07-diagnosis-assistant.md`](../setup/07-diagnosis-assistant.md) |
| 10 | Configuration push (proposal) | NETCONF, JSON-RPC | Built, live — both protocols proven | Turns a diagnosis into a structured config-change proposal in both of SR Linux's real management protocols — this is what makes it network *management*, not just monitoring. | [`08-remediation-proposal.md`](../setup/08-remediation-proposal.md) |
| 11 | Security gate | Human approval (default-deny), append-only audit log | Built, live | No AI-generated change reaches a real device unattended — the safety boundary that makes an autonomous-sounding pipeline defensible in an actual ops context. | [`09-security-gate.md`](../setup/09-security-gate.md) |
| 12 | Config-push executor | Applies approved changes, verifies against real device state | Built, live — both protocols proven | Closes the loop — an approved proposal is applied and then independently re-checked against the device's real state, never just trusted because the RPC replied "ok." | [`10-config-push-executor.md`](../setup/10-config-push-executor.md) |
| 13 | K8s/Cilium security hardening | Trivy/kube-bench finding-to-fix loop against the live cluster | Built, live | The "Kubernetes security hardening as an ethical-hacking side project" piece — real scanner findings against a real workload, fixed and re-scanned, not a checklist copied from a blog. | [`01-network-lab-environment.md`](../setup/01-network-lab-environment.md) §8 |
| 14 | CI/CD + Helm | GitHub Actions (self-hosted runner) → ghcr.io → Helm → k3s, for the anomaly detector | Built, live | Moves the anomaly detector from a manually-run script to a deployed, versioned workload — the difference between "a script I run" and "a service I operate." | [`11-ci-cd-and-helm.md`](../setup/11-ci-cd-and-helm.md) |
| 15 | AWS networking | Terraform on LocalStack — VPC, subnets, routing, security groups | Built, live | Closes the public-cloud-networking gap separately from the on-prem/lab side, proving the Terraform/VPC design skill without an AWS bill. | [`12-aws-networking.md`](../setup/12-aws-networking.md) |
| 16 | Kafka buffer | Deliberately deferred, no second consumer yet | Deferred | A buffering/streaming layer only pays for itself once a second real consumer of the same telemetry stream exists — today there's exactly one (Prometheus), so direct scrape stays simpler and equally correct. | none — `BACKLOG.md` item 1 |

---

Build/dependency order, not random: #1–3 are the substrate (all three
live inside `01-network-lab-environment.md`, built first); #4–12 is the
detect → diagnose → propose → approve → execute pipeline, each doc
built on the one before it; #13–15 are later additions layered on top
once the core pipeline was proven; #16 was never built, by design.
