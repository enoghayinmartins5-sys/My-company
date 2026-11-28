"""
Universal tool adapter.

Any AI agent, IDE, or CLI can drive the company through these six tools. The
schema is plain JSON, deliberately compatible with OpenAI function-calling,
MCP-style tool lists, and anything that can shell out.

Shell usage (works from any language):

    echo '{"brief":"cut inference cost 60%"}' | python3 -m omnicorp.plugins.agent_tool project

Or import it:

    from omnicorp.plugins.agent_tool import handle
    handle("project", {"brief": "..."})
"""
from __future__ import annotations

import json
import sys

TOOL_SPEC = [
    {
        "name": "omnicorp_census",
        "description": "Company census: headcount, divisions, professions, skills, memory stats.",
        "input_schema": {"type": "object", "properties": {
            "sample": {"type": "integer", "description": "materialise N agents for live stats", "default": 0},
        }},
    },
    {
        "name": "omnicorp_route",
        "description": "Find which professions in the company should attack a brief.",
        "input_schema": {"type": "object", "properties": {
            "brief": {"type": "string"},
            "limit": {"type": "integer", "default": 10},
        }, "required": ["brief"]},
    },
    {
        "name": "omnicorp_project",
        "description": "Route a brief to a cross-functional task force, run every agent's genius "
                       "protocol, review upward, and return a decision memo with confidence.",
        "input_schema": {"type": "object", "properties": {
            "brief": {"type": "string"},
            "size": {"type": "integer", "description": "task-force size (default 9)"},
            "context": {"type": "string"},
        }, "required": ["brief"]},
    },
    {
        "name": "omnicorp_think",
        "description": "Ask one specific employee (by seat id) to think through a task.",
        "input_schema": {"type": "object", "properties": {
            "agent_id": {"type": "integer"},
            "task": {"type": "string"},
        }, "required": ["agent_id", "task"]},
    },
    {
        "name": "omnicorp_org",
        "description": "Resolve a seat: title, division, manager, chain of command.",
        "input_schema": {"type": "object", "properties": {
            "seat": {"type": "integer"},
        }, "required": ["seat"]},
    },
    {
        "name": "omnicorp_learn",
        "description": "Run N steps of continual learning; capability is ratcheted and reported.",
        "input_schema": {"type": "object", "properties": {
            "steps": {"type": "integer", "default": 3},
            "cohort": {"type": "integer", "default": 6},
        }},
    },
    {
        "name": "omnicorp_memory",
        "description": "Report the memory bill: dedup, regenerated traces, marginal bytes.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "omnicorp_audit",
        "description": "Self-audit: prove headcount, brain uniqueness, genius floor, zero-growth memory.",
        "input_schema": {"type": "object", "properties": {}},
    },
]

_MAP = {t["name"]: t for t in TOOL_SPEC}


def handle(tool: str, args: dict | None = None, company=None):
    from ..company import Company

    args = args or {}
    own = company is None
    company = company or Company()
    try:
        name = tool.replace("omnicorp_", "")
        if name == "census":
            return company.census(sample=int(args.get("sample", 0)))
        if name == "route":
            return [{"role": r.name, "slug": r.slug, "division": r.division,
                     "score": round(s, 2), "skills": list(r.skills)}
                    for r, s in company.catalog.route(args["brief"], int(args.get("limit", 10)))]
        if name == "project":
            return company.launch_project(args["brief"], size=args.get("size"),
                                          context=args.get("context", ""))
        if name == "think":
            return company.delegate(args["task"], int(args["agent_id"]))
        if name == "org":
            seat = company.seat(int(args["seat"]))
            return {"seat": seat.describe(),
                    "chain": [s.describe() for s in company.hierarchy.chain(seat.index)]}
        if name == "learn":
            from ..learning import TrainingLoop
            return TrainingLoop(company, cohort=int(args.get("cohort", 6))).run(
                steps=int(args.get("steps", 3)))
        if name == "memory":
            return company.ledger.report()
        if name == "audit":
            return company.audit()
        raise ValueError(f"unknown tool {tool!r}; available: {sorted(_MAP)}")
    finally:
        if own:
            company.close()


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "schema", "list"):
        print(json.dumps(TOOL_SPEC, indent=2))
        return 0
    tool = argv[0] if argv[0].startswith("omnicorp_") else f"omnicorp_{argv[0]}"
    raw = argv[1] if len(argv) > 1 else sys.stdin.read()
    try:
        args = json.loads(raw or "{}")
    except json.JSONDecodeError as exc:
        print(json.dumps({"error": f"invalid json: {exc}"}))
        return 2
    try:
        print(json.dumps(handle(tool, args), indent=2, default=str))
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
