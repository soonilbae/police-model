"""121 RLHF: 라벨(TL_02/VL)이 원천(TS_02/VS_02) 본문을 전부 품는지 — D2-0078 ① 기준의 `source/` 삭제 후보 판정 근거. 읽기만 한다.

방법: split(Training·Validation) × 과제(RM·SFT·PPO) 마다 원천 data_info 레코드를 data_id 로 라벨 레코드와 짝짓고,
원천의 모든 필드가 라벨에 같은 값으로 있는지(원천 ⊆ 라벨) 전수 대조 + 표본 200(고정 시드)의 필드별 결과를 남긴다.
PPO 는 라벨 파일이 없다(원천에만 있음).
출력: work/research/2026-10-17_corpus_intake/121_rlhf_label_vs_source.{json,md}

예: python3 -I check_121_rlhf_dup.py --full <전체판 목적지> --out <work 디렉터리>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import time
from pathlib import Path


def contains(label_val, src_val) -> bool:
    """원천 값이 라벨 값에 들어 있는가: dict 는 키마다 재귀(라벨이 키를 더 가져도 됨), 그 밖은 같음."""
    if isinstance(src_val, dict) and isinstance(label_val, dict):
        return all(k in label_val and contains(label_val[k], v) for k, v in src_val.items())
    if isinstance(src_val, list) and isinstance(label_val, list) and len(src_val) == len(label_val):
        return all(contains(a, b) for a, b in zip(label_val, src_val))
    return label_val == src_val


def rec_hash(o) -> str:
    return hashlib.sha256(json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sample", type=int, default=200)
    args = ap.parse_args()
    full, out = Path(args.full), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pairs = {  # (split, task): (원천 파일, 라벨 파일 또는 None)
        ("Training", "RM"): ("source/TS_02.RLHF데이터/RMdata.json", "TL_02.RLHF데이터_RMlabel.json"),
        ("Training", "SFT"): ("source/TS_02.RLHF데이터/SFTdata.json", "TL_02.RLHF데이터_SFTlabel.json"),
        ("Training", "PPO"): ("source/TS_02.RLHF데이터/PPOdata.json", None),
        ("Validation", "RM"): ("source/VS_02.RLHF데이터/RMdata.json", "VL_RMlabel.json"),
        ("Validation", "SFT"): ("source/VS_02.RLHF데이터/SFTdata.json", "VL_SFTlabel.json"),
        ("Validation", "PPO"): ("source/VS_02.RLHF데이터/PPOdata.json", None),
    }
    R = {"full": str(full), "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "pairs": []}
    rng = random.Random(20261017)
    for (split, task), (src_rel, lab_rel) in pairs.items():
        src = json.loads((full / src_rel).read_bytes())["data_info"]
        row = dict(split=split, task=task, source=src_rel, label=lab_rel, source_records=len(src), source_bytes=(full / src_rel).stat().st_size)
        if lab_rel is None or not (full / lab_rel).exists():
            row.update(label_exists=False, verdict="라벨 없음 — 원천에만 있음")
            R["pairs"].append(row)
            continue
        lab = json.loads((full / lab_rel).read_bytes())["data_info"]
        li = {r["data_id"]: r for r in lab}
        row.update(label_exists=True, label_records=len(lab), label_bytes=(full / lab_rel).stat().st_size,
                   label_keys=list(lab[0].keys()), source_keys=list(src[0].keys()))
        missing = contained = diff = 0
        diff_fields = {}
        for r in src:
            l = li.get(r["data_id"])
            if l is None:
                missing += 1
                continue
            bad = [k for k, v in r.items() if not contains(l.get(k), v)]
            if bad:
                diff += 1
                for k in bad:
                    diff_fields[k] = diff_fields.get(k, 0) + 1
            else:
                contained += 1
        row.update(source_ids_missing_in_label=missing, source_records_fully_in_label=contained,
                   source_records_with_diff_field=diff, diff_fields=diff_fields,
                   label_only_ids=sum(1 for k in li if k not in {r["data_id"] for r in src}),
                   label_extra_keys=[k for k in lab[0].keys() if k not in src[0]])
        # 라벨이 원천과 다른 필드가 있으면(예 answer 가 문자열 → 순위 객체) 그 모양 한 예
        if diff_fields:
            k = next(iter(diff_fields))
            r0 = next(r for r in src if li.get(r["data_id"]) and li[r["data_id"]].get(k) != r.get(k))
            row["diff_example"] = {"data_id": r0["data_id"], "field": k, "source": str(r0.get(k))[:120], "label": str(li[r0["data_id"]].get(k))[:160]}
        sample_ids = rng.sample([r["data_id"] for r in src], min(args.sample, len(src)))
        si = {r["data_id"]: r for r in src}
        row["sample"] = [dict(data_id=i, fields_contained=[k for k in si[i] if contains(li.get(i, {}).get(k), si[i][k])],
                              fields_diff=[k for k in si[i] if not contains(li.get(i, {}).get(k), si[i][k])]) for i in sample_ids]
        # 라벨이 원천 필드 안에 덧붙인 하위 키(예 answerNN.ranking)
        nested_extra = {}
        for r in src[:2000]:
            l = li.get(r["data_id"]) or {}
            for k, v in r.items():
                if isinstance(v, dict) and isinstance(l.get(k), dict):
                    for kk in l[k]:
                        if kk not in v:
                            nested_extra[f"{k}.{kk}"] = nested_extra.get(f"{k}.{kk}", 0) + 1
        row["label_nested_extra_keys"] = sorted({k.split(".", 1)[0][:6] + "NN." + k.split(".", 1)[1] if k.startswith("answer") else k for k in nested_extra})
        row["sample_all_contained"] = all(not s["fields_diff"] for s in row["sample"])
        row["verdict"] = "원천 ⊆ 라벨(전수; 중첩 포함)" if (missing == 0 and diff == 0) else f"라벨이 원천을 전부 품지 않음(누락 {missing}, 필드 다름 {diff})"
        R["pairs"].append(row)
    (out / "121_rlhf_label_vs_source.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# 121 RLHF 원천(TS_02/VS_02) ↔ 라벨(TL_02/VL) 중복 판정 (2026-10-17)\n",
         f"- 전체판 `{full}` / 도구 `check_121_rlhf_dup.py` / {R['checked_at']} / 전수 대조 + 표본 {args.sample}(시드 20261017)\n",
         "| split | 과제 | 원천 레코드(바이트) | 라벨 레코드 | 원천 id 라벨에 없음 | 원천 ⊆ 라벨(레코드) | 필드 다름 | 라벨이 더 가진 키 | 표본 200 전부 포함 | 판정 |",
         "|---|---|---:|---:|---:|---:|---:|---|---|---|"]
    for p in R["pairs"]:
        if not p.get("label_exists"):
            L.append(f"| {p['split']} | {p['task']} | {p['source_records']:,} ({p['source_bytes']:,}) | — | — | — | — | — | — | {p['verdict']} |")
        else:
            L.append(f"| {p['split']} | {p['task']} | {p['source_records']:,} ({p['source_bytes']:,}) | {p['label_records']:,} | {p['source_ids_missing_in_label']} | {p['source_records_fully_in_label']:,} | {p['source_records_with_diff_field']} {json.dumps(p['diff_fields'], ensure_ascii=False) if p['diff_fields'] else ''} | {', '.join(p['label_extra_keys'] + p.get('label_nested_extra_keys', [])) or '없음'} | {'예' if p['sample_all_contained'] else '아니오'} | {p['verdict']} |")
    ex = [p["diff_example"] for p in R["pairs"] if p.get("diff_example")]
    if ex:
        L += ["", "필드가 다른 예: " + "; ".join(f"{e['field']} 원천 `{e['source']}` ↔ 라벨 `{e['label']}`" for e in ex[:3])]
    L += ["", "판정 기준: 원천의 모든 필드(중첩 dict 포함)가 라벨의 같은 data_id 레코드에 같은 값으로 있으면 「원천 ⊆ 라벨」. 라벨이 키를 더 가지는 것(SFT `answer`, RM `answerNN.ranking`)은 포함을 깨지 않는다. PPO 는 라벨 파일이 없어 원천을 지우면 잃는다."]
    (out / "121_rlhf_label_vs_source.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(out / "121_rlhf_label_vs_source.md")


if __name__ == "__main__":
    main()
