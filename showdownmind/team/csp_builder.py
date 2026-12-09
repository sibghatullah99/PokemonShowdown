"""A small CSP team builder using backtracking, MRV, and forward checking.

This is intentionally a teaching-scale builder. The local Showdown adapter can
later feed it a complete legality catalogue; the solver itself is independent of
any particular generation or tier.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class PokemonCandidate:
    name: str
    types: frozenset[str]
    offensive_coverage: frozenset[str]
    weaknesses: frozenset[str]

    def __post_init__(self) -> None:
        if not self.name or not self.types:
            raise ValueError("a candidate needs a name and at least one type")


@dataclass(frozen=True, slots=True)
class TeamConstraints:
    team_size: int = 6
    required_coverage: frozenset[str] = field(default_factory=frozenset)
    min_distinct_types: int = 6
    max_shared_weakness: int = 3

    def __post_init__(self) -> None:
        if self.team_size < 1:
            raise ValueError("team_size must be positive")
        if self.min_distinct_types < 1:
            raise ValueError("min_distinct_types must be positive")
        if self.max_shared_weakness < 1:
            raise ValueError("max_shared_weakness must be positive")


@dataclass(slots=True)
class BuilderStatistics:
    nodes_explored: int = 0
    backtracks: int = 0
    forward_prunes: int = 0


class CSPTeamBuilder:
    """Select a legal, diverse team from a supplied candidate catalogue.

    Each team slot is a CSP variable. At each recursive step, minimum remaining
    values (MRV) picks the unfilled slot with the fewest currently viable
    candidates. Forward checking discards branches that can no longer satisfy
    coverage or type-diversity constraints.
    """

    def __init__(self, candidates: Iterable[PokemonCandidate], constraints: TeamConstraints | None = None) -> None:
        self.candidates = tuple(candidates)
        self.constraints = constraints or TeamConstraints()
        if len({candidate.name.lower() for candidate in self.candidates}) != len(self.candidates):
            raise ValueError("candidate names must be unique")
        if len(self.candidates) < self.constraints.team_size:
            raise ValueError("not enough candidates to fill the requested team")
        self.statistics = BuilderStatistics()

    def build(self) -> tuple[PokemonCandidate, ...]:
        self.statistics = BuilderStatistics()
        result = self._search(remaining_slots=tuple(range(self.constraints.team_size)), selected=())
        if result is None:
            raise ValueError("no team satisfies the supplied constraints")
        return result

    def _search(
        self, *, remaining_slots: tuple[int, ...], selected: tuple[PokemonCandidate, ...]
    ) -> tuple[PokemonCandidate, ...] | None:
        if not remaining_slots:
            return selected if self._complete_valid(selected) else None

        domains = {slot: self._domain(selected) for slot in remaining_slots}
        if any(not domain for domain in domains.values()):
            self.statistics.forward_prunes += 1
            return None
        # MRV. Slots are symmetric today, but retaining them as variables lets
        # us add role-specific slots later without changing search machinery.
        slot = min(remaining_slots, key=lambda candidate_slot: (len(domains[candidate_slot]), candidate_slot))
        next_slots = tuple(current for current in remaining_slots if current != slot)

        for candidate in self._ordered_domain(domains[slot], selected):
            self.statistics.nodes_explored += 1
            next_selected = selected + (candidate,)
            if not self._forward_check(next_selected, len(next_slots)):
                self.statistics.forward_prunes += 1
                continue
            result = self._search(remaining_slots=next_slots, selected=next_selected)
            if result is not None:
                return result
        self.statistics.backtracks += 1
        return None

    def _domain(self, selected: tuple[PokemonCandidate, ...]) -> tuple[PokemonCandidate, ...]:
        chosen = {candidate.name.lower() for candidate in selected}
        return tuple(candidate for candidate in self.candidates if candidate.name.lower() not in chosen and self._locally_valid(selected, candidate))

    def _ordered_domain(
        self, domain: tuple[PokemonCandidate, ...], selected: tuple[PokemonCandidate, ...]
    ) -> tuple[PokemonCandidate, ...]:
        missing = self.constraints.required_coverage - self._coverage(selected)
        # Least-constraining value: prefer candidates that cover currently
        # missing targets and add types, while keeping output reproducible.
        return tuple(
            sorted(
                domain,
                key=lambda candidate: (
                    -len(candidate.offensive_coverage & missing),
                    -len(candidate.types - self._types(selected)),
                    candidate.name.lower(),
                ),
            )
        )

    def _locally_valid(self, selected: tuple[PokemonCandidate, ...], candidate: PokemonCandidate) -> bool:
        weakness_counts: dict[str, int] = {}
        for member in selected + (candidate,):
            for weakness in member.weaknesses:
                weakness_counts[weakness] = weakness_counts.get(weakness, 0) + 1
        return all(count <= self.constraints.max_shared_weakness for count in weakness_counts.values())

    def _forward_check(self, selected: tuple[PokemonCandidate, ...], slots_left: int) -> bool:
        available = self._domain(selected)
        if len(available) < slots_left:
            return False
        future_coverage = self._coverage(selected) | set().union(
            *(candidate.offensive_coverage for candidate in available)
        ) if available else self._coverage(selected)
        if not self.constraints.required_coverage <= future_coverage:
            return False
        current_types = self._types(selected)
        potential_types = current_types | set().union(*(candidate.types for candidate in available)) if available else current_types
        return len(potential_types) >= self.constraints.min_distinct_types

    def _complete_valid(self, selected: tuple[PokemonCandidate, ...]) -> bool:
        return (
            len(selected) == self.constraints.team_size
            and self.constraints.required_coverage <= self._coverage(selected)
            and len(self._types(selected)) >= self.constraints.min_distinct_types
        )

    @staticmethod
    def _coverage(selected: tuple[PokemonCandidate, ...]) -> set[str]:
        return set().union(*(candidate.offensive_coverage for candidate in selected)) if selected else set()

    @staticmethod
    def _types(selected: tuple[PokemonCandidate, ...]) -> set[str]:
        return set().union(*(candidate.types for candidate in selected)) if selected else set()


def load_catalog(path: str | Path) -> tuple[PokemonCandidate, ...]:
    """Load a portable candidate catalogue for offline construction."""
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("team catalogue must contain a JSON array")
    return tuple(
        PokemonCandidate(
            name=record["name"],
            types=frozenset(record["types"]),
            offensive_coverage=frozenset(record["coverage"]),
            weaknesses=frozenset(record["weaknesses"]),
        )
        for record in records
    )
