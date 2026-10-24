"""회차 2 검사 결과 모음 → 판정표 한 장. 실행: python3 -I verdict_r2.py <결과 디렉터리> [<비교 기준 디렉터리(예: smoke_v2)>]
결과 디렉터리에는 run_r2.sh 가 낸 baseline_r2.json(상위)·recon.json·content.json·unpaired.json·rights_join.json 이 있다.
"""
import sys, os, json

W = sys.argv[1]; REF = sys.argv[2] if len(sys.argv) > 2 else None


def J(d, n):
    p = os.path.join(d, n) if d else None
    return json.load(open(p, encoding="utf-8")) if p and os.path.exists(p) else None


rc, ct, up, rj = (J(W, n) for n in ("recon.json", "content.json", "unpaired.json", "rights_join.json"))
base = J(os.path.dirname(W.rstrip("/")), "baseline_r2.json") or J(W, "baseline_r2.json")
rf = {n: J(REF, n) for n in ("recon.json", "content.json", "unpaired.json", "rights_join.json")} if REF else {}
rows = []


def row(item, value, ok, ref=None, note=""):
    rows.append((("통과" if ok else "실패") if ok is not None else "정보", item, value, "" if ref is None else ref, note))


if rc:
    row("수지 대사: 설명되지 않는 감소", rc["unexplained_decrease"], rc["unexplained_decrease"] == 0, (rf.get("recon.json") or {}).get("unexplained_decrease"),
        json.dumps({k: v for k, v in rc["unexplained_by"].items() if v}, ensure_ascii=False))
    row("설명된 감소", json.dumps(rc["explained"], ensure_ascii=False), None)
    hb = base["admrul"]["history_records"] if base else None
    a = rc["sources"]["admrul"]
    row("연혁 판: 기준선(원천 현행여부≠Y) / raw noncurrent 행 / measures records_history_excluded",
        f"{hb} / {a.get('noncurrent_rows')} / {next((m['measure'] for m in rc['measure_mismatch'] if m['what'].startswith('records_history_excluded') and m['source']=='admrul'), hb)}",
        hb == a.get("noncurrent_rows") and not any(m["what"].startswith("records_history_excluded") for m in rc["measure_mismatch"]))
    row("measures ↔ 내 계산 불일치", len(rc["measure_mismatch"]), not rc["measure_mismatch"], len((rf.get("recon.json") or {}).get("measure_mismatch", [])) if rf.get("recon.json") else None,
        json.dumps(rc["measure_mismatch"], ensure_ascii=False)[:400])
    row("새는 것(연혁 판 문서·허용 밖 exclude·집합 불일치)", len(rc["leaks"]), not rc["leaks"], None, json.dumps(rc["leaks"], ensure_ascii=False)[:400])
    row("기대보다 많은 문서", json.dumps(rc["surplus"], ensure_ascii=False), not rc["surplus"])
    for s, o in rc["sources"].items():
        row(f"{s} 문서 by_kind / 기대", f"{o['docs']['by_kind']} / {o['docs']['expected']}", None)
if ct:
    for s, o in ct.items():
        r0 = ((rf.get("content.json") or {}).get(s) or {})
        row(f"{s} 한글 결손(음절·레코드)", f"{o['hangul_deficit_total']}·{o['hangul_deficit_records']}", o["hangul_deficit_total"] == 0, f"{r0.get('hangul_deficit_total')}·{r0.get('hangul_deficit_records')}" if r0 else None,
            "빠진 글자 " + json.dumps(o.get("deficit_missing_chars", {}), ensure_ascii=False)[:300])
        row(f"{s} 한자 결손(글자·레코드)", f"{o['hanja_deficit_total']}·{o['hanja_deficit_records']}", o["hanja_deficit_total"] == 0, f"{r0.get('hanja_deficit_total')}" if r0 else None)
        row(f"{s} 글자 비 아래 꼬리(중앙값/2 미만)", o["ratio_low_tail_n"], None, r0.get("ratio_low_tail_n") if r0 else None, f"중앙값 {o['ratio_median']}")
        b = o["box"]; b0 = r0.get("box") or {}
        if s != "precedent":
            nv = b.get("not_verbatim_by", {})
            row(f"{s} 괘선(줄 단위·정보): 산출에 없는 박스 줄(GFM 변환 포함)", nv.get("absent", 0), None, (b0.get("not_verbatim_by") or {}).get("absent") if b0 else None, f"원천 박스 줄 {b['src_box_lines']}, 레코드 {b.get('absent_records')}")
            row(f"{s} 괘선(줄 단위): 안쪽 패딩만 달라진 박스 줄", nv.get("padding_changed", 0), nv.get("padding_changed", 0) == 0, (b0.get("not_verbatim_by") or {}).get("padding_changed") if b0 else None)
            row(f"{s} 괘선: 앞 공백만 달라진 박스 줄(공통 들여쓰기 제거 추정)", nv.get("lead_ws_only", 0), None, (b0.get("not_verbatim_by") or {}).get("lead_ws_only") if b0 else None, "줄 단위라 같은 모양 테두리로 오귀속될 수 있음 — 판정은 아래 구간 단위")
            row(f"{s} 괘선(정보): 박스 글자 결손(조건부 GFM 변환분은 계약상 정상)", b["box_char_deficit_total"], None, b0.get("box_char_deficit_total") if b0 else None)
            row(f"{s} 괘선: 울타리 밖 박스 줄 / GFM 구분줄", f"{b.get('box_lines_outside_fence', 0)} / {b.get('gfm_sep_lines', 0)}", None,
                f"{b0.get('box_lines_outside_fence', 0)} / {b0.get('gfm_sep_lines', 0)}" if b0 else None, "본문 속 괘선 문자·HTML 표 유래일 수 있음 — 표본 확인")
for s in ("law", "admrul"):
    g = J(W, f"seg_{s}.json")
    if not g: continue
    seg = g["segments"]; agg = {}
    for k, v in seg.items():
        if k.endswith("|lines"): continue
        top, cat = k.split("|"); agg.setdefault(cat, {})[top] = f"{v}구간/{seg.get(k + '|lines', 0)}줄"
    for cat, ok_cat, note in (("verbatim_in_fence", None, "원문 그대로 + 코드 울타리 안(D2-0058 ① 정상)"), ("gfm", None, "조건부 GFM 변환(ingest.md §4.1 정상)"),
                              ("paragraph", False, "박스 표가 빈 줄 사이 문단으로 풀림·줄머리 공백 사라짐(울타리 밖)"), ("dedent", False, "줄머리 공백만 다름(목록 들여쓰기 추가 또는 strip, 울타리 밖일 수 있음)"),
                              ("list_prefix_in_fence", None, "목록 안 블록: 2d+2 접두를 떼면 원문 그대로 + 울타리 안(판 4 계약 정상)"),
                              ("verbatim_outside_fence", False, "원문 그대로지만 울타리 밖(별표 밖 표는 판 4 계약상 울타리 안이어야)"),
                              ("list_prefix_outside_fence", False, "목록 접두를 떼면 원문이지만 울타리 밖"), ("other", None, "변형·하네스 한계(산문 줄 분할) — 표본 seg_*.json")):
        v = agg.get(cat)
        if v is None and ok_cat is None: continue
        row(f"{s} 괘선 구간: {cat}", json.dumps(v or {}, ensure_ascii=False), (not v) if ok_cat is False else None, None, note)
if up:
    lost = up["admrul"]["lost_snippets"] + up["law"]["lost_snippets"]
    row("결함 A: 짝 없는 <table 뒤 글자열 손실", f"{lost}개 ({up['admrul']['lost_records']}레코드, 그 레코드 한글 결손 {up['admrul']['hangul_deficit_in_these_records']})", lost == 0,
        (lambda u: f"{u['admrul']['lost_snippets']}개 ({u['admrul']['lost_records']}레코드, {u['admrul']['hangul_deficit_in_these_records']}음절)" if u else None)(rf.get("unpaired.json")),
        f"제외돼 확인 불가 {up['admrul']['excluded_not_checkable']}")
if rj:
    row("권리·pending·머리·run_context·판례 조인", len(rj["fail"]), not rj["fail"], len((rf.get("rights_join.json") or {}).get("fail", [])) if rf.get("rights_join.json") else None, "; ".join(rj["fail"])[:400])
    pj = rj["precedent_join"]
    row("판례 조인 키", f"join.fields={pj['join'].get('fields')} 법원종류코드 키 {pj.get('법원종류코드_key_present', 0)} 값 일치 {pj.get('value_ok', 0)} 불일치 {pj.get('value_mismatch', 0)} 빈 값 {pj.get('empty_mine', 0)}", None)
w = max(len(r[1]) for r in rows)
for r in rows:
    print(f"[{r[0]}] {r[1]:<{w}} | {r[2]}" + (f" | 판 2: {r[3]}" if r[3] != "" else "") + (f" | {r[4]}" if r[4] else ""))
fails = sum(1 for r in rows if r[0] == "실패")
print(f"VERDICT fail_rows={fails} unexplained_decrease={rc['unexplained_decrease'] if rc else 'n/a'}")
