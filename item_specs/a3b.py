"""A3b sleep evidence definitions; Python uses the shared V2.5 OR/AND rules."""
from mini_a3b import A3B_QUESTION

ITEM_IDS = ("A3b_CURRENT", "A3b_PAST")
SLEEP_OPTIONS = {
    "difficulty_falling_asleep": "Trouble falling asleep when intending and having an opportunity to sleep.",
    "middle_night_waking": "Troublesome waking in the middle of the intended sleep period.",
    "early_morning_waking": "Waking earlier than intended as a sleep difficulty.",
    "excessive_sleep": "Sleeping excessively relative to the person's usual/appropriate sleep, not simply a chosen schedule.",
}
CORE_PROMPT = """
Assess only the selected A3b episode using the supplied question, participant conversation and strict schema. Return the evidence object only. Never output a final item code. Python combines the sleep alternatives with OR and requires nearly_every_night and episode_anchor with AND, within the same pattern.
The four alternatives are independent: difficulty falling asleep, troublesome middle-of-night waking, unwanted early waking, or excessive sleep. Either insomnia or excessive sleep can qualify. Preserved sleep onset does not rule out night/early waking or excessive sleep. An unmentioned alternative remains UNKNOWN. A denial of all sleep trouble/sleeping excessively can establish NOT_MET for all four. One qualifying alternative is enough even if the others are absent or unknown. Do not invent a requirement that all four occur.
Distinguish an actual sleep difficulty from choosing to stay up, intentionally rising early, having too little opportunity to sleep because of work/caregiving, or deliberately taking a long lie-in. Such circumstances alone do not establish sleep trouble or excessive sleep. Brief normal awakenings followed by easy return to normal/restful sleep are not automatically a sleep disturbance. Long hours alone, a stable lifelong sleep schedule, feeling tired, low energy, time in bed while awake, or resting without sleeping do not automatically establish excessive sleep. Do not demand a new onset for an explicitly established sleep difficulty merely because it began before the depressive episode. A stated stressor, medication or medical cause is not an additional automatic exclusion at this symptom item.
Frequency is separate from symptom meaning and episode timing. The requirement is nearly every night across the selected two-week period. Do not import A1 most-of-day, A2 most-of-time, or A3a weight rules. Do not invent a required number of hours, minutes to fall asleep, awakenings, or nights per week. Explicit occasional trouble, one or two nights with otherwise normal sleep, or a problem confined to the last two nights of an otherwise normal two-week window does not meet nearly every night across that episode. A few normal nights do not automatically rule out a clearly described nearly-every-night pattern. If numerical frequency is ambiguous relative to 'nearly every night', leave UNKNOWN and clarify instead of adding a hidden cutoff.
Different sleep symptoms can alternate within the same episode if the participant explicitly reports an overall qualifying sleep disturbance nearly every night; the identical symptom need not occur every night. Do not add occasional problems from separate periods or transfer the frequency of a different symptom/account to the sleep experience. Do not stitch symptom evidence and frequency from different episodes.
A3b_CURRENT concerns the selected current past two weeks. A3b_PAST concerns the selected most symptomatic past two-week episode. Preserve the selected context even if only another episode is described: include a selected-episode pattern with UNKNOWN for missing facts. Another historical episode alone establishes neither current presence nor current absence; normal sleep now does not cancel a qualifying selected past episode. An episode_anchor MET means the sleep experience being described belongs to the selected episode, including an explicit normal-sleep account. Symptom absence, poor recall or contradictory symptom assertions do not themselves erase an explicitly known episode anchor. same_pattern is descriptive only, never an extra scoring gate.
Respect clarification: retain the original answer and completed replies. An uncertain earlier statement explicitly clarified later is not an unresolved contradiction. If two incompatible assertions about the same account remain unreconciled, use CONFLICTING with two distinct verbatim participant quotes.
For every part use MET, NOT_MET, UNKNOWN or CONFLICTING. MET and NOT_MET require one or two exact participant quotes supporting that part. Unmentioned/missing information is UNKNOWN, not NOT_MET. UNKNOWN may have no quotes or a quote showing uncertainty. CONFLICTING needs two distinct participant quotes showing the actual conflict. Quotes must be exact substrings of participant replies, never the interviewer question, reference labels or this prompt. Keep context/reason concise. coverage_complete means the relevant selected episode account is represented, not that every criterion is known. Return one to six patterns, at least one even for poor recall. All required criteria must relate to the same pattern; do not create isolated records that lose the link between symptom, frequency and episode.
""".strip()
PLANNING_PROMPT = """
For A3b, clarify actual sleep experiences, their nearly-every-night frequency, or their selected-episode timing. Ask one short neutral question, usually one missing requirement and at most two closely related ones. Avoid repeating a resolved denial or demanding evidence for all four sleep alternatives. Do not suggest the expected answer, a final code, a numerical cutoff, or a required number of sleep hours/minutes. Distinguish unwanted trouble sleeping from choosing a short sleep schedule, and excessive sleep from resting/time in bed. If recall is limited, offer one gentle usual-bedtime/waking cue and ask what, if anything, was different. After a cue fails, adapt the next question rather than repeating the same memory question. Do not ask only whether they can remember, agree with a code, prefer UNCLEAR or want to continue. Keep current/past context explicit; do not ask about lifetime sleep while assessing the selected episode. When handling a contradiction, ask which account fits that same episode, using the provided conflicting evidence accurately.
""".strip()


def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A3b requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A3b_" + episode, "question": intro + " " + A3B_QUESTION, "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode.",
        "combination_rule": "ALL_REQUIRED_IN_SAME_PATTERN; sleep_disturbance is ANY_OF the four alternatives",
        "option_field": "symptom_options", "option_group": "sleep_disturbance", "option_definitions": dict(SLEEP_OPTIONS),
        "criteria": [
            {"id": "sleep_disturbance", "requirement": "At least one sleep difficulty or excessive sleep alternative is established.", "guidance": "Python OR; one denied alternative does not rule out another."},
            {"id": "nearly_every_night", "requirement": "The sleep disturbance occurred nearly every night across the selected two-week period.", "guidance": "Keep frequency linked to this same sleep account; no invented numeric thresholds."},
            {"id": "episode_anchor", "requirement": "The described sleep experience belongs to the selected current or most symptomatic past episode.", "guidance": "Time location is separate from symptom presence: an explicitly normal-sleep account can have a known episode anchor. Do not borrow from another episode."},
        ],
    }


def make_prompt(episode):
    return CORE_PROMPT + "\n\nSelected episode: " + episode + ". Assess only this selected episode with any completed clarification replies."
