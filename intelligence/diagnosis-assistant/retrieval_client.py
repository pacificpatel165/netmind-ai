"""NetMind AI — component #7, diagnosis assistant.

Thin wrapper around component #6's Chroma collection -- same client
pattern as intelligence/retrieval-index/query.py, factored out so the
assistant can call it as a library rather than shelling out.

Runs host-level, so it reaches Chroma via the port already published
to the host (see README.md's placement decision) rather than the
container-network hostname ingest.py/query.py use.
"""

import os
import sys
from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions

from evidence_guard import verified_hits

REPO_ROOT = Path(__file__).resolve().parents[2]

# Same chunker that built the index: a note only counts as evidence if it
# matches the project's own file, so the two must never drift apart.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "retrieval-index"))
from ingest import chunk_text  # noqa: E402

CHROMA_HOST = os.environ.get("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.environ.get("CHROMA_PORT", "8000"))
COLLECTION_NAME = "netmind-docs"
TOP_K = int(os.environ.get("RETRIEVAL_TOP_K", "3"))

_collection = None


def _get_collection():
    global _collection
    if _collection is None:
        client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
        embed_fn = embedding_functions.DefaultEmbeddingFunction()
        _collection = client.get_or_create_collection(COLLECTION_NAME, embedding_function=embed_fn)
    return _collection


def retrieve(question: str, top_k: int = TOP_K) -> list[dict]:
    """Returns a list of {source, chunk, text, distance} dicts, closest
    first. Empty list (not an error) if the collection has nothing in it
    yet -- the assistant should still answer from metrics alone rather
    than fail outright.

    Chroma has no login, so its content is not trusted: every hit is
    compared with the real file first, and dropped if it differs. An
    edited doc that was not re-ingested is dropped too (safe, but the
    answer gets thinner -- hence the message)."""
    collection = _get_collection()
    if collection.count() == 0:
        return []
    results = collection.query(query_texts=[question], n_results=top_k)
    hits = []
    for doc, meta, dist in zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    ):
        hits.append({
            "source": meta["source"],
            "chunk": meta["chunk"],
            "text": doc.strip(),
            "distance": dist,
        })
    kept, dropped = verified_hits(hits, REPO_ROOT, chunk_text)
    for hit in dropped:
        print(
            f"WARNING: ignored note {hit['source']!r} chunk {hit['chunk']!r}: it does not match "
            "the project file. Re-run ingest.py if you edited the docs; otherwise "
            "find out who wrote to Chroma.",
            file=sys.stderr,
        )
    return kept
