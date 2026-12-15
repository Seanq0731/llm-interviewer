"""A3e criteria and prompts for the existing shared V2.5 engine."""
from mini_a3e import A3E_QUESTION

ITEM_IDS = ("A3e_CURRENT", "A3e_PAST")
SELF_APPRAISAL_OPTIONS = {
    "worthlessness": "Feeling worthless or having no value as a person.",
    "guilt": "Feeling guilty.",
}
CLASSIFICATION_PROMPT = """
Extract evidence only for the selected A3e item. Do not output a final code; Python derives it. The alternatives are worthlessness OR guilt. Denying one does not cancel the other. Either must be linked to almost-every-day frequency in the selected two-week episode.
Worthlessness concerns the participant's own feeling of having no personal value. Financial assets having no value or others calling them worthless do not alone establish their own feeling. Guilt concerns feeling guilty; merely acknowledging responsibility, a mistake, legal guilt, or others' blame does not alone establish that feeling. Shame, embarrassment, or regret alone may need clarification. Explicit denial is NOT_MET; ambiguity or missing facts is UNKNOWN. Feeling worthless while intellectually knowing one has value is not an unresolved contradiction. Functioning well or receiving reassurance does not negate the reported feeling. Do not add excessive/inappropriate guilt, absence of a real mistake, new onset, impairment, or observer requirements not stated in this question.
Almost_every_day concerns frequency across days, not hours within a day. No most-of-the-day requirement or numerical cutoff is added. Explicitly only one or two isolated days supports NOT_MET; uncertain or vague frequency is UNKNOWN. Do not borrow another symptom's frequency.
CURRENT concerns the selected past two weeks; PAST concerns the selected worst past two-week depressive/uninterested episode. Represent the selected account even if only another episode is described, leaving missing facts UNKNOWN. Do not combine different episodes or patterns. Normal self-worth or no guilt now does not cancel a qualifying selected past episode. Episode_anchor identifies which episode is described independently of symptom presence or recall. same_pattern is descriptive, not an additional gate.
Retain the initial answer and completed clarification replies. Explicit later corrections can resolve uncertainty or contradictions. Use CONFLICTING only for incompatible assertions about the same account that remain unreconciled, supported by two distinct exact participant quotes.
Use MET, NOT_MET, UNKNOWN, or CONFLICTING for each part. MET and NOT_MET need one or two exact participant quotes supporting that part. Missing facts are UNKNOWN, not NOT_MET. UNKNOWN may have no quotes or an uncertainty quote. Quotes must be exact substrings of participant replies, never interviewer text or reference labels. coverage_complete means the relevant selected account is represented, not that all criteria are known. Return one to six linked patterns, at least one even for poor recall. Keep reason/context concise. Preserve shared whole-item bare yes/no handling.
""".strip()
PLANNING_PROMPT = """
For A3e, ask one short neutral question about a necessary unresolved requirement: feeling worthless or guilty, almost-every-day frequency, or the selected two-week episode. At most combine two closely related requirements. Do not demand both alternatives, repeat an established denial, require excessive guilt or no actual mistake, add most-of-the-day duration or numerical cutoffs, or ask for a final code. Clarify the participant's own feeling when criticism, financial value, responsibility, shame or regret is ambiguous. Keep CURRENT or selected PAST explicit. For poor recall offer one gentle everyday-situation cue, then adapt if it fails; do not ask only whether they remember, agree with a code, prefer UNCLEAR, or want to continue. For contradictions accurately use the supplied conflicting evidence and ask which account fits that same episode. Intellectual recognition of one's value does not negate a clearly reported worthless feeling.
""".strip()

def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A3e requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A3e_" + episode, "question": intro + " " + A3E_QUESTION, "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode.",
        "combination_rule": "ALL_REQUIRED_IN_SAME_PATTERN; worthlessness_or_guilt is ANY_OF the two alternatives",
        "option_field": "symptom_options", "option_group": "worthlessness_or_guilt",
        "option_definitions": dict(SELF_APPRAISAL_OPTIONS),
        "criteria": [
            {"id": "worthlessness_or_guilt", "requirement": "Feeling worthless OR guilty.", "guidance": "Python OR; either alternative can qualify independently."},
            {"id": "almost_every_day", "requirement": "The worthlessness/guilt experience occurred almost every day across the selected two-week period.", "guidance": "Link frequency to this feeling; no most-of-day or numerical threshold."},
            {"id": "episode_anchor", "requirement": "The account belongs to the selected current or worst past two-week depressive/uninterested episode.", "guidance": "Time location is distinct from presence or absence. Do not borrow another episode."},
        ],
    }
