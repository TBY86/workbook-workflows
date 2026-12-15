# Task: review a glossary chart independently (glossary workflow)

You did not write this chart. Read $ARTIFACTS_DIR/glossaryChart.json, $ARTIFACTS_DIR/glossCheck.json
(automatic checks: computedKey and engineResolves show what a student sees TODAY, before the chart is
applied; rows with registry.mode "new" add their entry when the patch is applied, so "no entry today" is
expected for them), $ARTIFACTS_DIR/sectionText.md, $ARTIFACTS_DIR/brief/glossaryCandidates.md and
$ARTIFACTS_DIR/authorFeedback.md.

For every mark, fix-definition and restage row, judge as a careful teacher would:
- Is the definition correct for this section's sense, plain, short, and consistent with the lesson text?
  Check facts you doubt with the research tools.
- Is the category right? Does a cited term carry an exact, real citation?
- Is the stage right for where the term first appears in the workbook (introducedTerms)? Is the ladder sensible?
- For an s3 row: does the term deserve the quiz rung, and are the questions fair, unambiguous, and answerable
  from the lessons?
Then list terms a learner would stumble on that the chart missed, and marks that only add clutter.

Write $ARTIFACTS_DIR/glossReview.json and no other file:
{ "findings": [ { "rowId": "G03 or 'missed' or 'clutter'", "verdict": "fix | ok | missed | clutter",
                  "issue": "under 50 words", "suggestion": "under 50 words" } ] }
Only rows with something to say. No process narration. Reply with one line: counts by verdict.
