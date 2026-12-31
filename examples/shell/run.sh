#!/bin/sh
# Minimal external editor. Pair the first five takes and cards by bin order.
set -eu
python3 - <<'PY'
import json
from pathlib import Path

media = json.loads(Path('/input/bin.json').read_text())
brief = json.loads(Path('/input/brief.json').read_text())
insert = next(r for r,v in media['rolls'].items() if v['title']==brief['cutaway']['title'])
plan = {"pairs":list(zip(media['takes'],media['rolls']))[:5], "insert":insert}
Path('plan.json').write_text(json.dumps(plan))
PY
python3 /kit/render.py plan.json
ffprobe -v error -show_streams edit.mp4
