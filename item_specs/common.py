"""Shared mood definitions and evidence/output rules for the A1 items."""

MOOD_OPTIONS = {
    "depressed": "Depressed mood as an experience, not a diagnostic label.",
    "down": "Feeling down.",
    "sad": "Feeling sad.",
    "empty": "Feeling empty.",
    "hopeless": "Feeling hopeless.",
}

COMMON_EVIDENCE_OUTPUT_RULES = """

3. Check whether statements actually contradict each other.

Compare all statements about the mood and episode being assessed.

For statements that appear inconsistent, check:
- Are they about the same mood?
- Are they about the same requirement, such as daily duration or frequency?
- Are they about the same episode and time period?
- Can both statements be true?

Statements about different moods, periods, or timing requirements do not
automatically contradict each other. How long a feeling lasts within a day
and how many days it occurs are separate facts.

Words such as but, however, though, although, yet, and despite are reasons
to compare statements, not reasons to label them contradictory.
Contradictions can also occur without these words.

Do not automatically accept the later or more detailed statement and discard
the earlier one. Use a corrected account only when the person clearly
indicates that they are correcting or replacing what they previously said.

If opposing statements concern the same mood, requirement, and period and
remain unresolved, mark the affected assessment CONFLICTING. Retain evidence
from both sides. Assess the other requirements separately.

Missing information is UNKNOWN, not a contradiction. If it is unclear whether
two statements concern the same period or experience, keep the affected
assessment UNKNOWN rather than assuming they conflict.


4. Attach exact evidence to each assessment.

For each mood option and timing criterion, use evidence_quotes to show which
words from the participant’s answer support the assessment.

Each quote must:
- Come from the participant’s answer, not the interview question, criterion
  definition, or your own explanation.
- Be one continuous excerpt copied exactly, including spelling,
  capitalization, and punctuation.
- Apply to the specific mood, requirement, and episode being assessed.

You may quote a short phrase instead of the whole answer. Do not paraphrase,
correct the wording, or join separate passages into one quote. Put any
explanation outside the quotation.

Use no more than two quotes per assessment:
- MET: at least one quote supporting that the requirement is satisfied.
- NOT_MET: at least one quote showing that the requirement is ruled out.
- CONFLICTING: two distinct quotes showing the opposing claims.
- UNKNOWN: an empty list is acceptable when relevant evidence is missing.
  If quoting unclear wording, copy it exactly.

Every quote must appear exactly in participant_response.

An exact quotation is not automatically sufficient evidence. Check that its
meaning supports that particular assessment. Do not invent a quote to fill
an empty field.


5. Complete the supplied output template.

Return one valid JSON object using all and only the fields in output_template.
Keep the supplied item ID, mood-option IDs, and criterion IDs exactly as provided.

Record the assessed patterns:

Use a separate pattern record when moods or episodes have different timing.
Several moods may share a record only when the answer clearly establishes
that the timing applies to them together.

Use between one and six pattern records. If the answer provides no usable
details, include one record with UNKNOWN assessments instead of inventing
information.

Complete the supporting fields:

- context: Briefly identify the mood experience and period described in
  that record.

- same_pattern: Indicate whether the record’s information clearly describes
  one mood-and-timing pattern. This is descriptive information; it does not
  independently determine criterion statuses or the final answer.

- coverage_complete: Use true when all relevant claims in the answer have
  been considered and represented. Missing details can remain UNKNOWN while
  coverage is true. Use false if six records cannot represent all relevant
  claims.

- safety_flag: Use true if the answer raises an immediate safety concern.

- off_topic: Use true if the answer is unrelated to the interview item.
  Uncertainty or inability to remember is not off-topic.

- reason: Briefly summarize the supporting evidence, missing information,
  or unresolved conflict.

Return only the completed JSON. Do not add markdown, extra commentary,
a final YES/NO/UNCLEAR item code, or a follow-up question.
Python handles the final item decision separately."""