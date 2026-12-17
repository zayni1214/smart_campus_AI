"""
mlp.py   (Student 3 - ANN Priority)

The final operational model: a fully connected 7-4-3-4 network written by hand.
Hidden layers use tanh and the output layer uses softmax (Urgent, High, Normal,
Low). Training uses categorical cross-entropy, mini-batches and backpropagation.

Input: a matrix of scaled features (and class positions for training).
Output: layer activations, predicted class positions and loss curves.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from campus_ai import config

LAYER_NAMES = ["h1", "h2", "out"]  # used for bias_h1, bias_h2 and bias_out


def softmax(values: np.ndarray) -> np.ndarray:
    """Turn each row of scores into probabilities that sum to 1."""
    exponentials = np.exp(values - values.max(axis=1, keepdims=True))
    return exponentials / exponentials.sum(axis=1, keepdims=True)


class MLP:
    """A multi-layer perceptron with two hidden layers."""

    def __init__(self, seed: int = config.RANDOM_SEED) -> None:
        """Create small random weights (Xavier scaling) and zero biases."""
        rng = np.random.default_rng(seed)
        sizes = config.MLP_LAYERS
        self.weights = [rng.normal(0, np.sqrt(2 / (a + b)), (a, b))
                        for a, b in zip(sizes, sizes[1:])]
        self.biases = [np.zeros(size) for size in sizes[1:]]

    def forward(self, inputs: np.ndarray) -> list[np.ndarray]:
        """Return the activations of every layer: inputs, h1, h2, probabilities."""
        activations = [np.atleast_2d(inputs)]
        for index, (weights, bias) in enumerate(zip(self.weights, self.biases)):
            total = activations[-1] @ weights + bias
            is_output = index == len(self.weights) - 1
            activations.append(softmax(total) if is_output else np.tanh(total))
        return activations

    def predict(self, inputs: np.ndarray) -> np.ndarray:
        """Return the position of the most likely class for every row."""
        return self.forward(inputs)[-1].argmax(axis=1)

    def loss(self, inputs: np.ndarray, classes: np.ndarray) -> float:
        """Return the mean categorical cross-entropy."""
        probabilities = self.forward(inputs)[-1]
        return float(-np.log(probabilities[np.arange(len(classes)), classes] + 1e-12).mean())

    def gradients(self, inputs: np.ndarray,
                  classes: np.ndarray) -> tuple[list[np.ndarray], list[np.ndarray]]:
        """
        Run backpropagation for one batch.
        Output: the gradients of all weight matrices and all biases.
        """
        activations = self.forward(inputs)
        delta = activations[-1].copy()
        delta[np.arange(len(classes)), classes] -= 1  # softmax + cross-entropy
        delta /= len(classes)
        weight_gradients, bias_gradients = [], []
        for layer in reversed(range(len(self.weights))):
            weight_gradients.insert(0, activations[layer].T @ delta)
            bias_gradients.insert(0, delta.sum(axis=0))
            if layer > 0:  # 1 - a^2 is the derivative of tanh
                delta = (delta @ self.weights[layer].T) * (1 - activations[layer] ** 2)
        return weight_gradients, bias_gradients

    def train(self, inputs: np.ndarray, classes: np.ndarray, val_inputs: np.ndarray,
              val_classes: np.ndarray, epochs: int, learning_rate: float,
              batch_size: int, seed: int) -> dict[str, list[float]]:
        """
        Train with mini-batch gradient descent.
        The weights of the epoch with the lowest validation loss are kept.
        Output: the training and validation loss after every epoch.
        """
        rng = np.random.default_rng(seed)
        history: dict[str, list[float]] = {"train_loss": [], "validation_loss": []}
        best_loss, best = np.inf, self.to_dict()
        for _ in range(epochs):
            order = rng.permutation(len(inputs))
            for start in range(0, len(order), batch_size):
                batch = order[start:start + batch_size]
                weight_steps, bias_steps = self.gradients(inputs[batch], classes[batch])
                for layer, (weight_step, bias_step) in enumerate(zip(weight_steps, bias_steps)):
                    self.weights[layer] -= learning_rate * weight_step
                    self.biases[layer] -= learning_rate * bias_step
            history["train_loss"].append(self.loss(inputs, classes))
            history["validation_loss"].append(self.loss(val_inputs, val_classes))
            if history["validation_loss"][-1] < best_loss:
                best_loss, best = history["validation_loss"][-1], self.to_dict()
        self._load(best)
        return history

    def to_dict(self) -> dict[str, Any]:
        """Return the layer sizes, weights and named biases in a JSON-friendly form."""
        return {"layers": config.MLP_LAYERS, "weights": [w.tolist() for w in self.weights],
                "biases": {f"bias_{name}": bias.tolist()
                           for name, bias in zip(LAYER_NAMES, self.biases)}}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MLP":
        """Rebuild a saved network; raises ValueError if any shape is wrong."""
        model = cls()
        model._load(data)
        return model

    def _load(self, data: dict[str, Any]) -> None:
        """Replace the parameters after checking that every shape matches."""
        weights = [np.array(matrix, dtype=float) for matrix in data["weights"]]
        biases = [np.array(data["biases"][f"bias_{name}"], dtype=float)
                  for name in LAYER_NAMES]
        expected = [array.shape for array in (*self.weights, *self.biases)]
        if [array.shape for array in (*weights, *biases)] != expected:
            raise ValueError("The saved MLP does not have the 7-4-3-4 shape.")
        self.weights, self.biases = weights, biases
