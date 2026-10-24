"""middle JSON 하나에서 「텍스트층보다 많이 나온 글자」 상위 목록을 블록 유형별로 보인다(실측 보조).
  envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/inspect_extra.py <middle.json> <pdf>
"""
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker import TAG, nonspace, strings, text_layer_counters  # noqa: E402

d = json.loads(Path(sys.argv[1]).read_text())
idx = [p["page_idx"] for p in d["pages"]]
lay = text_layer_counters(sys.argv[2], idx)
by_type: dict[str, Counter] = {}
for p in d["pages"]:
    out = Counter()
    per = []
    for b in p.get("blocks", []):
        c = nonspace(TAG.sub("", "".join(strings(b.get("content")))))
        per.append((b["type"], c))
        out.update(c)
    extra = out - lay[p["page_idx"]]
    for t, c in per:
        for ch, v in c.items():
            if extra.get(ch):
                by_type.setdefault(t, Counter())[ch] += min(v, extra[ch])
for t, c in by_type.items():
    print(t, sum(c.values()), [(ch, unicodedata.name(ch, hex(ord(ch))), n) for ch, n in c.most_common(12)])
