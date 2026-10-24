# SPDX-License-Identifier: Apache-2.0
"""평행 법령 누출 측정: 보존 조문 문항과 「같은 조문 제목 + 같은 정답 조번호」인 학습 레코드가 다른 법령에 있나.
(차단목록 norm-1 은 질문 전체가 같아야 걸림 — 「경찰수사규칙」 대 「해양경찰수사규칙」은 못 잡음.)
사용: .venv/bin/python -I sibling_leak.py <root> <out.json>"""
import io, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
import zstandard
root = Path(sys.argv[1]) / "output"


def one(t, n):
    return next(x for x in (root / t / n).iterdir() if (x / "manifest.json").is_file())


def rows(d, sub):
    out = []
    for p in sorted((d / sub).glob("*.jsonl.zst")):
        with p.open("rb") as f:
            out += [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")]
    return out


Q = re.compile(r"^「(.+)」에서 「(.+)」을\(를\) 정한 조문은 무엇입니까\?$")
idx = defaultdict(list)
for r in rows(one("derive", "law-train"), "records"):
    law, title = Q.match(r["meta"]["qa"]["question"]).groups()
    idx[title].append((law, r["meta"]["qa"]["answer"], r["meta"]["source_doc_id"]))
items = [i for t in ("easy", "main") for i in rows(one("pbench", f"suite-{t}-v0"), "items") if i["task"] == "article_number"]
police_docs = set()
reg = rows(one("pbench", "id-registry-v0"), "units")
per_doc = Counter(u["doc_id"] for u in reg if u["reason"] == "item_sample")
police_docs = {d for d, n in per_doc.items() if n > 1}
c = Counter(); ex = []
for it in items:
    law, title = Q.match(it["prompt"]["question"]).groups()
    same_title = [x for x in idx.get(title, []) if x[2] != it["source_doc_id"]]
    same_ans = [x for x in same_title if x[1] == it["answer"]["text"]]
    pol = it["source_doc_id"] in police_docs
    c["items", pol] += 1
    if same_title:
        c["same_title", pol] += 1
    if same_ans:
        c["same_title_same_answer", pol] += 1
        if len(ex) < 12:
            ex.append({"eval": f"{law} / {title} → {it['answer']['text']}", "train": [f"{x[0]} → {x[1]}" for x in same_ans[:2]], "police": pol})
out = {"counts": {f"{k}|{'police' if p else 'other'}": v for (k, p), v in sorted(c.items(), key=str)}, "examples": ex}
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
