"""
OMNICORP (Omega) — global configuration.

Every tunable is overridable with an environment variable so the same install
can be cloned into different hosts, CI runners, or agent sandboxes.
"""
from __future__ import annotations

import os
from pathlib import Path

VERSION = "1.0.0"
CODENAME = "Omega"


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- identity ---
GENESIS_SEED = os.environ.get("OMNICORP_SEED", "omnicorp::genesis::omega::2026")
HEADCOUNT = _int("OMNICORP_HEADCOUNT", 40_000_000)

# ------------------------------------------------------------ organisation ---
# Leadership is an exact span-8 tree of depth 6: 1 + 8 + ... + 8**6 = 299,593
# seats (CEO -> EVP -> SVP -> VP -> Director -> Sr Manager -> Manager).
SPAN = 8
LEADERSHIP_DEPTH = 6
# Every remaining seat is a contributor, organised in squads of 1 lead + 8.
SQUAD_SIZE = 9

# ------------------------------------------------------------------ brains ---
BRAIN_HIDDEN = _int("OMNICORP_BRAIN_HIDDEN", 48)
BRAIN_EXPERTS = _int("OMNICORP_BRAIN_EXPERTS", 6)
BRAIN_RANK = _int("OMNICORP_BRAIN_RANK", 3)
# "Every agent is a genius" is enforced as a computed invariant, not a slogan:
# deterministic re-genesis until the Genius Index clears this floor.
GENIUS_FLOOR = _float("OMNICORP_GENIUS_FLOOR", 90.0)
GENESIS_ATTEMPTS = _int("OMNICORP_GENESIS_ATTEMPTS", 512)

# ------------------------------------------------------------------ memory ---
HOLO_DIM = _int("OMNICORP_HOLO_DIM", 512)          # fixed 512 bytes / brain
ENGRAM_ZLIB_LEVEL = _int("OMNICORP_ZLIB", 9)
SALIENT_PER_BRAIN = _int("OMNICORP_SALIENT", 64)   # verbatim traces kept
REGEN_WINDOW = _int("OMNICORP_REGEN_WINDOW", 100_000_000)  # derivable traces

# --------------------------------------------------------------- cognition ---
COUNCIL_MIN = _int("OMNICORP_COUNCIL_MIN", 3)
COUNCIL_MAX = _int("OMNICORP_COUNCIL_MAX", 5)
DEFAULT_TASK_FORCE = _int("OMNICORP_TASK_FORCE", 9)
AGENT_CACHE_SIZE = _int("OMNICORP_CACHE", 4096)

# ------------------------------------------------------------------ storage ---
DATA_DIR = Path(
    os.environ.get(
        "OMNICORP_HOME",
        str(Path.home() / ".omnicorp"),
    )
).expanduser()

DB_PATH = DATA_DIR / "omnicorp.db"
LEDGER_PATH = DATA_DIR / "ledger.jsonl"
CHECKPOINT_PATH = DATA_DIR / "checkpoint.json"

# ------------------------------------------------------------------ server ---
HOST = os.environ.get("OMNICORP_HOST", "0.0.0.0")
PORT = _int("OMNICORP_PORT", 8020)
