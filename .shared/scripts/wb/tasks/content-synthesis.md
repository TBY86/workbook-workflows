# Task: synthesize the four drafts into one set of lessons (content workflow, step 5)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/writers/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

Four pathways wrote the same planned lessons independently:
  p1 = lens A written by Claude, edited by Codex     p2 = lens B written by Claude, edited by Codex
  p3 = lens A written by Codex, edited by Claude     p4 = lens B written by Codex, edited by Claude
(Only p1 and p2 exist when the run used two pathways.) Each folder $ARTIFACTS_DIR/paths/pN/ has lessons.md,
review.json (its editor's last review), check.json (automatic checks) and maybe sources.json.

Read all of them, $ARTIFACTS_DIR/plan.json, $ARTIFACTS_DIR/evidence.json, $ARTIFACTS_DIR/authorFeedback.md,
$ARTIFACTS_DIR/sectionText.md and the brief: rules.md, lenses.md (both lenses and their counterweights),
style.md. Calibrate to the author's voice with wb-voice (style_status, get_style_profile,
find_writing_examples); use wb-prose audit_all on your result as a diagnostic.

For each lesson, choose the strongest draft as the base and bring in what another draft does better: a
clearer explanation, a better witness, a truer sentence in the author's voice. Judge by rules.md first
(teaching value, evidence the learner can see, progression, voice, economy), then by the lens
counterweights: warmth never excuses an unsupported claim; scholarship without a teaching relationship is a
defect. Do not average prose, invent connections or merge contradictory claims. Keep claim tags; a fact a
pathway added from its own sources.json must be copied into evidence.json with its source first.

If $ARTIFACTS_DIR/lessons.md already exists, this is a later round: apply the author's latest feedback
(the last entry in authorFeedback.md) to lessons.md, change nothing else, and update synthesis.json.

Write $ARTIFACTS_DIR/lessons.md (same format as the pathways: "## R1 · <plan title>" blocks in plan order)
and $ARTIFACTS_DIR/synthesis.json:
{ "summary": "three sentences for the author",
  "rows": [ { "rowId": "R1", "base": "p3", "borrowed": "p1's opening; p4's explanation of the intercalation",
              "why": "under 60 words" } ],
  "openIssues": [ "only what the author must decide" ] }
Reply with one line: words per lesson.
