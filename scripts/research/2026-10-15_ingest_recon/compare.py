"""measures.json ↔ 독립 검사 결과 대조표. 실행: cd /tmp && python3 -I compare.py <output/ingest> <work_dir>"""
import sys, os, glob, json
ing, W = sys.argv[1:3]
PICK = dict(x.split("=") for x in os.environ.get("INGEST_PICK", "").split(",") if x)  # 예: law-raw=70e142620dc2,...
def m(name):
    d = glob.glob(os.path.join(ing, name, PICK.get(name, "*"), "measures.json")); assert len(d) == 1, d
    return os.path.basename(os.path.dirname(d[0])), {k.split(".", 1)[1]: v for k, v in json.load(open(d[0])).items()}
def J(p):
    p = os.path.join(W, p); return json.load(open(p)) if os.path.exists(p) else {}
raw = J("raw_recon.json")
rows = []
for src in ("law", "precedent", "admrul"):
    rid, rm = m(f"{src}-raw"); tid, tm = m(f"{src}-text"); ts = J(f"{src}-text.json"); sr = J(f"src_recon.{src}.json"); rr = raw.get(src, {})
    def row(what, measure, mine, note=""): rows.append((src, what, measure, mine, "OK" if measure == mine else "DIFF", note))
    row("raw 행", rm["raw_entries"], rr.get("rows"))
    row("입력 파일", tm["input_files"], rr.get("disk_files"))
    row("입력 바이트", tm["input_bytes"], rr.get("disk_bytes"))
    row("문서 수", tm["documents"], ts.get("docs"))
    row("문서 id 유일", True, ts.get("unique_ids") == ts.get("docs"))
    row("id 순서", True, ts.get("order_ok"))
    row("documents_by_kind", tm["documents_by_kind"], ts.get("kinds"))
    row("text_chars", tm["text_chars"], ts.get("st", {}).get("chars"))
    row("dup_groups", tm["dup_groups"], ts.get("dup_groups")); row("dup_documents", tm["dup_documents"], ts.get("dup_docs"))
    ex = {}
    for k, v in ts.get("exclude", {}).items(): ex[k.split("|")[1]] = ex.get(k.split("|")[1], 0) + v
    row("exclude_reason_counts", tm["exclude_reason_counts"], ex)
    row("NFC 아닌 text", 0, ts.get("st", {}).get("text_not_nfc", 0)); row("NFC 아닌 metadata", 0, ts.get("nfc_meta_bad"))
    row("결합 자모(NFD 한글)", 0, ts.get("st", {}).get("conjoining_jamo_chars", 0))
    row("헤딩 깊이≥4", 0, ts.get("st", {}).get("heading_depth_ge4", 0))
    row("HTML 주석(울타리 밖)", 0, ts.get("st", {}).get("html_comment", 0))
    row("닫히지 않은 울타리", 0, ts.get("st", {}).get("unclosed_fence_docs", 0))
    row("GFM 표 열 불일치", 0, ts.get("st", {}).get("gfm_tables_colmismatch", 0))
    row("끝 공백 줄", 0, ts.get("st", {}).get("trailing_ws_lines", 0))
    row("render 결측", 0, ts.get("st", {}).get("render_bad", 0))
    row("본문 꼬리표(울타리 밖)", 0 if src != "precedent" else "n/a", ts.get("st", {}).get("amend_tags", 0))
    row("본문 꼬리표(울타리 안)", "n/a", ts.get("st", {}).get("amend_tag_in_code_lines", 0))
    row("nfc_changed_records", tm["nfc_changed_records"], sr.get("nfc_changed_rendered_fields", sr.get("nfc_changed_docs")))
    row("한글 결손(음절)", 0, sr.get("hangul_deficit_total")); row("결손 레코드", 0, sr.get("records_with_deficit"))
    fm = ts.get("foreign_mine", {}); fs = tm["dialect_foreign_syntax"]
    row("dialect_foreign_syntax(내 정의, 줄)", fs, fm, "정의 차이 허용(내 것은 렌더 결과 기준)")
for r in rows: print(" | ".join(str(x) if not isinstance(x, dict) else json.dumps(x, ensure_ascii=False) for x in r))
