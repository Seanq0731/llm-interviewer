"""Lab-approved A5_HISTORY contradiction flag for MINI Module A.

A5_HISTORY remains AFTER the final actually assessed A4. It is not moved
before the PAST assessment. If the participant denied a separate PAST period
at the new PAST clarification, PAST was NOT ASSESSED, and A5_HISTORY is YES,
record EPISODE_COUNT for human review AFTER the interview.

Do not reopen or retrospectively score PAST A3a-A4. Do not overwrite the
PAST clarification, A5_HISTORY, or A5 answers. The existing A5 flow already
asks A5 if A5_HISTORY is YES; A6a comes later after the diagnostic box.

Python 3.9 compatible. No real participant data are needed for tests.
"""

from typing import List, Optional

EPISODE_COUNT_FLAG = "EPISODE_COUNT"


def episode_history_flags(
    past_clarification_code: Optional[str],
    past_episode_status: str,
    a5_history_code: str,
) -> List[str]:
    """Compute *additional* flags without changing recorded answers.

    Specific approved contradiction:
        PAST_CLARIFICATION=NO, PAST=NOT_ASSESSED, A5_HISTORY=YES
            -> add EPISODE_COUNT.

    A5_HISTORY=YES alone does not prove another distinct qualifying episode.
    The reviewer decides that later. This is separate from the A6a numeric
    consistency check, which belongs to the future A6a implementation.
    """

    if past_clarification_code not in (
        None, "YES", "NO", "UNSURE", "UNCLEAR"
    ):
        raise ValueError("Unsupported PAST clarification code")

    if past_episode_status not in (
        "NOT_ASSESSED", "QUEUED", "IN_PROGRESS", "COMPLETE"
    ):
        raise ValueError("Unsupported PAST episode status")

    if a5_history_code not in ("YES", "NO", "UNSURE", "UNCLEAR"):
        raise ValueError("Unsupported A5_HISTORY code")

    if (
        past_clarification_code == "NO"
        and past_episode_status == "NOT_ASSESSED"
        and a5_history_code == "YES"
    ):
        return [EPISODE_COUNT_FLAG]

    return []