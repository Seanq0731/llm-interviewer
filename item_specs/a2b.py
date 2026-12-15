"""Current loss of interest/enjoyment; MINI 7.0.0 supplied source, A2b."""
from .a2_common import A2_CORE_PROMPT, A2_EVIDENCE_OUTPUT_RULES, make_spec

QUESTION = (
    "In the past two weeks, were you much less interested in most things "
    "or much less able to enjoy the things you used to enjoy, most of the time?"
)
CLASSIFICATION_PROMPT = (
    "Assess the participant's answer to MINI A2b using only the supplied question, criteria and output template.\n\n"
    + A2_CORE_PROMPT
    + "\n\nA2b concerns the past two weeks, including the present. Assess the same symptom pattern across that window. "
      "An ongoing pattern beginning three or four weeks ago can qualify. An episode that ended before the window does not establish a current pattern. "
      "Historical symptoms alone establish neither current presence nor current absence: include a current-window record with UNKNOWN for missing current information. "
      "Do not transfer a past episode's intensity, scope, or persistence into the current window. A pattern confined to the last two days does not establish most-of-time persistence across the past two weeks. "
      "Feeling better than before, a good day today, or a few normal moments does not automatically rule out the recent pattern. Respect an explicit current denial.\n\n"
    + "The current_window requirement locates the described experience in time only. If the answer explicitly describes these past two weeks, it can be MET even when symptoms are denied, brief, or conflicting; assess the symptom alternatives and most_of_time separately. Do not spread a conflict about symptom presence to a known time frame. A historical account with no current information leaves the current window UNKNOWN.\n\n"
    + A2_EVIDENCE_OUTPUT_RULES
)
ITEM_SPEC = make_spec("A2b", QUESTION, current=True)
