"""
request_router.py   (shared integration layer)

The control-flow brain. It reads request_type and decides which modules run and
in which order. It never solves the request itself.

Input: the standard request and the route-guidance choice.
Output: the standard router object.
"""
from __future__ import annotations

from typing import Any

from campus_ai import config
from campus_ai.schemas import ROUTER_OUTPUT_TEMPLATE, build_from_template

# The response fields that each module is expected to fill.
EXPECTED_OUTPUTS = {config.ANN: "priority", config.LOGIC: "eligibility",
                    config.CSP: "assignment", config.SEARCH: "route"}


class UnsupportedRequestTypeError(ValueError):
    """The request type is not one of the five supported types."""


def select_pipeline(request_type: str, route_guidance: bool = False) -> list[str]:
    """
    Choose the modules for a request type.
    Input: the request type and whether the user wants a route. The second
    value matters only for Booking and Urgent requests, where Search is optional.
    Output: the ordered module names.
    """
    if request_type not in config.PIPELINES:
        raise UnsupportedRequestTypeError(
            f"Unsupported request type '{request_type}'. Choose one of: "
            + ", ".join(config.REQUEST_TYPES))
    pipeline = list(config.PIPELINES[request_type])
    if request_type in config.OPTIONAL_SEARCH_TYPES and not route_guidance:
        pipeline.remove(config.SEARCH)
    return pipeline


def module_flags(pipeline: list[str]) -> dict[str, bool]:
    """Convert a pipeline into the four needs_* flags."""
    return {"needs_ann": config.ANN in pipeline, "needs_logic": config.LOGIC in pipeline,
            "needs_csp": config.CSP in pipeline, "needs_search": config.SEARCH in pipeline}


def route_request(request: dict[str, Any], route_guidance: bool = False) -> dict[str, Any]:
    """
    Build the standard router object for one request.
    Raises UnsupportedRequestTypeError if the type is unknown.
    """
    pipeline = select_pipeline(request["request_type"], route_guidance)
    return build_from_template(ROUTER_OUTPUT_TEMPLATE, request_id=request["request_id"],
                               selected_pipeline=pipeline, **module_flags(pipeline))


def expected_outputs(pipeline: list[str]) -> list[str]:
    """Tell the response layer which fields the executed modules should fill."""
    return [EXPECTED_OUTPUTS[module] for module in pipeline]
