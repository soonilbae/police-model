"""괘선 표 구간 단위 판정(줄 단위 비교의 오귀속을 없앤 판). 실행: cd /tmp && python3 -I seg_check.py --ids <6개> --src law|admrul --out <json>
원천 렌더 대상 문자열(common.leaves_text 와 같은 선택, 리스트 원소 = 줄)에서 「괘선 줄」의 연속 구간을 표 하나로 본다(판 4 §4.1):
  별표 = 박스문자가 든 줄, 그 밖 필드 = 앞 공백 뺀 첫 글자가 박스문자인 줄, 항·호·목 내용의 첫 줄은 후보 아님, 한 줄 구간도 후보. 구간마다:
  verbatim   — 구간 줄들(끝 공백만 제거)이 산출 같은 레코드 텍스트에 줄 경계에 맞춰 연속으로 그대로 있음(앞 공백·패딩 포함)
  list_prefix — 모든 줄 앞에 같은 2d+2 칸(2,4,…,24) 접두를 붙이면 그대로 있음(판 4 계약: 목록 항목 안 블록, ingest.md §4.1)
  *_in_fence / *_outside_fence — 그 자리가 코드 울타리(줄머리 공백 무관 ```·~~~) 안인지
  dedent     — 각 줄 lstrip 후 연속으로는 있음(앞 공백만 사라짐)
  paragraph  — 줄들이 빈 줄을 사이에 두고(문단으로) 있음(strip 후)
  gfm        — 위 셋이 아니고, 박스문자·공백·|·\\·- 를 뺀 글자열이 산출(같은 제거)에 그대로 있음(조건부 GFM 변환)
  other      — 그 밖(변형·손실 의심)
구간이 산출의 코드 울타리 안인지도 센다(verbatim 일 때). 최상위 필드(조문·부칙·별표)별로 나눠 센다.
"""
import sys, os, json, glob, re, html, unicodedata, argparse, bisect
from collections import Counter, defaultdict
from multiprocessing import Pool, set_start_method
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

OUT = {}
SQ = re.compile(r"[\s─-╿|\\\-:]")


def load_shard(arg):
    src, p = arg; d = defaultdict(list)
    for x in C.zst_lines(p): d[C.doc_key(src, x)].append(x["text"])
    return d


def norm_line(l):
    return unicodedata.normalize("NFC", html.unescape(l)).rstrip()


ITEM_KEYS = {"항내용", "호내용", "목내용"}


def _strs(o):
    if isinstance(o, str): yield o
    elif isinstance(o, list):
        for v in o: yield from _strs(v)
    elif isinstance(o, dict):
        for v in o.values(): yield from _strs(v)


def _flag_lines(o, key, acc):
    """leaves_text 와 같은 선택·순서로 줄을 내며, 항·호·목 내용의 첫 비어있지 않은 줄은 표 후보 아님(판 4 §4.1)."""
    if isinstance(o, dict):
        for k, v in o.items(): _flag_lines(v, k, acc)
        return acc
    if isinstance(o, list) and key not in ITEM_KEYS:
        for v in o: _flag_lines(v, key, acc)
        return acc
    if key and key not in C.SKIP_KEYS and (key.endswith("내용") or key in C.TEXT_KEYS_EXTRA):
        first = key in ITEM_KEYS
        for st in _strs(o):
            for x in st.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
                l = norm_line(x)
                acc.append((l, not (first and l.strip())))
                if first and l.strip(): first = False
    elif isinstance(o, list):
        for v in o: _flag_lines(v, key, acc)
    return acc


def is_box_line(top, l):
    """판 4 §4.1: 별표 = 박스문자가 하나라도 든 줄, 그 밖 필드 = 앞 공백을 뺀 첫 글자가 박스문자인 줄."""
    if top == "별표": return bool(C.BOX.search(l))
    t = l.lstrip()
    return bool(t) and bool(C.BOX.match(t[0]))


def fields(src, p):
    """[(top, [(줄, 표 후보 허용)])]"""
    j = json.load(open(p, encoding="utf-8"))
    if src == "law":
        j = j["법령"]; k = str(j["법령키"]); tops = ("조문", "부칙", "별표")
    else:
        j = j["AdmRulService"]; k = str(j["행정규칙기본정보"]["행정규칙일련번호"]); tops = ("조문내용", "조문", "부칙", "별표")
    out = []
    for t in tops:
        v = j.get(t)
        if v is None: continue
        if t == "조문내용":
            ls = []
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, str): ls += [(norm_line(y), True) for y in x.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
        else:
            ls = _flag_lines(v, None, [])
        out.append((t, ls))
    return k, out


FENCE_ANY = re.compile(r"^ *(```|~~~)")
LIST_PREFIXES = (0,) + tuple(range(2, 25, 2))  # 0 = 0열, 2d+2 (d=0..) = 목록 항목 안 블록 접두(ingest.md §4.1, 판 4)


def find_line_bounded(TT, blk):
    """TT = '\n'+T+'\n' 에서 줄 경계에 맞는 blk 의 시작 오프셋들(부분 줄 일치 제외 — 2026-10-16 하네스 결함 수정)."""
    pat = "\n" + blk + "\n"; out = []; i = TT.find(pat)
    while i != -1 and len(out) < 50:
        out.append(i + 1); i = TT.find(pat, i + 1)
    return out


def one(arg):
    src, p = arg
    k, fl = fields(src, p)
    texts = OUT.get(k)
    if texts is None: return k, Counter(), []
    T = "\n".join("\n".join(l.rstrip() for l in t.split("\n")) for t in texts)
    TT = "\n" + T + "\n"
    olines = T.split("\n"); starts = []; o = 1; fence_before = []; f = 0
    for l in olines:
        starts.append(o); fence_before.append(f); o += len(l) + 1
        if FENCE_ANY.match(l): f += 1
    def in_fence(off):
        li = bisect.bisect_right(starts, off) - 1
        return fence_before[li] % 2 == 1
    Tl = "\n" + "\n".join(l.strip() for l in olines) + "\n"
    Tsq = SQ.sub("", C.norm_out(T))
    # 1차: 모든 구간을 원문(접두 0 또는 2d+2) 줄 경계 일치로 판정하고, 그 산출 줄 범위를 「점유」로 표시.
    # 2차: 나머지(dedent·paragraph)는 점유되지 않은 산출 자리에서만 인정 — 같은 표가 원천에 여러 벌(앞 공백 유무만 다름)일 때
    #      다른 구간의 원문 일치 자리를 빌려 「앞 공백만 다름」으로 오판하던 하네스 결함(2026-10-16, 2100000280984·269296·267938) 수정.
    def line_of(off): return bisect.bisect_right(starts, off) - 1
    segs = []
    for top, fls in fl:
        lines = [l for l, _ in fls]; cand = [ok and is_box_line(top, l) for l, ok in fls]
        i = 0
        while i < len(lines):
            if not cand[i]: i += 1; continue
            j = i
            while j < len(lines) and cand[j]: j += 1
            segs.append((top, lines[i:j])); i = j
    claimed = set(); cats = [None] * len(segs)
    for n, (top, seg) in enumerate(segs):
        for kp in LIST_PREFIXES:
            offs = find_line_bounded(TT, "\n".join((" " * kp + l) if l else l for l in seg))
            if not offs: continue
            for x in offs:
                li = line_of(x); claimed.update(range(li, li + len(seg)))
            fenced = any(in_fence(x) for x in offs)
            cats[n] = f"{'verbatim' if kp == 0 else 'list_prefix'}_{'in' if fenced else 'outside'}_fence"
            if fenced: break
    def free_hit(blk, nlines):
        for x in find_line_bounded(Tl, blk):
            li = line_of(x)
            if not any(q in claimed for q in range(li, li + nlines)):
                claimed.update(range(li, li + nlines)); return True
        return False
    c = Counter(); samp = []
    for n, (top, seg) in enumerate(segs):
        cat = cats[n]
        if cat is None:
            if free_hit("\n".join(l.strip() for l in seg), len(seg)): cat = "dedent"
            elif free_hit("\n\n".join(l.strip() for l in seg), 2 * len(seg) - 1): cat = "paragraph"
            elif SQ.sub("", C.norm_src("\n".join(seg))) in Tsq: cat = "gfm"
            else: cat = "other"
        c[f"{top}|{cat}"] += 1; c[f"{top}|{cat}|lines"] += len(seg)
        if cat not in ("verbatim_in_fence", "gfm", "list_prefix_in_fence") and len(samp) < 3:
            samp.append(dict(cat=cat, top=top, first_src=repr(seg[0][:100]), n_lines=len(seg)))
    return k, c, samp


def main():
    set_start_method("fork")
    ap = argparse.ArgumentParser(); ap.add_argument("--ids", required=True); ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ing", default="/DATA/police-model/output/ingest"); ap.add_argument("--corpus", default="/DATA/police-model/corpus")
    a = ap.parse_args(); ids = C.parse_ids(a.ids); src = a.src
    txt = C.art_dir(a.ing, f"{src}-text", ids[f"{src}-text"])
    with Pool(16) as pool:
        for d in pool.map(load_shard, [(src, p) for p in C.shards(txt, "documents")]):
            for k, v in d.items(): OUT.setdefault(k, []).extend(v)
    with Pool(64) as pool:
        res = pool.map(one, [(src, p) for p in sorted(glob.glob(os.path.join(a.corpus, C.SRC_PAT[src])))], chunksize=10)
    tot = Counter(); samples = defaultdict(list); recs = defaultdict(set)
    for k, c, s in res:
        tot.update(c)
        for x in s:
            key = f"{x['top']}|{x['cat']}"; recs[key].add(k)
            if len(samples[key]) < 3: samples[key].append(dict(key=k, **x))
    R = dict(src=src, artifact=os.path.basename(txt), segments={k: v for k, v in sorted(tot.items())},
             records_by_cat={k: len(v) for k, v in recs.items()}, samples=samples)
    json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(src, json.dumps(R["segments"], ensure_ascii=False)); print("records", json.dumps(R["records_by_cat"], ensure_ascii=False))
    for k, v in samples.items():
        for x in v[:2]: print("  ", json.dumps(x, ensure_ascii=False))


if __name__ == "__main__":
    main()
