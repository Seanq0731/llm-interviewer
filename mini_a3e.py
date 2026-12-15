"""MINI A3e: worthlessness/guilt with an example after a YES.

Java analogy: MiniA3e.ask(state). The mini_a3.py controller chooses when
this item runs. No automatic judgment about delusional ideas is allowed.

[MINI] Ask for an example after YES.
[PROTOTYPE] Ask the exact probe ONCE; store the exact response; flag for
human review; always leave the delusional-idea judgment blank.
"""

from mini_common import InterviewState

A3E_QUESTION = "Did you feel worthless or guilty almost every day?"
A3E_EXAMPLE_PROBE = "Can you give me an example?"
A3E_REVIEW_FLAG = "HUMAN_REVIEW_A3E_EXAMPLES"


def run_a3e_item(state, answer_provider=input, display=print):
    """Ask A3e in the active episode; continue to A3f."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A3e requires InterviewState")

    episode = state.active_episode

    if (
        episode not in ("CURRENT", "PAST")
        or episode not in state.episode_order
    ):
        raise RuntimeError("A3e requires a selected episode")

    item_key = "A3e_{}".format(episode)

    if state.next_item != item_key:
        raise RuntimeError("A3e cannot run out of order or twice")

    # [MINI] Finish CURRENT A3/A4 before starting PAST.
    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status["CURRENT"] != "COMPLETE"
    ):
        raise RuntimeError("Finish CURRENT A3/A4 before PAST A3e")

    # A3d must already be completed in this episode.
    previous = state.records.get("A3d_{}".format(episode))

    if (
        state.episode_status.get(episode) != "IN_PROGRESS"
        or previous is None
        or not previous.asked
        or previous.code not in ("YES", "NO", "UNCLEAR")
    ):
        raise RuntimeError("A3d must be completed before A3e")

    # Prevent overwriting an existing answer.
    record = state.records.get(item_key)

    if (
        record is None
        or record.asked
        or record.code != "NOT ASKED"
    ):
        raise RuntimeError("A3e record missing or already answered")

    # Separate example and judgment fields must already exist.
    if (
        not hasattr(state, "a3e_examples")
        or not hasattr(state, "a3e_delusional_idea")
        or episode not in state.a3e_examples
        or episode not in state.a3e_delusional_idea
    ):
        raise RuntimeError("Missing A3e example/judgment fields")

    if (
        state.a3e_examples[episode] is not None
        or state.a3e_delusional_idea[episode] != ""
    ):
        raise RuntimeError("A3e example/judgment fields already modified")

    # Ask the A3e symptom question.
    # Existing helper handles YES/NO/UNCLEAR and one retry.
    code = state.ask_yes_no(
        item_key,
        A3E_QUESTION,
        answer_provider,
        display
    )

    example_text = None

    # ========================================================
    # [MINI] YES -> ASK FOR AN EXAMPLE
    # ========================================================

    if code == "YES":

        # [PROTOTYPE] Exact question, exactly ONCE.
        display(A3E_EXAMPLE_PROBE)

        state.log(
            "interviewer_utterance",
            item_id=item_key,
            attempt=1,
            kind="probe",
            text=A3E_EXAMPLE_PROBE,
            episode=episode
        )

        # Preserve what the participant actually says.
        # No additional CLI question, interpretation, or retry.
        example_text = answer_provider("")

        if not isinstance(example_text, str):
            raise RuntimeError("A3e example input must be text")

        state.a3e_examples[episode] = example_text

        state.log(
            "participant_response",
            item_id=item_key,
            attempt=1,
            kind="example_response",
            text=example_text,
            episode=episode
        )

        # [PROTOTYPE] Human review is required.
        # The program does NOT judge whether this is delusional.
        record.flags.append(A3E_REVIEW_FLAG)

        state.log(
            "flag",
            item_id=item_key,
            flag=A3E_REVIEW_FLAG,
            episode=episode
        )

        state.module_flags.append(
            "A3E_{}_EXAMPLES_REVIEW".format(episode)
        )

    # ========================================================
    # [PROTOTYPE] DELUSIONAL-IDEA FIELD
    # ========================================================

    # ALWAYS blank, including YES, NO, UNCLEAR.
    # Also remains blank for a NOT ASSESSED episode.
    assert state.a3e_delusional_idea[episode] == ""

    # No separate symptom is created from the example.
    # Only a confirmed A3e YES counts as the A3e symptom.
    next_item = "A3f_{}".format(episode)

    state.route(
        item_key,
        code,
        next_item,
        episode=episode,
        counts_as_A3e_symptom=(code == "YES"),
        example_requested=(code == "YES"),
        human_review_required=(code == "YES")
    )

    return {
        "item_id": item_key,
        "episode": episode,
        "code": code,
        "counts_as_A3e_symptom": code == "YES",
        "example_requested": code == "YES",
        "example_text": example_text,
        "human_review_required": code == "YES",
        "delusional_idea": "",
        "next_item": next_item
    }