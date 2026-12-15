"""Compatibility registry for the separate A1a and A1b definitions.

Question-specific data lives in item_specs/a1a.py and item_specs/a1b.py.
Existing imports and metadata values are preserved.
"""

from copy import deepcopy

from item_specs import SUPPORTED_ITEMS, get_item_criteria as _load_item_criteria

CRITERION_STATES = ("MET", "NOT_MET", "UNKNOWN")
ANSWER_CODES = ("YES", "NO", "UNCLEAR")

ITEM_CRITERIA = {
    item_id: _load_item_criteria(item_id)
    for item_id in SUPPORTED_ITEMS
}


def get_item_criteria(item_id):
    """Return an independent copy of the requested item rules."""
    if item_id not in ITEM_CRITERIA:
        raise KeyError("No criteria for item: " + str(item_id))
    return deepcopy(ITEM_CRITERIA[item_id])


def validate_specs():
    """Validate metadata structure, not clinical correctness."""
    for item_id, spec in ITEM_CRITERIA.items():
        if spec["item_id"] != item_id or not spec["question"].strip():
            raise ValueError("Invalid item/question: " + item_id)
        if spec["combination_rule"] != "ALL_REQUIRED":
            raise ValueError("Unsupported combination rule: " + item_id)
        ids = [x["id"] for x in spec["criteria"]]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError("Missing or duplicate criterion ID: " + item_id)
        for criterion in spec["criteria"]:
            if not criterion["requirement"].strip():
                raise ValueError("Missing requirement: " + item_id)
            if not criterion["coding_guidance"].strip():
                raise ValueError("Missing guidance: " + item_id)
    return True
