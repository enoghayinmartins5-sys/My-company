# OMNICORP Ω

**A 40,000,000-agent AI company you can install into any CLI, any agent, and MUSE AI.**

34 divisions · 242 digital professions · 791 distinct skills · an 8-level hierarchy ·
a unique brain for every seat · a genius floor that is *enforced, not promised* ·
continual learning · and memory whose marginal cost is zero.

```bash
python3 install_omnicorp.py --demo          # from the single uploaded file, no network needed
# or, once installed, from any shell:
Install https://github.com/enoghayinmartins5-sys/My-company
omnicorp demo
omni project "cut inference cost 60% without losing evaluation quality"
```

---

## 1. What this actually is

OMNICORP is a working multi-agent organisation engine. It gives you:

| You asked for | What is built | Where |
|---|---|---|
| 40,000,000 agent workers | 40,000,000 **exactly** addressable seats. Seat `n` is computed arithmetically in O(1); any subset can be alive at once, on a laptop | `omnicorp/hierarchy.py` |
| Every digital/AI profession on earth | 242 profession archetypes across 34 divisions, × 7 seniority levels × 5 archetypes = **8,435 role variants**, 791 distinct skills | `omnicorp/taxonomy.py` |
| A brain for every worker, duplicated randomly | Every seat gets its own brain: mixture-of-experts cortex, router, neuromodulator genes, skill map, metacognition. Generated from `(genesis seed, agent id)` so all 40M are **unique but reproducible** | `omnicorp/brain.py` |
| Brains that learn forever | `learn()` is a rank-1 plasticity update in a **fixed-size** buffer. Lesson #1 and lesson #10⁹ cost the same bytes | `brain.py`, `learning.py` |
| Memory that consumes no space | Four mechanisms: procedural regeneration (0 B), content-addressed dedup (shared knowledge stored once), a fixed 512-byte holographic sketch per mind, and constant-size plasticity | `omnicorp/memory.py` |
| Hierarchy | 1 CEO → 8 division chiefs → 64 SVPs → 512 VPs → 4,096 directors → 32,768 sr managers → 262,144 managers → 4.41M squads (1 lead + 8) = **exactly 40,000,000** | `hierarchy.py` |
| Every agent a genius | Genius Index computed from depth, breadth, expert specialisation, plasticity, rigour, calibration; genesis **re-rolls deterministically until GI ≥ 90** | `brain.py`, `TestBrains` |
| The company keeps improving | Curriculum → deliberate practice on weakest skill → reflection → promotions; capability index is **ratcheted** (never decreases) | `learning.py` |
| Installs into any CLI / agent / MUSE AI | `Install <repo>`, single-file upload, `pip`, HTTP API, JSON tool schema, `OMNICORP_CMD` bridge for any CLI agent | `installer.py`, `server.py`, `plugins/` |

### What it is not (read this)

Honesty is part of the design, so here is the boundary:

- **40,000,000 simultaneous LLM inferences is not physically possible** on any machine you own. OMNICORP separates the *organisation* from the *inference substrate*: all 40M are addressable, the live cohort is bounded by hardware, and everyone shares one model backend. This is exactly how real companies work — 40M employees do not think at the same instant either.
- **"Genius" is a measured composite, not an IQ test.** The Genius Index is defined in `brain.py:_measure()` from six computed components. You can read the formula, change the floor, and re-run the audit.
- **"Memory without space" is not literal magic.** It is four real mechanisms with measured ratios (§5). Content that genuinely cannot be derived must be stored once — that is information theory, not a bug. What *is* true: the marginal cost of a repeated lesson is 0 bytes, a derivable trace costs 24 bytes, and a brain's state stops growing after ~1.4 KB forever.
- The default backend is an **offline rehearsal engine** so the whole thing runs with zero keys and zero network. Attach a real model for real intelligence (§7).

---

## 2. Install

### Option A — the single file (works offline, works from a chat box)

Upload/send `install_omnicorp.py` to any agent or machine, then:

```bash
python3 install_omnicorp.py            # install
python3 install_omnicorp.py --demo     # install + full showcase
python3 install_omnicorp.py --verify   # self-audit
python3 install_omnicorp.py --extract /tmp/omnicorp   # unpack only
python3 install_omnicorp.py --uninstall
```

It contains the entire package (zlib + base64 tar), needs nothing but Python ≥ 3.10, and writes:

```
~/.omnicorp/
  lib/omnicorp/         the package
  bin/omnicorp          launcher (added to PATH)
  install_omnicorp.py   kept, so `Install <repo>` always works
  data/                 memory, checkpoints, ledger
```

### Option B — from GitHub

```bash
Install https://github.com/enoghayinmartins5-sys/My-company   # after option A
# or directly:
git clone https://github.com/enoghayinmartins5-sys/My-company && cd My-company
python3 install_omnicorp.py
# or:
pip install git+https://github.com/enoghayinmartins5-sys/My-company
```

`Install` is a real shell function added to `.bashrc`/`.zshrc`/fish. Capital I, repo link in front, nothing else.

---

## 3. Use it

```bash
omnicorp demo                          # the whole company in one command
omnicorp census                        # 40M employees, 34 divisions, memory bill
omnicorp roles --search "vector database"
omnicorp org --seat 31577172           # chain of command up to the CEO
omnicorp agent 31577172                # one brain: cortex, genes, genius breakdown
omnicorp think 31577172 "how do we cut cold-start latency?"
omnicorp project "Harden our RAG pipeline against prompt injection"
omnicorp learn --steps 25              # continual improvement, checkpointed
omnicorp memory --verify               # write a memory, read it back
omnicorp audit                         # prove the invariants
omnicorp serve                         # HTTP API + live dashboard
```

Every command takes `--json` for machine consumption.

---

## 4. How a thought happens (the Genius Protocol)

One agent's answer is not one model call. It is five passes (`cognition.py`):

1. **Frame** — restate the brief as coupled workstreams, name the binding constraint, pick the metric that would prove success.
2. **Council** — 3–5 internal selves (analyst, architect, builder, critic, verifier, ethicist) answer *independently*, at temperatures derived from that agent's neuromodulator genes.
3. **Workspace competition** — only **four** drafts reach consciousness; the rest are recorded as suppressed. The bottleneck is computed, not assumed.
4. **Adversarial critique → synthesis** — the critic attacks the surviving drafts; the synthesis pass must answer the objection.
5. **Verification** — consensus across drafts (Jaccard), skill-match against the agent's proficiency map, and metacognitive calibration combine into a confidence score. Low consensus ⇒ low confidence, and the agent says so.

Then a **manager** (the squad lead in whose hierarchy the team sits) collapses the drafts into a decision memo, which is stored as a deduplicated engram. `launch_project()` returns the team, every contribution with provenance, the memo, the confidence, and the memory cost.

---

## 5. The memory bill (measured, not claimed)

Four mechanisms, each removing a different term:

| Mechanism | What it removes | Measured |
|---|---|---|
| **Procedural regeneration** | ~200 B of text → a 24-byte handle; content is rebuilt bit-for-bit from `(agent, index)` | `procedural_memory_roundtrip` test |
| **Content-addressed dedup** | The same lesson held by N agents is stored **once** | 50 repeats cost **0 bytes** (`memory_marginal_cost_is_zero`) |
| **Holographic sketch** | A 512-byte vector-symbolic bundle summarises every association; membership ("have I seen this?") at AUC ≈ 0.96 for 64 traces | `TestMemory` |
| **Fixed-size plasticity** | Brain state stops growing: `E×r×d` accumulator with decay | 500 lessons → **±8 bytes** (`test_plasticity_state_is_constant_size`) |

```
$ omnicorp memory
  writes                 1,204
  distinct payloads        118
  dedup hits             1,086   (free)
  procedural traces        312   (0 bytes)
  physical payload       9,842 B
  logical represented  241,006 B
  compression            24.5×
  per brain fixed cost   2,048 B   (512 B sketch + 64 × 24 B handle ring)
  whole fleet sketches    82 GB     for all 40M brains (0.08 TB)
```

Whole-fleet sketches are ~82 GB of *fixed* cost regardless of how long the company runs or how much it learns. Without the sketch, 40M brains each holding their history would be petabytes and growing.

Run `omnicorp audit` to reproduce all of this on your machine:

```
[ PASS ] headcount_exact             299593 leadership + 39700407 contributors = 40000000
[ PASS ] seats_bijective             500/500 sampled seats distinct
[ PASS ] every_agent_is_a_genius     min genius index 90.17 over 24 sampled brains (floor 90.0)
[ PASS ] brains_are_unique           24/24 distinct brain fingerprints
[ PASS ] memory_marginal_cost_is_zero 50 repeated writes cost 0 bytes
[ PASS ] procedural_memory_roundtrip 24-byte handle regenerates byte-identical text
[ PASS ] brain_size_constant         1406 -> 1408 bytes after 200 lessons
[ PASS ] catalog_covers_all_divisions 34 divisions, 242 professions
```

---

## 6. Continual improvement

`omnicorp learn --forever` runs a curriculum forever, checkpointing to `~/.omnicorp/checkpoint.json`:

- every agent practises its **weakest** skill (deliberate practice, not random replay);
- the lesson is absorbed as a rank-1 update and written to memory (regenerated or deduplicated);
- every 5th step someone **reflects** through the Genius Protocol and stores the reflection;
- mastery events are recorded in the career table;
- the **capability index is ratcheted**: `capability = max(previous, observed)`. A regression is treated as a bug, and the published number never goes down.

---

## 7. Model backends

OMNICORP is model-agnostic by design: the brain is the *cognitive policy*, the model is just the language substrate.

```bash
export OPENAI_API_KEY=...          # any OpenAI-compatible endpoint (OPENAI_BASE_URL)
export ANTHROPIC_API_KEY=...       # Anthropic messages API
export OLLAMA_HOST=http://localhost:11434   # local models
export OMNICORP_CMD='llm -m gpt-4o-mini'    # any CLI agent, prompt on stdin
omnicorp --backend offline project "..."    # force the deterministic engine
```

`omnicorp doctor` tells you which backend resolved and why.

---

## 8. Install it *into* things

**HTTP** (`omnicorp serve`, binds `0.0.0.0:8020`, CORS open, dashboard at `/`):

```
GET  /health  /census  /metrics  /audit  /roles?q=rag  /tools
POST /think    {"agent_id": 123, "task": "..."}
POST /project  {"brief": "...", "size": 9}
POST /learn    {"steps": 5}
```

**Any language / any agent framework** — the universal adapter:

```bash
echo '{"brief":"cut cloud spend 30%"}' | python3 -m omnicorp.plugins.agent_tool project
```

**MUSE AI / plugin manifests** — `omnicorp muse` prints a manifest with tool schemas and an `instructions_for_the_agent` block.

**Python**:

```python
from omnicorp import Company

with Company() as company:
    print(company.census()["headcount"])            # 40000000
    agent = company.agent(31_577_172)               # any seat, O(ms)
    print(agent.card()["genius"])                   # GI 92.4 …
    print(company.launch_project("Ship SOC 2 in 6 weeks")["memo"])
```

---

## 9. Add professions

The catalog is data. Add a tuple and you get a populated cohort with brains:

```python
# omnicorp/taxonomy.py
("Underwater Data Centres", (
    ("Subsea Cooling Engineer", "heat exchangers, marine corrosion, pumping, telemetry"),
)),
```

Every division in the catalog is populated automatically by the org resolver, and routing picks the new role up immediately.

---

## 10. Tests

```bash
python3 -m unittest discover -s tests -v     # 32 tests, ~18 s
```

They cover: exact headcount, seat bijectivity, chain-of-command to the CEO, every profession reachable, brain determinism and uniqueness, the genius floor, constant-size plasticity, state round-trip, zero-cost dedup, procedural regeneration, holographic discrimination, fixed memory budget, thought provenance, routing relevance, ratcheted capability, the full audit, the CLI, and the single-file installer.

---

## 11. Layout

```
omnicorp/
  config.py       tunables (env-overridable)
  seed.py         deterministic genesis primitives
  taxonomy.py     242 professions / 34 divisions / 791 skills
  hierarchy.py    40,000,000 seats by arithmetic
  brain.py        MoE cortex, genes, Genius Index, plasticity, workspace
  memory.py       engram CAS, holographic sketch, regeneration, ledger
  cognition.py    the Genius Protocol (5 passes)
  backends.py     offline / OpenAI / Anthropic / Ollama / command
  company.py      agents, task forces, projects, census, self-audit
  learning.py     curriculum, reflection, promotions, ratchet
  cli.py          omnicorp …
  server.py       JSON API + dashboard
  installer.py    prefix install, launcher, verification
  plugins/        agent_tool.py · muse.py · shell.py
install_omnicorp.py   single-file installer (embedded payload)
tools/build_single_file.py
tests/test_omnicorp.py
```

MIT licensed. No dependencies. Python ≥ 3.10.
