# Component #9 setup: security gate

Step-by-step "how" per this folder's convention. For the *why* —
explicit default-deny approval, append-only (not yet tamper-evident)
audit log, the live-proven credential-scoping ceiling on this SR Linux
image — see `intelligence/security-gate/README.md` and
`PROGRESS_LOG.md` entries dated 2026-09-15/16.

Prerequisite: component #8 (remediation proposal) is set up and
working — `gate.py` imports `diagnose_and_propose()` from
`remediation-proposal/` as a library, so it needs that component's full
stack (lab, Chroma, Prometheus, Ollama).

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Component #8 working end to end | `docker exec -it clab-netmind-2node-srl1 sr_cli`<br>`enter candidate` (one line at a time)<br>`interface ethernet-1/1`<br>`admin-state disable`<br>`commit now`<br>`quit`<br>`cd ~/netmind-lab/intelligence/remediation-proposal && source ../.venv/bin/activate && python diagnose_and_propose.py 172.100.100.11 ethernet-1/1` — should generate a real proposal, not "nothing to propose"<br>Re-enable the same way (`admin-state enable`) afterward | See `08-remediation-proposal.md` |
| Shared venv exists | `ls ~/netmind-lab/intelligence/.venv` | See `08-remediation-proposal.md` §1 |

---

## 1. Python environment

Shares `intelligence/.venv` (item 32) with every other host-level
component. If you've already created it (see `08-remediation-proposal.md`
§1), nothing new to install — `security-gate`'s own `requirements.txt`
is a subset of what's already in the shared venv's union file.

```bash
cd ~/netmind-lab/intelligence/security-gate
source ../.venv/bin/activate
```

## 2. Running it

```bash
python gate.py 172.100.100.11 ethernet-1/1
```

Same dependencies and expected runtime as `diagnose_and_propose.py`
directly — a full Ollama cold-load, roughly 2–3 minutes on first call.
You'll be prompted to approve or reject the proposed change: anything
other than a literal `y`/`yes` — including a blank Enter — is a
rejection, by design (default-deny, no exceptions).

## 3. Verify

```bash
cat audit_log.jsonl
```

Should show one JSON line per decision made (`"event": "decision"`,
plus `"event": "execution"` once component #10 is chained in — see
`10-config-push-executor.md`). Cross-check the "nothing applied"
claim for a pre-#10 approval directly on the device, don't just trust
the audit log:

```bash
docker exec -it clab-netmind-2node-srl1 sr_cli
info interface ethernet-1/1
```

Live-verified 2026-09-15 (entry 40): a rejection via blank Enter and
an approval via `y`, each checked against the audit log afterward,
with the "nothing applied" claim for the pre-#10 approval independently
confirmed this same way.

Full design detail, the credential-scoping investigation and its
conclusion, and the audit-log schema: `intelligence/security-gate/README.md`.

## 4. Automated tests (optional, no lab or device needed)

`test_gate.py` covers `proposal_hash()`'s rationale-exclusion behavior,
the audit log's schema/correlation, and default-deny logic with
`builtins.input` mocked — no live lab required. Uses the shared
`intelligence/.venv` from §1.

---

## Troubleshooting notes

- **On an older per-component venv layout** (from before 2026-09-17's
  item 32 consolidation, or if `source ../.venv/bin/activate` fails
  because that path doesn't exist): create `security-gate`'s own venv
  instead:
  ```bash
  cd ~/netmind-lab/intelligence/security-gate
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  ```
- **`gate.py` runs but imports feel like they're coming from the wrong
  place / a dependency you expected isn't there.** Confirm
  `security-gate/.venv` actually exists rather than assuming it does —
  on the older layout, every `gate.py` run can silently borrow
  `remediation-proposal/.venv` instead if `security-gate`'s own venv
  was never created, with no error to flag it. Create it explicitly
  per the entry above if so.
