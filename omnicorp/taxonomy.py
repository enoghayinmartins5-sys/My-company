"""
The profession catalog.

Every digital / technological / AI profession we can enumerate, grouped into
34 divisions. This is the *template space*: brains are generated against these
role archetypes, and the org resolver assigns every one of the 40,000,000 seats
to a role so that all divisions and all roles are populated.

Role records are intentionally data-only so the catalog can be extended by
anyone (add a tuple, get a cohort) — which is how the company keeps growing
new professions without a code change.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterator

from . import seed as sd

STOP = {
    "and", "of", "the", "for", "with", "in", "to", "a", "an", "on", "&",
    "systems", "system", "engineer", "engineering", "developer", "specialist",
    "lead", "manager", "scientist", "analyst", "architect", "researcher",
}


# Words that appear across so many professions that matching one of them alone
# is not evidence of relevance.
GENERIC = frozenset({
    "pipeline", "latency", "data", "system", "design", "security", "model", "platform",
    "service", "code", "api", "cloud", "network", "test", "build", "deploy", "scale",
    "performance", "storage", "search", "learning", "training", "inference", "monitoring",
    "automation", "integration", "engineering", "software", "digital", "tools", "quality",
    "management", "analysis", "planning", "review", "pipeline", "metrics",
})


# Business-generic words carry almost no routing signal: every brief contains
# them, and no profession is distinguished by them.
LOW_SIGNAL = frozenset({
    "product", "agent", "agents", "quality", "cost", "cut", "improve", "improves",
    "reduce", "reducing", "launch", "build", "building", "make", "new", "help", "need",
    "want", "work", "team", "business", "customer", "customers", "feature", "features",
    "plan", "plans", "project", "projects", "use", "uses", "using", "without", "losing",
    "more", "less", "best", "good", "great", "fast", "slow", "big", "small", "company",
    "our", "their", "should", "would", "could", "want", "like", "need", "get", "keep",
    "across", "within", "while", "about", "into", "over", "under", "than", "then",
    "support", "supporting", "services", "process", "processes", "flow", "flows",
})


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s


def _tags(text: str) -> tuple[str, ...]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return tuple(w for w in words if w not in STOP and len(w) > 2)


@dataclass(frozen=True)
class Role:
    name: str
    division: str
    division_index: int
    slug: str
    skills: tuple[str, ...]
    tags: frozenset[str]
    tier: str = "individual"

    def profile(self) -> dict:
        return {
            "role": self.name,
            "slug": self.slug,
            "division": self.division,
            "skills": list(self.skills),
        }


# --------------------------------------------------------------------------
# (division name, [(role name, "comma separated skills"), ...])
# --------------------------------------------------------------------------
DIVISION_DATA: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Artificial Intelligence & Foundation Models", (
        ("ML Research Scientist", "deep learning, optimization theory, transformers, experiment design, statistical inference"),
        ("LLM Pretraining Engineer", "distributed training, data curation, tokenizers, scaling laws, GPU kernels"),
        ("Post-Training RLHF Engineer", "reinforcement learning, preference modeling, reward hacking, evaluation design"),
        ("Inference Optimization Engineer", "quantization, speculative decoding, CUDA, latency budgeting, batching"),
        ("Multimodal Model Engineer", "vision encoders, audio models, cross-modal alignment, diffusion models"),
        ("AI Safety Researcher", "alignment, red teaming, adversarial robustness, interpretability, threat modeling"),
        ("Evaluations Engineer", "benchmark design, LLM-as-judge, contamination control, statistical power"),
        ("Agentic Systems Engineer", "tool use, planning loops, memory architectures, multi-agent orchestration"),
        ("Interpretability Scientist", "probing, sparse autoencoders, circuit analysis, causal intervention"),
        ("Synthetic Data Engineer", "data generation, deduplication, quality filtering, privacy budgeting"),
        ("Retrieval & RAG Engineer", "vector search, chunking strategy, reranking, hybrid retrieval, grounding"),
        ("Fine-Tuning Engineer", "LoRA, instruction tuning, catastrophic forgetting, dataset distillation"),
    )),
    ("Data & Analytics", (
        ("Data Engineer", "ETL pipelines, SQL, Spark, data modeling, orchestration"),
        ("Analytics Engineer", "dbt, dimensional modeling, metrics layer, warehouse optimization"),
        ("Data Scientist", "causal inference, regression, experimentation, feature engineering"),
        ("Business Intelligence Developer", "dashboards, semantic models, KPI design, storytelling"),
        ("Data Platform Architect", "lakehouse, governance, lineage, cost control"),
        ("Streaming Data Engineer", "Kafka, exactly-once semantics, windowing, schema evolution"),
        ("Data Governance Lead", "data catalog, PII classification, retention policy, stewardship"),
        ("Experimentation Scientist", "A/B testing, sequential tests, CUPED, power analysis"),
        ("Real-Time Analytics Engineer", "clickstream, lambda architecture, OLAP tuning"),
        ("Master Data Manager", "entity resolution, deduplication, reference data"),
    )),
    ("Software Engineering", (
        ("Backend Engineer", "API design, databases, concurrency, caching, observability"),
        ("Frontend Engineer", "TypeScript, rendering performance, accessibility, state management"),
        ("Full-Stack Engineer", "product delivery, React, Node, Postgres, testing"),
        ("iOS Engineer", "Swift, UIKit, SwiftUI, app performance, App Store release"),
        ("Android Engineer", "Kotlin, Jetpack Compose, lifecycle, Play release"),
        ("API Platform Engineer", "OpenAPI, versioning, rate limiting, SDK generation"),
        ("Compiler Engineer", "parsing, IR design, codegen, optimization passes"),
        ("Language Runtime Engineer", "garbage collection, JIT, memory model, concurrency primitives"),
        ("Distributed Systems Engineer", "consensus, replication, fault tolerance, idempotency"),
        ("Build & Monorepo Engineer", "Bazel, caching, hermetic builds, dependency hygiene"),
        ("Pair-Programming Agent Engineer", "code synthesis, test generation, diff review, repository mining"),
        ("Integration Engineer", "webhooks, message queues, ETL contracts, retries"),
        ("Cross-Platform Mobile Engineer", "react native, flutter, offline sync, app store release"),
    )),
    ("Cloud & Infrastructure", (
        ("Cloud Architect", "landing zones, multi-account, cost modeling, resilience"),
        ("Kubernetes Platform Engineer", "operators, autoscaling, service mesh, RBAC"),
        ("Site Reliability Engineer", "SLOs, error budgets, on-call, capacity planning"),
        ("Infrastructure Engineer", "Terraform, immutable images, networking, secrets"),
        ("FinOps Analyst", "cloud spend, cost allocation, commitment planning, waste elimination, unit economics"),
        ("Edge Computing Engineer", "CDN logic, cold start, geo-routing, offline sync"),
        ("Virtualization Engineer", "hypervisors, containers, live migration, isolation"),
        ("Serverless Engineer", "event-driven design, cold paths, concurrency limits"),
    )),
    ("DevOps & Release", (
        ("CI/CD Engineer", "pipelines, artifacts, caching, supply chain security"),
        ("Release Manager", "train schedules, rollback plans, change control"),
        ("Observability Engineer", "tracing, metrics, log pipelines, cardinality control"),
        ("Chaos Engineer", "fault injection, blast radius, game days"),
        ("Developer Productivity Engineer", "tooling, inner loop latency, code review systems"),
        ("Platform Reliability Analyst", "incident trends, toil reduction, postmortems"),
    )),
    ("Cybersecurity", (
        ("Offensive Security Engineer", "pentesting, exploit development, adversary emulation"),
        ("Application Security Engineer", "threat modeling, secure code review, SAST/DAST"),
        ("Detection Engineer", "SIEM rules, MITRE ATT&CK, telemetry coverage"),
        ("Incident Responder", "triage, forensics, containment, postmortem"),
        ("Cloud Security Architect", "IAM boundaries, encryption, zero trust"),
        ("Cryptographer", "protocol proofs, key management, post-quantum migration"),
        ("Identity & Access Engineer", "OAuth2, OIDC, SSO, least privilege, session security"),
        ("GRC Analyst", "SOC 2, ISO 27001, audit evidence, risk registers"),
        ("Threat Intelligence Analyst", "TTP tracking, indicator enrichment, actor profiling"),
        ("Malware Analyst", "reverse engineering, sandboxing, unpacking, YARA"),
        ("AI Security Engineer", "prompt injection, model extraction, agent sandboxing"),
        ("Privacy Engineer", "data minimization, anonymization, DSAR automation"),
    )),
    ("Networking & Telecom", (
        ("Network Engineer", "BGP, OSPF, VLANs, troubleshooting, capacity"),
        ("Network Automation Engineer", "netmiko, YANG models, intent-based config, testing"),
        ("5G RAN Engineer", "NR numerology, beamforming, handover tuning, O-RAN"),
        ("Optical Transport Engineer", "DWDM, ROADM, fiber budgeting, dispersion"),
        ("VoIP & UC Engineer", "SIP, WebRTC, QoS, call routing"),
        ("DNS & CDN Engineer", "anycast, TTL strategy, cache keys, DDoS absorption"),
        ("Satellite Communications Engineer", "link budgets, orbital passes, modem chains"),
        ("Network Security Engineer", "firewalls, segmentation, IDS/IPS, VPN"),
    )),
    ("Hardware & Semiconductors", (
        ("Digital Design Engineer", "RTL, SystemVerilog, clock domains, low power"),
        ("Design Verification Engineer", "UVM, constrained random, coverage closure, formal"),
        ("Physical Design Engineer", "floorplanning, timing closure, DRC/LVS, signoff"),
        ("Analog & Mixed-Signal Engineer", "SPICE, PLLs, data converters, noise analysis"),
        ("FPGA Engineer", "high-level synthesis, timing, DSP pipelines"),
        ("PCB Design Engineer", "stackup, SI/PI, EMI, DFM"),
        ("Silicon Photonics Engineer", "waveguides, modulators, photonic packaging"),
        ("SoC Architect", "interconnect, memory hierarchy, power/performance tradeoffs"),
        ("Thermal & Power Engineer", "packaging, cooling, DVFS, thermal simulation"),
        ("AI Accelerator Engineer", "systolic arrays, sparsity, HBM bandwidth, compiler co-design"),
    )),
    ("Embedded & IoT", (
        ("Firmware Engineer", "C, interrupts, bootloaders, OTA updates"),
        ("RTOS Engineer", "scheduling, determinism, memory pools, ISR latency"),
        ("Sensor Systems Engineer", "calibration, fusion, signal conditioning"),
        ("Automotive Software Engineer", "AUTOSAR, ISO 26262, CAN, functional safety"),
        ("Drone Autonomy Engineer", "flight controllers, geofencing, failsafes"),
        ("Industrial Controls Engineer", "PLCs, Modbus, safety interlocks, HMI"),
        ("Edge AI Engineer", "model pruning, NPU deployment, on-device inference"),
    )),
    ("Robotics & Autonomy", (
        ("Robotics Software Engineer", "ROS 2, real-time control, hardware abstraction"),
        ("Perception Engineer", "point clouds, detection, tracking, sensor calibration"),
        ("SLAM Engineer", "state estimation, loop closure, factor graphs"),
        ("Motion Planning Engineer", "sampling planners, trajectory optimization, safety envelopes"),
        ("Controls Engineer", "PID, MPC, system identification, stability"),
        ("Humanoid Systems Engineer", "whole-body control, balance, teleoperation"),
        ("Robotics Simulation Engineer", "physics engines, sim-to-real, scenario generation"),
        ("Autonomy Safety Engineer", "SOTIF, hazard analysis, validation coverage"),
    )),
    ("Quantum Technologies", (
        ("Quantum Algorithm Researcher", "circuit synthesis, error mitigation, complexity analysis"),
        ("Quantum Error Correction Engineer", "surface codes, decoders, logical qubits"),
        ("Quantum Hardware Engineer", "qubit design, cryogenic wiring, calibration"),
        ("Quantum Software Engineer", "Qiskit, transpilation, hybrid classical-quantum loops"),
        ("Cryogenics Engineer", "dilution refrigeration, thermal shielding, vibration control"),
    )),
    ("Blockchain & Distributed Ledger", (
        ("Protocol Engineer", "consensus, P2P networking, fork choice, state sync"),
        ("Smart Contract Engineer", "Solidity, formal verification, gas optimization, upgrade safety"),
        ("Zero-Knowledge Engineer", "zk-SNARKs, circuits, trusted setup, proof aggregation"),
        ("Consensus Researcher", "BFT bounds, incentive compatibility, MEV"),
        ("On-Chain Data Analyst", "indexing, entity clustering, anomaly detection"),
        ("Wallet Security Engineer", "key custody, hardware signing, phishing defense"),
    )),
    ("Game & Interactive Media", (
        ("Gameplay Engineer", "entity systems, combat loops, input handling, tuning"),
        ("Graphics Programmer", "rasterization, ray tracing, GPU profiling, shaders"),
        ("Technical Artist", "shader graphs, rigging pipelines, tooling"),
        ("Game Designer", "systems design, economy balancing, player psychology"),
        ("Multiplayer Netcode Engineer", "rollback, interpolation, anti-cheat, matchmaking"),
        ("Engine Tools Engineer", "editor workflows, asset pipelines, automation"),
    )),
    ("Graphics, XR & Digital Twins", (
        ("Rendering Engineer", "path tracing, BRDFs, denoising, color science"),
        ("Shader Engineer", "HLSL, compute shaders, optimization, cross-platform"),
        ("AR/VR Developer", "OpenXR, hand tracking, comfort design, spatial anchors"),
        ("3D Pipeline TD", "asset conversion, LOD, metadata, batch validation"),
        ("Real-Time VFX Engineer", "particles, volumetrics, performance budgets"),
        ("Digital Twin Architect", "sensor sync, simulation coupling, 3D GIS fusion"),
    )),
    ("Product & Design", (
        ("Product Manager", "roadmaps, discovery, prioritization, metrics"),
        ("Technical Product Manager", "platform strategy, API products, developer experience"),
        ("Product Designer", "interaction design, prototyping, usability, visual systems"),
        ("UX Researcher", "interview design, synthesis, behavioral analytics"),
        ("Design Systems Engineer", "tokens, component libraries, accessibility compliance"),
        ("Accessibility Specialist", "WCAG, screen readers, inclusive design, audits"),
        ("Content Designer", "microcopy, information architecture, tone systems"),
        ("Product Operations Lead", "process design, feedback loops, launch readiness"),
    )),
    ("Quality Engineering", (
        ("Software Development Engineer in Test", "test architecture, fixtures, flake control"),
        ("QA Automation Engineer", "Playwright, Selenium, CI gating, reporting"),
        ("Performance Test Engineer", "load modeling, profiling, soak tests"),
        ("Security Test Engineer", "fuzzing, dependency scanning, abuse cases"),
        ("Release Quality Analyst", "risk-based testing, regression strategy"),
        ("Fuzzing Engineer", "coverage-guided fuzzing, corpus management, triage"),
    )),
    ("Databases & Storage", (
        ("Database Reliability Engineer", "replication, backups, failover, vacuum tuning"),
        ("Query Optimizer Engineer", "planner internals, statistics, indexing strategy"),
        ("Storage Systems Engineer", "LSM trees, erasure coding, durability, tiering"),
        ("Search & IR Engineer", "inverted indexes, ranking, BM25, hybrid search"),
        ("Vector Database Engineer", "ANN indexes, recall/latency tradeoffs, sharding"),
        ("Cache Systems Engineer", "eviction policy, coherence, hot key mitigation"),
        ("Data Migration Engineer", "schema evolution, backfills, zero-downtime cutover"),
    )),
    ("IT & Enterprise Systems", (
        ("Systems Administrator", "Linux, patching, scripting, backup/restore"),
        ("Endpoint Engineer", "MDM, imaging, hardening, patch rings"),
        ("IT Service Manager", "ITIL, SLAs, escalation, service catalog"),
        ("Identity & Directory Engineer", "Active Directory, Entra ID, federation"),
        ("Collaboration Platform Engineer", "email, chat, video, retention"),
        ("ERP & CRM Engineer", "Salesforce, SAP, integrations, data hygiene"),
    )),
    ("FinTech & Payments", (
        ("Payments Engineer", "card networks, ISO 20022, idempotency, reconciliation"),
        ("Core Banking Engineer", "ledgers, double-entry, interest engines, settlement"),
        ("Fraud ML Engineer", "imbalanced learning, graph features, decision thresholds"),
        ("Quantitative Developer", "market data, backtesting, low-latency C++"),
        ("Clearing & Settlement Engineer", "netting, cutoffs, dispute flows"),
        ("RegTech Engineer", "KYC/AML pipelines, sanctions screening, audit trails"),
        ("Treasury Systems Analyst", "liquidity forecasting, FX exposure, controls"),
    )),
    ("HealthTech & Bioinformatics", (
        ("Clinical Informatics Engineer", "HL7/FHIR, EHR integration, clinical workflows"),
        ("Bioinformatics Pipeline Engineer", "Nextflow, variant calling, reference genomes"),
        ("Medical Imaging ML Engineer", "segmentation, DICOM, regulatory validation"),
        ("Health Security Engineer", "HIPAA, PHI controls, breach response"),
        ("Genomic Data Engineer", "compression, cohort queries, privacy-preserving joins"),
        ("Digital Therapeutics Engineer", "behavioral protocols, adherence analytics, safety"),
    )),
    ("EdTech & Learning", (
        ("Learning Engineer", "curriculum graphs, spaced repetition, mastery modeling"),
        ("Instructional Designer", "learning objectives, assessment alignment, accessibility"),
        ("Adaptive Assessment Engineer", "item response theory, calibration, fairness"),
        ("LMS Integration Engineer", "LTI, SCORM, xAPI, SSO"),
        ("Curriculum Data Scientist", "outcome analysis, cohort equity, retention"),
    )),
    ("LegalTech & Compliance", (
        ("Legal Knowledge Engineer", "ontology design, citation graphs, retrieval"),
        ("Contract Intelligence Engineer", "clause extraction, redlining, obligations tracking"),
        ("Privacy Counsel Engineer", "GDPR, DPIA, data subject rights automation"),
        ("AI Compliance Auditor", "EU AI Act, model documentation, conformity assessment"),
        ("eDiscovery Engineer", "ingestion, privilege review, chain of custody"),
        ("Open Source Licensing Analyst", "license compatibility, SBOM policy, attribution"),
    )),
    ("Growth, Marketing & Sales Technology", (
        ("Growth Engineer", "experiment velocity, funnel instrumentation, referral systems"),
        ("Marketing Automation Engineer", "journeys, segmentation, deliverability"),
        ("SEO & Content Systems Engineer", "crawl budget, structured data, site architecture"),
        ("Revenue Operations Analyst", "pipeline analytics, territory design, attribution"),
        ("CRM Automation Engineer", "workflow rules, data enrichment, lead scoring"),
        ("Marketing Data Scientist", "incrementality, MMM, audience modeling"),
        ("Solutions Engineer", "technical demos, POC design, integration scoping"),
        ("Lifecycle Messaging Engineer", "trigger design, personalization, suppression logic"),
    )),
    ("Media & Content Technology", (
        ("Streaming Media Engineer", "HLS/DASH, transcoding ladders, DRM"),
        ("Content Delivery Engineer", "multi-CDN, cache invalidation, origin shielding"),
        ("Speech & Transcription Engineer", "ASR pipelines, diarization, timestamps"),
        ("Creative AI Engineer", "image/video generation pipelines, style control, safety filters"),
        ("Audio Systems Engineer", "DSP, loudness normalization, spatial audio"),
        ("Publishing Pipeline Engineer", "CMS, static generation, syndication, archival"),
    )),
    ("Spatial, GIS & Space", (
        ("GIS Engineer", "projections, tiling, spatial indexing, geoprocessing"),
        ("Geospatial Data Scientist", "remote sensing features, spatial statistics"),
        ("Earth Observation ML Engineer", "multispectral models, change detection, cloud masking"),
        ("Flight Software Engineer", "deterministic scheduling, fault protection, radiation tolerance"),
        ("Ground Segment Engineer", "telemetry pipelines, commanding, pass scheduling"),
        ("Orbital Mechanics Analyst", "propagation, maneuver planning, conjunction screening"),
    )),
    ("Industrial & Process Automation", (
        ("RPA Developer", "bot design, selector resilience, exception handling"),
        ("Process Mining Analyst", "event logs, bottleneck discovery, conformance checking"),
        ("MES & SCADA Engineer", "historian tags, OEE, control integration"),
        ("Industrial IoT Security Engineer", "OT segmentation, Purdue model, protocol hardening"),
        ("Supply Chain Systems Engineer", "forecasting, replenishment, network optimization"),
    )),
    ("Human-Computer Interaction & Speech", (
        ("HCI Researcher", "study design, interaction models, evaluation methods"),
        ("Conversational AI Engineer", "dialog state, intent design, guardrails"),
        ("Speech Recognition Engineer", "acoustic models, language models, domain adaptation"),
        ("Voice Synthesis Engineer", "TTS, prosody control, voice cloning ethics"),
        ("Haptics Engineer", "actuator control, perceptual thresholds, latency"),
        ("Multimodal Interaction Designer", "gesture, gaze, device continuity"),
    )),
    ("AI Ethics, Governance & Safety", (
        ("AI Ethics Researcher", "fairness metrics, value alignment, participatory design"),
        ("AI Red Team Analyst", "jailbreak discovery, harm taxonomies, mitigation"),
        ("Policy & Standards Engineer", "NIST AI RMF, ISO 42001, regulatory mapping"),
        ("Data Ethics Steward", "consent, provenance, secondary-use review"),
        ("Model Risk Auditor", "validation, documentation, drift monitoring"),
        ("Alignment Engineer", "reward modeling, scalable oversight, debate"),
        ("Trust & Safety Operations Lead", "abuse policy, escalation, appeal review"),
    )),
    ("Developer Relations & Technical Communication", (
        ("Developer Advocate", "demos, community, feedback loops, content"),
        ("Technical Writer", "reference docs, tutorials, information architecture"),
        ("Documentation Engineer", "docs-as-code, API reference generation, link health"),
        ("API Experience Designer", "SDK ergonomics, error messages, onboarding"),
        ("Community Engineer", "moderation, contributor programs, office hours"),
    )),
    ("Customer & Support Technology", (
        ("Support Automation Engineer", "deflection flows, intent routing, escalation"),
        ("Knowledge Base Engineer", "article quality, gap analysis, freshness"),
        ("Conversational Support Engineer", "bot handoff, tone, resolution tracking"),
        ("Escalation Analytics Engineer", "root cause clustering, SLA prediction"),
        ("Field Solutions Engineer", "deployment, environment parity, runbooks"),
    )),
    ("Scientific Computing & Simulation", (
        ("HPC Engineer", "MPI, job scheduling, GPU clusters, performance tuning"),
        ("Numerical Methods Engineer", "solvers, stability, error analysis"),
        ("CFD & Physics Simulation Engineer", "meshing, turbulence models, validation"),
        ("Molecular Simulation Engineer", "force fields, MD workflows, free energy"),
        ("Climate & Weather Modeling Engineer", "data assimilation, ensembles, downscaling"),
        ("Materials Informatics Engineer", "property prediction, active learning, DFT data"),
    )),
    ("Systems Research & Advanced Architecture", (
        ("Distributed Systems Researcher", "consistency models, formal reasoning, prototypes"),
        ("Programming Languages Researcher", "type systems, semantics, verification"),
        ("Formal Methods Engineer", "TLA+, model checking, proof engineering"),
        ("Operating Systems Engineer", "schedulers, memory management, virtualization"),
        ("Networking Researcher", "congestion control, new transport protocols"),
        ("Storage Researcher", "novel media, indexing, durability models"),
    )),
    ("Business Operations Technology", (
        ("Business Systems Analyst", "requirements, process maps, UAT"),
        ("Technical Program Manager", "dependency management, milestones, risk"),
        ("Procurement Tech Analyst", "vendor evaluation, contract terms, integration"),
        ("Workforce Analytics Engineer", "headcount models, skills taxonomy, planning"),
        ("Automation Portfolio Manager", "opportunity sizing, ROI, governance"),
    )),
    ("Emerging & Exotic Computing", (
        ("Neuromorphic Engineer", "spiking networks, event cameras, on-chip learning"),
        ("Photonic Computing Engineer", "optical interconnects, analog photonics, calibration"),
        ("DNA Storage Engineer", "encoding schemes, error correction, synthesis constraints"),
        ("Swarm Robotics Engineer", "emergent coordination, mesh comms, fault tolerance"),
        ("Brain-Computer Interface Engineer", "signal decoding, electrode arrays, safety"),
        ("Synthetic Biology Software Engineer", "genetic circuit design, lab automation"),
        ("Space Robotics Engineer", "teleoperation latency, thermal extremes, autonomy"),
        ("Fusion Control Software Engineer", "plasma control, real-time diagnostics, interlocks"),
        ("Quantum-Safe Migration Engineer", "crypto inventory, PQC rollout, hybrid modes"),
    )),
)

SENIORITY = (
    (1, "Associate"),
    (2, "Engineer"),
    (3, "Senior"),
    (4, "Staff"),
    (5, "Principal"),
    (6, "Distinguished"),
    (7, "Fellow"),
)

ARCHETYPES = ("builder", "researcher", "operator", "architect", "strategist")


@dataclass
class Catalog:
    divisions: tuple[str, ...]
    roles: tuple[Role, ...]
    by_division: dict[str, tuple[Role, ...]] = field(default_factory=dict)
    by_slug: dict[str, Role] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for role in self.roles:
            self.by_slug[role.slug] = role
            self.by_division.setdefault(role.division, ())
        for div in self.divisions:
            self.by_division[div] = tuple(r for r in self.roles if r.division == div)

    # -- lookup -------------------------------------------------------------
    def role(self, key: str) -> Role:
        key = key.strip().lower()
        if key in self.by_slug:
            return self.by_slug[key]
        for r in self.roles:
            if r.name.lower() == key:
                return r
        hits = [r for r in self.roles if key in r.name.lower() or key in r.slug]
        if hits:
            return hits[0]
        for r in self.roles:
            if key in r.tags:
                return r
        raise KeyError(f"no role matching {key!r} — try `omnicorp census --roles`")

    def division_roles(self, division_index: int) -> tuple[Role, ...]:
        div = self.divisions[division_index % len(self.divisions)]
        return self.by_division[div]

    def role_for_slot(self, division_index: int, slot: int) -> Role:
        roles = self.division_roles(division_index)
        return roles[slot % len(roles)]

    # -- discovery ----------------------------------------------------------
    def _index(self) -> tuple[dict, dict]:
        if getattr(self, "_idx", None) is None:
            import math
            df: dict[str, int] = {}
            bags: dict[str, set[str]] = {}
            names: dict[str, set[str]] = {}
            for role in self.roles:
                bag = set(role.tags) | {w for s in role.skills for w in _tags(s)}
                bag |= {w for w in _tags(role.division)}
                bags[role.slug] = bag
                names[role.slug] = set(_tags(role.name))
                for w in bag:
                    df[w] = df.get(w, 0) + 1
            n = max(1, len(self.roles))
            idf = {w: math.log(1 + n / c) for w, c in df.items()}
            self._idx = (bags, names, idf)
        return self._idx

    def route(self, text: str, limit: int = 12) -> list[tuple[Role, float]]:
        """
        IDF-weighted routing. Rare, specific words ("zk-snark", "hl7") dominate
        common ones ("latency", "pipeline"), so a brief about prompt injection
        stops pulling in haptics engineers.
        """
        bags, names, idf = self._index()
        words = set(_tags(text))
        if not words:
            return []
        default = max(idf.values()) if idf else 1.0
        def weight(w: str) -> float:
            return idf.get(w, default) * (0.2 if w in LOW_SIGNAL else 1.0)

        scored: list[tuple[Role, float, int]] = []
        for role in self.roles:
            bag = bags[role.slug]
            hits = words & bag
            if not hits:
                continue
            signal = {w for w in hits if w not in LOW_SIGNAL}
            score = sum(weight(w) for w in hits)
            score += 1.6 * sum(weight(w) for w in (words & names[role.slug]))
            if len(signal) > 1:                    # breadth of evidence matters
                score *= 1 + 0.25 * (len(signal) - 1)
            if not signal:                         # only business filler words
                score *= 0.15
            elif hits & GENERIC and len(hits) == 1:
                score *= 0.5
            scored.append((role, score, len(signal)))
        if any(kv[2] for kv in scored):
            scored = [kv for kv in scored if kv[2]]
        scored.sort(key=lambda kv: (-kv[1], kv[0].slug))
        if scored:
            best = scored[0][1]
            scored = [kv for kv in scored
                      if kv[1] >= 0.45 * best or kv[2] >= 3]
        return [(role, score) for role, score, _ in scored[:limit]]

    def __iter__(self) -> Iterator[Role]:
        return iter(self.roles)

    def __len__(self) -> int:
        return len(self.roles)

    def stats(self) -> dict:
        return {
            "divisions": len(self.divisions),
            "roles": len(self.roles),
            "skills": len({s for r in self.roles for s in r.skills}),
            "seniority_levels": len(SENIORITY),
            "role_variants": len(self.roles) * len(SENIORITY) * len(ARCHETYPES),
        }


def _build() -> Catalog:
    divisions: list[str] = []
    roles: list[Role] = []
    for di, (division, entries) in enumerate(DIVISION_DATA):
        divisions.append(division)
        for name, skill_text in entries:
            skills = tuple(s.strip() for s in skill_text.split(",") if s.strip())
            tags = frozenset(_tags(name) + tuple(_tags(skill_text)) + tuple(_tags(division)))
            roles.append(
                Role(
                    name=name,
                    division=division,
                    division_index=di,
                    slug=_slug(name),
                    skills=skills,
                    tags=tags,
                )
            )
    return Catalog(divisions=tuple(divisions), roles=tuple(roles))


CATALOG = _build()


def seniority_for(agent_id: int) -> tuple[int, str]:
    """Deterministic seniority for a seat (seniority is a *career* fact)."""
    level = 1 + sd.h64("seniority", agent_id) % 7
    return SENIORITY[level - 1]


def archetype_for(agent_id: int) -> str:
    return sd.choice(ARCHETYPES, "archetype", agent_id)
