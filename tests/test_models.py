"""Tests of the field definitions and of the value checks."""

from __future__ import annotations

from datetime import date, time

import pytest

from custom_components.tabula.models import (
    FieldDef,
    FieldValueError,
    SchemaError,
    ValuesError,
    as_date,
    as_time,
    coerce_value,
    default_value,
    enable_field,
    fit_value,
    parse_fields,
    primary_field,
    record_platform,
    validate_schema,
    validate_values,
)

from .conftest import DAY, ENABLED, FIELDS, LEVEL, NOTE, QUANTITY, START


# Return a field from its stored form with some changes
def make(data: dict, **changes) -> FieldDef:
    return FieldDef.from_dict({**data, **changes})


def test_round_trip() -> None:
    for data in FIELDS:
        field = FieldDef.from_dict(data)
        assert FieldDef.from_dict(field.as_dict()) == field
    assert make(QUANTITY).as_dict()["number"]["unit"] == "g"
    assert make(LEVEL).as_dict()["select"] == {"options": ["low", "medium", "high"]}
    assert make(NOTE).as_dict()["text"]["max"] == 20
    assert make({"key": "a", "type": "bool"}).label == "a"


def test_helpers() -> None:
    fields = parse_fields(FIELDS)
    assert primary_field(fields).key == "start"
    assert enable_field(fields).key == "enabled"
    assert record_platform(fields) == "time"
    assert record_platform(parse_fields([NOTE])) == "sensor"
    assert make(QUANTITY).platform == "number"


def test_valid_schema() -> None:
    validate_schema(parse_fields(FIELDS))


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ([], "no_fields"),
        ([{**NOTE, "key": "Bad"}], "invalid_key"),
        ([{**NOTE, "key": "name"}], "reserved_key"),
        ([{**NOTE, "label": "Name"}], "reserved_key"),
        ([{**NOTE, "type": "color"}], "invalid_type"),
        ([{**NOTE, "is_enable_field": True}], "enable_not_bool"),
        ([{**START, "required": False}], "primary_not_required"),
        ([{**START, "expose_as_entity": True}], "primary_exposed"),
        ([{**LEVEL, "select": {"options": []}}], "no_options"),
        ([{**LEVEL, "select": {"options": ["a", "a"]}}], "duplicate_option"),
        ([{**QUANTITY, "number": {"min": 5, "max": 1}}], "invalid_range"),
        ([{**NOTE, "text": {"max": 300}}], "invalid_range"),
        ([{**NOTE, "text": {"min": -1}}], "invalid_range"),
        ([{**NOTE, "text": {"pattern": "("}}], "invalid_pattern"),
        ([{**QUANTITY, "default": 900}], "invalid_default"),
        ([NOTE, NOTE], "duplicate_key"),
        ([NOTE, {**NOTE, "key": "other"}], "duplicate_label"),
        ([START, {**START, "key": "end", "label": "End"}], "multiple_primary"),
        ([ENABLED, {**ENABLED, "key": "on", "label": "On"}], "multiple_enable"),
    ],
)
def test_schema_errors(fields: list[dict], code: str) -> None:
    parsed = parse_fields(fields)
    with pytest.raises(SchemaError) as err:
        validate_schema(parsed)
    assert err.value.code == code


@pytest.mark.parametrize(
    ("data", "value", "expected"),
    [
        (ENABLED, True, True),
        (ENABLED, "off", False),
        (ENABLED, "on", True),
        (ENABLED, 1, True),
        (START, "8:30", "08:30:00"),
        (START, time(7, 15, 5, 12), "07:15:05"),
        (START, {"hours": 6, "minutes": 5}, "06:05:00"),
        (DAY, "2026-12-24", "2026-12-24"),
        (DAY, date(2026, 1, 2), "2026-01-02"),
        (QUANTITY, "12", 12),
        (QUANTITY, 12.5, 12.5),
        (LEVEL, "high", "high"),
        (NOTE, "hello", "hello"),
        (NOTE, None, None),
        (NOTE, "", None),
    ],
)
def test_coerce(data: dict, value, expected) -> None:
    assert coerce_value(make(data), value) == expected


@pytest.mark.parametrize(
    ("data", "value", "code"),
    [
        (START, None, "required"),
        (ENABLED, "maybe", "invalid_bool"),
        (START, "25:00", "invalid_time"),
        (START, 8, "invalid_time"),
        (START, {"hours": "x"}, "invalid_time"),
        (DAY, "tomorrow", "invalid_date"),
        (QUANTITY, "abc", "invalid_number"),
        (QUANTITY, True, "invalid_number"),
        (QUANTITY, float("nan"), "invalid_number"),
        (QUANTITY, -1, "below_min"),
        (QUANTITY, 501, "above_max"),
        (LEVEL, "huge", "invalid_option"),
        (NOTE, "x" * 21, "too_long"),
        ({**NOTE, "text": {"min": 3}}, "ab", "too_short"),
        ({**NOTE, "text": {"pattern": "[a-z]+"}}, "ab1", "pattern_mismatch"),
    ],
)
def test_coerce_errors(data: dict, value, code: str) -> None:
    field = make(data)
    with pytest.raises(FieldValueError) as err:
        coerce_value(field, value)
    assert err.value.code == code


def test_defaults() -> None:
    assert default_value(make(START)) == "08:00:00"
    assert default_value(make(ENABLED, default=None)) is False
    assert default_value(make(NOTE)) is None


def test_validate_values() -> None:
    fields = parse_fields(FIELDS)
    values = validate_values(fields, {"quantity": 40})
    assert values == {
        "start": "08:00:00",
        "quantity": 40,
        "enabled": True,
        "level": "medium",
        "note": None,
        "day": None,
    }
    changed = validate_values(fields, {"level": "low"}, values)
    assert changed["level"] == "low"
    assert changed["quantity"] == 40
    with pytest.raises(ValuesError) as err:
        validate_values(fields, {"quantity": 900, "color": "red"})
    assert err.value.errors == {"quantity": "above_max", "color": "unknown_field"}
    assert "quantity: above_max" in str(err.value)


def test_fit_value() -> None:
    assert fit_value(make(QUANTITY), 900) == 500
    assert fit_value(make(QUANTITY), -5) == 0
    assert fit_value(make(QUANTITY), 20) == 20
    assert fit_value(make(QUANTITY), "x") == 30
    assert fit_value(make(NOTE), "x" * 30) == "x" * 20
    pattern = make(NOTE, text={"max": 2, "pattern": "[a-z]+"})
    assert fit_value(pattern, "a1b") is None
    assert fit_value(make(LEVEL), "huge") == "medium"


def test_conversions() -> None:
    assert as_time("08:30:00") == time(8, 30)
    assert as_time(None) is None
    assert as_date("2026-12-24") == date(2026, 12, 24)
    assert as_date(5) is None
