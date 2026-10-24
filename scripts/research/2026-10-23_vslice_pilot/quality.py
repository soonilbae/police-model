# SPDX-License-Identifier: Apache-2.0
"""정제 산출 품질 계수: NFC·쪽 표식·어절 길이·라벨·page_spans/attributes, 종류별 글자 수와 기준선 토큰/글자 비로 예측한 토큰 대 mix 실측.
사용: .venv/bin/python -I quality.py <root> <out.json>"""
import io, json, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import zstandard

root = Path(sys.argv[1]) / "output"
RATIO = {"law_main": 0.567, "law_addenda": 0.640, "law_annex": 0.312, "precedent": 0.580,
         "admrul_main": 0.552, "admrul_addenda": 0.708, "admrul_annex": 0.328}  # 기준선 §6


def rows_dir(d):
    out = []
    for p in sorted((d / "documents").glob("*.jsonl.zst")):
        with p.open("rb") as f:
            out += [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")]
    return out


def one(tool, name):
    return next(x for x in (root / tool / name).iterdir() if (x / "manifest.json").is_file())


meas = json.loads((one("mix", "cpt-tiny-binidx") / "measures.json").read_text())
res = {}
for s in ("law", "precedent", "admrul"):
    docs = rows_dir(one("prep", f"{s}-clean"))
    kinds = Counter(); chars = Counter(); nfd = 0; page = 0; longw = 0; lab = Counter(); spans = 0; attrs = 0
    pred = 0.0
    excl_chars = 0
    for r in docs:
        k = r["metadata"]["doc_kind"]; t = r["text"]
        kinds[k] += 1; chars[k] += len(t)
        if r["labels"].get("exclude_reason"):
            excl_chars += len(t)
        else:
            pred += RATIO[k] * len(t)
        if unicodedata.normalize("NFC", t) != t:
            nfd += 1
        if re.search(r"(?m)^\s*-\s*\d+\s*-\s*$", t):
            page += 1
        w = t.split()
        if len(w) >= 20 and sum(map(len, w)) / len(w) > 4.5:
            longw += 1
        spans += bool(r.get("page_spans")); attrs += bool(r.get("attributes"))
        lab[json.dumps({k2: v for k2, v in r["labels"].items() if k2 != "pii"}, ensure_ascii=False, sort_keys=True)] += 1
    real = meas["mix.datasets"][f"{s}-clean"]["tokens"] - meas["mix.datasets"][f"{s}-clean"]["docs"]
    res[s] = {"docs": len(docs), "kinds": dict(kinds), "chars": dict(chars), "nfd_docs": nfd, "page_marker_docs": page,
              "avg_eojeol_gt4.5_docs": longw, "page_spans_nonempty": spans, "attributes_nonempty": attrs,
              "labels": dict(lab), "predicted_tokens_baseline_ratio(제외 문서 뺌)": round(pred),
              "mix_tokens_minus_sep": real}
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
