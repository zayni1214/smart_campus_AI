"""
perceptron.py   (Student 3 - ANN Priority)

The binary baseline: 7 inputs (w1..w7), one bias b, one output neuron with a
step activation. A result of 1 means urgent and 0 means not urgent.

Input: a matrix of scaled features (and yes/no targets for training).
Output: 0 or 1 for each row, and the validation accuracy of every epoch.
"""
from __future__ import annotations

from typing import Any

import numpy as np


class Perceptron:
    """A single neuron trained with the perceptron learning rule."""

    def __init__(self, inputs: int = 7) -> None:
        """Start with zero weights and a zero bias."""
        self.weights = np.zeros(inputs)
        self.bias = 0.0

    def weighted_sum(self, inputs: np.ndarray) -> Any:
        """Return w1*x1 + ... + w7*x7 + b for one row or a matrix."""
        return inputs @ self.weights + self.bias

    def predict(self, inputs: np.ndarray) -> Any:
        """Apply the step activation: 1 if the weighted sum is at least 0, else 0."""
        return (self.weighted_sum(inputs) >= 0).astype(int)

    def train(self, inputs: np.ndarray, targets: np.ndarray, val_inputs: np.ndarray,
              val_targets: np.ndarray, epochs: int, learning_rate: float,
              seed: int) -> list[float]:
        """
        Train with w = w + rate * (target - prediction) * x.
        The classes overlap, so the weights never settle. The weights of the
        epoch with the best validation accuracy are kept (the "pocket" idea).
        Output: the validation accuracy after every epoch.
        """
        rng = np.random.default_rng(seed)
        best = (-1.0, self.weights.copy(), self.bias)
        history = []
        for _ in range(epochs):
            for index in rng.permutation(len(inputs)):
                error = targets[index] - self.predict(inputs[index])
                self.weights += learning_rate * error * inputs[index]
                self.bias += learning_rate * float(error)
            score = float(np.mean(self.predict(val_inputs) == val_targets))
            history.append(score)
            if score > best[0]:
                best = (score, self.weights.copy(), self.bias)
        _, self.weights, self.bias = best
        return history

    def to_dict(self) -> dict[str, Any]:
        """Return the weights in a JSON-friendly form."""
        return {"weights": self.weights.tolist(), "bias": self.bias}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Perceptron":
        """Rebuild a saved perceptron; raises ValueError if the size is wrong."""
        model = cls()
        weights = np.array(data["weights"], dtype=float)
        if weights.shape != model.weights.shape:
            raise ValueError("The saved perceptron does not have 7 weights.")
        model.weights, model.bias = weights, float(data["bias"])
        return model
