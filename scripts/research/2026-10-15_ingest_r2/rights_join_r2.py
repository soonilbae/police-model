"""권리·실행 문맥·판례 조인 키 검사(독립, 제품 코드 import 없음).
실행: cd /tmp && python3 -I rights_join_r2.py --ids <6개> --out <rights_join.json> [--ing ..] [--corpus ..]
① manifest.rights: 행위 7개(distribute·download·evaluate·rag_index·serve_output·store·train) 정확히 그 집합이고 전부 "allow"(D2-0058 ②)
② resolved_config: source_review.pending_human_decision 가 false, params.rights 가 manifest.rights 와 같음
③ resolved_config 머리(주석 줄): 3줄 이하, argv·recipe·sha256·host·시각 없음 / 본문에 re_run_tool 없음 / logs/run_context.json 있고 files[] 밖(D2-0059 ①)
④ 판례: params.join.fields == ["사건종류코드"], 문서 metadata.src 에 법원종류코드 키 0, 사건종류코드 값이 data_prec manifest 와 전수 일치(빈 값은 null),
   measures join_unmatched·join_empty_values 가 내 계산과 같음(D2-0059 ④)
판정: FAIL 줄 수(0 이어야 통과)
"""
import sys, os, json, re, argparse
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ACTS = {"distribute", "download", "evaluate", "rag_index", "serve_output", "store", "train"}
BAD_HDR = re.compile(r"argv|recipe|sha256|host|\d{4}-\d{2}-\d{2}T|dotlist", re.I)


def cfg_parts(art):
    t = open(os.path.join(art, "resolved_config.yaml"), encoding="utf-8").read().split("\n")
    hdr = []
    for l in t:
        if l.lstrip().startswith("#"): hdr.append(l)
        elif l.strip(): break
    body = "\n".join(l for l in t if not l.lstrip().startswith("#"))
    try: b = json.loads(body)
    except Exception:  # noqa: BLE001
        import yaml; b = yaml.safe_load(body)
    return hdr, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ing", default="/DATA/police-model/output/ingest"); ap.add_argument("--corpus", default="/DATA/police-model/corpus")
    a = ap.parse_args(); ids = C.parse_ids(a.ids); R = {"artifacts": {}}; FAIL = []
    for name in C.NAMES:
        art = C.art_dir(a.ing, name, ids[name]); m = C.load(os.path.join(art, "manifest.json")); hdr, b = cfg_parts(art)
        rights = m.get("rights") or {}; sr = b.get("source_review")
        o = dict(dir=os.path.basename(art), content_id=m.get("content_id"), rights=rights, source_review=sr, header=hdr,
                 params_rights=(b.get("params") or {}).get("rights"), has_re_run_tool="re_run_tool" in b,
                 run_context=os.path.exists(os.path.join(art, "logs", "run_context.json")),
                 run_context_in_files=any(f["path"].startswith("logs/") for f in m.get("files", [])))
        def fail(msg): FAIL.append(f"{name}: {msg}")
        if set(rights) != ACTS: fail(f"rights 행위 집합 다름 {sorted(set(rights) ^ ACTS)}")
        if any(v != "allow" for v in rights.values()): fail(f"rights allow 아님 {{{', '.join(f'{k}={v}' for k, v in rights.items() if v != 'allow')}}}")
        if not isinstance(sr, dict) or sr.get("pending_human_decision") is not False: fail(f"source_review.pending_human_decision = {None if not isinstance(sr, dict) else sr.get('pending_human_decision')!r}")
        if o["params_rights"] is not None and o["params_rights"] != rights: fail("resolved_config params.rights ≠ manifest.rights")
        if len(hdr) > 3: fail(f"resolved_config 머리 {len(hdr)}줄(>3)")
        bad = [l for l in hdr if not l.startswith("# re-run:") and BAD_HDR.search(l)]  # re-run 줄은 고정 세 줄 중 하나(정체성 함수)
        if bad: fail(f"resolved_config 머리에 실행 문맥 {bad}")
        if o["has_re_run_tool"]: fail("resolved_config 본문에 re_run_tool")
        if not o["run_context"]: fail("logs/run_context.json 없음")
        if o["run_context_in_files"]: fail("logs/ 가 manifest.files[] 안(content_id 에 들어감)")
        R["artifacts"][name] = o
    # 판례 조인
    txt = C.art_dir(a.ing, "precedent-text", ids["precedent-text"]); _, b = cfg_parts(txt); tm = C.measures(txt)
    join = (b.get("params") or {}).get("join") or {}
    if join.get("fields") != ["사건종류코드"]: FAIL.append(f"precedent-text: join.fields = {join.get('fields')!r}")
    man = {}
    for ln in open(os.path.join(a.corpus, "lawcorpus/data_prec/manifest.jsonl"), encoding="utf-8"):
        x = json.loads(ln); man[str(int(str(x["판례일련번호"]).strip()))] = x
    c = Counter(); bad = []; srckeys = Counter()
    for p in C.shards(txt, "documents"):
        for d in C.zst_lines(p):
            s = d["metadata"]["src"]; k = str(int(s["판례정보일련번호"]))
            srckeys.update(kk for kk in s if kk.endswith("코드"))
            if "법원종류코드" in s: c["법원종류코드_key_present"] += 1
            if k not in man: c["unmatched_mine"] += 1; continue
            want = str(man[k].get("사건종류코드") or "").strip() or None
            if not want: c["empty_mine"] += 1
            if s.get("사건종류코드") != want:
                c["value_mismatch"] += 1
                if len(bad) < 5: bad.append((k, s.get("사건종류코드"), want))
            else: c["value_ok"] += 1
    R["precedent_join"] = dict(join=join, src_code_keys=dict(srckeys), **dict(c), mismatch_sample=bad,
                               measure_join_unmatched=tm.get("join_unmatched"), measure_join_empty_values=tm.get("join_empty_values"))
    if c["법원종류코드_key_present"]: FAIL.append(f"precedent-text: 문서 {c['법원종류코드_key_present']}건에 법원종류코드 키")
    if c["value_mismatch"]: FAIL.append(f"precedent-text: 사건종류코드 값이 data_prec 와 다름 {c['value_mismatch']}건 {bad}")
    if tm.get("join_unmatched") != c["unmatched_mine"]: FAIL.append(f"precedent-text: join_unmatched measure {tm.get('join_unmatched')} ≠ 내 계산 {c['unmatched_mine']}")
    if (tm.get("join_empty_values") or {}) != ({"사건종류코드": c["empty_mine"]} if c["empty_mine"] else {}) and tm.get("join_empty_values") != {"사건종류코드": c["empty_mine"]}:
        FAIL.append(f"precedent-text: join_empty_values measure {tm.get('join_empty_values')} ≠ 내 계산 {c['empty_mine']}")
    R["fail"] = FAIL
    json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for n, o in R["artifacts"].items(): print(f"{n:15s} {o['dir']} rights={sorted(set(o['rights'].values()))} pending={None if not isinstance(o['source_review'], dict) else o['source_review'].get('pending_human_decision')} 머리 {len(o['header'])}줄 run_context={o['run_context']}")
    print("판례 조인:", json.dumps({k: v for k, v in R["precedent_join"].items() if k != "join"}, ensure_ascii=False))
    for f in FAIL: print("FAIL", f)
    print(f"RIGHTS_JOIN_FAIL={len(FAIL)}")


if __name__ == "__main__":
    main()
