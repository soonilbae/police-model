"""hwp2md 원천 기준선 ① 모집단·② 본문이 첨부에만 있는 문서 (읽기만).
출력: work/research/2026-10-23_hwp2md/population.json, rows.jsonl(후보 행 + 기관·biA 연결)
"""
import io, json, glob, os, re, sys
from collections import Counter, defaultdict
import zstandard

ROOT = "/DATA/police-model"
RAW = f"{ROOT}/output/ingest/admrul-raw/b3616bd230f4"
TXT = f"{ROOT}/output/ingest/admrul-text/6a455922fe90"
CORPUS = f"{ROOT}/corpus"
OUT = f"{ROOT}/work/research/2026-10-23_hwp2md"
CAND = {"hwp", "hwpx", "hml", "docx", "xlsx"}

def zlines(path):
    with open(path, "rb") as f:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
            yield json.loads(l)

rows = [r for f in sorted(glob.glob(f"{RAW}/index/*.zst")) for r in zlines(f)]
print("raw rows", len(rows), file=sys.stderr)

# 원천 JSON: 일련번호 -> 소관부처명, 현행여부, 첨부 flSeq(main), 별표키 -> flSeq
def flseq(link):
    m = re.search(r"flSeq=(\d+)", link or "")
    return m.group(1) if m else None
serial_meta = {}
annex_links = {}   # (serial, 별표키) -> [flSeq]
main_links = {}    # serial -> [flSeq]
for p in glob.glob(f"{CORPUS}/lawcorpus/admrul/raw/*.json"):
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    s = d.get("AdmRulService") or {}
    b = s.get("행정규칙기본정보") or {}
    ser = b.get("행정규칙일련번호") or os.path.basename(p).split("_")[-1][:-5]
    serial_meta[ser] = {"org": b.get("소관부처명"), "current": b.get("현행여부"),
                        "name": b.get("행정규칙명"), "kind": b.get("행정규칙종류")}
    att = s.get("첨부파일") or {}
    lk = att.get("첨부파일링크") or []
    if isinstance(lk, str): lk = [lk]
    main_links[ser] = [x for x in map(flseq, lk) if x]
    an = (s.get("별표") or {}).get("별표단위") or []
    if isinstance(an, dict): an = [an]
    for u in an:
        ks = [flseq(u.get("별표서식파일링크")), flseq(u.get("별표서식PDF파일링크"))]
        annex_links[(ser, u.get("별표키"))] = [k for k in ks if k and k != "0"]
print("raw json", len(serial_meta), file=sys.stderr)

def org_of(row):
    orgs = set()
    for a in row["attached_to"]:
        m = serial_meta.get(a.split(":")[1])
        if m: orgs.add(m["org"])
    return sorted(o or "?" for o in orgs)

def fl_of(row):
    return os.path.basename(row["path"]).split(".")[0]

by_fl = defaultdict(list)
for r in rows:
    if r["origin"]["subtype"] != "record":
        by_fl[fl_of(r)].append(r)

# 문서: body_in_attachment
docs = []
for f in sorted(glob.glob(f"{TXT}/documents/*.zst")):
    for d in zlines(f):
        m = d["metadata"]; src = m.get("src") or {}
        docs.append({"id": d["id"], "kind": m["doc_kind"], "ex": m["triage"]["exclude_reason"],
                     "org": src.get("소관부처명"), "serial": src.get("행정규칙일련번호"),
                     "annex_key": src.get("별표키"), "chars": len(d["text"])})
biA = [d for d in docs if d["ex"] == "body_in_attachment"]

def files_for_doc(d):
    ser = d["serial"] or d["id"].split(":")[1]
    if d["kind"] == "admrul_annex":
        fls = annex_links.get((ser, d["annex_key"]), [])
    else:
        fls = main_links.get(ser, [])
    out = []
    for fl in fls:
        out += by_fl.get(fl, [])
    return out

res = {}
cand = [r for r in rows if r["format"] in CAND]
res["raw_rows"] = len(rows)
res["raw_by_format"] = Counter(r["format"] for r in rows)
res["cand_by_format"] = Counter(r["format"] for r in cand)
res["cand_bytes_by_format"] = Counter()
for r in cand: res["cand_bytes_by_format"][r["format"]] += r["size"]
res["cand_format_subtype"] = Counter(f'{r["format"]}|{r["origin"]["subtype"]}' for r in cand)
res["cand_format_magic"] = Counter(f'{r["format"]}|{r["magic"]}' for r in cand)
res["cand_exclude"] = Counter(f'{r["format"]}|{r["triage"]["exclude_reason"]}' for r in cand)
res["cand_flags"] = Counter(f'{r["format"]}|{fl}' for r in cand for fl in r["triage"]["flags"])
res["cand_canonical"] = Counter(f'{r["format"]}|canon={r["triage"]["canonical"]}|of={(r["triage"]["canonical_of"] or "").rsplit(".",1)[-1] if r["triage"]["canonical_of"] else None}' for r in cand)
# 확장자 대 magic
res["ext_vs_magic_all"] = Counter(f'{os.path.splitext(r["path"])[1].lower()}|{r["format"]}|{r["magic"]}' for r in rows if r["triage"]["flags"] and "format_mismatch" in r["triage"]["flags"])
# 형식 다른 짝: noncanonical 이 가리키는 정본 형식
canon_pairs = Counter()
for r in rows:
    co = r["triage"]["canonical_of"]
    if co:
        canon_pairs[f'{r["format"]}->{co.rsplit(".",1)[-1].lower()}'] += 1
res["noncanonical_twin_pairs"] = canon_pairs
# 같은 규칙(attached_to)에 HWP 계열과 PDF 가 함께
rule_fmts = defaultdict(Counter)
for r in rows:
    for a in r["attached_to"]:
        rule_fmts[a][r["format"]] += 1
res["rules_with_attach"] = len(rule_fmts)
res["rules_hwp_and_pdf"] = sum(1 for c in rule_fmts.values() if (c["hwp"] or c["hwpx"]) and c["pdf"])
res["rules_hwp_only"] = sum(1 for c in rule_fmts.values() if (c["hwp"] or c["hwpx"]) and not c["pdf"])
res["rules_pdf_only"] = sum(1 for c in rule_fmts.values() if not (c["hwp"] or c["hwpx"]) and c["pdf"])
res["cand_attached_to_len"] = Counter(len(r["attached_to"]) for r in cand)
res["cand_attached_to_noncurrent"] = sum(1 for r in cand if r["attached_to"] and all(serial_meta.get(a.split(":")[1], {}).get("current") == "N" for a in r["attached_to"]))
res["cand_org_top"] = Counter("|".join(org_of(r)) for r in cand).most_common(15)
POL = {"경찰청", "해양경찰청"}
res["cand_police_by_format"] = Counter(r["format"] for r in cand if POL & set(org_of(r)))
res["cand_police_by_format_canon_noex"] = Counter(r["format"] for r in cand if POL & set(org_of(r)) and r["triage"]["canonical"] and not r["triage"]["exclude_reason"])
res["cand_canon_noex_by_format"] = Counter(r["format"] for r in cand if r["triage"]["canonical"] and not r["triage"]["exclude_reason"])
# biA
res["docs"] = len(docs)
res["biA_docs"] = len(biA)
res["biA_by_kind"] = Counter(d["kind"] for d in biA)
res["biA_rules"] = len({d["serial"] or d["id"].split(":")[1] for d in biA})
res["biA_by_org_top"] = Counter(d["org"] for d in biA).most_common(20)
res["biA_police"] = Counter(f'{d["org"]}|{d["kind"]}' for d in biA if d["org"] in POL)
res["biA_police_rules"] = Counter(d["org"] for d in {(d["serial"]): d for d in biA if d["org"] in POL}.values())
biA_file_fmt = Counter(); biA_nofile = 0; biA_fmtset = Counter(); biA_ids = defaultdict(list)
for d in biA:
    fs = files_for_doc(d)
    if not fs: biA_nofile += 1
    fmts = sorted({f["format"] for f in fs})
    biA_fmtset["+".join(fmts) or "(없음)"] += 1
    for f in fs:
        biA_file_fmt[f["format"]] += 1
        biA_ids[f["id"]].append(d["id"])
res["biA_docs_without_linked_file"] = biA_nofile
res["biA_doc_formatset"] = biA_fmtset
res["biA_linked_files_by_format"] = biA_file_fmt
res["biA_linked_distinct_files"] = len(biA_ids)
res["biA_police_formatset"] = Counter("+".join(sorted({f["format"] for f in files_for_doc(d)})) or "(없음)" for d in biA if d["org"] in POL)
# 경찰 규칙 총수
res["police_main_docs"] = Counter(d["org"] for d in docs if d["kind"] == "admrul_main" and d["org"] in POL)
json.dump(res, open(f"{OUT}/population.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=dict)
with open(f"{OUT}/cand_rows.jsonl", "w", encoding="utf-8") as w:
    for r in cand:
        w.write(json.dumps({"id": r["id"], "path": r["path"], "format": r["format"], "magic": r["magic"],
                            "size": r["size"], "sha256": r["sha256"], "subtype": r["origin"]["subtype"],
                            "canonical": r["triage"]["canonical"], "exclude_reason": r["triage"]["exclude_reason"],
                            "flags": r["triage"]["flags"], "attached_to": r["attached_to"], "orgs": org_of(r),
                            "biA_docs": biA_ids.get(r["id"], [])}, ensure_ascii=False) + "\n")
print("ok", file=sys.stderr)
