"""
The Genius Protocol.

Every agent thinks in five passes, not one:

1. **Frame** — restate the brief as coupled workstreams, name the binding
   constraint, choose the metric that would prove success.
2. **Council** — 3-5 internal selves (analyst, architect, builder, critic,
   verifier, ethicist) each answer independently at their own temperature,
   derived from the agent's neuromodulators.
3. **Workspace competition** — only four drafts reach conscious attention; the
   rest are recorded as suppressed. This is the brain's bottleneck, computed
   rather than assumed.
4. **Adversarial critique + synthesis** — the critic attacks the surviving
   drafts; the synthesis pass must answer the attack, not restate the drafts.
5. **Verification** — consensus across drafts, skill-match between the brief
   and the agent's proficiency map, and metacognitive calibration combine into
   a confidence score. Low consensus means low confidence: the agent says so.

The output is a `Thought` with answer, confidence, dissent and provenance —
never a bare string. That is what makes a 40M-agent company auditable.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Sequence

from .backends import Backend
from .brain import Brain

PERSONA_BRIEF = {
    "analyst": "You decompose problems, name the binding constraint, and choose the metric that proves success.",
    "architect": "You design structure: contracts, boundaries, reversibility, and the load-bearing decision.",
    "builder": "You produce the thinnest reversible implementation path that can be shipped and measured.",
    "critic": "You attack the plan: failure modes, hidden coupling, unverified assumptions, blast radius.",
    "verifier": "You specify the checks that would prove the work: fixtures, soaks, and negative tests.",
    "ethicist": "You surface harms, consent, accountability and the reversible fallback.",
}

SYSTEM = (
    "You are one member of a specialist council inside OMNICORP, a 40,000,000-agent "
    "AI company. You are rigorous, concrete and brief. Never hedge without naming the "
    "specific uncertainty. Never invent citations. If a claim needs evidence you do not "
    "have, say what would settle it."
)

_WORD = re.compile(r"[a-z0-9]{3,}")


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


@dataclass
class Thought:
    agent_id: int
    role: str
    division: str
    task: str
    answer: str
    confidence: float
    framing: str
    drafts: dict[str, str]
    attended: list[str]
    suppressed: list[str]
    critique: str
    verification: str
    consensus: float
    skill_match: float
    genius_index: float
    recall: list[dict] = field(default_factory=list)
    elapsed_ms: float = 0.0
    backend: str = ""

    def as_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "division": self.division,
            "task": self.task,
            "answer": self.answer,
            "confidence": round(self.confidence, 3),
            "genius_index": round(self.genius_index, 2),
            "consensus": round(self.consensus, 3),
            "skill_match": round(self.skill_match, 3),
            "attended": self.attended,
            "suppressed": self.suppressed,
            "critique": self.critique,
            "verification": self.verification,
            "recall": self.recall,
            "elapsed_ms": round(self.elapsed_ms, 1),
            "backend": self.backend,
        }

    def summary(self) -> str:
        return f"[{self.role} · {self.division_short()} · GI {self.genius_index:.1f} · conf {self.confidence:.2f}] {self.answer}"

    def divison_short(self) -> str:
        return self.division.split()[0] if self.division else ""


class GeniusProtocol:
    def __init__(self, backend: Backend, max_council: int = 5) -> None:
        self.backend = backend
        self.max_council = max_council

    # ------------------------------------------------------------------ think --
    def memo(self, brain: Brain, brief: str, drafts: Sequence[tuple[str, str, float]],
             objection: str = "") -> Thought:
        """Manager pass: collapse a team's drafts into a decision memo."""
        joined = "\n".join(f"- {role} (conf {conf:.2f}): {text[:380]}" for role, text, conf in drafts)
        skills = ", ".join(s for s, _ in sorted(brain.skills.items(), key=lambda kv: -kv[1])[:5])
        answer = self.backend.complete(
            SYSTEM,
            f"ROLE: {brain.role.name}\nDIVISION: {brain.division}\nSKILLS: {skills}\n"
            f"TASK: {brief}\nMEMO: decision\nDRAFT: {joined[:1600]}\nCHECK: {objection[:400]}\n"
            "GOAL: write the decision memo: the decision, the rationale, the owner, "
            "the verification gate, and the rollback.",
            temperature=0.45, seed=brain.agent_id + 101, max_tokens=520,
        )
        return Thought(
            agent_id=brain.agent_id, role=brain.role.name, division=brain.division,
            task=brief, answer=answer, confidence=0.0, framing="", drafts={},
            attended=[], suppressed=[], critique=objection, verification="",
            consensus=0.0, skill_match=0.0, genius_index=brain.profile.index,
            backend=self.backend.name,
        )

    def think(self, brain: Brain, task: str, context: str = "", memory=None) -> Thought:
        t0 = time.time()
        skills = ", ".join(s for s, _ in sorted(brain.skills.items(), key=lambda kv: -kv[1])[:6])
        header = (
            f"ROLE: {brain.role.name}\nDIVISION: {brain.division}\n"
            f"SENIORITY: {brain.seniority}  ARCHETYPE: {brain.archetype}\n"
            f"SKILLS: {skills}\nTASK: {task}\n"
        )
        if context:
            header += f"CONTEXT: {context[:900]}\n"

        # ---- 1. frame
        framing = self.backend.complete(
            SYSTEM,
            f"ROLE: {brain.role.name}\nPERSONA: analyst\nSKILLS: {skills}\nTASK: {task}\n"
            "GOAL: frame this brief as coupled workstreams, name the binding constraint "
            "and the single metric that proves success.",
            temperature=0.4, seed=brain.agent_id, max_tokens=300,
        )

        # ---- memory recall feeds the council
        recall = []
        if memory is not None:
            recall = memory.recall(task, k=3)
            if recall:
                header += "MEMORY: " + " | ".join(r["text"][:160] for r in recall[:3]) + "\n"

        # ---- 2. council
        personas = [p for p in brain.council(task) if p in PERSONA_BRIEF][: self.max_council]
        drafts: dict[str, str] = {}
        for p in personas:
            temp = min(1.1, 0.35 + 0.55 * brain.genes["temperature"] + (0.2 if p == "builder" else 0.0))
            drafts[p] = self.backend.complete(
                SYSTEM,
                header + f"PERSONA: {p}\nGOAL: {PERSONA_BRIEF[p]}",
                temperature=temp, seed=brain.agent_id + hash(p) % 997, max_tokens=400,
            )

        # ---- 3. workspace
        attended = brain.compete([(text, 1.0 / (1 + i)) for i, (_, text) in enumerate(drafts.items())])
        suppressed = [p for p in drafts if drafts[p] not in attended]

        # ---- 4. critique + synthesis
        joined = "\n\n".join(f"<{p}>\n{drafts[p]}" for p in personas if drafts[p] in attended)
        critique = self.backend.complete(
            SYSTEM,
            header + f"PERSONA: critic\nDRAFT: {joined[:1800]}\n"
            "GOAL: attack the drafts. Name the strongest objection in one paragraph.",
            temperature=0.55, seed=brain.agent_id + 11, max_tokens=300,
        )
        answer = self.backend.complete(
            SYSTEM,
            header + f"PERSONA: analyst\nDRAFT: {joined[:1800]}\nCHECK: {critique[:500]}\n"
            "GOAL: write the final answer to the task. Answer the objection; do not "
            "restate the drafts. Three to six sentences, concrete.",
            temperature=0.5, seed=brain.agent_id + 23, max_tokens=520,
        )

        # ---- 5. verification + calibration
        verification = self.backend.complete(
            SYSTEM,
            header + f"PERSONA: verifier\nCHECK: {answer[:900]}\n"
            "GOAL: state what would falsify this answer and the residual risk.",
            temperature=0.3, seed=brain.agent_id + 31, max_tokens=240,
        )

        texts = list(drafts.values())
        pair = [(_jaccard(a, b) for i, a in enumerate(texts) for b in texts[i + 1:])]
        flat = [x for gen in pair for x in gen]
        consensus = sum(flat) / len(flat) if flat else 0.5
        task_tokens = _tokens(task)
        skill_tokens = set()
        for s in brain.skills:
            skill_tokens |= _tokens(s)
        skill_match = len(task_tokens & skill_tokens) / (len(task_tokens) or 1)
        gi_term = max(0.0, min(1.0, (brain.profile.index - 85) / 15))
        confidence = (
            0.40 + 0.30 * min(1.0, consensus * 2.6) + 0.18 * min(1.0, skill_match * 2.2)
            + 0.12 * gi_term
        )
        if "under-specified" in critique.lower() or "assumes" in critique.lower():
            confidence -= 0.04
        confidence = max(0.05, min(0.99, confidence))

        thought = Thought(
            agent_id=brain.agent_id,
            role=brain.role.name,
            division=brain.division,
            task=task,
            answer=answer,
            confidence=confidence,
            framing=framing,
            drafts=drafts,
            attended=[p for p in personas if drafts[p] in attended],
            suppressed=suppressed,
            critique=critique,
            verification=verification,
            consensus=consensus,
            skill_match=min(1.0, skill_match * 2.2),
            genius_index=brain.profile.index,
            recall=recall,
            elapsed_ms=(time.time() - t0) * 1000,
            backend=self.backend.name,
        )

        if memory is not None:
            memory.write(
                f"episode: {task[:120]} -> {answer[:280]}", kind="decision",
                salience=max(0.55, confidence),
            )
        return thought
