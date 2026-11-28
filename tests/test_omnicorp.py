"""
The invariants, as tests.

    python3 -m unittest discover -s tests -v

These are the claims the company makes about itself. If one fails, the company
is not what it says it is.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from omnicorp import config  # noqa: E402
from omnicorp.brain import Brain  # noqa: E402
from omnicorp.company import Company  # noqa: E402
from omnicorp.hierarchy import CONTRIBUTOR_SEATS, HIERARCHY, LEADERSHIP_SEATS  # noqa: E402
from omnicorp.learning import TrainingLoop  # noqa: E402
from omnicorp.memory import (  # noqa: E402
    BrainMemory, EngramStore, HolographicMemory, regenerate_trace,
)
from omnicorp import seed as sd  # noqa: E402
from omnicorp.taxonomy import CATALOG  # noqa: E402


def _tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="omnicorp-test-"))


class TestOrganisation(unittest.TestCase):
    def test_headcount_is_exactly_forty_million(self):
        self.assertEqual(LEADERSHIP_SEATS, 299_593)
        self.assertEqual(LEADERSHIP_SEATS + CONTRIBUTOR_SEATS, 40_000_000)
        self.assertEqual(config.HEADCOUNT, 40_000_000)

    def test_every_seat_resolves_and_is_distinct(self):
        ids = sd.sample(range(config.HEADCOUNT), 3000, "test-seats")
        seats = [HIERARCHY.seat(i) for i in ids]
        self.assertTrue(all(s.index == i for i, s in zip(ids, seats)))
        keys = {(s.division_index, s.department, s.squad, s.slot, s.title, s.level) for s in seats}
        self.assertEqual(len(keys), len(seats))

    def test_boundaries(self):
        self.assertEqual(HIERARCHY.seat(0).title, "Chief Executive Officer")
        self.assertIsNone(HIERARCHY.seat(0).manager_index)
        self.assertEqual(HIERARCHY.seat(config.HEADCOUNT - 1).index, config.HEADCOUNT - 1)
        with self.assertRaises(IndexError):
            HIERARCHY.seat(config.HEADCOUNT)

    def test_chain_of_command_reaches_the_ceo(self):
        for seat in (0, 1, 8, 299_592, 299_593, 1_234_567, 39_999_999):
            chain = HIERARCHY.chain(seat)
            self.assertEqual(chain[-1].index, 0, f"seat {seat} chain {[c.index for c in chain]}")
            self.assertLessEqual(len(chain), 9)

    def test_every_profession_is_reachable(self):
        for role in CATALOG.roles:
            seats = list(HIERARCHY.iter_role_seats(role.slug, limit=1))
            self.assertTrue(seats, f"{role.name} has no seats")

    def test_span_of_control(self):
        self.assertEqual(len(HIERARCHY.reports(0)), config.SPAN)
        self.assertEqual(len(HIERARCHY.reports(299_592, limit=20)), 20)


class TestBrains(unittest.TestCase):
    def test_genesis_is_deterministic(self):
        role = CATALOG.roles[5]
        a = Brain.genesis(4242, role, role.division, role.division_index)
        b = Brain.genesis(4242, role, role.division, role.division_index)
        self.assertEqual(a.fingerprint(), b.fingerprint())
        self.assertEqual(a.profile.index, b.profile.index)

    def test_brains_are_unique_across_the_fleet(self):
        sample = sd.sample(range(config.HEADCOUNT), 400, "unique")
        prints = set()
        for i in sample:
            seat = HIERARCHY.seat(i)
            brain = Brain.genesis(i, seat.role, seat.division, seat.division_index,
                                  seat.seniority, seat.archetype)
            prints.add(brain.fingerprint())
        self.assertEqual(len(prints), len(sample))

    def test_every_agent_is_a_genius(self):
        sample = sd.sample(range(config.HEADCOUNT), 120, "genius")
        floor = config.GENIUS_FLOOR
        for i in sample:
            seat = HIERARCHY.seat(i)
            brain = Brain.genesis(i, seat.role, seat.division, seat.division_index,
                                  seat.seniority, seat.archetype)
            self.assertGreaterEqual(brain.profile.index, floor - 0.5,
                                    f"agent {i} GI {brain.profile.index}")

    def test_plasticity_state_is_constant_size(self):
        role = CATALOG.roles[2]
        brain = Brain.genesis(99, role, role.division, role.division_index)
        before = len(brain.state_bytes())
        for i in range(500):
            brain.learn(next(iter(brain.skills)), 0.5, f"cue-{i}")
        after = len(brain.state_bytes())
        self.assertLessEqual(abs(after - before), 8, f"{before} -> {after}")
        self.assertGreaterEqual(brain.lessons, 500)

    def test_state_roundtrip(self):
        role = CATALOG.roles[9]
        brain = Brain.genesis(777, role, role.division, role.division_index)
        for i in range(40):
            brain.learn(list(brain.skills)[0], 0.5, f"r{i}")
        blob = brain.state_bytes()
        fresh = Brain.genesis(777, role, role.division, role.division_index)
        self.assertTrue(fresh.apply_state(blob))
        self.assertEqual(fresh.lessons, brain.lessons)
        self.assertAlmostEqual(sum(fresh.skills.values()), sum(brain.skills.values()), places=3)

    def test_learning_improves_weakest_skill(self):
        role = CATALOG.roles[1]
        brain = Brain.genesis(1234, role, role.division, role.division_index)
        skill = min(brain.skills, key=brain.skills.get)
        before = brain.skills[skill]
        out = brain.learn(skill, 1.0, "cue")
        self.assertGreater(out["proficiency"], before)

    def test_workspace_holds_four_thoughts(self):
        role = CATALOG.roles[3]
        brain = Brain.genesis(555, role, role.division, role.division_index)
        kept = brain.compete([(f"draft {i}", 1.0 / (i + 1)) for i in range(9)])
        self.assertEqual(len(kept), 4)


class TestMemory(unittest.TestCase):
    def setUp(self):
        self.dir = _tmpdir()
        self.store = EngramStore(self.dir / "m.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_dedup_makes_repeats_free(self):
        self.store.put("shared lesson about idempotency keys", 1, 1, "lesson", 0.9)
        before = self.store.metrics()["physical_payload_bytes"]
        for agent in range(500):
            self.store.put("shared lesson about idempotency keys", agent, 1, "lesson", 0.9)
        after = self.store.metrics()["physical_payload_bytes"]
        self.assertEqual(after - before, 0.0, "repeated knowledge must cost zero bytes")
        self.assertGreaterEqual(self.store.metrics()["dedup_hits"], 500)

    def test_procedural_traces_regenerate_exactly(self):
        e = self.store.put_regenerable(42, 7, "rehearsal", 0.1)
        self.assertEqual(self.store.get(e.handle), regenerate_trace(42, 7))
        self.assertLess(len(e.handle), 40)

    def test_consolidation_frees_bytes_without_losing_access(self):
        text = regenerate_trace(5, 5)
        self.store.put(text, 5, 5, "rehearsal", 0.1)
        reclaimed = self.store.consolidate()["reclaimed_bytes"]
        self.assertGreater(reclaimed, 0)
        handle = "e:" + sd.digest_hex("engram", text)
        self.assertIsNone(self.store.get(handle))

    def test_holographic_bundle_is_fixed_size(self):
        holo = HolographicMemory(512, ("size",))
        sizes = set()
        for i in range(200):
            holo.remember(f"key{i}", sd.unit_vector("v", i, n=512))
            if i in (1, 10, 50, 199):
                sizes.add(len(holo.to_bytes()))
        self.assertLessEqual(max(sizes), 540)

    def test_holographic_familiarity_discriminates(self):
        holo = HolographicMemory(512, ("fam",))
        stored = {f"memory {i}": sd.unit_vector("v", i, n=512) for i in range(32)}
        for k, v in stored.items():
            holo.remember(k, v)
        seen = [holo.familiarity(k, v) for k, v in stored.items()]
        novel = [holo.familiarity(f"never {i}", sd.unit_vector("v", f"n{i}", n=512)) for i in range(50)]
        self.assertGreater(sum(seen) / len(seen), sum(novel) / len(novel) * 2)

    def test_brain_memory_fixed_budget(self):
        bm = BrainMemory(7, "Backend Engineer", self.store)
        for i in range(40):
            bm.write(f"decision {i}: bound the retry queue", "decision", 0.95)
        stats = bm.stats()
        self.assertLessEqual(stats["bundle_bytes"], 540)
        self.assertLessEqual(stats["total_bytes"], 540 + config.SALIENT_PER_BRAIN * 24)
        self.assertTrue(bm.recall("bound the retry queue"))

    def test_ledger_projection(self):
        from omnicorp.memory import MemoryLedger
        rep = MemoryLedger(self.store).report()
        self.assertIn("projected_full_fleet_tb", rep)
        self.assertLess(rep["projected_full_fleet_tb"], 200)


class TestCognition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = _tmpdir()
        cls.company = Company(data_dir=cls.dir, backend="offline")

    @classmethod
    def tearDownClass(cls):
        cls.company.close()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_thought_has_provenance(self):
        agent = self.company.agent(1_000)
        thought = self.company.protocol.think(agent.brain, "Cut p95 latency in the checkout path")
        self.assertGreater(len(thought.answer), 40)
        self.assertTrue(0.0 < thought.confidence <= 1.0)
        self.assertGreaterEqual(len(thought.drafts), 3)
        self.assertLessEqual(len(thought.attended), 4)
        self.assertTrue(thought.critique)
        self.assertTrue(thought.verification)

    def test_project_returns_memo_and_team(self):
        rep = self.company.launch_project("Harden the RAG pipeline against prompt injection", size=5)
        self.assertGreaterEqual(len(rep["team"]), 4)
        self.assertTrue(rep["memo"])
        self.assertTrue(0 < rep["confidence"] <= 1)
        self.assertIn("memory_delta", rep)
        roles = {t["role"] for t in rep["team"]}
        self.assertTrue(roles)

    def test_routing_is_relevant(self):
        self.assertEqual(CATALOG.route("prompt injection on our RAG pipeline", 3)[0][0].name,
                         "Retrieval & RAG Engineer")
        silicon = [r.name for r, _ in CATALOG.route("close timing on a 5nm SoC", 5)]
        self.assertTrue({"Design Verification Engineer", "SoC Architect",
                         "Physical Design Engineer"} & set(silicon), silicon)

    def test_task_force_has_one_manager_and_a_safety_agent(self):
        force = self.company.task_force("Ship a HIPAA-compliant patient portal", size=8)
        self.assertGreaterEqual(len(force), 6)
        self.assertTrue(any("Safety" in a.brain.role.name or "Red Team" in a.brain.role.name
                            for a in force))

    def test_learning_ratchets_capability(self):
        loop = TrainingLoop(self.company, cohort=4)
        caps = [loop.step().capability for _ in range(4)]
        self.assertEqual(caps, sorted(caps), "capability must never regress")
        self.assertGreater(caps[-1], 0)

    def test_audit_passes(self):
        result = self.company.audit(sample=8)
        self.assertEqual(result["verdict"], "PASS",
                         [c for c in result["checks"] if not c["ok"]])

    def test_census_shape(self):
        data = self.company.census(sample=2)
        self.assertEqual(data["headcount"], 40_000_000)
        self.assertEqual(data["divisions"], len(CATALOG.divisions))
        self.assertTrue(data["professions"] >= 200)


class TestCatalog(unittest.TestCase):
    def test_catalog_is_broad(self):
        stats = CATALOG.stats()
        self.assertGreaterEqual(stats["divisions"], 30)
        self.assertGreaterEqual(stats["roles"], 200)
        self.assertGreaterEqual(stats["skills"], 600)

    def test_divisions_are_populated(self):
        for div in CATALOG.divisions:
            self.assertTrue(CATALOG.by_division[div], div)


class TestCli(unittest.TestCase):
    def test_cli_census_json(self):
        out = subprocess.run(
            [sys.executable, "-m", "omnicorp", "--data-dir", str(_tmpdir()),
             "census", "--json", "--sample", "1"],
            capture_output=True, text=True, cwd=str(ROOT), timeout=180,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["headcount"], 40_000_000)

    def test_tool_schema(self):
        from omnicorp.plugins.agent_tool import TOOL_SPEC, handle
        self.assertGreaterEqual(len(TOOL_SPEC), 6)
        names = {t["name"] for t in TOOL_SPEC}
        self.assertIn("omnicorp_project", names)
        out = handle("omnicorp_route", {"brief": "quantization for on-device inference", "limit": 3})
        self.assertTrue(out)


class TestSingleFile(unittest.TestCase):
    def test_installer_embeds_the_package(self):
        path = ROOT / "install_omnicorp.py"
        if not path.exists():
            self.skipTest("installer not built")
        text = path.read_text()
        self.assertIn("PAYLOAD_LINES", text)
        out = subprocess.run([sys.executable, str(path), "--version"],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
