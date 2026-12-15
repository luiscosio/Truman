# Usage: bash assemble.sh [results.json] [out.pptx]
# Run from this folder. Regenerates card-data.json, builds the deck, merges the part-six
# notes into notes.json by slide title, then builds again so the notes land on the slides.
set -e
RESULTS="${1:-../../experiments/model-card-20261213/results.json}"
OUT="${2:-truman-deck.pptx}"
uv run --no-project python card.py "$RESULTS" card-labels.json card-data.json > card.log
node build.js "$OUT" > build1.log 2>&1
uv run --no-project python - <<'PY'
import json
titles = json.load(open("titles.json", encoding="utf-8"))
six = json.load(open("notes-six.json", encoding="utf-8"))
N = json.load(open("notes.json", encoding="utf-8"))
for n, text in six.items():
    N[titles[int(n) - 1]] = text
json.dump(N, open("notes.json", "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
PY
node build.js "$OUT" 2>&1 | tail -3
