#!/usr/bin/env python3
"""v1 SFT 도메인 후보 풀(2026-10-13 조립본 1,541,501행 — 최종 114.3만 행의 거르기 전 모체) 프로파일.
응답 꼴·길이·질문 다양성·정확 중복. 읽기 전용. 사용: python3 -I p2_domain_pool_profile.py <out.json>
주의: 최종 114.3만 행(11-17 조립)은 디스크에 없다 — 이 풀은 모체이며 ㉢(최종과의 차)는 로그의 원천별 행 수로만 안다.
"""
import ast, collections, json, re, statistics, sys, hashlib

SRC = "/DATA/artifacts/data/train/sft/sft.jsonl"


def render(r):
    """s11 run.py _render 와 같은 갈래 + 객관식(options/answer_index)과 solver_answer."""
    p = r.get("parsed")
    if isinstance(p, str):
        try:
            p = ast.literal_eval(p)
        except Exception:
            return None
    if not isinstance(p, dict):
        q = r.get("question") or r.get("instruction")
        a = r.get("response") or r.get("answer") or r.get("output")
        if q and a and not isinstance(a, dict):
            return str(q), str(a), "top"
        return None
    if p.get("statement") and p.get("label"):
        return f"다음 진술이 맞습니까? {p['statement']}", str(p["label"]), "label"
    if "refusal" in p:
        return "(문서 질문)", str(p["refusal"]), "refusal"
    q = p.get("question") or p.get("instruction")
    a = p.get("answer") or p.get("correct") or p.get("output") or r.get("solver_answer")
    if r.get("format_id") == "f_mcq4" and r.get("options") is not None:
        try:
            opts = r["options"]
            idx = r.get("answer_index")
            a = f"{idx}" if idx is not None else a
            return str(q), "MCQ:" + str(a), "mcq"
        except Exception:
            pass
    if q and a:
        return str(q), str(a), "parsed"
    return None


def pct(xs, ps=(10, 50, 90, 99)):
    xs = sorted(xs)
    n = len(xs)
    return {f"p{p}": xs[min(n - 1, int(n * p / 100))] for p in ps}


def main(out):
    g = collections.defaultdict(lambda: {"alen": [], "qs": collections.Counter(), "pairs": collections.Counter(), "n": 0, "none": 0})
    gen = collections.Counter()
    haschunk = collections.Counter()
    total = 0
    for line in open(SRC, encoding="utf-8"):
        r = json.loads(line)
        total += 1
        ch = r.get("channel")
        fid = r.get("format_id") or "(none)"
        key = f"{ch}|{fid}"
        gen[r.get("generated_by")] += 1
        haschunk["chunk" if r.get("chunk_id") else "nochunk"] += 1
        x = g[key]
        x["n"] += 1
        rd = render(r)
        if rd is None:
            x["none"] += 1
            continue
        q, a, kind = rd
        x["alen"].append(len(a))
        qh = hashlib.md5(re.sub(r"\d+", "#", q).encode()).hexdigest()  # 질문 틀(숫자 지움)
        x["qs"][qh] += 1
        x["pairs"][hashlib.md5((q + "\x00" + a).encode()).hexdigest()] += 1
    res = {"total": total, "generated_by": gen.most_common(8), "has_chunk_id": dict(haschunk), "by_key": {}}
    for k, x in sorted(g.items(), key=lambda kv: -kv[1]["n"]):
        al = x["alen"]
        if not al:
            res["by_key"][k] = {"n": x["n"], "render_none": x["none"]}
            continue
        m = len(al)
        res["by_key"][k] = {
            "n": x["n"], "render_none": x["none"],
            "answer_chars": {"mean": round(statistics.mean(al), 1), **pct(al)},
            "le_20chars": round(sum(1 for v in al if v <= 20) / m, 3),
            "distinct_q_frame_ratio": round(len(x["qs"]) / m, 3),
            "top_q_frame_count": x["qs"].most_common(1)[0][1],
            "distinct_pair_ratio": round(len(x["pairs"]) / m, 3),
        }
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    print(total, gen.most_common(4), dict(haschunk))
    for k, v in list(res["by_key"].items())[:30]:
        print(k, v)


if __name__ == "__main__":
    main(sys.argv[1])
