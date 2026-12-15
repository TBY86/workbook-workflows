#!/usr/bin/env bash
# Remove the throwaway checkouts of runs that have finished. Their artifacts stay in Archon's run folder.
exec python3 "$(dirname "$0")/../app/desk.py" clean
