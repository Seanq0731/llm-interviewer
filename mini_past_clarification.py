"""Lab-approved [PROTOTYPE] PAST eligibility clarification for MINI Module A.

Standalone module to develop and test while the existing interviewer source is on
WashU RIS. It deliberately does NOT import or modify mini_common/mini_a3.py.

Integration contract:
    - Call ONLY after A4_CURRENT actually completes and after A1b/A2b have
      selected a CURRENT assessment (YES or UNCLEAR for routing).
    - If A1b and A2b are both NO after positive lifetime screening, do NOT
      call this item: go directly to the single PAST A3/A4 assessment.
    - Current A3g safety pause must be resolved by a HUMAN before reaching A4;
      this module has no authority to resume or grant safety clearance.
    - Persist its returned item record and transcript in the real
      InterviewState when integrated on RIS.

Only fictional/synthetic data should be used during standalone testing.
Python 3.9 compatible.
"""

from typing import Callable, Dict, List

PAST_CLARIFICATION_ID = "PAST_CLARIFICATION"
PAST_CLARIFICATION_QUESTION = (
    "Before this current period, was there a separate time when you felt "
    "depressed or lost interest in most things for two weeks or more?"
)
RETRY_PREFIX = "Just to make sure I understood—"

UNCLEAR_RESPONSE_FLAG = "UNCLEAR_RESPONSE"
EPISODE_COUNT_UNCLEAR_FLAG = "episode count unclear"

_VALID_SCREEN_CODES = ("YES", "NO", "UNCLEAR")
_VALID_CLARIFICATION_CODES = ("YES", "NO", "UNSURE")


def needs_past_clarification(a1b_code: str, a2b_code: str) -> bool:
    """Apply the approved YES-for-routing rule to CURRENT selection.

    Assumes the A1/A2 lifetime screening has *already* continued to A3.
    This function does not claim that an UNCLEAR symptom was endorsed YES.
    """

    if a1b_code not in _VALID_SCREEN_CODES:
        raise ValueError("Unsupported A1b code: {!r}".format(a1b_code))
    if a2b_code not in _VALID_SCREEN_CODES:
        raise ValueError("Unsupported A2b code: {!r}".format(a2b_code))

    # Both NO => PAST-only route; no clarification is administered.
    # Either YES or UNCLEAR => CURRENT routed; clarify after A4_CURRENT.
    return a1b_code != "NO" or a2b_code != "NO"


def run_past_clarification(
    a1b_code: str,
    a2b_code: str,
    current_a4_completed: bool,
    answer_provider: Callable[[str], str] = input,
    display: Callable[[str], None] = print,
    event_logger=None,
) -> Dict[str, object]:
    """Ask the approved question once, with at most one verbatim retry.

    Returned result is an integration payload, not a replacement for the
    existing InterviewState. In the real controller, store the result under
    PAST_CLARIFICATION and route using its ``next_item`` field.

    Codes:
        YES:    PAST A3a-A4 should be assessed.
        NO:     PAST NOT_ASSESSED, PAST question records NOT ASKED.
        UNSURE: PAST assessed; flag episode count unclear.
        UNCLEAR: PAST assessed after unsuccessful retry; flag both
                 UNCLEAR_RESPONSE and episode count unclear.

    No human review pause is created. Existing safety rules take priority.
    """

    if not needs_past_clarification(a1b_code, a2b_code):
        raise RuntimeError(
            "Both A1b and A2b are NO: use the PAST-only route; "
            "do not ask this clarification"
        )

    if current_a4_completed is not True:
        raise RuntimeError(
            "PAST clarification is permitted only after completed A4_CURRENT"
        )

    attempts: List[Dict[str, object]] = []
    final_code = "UNCLEAR"

    for attempt_number in (1, 2):
        spoken_text = (
            PAST_CLARIFICATION_QUESTION
            if attempt_number == 1
            else RETRY_PREFIX + " " + PAST_CLARIFICATION_QUESTION
        )

        display(spoken_text)
        if event_logger is not None:
            event_logger(
                "interviewer_utterance",
                item_id=PAST_CLARIFICATION_ID,
                attempt=attempt_number,
                kind="question" if attempt_number == 1 else "retry",
                text=spoken_text,
            )
        raw_response = answer_provider("Response (YES/NO/UNSURE): ")
        normalized = str(raw_response).strip().upper()
        interpreted = (
            normalized
            if normalized in _VALID_CLARIFICATION_CODES
            else "UNCLEAR"
        )

        if event_logger is not None:
            event_logger(
                "participant_response",
                item_id=PAST_CLARIFICATION_ID,
                attempt=attempt_number,
                text=str(raw_response),
                interpreted_code=interpreted,
            )

        attempts.append({
            "attempt": attempt_number,
            "interviewer_text": spoken_text,
            "participant_response": str(raw_response),
            "interpreted_code": interpreted,
        })

        final_code = interpreted
        if final_code != "UNCLEAR":
            break

    flags: List[str] = []
    if final_code == "UNCLEAR":
        flags.append(UNCLEAR_RESPONSE_FLAG)
    if final_code in ("UNSURE", "UNCLEAR"):
        flags.append(EPISODE_COUNT_UNCLEAR_FLAG)

    if final_code == "NO":
        past_episode_status = "NOT_ASSESSED"
        past_action = "SKIP_PAST"
        next_item = "A5_HISTORY"
    else:
        past_episode_status = "QUEUED"
        past_action = "ASSESS_PAST"
        next_item = "A3a_PAST"

    return {
        "item_id": PAST_CLARIFICATION_ID,
        "question": PAST_CLARIFICATION_QUESTION,
        "asked": True,
        "code": final_code,
        "code_source": (
            "UNRESOLVED" if final_code == "UNCLEAR" else "PARTICIPANT"
        ),
        "attempts": attempts,
        "flags": flags,
        "past_action": past_action,
        "past_episode_status": past_episode_status,
        "next_item": next_item,
    }