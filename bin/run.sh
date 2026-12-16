#!/usr/bin/env bash
# Start a workflow from the command line on a throwaway checkout of the workbook opened in the Workbook Builder
# (or WORKBOOK=/path). BASE=<branch> chooses the commit the run starts from.
#   bin/run.sh wb-glossary section=4 notes="Mark every person and place"
exec python3 "$(dirname "$0")/../app/desk.py" start "$@"
