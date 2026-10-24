"""회차 2 원천 기준선(독립, 제품 코드 import 안 함) — ㉠ 실측.
실행: cd /tmp && python3 -I baseline_r2.py <corpus_dir> <out.json>
재는 것
  admrul: 레코드마다 현행여부·행정규칙ID·부칙 유무·별표단위 수 → 연혁 판(N) 집합과 그 판이 냈을 문서 수,
          현행 판(Y)이 내야 할 문서 수(main·addenda·annex). 판정 순서(스텁 → 파싱 실패 → 연혁 판)를 따라 겹침 제거.
  law:    레코드 수·부칙 유무·별표단위 수(기대 문서 수).
  precedent: parquet 레코드 수.
  data_prec 조인: manifest.jsonl 의 법원종류코드·사건종류코드 빈 값 수, HF 판례정보일련번호와 맞물리는 수.
  결함 A: 원천 문자열의 짝 없는 <table…> 이 있는 레코드와 그 현행여부(연혁 판이면 회차 2 에서 문서가 안 나와 해소 확인 불가).
"""
import sys, os, json, glob, re
from collections import Counter
from multiprocessing import Pool, set_start_method

OPEN = re.compile(r"<\s*table\b", re.I); CLOSE = re.compile(r"</\s*table\s*>", re.I)


def as_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


def leaves(o):
    if isinstance(o, dict):
        for v in o.values(): yield from leaves(v)
    elif isinstance(o, list):
        for v in o: yield from leaves(v)
    elif isinstance(o, str):
        yield o


def nonempty(v):
    if v is None: return False
    if isinstance(v, str): return bool(v.strip())
    return any(s.strip() for s in leaves(v))


def unpaired(j, keys):
    for k in keys:
        if j.get(k) is None: continue
        for s in leaves(j[k]):
            if OPEN.search(s) and len(OPEN.findall(s)) > len(CLOSE.findall(s)):
                return True
    return False


def adm_one(p):
    name = os.path.basename(p); size = os.path.getsize(p)
    try:
        raw = open(p, "rb").read()
        if raw.lstrip()[:1] != b"{":
            return dict(name=name, size=size, state="stub")
        j = json.loads(raw)["AdmRulService"]; info = j["행정규칙기본정보"]
    except Exception as e:  # noqa: BLE001
        return dict(name=name, size=size, state="parse_error", err=repr(e)[:120])
    bp = (j.get("별표") or {}).get("별표단위") if isinstance(j.get("별표"), dict) else None
    return dict(name=name, size=size, state="ok", seq=str(info.get("행정규칙일련번호") or "").strip(),
                rid=str(info.get("행정규칙ID") or "").strip(), cur=str(info.get("현행여부") or "").strip(),
                addenda=nonempty(j.get("부칙")), annex=len(as_list(bp)), unpaired=unpaired(j, ("조문", "조문내용", "부칙", "별표")))


def law_one(p):
    name = os.path.basename(p); size = os.path.getsize(p)
    try:
        j = json.load(open(p))["법령"]
    except Exception as e:  # noqa: BLE001
        return dict(name=name, size=size, state="parse_error", err=repr(e)[:120])
    bp = (j.get("별표") or {}).get("별표단위") if isinstance(j.get("별표"), dict) else None
    bu = (j.get("부칙") or {}).get("부칙단위") if isinstance(j.get("부칙"), dict) else None
    return dict(name=name, size=size, state="ok", key=j.get("법령키"), addenda=bool(as_list(bu)), annex=len(as_list(bp)),
                unpaired=unpaired(j, ("조문", "부칙", "별표")))


def main():
    set_start_method("fork")
    corpus, out = sys.argv[1:3]
    R = {"generated": "2026-10-15", "by": "data-engineer 회차 2 기준선(㉠ 원천 직접 실측, 제품 코드 import 없음)"}
    with Pool(48) as pool:
        A = pool.map(adm_one, sorted(glob.glob(os.path.join(corpus, "lawcorpus/admrul/raw/*.json"))), chunksize=50)
        L = pool.map(law_one, sorted(glob.glob(os.path.join(corpus, "lawcorpus/data/raw/*.json"))), chunksize=20)
    # ---- admrul ----
    st = Counter(a["state"] for a in A)
    ok = [a for a in A if a["state"] == "ok"]
    hist = [a for a in ok if a["cur"] != "Y"]          # 판정 순서: 스텁 → 파싱 실패 → 연혁 판(앞이 붙으면 뒤는 안 셈)
    keep = [a for a in ok if a["cur"] == "Y"]
    y_ids = {a["rid"] for a in keep}
    R["admrul"] = dict(
        files=len(A), bytes=sum(a["size"] for a in A), state=dict(st),
        현행여부=dict(Counter(a.get("cur") for a in ok)),
        history_records=len(hist), history_bytes=sum(a["size"] for a in hist),
        history_with_current_sibling=sum(1 for a in hist if a["rid"] in y_ids),
        history_docs_would_be=dict(main=len(hist), addenda=sum(a["addenda"] for a in hist), annex=sum(a["annex"] for a in hist)),
        expected_docs_register_only=dict(main=len(keep), addenda=sum(a["addenda"] for a in keep), annex=sum(a["annex"] for a in keep)),
        expected_docs_include=dict(main=len(ok), addenda=sum(a["addenda"] for a in ok), annex=sum(a["annex"] for a in ok)),
        history_seq=sorted(a["seq"] for a in hist), history_files=sorted(a["name"] for a in hist),
        unpaired_table_records=[(a["seq"], a["name"], a["cur"]) for a in ok if a["unpaired"]],
        parse_error_names=[a["name"] for a in A if a["state"] == "parse_error"], stub_names=[a["name"] for a in A if a["state"] == "stub"],
    )
    # ---- law ----
    okl = [x for x in L if x["state"] == "ok"]
    R["law"] = dict(files=len(L), bytes=sum(x["size"] for x in L), state=dict(Counter(x["state"] for x in L)),
                    expected_docs=dict(main=len(okl), addenda=sum(x["addenda"] for x in okl), annex=sum(x["annex"] for x in okl)),
                    unpaired_table_records=[x["key"] for x in okl if x["unpaired"]])
    # ---- precedent + data_prec ----
    import pyarrow.parquet as pq
    pf = sorted(glob.glob(os.path.join(corpus, "lawcorpus/hf_joonhok/data/train-*.parquet")))
    ids = []
    for f in pf: ids += pq.read_table(f, columns=["판례정보일련번호"]).column(0).to_pylist()
    man = [json.loads(l) for l in open(os.path.join(corpus, "lawcorpus/data_prec/manifest.jsonl"), encoding="utf-8")]
    by = Counter(str(m.get("판례일련번호")) for m in man)
    mk = {str(m.get("판례일련번호")): m for m in man}
    idset = {str(i) for i in ids}
    matched = [mk[i] for i in idset if i in mk]
    R["precedent"] = dict(files=len(pf), bytes=sum(os.path.getsize(f) for f in pf), records=len(ids), unique_ids=len(idset),
                          expected_docs=dict(precedent=len(ids)))
    R["data_prec_join"] = dict(
        manifest_rows=len(man), manifest_dup_keys=sum(1 for v in by.values() if v > 1),
        법원종류코드_empty_all_rows=sum(1 for m in man if not str(m.get("법원종류코드") or "").strip()),
        사건종류코드_empty_all_rows=sum(1 for m in man if not str(m.get("사건종류코드") or "").strip()),
        hf_ids_matched=len(matched), hf_ids_unmatched=len(idset - set(mk)),
        matched_법원종류코드_nonempty=sum(1 for m in matched if str(m.get("법원종류코드") or "").strip()),
        matched_사건종류코드_empty=sum(1 for m in matched if not str(m.get("사건종류코드") or "").strip()),
        matched_사건종류코드_values=dict(Counter(str(m.get("사건종류코드")) for m in matched).most_common()),
    )
    json.dump(R, open(out, "w"), ensure_ascii=False, indent=1)
    s = {k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if not (isinstance(vv, list) and len(vv) > 10)}) for k, v in R.items()}
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
