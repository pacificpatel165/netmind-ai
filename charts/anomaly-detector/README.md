# Anomaly detector — Helm chart (BACKLOG.md item 44)

Deploys component #5 (`intelligence/anomaly-detection/`) onto the real
k3s cluster instead of as a containerlab node built by hand. This is
the first of NetMind's app-layer components to make that move — see
`PROGRESS_LOG.md` entry 68 for why (containerlab is a network-emulation
tool, not meant to host NetMind's own services) and entry 69/44 for
the actual migration and the two real network-reachability questions
it raised.

## Why this needed real verification before building, not just YAML

Moving this component onto k3s isn't a pure packaging exercise —
Prometheus (which stays on containerlab's Docker network) and the
anomaly detector (now on k3s's Cilium pod network) are on two
genuinely separate networks with no bridge between them by default.
Both directions were tested live before writing a single template:

- **Pod → Prometheus** (the detector querying Prometheus's API):
  confirmed with a debug pod curling Prometheus's real containerlab IP
  directly (`172.100.100.30:9090`) — succeeded, real HTTP 200.
  Containerlab's internal DNS name (`clab-netmind-2node-prometheus`)
  does **not** resolve from a k3s pod, so `values.yaml`'s
  `prometheus.url` uses the IP, not the hostname.
- **Prometheus → detector** (Prometheus scraping the detector's
  `/metrics`): a `ClusterIP` Service would depend on an unverified
  path (Prometheus's container reaching into the k3s pod network
  through Cilium's datapath). Instead this chart uses a **NodePort**
  Service, confirmed reachable the same way Prometheus's and Grafana's
  own UI ports already are — via the WSL2 host's own network
  interface, tested live:
  ```bash
  docker exec clab-netmind-2node-prometheus wget -qO- --timeout=3 \
    http://172.100.100.1:9090/-/healthy
  ```
  succeeded, proving Prometheus's container can already reach that
  host interface at all — the same path the NodePort publishes on.

## What's here

- `Chart.yaml`, `values.yaml`, `templates/` — a standard Helm chart:
  one `Deployment` (hardened with the same `securityContext` +
  resource limits fixed on `k8s/proof-app/` in item 39, log 69 — not
  reinventing that pass) and one `NodePort` `Service`.

## Deploying manually (before CI exists, or to test the chart itself)

```bash
cd intelligence/anomaly-detection
docker build -t netmind-anomaly-detector:manual-test .
# import into k3s's own containerd the same way k8s/proof-app/ does:
docker save netmind-anomaly-detector:manual-test | sudo k3s ctr images import -

cd ../../charts/anomaly-detector
helm upgrade --install netmind-anomaly-detector . \
  --set image.repository=netmind-anomaly-detector \
  --set image.tag=manual-test \
  --set image.pullPolicy=Never
```

## Deploying via CI (the real path — see docs/setup/11-ci-cd-and-helm.md)

Any push touching `intelligence/anomaly-detection/**` or
`charts/anomaly-detector/**` on `main` triggers
`.github/workflows/anomaly-detector-ci.yml`: runs `test_detector.py`,
builds the image, pushes it to `ghcr.io` tagged with the real commit
SHA, then runs

```bash
helm upgrade --install netmind-anomaly-detector . --set image.tag=<sha>
```

on the self-hosted runner, which sits on the same machine as the k3s
cluster it's deploying to.

## Verifying it

```bash
kubectl rollout status deployment/anomaly-detector
kubectl get pods -l app=anomaly-detector
curl http://localhost:30805/metrics | grep netmind_anomaly
```

Then confirm Prometheus is actually scraping it (not just that the
pod runs): Prometheus UI → Status → Targets → `netmind-anomaly-detector`
job should show `UP`, target `172.100.100.1:30805`.
