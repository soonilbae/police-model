"""hwp2md 산출물(md_docs) 독립 점검 — data-engineer, 2026-10-23. 읽기만(산출물·raw·text·corpus), 쓰기는 --out 아래만.

사용:
  uv run --offline --frozen python -I scripts/research/2026-10-23_hwp2md/c_check_artifact.py \
      --artifact output/hwp2md/<이름>/<id12> [--raw <raw_files 산출물 디렉터리>] [--text <text_jsonl 산출물 디렉터리>] \
      [--frame work/research/2026-10-23_hwp2md/pilot_frame.jsonl] [--truth work/research/2026-10-23_hwp2md/truth_census.jsonl] \
      [--corpus corpus] [--out work/research/2026-10-23_hwp2md/check_<id12>] [--workers 1,16,32]

산출(--out 아래): report.json(①~⑥ 수치 전부), sample_diff.jsonl(①), doc_ratios.jsonl(②), violations.jsonl(④), eyeball.txt(⑤), stdout 요약.
판정 규칙의 정본은 계약(docs/tools/hwp2md.md, types.toml md_docs) — 여기 함수는 그 문장을 도구 코드와 독립으로 다시 쓴 것.
"""
from __future__ import annotations

import argparse, glob, io, json, os, re, statistics as st, sys, unicodedata
from collections import Counter, defaultdict

import yaml
import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/DATA/police-model"
CAND_FORMATS = ("hwp", "hwpx", "hml", "docx", "xlsx")
FAIL3 = ("encrypted", "conversion_timeout", "conversion_error")
EXCL = FAIL3 + ("near_empty",)

# ───────────────────────── 읽기 ─────────────────────────
def zlines(path):
    with open(path, "rb") as f:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
            if l.strip():
                yield json.loads(l)

def read_shards(art, sub):
    return [r for f in sorted(glob.glob(os.path.join(art, sub, "shard_*.jsonl.zst"))) for r in zlines(f)]

def read_resolved(art):
    with open(os.path.join(art, "resolved_config.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)

def find_artifact(content_id, output_root):
    for p in glob.glob(os.path.join(output_root, "*", "*", "*", "manifest.json")):
        try:
            if json.load(open(p, encoding="utf-8")).get("content_id") == content_id:
                return os.path.dirname(p)
        except Exception:
            pass
    return None

def read_timing(art):
    p = os.path.join(art, "logs", "timing.tsv")
    out = {}
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            k, _, v = l.rstrip("\n").partition("\t")
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out

def dotget(obj, path):
    cur = obj
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur

# ───────────────────────── ① 고르기 재현(계약 §2.2·§11.2, 도구와 독립) ─────────────────────────
def eligible_rows(rows, input_select):
    """§2.2 — ingest_format: format ∈ 목록 ∧ exclude_reason null ∧ canonical; route: convert true ∧ route hwp2md."""
    if input_select == "route":
        return [r for r in rows if (r.get("triage") or {}).get("convert") is True and (r.get("triage") or {}).get("route") == "hwp2md"]
    return [r for r in rows if r.get("format") in CAND_FORMATS and (r.get("triage") or {}).get("exclude_reason") is None
            and (r.get("triage") or {}).get("canonical") is True]

def prefix_index(docs_by_id):
    """id → 그 id 자신과 `<id>:` 로 이어 붙은 하위 문서들(계약 §11.2 ③ text_rule — 규칙 단위 근사, D2-0184)."""
    idx = defaultdict(list)
    for did, d in docs_by_id.items():
        idx[did].append(d)
        for i, ch in enumerate(did):
            if ch == ":" and i > 0:  # 부모 문서가 없어도(연혁 판) 하위는 셈
                idx[did[:i]].append(d)
    return idx

def _match(row, w, docs_by_id, pidx=None):
    field, values = w["field"], [str(v) for v in w["values"]]
    if field.startswith("raw."):
        v = dotget(row, field[4:])
        return v is not None and str(v) in values
    if field.startswith("text_rule."):
        if pidx is None:
            pidx = prefix_index(docs_by_id)
        for did in row.get("attached_to") or []:
            for d in pidx.get(did, []):
                v = dotget(d, field[10:])
                if v is not None and str(v) in values:
                    return True
        return False
    if field.startswith("text."):
        for did in row.get("attached_to") or []:
            d = docs_by_id.get(did)
            if d is not None:
                v = dotget(d, field[5:])
                if v is not None and str(v) in values:
                    return True
        return False
    raise ValueError(f"모르는 field {field}")

def select_pilot(rows, docs_by_id, strata):
    """§11.2 — 층 차례, 층마다 아직 안 뽑힌 sha256 중 where 전부 만족을 order 순으로 count(+이월)개, 모자람은 다음 층으로.
    같은 sha256 이 여러 행이면 id 오름차순 첫 행(계약 미명시 — 차이 나면 sha256 으로도 대조). 반환 [(row, stratum, rank)], by_stratum."""
    used = set(); out = []; carry = 0; by = {}
    pidx = prefix_index(docs_by_id) if any(w["field"].startswith("text_rule.") for s in strata for w in s.get("where", [])) else None
    for s in strata:
        want = int(s.get("count", 0)) + carry
        order = s.get("order", "sha256")
        key = (lambda r: (r["sha256"], r["id"])) if order == "sha256" else (lambda r: (-int(r["size"]), r["sha256"], r["id"]))
        pool = sorted((r for r in rows if r["sha256"] not in used and all(_match(r, w, docs_by_id, pidx) for w in s.get("where", []))), key=key)
        n = 0
        for r in pool:
            if n >= want:
                break
            if r["sha256"] in used:
                continue
            used.add(r["sha256"]); n += 1
            out.append((r, s["name"], n))
        by[s["name"]] = {"count": int(s.get("count", 0)), "want": want, "picked": n, "spilled_to_next": want - n}
        carry = want - n
    return out, by

def select_sample_plain(rows, n=None, fraction=None):
    """§11.1 — NFC path 의 sha256(UTF-8) 오름차순 앞 N 개."""
    import hashlib, math
    k = n if n is not None else max(1, math.ceil(fraction * len(rows)))
    key = lambda r: hashlib.sha256(unicodedata.normalize("NFC", r["path"]).encode("utf-8")).hexdigest()
    return sorted(rows, key=key)[:k]

FRAME_TO_CONTRACT = {
    "hwp.A_police_biA": "hwp_police_attach", "hwp.B_police": "hwp_police", "hwp.C_biA": "hwp_attach", "hwp.D_rest": "hwp_rest",
    "hwpx.A_police_biA": "hwpx_police_attach", "hwpx.B_police": "hwpx_police", "hwpx.C_biA": "hwpx_attach", "hwpx.D_rest": "hwpx_rest",
    "x.hwp_is_zip": "hwp_as_hwpx", "x.hwpx_is_ole": "hwpx_as_hwp5", "x.hwp_is_hwp3": "hwp_unknown", "x.hwp_is_hml": "hwp_text",
    "x.drm": "drm_candidates", "x.hml": "hml", "x.docx": "docx", "x.xlsx": "xlsx", "x.hwp_largest": "hwp_largest", "x.hwpx_largest": "hwpx_largest",
}

_PIDX = {}

def diff_reason(row, frame_row, truth_row, docs_by_id):
    """틀과 계약 고르기가 갈린 행의 까닭 후보(여럿일 수 있음)."""
    rs = []
    rule_biA = _match(row, {"field": "text_rule.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}, docs_by_id, _PIDX.get(id(docs_by_id)))
    if frame_row is not None and frame_row.get("biA_docs") and not rule_biA:
        rs.append("틀은 별표 문서 단위로 「본문이 첨부에만」을 봄, 계약 규칙 단위 조건에 들지 않음")
    if frame_row is None and rule_biA:
        rs.append("계약 text_rule 은 규칙 단위 근사 — 그 규칙의 첨부 전부가 해당(틀은 그 별표에 연결된 파일만)")
    k = (truth_row or {}).get("truth", {}).get("kind")
    if k in ("drm",) or (row.get("magic") == "unknown" and k == "hwp3"):
        rs.append(f"계약은 ingest magic 만 봄(magic={row.get('magic')}, 실제={k}) — 틀은 앞 바이트로 HWP3·DRM 을 가름")
    if not rs:
        rs.append("틀에 없는 파일 — 층 몫·이월·정렬 차이" if frame_row is None else
                  "계약이 고르지 않은 틀 파일 — 층 몫·이월·정렬 차이" if row is frame_row or row.get("stratum") else "층 순서·이월 차이로 다른 층에 듦")
    return rs

def check_sample(selected_ids, rows_by_id, docs_by_id, params, frame, truth_by_id):
    res = {}
    sample = params.get("sample"); pilot = params.get("pilot")
    el = eligible_rows(list(rows_by_id.values()), params.get("input_select", "route"))
    res["eligible_rows"] = len(el); res["eligible_bytes"] = sum(int(r["size"]) for r in el)
    _PIDX[id(docs_by_id)] = prefix_index(docs_by_id)
    if pilot and pilot.get("strata"):
        picked, by = select_pilot(el, docs_by_id, pilot["strata"])
        res["mode"] = "pilot"; res["repro_by_stratum"] = by
    elif sample:
        picked = [(r, "plain", i + 1) for i, r in enumerate(select_sample_plain(el, n=sample.get("value") if sample.get("mode") == "files" else None,
                                                                               fraction=sample.get("value") if sample.get("mode") == "fraction" else None))]
        res["mode"] = "plain_sample"
    else:
        picked = [(r, "full", 0) for r in el]; res["mode"] = "full"
    repro_ids = {r["id"] for r, _, _ in picked}
    repro_sha = {r["sha256"] for r, _, _ in picked}
    tool_ids = set(selected_ids)
    tool_sha = {rows_by_id[i]["sha256"] for i in tool_ids if i in rows_by_id}
    res["tool_selected"] = len(tool_ids); res["repro_selected"] = len(repro_ids)
    res["tool_minus_repro_ids"] = sorted(tool_ids - repro_ids)[:50]; res["repro_minus_tool_ids"] = sorted(repro_ids - tool_ids)[:50]
    res["id_sets_equal"] = tool_ids == repro_ids; res["sha_sets_equal"] = tool_sha == repro_sha
    res["sample_bytes_repro"] = sum(int(r["size"]) for r, _, _ in picked)
    stratum_of = {r["id"]: s for r, s, _ in picked}
    diffs = []
    if frame is not None:
        fr_by_sha = {f["sha256"]: f for f in frame}
        fr_strata = Counter(FRAME_TO_CONTRACT.get(f["stratum"], f["stratum"]) for f in frame)
        rp_strata = Counter(stratum_of.values())
        res["frame_vs_repro_by_stratum"] = {s: {"frame": fr_strata.get(s, 0), "contract": rp_strata.get(s, 0)} for s in sorted(set(fr_strata) | set(rp_strata))}
        inter = repro_sha & set(fr_by_sha)
        res["frame_rows"] = len(frame); res["overlap_by_sha"] = len(inter)
        same_stratum = sum(1 for r, s, _ in picked if r["sha256"] in fr_by_sha and FRAME_TO_CONTRACT.get(fr_by_sha[r["sha256"]]["stratum"]) == s)
        res["overlap_same_stratum"] = same_stratum
        for r, s, k in picked:
            f = fr_by_sha.get(r["sha256"])
            if f is None or FRAME_TO_CONTRACT.get(f["stratum"]) != s:
                diffs.append({"side": "contract_only" if f is None else "stratum_differs", "id": r["id"], "contract_stratum": s,
                              "frame_stratum": f and f["stratum"], "reasons": diff_reason(r, f, truth_by_id.get(r["id"]), docs_by_id)})
        for sha, f in fr_by_sha.items():
            if sha not in repro_sha:
                row = rows_by_id.get(f["id"]) or f
                diffs.append({"side": "frame_only", "id": f["id"], "frame_stratum": f["stratum"],
                              "reasons": diff_reason(row, f, truth_by_id.get(f["id"]), docs_by_id)})
        res["diff_reason_counts"] = Counter(x for d in diffs for x in d["reasons"])
    return res, diffs, stratum_of

# ───────────────────────── 본문 계측(계약 문장 그대로) ─────────────────────────
PAGE_MARK = re.compile(r'<!-- page: (\d+)(?: label=("(?:[^"\\]|\\.)*"))? -->\n')
FIG_MARK = re.compile(r"<!-- figure: (\d+) -->")
TAG = re.compile(r"<[^>]+>")

def table_spans(md):
    """최상위 <table …>…</table> 범위(중첩 깊이 추적)."""
    spans = []; depth = 0; start = None
    for m in re.finditer(r"<table[\s>]|</table>", md):
        if m.group(0).startswith("</"):
            depth -= 1
            if depth == 0 and start is not None:
                spans.append((start, m.end())); start = None
            if depth < 0:
                depth = 0
        else:
            if depth == 0:
                start = m.start()
            depth += 1
    return spans

def unescape_html(s):
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")

def body_chars(md, unescape=False):
    """md 에서 쪽 표식·그림 자리 표시·HTML 표 태그를 뺀 공백 아닌 글자 수. unescape=True 면 표 안 엔티티를 한 글자로."""
    s = PAGE_MARK.sub("", md); s = FIG_MARK.sub("", s)
    out = []; last = 0
    for a, b in table_spans(s):
        out.append(s[last:a]); cell = TAG.sub(" ", s[a:b]); out.append(unescape_html(cell) if unescape else cell); last = b
    out.append(s[last:])
    return sum(1 for ch in "".join(out) if not ch.isspace())

def nonspace(s):
    return sum(1 for ch in s if not ch.isspace())

# ───────────────────────── ④ 규약 ─────────────────────────
def _bad_char(ch):
    o = ord(ch)
    return (o < 32 and ch not in "\n\t") or 0x7F <= o <= 0x9F or o in (0xFFFE, 0xFFFF) or 0xD800 <= o <= 0xDFFF

def walk_strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(k, f"{path}.<key>")
            yield from walk_strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f"{path}[{i}]")

ABS_PAT = re.compile(r"(/DATA/|/home/|/tmp/|/root/|[A-Za-z]:\\\\)")
HANGUL = re.compile(r"^[가-힣]+$")

def check_record(r, near_empty_chars=None, abs_extra=()):
    v = []
    def bad(code, detail=""):
        v.append({"id": r.get("id"), "code": code, "detail": str(detail)[:200]})
    md = r.get("md")
    if not isinstance(md, str):
        bad("md_not_str"); return v
    sid = r.get("source_id") or ""
    if not (sid.startswith("raw:") and r.get("id") == "md:" + sid[4:]):
        bad("id_derivation", f"{r.get('id')} vs {sid}")
    for p, s in walk_strings(r):
        if not unicodedata.is_normalized("NFC", s):
            bad("not_nfc", p)
        if any(_bad_char(ch) for ch in s):
            bad("control_char", f"{p}: {[hex(ord(c)) for c in s if _bad_char(c)][:5]}")
        if ABS_PAT.search(s) or any(x and x in s for x in abs_extra):
            bad("absolute_path", f"{p}: {s[:120]}")
    jamo = sum(1 for ch in md if 0x1100 <= ord(ch) <= 0x11FF)  # 조합형 자모(NFD 한글의 흔적)
    if jamo:
        bad("conjoining_jamo", jamo)
    tri = r.get("triage") or {}; flags = tri.get("flags") or []; ex = tri.get("exclude_reason")
    if ex is not None and ex not in flags:
        bad("exclude_not_in_flags", ex)
    if (ex in FAIL3) != ("failure" in r and r["failure"] is not None):
        bad("failure_iff_fail3", ex)
    if ex in FAIL3 and (md != "" or r.get("page_map") or r.get("pages_total") is not None):
        bad("fail_record_not_empty", ex)
    q = r.get("quality") or {}
    bc = q.get("body_chars")
    if ex not in FAIL3:
        b1, b2 = body_chars(md), body_chars(md, unescape=True)
        if bc not in (b1, b2):
            bad("body_chars_recount", f"recorded {bc} vs strict {b1} / unescaped {b2}")
        if near_empty_chars is not None and bc is not None:
            if ex == "near_empty" and not bc < near_empty_chars:
                bad("near_empty_rule", bc)
            if ex is None and not bc >= near_empty_chars:
                bad("not_flagged_near_empty", bc)
    # 쪽 표식 = page_map
    marks = list(PAGE_MARK.finditer(md)); pm = r.get("page_map") or []
    pt = r.get("pages_total"); pe = r.get("pages_excluded") or []
    expect = (pt - len(pe)) if isinstance(pt, int) else 0
    if not (len(marks) == len(pm) == expect):
        bad("markers_vs_page_map", f"markers {len(marks)} page_map {len(pm)} pages_total-excluded {expect}")
    else:
        for k, (m, e) in enumerate(zip(marks, pm)):
            if e.get("start_char") != m.end() or int(m.group(1)) != e.get("page"):
                bad("marker_offset", f"k={k} mark_end={m.end()} start={e.get('start_char')} page={e.get('page')}/{m.group(1)}"); break
            nxt = marks[k + 1].start() if k + 1 < len(marks) else len(md)
            if e.get("end_char") != nxt:
                bad("page_end_char", f"k={k} end={e.get('end_char')} expect {nxt}"); break
        if marks and marks[0].start() != 0:
            bad("text_before_first_marker", marks[0].start())
    if r.get("page_basis") == "none" and (marks or pm or pt is not None):
        bad("basis_none_but_pages")
    L = len(md)
    for name in ("tables", "figures", "outline"):
        for it in r.get(name) or []:
            s, e = it.get("start_char"), it.get("end_char")
            if not (isinstance(s, int) and isinstance(e, int) and 0 <= s <= e <= L):
                bad(f"{name}_offset_range", it); break
    for it in r.get("page_parts") or []:
        a = it.get("anchor_char")
        if a is not None and not (0 <= a <= L):
            bad("page_parts_anchor_range", a); break
    tops = table_spans(md); tl = r.get("tables") or []
    if len(tops) != len(tl):
        bad("top_tables_vs_tables_list", f"md {len(tops)} list {len(tl)}")
    else:
        for (a, b), t in zip(tops, tl):
            if (t.get("start_char"), t.get("end_char")) != (a, b):
                bad("table_span_mismatch", f"{t.get('start_char')},{t.get('end_char')} vs {a},{b}"); break
    etc = q.get("engine_table_count")
    if etc is not None and ex not in FAIL3 and etc != len(tops):
        bad("engine_table_count", f"engine {etc} md {len(tops)}")
    figs = [int(m.group(1)) for m in FIG_MARK.finditer(md)]
    if figs != list(range(1, len(figs) + 1)) or len(figs) != len(r.get("figures") or []):
        bad("figures", f"marks {figs[:5]}… list {len(r.get('figures') or [])}")
    if q.get("engine_image_count") is not None and ex not in FAIL3 and q["engine_image_count"] != len(figs):
        bad("engine_image_count", f"{q['engine_image_count']} vs {len(figs)}")
    # 띄어쓰기 소실(어절 평균 길이 > 4.5) — 표·표식 밖 한글 어절
    plain = TAG.sub(" ", FIG_MARK.sub(" ", PAGE_MARK.sub("", md)))
    toks = [t for t in plain.split() if HANGUL.match(t)]
    if len(toks) >= 50 and st.mean(len(t) for t in toks) > 4.5:
        bad("spacing_loss_suspect", round(st.mean(len(t) for t in toks), 2))
    return v

def check_order(records):
    ids = [r.get("id") for r in records]
    v = []
    if ids != sorted(ids):
        v.append({"id": None, "code": "order_by_id", "detail": "문서 순서 ≠ id 오름차순"})
    dup = [k for k, n in Counter(ids).items() if n > 1]
    if dup:
        v.append({"id": None, "code": "id_unique", "detail": dup[:10]})
    return v

# ───────────────────────── ②③ 수지·비율 ─────────────────────────
def size_bucket(n):
    n = int(n)
    return "<32K" if n < 32768 else "<128K" if n < 131072 else "<1M" if n < 2**20 else "<10M" if n < 10 * 2**20 else "<100M" if n < 100 * 2**20 else ">=100M"

def qtl(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))] if xs else None

def balance(records, rows_by_id, measures, truth_by_id, stratum_of, near_empty_chars, timing, timeout):
    rep = {}; ratios = []
    ex = Counter((r.get("triage") or {}).get("exclude_reason") for r in records)
    rep["records"] = len(records); rep["exclude_reason_counts_recount"] = {str(k): v for k, v in ex.items()}
    led = measures.get("hwp2md.ledger") or {}
    rep["ledger"] = led
    chk = {}
    if led:
        nsel = led.get("rows_not_selected") or {}
        chk["rows_in = Σnot_selected + sampled_out + selected"] = led.get("rows_in") == sum(nsel.values()) + (led.get("rows_sampled_out") or 0) + (led.get("rows_selected") or 0)
        chk["rows_selected = documents_emitted = records"] = led.get("rows_selected") == led.get("documents_emitted") == len(records)
        de = led.get("documents_excluded") or {}
        chk["emitted = ok + Σexcluded"] = led.get("documents_emitted") == (led.get("documents_ok") or 0) + sum(de.values())
        chk["ok = records without exclude"] = led.get("documents_ok") == ex.get(None, 0)
        chk["excluded by reason = records"] = all(de.get(k, 0) == ex.get(k, 0) for k in EXCL)
    erc = measures.get("hwp2md.exclude_reason_counts")
    if erc is not None:
        chk["measure exclude_reason_counts = records"] = all(erc.get(k, 0) == ex.get(k, 0) for k in EXCL)
    dbf = measures.get("hwp2md.documents_by_format")
    if dbf is not None:
        rc = defaultdict(Counter)
        for r in records:
            f = (rows_by_id.get(r["source_id"]) or {}).get("format"); e = (r.get("triage") or {}).get("exclude_reason")
            rc[f]["selected"] += 1; rc[f][e or "ok"] += 1
        chk["measure documents_by_format = records"] = all(all(dbf.get(f, {}).get(k, 0) == c.get(k, 0) for k in ("selected", "ok") + EXCL) for f, c in rc.items())
    rep["closure_checks"] = chk
    in_bytes = sum(int((rows_by_id.get(r["source_id"]) or {}).get("size", 0)) for r in records)
    out_chars = sum((r.get("quality") or {}).get("body_chars") or 0 for r in records)
    rep["input_bytes"] = in_bytes; rep["output_body_chars"] = out_chars
    smp = measures.get("hwp2md.sample") or {}
    if smp:
        rep["measure_bytes_sampled"] = smp.get("bytes_sampled"); rep["bytes_match_measure"] = smp.get("bytes_sampled") == in_bytes
    # 문서별 비율
    for r in records:
        row = rows_by_id.get(r["source_id"]) or {}; t = (truth_by_id.get(r["source_id"]) or {}).get("truth") or {}
        q = r.get("quality") or {}; tri = r.get("triage") or {}
        bc = q.get("body_chars") or 0
        parts = sum(nonspace(p.get("text") or "") for p in r.get("page_parts") or [])
        src = t.get("text_nonspace")
        d = {"id": r["id"], "source_id": r["source_id"], "format": row.get("format"), "magic": row.get("magic"), "kind": t.get("kind"),
             "stratum": stratum_of.get(r["source_id"]), "size": row.get("size"), "exclude_reason": tri.get("exclude_reason"), "flags": tri.get("flags"),
             "failure_code": (r.get("failure") or {}).get("code"), "engine_path": q.get("engine_path"), "body_chars": bc, "page_parts_chars": parts,
             "src_chars": src, "ratio": round(bc / src, 4) if src else None, "ratio_with_parts": round((bc + parts) / src, 4) if src else None,
             "src_tables_top": t.get("tables_top"), "src_tables_all": t.get("tables_all"), "out_tables": len(r.get("tables") or []),
             "tool_source_chars": q.get("source_chars"), "tool_source_tables": q.get("source_tables"),
             "seconds": timing.get(r["source_id"], timing.get(r["id"]))}
        ratios.append(d)
    ok = [d for d in ratios if d["exclude_reason"] is None]
    rs = [d["ratio"] for d in ok if d["ratio"] is not None]
    rep["ratio_ok_docs"] = {"n": len(rs), "p01": qtl(rs, .01), "p05": qtl(rs, .05), "p50": qtl(rs, .5), "p95": qtl(rs, .95), "p99": qtl(rs, .99),
                            "buckets": Counter("<0.5" if x < .5 else "0.5-0.9" if x < .9 else "0.9-1.1" if x <= 1.1 else "1.1-2" if x < 2 else ">=2" for x in rs)}
    rep["ratio_outliers"] = [{k: d[k] for k in ("id", "format", "kind", "ratio", "ratio_with_parts", "src_chars", "body_chars", "src_tables_top", "out_tables")}
                             for d in sorted(ok, key=lambda d: d["ratio"] if d["ratio"] is not None else 1)
                             if d["ratio"] is not None and (d["ratio"] < .9 or d["ratio"] > 1.1)][:40]
    tt = [d for d in ok if d["src_tables_top"] is not None]
    rep["tables_preserved_docs"] = {"n": len(tt), "equal_top": sum(d["out_tables"] == d["src_tables_top"] for d in tt),
                                    "out_more": sum(d["out_tables"] > d["src_tables_top"] for d in tt), "out_fewer": sum(d["out_tables"] < d["src_tables_top"] for d in tt),
                                    "src_tables_top_sum": sum(d["src_tables_top"] for d in tt), "out_tables_sum": sum(d["out_tables"] for d in tt)}
    tf = [d for d in ratios if d["tool_source_chars"] is not None and d["src_chars"] is not None]
    rep["tool_truth_vs_mine"] = {"n": len(tf), "chars_equal": sum(d["tool_source_chars"] == d["src_chars"] for d in tf),
                                 "tables_equal": sum(d["tool_source_tables"] == d["src_tables_top"] or d["tool_source_tables"] == d["src_tables_all"] for d in tf),
                                 "differ_ids": [d["id"] for d in tf if d["tool_source_chars"] != d["src_chars"]][:20]}
    # ③ 비율
    def rate(ds):
        n = len(ds)
        c = Counter(d["exclude_reason"] or "ok" for d in ds)
        return {"n": n, **{k: c.get(k, 0) for k in ("ok",) + EXCL}, "success_rate": round(c.get("ok", 0) / n, 4) if n else None}
    rep["by_format"] = {f: rate([d for d in ratios if d["format"] == f]) for f in sorted({d["format"] for d in ratios}, key=str)}
    rep["by_stratum"] = {s: rate([d for d in ratios if d["stratum"] == s]) for s in sorted({d["stratum"] for d in ratios}, key=str)}
    ne = [d for d in ratios if d["exclude_reason"] == "near_empty"]
    th = near_empty_chars if near_empty_chars is not None else 50
    rep["near_empty_split_recount"] = {"source_short": sum(1 for d in ne if d["src_chars"] is not None and d["src_chars"] < th),
                                      "source_long": sum(1 for d in ne if d["src_chars"] is not None and d["src_chars"] >= th),
                                      "source_unknown": sum(1 for d in ne if d["src_chars"] is None)}
    rep["near_empty_split_measure"] = measures.get("hwp2md.near_empty_split")
    rep["engine_failures_vs_source_short"] = {"fail3": sum(1 for d in ratios if d["exclude_reason"] in FAIL3),
                                             "fail3_with_source_long": sum(1 for d in ratios if d["exclude_reason"] in FAIL3 and (d["src_chars"] or 0) >= th)}
    rep["failure_codes_recount"] = Counter(d["failure_code"] for d in ratios if d["failure_code"])
    rep["failure_codes_measure"] = measures.get("hwp2md.failure_codes")
    fl = Counter(f for d in ratios for f in (d["flags"] or []))
    nrhwp = sum(1 for d in ratios if d["format"] in ("hwp", "hwpx", "hml"))
    rep["flags"] = dict(fl)
    rep["pages_unmapped_rate_rhwp"] = round(fl.get("pages_unmapped", 0) / nrhwp, 4) if nrhwp else None
    rep["partial_result"] = fl.get("partial_result", 0); rep["layout_line_breaks"] = fl.get("layout_line_breaks", 0)
    rep["engine_paths_recount"] = Counter(d["engine_path"] for d in ratios)
    secs = [v for v in timing.values()]
    rep["timing_recount"] = {"n": len(secs), "p50": qtl(secs, .5), "p90": qtl(secs, .9), "p99": qtl(secs, .99), "max": max(secs) if secs else None,
                             "over_half_timeout": sum(1 for x in secs if timeout and x > timeout / 2)}
    rep["timing_measure"] = measures.get("hwp2md.timing")
    rep["timing_ids_unmatched"] = sum(1 for d in ratios if d["seconds"] is None)
    return rep, ratios

# ───────────────────────── ⑥ 외삽 ─────────────────────────
def extrapolate(ratios, truth_rows, workers, input_select="ingest_format"):
    """형식×크기 구간별 표본 파일당 시간 중앙값(없으면 형식 중앙값) × 모집단 그 칸의 파일 수. 병렬은 단순 나눗셈 + 최대 한 파일 하한."""
    pop = Counter(); popf = Counter()
    for c in truth_rows:
        if c.get("canonical") and not c.get("exclude_reason") and c.get("format") in CAND_FORMATS:
            pop[(c["format"], size_bucket(c["size"]))] += 1; popf[c["format"]] += 1
    cell = defaultdict(list); fmt = defaultdict(list)
    for d in ratios:
        if d["seconds"] is not None:
            cell[(d["format"], size_bucket(d["size"]))].append(d["seconds"]); fmt[d["format"]].append(d["seconds"])
    total = 0.0; rows = []; uncovered = 0
    for (f, b), n in sorted(pop.items()):
        if cell.get((f, b)):
            per = st.median(cell[(f, b)]); src = "cell_median"
        elif fmt.get(f):
            per = st.median(fmt[f]); src = "format_median"
        else:
            per = None; src = "no_sample"; uncovered += n
        rows.append({"format": f, "bucket": b, "population": n, "sample_n": len(cell.get((f, b), [])), "sec_per_file": per, "basis": src,
                     "seconds": round(per * n, 1) if per is not None else None})
        total += (per or 0) * n
    mean_total = sum(st.mean(fmt[f]) * popf[f] for f in popf if fmt.get(f))
    mx = max((d["seconds"] for d in ratios if d["seconds"] is not None), default=0)
    return {"cells": rows, "serial_seconds_median_based": round(total, 1), "serial_seconds_mean_based": round(mean_total, 1),
            "population_files_without_sample": uncovered,
            "wall_seconds_by_workers": {str(w): round(max(total / w, mx), 1) for w in workers},
            "assumption": "파일별 독립·완전 병렬(w 워커가 늘 바쁨), 한 파일 최대 시간이 하한; 중앙값 기준은 꼬리(시간 초과)를 과소, 평균 기준은 표본 치우침(틀은 경찰·첨부·거대 파일 과대)을 그대로 반영"}

# ───────────────────────── ⑤ 눈 점검 목록 ─────────────────────────
def eyeball(records, ratios, corpus_rel, per_stratum=2, nchars=1500):
    by = defaultdict(list)
    rat = {d["id"]: d for d in ratios}
    for r in records:
        by[rat[r["id"]]["stratum"]].append(r)
    out = []
    for s in sorted(by, key=str):
        for r in sorted(by[s], key=lambda r: r["id"])[:per_stratum]:
            d = rat[r["id"]]
            out.append("=" * 100)
            out.append(f"[층 {s}] {r['id']}")
            out.append(f"원천: corpus/{corpus_rel.get(r['source_id'], '?')}  형식 {d['format']}/{d['magic']} 실제 {d['kind']}  크기 {d['size']}")
            out.append(f"판정 {d['exclude_reason']} flags {d['flags']} 실패 {d['failure_code']} 경로 {d['engine_path']}")
            out.append(f"글자 본문 {d['body_chars']} / 원문 {d['src_chars']} (비 {d['ratio']}, page_parts 포함 {d['ratio_with_parts']})  표 산출 {d['out_tables']} / 원문 최상위 {d['src_tables_top']}·전부 {d['src_tables_all']}")
            out.append(f"page_parts {Counter(p.get('role') for p in r.get('page_parts') or [])}  figures {len(r.get('figures') or [])}  pages {r.get('pages_total')} basis {r.get('page_basis')}")
            out.append("── md 앞 %d자 ──" % nchars)
            out.append(r["md"][:nchars])
            out.append("── 원문 대조 메모(사람이 채움): 문단 경계 [ ] 표 [ ] 누름틀 [ ] PUA [ ] 머리말·각주 [ ] 잘림·되풀이 [ ] 기타:")
    return "\n".join(out) + "\n"

# ───────────────────────── 실행 ─────────────────────────
def run(args):
    art = os.path.abspath(args.artifact)
    man = json.load(open(os.path.join(art, "manifest.json"), encoding="utf-8"))
    meas = json.load(open(os.path.join(art, "measures.json"), encoding="utf-8"))
    rc = read_resolved(art); params = rc.get("params", rc)
    out_root = os.path.abspath(args.output_root)
    raw_dir = args.raw or find_artifact(next((p["content_id"] for p in man.get("parents", []) if p.get("role") == "raw"), None)
                                        or (params.get("raw") or {}).get("content_id"), out_root)
    if not raw_dir:
        sys.exit("raw_files 산출물을 찾지 못함 — --raw 로 주라")
    text_dir = args.text
    if not text_dir and params.get("text"):
        text_dir = find_artifact(params["text"].get("content_id"), out_root)
    rows = read_shards(raw_dir, "index"); rows_by_id = {r["id"]: r for r in rows}
    docs_by_id = {d["id"]: d for d in read_shards(text_dir, "documents")} if text_dir else {}
    records = read_shards(art, "documents")
    frame = [json.loads(l) for l in open(args.frame, encoding="utf-8")] if args.frame and os.path.exists(args.frame) else None
    truth_rows = [json.loads(l) for l in open(args.truth, encoding="utf-8")] if args.truth and os.path.exists(args.truth) else []
    truth_by_id = {c["id"]: c for c in truth_rows}
    out = args.out or os.path.join(ROOT, "work/research/2026-10-23_hwp2md", "check_" + os.path.basename(art))
    os.makedirs(out, exist_ok=True)
    report = {"artifact": os.path.relpath(art, ROOT) if art.startswith(ROOT) else art, "raw": raw_dir, "text": text_dir,
              "content_id": man.get("content_id"), "type": man.get("type")}
    # ①
    s1, diffs, stratum_of = check_sample([r["source_id"] for r in records], rows_by_id, docs_by_id, params, frame, truth_by_id)
    report["1_sample"] = s1
    report["1_sample"]["measure_sample_by_stratum"] = (meas.get("hwp2md.sample") or {}).get("by_stratum")
    # ②③
    timing = read_timing(art)
    s2, ratios = balance(records, rows_by_id, meas, truth_by_id, stratum_of, params.get("near_empty_chars"), timing, params.get("timeout_seconds"))
    report["2_3_balance_rates"] = s2
    # ④
    viol = check_order(records)
    extra = [x for x in (os.path.abspath(args.corpus), out_root, os.path.join(ROOT, "work")) if x]
    for r in records:
        viol += check_record(r, params.get("near_empty_chars"), abs_extra=extra)
    for name in ("resolved_config.yaml", "measures.json"):
        txt = open(os.path.join(art, name), encoding="utf-8").read()
        if ABS_PAT.search(txt):
            viol.append({"id": None, "code": "absolute_path_file", "detail": name})
    for p in glob.glob(os.path.join(art, "logs", "*")):
        if os.path.basename(p) != "run_context.json" and os.path.isfile(p) and ABS_PAT.search(open(p, encoding="utf-8", errors="replace").read()):
            viol.append({"id": None, "code": "absolute_path_file", "detail": os.path.relpath(p, art)})
    report["4_conventions"] = {"violations": len(viol), "by_code": Counter(v["code"] for v in viol)}
    # ⑤
    corpus_rel = {r["id"]: r.get("path_on_disk") or r.get("path") for r in rows}
    open(os.path.join(out, "eyeball.txt"), "w", encoding="utf-8").write(eyeball(records, ratios, corpus_rel))
    # ⑥
    report["6_extrapolation"] = extrapolate(ratios, truth_rows, [int(w) for w in args.workers.split(",")])
    report["6_extrapolation"]["measure_extrapolated_full"] = meas.get("hwp2md.extrapolated_full")
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=lambda o: dict(o) if isinstance(o, Counter) else str(o))
    for name, data in (("sample_diff.jsonl", diffs), ("doc_ratios.jsonl", ratios), ("violations.jsonl", viol)):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            for d in data:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
    summary(report, out)
    return report, diffs, ratios, viol

def summary(rep, out):
    s1 = rep["1_sample"]; s2 = rep["2_3_balance_rates"]; s4 = rep["4_conventions"]; s6 = rep["6_extrapolation"]
    print(f"── 산출물 {rep['artifact']} ({rep['type']}) → {out}")
    print(f"① 고르기 {s1['mode']}: 도구 {s1['tool_selected']} · 재현 {s1['repro_selected']} · id 같음 {s1['id_sets_equal']} · sha 같음 {s1['sha_sets_equal']}")
    if "frame_rows" in s1:
        print(f"   틀 {s1['frame_rows']} 와 겹침(sha) {s1['overlap_by_sha']} · 같은 층 {s1['overlap_same_stratum']} · 까닭 {dict(s1['diff_reason_counts'])}")
    print(f"② 수지: 문서 {s2['records']} · 장부 검사 {s2['closure_checks']} · 입력 {s2['input_bytes']} B → 본문 {s2['output_body_chars']} 자")
    print(f"   글자비(성공 문서) {s2['ratio_ok_docs']} · 표 {s2['tables_preserved_docs']} · 도구 원문 계측 대 내 계측 {s2['tool_truth_vs_mine']}")
    print(f"③ 형식별 {s2['by_format']}")
    print(f"   빈 결과 갈래 재셈 {s2['near_empty_split_recount']} (measure {s2['near_empty_split_measure']}) · 실패 {dict(s2['failure_codes_recount'])}")
    print(f"   flags {s2['flags']} · pages_unmapped 비율 {s2['pages_unmapped_rate_rhwp']} · 시간 {s2['timing_recount']}")
    print(f"④ 규약 위반 {s4['violations']} {dict(s4['by_code'])}")
    print(f"⑥ 외삽 한 줄 {s6['serial_seconds_median_based']}초(중앙값)/{s6['serial_seconds_mean_based']}초(평균) · 워커별 {s6['wall_seconds_by_workers']} · 표본 없는 모집단 {s6['population_files_without_sample']}")

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--raw"); ap.add_argument("--text")
    ap.add_argument("--frame", default=os.path.join(ROOT, "work/research/2026-10-23_hwp2md/pilot_frame.jsonl"))
    ap.add_argument("--truth", default=os.path.join(ROOT, "work/research/2026-10-23_hwp2md/truth_census.jsonl"))
    ap.add_argument("--corpus", default=os.path.join(ROOT, "corpus"))
    ap.add_argument("--output-root", default=os.path.join(ROOT, "output"))
    ap.add_argument("--out"); ap.add_argument("--workers", default="1,16,32")
    return run(ap.parse_args(argv))

if __name__ == "__main__":
    main()
