"""Lifetime loss of interest/enjoyment; MINI 7.0.0 supplied source, A2a."""
from .a2_common import A2_CORE_PROMPT, A2_EVIDENCE_OUTPUT_RULES, make_spec

QUESTION = (
    "Were you ever much less interested in most things or much less able "
    "to enjoy the things you used to enjoy most of the time, for two weeks?"
)
CLASSIFICATION_PROMPT = (
    "Assess the participant's answer to MINI A2a using only the supplied question, criteria and output template.\n\n"
    + A2_CORE_PROMPT
    + "\n\nA2a is lifetime: identify a pattern lasting at least two consecutive weeks at any time. "
      "The person need not have that pattern now. Improvement today or a current denial does not cancel a qualifying past pattern. "
      "Separate episodes cannot be added together to reach two weeks. Distinguish the duration of the same symptom pattern from how long another symptom or life event lasted.\n\n"
    + A2_EVIDENCE_OUTPUT_RULES
)
ITEM_SPEC = make_spec("A2a", QUESTION, current=False)
