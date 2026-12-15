# Task: put the approved lessons into the workbook HTML (content workflow, step 6)

Change only the workbook HTML file named by "html" in .archon/workbook.json in this checkout. Read
$ARTIFACTS_DIR/plan.json (rows, placement), $ARTIFACTS_DIR/lessons.md (the approved text) and AGENTS.md if
present.
- Copy the markup of the neighbouring lesson of the same level in the same section exactly: structure,
  classes, data attributes, indentation and paragraph openings. Give each new lesson a new unique content id
  in the section's existing naming pattern, and unique ids.
- Remove the [C##] claim tags and the placement comments. Keep every word of the approved text otherwise.
  Use <em> for titles of works and transliterated terms as the existing lessons do.
- End each new lesson's body with its sources: a Citations disclosure (<details class="citationDisclosure">)
  holding one <p class="contentSource"> note per distinct source the lesson's [C##] tags use, from
  $ARTIFACTS_DIR/evidence.json (citation, locator and link). Copy the markup of an existing Citations
  disclosure in this section exactly: attributes (data-citationType, data-citationGroup), the emblem, the
  external-link pattern. Follow brief/evidence.md and any citation standard it names. A qualified claim's
  limit goes in its note in a few words; never cite a source the evidence marks unverified as if it were.
- Do not touch any other lesson, section, script, style or registry.
Reply with one line: lessons inserted.
