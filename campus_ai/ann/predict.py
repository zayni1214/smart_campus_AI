"""
predict.py   (Student 3 - ANN Priority)

The entry point used by the pipeline. The ANN predicts priority only: it never
approves or rejects a request.

Input: the standard request and a distance, or a raw feature vector.
Output: the standard priority object, with the model's working if requested.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from campus_ai import config
from campus_ai.ann.features import extract_features, scale_features
from campus_ai.ann.mlp import MLP
from campus_ai.ann.perceptron import Perceptron
from campus_ai.ann.train import train_and_save
from campus_ai.schemas import PRIORITY_OUTPUT_TEMPLATE, build_from_template


@lru_cache(maxsize=1)
def load_models() -> tuple[Perceptron, MLP, dict[str, Any]]:
    """Load the saved models and report; train them if a file is missing or damaged."""
    try:
        saved = [json.loads(path.read_text(encoding="utf-8")) for path in
                 (config.PERCEPTRON_FILE, config.MLP_FILE, config.TRAINING_REPORT_FILE)]
        return Perceptron.from_dict(saved[0]), MLP.from_dict(saved[1]), saved[2]
    except (OSError, ValueError, KeyError, TypeError):
        return train_and_save()


def explain_features(features: list[int]) -> dict[str, Any]:
    """
    Predict from a raw feature vector and show the working.
    Output: "priority" (the standard priority object) and "details" (raw and
    scaled features, class probabilities, weights, biases and activations).
    """
    perceptron, mlp, _ = load_models()
    scaled = scale_features(features)
    activations = [layer[0] for layer in mlp.forward(scaled)]
    probabilities = activations[-1]
    best = int(probabilities.argmax())
    priority = build_from_template(
        PRIORITY_OUTPUT_TEMPLATE,
        binary_priority="urgent" if perceptron.predict(scaled) else "not_urgent",
        final_priority=config.PRIORITY_CLASSES[best],
        confidence=round(float(probabilities[best]), 2))
    details = {
        "feature_order": config.FEATURE_ORDER, "raw_features": list(features),
        "scaled_features": scaled.round(4).tolist(),
        "probabilities": dict(zip(config.PRIORITY_CLASSES, probabilities.round(4).tolist())),
        "perceptron": {**perceptron.to_dict(),
                       "weighted_sum": round(float(perceptron.weighted_sum(scaled)), 4)},
        "mlp": {**mlp.to_dict(), "activations": [a.round(4).tolist() for a in activations]},
    }
    return {"priority": priority, "details": details}


def predict_priority(request: dict[str, Any], distance: int) -> dict[str, Any]:
    """
    Predict the priority of a request.
    Input: the standard request and the distance to its destination.
    Output: the standard priority object (binary_priority, final_priority, confidence).
    """
    return explain_features(extract_features(request, distance))["priority"]
