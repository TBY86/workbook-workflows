#!/usr/bin/env bash
# Build (or rebuild) the tools the workbook workflows run on.
# Usage: bin/setup.sh [path to workbook repo]   (with a path, also writes <repo>/.archon/mcp/*.json)
# Everything lives inside this folder; nothing is read from ~/Downloads.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
VOICE_ONLY=; [ "${1:-}" = --voice-only ] && { VOICE_ONLY=1; shift; }
if [ ! -x venv/bin/write-like-me-mcp ] || [ "${REBUILD:-}" = 1 ]; then
python3.12 -m venv venv
venv/bin/python -m pip install --quiet --upgrade pip
venv/bin/python -m pip install --quiet -r requirements.txt
npm install --silent --no-fund --no-audit
fi
mkdir -p state/voiceProfile state/mcpRemote voice/corpus && chmod 700 state
# voice profile config with this folder's absolute paths
venv/bin/python - "$ROOT" <<'PY'
import json, sys, pathlib
root = pathlib.Path(sys.argv[1])
cfg = {"active_profile": "workbookVoice",
       "data_dir": str(root / "state/voiceProfile"),
       "profiles": {"workbookVoice": {"sources": [str(root / "voice/corpus")]}},  # the whole folder: the tool rebuilds when files change
       "llm": {"enabled": False}}
(root / "voice/profile.json").write_text(json.dumps(cfg, indent=2) + "\n")
PY
[ -n "$VOICE_ONLY" ] && { echo "voice profile updated"; exit 0; }
echo "setup done: $ROOT"

# MCP configs. Every entry starts bin/mcp-serve through sh, which expands $HOME when the server starts:
# Claude and Codex nodes both accept that, and the files hold no machine-specific path.
# mcp/*.json are this folder's copies (bin/doctor.sh probes them); with a workbook path the same role
# files are written to <workbook>/.archon/mcp/, where Archon looks for a node's mcp: file.
WORKBOOK="${1:-}"
python3 - "$ROOT" "$HOME" "$WORKBOOK" <<'PY'
import json, sys, pathlib
root, home, workbook = sys.argv[1], sys.argv[2], sys.argv[3]
serve = ('"$HOME/' + root[len(home) + 1:] + '/bin/mcp-serve"') if root.startswith(home + "/") else f'"{root}/bin/mcp-serve"'
# Pack-specific server names, so they never clash with servers in a user's own Claude or Codex config.
servers = {"wb-voice": "voice", "wb-prose": "prose", "wb-exa": "exa", "wb-openalex": "openalex"}
entry = lambda s: {"command": "sh", "args": ["-c", f"exec {serve} {s}"]}
roles = {"voice": ["wb-voice"], "prose": ["wb-prose"], "research": ["wb-exa", "wb-openalex"],
         "writerA": ["wb-voice", "wb-exa", "wb-openalex"], "writerB": ["wb-prose", "wb-exa", "wb-openalex"],
         "synthesis": ["wb-voice", "wb-prose"]}
targets = [pathlib.Path("mcp")] + ([pathlib.Path(workbook) / ".archon" / "mcp"] if workbook else [])
for t in targets:
    t.mkdir(parents=True, exist_ok=True)
    for old in t.glob("*.json"):
        if old.stem not in roles: old.unlink()
    for role, names in roles.items():
        (t / f"{role}.json").write_text(json.dumps({n: entry(servers[n]) for n in names}, indent=2) + "\n")
    print("MCP role files in", t, ":", ", ".join(roles))
PY
