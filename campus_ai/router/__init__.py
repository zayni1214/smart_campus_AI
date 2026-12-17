"""
Request Router package   (shared integration layer)

Input: the standard request. Output: the standard router object.
"""
from campus_ai.router.request_router import (UnsupportedRequestTypeError, expected_outputs,
                                             module_flags, route_request, select_pipeline)

__all__ = ["UnsupportedRequestTypeError", "expected_outputs", "module_flags", "route_request",
           "select_pipeline"]
