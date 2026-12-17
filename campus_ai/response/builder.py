"""
builder.py   (shared integration layer)

The Final Response layer. It combines the outputs of executed modules only, in
the exact shape and wording of the handout. Fields of other modules stay empty.

Input: the request ID and type, module outputs and any rejection.
Output: the standard final response object.
"""
from __future__ import annotations

from typing import Any, Optional

from campus_ai import config
from campus_ai.response.rejection import Rejection
from campus_ai.schemas import (FINAL_RESPONSE_TEMPLATE, PRIORITY_OUTPUT_TEMPLATE,
                               build_from_template)


def _eligibility(request_type: str, logic: dict[str, Any]) -> dict[str, Any]:
    """Summarize the Logic/KB result for the user."""
    if request_type == config.ELIGIBILITY:
        return {"entailed": logic["entailed"], "explanation": logic["sentence"]}
    if logic["allowed"]:
        return {"allowed": True}
    return {"allowed": False, "explanation": logic["explanation"]}


def _collect_results(request_type: str, outputs: dict[str, dict[str, Any]],
                     rejected: bool) -> dict[str, dict[str, Any]]:
    """Fill the response fields of the modules that ran and succeeded."""
    fields: dict[str, dict[str, Any]] = {}
    if config.ANN in outputs:
        fields["priority"] = {name: outputs[config.ANN][name]
                              for name in PRIORITY_OUTPUT_TEMPLATE}
    if config.LOGIC in outputs:
        fields["eligibility"] = _eligibility(request_type, outputs[config.LOGIC])
    if config.CSP in outputs and not rejected:  # a rejected request keeps no booking
        csp = outputs[config.CSP]
        fields["assignment"] = {"room": csp["assigned_room"], "slot": csp["assigned_slot"]}
    if config.SEARCH in outputs:
        search = outputs[config.SEARCH]
        fields["route"] = {"algorithm": search["algorithm_used"], "path": search["path"],
                           "cost": search["cost"], "steps": search["steps"]}
    return fields


def _success(request_type: str, fields: dict[str, dict[str, Any]]) -> tuple[str, str]:
    """Return the decision word and the message for a successful request."""
    if request_type == config.NAVIGATION:
        return "completed", "Best route generated successfully."
    if request_type == config.ELIGIBILITY:
        return "answered", "Eligibility query answered successfully."
    if request_type == config.BOOKING:
        message = "Booking assigned successfully."
    else:
        assignment = fields["assignment"]
        message = (f"Your request has been accepted. You are assigned {assignment['room']} "
                   f"in slot {assignment['slot']}.")
    if "route" in fields:
        message += " Please follow the recommended route."
    return "accepted", message


def build_final_response(request_id: str, request_type: str,
                         outputs: dict[str, dict[str, Any]],
                         rejection: Optional[Rejection] = None) -> dict[str, Any]:
    """
    Build the one response the user sees.
    Input: the request ID and type, outputs of the modules that ran, and the
    rejection if a stage failed.
    Output: the standard final response object.
    """
    fields = _collect_results(request_type, outputs, rejection is not None)
    if rejection:
        decision, message = "rejected", rejection.message
    else:
        decision, message = _success(request_type, fields)
    return build_from_template(FINAL_RESPONSE_TEMPLATE, request_id=request_id,
                               decision=decision, message=message, **fields)
