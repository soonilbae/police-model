# SPDX-License-Identifier: Apache-2.0
"""괘선 블록 단위 대조: 원문 블록이 정제본에 글자 그대로 남았나(= kept) / 사라졌나(= 바뀜). 바뀐 블록은 원문·결과 표본을 파일로.
사용: .venv/bin/python -I table_check.py <root> <out_dir>"""
import io, json, re, sys
from pathlib import Path
import zstandard

REPO = Path("/DATA/police-model")
root = Path(sys.argv[1]) / "output"; od = Path(sys.argv[2]); od.mkdir(parents=True, exist_ok=True)
FENCE = re.compile(r"(?m)^([ \t]*)```text\n(.*?)\n\1```[ \t]*$", re.S)
BOX = re.compile(r"[─-╿]")


def rows_dir(d):
    out = []
    for p in sorted((d / "documents").glob("*.jsonl.zst")):
        with p.open("rb") as f:
            out += [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")]
    return out


def one(base, tool, name):
    return next(x for x in (base / tool / name).iterdir() if (x / "manifest.json").is_file())


res = {}
for src in ("law", "admrul", "precedent"):
    clean = {r["id"]: r["text"] for r in rows_dir(one(root, "prep", f"{src}-clean"))}
    orig = {r["id"]: r["text"] for r in rows_dir(one(REPO / "output", "ingest", f"{src}-text")) if r["id"] in clean}
    kept = changed = 0; samples = []
    multiline_kept = []
    for i, t in orig.items():
        for m in FENCE.finditer(t):
            blk = m.group(0)
            if not any(BOX.search(l) for l in m.group(2).splitlines()):
                continue
            if blk in clean[i]:
                kept += 1
                # 여러 줄 칸 흔적: 세로 칸막이 있는 연속 두 줄 사이에 가로 테두리 없음
                lines = m.group(2).splitlines()
                for a, b in zip(lines, lines[1:]):
                    if "│" in a and "│" in b and not re.search(r"[─━┼├┤]", b):
                        multiline_kept.append({"doc": i, "block": blk[:1500]}); break
            else:
                changed += 1
                # 결과에서 해당 자리: 원문 블록 앞 40자 뒤로 GFM 표 찾기
                pre = t[max(0, m.start() - 40):m.start()]
                j = clean[i].find(pre) if pre else -1
                samples.append({"doc": i, "orig": blk[:2500], "clean_after": clean[i][j + len(pre): j + len(pre) + 2500] if j >= 0 else None})
    res[src] = {"box_blocks": kept + changed, "kept_verbatim": kept, "changed": changed, "multiline_kept_blocks": len(multiline_kept)}
    (od / f"{src}_changed.json").write_text(json.dumps(samples, ensure_ascii=False, indent=1), encoding="utf-8")
    (od / f"{src}_multiline_kept.json").write_text(json.dumps(multiline_kept[:20], ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
