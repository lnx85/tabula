"""Config flow of the datasets, options flow of their fields, subentry flow of the records."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)
import voluptuous as vol

from .const import (
    CONF_ADMIN_ONLY,
    CONF_FIELDS,
    CONF_NO_HISTORY,
    DATA_FILL,
    DOMAIN,
    FIELD_TYPES,
    SUBENTRY_TYPE,
    TYPE_BOOL,
    TYPE_DATE,
    TYPE_NUMBER,
    TYPE_SELECT,
    TYPE_TEXT,
    TYPE_TIME,
)
from .models import (
    FieldDef,
    FieldValueError,
    SchemaError,
    ValuesError,
    coerce_value,
    default_value,
    parse_fields,
    primary_field,
    validate_schema,
)

CONF_NAME = "name"
CONF_KEY = "key"
CONF_LABEL = "label"
CONF_TYPE = "type"
CONF_REQUIRED = "required"
CONF_DEFAULT = "default"
CONF_PRIMARY = "is_primary"
CONF_ENABLE = "is_enable_field"
CONF_EXPOSE = "expose_as_entity"
CONF_MIN = "min"
CONF_MAX = "max"
CONF_STEP = "step"
CONF_UNIT = "unit"
CONF_MODE = "mode"
CONF_OPTIONS = "options"
CONF_PATTERN = "pattern"
CONF_CONFIRM = "confirm"
FLAGS = (CONF_REQUIRED, CONF_PRIMARY, CONF_ENABLE, CONF_EXPOSE)
# Codes that only the step of the field type can check
DETAIL_ERRORS = {"no_options", "invalid_range", "invalid_default", "invalid_pattern"}

BOX = NumberSelector(NumberSelectorConfig(mode=NumberSelectorMode.BOX, step="any"))


# Return the selector that edits the value of a field
def value_selector(field: FieldDef) -> Any:
    if field.type == TYPE_TIME:
        return TimeSelector()
    if field.type == TYPE_DATE:
        return DateSelector()
    if field.type == TYPE_BOOL:
        return BooleanSelector()
    if field.type == TYPE_SELECT:
        return SelectSelector(
            SelectSelectorConfig(
                options=list(field.options), mode=SelectSelectorMode.DROPDOWN
            )
        )
    if field.type == TYPE_NUMBER:
        slider = field.mode == "slider" and None not in (field.min, field.max)
        config = NumberSelectorConfig(
            mode=NumberSelectorMode.SLIDER if slider else NumberSelectorMode.BOX,
            step=field.step or "any",
        )
        if field.min is not None:
            config["min"] = field.min
        if field.max is not None:
            config["max"] = field.max
        if field.unit:
            config["unit_of_measurement"] = field.unit
        return NumberSelector(config)
    return TextSelector()


# Return the form of a record, with its name and a question for each field
def record_schema(
    fields: list[FieldDef], values: Mapping[str, Any] | None
) -> vol.Schema:
    schema: dict[Any, Any] = {vol.Required(CONF_NAME): TextSelector()}
    for field in fields:
        value = values.get(field.key) if values is not None else default_value(field)
        if field.type == TYPE_BOOL:
            schema[vol.Required(field.label, default=bool(value))] = BooleanSelector()
            continue
        marker = vol.Required if field.required else vol.Optional
        description = {"suggested_value": value} if value is not None else None
        schema[marker(field.label, description=description)] = value_selector(field)
    return vol.Schema(schema)


# Return the values of a submitted record form, by field key
def form_values(
    fields: list[FieldDef], user_input: Mapping[str, Any]
) -> dict[str, Any]:
    return {field.key: user_input.get(field.label) for field in fields}


# Return the errors of a record form, by question
def form_errors(fields: list[FieldDef], errors: Mapping[str, str]) -> dict[str, str]:
    labels = {field.key: field.label for field in fields}
    return {labels.get(key, key): code for key, code in errors.items()}


# Return a number option, or None when left empty
def _optional_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return int(value) if float(value).is_integer() else float(value)


class SchemaEditor:
    """Steps that edit the fields of a dataset, shared by the config and options flows."""

    _fields: list[FieldDef]
    _draft: dict[str, Any]
    _editing: str | None = None
    _confirm_removal = False

    async def async_step_menu(self, user_input: Any = None) -> ConfigFlowResult:
        """Show what can be done next."""
        raise NotImplementedError

    async def _async_field_saved(
        self, field: FieldDef, is_new: bool
    ) -> ConfigFlowResult:
        """Go on after a field was added or changed."""
        return await self.async_step_menu()

    # Return the list of the fields for the menu
    def _fields_text(self) -> str:
        if not self._fields:
            return "-"
        return "\n".join(
            f"- **{field.label}** (`{field.key}`, {field.type})"
            for field in self._fields
        )

    # Return the field being edited
    def _edited(self) -> FieldDef | None:
        return next((item for item in self._fields if item.key == self._editing), None)

    # Check the flags of a field before its type-specific details are known
    def _check_flags(self, candidate: FieldDef) -> str | None:
        if candidate.type == TYPE_SELECT and not candidate.options:
            candidate = replace(candidate, options=("-",))
        others = [item for item in self._fields if item.key != self._editing]
        try:
            validate_schema([*others, candidate])
        except SchemaError as err:
            if err.code not in DETAIL_ERRORS:
                return err.code
        return None

    # Return the form fields of the flags, with the current values
    def _flags_schema(self, values: Mapping[str, Any]) -> dict[Any, Any]:
        return {
            vol.Required(flag, default=bool(values.get(flag, False))): BooleanSelector()
            for flag in FLAGS
        }

    async def async_step_add_field(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the key, label, type and flags of a new field."""
        errors: dict[str, str] = {}
        self._editing = None
        if user_input is not None:
            candidate = FieldDef(
                key=user_input[CONF_KEY].strip(),
                label=user_input[CONF_LABEL].strip(),
                type=user_input[CONF_TYPE],
                **{flag: user_input[flag] for flag in FLAGS},
            )
            if error := self._check_flags(candidate):
                errors["base"] = error
            else:
                self._draft = candidate.as_dict()
                return await self._async_step_details(candidate.type)
        schema = vol.Schema(
            {
                vol.Required(CONF_KEY): TextSelector(),
                vol.Required(CONF_LABEL): TextSelector(),
                vol.Required(CONF_TYPE, default=TYPE_TEXT): SelectSelector(
                    SelectSelectorConfig(
                        options=FIELD_TYPES,
                        translation_key="field_type",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                **self._flags_schema(user_input or {}),
            }
        )
        return self.async_show_form(
            step_id="add_field",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_choose_field(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which field to change."""
        if user_input is not None:
            self._editing = user_input[CONF_KEY]
            return await self.async_step_edit_field()
        return self.async_show_form(
            step_id="choose_field", data_schema=self._field_choice()
        )

    async def async_step_edit_field(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the label and flags of a field; its key and type stay."""
        field = self._edited()
        assert field is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            data = field.as_dict() | {
                CONF_LABEL: user_input[CONF_LABEL].strip(),
                **{flag: user_input[flag] for flag in FLAGS},
            }
            candidate = FieldDef.from_dict(data)
            if error := self._check_flags(candidate):
                errors["base"] = error
            else:
                self._draft = data
                return await self._async_step_details(field.type)
        values = user_input or field.as_dict()
        schema = vol.Schema(
            {
                vol.Required(CONF_LABEL, default=values[CONF_LABEL]): TextSelector(),
                **self._flags_schema(values),
            }
        )
        return self.async_show_form(
            step_id="edit_field",
            data_schema=schema,
            errors=errors,
            description_placeholders={"key": field.key, "type": field.type},
        )

    # Return the form that chooses a field
    def _field_choice(self) -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_KEY): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": item.key, "label": item.label}
                            for item in self._fields
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )

    async def async_step_remove_field(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remove a field."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._confirm_removal and not user_input.get(CONF_CONFIRM):
                errors["base"] = "confirm_required"
            else:
                self._fields = [
                    item for item in self._fields if item.key != user_input[CONF_KEY]
                ]
                return await self.async_step_menu()
        schema = self._field_choice()
        if self._confirm_removal:
            schema = schema.extend(
                {vol.Required(CONF_CONFIRM, default=False): BooleanSelector()}
            )
        return self.async_show_form(
            step_id="remove_field", data_schema=schema, errors=errors
        )

    # Return the form of the details of a field type
    def _details_schema(self, kind: str, values: Mapping[str, Any]) -> vol.Schema:
        default = values.get(CONF_DEFAULT)
        field = FieldDef.from_dict({**values, CONF_TYPE: kind, CONF_REQUIRED: False})

        # Return an optional question with its current value
        def optional(key: str, value: Any) -> vol.Optional:
            return vol.Optional(
                key,
                description={"suggested_value": value} if value is not None else None,
            )

        if kind == TYPE_NUMBER:
            number = values.get(TYPE_NUMBER) or {}
            return vol.Schema(
                {
                    optional(CONF_MIN, number.get("min")): BOX,
                    optional(CONF_MAX, number.get("max")): BOX,
                    optional(CONF_STEP, number.get("step")): BOX,
                    optional(CONF_UNIT, number.get("unit")): TextSelector(),
                    vol.Required(CONF_MODE, default=number.get("mode") or "box"): (
                        SelectSelector(
                            SelectSelectorConfig(
                                options=["box", "slider"],
                                translation_key="number_mode",
                                mode=SelectSelectorMode.LIST,
                            )
                        )
                    ),
                    optional(CONF_DEFAULT, default): BOX,
                }
            )
        if kind == TYPE_SELECT:
            options = (values.get(TYPE_SELECT) or {}).get("options", [])
            return vol.Schema(
                {
                    vol.Required(CONF_OPTIONS, default=list(options)): SelectSelector(
                        SelectSelectorConfig(
                            options=list(options), multiple=True, custom_value=True
                        )
                    ),
                    optional(CONF_DEFAULT, default): TextSelector(),
                }
            )
        if kind == TYPE_TEXT:
            text = values.get(TYPE_TEXT) or {}
            return vol.Schema(
                {
                    optional(CONF_MIN, text.get("min")): BOX,
                    optional(CONF_MAX, text.get("max")): BOX,
                    optional(CONF_PATTERN, text.get("pattern")): TextSelector(),
                    optional(CONF_DEFAULT, default): TextSelector(),
                }
            )
        if kind == TYPE_BOOL:
            return vol.Schema(
                {vol.Required(CONF_DEFAULT, default=bool(default)): BooleanSelector()}
            )
        return vol.Schema({optional(CONF_DEFAULT, default): value_selector(field)})

    # Return the stored form of a field from its draft and its details
    def _apply_details(self, kind: str, details: Mapping[str, Any]) -> dict[str, Any]:
        data = dict(self._draft)
        data[CONF_DEFAULT] = details.get(CONF_DEFAULT)
        if data[CONF_DEFAULT] == "":
            data[CONF_DEFAULT] = None
        if kind == TYPE_NUMBER:
            data[TYPE_NUMBER] = {
                "min": _optional_number(details.get(CONF_MIN)),
                "max": _optional_number(details.get(CONF_MAX)),
                "step": _optional_number(details.get(CONF_STEP)),
                "unit": details.get(CONF_UNIT) or None,
                "mode": details.get(CONF_MODE, "box"),
            }
            data[CONF_DEFAULT] = _optional_number(data[CONF_DEFAULT])
        elif kind == TYPE_SELECT:
            options = [str(item).strip() for item in details.get(CONF_OPTIONS, [])]
            data[TYPE_SELECT] = {"options": [item for item in options if item]}
        elif kind == TYPE_TEXT:
            minimum = _optional_number(details.get(CONF_MIN))
            maximum = _optional_number(details.get(CONF_MAX))
            data[TYPE_TEXT] = {
                "min": None if minimum is None else int(minimum),
                "max": None if maximum is None else int(maximum),
                "pattern": details.get(CONF_PATTERN) or None,
            }
        return data

    # Ask the details of the field type, then save the field
    async def _async_step_details(
        self, kind: str, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        values = self._draft
        if user_input is not None:
            data = self._apply_details(kind, user_input)
            field = FieldDef.from_dict(data)
            others = [item for item in self._fields if item.key != self._editing]
            try:
                validate_schema([*others, field])
            except SchemaError as err:
                errors["base"] = err.code
                values = data
            else:
                is_new = self._editing is None
                if is_new:
                    self._fields.append(field)
                else:
                    self._fields = [
                        field if item.key == self._editing else item
                        for item in self._fields
                    ]
                self._editing = None
                return await self._async_field_saved(field, is_new)
        return self.async_show_form(
            step_id=f"field_{kind}",
            data_schema=self._details_schema(kind, values),
            errors=errors,
            description_placeholders={"label": values[CONF_LABEL]},
        )

    async def async_step_field_time(self, user_input: dict[str, Any] | None = None):
        """Ask the default of a time field."""
        return await self._async_step_details(TYPE_TIME, user_input)

    async def async_step_field_date(self, user_input: dict[str, Any] | None = None):
        """Ask the default of a date field."""
        return await self._async_step_details(TYPE_DATE, user_input)

    async def async_step_field_bool(self, user_input: dict[str, Any] | None = None):
        """Ask the default of a boolean field."""
        return await self._async_step_details(TYPE_BOOL, user_input)

    async def async_step_field_number(self, user_input: dict[str, Any] | None = None):
        """Ask the limits and the default of a number field."""
        return await self._async_step_details(TYPE_NUMBER, user_input)

    async def async_step_field_select(self, user_input: dict[str, Any] | None = None):
        """Ask the options and the default of a select field."""
        return await self._async_step_details(TYPE_SELECT, user_input)

    async def async_step_field_text(self, user_input: dict[str, Any] | None = None):
        """Ask the limits and the default of a text field."""
        return await self._async_step_details(TYPE_TEXT, user_input)


class TabulaConfigFlow(SchemaEditor, ConfigFlow, domain=DOMAIN):
    """Create a dataset with its fields."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with no fields."""
        self._name = ""
        self._fields = []
        self._draft = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the flow that edits the fields."""
        return TabulaOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the flow that adds records."""
        return {SUBENTRY_TYPE: RecordFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the name of the dataset."""
        if user_input is not None:
            self._name = user_input[CONF_NAME].strip()
            self._async_abort_entries_match({CONF_NAME: self._name})
            return await self.async_step_menu()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_NAME): TextSelector()}),
        )

    async def async_step_menu(self, user_input: Any = None) -> ConfigFlowResult:
        """Show what can be done next."""
        options = ["add_field"]
        if self._fields:
            options += ["choose_field", "remove_field", "finish"]
        return self.async_show_menu(
            step_id="menu",
            menu_options=options,
            description_placeholders={
                "name": self._name,
                "fields": self._fields_text(),
            },
        )

    async def async_step_finish(self, user_input: Any = None) -> ConfigFlowResult:
        """Create the dataset."""
        return self.async_create_entry(
            title=self._name,
            data={CONF_NAME: self._name},
            options={CONF_FIELDS: [field.as_dict() for field in self._fields]},
        )


class TabulaOptionsFlow(SchemaEditor, OptionsFlow):
    """Edit the fields and the settings of a dataset."""

    _confirm_removal = True

    def __init__(self) -> None:
        """Start from the current fields."""
        self._fields = []
        self._draft = {}
        self._settings: dict[str, bool] = {}
        self._fill: dict[str, Any] = {}
        self._fill_field: FieldDef | None = None
        self._loaded = False

    # Read the current options once
    def _load(self) -> None:
        if not self._loaded:
            options = self.config_entry.options
            self._fields = parse_fields(options.get(CONF_FIELDS, []))
            self._settings = {
                CONF_NO_HISTORY: bool(options.get(CONF_NO_HISTORY, False)),
                CONF_ADMIN_ONLY: bool(options.get(CONF_ADMIN_ONLY, False)),
            }
            self._loaded = True

    # Tell whether the dataset has records
    def _has_records(self) -> bool:
        return any(
            subentry.subentry_type == SUBENTRY_TYPE
            for subentry in self.config_entry.subentries.values()
        )

    async def async_step_init(self, user_input: Any = None) -> ConfigFlowResult:
        """Start from the menu."""
        self._load()
        return await self.async_step_menu()

    async def async_step_menu(self, user_input: Any = None) -> ConfigFlowResult:
        """Show what can be done next."""
        options = ["add_field"]
        if self._fields:
            options += ["choose_field", "remove_field"]
        options += ["settings", "save"]
        return self.async_show_menu(
            step_id="menu",
            menu_options=options,
            description_placeholders={
                "name": self.config_entry.title,
                "fields": self._fields_text(),
            },
        )

    async def _async_field_saved(
        self, field: FieldDef, is_new: bool
    ) -> ConfigFlowResult:
        """Ask a value for the existing records when a new field needs one."""
        if is_new and field.required and field.default is None and self._has_records():
            self._fill_field = field
            return await self.async_step_fill_value()
        return await self.async_step_menu()

    async def async_step_fill_value(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the value of a new required field for the existing records."""
        field = self._fill_field
        assert field is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                self._fill[field.key] = coerce_value(field, user_input.get(field.label))
            except FieldValueError as err:
                errors[field.label] = err.code
            else:
                self._fill_field = None
                return await self.async_step_menu()
        return self.async_show_form(
            step_id="fill_value",
            data_schema=vol.Schema({vol.Required(field.label): value_selector(field)}),
            errors=errors,
            description_placeholders={"label": field.label},
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the settings of the dataset."""
        if user_input is not None:
            self._settings = {key: bool(user_input[key]) for key in self._settings}
            return await self.async_step_menu()
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(
                {
                    vol.Required(key, default=value): BooleanSelector()
                    for key, value in self._settings.items()
                }
            ),
        )

    async def async_step_save(self, user_input: Any = None) -> ConfigFlowResult:
        """Save, after a warning when the record entities change platform."""
        old = primary_field(
            parse_fields(self.config_entry.options.get(CONF_FIELDS, []))
        )
        new = primary_field(self._fields)
        if (old.platform if old else None) != (new.platform if new else None):
            if self._has_records():
                return await self.async_step_confirm_primary()
        return self._save()

    async def async_step_confirm_primary(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Warn that the entity IDs of the records will change."""
        if user_input is not None:
            return self._save()
        return self.async_show_form(
            step_id="confirm_primary", data_schema=vol.Schema({})
        )

    # Save the options; the dataset reloads
    def _save(self) -> ConfigFlowResult:
        if self._fill:
            self.hass.data.setdefault(DATA_FILL, {})[
                self.config_entry.entry_id
            ] = self._fill
        return self.async_create_entry(
            data={
                **self.config_entry.options,
                **self._settings,
                CONF_FIELDS: [field.as_dict() for field in self._fields],
            }
        )


class RecordFlow(ConfigSubentryFlow):
    """Add or change a record."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ask the name and the values of a new record."""
        entry = self._get_entry()
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        runtime = entry.runtime_data
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            try:
                if not name:
                    raise ValuesError({CONF_NAME: "required"})
                unique_id = runtime.async_stash(form_values(runtime.fields, user_input))
            except ValuesError as err:
                errors = form_errors(runtime.fields, err.errors)
            else:
                return self.async_create_entry(title=name, data={}, unique_id=unique_id)
        schema = record_schema(runtime.fields, None)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
            description_placeholders={"dataset": entry.title},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change the name and the values of a record."""
        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        runtime = entry.runtime_data
        record_id = subentry.subentry_id
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            try:
                if not name:
                    raise ValuesError({CONF_NAME: "required"})
                runtime.async_set_values(
                    record_id, form_values(runtime.fields, user_input)
                )
            except ValuesError as err:
                errors = form_errors(runtime.fields, err.errors)
            else:
                return self.async_update_and_abort(entry, subentry, title=name)
        schema = record_schema(runtime.fields, runtime.values(record_id))
        suggested = user_input or {CONF_NAME: subentry.title}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
            description_placeholders={"dataset": entry.title},
        )
