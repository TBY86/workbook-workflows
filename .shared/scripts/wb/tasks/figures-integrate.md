# Task: put the approved figures into the workbook (figures workflow)

Read $ARTIFACTS_DIR/figures.json, $ARTIFACTS_DIR/figFetch.json and $ARTIFACTS_DIR/figures.inventory.json.
The workbook HTML file is named in .archon/workbook.json ("html"). For each figure except teachingTool:
1. Copy its image (figures/<id>.svg, or the fetched file) into the section's image folder
   (figures.inventory.json "imageDir") with a descriptive camelCase name: <sectionId>_<subject>_v1.<ext>.
2. Insert a <figure> right after the paragraph it belongs to. Copy the exact markup pattern of an existing
   figure in the same section (classes, <img> attributes width/height/loading="lazy"/decoding="async",
   figcaption.figCaption with <span class="figNum">, indentation). Use the image's real pixel size.
3. If citation.footNote is set: end the caption with <a href="#<citation.id>"><em>figure citations</em></a>,
   and add a <p class="contentSource" id="<citation.id>" tabindex="-1"> note, with the framed-portrait emblem
   and "<strong>Figure citation — <number>:</strong>", inside that lesson's existing Citations disclosure
   (<details class="citationDisclosure">), copying an existing note's markup. Create the disclosure at the end
   of the lesson only if the lesson has none.
For a map with "ribbon": copy the section's existing GL figure markup exactly ("Where are we in history?"
heading, data-chronology-ribbon attribute, <ol class="figureTimeline"> events, the Current label) with this
figure's events.
Teaching tools approved in this run may already be in the HTML (data-teachingToolEnvironment figures): leave
them exactly as they are, and keep each new figure's letter order around them.
Do not change any lesson text, any other figure, or any file except the HTML and the new images.
Reply with one line: figures placed.
