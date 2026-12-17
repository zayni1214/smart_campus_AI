"""
trace.py   (shared integration layer)

Records what happened to a request: which stages ran, failed or were skipped,
how long they took, and what each stage handed to the next one. The names match
the boxes and arrows of the master architecture diagram.

Input: stage names, statuses and hand-offs from the pipeline.
Output: an ordered list of trace entries.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Iterator

from campus_ai import config

USER, PREPROCESSING, ROUTER = "User_Request", "Preprocessing", "Router"
DECISION, GUIDANCE = "Eligible_Allowed", "Route_Guidance"
REJECTED, FINAL = "Rejected_Explain", "Final_Response"
STAGE_ORDER = [USER, PREPROCESSING, ROUTER, *config.REQUEST_TYPES, config.ANN, config.LOGIC,
               DECISION, config.CSP, GUIDANCE, config.SEARCH, REJECTED, FINAL]


class Trace:
    """An ordered record of one request's journey."""

    def __init__(self) -> None:
        """Start with an empty record."""
        self.entries: list[dict[str, Any]] = []

    def add(self, stage: str, status: str = "executed", detail: str = "",
            duration_ms: float = 0.0) -> dict[str, Any]:
        """Record a stage and return its entry so that more detail can be added."""
        entry = {"module": stage, "status": status, "detail": detail,
                 "duration_ms": duration_ms, "handoffs": []}
        self.entries.append(entry)
        return entry

    @contextmanager
    def stage(self, name: str) -> Iterator[dict[str, Any]]:
        """Time a stage; if it raises an error, mark it as failed."""
        entry = self.add(name)
        started = time.perf_counter()
        try:
            yield entry
        except Exception as problem:
            entry.update(status="failed", detail=str(problem))
            raise
        finally:
            entry["duration_ms"] = round((time.perf_counter() - started) * 1000, 3)

    def hand_off(self, source: str, target: str, label: str, data: Any = None) -> None:
        """Record data that passes along one arrow of the architecture diagram."""
        entry = next(item for item in self.entries if item["module"] == source)
        entry["handoffs"].append({"to": target, "label": label, "data": data})

    def has(self, stage: str) -> bool:
        """Return True if the stage is already recorded."""
        return any(entry["module"] == stage for entry in self.entries)

    def ordered(self) -> list[dict[str, Any]]:
        """Return the entries in diagram order, with skipped stages in their place."""
        return sorted(self.entries, key=lambda entry: STAGE_ORDER.index(entry["module"]))
