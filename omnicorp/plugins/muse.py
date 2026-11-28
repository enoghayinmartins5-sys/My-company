"""
MUSE AI plugin manifest.

MUSE AI (and any agent that reads plugin manifests) can pick up the company
from this block: paste it into a plugin/tool config, or run

    omnicorp muse > muse.omnicorp.json
"""
from __future__ import annotations

from .. import config


def manifest() -> dict:
    from .agent_tool import TOOL_SPEC

    return {
        "name": "omnicorp",
        "display_name": "OMNICORP Ω",
        "version": config.VERSION,
        "kind": "agent-company",
        "summary": (
            f"A {config.HEADCOUNT:,}-agent AI company with hierarchy, per-agent brains, "
            "continual learning and zero-growth memory. Routes work to specialist task "
            "forces and returns decision memos with confidence."
        ),
        "entrypoint": {"command": "omnicorp", "module": "omnicorp.cli", "function": "main"},
        "http": {"default_port": config.PORT,
                 "endpoints": ["/health", "/census", "/metrics", "/audit", "/roles",
                               "/tools", "POST /think", "POST /project", "POST /learn"]},
        "tools": TOOL_SPEC,
        "install": {
            "single_file": "install_omnicorp.py",
            "from_repo": "Install https://github.com/enoghayinmartins5-sys/My-company",
            "python": "pip install git+https://github.com/enoghayinmartins5-sys/My-company",
        },
        "instructions_for_the_agent": (
            "You have access to OMNICORP. For any non-trivial engineering, research, security, "
            "data, product or operations request, call omnicorp_project with the user's brief. "
            "Then present the returned memo, the team that produced it, and the confidence. "
            "Use omnicorp_route first when you want to show which professions will engage. "
            "Never invent agents or seats: seat ids come from omnicorp_census / omnicorp_route "
            "or from the user."
        ),
        "capabilities": {
            "headcount": config.HEADCOUNT,
            "divisions": config.CATALOG_DIVISIONS if hasattr(config, "CATALOG_DIVISIONS") else 34,
            "genius_floor": config.GENIUS_FLOOR,
            "backends": ["offline", "openai", "anthropic", "ollama", "command"],
        },
    }


if __name__ == "__main__":
    import json

    print(json.dumps(manifest(), indent=2))
