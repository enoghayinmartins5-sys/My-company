"""
Model backends.

OMNICORP is model-agnostic. A brain does not *contain* an LLM; it contains the
cognitive policy (council, rigour, calibration, memory) and borrows a model to
render language. That is why 40,000,000 brains fit in the address space: they
share one inference substrate and each brings its own mind.

Backends
--------
offline      deterministic rehearsal engine (default, zero deps, CI-safe)
openai       any OpenAI-compatible /chat/completions endpoint (OPENAI_API_KEY)
anthropic    Anthropic messages API (ANTHROPIC_API_KEY)
ollama       local models via http://localhost:11434 (OLLAMA_HOST)
command      any CLI agent: prints a response for a prompt (OMNICORP_CMD)

Resolution order for "auto": OMNICORP_BACKEND -> OLLAMA_HOST -> OPENAI_API_KEY
-> ANTHROPIC_API_KEY -> offline.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request

from . import seed as sd


class Backend:
    name = "base"
    model = "none"
    live = False

    def complete(self, system: str, prompt: str, *, temperature: float = 0.7,
                 max_tokens: int = 600, seed: int = 0) -> str:
        raise NotImplementedError

    def describe(self) -> dict:
        return {"backend": self.name, "model": self.model, "live": self.live}


# --------------------------------------------------------------------------
# Offline rehearsal engine
# --------------------------------------------------------------------------
def _meta(prompt: str) -> dict:
    out: dict[str, str] = {}
    for line in prompt.splitlines():
        m = re.match(r"^(ROLE|DIVISION|PERSONA|SKILLS|TASK|GOAL|CONTEXT|DRAFT|CHECK|MEMORY|MEMO):?\s*(.*)$", line)
        if m:
            out.setdefault(m.group(1).lower(), m.group(2).strip())
    return out


def _kw(text: str, n: int = 5) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]{3,}", text.lower())
    stop = {"with", "that", "this", "from", "into", "each", "must", "should", "will",
            "then", "when", "have", "been", "they", "their", "there", "what", "which",
            "build", "company", "using", "make", "more", "than", "over", "every"}
    seen: list[str] = []
    for w in words:
        if w not in stop and w not in seen:
            seen.append(w)
    return seen[:n]


class ProceduralBackend(Backend):
    """
    Deterministic offline engine. It is *not* an LLM: it composes role-aware
    reasoning scaffolds so the whole company can be exercised with no keys, no
    network, and reproducible output. Swap in a real backend for production.
    """

    name = "offline"
    model = "omnicorp-rehearsal-v1"
    live = False

    _FRAMES = {
        "analyst": (
            "Framing {task} as {n} coupled workstreams ({ws}). The binding constraint is "
            "{constraint}; I would instrument {metric} before spending capacity, and gate "
            "the release on it."
        ),
        "architect": (
            "Structure first: {task} decomposes into a contract layer ({ws}) and a control "
            "layer. The load-bearing decision is {constraint}. If that choice is reversible, "
            "ship it behind a flag; if not, prototype at 1% traffic."
        ),
        "builder": (
            "Implementation path for {task}: start with {ws}, keep every step reversible, "
            "and land the thinnest vertical slice that exercises {constraint}. Minimum "
            "viable test: {metric} moves in the right direction on a fixed fixture."
        ),
        "critic": (
            "Where {task} breaks: {constraint} is under-specified, and the plan assumes "
            "{metric} holds under load. Failure modes: silent drift, partial failure with "
            "no idempotency, and rollback that has never been rehearsed."
        ),
        "verifier": (
            "Checks I would run on {task}: a fixture that fails if {constraint} regresses, "
            "a soak against {metric}, and a negative test proving the guard actually fires. "
            "Confidence is conditional on those three passing."
        ),
        "ethicist": (
            "Risk surface of {task}: who is affected if {constraint} is wrong, what consent "
            "exists for the data behind {metric}, and what the reversible fallback is. "
            "Recommend a documented harm review before scaling."
        ),
    }
    _CONSTRAINTS = (
        "the interface contract", "capacity headroom", "the data contract",
        "idempotency of retries", "the evaluation harness", "the rollback path",
        "the cost ceiling", "latency budget", "the trust boundary", "provenance of inputs",
    )
    _METRICS = (
        "p95 latency", "error budget burn", "recall at fixed precision",
        "cost per successful task", "time-to-first-value", "regression count",
        "false-positive rate", "throughput per core", "defect escape rate",
    )

    def complete(self, system: str, prompt: str, *, temperature: float = 0.7,
                 max_tokens: int = 600, seed: int = 0) -> str:
        meta = _meta(prompt)
        persona = meta.get("persona", "analyst")
        task = meta.get("task") or meta.get("goal") or (prompt.strip().splitlines()[0] if prompt.strip() else "the brief")
        task = task[:220]
        skills = [s.strip() for s in meta.get("skills", "").split(",") if s.strip()]
        role = meta.get("role", "specialist")
        key = (seed, task, persona, role, temperature)

        frame = self._FRAMES.get(persona, self._FRAMES["analyst"])
        ws_pool = skills or ["scoping", "instrumentation", "delivery", "verification"]
        ws = sd.sample(ws_pool, min(3, len(ws_pool)), "ws", *key)
        n = 2 + sd.h64("n", *key) % 4
        constraint = sd.choice(self._CONSTRAINTS, "c", *key)
        metric = sd.choice(self._METRICS, "m", *key)

        if meta.get("memo"):
            decision = "proceed, gated" if sd.h64("dec", *key) % 3 else "proceed behind a flag"
            return (
                f"Decision: {decision} on {task}.\n"
                f"Rationale: the team's strongest evidence is that {sd.choice(self._CONSTRAINTS, 'mc', *key)} "
                f"is the dominant risk, and {metric} is measurable within one sprint.\n"
                f"Owner: {role}. Gate: {metric} must hold on a fixed fixture before general availability.\n"
                f"Rollback: revert to the previous path within one deploy cycle; "
                f"the change is behind a flag and re-entrant."
            )

        body = frame.format(task=task, n=n, ws=", ".join(ws), constraint=constraint, metric=metric)

        if meta.get("draft"):
            body += (
                f" Reacting to the draft above: it under-weights {constraint}; "
                f"add an explicit check on {metric} and a documented rollback."
            )
        if meta.get("check"):
            body += (
                f" Verification verdict for '{meta['check'][:120]}': consistent with the "
                f"stated constraint {'yes' if sd.h64('v', *key) % 3 else 'partially'}; "
                f"residual risk is {sd.choice(self._CONSTRAINTS, 'r', *key)}."
            )
        if temperature > 0.9:
            body += f" Speculative swing: invert the ordering of {ws[0]} and re-measure."
        return body


# --------------------------------------------------------------------------
# Live backends
# --------------------------------------------------------------------------
class _HTTPBackend(Backend):
    timeout = 90

    def _post(self, url: str, payload: dict, headers: dict[str, str]) -> dict:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", **headers},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode())


class OpenAICompatBackend(_HTTPBackend):
    name = "openai"

    def __init__(self, model: str | None = None, base: str | None = None, key: str | None = None) -> None:
        self.model = model or os.environ.get("OMNICORP_MODEL", "gpt-4o-mini")
        self.base = (base or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.key = key or os.environ.get("OPENAI_API_KEY", "")
        self.live = bool(self.key)

    def complete(self, system, prompt, *, temperature=0.7, max_tokens=600, seed=0):
        data = self._post(
            f"{self.base}/chat/completions",
            {
                "model": self.model,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": prompt}],
                "temperature": round(temperature, 2),
                "max_tokens": max_tokens,
            },
            {"Authorization": f"Bearer {self.key}"},
        )
        return data["choices"][0]["message"]["content"].strip()


class OllamaBackend(_HTTPBackend):
    name = "ollama"

    def __init__(self, model: str | None = None, host: str | None = None) -> None:
        self.model = model or os.environ.get("OMNICORP_MODEL", "llama3.1")
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.live = True

    def complete(self, system, prompt, *, temperature=0.7, max_tokens=600, seed=0):
        data = self._post(
            f"{self.host}/api/chat",
            {
                "model": self.model,
                "stream": False,
                "options": {"temperature": round(temperature, 2), "num_predict": max_tokens, "seed": seed},
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": prompt}],
            },
            {},
        )
        return data["message"]["content"].strip()


class AnthropicBackend(_HTTPBackend):
    name = "anthropic"

    def __init__(self, model: str | None = None, key: str | None = None) -> None:
        self.model = model or os.environ.get("OMNICORP_MODEL", "claude-3-5-sonnet-latest")
        self.key = key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.live = bool(self.key)

    def complete(self, system, prompt, *, temperature=0.7, max_tokens=600, seed=0):
        data = self._post(
            "https://api.anthropic.com/v1/messages",
            {
                "model": self.model,
                "system": system,
                "max_tokens": max_tokens,
                "temperature": round(temperature, 2),
                "messages": [{"role": "user", "content": prompt}],
            },
            {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
        )
        return "".join(b.get("text", "") for b in data.get("content", [])).strip()


class CommandBackend(Backend):
    """
    Bridge to any CLI agent or local model runner:

        export OMNICORP_CMD='llm -m gpt-4o-mini'

    The prompt is written to stdin; stdout becomes the agent's answer.
    """

    name = "command"
    live = True

    def __init__(self, cmd: str | None = None) -> None:
        self.cmd = cmd or os.environ.get("OMNICORP_CMD", "")
        self.model = self.cmd.split()[0] if self.cmd else "none"

    def complete(self, system, prompt, *, temperature=0.7, max_tokens=600, seed=0):
        proc = subprocess.run(
            self.cmd, shell=True, input=f"{system}\n\n{prompt}",
            capture_output=True, text=True, timeout=180,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip()[:400])
        return (proc.stdout or "").strip()


# --------------------------------------------------------------------------
def resolve_backend(spec: str | None = None) -> Backend:
    spec = (spec or os.environ.get("OMNICORP_BACKEND", "auto")).lower().strip()
    if spec == "offline":
        return ProceduralBackend()
    if spec.startswith("openai"):
        return OpenAICompatBackend()
    if spec.startswith("anthropic"):
        return AnthropicBackend()
    if spec.startswith("ollama"):
        return OllamaBackend()
    if spec.startswith("command"):
        return CommandBackend()

    # auto
    if os.environ.get("OMNICORP_CMD"):
        return CommandBackend()
    if os.environ.get("OPENAI_API_KEY"):
        return OpenAICompatBackend()
    if os.environ.get("ANTHROPIC_API_KEY"):
        return AnthropicBackend()
    if os.environ.get("OLLAMA_HOST"):
        return OllamaBackend()
    return ProceduralBackend()
