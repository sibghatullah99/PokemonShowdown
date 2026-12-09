"""Bayesian belief updates for hidden opponent moves and items."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


def _normalise(weights: Mapping[str, float]) -> dict[str, float]:
    if not weights:
        raise ValueError("a belief requires at least one hypothesis")
    if any(weight < 0 for weight in weights.values()):
        raise ValueError("probabilities cannot be negative")
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("probabilities must have positive total mass")
    return {hypothesis: weight / total for hypothesis, weight in weights.items()}


class BayesianBelief:
    """A categorical distribution updated by Bayes' rule.

    `update` receives P(observation | hypothesis) for every hypothesis, then
    returns the posterior distribution. The caller supplies likelihoods because
    the meaning of an observation (a revealed move, damage range, or item cue)
    differs by battle context.
    """

    def __init__(self, prior: Mapping[str, float]) -> None:
        self._probabilities = _normalise(prior)

    @property
    def probabilities(self) -> dict[str, float]:
        return dict(self._probabilities)

    @property
    def most_likely(self) -> tuple[str, float]:
        return max(self._probabilities.items(), key=lambda item: item[1])

    def update(self, likelihoods: Mapping[str, float]) -> dict[str, float]:
        if set(likelihoods) != set(self._probabilities):
            raise ValueError("likelihoods must cover exactly the existing hypotheses")
        posterior = {
            hypothesis: prior * likelihoods[hypothesis]
            for hypothesis, prior in self._probabilities.items()
        }
        self._probabilities = _normalise(posterior)
        return self.probabilities

    def observe_revealed(self, hypothesis: str) -> dict[str, float]:
        """Apply certain evidence when Showdown explicitly reveals a fact."""
        if hypothesis not in self._probabilities:
            raise ValueError(f"unknown hypothesis: {hypothesis}")
        return self.update({candidate: float(candidate == hypothesis) for candidate in self._probabilities})


@dataclass(frozen=True, slots=True)
class SpeciesUsagePrior:
    """Move/item frequency priors for one species, in an interchangeable format."""

    moves: Mapping[str, float]
    items: Mapping[str, float]


class UsagePriorStore:
    """Load normalized usage priors from a local JSON export.

    The format deliberately does not depend on a particular Smogon generation
    file. A data-refresh script can later convert an official usage export to
    this format while the AI code stays unchanged.
    """

    def __init__(self, priors: Mapping[str, SpeciesUsagePrior]) -> None:
        self._priors = {species.lower(): prior for species, prior in priors.items()}

    @classmethod
    def from_json(cls, path: str | Path) -> "UsagePriorStore":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("usage-prior file must contain a JSON object")
        return cls(
            {
                species: SpeciesUsagePrior(moves=record["moves"], items=record["items"])
                for species, record in raw.items()
            }
        )

    def for_species(self, species: str) -> SpeciesUsagePrior:
        try:
            return self._priors[species.lower()]
        except KeyError as error:
            raise KeyError(f"no usage prior is available for {species!r}") from error


class BayesianOpponentModel:
    """Tracks separate posterior beliefs over an opponent's moves and item."""

    def __init__(self, prior: SpeciesUsagePrior) -> None:
        self.moves = BayesianBelief(prior.moves)
        self.items = BayesianBelief(prior.items)

    def observe_move(self, move: str) -> dict[str, float]:
        return self.moves.observe_revealed(move)

    def observe_item(self, item: str) -> dict[str, float]:
        return self.items.observe_revealed(item)

    def update_move_likelihoods(self, likelihoods: Mapping[str, float]) -> dict[str, float]:
        """Update move beliefs from soft evidence such as observed damage."""
        return self.moves.update(likelihoods)

    def update_item_likelihoods(self, likelihoods: Mapping[str, float]) -> dict[str, float]:
        """Update item beliefs from soft evidence such as recovery behavior."""
        return self.items.update(likelihoods)

