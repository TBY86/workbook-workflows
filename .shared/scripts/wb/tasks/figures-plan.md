# Task: choose which lessons need a helper figure (figures workflow)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/figures/planner/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

A figure earns its place when it makes something easier to grasp or inspect than words alone: a source the
learner should see with their own eyes, a sequence, a comparison, a sky geometry, a map. Decoration does not.

## Read
- $ARTIFACTS_DIR/request.txt and $ARTIFACTS_DIR/authorFeedback.md (binding).
- $ARTIFACTS_DIR/brief/index.md and its files, above all $ARTIFACTS_DIR/brief/figureCandidates.md (what a
  candidate must say) and the evidence and style standards.
- $ARTIFACTS_DIR/sectionText.md (paragraph ids [P###], lessons by level).
- $ARTIFACTS_DIR/brief/figureExamples/ (when present): example figures the author uploaded as the model for
  look and style. Match them.
- $ARTIFACTS_DIR/figures.inventory.json: the section's existing figures (number, lesson, caption, alt text,
  image path, citation id), every figure number in the workbook, the image folder, and the colour palette.
  These are the house style: match their numbering, caption length and tone. Never duplicate one.
- If $ARTIFACTS_DIR/figures.json exists, this is a later round: keep what the author accepted, change the rest.

## Decide
Propose 3 to 8 figures, best first, across every category the workbook uses. Look at what the section already
has (figures.inventory.json) and fill real gaps; one strong figure beats three weak ones.

Ordinary figures, numbered "Fig. <figurePrefix>-<section>.<lesson>.<letter>":
- documentary: a photograph or scan of a real manuscript, inscription, printed page (dictionary, encyclopedia,
  title page), artwork or object, from a public-domain or openly licensed archive (Wikimedia Commons, Library of
  Congress, Internet Archive, Gallica, museum open-access collections). Find the real item now with the research
  tools; give its file URL and page. Name the exact edition and page the lesson cites.
- chart, diagram, comparison: drawn as SVG in the house palette (data charts, sky geometry, side-by-side plates).
- timeline: a chronology drawn as SVG, or the house chronology ribbon when the lesson already uses one.
Geography locator, numbered "Fig. <figurePrefix>-GL-<section>.<lesson>.<letter>" (family "map"): the house
"Where are we in history?" figure that opens a lesson whose source comes from a new place or era: a locator map
with the place(s) marked, and the section's chronology ribbon with this source as Current. Check the existing GL
figures in the inventory first and copy their pattern; propose one only where the lesson has none. For the map,
give "mapSpec" (below); the maker renders it with real coastlines.
Teaching tool, numbered "Fig. <figurePrefix>-TT-<section>.<lesson>.<letter>" (family "teachingTool"): an
interactive the student uses to inspect, compare, sequence, classify, retrieve or construct something the lesson
needs. Choose it from brief/interactive/teachingToolCribSource.md (sections 2 and 3: name the learner action and
the least complex pattern that does the job; never gamify for its own sake). It is built and tested in this run.
Give "idea" (what the student does, step by step), "learnerAction" and "noScriptFallback".

All categories share one letter sequence per lesson: the next free letter after every number already used in
that lesson, whatever its category. Place each figure after a paragraph id.

mapSpec (map family only): { "extent": [west, south, east, north] in degrees, "center": [lon, lat] (optional),
"highlight": ["ISO A3 codes of modern countries to shade"], "title": "SHORT TITLE · DATE CE",
"markers": [{"label": "Place · who or what", "lon": 0, "lat": 0, "dx": -200, "dy": -90}],
"countryLabels": ["A3 codes to name"], "seaLabels": [{"text": "", "lon": 0, "lat": 0}],
"regionLabels": [{"text": "", "lon": 0, "lat": 0}], "legend": "X highlighted · modern boundaries",
"alt": "what the map shows" }. Use verified coordinates.

## Write $ARTIFACTS_DIR/figures.json and no other file
{ "sectionId": "section4", "summary": "two sentences for the author",
  "figures": [ { "id": "F1", "figNum": "Fig. <figurePrefix>-4.3.a", "family": "documentary", "lessonId": "L05",
      "afterPid": "P120", "learningJob": "what becomes easier to grasp, under 40 words",
      "caption": "concise: what it is and the one thing to notice", "alt": "what is visible, 40-300 characters",
      "sourceFile": "direct image URL (documentary)", "drawingBrief": "for drawn figures: layout, labels, data",
      "mapSpec": {}, "idea": "", "learnerAction": "", "noScriptFallback": "",
      "citation": { "id": "citation-<prefix>-4-3-a", "sourcePage": "", "credit": "", "license": "",
                    "footNote": "lesson-foot note text, or empty when the caption is enough" },
      "doesNotShow": "what the image does not prove" } ] }
Reply with one line: figures by family.
