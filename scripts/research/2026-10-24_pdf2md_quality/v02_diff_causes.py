"""v01 의 본문 차이를 원인으로 가름(읽기만). 사용: v02_diff_causes.py --pair <옛> <새> … --out <tsv>
갈래: ① 표식만(쪽 표식 label·그림 번호·제목 #·글머리 •·표 태그·빈 줄) ② 본문↔쪽 부속 이동(본문+부속 글자 합은 같음)
③ 글자 자체가 늘거나 줆(본문+부속을 합쳐도 다름 — 엔진이 텍스트층 글자를 블록에 못 담음/담음).
글자 비교는 공백 지운 글자열(본문)·글자 다중집합(본문+부속)."""
import argparse, difflib, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v01_diff_engine as V

MARKUP = re.compile(r"<!-- [^>]*-->|</?(table|tr|td|th)[^>]*>|^#+ |^• ", re.M)
def norm(md): return re.sub(r"\s+", "", MARKUP.sub("", md))
def parts_text(r): return re.sub(r"\s+", "", "".join(p.get("text") or "" for p in r.get("page_parts") or []))

def seqdiff(a, b):
    if a == b: return 0, 0
    m = sum(x.size for x in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return len(a) - m, len(b) - m

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pair", nargs=2, action="append", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); tot = {}
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("source\tid\tmd_same\tmarkup_only\tbody_lost\tbody_gained\tall_lost\tall_gained\tlost_sample\tgained_sample\n")
        for old, new in a.pair:
            O, N = V.records(old), V.records(new); src = Path(new).parent.name; t = tot.setdefault(src, Counter())
            for i in sorted(set(O) & set(N)):
                ro, rn = O[i], N[i]
                if (ro.get("md") or "") == (rn.get("md") or ""): t["md_same"] += 1; continue
                bo, bn = norm(ro.get("md") or ""), norm(rn.get("md") or "")
                bl, bg = seqdiff(bo, bn)
                co, cn = Counter(bo + parts_text(ro)), Counter(bn + parts_text(rn))
                lost, gain = co - cn, cn - co
                al, ag = sum(lost.values()), sum(gain.values())
                cat = "markup_only" if bl == bg == 0 else ("moved_parts" if al == ag == 0 else "chars_changed")
                t[cat] += 1; t["body_lost"] += bl; t["body_gained"] += bg; t["all_lost"] += al; t["all_gained"] += ag
                t["body_chars_old"] += len(bo)
                f.write(f"{src}\t{i[3:]}\t0\t{int(cat=='markup_only')}\t{bl}\t{bg}\t{al}\t{ag}\t{''.join(sorted(lost.elements()))[:60]}\t{''.join(sorted(gain.elements()))[:60]}\n")
    for k, v in tot.items(): print(k, dict(v))
