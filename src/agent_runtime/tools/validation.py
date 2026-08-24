"""A minimal, dependency-free JSON-Schema-subset validator (AR-006).

Supports just enough of JSON Schema to validate tool arguments before
execution: ``required``, ``properties[*].type`` (string/number/integer/
boolean/array/object), ``properties[*].enum``, and top-level
``additionalProperties: false``. This is deliberately not a full JSON
Schema implementation — a hand-rolled subset is proportionate to what
AR-006 needs (project rule 17: don't add infrastructure without a
demonstrated requirement); swap in a real validator library later if a
consuming project needs more of the spec.
"""

from __future__ import annotations

from typing import Any, Callable

_TYPE_CHECKERS: dict[str, Callable[[Any], bool]] = {
    "string": lambda v: isinstance(v, str),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
}


def validate_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> list[str]:
    """Validate ``arguments`` against ``schema``, returning a list of human-readable errors.

    An empty list means valid. An empty/falsy ``schema`` always validates
    (a tool with no declared schema imposes no constraints).
    """
    if not schema:
        return []

    errors: list[str] = []

    for required_name in schema.get("required", ()):
        if required_name not in arguments:
            errors.append(f"missing required argument: {required_name!r}")

    properties: dict[str, Any] = schema.get("properties", {})
    for name, value in arguments.items():
        property_schema = properties.get(name)
        if property_schema is None:
            if schema.get("additionalProperties") is False:
                errors.append(f"unexpected argument: {name!r}")
            continue

        expected_type = property_schema.get("type")
        if expected_type is not None:
            checker = _TYPE_CHECKERS.get(expected_type)
            if checker is not None and not checker(value):
                errors.append(
                    f"argument {name!r} expected type {expected_type!r}, got {type(value).__name__}"
                )

        enum = property_schema.get("enum")
        if enum is not None and value not in enum:
            errors.append(f"argument {name!r} must be one of {enum!r}, got {value!r}")

    return errors
