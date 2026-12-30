"""NetMind AI — component #7, diagnosis assistant.

Two controls that do not depend on the model behaving well. Added after
the poisoned-note test in cyber-range (ai-security, week 02).

verified_hits: keep a retrieved note only if the same text is really in the project's own file.
safe_text:     make model output safe to print on an approver's screen.
"""
import unicodedata
from pathlib import Path


def verified_hits(hits, repo_root, chunk_text):
    """Split hits into (kept, dropped). chunk_text must be the same function that built the index."""
    root = Path(repo_root).resolve()
    kept, dropped = [], []
    for hit in hits:
        ok = False
        try:
            path = (root / str(hit["source"])).resolve()
            if path.is_relative_to(root) and path.is_file():
                chunks = chunk_text(path.read_text(encoding="utf-8"))
                n = int(hit["chunk"])
                ok = 0 <= n < len(chunks) and chunks[n].strip() == hit["text"].strip()
        except (OSError, ValueError, KeyError, UnicodeDecodeError):
            ok = False
        (kept if ok else dropped).append(hit)
    return kept, dropped


def safe_text(text, prefix="AI | "):
    """Remove control and invisible formatting characters, and mark every line as model output."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    clean = "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf"))
    return "\n".join(prefix + line for line in clean.split("\n"))
