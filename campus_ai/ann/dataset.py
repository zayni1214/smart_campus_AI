"""
dataset.py   (Student 3 - ANN Priority)

Creates the synthetic training data. No dataset was supplied, so labels come
from one documented urgency score plus a little random noise.

    score = 0.85 * severity * time      (the nonlinear interaction)
          + 0.10 * crowd
          + 0.04 if the request is Emergency_Help
          + 0.01 if eligibility is claimed
          - 0.06 * distance             (all inputs scaled to 0..1)

    low < 0.18 <= normal < 0.38 <= high < 0.72 <= urgent

Binary label: 1 (urgent) for the classes high and urgent, otherwise 0.
Both models therefore learn the same idea of urgency and can be compared fairly.

Input: a sample count and a random seed.
Output: a Dataset with scaled features and class labels, and its three splits.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from campus_ai import config
from campus_ai.ann.features import scale_features

NORMAL_FROM, HIGH_FROM, URGENT_FROM = 0.18, 0.38, 0.72
NOISE_STD = 0.01
_BATCH = 4000


@dataclass(frozen=True)
class Dataset:
    """Scaled inputs with the four-class labels (positions in PRIORITY_CLASSES)."""

    inputs: np.ndarray
    classes: np.ndarray

    @property
    def binary(self) -> np.ndarray:
        """Return 1 for high or urgent, otherwise 0."""
        return to_binary(self.classes)

    def part(self, start: int, stop: int) -> "Dataset":
        """Return one contiguous part of the (already shuffled) data."""
        return Dataset(self.inputs[start:stop], self.classes[start:stop])


def to_binary(classes: np.ndarray) -> np.ndarray:
    """Collapse four-class labels to urgent (1) or not urgent (0)."""
    urgent = [config.PRIORITY_CLASSES.index(name) for name in ("urgent", "high")]
    return np.isin(classes, urgent).astype(int)


def urgency_score(raw: np.ndarray) -> np.ndarray:
    """Return the noise-free score for a matrix of raw features."""
    scaled = scale_features(raw)
    severity, time, crowd, distance, claim = (scaled[:, i] for i in range(2, 7))
    emergency = raw[:, 1] == config.REQUEST_TYPE_ENCODING["Emergency_Help"]
    return (0.85 * severity * time + 0.10 * crowd + 0.04 * emergency
            + 0.01 * claim - 0.06 * distance)


def label_scores(scores: np.ndarray) -> np.ndarray:
    """Convert scores to positions in PRIORITY_CLASSES (urgent, high, normal, low)."""
    rank = np.digitize(scores, [NORMAL_FROM, HIGH_FROM, URGENT_FROM])
    by_rank = [config.PRIORITY_CLASSES.index(name)
               for name in sorted(config.PRIORITY_RANK, key=config.PRIORITY_RANK.__getitem__)]
    return np.array(by_rank)[rank]


def _draw_raw(rng: np.random.Generator, count: int) -> np.ndarray:
    """Draw random feature rows from the legal range of every feature."""
    limits = [(0, 2), (0, 4), (1, 10), (1, 10), (1, 10), (0, config.MAX_GRAPH_DISTANCE), (0, 1)]
    return np.column_stack([rng.integers(low, high + 1, count) for low, high in limits])


def generate_dataset(size: int = config.DATASET_SIZE,
                     seed: int = config.RANDOM_SEED) -> Dataset:
    """
    Generate a shuffled dataset with the same number of rows per class.
    Rows are drawn until every class has its quota, because random requests
    would otherwise contain very few urgent cases. The same seed always gives
    the same data.
    """
    rng = np.random.default_rng(seed)
    class_count = len(config.PRIORITY_CLASSES)
    quota = size // class_count
    kept: list[list[np.ndarray]] = [[] for _ in range(class_count)]
    while min(len(rows) for rows in kept) < quota:
        raw = _draw_raw(rng, _BATCH)
        labels = label_scores(urgency_score(raw) + rng.normal(0, NOISE_STD, _BATCH))
        for index, rows in enumerate(kept):
            rows.extend(raw[labels == index][:quota - len(rows)])
    inputs = scale_features(np.vstack([np.array(rows) for rows in kept]))
    classes = np.repeat(np.arange(class_count), quota)
    order = rng.permutation(len(classes))
    return Dataset(inputs[order], classes[order])


def split_dataset(data: Dataset) -> tuple[Dataset, Dataset, Dataset]:
    """Split into 70% training, 15% validation and 15% test data."""
    total = len(data.classes)
    first, second = total * 70 // 100, total * 85 // 100
    return data.part(0, first), data.part(first, second), data.part(second, total)
