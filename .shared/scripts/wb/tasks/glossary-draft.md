# Task: build the glossary chart for one section (glossary workflow)

Students tap a marked word and a small tooltip shows its definition; the term also enters the workbook's
glossary book. Your job is to hook this section into the glossary: choose every term that belongs in it,
decide how each is marked, write the definitions, and suggest the rare quiz rung.

## Read
- $ARTIFACTS_DIR/request.txt (the author's notes) and $ARTIFACTS_DIR/authorFeedback.md (binding).
- $ARTIFACTS_DIR/brief/index.md and its files. From $ARTIFACTS_DIR/brief/glossaryCandidates.md take the
  category list only; its cautions about stages and XP govern that inventory document, not this chart, which
  the author asked to set stages, definitions and the quiz rung.
- $ARTIFACTS_DIR/sectionText.md (paragraph ids [P###], lessons by level).
- $ARTIFACTS_DIR/section.json: `glossCarriers` (current marks and what each really shows), `glossProblems`
  (marks showing a wrong definition or none, over-marking, stage errors), `introducedTerms` (terms earlier
  sections already taught), `workbookS3` (quiz-rung terms already in the workbook).
- If $ARTIFACTS_DIR/glossaryChart.json exists, this is a later round: keep what was right, change what the
  feedback, $ARTIFACTS_DIR/glossCheck.json and $ARTIFACTS_DIR/glossReview.json ask.

## Decide
1. **Choose the terms**, category by category (exactly one category code per term, from glossaryCandidates.md): the
   technical, calendar, historical, original-language, people, places, documents and Scripture a learner at
   that lesson's level needs to follow the argument. Favour terms tied to the section's purpose. Skip
   everyday words and terms the same sentence already explains. Show what you left out as "exclude" rows.
2. **Fix every glossProblem.** A mark that shows the wrong definition is worse than no mark. Point it at the
   right existing entry (registry.mode "alias"), give it a new entry ("new"), or unmark it.
3. **Ladder each term** (the stage of each mark): s1 on its first occurrence in the whole workbook (bold
   and underlined); s2 at most once in a later lesson where a reminder helps (bold); base where a term
   recurs often and needs quiet support (no visual change). A term introduced in an earlier section is never
   s1 here. Record the plan for the term's later marks in `ladder`. At most one mark per term per paragraph
   and two per lesson. Never mark inside headings, Scripture quotations or figure captions.
4. **Quiz rung (s3, gold):** suggest at most one per section, only for a term a learner must truly own, and
   only if the workbook is not already full of them (see workbookS3; the guide is about three per
   workbook). Give it quizPoolId "<idPrefix>_s<N>_<termKey>_glossQuiz" (idPrefix is in
   the checkout's .archon/workbook.json; existing pool ids show the pattern) and one to three multiple-choice
   questions that test the meaning, not the wording.
5. **Citations:** Scripture passages, historical sources, religious texts, manuscripts and publications
   need `citation`: the exact reference or source locator (for example "Hebrews 12:1", "Mishnah Rosh
   Hashanah 2:6"). Put a Scripture reference in the termLabel too, as the existing entries do.
6. **Definitions:** what the word means in this section's sense, one or two plain sentences, under 40 words
   where possible. Do not reveal a conclusion the workbook reaches later or contradict the text. If the text
   itself looks wrong, list it under `textConcerns` instead of fixing it in a definition. Never invent facts.

## Write $ARTIFACTS_DIR/glossaryChart.json and no other file
{ "sectionId": "section4", "summary": "two or three sentences for the author",
  "rows": [ { "rowId": "G01", "action": "mark | unmark | restage | fix-definition | exclude",
      "surface": "exact text as it appears in the paragraph", "pid": "P012",
      "stage": "s1 | s2 | s3 | base", "category": "one category code", "citation": "for cited categories",
      "ladder": "s1 here; s2 in <lesson>; base after", 
      "registry": { "mode": "existing | alias | new", "target": "existing key, for alias",
                    "entry": { "termLabel": "", "definition": "", "difficulty": "beginner | intermediate | advanced", "XP": 10 } },
      "quizPoolId": "s3 only",
      "quiz": { "triggerLabel": "Term Check — <term>", "questions": [ { "id": "", "difficulty": "beginner",
                "question": "", "choices": {"a": "", "b": "", "c": "", "d": ""}, "answer": "a" } ] },
      "reason": "why a learner needs it, or why it is excluded" } ],
  "textConcerns": [ { "pid": "P031", "concern": "" } ] }
For fix-definition use mode "existing" with the corrected entry.definition.
Reply with one line: rows by action.
