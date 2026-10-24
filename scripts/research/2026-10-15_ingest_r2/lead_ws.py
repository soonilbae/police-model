"""괘선 박스 줄의 「앞 공백만 다름」 원인 탐색. 실행: cd /tmp && python3 -I lead_ws.py --ids <6개> --src law|admrul --out <json>
원천 필드(경로 포함)별로 박스 줄을 뽑아, 산출에 그대로(rstrip) 없고 lstrip 으로만 맞는 줄을 찾는다.
가설 판정: (가) 필드 첫 줄만(필드 단위 strip) (나) 필드 전체 공통 들여쓰기 제거(dedent) (다) 그 밖
원천 쪽 비교 기준 점검: 원천 줄은 '\n' 으로만 자르고(\r\n·\r 은 \n 으로) 끝 공백만 지운다 — 앞 공백은 손대지 않음을 표본 repr 로 보인다.
"""
import sys, os, json, glob, html, unicodedata, argparse
from collections import Counter, defaultdict
from multiprocessing import Pool, set_start_method
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def walk(o, path, acc):
    if isinstance(o, dict):
        for k, v in o.items(): walk(v, path + [k], acc)
    elif isinstance(o, list):
        for i, v in enumerate(o): walk(v, path + [str(i)], acc)
    elif isinstance(o, str) and C.BOX.search(o):
        acc.append(("/".join(path), o))
    return acc


def src_fields(arg):
    src, p = arg
    j = json.load(open(p, encoding="utf-8"))
    if src == "law":
        j = j["법령"]; k = str(j["법령키"]); tops = ("조문", "부칙", "별표")
    else:
        j = j["AdmRulService"]; k = str(j["행정규칙기본정보"]["행정규칙일련번호"]); tops = ("조문내용", "조문", "부칙", "별표")
    acc = []
    for t in tops:
        if j.get(t) is not None: walk(j[t], [t], acc)
    out = []
    for path, s in acc:
        raw = s
        s = unicodedata.normalize("NFC", html.unescape(s)).replace("\r\n", "\n").replace("\r", "\n")
        out.append((path, raw[:0], [l.rstrip() for l in s.split("\n")]))
    return k, os.path.basename(p), out


def out_shard(arg):
    src, path = arg
    R = defaultdict(Counter)
    for d in C.zst_lines(path):
        k = C.doc_key(src, d)
        for l in d["text"].split("\n"):
            if C.BOX.search(l): R[k][l.rstrip()] += 1
    return R


def main():
    set_start_method("fork")
    ap = argparse.ArgumentParser(); ap.add_argument("--ids", required=True); ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ing", default="/DATA/police-model/output/ingest"); ap.add_argument("--corpus", default="/DATA/police-model/corpus")
    a = ap.parse_args(); ids = C.parse_ids(a.ids); src = a.src
    txt = C.art_dir(a.ing, f"{src}-text", ids[f"{src}-text"])
    with Pool(48) as pool:
        OB = defaultdict(Counter)
        for r in pool.map(out_shard, [(src, p) for p in C.shards(txt, "documents")]):
            for k, v in r.items(): OB[k].update(v)
        S = pool.map(src_fields, [(src, p) for p in sorted(glob.glob(os.path.join(a.corpus, C.SRC_PAT[src])))], chunksize=20)
    hyp = Counter(); samples = []; fields_hit = Counter(); recs = set()
    lead_char = Counter(); first_line_pos = Counter()
    for k, fname, fields in S:
        ob = OB.get(k, Counter()); lst = Counter(l.lstrip() for l in ob.elements())
        for path, _, lines in fields:
            box = [(i, l) for i, l in enumerate(lines) if C.BOX.search(l)]
            hits = [(i, l) for i, l in box if ob[l] == 0 and lst[l.lstrip()] > 0 and l != l.lstrip()]
            if not hits: continue
            recs.add(k); fields_hit[path.split("/")[0]] += 1
            nonempty = [l for l in lines if l.strip()]
            common = min(len(l) - len(l.lstrip()) for l in nonempty) if nonempty else 0
            first_nonempty = next(i for i, l in enumerate(lines) if l.strip())
            for i, l in hits:
                lead_char[repr(l[:len(l) - len(l.lstrip())][:4])] += 1
                if i == first_nonempty and len(hits) == 1: hyp["(가) 필드 첫 줄만"] += 1
                elif common > 0: hyp["(나) 필드 전체 공통 들여쓰기"] += 1
                else: hyp["(다) 그 밖(공통 들여쓰기 0, 첫 줄 아님)"] += 1
                first_line_pos["첫 비어있지 않은 줄" if i == first_nonempty else "그 뒤 줄"] += 1
            if len(samples) < 6:
                i, l = hits[0]
                cand = [x for x in ob if x.lstrip() == l.lstrip()][:1]
                samples.append(dict(key=k, file=fname, field=path, line_no=i, field_common_indent=common, hits_in_field=len(hits), box_lines_in_field=len(box),
                                    src_line=repr(l[:120]), out_line=repr(cand[0][:120]) if cand else None,
                                    src_prev=repr(lines[i - 1][:80]) if i else None, src_first3=[repr(x[:80]) for x in lines[:3]]))
    R = dict(src=src, artifact=os.path.basename(txt), lead_ws_lines=sum(hyp.values()), records=len(recs), by_hypothesis=dict(hyp), by_top_field=dict(fields_hit),
             lead_chars=dict(lead_char.most_common(8)), position=dict(first_line_pos), samples=samples)
    json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in R.items() if k != "samples"}, ensure_ascii=False))
    for s in samples[:4]: print(json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    main()
