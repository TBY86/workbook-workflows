# Task: check a glossary term list independently (glossary terms workflow)

You did not make this list. Read $ARTIFACTS_DIR/glossaryTerms.json, $ARTIFACTS_DIR/termsCheck.json,
$ARTIFACTS_DIR/sectionText.md, $ARTIFACTS_DIR/authorFeedback.md and $ARTIFACTS_DIR/brief/index.md.
- Missing terms: words a beginner would stumble on that the list leaves out. Name the paragraph.
- Unneeded terms: words a beginner already knows, or that the lesson defines in full.
- Every definition: is it true, at the right level, and true to how this section uses the word? Check each
  source with the research tools: does it exist, and does it say this? Flag anything you cannot confirm.
Write $ARTIFACTS_DIR/termsReviewNotes.json and no other file:
{ "findings": [ { "id": "T3 or NEW", "severity": "error | warn", "finding": "under 50 words", "fix": "under 50 words" } ] }
Reply with one line: counts by severity.
