# Task: choose which lessons need a helper figure (figures workflow)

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
Propose 3 to 8 figures, best first. For each choose one family:
- documentary: a photograph or scan of a real manuscript, inscription, printed page, artwork or object, from a
  public-domain or openly licensed archive (Wikimedia Commons, Library of Congress, Internet Archive, Gallica,
  museum open-access collections). Find the real item now with the research tools; give its file URL and page.
- chart, diagram, timeline, map, comparison: drawn as SVG in the house palette.
- teachingTool: an interactive idea; describe it only (it is built by hand later).
Number each with the next free letter for its lesson: "Fig. <figurePrefix>-<section>.<lesson>.<letter>" (figurePrefix is in figures.inventory.json), with GL-, FF-
or TT- for glossary, Fire Find or teaching-tool figures as the existing numbers do. Place it after a
paragraph id.

## Write $ARTIFACTS_DIR/figures.json and no other file
{ "sectionId": "section4", "summary": "two sentences for the author",
  "figures": [ { "id": "F1", "figNum": "Fig. <figurePrefix>-4.3.a", "family": "documentary", "lessonId": "L05",
      "afterPid": "P120", "learningJob": "what becomes easier to grasp, under 40 words",
      "caption": "concise: what it is and the one thing to notice", "alt": "what is visible, 40-300 characters",
      "sourceFile": "direct image URL (documentary)", "drawingBrief": "for drawn figures: layout, labels, data",
      "citation": { "id": "citation-<prefix>-4-3-a", "sourcePage": "", "credit": "", "license": "",
                    "footNote": "lesson-foot note text, or empty when the caption is enough" },
      "doesNotShow": "what the image does not prove" } ] }
Reply with one line: figures by family.
