"""결함 A(행정규칙 원천의 짝 없는 `<Table 00>` 류 뒤 문장 손실) 해소 확인 — 회차 1 recon/unpaired_table.py 를 확정 id 인자로.
실행: cd /tmp && python3 -I unpaired_table_r2.py --ids <6개> --out <unpaired.json> [--ing ..] [--corpus ..]
원천 문자열에서 짝 없는 <table…>(대소문자 무시) 뒤 6~60자 글자열을 뽑아, 같은 레코드의 산출 문서(공백 무시)에 있나 본다.
그 레코드의 한글 음절 결손(원천 전체 대 산출 전체)도 같이 센다(회차 1: 2레코드·112음절).
연혁 판(현행여부 ≠ Y)이 register_only 로 빠졌으면 「확인 불가(제외됨)」로 따로 적는다.
"""
import sys, os, json, glob, re, html, unicodedata, argparse
from collections import Counter
from multiprocessing import Pool, set_start_method
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

OPEN = re.compile(r"<\s*table\b", re.I); CLOSE = re.compile(r"</\s*table\s*>", re.I)


def strings(o, acc):
    if isinstance(o, dict): [strings(v, acc) for v in o.values()]
    elif isinstance(o, list): [strings(v, acc) for v in o]
    elif isinstance(o, str): acc.append(o)
    return acc


def one(arg):
    src, p = arg
    root = "법령" if src == "law" else "AdmRulService"
    j = json.load(open(p, encoding="utf-8"))[root]; out = []
    key = str(j.get("법령키") or j.get("행정규칙기본정보", {}).get("행정규칙일련번호"))
    cur = "Y" if src == "law" else str(j["행정규칙기본정보"].get("현행여부") or "").strip()
    for k in ("조문", "조문내용", "부칙", "별표"):
        if j.get(k) is None: continue
        for s in strings(j[k], []):
            if OPEN.search(s) and len(OPEN.findall(s)) > len(CLOSE.findall(s)):
                for m in OPEN.finditer(s):
                    after = re.search(r">([^<>\n]{6,60})", s[m.end():m.end() + 200])
                    if after: out.append((key, cur, unicodedata.normalize("NFC", html.unescape(after.group(1)).strip()), p))
    return out


def main():
    set_start_method("fork")
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ing", default="/DATA/police-model/output/ingest"); ap.add_argument("--corpus", default="/DATA/police-model/corpus")
    a = ap.parse_args(); ids = C.parse_ids(a.ids); R = {}
    for src in ("law", "admrul"):
        with Pool(48) as pool:
            hits = [h for r in pool.map(one, [(src, p) for p in sorted(glob.glob(os.path.join(a.corpus, C.SRC_PAT[src])))], chunksize=50) for h in r]
        keys = {h[0] for h in hits}; T = {}
        txt = C.art_dir(a.ing, f"{src}-text", ids[f"{src}-text"])
        for p in C.shards(txt, "documents"):
            for d in C.zst_lines(p):
                k = C.doc_key(src, d)
                if k in keys: T[k] = T.get(k, "") + d["text"] + "\n"
        recs = {}
        for k, cur, s, p in hits:
            r = recs.setdefault(k, dict(key=k, 현행여부=cur, file=os.path.basename(p), hits=0, lost=[], in_output=k in T))
            r["hits"] += 1
            if k in T and re.sub(r"\s", "", s) not in re.sub(r"\s", "", T[k]): r["lost"].append(s)
        # 레코드 전체 한글 음절 결손
        for k, r in recs.items():
            if k not in T: continue
            p = os.path.join(a.corpus, "lawcorpus/admrul/raw", r["file"]) if src == "admrul" else os.path.join(a.corpus, "lawcorpus/data/raw", r["file"])
            _, parts, _ = (C.law_record if src == "law" else C.adm_record)(p)
            sh = Counter(C.HANGUL.findall(C.norm_src("\n".join(parts)))); oh = Counter(C.HANGUL.findall(C.norm_out(T[k])))
            r["hangul_deficit"] = sum(max(0, v - oh.get(ch, 0)) for ch, v in sh.items())
        checked = [r for r in recs.values() if r["in_output"]]
        R[src] = dict(artifact=os.path.basename(txt), hit_snippets=len(hits), records=len(recs),
                      excluded_not_checkable=[(r["key"], r["현행여부"]) for r in recs.values() if not r["in_output"]],
                      lost_snippets=sum(len(r["lost"]) for r in checked), lost_records=sum(1 for r in checked if r["lost"]),
                      hangul_deficit_in_these_records=sum(r.get("hangul_deficit", 0) for r in checked), detail=list(recs.values()))
        print(f"{src}: 짝 없는 <table 뒤 글자열 {len(hits)}개·{len(recs)}레코드 | 산출에 없음 {R[src]['lost_snippets']}개·{R[src]['lost_records']}레코드 | "
              f"그 레코드 한글 결손 {R[src]['hangul_deficit_in_these_records']}음절 | 제외돼 확인 불가 {R[src]['excluded_not_checkable']}")
        for r in recs.values(): print("   ", r["key"], r["현행여부"], r["file"], "hits", r["hits"], "lost", r["lost"][:3], "결손", r.get("hangul_deficit"))
    json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"DEFECT_A_LOST={R['admrul']['lost_snippets'] + R['law']['lost_snippets']}")


if __name__ == "__main__":
    main()
