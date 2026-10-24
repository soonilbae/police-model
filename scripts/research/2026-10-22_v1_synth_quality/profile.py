"""1차 버전(v1) 다르게 쓰기·CPT 문항 산출물 전수 집계 + 무작위 표본 추출 (읽기 전용).

v1 은 참고만 한다: /DATA/artifacts 는 읽기만 하고 아무것도 쓰지 않는다.
사용: python -I profile.py <material_dir> <out_dir> [표본수]
"""
import collections
import glob
import json
import os
import random
import sys
from multiprocessing import Pool

SETS = ["pt_channels", "precedent_qa", "law_qa", "academic_qa", "manual_qa", "book1_qa"]
K = 400  # 파일별 저수지 크기 상한 (뒤에서 다시 표집)


def scan(args):
    set_name, path, seed = args
    rng = random.Random(seed)
    cnt = collections.Counter()
    res = []  # adopted 저수지
    seen = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            st = r.get("status")
            ch = r.get("channel")
            fmt = r.get("format_id", "-")
            cnt[("status", st)] += 1
            cnt[("status_fmt", st, fmt)] += 1
            cnt[("status_ch", st, ch)] += 1
            cnt[("model", r.get("generated_by"))] += 1
            if st == "skipped":
                cnt[("skip", r.get("skip_kind"), r.get("skip_reason"))] += 1
                cnt[("skip_fmt", fmt, r.get("skip_reason"))] += 1
            elif st == "adopted":
                if set_name == "pt_channels":
                    cnt[("chars_out", "sum")] += r.get("chars_out", 0) or 0
                    cnt[("chars_in", "sum")] += r.get("chars_in", 0) or 0
                    cnt[("critic", r.get("critic_verdict"), r.get("critic_by"))] += 1
                    cnt[("revised", r.get("revised"))] += 1
                    cnt[("agreement_n5", r.get("agreement_n5"))] += 1
                else:
                    ck = r.get("checks", {})
                    for k, v in ck.items():
                        if isinstance(v, bool):
                            cnt[("check", fmt, k, v)] += 1
                    for x in r.get("rule_checks_not_executed", []) or []:
                        cnt[("not_exec_rule", fmt, x)] += 1
                    m = r.get("model_check_not_executed")
                    if m:
                        cnt[("not_exec_model", fmt, m.get("axis"))] += 1
                    out = r.get("output") or ""
                    cnt[("out_chars", fmt)] += len(out)
                seen += 1
                if len(res) < K:
                    res.append(r)
                else:
                    j = rng.randrange(seen)
                    if j < K:
                        res[j] = r
            else:
                # adopted/skipped 외 상태는 원문 한 줄 표본만 남긴다
                cnt[("other_status_example", st, json.dumps(sorted(r.keys()))[:300])] += 1
    return set_name, path, cnt, seen, res


def main():
    mat, out = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    jobs = []
    for s in SETS:
        for i, p in enumerate(sorted(glob.glob(os.path.join(mat, s, "main_*.jsonl")))):
            jobs.append((s, p, SETS.index(s) * 100000 + i))
    tot = {s: collections.Counter() for s in SETS}
    pools = {s: [] for s in SETS}  # (가중치 seen, 저수지)
    with Pool(48) as pool:
        for s, p, cnt, seen, res in pool.imap_unordered(scan, jobs, chunksize=4):
            tot[s].update(cnt)
            if seen:
                pools[s].append((seen, res))
    rng = random.Random(20261022)
    os.makedirs(out, exist_ok=True)
    summary = {}
    for s in SETS:
        # 파일별 저수지에서 seen 비례로 뽑아 전체 균등 표본에 가깝게
        items = []
        for seen, res in pools[s]:
            w = seen / max(1, len(res))
            items += [(w, r) for r in res]
        picked = []
        if items:
            ws = [w for w, _ in items]
            idx = set()
            while len(idx) < min(n, len(items)):
                idx.add(rng.choices(range(len(items)), weights=ws)[0])
            picked = [items[i][1] for i in sorted(idx)]
        with open(os.path.join(out, f"sample_{s}.jsonl"), "w", encoding="utf-8") as f:
            for r in picked:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        summary[s] = {" | ".join(map(str, k)): v for k, v in sorted(tot[s].items(), key=lambda kv: str(kv[0]))}
    with open(os.path.join(out, "counts.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
