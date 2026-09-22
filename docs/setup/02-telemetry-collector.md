# Component #2 setup: telemetry collector (`gnmic`)

Step-by-step "how" for standing this component up, per this folder's
convention (`01-network-lab-environment.md`). For the *why* behind the
choices below — `gnmic` over a hand-written client, direct file output,
the deliberate no-Kafka scope — see `telemetry/README.md` and
`PROGRESS_LOG.md` entries dated 2026-09-10.

Prerequisite: component #1's lab is installed and `gnmic` itself is
already installed inside the `Containerlab` distro (see
`01-network-lab-environment.md` §8) — this file assumes both.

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

(Or the `lab-up.sh` wrapper — see `01-network-lab-environment.md` §11.)

## 3. Known gotcha: missing output directory

`gnmic`'s file output does not create a missing parent directory —
without `telemetry/output/` existing and bind-mounted onto
`/var/log/gnmic` inside the container, every write silently fails (only
visible with `gnmic ... --debug`; the default log level shows nothing).
The bind mount is already in the topology file; this is here so a
silent-no-output symptom is recognized immediately rather than
re-debugged from scratch.

## 4. Known gotcha: file output stuck at zero bytes even though the mount/directory are fine

Distinct from §3 above — this is the case where `telemetry/output/`
already exists, is correctly bind-mounted onto `/var/log/gnmic`, and is
genuinely writable (confirm with `docker exec <gnmic-container> touch
/var/log/gnmic/write-test.txt` — if that succeeds, the mount isn't the
problem), the Prometheus output on the same container is serving real
metrics (`curl localhost:9804/metrics` shows data), but
`netmind-telemetry.jsonl` still doesn't exist or never grows. Hit live
on 2026-09-22 on a container that had been running since its initial
`clab deploy` (not a fresh restart).

Root cause was never pinned to a specific line in `gnmic` — default log
level shows nothing (same caveat as §3), and a `--debug` run confirmed
gnmic's file-output *mechanism* itself was fine (it logged
`initialized file output` with no error and started writing
immediately). So this looks like something specific to that
container's original startup, not a general file-output bug or a
config problem.

**Fix**, confirmed live:

```bash
docker restart clab-netmind-2node-gnmic
sleep 15
docker exec clab-netmind-2node-gnmic ls -la /var/log/gnmic/
```

After the restart, `netmind-telemetry.jsonl` started growing
immediately from the restarted daemon (not just from a debug session).
If a restart doesn't fix it, fall back to the deeper diagnostic: run
`docker exec -it <gnmic-container> /app/gnmic subscribe --config
/etc/gnmic/gnmic.yaml --debug` in the foreground (full path — `gnmic`
isn't on `$PATH` inside the container) and read its log directly rather
than guessing.

## 5. Verify it's actually streaming

```bash
tail -f ~/netmind-lab/telemetry/output/netmind-telemetry.jsonl
```

Interface state/counter events for both `srl1` and `srl2` should arrive
roughly every 10 seconds. That's the exit criterion — a reliable,
containerized stream of real telemetry off the lab, not just "the
container started." Confirmed live 2026-09-22 after the §4 restart
fix — continuous real interface-state events for both `srl1` and
`srl2` streaming in.

Full design detail, the Prometheus-scrape side of the same pipeline,
and the subscription config location: `telemetry/README.md`.
