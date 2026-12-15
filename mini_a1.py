"""A1a and A1b ONLY: depressed-mood screening questions and skip rules.

The Python function run_a1(state) is like a Java static method that accepts
an InterviewState object and updates it. No inheritance, no A2 code.
"""

from mini_common import InterviewState

# Exact MINI wording; never let an LLM paraphrase these question strings.
A1A_QUESTION = (
    "Were you ever depressed or down, or felt sad, empty or hopeless "
    "most of the day, nearly every day, for two weeks?"
)
A1B_QUESTION = (
    "For the past two weeks, were you depressed or down, or felt sad, "
    "empty or hopeless most of the day, nearly every day?"
)


def run_a1(state, answer_provider=input, display=print):
    """Ask A1a; ask or auto-code A1b; leave the next item set to A2a."""
    if not isinstance(state, InterviewState) or state.next_item != "A1a":
        raise RuntimeError("A1 must start at A1a")

    # Step 1: A1a. The shared helper enforces the one-retry rule.
    a1a = state.ask_yes_no("A1a", A1A_QUESTION, answer_provider, display)

    # Step 2: A1a determines whether A1b is spoken.
    if a1a == "NO":
        # [MINI] A1b is NEVER spoken after a clear A1a NO.
        state.auto_code_no("A1b", "A1a=NO (printed MINI exception)")
        state.route("A1a", a1a, "A2a")
        return  # A1 is complete; main will now call run_a2()

    elif a1a == "YES":
        state.route("A1a", a1a, "A1b")

    else:
        # [PROTOTYPE] UNCLEAR stays UNCLEAR and is flagged by ask_yes_no().
        # Route like YES for QUESTIONING ONLY; never count it as a YES symptom.
        state.route("A1a", a1a, "A1b")

    # Step 3: A1b is asked only if A1a was YES or unresolved UNCLEAR.
    a1b = state.ask_yes_no("A1b", A1B_QUESTION, answer_provider, display)

    # All A1b answers (YES, NO, UNCLEAR) continue to A2a.
    # A1b UNCLEAR means YES_CONTINUE only for later current episode routing.
    state.route("A1b", a1b, "A2a",
                eligible_for_current_episode_questioning=a1b in ("YES", "UNCLEAR"),
                counts_toward_current_mood_symptom=a1b == "YES")
