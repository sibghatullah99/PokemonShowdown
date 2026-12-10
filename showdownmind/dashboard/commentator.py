"""Transparent rule-based explanations for decisions."""

from showdownmind.core.types import Decision


class DecisionCommentator:
    def explain(self, decision: Decision) -> str:
        parts = [decision.rationale]
        if decision.probabilities and len(decision.probabilities) > 1:
            mixture = ", ".join(
                f"{action} {probability:.0%}"
                for action, probability in decision.probabilities.items()
                if probability > 0.01
            )
            parts.append(f"The action mix is: {mixture}.")
        if "depth_reached" in decision.metrics:
            parts.append(
                f"Search reached depth {decision.metrics['depth_reached']} after exploring "
                f"{decision.metrics.get('nodes_explored', 0)} nodes."
            )
        return " ".join(parts)
