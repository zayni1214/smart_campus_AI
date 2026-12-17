"""
rejection.py   (shared integration layer)

The Rejected/Explain step. Every failure becomes one friendly rejection that
says where the request stopped and why.

Input: the module that failed and the reason.
Output: a Rejection with its stage, reason and message.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

_STAGES = {
    "Preprocessing": ("A", "Your request could not be processed: {reason}"),
    "Router": ("Router", "Your request could not be processed: {reason}"),
    "Logic_KB": ("B", "Your request has been rejected because you are not eligible "
                      "for this service."),
    "CSP": ("C", "Your request has been rejected because it could not be scheduled: {reason}"),
    "Search": ("D", "Your request has been rejected because no route could be found: {reason}"),
}


@dataclass(frozen=True)
class Rejection:
    """The Rejected/Explain object passed to the Final Response layer."""

    stage: str
    module: str
    reason: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly copy."""
        return asdict(self)


def build_rejection(module: str, reason: str) -> Rejection:
    """Create the rejection for the module that failed (stages A to D, or Router)."""
    stage, template = _STAGES[module]
    return Rejection(stage, module, reason, template.format(reason=reason))
