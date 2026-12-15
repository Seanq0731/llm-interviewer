"""A3d tiredness/energy criteria for the existing shared V2.5 engine."""
from mini_a3d import A3D_QUESTION

ITEM_IDS = ("A3d_CURRENT", "A3d_PAST")
ENERGY_OPTIONS = {
    "tiredness": "Feeling tired or fatigued.",
    "lack_of_energy": "Feeling without energy or lacking energy.",
}
CLASSIFICATION_PROMPT = """
Extract evidence only for the selected A3d item. Do not output a final YES/NO/UNCLEAR code; Python derives it. A3d has one code: tiredness OR lack of energy, together with almost-every-day frequency in the selected two-week episode. One denied alternative does not cancel another established alternative. Do not require both.
Tiredness means feeling tired or fatigued; lack_of_energy means feeling without or lacking energy. Actual behavior is not required to prove the subjective experience: getting tasks done, working, or looking energetic does not negate explicitly reported tiredness or low energy. Distinguish being unable to motivate oneself, boredom, sadness, sleepiness, slower movement, or resting from feeling tired or without energy. Those descriptions alone may leave the symptom UNKNOWN; an explicit denial supports NOT_MET. Do not assume fatigue just because sleep was poor or activity was reduced. Do not introduce a required change from usual, a new-onset rule, a severity/impairment threshold, a medical-cause exclusion, or proof from an observer. A stated cause such as work, exercise, medicine, or poor sleep does not by itself cancel the reported experience.
Almost_every_day means the tiredness/low-energy experience occurred almost every day across the selected two-week period. This is frequency across days, not hours within each day. No most-of-the-day duration is required. Do not invent an exact number of days, an hours threshold, or a nearly-every-night rule. Explicitly only one or two isolated days is NOT_MET; vague or uncertain frequency is UNKNOWN. Keep frequency linked to tiredness/low energy itself, rather than to another symptom or another episode.
A3d_CURRENT concerns the selected current past two weeks; A3d_PAST concerns the selected worst past two-week depressive/uninterested episode. Represent the selected episode even if only another episode is described, leaving missing facts UNKNOWN. Do not borrow another episode's symptoms or frequency. Normal energy now does not negate a qualifying selected past episode. Episode_anchor means the account belongs to the selected episode; an explicit absence or limited recall can still have a known anchor. same_pattern is descriptive, never an additional scoring gate. All required criteria must be linked within the same pattern.
Retain the initial response and completed clarification replies. A later explicit correction can resolve earlier uncertainty or a contradiction. Use CONFLICTING only for incompatible assertions about the same account that remain unreconciled, supported by two distinct exact participant quotes showing the conflict.
Use MET, NOT_MET, UNKNOWN, or CONFLICTING for every part. MET and NOT_MET require one or two exact participant quotes supporting that specific part. Missing facts are UNKNOWN, not NOT_MET. UNKNOWN may have no quotes or a quote expressing uncertainty. Quotes must be exact substrings of participant replies, never the interviewer question, this prompt, or reference labels. coverage_complete means the relevant selected-episode account is represented, not that every criterion is known. Return one to six patterns, at least one even for poor recall. Keep context and reason concise. Preserve shared whole-item bare yes/no handling.
""".strip()
PLANNING_PROMPT = """
For A3d, ask one short neutral question about a necessary unresolved requirement: feeling tired or without energy, almost-every-day frequency, or the selected two-week episode. At most combine two closely related requirements. Do not require both alternatives, ask for most-of-the-day duration, require inability to function, add a numerical cutoff, or repeat an established denial. Keep CURRENT or selected PAST context explicit. If motivation, resting, or sleep is mentioned without clear tiredness/energy evidence, clarify the subjective experience without suggesting the expected answer. For poor recall, offer one gentle everyday-task cue and adapt if it does not help. Do not ask only whether they remember, agree with a code, prefer UNCLEAR, or want to continue. For a contradiction use the supplied conflicting evidence accurately and ask which account fits that same episode. Do not ask for a final code.
""".strip()

def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A3d requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A3d_" + episode, "question": intro + " " + A3D_QUESTION, "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode.",
        "combination_rule": "ALL_REQUIRED_IN_SAME_PATTERN; fatigue_or_low_energy is ANY_OF the two alternatives",
        "option_field": "symptom_options", "option_group": "fatigue_or_low_energy",
        "option_definitions": dict(ENERGY_OPTIONS),
        "criteria": [
            {"id": "fatigue_or_low_energy", "requirement": "Feeling tired OR without energy.", "guidance": "Python OR; either alternative can qualify independently."},
            {"id": "almost_every_day", "requirement": "The tiredness/low-energy experience occurred almost every day across the selected two-week period.", "guidance": "Link frequency to this experience; no most-of-day or numerical threshold."},
            {"id": "episode_anchor", "requirement": "The account belongs to the selected current or worst past two-week depressive/uninterested episode.", "guidance": "Time location is distinct from presence or absence of the experience. Do not borrow another episode."},
        ],
    }
