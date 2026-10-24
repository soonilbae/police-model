"""원천 레코드 ↔ text_jsonl 문서 대조(독립 검사): 한글 음절 보존(결손), 구조 수(조·부칙·별표), triage 대조, 섹션 결측률.
실행: cd /tmp && python3 -I src_recon.py <output/ingest> <corpus_dir> <out.json>
한글 보존: 원천의 렌더 대상 필드(키가 '내용'으로 끝나거나 별표제목·제목류)와 산출 문서(같은 레코드의 모든 문서)에서
  <…> 꼴(태그·꼬리표)을 양쪽 모두 지우고 NFC 후 한글 음절 Counter 를 비교, 원천에만 있는 음절 수 = 결손.
"""
import sys, os, json, glob, io, re, html, unicodedata
from collections import Counter, defaultdict
from multiprocessing import Pool, set_start_method
set_start_method("fork")
import zstandard
ing, corpus, out = sys.argv[1:4]
ANG = re.compile(r"<[^<>\n]{0,3000}>")  # 긴 꼬리표(날짜 수십 개)도 덮도록
HG = re.compile(r"[가-힣]")
PICK = dict(x.split("=") for x in os.environ.get("INGEST_PICK", "").split(",") if x)  # 예: law-raw=70e142620dc2,...
def only(name):
    d = glob.glob(os.path.join(ing, name, PICK.get(name, "*"), "manifest.json")); assert len(d) == 1, d; return os.path.dirname(d[0])
def docs(art):
    for p in sorted(glob.glob(os.path.join(art, "documents", "*.jsonl.zst"))):
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
            yield json.loads(ln)
def norm_src(s):
    s = ANG.sub(" ", s); s = html.unescape(s); s = unicodedata.normalize("NFC", s); return ANG.sub(" ", s)
def norm_out(s):
    return ANG.sub(" ", s)
def hg(s): return Counter(HG.findall(s))
TEXT_KEYS_EXTRA = {"별표제목"}
SKIP_KEYS = {"조문참고자료", "조문제목"}
def leaves(o, key=None, acc=None, keys=None):
    if acc is None: acc = []
    if isinstance(o, dict):
        for k, v in o.items(): leaves(v, k, acc, keys)
    elif isinstance(o, list):
        for v in o: leaves(v, key, acc, keys)
    elif isinstance(o, str):
        if keys is not None: keys[key] += 1
        if key and key not in SKIP_KEYS and (key.endswith("내용") or key in TEXT_KEYS_EXTRA): acc.append(o)
    return acc

def law_one(p):
    j = json.load(open(p))["법령"]; keys = Counter()
    parts = [j["기본정보"].get("법령명_한글", "")] if isinstance(j.get("기본정보"), dict) else []
    for top in ("조문", "부칙", "별표"):
        if j.get(top): parts += leaves(j[top], None, [], keys)
    units = j.get("조문", {}).get("조문단위", []) if isinstance(j.get("조문"), dict) else []
    if isinstance(units, dict): units = [units]
    bu = j.get("부칙", {}).get("부칙단위", []) if isinstance(j.get("부칙"), dict) else []
    if isinstance(bu, dict): bu = [bu]
    bp = j.get("별표", {}).get("별표단위", []) if isinstance(j.get("별표"), dict) else []
    if isinstance(bp, dict): bp = [bp]
    return dict(key=j["법령키"], hg=hg(norm_src("\n".join(parts))), n_art=sum(1 for u in units if u.get("조문여부") == "조문"),
                n_jeon=sum(1 for u in units if u.get("조문여부") == "전문"), nfc=any(unicodedata.normalize("NFC", html.unescape(x)) != html.unescape(x) for x in parts), n_bu=len(bu), n_annex=len(bp), keys=keys, title=parts[0] if parts else "")

def adm_one(p):
    j = json.load(open(p))["AdmRulService"]; keys = Counter(); info = j.get("행정규칙기본정보", {})
    parts = [info.get("행정규칙명", "")]
    for top in ("조문내용", "조문", "부칙", "별표"):
        v = j.get(top)
        if v is None: continue
        if top == "조문내용": parts += [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str)]
        else: parts += leaves(v, None, [], keys)
    bp = j.get("별표", {}).get("별표단위", []) if isinstance(j.get("별표"), dict) else []
    if isinstance(bp, dict): bp = [bp]
    has_body = bool(j.get("조문내용")) or bool(j.get("조문"))
    att = j.get("첨부파일") or {}
    return dict(key=info.get("행정규칙일련번호"), name=os.path.basename(p), hg=hg(norm_src("\n".join(parts))), n_annex=len(bp), has_body=has_body,
                has_att_json=bool(att and att.get("첨부파일명")), nfc=any(unicodedata.normalize("NFC", html.unescape(x)) != html.unescape(x) for x in parts), keys=keys, 현행=info.get("현행여부"), 형식=info.get("조문형식여부"))

def deficit(a, b): return sum(max(0, v - b.get(k, 0)) for k, v in a.items())

R = {}
ONLY = set(sys.argv[4].split(",")) if len(sys.argv) > 4 else {"law", "precedent", "admrul"}
def dump(name):
    json.dump(R[name], open(out.replace(".json", f".{name}.json"), "w"), ensure_ascii=False, indent=1, default=list)
    print(name, "done", flush=True)
pool = Pool(48)
if "law" in ONLY:
    # ---------- law ----------
    art = only("law-text")
    src = {r["key"]: r for r in pool.map(law_one, sorted(glob.glob(os.path.join(corpus, "lawcorpus/data/raw/*.json"))), chunksize=20)}
    outhg = defaultdict(Counter); n_h2 = Counter(); n_bu_h2 = Counter(); n_annex = Counter(); addenda_tags = Counter(); main_tag_lines = Counter()
    AMEND = re.compile(r"<\s*(?:(?:개정|신설|전문개정|본조신설|타법개정|제목개정|일부개정|삭제)\s*)?['‘’]?\s*\d{2,4}\s*\.\s*\d{1,2}\s*\.\s*\d{1,2}\s*\.?(?:\s*,\s*(?:(?:개정|신설|전문개정|본조신설|타법개정|제목개정|일부개정|삭제)\s*)?['‘’]?\s*\d{2,4}\s*\.\s*\d{1,2}\s*\.\s*\d{1,2}\s*\.?)*\s*>")
    resid = Counter(); resid_where = Counter(); resid_samples = defaultdict(list)
    def where(line, kind):
        if line.startswith("```") : return "code"
        if line.startswith("## "): return kind + ":h2"
        if line.startswith("# "): return kind + ":h1"
        if re.match(r"^제\d+(편|장|절|관)", line): return kind + ":편장절머리"
        if line.lstrip().startswith("- "): return kind + ":list"
        return kind + ":para"
    def tagscan(d, kind):
        infence = False
        for line in d["text"].split("\n"):
            if line.startswith("```"): infence = not infence; continue
            for m in AMEND.finditer(line):
                w = "code" if infence else where(line, kind)
                resid_where[w] += 1
                if len(resid_samples[w]) < 4: resid_samples[w].append((d["id"], line[:160]))
    for d in docs(art):
        k = d["metadata"]["doc_kind"]; lk = d["metadata"]["src"]["법령키"]
        t = d["text"]; lines = t.split("\n")
        body = "\n".join(lines[1:]) if lines and lines[0].startswith("# ") else t  # 제목 줄(모든 문서에 반복) 제외
        if k == "law_main": body = t  # main 은 제목 1회 포함(원천 법령명 1회)
        if k == "law_addenda": body = "\n".join(l for l in lines[1:])
        outhg[lk].update(hg(norm_out(body)))
        if k == "law_main": n_h2[lk] = sum(1 for l in lines if l.startswith("## "))
        if k == "law_addenda": n_bu_h2[lk] = sum(1 for l in lines if l.startswith("## "))
        if k == "law_annex": n_annex[lk] += 1
        tagscan(d, k)
    defs = {k: deficit(s["hg"], outhg.get(k, Counter())) for k, s in src.items()}
    srch = sum(sum(s["hg"].values()) for s in src.values())
    R["law"] = dict(artifact=os.path.basename(art), records=len(src), nfc_changed_rendered_fields=sum(1 for v in src.values() if v['nfc']), src_hangul=srch, out_hangul=sum(sum(c.values()) for c in outhg.values()),
        hangul_deficit_total=sum(defs.values()), records_with_deficit=sum(1 for v in defs.values() if v > 0),
        worst_deficit=sorted(((v, k) for k, v in defs.items() if v > 0), reverse=True)[:10],
        art_count_mismatch=[(k, s["n_art"], n_h2.get(k)) for k, s in src.items() if s["n_art"] != n_h2.get(k)][:20],
        art_count_mismatch_n=sum(1 for k, s in src.items() if s["n_art"] != n_h2.get(k)),
        bu_count_mismatch_n=sum(1 for k, s in src.items() if s["n_bu"] != n_bu_h2.get(k)), bu_count_mismatch=[(k, s["n_bu"], n_bu_h2.get(k)) for k, s in src.items() if s["n_bu"] != n_bu_h2.get(k)][:10],
        annex_count_mismatch_n=sum(1 for k, s in src.items() if s["n_annex"] != n_annex.get(k, 0)),
        annex_src_total=sum(s["n_annex"] for s in src.values()), jeon_units=sum(s["n_jeon"] for s in src.values()),
        amend_residual_where=resid_where, amend_residual_samples=resid_samples,
        leaf_keys=sum((s["keys"] for s in src.values()), Counter()))
    dump("law")
if "precedent" in ONLY:
    # ---------- precedent ----------
    import pyarrow.parquet as pq
    art = only("precedent-text")
    cols = ["판례정보일련번호", "사건명", "사건번호", "판시사항", "판결요지", "참조조문", "참조판례", "전문", "데이터출처명"]
    P = {}
    for f in sorted(glob.glob(os.path.join(corpus, "lawcorpus/hf_joonhok/data/train-*.parquet"))):
        t = pq.read_table(f, columns=cols).to_pylist()
        for r in t: P[r["판례정보일련번호"]] = r
    HDR = re.compile(r"^【[^】]*】$")
    def header_only(r):
        if any(r[c] for c in ("판시사항", "판결요지", "참조조문", "참조판례")): return False
        j = r["전문"] or ""
        lines = [l.strip() for l in j.split("\n") if l.strip()]
        rest = []; after_rel = False
        for l in lines:
            if HDR.match(l): after_rel = l.replace(" ", "") == "【연관판결】"; continue
            if after_rel and re.match(r"^[^,]+,[^,]+,[^,]*$", l): continue
            rest.append(l)
        return not "".join(rest).strip()
    eb_src = {k for k, r in P.items() if header_only(r)}
    eb_out = set(); null_jeon = {k for k, r in P.items() if r["전문"] is None}
    sec_out = Counter(); sec_src = Counter(); pdefs = {}; nfc_changed = 0; sec_mismatch = []
    for d in docs(art):
        k = int(d["id"].split(":")[1]); r = P[k]
        if (d["metadata"]["triage"] or {}).get("exclude_reason") == "empty_body": eb_out.add(k)
        if d["metadata"]["nfc"]["changed"]: nfc_changed += 1
        t = d["text"]
        for s in ("판시사항", "판결요지", "참조조문", "참조판례", "전문"):
            a = ("\n## " + s + "\n") in ("\n" + t + "\n"); b = r[s] is not None and r[s].strip() != ""
            sec_out[s] += a; sec_src[s] += b
            if a != b and len(sec_mismatch) < 10: sec_mismatch.append((k, s, a, b))
        sh = hg(norm_src("\n".join(x for x in (r["사건명"], r["사건번호"], r["판시사항"], r["판결요지"], r["참조조문"], r["참조판례"], r["전문"]) if x)))
        pdefs[k] = deficit(sh, hg(norm_out(t)))
    R["precedent"] = dict(artifact=os.path.basename(art), records=len(P), empty_body_src_rule=len(eb_src), empty_body_out=len(eb_out),
        eb_src_minus_out=sorted(eb_src - eb_out)[:20], eb_out_minus_src=sorted(eb_out - eb_src)[:20],
        null_전문=[(k, P[k]["사건번호"], P[k]["데이터출처명"], bool(P[k]["판시사항"]), k in eb_out) for k in sorted(null_jeon)],
        eb_by_source=Counter(P[k]["데이터출처명"] for k in eb_out),
        sections_out=sec_out, sections_src_nonnull=sec_src, section_mismatch=sec_mismatch, nfc_changed_docs=nfc_changed,
        hangul_deficit_total=sum(pdefs.values()), records_with_deficit=sum(1 for v in pdefs.values() if v > 0),
        worst_deficit=sorted(((v, k) for k, v in pdefs.items() if v > 0), reverse=True)[:10])
    dump("precedent")
if "admrul" in ONLY:
    # ---------- admrul ----------
    art = only("admrul-text"); rawart = only("admrul-raw")
    src = {}
    for r in pool.map(adm_one, sorted(glob.glob(os.path.join(corpus, "lawcorpus/admrul/raw/*.json"))), chunksize=50): src[r["key"]] = r
    # raw 첨부의 attached_to
    att_rules = Counter(); att_rules_usable = Counter()
    for p in sorted(glob.glob(os.path.join(rawart, "index", "*.jsonl.zst"))):
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
            x = json.loads(ln)
            for a in x["attached_to"]:
                att_rules[a] += 1
                if not x["triage"]["exclude_reason"]: att_rules_usable[a] += 1
    outhg = defaultdict(Counter); n_annex = Counter(); ex = Counter(); ex_detail = Counter(); resid_where.clear(); resid_samples.clear(); mainex = {}
    for d in docs(art):
        k = d["metadata"]["doc_kind"]; sk = d["metadata"]["src"]["행정규칙일련번호"]; t = d["text"]; lines = t.split("\n")
        body = t if k == "admrul_main" else "\n".join(lines[1:])
        outhg[sk].update(hg(norm_out(body)))
        if k == "admrul_annex": n_annex[sk] += 1
        er = (d["metadata"]["triage"] or {}).get("exclude_reason")
        if er: ex[(k, er)] += 1
        if k == "admrul_main": mainex[sk] = er
        tagscan(d, k)
    defs = {k: deficit(s["hg"], outhg.get(k, Counter())) for k, s in src.items()}
    nobody = [k for k, s in src.items() if not s["has_body"]]
    R["admrul"] = dict(artifact=os.path.basename(art), records=len(src), nfc_changed_rendered_fields=sum(1 for v in src.values() if v['nfc']), src_hangul=sum(sum(s["hg"].values()) for s in src.values()),
        out_hangul=sum(sum(c.values()) for c in outhg.values()), hangul_deficit_total=sum(defs.values()), records_with_deficit=sum(1 for v in defs.values() if v > 0),
        worst_deficit=sorted(((v, k, src[k]["name"]) for k, v in defs.items() if v > 0), reverse=True)[:12],
        annex_count_mismatch_n=sum(1 for k, s in src.items() if s["n_annex"] != n_annex.get(k, 0)), annex_src_total=sum(s["n_annex"] for s in src.values()),
        exclude_by_kind={f"{a}|{b}": c for (a, b), c in ex.items()},
        no_body_records=len(nobody), no_body_main_exclude=Counter(str(mainex.get(k)) for k in nobody),
        no_body_with_att_rows=sum(1 for k in nobody if att_rules.get("admrul:" + k)),
        main_exclude_by_attach=Counter(f"{mainex.get(k)}|att_rows={'Y' if att_rules.get('admrul:'+k) else 'N'}|usable={'Y' if att_rules_usable.get('admrul:'+k) else 'N'}|json_att={'Y' if s['has_att_json'] else 'N'}|body={'Y' if s['has_body'] else 'N'}" for k, s in src.items() if mainex.get(k)),
        amend_residual_where=resid_where, amend_residual_samples=resid_samples,
        leaf_keys=sum((s["keys"] for s in src.values()), Counter()))
    dump("admrul")
