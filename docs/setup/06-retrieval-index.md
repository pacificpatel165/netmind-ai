# Component #6 setup: retrieval index (Chroma)

Step-by-step "how" per this folder's convention. For the *why* — this
project's own docs as the seed corpus, Chroma's built-in embedding
function over sentence-transformers+torch, ingestion/query as on-demand
scripts rather than a running service — see
`intelligence/retrieval-index/README.md` and `PROGRESS_LOG.md` entries
dated 2026-09-10.

Prerequisite: component #1 (lab) is deployed — this component doesn't
depend on telemetry/metrics/dashboards being up, only on `srl1`/`srl2`
existing for the docs corpus's content to be meaningful later (it can
technically ingest with any lab state).

## Pre-flight check

| Dependency | Verify | If not |
|---|---|---|
| Lab deployed and Chroma up (needed before §3/§4, not §1) | `docker ps --filter "name=clab-netmind-2node-chroma"` shows `Up` | `bash scripts/lab-up.sh`, or §2 below on first deploy |

---

## 1. Build the image (required before first use)

```bash
bash /mnt/c/MyWorkSpace/AI-Projects/NetMind-AI/scripts/sync-to-lab.sh
cd ~/netmind-lab/intelligence/retrieval-index
docker build -t netmind-retrieval-tools:latest .
```

Rebuild whenever `ingest.py`/`query.py` change.

## 2. Deploy

```bash
cd ~/netmind-lab/lab/topologies
sudo clab deploy -t netmind-2node.clab.yml
```

(Or the `lab-up.sh` wrapper — see `01-network-lab-environment.md` §4.)

## 3. Ingest the docs

```bash
mkdir -p ~/netmind-lab/intelligence/retrieval-index/.cache
docker run --rm --network netmind-mgmt \
  -v ~/netmind-lab:/repo:ro \
  -v ~/netmind-lab/intelligence/retrieval-index/.cache:/root/.cache/chroma \
  netmind-retrieval-tools:latest python ingest.py
```

Bind-mounts the whole repo read-only, so it always reads current
content — no image rebuild needed just to re-ingest after docs change,
only to change `ingest.py`/`query.py` themselves. Idempotent — safe to
re-run any time. The second `-v` avoids re-downloading a ~79MB
embedding model on every run — see Troubleshooting if you skip it.

**Re-run it after every doc change.** The assistant ignores any note that
no longer matches the real file, and prints a warning on stderr.

## 4. Verify

```bash
docker run --rm --network netmind-mgmt \
  -v ~/netmind-lab/intelligence/retrieval-index/.cache:/root/.cache/chroma \
  netmind-retrieval-tools:latest python query.py "why was Kafka skipped for the metrics store?"
```

Should return chunks from `docs/roadmap/BACKLOG.md` (item 1) and/or
`metrics/README.md` near the top, with a low distance score. Try a
couple of different questions against real content you know is in the
docs — real retrieval against real content is the exit criterion, not
just "the container started." Full design detail:
`intelligence/retrieval-index/README.md`.

## 5. Automated tests (optional, no lab or Chroma needed)

Since 2026-09-17 (`BACKLOG.md` item 30b), `test_ingest.py`/
`test_query.py` cover `chunk_text()`'s boundary behavior and the
ingest/query call shapes with `chromadb.HttpClient` mocked — no live
Chroma required. Uses the shared venv at `intelligence/.venv` (item
32) — see `docs/testing/TESTING.md`'s "Automated tests" section.

---

## Troubleshooting notes

- **`get_or_create_collection()` fails with `KeyError: '_type'` inside
  `CollectionConfigurationInternal.from_json`.** Client/server
  `chromadb` version mismatch — the Chroma server image is pinned to
  `chromadb/chroma:0.5.23` in the topology, matching this directory's
  `chromadb==0.5.23` client pin, deliberately not `:latest` (the
  collection-config JSON schema changes across versions). If either
  pin is ever bumped, bump the other to match.
- **`ingest.py`/`query.py` each take 60-120s and re-download a ~79MB
  ONNX model, every single run.** Missing the second `-v` in §3/§4
  above — `--rm` gives every run a fresh container filesystem, and
  Chroma's default embedding function downloads that model on first
  use with nowhere persistent to cache it. Add the
  `-v ~/netmind-lab/intelligence/retrieval-index/.cache:/root/.cache/chroma`
  mount shown above; it downloads once and every run after that reuses
  it.
