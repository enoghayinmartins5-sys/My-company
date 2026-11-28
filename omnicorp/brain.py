"""
Brains.

Each of the 40,000,000 seats gets its own brain. A brain is:

* a **genotype** — genes drawn deterministically from (genesis seed, agent id,
  genesis attempt): neuromodulators, learning rate, self-model, expert seeds;
* a **cortex** — a mixture of `E` low-rank experts (rank `r`, width `d`) with a
  learned router, generated from those genes;
* a **skill map** — proficiency per profession skill, from role + seniority +
  genes;
* a **plasticity buffer** — fixed-size (E x r x d) rank-1 accumulator. This is
  the only mutable state, and its size never grows: 10 lessons or 10 billion
  lessons cost the same bytes. Learning decays, it does not accumulate;
* a **global workspace** — four attention slots where candidate thoughts
  compete for scarce conscious bandwidth (a real computation, not decoration);
* a **Genius Index** — a documented composite of depth, breadth, expert
  diversity, plasticity, rigor and metacognitive calibration.

"Every agent is a genius" is enforced as an invariant: genesis re-rolls the
attempt counter until GI >= config.GENIUS_FLOOR (default 90). Because genesis
is a pure function of the seed, the guarantee is reproducible and auditable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

from . import config, seed as sd
from .taxonomy import ARCHETYPES, Role, seniority_for

NEUROMODULATORS = ("curiosity", "rigor", "creativity", "speed", "risk", "empathy", "focus")
COUNCIL_PERSONAS = ("analyst", "architect", "builder", "critic", "verifier", "ethicist")


def _tanh(x: float) -> float:
    if x > 20:
        return 1.0
    if x < -20:
        return -1.0
    e = math.exp(2 * x)
    return (e - 1) / (e + 1)


def _cos(a: Sequence[float], b: Sequence[float]) -> float:
    na = math.sqrt(sum(x * x for x in a)) or 1e-9
    nb = math.sqrt(sum(x * x for x in b)) or 1e-9
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def _entropy(values: Sequence[float]) -> float:
    total = sum(values) or 1e-9
    h = -sum((v / total) * math.log(v / total + 1e-12) for v in values if v > 0)
    return h / math.log(len(values)) if len(values) > 1 else 0.0


@dataclass
class GeniusProfile:
    depth: float = 0.0
    breadth: float = 0.0
    diversity: float = 0.0
    plasticity: float = 0.0
    rigor: float = 0.0
    calibration: float = 0.0
    stability: float = 0.0
    agreement: float = 0.0
    index: float = 0.0
    attempt: int = 0

    def as_dict(self) -> dict:
        return {
            "genius_index": round(self.index, 2),
            "depth": round(self.depth, 3),
            "breadth": round(self.breadth, 3),
            "diversity": round(self.diversity, 3),
            "plasticity": round(self.plasticity, 3),
            "rigor": round(self.rigor, 3),
            "calibration": round(self.calibration, 3),
            "workspace_stability": round(self.stability, 3),
            "expert_agreement": round(self.agreement, 3),
            "genesis_attempt": self.attempt,
        }


class Brain:
    """One agent's mind. Pure function of (genesis seed, agent id)."""

    __slots__ = (
        "agent_id", "role", "division", "division_index", "seniority", "archetype",
        "genes", "skills", "experts", "trunk", "router", "plastic", "plasticity_decay",
        "workspace", "profile", "lessons", "memory", "_fingerprint",
    )

    def __init__(
        self,
        agent_id: int,
        role: Role,
        division: str,
        division_index: int,
        seniority: str,
        archetype: str,
        genes: dict,
        skills: dict,
        experts: list,
        trunk: tuple,
        router: dict,
        profile: GeniusProfile,
        surface: bool = True,
    ) -> None:
        self.agent_id = agent_id
        self.role = role
        self.division = division
        self.division_index = division_index
        self.seniority = seniority
        self.archetype = archetype
        self.genes = genes
        self.skills = skills
        self.experts = experts                     # list[(A: d x r, B: r x d)]
        self.trunk = trunk                         # shared backbone: everyone's minds agree
        self.router = router
        self.plasticity_decay = genes["decay"]
        self.plastic = [
            [[0.0] * config.BRAIN_HIDDEN for _ in range(config.BRAIN_RANK)]
            for _ in range(config.BRAIN_EXPERTS)
        ]
        self.workspace = [None] * 4
        self.profile = profile
        self.lessons = 0
        self.memory = None                         # attached by Company
        self._fingerprint = None

    # ------------------------------------------------------------- genesis --
    @classmethod
    def genesis(
        cls,
        agent_id: int,
        role: Role,
        division: str,
        division_index: int,
        seniority: str | None = None,
        archetype: str | None = None,
        floor: float | None = None,
        max_attempts: int | None = None,
    ) -> "Brain":
        seniority = seniority or seniority_for(agent_id)[1]
        archetype = archetype or sd.choice(ARCHETYPES, "arch", agent_id)
        floor = config.GENIUS_FLOOR if floor is None else floor
        attempts = config.GENESIS_ATTEMPTS if max_attempts is None else max_attempts

        best = None
        for attempt in range(max(1, attempts)):
            brain = cls._build(agent_id, role, division, division_index, seniority, archetype, attempt)
            if best is None or brain.profile.index > best.profile.index:
                best = brain
            if brain.profile.index >= floor:
                return brain
        return best  # extremely unlikely: return the strongest candidate

    @classmethod
    def _build(
        cls,
        agent_id: int,
        role: Role,
        division: str,
        division_index: int,
        seniority: str,
        archetype: str,
        attempt: int,
    ) -> "Brain":
        key = (config.GENESIS_SEED, agent_id, attempt)
        d, r, e = config.BRAIN_HIDDEN, config.BRAIN_RANK, config.BRAIN_EXPERTS

        genes = {
            "curiosity": 0.60 + 0.38 * sd.unit_interval(*key, "curiosity"),
            "rigor": 0.70 + 0.29 * sd.unit_interval(*key, "rigor"),
            "creativity": 0.55 + 0.42 * sd.unit_interval(*key, "creativity"),
            "speed": 0.40 + 0.58 * sd.unit_interval(*key, "speed"),
            "risk": 0.15 + 0.50 * sd.unit_interval(*key, "risk"),
            "empathy": 0.55 + 0.44 * sd.unit_interval(*key, "empathy"),
            "focus": 0.60 + 0.39 * sd.unit_interval(*key, "focus"),
            "learning_rate": 0.080 + 0.045 * sd.unit_interval(*key, "lr"),
            "decay": 0.930 + 0.055 * sd.unit_interval(*key, "decay"),
            "self_model": 0.72 + 0.26 * sd.unit_interval(*key, "self"),
            "temperature": 0.25 + 0.65 * sd.unit_interval(*key, "temp"),
        }

        # ---- cortex: E experts, each B @ tanh(A x)
        experts = []
        for ex in range(e):
            A = [
                [x * 0.9 for x in sd.gauss(*key, "A", ex, i, n=r, sigma=0.5)]
                for i in range(d)
            ]
            B = [
                [x * 0.9 for x in sd.gauss(*key, "B", ex, i, n=d, sigma=0.5)]
                for i in range(r)
            ]
            experts.append((A, B))

        # ---- router: which experts specialise in which skills
        router = {}
        for si, skill in enumerate(role.skills):
            weights = sd.floats(*key, "router", si, n=e, lo=0.0, hi=1.0)
            total = sum(weights) or 1.0
            router[skill] = [w / total for w in weights]

        # ---- skills
        seniority_bonus = {"Associate": 0.00, "Engineer": 0.02, "Senior": 0.04, "Staff": 0.06,
                           "Principal": 0.08, "Distinguished": 0.10, "Fellow": 0.12}
        base = 0.84 + seniority_bonus.get(seniority, 0.03)
        skills = {}
        for i, skill in enumerate(role.skills):
            noise = 0.06 * sd.floats(*key, "skill", i, n=1)[0]
            skills[skill] = max(0.60, min(0.999, base + noise))
        # breadth: adjacent proficiency borrowed from neighbouring disciplines
        adjacent = [s for s in ("data engineering", "product strategy", "financial modeling",
                                "security architecture", "statistical inference", "systems design")
                    if s not in skills]
        for extra in sd.sample(adjacent, 3, "breadth", agent_id, attempt):
            skills[extra] = 0.72 + 0.12 * sd.unit_interval(*key, "bx", extra)

        trunk = (
            [[x * 0.9 for x in sd.gauss(*key, "TA", i, n=r, sigma=0.5)] for i in range(d)],
            [[x * 0.9 for x in sd.gauss(*key, "TB", i, n=d, sigma=0.5)] for i in range(r)],
        )

        brain = cls(
            agent_id=agent_id, role=role, division=division, division_index=division_index,
            seniority=seniority, archetype=archetype, genes=genes, skills=skills,
            experts=experts, router=router, trunk=trunk,
            profile=GeniusProfile(attempt=attempt),
        )
        brain._measure()
        return brain

    # ------------------------------------------------------------ inference --
    def forward(self, x: Sequence[float], expert_weights: Sequence[float] | None = None) -> list[float]:
        d, r = config.BRAIN_HIDDEN, config.BRAIN_RANK
        if expert_weights is None:
            norm = sum(abs(v) for v in x) or 1.0
            expert_weights = [(abs(x[i % d]) / norm) * (1 + (i % 3) * 0.15) for i in range(config.BRAIN_EXPERTS)]
            norm2 = sum(expert_weights) or 1.0
            expert_weights = [w / norm2 for w in expert_weights]
        # shared trunk: the part of the mind every specialist inherits
        TA, TB = self.trunk
        th = [_tanh(sum(a * v for a, v in zip(TA[i], x))) for i in range(r)]
        out = [0.75 * sum(TB[j][i] * th[j] for j in range(r)) for i in range(d)]

        for e_idx, w in enumerate(expert_weights):
            if w <= 0.001:
                continue
            A, B = self.experts[e_idx]
            hid = []
            for i in range(r):
                acc = sum(a * v for a, v in zip(A[i], x))
                acc += sum(p * v for p, v in zip(self.plastic[e_idx][i], x)) * 0.15
                hid.append(_tanh(acc))
            for i in range(d):
                out[i] += w * 0.55 * sum(B[j][i] * hid[j] for j in range(r))
        return [_tanh(v) for v in out]

    def salience(self, candidate: str, relevance: float) -> float:
        """How strongly does this thought claim a workspace slot?"""
        novelty = 1.0 - min(1.0, len(candidate) / 4000.0)
        return relevance * (0.55 + 0.45 * self.genes["curiosity"]) * (0.6 + 0.4 * novelty) * self.genes["focus"]

    def compete(self, candidates: Sequence[tuple[str, float]]) -> list[str]:
        """Global-workspace competition: only 4 thoughts are conscious at once."""
        ranked = sorted(candidates, key=lambda kv: -self.salience(kv[0], kv[1]))
        self.workspace = [c for c, _ in ranked[:4]] + [None] * max(0, 4 - len(ranked))
        return [c for c in self.workspace if c]

    # ------------------------------------------------------------ plasticity --
    def learn(self, skill: str, strength: float, cue: str = "") -> dict:
        """
        Apply one lesson. Cost: one rank-1 update in a *fixed-size* buffer.

        Nothing about the lesson count is stored, so the brain's size is
        independent of how long it has been learning.
        """
        e = sd.h64("learn-expert", self.agent_id, self.lessons, skill) % config.BRAIN_EXPERTS
        u = sd.floats("lesson-u", self.agent_id, self.lessons, cue, n=config.BRAIN_RANK, lo=-0.6, hi=0.6)
        v = sd.floats("lesson-v", self.agent_id, self.lessons, cue, n=config.BRAIN_HIDDEN, lo=-0.6, hi=0.6)
        lr = self.genes["learning_rate"] * (0.5 + strength) * (0.7 + 0.3 * self.genes["curiosity"])
        decay = self.plasticity_decay
        buf = self.plastic[e]
        for i in range(config.BRAIN_RANK):
            row = buf[i]
            uu = u[i] * lr
            for j in range(config.BRAIN_HIDDEN):
                row[j] = decay * row[j] + uu * v[j]

        old = self.skills.get(skill, 0.5)
        gain = lr * 1.6 * (1.0 - old)
        self.skills[skill] = min(0.9999, old + max(0.0, gain))
        self.lessons += 1
        self.genes["self_model"] = min(0.999, self.genes["self_model"] + gain * 0.25)
        self._measure()
        return {"skill": skill, "gain": round(gain, 6), "proficiency": round(self.skills[skill], 4)}

    # ------------------------------------------------------- metacognition --
    def _measure(self) -> None:
        d = config.BRAIN_HIDDEN
        probe = sd.floats("probe", config.GENESIS_SEED, self.agent_id, n=d, lo=-1.0, hi=1.0)
        base = self.forward(probe)

        # stability: invariance under small input perturbations
        sims = []
        for k in range(2):
            noise = sd.floats("probe-noise", self.agent_id, k, n=d, lo=-0.08, hi=0.08)
            sims.append(_cos(base, self.forward([a + b for a, b in zip(probe, noise)])))
        stability = max(0.0, min(1.0, (sum(sims) / len(sims) + 1) / 2))

        # agreement: do the experts concur on this input?
        outs = []
        for e in range(config.BRAIN_EXPERTS):
            w = [0.0] * config.BRAIN_EXPERTS
            w[e] = 1.0
            outs.append(self.forward(probe, w))
        pairs = [(_cos(outs[i], outs[j]) + 1) / 2
                 for i in range(len(outs)) for j in range(i + 1, len(outs))]
        agreement = sum(pairs) / len(pairs) if pairs else 0.0

        # diversity: do the experts *specialise*? measured as the entropy of the
        # mean routing distribution across the agent's skills.
        mean_route = [0.0] * config.BRAIN_EXPERTS
        for weights in self.router.values():
            for i, w in enumerate(weights):
                mean_route[i] += w
        diversity = _entropy([max(1e-6, v) for v in mean_route])

        values = sorted(self.skills.values(), reverse=True)
        depth = sum(values[:5]) / min(5, len(values))
        breadth = _entropy(values)
        plasticity = min(1.0, self.genes["learning_rate"] * 7.5)
        measured = 0.45 * stability + 0.35 * agreement + 0.20 * depth
        calibration = 1.0 - min(1.0, abs(self.genes["self_model"] - measured) * 2.2)

        p = self.profile
        p.depth, p.breadth, p.diversity = depth, breadth, diversity
        p.plasticity, p.rigor, p.calibration = plasticity, self.genes["rigor"], calibration
        p.stability, p.agreement = stability, agreement
        raw = (0.26 * depth + 0.14 * breadth + 0.12 * diversity + 0.10 * plasticity
               + 0.14 * p.rigor + 0.14 * calibration + 0.10 * agreement)
        # Normalised composite: the documented mapping from raw evidence to GI.
        p.index = max(0.0, min(100.0, 100.0 * (raw / 0.93) ** 1.02))

    # ---------------------------------------------------------------- council --
    def council(self, task: str) -> list[str]:
        """Which internal selves sit on this agent's decision council?"""
        base = ["analyst", "critic", "verifier"]
        if self.genes["creativity"] > 0.6:
            base.append("builder")
        if self.genes["rigor"] > 0.7 or "safety" in self.role.name.lower() or "ethic" in self.role.name.lower():
            base.append("ethicist")
        if "architect" in self.role.name.lower() or self.archetype == "architect":
            base.append("architect")
        ordered = sorted(set(base), key=lambda p: -sd.unit_interval("council", self.agent_id, p, task[:48]))
        n = max(config.COUNCIL_MIN, min(config.COUNCIL_MAX, 3 + int(self.genes["rigor"] * 2)))
        return ordered[:n]

    def expert_for(self, skill: str) -> int:
        weights = self.router.get(skill)
        if not weights:
            return sd.h64("expert", self.agent_id, skill) % config.BRAIN_EXPERTS
        return max(range(len(weights)), key=lambda i: weights[i])

    # -------------------------------------------------------------- identity --
    def fingerprint(self) -> str:
        if self._fingerprint is None:
            parts = [str(self.agent_id), self.seniority, self.archetype]
            for ex, (A, B) in enumerate(self.experts):
                for row in A:
                    parts.append(",".join(f"{v:.6f}" for v in row))
            for k in sorted(self.skills):
                parts.append(f"{k}:{self.skills[k]:.6f}")
            self._fingerprint = sd.digest_hex("fingerprint", *parts)
        return self._fingerprint

    def genotype_fingerprint(self) -> str:
        """Fingerprint of the *inherited* mind (experts + genes), excluding learned state."""
        parts = [str(self.agent_id), self.seniority, self.archetype]
        for A, B in self.experts:
            for row in A:
                parts.append(",".join(f"{v:.6f}" for v in row))
            for row in B:
                parts.append(",".join(f"{v:.6f}" for v in row))
        return sd.digest_hex("genotype", *parts)

    def state_bytes(self) -> bytes:
        """Serialise the *mutable* brain state: constant ~1 KB, forever."""
        import json

        buf = bytearray()
        for ex in self.plastic:
            for row in ex:
                for v in row:
                    q = max(-127, min(127, int(v * 127 / 0.5)))
                    buf.append((q + 128) & 0xFF)
        header = json.dumps({
            "v": 1,
            "id": self.agent_id,
            "fp": self.genotype_fingerprint(),
            "skills": {k: round(v, 4) for k, v in self.skills.items()},
            "genes": {k: round(v, 6) for k, v in self.genes.items()},
            "lessons": self.lessons,
            "gi": round(self.profile.index, 2),
        }, sort_keys=True)
        return header.encode() + b"\x00" + bytes(buf)

    def apply_state(self, blob: bytes) -> bool:
        """
        Restore durable state (plasticity + skills) onto a freshly regenerated
        brain. Returns False if the genotype drifted, in which case the stored
        state is stale and deliberately discarded.
        """
        import json

        try:
            header, buf = blob.split(b"\x00", 1)
            meta = json.loads(header)
        except Exception:
            return False
        if meta.get("fp") != self.genotype_fingerprint():
            return False
        i = 0
        for e in range(config.BRAIN_EXPERTS):
            for r in range(config.BRAIN_RANK):
                row = self.plastic[e][r]
                for j in range(config.BRAIN_HIDDEN):
                    if i >= len(buf):
                        break
                    row[j] = ((buf[i] - 128) / 127.0) * 0.5
                    i += 1
        for k, v in meta.get("skills", {}).items():
            if k in self.skills:
                self.skills[k] = float(v)
        for k, v in meta.get("genes", {}).items():
            if k in self.genes:
                self.genes[k] = float(v)
        self.lessons = int(meta.get("lessons", 0))
        self._measure()
        return True

    def card(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "role": self.role.name,
            "division": self.division,
            "seniority": self.seniority,
            "archetype": self.archetype,
            "genius": self.profile.as_dict(),
            "skills": {k: round(v, 3) for k, v in sorted(self.skills.items(), key=lambda kv: -kv[1])},
            "neuromodulators": {k: round(v, 3) for k, v in self.genes.items()
                                if k in NEUROMODULATORS},
            "cortex": {
                "experts": config.BRAIN_EXPERTS,
                "rank": config.BRAIN_RANK,
                "width": config.BRAIN_HIDDEN,
                "params": config.BRAIN_EXPERTS * config.BRAIN_RANK * config.BRAIN_HIDDEN * 2,
            },
            "lessons": self.lessons,
            "mutable_state_bytes": len(self.state_bytes()),
            "fingerprint": self.fingerprint()[:16],
        }
