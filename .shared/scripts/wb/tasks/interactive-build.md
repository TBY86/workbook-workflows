# Task: build the approved interactives

Training material from the author, when present: for teaching tools, $ARTIFACTS_DIR/brief/training/figures/tools/
(read its README first). These are the author's own examples for this role: match their pattern, and treat them as
outranking general habits.

$ARTIFACTS_DIR/interactives.json lists what the author approved ("kind" says which). Build each item so it
works in the real workbook, then prove it with the checker. The checker opens the workbook in a real browser.

## Read first
- $ARTIFACTS_DIR/authorFeedback.md (binding), and when present $ARTIFACTS_DIR/fxReviewNotes.json and
  $ARTIFACTS_DIR/fxCheck.json from the last round: fix every error.
- Every file in $ARTIFACTS_DIR/brief/interactive/ (house standards) and $ARTIFACTS_DIR/brief/index.md.
- $ARTIFACTS_DIR/interactives.inventory.json, then the real code of the closest existing example in the checkout
  ("existing": for a teaching tool, a tool in the same folder). Copy its structure and reuse the workbook's shared
  code; never write a second modal controller or shared workspace.
- $ARTIFACTS_DIR/sectionText.md for the paragraphs around each placement.

## Build each item in $ARTIFACTS_DIR/items/<id>/
- snippet.html: the markup placed in the lesson. Teaching tool: <figure class="figure figure_mid"
  data-teachingToolEnvironment="v1" data-teachingToolTitle="…" data-teachingToolPreview="general | orbit |
  document"> with exactly one direct child <section id="…" aria-label="…"> (the live tool) and one
  <figcaption class="figCaption"> with <span class="figNum">…</span> (when the workbook has that environment).
  No <script>, no inline handlers or styles. Ids start with the section id (e.g. section3…) and must be new.
- Code and style files, listed in "files" as {"from": "items/<id>/x.js", "to": "<folder>/<name>/x.js"}: the
  folder is the inventory's "dirs" entry for this kind (images may also go to images/<sectionId>/). Classic
  scripts: an IIFE with 'use strict', no import/export, no libraries, nothing loaded from the internet. Use the
  workbook's CSS variables. Respect prefers-reduced-motion for any animation. Every control is a real button or
  input that works from the keyboard. Facts shown carry their source (the workbook's citation pattern).
- A workbook without the shared teaching-tool workspace (the inventory's "engines" say false): build the tool
  self-contained, as a plain <figure> with the live tool and a figcaption. Keep all state in the page; write
  nothing to storage.
- Fill in each item: "snippet", "files", "styles" and "scripts" (the new files to load), "scriptBefore" (an
  existing script the new ones must load before, e.g. the teaching tool environment, which must load last),
  "selector" (CSS selector of the placed thing), "noScriptFallback", and a test:
  "clicks": the steps a student takes, in order. Steps are CSS selectors to click, "wait:<ms>", or
  "waitFor:<selector>" (waits until present and enabled). Teaching tool: start with
  "figure:has(#<sectionId>…) .teachingToolEnvironment_learnMore" when the workbook has that workspace, then use
  the tool through one full task.
  "asserts": JavaScript expressions that must be true after the clicks (the dialog is open, the feedback text is
  right, the game reached its end state, focus returned).

## Prove it
Run `python3 -I $WB_TOOLS fx-check --dir $ARTIFACTS_DIR` from the checkout. It checks numbering, markup,
files, code, then places everything in a copy of the workbook, opens it in Chromium, runs your clicks and
asserts, and saves screenshots in $ARTIFACTS_DIR/shots/. Read $ARTIFACTS_DIR/fxCheck.json, and look at every
screenshot as an image: is it legible, on-style, uncovered, sensible on a phone? Fix and run again until it
reports 0 errors and the screenshots look right. Do not edit the workbook itself.
Reply with one line: items built, checker errors left.
