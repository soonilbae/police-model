#!/usr/bin/env python3
"""ingest 수지 대사용 독립 원천 기준선 (data-engineer, 2026-10-15).

구현자(tools/ingest)와 다른 손으로 원천을 직접 센다. 제품 코드를 import 하지 않는다.
실행: python3 -I baseline.py  (작업 디렉터리는 데이터 밖)
출력: work/research/2026-10-15_ingest_baseline/baseline.json

본문 글자 수 정의(법령·행정규칙): JSON 의 문자열 잎(leaf) 중 기본정보 하위 트리
('기본정보', '행정규칙기본정보')와 키 이름에 '링크'가 든 잎을 뺀 나머지의 코드포인트 합.
판례: '전문' 열의 코드포인트 수.
"""
import collections
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
from multiprocessing import Pool

ROOT = "/DATA/police-model"
LC = f"{ROOT}/corpus/lawcorpus"
OUT = f"{ROOT}/work/research/2026-10-15_ingest_baseline"

STUB_RE = re.compile(r"일치하는\s*\S+\s*없습니다")
JAMO_RE = re.compile("[ᄀ-ᇿꥠ-꥿ힰ-퟿]")
CJK_COMPAT_RE = re.compile("[豈-﫿\U0002f800-\U0002fa1f]")
SKIP_SUBTREES = {"기본정보", "행정규칙기본정보"}


def pct(vals):
    if not vals:
        return None
    s = sorted(vals)
    n = len(s)
    q = lambda p: s[min(n - 1, int(p * (n - 1) + 0.5))]
    return {"n": n, "min": s[0], "p1": q(0.01), "p50": q(0.5), "p99": q(0.99), "max": s[-1],
            "sum": sum(s)}


def leaves(o, key=None, out=None, path=""):
    if out is None:
        out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k in SKIP_SUBTREES:
                continue
            leaves(v, k, out, path + "/" + k)
    elif isinstance(o, list):
        for v in o:
            leaves(v, key, out, path)
    elif isinstance(o, str):
        if key is None or "링크" not in key:
            out.append((path, o))
    return out


def nfc_class(text):
    if unicodedata.is_normalized("NFC", text):
        return None
    if JAMO_RE.search(text) and unicodedata.normalize("NFC", JAMO_RE.sub("", text)) == JAMO_RE.sub("", text):
        return "conjoining_jamo_only"
    if CJK_COMPAT_RE.search(text) and unicodedata.normalize("NFC", CJK_COMPAT_RE.sub("", text)) == CJK_COMPAT_RE.sub("", text):
        return "cjk_compat_ideograph_only"
    has = []
    if JAMO_RE.search(text):
        has.append("jamo")
    if CJK_COMPAT_RE.search(text):
        has.append("cjkcompat")
    return "other(" + "+".join(has) + ")" if has else "other"


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def profile_json_file(args):
    p, root = args
    r = {"name": os.path.basename(p), "bytes": os.path.getsize(p)}
    raw = open(p, "rb").read()
    r["sha256"] = hashlib.sha256(raw).hexdigest()
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        r["error"] = f"utf8:{e}"
        return r
    r["stub_phrase"] = bool(STUB_RE.search(txt))
    r["cdata"] = "<![CDATA[" in txt
    r["nfc"] = nfc_class(txt)
    try:
        j = json.loads(txt)
    except Exception as e:
        r["error"] = f"json:{e}"
        return r
    if not isinstance(j, dict) or root not in j:
        r["error"] = f"no_root:{list(j)[:3] if isinstance(j, dict) else type(j).__name__}"
        return r
    body = j[root]
    lv = leaves(body)
    r["body_chars"] = sum(len(s) for _, s in lv)
    r["body_sha"] = hashlib.sha256("\x1e".join(s for _, s in lv).encode()).hexdigest()
    r["body_nfc"] = nfc_class("".join(s for _, s in lv))
    bytop = collections.Counter()
    for path, s in lv:
        bytop[path.split("/")[1] if path.count("/") >= 1 else path] += len(s)
    r["chars_by_top"] = dict(bytop)
    if root == "법령":
        info = body.get("기본정보", {})
        r["id"] = info.get("법령ID")
        for k, sub in (("조문", "조문단위"), ("부칙", "부칙단위"), ("별표", "별표단위")):
            v = body.get(k)
            u = v.get(sub) if isinstance(v, dict) else None
            if isinstance(u, dict):
                u = [u]
            r["has_" + k] = bool(u)
            r["n_" + k] = len(u) if isinstance(u, list) else 0
        r["has_개정문"] = bool(body.get("개정문"))
        r["has_제개정이유"] = bool(body.get("제개정이유"))
        r["법종"] = (info.get("법종구분") or {}).get("content") if isinstance(info.get("법종구분"), dict) else info.get("법종구분")
    else:
        info = body.get("행정규칙기본정보", {})
        r["id"] = info.get("행정규칙ID")
        r["serial"] = info.get("행정규칙일련번호")
        r["현행"] = info.get("현행여부")
        r["종류"] = info.get("행정규칙종류")
        for k in ("조문내용", "조문", "부칙", "별표", "첨부파일", "제개정이유", "개정문"):
            v = body.get(k)
            r["has_" + k] = bool(v) and any(s.strip() for _, s in leaves(v)) if not isinstance(v, str) else bool(v.strip())
    return r


def json_source(pattern, root, pool, label):
    files = sorted(glob.glob(pattern))
    rows = pool.map(profile_json_file, [(f, root) for f in files], chunksize=64)
    sizes = [r["bytes"] for r in rows]
    size_mode = collections.Counter(sizes).most_common(5)
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    shag = collections.defaultdict(list)
    for r in rows:
        shag[r["sha256"]].append(r["name"])
    dup_file = {h: v for h, v in shag.items() if len(v) > 1}
    bodyg = collections.defaultdict(list)
    for r in ok:
        bodyg[r["body_sha"]].append(r["name"])
    dup_body = {h: v for h, v in bodyg.items() if len(v) > 1}
    nfc = collections.Counter(r["nfc"] for r in rows if r.get("nfc"))
    body_nfc = collections.Counter(r["body_nfc"] for r in ok if r.get("body_nfc"))
    chars = [r["body_chars"] for r in ok]
    ratios = sorted(((r["body_chars"] / r["bytes"], r) for r in ok), key=lambda x: x[0])
    med_ratio = ratios[len(ratios) // 2][0] if ratios else None
    low = [{"name": r["name"], "bytes": r["bytes"], "body_chars": r["body_chars"], "ratio": round(x, 4),
            "chars_by_top": r["chars_by_top"]} for x, r in ratios[:3]]
    below_half = sum(1 for x, _ in ratios if x < med_ratio / 2)
    ids = collections.Counter(r.get("id") for r in ok)
    res = {
        "source": label,
        "pattern": pattern,
        "files": len(files),
        "bytes": sum(sizes),
        "records": len(ok),
        "record_unit": "1 파일 = 1 레코드",
        "size_min_max": [min(sizes), max(sizes)],
        "size_mode_top5": size_mode,
        "stub_126_bytes": [r["name"] for r in rows if r["bytes"] == 126],
        "stub_phrase_files": [r["name"] for r in rows if r.get("stub_phrase")],
        "zero_byte_files": [r["name"] for r in rows if r["bytes"] == 0],
        "parse_errors": [{"name": r["name"], "error": r["error"][:200]} for r in errs],
        "dup_file_sha256_groups": len(dup_file),
        "dup_file_sha256_extra_copies": sum(len(v) - 1 for v in dup_file.values()),
        "dup_file_sha256_sample": list(dup_file.values())[:5],
        "dup_body_groups": len(dup_body),
        "dup_body_extra_copies": sum(len(v) - 1 for v in dup_body.values()),
        "dup_body_sample": list(dup_body.values())[:5],
        "nfc_changed_records_whole_file": sum(nfc.values()),
        "nfc_changed_by_class_whole_file": dict(nfc),
        "nfc_changed_records_body": sum(body_nfc.values()),
        "nfc_changed_by_class_body": dict(body_nfc),
        "cdata_records": sum(1 for r in rows if r.get("cdata")),
        "body_chars": pct(chars),
        "empty_body_records": [r["name"] for r in ok if r["body_chars"] == 0],
        "chars_per_byte_median": round(med_ratio, 4) if med_ratio else None,
        "chars_per_byte_below_half_median": below_half,
        "chars_per_byte_low_tail_3": low,
        "distinct_ids": len(ids),
        "ids_with_multiple_files": sum(1 for v in ids.values() if v > 1),
    }
    if root == "법령":
        n = len(ok)
        for k in ("조문", "부칙", "별표", "개정문", "제개정이유"):
            c = sum(1 for r in ok if r.get("has_" + k))
            res[f"has_{k}"] = {"count": c, "ratio": round(c / n, 4)}
        res["n_조문_units"] = pct([r["n_조문"] for r in ok])
        res["no_조문_sample"] = [r["name"] for r in ok if not r.get("has_조문")][:10]
        res["법종_top"] = collections.Counter(r.get("법종") for r in ok).most_common(15)
    else:
        n = len(ok)
        for k in ("조문내용", "조문", "부칙", "별표", "첨부파일", "제개정이유", "개정문"):
            c = sum(1 for r in ok if r.get("has_" + k))
            res[f"has_{k}"] = {"count": c, "ratio": round(c / n, 4)}
        res["현행여부"] = dict(collections.Counter(r.get("현행") for r in ok))
        res["종류_top"] = collections.Counter(r.get("종류") for r in ok).most_common(20)
        res["no_조문내용_and_no_조문_count"] = sum(1 for r in ok if not r.get("has_조문내용") and not r.get("has_조문"))
        # 파일 이름 <ID>_<일련번호> 와 본문 일치
        res["filename_id_mismatch"] = [r["name"] for r in ok
                                       if r["name"][:-5] != f"{r.get('id')}_{r.get('serial')}"][:20]
    return res, rows


def precedent():
    import pyarrow.parquet as pq
    files = sorted(glob.glob(f"{LC}/hf_joonhok/data/train-*.parquet"))
    res = {"source": "판례", "files": len(files), "bytes": sum(os.path.getsize(f) for f in files),
           "file_sha256": {os.path.basename(f): sha_file(f) for f in files}}
    per_file = {}
    tabs = []
    for f in files:
        t = pq.read_table(f)
        per_file[os.path.basename(f)] = t.num_rows
        tabs.append(t)
    res["records_per_file"] = per_file
    cols = tabs[0].column_names
    res["columns"] = cols
    data = {c: [] for c in cols}
    for t in tabs:
        for c in cols:
            data[c].extend(t.column(c).to_pylist())
    n = len(data[cols[0]])
    res["records"] = n
    miss = {}
    for c in cols:
        nul = sum(1 for v in data[c] if v is None)
        emp = sum(1 for v in data[c] if isinstance(v, str) and not v.strip())
        miss[c] = {"null": nul, "empty_or_ws": emp, "missing_ratio": round((nul + emp) / n, 4)}
    res["missing_by_column"] = miss
    src = data.get("데이터출처명")
    res["데이터출처명"] = dict(collections.Counter(src))
    # 출처별 전문 결측
    em = collections.Counter()
    for s, v in zip(src, data["전문"]):
        if v is None or not str(v).strip():
            em[s] += 1
    res["전문_missing_by_source"] = dict(em)
    res["사건종류명"] = dict(collections.Counter(data["사건종류명"]).most_common())
    ids = collections.Counter(data["판례정보일련번호"])
    res["dup_판례정보일련번호"] = sum(1 for v in ids.values() if v > 1)
    cn = collections.Counter(data["사건번호"])
    dcn = {k: v for k, v in cn.items() if v > 1}
    res["dup_사건번호_keys"] = len(dcn)
    res["dup_사건번호_rows"] = sum(dcn.values())
    res["dup_사건번호_sample"] = sorted(dcn.items(), key=lambda x: -x[1])[:10]
    k3 = collections.Counter(zip(data["사건번호"], data["법원명"], data["선고일자"]))
    res["dup_사건번호_법원_선고일_keys"] = sum(1 for v in k3.values() if v > 1)
    res["dup_사건번호_법원_선고일_rows"] = sum(v for v in k3.values() if v > 1)
    textcols = [c for c in cols if c not in ("판례정보일련번호",)]
    rowh = collections.Counter()
    for i in range(n):
        rowh[hashlib.sha256("\x1e".join(str(data[c][i]) for c in textcols).encode()).hexdigest()] += 1
    res["dup_full_row_excl_id_groups"] = sum(1 for v in rowh.values() if v > 1)
    res["dup_full_row_excl_id_extra"] = sum(v - 1 for v in rowh.values() if v > 1)
    jh = collections.defaultdict(list)
    for i, v in enumerate(data["전문"]):
        if v and v.strip():
            jh[hashlib.sha256(v.encode()).hexdigest()].append(i)
    dj = [g for g in jh.values() if len(g) > 1]
    res["dup_전문_groups"] = len(dj)
    res["dup_전문_extra"] = sum(len(g) - 1 for g in dj)
    res["dup_전문_sample"] = [[(data["판례정보일련번호"][i], data["사건번호"][i], data["데이터출처명"][i]) for i in g[:3]] for g in dj[:5]]
    strcols = [c for c in cols if isinstance(next((v for v in data[c] if v is not None), ""), str)]
    nfc = collections.Counter()
    nfc_col = collections.Counter()
    cdata = stub = br = 0
    for i in range(n):
        joined = "\x1e".join(data[c][i] or "" for c in strcols)
        k = nfc_class(joined)
        if k:
            nfc[k] += 1
            for c in strcols:
                if data[c][i] and not unicodedata.is_normalized("NFC", data[c][i]):
                    nfc_col[c] += 1
        if "<![CDATA[" in joined:
            cdata += 1
        if STUB_RE.search(joined):
            stub += 1
        if re.search(r"<\s*br\s*/?\s*>", joined, re.I):
            br += 1
    res["nfc_changed_records"] = sum(nfc.values())
    res["nfc_changed_by_class"] = dict(nfc)
    res["nfc_changed_by_column"] = dict(nfc_col)
    res["cdata_records"] = cdata
    res["stub_phrase_records"] = stub
    res["html_br_records"] = br
    lens = [len(v) for v in data["전문"] if v and v.strip()]
    res["전문_chars_nonempty"] = pct(lens)
    # 본문 실질: 【...】 머리줄만 있는 전문(README 의 「본문이 비어 있는 975건」 모양)
    hdr_only = collections.Counter()
    lt = {50: collections.Counter(), 100: collections.Counter()}
    for s_, v in zip(src, data["전문"]):
        v = v or ""
        if len(v) < 500:  # 긴 본문은 머리줄만일 수 없다(정규식 이차 시간 회피)
            body_wo = re.sub(r"【[^】]*】", "", v)
            body_wo = "\n".join(x for x in body_wo.split("\n") if not re.search(r",\s*\d심\s*$", x))
        else:
            body_wo = "x" * 10
        if len(body_wo.strip()) < 10:
            hdr_only[s_] += 1
        for th in lt:
            if len(v.strip()) < th:
                lt[th][s_] += 1
    res["전문_header_only_by_source"] = dict(hdr_only)
    res["전문_lt50_by_source"] = dict(lt[50])
    res["전문_lt100_by_source"] = dict(lt[100])
    res["선고일자_단기표기(4284xxxx~4294xxxx)"] = sum(1 for v in data["선고일자"] if v and 42840000 <= v < 42950000)
    ck = collections.defaultdict(set)
    for a, b_, c_ in zip(data["사건번호"], data["선고일자"], src):
        ck[(a, b_)].add(c_)
    res["cross_source_same_사건번호_선고일자"] = sum(1 for v in ck.values() if len(v) > 1)
    allc = [sum(len(data[c][i] or "") for c in strcols) for i in range(n)]
    res["all_text_chars"] = pct(allc)
    sd = data["선고일자"]
    res["선고일자_anomaly"] = {"null": sum(1 for v in sd if v is None),
                            "lt_19000101": sum(1 for v in sd if v is not None and v < 19000101),
                            "gt_20261231": sum(1 for v in sd if v is not None and v > 20261231)}
    # 아래 꼬리: 전문이 판시사항+판결요지보다 짧은 레코드(잘림 의심) / 가장 짧은 비어있지 않은 전문
    short = []
    for i in range(n):
        j = data["전문"][i] or ""
        if not j.strip():
            continue
        head = len(data["판시사항"][i] or "") + len(data["판결요지"][i] or "")
        if head > 0 and len(j) < head:
            short.append(i)
    res["전문_shorter_than_판시사항_plus_판결요지"] = len(short)
    order = sorted((i for i in range(n) if data["전문"][i] and data["전문"][i].strip()), key=lambda i: len(data["전문"][i]))
    res["shortest_전문_3"] = [{"판례정보일련번호": data["판례정보일련번호"][i], "사건번호": data["사건번호"][i],
                             "출처": data["데이터출처명"][i], "chars": len(data["전문"][i]),
                             "전문": data["전문"][i][:300]} for i in order[:3]]
    res["shorter_than_head_sample_3"] = [{"판례정보일련번호": data["판례정보일련번호"][i], "사건번호": data["사건번호"][i],
                                          "출처": data["데이터출처명"][i], "전문_chars": len(data["전문"][i]),
                                          "판시+요지_chars": len(data["판시사항"][i] or "") + len(data["판결요지"][i] or ""),
                                          "전문_head": data["전문"][i][:200]} for i in short[:3]]
    return res


def attachments(pool, admrul_rows):
    base = f"{LC}/admrul"
    rows = [json.loads(l) for l in open(f"{base}/files.jsonl", encoding="utf-8")]
    res = {"files_jsonl_rows": len(rows), "kind": dict(collections.Counter(r["kind"] for r in rows)),
           "ext_jsonl": dict(collections.Counter(r.get("ext") for r in rows).most_common()),
           "bytes_jsonl_sum": sum(r.get("bytes") or 0 for r in rows)}
    flc = collections.Counter(r["flSeq"] for r in rows)
    res["dup_flSeq_rows"] = sum(v for v in flc.values() if v > 1)
    pc = collections.Counter(r.get("path") for r in rows)
    res["dup_path_rows"] = sum(v for v in pc.values() if v > 1)
    # 디스크
    disk = []
    for dp, dn, fn in os.walk(f"{base}/files"):
        for f in fn:
            disk.append(os.path.join(dp, f))
    sizes = {p: os.path.getsize(p) for p in disk}
    res["disk_files"] = len(disk)
    res["disk_bytes"] = sum(sizes.values())
    res["disk_ext"] = dict(collections.Counter(os.path.splitext(p)[1].lower().lstrip(".") or "(none)" for p in disk).most_common())
    res["disk_zero_byte_files"] = [os.path.relpath(p, base) for p, s in sizes.items() if s == 0]
    # 대사
    covered_files = set()
    covered_dirs = []
    missing, size_mismatch, dir_rows = [], [], 0
    for r in rows:
        p = os.path.join(base, r["path"])
        if os.path.isfile(p):
            covered_files.add(p)
            if r.get("bytes") is not None and sizes.get(p) != r["bytes"]:
                size_mismatch.append((r["path"], r["bytes"], sizes.get(p)))
        elif os.path.isdir(p):
            dir_rows += 1
            covered_dirs.append(p + "/")
        else:
            missing.append({"path": r["path"], "flSeq": r["flSeq"], "ext": r.get("ext"),
                            "unzip_error": "unzip_error" in r, "name": r.get("name")})
    res["rows_path_is_file"] = len(covered_files)
    res["rows_path_is_dir_unzipped"] = dir_rows
    res["rows_path_missing"] = len(missing)
    res["rows_path_missing_list"] = missing
    res["rows_bytes_mismatch"] = size_mismatch[:20]
    res["rows_bytes_mismatch_count"] = len(size_mismatch)
    cd = tuple(covered_dirs)
    in_dir = [p for p in disk if p not in covered_files and p.startswith(cd)]
    orphan = [p for p in disk if p not in covered_files and not p.startswith(cd)]
    res["disk_files_inside_unzipped_dirs"] = len(in_dir)
    res["disk_files_inside_unzipped_dirs_bytes"] = sum(sizes[p] for p in in_dir)
    res["disk_files_not_in_jsonl"] = len(orphan)
    res["disk_files_not_in_jsonl_list"] = [os.path.relpath(p, base) for p in orphan][:50]
    # unzipped 목록 대 실제
    unz_listed = sum(len(r.get("unzipped") or []) for r in rows)
    res["unzipped_names_listed"] = unz_listed
    # sha256
    hashes = dict(zip(disk, pool.map(sha_file, disk, chunksize=16)))
    bad = []
    for r in rows:
        p = os.path.join(base, r["path"])
        if p in hashes and r.get("sha256") and hashes[p] != r["sha256"]:
            bad.append(r["path"])
    res["rows_sha256_mismatch"] = len(bad)
    res["rows_sha256_mismatch_sample"] = bad[:10]
    g = collections.defaultdict(list)
    for p, h in hashes.items():
        g[h].append(p)
    dg = {h: v for h, v in g.items() if len(v) > 1}
    res["disk_dup_sha256_groups"] = len(dg)
    res["disk_dup_sha256_extra_copies"] = sum(len(v) - 1 for v in dg.values())
    res["disk_dup_sha256_extra_bytes"] = sum(sizes[v[0]] * (len(v) - 1) for v in dg.values())
    big = sorted(dg.values(), key=lambda v: -len(v))[:5]
    res["disk_dup_sha256_largest_groups"] = [{"copies": len(v), "bytes_each": sizes[v[0]],
                                              "sample": [os.path.relpath(x, base) for x in v[:3]]} for v in big]
    # 작은 HTML 오류 응답 모양
    small = sorted(((s, p) for p, s in sizes.items() if s < 1024))
    res["disk_files_lt_1KB"] = len(small)
    res["disk_files_lt_1KB_sample"] = [(s, os.path.relpath(p, base)) for s, p in small[:10]]
    sniff = collections.Counter()
    for s, p in small:
        with open(p, "rb") as f:
            h = f.read(64).lower()
        sniff["html" if b"<html" in h or b"<!doctype" in h else "other"] += 1
    res["disk_files_lt_1KB_sniff"] = dict(sniff)
    # 확장자 대 실제 형식(앞 바이트)
    def fam(h):
        hl = h.lower()
        if h.lstrip(b"\r\n").startswith(b"%PDF"): return "pdf" if h.startswith(b"%PDF") else "pdf_leading_ws"
        if h.startswith(b"\xd0\xcf\x11\xe0"): return "ole(hwp5/xls/doc)"
        if h.startswith(b"PK"): return "zip(hwpx/ooxml)"
        if h.startswith(b"HWP Document File V3"): return "hwp3_legacy"
        if b"alert(" in hl: return "js_alert_stub"
        if b"hwpml" in hl: return "hwpml_xml"
        if b"<html" in hl or b"<!doctype html" in hl: return "html"
        if b"drmone" in hl or h.startswith(b"SCDSA"): return "drm"
        if h.startswith(b"\xff\xd8"): return "jpg"
        return "other"
    mag = collections.Counter()
    mm = collections.defaultdict(list)
    expect = {"pdf": "pdf", "hwp": "ole(hwp5/xls/doc)", "hwpx": "zip(hwpx/ooxml)", "xlsx": "zip(hwpx/ooxml)",
              "docx": "zip(hwpx/ooxml)", "xls": "ole(hwp5/xls/doc)", "doc": "ole(hwp5/xls/doc)", "jpg": "jpg"}
    for p in disk:
        with open(p, "rb") as f:
            h = f.read(512)
        e = os.path.splitext(p)[1].lower().lstrip(".")
        m = fam(h)
        mag[f"{e}|{m}"] += 1
        if e in expect and m != expect[e]:
            mm[f"{e}|{m}"].append(os.path.relpath(p, base))
    res["disk_ext_vs_magic"] = dict(mag.most_common())
    res["disk_ext_magic_mismatch_count"] = {k: len(v) for k, v in mm.items()}
    res["disk_ext_magic_mismatch_sample"] = {k: v[:5] for k, v in mm.items()}
    res["disk_js_alert_stub_files"] = mm.get("hwp|js_alert_stub", [])
    res["disk_junk_files(Thumbs.db/desktop.ini/~$)"] = [os.path.relpath(p, base) for p in disk
        if os.path.basename(p).startswith("~$") or os.path.basename(p).lower() in ("thumbs.db", "desktop.ini")]
    # HWP+PDF 쌍
    by_rule = collections.defaultdict(list)
    for r in rows:
        for rid in r["rules"]:
            by_rule[rid].append(r)
    hwp = {"hwp", "hwpx"}
    rules_both = sum(1 for v in by_rule.values()
                     if any((x.get("ext") or "").lower() in hwp for x in v) and any((x.get("ext") or "").lower() == "pdf" for x in v))
    # annex(=HWP 계열) 대 annex_pdf 를 같은 규칙·같은 label 로 짝짓기
    annex_pairs = 0
    attach_pairs = 0
    for v in by_rule.values():
        lab = collections.defaultdict(set)
        stem = collections.defaultdict(set)
        for x in v:
            e = (x.get("ext") or "").lower()
            fam = "hwp" if e in hwp else ("pdf" if e == "pdf" else e)
            if x["kind"] in ("annex", "annex_pdf") and x.get("label"):
                lab[x["label"]].add(fam)
            if x["kind"] == "attach":
                stem[os.path.splitext(x.get("filename") or x.get("name") or "")[0]].add(fam)
        annex_pairs += sum(1 for s in lab.values() if {"hwp", "pdf"} <= s)
        attach_pairs += sum(1 for s in stem.values() if {"hwp", "pdf"} <= s)
    res["rules_in_files_jsonl"] = len(by_rule)
    res["rules_with_hwp_and_pdf"] = rules_both
    res["annex_label_pairs_hwp_pdf"] = annex_pairs
    res["attach_samestem_pairs_hwp_pdf"] = attach_pairs
    # 규칙 id 대 raw 파일
    raw_stems = {r["name"][:-5] for r in admrul_rows}
    res["rules_in_jsonl_not_in_raw"] = len(set(by_rule) - raw_stems)
    res["raw_rules_with_첨부파일_or_별표_but_no_jsonl_row"] = sum(
        1 for r in admrul_rows if (r.get("has_첨부파일") or r.get("has_별표")) and r["name"][:-5] not in by_rule)
    nobody = [r["name"][:-5] for r in admrul_rows if not r.get("has_조문내용") and not r.get("has_조문")]
    res["admrul_no_조문_records"] = len(nobody)
    res["admrul_no_조문_records_with_jsonl_attachment"] = sum(1 for k in nobody if k in by_rule)
    res["admrul_no_조문_records_without_any_attachment_sample"] = [k for k in nobody if k not in by_rule][:10]
    res["admrul_no_조문_records_without_any_attachment"] = sum(1 for k in nobody if k not in by_rule)
    ff = [json.loads(l) for l in open(f"{base}/files_failed.jsonl", encoding="utf-8")]
    res["files_failed_rows"] = len(ff)
    res["files_failed_by_kind"] = dict(collections.Counter(r["kind"] for r in ff))
    res["files_failed_by_error"] = dict(collections.Counter(re.sub(r"[\d,]+B\).*", "B)", r.get("error", ""))[:60] for r in ff).most_common(10))
    return res


def main():
    out = {"generated": "2026-10-15", "by": "data-engineer (독립 기준선, ㉠ 실측)",
           "body_chars_definition": __doc__.strip().split("\n\n")[1]}
    with Pool(48) as pool:
        law, _ = json_source(f"{LC}/data/raw/*.json", "법령", pool, "법령")
        law["side_files"] = {"laws.jsonl_lines": sum(1 for _ in open(f"{LC}/data/laws.jsonl", "rb")),
                             "manifest.jsonl_lines": sum(1 for _ in open(f"{LC}/data/manifest.jsonl", "rb")),
                             "failed.jsonl_lines": sum(1 for _ in open(f"{LC}/data/failed.jsonl", "rb"))}
        out["법령"] = law
        print("law done", file=sys.stderr)
        adm, adm_rows = json_source(f"{LC}/admrul/raw/*.json", "AdmRulService", pool, "행정규칙")
        man = [json.loads(l) for l in open(f"{LC}/admrul/manifest.jsonl", encoding="utf-8")]
        fail = [json.loads(l) for l in open(f"{LC}/admrul/failed.jsonl", encoding="utf-8")]
        man_keys = {f"{m['행정규칙ID']}_{m['행정규칙일련번호']}" for m in man}
        raw_keys = {r["name"][:-5] for r in adm_rows}
        fail_keys = {f"{m['행정규칙ID']}_{m['행정규칙일련번호']}" for m in fail}
        adm["side_files"] = {"admrules.jsonl_lines": sum(1 for _ in open(f"{LC}/admrul/admrules.jsonl", "rb")),
                             "manifest.jsonl_lines": len(man), "manifest_distinct_keys": len(man_keys),
                             "failed.jsonl_lines": len(fail),
                             "failed_error_types": dict(collections.Counter(re.sub(r"ID=\d+.*", "", f.get("error", "")) for f in fail)),
                             "manifest_minus_raw": len(man_keys - raw_keys),
                             "manifest_minus_raw_minus_failed": sorted(man_keys - raw_keys - fail_keys)[:20],
                             "raw_minus_manifest": sorted(raw_keys - man_keys)[:20]}
        out["행정규칙"] = adm
        print("admrul done", file=sys.stderr)
        out["판례"] = precedent()
        print("prec done", file=sys.stderr)
        out["행정규칙_첨부"] = attachments(pool, adm_rows)
        print("attach done", file=sys.stderr)
    out["briefing_compare_㉢"] = {
        "법령_records": {"briefing": 5628, "measured": out["법령"]["records"]},
        "판례_records": {"briefing": 121708, "measured": out["판례"]["records"]},
        "행정규칙_records": {"briefing": 24168, "measured": out["행정규칙"]["records"]},
        "첨부_files_jsonl": {"briefing": 204852, "measured_rows": out["행정규칙_첨부"]["files_jsonl_rows"],
                           "measured_disk_files": out["행정규칙_첨부"]["disk_files"]},
    }
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/baseline.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print("wrote", f"{OUT}/baseline.json", file=sys.stderr)


if __name__ == "__main__":
    main()
