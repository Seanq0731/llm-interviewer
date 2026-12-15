"""A3c psychomotor evidence; scoring remains in the shared V2.5 Python rules."""
from mini_a3c import A3C_QUESTION

ITEM_IDS = ("A3c_CURRENT", "A3c_PAST")
PSYCHOMOTOR_OPTIONS = {
    "slowing": "Talking or moving more slowly than normal.",
    "restlessness": "Actual fidgeting, restless movement, or trouble sitting still.",
}
CLASSIFICATION_PROMPT = """
Extract evidence only for the selected A3c item. Do not output a final YES/NO/UNCLEAR code; Python derives it. A3c has ONE code: slowing OR restlessness, together with almost-every-day frequency and the selected two-week episode. One denied alternative does not cancel another established alternative. Do not require both.
Slowing concerns actual speech or movement more slowly than normal. Feeling tired, low energy, thinking slowly, talking less, or choosing to move carefully alone does not establish it. Restlessness concerns actual fidgeting, restless movement, or difficulty sitting still; racing thoughts or feeling worried alone does not establish it. Distinguish explicit absence of these behaviors (NOT_MET) from a vague description with insufficient behavioral detail (UNKNOWN). Mere lifelong unchanged habits do not establish a change relative to normal; do not invent a new-onset requirement if a genuine difference from normal is described.
Read the full two-sentence question. 'Did anyone notice this?' is a probe about the same slowing/restlessness account, not a separate code or a separate required observer criterion in this prototype. A concrete participant account can establish a symptom even if nobody noticed or they were alone. Someone noticing sadness or quietness alone does not establish psychomotor change. An observer report specifically describing slower speech/movement or actual restlessness can support that alternative. Do not convert an isolated yes/no to the noticing sentence into evidence for all criteria; interpret the narrative in context. Preserve the shared whole-item bare yes/no handling.
Almost_every_day means the described psychomotor experience occurred almost every day across that selected two-week period. Do not add a most-of-the-day duration requirement, hours threshold, exact number of days, or nearly-every-night rule. Explicitly only one or two isolated days is NOT_MET; vague 'sometimes' or uncertain frequency is UNKNOWN. Keep frequency linked to the particular symptom account; do not borrow almost-every-day anxiety, sadness, fatigue, or a different episode to qualify movement occurring rarely.
A3c_CURRENT concerns the selected current past two weeks. A3c_PAST concerns the selected worst past two-week depressive/uninterested episode. Evidence only from another episode neither proves presence nor absence in the selected episode: represent the selected account with UNKNOWN where missing. Normal movement now does not cancel a qualifying selected past episode. Episode_anchor identifies which episode the account describes; an explicit absence, limited recall, or contradictory symptom account can still have an established anchor. same_pattern is descriptive only, never an extra scoring gate. Do not stitch different patterns or episodes together.
Retain the initial response and all completed clarification replies. A later explicit correction or clarification can resolve earlier uncertainty. Use CONFLICTING only for incompatible assertions about the same account that remain unreconciled, with two distinct exact participant quotes showing the conflict.
Use MET, NOT_MET, UNKNOWN, or CONFLICTING for each part. MET and NOT_MET need one or two exact participant quotes supporting that specific part. Missing information is UNKNOWN, never NOT_MET. UNKNOWN may have no quotes or a quote expressing uncertainty. All quotes must be exact substrings of participant replies, never interviewer text, labels, or this prompt. Keep reason/context concise. coverage_complete means the relevant selected-episode account is represented, not that every criterion is known. Return one to six patterns, including at least one for poor recall. Preserve links among the alternative, frequency, and episode within the same pattern.
""".strip()
PLANNING_PROMPT = """
For A3c, clarify actual slower speech/movement or actual fidgeting/restlessness/trouble sitting still, their almost-every-day frequency, or selected-episode timing. Ask one short neutral question about a necessary unresolved requirement, at most two closely related ones. Do not demand both alternatives, third-party confirmation, most-of-the-day duration, a numerical cutoff, or a final code. Do not repeat an established denial. Distinguish less talking/low energy/subjective worry from actual behavior without suggesting an expected answer. Keep CURRENT or selected PAST two-week context explicit. For poor recall offer one gentle everyday conversation, walking, or sitting cue; if it fails, adapt rather than repeat it. Do not ask only whether they remember, agree with a code, prefer UNCLEAR, or want to continue. For a contradiction, accurately use the supplied conflicting quotes to ask which account fits that same episode. The noticing sentence is a probe, not an extra scoring gate.
""".strip()

def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A3c requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A3c_" + episode, "question": intro + " " + A3C_QUESTION, "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode.",
        "combination_rule": "ALL_REQUIRED_IN_SAME_PATTERN; psychomotor_change is ANY_OF the two alternatives",
        "option_field": "symptom_options", "option_group": "psychomotor_change",
        "option_definitions": dict(PSYCHOMOTOR_OPTIONS),
        "criteria": [
            {"id": "psychomotor_change", "requirement": "Talking or moving more slowly than normal OR actual fidgeting, restlessness, or trouble sitting still.", "guidance": "Python OR; one denied alternative does not cancel the other. Noticing is a probe within this one item."},
            {"id": "almost_every_day", "requirement": "The described psychomotor experience occurred almost every day across the selected two-week period.", "guidance": "Keep frequency linked to the same behavior and episode; no invented duration or numerical cutoff."},
            {"id": "episode_anchor", "requirement": "The described experience belongs to the selected current or worst past two-week depressive/uninterested episode.", "guidance": "Time location is separate from symptom presence. Do not borrow another episode's evidence."},
        ],
    }
