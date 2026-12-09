"""Temporal-difference learning for ShowdownMind's evaluation function."""

from showdownmind.learning.td_selfplay import (
    Episode,
    LinearValueFunction,
    SelfPlayTrainer,
    TDLambdaLearner,
    extract_features,
)

__all__ = ["Episode", "LinearValueFunction", "SelfPlayTrainer", "TDLambdaLearner", "extract_features"]
