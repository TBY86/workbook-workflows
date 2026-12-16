# Task: propose intermediate and advanced lesson ideas (content workflow, step 1)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/content/ideas/ (read its README first). These are the author's own examples for this role: match their pattern, and treat them as outranking general habits.

You are one of two independent planners. The other planner works under the other lens and you will not see
its work. Your lens is named in your instructions; read it in $ARTIFACTS_DIR/brief/lenses.md.

## Read first
1. $ARTIFACTS_DIR/request.txt: the author's notes for this run. They govern.
2. $ARTIFACTS_DIR/brief/index.md and every file it lists: rules.md, lenses.md, mission.md and sectionBrief.md
   if present. Skim style.md and evidence.md.
3. $ARTIFACTS_DIR/sectionText.md: the section as it stands. Beginner lessons are the protected foundation.
   Existing intermediate and advanced lessons, if any, are already taught; do not propose them again.
   $ARTIFACTS_DIR/section.json `lessons` lists lessonId, level, title and contentId.
4. The neighbouring sections in the workbook HTML, only to learn what learners already met and what a later
   section will discover (do not spoil it).

## What to produce
Ideas for new intermediate and advanced lessons that grow from the beginner lessons. Give the author real
choices: 4 to 7 ideas per level, more than the section needs, each one a lesson a teacher could write.
Each idea must teach something the beginner lessons do not (rules.md: intermediateValue, advancedValue),
in an order a learner can follow (progressionMap), without completing a later section's investigation
(noFutureSpoilers).

Use the research tools (web search and fetch, OpenAlex) to check that the sources an idea needs exist and say
what you think they say. Open them. A source you have not opened is a lead, not a fact: mark it "lead".

## Output
Write $ARTIFACTS_DIR/ideas/<your lens letter>.json and no other file:
{
  "lens": "A | B",
  "options": [
    { "optionId": "A1", "level": "intermediate | advanced",
      "title": "working title",
      "teachingJob": "what the learner can explain or do afterwards",
      "newKnowledge": "what is new beyond the beginner lessons, concretely",
      "builtOn": "the beginner lessons and [P###] paragraphs it grows from",
      "placement": "after <existing lesson title>",
      "sources": [ { "source": "Mishnah Rosh Hashanah 2:5-7", "url": "", "status": "opened | lead" } ],
      "risks": "spoiler, thin evidence or scope concerns, if any" }
  ]
}
If the file already exists, this is a later round: keep what the author liked, change what
$ARTIFACTS_DIR/authorFeedback.md asks, and add ideas only where the feedback asks for them.
Reply with one line: ideas per level.
