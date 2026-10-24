# SPDX-License-Identifier: Apache-2.0
"""derive.md §3.2 판시사항 극성 규칙을 계약 문안대로 다시 짜 전체 판례에 적용 — 시점 분리(≥ 2025-07) 문서와 나머지의 적격 항목 수(전체 외삽용).
사용: .venv/bin/python -I polarity_full.py <out.json>"""
import io, json, re, sys
from collections import Counter
from pathlib import Path
import zstandard

REPO = Path("/DATA/police-model")
d = next(x for x in (REPO / "output/ingest/precedent-text").iterdir() if (x / "manifest.json").is_file())
SPLIT = re.compile(r"\[\d+\]|(?<![가-힣])[가나다라마바사아자차카타파하]\.")
END = re.compile(r"\((적극|소극)\)[.\s]*$")
ANY = re.compile(r"\((적극|소극)\)")
c = Counter()
for p in sorted((d / "documents").glob("*.jsonl.zst")):
    with p.open("rb") as f:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
            r = json.loads(l)
            dt = r["metadata"]["src"].get("선고일자")
            if dt is not None and dt // 10000 >= 4000:
                dt -= 23330000
            side = "held" if (dt is not None and dt >= 20250701) else "train"
            t = r["text"]
            if "## 판시사항" not in t:
                continue
            sec = t.split("## 판시사항", 1)[1]
            sec = re.split(r"(?m)^## ", sec, maxsplit=1)[0]
            parts = [x.strip() for x in SPLIT.split(sec) if x.strip()]
            for it in parts:
                c[side, "item"] += 1
                m = END.search(it)
                if not m:
                    c[side, "no_marker"] += 1; continue
                if len(ANY.findall(it)) != 1:
                    c[side, "multi_marker"] += 1; continue
                issue = it[:m.start()].strip()
                if len(issue) < 10:
                    c[side, "too_short"] += 1; continue
                if "적극" in issue or "소극" in issue:
                    c[side, "answer_in_prompt"] += 1; continue
                c[side, "eligible"] += 1; c[side, m.group(1)] += 1
out = {f"{a}.{b}": v for (a, b), v in sorted(c.items())}
Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
