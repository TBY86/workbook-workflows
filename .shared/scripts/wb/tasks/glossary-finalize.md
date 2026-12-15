# Task: settle the glossary chart (glossary workflow)

Read $ARTIFACTS_DIR/glossaryChart.json, $ARTIFACTS_DIR/glossReview.json (an independent reviewer),
$ARTIFACTS_DIR/glossCheck.json (every "error" must be fixed) and $ARTIFACTS_DIR/authorFeedback.md.
Check what you need with the research tools. Update glossaryChart.json: fix what the reviewer is right
about, add rows for real misses, drop real clutter. Where you disagree, keep your version.
Add to glossaryChart.json:
  "reviewDispositions": [ { "finding": "short restatement", "verdict": "accepted | rejected", "response": "" } ]
Update `summary` for the author. Edit only glossaryChart.json. Reply with one line: rows by action.
