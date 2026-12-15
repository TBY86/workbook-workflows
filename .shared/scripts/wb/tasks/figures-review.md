# Task: review figures independently (figures workflow)

You did not make these. Read $ARTIFACTS_DIR/figures.json, the drawn files in $ARTIFACTS_DIR/figures/,
$ARTIFACTS_DIR/figFetch.json (downloaded documentary images, with file type and size),
$ARTIFACTS_DIR/figCheck.json, $ARTIFACTS_DIR/figures.inventory.json and $ARTIFACTS_DIR/sectionText.md.
Judge as a teacher who must defend every figure to a sceptical student:
- Is every fact drawn or captioned correct and consistent with the lesson? Verify with the research tools.
- Is the documentary item what the caption says (right manuscript, edition, page), and is the license real?
- Does the caption overclaim? Does alt text describe what is visible?
- Does it match the house numbering, caption tone and palette? Is any figure decoration rather than teaching?
Write $ARTIFACTS_DIR/figReview.json and no other file:
{ "findings": [ { "id": "F1", "severity": "error | warn", "issue": "under 50 words", "fix": "under 50 words" } ] }
Reply with one line: counts by severity.
