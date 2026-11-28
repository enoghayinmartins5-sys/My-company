"""
Deterministic genesis primitives.

The core idea that makes a 40,000,000-agent company possible on a laptop:
**a brain is a pure function of its seed**. Nothing about an agent has to be
stored as a blob — it can be re-derived, bit for bit, from
(genesis_seed, agent_id, role, attempt) in microseconds.

That is the foundation of the "memory that costs no space" claim: anything
derivable is not stored at all, it is addressed.
"""
from __future__ import annotations

import hashlib
import random
from typing import Iterable, Sequence

_MASK = (1 << 64) - 1
_SEP = b"\x1f"


def _pack(parts: Sequence[object]) -> bytes:
    return _SEP.join(str(p).encode("utf-8") for p in parts)


def digest(*parts: object) -> bytes:
    """32-byte SHA-256 over a canonical encoding of `parts`."""
    return hashlib.sha256(_pack(parts)).digest()


def digest_hex(*parts: object) -> str:
    return digest(*parts).hex()


def h64(*parts: object) -> int:
    """Stable 64-bit integer from any tuple of values."""
    return int.from_bytes(digest(*parts)[:8], "big")


def rng(*parts: object) -> random.Random:
    """A `random.Random` whose entire stream is fixed by `parts`."""
    return random.Random(h64(*parts))


def _block(prefix: bytes, counter: int) -> bytes:
    return hashlib.sha256(prefix + counter.to_bytes(8, "big")).digest()


def floats(*parts: object, n: int = 0, lo: float = -1.0, hi: float = 1.0) -> list[float]:
    """Counter-mode SHA-256 expansion into `n` deterministic floats."""
    prefix = digest(*parts)
    span = hi - lo
    out: list[float] = []
    counter = 0
    while len(out) < n:
        block = _block(prefix, counter)
        for i in range(0, 32, 4):
            if len(out) >= n:
                break
            u = int.from_bytes(block[i:i + 4], "big") / 0xFFFFFFFF
            out.append(lo + u * span)
        counter += 1
    return out


def ints(*parts: object, n: int = 0, lo: int = 0, hi: int = 100) -> list[int]:
    """Deterministic integers in [lo, hi]."""
    raw = floats(*parts, n=n)
    span = hi - lo + 1
    return [lo + int(abs(x) * span) % span for x in raw]


def gauss(*parts: object, n: int = 0, mu: float = 0.0, sigma: float = 1.0) -> list[float]:
    """Deterministic approximately-normal samples (sum of 4 uniforms)."""
    raw = floats(*parts, n=n * 4)
    out = []
    for i in range(n):
        a, b, c, d = raw[4 * i:4 * i + 4]
        out.append(mu + sigma * ((a + b + c + d) / 2.0))
    return out


def unit_vector(*parts: object, n: int) -> list[float]:
    """A deterministic unit-norm vector (used for holographic binding)."""
    v = floats(*parts, n=n)
    norm = sum(x * x for x in v) ** 0.5 or 1.0
    return [x / norm for x in v]


def choice(seq: Sequence, *parts: object):
    if not seq:
        raise ValueError("choice() from empty sequence")
    return seq[h64(*parts) % len(seq)]


def sample(seq: Sequence, k: int, *parts: object) -> list:
    """Deterministic sample without replacement."""
    pool = list(seq)
    r = rng(*parts)
    k = min(k, len(pool))
    return r.sample(pool, k)


def shuffle(seq: Iterable, *parts: object) -> list:
    out = list(seq)
    rng(*parts).shuffle(out)
    return out


def unit_interval(*parts: object) -> float:
    """Deterministic float in [0, 1)."""
    return (h64(*parts) & _MASK) / float(1 << 64)
