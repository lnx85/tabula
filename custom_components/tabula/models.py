"""Field definitions, record values and their validation."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, time
import re
from typing import Any

from homeassistant.util import dt as dt_util

from .const import (
    FIELD_PLATFORMS,
    FIELD_TYPES,
    TYPE_BOOL,
    TYPE_DATE,
    TYPE_NUMBER,
    TYPE_SELECT,
    TYPE_TEXT,
    TYPE_TIME,
)

KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,30}$")
RESERVED_KEYS = frozenset({"id", "name", "record_id"})
TEXT_MAX = 255


class SchemaError(Exception):
    """A dataset schema that breaks a rule."""

    def __init__(self, code: str, key: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.key = key


class FieldValueError(ValueError):
    """A value that does not fit its field."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ValuesError(Exception):
    """Values rejected by the schema, with an error code for each field."""

    def __init__(self, errors: Mapping[str, str]) -> None:
        super().__init__(", ".join(f"{key}: {code}" for key, code in errors.items()))
        self.errors = dict(errors)


@dataclass(frozen=True, kw_only=True)
class FieldDef:
    """Definition of a dataset field."""

    key: str
    label: str
    type: str
    required: bool = False
    default: Any = None
    is_enable_field: bool = False
    expose_as_entity: bool = False
    is_primary: bool = False
    min: float | None = None
    max: float | None = None
    step: float | None = None
    unit: str | None = None
    mode: str = "box"
    options: tuple[str, ...] = field(default_factory=tuple)
    pattern: str | None = None

    # Build a field from its stored form
    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> FieldDef:
        kind = data["type"]
        extra: dict[str, Any] = {}
        if kind == TYPE_NUMBER:
            number = data.get(TYPE_NUMBER) or {}
            extra = {
                "min": number.get("min"),
                "max": number.get("max"),
                "step": number.get("step"),
                "unit": number.get("unit") or None,
                "mode": number.get("mode") or "box",
            }
        elif kind == TYPE_SELECT:
            extra = {"options": tuple((data.get(TYPE_SELECT) or {}).get("options", []))}
        elif kind == TYPE_TEXT:
            text = data.get(TYPE_TEXT) or {}
            extra = {
                "min": text.get("min"),
                "max": text.get("max"),
                "pattern": text.get("pattern") or None,
            }
        return cls(
            key=data["key"],
            label=data.get("label") or data["key"],
            type=kind,
            required=bool(data.get("required", False)),
            default=data.get("default"),
            is_enable_field=bool(data.get("is_enable_field", False)),
            expose_as_entity=bool(data.get("expose_as_entity", False)),
            is_primary=bool(data.get("is_primary", False)),
            **extra,
        )

    # Return the stored form of the field
    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "key": self.key,
            "label": self.label,
            "type": self.type,
            "required": self.required,
            "default": self.default,
            "is_enable_field": self.is_enable_field,
            "expose_as_entity": self.expose_as_entity,
            "is_primary": self.is_primary,
        }
        if self.type == TYPE_NUMBER:
            data[TYPE_NUMBER] = {
                "min": self.min,
                "max": self.max,
                "step": self.step,
                "unit": self.unit,
                "mode": self.mode,
            }
        elif self.type == TYPE_SELECT:
            data[TYPE_SELECT] = {"options": list(self.options)}
        elif self.type == TYPE_TEXT:
            data[TYPE_TEXT] = {
                "min": self.min,
                "max": self.max,
                "pattern": self.pattern,
            }
        return data

    @property
    def platform(self) -> str:
        """Return the platform of the entities that show this field."""
        return FIELD_PLATFORMS[self.type]


# Turn a stored list of fields into definitions
def parse_fields(data: Iterable[Mapping[str, Any]]) -> list[FieldDef]:
    return [FieldDef.from_dict(item) for item in data]


# Return the field that gives the record entity its state
def primary_field(fields: Iterable[FieldDef]) -> FieldDef | None:
    return next((item for item in fields if item.is_primary), None)


# Return the field that enables or disables a record
def enable_field(fields: Iterable[FieldDef]) -> FieldDef | None:
    return next((item for item in fields if item.is_enable_field), None)


# Return the platform of the record entities
def record_platform(fields: Iterable[FieldDef]) -> str:
    primary = primary_field(fields)
    return primary.platform if primary else "sensor"


# Check a field on its own
def _validate_field(item: FieldDef) -> None:
    if not KEY_PATTERN.match(item.key):
        raise SchemaError("invalid_key", item.key)
    if item.key in RESERVED_KEYS or item.label.strip().lower() in RESERVED_KEYS:
        raise SchemaError("reserved_key", item.key)
    if item.type not in FIELD_TYPES:
        raise SchemaError("invalid_type", item.key)
    if item.is_enable_field and item.type != TYPE_BOOL:
        raise SchemaError("enable_not_bool", item.key)
    if item.is_primary and not item.required:
        raise SchemaError("primary_not_required", item.key)
    if item.is_primary and item.expose_as_entity:
        raise SchemaError("primary_exposed", item.key)
    if item.type == TYPE_SELECT and not item.options:
        raise SchemaError("no_options", item.key)
    if item.type == TYPE_SELECT and len(set(item.options)) != len(item.options):
        raise SchemaError("duplicate_option", item.key)
    if item.min is not None and item.max is not None and item.min > item.max:
        raise SchemaError("invalid_range", item.key)
    if item.type == TYPE_TEXT and (
        (item.min is not None and item.min < 0)
        or (item.max is not None and item.max > TEXT_MAX)
    ):
        raise SchemaError("invalid_range", item.key)
    if item.pattern:
        try:
            re.compile(item.pattern)
        except re.error as err:
            raise SchemaError("invalid_pattern", item.key) from err
    if item.default is not None:
        try:
            coerce_value(item, item.default)
        except FieldValueError as err:
            raise SchemaError("invalid_default", item.key) from err


# Check the rules of a whole schema
def validate_schema(fields: list[FieldDef]) -> None:
    if not fields:
        raise SchemaError("no_fields")
    keys: set[str] = set()
    labels: set[str] = set()
    for item in fields:
        _validate_field(item)
        if item.key in keys:
            raise SchemaError("duplicate_key", item.key)
        if item.label.strip().lower() in labels:
            raise SchemaError("duplicate_label", item.key)
        keys.add(item.key)
        labels.add(item.label.strip().lower())
    if sum(item.is_primary for item in fields) > 1:
        raise SchemaError("multiple_primary")
    if sum(item.is_enable_field for item in fields) > 1:
        raise SchemaError("multiple_enable")


# Return a number as int when it has no decimals
def _number(value: Any) -> int | float:
    if isinstance(value, bool):
        raise FieldValueError("invalid_number")
    try:
        number = float(value)
    except (TypeError, ValueError) as err:
        raise FieldValueError("invalid_number") from err
    if number != number or number in (float("inf"), float("-inf")):
        raise FieldValueError("invalid_number")
    return int(number) if number.is_integer() else number


# Return a boolean from the forms a user or an automation may send
def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.lower() in ("true", "on", "yes", "1"):
        return True
    if isinstance(value, str) and value.lower() in ("false", "off", "no", "0"):
        return False
    raise FieldValueError("invalid_bool")


# Return a time as HH:MM:SS
def _time(value: Any) -> str:
    if isinstance(value, time):
        return value.replace(microsecond=0).isoformat()
    if isinstance(value, Mapping):
        try:
            value = time(
                int(value.get("hours", 0)),
                int(value.get("minutes", 0)),
                int(value.get("seconds", 0)),
            )
        except (TypeError, ValueError) as err:
            raise FieldValueError("invalid_time") from err
        return value.isoformat()
    parsed = dt_util.parse_time(str(value)) if isinstance(value, str) else None
    if parsed is None:
        raise FieldValueError("invalid_time")
    return parsed.replace(microsecond=0).isoformat()


# Return a date as YYYY-MM-DD
def _date(value: Any) -> str:
    if isinstance(value, date):
        return value.isoformat()[:10]
    parsed = dt_util.parse_date(value) if isinstance(value, str) else None
    if parsed is None:
        raise FieldValueError("invalid_date")
    return parsed.isoformat()


# Check a value against its field and return it in its stored form
def coerce_value(item: FieldDef, value: Any) -> Any:
    if value is None or (isinstance(value, str) and value == ""):
        if item.required:
            raise FieldValueError("required")
        return None
    if item.type == TYPE_BOOL:
        return _bool(value)
    if item.type == TYPE_TIME:
        return _time(value)
    if item.type == TYPE_DATE:
        return _date(value)
    if item.type == TYPE_NUMBER:
        number = _number(value)
        if item.min is not None and number < item.min:
            raise FieldValueError("below_min")
        if item.max is not None and number > item.max:
            raise FieldValueError("above_max")
        return number
    if item.type == TYPE_SELECT:
        if str(value) not in item.options:
            raise FieldValueError("invalid_option")
        return str(value)
    text = str(value)
    if item.min is not None and len(text) < item.min:
        raise FieldValueError("too_short")
    if len(text) > (item.max if item.max is not None else TEXT_MAX):
        raise FieldValueError("too_long")
    if item.pattern and not re.fullmatch(item.pattern, text):
        raise FieldValueError("pattern_mismatch")
    return text


# Return the value of a field for a new record
def default_value(item: FieldDef) -> Any:
    if item.default is not None:
        return coerce_value(item, item.default)
    return False if item.type == TYPE_BOOL else None


# Check values for a record; partial values keep the fields they leave out
def validate_values(
    fields: list[FieldDef],
    values: Mapping[str, Any],
    current: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    by_key = {item.key: item for item in fields}
    errors = {key: "unknown_field" for key in values if key not in by_key}
    result: dict[str, Any] = {}
    for item in fields:
        if item.key in values:
            raw = values[item.key]
        elif current is not None:
            raw = current.get(item.key)
        else:
            raw = default_value(item)
        try:
            result[item.key] = coerce_value(item, raw)
        except FieldValueError as err:
            errors[item.key] = err.code
    if errors:
        raise ValuesError(errors)
    return result


# Fit a stored value into the current rules of its field
def fit_value(item: FieldDef, value: Any) -> Any:
    try:
        return coerce_value(item, value)
    except FieldValueError:
        pass
    if item.type == TYPE_NUMBER and isinstance(value, (int, float)):
        if item.min is not None and value < item.min:
            return _number(item.min)
        if item.max is not None and value > item.max:
            return _number(item.max)
    if item.type == TYPE_TEXT and isinstance(value, str):
        limit = item.max if item.max is not None else TEXT_MAX
        if len(value) > limit:
            try:
                return coerce_value(item, value[:limit])
            except FieldValueError:
                pass
    return default_value(item)


# Return a stored time as a time object
def as_time(value: Any) -> time | None:
    return dt_util.parse_time(value) if isinstance(value, str) else None


# Return a stored date as a date object
def as_date(value: Any) -> date | None:
    return dt_util.parse_date(value) if isinstance(value, str) else None
