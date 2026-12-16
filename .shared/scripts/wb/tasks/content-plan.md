# Task: turn the author's choices into the lesson plan (content workflow, step 2)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/ideas/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

Read $ARTIFACTS_DIR/ideas.json and $ARTIFACTS_DIR/authorFeedback.md. The last "Ideas" entry in that file is
the author's choice, in the author's words: which ideas, and any changes. "approve" alone means the
recommended set. Follow it exactly; do not add ideas the author did not choose.

Write $ARTIFACTS_DIR/plan.json and no other file:
{
  "sectionId": "section4",
  "summary": "what will be written, in two sentences",
  "rows": [
    { "rowId": "R1", "optionId": "I3", "action": "new",
      "level": "intermediate | advanced",
      "title": "lesson title",
      "placement": "after <existing lesson title>",
      "teachingJob": "", "newKnowledge": "", "description": "two or three plain sentences",
      "dependsOn": ["L03"],
      "authorNotes": "the author's words about this idea, verbatim, if any",
      "leads": [ { "source": "", "url": "", "status": "opened | lead" } ] }
  ]
}
Rows in teaching order. Reply with one line: the rows.
