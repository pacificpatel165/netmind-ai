# Component #2 setup: telemetry collector (`gnmic`)

Step-by-step "how" for standing this component up, per this folder's
convention (`01-network-lab-environment.md`). For the *why* behind the
choices below — `gnmic` over a hand-written client, direct file output,
the deliberate no-Kafka scope — see `telemetry/README.md` and
`PROGRESS_LOG.md` entries dated 2026-09-10.

Prerequisite: component #1's lab is installed and `gnmic` itself is
already installed inside the `Containerlab` distro (see
`01-network-lab-environment.md` §5) — this file assumes both.

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Lab is deployed and up (not just deployed once, ever) | `docker ps --filter "name=clab-netmind-2node-srl"` — both `srl1`/`srl2` show `Up` | `bash scripts/lab-up.sh` |
| Host `gnmic` CLI installed (only for ad hoc `capabilities` checks against the lab, not needed to run this component) | `gnmic version` | See `01-network-lab-environment.md` §5 |

---

## 1. Nothing extra to install

`gnmic` runs as a container declared in
`lab/topologies/netmind-2node.clab.yml`, not a separate host install —
the CLI installed in §1's prerequisite is only used for the ad hoc
`capabilities` check, not for running this component.

## 2. Deploy

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/lab/topologies
sudo clab deploy -t netmind-2node.clab.yml
```

(Or the `lab-up.sh` wrapper — see `01-network-lab-environment.md` §4.)

## 3. Verify it's actually streaming

```bash
tail -f ~/netmind-lab/telemetry/output/netmind-telemetry.jsonl
```

Interface state/counter events for both `srl1` and `srl2` should arrive
roughly every 10 seconds. That's the exit criterion — a reliable,
containerized stream of real telemetry off the lab, not just "the
container started." Full design detail, the Prometheus-scrape side of
the same pipeline, and the subscription config location:
`telemetry/README.md`.

---

## Troubleshooting notes

- **`tail -f` shows nothing at all, file doesn't exist.** `gnmic`'s
  file output doesn't create a missing parent directory — if
  `telemetry/output/` isn't bind-mounted onto `/var/log/gnmic` inside
  the container, every write silently fails (nothing shown at default
  log level, only visible with `gnmic ... --debug`). The bind mount is
  already in the topology file; if this happens, confirm it's actually
  present rather than assuming it is.
- **The file exists but stays at 0 bytes / never grows, even though
  the mount is genuinely writable** (confirm with `docker exec
  <gnmic-container> touch /var/log/gnmic/write-test.txt`) **and
  Prometheus's own scrape of the same container is working**
  (`curl localhost:9804/metrics` shows data). Not the same issue as
  above — this is specific to a container that's been running since
  its original `clab deploy`, not a fresh one. Fix, confirmed live:
  ```bash
  docker restart clab-netmind-2node-gnmic
  sleep 15
  docker exec clab-netmind-2node-gnmic ls -la /var/log/gnmic/
  ```
  The file should start growing immediately after the restart. If it
  doesn't, run `docker exec -it <gnmic-container> /app/gnmic subscribe
  --config /etc/gnmic/gnmic.yaml --debug` in the foreground (full path
  — `gnmic` isn't on `$PATH` inside the container) and read its log
  directly rather than guessing further.
