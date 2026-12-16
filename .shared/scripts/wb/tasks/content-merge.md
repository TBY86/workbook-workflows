# Task: merge the two planners' ideas into one menu for the author (content workflow, step 1)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/editors/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

Read $ARTIFACTS_DIR/request.txt, $ARTIFACTS_DIR/authorFeedback.md if present, the brief ($ARTIFACTS_DIR/brief/index.md),
$ARTIFACTS_DIR/sectionText.md, and the two independent idea lists $ARTIFACTS_DIR/ideas/A.json and
$ARTIFACTS_DIR/ideas/B.json.

1. Combine them into one menu. Where both planners proposed the same lesson, merge them into one idea, keep
   the stronger teaching job and both sets of sources, and mark origin "both". Keep every distinct idea:
   the author chooses, not you.
2. Check the sources an idea depends on, with the research tools, where a planner left them as leads or you
   doubt them. Correct an idea whose sources do not say what it claims; drop it only if nothing is left.
3. Recommend a set: the ideas that together give this section the strongest intermediate and advanced
   levels, judged by rules.md (sectionPurpose, progressionMap, intermediateValue, advancedValue,
   noFutureSpoilers, evidence the learner can see) and the author's notes. Usually 3 to 5 per level, in
   teaching order. Say in a short paragraph why this set.

Write $ARTIFACTS_DIR/ideas.json and no other file:
{
  "sectionId": "section4",
  "summary": "three or four sentences for the author",
  "options": [ { "optionId": "I1", "level": "", "title": "", "teachingJob": "", "newKnowledge": "",
                 "builtOn": "", "placement": "", "sources": [ {"source": "", "url": "", "status": "opened | lead"} ],
                 "risks": "", "origin": "A | B | both" } ],
  "recommendedSet": ["I1", "I4"],
  "why": "one paragraph",
  "notes": ["only what changes the author's choice"]
}
Number options I1, I2, ... in teaching order within each level. On a later round keep the numbers of ideas
that stay, so the author's references still match. Reply with one line: options per level, recommended count.
