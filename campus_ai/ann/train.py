"""
train.py   (Student 3 - ANN Priority)

Trains both networks, evaluates them on unseen test data and saves everything.
The settings below were chosen with validation data only (see DECISIONS.md).

Input: the synthetic dataset and the settings below.
Output: two trained models and a report, saved as JSON in data/models/.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from campus_ai import config
from campus_ai.ann.dataset import Dataset, generate_dataset, split_dataset, to_binary
from campus_ai.ann.metrics import evaluate
from campus_ai.ann.mlp import MLP
from campus_ai.ann.perceptron import Perceptron

PERCEPTRON_SETTINGS = {"epochs": 60, "learning_rate": 0.01}
MLP_SETTINGS = {"epochs": 600, "learning_rate": 0.1, "batch_size": 32}
BINARY_LABELS = ["not_urgent", "urgent"]


def _build_report(perceptron: Perceptron, mlp: MLP, test: Dataset,
                  sizes: dict[str, int], curves: dict[str, Any]) -> dict[str, Any]:
    """
    Evaluate both models on the test data.
    The fair comparison uses one shared task: urgent (high or urgent) or not.
    The MLP's four-class result is reported separately.
    """
    mlp_classes = mlp.predict(test.inputs)
    return {
        "seed": config.RANDOM_SEED, "samples": sizes,
        "class_names": config.PRIORITY_CLASSES,
        "test_class_counts": np.bincount(
            test.classes, minlength=len(config.PRIORITY_CLASSES)).tolist(),
        "settings": {"perceptron": PERCEPTRON_SETTINGS, "mlp": MLP_SETTINGS,
                     "mlp_layers": config.MLP_LAYERS},
        "comparison_binary_task": {
            "description": "Same task for both models: urgent (high or urgent) or not.",
            "perceptron": evaluate(test.binary, perceptron.predict(test.inputs), BINARY_LABELS),
            "mlp": evaluate(test.binary, to_binary(mlp_classes), BINARY_LABELS)},
        "mlp_four_class": evaluate(test.classes, mlp_classes, config.PRIORITY_CLASSES),
        "curves": curves,
    }


def train_models() -> tuple[Perceptron, MLP, dict[str, Any]]:
    """Generate the data, train both models and return them with the report."""
    train, validation, test = split_dataset(generate_dataset())
    perceptron, mlp = Perceptron(), MLP()
    accuracy_curve = perceptron.train(
        train.inputs, train.binary, validation.inputs, validation.binary,
        seed=config.RANDOM_SEED, **PERCEPTRON_SETTINGS)
    loss_curves = mlp.train(
        train.inputs, train.classes, validation.inputs, validation.classes,
        seed=config.RANDOM_SEED, **MLP_SETTINGS)
    sizes = {"train": len(train.classes), "validation": len(validation.classes),
             "test": len(test.classes)}
    curves = {"perceptron_validation_accuracy": accuracy_curve, **loss_curves}
    return perceptron, mlp, _build_report(perceptron, mlp, test, sizes, curves)


def _write_json(path: Path, data: dict[str, Any]) -> None:
    """Write JSON through a temporary file, so a crash cannot leave half a file."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1), encoding="utf-8")
    temporary.replace(path)


def train_and_save() -> tuple[Perceptron, MLP, dict[str, Any]]:
    """Train both models and save the weights and the report in data/models/."""
    perceptron, mlp, report = train_models()
    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    _write_json(config.PERCEPTRON_FILE, perceptron.to_dict())
    _write_json(config.MLP_FILE, mlp.to_dict())
    _write_json(config.TRAINING_REPORT_FILE, report)
    return perceptron, mlp, report
