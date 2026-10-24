# SPDX-License-Identifier: Apache-2.0
"""오염 차단 독립 재계산(계약 문안만으로, 제품 코드 import 없음).
① 보존 단위 → 학습 레코드 0  ② 평가 문항 질문(+정답) 이 binidx 를 풀어 낸 글에 0  ③ 시점 분리 문서가 binidx 에 0
④ 소거 단서: 보존 조문 문항의 오답 보기 조가 같은 법령 학습 레코드 정답으로 쓰였나
⑤ mix 재토큰화: 각 데이터셋 문서 전수를 다시 인코딩해 bin 과 대조(+문서 구분 토큰)
사용: .venv/bin/python -I check_contam.py <root> <out.json>
"""
import hashlib, io, json, struct, sys, unicodedata
from array import array
from collections import Counter
from pathlib import Path
import zstandard
from tokenizers import Tokenizer

root = Path(sys.argv[1]) / "output"


def one(tool, name):
    ds = [d for d in (root / tool / name).iterdir() if (d / "manifest.json").is_file()]
    assert len(ds) == 1, (tool, name, ds)
    return ds[0]


def rows(d, sub):
    out = []
    for p in sorted((d / sub).glob("*.jsonl.zst")) if (d / sub).is_dir() else [d / sub]:
        with p.open("rb") as f:
            out += [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8") if l.strip()]
    return out


def norm1(s):
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


res = {}
reg = rows(one("pbench", "id-registry-v0"), "units")
ex_doc = {u["doc_id"] for u in reg if u["train_policy"] == "exclude_doc"}
ex_item = {(u["doc_id"], u["item_key"]) for u in reg if u["train_policy"] == "exclude_item"}
res["registry"] = {"units": len(reg), "exclude_doc": sorted(ex_doc), "exclude_item": len(ex_item),
                   "by_reason": dict(Counter(u["reason"] for u in reg))}

# ① 학습 레코드
train = {s: rows(one("derive", f"{s}-train"), "records") for s in ("law", "precedent")}
leak = [r["id"] for s in train for r in train[s]
        if r["meta"]["source_doc_id"] in ex_doc or (r["meta"]["source_doc_id"], r["meta"]["unit_key"]) in ex_item]
res["1_train_records_from_registered_units"] = {"records": {s: len(v) for s, v in train.items()}, "leaks": leak}

# 평가 문항
suite = {t: rows(one("pbench", f"suite-{t}-v0"), "items") for t in ("easy", "main")}
items = suite["easy"] + suite["main"]
res["suite"] = {t: dict(Counter(i["task"] for i in v)) for t, v in suite.items()}

# ④ 소거 단서
train_ans = {}
for r in train["law"]:
    train_ans.setdefault(r["meta"]["source_doc_id"], set()).add(r["meta"]["qa"]["answer"])
el = []
for it in items:
    if it["task"] != "article_number":
        continue
    ans = it["answer"]["text"]
    dis = [o["text"] for o in it["prompt"]["options"] if o["text"] != ans]
    hit = sum(1 for x in dis if x in train_ans.get(it["source_doc_id"], set()))
    el.append(hit)
res["4_elimination_clue"] = {"items": len(el), "distractors_in_train_answers_hist": dict(Counter(el))}

# ⑤·② binidx 풀기
b = one("mix", "cpt-tiny-binidx")
blend = json.loads((b / "blend.json").read_text())
tok = Tokenizer.from_file(str(one("ckpt", "tiny-tokenizer") / "tokenizer" / "tokenizer.json"))
sep = blend["doc_sep_id"]
docs_meta = rows(b, "docs.jsonl.zst")
texts = {}   # (dataset, index) -> decoded text
bad_sep = 0
toks_by_ds = {}
for ds in blend["datasets"]:
    idx = (b / (ds["path"] + ".idx")).read_bytes()
    assert idx[:9] == b"MMIDIDX\x00\x00", idx[:9]
    ver, = struct.unpack_from("<Q", idx, 9); code, = struct.unpack_from("<B", idx, 17)
    nseq, ndoc = struct.unpack_from("<QQ", idx, 18)
    off = 34
    sizes = array("i"); sizes.frombytes(idx[off:off + 4 * nseq]); off += 4 * nseq
    ptrs = array("q"); ptrs.frombytes(idx[off:off + 8 * nseq]); off += 8 * nseq
    data = array("i"); data.frombytes((b / (ds["path"] + ".bin")).read_bytes())
    seqs = []
    for i in range(nseq):
        st = ptrs[i] // 4
        seq = data[st:st + sizes[i]].tolist()
        if seq[-1] != sep or sep in seq[:-1]:
            bad_sep += 1
        seqs.append(seq)
        texts[(ds["name"], i)] = tok.decode(seq[:-1], skip_special_tokens=False)
    toks_by_ds[ds["name"]] = seqs
res["binidx"] = {"docs": len(texts), "docs_jsonl": len(docs_meta), "bad_doc_sep": bad_sep,
                 "tokens": sum(len(s) for v in toks_by_ds.values() for s in v)}

# ⑤ 재토큰화 전수: clean 문서·학습 레코드 평문화
mism = Counter(); checked = Counter()
src_text = {}
for s in ("law", "precedent", "admrul"):
    for r in rows(one("prep", f"{s}-clean"), "documents"):
        src_text[(f"{s}-clean", r["id"])] = r["text"]
for s in ("law", "precedent"):
    for r in train[s]:
        src_text[(f"{s}-train", r["id"])] = "\n".join(m["content"] for m in r["messages"])
for dm in docs_meta:
    key = (dm["dataset"], dm["doc_id"])
    seq = toks_by_ds[dm["dataset"]][dm["index"]]
    want = tok.encode(src_text[key], add_special_tokens=False).ids + [sep]
    checked[dm["dataset"]] += 1
    if want != seq:
        mism[dm["dataset"]] += 1
res["5_retokenize_full"] = {"checked": dict(checked), "mismatch": dict(mism)}

# ③ 시점 분리 문서
in_bin_ids = {dm["doc_id"] for dm in docs_meta}
res["3_exclude_doc_in_binidx_ids"] = sorted(ex_doc & in_bin_ids)
# 본문 단위로도: 보존 문서 본문의 긴 조각(정규화 200자, 3곳)이 binidx 글에 있나
norm_all = {k: norm1(v) for k, v in texts.items()}
big = "\x00".join(norm_all.values())
frag_hits = {}
for d in sorted(ex_doc):
    t = src_text.get(("precedent-clean", d))
    if not t:
        frag_hits[d] = "본문 없음"
        continue
    n = norm1(t)
    frags = [n[i:i + 200] for i in (len(n) // 4, len(n) // 2, 3 * len(n) // 4) if len(n) > 400]
    frag_hits[d] = {"len": len(n), "frags": len(frags), "hits": sum(1 for f in frags if f in big)}
res["3_exclude_doc_text_fragments_in_binidx"] = frag_hits
# 항목 보존 법령 문서는 남아야 함(keep_in_cpt)
held_laws = {d for d, _ in ex_item}
res["3b_exclude_item_docs_kept"] = {"held_laws": len(held_laws), "present": len(held_laws & in_bin_ids)}

# ② 평가 문항 질문·질문+정답
q_hits, qa_hits, q_train = [], [], []
train_texts = {k: v for k, v in norm_all.items() if k[0].endswith("-train")}
tbig = "\x00".join(train_texts.values())
for it in items:
    q = norm1(it["prompt"]["question"]); a = norm1(it["answer"]["text"])
    if q in big:
        q_hits.append(it["id"])
    if q + a in big:
        qa_hits.append(it["id"])
    if q in tbig:
        q_train.append(it["id"])
# 판시사항 극성: 쟁점 글(질문 둘째 줄)이 원문째 binidx 에 있나(보존 문서는 빠졌어야)
issue_hits = []
for it in items:
    if it["task"] == "holding_polarity":
        issue = norm1(it["prompt"]["question"].split("\n", 1)[1])
        if issue in big:
            issue_hits.append(it["id"])
# 조문 맞히기: 정답 조 헤딩(제목 포함)이 법령 원문에 있는 것은 설계상 허용(원천 지식) — 수만 셈
head_hits = 0
for it in items:
    if it["task"] == "article_number":
        title = it["prompt"]["question"].split("「")[2].split("」")[0]
        if norm1(it["answer"]["text"] + title) in big:
            head_hits += 1
res["2_eval_keys_in_binidx"] = {"items": len(items), "question_hits": q_hits, "question_answer_hits": qa_hits,
                                "question_in_train_part": q_train, "holding_issue_text_hits": issue_hits,
                                "article_heading_in_cpt(허용)": head_hits}
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])
