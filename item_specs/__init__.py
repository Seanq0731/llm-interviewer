"""Question definitions selected in Python; only the selected item is sent."""

from copy import deepcopy
from importlib import import_module


SUPPORTED_ITEMS = ("A1a", "A1b", "A2a", "A2b", "A3a_CURRENT", "A3a_PAST", "A3b_CURRENT", "A3b_PAST", "A3c_CURRENT", "A3c_PAST", "A3d_CURRENT", "A3d_PAST", "A3e_CURRENT", "A3e_PAST", "A3f_CURRENT", "A3f_PAST", "A4_CURRENT", "A4_PAST", "A5", "A5_HISTORY", "A3g_CURRENT", "A3g_PAST")
_MODULES = {"A1a": ".a1a", "A1b": ".a1b", "A2a": ".a2a", "A2b": ".a2b", "A3a_CURRENT": ".a3a_current", "A3a_PAST": ".a3a_past", "A3b_CURRENT": ".a3b_current", "A3b_PAST": ".a3b_past", "A3c_CURRENT": ".a3c_current", "A3c_PAST": ".a3c_past", "A3d_CURRENT": ".a3d_current", "A3d_PAST": ".a3d_past", "A3e_CURRENT": ".a3e_current", "A3e_PAST": ".a3e_past", "A3f_CURRENT": ".a3f_current", "A3f_PAST": ".a3f_past", "A4_CURRENT": ".a4_current", "A4_PAST": ".a4_past", "A5": ".a5", "A5_HISTORY": ".a5_history", "A3g_CURRENT": ".a3g_current", "A3g_PAST": ".a3g_past"}


def _module(item_id):
    if item_id not in _MODULES:
        raise KeyError("No definition for item: " + str(item_id))
    return import_module(_MODULES[item_id], __name__)


def get_item_criteria(item_id):
    """Return an independent copy of one selected question's metadata."""
    return deepcopy(_module(item_id).ITEM_SPEC)


def get_classification_prompt(item_id):
    """Return the selected item's complete instructions, never both prompts."""
    return _module(item_id).CLASSIFICATION_PROMPT

def get_option_field(item_id):
    """Keep A1's serialized shape; A2 uses a symptom-specific field."""
    return get_item_criteria(item_id).get("option_field", "mood_options")


def get_option_group(item_id):
    return get_item_criteria(item_id).get("option_group", "mood")


def get_option_definitions(item_id):
    from .common import MOOD_OPTIONS
    return get_item_criteria(item_id).get("option_definitions", deepcopy(MOOD_OPTIONS))
