# intelligence/anomaly-detection/

Component #5 — the first piece of the intelligence layer (phase 5).
Closes out phase 4 (telemetry: #1&ndash;4) and opens the part of the
roadmap that isn't just wiring an existing tool together.

## Design decisions (2026-09-10)

- **Scope: interface counters only**, reusing the metrics already in
  the pipeline &mdash; traffic rate, errors, discards, link/carrier
  transitions (see `telemetry/collectors/gnmic.yaml`). No new
  telemetry, no new subscription paths. Admin/oper state changes are
  a more binary signal and a natural candidate for stage 2, not
  needed to prove the pattern first.
- **Rolling baseline, no ML/LLM yet.** A z-score against a rolling
  mean/stddev (`avg_over_time` / `stddev_over_time` over
  `BASELINE_WINDOW`, default 15m) is the whole algorithm. The roadmap
  explicitly sequences a real model (isolation forest or similar)
  *after* this baseline's real-world limits are understood, not
  before &mdash; guessing at model choice with zero real anomaly data
  to validate against would be backwards.
- **Statistics computed by Prometheus, not reimplemented in Python.**
  `avg_over_time`/`stddev_over_time` are native PromQL subquery
  functions; this service's job is orchestration (which metrics,
  which window, which threshold, turning the result into its own
  metric) rather than pulling raw samples and recomputing statistics
  Prometheus already provides.
- **A standalone service, not a Prometheus recording rule.** A
  recording rule could do the same avg/stddev/z-score math in pure
  config, no new container. Deliberately not chosen: this component's
  whole point is to *become* the real-model version later, and a
  recording rule has nowhere to put a trained model &mdash; a service
  does. Building the throwaway version as a recording rule would mean
  discarding it rather than evolving it.
- **Writes back to Prometheus as its own metrics** (`netmind_anomaly_*`
  on port 9805, scraped like every other component), not a separate
  file/log. Zero new dashboard plumbing &mdash; it shows up in Grafana
  the same way Prometheus itself did in component #4.
- **Directory structure: `intelligence/`, not a bare top-level folder.**
  Components #6&ndash;8 (retrieval index, diagnosis assistant,
  remediation proposal) are also intelligence-layer components per
  `PROGRESS_LOG.md`'s Component map &mdash; grouping now avoids a
  reshuffle later.

## Layout

- `detector.py` &mdash; the whole service: queries Prometheus for
  current rate + rolling mean/stddev per watched counter, computes a
  z-score per interface, exposes it back as Prometheus gauges.
- `requirements.txt`, `Dockerfile` &mdash; this is project code, not an
  off-the-shelf image, so it has to be built locally (see below)
  rather than pulled.

## Metrics this service exposes (`:9805/metrics`)

| Metric | Meaning |
|---|---|
| `netmind_anomaly_score{interface,stat}` | z-score of the current rate vs. the rolling baseline |
| `netmind_anomaly_detected{interface,stat}` | 1 if `\|z-score\|` exceeds `ZSCORE_THRESHOLD` (default 3.0), else 0 |
| `netmind_anomaly_baseline_mean{interface,stat}` | the rolling mean used for the z-score |
| `netmind_anomaly_baseline_stddev{interface,stat}` | the rolling standard deviation used for the z-score |

`stat` is one of the watched counter leaves (`in_octets`,
`out_error_packets`, `link_transitions`, &hellip;) &mdash; see
`WATCHED_LEAVES` in `detector.py` for the full list.

## Building the image

Unlike `gnmic`, `prometheus`, and `grafana`, there's no public image
to pull for this one &mdash; it's built by CI on every push to `main`
that touches this directory (`.github/workflows/anomaly-detector-ci.yml`,
see `docs/setup/11-ci-cd-and-helm.md`), pushed to `ghcr.io` tagged with
the commit SHA, and deployed by Helm automatically. That's the real
path; nothing to build by hand for it.

A local build is still useful for testing the chart itself before
pushing, or before CI/the runner exist &mdash; see
`docs/setup/05-anomaly-detection.md` §2 for that manual
build-and-import flow (it imports into k3s's own containerd, not
containerlab's Docker network, so a plain `docker build` alone isn't
enough there either).

## Running it

**⚠️ Moved off containerlab onto k3s, 2026-09-20 (`BACKLOG.md` item
44) — `clab deploy` no longer deploys this component at all.**
`netmind-2node.clab.yml` has no `anomaly-detector` node anymore (just
a comment explaining the move); the section below is now stale for
that reason and kept only as history. The real running/deploying/
verifying instructions live in `docs/setup/05-anomaly-detection.md`
and `charts/anomaly-detector/README.md` — start there, not here.

<details>
<summary>Old containerlab-based flow (pre-2026-09-20, kept for history only)</summary>

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/intelligence/anomaly-detection
docker build -t netmind-anomaly-detector:latest .
cd ~/netmind-lab/lab/topologies
sudo clab deploy -t netmind-2node.clab.yml
```

```bash
curl -s http://localhost:9805/metrics | grep netmind_anomaly
```

</details>

## Verifying it

See `docs/setup/05-anomaly-detection.md` §3 for the current commands
(`kubectl rollout status`, then `curl http://localhost:30805/metrics`
— port `30805`, the chart's `NodePort`, not the old `9805` above) and
`charts/anomaly-detector/README.md` for the full reasoning behind the
`NodePort` design and the two cross-network paths that had to be
verified live before this chart could exist.

That's the exit criterion for component #5 stage 1: real z-scores
computed against real rolling baselines, visible in both Prometheus
and Grafana, sitting near zero on a quiet lab.
