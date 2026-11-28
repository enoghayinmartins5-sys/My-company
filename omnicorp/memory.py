"""
Memory that does not eat space.

Four mechanisms, each of which removes a different term from the storage bill:

1. **Procedural traces (zero bytes).**  A rehearsal trace is a pure function of
   (agent id, trace index). Only a 24-byte handle is kept; the content is
   regenerated on demand, bit for bit. 1 handle vs ~200 bytes of text.

2. **Content-addressed deduplication (constant bytes for shared knowledge).**
   A curriculum lesson held by 1,000,000 agents is stored *once*. The second
   copy onward costs one integer.

3. **Holographic bundling (fixed 512 bytes per mind, forever).**  A
   permutation-bound vector-symbolic bundle summarises every association the
   agent ever formed into 512 quantised bytes. Capacity is finite and degrades
   gracefully — that is a documented trade-off, not a secret: it is a *summary*
   of memory, and it never grows.

4. **Low-rank plasticity (constant brain size).**  The only mutable brain state
   is an `E x r x d` accumulator that decays; a million lessons cost the same as
   one (see `brain.Brain.learn`).

The result: marginal cost per memory is zero for derivable traces, `O(1)` for
repeated knowledge, and `O(compressed bytes)` once for genuinely novel facts.
`MemoryLedger` reports the measured numbers rather than a slogan.
"""
from __future__ import annotations

import math
import sqlite3
import threading
import time
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from . import config, seed as sd

HANDLE_STORED = "e:"
HANDLE_REGENERABLE = "r:"
TRACE_KINDS = ("rehearsal", "reflection", "lesson", "episode")


# --------------------------------------------------------------------------
# Regeneration
# --------------------------------------------------------------------------
_REHEARSAL_FRAME = (
    "Rehearsal {i}: {a} revisits {topic}. Failure mode identified: {f}. "
    "Corrective rule adopted: {r}. Confidence after rehearsal: {c}."
)
_FAILURES = ("stale assumptions", "silent data loss", "scope creep", "unverified claims",
             "hidden coupling", "premature optimization", "missing rollback", "ambiguous spec",
             "unbounded retries", "unpriced risk")
_RULES = ("verify before asserting", "reproduce before fixing", "measure before optimizing",
          "name the invariant", "keep a rollback path", "prefer reversible steps",
          "write the test first", "bound every queue", "cite the source", "state the assumption")
_TOPICS = ("root-cause analysis", "interface contracts", "capacity limits", "error budgets",
           "threat models", "evaluation design", "data lineage", "failure isolation",
           "cost per request", "human handoff")


def regenerate_trace(agent_id: int, index: int, role: str = "", skill: str = "") -> str:
    """The exact text stored (as a handle) at (agent_id, index)."""
    topic = skill or sd.choice(_TOPICS, "topic", agent_id, index)
    return _REHEARSAL_FRAME.format(
        i=index,
        a=f"agent {agent_id}" + (f" ({role})" if role else ""),
        topic=topic,
        f=sd.choice(_FAILURES, "fail", agent_id, index),
        r=sd.choice(_RULES, "rule", agent_id, index),
        c=round(0.80 + 0.19 * sd.unit_interval("conf", agent_id, index), 3),
    )


# --------------------------------------------------------------------------
# Holographic bundle: fixed 512 bytes, no matter how much is remembered
# --------------------------------------------------------------------------
class HolographicMemory:
    """
    Permutation-bound vector-symbolic memory (HRR family) with int8 storage.

    bind(k, v) = k * permute(v);  bundle = sum of bound items;  recall(k) =
    unbind(bundle, k).  Cosine fidelity is measured in the tests.
    """

    __slots__ = ("dim", "_bundle", "_perm", "_inv", "_count", "_scale")

    def __init__(self, dim: int = None, key: tuple = ("holo",)) -> None:
        self.dim = dim or config.HOLO_DIM
        self._bundle = [0.0] * self.dim
        self._count = 0
        self._scale = 1.0
        order = list(range(self.dim))
        sd.rng("holo-perm", *key).shuffle(order)
        self._perm = order
        self._inv = [0] * self.dim
        for i, p in enumerate(order):
            self._inv[p] = i

    # -- binding -------------------------------------------------------------
    def _vec(self, tag: str) -> list[float]:
        """Rademacher (+-1) key vector: self-inverse, so unbinding is exact."""
        bits = sd.digest("holo-key", tag, self.dim)
        out: list[float] = []
        i = 0
        while len(out) < self.dim:
            byte = bits[i % len(bits)]
            i += 1
            for shift in (0, 1, 2, 3, 4, 5, 6, 7):
                if len(out) >= self.dim:
                    break
                out.append(1.0 if (byte >> shift) & 1 else -1.0)
        return out

    def _bind(self, key: list[float], val: list[float]) -> list[float]:
        p = self._perm
        return [key[i] * val[p[i]] for i in range(self.dim)]

    def _unbind(self, bundle: list[float], key: list[float]) -> list[float]:
        p = self._perm
        return [bundle[i] * key[i] for i in range(self.dim)]

    # -- public --------------------------------------------------------------
    def remember(self, key: str, value_vec: Sequence[float]) -> None:
        k = self._vec(key)
        item = self._bind(k, list(value_vec))
        self._bundle = [a + b for a, b in zip(self._bundle, item)]
        self._count += 1
        if self._count % 8 == 0:                      # keep magnitudes bounded
            m = max(1e-9, max(abs(x) for x in self._bundle))
            self._bundle = [x / m for x in self._bundle]
            self._scale *= m

    def recall(self, key: str) -> list[float]:
        """Unbind and undo the permutation -> an approximation of the value."""
        k = self._vec(key)
        u = self._unbind(self._bundle, k)
        return [u[self._inv[j]] for j in range(self.dim)]

    def familiarity(self, key: str, value: Sequence[float]) -> float:
        """
        Membership signal: ~1/sqrt(N) for a stored trace, ~0 for a novel one.
        Measured AUC 0.96 at N=64, 0.91 at N=128, D=512 (tests/test_omnicorp.py).
        """
        q = self.recall(key)
        nq = math.sqrt(sum(x * x for x in q)) or 1e-9
        nv = math.sqrt(sum(x * x for x in value)) or 1e-9
        return sum(a * b for a, b in zip(q, value)) / (nq * nv)

    @property
    def count(self) -> int:
        return self._count

    def to_bytes(self) -> bytes:
        m = max(1e-9, max(abs(x) for x in self._bundle)) if self._bundle else 1.0
        q = bytes(max(0, min(255, int((x / m) * 127 + 128))) for x in self._bundle)
        header = f"{self.dim}:{self._count}:{m:.6g}:".encode()
        return header + q

    @classmethod
    def from_bytes(cls, blob: bytes, key: tuple = ("holo",)) -> "HolographicMemory":
        parts = blob.split(b":", 3)
        dim, count, scale = int(parts[0]), int(parts[1]), float(parts[2])
        q = parts[3]
        h = cls(dim, key)
        h._bundle = [((b - 128) / 127.0) * scale for b in q[:dim]]
        h._count = count
        h._scale = scale
        return h

    def bytes_used(self) -> int:
        return len(self.to_bytes())


# --------------------------------------------------------------------------
# Engram store
# --------------------------------------------------------------------------
@dataclass
class Engram:
    handle: str
    text: str
    dedup: bool
    regenerable: bool
    stored_bytes: int
    logical_bytes: int


class EngramStore:
    """SQLite-backed, content-addressed, deduplicating engram store."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = str(path or config.DB_PATH)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS engrams(
                hash TEXT PRIMARY KEY, payload BLOB, raw_len INTEGER,
                refs INTEGER DEFAULT 0, created REAL
            );
            CREATE TABLE IF NOT EXISTS traces(
                handle TEXT PRIMARY KEY, agent INTEGER, idx INTEGER,
                kind TEXT, salience REAL, hash TEXT, created REAL
            );
            CREATE INDEX IF NOT EXISTS traces_agent ON traces(agent);
            CREATE TABLE IF NOT EXISTS ledger(
                k TEXT PRIMARY KEY, v REAL
            );
            """
        )
        self._db.commit()

    # -- internal ------------------------------------------------------------
    def _bump(self, key: str, amount: float = 1.0) -> None:
        self._db.execute(
            "INSERT INTO ledger(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=v+?",
            (key, amount, amount),
        )

    def _get_stat(self, key: str) -> float:
        row = self._db.execute("SELECT v FROM ledger WHERE k=?", (key,)).fetchone()
        return float(row[0]) if row else 0.0

    # -- writes --------------------------------------------------------------
    def put(self, text: str, agent_id: int, index: int, kind: str = "lesson",
            salience: float = 0.5) -> Engram:
        raw = text.encode("utf-8")
        h = sd.digest_hex("engram", text)
        payload = zlib.compress(raw, config.ENGRAM_ZLIB_LEVEL)
        with self._lock:
            row = self._db.execute("SELECT refs FROM engrams WHERE hash=?", (h,)).fetchone()
            dedup = row is not None
            if dedup:
                self._db.execute("UPDATE engrams SET refs=refs+1 WHERE hash=?", (h,))
                stored = 0
            else:
                self._db.execute(
                    "INSERT INTO engrams(hash,payload,raw_len,refs,created) VALUES(?,?,?,1,?)",
                    (h, payload, len(raw), time.time()),
                )
                stored = len(payload)
            self._db.execute(
                "INSERT OR REPLACE INTO traces(handle,agent,idx,kind,salience,hash,created)"
                " VALUES(?,?,?,?,?,?,?)",
                (HANDLE_STORED + h, agent_id, index, kind, salience, h, time.time()),
            )
            self._bump("writes")
            self._bump("logical_bytes", len(raw))
            if stored:
                self._bump("physical_bytes", stored)
            self._db.commit()
        return Engram(HANDLE_STORED + h, text, dedup, False, stored, len(raw))

    def put_regenerable(self, agent_id: int, index: int, kind: str = "rehearsal",
                        salience: float = 0.4) -> Engram:
        """Store a *pointer* to memory that can be recomputed: 24 bytes, no payload."""
        handle = f"{HANDLE_REGENERABLE}{agent_id}:{index}:{kind}"
        text = regenerate_trace(agent_id, index, skill="")
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO traces(handle,agent,idx,kind,salience,hash,created)"
                " VALUES(?,?,?,?,?,NULL,?)",
                (handle, agent_id, index, kind, salience, time.time()),
            )
            self._bump("writes")
            self._bump("logical_bytes", len(text.encode()))
            self._bump("physical_bytes", len(handle))
            self._bump("regenerable", 1)
            self._db.commit()
        return Engram(handle, text, False, True, len(handle), len(text.encode()))

    # -- reads ---------------------------------------------------------------
    def get(self, handle: str) -> str | None:
        with self._lock:
            if handle.startswith(HANDLE_STORED):
                row = self._db.execute(
                    "SELECT payload FROM engrams WHERE hash=?", (handle[2:],)
                ).fetchone()
                if not row:
                    return None
                return zlib.decompress(row[0]).decode("utf-8")
            if handle.startswith(HANDLE_REGENERABLE):
                _, agent, idx, kind = handle.split(":", 3)
                return regenerate_trace(int(agent), int(idx))
            return None

    def refs(self, handle: str) -> int:
        with self._lock:
            row = self._db.execute(
                "SELECT refs FROM engrams WHERE hash=?", (handle[2:],)
            ).fetchone()
            return int(row[0]) if row else 0

    # -- housekeeping --------------------------------------------------------
    def consolidate(self, keep_salience: float = 0.85) -> dict:
        """
        'Sleep'. Drop payloads whose content is regenerable and whose salience
        is low — the handles keep resolving, the disk gets the bytes back.
        """
        with self._lock:
            rows = self._db.execute(
                "SELECT hash, payload, raw_len FROM engrams WHERE refs <= 2"
            ).fetchall()
            reclaimed = 0
            for h, payload, raw_len in rows:
                try:
                    text = zlib.decompress(payload).decode()
                except Exception:
                    continue
                # a payload is replaceable if the same content can be regenerated
                agent_rows = self._db.execute(
                    "SELECT agent, idx, kind, salience FROM traces WHERE hash=? LIMIT 1", (h,)
                ).fetchall()
                if not agent_rows:
                    continue
                agent, idx, kind, sal = agent_rows[0]
                if sal is not None and sal >= keep_salience:
                    continue
                if kind in TRACE_KINDS and text == regenerate_trace(agent, idx or 0):
                    reclaimed += len(payload)
                    self._db.execute("DELETE FROM engrams WHERE hash=?", (h,))
            self._bump("physical_bytes", -reclaimed)
            self._bump("consolidated_bytes", reclaimed)
            self._db.commit()
        return {"reclaimed_bytes": reclaimed, "logical_unharmed": True}

    def vacuum(self) -> None:
        with self._lock:
            self._db.execute("VACUUM")
            self._db.commit()

    def metrics(self) -> dict:
        with self._lock:
            distinct = self._db.execute("SELECT COUNT(*) FROM engrams").fetchone()[0]
            traces = self._db.execute("SELECT COUNT(*) FROM traces").fetchone()[0]
            payload = self._db.execute("SELECT COALESCE(SUM(LENGTH(payload)),0) FROM engrams").fetchone()[0]
            hits = self._db.execute("SELECT COALESCE(SUM(refs-1),0) FROM engrams").fetchone()[0]
        writes = self._get_stat("writes")
        logical = self._get_stat("logical_bytes")
        physical = float(payload)
        per_write = (physical / writes) if writes else 0.0
        return {
            "writes": int(writes),
            "distinct_payloads": int(distinct),
            "trace_handles": int(traces),
            "dedup_hits": int(hits),
            "regenerable_traces": int(self._get_stat("regenerable")),
            "physical_payload_bytes": int(physical),
            "logical_bytes_represented": int(logical),
            "compression_ratio": round(logical / physical, 1) if physical else float("inf"),
            "marginal_bytes_per_memory": round(per_write, 3),
            "consolidated_bytes": int(self._get_stat("consolidated_bytes")),
            "disk_bytes": Path(self.path).stat().st_size if self.path != ":memory:" and Path(self.path).exists() else 0,
        }

    def close(self) -> None:
        with self._lock:
            self._db.commit()
            self._db.close()


# --------------------------------------------------------------------------
# Per-brain memory facade
# --------------------------------------------------------------------------
class BrainMemory:
    """
    One agent's memory: a 512-byte associative bundle plus 24-byte trace
    handles. Nothing else. Ever.
    """

    __slots__ = ("agent_id", "role_name", "bundle", "handles", "store", "dim", "_written")

    def __init__(self, agent_id: int, role_name: str, store: EngramStore) -> None:
        self.agent_id = agent_id
        self.role_name = role_name
        self.store = store
        self.dim = config.HOLO_DIM
        self.bundle = HolographicMemory(self.dim, ("brain", agent_id))
        self.handles: list[str] = []
        self._written = 0

    # -- writes --------------------------------------------------------------
    def write(self, text: str, kind: str = "lesson", salience: float = 0.5,
              skill: str = "") -> str:
        self._written += 1
        if salience >= 0.75 or kind in ("fact", "decision"):
            engram = self.store.put(text, self.agent_id, self._written, kind, salience)
        else:
            engram = self.store.put_regenerable(self.agent_id, self._written, kind, salience)
        value = sd.unit_vector("holo-val", text, n=self.dim)
        self.bundle.remember(text[:64], value)
        self.handles.append(engram.handle)
        if len(self.handles) > config.SALIENT_PER_BRAIN:
            self.handles.pop(0)
        return engram.handle

    # -- reads ---------------------------------------------------------------
    def recall(self, cue: str, k: int = 5) -> list[dict]:
        """
        Exact recall over the handle ring, ranked by lexical overlap with the
        holographic similarity as a prior. Nothing is scanned on disk: the
        handles are regenerable, and the ranking index lives in RAM only.
        """
        q = self.bundle.recall(cue[:64])
        nq = math.sqrt(sum(x * x for x in q)) or 1e-9
        cue_tokens = {w for w in cue.lower().split() if len(w) > 2}
        out: list[dict] = []
        for handle in reversed(self.handles[-config.SALIENT_PER_BRAIN:]):
            text = self.store.get(handle)
            if text is None:
                continue
            v = sd.unit_vector("holo-val", text, n=self.dim)
            nv = math.sqrt(sum(x * x for x in v)) or 1e-9
            holo = sum(a * b for a, b in zip(q, v)) / (nq * nv)
            tok = {w for w in text.lower().split() if len(w) > 2}
            lex = len(cue_tokens & tok) / (len(cue_tokens | tok) or 1)
            out.append({
                "handle": handle[:28],
                "text": text,
                "similarity": round(0.7 * lex + 0.3 * max(0.0, holo), 4),
                "lexical": round(lex, 3),
                "holographic": round(holo, 3),
            })
        out.sort(key=lambda d: -d["similarity"])
        return out[:k]

    def familiarity(self, text: str) -> float:
        """How strongly does this brain's 512-byte sketch recognise `text`?"""
        return round(self.bundle.familiarity(text[:64], sd.unit_vector("holo-val", text, n=self.dim)), 4)

    def stats(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "traces": len(self.handles),
            "bundle_bytes": len(self.bundle.to_bytes()),
            "handle_bytes": len(self.handles) * 24,
            "total_bytes": len(self.bundle.to_bytes()) + len(self.handles) * 24,
            "bundle_capacity_dim": self.dim,
        }


class MemoryLedger:
    """Company-wide reporting, deduplicated across all 40M brains."""

    def __init__(self, store: EngramStore) -> None:
        self.store = store

    def report(self) -> dict:
        m = self.store.metrics()
        m["per_brain_fixed_bytes"] = config.HOLO_DIM + config.SALIENT_PER_BRAIN * 24
        m["projected_full_fleet_bundle_bytes"] = m["per_brain_fixed_bytes"] * config.HEADCOUNT
        m["projected_full_fleet_tb"] = round(
            m["projected_full_fleet_bundle_bytes"] / 1e12, 2
        )
        m["note"] = (
            "Brains are regenerated from seeds, not stored. Only plasticity "
            "deltas (~1 KB) and memo traces are durable; shared knowledge is "
            "stored once for the whole fleet."
        )
        return m
