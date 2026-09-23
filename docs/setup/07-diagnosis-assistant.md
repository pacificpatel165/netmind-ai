# Component #7 setup: diagnosis assistant

Step-by-step "how" per this folder's convention. For the *why* — model
choice (Llama 3.1 8B over 3B) and the benchmark behind it, host-level
placement, the hybrid PromQL-template/LLM-fallback design, the
pluggable Ollama/Groq/Gemini provider abstraction — see
`intelligence/diagnosis-assistant/README.md` and `PROGRESS_LOG.md`
entries dated 2026-09-11/13/16/18.

Prerequisite: components #1, #3, #6 (lab, metrics, retrieval index)
deployed and verified — this component queries Prometheus and Chroma,
both need real data/content in them first.

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Lab deployed and up | `docker ps --filter "name=clab-netmind-2node-srl"` — both `Up` | `bash scripts/lab-up.sh` |
| Prometheus scraping | `curl -s localhost:9090/api/v1/targets \| grep -A2 netmind-gnmic` shows `"health":"up"` | See `03-metrics-store.md` |
| Retrieval index ingested | `docker run --rm --network netmind-mgmt -v ~/netmind-lab/intelligence/retrieval-index/.cache:/root/.cache/chroma netmind-retrieval-tools:latest python query.py "test"` returns real chunks, not an empty result | See `06-retrieval-index.md` |

---

## 1. Install Ollama and its dependencies

```bash
sudo apt update
sudo apt install -y zstd   # not in the base distro image; Ollama's install script needs it
curl -fsSL https://ollama.com/install.sh | sh
```

`apt install` no-ops on a package that's already present, so this is
safe to run even if `zstd`/Ollama are already installed — no need to
check first.

The install script starts its own background `ollama serve`
automatically (`127.0.0.1:11434`) — don't also run `ollama serve`
yourself (see Troubleshooting).

## 2. Pull the model

```bash
ollama pull llama3.1:8b
```

## 3. Set up the shared Python venv

Shares `intelligence/.venv` with every other host-level component
(`BACKLOG.md` item 32) — if you've already created it for another
component, skip straight to activating it.

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/intelligence
python3 -m venv .venv   # first time only
source .venv/bin/activate
pip install -r requirements.txt
```

`.venv/` is gitignored and excluded from `scripts/sync-to-lab.sh`'s
sync, so it persists natively and only needs creating once.

## 4. Run it

```bash
cd ~/netmind-lab/intelligence/diagnosis-assistant
source ../.venv/bin/activate   # if not already active
python assistant.py "what's the current traffic rate on ethernet-1/1, and why don't we use Kafka to buffer this telemetry?"
```

Expect a real Ollama cold-load on the first call after `ollama serve`
starts (~2–3 minutes) — not a hang; see
`docs/testing/TESTING.md`.

## 5. Switch providers (optional — Ollama is the default)

```bash
cd ~/netmind-lab/intelligence/diagnosis-assistant
cp .env.example .env
# edit .env: LLM_PROVIDER=groq (or gemini), plus the matching *_API_KEY
python assistant.py "..."
```

Free API keys: Groq at `https://console.groq.com/keys`, Gemini at
`https://aistudio.google.com/apikey`. `.env` is gitignored — keys load
from it, never from the command line, so they don't land in shell
history.

## 6. Verify

Should return a correctly cited answer combining a real Prometheus
number and a real doc citation — e.g. the traffic-rate question above
should cite the specific doc explaining the Kafka decision, not just a
generic answer. That's the exit criterion: grounded, cited answers
against live data, not just "it runs without erroring." Full design
detail: `intelligence/diagnosis-assistant/README.md`.

## 7. Automated tests (optional, no lab or Ollama needed)

`test_router.py` and `test_llm_provider.py` cover the deterministic
routing and provider-dispatch logic with everything mocked — no live
Prometheus/Ollama/Chroma required. Uses the shared `intelligence/.venv`
from §3 — see `docs/testing/TESTING.md`'s "Automated tests" section.

---

## Troubleshooting notes

- **Ollama install: `zstd: command not found` or extraction fails.**
  `zstd` isn't in the base `wsl-containerlab` image. Install it first
  (§1) before re-running the install script.
- **`ollama serve` fails with "address already in use."** Expected,
  not a real problem — the install script already started `ollama
  serve` as a background service; the one that's already running is
  what actually serves requests. Don't try to start a second one.
- **`python3 -m venv .venv` fails with "ensurepip is not available."**
  The generic `python3-venv` package name doesn't cover it on this
  distro — Debian ties the venv module to the specific interpreter
  version. Run `python3 --version` and install the matching package
  (e.g. `python3.11-venv`); the error message itself names the exact
  package it wants if unsure.
- **`pip install` fails with "externally-managed-environment."**
  You're running `pip` against the system Python instead of inside the
  venv from §3 — activate the venv first (`source
  ../.venv/bin/activate`). Don't use `--break-system-packages`; it
  silences the error without fixing the actual problem (isolation
  between this component's dependencies and whatever apt itself
  depends on).
- **Response takes 2-3 minutes on the first question after Ollama
  (re)starts, every question after that is much faster.** Expected —
  that's Ollama loading the model into memory (a "cold load"), not a
  hang. Subsequent requests reuse the already-loaded model until it's
  unloaded (`keep_alive: 0` unloads it after every response — see
  README for why that's the correct behavior here, not a bug to fix).
- **Ran `ollama run llama3.1:8b` manually with `OLLAMA_KEEP_ALIVE=0`
  set, and memory usage stays high anyway.** That env var only takes
  effect when it's set *before* `ollama serve` itself starts — since
  the install script's background `ollama serve` was already running
  first, a client-side env var doesn't retroactively change its
  behavior. This doesn't affect `assistant.py` itself, which sets
  `keep_alive: 0` in the API request body instead (the setting that
  actually works against an already-running server) — this note is
  only relevant if you're poking at Ollama directly outside the
  assistant and wondering why memory doesn't drop.
