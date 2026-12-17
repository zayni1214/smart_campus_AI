"""
metrics.py   (Student 3 - ANN Priority)

Classification metrics written by hand: accuracy, precision, recall, F1 and the
confusion matrix.

Input: the actual classes, the predicted classes and the class names.
Output: one dictionary with every score and the confusion matrix.
"""
from __future__ import annotations

from typing import Any

import numpy as np


def _ratio(part: int, whole: int) -> float:
    """Return part / whole rounded to 4 decimals, or 0 if whole is 0."""
    return round(part / whole, 4) if whole else 0.0


def evaluate(actual: np.ndarray, predicted: np.ndarray, labels: list[str]) -> dict[str, Any]:
    """
    Compare predictions with the truth.
    Input: integer class positions and the class names.
    Output: accuracy, per-class and macro precision/recall/F1, and the confusion
    matrix (rows are the actual class, columns the predicted class).
    """
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    np.add.at(matrix, (actual, predicted), 1)
    per_class = {}
    for index, label in enumerate(labels):
        correct = int(matrix[index, index])
        precision = _ratio(correct, int(matrix[:, index].sum()))
        recall = _ratio(correct, int(matrix[index].sum()))
        total = precision + recall
        per_class[label] = {"precision": precision, "recall": recall,
                            "f1": round(2 * precision * recall / total, 4) if total else 0.0,
                            "support": int(matrix[index].sum())}
    macro = {name: round(float(np.mean([row[name] for row in per_class.values()])), 4)
             for name in ("precision", "recall", "f1")}
    return {"accuracy": _ratio(int(np.trace(matrix)), int(matrix.sum())), "macro": macro,
            "per_class": per_class, "labels": labels, "confusion_matrix": matrix.tolist()}
