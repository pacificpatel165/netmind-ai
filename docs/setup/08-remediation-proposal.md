# Component #8 setup: remediation proposal

Step-by-step "how" per this folder's convention. For the *why* — both
NETCONF and JSON-RPC built for the same change, deterministic templates
only (never LLM-authored), the standalone-then-chained trigger design —
see `intelligence/remediation-proposal/README.md` and `PROGRESS_LOG.md`
entries dated 2026-09-14/15.

Prerequisite: component #1 (lab) is deployed — use `lab-up.sh`, not a
raw `clab deploy`, if the lab may have been stopped since last time
(see `01-network-lab-environment.md` §4; also Troubleshooting below).
`diagnose_and_propose.py` (the chained entry point) additionally needs
component #7's full stack — Chroma, Prometheus, a host-installed Ollama
— see `07-diagnosis-assistant.md`.

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Lab deployed and up | `docker ps --filter "name=clab-netmind-2node-srl"` — both `Up` | `bash scripts/lab-up.sh` |
| Shared venv exists (if already created for another component) | `ls ~/netmind-lab/intelligence/.venv` | Run §1 below |
| (Only for §3's chained path) Component #7's full stack up | See `07-diagnosis-assistant.md`'s own Pre-flight check | `07-diagnosis-assistant.md` |

---

## 1. Python environment

Host-level, same placement as component #7. Since 2026-09-17
(`BACKLOG.md` item 32), every `intelligence/` component shares **one**
venv rather than its own — if you've already created
`intelligence/.venv` for another component, skip straight to running
it below.

If `python3 -m venv` isn't available yet on this distro, install it
first (same package-name gotcha as component #7's setup —
`python3-venv` is not the real package name on this distro; it's tied
to the specific interpreter version):

```bash
sudo apt update
sudo apt install -y python3-pip python3.11-venv   # or whatever `python3 --version` reports
```

`apt install` no-ops on a package that's already present, so this is
safe to run even if it's already installed — no need to check first.

Create the shared venv once:

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/intelligence
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
deactivate
```

## 2. Running it — standalone trigger (no component #7 dependency)

```bash
cd ~/netmind-lab/intelligence/remediation-proposal
source ../.venv/bin/activate
python propose.py 172.100.100.11 ethernet-1/1
```

If the interface is already up, it correctly says so and proposes
nothing — not a bug. To exercise the proposal path, manually disable
the interface first:

```bash
docker exec -it clab-netmind-2node-srl1 sr_cli
```

Then, inside the interactive prompt, type each line **separately** and
confirm the prompt updates (to `--{ candidate shared default }--`)
before typing the next one — pasting all four lines at once into a
freshly-launched session drops everything but the first:

```
enter candidate
interface ethernet-1/1
admin-state disable
commit now
```

`quit` to leave `sr_cli`, then re-run `propose.py`. Re-enable the same
way afterward — same steps, `admin-state enable` instead of `disable`.

## 3. Running it — chained through component #7

Needs the full diagnosis-assistant stack up (Chroma, Prometheus,
Ollama — see `07-diagnosis-assistant.md`):

```bash
python diagnose_and_propose.py 172.100.100.11 ethernet-1/1
```

Expect a real Ollama cold-load on the first call after Ollama starts
(~2–3 minutes, see `docs/testing/TESTING.md`) — not a hang.

## 4. Verify

Both protocols were proven live end-to-end (`PROGRESS_LOG.md` entries
31–33): a real fault created by hand, `propose.py` detecting it and
generating a correct JSON-RPC `set` payload / NETCONF `edit-config`+
`commit` pair, each fired and independently confirmed against real
device state afterward — not just a trusted "ok" reply. Cross-check
the interface's actual admin-state directly on the device, don't just
trust `propose.py`'s printed output:

```bash
docker exec -it clab-netmind-2node-srl1 sr_cli
info interface ethernet-1/1
```

Re-running `propose.py` after manually toggling the interface, and
confirming this command's output matches what `propose.py` reported,
is the same exit criterion for a fresh setup.

Full design detail, the trigger/rationale split, and the two verified
end-to-end runs: `intelligence/remediation-proposal/README.md`.

## 5. Automated tests (optional, no lab or device needed)

`test_remediation_templates.py` pins the JSON-RPC/NETCONF payload
shapes against the exact values proven live above; `test_state_client.py`
covers `get_admin_state()`'s error handling, including the real
silently-empty-read regression from entry 41. Uses the shared
`intelligence/.venv` from §1 — see `docs/testing/TESTING.md`.

---

## Troubleshooting notes

- **`propose.py`/`diagnose_and_propose.py` crash with
  `requests.exceptions.ConnectionError: ... Failed to establish a new
  connection: [Errno 113] No route to host` against
  `172.100.100.11:443`.** `srl1` isn't actually running — check with
  `docker ps -a --filter "name=clab-netmind-2node-srl"`; if it shows
  `Exited` rather than `Up`, a plain `clab deploy` won't bring it back
  (see `01-network-lab-environment.md` §4 Troubleshooting — it can't
  reconcile links into a dead container netns). Fix:
  ```bash
  cd ~/netmind-lab/lab/topologies
  sudo clab destroy -t netmind-2node.clab.yml --cleanup
  sudo clab deploy -t netmind-2node.clab.yml
  ```
  or just run `lab-up.sh` going forward, which detects and restarts
  `Exited` nodes automatically instead of requiring a full destroy.
