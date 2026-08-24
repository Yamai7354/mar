"""Tests for validate_arguments (AR-006)."""

from __future__ import annotations

from agent_runtime.tools.validation import validate_arguments


def test_empty_schema_always_valid():
    assert validate_arguments({}, {"anything": "goes"}) == []


def test_required_argument_missing():
    schema = {"required": ["name"]}
    errors = validate_arguments(schema, {})
    assert len(errors) == 1
    assert "name" in errors[0]


def test_required_argument_present():
    schema = {"required": ["name"]}
    assert validate_arguments(schema, {"name": "hi"}) == []


def test_type_mismatch_reported():
    schema = {"properties": {"count": {"type": "integer"}}}
    errors = validate_arguments(schema, {"count": "not an int"})
    assert len(errors) == 1
    assert "count" in errors[0]


def test_type_match_passes():
    schema = {"properties": {"count": {"type": "integer"}}}
    assert validate_arguments(schema, {"count": 3}) == []


def test_boolean_is_not_treated_as_integer():
    schema = {"properties": {"count": {"type": "integer"}}}
    errors = validate_arguments(schema, {"count": True})
    assert len(errors) == 1


def test_enum_violation_reported():
    schema = {"properties": {"unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}}
    errors = validate_arguments(schema, {"unit": "kelvin"})
    assert len(errors) == 1
    assert "unit" in errors[0]


def test_enum_match_passes():
    schema = {"properties": {"unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}}
    assert validate_arguments(schema, {"unit": "celsius"}) == []


def test_additional_properties_false_rejects_unknown_argument():
    schema = {"properties": {"name": {"type": "string"}}, "additionalProperties": False}
    errors = validate_arguments(schema, {"name": "hi", "extra": 1})
    assert len(errors) == 1
    assert "extra" in errors[0]


def test_additional_properties_not_specified_allows_unknown_argument():
    schema = {"properties": {"name": {"type": "string"}}}
    assert validate_arguments(schema, {"name": "hi", "extra": 1}) == []


def test_multiple_errors_accumulate():
    schema = {
        "required": ["name"],
        "properties": {"count": {"type": "integer"}},
        "additionalProperties": False,
    }
    errors = validate_arguments(schema, {"count": "bad", "extra": 1})
    assert len(errors) == 3
