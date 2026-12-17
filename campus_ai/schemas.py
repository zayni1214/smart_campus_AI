"""
schemas.py   (shared by all three students)

The standard request/response templates from Section 12 of the handout and one
builder that copies them safely. Modules exchange only these shapes; optional
academic extras (for example nodes_expanded) are added on top.

Input: a template and the values to fill in.
Output: an independent standard object.
"""
from __future__ import annotations

import copy
from typing import Any

REQUEST_TEMPLATE: dict[str, Any] = {
    "request_id": "", "name": "", "role": "", "request_type": "",
    "category": "", "current_location": "", "destination": "",
    "preferred_slot": None, "severity": 0, "time_sensitivity": 0,
    "crowd_level": 0, "group_id": "", "query": "",
    "eligibility_claim": False, "description_note": "",
}
ROUTER_OUTPUT_TEMPLATE: dict[str, Any] = {
    "request_id": "", "selected_pipeline": [],
    "needs_ann": False, "needs_logic": False,
    "needs_csp": False, "needs_search": False,
}
PRIORITY_OUTPUT_TEMPLATE: dict[str, Any] = {
    "binary_priority": "", "final_priority": "", "confidence": 0.0,
}
LOGIC_OUTPUT_TEMPLATE: dict[str, Any] = {
    "allowed": False, "entailed": False, "explanation": "",
}
CSP_OUTPUT_TEMPLATE: dict[str, Any] = {
    "decision": "", "assigned_room": "", "assigned_slot": None,
    "destination": "", "notes": "",
}
SEARCH_OUTPUT_TEMPLATE: dict[str, Any] = {
    "algorithm_used": "", "path": [], "cost": 0, "steps": 0,
}
FINAL_RESPONSE_TEMPLATE: dict[str, Any] = {
    "request_id": "", "decision": "", "priority": {}, "eligibility": {},
    "assignment": {}, "route": {}, "message": "",
}


def build_from_template(template: dict[str, Any], **values: Any) -> dict[str, Any]:
    """
    Create one standard object from a template.
    Input: a template and the fields to fill in.
    Output: an independent dictionary; unfilled fields keep their defaults.
    Raises KeyError for a field the template does not define (catches typos early).
    """
    unknown = set(values) - set(template)
    if unknown:
        raise KeyError(f"Unknown field(s) for this template: {sorted(unknown)}")
    return {**copy.deepcopy(template), **values}
