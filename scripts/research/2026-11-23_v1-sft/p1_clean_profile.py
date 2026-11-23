#!/usr/bin/env python3
"""v1 SFT 일반·실QA 풀(sft_clean) 프로파일 — 데이터셋별 응답 길이·꼴·언어·중복. 읽기 전용.
사용: python3 -I p1_clean_profile.py <out.json>
입력: /DATA/artifacts/data/material/sft_clean (v1 s02 산출, 읽기만)
"""
import glob, json, os, re, sys, hashlib, statistics, collections

ROOT = "/DATA/artifacts/data/material/sft_clean"
HAN = re.compile(r"[가-힣]")
LAT = re.compile(r"[A-Za-z]")
MCQ = re.compile(r"(^|\n)\s*(\(?[①-⑤]|\(?[1-5][\).]\s|[A-D][\).]\s)")
LIST = re.compile(r"(^|\n)\s*(\d+\.|[-*])\s")
BOLD = re.compile(r"\*\*[^*]+\*\*")
CODE = re.compile(r"```")


def pct(xs, ps=(10, 50, 90, 99)):
    xs = sorted(xs)
    n = len(xs)
    return {f"p{p}": xs[min(n - 1, int(n * p / 100))] for p in ps}


def main(out):
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    qhash = collections.defaultdict(collections.Counter)
    pairhash = collections.defaultdict(collections.Counter)
    for src in sorted(os.listdir(ROOT)):
        sp = os.path.join(ROOT, src)
        if not os.path.isdir(sp):
            continue
        for f in sorted(glob.glob(sp + "/**/*.jsonl", recursive=True)):
            rel = os.path.relpath(f, sp).split(os.sep)
            if src == "sft_external_pool":
                key = f"{src}/{rel[1]}/{rel[2]}"  # question_answer/<dataset>/<split>
                key = f"{src}/{rel[1]}"
                split = rel[2]
            else:
                key = src
                split = "-"
            for line in open(f, encoding="utf-8"):
                r = json.loads(line)
                q = r.get("question") or r.get("instruction") or ""
                a = r.get("answer") or r.get("response") or ""
                g = groups[key]
                g["alen"].append(len(a))
                g["qlen"].append(len(q))
                g["han"].append(len(HAN.findall(a)) / max(1, len(a)))
                g["lat"].append(len(LAT.findall(a)) / max(1, len(a)))
                g["mcq"].append(1 if MCQ.search(q) else 0)
                g["list"].append(1 if LIST.search(a) else 0)
                g["bold"].append(1 if BOLD.search(a) else 0)
                g["code"].append(1 if CODE.search(a) else 0)
                g["split"].append(split)
                qh = hashlib.md5(re.sub(r"\s+", " ", q.strip()).encode()).hexdigest()
                qhash[key][qh] += 1
                pairhash[key][hashlib.md5((q + "\x00" + a).encode()).hexdigest()] += 1
    res = {}
    for key, g in groups.items():
        n = len(g["alen"])
        sc = collections.Counter(g["split"])
        res[key] = {
            "n": n,
            "splits": dict(sc),
            "answer_chars": {"mean": round(statistics.mean(g["alen"]), 1), **pct(g["alen"])},
            "question_chars": {"mean": round(statistics.mean(g["qlen"]), 1), **pct(g["qlen"])},
            "hangul_share_mean": round(statistics.mean(g["han"]), 3),
            "latin_share_mean": round(statistics.mean(g["lat"]), 3),
            "q_has_mcq_markers": round(sum(g["mcq"]) / n, 4),
            "a_has_list": round(sum(g["list"]) / n, 3),
            "a_has_bold": round(sum(g["bold"]) / n, 3),
            "a_has_code": round(sum(g["code"]) / n, 4),
            "distinct_question_ratio": round(len(qhash[key]) / n, 3),
            "distinct_pair_ratio": round(len(pairhash[key]) / n, 3),
            "short_answer_le_40chars": round(sum(1 for x in g["alen"] if x <= 40) / n, 3),
        }
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    for k, v in res.items():
        print(k, v["n"], v["answer_chars"], "mcq", v["q_has_mcq_markers"], "dq", v["distinct_question_ratio"], "code", v["a_has_code"])


if __name__ == "__main__":
    main(sys.argv[1])
