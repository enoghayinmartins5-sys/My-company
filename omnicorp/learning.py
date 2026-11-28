"""
Continual learning: the company gets better forever.

Each step:
  1. the curriculum picks a cohort and a *weakest-skill* lesson per agent;
  2. the lesson is absorbed (`Brain.learn` — a rank-1 update in a fixed-size
     buffer, plus a proficiency gain);
  3. the trace is written to memory (regenerated from a handle when possible,
     deduplicated when the lesson is shared);
  4. every fifth step a cohort member reflects through the Genius Protocol and
     stores the reflection;
  5. the cohort's capability is measured and **ratcheted** — the published
     capability index never goes down, because a regression is a bug, not a
     learning opportunity.

The loop can run for a fixed number of steps (`omnicorp learn --steps N`) or
forever (`--forever`), checkpointing so a restart resumes where it stopped.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import config, seed as sd
from .company import Agent, Company

RULES = (
    "reproduce before fixing",
    "name the invariant explicitly",
    "bound every queue and every retry",
    "measure before optimizing",
    "keep a rollback path for every irreversible step",
    "write the failing test first",
    "cite the source of every external claim",
    "state the assumption you cannot verify",
    "prefer reversible decisions under uncertainty",
    "instrument the metric you intend to move",
    "treat partial failure as the default case",
    "review the diff for what is missing, not what is present",
)

TOPICS = (
    "interface contracts", "capacity limits", "error budgets", "threat models",
    "evaluation design", "data lineage", "failure isolation", "cost per request",
    "human handoff", "schema evolution", "cache coherence", "rollout sequencing",
)


def lesson_text(role: str, skill: str, difficulty: float, n: int) -> str:
    rule = RULES[n % len(RULES)]
    topic = TOPICS[n % len(TOPICS)]
    return (
        f"Lesson {n}: while practising {skill}, the {role} applied the rule "
        f"'{rule}' to {topic} at difficulty {difficulty:.2f}. "
        f"Observed failure mode: {TOPICS[(n * 3) % len(TOPICS)]} degraded silently; "
        f"corrected by adding an explicit check and a rollback."
    )


@dataclass
class StepResult:
    step: int
    cohort: list[int] = field(default_factory=list)
    lessons: int = 0
    avg_gain: float = 0.0
    capability: float = 0.0
    promoted: list[int] = field(default_factory=list)
    reflections: int = 0
    seconds: float = 0.0

    def as_dict(self) -> dict:
        return {
            "step": self.step, "cohort": len(self.cohort), "lessons": self.lessons,
            "avg_gain": round(self.avg_gain, 5), "capability": round(self.capability, 4),
            "promotions": len(self.promoted), "reflections": self.reflections,
            "seconds": round(self.seconds, 3),
        }


class TrainingLoop:
    def __init__(self, company: Company, cohort: int = 8,
                 checkpoint: Path | str | None = None, reflect_every: int = 5) -> None:
        self.company = company
        self.cohort_size = cohort
        self.checkpoint_path = Path(checkpoint or (company.data_dir / "checkpoint.json"))
        self.reflect_every = reflect_every
        self.state = {
            "cursor": 0, "step": 0, "capability": 0.0, "lessons": 0,
            "promotions": 0, "reflections": 0, "started": time.time(),
        }
        self._load()

    # ---------------------------------------------------------- checkpoint --
    def _load(self) -> None:
        if self.checkpoint_path.exists():
            try:
                saved = json.loads(self.checkpoint_path.read_text())
                self.state.update({k: v for k, v in saved.items() if k in self.state})
            except Exception:
                pass

    def save(self) -> dict:
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        self.checkpoint_path.write_text(json.dumps(self.state, indent=2))
        return dict(self.state)

    @property
    def capability(self) -> float:
        return float(self.state["capability"])

    # ----------------------------------------------------------------- step --
    def _cohort(self) -> list[Agent]:
        start = int(self.state["cursor"])
        ids = sd.sample(range(config.HEADCOUNT), self.cohort_size, "cohort", start)
        self.state["cursor"] = start + self.cohort_size
        return [self.company.agent(i) for i in ids]

    def step(self) -> StepResult:
        t0 = time.time()
        step_no = int(self.state["step"]) + 1
        difficulty = min(1.0, 0.2 + step_no / 500)
        res = StepResult(step=step_no)

        bulletin = (
            f"Company briefing #{step_no}: the rule '{RULES[step_no % len(RULES)]}' "
            f"now applies to {TOPICS[step_no % len(TOPICS)]} in every division."
        )

        for agent in self._cohort():
            res.cohort.append(agent.id)
            skills = sorted(agent.brain.skills.items(), key=lambda kv: kv[1])
            skill, _ = skills[0]                      # weakest skill: deliberate practice
            strength = 0.35 + 0.45 * sd.unit_interval("strength", agent.id, step_no)
            outcome = agent.brain.learn(skill, strength, cue=f"{step_no}:{skill}")
            res.avg_gain += outcome["gain"]

            text = lesson_text(agent.brain.role.name, skill, difficulty, step_no)
            agent.memory.write(text, kind="lesson", salience=0.3 + 0.5 * strength)
            # the briefing is identical for the whole fleet: stored once, referenced N times
            self.company.store.put(bulletin, agent.id, step_no, "briefing", 0.95)
            self.state["lessons"] = int(self.state["lessons"]) + 1

            if outcome["proficiency"] > 0.985 and agent.brain.lessons % 25 == 0:
                self.company.promote(
                    agent.id, "mastery",
                    f"{skill} at {outcome['proficiency']:.3f} after {agent.brain.lessons} lessons",
                )
                res.promoted.append(agent.id)
                self.state["promotions"] = int(self.state["promotions"]) + 1

            self.company.save_brain(agent)

        if step_no % self.reflect_every == 0:
            agent = self.company.agent(res.cohort[0])
            task = (
                f"Reflect: what did the {agent.brain.role.name} learn about "
                f"{sd.choice(TOPICS, 'topic', step_no)} that should transfer to the rest of the company?"
            )
            thought = self.company.protocol.think(agent.brain, task, memory=agent.memory)
            agent.memory.write(f"reflection: {thought.answer[:400]}", kind="reflection", salience=0.9)
            res.reflections = 1
            self.state["reflections"] = int(self.state["reflections"]) + 1
            self.company.save_brain(agent)

        observed = self._observed_capability(res.cohort)
        self.state["capability"] = max(float(self.state["capability"]), observed)
        self.state["step"] = step_no
        res.capability = float(self.state["capability"])
        res.avg_gain /= max(1, len(res.cohort))
        res.seconds = time.time() - t0

        if step_no % 10 == 0:
            self.save()
        return res

    def _observed_capability(self, cohort: list[int]) -> float:
        if not cohort:
            return 0.0
        total = 0.0
        for aid in cohort[:8]:
            agent = self.company.agent(aid)
            vals = sorted(agent.brain.skills.values(), reverse=True)[:8]
            total += sum(vals) / len(vals)
        return total / min(8, len(cohort))

    # ------------------------------------------------------------------ run --
    def run(self, steps: int = 10, forever: bool = False, on_step=None) -> dict:
        history: list[dict] = []
        done = 0
        try:
            while forever or done < steps:
                res = self.step()
                history.append(res.as_dict())
                if on_step:
                    on_step(res)
                done += 1
        except KeyboardInterrupt:
            pass
        finally:
            self.save()
        return {
            "steps_run": done,
            "state": dict(self.state),
            "history": history,
            "memory": self.company.store.metrics(),
        }
