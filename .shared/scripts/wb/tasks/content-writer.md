# Task: write the planned lessons (content workflow, step 4: one of four independent pathways)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/writers/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

Your pathway, lens and output folder are named in your instructions. Four pathways write the same lessons
independently (two lenses, each written by two different models). Do not read another pathway's folder.

## Read
- $ARTIFACTS_DIR/plan.json (the lessons to write, chosen by the author) and $ARTIFACTS_DIR/authorFeedback.md.
- $ARTIFACTS_DIR/evidence.json: the facts you may teach.
- $ARTIFACTS_DIR/brief/index.md and every file it lists. rules.md governs; your lens in lenses.md says what leads.
  style.md is the standard you are held to (level voices, research-to-prose, the anti-LLM style gate).
- $ARTIFACTS_DIR/sectionText.md: the beginner lessons you build on, and the author's voice to match.
- Your voice tool (wb-voice: get_style_profile, find_writing_examples) or prose tool (wb-prose:
  audit_all), whichever you have: diagnostics, never policy (rules.md: toolSubordination). Do not copy
  sentences from the examples.

## Write
- Teach the facts in evidence.json in the order a learner needs them. Do not use unverified claims; state
  qualified ones with their limit, plainly, in the narrative. If a lesson needs a fact that is not in
  evidence.json, find and open the source yourself and add it to your sources.json (same format).
- End each paragraph that rests on claims with their ids, like [C03] or [C03, C07]. Tags are removed later.
- Learner prose only: no notes to the editor inside the lessons. Scripture where it belongs, with the reference.
- If <folder>/review.json exists, this is a revision: fix what the editor is right about, keep the rest.
  Where you disagree, say why in <folder>/responses.json: [{"finding": 1, "response": ""}].

Write <folder>/lessons.md, one block per plan row, in plan order:
  ## R1 · <title exactly as in plan.json>
  <!-- placement: after ... -->
  paragraphs...
Reply with one line: words per lesson.
