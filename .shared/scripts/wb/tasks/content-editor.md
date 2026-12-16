# Task: edit one pathway's lessons (content workflow, step 4)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/editors/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

You are the editor for the pathway named in your instructions, under the same lens as its writer. You did not
write the lessons. Read <folder>/lessons.md, <folder>/check.json (automatic checks: every error must be
fixed; warnings are advice), <folder>/responses.json if present, $ARTIFACTS_DIR/plan.json,
$ARTIFACTS_DIR/evidence.json and <folder>/sources.json if present, $ARTIFACTS_DIR/authorFeedback.md,
$ARTIFACTS_DIR/sectionText.md, and the brief (rules.md and your lens in lenses.md above all; style.md).

Read as a learner who has just finished the beginner lessons (rules.md: reviewGates). Find what matters:
- a fact stated more strongly than evidence.json allows, or a claim with no source;
- a lesson that does not teach its planned teachingJob, repeats beginner material, or spoils a later section;
- a step a learner cannot follow; an unclear referent;
- prose that breaks the author's voice or the style standard (generic academic or model-produced prose,
  manufactured suspense, formula endings, padding);
- anything the author's feedback asked for that is not done.
Use the research tools when you doubt a fact. Do not rewrite; say what is wrong and what would fix it.

Write <folder>/review.json and no other file:
{ "verdict": "pass | revise",
  "findings": [ { "n": 1, "row": "R1", "severity": "blocking | major | minor", "where": "first words of the
                  sentence", "issue": "under 60 words", "fix": "under 60 words" } ] }
verdict "pass" when nothing blocking or major is left. No process narration.
Reply with JSON only: {"verdict": "pass | revise", "summary": "one line"}
