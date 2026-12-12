"""Module constants."""

from homeassistant.const import Platform

DOMAIN = "tabula"

SUBENTRY_TYPE = "record"
STORAGE_VERSION = 1

CONF_FIELDS = "fields"
CONF_NO_HISTORY = "no_history"
CONF_ADMIN_ONLY = "admin_only"

TYPE_TIME = "time"
TYPE_NUMBER = "number"
TYPE_BOOL = "bool"
TYPE_TEXT = "text"
TYPE_SELECT = "select"
TYPE_DATE = "date"
FIELD_TYPES = [TYPE_TIME, TYPE_NUMBER, TYPE_BOOL, TYPE_TEXT, TYPE_SELECT, TYPE_DATE]

# Platform of the entities that show a field of each type
FIELD_PLATFORMS = {
    TYPE_TIME: Platform.TIME,
    TYPE_NUMBER: Platform.NUMBER,
    TYPE_BOOL: Platform.SWITCH,
    TYPE_TEXT: Platform.TEXT,
    TYPE_SELECT: Platform.SELECT,
    TYPE_DATE: Platform.DATE,
}

# Sent with the entry ID when a dataset finishes its setup or unloads
SIGNAL_RUNTIME = f"{DOMAIN}_runtime"

CARD_FILENAME = "tabula-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILENAME}"

# Values chosen in the options flow for a new required field, by entry ID
DATA_FILL = f"{DOMAIN}_fill"
