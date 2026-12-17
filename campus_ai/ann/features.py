"""
features.py   (Student 3 - ANN Priority)

Turns the structured request into the seven numbers the networks read, always
in config.FEATURE_ORDER. Raw text is never used.

Input: the standard request and the distance to its destination.
Output: the raw feature list, or its scaled numpy version.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from campus_ai import config


def extract_features(request: dict[str, Any], distance: int) -> list[int]:
    """
    Build the raw feature vector.
    Input: the standard request and the route cost to the category's destination.
    Output: [Role, RequestType, Severity, TimeSensitivity, CrowdLevel, Distance,
    Eligibility], for example [0, 0, 8, 9, 5, 4, 1]. Eligibility is the user's
    claim only; Logic/KB decides the real permission.
    """
    ann_type = config.CATEGORY_TO_ANN_TYPE[request["category"]]
    return [config.ROLE_ENCODING[request["role"]], config.REQUEST_TYPE_ENCODING[ann_type],
            request["severity"], request["time_sensitivity"], request["crowd_level"],
            distance, int(request["eligibility_claim"])]


def scale_features(features: Any) -> np.ndarray:
    """Scale one vector or a whole matrix to about 0..1 without changing the order."""
    return np.asarray(features, dtype=float) / np.array(config.FEATURE_SCALES, dtype=float)
