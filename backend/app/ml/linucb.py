"""LinUCB with one linear model per offer strategy.

score(a) = x . theta_a + alpha * sqrt(x . A_a^-1 x),  theta_a = A_a^-1 b_a
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.ml.features import FEATURE_VERSION, N_FEATURES
from app.schemas import Strategy


class PolicyMismatch(ValueError):
    """The saved policy was built for a different feature layout."""


@dataclass(frozen=True)
class Score:
    strategy: Strategy
    expected: float
    uncertainty: float

    @property
    def total(self) -> float:
        return self.expected + self.uncertainty


@dataclass
class LinUCB:
    alpha: float = 0.5
    version: str = "untrained"
    n_features: int = N_FEATURES
    updates: int = 0
    A: dict[Strategy, np.ndarray] = field(default_factory=dict)
    b: dict[Strategy, np.ndarray] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for action in Strategy:
            self.A.setdefault(action, np.eye(self.n_features))
            self.b.setdefault(action, np.zeros(self.n_features))

    def _valid(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        if x.shape != (self.n_features,):
            raise ValueError(f"Expected {self.n_features} features, got shape {x.shape}")
        if not np.isfinite(x).all():
            raise ValueError("Features must be finite numbers")
        return x

    def theta(self, action: Strategy) -> np.ndarray:
        return np.linalg.solve(self.A[action], self.b[action])

    def score(self, x: np.ndarray, action: Strategy) -> Score:
        x = self._valid(x)
        spread = float(x @ np.linalg.solve(self.A[action], x))
        return Score(action, float(x @ self.theta(action)), self.alpha * max(spread, 0.0) ** 0.5)

    def select(
        self, x: np.ndarray, feasible: list[Strategy], rng: np.random.Generator | None = None
    ) -> tuple[Strategy, list[Score]]:
        """Picks the best feasible strategy. Ties go to the first, or to `rng` if given."""
        if not feasible:
            raise ValueError("At least one strategy must be feasible")
        scores = [self.score(x, action) for action in feasible]
        best = max(s.total for s in scores)
        tied = [s.strategy for s in scores if s.total >= best - 1e-12]
        return (tied[0] if rng is None else tied[rng.integers(len(tied))]), scores

    def update(self, x: np.ndarray, action: Strategy, reward: float) -> None:
        x = self._valid(x)
        if not np.isfinite(reward):
            raise ValueError("Reward must be a finite number")
        self.A[action] = self.A[action] + np.outer(x, x)
        self.b[action] = self.b[action] + reward * x
        self.updates += 1

    def to_dict(self) -> dict:
        return {
            "alpha": self.alpha,
            "version": self.version,
            "feature_version": FEATURE_VERSION,
            "n_features": self.n_features,
            "updates": self.updates,
            "A": {a.value: self.A[a].tolist() for a in Strategy},
            "b": {a.value: self.b[a].tolist() for a in Strategy},
        }

    @classmethod
    def from_dict(cls, data: dict) -> LinUCB:
        if data["feature_version"] != FEATURE_VERSION or data["n_features"] != N_FEATURES:
            raise PolicyMismatch(
                f"Policy uses features {data['feature_version']}, the app uses {FEATURE_VERSION}"
            )
        return cls(
            alpha=data["alpha"],
            version=data["version"],
            updates=data["updates"],
            A={Strategy(a): np.array(m) for a, m in data["A"].items()},
            b={Strategy(a): np.array(v) for a, v in data["b"].items()},
        )
