"""A3a for the selected current episode."""
from .a3a import make_spec, make_prompt
ITEM_SPEC = make_spec("CURRENT")
CLASSIFICATION_PROMPT = make_prompt("CURRENT")
