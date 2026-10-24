"""회차 2 내용 보존 검사(독립, 제품 코드 import 없음).
실행: cd /tmp && python3 -I content_r2.py --ids <6개> --out <content.json> [--ing ..] [--corpus ..] [--only law,admrul,precedent]

① 한글·한자 보존: 원천 렌더 대상 문자열(회차 1 src_recon 과 같은 선택)과 같은 레코드의 모든 문서에서 <…> 를 양쪽 다 지우고
   NFC 후 글자 Counter 비교. 원천에만 있는 글자 수 = 결손. 판례는 계약상 버리는 「값 없는 【 】 표제」 줄을 원천에서도 뺀다.
   연혁 판(현행여부 ≠ Y)이 산출에 없으면 비교에서 뺀다(수지 대사 쪽에서 설명된 감소로 셈).
② 괘선 표 원문 보존(D2-0058 ①: ingest 는 정규화하지 않음): 원천에서 박스문자(U+2500–257F)가 든 줄(html 풀기·NFC·끝 공백 제거)의
   다중집합이 산출의 박스 줄 다중집합에 그대로 들었나(앞 공백·안쪽 패딩 포함). 박스 글자 수 결손, 울타리(```) 밖 박스 줄 수,
   GFM 표 구분줄 수(정보)도 센다.
③ 레코드별 산출/원천 글자 비(한글+한자) 아래 꼬리: 중앙값의 절반 미만(원천 50자 이상만).
결손 상위 레코드는 산출에 없는 원천 문맥을 뽑아 둔다(사람이 열어 볼 자리).
"""
import sys, os, json, glob, re, html, unicodedata, argparse, statistics
from collections import Counter, defaultdict
from multiprocessing import Pool, set_start_method
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

CH = re.compile(C.HANGUL.pattern[:-1] + C.HANJA.pattern[1:])  # [가-힣 + 한자]
FENCE = re.compile(r"^ {0,3}(```|~~~)")
SEP = re.compile(r"^\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)+\|?\s*$")


def is_hanja(ch): return bool(C.HANJA.match(ch))


def box_lines_src(parts):
    out = []
    for s in parts:
        if not C.BOX.search(s): continue
        s = unicodedata.normalize("NFC", html.unescape(s)).replace("\r\n", "\n").replace("\r", "\n")
        out += [l.rstrip() for l in s.split("\n") if C.BOX.search(l)]
    return out


def src_one(arg):
    src, p = arg
    k, parts, cur = (C.law_record if src == "law" else C.adm_record)(p)
    return k, cur, Counter(CH.findall(C.norm_src("\n".join(parts)))), Counter(box_lines_src(parts)), sum(len(C.BOX.findall(x)) for x in parts)


def out_shard(arg):
    src, path = arg
    hc = defaultdict(Counter); bl = defaultdict(Counter); bc = Counter(); st = Counter()
    for d in C.zst_lines(path):
        k = C.doc_key(src, d); t = d["text"]
        hc[k].update(CH.findall(C.norm_out(t)))
        inf = False
        for l in t.split("\n"):
            if FENCE.match(l): inf = not inf; continue
            if SEP.match(l): st["gfm_sep_lines"] += 1
            nb = len(C.BOX.findall(l))
            if nb:
                bc[k] += nb; bl[k][l.rstrip()] += 1
                if not inf: st["box_lines_outside_fence"] += 1
                if l.startswith("|") and l.rstrip().endswith("|"): st["box_lines_gfm_like"] += 1
    return hc, bl, bc, st


def ctx_missing(parts, text, n=4):
    O = re.sub(r"\s", "", C.norm_out(text)); got = []
    for s in parts:
        ns = C.norm_src(s)
        for m in re.finditer(r"[가-힣一-鿿]{2,}", ns):
            c = re.sub(r"\s", "", ns[max(0, m.start() - 12):m.end() + 12])
            if c not in O:
                got.append(ns[max(0, m.start() - 50):m.end() + 40].replace("\n", "⏎"))
                if len(got) >= n: return got
    return got


def main():
    set_start_method("fork")
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ing", default="/DATA/police-model/output/ingest"); ap.add_argument("--corpus", default="/DATA/police-model/corpus")
    ap.add_argument("--only", default="law,precedent,admrul")
    a = ap.parse_args(); ids = C.parse_ids(a.ids); R = {}
    pool = Pool(48)
    for src in a.only.split(","):
        txt = C.art_dir(a.ing, f"{src}-text", ids[f"{src}-text"])
        # 원천
        S = {}
        if src == "precedent":
            for k, parts, cur in C.prec_records(a.corpus):
                S[k] = (cur, Counter(CH.findall(C.norm_src("\n".join(parts)))), Counter(), 0)
        else:
            for k, cur, hc, bl, bc in pool.map(src_one, [(src, p) for p in sorted(glob.glob(os.path.join(a.corpus, C.SRC_PAT[src])))], chunksize=20):
                S[k] = (cur, hc, bl, bc)
        # 산출
        OH = defaultdict(Counter); OB = defaultdict(Counter); OC = Counter(); ST = Counter()
        for hc, bl, bc, st in pool.map(out_shard, [(src, p) for p in C.shards(txt, "documents")]):
            for k, v in hc.items(): OH[k].update(v)
            for k, v in bl.items(): OB[k].update(v)
            OC.update(bc); ST.update(st)
        # 비교
        LCAT = Counter(); LCAT_K = defaultdict(set)
        hg_def = {}; hj_def = {}; skipped_hist = 0; ratios = {}; box_def = {}; line_miss = {}; line_miss_n = 0; src_box_lines = 0
        for k, (cur, sh, sb, sbc) in S.items():
            if k not in OH and cur != "Y": skipped_hist += 1; continue
            oh = OH.get(k, Counter())
            dh = dj = 0
            for ch, v in sh.items():
                miss = v - oh.get(ch, 0)
                if miss > 0:
                    if is_hanja(ch): dj += miss
                    else: dh += miss
            if dh: hg_def[k] = dh
            if dj: hj_def[k] = dj
            ns = sum(sh.values())
            if ns >= 50: ratios[k] = sum(oh.values()) / ns
            if sbc:
                ob = OB.get(k, Counter()); src_box_lines += sum(sb.values())
                d = sbc - OC.get(k, 0)
                if d > 0: box_def[k] = d
                lm = sb - ob
                if lm:
                    line_miss[k] = sum(lm.values()); line_miss_n += line_miss[k]
                    # 어긋난 줄 분류: 앞 공백만 다름(들여쓰기) / 공백(패딩)만 다름 / 산출에 같은 글자열이 없음(변형·손실)
                    rest = ob - sb; lead = Counter(l.lstrip() for l in rest.elements()); sq = Counter(re.sub(r"\s", "", l) for l in rest.elements())
                    for l, n in lm.items():
                        for _ in range(n):
                            if lead[l.lstrip()] > 0: lead[l.lstrip()] -= 1; sq[re.sub(r"\s", "", l)] -= 1; LCAT["lead_ws_only"] += 1
                            elif sq[re.sub(r"\s", "", l)] > 0: sq[re.sub(r"\s", "", l)] -= 1; LCAT["padding_changed"] += 1; LCAT_K["padding_changed"].add(k)
                            else: LCAT["absent"] += 1; LCAT_K["absent"].add(k)
        med = statistics.median(ratios.values()) if ratios else None
        low = sorted(((r, k) for k, r in ratios.items() if med and r < med / 2))
        worst = sorted(set(sorted(hg_def, key=hg_def.get, reverse=True)[:8] + sorted(hj_def, key=hj_def.get, reverse=True)[:4]))
        # 결손 문맥·괘선 줄 표본(해당 키만 다시 읽음)
        need = set(worst) | set(sorted(line_miss, key=line_miss.get, reverse=True)[:6])
        T = defaultdict(str)
        if need:
            for p in C.shards(txt, "documents"):
                for d in C.zst_lines(p):
                    k = C.doc_key(src, d)
                    if k in need: T[k] += d["text"] + "\n"
        P = {}
        if need and src != "precedent":
            for p in sorted(glob.glob(os.path.join(a.corpus, C.SRC_PAT[src]))):
                if src == "admrul" and not any(p.endswith("_" + k + ".json") for k in need): continue
                k, parts, _ = (C.law_record if src == "law" else C.adm_record)(p)
                if k in need: P[k] = parts
        elif need:
            for k, parts, _ in C.prec_records(a.corpus):
                if k in need: P[k] = parts
        ctx = {k: ctx_missing(P.get(k, []), T.get(k, "")) for k in worst}
        # 결손 상위 레코드의 빠진 글자(예: 「개·정」 만이면 개정 꼬리표 정규화 차이 = 회차 1 거짓 결손 유형)
        miss_chars = {k: "".join(sorted((S[k][1] - OH.get(k, Counter())).elements()))[:200] for k in worst}
        line_samples = {}
        for k in sorted(line_miss, key=line_miss.get, reverse=True)[:6]:
            sb = S[k][2]; ob = OB.get(k, Counter())
            line_samples[k] = [l for l in (sb - ob)][:3]
            # 가장 비슷한 산출 줄(공백 무시 같은 줄이 있나)
            squash = {re.sub(r"\s", "", l): l for l in ob}
            line_samples[k] = [(l, squash.get(re.sub(r"\s", "", l))) for l in line_samples[k]]
        R[src] = dict(
            artifact=os.path.basename(txt), records=len(S), skipped_history_absent=skipped_hist,
            src_hangul=sum(sum(v for ch, v in s[1].items() if not is_hanja(ch)) for s in S.values()),
            src_hanja=sum(sum(v for ch, v in s[1].items() if is_hanja(ch)) for s in S.values()),
            hangul_deficit_total=sum(hg_def.values()), hangul_deficit_records=len(hg_def),
            hanja_deficit_total=sum(hj_def.values()), hanja_deficit_records=len(hj_def),
            worst_hangul=sorted(((v, k) for k, v in hg_def.items()), reverse=True)[:12],
            worst_hanja=sorted(((v, k) for k, v in hj_def.items()), reverse=True)[:8],
            deficit_context=ctx, deficit_missing_chars=miss_chars,
            ratio_median=med, ratio_low_tail_n=len(low), ratio_low_tail=[(round(r, 3), k) for r, k in low[:15]],
            box=dict(src_box_chars=sum(s[3] for s in S.values()), out_box_chars=sum(OC.values()), box_char_deficit_total=sum(box_def.values()),
                     box_char_deficit_records=len(box_def), src_box_lines=src_box_lines, box_lines_not_verbatim=line_miss_n,
                     box_lines_not_verbatim_records=len(line_miss), not_verbatim_by=dict(LCAT),
                     padding_changed_records=len(LCAT_K["padding_changed"]), absent_records=len(LCAT_K["absent"]),
                     absent_records_sample=sorted(LCAT_K["absent"])[:10], line_samples=line_samples, **dict(ST)),
        )
        json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=list)
        r = R[src]; b = r["box"]
        print(f"{src}: 한글 결손 {r['hangul_deficit_total']}({r['hangul_deficit_records']}레코드) 한자 결손 {r['hanja_deficit_total']}({r['hanja_deficit_records']}) "
              f"연혁 생략 {skipped_hist} | 박스 글자 결손 {b['box_char_deficit_total']} 원문 아닌 박스 줄 {b['box_lines_not_verbatim']}/{b['src_box_lines']} {b['not_verbatim_by']} "
              f"울타리 밖 박스 줄 {b.get('box_lines_outside_fence', 0)} GFM 구분줄 {b.get('gfm_sep_lines', 0)} | 비 아래 꼬리 {r['ratio_low_tail_n']}", flush=True)


if __name__ == "__main__":
    main()
