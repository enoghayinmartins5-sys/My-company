"""
The organisation: 40,000,000 seats, resolvable by arithmetic.

No agent tree is ever materialised. Seat `n` is computed from `n` in O(depth)
time, which is what lets a laptop hold a forty-million-person company: the
company *is* a bijection from integer -> seat.

Layout
------
Leadership is an exact span-8 tree of depth 6:

    level 0            1  CEO
    level 1            8  Division Chiefs
    level 2           64  Senior VPs
    level 3          512  VPs
    level 4        4,096  Directors
    level 5       32,768  Senior Managers
    level 6      262,144  Managers
    ----------------------
    total        299,593

The remaining 39,700,407 seats are contributors, grouped into squads of
1 lead + 8 members (9 seats each): 4,411,156 squads + 3 spare seats that
extend the last three squads. Each manager owns ~16.8 squads (~151 people),
a believable mega-corp span.

Everything sums to exactly 40,000,000 — asserted at import and covered by the
test suite.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from . import config, seed as sd
from .taxonomy import CATALOG, Role, seniority_for

# --------------------------------------------------------------------------
LEVEL_TITLES = (
    "Chief Executive Officer",
    "Division Chief",
    "Senior Vice President",
    "Vice President",
    "Director",
    "Senior Manager",
    "Manager",
)

LEVEL_NAMES = (
    "executive",
    "division",
    "svp",
    "vp",
    "director",
    "sr-manager",
    "manager",
)

LEADERSHIP_COUNTS = tuple(config.SPAN ** k for k in range(config.LEADERSHIP_DEPTH + 1))
LEADERSHIP_OFFSETS = tuple(
    sum(LEADERSHIP_COUNTS[:k]) for k in range(len(LEADERSHIP_COUNTS))
)
LEADERSHIP_SEATS = sum(LEADERSHIP_COUNTS)
CONTRIBUTOR_SEATS = config.HEADCOUNT - LEADERSHIP_SEATS
FULL_SQUADS = CONTRIBUTOR_SEATS // config.SQUAD_SIZE
SPARE_SEATS = CONTRIBUTOR_SEATS % config.SQUAD_SIZE
N_MANAGERS = LEADERSHIP_COUNTS[-1]
N_DIVISIONS = len(CATALOG.divisions)

assert LEADERSHIP_SEATS + FULL_SQUADS * config.SQUAD_SIZE + SPARE_SEATS == config.HEADCOUNT

EXECUTIVE_ROLE = Role(
    name="Chief Executive Officer",
    division="Executive Office",
    division_index=-1,
    slug="chief-executive-officer",
    skills=(
        "capital allocation", "strategy", "org design", "risk", "decision science",
        "stakeholder alignment", "portfolio prioritization",
    ),
    tags=frozenset({"executive", "strategy", "leadership", "capital", "risk"}),
    tier="executive",
)


@dataclass(frozen=True)
class Seat:
    index: int
    kind: str                    # "leader" | "contributor"
    level: int                   # 0..6 for leaders, 7 for contributors
    level_name: str
    title: str
    division: str
    division_index: int
    department: int
    squad: int
    slot: int                    # position within the squad / leadership level
    role: Role
    manager_index: int | None
    seniority: str
    archetype: str

    @property
    def rank(self) -> str:
        return LEVEL_NAMES[self.level] if self.level < len(LEVEL_NAMES) else "contributor"

    def describe(self) -> dict:
        return {
            "seat": self.index,
            "kind": self.kind,
            "title": self.title,
            "role": self.role.name,
            "division": self.division,
            "department": self.department,
            "squad": self.squad,
            "slot": self.slot,
            "level": self.level_name,
            "seniority": self.seniority,
            "archetype": self.archetype,
            "manager": self.manager_index,
        }


class Hierarchy:
    """Arithmetic org chart over `config.HEADCOUNT` seats."""

    headcount = config.HEADCOUNT

    # ---------------------------------------------------------------- seats --
    def seat(self, index: int) -> Seat:
        index = int(index)
        if not 0 <= index < config.HEADCOUNT:
            raise IndexError(f"seat {index} outside 0..{config.HEADCOUNT - 1}")
        if index < LEADERSHIP_SEATS:
            return self._leader(index)
        return self._contributor(index - LEADERSHIP_SEATS)

    def _leader(self, index: int) -> Seat:
        level = 0
        for lv in range(len(LEADERSHIP_OFFSETS) - 1, -1, -1):
            if index >= LEADERSHIP_OFFSETS[lv]:
                level = lv
                break
        within = index - LEADERSHIP_OFFSETS[level]
        div_index = 0 if level == 0 else (within if level == 1 else within % N_DIVISIONS)
        division = CATALOG.divisions[div_index]
        role = EXECUTIVE_ROLE if level == 0 else CATALOG.role_for_slot(
            div_index, (within // max(1, N_DIVISIONS)) % len(CATALOG.division_roles(div_index))
        )
        seniority = "Fellow" if level <= 2 else "Distinguished" if level <= 4 else "Principal"
        manager = None if level == 0 else (
            LEADERSHIP_OFFSETS[level - 1] + max(0, (within - 1) // config.SPAN)
        )
        return Seat(
            index=index,
            kind="leader",
            level=level,
            level_name=LEVEL_NAMES[level],
            title=LEVEL_TITLES[level] if level else LEVEL_TITLES[0],
            division=division,
            division_index=div_index,
            department=within % 12,
            squad=-1,
            slot=within,
            role=role,
            manager_index=manager,
            seniority=seniority,
            archetype=sd.choice(("architect", "strategist", "operator"), "archetype", index),
        )

    def _contributor(self, j: int) -> Seat:
        if j < FULL_SQUADS * config.SQUAD_SIZE:
            squad, k = divmod(j, config.SQUAD_SIZE)
        else:
            squad, k = FULL_SQUADS + (j - FULL_SQUADS * config.SQUAD_SIZE), config.SQUAD_SIZE - 1
        manager_local = squad % N_MANAGERS
        manager_index = LEADERSHIP_OFFSETS[-1] + manager_local
        div_index = manager_local % N_DIVISIONS
        division = CATALOG.divisions[div_index]
        roles = CATALOG.division_roles(div_index)
        slot = ((manager_local // N_DIVISIONS) * config.SQUAD_SIZE + k) % len(roles)
        role = roles[slot]
        index = LEADERSHIP_SEATS + j
        level, seniority = seniority_for(index) if k else (4, "Principal")
        if k == 0:
            title = f"Squad Lead, {role.name}"
        else:
            title = f"{seniority} {role.name}"
        return Seat(
            index=index,
            kind="contributor",
            level=7,
            level_name="squad-lead" if k == 0 else "contributor",
            title=title,
            division=division,
            division_index=div_index,
            department=(manager_local // N_DIVISIONS) % 12,
            squad=squad,
            slot=k,
            role=role,
            manager_index=manager_index,
            seniority=seniority,
            archetype=sd.choice(("builder", "researcher", "operator", "architect", "strategist"), "arch", index),
        )

    # -------------------------------------------------------- relationships --
    def chain(self, index: int) -> list[Seat]:
        """Seat -> manager -> ... -> CEO."""
        chain = [self.seat(index)]
        seen = {index}
        while chain[-1].manager_index is not None:
            nxt = chain[-1].manager_index
            if nxt in seen or len(chain) > 32:
                break
            seen.add(nxt)
            chain.append(self.seat(nxt))
        return chain

    def reports(self, index: int, limit: int | None = None) -> list[Seat]:
        seat = self.seat(index)
        out: list[Seat] = []
        if seat.kind == "leader" and seat.level < config.LEADERSHIP_DEPTH:
            start = LEADERSHIP_OFFSETS[seat.level + 1] + (seat.index - LEADERSHIP_OFFSETS[seat.level]) * config.SPAN
            for i in range(start, start + config.SPAN):
                out.append(self.seat(i))
                if limit and len(out) >= limit:
                    break
        elif seat.kind == "leader" and seat.level == config.LEADERSHIP_DEPTH:
            for s in range(seat.index - LEADERSHIP_OFFSETS[-1], FULL_SQUADS, N_MANAGERS):
                for k in range(config.SQUAD_SIZE):
                    out.append(self._contributor(s * config.SQUAD_SIZE + k))
                    if limit and len(out) >= limit:
                        return out
        elif seat.kind == "contributor":
            if seat.level_name == "squad-lead":
                base = seat.squad * config.SQUAD_SIZE
                for k in range(1, config.SQUAD_SIZE):
                    out.append(self._contributor(base + k))
                    if limit and len(out) >= limit:
                        break
        return out

    # ------------------------------------------------------------- role map --
    def iter_role_seats(self, role_slug: str, limit: int = 10, start_manager: int = 0) -> Iterator[Seat]:
        """
        Yield contributor seats for a role without scanning all 39.7M seats.

        A role lives in exactly one division, so only the managers of that
        division matter (~7,710 of them); each manager owns ~17 squads and a
        squad exposes the role at most once.
        """
        role = CATALOG.role(role_slug)
        div = role.division_index
        roles = CATALOG.division_roles(div)
        try:
            slot = roles.index(role)
        except ValueError:
            return
        produced = 0
        manager_local = start_manager - (start_manager % N_DIVISIONS) + div
        while manager_local < N_MANAGERS and produced < limit:
            k = (slot - (manager_local // N_DIVISIONS) * config.SQUAD_SIZE) % len(roles)
            if k < config.SQUAD_SIZE:
                for squad in range(manager_local, FULL_SQUADS, N_MANAGERS):
                    j = squad * config.SQUAD_SIZE + k
                    if j < CONTRIBUTOR_SEATS:
                        yield self._contributor(j)
                        produced += 1
                        if produced >= limit:
                            return
            manager_local += N_DIVISIONS

    def random_seat_in_division(self, division_index: int, salt: int = 0) -> Seat:
        manager_local = division_index + N_DIVISIONS * (sd.h64("mgr", division_index, salt) % (N_MANAGERS // N_DIVISIONS))
        manager_local = min(manager_local, N_MANAGERS - 1)
        squad = manager_local + N_MANAGERS * (sd.h64("squad", division_index, salt) % 17)
        squad = min(squad, FULL_SQUADS - 1)
        k = sd.h64("k", division_index, salt) % config.SQUAD_SIZE
        return self._contributor(squad * config.SQUAD_SIZE + k)

    # ----------------------------------------------------------------- stats --
    def stats(self) -> dict:
        return {
            "headcount": config.HEADCOUNT,
            "leadership_seats": LEADERSHIP_SEATS,
            "contributor_seats": CONTRIBUTOR_SEATS,
            "squads": FULL_SQUADS + (1 if SPARE_SEATS else 0),
            "span_of_control": config.SPAN,
            "depth": config.LEADERSHIP_DEPTH + 1,
            "divisions": N_DIVISIONS,
            "managers": N_MANAGERS,
            "avg_team_size": round(CONTRIBUTOR_SEATS / FULL_SQUADS, 2),
            "levels": {LEVEL_NAMES[i]: LEADERSHIP_COUNTS[i] for i in range(len(LEADERSHIP_COUNTS))},
        }


HIERARCHY = Hierarchy()
