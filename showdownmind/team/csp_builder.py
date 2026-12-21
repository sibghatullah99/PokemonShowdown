"""Build teams with backtracking and forward checking."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path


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
    """Find a team that meets the coverage, type, and weakness limits."""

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
        result = self._search((), self._domain(()))
        if result is None:
            raise ValueError("no team satisfies the supplied constraints")
        return result

    def _search(
        self, selected: tuple[PokemonCandidate, ...], available: tuple[PokemonCandidate, ...]
    ) -> tuple[PokemonCandidate, ...] | None:
        if len(selected) == self.constraints.team_size:
            return selected if self._can_complete(selected) else None
        if not available:
            self.statistics.forward_prunes += 1
            return None

        # All slots share a domain, so MRV always picks the first open slot.
        for candidate in self._ordered_domain(available, selected):
            self.statistics.nodes_explored += 1
            next_selected = selected + (candidate,)
            next_available = self._domain(next_selected)
            if not self._can_complete(next_selected + next_available):
                self.statistics.forward_prunes += 1
                continue
            result = self._search(next_selected, next_available)
            if result is not None:
                return result
        self.statistics.backtracks += 1
        return None

    def _domain(self, selected: tuple[PokemonCandidate, ...]) -> tuple[PokemonCandidate, ...]:
        chosen = {candidate.name.lower() for candidate in selected}
        return tuple(
            candidate for candidate in self.candidates
            if candidate.name.lower() not in chosen and self._locally_valid(selected, candidate)
        )

    def _ordered_domain(
        self, domain: tuple[PokemonCandidate, ...], selected: tuple[PokemonCandidate, ...]
    ) -> tuple[PokemonCandidate, ...]:
        missing = self.constraints.required_coverage - self._coverage(selected)
        types = self._types(selected)
        # Prefer missing coverage, then new types.
        return tuple(
            sorted(
                domain,
                key=lambda candidate: (
                    -len(candidate.offensive_coverage & missing),
                    -len(candidate.types - types),
                    candidate.name.lower(),
                ),
            )
        )

    def _locally_valid(self, selected: tuple[PokemonCandidate, ...], candidate: PokemonCandidate) -> bool:
        counts = Counter(
            weakness for member in selected + (candidate,) for weakness in member.weaknesses
        )
        return all(count <= self.constraints.max_shared_weakness for count in counts.values())

    def _can_complete(self, pool: tuple[PokemonCandidate, ...]) -> bool:
        """Check whether the pool can cover all team requirements."""
        return (
            len(pool) >= self.constraints.team_size
            and self.constraints.required_coverage <= self._coverage(pool)
            and len(self._types(pool)) >= self.constraints.min_distinct_types
        )

    @staticmethod
    def _coverage(selected: tuple[PokemonCandidate, ...]) -> set[str]:
        return {target for member in selected for target in member.offensive_coverage}

    @staticmethod
    def _types(selected: tuple[PokemonCandidate, ...]) -> set[str]:
        return {kind for member in selected for kind in member.types}


def load_catalog(path: str | Path) -> tuple[PokemonCandidate, ...]:
    """Read team candidates from a JSON file."""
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
