"""A4 criteria and prompts for the existing shared V2.5 engine."""
from mini_a4 import A4_QUESTION

ITEM_IDS = ("A4_CURRENT", "A4_PAST")
IMPACT_OPTIONS = {
    "significant_distress": "Significant distress experienced by the participant.",
    "functioning_problems": "Problems at home, work, school, socially, in relationships, or in another important area of functioning.",
}
CLASSIFICATION_PROMPT = """
Extract evidence only for the selected A4 item. Do not output a final code; Python derives it. A4 requires significant distress OR problems in at least one important area, caused by the selected symptoms, AND a change from the participant's previous functioning, in the selected episode. Denying one impact alternative does not cancel the other. Do not require both, problems in every domain, or job loss, hospitalization, inability to complete tasks, observer confirmation, or a numerical severity threshold.
Significant distress concerns the participant's substantial suffering. Explicitly only mild annoyance with no significant distress supports NOT_MET; an unqualified statement that something was upsetting or bothersome may need clarification. Functioning problems can concern any listed important domain, even if other areas remain intact or work is completed with substantial difficulty. Merely having symptoms or being told by others that one has a problem does not alone establish distress or functioning problems. If both alternatives are explicitly denied, the impact group is NOT_MET.
symptom_link concerns whether the qualifying distress/problems were caused by these symptoms, rather than an unrelated event or another person's symptoms. Clear contextual references such as 'these symptoms' or 'that made it hard' can establish the link; do not demand a diagnosis, the word depression, or formal proof. Distress solely about an unrelated event must not be combined with a separate report of symptom-related change to invent a qualifying linked impact. If causation is unknown, use UNKNOWN.
change_from_previous_functioning is a comparison with the participant's own previous functioning, not other people or a population norm. A clearly reported deterioration or other relevant change can meet it. Significant distress does not require visible role failure, but the separate change requirement still needs evidence. Explicitly unchanged functioning supports NOT_MET; longstanding difficulty alone does not establish either change or no change, so leave missing comparisons UNKNOWN. Do not add an almost-every-day, most-of-day, symptom-count, or specific duration requirement to A4.
CURRENT concerns the selected past two weeks; PAST concerns the selected worst past two-week depressive/uninterested episode. Represent the selected account even if only another episode is described, leaving missing facts UNKNOWN. Do not combine different episodes, causes, or patterns. Recovery now does not cancel impact/change in a selected past episode. Episode_anchor identifies which episode is described independently of impact or recall. same_pattern is descriptive, not an additional gate.
Retain the initial answer and completed clarification replies. Explicit later corrections can resolve uncertainty or contradictions. Use CONFLICTING only for incompatible assertions about the same account that remain unreconciled, supported by two distinct exact participant quotes.
Use MET, NOT_MET, UNKNOWN, or CONFLICTING for each part. MET and NOT_MET need one or two exact participant quotes supporting that part. Missing facts are UNKNOWN, not NOT_MET. UNKNOWN may have no quotes or an uncertainty quote. Quotes must be exact substrings of participant replies, never interviewer text or reference labels. coverage_complete means the relevant selected account is represented, not that all criteria are known. Return one to six linked patterns, at least one even for poor recall. Keep reason/context concise. Preserve shared whole-item bare yes/no handling.
""".strip()
PLANNING_PROMPT = """
For A4, ask one short neutral question about a necessary unresolved requirement: significant distress or problems in an important area, their connection to the selected symptoms, change from previous functioning, or the selected episode. At most combine two closely related requirements. Do not require both impact alternatives or problems in every domain, repeat established facts/denials, add frequency, symptom counts, diagnosis, job loss, or numerical severity thresholds, or ask for a final code. Compare functioning with the participant's own previous functioning. Clarify whether vague upset was significant or affected an important area, or whether the impact was due to these symptoms rather than an unrelated event. Keep CURRENT or selected PAST explicit. For poor recall offer one gentle everyday-situation cue, then adapt if it fails; do not ask only whether they remember, agree with a code, prefer UNCLEAR, or want to continue. For contradictions accurately use the supplied conflicting evidence and ask which account fits that same episode. A4 supplies one item code, not a diagnosis, symptom-count decision, or permission to advance the interview.
""".strip()


def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A4 requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A4_" + episode, "question": intro + " " + A4_QUESTION, "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode.",
        "combination_rule": "ALL_REQUIRED_IN_SAME_PATTERN; distress_or_problems is ANY_OF the two impact alternatives",
        "option_field": "symptom_options", "option_group": "distress_or_problems",
        "option_definitions": dict(IMPACT_OPTIONS),
        "criteria": [
            {"id": "distress_or_problems", "requirement": "Significant distress OR problems in at least one important area of functioning.", "guidance": "Python OR; either impact alternative can qualify independently."},
            {"id": "symptom_link", "requirement": "The qualifying distress/problems were caused by these symptoms.", "guidance": "Keep impact and cause linked; an unrelated event's impact does not qualify."},
            {"id": "change_from_previous_functioning", "requirement": "The symptoms and associated difficulties represent a change from the participant's previous functioning.", "guidance": "Use the participant's own prior functioning; absence of a comparison is UNKNOWN."},
            {"id": "episode_anchor", "requirement": "The account belongs to the selected current or worst past two-week depressive/uninterested episode.", "guidance": "Time location is distinct from impact or absence. Do not borrow another episode."},
        ],
    }
