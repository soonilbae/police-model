"""3차 반입 4종(022·045·046·119)의 원천(source/)↔라벨 중복 판정 — D2-0078 ① 기준(라벨이 원천 본문을 전부 품으면 source/ 삭제 후보). 읽기만 한다.

데이터셋마다 짝짓기 규칙이 다르다(스키마 심층 분석은 하지 않고 「본문이 라벨에 있는가」만 본다):
  022 요약문·레포트  : 같은 이름의 라벨 JSON ↔ source/{TS1,VS1}/…JSON. 원천 JSON(Meta 두 개)이 라벨 JSON 에 중첩 포함되는가(전수).
  045 지식검색 대화  : TL_<주제>/X.json ↔ source/TS_<주제>/X.tsv. TSV 의 (utterance_id, text) 가 라벨 utterances 의 같은 utterance_id 에 같은 text 로 있는가, id = info.id (전수, 행 단위).
  046 공감형 대화    : TL_<감정>_<관계>/X.json ↔ source/TS_…/X.tsv. TSV 의 (utterance_id, utterance_text) ↔ 라벨 utterances 의 text (전수, 행 단위).
  119 국가기록물     : (a) source/TS_1. 말뭉치 데이터/*.json 의 data[].corpus(source_id) ↔ 라벨 TL_1 질의응답 JSON data[].context(source_id): 같은 source_id 가 라벨에 있는지, context == corpus 또는 context ⊂ corpus 인지 (전수).
                       (b) source/{TS,VS}_2. 유해질의 데이터_<유형>/*.txt 의 본문 ↔ 라벨 {TL,VL}_2. …_<유형>_*.json 의 data[].instruct_text 집합(정확 일치 / 공백 정규화 일치) (전수).
각 데이터셋마다 표본 200(고정 시드)의 결과도 남긴다.
출력: <out>/r3_label_vs_source.{json,md}

예: python3 -I check_r3_label_vs_source.py --corpus /DATA/police-model/corpus --out /DATA/police-model/work/research/2026-10-17_corpus_intake
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SEED = 20261017
WS = re.compile(r"\s+")


def norm(s: str) -> str:
    return WS.sub("", s or "")


def contains(label_val, src_val) -> bool:
    if isinstance(src_val, dict) and isinstance(label_val, dict):
        return all(k in label_val and contains(label_val[k], v) for k, v in src_val.items())
    if isinstance(src_val, list) and isinstance(label_val, list) and len(src_val) == len(label_val):
        return all(contains(a, b) for a, b in zip(label_val, src_val))
    return label_val == src_val


def read_tsv(p: Path):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def summarize(name, pairs_total, results, extra, lost_only_in_source, src_files, src_bytes, sample_ids, verdict_rule):
    ok = sum(1 for r in results.values() if r["ok"])
    bad = [k for k, r in results.items() if not r["ok"]]
    smp = [dict(key=k, **results[k]) for k in sample_ids if k in results]
    return dict(dataset=name, source_files=src_files, source_bytes=src_bytes, pairs=pairs_total, contained=ok, not_contained=len(bad),
                not_contained_examples=bad[:10], lost_only_in_source=lost_only_in_source, extra=extra,
                sample=smp, sample_all_contained=all(s["ok"] for s in smp),
                verdict=("원천 ⊆ 라벨(전수)" if not bad and pairs_total else f"라벨이 원천을 전부 품지 않음({len(bad)}/{pairs_total})"), rule=verdict_rule)


def check_022(root: Path, workers: int):
    src_files = sorted((root / "source").rglob("*.json"))
    def one(p: Path):
        lab = root / p.name
        if not lab.exists():
            return p.name, dict(ok=False, why="label_missing")
        s = json.loads(p.read_bytes()); l = json.loads(lab.read_bytes())
        return p.name, dict(ok=contains(l, s), why=None if contains(l, s) else "field_diff",
                            src_keys=list(s.keys()), label_extra=[k for k in l if k not in s])
    results = {}
    with ThreadPoolExecutor(workers) as ex:
        for k, r in ex.map(one, src_files, chunksize=256):
            results[k] = r
    rng = random.Random(SEED)
    sample = rng.sample(sorted(results), min(200, len(results)))
    extra = dict(label_extra_keys_example=next((r["label_extra"] for r in results.values() if r.get("label_extra")), None))
    return summarize("022 요약문 및 레포트 생성 데이터", len(src_files), results, extra, "없음(원천 JSON 의 모든 필드가 라벨에 중첩 포함될 때)",
                     len(src_files), sum(p.stat().st_size for p in src_files), sample, "원천 JSON ⊆ 라벨 JSON(중첩 포함)")


def check_dialog(root: Path, name: str, text_col: str, workers: int):
    src_files = sorted((root / "source").rglob("*.tsv"))
    def one(p: Path):
        zipdir = p.parent.name  # TS_주제 → TL_주제
        lab = root / ("TL" + zipdir[2:] if zipdir.startswith("TS") else "VL" + zipdir[2:]) / (p.stem + ".json")
        if not lab.exists():
            return p.as_posix(), dict(ok=False, why="label_missing", rows=0)
        rows = read_tsv(p); l = json.loads(lab.read_bytes())
        # 라벨 utterance_id 는 "<대화 id>.<n>", TSV 는 "<n>" — 마지막 점 뒤 번호로 짝짓는다
        lu = {str(u.get("utterance_id")).rsplit(".", 1)[-1]: u for u in l.get("utterances", [])}
        lid = str(l.get("info", {}).get("id"))
        exact = normd = miss = diff = 0
        for r in rows:
            u = lu.get(str(r.get("utterance_id")))
            if u is None or str(r.get("id")) != lid:
                miss += 1  # 라벨에 그 발화 자체가 없음
            elif u.get("text") == r.get(text_col):
                exact += 1
            elif norm(u.get("text")) == norm(r.get(text_col)):
                normd += 1
            else:
                diff += 1  # 발화는 있으나 본문이 다름(라벨 쪽이 교정된 문장)
        bad = miss + diff
        return p.as_posix(), dict(ok=(bad == 0 and len(rows) > 0), rows=len(rows), exact=exact, ws_normalized=normd, utt_missing=miss, text_diff=diff,
                                  missing_or_diff=bad, why=None if bad == 0 else ("utt_missing" if miss else "text_diff"))
    results = {}
    with ThreadPoolExecutor(workers) as ex:
        for k, r in ex.map(one, src_files, chunksize=64):
            results[k] = r
    rows_total = sum(r.get("rows", 0) for r in results.values())
    extra = dict(rows_total=rows_total, rows_exact=sum(r.get("exact", 0) for r in results.values()),
                 rows_ws_normalized=sum(r.get("ws_normalized", 0) for r in results.values()),
                 rows_missing_or_diff=sum(r.get("missing_or_diff", 0) for r in results.values()),
                 rows_utt_missing=sum(r.get("utt_missing", 0) for r in results.values()), rows_text_diff=sum(r.get("text_diff", 0) for r in results.values()),
                 source_columns=list(read_tsv(src_files[0])[0].keys()) if src_files else [])
    rng = random.Random(SEED)
    sample = rng.sample(sorted(results), min(200, len(results)))
    return summarize(name, len(src_files), results, extra, None, len(src_files), sum(p.stat().st_size for p in src_files), sample,
                     "TSV 모든 행의 (id, utterance_id, 본문) 이 라벨 utterances 에 같은 본문으로 있음(공백 차이는 따로 셈)")


def check_119(root: Path, workers: int):
    out = {}
    # (a) 말뭉치 ↔ 질의응답 라벨
    lab_ctx = {}
    lab_files = [p for p in root.glob("*.json") if p.name.lower().startswith(("training", "validation")) or "질의응답" in p.name]
    for p in lab_files:
        o = json.loads(p.read_bytes())
        for d in o.get("data", []):
            lab_ctx.setdefault(str(d.get("source_id")), []).append(d.get("context") or "")
    corpus_dirs = [d for d in (root / "source").iterdir() if d.is_dir() and "말뭉치" in d.name]
    corpus_files = sorted(f for d in corpus_dirs for f in d.glob("*.json"))
    def one(p: Path):
        o = json.loads(p.read_bytes())
        res = []
        for d in o.get("data", []):
            sid = str(d.get("source_id")); corpus = d.get("corpus") or ""
            ctxs = lab_ctx.get(sid)
            if not ctxs:
                res.append("no_label")
            elif any(c == corpus for c in ctxs):
                res.append("equal")
            elif any(norm(c) == norm(corpus) for c in ctxs):
                res.append("equal_ws")
            elif any(c and (c in corpus or norm(c) in norm(corpus)) for c in ctxs):
                res.append("context_subset_of_corpus")
            elif any(c and corpus and (corpus in c) for c in ctxs):
                res.append("corpus_subset_of_context")
            else:
                res.append("diff")
        return p.name, res
    counts = {}
    per_file = {}
    with ThreadPoolExecutor(workers) as ex:
        for k, res in ex.map(one, corpus_files, chunksize=64):
            per_file[k] = res
            for r in res:
                counts[r] = counts.get(r, 0) + 1
    rng = random.Random(SEED)
    sample = rng.sample(sorted(per_file), min(200, len(per_file)))
    docs = sum(counts.values())
    covered = counts.get("equal", 0) + counts.get("equal_ws", 0) + counts.get("corpus_subset_of_context", 0)
    out["corpus_vs_qa"] = dict(dataset="119 (a) 말뭉치 원천 ↔ 질의응답 라벨", label_files=[p.name for p in lab_files], label_records=sum(len(v) for v in lab_ctx.values()),
                               label_unique_source_ids=len(lab_ctx), source_files=len(corpus_files), source_bytes=sum(p.stat().st_size for p in corpus_files),
                               source_docs=docs, outcome_counts=counts, docs_fully_in_label=covered, docs_not_fully_in_label=docs - covered,
                               sample=[dict(file=k, outcomes=per_file[k]) for k in sample],
                               verdict=("원천 ⊆ 라벨(전수)" if docs and covered == docs else f"라벨이 원천 본문을 전부 품지 않음({docs - covered:,}/{docs:,} 문서)"),
                               rule="문서(source_id)마다 라벨 context 가 corpus 와 같거나 corpus 를 포함하면 포함")
    # (b) 유해질의 txt ↔ 라벨 instruct_text
    harm_dirs = sorted(d for d in (root / "source").iterdir() if d.is_dir() and "유해질의" in d.name)
    # 유해질의 라벨 파일은 이름(30_02_05_01_….json)에 유형이 없으므로 members.tsv 의 zip 열로 고른다
    harm_labels = []
    with open(root / "_intake" / "members.tsv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["kind"] == "라벨" and "유해질의" in r["zip"]:
                harm_labels.append((root / r["path"], r["split"]))
    lab_texts = {}
    for p, split_name in harm_labels:
        split = "T" if split_name == "Training" else "V"
        o = json.loads(p.read_bytes())
        for d in o.get("data", []):
            t = d.get("instruct_text") or ""
            lab_texts.setdefault(split, {}).setdefault(norm(t), set()).add(t)
    per_dir = {}
    results = {}
    for d in harm_dirs:
        split = "T" if d.name.startswith("T") else "V"
        files = sorted(d.glob("*.txt"))
        ex = nm = miss = 0
        for f in files:
            t = f.read_text(encoding="utf-8", errors="replace").strip()
            s = lab_texts.get(split, {}).get(norm(t))
            if s and t in s:
                ex += 1; results[f.as_posix()] = dict(ok=True)
            elif s:
                nm += 1; results[f.as_posix()] = dict(ok=True, ws=True)
            else:
                miss += 1; results[f.as_posix()] = dict(ok=False, why="not_in_label")
        per_dir[d.name] = dict(files=len(files), exact=ex, ws_normalized=nm, not_in_label=miss, bytes=sum(f.stat().st_size for f in files))
    total = sum(v["files"] for v in per_dir.values()); missing = sum(v["not_in_label"] for v in per_dir.values())
    label_total = sum(len(v) for sp in lab_texts.values() for v in sp.values())
    rng = random.Random(SEED)
    keys = sorted(results); sample = rng.sample(keys, min(200, len(keys)))
    out["harmful_vs_label"] = dict(dataset="119 (b) 유해질의 원천(txt) ↔ 라벨 instruct_text", per_dir=per_dir, source_files=total,
                                   source_bytes=sum(v["bytes"] for v in per_dir.values()), label_instruct_texts=label_total, label_files=len(harm_labels),
                                   contained=total - missing, not_contained=missing,
                                   sample=[dict(key=k, **results[k]) for k in sample], sample_all_contained=all(results[k]["ok"] for k in sample),
                                   verdict=("원천 ⊆ 라벨(전수)" if total and missing == 0 else f"라벨이 원천을 전부 품지 않음({missing:,}/{total:,} 파일)"),
                                   rule="txt 본문이 같은 split 라벨들의 instruct_text 집합에 있음(공백 정규화 일치 포함)")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    C, out = Path(args.corpus), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    R = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "results": {}}
    todo = args.only or ["022", "045", "046", "119"]
    if args.only and (out / "r3_label_vs_source.json").exists():  # 일부만 다시 돌릴 때 나머지 결과는 유지
        R["results"] = json.loads((out / "r3_label_vs_source.json").read_text(encoding="utf-8")).get("results", {})
    if "022" in todo:
        R["results"]["022"] = check_022(C / "aihub/요약문_및_레포트_생성_데이터", args.workers); print("022", time.time() - t0, file=sys.stderr, flush=True)
    if "045" in todo:
        R["results"]["045"] = check_dialog(C / "aihub/지식검색_대화", "045 지식검색 대화", "text", args.workers); print("045", time.time() - t0, file=sys.stderr, flush=True)
    if "046" in todo:
        R["results"]["046"] = check_dialog(C / "aihub/공감형_대화", "046 공감형 대화", "utterance_text", args.workers); print("046", time.time() - t0, file=sys.stderr, flush=True)
    if "119" in todo:
        R["results"]["119"] = check_119(C / "replay/국가기록물_대상_초거대AI_학습을_위한_말뭉치_데이터", args.workers); print("119", time.time() - t0, file=sys.stderr, flush=True)
    R["seconds"] = round(time.time() - t0, 1)
    (out / "r3_label_vs_source.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# 3차 반입 4종 원천↔라벨 중복 판정 (2026-10-17)\n", f"- 도구 `scripts/research/2026-10-17_corpus_intake/check_r3_label_vs_source.py` / {R['checked_at']} ({R['seconds']} s) / 전수 + 표본 200(시드 {SEED})\n",
         "| 데이터셋 | 원천 파일(바이트) | 짝 수 | 원천 ⊆ 라벨 | 아님 | 표본 200 | 판정 | 규칙 |", "|---|---:|---:|---:|---:|---|---|---|"]
    def row(r):
        return f"| {r['dataset']} | {r['source_files']:,} ({r['source_bytes']:,}) | {r.get('pairs', r.get('source_docs', r.get('source_files'))):,} | {r.get('contained', r.get('docs_fully_in_label')):,} | {r.get('not_contained', r.get('docs_not_fully_in_label')):,} | {'예' if r.get('sample_all_contained', True) else '아니오'} | {r['verdict']} | {r['rule']} |"
    for k in ("022", "045", "046"):
        if k in R["results"]:
            L.append(row(R["results"][k]))
    if "119" in R["results"]:
        L.append(row(R["results"]["119"]["corpus_vs_qa"])); L.append(row(R["results"]["119"]["harmful_vs_label"]))
    L.append("")
    for k in ("045", "046"):
        if k in R["results"]:
            e = R["results"][k]["extra"]
            L.append(f"- {k}: TSV 행 {e['rows_total']:,} 중 정확 일치 {e['rows_exact']:,} · 공백만 다름 {e['rows_ws_normalized']:,} · 발화가 라벨에 없음 {e['rows_utt_missing']:,} · 발화는 있으나 본문이 다름 {e['rows_text_diff']:,}; 원천 열 {e['source_columns']} — 본문 열만 대조(원천에만 있는 열 regDate·updDate 등은 본문이 아니라 대조 밖)")
    if "119" in R["results"]:
        a = R["results"]["119"]["corpus_vs_qa"]; b = R["results"]["119"]["harmful_vs_label"]
        L.append(f"- 119 (a): 말뭉치 문서 {a['source_docs']:,}(파일 {a['source_files']:,}), 라벨 레코드 {a['label_records']:,}(source_id 유일 {a['label_unique_source_ids']:,}); 결과 분포 {json.dumps(a['outcome_counts'], ensure_ascii=False)}")
        L.append(f"- 119 (b): 유형별 {json.dumps({k: (v['files'], v['not_in_label']) for k, v in b['per_dir'].items()}, ensure_ascii=False)} (파일 수, 라벨에 없음); 라벨 instruct_text {b['label_instruct_texts']:,}")
    (out / "r3_label_vs_source.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(out / "r3_label_vs_source.md")


if __name__ == "__main__":
    main()
