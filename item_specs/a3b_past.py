"""A3b for the selected most symptomatic past episode."""
from .a3b import make_spec, make_prompt
ITEM_SPEC = make_spec("PAST")
CLASSIFICATION_PROMPT = make_prompt("PAST")
