# Component #5 setup: anomaly detection

Step-by-step "how" per this folder's convention. For the *why* —
rolling z-score baseline before any real model, statistics computed by
Prometheus rather than reimplemented in Python — see
`intelligence/anomaly-detection/README.md` and `PROGRESS_LOG.md`
entries dated 2026-09-10, 2026-09-13.

Prerequisite: components #1–4 (lab, telemetry, metrics, dashboards) are
deployed and verified — this component queries Prometheus, which needs
real data flowing first.

**⚠️ This component does not deploy through containerlab** — it runs
on the real k3s cluster via Helm/CI. Doc 11 (`11-ci-cd-and-helm.md`)
covers the Helm/self-hosted-runner setup this needs first; do that
before §1 below.

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Lab, telemetry, metrics, dashboards (#1–4) up | `docker ps` shows `srl1`/`srl2`/`gnmic`/`prometheus`/`grafana` all `Up` | See docs 01–04, or `bash scripts/lab-up.sh` |
| k3s + Helm + self-hosted runner set up (needed for §1's CI path) | `kubectl get nodes` shows `Ready`; `helm version` succeeds | See `11-ci-cd-and-helm.md` |

---

## 1. The real deployment path: push to `main`, CI handles the rest

Once doc 11's Helm + self-hosted-runner setup is done, any push
touching `intelligence/anomaly-detection/**` or
`charts/anomaly-detector/**` on `main` triggers
`.github/workflows/anomaly-detector-ci.yml` automatically: runs
`test_detector.py`, builds the image, pushes it to `ghcr.io` tagged
with the commit SHA, then runs `helm upgrade --install` against the
k3s cluster. Nothing to run by hand for this path — that's the point.

## 2. Manual deploy (only for testing the chart itself, or before CI exists)

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/intelligence/anomaly-detection
docker build -t netmind-anomaly-detector:manual-test .
# import into k3s's own containerd -- this is k3s, not containerlab's
# Docker network, so a local docker build alone isn't enough
docker save netmind-anomaly-detector:manual-test | sudo k3s ctr images import -

cd ../../charts/anomaly-detector
helm upgrade --install netmind-anomaly-detector . \
  --set image.repository=netmind-anomaly-detector \
  --set image.tag=manual-test \
  --set image.pullPolicy=Never
```

Full reasoning for this path (and the two cross-network questions that
had to be verified live before this chart could exist at all — pod→
Prometheus and Prometheus→pod are on two separate Docker/Cilium
networks with no bridge by default): `charts/anomaly-detector/README.md`.

## 3. Verify

```bash
kubectl rollout status deployment/anomaly-detector
kubectl get pods -l app=anomaly-detector
curl -s http://localhost:30805/metrics | grep netmind_anomaly
```

`30805` is the chart's `NodePort` — deliberately not the old `9805`
containerlab-node port from before the migration; see the chart
README for why a `NodePort` was needed here instead of `ClusterIP`.
Should show `netmind_anomaly_score`/`_detected`/`_baseline_mean`/
`_baseline_stddev` series for every interface/stat combination once the
first evaluation cycle completes (`EVAL_INTERVAL_SECONDS`, default 30s,
after container start). Reading `z ≈ 0` / `detected = 0` on an idle
lab link is the expected healthy state, not a sign nothing is working.
Then confirm Prometheus is actually scraping it, not just that the pod
runs — Prometheus UI (`http://localhost:9090`) → **Status → Targets**
→ `netmind-anomaly-detector` job should show `UP`, target
`172.100.100.1:30805`. The Grafana "Anomaly detection" dashboard row
shows the same data without needing `curl`.

That's the exit criterion — real z-scores against real rolling
baselines, visible in both Prometheus and Grafana. Full design detail
and the exposed-metrics table: `intelligence/anomaly-detection/README.md`.

## 4. Automated tests (optional, no lab needed)

Since 2026-09-17 (`BACKLOG.md` item 30b), `test_detector.py` covers
this component's pure logic (z-score math, the `interface_name` label
handling) with Prometheus mocked — no lab or deploy required. Uses the
shared venv at `intelligence/.venv` (item 32) — see
`docs/testing/TESTING.md`'s "Automated tests" section for setup.

---

## Troubleshooting notes

- **`curl localhost:9805/metrics` returns empty, no error, even after
  a clean `docker build` + `clab deploy`.** You're on the pre-migration
  flow — this component was moved off containerlab onto k3s entirely
  (`BACKLOG.md` item 44, 2026-09-20). `netmind-2node.clab.yml` no
  longer has an `anomaly-detector` node (only a comment explaining
  why), so `clab deploy` silently builds an unused local image and
  deploys a lab with nothing listening on the old port `9805`. Use §1
  or §2 above instead, and curl port `30805` (§3), not `9805`.
- **Pod never starts / stuck `Pending` or `ImagePullBackOff` after a
  manual Helm install.** See `charts/anomaly-detector/README.md` —
  most causes here are cross-network (Prometheus and the pod sit on
  two separate Docker/Cilium networks) or a missing `ghcr.io` pull
  secret, both covered there in detail rather than duplicated here.
