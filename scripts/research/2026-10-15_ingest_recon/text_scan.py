"""ingest text_jsonl 산출 전수 스캔(독립 검사, 제품 코드 import 안 함).
실행: cd /tmp && python3 -I <this> <artifact_dir> <out_json>
"""
import sys, os, json, re, unicodedata, hashlib, statistics
from collections import Counter, defaultdict
from multiprocessing import Pool, set_start_method
import zstandard

AMEND = re.compile(r"<\s*(?:(?:개정|신설|전문개정|본조신설|타법개정|제목개정|일부개정|삭제)\s*)?[\'‘’]?\s*\d{2,4}\s*\.\s*\d{1,2}\s*\.\s*\d{1,2}\s*\.?(?:\s*,\s*(?:(?:개정|신설|전문개정|본조신설|타법개정|제목개정|일부개정|삭제)\s*)?[\'‘’]?\s*\d{2,4}\s*\.\s*\d{1,2}\s*\.\s*\d{1,2}\s*\.?)*\s*>")
AMEND_LOOSE = re.compile(r"<\s*(개정|신설|전문개정|본조신설|타법개정|제목개정|일부개정|삭제)[^<>\n]{0,80}>")
BRACKET_REF = re.compile(r"\[(전문개정|본조신설|제목개정|종전|시행일|타법개정|개정)[^\]\n]{0,60}\]")
HEAD = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]|$)")
FENCE = re.compile(r"^ {0,3}(```|~~~)")
SEP = re.compile(r"^\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)+\|?\s*$")
NFD_JAMO = re.compile(r"[ᄀ-ᇿꥠ-꥿ힰ-퟿]")
HTML_TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9]{0,20}(?:\s[^<>\n]{0,200})?/?>")  # 유계(긴 줄 역추적 방지)
ENTITY = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]{1,31}|#\d{1,7}|#[xX][0-9A-Fa-f]{1,6});")
HANGUL_TOK = re.compile(r"[가-힣]+")
PAGE = re.compile(r"<!--|<\s*page|\[\s*page\s*\d|-\s*\d+\s*-\s*$")

def cells(line):
    s = line.strip()
    if s.startswith("|"): s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"): s = s[:-1]
    return len(re.split(r"(?<!\\)\|", s))

def scan_shard(path):
    st = Counter(); bykind = defaultdict(list); ex = Counter(); fl = Counter()
    kindc = Counter(); dupg = Counter(); ids = []
    worst = defaultdict(list)  # name -> [(val,id)]
    samples = defaultdict(list)
    per_raw = Counter()
    prec_sections = Counter(); prec_section_combo = Counter()
    eoj = []
    foreign = Counter()
    nfc_meta_bad = 0
    raw_chars = Counter()
    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as f, dctx.stream_reader(f) as r:
        import io
        for ln in io.TextIOWrapper(r, encoding="utf-8"):
            d = json.loads(ln)
            did = d["id"]; t = d["text"]; m = d.get("metadata", {})
            ids.append(did)
            k = m.get("doc_kind"); kindc[k] += 1
            L = len(t); bykind[k].append(L)
            raw_chars[m.get("raw_file_id")] += L
            tri = m.get("triage") or {}
            er = tri.get("exclude_reason")
            if er: ex[(k, er)] += 1
            for x in tri.get("flags", []): fl[(k, x)] += 1
            if tri.get("dup_group"): dupg[tri["dup_group"]] += 1
            rd = m.get("render")
            if not rd or rd.get("dialect") != "md-v1": st["render_bad"] += 1
            if not unicodedata.is_normalized("NFC", t): st["text_not_nfc"] += 1; samples["not_nfc"].append(did)
            ms = json.dumps(m, ensure_ascii=False)
            if not unicodedata.is_normalized("NFC", ms): nfc_meta_bad += 1
            nj = len(NFD_JAMO.findall(t))
            if nj: st["docs_with_conjoining_jamo"] += 1; st["conjoining_jamo_chars"] += nj; samples["jamo"].append(did)
            if t != t.strip(): st["not_stripped"] += 1
            if not t: st["empty_text"] += 1
            # line scan
            infence = False; fence_lines = 0; code_chars = 0; nfence = 0; codeblocks_text = 0
            lines = t.split("\n")
            tbl = None  # (ncols, rows)
            heads = Counter()
            for i, line in enumerate(lines):
                fm = FENCE.match(line)
                if fm:
                    nfence += 1
                    if not infence and line.strip() == "```text": codeblocks_text += 1
                    infence = not infence; continue
                if infence:
                    code_chars += len(line) + 1
                    if "<!--" in line: st["html_comment_in_code"] += 1
                    if AMEND.search(line): st["amend_tag_in_code_lines"] += 1; st[f"amend_where:{k}:code"] += len(AMEND.findall(line))
                    continue
                hm = HEAD.match(line)
                if hm:
                    heads[len(hm.group(1))] += 1
                    if len(hm.group(1)) >= 4: st["heading_depth_ge4"] += 1; samples["head4"].append((did, line[:80]))
                if line != line.rstrip(): st["trailing_ws_lines"] += 1
                if line[:1] == " " and not re.match(r"^(  )+(- |  )", line) and not re.match(r"^  +\S", line):
                    st["odd_leading_ws"] += 1
                if line.startswith(" ") and not re.match(r"^(  )+", line): st["odd_indent_parity"] += 1
                if "<!--" in line: st["html_comment"] += 1; samples["comment"].append((did, line[:80]))
                # tables
                if line.startswith("|"):
                    if tbl is None: tbl = [line]
                    else: tbl.append(line)
                else:
                    if tbl is not None:
                        _tab(tbl, st, samples, did); tbl = None
                # foreign (outside fences, not table rows produced by renderer -> check later)
                if "**" in line or "__" in line: foreign["emphasis"] += 1
                if "](" in line or re.search(r"<https?://|https?://", line): foreign["link"] += 1
                if "![" in line: foreign["image"] += 1
                if "[^" in line: foreign["footnote_ref"] += 1
                if "`" in line: foreign["inline_code"] += 1
                if line.startswith(">"): foreign["blockquote"] += 1
                stripped_amend = AMEND.sub("", line)
                if HTML_TAG.search(stripped_amend): foreign["html_tag"] += 1; samples["html_tag"].append((did, HTML_TAG.search(stripped_amend).group(0)[:60]))
                if ENTITY.search(line): foreign["html_entity"] += 1
                if "<![CDATA[" in line or "]]>" in line: foreign["cdata_marker"] += 1
                if AMEND.search(line):
                    w = ("h2" if line.startswith("## ") else "h1" if line.startswith("# ") else "편장절머리" if re.match(r"^제\d+(편|장|절|관)", line)
                         else "list" if line.lstrip().startswith("- ") else "table" if line.startswith("|") else "para")
                    st[f"amend_where:{k}:{w}"] += len(AMEND.findall(line))
                    st["amend_tag_lines"] += 1; st["amend_tags"] += len(AMEND.findall(line))
                    samples["amend"].append((did, AMEND.search(line).group(0)))
                elif AMEND_LOOSE.search(line):
                    st["amend_loose_lines"] += 1; samples["amend_loose"].append((did, AMEND_LOOSE.search(line).group(0)[:80]))
                if BRACKET_REF.search(line):
                    st["bracket_ref_lines"] += 1; samples["bracket"].append((did, BRACKET_REF.search(line).group(0)[:60]))
                if "[그림]" in line: st["img_placeholder"] += line.count("[그림]")
            if tbl is not None: _tab(tbl, st, samples, did)
            if infence: st["unclosed_fence_docs"] += 1; samples["unclosed"].append(did)
            if nfence: st["docs_with_fence"] += 1
            st["fences"] += nfence // 2; st["code_chars"] += code_chars; st[f"code_chars:{k}"] += code_chars; st[f"chars:{k}"] += L
            if codeblocks_text: st[f"docs_with_textfence:{k}"] += 1
            st["chars"] += L
            for h, c in heads.items(): st[f"heading_d{h}"] += c
            # precedent sections
            if k == "precedent":
                secs = tuple(s for s in ("판시사항", "판결요지", "참조조문", "참조판례", "전문") if f"\n## {s}\n" in "\n" + t + "\n")
                for s in secs: prec_sections[s] += 1
                prec_section_combo[secs] += 1
                if t.count("\n## ") != len(secs): st["prec_extra_h2"] += 1
            # eojeol
            toks = HANGUL_TOK.findall(t)
            if len(toks) >= 50:
                eoj.append(round(sum(map(len, toks)) / len(toks), 3))
                if sum(map(len, toks)) / len(toks) > 4.5: samples["eojeol_gt45"].append((did, round(sum(map(len, toks)) / len(toks), 2)))
            for key in ("short", "long"):
                worst[key].append((L, did))
            worst["short"] = sorted(worst["short"])[:5]
            worst["long"] = sorted(worst["long"], reverse=True)[:5]
    for kk in samples: samples[kk] = samples[kk][:15]
    return dict(st=st, bykind={k: v for k, v in bykind.items()}, ex={f"{a}|{b}": c for (a, b), c in ex.items()},
                fl={f"{a}|{b}": c for (a, b), c in fl.items()}, kindc=kindc, dupg=dupg, ids=ids, worst=worst,
                samples=samples, raw_chars=raw_chars, prec_sections=prec_sections,
                prec_combo={"+".join(k) or "(none)": v for k, v in prec_section_combo.items()}, eoj=eoj, foreign=foreign,
                nfc_meta_bad=nfc_meta_bad)

def _tab(rows, st, samples, did):
    st["pipe_blocks"] += 1
    if len(rows) >= 2 and SEP.match(rows[1].strip()):
        st["gfm_tables"] += 1
        n = cells(rows[0])
        bad = [r for r in rows if cells(r) != n]
        if bad: st["gfm_tables_colmismatch"] += 1; samples["colmismatch"].append((did, n, bad[0][:100]))
        st["gfm_rows"] += len(rows) - 2
    else:
        st["pipe_blocks_not_table"] += 1; samples["pipe_not_table"].append((did, rows[0][:80]))

def pct(v, q):
    v = sorted(v); return v[min(len(v) - 1, int(q * len(v)))] if v else None

if __name__ == "__main__":
    set_start_method("fork")
    art, out = sys.argv[1], sys.argv[2]
    shards = sorted(os.path.join(art, "documents", f) for f in os.listdir(os.path.join(art, "documents")))
    with Pool(len(shards)) as p:
        res = p.map(scan_shard, shards)
    st = Counter(); bykind = defaultdict(list); ex = Counter(); fl = Counter(); kindc = Counter(); dupg = Counter(); ids = []
    worst_s = []; worst_l = []; samples = defaultdict(list); raw_chars = Counter(); ps = Counter(); pc = Counter(); eoj = []; foreign = Counter(); nmb = 0
    for r in res:
        st.update(r["st"]); ex.update(r["ex"]); fl.update(r["fl"]); kindc.update(r["kindc"]); dupg.update(r["dupg"]); ids += r["ids"]
        for k, v in r["bykind"].items(): bykind[k] += v
        worst_s += r["worst"]["short"]; worst_l += r["worst"]["long"]
        for k, v in r["samples"].items(): samples[k] += v
        raw_chars.update(r["raw_chars"]); ps.update(r["prec_sections"]); pc.update(r["prec_combo"]); eoj += r["eoj"]; foreign.update(r["foreign"]); nmb += r["nfc_meta_bad"]
    order_ok = all(ids[i] < ids[i + 1] for i in range(len(ids) - 1))
    lens = {k: dict(n=len(v), min=min(v), p50=pct(v, .5), p99=pct(v, .99), max=max(v), sum=sum(v)) for k, v in bykind.items()}
    o = dict(artifact=art, docs=len(ids), unique_ids=len(set(ids)), order_ok=order_ok, kinds=kindc, lens=lens, st=st,
             exclude=ex, flags=fl, dup_groups=sum(1 for v in dupg.values() if v >= 2), dup_docs=sum(v for v in dupg.values() if v >= 2),
             dup_singletons=sum(1 for v in dupg.values() if v < 2),
             shortest=sorted(worst_s)[:8], longest=sorted(worst_l, reverse=True)[:5],
             prec_sections=ps, prec_combo=pc, eojeol=dict(n=len(eoj), p50=pct(eoj, .5), p99=pct(eoj, .99), gt45=sum(1 for x in eoj if x > 4.5)),
             foreign_mine=foreign, nfc_meta_bad=nmb, samples={k: v[:20] for k, v in samples.items()},
             raw_chars=raw_chars)
    json.dump(o, open(out, "w"), ensure_ascii=False, indent=1, default=list)
    print(json.dumps({k: o[k] for k in ("docs", "unique_ids", "order_ok", "kinds", "lens", "st", "exclude", "flags", "dup_groups", "dup_docs", "dup_singletons", "prec_sections", "eojeol", "foreign_mine", "nfc_meta_bad")}, ensure_ascii=False, default=list))
