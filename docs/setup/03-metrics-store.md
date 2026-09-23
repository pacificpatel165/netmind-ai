# Component #3 setup: metrics store (Prometheus)

Step-by-step "how" per this folder's convention. For the *why* — direct
scrape over a Kafka buffer, retention left at Prometheus's 15-day
default deliberately, no persistent volume yet — see `metrics/README.md`
and `PROGRESS_LOG.md` entries dated 2026-09-10.

Prerequisite: component #2 (telemetry collector) is deployed and
streaming — this component scrapes `gnmic`'s Prometheus output directly.

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Lab is deployed and up | `docker ps --filter "name=clab-netmind-2node-srl"` — both `Up` | `bash scripts/lab-up.sh` |
| `gnmic` actually streaming | `tail -n5 ~/netmind-lab/telemetry/output/netmind-telemetry.jsonl` shows recent, growing output | See `02-telemetry-collector.md` |

---

## 1. Nothing extra to install

Prometheus runs as a container (`prometheus` node in
`lab/topologies/netmind-2node.clab.yml`) — no host-level install. The
scrape config lives at `metrics/prometheus/prometheus.yml`, not in the
topology file — change scrape targets/intervals there.

## 2. Deploy

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/lab/topologies
sudo clab destroy -t netmind-2node.clab.yml --cleanup   # new bind mounts/ports need a full redeploy, not just an up-to-date sync
sudo clab deploy -t netmind-2node.clab.yml
```

The full-redeploy step matters the first time this component is added
to an already-running lab (new port publish, new bind mount) — a plain
`clab deploy` over an already-running topology won't pick those up.
Not needed on later deploys once Prometheus is already part of the
topology you're redeploying from — for ordinary later redeploys, prefer
`lab-up.sh` over a raw `clab deploy` (see `01-network-lab-environment.md`
§4) since it also recovers `srl1`/`srl2` if they're `Exited` from a prior
WSL2/laptop restart, which a plain `clab deploy` does not.

**⚠️ If component #1's Kubernetes/Cilium section (doc 01 §7) is
already set up, one host-side command needs re-running after this —
see Troubleshooting below.**

## 3. Verify

Open `http://localhost:9090` from a browser on Windows — WSL2 forwards
the container's published port automatically.

- **Status → Targets** should show the `netmind-gnmic` job as `UP`.
- Run a query like `netmind_interface_state_oper_state` under
  **Graph** (the exact metric name depends on how `gnmic`'s
  `metric-prefix`/`append-subscription-name` settings shaped it — if
  that specific name doesn't resolve, browse what's actually there) and
  confirm series exist for both `srl1` and `srl2`.

That's the exit criterion — real interface telemetry queryable through
PromQL, not just sitting in a file. Full design detail:
`metrics/README.md`.

---

## Troubleshooting notes

- **After this doc's `clab destroy` + `clab deploy`, Kubernetes pods
  can't reach `srl1` / BGP peering looks down, even though this doc's
  own Verify step above passed clean.** Expected if doc 01 §7's
  Kubernetes/Cilium section was already set up before you ran this
  doc — that step's Verify only checks Prometheus scraping `gnmic`, it
  doesn't check BGP/K8s connectivity at all. Fix — re-run doc 01 §7
  Configuration step 3's **host-side** line only:
  ```bash
  sudo ip addr add 192.168.99.1/30 dev srl1_e1-2
  ```
  That's the WSL2 host end of the `srl1:e1-2` veth pair, recreated
  fresh by every `clab deploy`, so its address never survives a
  redeploy on its own. Nothing else needs re-running: `srl1`'s own
  interface/BGP config is baked into `lab/configs/srl1-bgp.cli` and
  comes back automatically on boot, and the Cilium-side `kubectl
  apply` (doc 01 §7 step 4) lives in Kubernetes, which `clab destroy`
  never touches. After the command above, re-check doc 01 §7's own
  Test table to confirm the rebuilt lab is fully healthy.
