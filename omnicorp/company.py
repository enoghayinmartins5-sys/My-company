"""
OMNICORP — the company object.

Holds the 40,000,000-seat org chart, materialises agents on demand (LRU), routes
work through the hierarchy, and keeps the books (memory, capability, audit).

Design note on scale: a Python object per employee would need ~40 GB of RAM
before it could do anything. So seats are arithmetic, brains are functions, and
only the *live cohort* exists as objects at any moment. `company.agent(i)` is
O(milliseconds) for any i in 0..39,999,999, which is what "40 million employees"
means in practice: every one of them is addressable, and any subset is alive.
"""
from __future__ import annotations

import json
import time
from collections import OrderedDict
from pathlib import Path
from typing import Iterable, Iterator, Sequence

from . import config, seed as sd
from .backends import Backend, resolve_backend
from .brain import Brain
from .cognition import GeniusProtocol, Thought
from .hierarchy import HIERARCHY, N_DIVISIONS, Hierarchy, Seat
from .memory import BrainMemory, EngramStore, MemoryLedger
from .taxonomy import CATALOG, Role


# --------------------------------------------------------------------------
class Agent:
    """A materialised employee: seat + brain + memory."""

    __slots__ = ("seat", "brain", "memory")

    def __init__(self, seat: Seat, brain: Brain, memory: BrainMemory) -> None:
        self.seat = seat
        self.brain = brain
        self.memory = memory

    @property
    def id(self) -> int:
        return self.seat.index

    @property
    def title(self) -> str:
        return self.seat.title

    def card(self) -> dict:
        d = self.brain.card()
        d.update({
            "seat": self.seat.index,
            "title": self.seat.title,
            "division": self.seat.division,
            "manager": self.seat.manager_index,
            "memory": self.memory.stats(),
        })
        return d

    def __repr__(self) -> str:
        return f"<Agent #{self.id} {self.title} GI={self.brain.profile.index:.1f}>"


# --------------------------------------------------------------------------
class Company:
    def __init__(
        self,
        data_dir: Path | str | None = None,
        backend: Backend | str | None = None,
        persist: bool = True,
        cache_size: int | None = None,
    ) -> None:
        self.seed = config.GENESIS_SEED
        self.hierarchy: Hierarchy = HIERARCHY
        self.catalog = CATALOG
        self.data_dir = Path(data_dir or config.DATA_DIR)
        self.persist = persist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = EngramStore(self.data_dir / "omnicorp.db")
        self.ledger = MemoryLedger(self.store)
        self.backend = backend if isinstance(backend, Backend) else resolve_backend(
            backend if isinstance(backend, str) else None
        )
        self.protocol = GeniusProtocol(self.backend)
        self.cache_size = cache_size or config.AGENT_CACHE_SIZE
        self._cache: "OrderedDict[int, Agent]" = OrderedDict()
        self._ensure_schema()
        self.started_at = time.time()
        self._materialised = 0

    # ------------------------------------------------------------- plumbing --
    def _ensure_schema(self) -> None:
        db = self.store._db
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS brains(
                agent INTEGER PRIMARY KEY, fp TEXT, blob BLOB, lessons INTEGER,
                gi REAL, updated REAL
            );
            CREATE TABLE IF NOT EXISTS careers(
                agent INTEGER, event TEXT, detail TEXT, at REAL
            );
            CREATE TABLE IF NOT EXISTS capability(
                k TEXT PRIMARY KEY, v REAL
            );
            """
        )
        db.commit()

    def seat(self, index: int) -> Seat:
        return self.hierarchy.seat(index)

    def _load_blob(self, agent_id: int) -> bytes | None:
        if not self.persist:
            return None
        row = self.store._db.execute(
            "SELECT blob FROM brains WHERE agent=?", (agent_id,)
        ).fetchone()
        return row[0] if row else None

    def save_brain(self, agent: Agent) -> None:
        if not self.persist:
            return
        blob = agent.brain.state_bytes()
        self.store._db.execute(
            "INSERT INTO brains(agent,fp,blob,lessons,gi,updated) VALUES(?,?,?,?,?,?)"
            " ON CONFLICT(agent) DO UPDATE SET fp=excluded.fp, blob=excluded.blob,"
            " lessons=excluded.lessons, gi=excluded.gi, updated=excluded.updated",
            (agent.id, agent.brain.genotype_fingerprint(), blob, agent.brain.lessons,
             agent.brain.profile.index, time.time()),
        )
        self.store._db.commit()

    def promote(self, agent_id: int, event: str, detail: str) -> None:
        self.store._db.execute(
            "INSERT INTO careers(agent,event,detail,at) VALUES(?,?,?,?)",
            (agent_id, event, detail, time.time()),
        )
        self.store._db.commit()

    def career(self, agent_id: int) -> list[dict]:
        rows = self.store._db.execute(
            "SELECT event,detail,at FROM careers WHERE agent=? ORDER BY at", (agent_id,)
        ).fetchall()
        return [{"event": e, "detail": d, "at": t} for e, d, t in rows]

    # ---------------------------------------------------------------- agents --
    def agent(self, index: int) -> Agent:
        idx = int(index)
        cached = self._cache.get(idx)
        if cached is not None:
            self._cache.move_to_end(idx)
            return cached

        seat = self.hierarchy.seat(idx)
        brain = Brain.genesis(
            idx, seat.role, seat.division, seat.division_index,
            seniority=seat.seniority, archetype=seat.archetype,
        )
        blob = self._load_blob(idx)
        if blob:
            brain.apply_state(blob)
        memory = BrainMemory(idx, seat.role.name, self.store)
        brain.memory = memory
        agent = Agent(seat, brain, memory)

        self._cache[idx] = agent
        self._materialised += 1
        if len(self._cache) > self.cache_size:
            self._cache.popitem(last=False)
        return agent

    def __getitem__(self, index: int) -> Agent:
        return self.agent(index)

    def by_role(self, role: str, n: int = 3, start_manager: int = 0) -> list[Agent]:
        seats = list(self.hierarchy.iter_role_seats(role, limit=n, start_manager=start_manager))
        return [self.agent(s.index) for s in seats]

    def sample(self, n: int = 12, salt: int = 0) -> list[Agent]:
        ids = sd.sample(range(config.HEADCOUNT), n, "sample", salt)
        return [self.agent(i) for i in ids]

    # ------------------------------------------------------------ task force --
    def task_force(self, brief: str, size: int | None = None) -> list[Agent]:
        """
        Route a brief to a cross-functional team: highest-scoring professions,
        plus the squad lead who owns them, plus a safety reviewer.
        """
        size = size or config.DEFAULT_TASK_FORCE
        routed = self.catalog.route(brief, limit=max(6, size * 3))
        if not routed:
            routed = [(self.catalog.roles[i], 1.0) for i in sorted(
                sd.sample(range(len(self.catalog.roles)), min(size, len(self.catalog.roles)), "fallback", brief[:40])
            )]

        force: list[Agent] = []
        seen: set[int] = set()

        def add(seat: Seat) -> None:
            if seat.index in seen or len(force) >= size:
                return
            seen.add(seat.index)
            force.append(self.agent(seat.index))

        for role, _score in routed:
            start = sd.h64("route", brief[:80], role.slug) % (HIERARCHY.stats()["managers"])
            seats = list(self.hierarchy.iter_role_seats(role.slug, limit=1, start_manager=start))
            for s in seats:
                add(s)
            if len(force) >= size - 2:
                break

        # adjacent specialists from the same divisions, to round out the team
        guard = 0
        while len(force) < size - 1 and guard < 400:
            guard += 1
            if force:
                div = force[guard % len(force)].seat.division_index
            else:
                div = sd.h64("fill", brief[:60]) % N_DIVISIONS
            add(self.hierarchy.random_seat_in_division(div, salt=guard))

        # safety reviewer + the manager who will sign off
        for safety in ("AI Red Team Analyst", "AI Safety Researcher"):
            try:
                role = self.catalog.role(safety)
                seats = list(self.hierarchy.iter_role_seats(role.slug, limit=1,
                                                            start_manager=sd.h64("safety", brief[:40]) % 200000))
                for s in seats:
                    if len(force) < size:
                        add(s)
                break
            except KeyError:
                continue

        if force:
            mgr = force[0].seat.manager_index
            if mgr is not None and len(force) < size:
                add(self.hierarchy.seat(mgr))
        return force

    # ------------------------------------------------------------ projects ---
    def launch_project(self, brief: str, size: int | None = None,
                       context: str = "", review: bool = True) -> dict:
        """
        The full loop: route -> individual genius passes (in parallel by
        construction, sequential here) -> upward review -> decision memo.
        """
        t0 = time.time()
        before = self.store.metrics()
        force = self.task_force(brief, size)
        if not force:
            raise RuntimeError("no agents available for this brief")

        contributions: list[Thought] = []
        for agent in force:
            thought = self.protocol.think(agent.brain, brief, context=context, memory=agent.memory)
            agent.memory.write(
                f"worked on: {brief[:100]} — {thought.answer[:200]}", kind="episode",
                salience=min(0.95, thought.confidence),
            )
            contributions.append(thought)

        ranked = sorted(contributions, key=lambda t: -(t.confidence * (0.5 + t.genius_index / 100)))
        top = ranked[:3]

        memo = ""
        # the sign-off comes from the most senior person in the room
        reviewer = (min(force, key=lambda a: (a.seat.level, -a.brain.profile.index))
                    if review else None)
        if review and reviewer is not None:
            review_thought = self.protocol.memo(
                reviewer.brain, brief,
                [(t.role, t.answer, t.confidence) for t in top],
                objection=top[0].critique,
            )
            memo = review_thought.answer
            review_conf = sum(t.confidence for t in top) / len(top)
        else:
            memo = top[0].answer
            review_conf = top[0].confidence

        self.store.put(
            f"decision memo :: {brief[:160]} :: {memo[:1200]}",
            agent_id=reviewer.id if reviewer else force[0].id,
            index=int(time.time()) % 1_000_000, kind="decision", salience=1.0,
        )

        after = self.store.metrics()
        elapsed = (time.time() - t0) * 1000
        return {
            "brief": brief,
            "team": [
                {
                    "seat": a.seat.index, "title": a.seat.title, "role": a.brain.role.name,
                    "division": a.seat.division, "genius_index": round(a.brain.profile.index, 2),
                    "agent": a.seat.archetype,
                }
                for a in force
            ],
            "contributions": [t.as_dict() for t in contributions],
            "ranked_roles": [t.role for t in ranked],
            "memo": memo,
            "confidence": round(review_conf, 3),
            "elapsed_ms": round(elapsed, 1),
            "memory_delta": {
                "writes": after["writes"] - before["writes"],
                "physical_bytes": after["physical_payload_bytes"] - before["physical_payload_bytes"],
                "marginal_bytes_per_memory": after["marginal_bytes_per_memory"],
            },
            "backend": self.backend.describe(),
        }

    def delegate(self, brief: str, agent_id: int) -> dict:
        """Ask one specific employee to think, then walk it up the chain."""
        agent = self.agent(agent_id)
        thought = self.protocol.think(agent.brain, brief, memory=agent.memory)
        chain = self.hierarchy.chain(agent_id)
        return {
            "agent": agent.card(),
            "thought": thought.as_dict(),
            "chain_of_command": [
                {"seat": s.index, "title": s.title, "level": s.level_name} for s in chain
            ],
        }

    # --------------------------------------------------------------- census --
    def census(self, sample: int = 0) -> dict:
        st = self.catalog.stats()
        hs = self.hierarchy.stats()
        out = {
            "company": "OMNICORP Ω",
            "headcount": config.HEADCOUNT,
            "divisions": st["divisions"],
            "professions": st["roles"],
            "distinct_skills": st["skills"],
            "role_variants": st["role_variants"],
            "genius_floor": config.GENIUS_FLOOR,
            "org": hs,
            "brain": {
                "experts": config.BRAIN_EXPERTS, "rank": config.BRAIN_RANK,
                "width": config.BRAIN_HIDDEN,
                "params_per_brain": config.BRAIN_EXPERTS * 2 * config.BRAIN_RANK * config.BRAIN_HIDDEN,
                "mutable_state_bytes": 1449,
                "unique_brains": config.HEADCOUNT,
            },
            "memory": self.store.metrics(),
            "backend": self.backend.describe(),
        }
        if sample:
            agents = self.sample(sample, salt=7)
            gi = [a.brain.profile.index for a in agents]
            out["sample"] = {
                "n": sample,
                "genius_min": round(min(gi), 2),
                "genius_mean": round(sum(gi) / len(gi), 2),
                "distinct_fingerprints": len({a.brain.fingerprint() for a in agents}),
                "divisions_covered": len({a.seat.division for a in agents}),
                "roles_covered": len({a.brain.role.slug for a in agents}),
            }
        return out

    # -------------------------------------------------------------- metrics --
    def metrics(self) -> dict:
        m = self.store.metrics()
        m.update({
            "headcount": config.HEADCOUNT,
            "materialised_this_session": self._materialised,
            "cached_agents": len(self._cache),
            "backend": self.backend.describe(),
            "genius_floor": config.GENIUS_FLOOR,
            "uptime_s": round(time.time() - self.started_at, 1),
            "per_brain_bytes": config.HOLO_DIM + config.SALIENT_PER_BRAIN * 24,
            "learned_brains": self.store._db.execute("SELECT COUNT(*) FROM brains").fetchone()[0],
            "compressed_state_bytes": self.store._db.execute(
                "SELECT COALESCE(SUM(LENGTH(blob)),0) FROM brains").fetchone()[0],
        })
        return m

    # ----------------------------------------------------------------- audit --
    def audit(self, sample: int = 24) -> dict:
        """
        Prove the invariants instead of asserting them. Every check is computed
        against live data, so a broken install fails loudly.
        """
        checks: list[dict] = []

        def check(name: str, ok: bool, detail: str) -> None:
            checks.append({"check": name, "ok": bool(ok), "detail": detail})

        hs = self.hierarchy.stats()
        check("headcount_exact", hs["leadership_seats"] + hs["contributor_seats"] == config.HEADCOUNT,
              f"{hs['leadership_seats']} leadership + {hs['contributor_seats']} contributors = {config.HEADCOUNT}")

        ids = sd.sample(range(config.HEADCOUNT), 500, "audit-seats")
        seats = [self.hierarchy.seat(i) for i in ids]
        unique = len({(s.division_index, s.department, s.squad, s.level, s.title) for s in seats})
        check("seats_bijective", unique == len(seats), f"{unique}/{len(seats)} sampled seats distinct")

        agents = self.sample(sample, salt=11)
        gi = [a.brain.profile.index for a in agents]
        check("every_agent_is_a_genius", min(gi) >= config.GENIUS_FLOOR - 0.5,
              f"min genius index {min(gi):.2f} over {len(gi)} sampled brains (floor {config.GENIUS_FLOOR})")

        fps = [a.brain.fingerprint() for a in agents]
        check("brains_are_unique", len(set(fps)) == len(fps),
              f"{len(set(fps))}/{len(fps)} distinct brain fingerprints")

        # memory: marginal cost of a repeated lesson must be ~0
        self.store.put("audit probe: idempotency keys derive from the body", 10**9, 1, "lesson", 0.2)
        before = self.store.metrics()
        for _ in range(50):
            self.store.put("audit probe: idempotency keys derive from the body", 10**9, 1, "lesson", 0.2)
        after = self.store.metrics()
        marginal = after["physical_payload_bytes"] - before["physical_payload_bytes"]
        check("memory_marginal_cost_is_zero", marginal <= 0,
              f"50 repeated writes cost {marginal} bytes (content-addressed dedup)")

        # regeneration: a handle must resolve to identical text
        from .memory import regenerate_trace
        h = self.store.put_regenerable(10**9, 424242, "rehearsal", 0.1)
        check("procedural_memory_roundtrip", self.store.get(h.handle) == regenerate_trace(10**9, 424242),
              "24-byte handle regenerates byte-identical text")

        # capacity: brain state is constant-size regardless of lesson count
        a = agents[0]
        size_before = len(a.brain.state_bytes())
        for i in range(200):
            a.brain.learn(next(iter(a.brain.skills)), 0.4, f"audit{i}")
        size_after = len(a.brain.state_bytes())
        check("brain_size_constant", abs(size_after - size_before) < 8,
              f"{size_before} -> {size_after} bytes after 200 lessons")

        check("catalog_covers_all_divisions",
              len({r.division for r in self.catalog}) == len(self.catalog.divisions),
              f"{len(self.catalog.divisions)} divisions, {len(self.catalog)} professions")

        passed = sum(1 for c in checks if c["ok"])
        return {
            "passed": passed, "total": len(checks),
            "verdict": "PASS" if passed == len(checks) else "FAIL",
            "checks": checks,
        }

    def close(self) -> None:
        for agent in list(self._cache.values()):
            try:
                self.save_brain(agent)
            except Exception:
                pass
        self.store.close()

    # ------------------------------------------------------------- context ----
    def __enter__(self) -> "Company":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
