"""c_check_artifact.py 를 합성 입력으로만 시험(양성·음성 대조). 실제 corpus·output 은 읽지 않음.
실행: uv run --offline --frozen python -I scripts/research/2026-10-23_hwp2md/c_check_synthetic_test.py
작업 디렉터리: work/research/2026-10-23_hwp2md/_synthetic/ (매번 지우고 다시 만듦)
"""
import copy, io, json, os, shutil, sys, unicodedata
import zstandard
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c_check_artifact as C

BASE = "/DATA/police-model/work/research/2026-10-23_hwp2md/_synthetic"

def wz(path, recs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs).encode("utf-8")
    open(path, "wb").write(zstandard.ZstdCompressor().compress(data))

def row(i, fmt, magic, size, sha, att, ex=None, canon=True):
    return {"id": f"raw:lawcorpus/admrul/files/{i:03d}/{i}.{fmt}", "path": f"lawcorpus/admrul/files/{i:03d}/{i}.{fmt}", "format": fmt, "magic": magic,
            "size": size, "sha256": sha, "attached_to": att, "origin": {"dataset": "admrul", "subtype": "attach", "path": ""},
            "triage": {"canonical": canon, "canonical_of": None, "convert": None, "route": None, "exclude_reason": ex, "flags": [ex] if ex else [], "dup_group": None}}

def doc(i, org, ex):
    return {"id": f"admrul:{i}", "text": "# x", "source": "admrul", "metadata": {"src": {"소관부처명": org}, "triage": {"exclude_reason": ex, "flags": [ex] if ex else []}}}

def make_md(pages, table_on=None, figure_on=None):
    """쪽 목록(글) → md·page_map·tables·figures·body_chars (계약 모양 그대로)."""
    md = ""; pm = []; tables = []; figs = []
    for k, txt in enumerate(pages, 1):
        md += f"<!-- page: {k} -->\n"; s = len(md)
        md += txt
        if table_on == k:
            md += "\n\n"; a = len(md); md += "<table><tr><td>칸 하나</td><td>A&amp;B</td></tr></table>"; tables.append({"n": 1, "page": k, "start_char": a, "end_char": len(md), "rows": 1, "cols": 2, "cells": 2, "merged_cells": 0, "nested": 0})
        if figure_on == k:
            md += "\n\n"; a = len(md); md += "<!-- figure: 1 -->"; figs.append({"n": 1, "page": k, "start_char": a, "end_char": len(md)})
        md += "\n\n"
        pm.append({"page": k, "label": None, "start_char": s, "end_char": None})
    for k in range(len(pm)):
        pm[k]["end_char"] = (md.index(f"<!-- page: {k + 2} -->") if k + 1 < len(pm) else len(md))
    return md, pm, tables, figs

def record(r, pages, table_on=None, figure_on=None, ex=None, failure=None):
    rec = {"id": "md:" + r["id"][4:], "source_id": r["id"], "extractor": {"tool": "hwp2md", "engine": "rhwp", "engine_version": "v0.8.7"},
           "pages_excluded": [], "triage": {"flags": [ex] if ex else [], "exclude_reason": ex}}
    if ex in C.FAIL3:
        rec.update(md="", page_basis="none", pages_total=None, page_map=[], quality={"body_chars": 0, "engine_table_count": 0, "engine_image_count": 0}, failure=failure)
        return rec
    md, pm, tb, fg = make_md(pages, table_on, figure_on)
    rec.update(md=md, page_basis="rhwp-layout", pages_total=len(pages), page_map=pm, tables=tb, figures=fg,
               quality={"body_chars": C.body_chars(md), "engine_table_count": len(tb), "engine_image_count": len(fg), "engine_path": "doclang",
                        "source_chars": None, "source_tables": None})
    return rec

def build(variant):
    d = os.path.join(BASE, variant); shutil.rmtree(d, ignore_errors=True)
    raw_d, text_d, art = os.path.join(d, "out/ingest/admrul-raw/aaaaaaaaaaaa"), os.path.join(d, "out/ingest/admrul-text/bbbbbbbbbbbb"), os.path.join(d, "out/hwp2md/admrul-md/cccccccccccc")
    rows = [
        row(1, "hwp", "ole", 1000, "11", ["admrul:1"]),      # 경찰청 ∩ main body_in_attachment
        row(2, "hwp", "ole", 2000, "22", ["admrul:11"]),     # 경찰청 — admrul:11x:… 는 하위 문서가 아님(접두 경계)
        row(3, "hwp", "ole", 3000, "33", ["admrul:2"]),      # 기타
        row(4, "hwp", "ole", 4000, "33", ["admrul:2"]),      # 같은 sha256 — 한 번만
        row(5, "hwp", "ole", 9000, "55", ["admrul:2"]),      # 가장 큼
        row(6, "hwpx", "zip", 500, "66", ["admrul:2"]),
        row(7, "hwpx", "zip", 600, "77", ["admrul:9"]),      # 문서 없는 연혁 판
        row(8, "hwp", "html", 151, "88", ["admrul:2"], ex="response_stub"),
        row(9, "pdf", "pdf", 700, "99", ["admrul:2"], canon=False),
        row(10, "docx", "zip", 800, "aa", ["admrul:2"]),
    ]
    docs = [doc(1, "경찰청", None), doc(2, "국토교통부", None), doc(3, "경찰청", None), doc(11, "경찰청", None)]
    docs.append({"id": "admrul:1:annex:별표:000100", "text": "# 별표", "source": "admrul", "metadata": {"src": {"소관부처명": "경찰청"}, "triage": {"exclude_reason": "body_in_attachment", "flags": ["body_in_attachment"]}}})
    docs.append({"id": "admrul:11x:annex:별표:000100", "text": "# 접두만 같은 남", "source": "admrul", "metadata": {"src": {}, "triage": {"exclude_reason": "body_in_attachment", "flags": ["body_in_attachment"]}}})
    docs.sort(key=lambda d: d["id"])
    wz(os.path.join(raw_d, "index/shard_000000.jsonl.zst"), rows)
    json.dump({"content_id": "merkle:sha256:raw", "type": "raw_files", "parents": []}, open(os.path.join(raw_d, "manifest.json"), "w"))
    wz(os.path.join(text_d, "documents/shard_000000.jsonl.zst"), docs)
    json.dump({"content_id": "merkle:sha256:text", "type": "text_jsonl", "parents": []}, open(os.path.join(text_d, "manifest.json"), "w"))
    strata = [
        {"name": "hwp_police_attach", "count": 2, "where": [{"field": "raw.format", "values": ["hwp"]}, {"field": "raw.magic", "values": ["ole"]},
                                                           {"field": "text.metadata.src.소관부처명", "values": ["경찰청"]}, {"field": "text_rule.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}]},
        {"name": "hwp_police", "count": 0, "where": [{"field": "raw.format", "values": ["hwp"]}, {"field": "text.metadata.src.소관부처명", "values": ["경찰청"]}]},
        {"name": "hwp_rest", "count": 1, "where": [{"field": "raw.format", "values": ["hwp"]}, {"field": "raw.magic", "values": ["ole"]}]},
        {"name": "hwpx_rest", "count": 2, "where": [{"field": "raw.format", "values": ["hwpx"]}]},
        {"name": "hwp_largest", "count": 1, "order": "size_desc", "where": [{"field": "raw.format", "values": ["hwp"]}]},
        {"name": "docx", "count": 1, "where": [{"field": "raw.format", "values": ["docx"]}]},
    ]
    # 기대: police_attach → 1(이월 1) · police(0+1) → 2 · rest → 3(sha 33, id 3 이 4 보다 앞) · hwpx → 6,7 · largest → 5 · docx → 10
    want = {1: "hwp_police_attach", 2: "hwp_police", 3: "hwp_rest", 6: "hwpx_rest", 7: "hwpx_rest", 5: "hwp_largest", 10: "docx"}
    by = {i: r for i, r in ((int(r["path"].rsplit("/", 1)[1].split(".")[0]), r) for r in rows)}
    recs = [
        record(by[1], ["제1조(목적) 이 규칙은 경찰 업무의 처리 절차를 정함을 목적으로 한다. " * 2, "제2조(정의) 이 규칙에서 쓰는 말의 뜻은 다음과 같다."], table_on=2),
        record(by[2], ["가나다라마바사 아자차카타파하 " * 5], figure_on=1),
        record(by[3], ["짧"], ex="near_empty"),
        record(by[5], ["큰 문서 본문 " * 20, "둘째 쪽"], table_on=1),
        record(by[6], [], ex="encrypted", failure={"code": "DRM_PROTECTED", "detail": "문서 보안"}),
        record(by[7], ["연혁 판 첨부 본문 글자 " * 8]),
        record(by[10], ["워드 문서 본문 " * 10]),
    ]
    for r in recs:
        if r["source_id"] == by[10]["id"]:  # docx = 쪽 없음
            r.update(page_basis="none", pages_total=None); r["md"] = C.PAGE_MARK.sub("", r["md"]); r["page_map"] = []
            r["quality"]["body_chars"] = C.body_chars(r["md"])
    if variant == "defects":
        recs[0]["md"] = unicodedata.normalize("NFD", recs[0]["md"])                  # not_nfc (+ 오프셋 어긋남)
        recs[1]["quality"]["body_chars"] += 1                                         # body_chars_recount
        recs[3]["page_map"][0]["end_char"] -= 1                                       # page_end_char
        recs[3]["quality"]["engine_table_count"] = 3                                  # engine_table_count (쪽 반복 표)
        recs[4]["failure"]["detail"] = "/DATA/police-model/corpus/x.hwpx 열기 실패"   # absolute_path
        recs[5]["md"] += "\x07"; recs[5]["quality"]["body_chars"] = C.body_chars(recs[5]["md"])  # control_char
        recs.pop(6)                                                                   # 고른 행이 산출에 없음
        recs.reverse()                                                                # order_by_id
    else:
        recs.sort(key=lambda r: r["id"])
    os.makedirs(os.path.join(art, "logs"), exist_ok=True)
    wz(os.path.join(art, "documents/shard_000000.jsonl.zst"), recs)
    params = {"raw": {"ref": "x", "content_id": "merkle:sha256:raw", "path": "<output>/ingest/admrul-raw/aaaaaaaaaaaa"},
              "text": {"ref": "y", "content_id": "merkle:sha256:text", "path": "<output>/ingest/admrul-text/bbbbbbbbbbbb"},
              "input_select": "ingest_format", "engine": "rhwp", "timeout_seconds": 60, "near_empty_chars": 50,
              "sample": {"mode": "files", "value": 7}, "pilot": {"strata": strata}}
    open(os.path.join(art, "resolved_config.yaml"), "w", encoding="utf-8").write("# pmodel resolved_config\n" + json.dumps({"command": "convert", "params": params}, ensure_ascii=False, indent=1))
    json.dump({"content_id": "merkle:sha256:md", "type": "md_docs", "parents": [{"content_id": "merkle:sha256:raw", "role": "raw"}]}, open(os.path.join(art, "manifest.json"), "w"))
    ex = {}
    for r in recs:
        e = r["triage"]["exclude_reason"]
        if e: ex[e] = ex.get(e, 0) + 1
    meas = {"hwp2md.ledger": {"rows_in": 10, "rows_not_selected": {"format_not_routed": 1, "raw_excluded": 1, "noncanonical": 0}, "rows_sampled_out": 1,
                              "rows_selected": 7, "documents_emitted": 7, "documents_ok": 5,
                              "documents_excluded": {"encrypted": 1, "conversion_timeout": 0, "conversion_error": 0, "near_empty": 1}},
            "hwp2md.exclude_reason_counts": ex, "hwp2md.sample": {"bytes_sampled": sum(by[i]["size"] for i in want)},
            "hwp2md.timing": {"p50": 0.01}, "hwp2md.near_empty_split": {"source_short": 1, "source_long": 0, "source_unknown": 0}}
    json.dump(meas, open(os.path.join(art, "measures.json"), "w"), ensure_ascii=False)
    open(os.path.join(art, "logs/timing.tsv"), "w").write("".join(f"{r['source_id']}\t{0.01 * (k + 1)}\n" for k, r in enumerate(recs)))
    truth = os.path.join(d, "truth.jsonl")
    with open(truth, "w", encoding="utf-8") as f:
        for i, r in by.items():
            if r["format"] in C.CAND_FORMATS:
                f.write(json.dumps({"id": r["id"], "format": r["format"], "size": r["size"], "canonical": r["triage"]["canonical"], "exclude_reason": r["triage"]["exclude_reason"],
                                    "truth": {"kind": "hwp5", "text_nonspace": 1 if i == 3 else 20, "tables_top": 1 if i in (1, 5) else 0, "tables_all": 1 if i in (1, 5) else 0}}, ensure_ascii=False) + "\n")
    frame = os.path.join(d, "frame.jsonl")
    with open(frame, "w", encoding="utf-8") as f:
        f.write(json.dumps({"id": by[1]["id"], "sha256": "11", "stratum": "hwp.A_police_biA", "biA_docs": ["admrul:1:annex:별표:000100"]}, ensure_ascii=False) + "\n")
        f.write(json.dumps({"id": by[2]["id"], "sha256": "22", "stratum": "hwp.C_biA", "biA_docs": ["admrul:3:annex:별표:000100"]}, ensure_ascii=False) + "\n")
    return art, raw_d, text_d, truth, frame, want, by

def main():
    ok = True
    def expect(cond, msg):
        nonlocal ok
        print(("통과 " if cond else "실패 ") + msg)
        ok = ok and cond
    # 순수 함수 단위
    md, pm, tb, fg = make_md(["가 나", "다"], table_on=1, figure_on=2)
    expect(C.body_chars(md) == len("가나") + len("칸하나A&amp;B") + 1 and C.body_chars(md, unescape=True) == 2 + len("칸하나A&B") + 1, "body_chars 두 셈법")
    expect(C.table_spans("<table><tr><td><table></table></td></tr></table> x <table></table>") == [(0, 48), (51, 66)], "최상위 표 범위(중첩)")
    for variant in ("clean", "defects"):
        art, raw_d, text_d, truth, frame, want, by = build(variant)
        rep, diffs, ratios, viol = C.main(["--artifact", art, "--raw", raw_d, "--text", text_d, "--truth", truth, "--frame", frame,
                                           "--corpus", os.path.join(BASE, "corpus"), "--output-root", os.path.join(BASE, variant, "out"),
                                           "--out", os.path.join(BASE, variant, "check")])
        s1 = rep["1_sample"]; codes = set(rep["4_conventions"]["by_code"])
        rows_ = C.read_shards(raw_d, "index"); docs_ = {d["id"]: d for d in C.read_shards(text_d, "documents")}
        strata_ = C.read_resolved(art)["params"]["pilot"]["strata"]
        picked_, _ = C.select_pilot(C.eligible_rows(rows_, "ingest_format"), docs_, strata_)
        got = {r["id"]: s for r, s, _ in picked_}
        expect(s1["repro_selected"] == 7 and got == {by[i]["id"]: s for i, s in want.items()}, f"[{variant}] 층 고르기 재현 = 손 계산(이월·같은 sha·size_desc·연혁 판) {got}")
        bys = s1["repro_by_stratum"]
        expect(bys["hwp_police_attach"]["spilled_to_next"] == 1 and bys["hwp_police"]["picked"] == 1, f"[{variant}] 모자람 이월")
        expect(not C._match(by[2], {"field": "text_rule.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}, docs_) and
               C._match(by[1], {"field": "text_rule.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}, docs_) and
               not C._match(by[1], {"field": "text.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}, docs_), f"[{variant}] text_rule = 본문+「id:」 하위(접두 경계 지킴), text = 본문만")
        if variant == "clean":
            expect(s1["id_sets_equal"], "[clean] 도구 고른 집합 = 재현")
            expect(rep["4_conventions"]["violations"] == 0, f"[clean] 규약 위반 0 (실제 {dict(rep['4_conventions']['by_code'])})")
            expect(all(rep["2_3_balance_rates"]["closure_checks"].values()), f"[clean] 장부 보존식 {rep['2_3_balance_rates']['closure_checks']}")
            expect(rep["2_3_balance_rates"].get("bytes_match_measure") is True, "[clean] 표본 바이트 = measure")
            expect(rep["2_3_balance_rates"]["near_empty_split_recount"] == {"source_short": 1, "source_long": 0, "source_unknown": 0}, "[clean] 빈 결과 갈래")
        else:
            expect(not s1["id_sets_equal"] and by[10]["id"] in s1["repro_minus_tool_ids"], "[defects] 빠진 레코드 잡음")
            for c in ("not_nfc", "body_chars_recount", "page_end_char", "engine_table_count", "absolute_path", "control_char", "order_by_id"):
                expect(c in codes, f"[defects] {c} 잡음")
            expect(not all(rep["2_3_balance_rates"]["closure_checks"].values()), "[defects] 장부 보존식 깨짐 잡음")
        expect(os.path.getsize(os.path.join(BASE, variant, "check", "eyeball.txt")) > 0, f"[{variant}] 눈 점검 목록 씀")
        expect(rep["6_extrapolation"]["serial_seconds_median_based"] > 0, f"[{variant}] 외삽 수 나옴")
    print("전체", "통과" if ok else "실패")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
