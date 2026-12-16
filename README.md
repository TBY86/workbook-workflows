# Workbook workflows

AI workflows that help a teacher grow a workbook from their own beginner lessons, in their own voice:

| Workflow | What it makes | Where you decide |
|---|---|---|
| **Write intermediate and advanced lessons** (`wb-content`) | deeper lessons built on a section's beginner lessons, written by four independent writer and editor pairs and combined by a final editor | which lesson ideas to write; the finished lessons |
| **Glossary terms** (`wb-glossary-terms`) | every word a learner needs defined in a section, sorted by kind, with one to three possible definitions each from real references, checked by a second model | the term list |
| **Add helper figures** (`wb-figures`) | figures where a picture teaches, in every category: real images from open archives; charts, diagrams, timelines and comparisons drawn in your colours; locator maps drawn from real map data; and interactive teaching tools, built and tested in a real browser. Numbered, captioned and cited like your existing figures | which figures to make; the finished figures; the finished tools |

Nothing reaches your workbook until you approve it: each workflow ends with a patch that you apply with
one click, saved as a git commit you can undo.

Built on [Archon](https://archon.diy). The writers and editors are Claude and (optionally) Codex.

## The Workbook Builder

A small app in your browser that runs everything:

```
bin/desk          # opens http://127.0.0.1:3091
```

- **Top tabs, one per workflow** (Lessons, Figures, Glossary terms), and **Workbook** on the right: open your
  workbook folder or start a new one, set up the tools, write the house rules every role follows, and paste your
  beginner lessons.
- **Inside a workflow, the left-hand buttons** walk a run from start to finish:
  - **Training material** holds one tab for each tool or role that learns from your own work. Load as much as
    you like: text, Word, PDF, web pages, or images where a tab asks for them.
    - Lessons: Write like me (your own writing, for the voice tool), Researchers, Idea planners, Writers, Editors.
    - Figures: Figure planner, Figure maker, Captions and credits, Teaching-tool builder.
    - Glossary terms: Term finder, Definition writer.
  - **Start a run**: pick a section, add directions, press Start.
  - **Runs**: each run lists its steps as it goes: the input, every review round with your decision, the page
    waiting for you now, and the finished changes. Approve or say what to change in your own words; when it
    finishes, press "Apply to my workbook".

The workflows also run from the Archon web UI (`archon serve`) and the Archon command line.

In the Archon web UI: **Add project → Local path** (your workbook folder), then **Start a new run**, pick
`workbook-workflows:glossary-terms` (or content, figures), fill in the section and press Enter. Archon runs each job in a
separate copy of your workbook, which needs a git remote. A workbook on GitHub already has one. For a folder with no
remote, either tick **Register as a folder project** when you add it, or give it a local one:
`git clone --bare . ../myWorkbook-origin.git && git remote add origin ../myWorkbook-origin.git && git push -u origin HEAD`.
Review files appear under each run's artifacts; approve or reject with your notes in the run's panel.

If a run fails at once with `MCP server "wb-exa" ... timed out`, the web-search service was slow to answer; start the
run again. Start one run at a time per workbook: two runs of the same section compete for the same review.

## What a run costs

Model use is billed to your Claude (and Codex) account. From test runs on real workbook sections:

| Workflow | Typical cost |
|---|---|
| Lessons, four teams, two new lessons | about $14 |
| Lessons, two teams (Claude only) | roughly half |
| Glossary, a long section (100+ terms) | about $4 |
| Glossary, a short section | about $1 to $2 |
| Figures, eight proposals and three made | about $4 |
| Glossary terms, a short section, two rounds | about $2 |
| Figures with one teaching tool and one locator map | about $7 |

The Workbook Builder shows each run's running cost on its pages.

## Requirements

- A Mac or Linux computer. On Windows, install Ubuntu from the Microsoft Store (WSL) and follow the Linux steps.
- A Claude plan that includes Claude Code (Pro or Max), or an Anthropic Console account billed per use.
- Optional: a ChatGPT plan that includes Codex (Plus or Pro), to have Claude and Codex work together. Two different
  AI families make different mistakes and catch each other's: Codex plans half of the lesson ideas, writes two of
  the four lesson drafts and edits Claude's, and gives an independent second check of figures and glossary terms.
- Python 3.12, git, Node 20+, Bun, Claude Code (and Codex), and Archon 0.13.2 or later. The app's **Get started**
  page installs and checks each one with you, step by step.
- Research uses Exa's hosted search and OpenAlex; neither needs an account.
- Browser tests of teaching tools use any Chrome or Chromium (set `WB_CHROME` to its path if it is not on the PATH;
  a Playwright Chromium in `~/.cache/ms-playwright` is found automatically). Without one, the static checks still
  run and the review page says the browser check was skipped.
- Locator maps use Natural Earth 1:50m country outlines (public domain), included in `.shared/data/`.

## Install

1. Open a terminal (Mac: press Command + Space, type Terminal, press Return. Linux: Ctrl + Alt + T).
2. Paste these three lines and press Return (Mac: if it asks to install developer tools, press Install, then run
   them again):
   ```
   git clone https://github.com/TBY86/workbook-workflows
   cd workbook-workflows
   bin/desk
   ```
3. The Workbook Builder opens in your browser on **Get started**. It checks what this computer already has and
   walks you through the rest, one step at a time, with the commands to copy, the links (they open in a new tab)
   and small pictures of what to press. Next time, start it with `bin/desk` from the same folder.

Want to see it work before installing anything else? Press **Try a sample run** on Get started: it walks through a
real, recorded Glossary terms run on a small example workbook. No account, no cost.

To use the workflows from Archon directly instead, install the pack:
`archon plugin add TBY86/workbook-workflows` and run `bin/setup.sh <workbook folder>` once.

## Your workbook

A workbook is a git folder with one HTML page and a few files the workflows know about. The starter
(`starter/`) is a complete small example. `.archon/workbook.json` says where things are:

```
.archon/workbook.json         page, glossary and question-bank paths; id prefix; glossary categories; the brief
.archon/author/               your rules, lenses, mission, style, evidence standards, section briefs, figure examples
.archon/templates/            glossary categories and what a figure proposal must say
.archon/mcp/                  tool connections (written by setup and committed, so every run sees them)
workbook.html                 sections: <section class="workbookSection" id="section1">;
                              lessons: <article data-adaptive-lesson-level="beginner|intermediate|advanced">
workbook/glossary/glossary.js the glossary registry, one block per section
workbook/prompts/card/cardRegistry.js   question pools (the glossary quiz words live here)
```

An existing workbook can use these workflows if its page follows the same section and lesson markup:
point `.archon/workbook.json` at its files.

## How the content workflow works

1. **Ideas.** Two planners work independently, one under each writing lens. A third merges their ideas into
   one menu with a recommended set. You pick.
2. **Plan and evidence.** The picks become a lesson plan. One research step opens the sources and records
   every fact with its locator, so every writer works from the same facts.
3. **Four pathways.** The same lessons are written four times: lens A and lens B, each by Claude and by Codex,
   each edited by the other model. Every pathway loops writer, automatic checks and editor for up to three rounds.
   With only Claude (chosen on Get started), Claude writes two pathways, one per lens.
4. **Synthesis.** A final editor reads all four drafts, their reviews and checks, builds each lesson from the
   strongest draft, borrows what the others do better, and explains its choices. It is calibrated to your
   voice samples and judges by your rules.
5. **Patch.** The approved lessons are placed in the page in a throwaway copy; a check confirms nothing else
   changed and the markup is intact, and writes the patch.

## For developers

```
bin/run.sh wb-glossary-terms section=4 notes="..."   # start a run from the command line (shows in the Workbook Builder too)
bin/cleanRuns.sh                               # remove throwaway checkouts of finished runs
bin/doctor.sh                                  # start every tool server and list its tools
archon workflow run --workflow-source .dev/tree wb-figures --dry-run --default-stubs --input section=1
```
Layout: `archon-plugin.json` (pack manifest), `content/`, `glossary/`, `figures/` (one workflow each, with a
`scripts/wb.ts` that loads the shared runner),
`.shared/scripts/` (the script-node runner, deterministic tools in `wb/wbtools.py`, and each role's
instructions in `wb/tasks/`), `app/` (the Workbook Builder), `starter/` (the starter workbook).

## Notes for workflow authors (Archon 0.13.2)

- Name each workflow file after its `name:`. Archon reports a load error only when you ask for the
  workflow by its file name; otherwise it says "not found".
- An approval gate must be the last node of its loop. Nodes inside a loop cannot be read from outside it,
  so the loop's `until_bash` records the author's words.
- Values substituted into bash are shell-quoted: assign them (`d=$gate.output.decision`) before testing.
- `until_bash` cannot read a node that was skipped; read a file the node writes instead.
- A loop that reaches `max_iterations` fails the run, so editor loops count their own rounds.
- `mcp:` paths are relative to the checkout. Claude expands `${HOME}` inside MCP files but Codex does
  not, so MCP entries start servers through `sh -c`.
- Script nodes get `with:` values as `INPUTS_<NAME>` environment variables, not `$ARTIFACTS_DIR`.
- Dry runs do not execute `until_bash`; test loops with a model-free copy.
