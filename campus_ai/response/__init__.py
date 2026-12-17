"""
Final Response package   (shared integration layer)

Input: outputs of executed modules, or a rejection. Output: the final response.
"""
from campus_ai.response.builder import build_final_response
from campus_ai.response.rejection import Rejection, build_rejection

__all__ = ["Rejection", "build_final_response", "build_rejection"]
