"""반입 보고서 「데이터에서 본 것」의 근거 계산(2026-10-18) — 읽기만. 결과: <out>/findings.json

  ① oasst2: parquet(train+validation) ↔ 원본 gz 6개 — ready.messages 와 id·본문 일치, all.messages 에만 있는 메시지 수·tree_state,
     나머지 gz 의 메시지가 all.messages 에 레코드 단위로 들어 있는지(트리는 펼쳐서 id 로)
  ② SQuARe: 기본판 = 원주석판에서 raw_annotations 뺀 것인지(8쌍, 레코드 단위)
  ③ Nemotron(ko): prompt·response 라벨 출처 분포(train·valid·test)

실행(scan venv, 원본·스크립트 디렉터리 밖): /DATA/police-model/work/venvs/scan/bin/python -I findings.py <out 디렉터리>
"""
from __future__ import annotations

import collections
import gzip
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

RAW = Path("/DATA/raw-data-agent")
C = Path("/DATA/police-model/corpus")


def jsonl_gz(p: Path):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def tree_ids(node: dict, out: list) -> None:
    out.append(node["message_id"])
    for r in node.get("replies") or []:
        tree_ids(r, out)


def oasst2() -> dict:
    raw = RAW / "oasst2"
    pqt = {}
    for p in sorted((C / "instruct/oasst2/data").glob("*.parquet")):
        t = pq.read_table(p, columns=["message_id", "text"]).to_pydict()
        pqt.update(zip(t["message_id"], t["text"]))
    allm = {m["message_id"]: m for m in jsonl_gz(raw / "2023-11-05_oasst2_all.messages.jsonl.gz")}
    ready = {m["message_id"]: m for m in jsonl_gz(raw / "2023-11-05_oasst2_ready.messages.jsonl.gz")}
    only_all = [m for k, m in allm.items() if k not in pqt]
    res = dict(parquet_messages=len(pqt), all_messages=len(allm), ready_messages=len(ready),
               ready_ids_equal_parquet=set(ready) == set(pqt),
               ready_text_equal_parquet=all(ready[k]["text"] == pqt[k] for k in pqt if k in ready),
               parquet_subset_of_all=set(pqt) <= set(allm),
               only_in_all=len(only_all),
               only_in_all_tree_state=dict(collections.Counter(m.get("tree_state") for m in only_all).most_common()),
               all_has_events_field=any("events" in m for m in allm.values()), other_files={})
    for name in ("ready.messages", "prompts.messages", "spam.messages"):
        n = same = 0
        for m in jsonl_gz(raw / f"2023-11-05_oasst2_{name}.jsonl.gz"):
            n += 1
            same += allm.get(m["message_id"]) == m
        res["other_files"][name] = dict(records=n, identical_record_in_all=same)
    for name in ("ready.trees", "all.trees"):
        n = ids = inside = 0
        for t in jsonl_gz(raw / f"2023-11-05_oasst2_{name}.jsonl.gz"):
            n += 1
            got: list = []
            if t.get("prompt"):
                tree_ids(t["prompt"], got)
            ids += len(got)
            inside += sum(1 for i in got if i in allm)
        res["other_files"][name] = dict(trees=n, messages_in_trees=ids, message_id_in_all=inside)
    return res


def square() -> dict:
    d = C / "safety/SQuARe/data/SQuARe"
    out = {}
    for k in ("question", "response"):
        for s in ("train", "valid", "test", "test_ood"):
            a = json.loads((d / f"{k}_{s}.json").read_text(encoding="utf-8"))
            b = json.loads((d / f"with_raw_annotations/{k}_{s}_annotations.json").read_text(encoding="utf-8"))
            same = len(a) == len(b) and all({x: y for x, y in bb.items() if x != "raw_annotations"} == aa for aa, bb in zip(a, b))
            out[f"{k}_{s}"] = dict(base=len(a), annotated=len(b), base_equals_annotated_minus_raw=same)
    out["unique_records"] = sum(v["base"] for v in out.values())
    return out


def nemotron() -> dict:
    p, r = collections.Counter(), collections.Counter()
    for s in ("train", "valid", "test"):
        with open(C / f"safety/Nemotron-Safety-Guard-Dataset-v3/ko/{s}.jsonl", encoding="utf-8") as f:
            for line in f:
                o = json.loads(line)
                p[str(o.get("prompt_label_source"))] += 1
                r[str(o.get("response_label_source"))] += 1
    return dict(prompt_label_source=dict(p.most_common()), response_label_source=dict(r.most_common()))


def main() -> None:
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    res = dict(oasst2=oasst2(), squaRe=square(), nemotron_ko=nemotron())
    (out / "findings.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
