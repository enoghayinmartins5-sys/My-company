"""
OMNICORP command line.

    omnicorp demo                      the full showcase
    omnicorp census                    who works here
    omnicorp org 12345                 an employee's chain of command
    omnicorp agent 12345               one brain, in full
    omnicorp think 12345 "task"        one employee, one genius pass
    omnicorp project "brief"           a task force, a decision memo
    omnicorp learn --steps 25          the company improves
    omnicorp memory                    the storage bill
    omnicorp audit                     prove the invariants
    omnicorp serve                     HTTP API for any agent/CLI/IDE
    omnicorp tool-schema               JSON tool definitions (MCP-ready)
    omnicorp muse                      print the MUSE AI plugin block
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config, seed as sd
from .ui import banner, bar, bold, box, cyan, dim, green, header, kv, magenta, red, table, yellow


# --------------------------------------------------------------------------
def _company(args):
    from .company import Company

    return Company(data_dir=getattr(args, "data_dir", None) or config.DATA_DIR,
                   backend=getattr(args, "backend", None))


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, default=str))


# --------------------------------------------------------------------------
def cmd_banner(args) -> int:
    print(banner())
    return 0


def cmd_census(args) -> int:
    company = _company(args)
    data = company.census(sample=args.sample)
    if args.json:
        _print_json(data)
        return 0

    print(banner())
    print(header("CENSUS"))
    org = data["org"]
    print(kv([
        ("Employees", bold(f"{data['headcount']:,}") + dim("  (all addressable, any subset live)")),
        ("Divisions", f"{data['divisions']}"),
        ("Professions", f"{data['professions']} distinct roles"),
        ("Role variants", f"{data['role_variants']:,} (role × seniority × archetype)"),
        ("Distinct skills", f"{data['distinct_skills']}"),
        ("Genius floor", f"{data['genius_floor']} (enforced by re-genesis)"),
        ("Leadership", f"{org['leadership_seats']:,} across {org['depth']} levels, span {org['span_of_control']}"),
        ("Squads", f"{org['squads']:,} · avg team {org['avg_team_size']}"),
        ("Brains", f"{data['headcount']:,} unique · {data['brain']['params_per_brain']:,} params each"),
        ("Memory/brain", "≈2 KB fixed (sketch + handle ring) + regenerated traces"),
        ("Backend", f"{data['backend']['backend']} ({data['backend']['model']})"),
    ]))
    if "sample" in data:
        s = data["sample"]
        print(header(f"LIVE SAMPLE ({s['n']} materialised agents)"))
        print(kv([
            ("Genius index", f"min {s['genius_min']} · mean {s['genius_mean']}"),
            ("Distinct brains", f"{s['distinct_fingerprints']}/{s['n']}"),
            ("Divisions covered", f"{s['divisions_covered']}"),
            ("Roles covered", f"{s['roles_covered']}"),
        ]))
    company.close()
    return 0


def cmd_roles(args) -> int:
    from .taxonomy import CATALOG

    if args.search:
        hits = CATALOG.route(args.search, limit=args.limit)
        if not hits:
            print(yellow("No profession matched. Try broader words."))
            return 1
        rows = [[r.name, r.division[:38], str(len(r.skills)), f"{score:.1f}"] for r, score in hits]
        print(header(f"PROFESSIONS MATCHING {args.search!r}"))
        print(table(rows, ["Role", "Division", "Skills", "Match"]))
        return 0

    print(header("THE PROFESSION CATALOG"))
    for div in CATALOG.divisions:
        roles = CATALOG.by_division[div]
        print(f"\n{cyan('◆')} {bold(div)} {dim(f'({len(roles)} roles)')}")
        print("   " + ", ".join(r.name for r in roles))
    print(dim(f"\n{CATALOG.stats()}"))
    return 0


def cmd_org(args) -> int:
    company = _company(args)
    seat_id = args.seat if args.seat is not None else sd.h64("demo-seat", 1) % config.HEADCOUNT
    seat = company.seat(seat_id)
    if args.json:
        _print_json({
            "seat": seat.describe(),
            "chain": [s.describe() for s in company.hierarchy.chain(seat_id)],
            "reports": [s.describe() for s in company.hierarchy.reports(seat_id, limit=args.limit)],
        })
        company.close()
        return 0

    print(header(f"ORG CHART — seat #{seat_id:,}"))
    print(kv([
        ("Title", bold(seat.title)),
        ("Role", seat.role.name),
        ("Division", seat.division),
        ("Department", str(seat.department)),
        ("Squad", f"#{seat.squad}" if seat.squad >= 0 else "—"),
        ("Level", seat.level_name),
        ("Seniority", seat.seniority),
        ("Archetype", seat.archetype),
    ]))
    print(header("CHAIN OF COMMAND"))
    chain = company.hierarchy.chain(seat_id)
    for i, s in enumerate(chain):
        indent = "  " * i
        marker = "◆" if i == 0 else ("└─" if i == len(chain) - 1 else "├─")
        print(f"  {dim(indent)}{cyan(marker)} {s.title} {dim(f'#{s.index:,} · {s.division}')}")
    reports = company.hierarchy.reports(seat_id, limit=args.limit)
    if reports:
        print(header(f"DIRECT REPORTS ({len(reports)} shown)"))
        print(table([[r.title[:52], f"#{r.index:,}", r.division[:26]] for r in reports]))
    company.close()
    return 0


def cmd_agent(args) -> int:
    company = _company(args)
    agent = company.agent(args.agent_id)
    card = agent.card()
    if args.json:
        _print_json(card)
        company.close()
        return 0

    g = card["genius"]
    print(header(f"BRAIN — seat #{agent.id:,}"))
    print(kv([
        ("Title", bold(agent.title)),
        ("Division", card["division"]),
        ("Seniority", f"{card['seniority']} · {card['archetype']}"),
        ("Genius Index", bold(green(f"{g['genius_index']}")) + dim(f"  (floor {config.GENIUS_FLOOR})")),
        ("Fingerprint", card["fingerprint"]),
        ("Lessons absorbed", f"{card['lessons']:,}"),
        ("Mutable state", f"{card['mutable_state_bytes']:,} bytes (constant)"),
        ("Cortex", f"{card['cortex']['experts']} experts × rank {card['cortex']['rank']} × width {card['cortex']['width']} = {card['cortex']['params']:,} params"),
    ]))

    print(header("GENIUS DECOMPOSITION"))
    for k in ("depth", "breadth", "diversity", "plasticity", "rigor", "calibration",
              "workspace_stability", "expert_agreement"):
        print(f"  {k.ljust(20)} {bar(g[k])} {g[k]:.3f}")

    print(header("NEUROMODULATORS"))
    for k, v in card["neuromodulators"].items():
        print(f"  {k.ljust(12)} {bar(v, 1.0, 20, magenta)} {v:.2f}")

    print(header("SKILL MAP"))
    for skill, value in list(card["skills"].items())[:10]:
        print(f"  {skill[:32].ljust(34)}{bar(value, 1.0, 26)} {value:.3f}")
    print(dim(f"\n  memory: {card['memory']}"))
    company.close()
    return 0


def cmd_think(args) -> int:
    company = _company(args)
    out = company.delegate(args.task, args.agent_id)
    if args.json:
        _print_json(out)
        company.close()
        return 0
    t = out["thought"]
    agent = out["agent"]
    print(header(f"#{t['agent_id']:,} {t['role']}"))
    print(kv([
        ("Genius index", f"{t['genius_index']}"),
        ("Confidence", f"{t['confidence']}"),
        ("Consensus", f"{t['consensus']}"),
        ("Council", ", ".join(t["attended"])),
        ("Suppressed", ", ".join(t["suppressed"]) or "—"),
        ("Latency", f"{t['elapsed_ms']} ms · backend {t['backend']}"),
    ]))
    print(header("FRAMING"))
    print("  " + t["framing"].replace("\n", "\n  "))
    print(header("ANSWER"))
    print("  " + t["answer"].replace("\n", "\n  "))
    print(header("CRITIQUE THE ANSWER MUST SURVIVE"))
    print("  " + t["critique"].replace("\n", "\n  "))
    print(header("VERIFICATION"))
    print("  " + t["verification"].replace("\n", "\n  "))
    if t["recall"]:
        print(header("RECALLED MEMORY"))
        for r in t["recall"]:
            print(f"  {dim(r['handle'])} sim={r['similarity']}  {r['text'][:110]}")
    company.close()
    return 0


def cmd_project(args) -> int:
    company = _company(args)
    rep = company.launch_project(args.brief, size=args.size, context=args.context or "")
    if args.json:
        _print_json(rep)
        company.close()
        return 0

    print(header("TASK FORCE ROUTED"))
    print(table(
        [[m["title"][:46], m["division"][:28], f"{m['genius_index']:.1f}"] for m in rep["team"]],
        ["Seat", "Division", "GI"],
    ))
    print(header("COUNCIL CONTRIBUTIONS"))
    for contrib in rep["contributions"]:
        meta = dim("· GI {} · conf {}".format(contrib["genius_index"], contrib["confidence"]))
        print(f"\n  {cyan('◆')} {bold(contrib['role'])} {meta}")
        print(f"    {contrib['answer'][:300]}")
        print(f"    {dim('objection:')} {contrib['critique'][:200]}")
    print(header("DECISION MEMO (manager sign-off)"))
    print("  " + rep["memo"].replace("\n", "\n  "))
    print(header("COST"))
    print(kv([
        ("Team confidence", f"{rep['confidence']}"),
        ("Wall clock", f"{rep['elapsed_ms']} ms"),
        ("Memory writes", f"{rep['memory_delta']['writes']} → {rep['memory_delta']['physical_bytes']} bytes"),
        ("Marginal B/memory", f"{rep['memory_delta']['marginal_bytes_per_memory']}"),
        ("Backend", rep["backend"]["backend"]),
    ]))
    company.close()
    return 0


def cmd_learn(args) -> int:
    from .learning import TrainingLoop

    company = _company(args)
    loop = TrainingLoop(company, cohort=args.cohort)

    def on_step(res):
        print(
            f"  step {res.step:>4} │ lessons {res.lessons} │ "
            f"gain {res.avg_gain:.4f} │ capability {bar(res.capability, 1.0, 20)} "
            f"{res.capability:.4f} │ {res.seconds:.2f}s"
        )

    print(header("CONTINUAL LEARNING"))
    history = loop.run(steps=args.steps, forever=args.forever, on_step=on_step)
    print(header("RESULT"))
    state = history["state"]
    print(kv([
        ("Steps run", history["steps_run"]),
        ("Total lessons", f"{state['lessons']:,}"),
        ("Capability index", f"{state['capability']:.4f} (ratcheted: never decreases)"),
        ("Promotions", state["promotions"]),
        ("Reflections", state["reflections"]),
        ("Checkpoint", str(loop.checkpoint_path)),
    ]))
    print(kv([(k, v) for k, v in history["memory"].items()
              if k in ("writes", "dedup_hits", "physical_payload_bytes", "compression_ratio",
                       "marginal_bytes_per_memory")]))
    if args.json:
        _print_json(history)
    company.close()
    return 0


def cmd_memory(args) -> int:
    company = _company(args)
    if args.consolidate:
        print(cyan("consolidating (sleep pass) …"), company.store.consolidate())
    if args.verify:
        from .memory import regenerate_trace
        agent = company.agent(args.agent_id)
        text = "verify: idempotency keys are derived from the canonical request body"
        handle = agent.memory.write(text, kind="fact", salience=0.99)
        back = company.store.get(handle)
        print(kv([
            ("write", text),
            ("read back", back),
            ("identical", green("yes") if back == text else red("no")),
            ("brain bundle", f"{agent.memory.stats()['bundle_bytes']} bytes"),
        ]))
    report = company.ledger.report()
    if args.json:
        _print_json(report)
        company.close()
        return 0
    print(header("THE MEMORY BILL"))
    print(kv([
        ("Total memory writes", f"{report['writes']:,}"),
        ("Distinct payloads", f"{report['distinct_payloads']:,}"),
        ("Dedup hits (free)", f"{report['dedup_hits']:,}"),
        ("Procedural traces (0 B)", f"{report['regenerable_traces']:,}"),
        ("Physical payload", f"{report['physical_payload_bytes']:,} bytes"),
        ("Logical represented", f"{report['logical_bytes_represented']:,} bytes"),
        ("Compression", f"{report['compression_ratio']}×"),
        ("Marginal B/memory", f"{report['marginal_bytes_per_memory']}"),
        ("Per brain fixed cost", f"{report['per_brain_fixed_bytes']} bytes (sketch + handle ring)"),
        ("Whole fleet sketches", f"{report['projected_full_fleet_tb']} TB for all 40M brains"),
    ]))
    print("\n" + dim("  " + report["note"]))
    company.close()
    return 0


def cmd_audit(args) -> int:
    company = _company(args)
    result = company.audit(sample=args.sample)
    if args.json:
        _print_json(result)
        company.close()
        return 0
    print(header("SELF-AUDIT"))
    for ch in result["checks"]:
        mark = green(" PASS ") if ch["ok"] else red(" FAIL ")
        print(f"  [{mark}] {bold(ch['check'])}")
        print(f"          {dim(ch['detail'])}")
    verdict = green(result["verdict"]) if result["verdict"] == "PASS" else red(result["verdict"])
    print(f"\n  {verdict} — {result['passed']}/{result['total']} invariants hold\n")
    company.close()
    return 0 if result["verdict"] == "PASS" else 1


def cmd_serve(args) -> int:
    from .server import serve

    serve(host=args.host, port=args.port, backend=args.backend)
    return 0


def cmd_tool_schema(args) -> int:
    from .plugins.agent_tool import TOOL_SPEC

    print(json.dumps(TOOL_SPEC, indent=2))
    return 0


def cmd_muse(args) -> int:
    from .plugins.muse import manifest

    print(json.dumps(manifest(), indent=2))
    return 0


def cmd_doctor(args) -> int:
    import platform
    import shutil

    from .backends import resolve_backend

    b = resolve_backend(args.backend)
    print(header("DOCTOR"))
    checks = [
        ("python", platform.python_version(), sys.version_info >= (3, 10)),
        ("platform", platform.platform()[:48], True),
        ("sqlite", __import__("sqlite3").sqlite_version, True),
        ("data dir", str(config.DATA_DIR), config.DATA_DIR.exists() or config.DATA_DIR.parent.exists()),
        ("disk free", f"{shutil.disk_usage(Path.home()).free / 1e9:.1f} GB", True),
        ("headcount", f"{config.HEADCOUNT:,}", config.HEADCOUNT >= 40_000_000),
        ("backend", f"{b.name} / {b.model}", True),
    ]
    for name, detail, ok in checks:
        print(f"  [{green(' OK ') if ok else red('WARN')}] {name.ljust(12)} {detail}")
    if not b.live:
        print(dim("\n  offline rehearsal engine active — set OPENAI_API_KEY / ANTHROPIC_API_KEY / "
                  "OLLAMA_HOST / OMNICORP_CMD to use a live model."))
    return 0


def cmd_demo(args) -> int:
    from .company import Company
    from .learning import TrainingLoop

    company = Company(data_dir=args.data_dir or config.DATA_DIR, backend=args.backend)
    print(banner())

    data = company.census(sample=args.sample)
    print(header("1 · CENSUS"))
    print(kv([
        ("Employees", bold(f"{data['headcount']:,}")),
        ("Divisions", data["divisions"]),
        ("Professions", data["professions"]),
        ("Skills", data["distinct_skills"]),
        ("Live sample", f"{data['sample']['n']} brains · genius min {data['sample']['genius_min']} "
                        f"· {data['sample']['distinct_fingerprints']} unique"),
    ]))

    seat = sd.h64("demo", 2026) % config.HEADCOUNT
    agent = company.agent(seat)
    print(header("2 · ONE EMPLOYEE, ONE BRAIN"))
    print(kv([
        ("Seat", f"#{seat:,}"),
        ("Title", agent.title),
        ("Division", agent.seat.division),
        ("Genius index", green(f"{agent.brain.profile.index:.2f}")),
        ("Skills", ", ".join(list(agent.brain.skills)[:5])),
        ("Mutable state", f"{len(agent.brain.state_bytes()):,} bytes"),
    ]))

    print(header("3 · CHAIN OF COMMAND"))
    for i, s in enumerate(company.hierarchy.chain(seat)):
        where = "" if s.level == 7 else dim(f" · {s.division}")
        print(f"  {'  ' * i}{cyan('╰─')} {s.title}{where} {dim(f'#{s.index:,}')}")

    print(header("4 · A PROJECT"))
    rep = company.launch_project(
        args.brief or "Cut inference cost 60% without losing evaluation quality on our agent product"
    )
    print(table([[m["title"][:44], m["division"][:26], f"{m['genius_index']:.1f}"] for m in rep["team"]],
                ["Seat", "Division", "GI"]))
    print(f"\n  {bold('MEMO')}\n  " + rep["memo"].replace("\n", "\n  ")[:1200])

    print(header("5 · LEARNING"))
    loop = TrainingLoop(company, cohort=args.cohort)
    out = loop.run(steps=args.steps,
                   on_step=lambda r: print(f"  step {r.step:>3} capability {bar(r.capability)} {r.capability:.4f}"))
    print(kv([("Capability index", f"{out['state']['capability']:.4f} (ratcheted)"),
              ("Lessons", out["state"]["lessons"]),
              ("Promotions", out["state"]["promotions"])]))

    print(header("6 · THE MEMORY BILL"))
    rep_mem = company.ledger.report()
    print(kv([
        ("Writes", f"{rep_mem['writes']:,}"),
        ("Dedup hits", f"{rep_mem['dedup_hits']:,}"),
        ("Procedural traces", f"{rep_mem['regenerable_traces']:,} (0 bytes)"),
        ("Physical", f"{rep_mem['physical_payload_bytes']:,} bytes"),
        ("Logical", f"{rep_mem['logical_bytes_represented']:,} bytes"),
        ("Compression", f"{rep_mem['compression_ratio']}×"),
        ("Full fleet sketches", f"{rep_mem['projected_full_fleet_tb']} TB"),
    ]))

    print(header("7 · SELF-AUDIT"))
    a = company.audit(sample=args.sample)
    for ch in a["checks"]:
        print(f"  [{green(' PASS ') if ch['ok'] else red(' FAIL ')}] {ch['check']} {dim('— ' + ch['detail'][:70])}")
    print(f"\n  {bold(green(a['verdict']))} {a['passed']}/{a['total']}\n")
    company.close()
    return 0 if a["verdict"] == "PASS" else 1


def cmd_install(args) -> int:
    from .installer import install

    return install(repo=args.repo, prefix=args.prefix, quiet=False)


# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    from . import config as cfg

    p = argparse.ArgumentParser(
        prog="omnicorp",
        description=f"OMNICORP Ω — {cfg.HEADCOUNT:,} agent AI company you can install anywhere.",
        epilog="Start with: omnicorp demo",
    )
    p.add_argument("--version", action="version", version=f"omnicorp {cfg.VERSION}")
    p.add_argument("--backend", default=None,
                   help="offline | openai | anthropic | ollama | command (default: auto)")
    p.add_argument("--data-dir", default=None, help="where memory lives (default ~/.omnicorp)")
    sub = p.add_subparsers(dest="command")

    s = sub.add_parser("demo", help="run the full showcase")
    s.add_argument("--brief", default=None)
    s.add_argument("--steps", type=int, default=5)
    s.add_argument("--cohort", type=int, default=6)
    s.add_argument("--sample", type=int, default=24)
    s.set_defaults(func=cmd_demo)

    s = sub.add_parser("census", help="who works here")
    s.add_argument("--sample", type=int, default=8)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_census)

    s = sub.add_parser("roles", help="list or search professions")
    s.add_argument("--search", default=None)
    s.add_argument("--limit", type=int, default=12)
    s.set_defaults(func=cmd_roles)

    s = sub.add_parser("org", help="org chart and chain of command")
    s.add_argument("--seat", type=int, default=None, dest="seat")
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_org)

    s = sub.add_parser("agent", help="inspect one brain")
    s.add_argument("agent_id", type=int)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_agent)

    s = sub.add_parser("think", help="one agent answers one task")
    s.add_argument("agent_id", type=int)
    s.add_argument("task")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_think)

    s = sub.add_parser("project", help="route a brief to a task force")
    s.add_argument("brief")
    s.add_argument("--size", type=int, default=None)
    s.add_argument("--context", default="")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_project)

    s = sub.add_parser("learn", help="continual learning loop")
    s.add_argument("--steps", type=int, default=10)
    s.add_argument("--cohort", type=int, default=8)
    s.add_argument("--forever", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_learn)

    s = sub.add_parser("memory", help="the memory bill")
    s.add_argument("--json", action="store_true")
    s.add_argument("--verify", action="store_true", help="write and read back a memory")
    s.add_argument("--consolidate", action="store_true", help="run the sleep pass")
    s.add_argument("--agent-id", type=int, default=1, dest="agent_id")
    s.set_defaults(func=cmd_memory)

    s = sub.add_parser("audit", help="prove the invariants")
    s.add_argument("--sample", type=int, default=24)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_audit)

    s = sub.add_parser("serve", help="HTTP API for any CLI / agent / IDE")
    s.add_argument("--host", default=cfg.HOST)
    s.add_argument("--port", type=int, default=cfg.PORT)
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser("tool-schema", help="JSON tool definitions for AI agents")
    s.set_defaults(func=cmd_tool_schema)

    s = sub.add_parser("muse", help="MUSE AI plugin manifest")
    s.set_defaults(func=cmd_muse)

    s = sub.add_parser("doctor", help="environment check")
    s.set_defaults(func=cmd_doctor)

    s = sub.add_parser("install", help="install or repair the company")
    s.add_argument("repo", nargs="?", default=None)
    s.add_argument("--prefix", default=None)
    s.set_defaults(func=cmd_install)

    s = sub.add_parser("banner", help="print the banner")
    s.set_defaults(func=cmd_banner)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        print(banner())
        parser.print_help()
        return 0
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print(dim("\ninterrupted — state saved"))
        return 130
    except BrokenPipeError:
        return 0
    except Exception as exc:  # noqa: BLE001
        if getattr(args, "json", False):
            print(json.dumps({"error": str(exc)}))
            return 1
        print(red(f"error: {exc}"))
        if "--trace" in sys.argv:
            raise
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
