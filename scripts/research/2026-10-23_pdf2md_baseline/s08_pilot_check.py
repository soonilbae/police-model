"""pdf2md 사전 파일럿 산출 검사(data-engineer, 2026-10-23) — 산출물·output/ 은 읽기만. 결론이 아니라 「결함 목록 + 등급 비교 사실」을 낸다.

실행: python3 -I s08_pilot_check.py [--root <output 뿌리> ...] [--art <산출물 디렉터리> ...] [--out <결과 디렉터리>]
  기본 --root /DATA/police-model/output/pdf2md (두 번째 실행을 빈 출력 자리에 냈으면 그 뿌리도 --root 로 더 줌)
  산출물 = <root>/<이름>/<id>/manifest.json 이 있는 디렉터리 중 type = md_docs (manifest 는 마지막 쓰기 — 없으면 미완으로 건너뜀)
입력(읽기만): 선정 목록 recipes/police/pilots/pdf2md_pilot_2026-10.tsv, 정답지 work/…/pilot_truth.jsonl(s03),
  독립 텍스트층 work/…/pilot_textlayer.jsonl(s09 — pdfium get_text_bounded, 제품 코드 안 씀)
출력: <out>/report.json · defects.tsv · docs.tsv · tier_diff.tsv · samples/<층>/<run>__<파일>__p<쪽>.txt

검사(조율자 요청 ①~④):
 ① 수지 대사: 선정 목록 행 수 = 레코드 수(원천마다), 빠진·남는 경로 / 파일마다 pages_total·남는 쪽(len(page_map))·제외 쪽(사유별·쪽 번호)
    = 정답지 expect / 쪽 표식 수 = len(page_map) = pages_total − len(pages_excluded) / measures 의 pdf2md.ledger 보존식과 레코드 합 / logs/ 목록
 ② 표본 원문: 선정 층마다 2~3 문서, 한 쪽씩 텍스트층 대 md(줄끝 자리 ⏎ 표시)·page_parts 를 나란히 파일로 — 사람이 눈으로 봄.
    자동 지표: 텍스트층 글자 재현율·md 글자 정밀도(공백 뺀 글자 다중집합), 읽기 순서(공백 뺀 글자열 SequenceMatcher 비율),
    낱말 붙음(텍스트층 두 낱말이 md 에서 붙은 자리가 line_ends 에 적혔나 — 안 적힌 붙음 = 결함 후보),
    머리말·꼬리말 띠(쪽 위·아래 8%)의 텍스트층 줄이 본문에 남았나(page_parts 로 갔어야 함)
 ③ 분포: 걷어낸 글자 비율·표 칸 빈 비율·쪽당 글자 수·블록 종류·쪽 표시(page_map.flags) / 두 등급 차이가 큰 문서
 ④ 규약: NFC·제어문자(C0 줄바꿈 제외·C1·U+FFFE/FFFF)·`(cid:`·절대경로 0 / 오프셋 범위 / 방언(제목 깊이 ≤ 3) / 같은 등급 두 실행 content_id
"""
import argparse, collections, difflib, glob, html, json, os, re, statistics, sys, unicodedata
import zstandard

BASE = "/DATA/police-model"
WR = f"{BASE}/work/research/2026-10-23_pdf2md_baseline"
SEL = f"{BASE}/recipes/police/pilots/pdf2md_pilot_2026-10.tsv"
NAMES = ("kci-md", "police-manual-md", "police-textbook-md", "police-investigation-textbook-md")
ABS = re.compile(r"(?<![\w.])(/DATA/|/home/|/tmp/|/raid/|/root/|/mnt/|/opt/|[A-Za-z]:\\\\)")
CTRL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f￾￿]")
MARK = re.compile(r'<!-- page: (\d+)(?: label="(?:[^"\\]|\\.)*")? -->\n?')
FIG = re.compile(r"<!-- figure: \d+ -->")
TAG = re.compile(r"</?(?:table|tr|td|th|thead|tbody)(?:\s[^>]*)?>")
TD = re.compile(r"<t[dh](?:\s[^>]*)?>(.*?)</t[dh]>", re.S)
HG = re.compile(r"[가-힣]")
WS = re.compile(r"\s+")


def zread(p):
    with open(p, "rb") as f:
        data = zstandard.ZstdDecompressor().stream_reader(f).read()
    return [json.loads(l) for l in data.decode("utf-8").splitlines() if l.strip()]


def rc_load(p):
    t = "".join(l for l in open(p, encoding="utf-8") if not l.lstrip().startswith("#"))
    try:
        return json.loads(t)
    except Exception:
        return {}


def find_arts(roots, arts):
    out = list(arts)
    for r in roots:
        for m in sorted(glob.glob(os.path.join(r, "*", "*", "manifest.json"))):
            out.append(os.path.dirname(m))
    res = []
    for d in out:
        mp = os.path.join(d, "manifest.json")
        if not os.path.exists(mp):
            continue
        m = json.load(open(mp, encoding="utf-8"))
        if m.get("type") != "md_docs":
            continue
        res.append(d)
    return res


def body_plain(s):
    """md 조각 → 본문 글자(표식·그림 표시·표 태그 뺌, 렌더가 넣은 글자 되돌림 — 계약 §3.5.1 닫힌 목록)"""
    s = MARK.sub("", s); s = FIG.sub("", s); s = TAG.sub(" ", s)
    s = s.replace("&lt;!--", "<!--").replace("\\```", "```")
    s = re.sub(r"(?m)^\\#", "#", s)
    s = re.sub(r"(?m)^#{1,6} ", "", s)
    return html.unescape(s)


def nows(s):
    return "".join(ch for ch in s if not ch.isspace() and not (ord(ch) < 32) and ch not in "￾￿")


def eojeol_mean(s):
    toks = [w for w in s.split() if HG.search(w)]
    return (sum(len(w) for w in toks) / len(toks), len(toks)) if toks else (None, 0)


def load_selection():
    rows = [l.rstrip("\n").split("\t") for l in open(SEL, encoding="utf-8") if not l.startswith("#")]
    hdr = rows[0]
    return [dict(zip(hdr, r)) for r in rows[1:]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--art", action="append", default=[])
    ap.add_argument("--out", default=f"{WR}/pilot_check")
    ap.add_argument("--samples", type=int, default=3)
    a = ap.parse_args()
    roots = a.root if a.root is not None else [f"{BASE}/output/pdf2md"]
    os.makedirs(os.path.join(a.out, "samples"), exist_ok=True)
    sel = load_selection(); selp = {r["path"]: r for r in sel}
    truth = {}
    if os.path.exists(f"{WR}/pilot_truth.jsonl"):
        for l in open(f"{WR}/pilot_truth.jsonl", encoding="utf-8"):
            t = json.loads(l); truth[t["path"]] = t
    tl = {}
    if os.path.exists(f"{WR}/pilot_textlayer.jsonl"):
        for l in open(f"{WR}/pilot_textlayer.jsonl", encoding="utf-8"):
            o = json.loads(l); tl[o["path"]] = {p["page"]: p for p in o.get("pages", [])}
    defects = []   # (종류, run, path, 세부)
    D = lambda kind, run, path, detail: defects.append((kind, run, path, re.sub(r"[\t\n\r]+", " ⏎ ", str(detail))[:400]))
    arts = find_arts(roots, a.art)
    report = {"artifacts": [], "selection_rows": len(sel), "selection_by_source": dict(collections.Counter(r["source"] for r in sel))}
    docrows = []; per_run_docs = {}; phashes = {}
    arts = list(dict.fromkeys(os.path.realpath(x) for x in arts))

    for d in arts:
        man = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
        rc = rc_load(os.path.join(d, "resolved_config.yaml")) if os.path.exists(os.path.join(d, "resolved_config.yaml")) else {}
        P = rc.get("params", {})
        tier = P.get("tier"); name = man.get("name"); cid = man.get("content_id"); phash = man.get("params_hash")
        run = f"{name}@{tier}#{cid.split(':')[-1][:12] if cid else '?'}"
        meas = json.load(open(os.path.join(d, "measures.json"), encoding="utf-8")) if os.path.exists(os.path.join(d, "measures.json")) else {}
        recs = []
        for sh in sorted(glob.glob(os.path.join(d, "documents", "*.jsonl.zst"))):
            recs += zread(sh)
        ainfo = {"dir": d, "run": run, "name": name, "tier": tier, "content_id": cid, "records": len(recs),
                 "engine_version": (P.get("engine_version")), "logs": sorted(os.path.basename(x) for x in glob.glob(os.path.join(d, "logs", "*")))}
        # ── ④ 절대경로: 산출물 안 모든 글 파일
        for fp in [os.path.join(d, "manifest.json"), os.path.join(d, "measures.json"), os.path.join(d, "resolved_config.yaml")] + glob.glob(os.path.join(d, "logs", "*")):
            if os.path.basename(fp) == "run_context.json":   # 계약 §2.4 no_absolute_paths 가 뺀 자리(spine 실행 문맥) — 세지 않음
                continue
            if os.path.isfile(fp):
                txt = open(fp, encoding="utf-8", errors="replace").read()
                for m in ABS.finditer(txt):
                    D("abs_path", run, os.path.relpath(fp, d), txt[max(0, m.start() - 40): m.end() + 40])
        # ── ① 수지: 원천과 선정 목록
        paths = [r.get("source_id", "")[4:] for r in recs]
        srcs = collections.Counter(selp[p]["source"] for p in paths if p in selp)
        src = srcs.most_common(1)[0][0] if srcs else None
        exp = [r["path"] for r in sel if r["source"] == src] if src else []
        ainfo.update(source=src, selection_rows=len(exp), missing=sorted(set(exp) - set(paths)), extra=sorted(set(paths) - set(exp)),
                     dup_paths=[p for p, n in collections.Counter(paths).items() if n > 1])
        for p in ainfo["missing"]: D("record_missing", run, p, "선정 목록에 있는데 레코드 없음")
        for p in ainfo["extra"]: D("record_extra", run, p, "선정 목록에 없는 레코드")
        for p in ainfo["dup_paths"]: D("record_dup", run, p, "같은 경로 레코드 둘 이상")
        # 장부 보존식(레코드에서 다시 셈)
        led = meas.get("pdf2md.ledger", {})
        calc = {"records": len(recs), "files_converted": 0, "files_excluded": collections.Counter(), "pages_total": 0, "pages_kept": 0,
                "pages_excluded": collections.Counter(), "files_pages_unknown": 0}
        docs = {}
        for r in recs:
            p = r.get("source_id", "")[4:]; md = r.get("md", ""); q = r.get("quality", {}); tri = r.get("triage", {}) or {}
            pm = r.get("page_map", []) or []; pe = r.get("pages_excluded", []) or []; pt = r.get("pages_total")
            er = tri.get("exclude_reason")
            if er: calc["files_excluded"][er] += 1
            else: calc["files_converted"] += 1
            if pt is None: calc["files_pages_unknown"] += 1
            else: calc["pages_total"] += pt
            calc["pages_kept"] += len(pm); calc["pages_excluded"].update(x["reason"] for x in pe)
            # 표식·오프셋
            marks = [int(m.group(1)) for m in MARK.finditer(md)]
            if marks != [x["page"] for x in pm]:
                D("markers_vs_map", run, p, f"표식 {marks[:10]}… ≠ page_map {[x['page'] for x in pm][:10]}…")
            if pt is not None and len(pm) != pt - len(pe):
                D("kept_closure", run, p, f"len(page_map) {len(pm)} ≠ pages_total {pt} − 제외 {len(pe)}")
            L = len(md)
            for x in pm:
                if not (0 <= x["start_char"] <= x["end_char"] <= L):
                    D("offset_page_map", run, p, x)
            for key in ("blocks", "tables", "figures"):
                for x in r.get(key, []) or []:
                    if not (0 <= x["start_char"] <= x["end_char"] <= L):
                        D("offset_" + key, run, p, x)
            le = r.get("line_ends", []) or []
            if le != sorted(le) or (le and (le[0] < 0 or le[-1] > L)):
                D("offset_line_ends", run, p, f"정렬·범위 어긋남 n={len(le)}")
            # 규약
            parts = r.get("page_parts", []) or []
            for nm, s in [("md", md)] + [(f"part:{x.get('role')}", x.get("text", "")) for x in parts]:
                if s != unicodedata.normalize("NFC", s): D("not_nfc", run, p, nm)
                c = CTRL.findall(s.replace("\n", ""))
                if c: D("control_chars", run, p, f"{nm}: {collections.Counter(hex(ord(ch)) for ch in c).most_common(5)}")
                if "(cid:" in s: D("cid", run, p, f"{nm}: {s.count('(cid:')}")
            rj = json.dumps(r, ensure_ascii=False)
            for m in ABS.finditer(rj):
                D("abs_path", run, p, rj[max(0, m.start() - 40): m.end() + 40])
            deep = [l for l in md.split("\n") if re.match(r"#{4,} ", l)]
            if deep: D("heading_depth_gt3", run, p, deep[:2])
            # ── 정답지 대조
            t = truth.get(p)
            row = {"run": run, "tier": tier, "source": src, "path": p, "stratum": selp.get(p, {}).get("stratum"),
                   "file_class": q.get("file_class"), "exclude_reason": er, "failure": (r.get("failure") or {}).get("code"),
                   "pages_total": pt, "pages_kept": len(pm), "excluded": dict(collections.Counter(x["reason"] for x in pe)),
                   "body_chars": q.get("body_chars"), "chars_stripped": q.get("chars_stripped"), "chars_unplaced": q.get("chars_unplaced"),
                   "blocks": dict(collections.Counter(b.get("kind") for b in r.get("blocks", []) or [])),
                   "parts": dict(collections.Counter(x.get("role") for x in parts)), "tables": len(r.get("tables", []) or []),
                   "figures": len(r.get("figures", []) or []), "page_flags": dict(collections.Counter(f for x in pm for f in x.get("flags", []))),
                   "fffd": md.count("�"), "pua": sum(1 for ch in md if 0xE000 <= ord(ch) <= 0xF8FF), "md_sha": hash(md)}
            cells = TD.findall(md)
            row["table_cells"] = len(cells); row["table_cells_empty"] = sum(1 for c in cells if not body_plain(c).strip())
            if t:
                e = t["expect"]
                row["truth_file_class"] = e["file_class"]
                chk = [("file_class", q.get("file_class"), e["file_class"]), ("exclude_reason", er, e["exclude_reason"]),
                       ("pages_total", pt, e["pages_total"]), ("pages_kept", len(pm) if pt is not None else None, e["pages_kept"])]
                if e.get("failure_code"): chk.append(("failure_code", (r.get("failure") or {}).get("code"), e["failure_code"]))
                for k, got, want in chk:
                    if got != want:
                        D("truth_" + k, run, p, f"산출 {got} ≠ 정답지 {want} (엔진 사이 갈리는 쪽 {t.get('pages_engine_disagree')})")
                gx = {(x["page"], x["reason"]) for x in pe if x["reason"] != "engine_failed"}
                wx = {(x["page"], x["reason"]) for x in e.get("pages_excluded", [])}
                if gx != wx:
                    dis = set(t.get("pages_engine_disagree") or [])
                    diff = sorted(gx ^ wx)
                    known = all(pg in dis for pg, _ in diff)
                    D("truth_pages_excluded" + ("_engine_known" if known else ""), run, p,
                      f"산출만 {sorted(gx - wx)[:12]} · 정답지만 {sorted(wx - gx)[:12]}")
                if any(x["reason"] == "engine_failed" for x in pe):
                    D("engine_failed_pages", run, p, [x["page"] for x in pe if x["reason"] == "engine_failed"][:20])
            elif p in selp:
                D("truth_missing", run, p, "정답지에 없음(s01·s02·s03 다시)")
            # ── ② 텍스트층 대조(남은 쪽 전부 — 자동 지표)
            T = tl.get(p, {})
            le_set = set(le)
            rec_ = prec_ = n_ = 0; glue_rec = glue_unrec = 0; hf_left = 0; ej_md = []; ej_tl = []; ej_md_join = []
            pageinfo = []
            for x in pm:
                pg = x["page"]; seg = md[x["start_char"]:x["end_char"]]
                tp = T.get(pg)
                if not tp: continue
                tls = unicodedata.normalize("NFC", tp["text"])
                parts_pg = " ".join(y.get("text", "") for y in parts if y.get("page") == pg)
                a_ = collections.Counter(nows(tls)); b_ = collections.Counter(nows(body_plain(seg) + " " + parts_pg))
                inter = sum((a_ & b_).values()); na = sum(a_.values()); nb = sum(b_.values())
                rec = inter / na if na else None; prc = inter / nb if nb else None
                if na >= 100:
                    rec_ += inter; n_ += na; prec_ += nb
                # 낱말 붙음
                tw = set(w for w in tls.split() if len(w) >= 1)
                for m in re.finditer(r"\S+", seg):
                    w = m.group(0)
                    if w in tw or len(w) < 3 or w.startswith("<"): continue
                    for k in range(1, len(w)):
                        if w[:k] in tw and w[k:] in tw:
                            off = x["start_char"] + m.start() + k
                            if off in le_set: glue_rec += 1
                            else:
                                glue_unrec += 1
                                if glue_unrec <= 3: D("glue_not_in_line_ends", run, p, f"쪽 {pg}: 「{w[:k]}|{w[k:]}」")
                            break
                # 머리말·꼬리말 띠
                body_ns = nows(body_plain(seg))
                for yy, xx, ln in tp.get("lines", []):
                    if (yy < 0.08 or yy > 0.92) and len(nows(ln)) >= 4 and nows(ln) in body_ns:
                        hf_left += 1
                        if hf_left <= 3: D("header_footer_in_body", run, p, f"쪽 {pg} y={yy}: 「{ln.strip()[:60]}」")
                m1, n1 = eojeol_mean(body_plain(seg)); m2, n2 = eojeol_mean(tls)
                joined = list(seg)
                for off in sorted(le_set):
                    i = off - x["start_char"]
                    if 0 <= i < len(joined): joined[i] = " " + joined[i]
                m3, _ = eojeol_mean(body_plain("".join(joined)))
                if n2 >= 30 and m1 and m2:
                    ej_md.append(m1); ej_tl.append(m2); ej_md_join.append(m3)
                pageinfo.append((pg, na, rec, prc))
            row.update(tl_recall=round(rec_ / n_, 4) if n_ else None, md_precision=round(rec_ / prec_, 4) if prec_ else None,
                       glue_in_line_ends=glue_rec, glue_unrecorded=glue_unrec, header_footer_in_body=hf_left,
                       eojeol_md=round(statistics.mean(ej_md), 2) if ej_md else None, eojeol_md_linejoin=round(statistics.mean(ej_md_join), 2) if ej_md_join else None,
                       eojeol_tl=round(statistics.mean(ej_tl), 2) if ej_tl else None,
                       chars_per_kept_page=round((q.get("body_chars") or 0) / len(pm), 1) if pm else None)
            if row["tl_recall"] is not None and row["tl_recall"] < 0.9: D("low_text_layer_recall", run, p, f"재현율 {row['tl_recall']}")
            if row["md_precision"] is not None and row["md_precision"] < 0.95: D("md_chars_not_in_text_layer", run, p, f"정밀도 {row['md_precision']}")
            row["_pageinfo"] = pageinfo; row["_rec"] = r
            docs[p] = row
        # 장부
        if led:
            chk = {"files_converted": calc["files_converted"], "pages_total": calc["pages_total"], "pages_kept": calc["pages_kept"],
                   "files_pages_unknown": calc["files_pages_unknown"]}
            for k, v in chk.items():
                if led.get(k) != v: D("ledger_vs_records", run, "-", f"{k}: measures {led.get(k)} ≠ 레코드 합 {v}")
            if dict(led.get("files_excluded", {})) != dict(calc["files_excluded"]):
                D("ledger_vs_records", run, "-", f"files_excluded {led.get('files_excluded')} ≠ {dict(calc['files_excluded'])}")
            if {k: v for k, v in led.get("pages_excluded", {}).items() if v} != dict(calc["pages_excluded"]):
                D("ledger_vs_records", run, "-", f"pages_excluded {led.get('pages_excluded')} ≠ {dict(calc['pages_excluded'])}")
            if led.get("pages_total") != led.get("pages_kept", 0) + sum(led.get("pages_excluded", {}).values()):
                D("ledger_closure", run, "-", "pages_total ≠ pages_kept + Σ pages_excluded")
            if led.get("rows_in") != len(exp) and exp:
                D("ledger_rows_in", run, "-", f"rows_in {led.get('rows_in')} ≠ 선정 목록 {len(exp)}")
        else:
            D("ledger_missing", run, "-", "measures 에 pdf2md.ledger 없음")
        ainfo["ledger"] = led; ainfo["ledger_from_records"] = {k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in calc.items()}
        ainfo["measures_pick"] = {k: meas.get(k) for k in ("pdf2md.chars_stripped", "pdf2md.table_cells", "pdf2md.respace", "pdf2md.column_order",
                                                           "pdf2md.parts", "pdf2md.doc_check_failures", "pdf2md.engine_runs", "pdf2md.wall_seconds",
                                                           "pdf2md.gpu_seconds", "pdf2md.control_chars", "pdf2md.line_ends", "pdf2md.file_classes")}
        report["artifacts"].append(ainfo)
        if run in per_run_docs:   # 같은 content_id 가 다른 뿌리에 또 있으면(두 번째 실행) 이름을 가름
            run = run + f"~{len([k for k in per_run_docs if k.startswith(run)])}"
        per_run_docs[run] = (src or name, tier, cid, docs); phashes[run] = phash   # 묶음 키 = 원천(반복 실행은 산출 이름이 `md` 라 이름으로 묶지 않음)
        docrows += list(docs.values())

    # ── 결정성: 같은 이름·등급의 실행끼리
    det = []
    by = collections.defaultdict(list)
    for run, (name, tier, cid, docs) in per_run_docs.items():
        by[(name, tier, phashes.get(run))].append((run, cid, docs))   # 파라미터가 같은 실행끼리만(표본·선정 목록이 다르면 다른 실행)
    for (name, tier, _ph), lst in by.items():
        if len(lst) < 2: det.append({"name": name, "tier": tier, "runs": len(lst), "note": "실행 하나 — 비교 불가"}); continue
        r0 = lst[0]
        for r1 in lst[1:]:
            diff = []
            for p in set(r0[2]) | set(r1[2]):
                x, y = r0[2].get(p), r1[2].get(p)
                if not x or not y: diff.append((p, "한쪽만")); continue
                if x["md_sha"] != y["md_sha"] or json.dumps(x["_rec"], sort_keys=True) != json.dumps(y["_rec"], sort_keys=True):
                    diff.append((p, f"블록 {sum(x['blocks'].values())} vs {sum(y['blocks'].values())}, 글자 {x['body_chars']} vs {y['body_chars']}"))
            det.append({"name": name, "tier": tier, "a": r0[0], "b": r1[0], "content_id_same": r0[1] == r1[1], "docs_differ": len(diff), "examples": diff[:10]})
            if r0[1] != r1[1]: D("nondeterministic", f"{name}@{tier}", "-", f"content_id 다름, 문서 {len(diff)}개 다름")
    report["determinism"] = det

    # ── 등급 비교(같은 이름의 flash 첫 실행 대 standard 첫 실행)
    tiers = collections.defaultdict(dict)
    for run, (name, tier, cid, docs) in per_run_docs.items():
        tiers[name].setdefault(tier, docs)
    tdiff = []
    for name, dd in tiers.items():
        if "flash" not in dd or "standard" not in dd: continue
        F, S = dd["flash"], dd["standard"]
        for p in sorted(set(F) & set(S)):
            f, s = F[p], S[p]
            bf, bs = f["body_chars"] or 0, s["body_chars"] or 0
            tdiff.append({"name": name, "path": p, "stratum": f["stratum"], "body_flash": bf, "body_standard": bs,
                          "rel_diff": round(abs(bf - bs) / max(bf, bs, 1), 4),
                          "stripped_flash": f["chars_stripped"], "stripped_standard": s["chars_stripped"],
                          "recall_flash": f["tl_recall"], "recall_standard": s["tl_recall"],
                          "prec_flash": f["md_precision"], "prec_standard": s["md_precision"],
                          "blocks_flash": f["blocks"], "blocks_standard": s["blocks"], "parts_flash": f["parts"], "parts_standard": s["parts"],
                          "tables_flash": f["tables"], "tables_standard": s["tables"], "hf_flash": f["header_footer_in_body"], "hf_standard": s["header_footer_in_body"]})
    tdiff.sort(key=lambda x: -x["rel_diff"])
    report["tier_diff_top"] = tdiff[:10]

    # ── ③ 분포(등급·원천별)
    dist = {}
    for (src, tier), rows in sorted(collections.defaultdict(list, {}).items()):
        pass
    grp = collections.defaultdict(list)
    for r in docrows: grp[(r["source"], r["tier"])].append(r)
    for (src, tier), rows in grp.items():
        conv = [r for r in rows if not r["exclude_reason"]]
        bc = sum(r["body_chars"] or 0 for r in conv); st = sum(r["chars_stripped"] or 0 for r in conv)
        cells = sum(r["table_cells"] for r in conv); emp = sum(r["table_cells_empty"] for r in conv)
        cpp = [r["chars_per_kept_page"] for r in conv if r["chars_per_kept_page"] is not None]
        rec = [r["tl_recall"] for r in conv if r["tl_recall"] is not None]
        dist[f"{src}@{tier}"] = {"docs": len(rows), "converted": len(conv),
                                 "file_class": dict(collections.Counter(r["file_class"] for r in rows)),
                                 "stripped_share": round(st / (bc + st), 4) if bc + st else None,
                                 "table_cells": cells, "table_empty_share": round(emp / cells, 4) if cells else None,
                                 "chars_per_kept_page_median": statistics.median(cpp) if cpp else None,
                                 "tl_recall_median": statistics.median(rec) if rec else None, "tl_recall_min": min(rec) if rec else None,
                                 "blocks": dict(sum((collections.Counter(r["blocks"]) for r in conv), collections.Counter())),
                                 "parts": dict(sum((collections.Counter(r["parts"]) for r in conv), collections.Counter())),
                                 "page_flags": dict(sum((collections.Counter(r["page_flags"]) for r in conv), collections.Counter())),
                                 "glue_in_line_ends": sum(r["glue_in_line_ends"] for r in conv), "glue_unrecorded": sum(r["glue_unrecorded"] for r in conv),
                                 "header_footer_in_body": sum(r["header_footer_in_body"] for r in conv)}
    report["distribution"] = dist

    # ── ② 표본 파일(층마다 앞에서 N 문서, 한 쪽씩)
    nsamp = 0
    for run, (name, tier, cid, docs) in per_run_docs.items():
        bys = collections.defaultdict(list)
        for p, r in sorted(docs.items()): bys[r["stratum"] or "?"].append(r)
        for stt, rows in bys.items():
            for r in rows[: a.samples]:
                rec = r["_rec"]; md = rec.get("md", ""); fn = os.path.basename(r["path"])[:-4]
                sd = os.path.join(a.out, "samples", stt); os.makedirs(sd, exist_ok=True)
                safe_run = re.sub(r"[^\w@.-]", "_", f"{name}@{tier}")
                if r["exclude_reason"] or not rec.get("page_map"):
                    with open(os.path.join(sd, f"{safe_run}__{fn}__excluded.txt"), "w", encoding="utf-8") as f:
                        f.write(json.dumps({k: rec.get(k) for k in ("source_id", "triage", "failure", "pages_total", "pages_excluded", "quality")}, ensure_ascii=False, indent=1))
                    nsamp += 1; continue
                # 고를 쪽: 텍스트층 글자가 가장 많은 남은 쪽(앞 8쪽 안). 텍스트층이 없으면(선정 목록 밖) md 글자가 가장 많은 쪽
                cand = [pi for pi in r["_pageinfo"]][:8]
                if cand:
                    pg = max(cand, key=lambda z: z[1])[0]
                else:
                    pg = max(rec["page_map"][:8], key=lambda y: y["end_char"] - y["start_char"])["page"]
                x = next(y for y in rec["page_map"] if y["page"] == pg)
                seg = md[x["start_char"]:x["end_char"]]
                les = sorted(o - x["start_char"] for o in rec.get("line_ends", []) if x["start_char"] <= o <= x["end_char"])
                vis = list(seg)
                for i in reversed(les):
                    if 0 <= i <= len(vis): vis.insert(i, "⏎")
                tp = tl.get(r["path"], {}).get(pg, {})
                tls = tp.get("text", "")
                sm = difflib.SequenceMatcher(None, nows(tls)[:3000], nows(body_plain(seg))[:3000], autojunk=False).ratio() if tls else None
                with open(os.path.join(sd, f"{safe_run}__{fn}__p{pg:04d}.txt"), "w", encoding="utf-8") as f:
                    f.write(f"# {r['path']}  층={stt}  run={run}  쪽={pg}  file_class={r['file_class']}\n")
                    f.write(f"# 이 쪽: 텍스트층 글자 {len(nows(tls))} · 읽기 순서(공백 뺀 글자열 일치 비율) {sm and round(sm, 3)} · 문서 재현율 {r['tl_recall']} 정밀도 {r['md_precision']}"
                            f" · 어절 평균 md {r['eojeol_md']} / 줄끝을 공백으로 이으면 {r['eojeol_md_linejoin']} / 텍스트층 {r['eojeol_tl']} · flags {x.get('flags')}\n")
                    f.write("\n========== 텍스트층(pdfium get_text_bounded, 독립) ==========\n" + tls.replace("\r\n", "\n"))
                    f.write("\n\n========== md 이 쪽(⏎ = line_ends 자리) ==========\n" + "".join(vis))
                    f.write("\n\n========== page_parts 이 쪽 ==========\n")
                    for y in rec.get("page_parts", []) or []:
                        if y.get("page") == pg: f.write(f"[{y.get('role')}] {y.get('text')}\n")
                    f.write("\n========== blocks 이 쪽 ==========\n")
                    for b in rec.get("blocks", []) or []:
                        if b.get("page") == pg: f.write(f"{b.get('kind')} {b.get('source_bbox')} cont={b.get('continues_prev')} 「{md[b['start_char']:b['end_char']][:50]}」\n")
                nsamp += 1
    report["samples_written"] = nsamp

    # ── 쓰기
    kinds = collections.Counter(k for k, *_ in defects)
    report["defect_counts"] = dict(kinds)
    for r in docrows: r.pop("_rec", None); r.pop("_pageinfo", None); r.pop("md_sha", None)
    json.dump(report, open(os.path.join(a.out, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    with open(os.path.join(a.out, "defects.tsv"), "w", encoding="utf-8") as f:
        f.write("kind\trun\tpath\tdetail\n")
        for k, run, p, dt in defects: f.write(f"{k}\t{run}\t{p}\t{dt}\n")
    cols = ["run", "tier", "source", "stratum", "path", "file_class", "truth_file_class", "exclude_reason", "failure", "pages_total", "pages_kept",
            "excluded", "body_chars", "chars_stripped", "chars_per_kept_page", "tl_recall", "md_precision", "glue_in_line_ends", "glue_unrecorded",
            "header_footer_in_body", "eojeol_tl", "eojeol_md", "eojeol_md_linejoin", "tables", "table_cells", "table_cells_empty", "figures", "blocks", "parts", "page_flags", "fffd", "pua"]
    with open(os.path.join(a.out, "docs.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(cols) + "\n")
        for r in docrows: f.write("\t".join(json.dumps(r.get(c), ensure_ascii=False) if isinstance(r.get(c), (dict, list)) else str(r.get(c)) for c in cols) + "\n")
    with open(os.path.join(a.out, "tier_diff.tsv"), "w", encoding="utf-8") as f:
        if tdiff:
            ks = list(tdiff[0].keys()); f.write("\t".join(ks) + "\n")
            for x in tdiff: f.write("\t".join(json.dumps(x[k], ensure_ascii=False) if isinstance(x[k], (dict, list)) else str(x[k]) for k in ks) + "\n")
    print(f"산출물 {len(arts)}개 · 문서 {len(docrows)} · 표본 파일 {nsamp} → {a.out}")
    for ai in report["artifacts"]:
        print(f"  {ai['run']}: 레코드 {ai['records']} / 선정 {ai['selection_rows']} (원천 {ai['source']}) 빠짐 {len(ai['missing'])} 남음 {len(ai['extra'])}")
    print("결함 종류:", dict(kinds))
    for x in det: print("결정성:", {k: v for k, v in x.items() if k != "examples"})


if __name__ == "__main__":
    main()
