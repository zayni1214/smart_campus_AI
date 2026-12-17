"""
request_builder.py   (shared integration layer)

Runs the six preprocessing steps: read, validate, normalize, detect the request
type, build the standard request, and prepare the module inputs.

Input: raw form values and a request ID.
Output: the standard request with its needs_* flags, and the module inputs.
"""
from __future__ import annotations

import itertools
import re
from typing import Any, Optional

from campus_ai import config
from campus_ai.ann.features import extract_features
from campus_ai.csp import destination_for_category
from campus_ai.logic import load_knowledge_base, prepare_permission_queries
from campus_ai.preprocessing.validation import ValidationError, check_fields
from campus_ai.router import module_flags, select_pipeline
from campus_ai.schemas import REQUEST_TEMPLATE, build_from_template
from campus_ai.search import NoRouteError, find_route

_request_numbers = itertools.count(101)


def next_request_id() -> str:
    """Return the next automatic ID: REQ101, REQ102, and so on."""
    return f"REQ{next(_request_numbers)}"


def choose_request_id(requested: Optional[str] = None) -> str:
    """Return the ID set by a scripted demo, or generate the next automatic one."""
    if requested is None:
        return next_request_id()
    if not re.fullmatch(r"REQ[0-9]{1,9}", requested):
        raise ValueError("A request ID must look like REQ101.")
    return requested


def read_fields(raw_fields: Any) -> dict[str, Any]:
    """Step 1: read the submitted fields and accept only simple values."""
    if not isinstance(raw_fields, dict):
        raise ValidationError({"request": "The request must be a set of named fields."})
    errors = {str(name): f"{name} must be a single value." for name, value in raw_fields.items()
              if not (value is None or isinstance(value, (str, int, float, bool)))}
    if errors:
        raise ValidationError(errors)
    return dict(raw_fields)


def calculate_distance(location: str, category: str) -> dict[str, Any]:
    """
    Calculate the ANN's Distance feature on the weighted map.
    This uses a search algorithm, but it is not route guidance, so it does not count
    as running the Search module. The details are kept so the result can show them.
    Output: the source, destination, algorithm and cost. Without a route, the
    algorithm is "none" and the cost is the largest distance on the map.
    """
    destination = destination_for_category(category)
    details = {"source": location, "destination": destination}
    try:
        route = find_route(location, destination)
        return {**details, "algorithm": route["algorithm_used"], "cost": route["cost"]}
    except NoRouteError:
        return {**details, "algorithm": "none", "cost": config.MAX_GRAPH_DISTANCE}


def prepare_module_inputs(request: dict[str, Any],
                          related: dict[str, str]) -> dict[str, Any]:
    """
    Step 6: prepare only the inputs that the chosen pipeline needs.
    Logic/KB uses exactly the queries prepared here. The Search destination and CSP
    priority stay empty until CSP and ANN fill them.
    """
    inputs: dict[str, Any] = {}
    if request["needs_ann"]:
        distance = calculate_distance(request["current_location"], request["category"])
        features = extract_features(request, distance["cost"])
        inputs["ann"] = {"features": features, "distance_calculation": distance,
                         "named_features": dict(zip(config.FEATURE_ORDER, features))}
    if request["needs_logic"]:
        inputs["logic"] = ({"query": request["query"], **related} if request["query"]
                           else prepare_permission_queries(request))
    if request["needs_csp"]:
        group = request["group_id"]
        members = load_knowledge_base().group_members(group) if group else []
        inputs["csp"] = {"category": request["category"], "user": request["name"],
                         "preferred_slot": request["preferred_slot"],
                         "group_id": group, "members": members, "priority": None,
                         "request_id": request["request_id"]}
    if request["needs_search"]:
        inputs["search"] = {"source": request["current_location"],
                            "destination": request["destination"]}
    return inputs


def preprocess(raw_fields: Any, request_id: str) -> dict[str, Any]:
    """
    Run all preprocessing steps.
    Input: raw form values and the request ID.
    Output: {request, route_guidance, module_inputs}. As in the handout, the request
    is the standard object plus the four needs_* flags.
    Raises ValidationError (stage A) that lists every problem found.
    """
    fields = read_fields(raw_fields)                    # 1. read
    clean, errors = check_fields(fields)                # 2. validate, 3. normalize
    if errors:
        raise ValidationError(errors)
    request_type = clean["request_type"]                # 4. chosen by the user, never guessed
    uses_claim = any(field["name"] == "eligibility_claim"
                     for field in config.FORM_FIELDS[request_type])
    values = {name: value for name, value in clean.items() if name in REQUEST_TEMPLATE}
    values.setdefault("eligibility_claim", uses_claim)  # a missing ANN claim means yes
    request = build_from_template(REQUEST_TEMPLATE,     # 5. build the standard object
                                  **{**values, "request_id": request_id})
    guidance = clean.get("route_guidance", False)
    request.update(module_flags(select_pipeline(request_type, guidance)))
    related = {name: value for name, value in clean.items() if name.startswith("related_")}
    return {"request": request, "route_guidance": request["needs_search"],
            "module_inputs": prepare_module_inputs(request, related)}  # 6. prepare
