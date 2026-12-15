"""A3a criteria shared by the CURRENT and selected PAST episode contexts."""
from mini_a3a import A3A_QUESTION

ITEM_IDS = ("A3a_CURRENT", "A3a_PAST")
OPTIONS = {
    "appetite_change": "Appetite increased or decreased from usual; eating quantity alone is not appetite.",
    "weight_change": "Body weight increased or decreased; direction alone does not establish magnitude or intention.",
}
TIMING = {
    "appetite_frequency": ("The appetite change occurred nearly every day in the selected two-week episode.",
        "Do not import A1 most-of-day or A2 most-of-time requirements. Occasional changes do not qualify."),
    "appetite_episode": ("The appetite experience refers to the selected depressive/uninterested episode.",
        "An explicit denial during that episode still establishes the time anchor. Another episode is not evidence for this one."),
    "weight_unintentional": ("The weight change occurred without intentionally trying to change weight.",
        "Intentional dieting or intentional weight gain rules out this weight route, not the separate appetite route. A stated medical cause is not an additional automatic exclusion here."),
    "weight_month_window": ("The described weight change occurred over one month in relation to the selected episode.",
        "Do not require the weight to change every day or require the monthly amount within only two weeks. A change accumulated over many months does not establish the one-month requirement."),
    "weight_episode": ("The weight experience refers to the selected episode and its relevant monthly observation window.",
        "A current denial can establish the current anchor. Historical change alone establishes neither current presence nor current absence."),
}
ROUTES = {
    "appetite": ["appetite_change", "appetite_frequency", "appetite_episode"],
    "weight": ["weight_change", "weight_unintentional", "weight_month_window", "weight_episode", "weight_magnitude"],
}

CORE_PROMPT = """
Assess only the selected A3a episode using the supplied question, participant conversation and schema. Output only the evidence object, never a final item code.
A3a is ONE item with two independent routes: appetite change nearly every day during the selected two-week episode OR an unintentional qualifying weight change over one month linked to that episode. Python scores the requirements within each route and combines the routes. One qualifying route is sufficient even if the other route is absent, unknown or conflicting. A NO for appetite alone is not a whole-item NO. Do not impose weight magnitude or intention requirements on appetite, or appetite frequency on weight.
Appetite means desire/hunger for food. Eating less because food is unavailable, fasting by choice, or being unable to prepare meals does not by itself establish reduced appetite. Appetite may increase OR decrease. Stable lifelong appetite is not a change. Appetite change need not cause weight change. Intentional weight change does not invalidate a separately established appetite change.
Weight change direction is separate from intentionality, its one-month window, episode location and magnitude. A vague 'lost weight' leaves magnitude unknown. The reference is 5% of the person's pre-change weight in a month; 8 lb/3.5 kg are examples for 160 lb/70 kg, not universal cutoffs. Do not calculate or invent percentages or convert units yourself. Python computes magnitude from quoted measurements. It treats exact 5% as meeting the development threshold and approximate measurements as unresolved. Extract participant-supplied numeric measurements, not values appearing only in the interview question.
Each pattern must keep evidence from one symptom account/time frame together. Never borrow appetite frequency, intentionality or measurements from a different episode or combine incompatible estimates into one observation. A3a_CURRENT concerns the selected present two-week episode; A3a_PAST concerns the selected most symptomatic past two-week episode, not any unrelated historical change. When only another time frame is described, retain a pattern for the selected episode with missing facts UNKNOWN; do not turn history alone into a current denial. Respect corrections in follow-up answers. If an earlier answer was uncertain and a later answer explicitly clarifies it, use the clarified fact; unresolved contradictory assertions are CONFLICTING.
For appetite_episode and weight_episode, assess location in time independently of symptom presence. An explicit normal appetite/normal weight during the selected episode can have a MET time anchor and a NOT_MET symptom option. same_pattern is descriptive only and does not itself determine the item code.
Use MET, NOT_MET, UNKNOWN, or CONFLICTING for each supplied symptom/timing part. MET and NOT_MET need one or two exact participant quotes. CONFLICTING needs two quotes showing the actual conflict. Do not label an unmentioned fact NOT_MET. UNKNOWN may have no quote or a quote showing insufficient recall. Copy quotes verbatim from participant replies, never from interviewer questions, reference labels or this instruction. Keep reason/context strings short and specific. coverage_complete means the selected episode's account is represented, not that every requirement is known. Return at least one pattern even for poor recall.
weight_measurements is a list (empty when no extractable measurements). Each observation contains precision (EXACT, APPROXIMATE, or UNKNOWN) and four fact objects: baseline_weight, end_weight, weight_change, percent_change. Each fact has text and evidence_quotes. text must be an exact contiguous measurement from a participant quote, including its unit, e.g. '160 pounds', '8 lb', '70 kg', '5%', or 'five percent'. Do not derive a baseline, end weight, difference, percentage or unit. Use text='' and evidence_quotes=[] for absent facts. Put only measurements belonging to the same weight change into one observation. Use separate observations for incompatible accounts. Mark precision APPROXIMATE when qualifiers such as about, roughly, or a range prevent an exact comparison; do not strip uncertainty by choosing a convenient number. No numeric facts are needed to score the appetite route.
""".strip()

PLANNING_PROMPT = """
For A3a, ask one short neutral question about an unresolved requirement of a still-possible route in the selected episode. Keep appetite and weight distinct. If appetite is already ruled out, clarify the weight route; if weight is ruled out, clarify appetite. Do not require information about a ruled-out route or keep asking once either route qualifies. For weight_magnitude, ask for the usual weight before the change and amount/after-weight if needed, with units, without suggesting 5%, 8 lb or an expected answer. For weight_month_window ask how long the described change took; do not substitute the two-week episode length for its month window. Ask about intention only for weight. For limited recall, offer one gentle activity/meal cue and allow uncertainty without guessing. Do not ask whether the participant agrees with a code or wants to leave it unclear. Respect the selected current/past episode and do not combine dates or facts from another episode. At most two closely related missing requirements may be asked together.
""".strip()


def make_spec(episode):
    if episode not in ("CURRENT", "PAST"):
        raise ValueError("A3a requires CURRENT or PAST")
    intro = ("Think about the past two weeks. Over that two week period, when you felt depressed or uninterested:" if episode == "CURRENT" else
             "Now think about the time in the past when this was at its worst. Over that two week period, when you felt depressed or uninterested:")
    return {
        "item_id": "A3a_" + episode,
        "question": intro + " " + A3A_QUESTION,
        "episode": episode,
        "time_anchor": "Selected " + episode + " depressive/uninterested two-week episode; weight evaluated over its relevant one-month window.",
        "combination_rule": "ANY_QUALIFYING_ROUTE; ALL_REQUIRED_WITHIN_ROUTE; no cross-pattern evidence stitching",
        "option_field": "symptom_options",
        "option_group": "appetite_or_weight",
        "option_definitions": dict(OPTIONS),
        "routes": {k: list(v) for k, v in ROUTES.items()},
        "python_criteria": ["weight_magnitude"],
        "criteria": [{"id": "appetite_or_weight", "requirement": "Either complete route qualifies; one A3a code per selected episode.", "guidance": "Python combines the independent routes."}] +
            [{"id": k, "requirement": v[0], "guidance": v[1]} for k, v in TIMING.items()] +
            [{"id": "weight_magnitude", "requirement": "At least 5% of pre-change body weight.", "guidance": "Computed only by Python from verbatim measurements; exact >=5% meets, missing/approximate values remain unknown."}],
    }


def make_prompt(episode):
    return CORE_PROMPT + "\n\nSelected episode: " + episode + ". Assess only this selected episode, including any completed clarification replies."
