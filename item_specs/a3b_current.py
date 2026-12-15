"""A3b for the selected current past-two-week episode."""
from .a3b import make_spec, make_prompt
ITEM_SPEC = make_spec("CURRENT")
CLASSIFICATION_PROMPT = make_prompt("CURRENT")
