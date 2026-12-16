# Task: make the approved figures (figures workflow)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/figures/captions/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

Read $ARTIFACTS_DIR/figures.json, $ARTIFACTS_DIR/figures.inventory.json (palette and house style), $ARTIFACTS_DIR/brief/figureExamples/ (when present: the look to match),
$ARTIFACTS_DIR/authorFeedback.md, and when present $ARTIFACTS_DIR/figReview.json and $ARTIFACTS_DIR/figCheck.json
(fix every error). Only the figures the author approved are in figures.json.

- Drawn families (chart, diagram, timeline, comparison): write $ARTIFACTS_DIR/figures/<id>.svg by hand and
  set its "file" to "figures/<id>.svg". Rules: a viewBox (about 1200 wide), <title> first, then <desc>; colours
  from the palette; text at least 14 units at that width; no scripts, no external links, no embedded fonts
  (use font-family "Georgia, serif" or "system-ui, sans-serif"); label everything a learner must read. Check
  every date, number and name you draw against the lesson text and the research tools.
- map (geography locator, GL): do not draw coastlines by hand. Render the mapSpec with real map data:
  `python3 -I $WB_TOOLS gl-map --spec $ARTIFACTS_DIR/figures/<id>.mapSpec.json --out $ARTIFACTS_DIR/figures/<id>.svg`
  (write the spec file first; leave width and height at their defaults so the labels stay readable on the page). Then look at the result as an image (render it to PNG with any browser you have,
  or open the SVG) and adjust label offsets dx/dy until no label or leader line covers a marker or another
  label. If the lesson's GL pattern includes the chronology ribbon, put the ribbon's events in figures.json
  "ribbon": [{"date": "1891 CE", "subject": "title as cited", "current": true}] for the placement step.
- documentary: confirm sourceFile is the real image file (not a web page), the license allows reuse, and the
  credit is exact. Do not download it; the next step does.
- teachingTool: not here; a separate branch of this run builds and tests them.
Update figures.json (file, caption, alt, citation). Edit nothing else. Reply with one line.
