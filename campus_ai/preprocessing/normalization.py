"""
normalization.py   (shared integration layer)

Converts user text to the project's standard names and values. Every function
takes a raw value and returns the clean one, or raises ValueError with a
message that can be shown directly to the user.

Input: one raw value, usually with its field description.
Output: one clean value, or a ValueError.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Optional

from campus_ai import config
from campus_ai.logic import load_knowledge_base

MAX_TEXT_LENGTH = {"name": 60, "query": 120, "note": 300, "related": 60}


def clean_key(value: Any) -> str:
    """Lower-case the text and remove spaces, hyphens and underscores."""
    return re.sub(r"[\s_-]+", "", str(value)).lower()


def match_option(value: Any, options: list[str], label: str,
                 aliases: Optional[dict[str, str]] = None) -> str:
    """Match text to one allowed option or alias, ignoring case and separators."""
    key = clean_key(value)
    lookup = {**(aliases or {}), **{clean_key(option): option for option in options}}
    if key not in lookup:
        raise ValueError(f"{label} '{value}' is not valid. Choose one of: "
                         + ", ".join(options))
    return lookup[key]


def parse_integer(value: Any, low: int, high: int, label: str) -> int:
    """Convert a value to a whole number within a range (True and 2.5 are rejected)."""
    text = str(value).strip()
    if isinstance(value, bool) or not re.fullmatch(r"[+-]?[0-9]{1,6}", text):
        raise ValueError(f"{label} must be a whole number from {low} to {high}.")
    if not low <= int(text) <= high:
        raise ValueError(f"{label} must be from {low} to {high}.")
    return int(text)


def parse_boolean(value: Any, label: str) -> bool:
    """Accept yes/no, y/n, true/false, 1/0 or a real boolean."""
    key = clean_key(value)
    if key in ("y", "yes", "true", "1"):
        return True
    if key in ("n", "no", "false", "0"):
        return False
    raise ValueError(f"{label} must be yes or no.")


def clean_text(value: Any, kind: str, label: str) -> str:
    """Collapse repeated spaces and check the length."""
    text = " ".join(str(value).split())
    if len(text) > MAX_TEXT_LENGTH[kind]:
        raise ValueError(f"{label} must be at most {MAX_TEXT_LENGTH[kind]} characters.")
    return text


def normalize_name(value: Any) -> str:
    """Clean a user name; it must contain at least one letter."""
    name = clean_text(value, "name", "Name")
    if not any(char.isalpha() for char in name):
        raise ValueError("Name must contain at least one letter.")
    return name


def normalize_role(value: Any) -> str:
    """Return student, instructor or staff."""
    return match_option(value, config.ROLES, "Role")


def normalize_request_type(value: Any) -> str:
    """Return one of the five request types. It is never guessed from other text."""
    return match_option(value, config.REQUEST_TYPES, "Request type")


def normalize_query(value: Any) -> str:
    """Check that the text is one predicate and return its standard spelling."""
    text = clean_text(value, "query", "Logic Query")
    return str(load_knowledge_base().parse_query(text))


def _normalize_related(value: Any, label: str) -> str:
    """Return the knowledge-base spelling of a related person, course or lab."""
    return load_knowledge_base().canonical_constant(clean_text(value, "related", label))


_NORMALIZERS: dict[str, Callable[[Any, str], Any]] = {
    "category": lambda value, label: match_option(
        value, config.CATEGORIES, label, config.CATEGORY_ALIASES),
    "location": lambda value, label: match_option(
        value, config.CAMPUS_NODES, label, config.LOCATION_ALIASES),
    "slot": lambda value, label: parse_integer(
        value, min(config.SLOTS), max(config.SLOTS), label),
    "score": lambda value, label: parse_integer(
        value, config.SCORE_MIN, config.SCORE_MAX, label),
    "group": lambda value, label: match_option(value, config.GROUPS, label),
    "bool": parse_boolean,
    "query": lambda value, label: normalize_query(value),
    "related": _normalize_related,
    "note": lambda value, label: clean_text(value, "note", label),
}


def normalize_field(field: dict[str, Any], value: Any) -> Any:
    """Normalize one value using its form-field description from config.FORM_FIELDS."""
    return _NORMALIZERS[field["kind"]](value, field["label"])
