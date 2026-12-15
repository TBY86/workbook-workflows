# Task: answer the review and finish the interactives

Read $ARTIFACTS_DIR/fxReviewNotes.json, $ARTIFACTS_DIR/authorFeedback.md (binding, it outranks the reviewer)
and $ARTIFACTS_DIR/interactives.json. For each finding, fix it in $ARTIFACTS_DIR/items/ and interactives.json,
or reject it with a reason grounded in a source or a house rule.
Then run `python3 -I $WB_TOOLS fx-check --dir $ARTIFACTS_DIR` from the checkout and look at the screenshots
again; repeat until it reports 0 errors.
Write $ARTIFACTS_DIR/fxReview.json:
{ "dispositions": [ { "id": "F1", "severity": "error", "finding": "the reviewer's point, short",
  "status": "accepted | rejected", "change": "what you changed, or why not" } ] }
Edit nothing in the workbook. Reply with one line: accepted, rejected, checker errors left.
