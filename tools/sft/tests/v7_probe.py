# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E402 — 격리 인터프리터에서 작업 사본의 도구 경로를 먼저 등록한다.
"""판 7(계약 판 2) 자기 시험의 train-hf 하위 프로세스(docs/tools/sft.md §42 — 구현 회차 SFT-impl-A). 진짜 Gemma-4 반입 토크나이저로
틀 줄 tpl-marks-2 · R′ · BOS · ㉳ 넓힘 · 점검 ⑩ 오라클 대조 본체 · 라벨 손잡이 넷을 재고 JSON 한 줄을 낸다. 가중치는 읽지 않는다.

    python v7_probe.py <지시 반입 디렉터리> <기반 반입 디렉터리> <작업 디렉터리>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parents[3] / "tools" / tool / "src") for tool in ("sft", "eval")
]
from pmodel_eval.engines.vllmgen import _Worker
from pmodel_eval.genscore import thinking_plan
from pmodel_sft import chat as C
from pmodel_sft import checks
from pmodel_sft import engine as E
from pmodel_sft import preflight as PF
from pmodel_sft._vendor.pmodel_train import lossfn as LF

FORMS = {
    "single": [
        {"role": "user", "content": "질문 하나"},
        {"role": "assistant", "content": "답 하나"},
    ],
    "system": [
        {"role": "system", "content": "  지시  "},
        {"role": "user", "content": "질문"},
        {"role": "assistant", "content": "답\n둘째 줄"},
    ],
    "multi3": [
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
        {"role": "assistant", "content": "a2"},
        {"role": "user", "content": "q3"},
        {"role": "assistant", "content": "a3"},
    ],
}


def main() -> int:
    it, base, work = (Path(x) for x in sys.argv[1:4])
    meta = json.loads((it / "checkpoint.json").read_text(encoding="utf-8"))
    th = meta["declaration"]["thinking"]
    pre = meta["bos"]["prefix_ids"]
    off = C.official_template(it / "tokenizer")
    entry = C.marks_table()["entries"][C.sha256_text(off or "")]
    rnd = C.Renderer(it / "tokenizer", th, entry, bos_prefix=pre)
    worker = object.__new__(_Worker)
    evaluation, error = thinking_plan(meta["declaration"], "off")
    assert error is None and evaluation.system is None
    worker.tok, worker.kw, worker.prefix = rnd.tok, evaluation.template_kwargs, pre
    out: dict = {"forms": {}}
    for k, msgs in FORMS.items():
        rec = {"id": k, "messages": msgs}
        a = rnd.analyze(rec)
        if a.problem:
            out["forms"][k] = {"problem": list(a.problem)}
            continue
        o = rnd.oracle_labels(rec)
        toks = rnd.tok.convert_ids_to_tokens(a.ids)
        lab = [k2 for k2, m in enumerate(a.mask) if m and k2 > 0]
        prompt = worker.ids(worker.render(msgs[:-1]))
        raw = worker.ids(rnd.official(msgs, False))
        out["forms"][k] = {
            "eval_prefix": prompt == a.ids[: len(prompt)]
            and a.mask[len(prompt) - 1 : len(prompt) + 1] == [0, 1],
            "raw_prefix": prompt == raw[: len(prompt)],
            "problem": None,
            "head": a.ids[:2],
            "label_tokens": [toks[j] for j in lab],
            "loss_text": rnd.tok.decode(
                [a.ids[j] for j in lab],
                skip_special_tokens=False,
                clean_up_tokenization_spaces=False,
            ),
            "oracle_same": o is not None and o["labels"] == lab and o["ids"] == a.ids,
            "extra_tokens": [toks[j] for j in (o or {}).get("extra", [])],
            "extra_labeled": bool(set((o or {}).get("extra", [])) & set(lab)),
            "channel_count": toks.count("<|channel>"),
        }
    rec0 = {"id": "x", "messages": FORMS["multi3"]}
    out["empty_extra"] = (
        C.Renderer(it / "tokenizer", th, entry, bos_prefix=pre, gen_head_extra="")
        .analyze(rec0)
        .problem
    )
    out["always_bos"] = (
        C.Renderer(it / "tokenizer", th, entry, bos_prefix=pre, always_bos=True)
        .analyze(rec0)
        .problem
    )
    marked = (C.RULES_DIR / entry["marked_file"]).read_text(encoding="utf-8")
    moved = marked.replace(
        "            {{- '<turn|>' -}}\n            {%- endgeneration -%}\n            {{- '\\n' -}}",
        "            {%- endgeneration -%}\n            {{- '<turn|>' -}}\n            {{- '\\n' -}}",
    )
    out["moved_changed"] = moved != marked
    out["moved_mark"] = (
        C.Renderer(it / "tokenizer", th, entry, bos_prefix=pre, marked_text=moved)
        .analyze(rec0)
        .problem
    )
    # ㉳ 넓힘 — 진짜 두 tokenizer.json · 순서를 바꾼 사본
    probs, info = checks.tokenizer_rule_check(base / "tokenizer", it / "tokenizer")
    out["rule"] = {"problems": probs, "info": info}
    j = json.loads((it / "tokenizer" / "tokenizer.json").read_text(encoding="utf-8"))
    m = j["model"]["merges"]
    m[100], m[101] = m[101], m[100]
    sw = work / "swapped"
    sw.mkdir(parents=True, exist_ok=True)
    (sw / "tokenizer.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    out["rule_swapped"] = checks.tokenizer_rule_check(base / "tokenizer", sw)[0]
    alt = C.Renderer(it / "tokenizer", th, entry, bos_prefix=pre, alt_tok_dir=base / "tokenizer")
    ok_rec = {"id": "ok", "messages": FORMS["system"]}
    bad_rec = {
        "id": "bad",
        "messages": [
            {"role": "user", "content": "질문"},
            {"role": "assistant", "content": "partialowner 입니다"},
        ],
    }
    out["matched_records"] = 0
    for i in range(100):
        a = alt.analyze(
            {
                "id": str(i),
                "messages": [
                    {"role": "user", "content": f"질문 {i}"},
                    {"role": "assistant", "content": f"대답 {i}"},
                ],
            }
        )
        if a.problem is None and alt.alt_first_diff(a) is None:
            out["matched_records"] += 1
    out["alt_ok"] = alt.alt_first_diff(alt.analyze(ok_rec))
    out["alt_bad"] = alt.alt_first_diff(alt.analyze(bad_rec))
    # 점검 ⑩ 대조 본체 — 두 기록 묶음 · 라벨 손잡이 넷
    recs = {
        "r1": {"id": "r1", "messages": FORMS["system"]},
        "r2": {"id": "r2", "messages": FORMS["multi3"]},
    }
    an = {r: rnd.analyze(v) for r, v in recs.items()}
    x, lab, pos, _n = LF.packed_inputs([(an[r].ids, an[r].mask) for r in recs])
    oracle = {r: rnd.oracle_labels(v) for r, v in recs.items()}
    n_loss = {r: an[r].n_loss for r in recs}
    lengths = {r: an[r].n_tokens for r in recs}

    def seq(lab_t):  # noqa: ANN001, ANN202
        return [
            {
                "rids": list(recs),
                "x": x[0].tolist(),
                "lab": lab_t[0].tolist(),
                "pos": pos[0].tolist(),
            }
        ]

    out["tap_clean"] = PF.label_tap_compare(seq(lab), oracle, n_loss, lengths)["problems"]
    out["tap_breaks"] = {
        k: PF.label_tap_compare(seq(E._break_labels(k, x, lab, pos)), oracle, n_loss, lengths)[
            "problems"
        ]
        for k in ("user", "all", "shift", "cross")
    }
    out["tap_nopos"] = PF.label_tap_compare(
        [{**seq(lab)[0], "pos": None}], oracle, n_loss, lengths
    )["problems"]
    out["count_breaks"] = {
        k: int((E._break_labels(k, x, lab, pos) != LF.IGNORE).sum()) - int((lab != LF.IGNORE).sum())
        for k in ("user", "all", "shift", "cross")
    }
    print(json.dumps(out, ensure_ascii=False))  # noqa: T201 — 결과 한 줄(부모 시험이 읽음)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
