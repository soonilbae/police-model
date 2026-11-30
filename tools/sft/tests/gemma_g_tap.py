# SPDX-License-Identifier: Apache-2.0
"""학습기에서 붙잡은 첫 걸음 전체의 라벨을 자리표 오라클과 대조한다."""

import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pmodel_sft import chat, engine, preflight

tap, source, records = map(Path, sys.argv[1:])
meta = json.loads((source / "checkpoint.json").read_text())
tokenizer = source / "tokenizer"
entry = chat.marks_table()["entries"][chat.sha256_text(chat.official_template(tokenizer))]
renderer = chat.Renderer(
    tokenizer, meta["declaration"]["thinking"], entry, bos_prefix=meta["bos"]["prefix_ids"]
)
rows = json.loads(records.read_text())
oracle = {r["id"]: renderer.oracle_labels(r) for r in rows}
lengths = {k: len(o["ids"]) for k, o in oracle.items()}
counts = {k: len(o["labels"]) for k, o in oracle.items()}
seqs = json.loads(tap.read_text())["sequences"]
ids = [rid for seq in seqs for rid in seq["rids"]]
assert len(set(ids)) == len(ids) == 4
assert sum(t != -100 for seq in seqs for t in seq["lab"]) == sum(counts[r] for r in ids)
assert not preflight.label_tap_compare(seqs, oracle, counts, lengths)["problems"]
for kind in ("user", "all", "shift", "cross"):
    broken = []
    for seq in seqs:
        x, lab, pos = [torch.tensor([seq[k]]) for k in ("x", "lab", "pos")]
        corrupted = engine._break_labels(kind, x, lab, pos)[0].tolist()
        broken.append({**seq, "lab": corrupted})
    problems = preflight.label_tap_compare(broken, oracle, counts, lengths)["problems"]
    assert problems, f"라벨 손상 미검출 {kind}"

print(  # noqa: T201 — 합성 기록의 길이만 전달
    json.dumps(
        {
            rid: {"tokens": n, "response_tokens": counts[rid], "prompt_tokens": n - counts[rid]}
            for rid, n in lengths.items()
        }
    )
)
