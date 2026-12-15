# Task: review interactives independently (teaching tools or Fire Finds)

You did not build these. Read $ARTIFACTS_DIR/interactives.json, every file under $ARTIFACTS_DIR/items/,
$ARTIFACTS_DIR/fxCheck.json and $ARTIFACTS_DIR/browserCheck.json, the screenshots in $ARTIFACTS_DIR/shots/
(look at each as an image), $ARTIFACTS_DIR/sectionText.md, $ARTIFACTS_DIR/interactives.inventory.json and the
house standards in $ARTIFACTS_DIR/brief/interactive/. Judge as a teacher and as a careful engineer:
- Teaching: does it make the student do the thing the lesson needs? Is every fact right? Verify with the
  research tools. Is anything essential locked behind a Fire Find? Is a game fair, clear and finishable?
- House rules: numbering, citations, the shared engines reused (no second controller or XP store), XP declared
  once, ids unique, files only in the right folders, nothing from the internet, no libraries.
- Access: keyboard path, accessible names, focus after closing, contrast and text size in the screenshots,
  reduced motion, phone width, a sensible experience without JavaScript or in print.
- Code: cleans up listeners and timers it starts, no globals beyond its own, no dead code.
- Look: does it match the workbook's style in the screenshots? Is anything covered, clipped or misaligned?
Write $ARTIFACTS_DIR/fxReviewNotes.json and no other file:
{ "findings": [ { "id": "F1", "severity": "error | warn", "finding": "under 50 words", "fix": "under 50 words" } ] }
Reply with one line: counts by severity.
