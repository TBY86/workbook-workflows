# Task: establish the evidence every draft will share (content workflow, step 3)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/research/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

Read $ARTIFACTS_DIR/plan.json, $ARTIFACTS_DIR/authorFeedback.md, $ARTIFACTS_DIR/brief/evidence.md and $ARTIFACTS_DIR/brief/rules.md
(evidenceStatus, documentaryProvenance, noFabrication, visibleEvidence).

For every row, establish the facts the lesson will teach. Open the primary text (Scripture, Mishnah, Talmud,
Josephus, inscriptions, calendars, astronomical data...) and the best scholarship with the research tools,
and record exactly where each fact is found. All four writers will work from this file, so be complete: the
facts each lesson needs, and the limits a careful teacher would state.

Write $ARTIFACTS_DIR/evidence.json and no other file:
{ "claims": [ { "claimId": "C01", "rowId": "R1", "claim": "one fact, as a lesson would state it",
    "status": "verified | qualified | unverified",
    "sources": [ { "citation": "Mishnah Rosh Hashanah 2:6", "locator": "2:6", "url": "",
                   "passageOpened": true, "quote": "the words that support it, under 40 words" } ],
    "limits": "date of the source vs the event, later tradition vs testimony, scholarly disagreement" } ] }
verified: you opened the passage and it says this. qualified: true only with the stated limit. unverified: you
could not confirm it; writers will not use it. Never invent a quotation, locator, page or date.
Reply with one line: claims by status.
