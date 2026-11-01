#!/usr/bin/env python3
"""KBL 형법 변호사시험 2019·2020 중복 문항 제외 목록 (D2-0273, ingest 계약 §21.1). 결정적.
사용: ulimit -v 4000000; python3 -I scripts/research/2026-10-31_kbl_exclusions/build_exclusions.py
입력: corpus/eval/KBL/bar_exam/criminal/criminal{2019,2020}.json (읽기만)
검증: output/ingest/bench-kbl-qa/<최신> 의 실제 기록 id 와 대조(읽기만)
산출: work/ingest-ga/excl/record_exclusions.toml  (id = 기록 id `qa:bench_kbl:<src_item_id>`)
      work/ingest-ga/excl/record_exclusions.srcid.toml (같은 목록, id·pair = src_item_id 꼴 — §21.1 문안 꼴 대조용)
"""
import glob, hashlib, io, json, os, re, sys, unicodedata
import zstandard

ROOT = "/DATA/police-model"
OUT = ROOT + "/work/ingest-ga/excl"
BASE = ROOT + "/corpus/eval/KBL/bar_exam/criminal/"
REL = "bar_exam/criminal/"
LET = "ABCDE"

def W(s): return re.sub(r"\s+", "", unicodedata.normalize("NFC", s))

def load(y):
    with open(f"{BASE}criminal{y}.json", encoding="utf-8") as f:
        return json.load(f)

def opts(r): return [W(r[k]) for k in LET if k in r]

def main():
    a, b = load(2019), load(2020)
    assert len(a) == len(b) == 40, (len(a), len(b))
    pairs = []
    for i, (x, y) in enumerate(zip(a, b), 1):
        if W(x["question"]) == W(y["question"]) and opts(x) == opts(y):
            gx, gy = x["gt"], y["gt"]
            tx, ty = W(x.get(gx, gx)), W(y.get(gy, gy))
            pairs.append((i, gx != gy, tx != ty))
    n_conf = sum(1 for p in pairs if p[1]); n_dup = len(pairs) - n_conf
    print("같은 위치 쌍", len(pairs), "answer_conflict", n_conf, "duplicate_item", n_dup)
    # 다른 위치끼리의 일치(위치 바뀜) 참고
    cross = sum(1 for i, x in enumerate(a) for j, y in enumerate(b) if i != j and W(x["question"]) == W(y["question"]) and opts(x) == opts(y))
    print("다른 위치 일치(참고)", cross, "| 정답 글자 vs 정답 보기 글 판정 불일치", sum(1 for p in pairs if p[1] != p[2]))
    if (len(pairs), n_conf, n_dup) != (40, 33, 7):
        print("★ 건수가 40·33·7 이 아님 — 멈춤"); sys.exit(3)
    # 실제 기록 id 대조 — 산출물이 여럿(표본·옛 판)이면 만든 시각 최신부터 보며 두 해 문항 80개가 다 있는 첫 산출물(인자로 디렉터리를 주면 그것)
    def read_ids(art_dir):
        got = {}
        for f in sorted(glob.glob(art_dir + "/records/*.zst")):
            with open(f, "rb") as fh:
                for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                    if line.strip():
                        r = json.loads(line)
                        if "criminal/criminal2019" in r["id"] or "criminal/criminal2020" in r["id"]:
                            got[r["id"]] = r
        return got
    if len(sys.argv) > 1:
        cands = [sys.argv[1].rstrip("/")]
    else:
        ms = glob.glob(ROOT + "/output/ingest/bench-kbl-qa/*/manifest.json")
        cands = [os.path.dirname(m) for m in sorted(ms, key=lambda m: json.load(open(m, encoding="utf-8"))["created"], reverse=True)]
    ids = {}
    for c in cands:
        ids = read_ids(c)
        if len(ids) == 80:
            print("대조한 산출물", os.path.relpath(c, ROOT))
            break
    assert len(ids) == 80, ("두 해 문항 80개가 다 있는 산출물이 없음", cands)
    entries = []  # (srcid, reason, pairsrc)
    for i, conf, _ in pairs:
        s19, s20 = f"{REL}criminal2019.json:{i}", f"{REL}criminal2020.json:{i}"
        if conf:
            entries.append((s19, "answer_conflict", s20)); entries.append((s20, "answer_conflict", s19))
        else:
            entries.append((s20, "duplicate_item", s19))
    assert len(entries) == 73 and len({e[0] for e in entries}) == 73
    for s, _, p in entries:
        for t in (s, p):
            r = ids.get("qa:bench_kbl:" + t)
            assert r is not None and r["metadata"]["src_item_id"] == t, t
    # 산출 id 와 원천 정답 위치 일치 확인(정답 글자 -> choice_index)
    for i, _, _ in pairs:
        for y, src in ((2019, a), (2020, b)):
            r = ids[f"qa:bench_kbl:{REL}criminal{y}.json:{i}"]
            g = src[i-1]["gt"]; assert r["answer"]["choice_index"] == (LET.index(g) if g in LET else None), (y, i, g)
    def render(fmt):
        rows = sorted(((fmt(s), r, fmt(p)) for s, r, p in entries), key=lambda t: t[0])
        L = ["record_exclusions = ["]
        for s, r, p in rows:
            L.append(f'  {{ id = "{s}", reason = "{r}", decision = "D2-0273", pair = "{p}" }},')
        L.append("]")
        return "\n".join(L) + "\n"
    for name, fmt in (("record_exclusions.toml", lambda t: "qa:bench_kbl:" + t), ("record_exclusions.srcid.toml", lambda t: t)):
        data = render(fmt).encode("utf-8")
        with open(f"{OUT}/{name}", "wb") as fh: fh.write(data)
        print(name, len(data), "B", "줄(항목)", data.count(b"\n") - 2, hashlib.sha256(data).hexdigest())

main()
