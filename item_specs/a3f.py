"""A3f criteria and prompts for the existing shared V2.5 engine."""
from mini_a3f import A3F_QUESTION

ITEM_IDS = ("A3f_CURRENT", "A3f_PAST")
COGNITIVE_OPTIONS = {
    "concentration_difficulty": "Difficulty concentrating.",
    "thinking_difficulty": "Difficulty thinking.",
    "decision_difficulty": "Difficulty making decisions.",
}
CLASSIFICATION_PROMPT = """
Extract evidence only for the selected A3f item. Do not output a final code; Python derives it. The alternatives are difficulty concentrating OR difficulty thinking OR difficulty making decisions. Denying one does not cancel another. Any one must be linked to almost-every-day frequency in the selected two-week episode.
Concentration concerns the participant's difficulty attending to or staying focused on an activity. Thinking concerns difficulty carrying out or organizing their thoughts, not merely having thoughts about a difficult topic. Difficulty deciding concerns their difficulty making decisions. Completing work, making a correct decision, or appearing capable does not negate explicitly reported difficulty. Choosing to delay a decision without difficulty, an external lack of information, or someone else's problems does not alone establish a symptom. Vague fogginess, busyness, distraction, or forgetfulness without a clear account of concentrating, thinking, or deciding may need clarification. Explicit denial is NOT_MET; ambiguity or missing facts is UNKNOWN. Do not add new onset, deterioration from usual, attribution to depression, impairment, observer confirmation, or failure to complete tasks as requirements absent from this question.
Almost_every_day concerns frequency across days, not hours within a day. No most-of-the-day requirement or numerical cutoff is added. Explicitly only one or two isolated days supports NOT_MET; uncertain or vague frequency is UNKNOWN. Link frequency to the same concentration, thinking, or decision difficulty, not another symptom. Do not combine a rare difficulty with another account's almost-daily frequency.
CURRENT concerns the selected past two weeks; PAST concerns the selected worst past two-week depressive/uninterested episode. Represent the selected account even if only another episode is described, leaving missing facts UNKNOWN. Do not combine different episodes or patterns. Normal concentration, thinking, or decision-making now does not cancel a qualifying selected past episode. Episode_anchor identifies which episode is described independently of symptom presence or recall. same_pattern is descriptive, not an additional gate.
Retain the initial answer and completed clarification replies. Explicit later corrections can resolve uncertainty or contradictions. Use CONFLICTING only for incompatible assertions about the same account that remain unreconciled, supported by two distinct exact participant quotes.
Use MET, NOT_MET, UNKNOWN, or CONFLICTING for each part. MET and NOT_MET need one or two exact participant quotes supporting that part. Missing facts are UNKNOWN, not NOT_MET. UNKNOWN may have no quotes or an uncertainty quote. Quotes must be exact substrings of participant replies, never interviewer text or reference labels. coverage_complete means the relevant selected account is represented, not that all criteria are known. Return one to six linked patterns, at least one even for poor recall. Keep reason/context concise. Preserve shared whole-item bare yes/no handling.
""".strip()
PLANNING_PROMPT = """
For A3f, ask one short neutral question about a necessary unresolved requirement: difficulty concentrating, thinking, or making decisions; almost-every-day frequency; or the selected two-week episode. At most combine two closely related requirements. Do not demand all three alternatives, repeat an established denial, add new onset or deterioration, require task failure or impairment, add most-of-the-day duration or numerical cutoffs, or ask for a final code. Clarify actual difficulty when fogginess, busyness, distraction, forgetfulness, deliberate postponement, thinking about a difficult topic, or missing information is ambiguous. Keep CURRENT or selected PAST explicit. For poor recall offer one gentle everyday-situation cue, then adapt if it fails; do not ask only whether they remember, agree with a code, prefer UNCLEAR, or want to continue. For contradictions accurately use the supplied conflicting evidence and ask which account fits that same episode. Successful work or a correct decision does not negate clearly reported difficulty.
""".strip()


def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A3f requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A3f_" + episode, "question": intro + " " + A3F_QUESTION, "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode.",
        "combination_rule": "ALL_REQUIRED_IN_SAME_PATTERN; cognitive_difficulty is ANY_OF the three alternatives",
        "option_field": "symptom_options", "option_group": "cognitive_difficulty",
        "option_definitions": dict(COGNITIVE_OPTIONS),
        "criteria": [
            {"id": "cognitive_difficulty", "requirement": "Difficulty concentrating OR thinking OR making decisions.", "guidance": "Python OR; any one alternative can qualify independently."},
            {"id": "almost_every_day", "requirement": "The concentration/thinking/decision difficulty occurred almost every day across the selected two-week period.", "guidance": "Link frequency to this difficulty; no most-of-day or numerical threshold."},
            {"id": "episode_anchor", "requirement": "The account belongs to the selected current or worst past two-week depressive/uninterested episode.", "guidance": "Time location is distinct from presence or absence. Do not borrow another episode."},
        ],
    }
