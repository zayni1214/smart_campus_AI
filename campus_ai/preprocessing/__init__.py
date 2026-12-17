"""
Input and Preprocessing package   (shared integration layer)

Input: raw CLI or web form values. Output: the standard request, the needs_*
flags and the prepared module inputs.
"""
from campus_ai.preprocessing.request_builder import choose_request_id, preprocess
from campus_ai.preprocessing.validation import ValidationError, check_fields, field_applies

__all__ = ["ValidationError", "check_fields", "choose_request_id", "field_applies",
           "preprocess"]
