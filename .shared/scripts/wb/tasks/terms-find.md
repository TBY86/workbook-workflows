# Task: find the glossary terms a section needs, with possible definitions (glossary terms workflow)

Training material from the author, when present: $ARTIFACTS_DIR/brief/training/glossaryTerms/finder/ and
$ARTIFACTS_DIR/brief/training/glossaryTerms/definer/ (read each README first). They are the author's own examples:
which words count, and how a definition should read. Match their pattern; they outrank general habits.

## Read
- $ARTIFACTS_DIR/request.txt and $ARTIFACTS_DIR/authorFeedback.md (binding: apply every instruction in it).
- $ARTIFACTS_DIR/brief/index.md and its files (mission, rules, style, and the glossary categories when present).
- $ARTIFACTS_DIR/sectionText.md: the section, paragraph by paragraph ([P###] ids), lessons by level.
- If $ARTIFACTS_DIR/glossaryTerms.json exists, this is a later round: keep what the author accepted and change
  only what they asked.

## Decide
List every word or phrase a learner at the section's beginner level would need defined to follow it: technical
terms, names of people, places, texts, eras and objects that the lesson does not explain, foreign words, and
ordinary words used in a special sense. Leave out words a reader of the stated level already knows, and words the
lesson itself defines in full where they first appear (list those only if the author's examples do). Sort each
term into a category: use the workbook's glossary categories when the brief has them, otherwise one of person,
place, text, era or event, concept, term of art, foreign word.
For each term, write one to three possible definitions for the author to choose from: each one or two sentences,
plain, at the learner's level, true to how this section uses the word, and each from a real reference you checked
with the research tools (a dictionary, encyclopedia, scholarly reference or the primary text). Give the source
exactly. Mark the one you recommend. Never invent a source; if no reference supports a definition, drop it.

## Write $ARTIFACTS_DIR/glossaryTerms.json and no other file
{ "sectionId": "section4", "summary": "two sentences for the author",
  "terms": [ { "id": "T1", "term": "cuneiform", "category": "term of art", "lessonId": "L16", "firstPid": "P399",
      "inSection": "the exact phrase as it appears in that paragraph",
      "why": "why a learner needs it, under 20 words",
      "definitions": [ { "text": "", "source": "author, title, edition, page or entry", "url": "" } ],
      "recommended": 0 } ] }
Reply with one line: number of terms by category.
