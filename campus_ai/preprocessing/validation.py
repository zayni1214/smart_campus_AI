"""
validation.py   (shared integration layer)

Checks every submitted field and collects all problems, so the CLI and the web
form show the same messages. A value is legal if it can be normalized.

Input: raw form values.
Output: clean values and a message for each invalid field.
"""
from __future__ import annotations

from typing import Any, Callable

from campus_ai import config
from campus_ai.logic.fol import parse_atom
from campus_ai.preprocessing import normalization

_BASE_FIELDS: dict[str, tuple[str, Callable[[Any], str]]] = {
    "name": ("Name", normalization.normalize_name),
    "role": ("Role", normalization.normalize_role),
    "request_type": ("Request type", normalization.normalize_request_type),
}


class ValidationError(ValueError):
    """Rejection stage A. `errors` maps each field name to its message."""

    def __init__(self, errors: dict[str, str]) -> None:
        """Store all field errors and join them into one readable reason."""
        self.errors = errors
        super().__init__(" ".join(errors.values()))


def is_blank(value: Any) -> bool:
    """Return True for a missing value or text that contains only spaces."""
    return value is None or (isinstance(value, str) and not value.strip())


def field_applies(field: dict[str, Any], values: dict[str, Any]) -> bool:
    """Return True if the field's "when" condition is met by the other values."""
    return all(not is_blank(values.get(name)) if wanted == "*" else values.get(name) == wanted
               for name, wanted in field.get("when", {}).items())


def _normalize_base(fields: dict[str, Any], errors: dict[str, str]) -> dict[str, Any]:
    """Check name, role and request_type, which every request needs."""
    clean = {}
    for name, (label, normalize) in _BASE_FIELDS.items():
        if is_blank(fields.get(name)):
            errors[name] = f"{label} is required."
            continue
        try:
            clean[name] = normalize(fields[name])
        except ValueError as problem:
            errors[name] = str(problem)
    return clean


def _check_combinations(clean: dict[str, Any], errors: dict[str, str]) -> None:
    """Check rules that involve more than one field."""
    if clean.get("group_id") and clean.get("category") not in (None, "Viva"):
        errors["group_id"] = "Group ID can only be used with the Viva category."
    if (clean.get("route_guidance") and "current_location" not in clean
            and "current_location" not in errors):
        errors["current_location"] = "Current Location is required for route guidance."
    if "query" in clean:
        arguments = [str(argument) for argument in parse_atom(clean["query"]).args]
        for name in ("related_person", "related_course", "related_lab"):
            if clean.get(name) and clean[name] not in arguments:
                errors[name] = f"'{clean[name]}' does not appear in the logic query."


def check_fields(fields: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """
    Validate and normalize all fields that the chosen request type uses.
    Input: raw form values. Fields that the type does not use are ignored.
    Output: (clean values, errors by field name). Blank optional fields are left out.
    """
    errors: dict[str, str] = {}
    clean = _normalize_base(fields, errors)
    for field in config.FORM_FIELDS.get(clean.get("request_type", ""), []):
        name, value = field["name"], fields.get(field["name"])
        if is_blank(value):
            if field["required"]:
                errors[name] = f"{field['label']} is required."
            continue
        try:
            clean[name] = normalization.normalize_field(field, value)
        except ValueError as problem:
            errors[name] = str(problem)
    _check_combinations(clean, errors)
    return clean, errors
