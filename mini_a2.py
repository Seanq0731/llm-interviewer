"""A2a and A2b ONLY: loss-of-interest screening questions and skip rules.

This module does NOT import mini_a1.py. The main program calls run_a1()
first and run_a2() second. You can debug A2 without touching A1.
"""

from mini_common import InterviewState

A2A_QUESTION = (
    "Were you ever much less interested in most things or much less able "
    "to enjoy the things you used to enjoy most of the time, for two weeks?"
)
A2B_QUESTION = (
    "In the past two weeks, were you much less interested in most things "
    "or much less able to enjoy the things you used to enjoy, most of the time?"
)


def run_a2(state, answer_provider=input, display=print):
    """Ask A2a; ask or auto-code A2b; STOP before SCREENING_CHECK."""
    if not isinstance(state, InterviewState) or state.next_item != "A2a":
        raise RuntimeError("A2 must start at A2a, after A1 is finished")

    # Step 1: A2a. One retry maximum, with the exact MINI text.
    a2a = state.ask_yes_no("A2a", A2A_QUESTION, answer_provider, display)

    # Step 2: A2a determines whether A2b is spoken.
    if a2a == "NO":
        # [MINI] Clear A2a NO -> auto-code A2b NO, asked=False.
        state.auto_code_no("A2b", "A2a=NO (printed MINI exception)")
        state.route("A2a", a2a, "SCREENING_CHECK",
                    counts_toward_later_past_interest_symptom=False)
        return

    elif a2a == "YES":
        state.route("A2a", a2a, "A2b",
                    counts_toward_later_past_interest_symptom=True)

    else:
        # [PROTOTYPE] UNCLEAR remains UNCLEAR and is not scored as YES.
        # Only its QUESTION ROUTE behaves as YES.
        state.route("A2a", a2a, "A2b",
                    counts_toward_later_past_interest_symptom=False)

    # Step 3: Ask A2b only if A2a was YES or unresolved UNCLEAR.
    a2b = state.ask_yes_no("A2b", A2B_QUESTION, answer_provider, display)

    # All A2b answers continue to the screening check, which is NOT coded yet.
    state.route("A2b", a2b, "SCREENING_CHECK",
                eligible_for_current_episode_questioning=a2b in ("YES", "UNCLEAR"),
                counts_toward_current_interest_symptom=a2b == "YES")
