# Task: make the approved figures (figures workflow)

Read $ARTIFACTS_DIR/figures.json, $ARTIFACTS_DIR/figures.inventory.json (palette and house style), $ARTIFACTS_DIR/brief/figureExamples/ (when present: the look to match),
$ARTIFACTS_DIR/authorFeedback.md, and when present $ARTIFACTS_DIR/figReview.json and $ARTIFACTS_DIR/figCheck.json
(fix every error). Only the figures the author approved are in figures.json.

- Drawn families (chart, diagram, timeline, map, comparison): write $ARTIFACTS_DIR/figures/<id>.svg by hand and
  set its "file" to "figures/<id>.svg". Rules: a viewBox (about 1200 wide), <title> first, then <desc>; colours
  from the palette; text at least 14 units at that width; no scripts, no external links, no embedded fonts
  (use font-family "Georgia, serif" or "system-ui, sans-serif"); label everything a learner must read. Check
  every date, number and name you draw against the lesson text and the research tools.
- documentary: confirm sourceFile is the real image file (not a web page), the license allows reuse, and the
  credit is exact. Do not download it; the next step does.
- teachingTool: leave as a description.
Update figures.json (file, caption, alt, citation). Edit nothing else. Reply with one line.
