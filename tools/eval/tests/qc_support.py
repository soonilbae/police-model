# SPDX-License-Identifier: Apache-2.0
"""eval qcsheet·qcapply(eval.md §24 — 구현 회차 QC1·QC2) 시험 재료 — 합성 반입·글·정제·묶음·gate 목록·판정 파일·열람 장부.

**모든 글은 지어낸 것이다** — 어느 기출(2026 포함)·벤치·판정의 글도 옮기지 않았다. 원천 이름(polqa_v1·polqa_v1_heldout·bench_*)은
도구가 키로 읽는 값이라 그대로 둔다.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import forms_support as S

FX = S.FX
ALLOW = FX.ALLOW
EVAL_ONLY = {**ALLOW, "train": "deny"}
SEED = "fqc-test"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_ids(ids: list[str]) -> str:
    return sha("\n".join(sorted(ids)).encode("utf-8"))


def _art(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    sub: str,
    rows: list[dict[str, Any]],
    rights=None,
    measures=None,
) -> Path:
    rs = sorted(rows, key=lambda r: r["id"])

    def write(p: Path) -> None:
        (p / sub).mkdir()
        if rs:
            (p / sub / "shard_000000.jsonl.zst").write_bytes(FX._zst(rs))  # noqa: SLF001

    return FX.commit(
        out,
        tool=tool,
        name=name,
        type_=type_,
        params={"fx": name, "n": len(rs)},
        write=write,
        parents=[],
        rights=rights,
        measures=measures,
        command="make",
    )


def qa(out: Path, name: str, recs: list[dict[str, Any]], *, rights=None) -> Path:
    return _art(
        out, tool="ingest", name=name, type_="qa_jsonl", sub="records", rows=recs, rights=rights
    )


def text(out: Path, name: str, docs: list[dict[str, Any]], *, rights=None) -> Path:
    return _art(
        out, tool="ingest", name=name, type_="text_jsonl", sub="documents", rows=docs, rights=rights
    )


def clean(out: Path, name: str, docs: list[dict[str, Any]]) -> Path:
    return _art(out, tool="prep", name=name, type_="clean_text_jsonl", sub="documents", rows=docs)


def rec(
    source: str,
    key: str,
    subset: str,
    question: str | None,
    options: list[str],
    *,
    choice: int | None = 0,
    answer_text: str | None = None,
    kind: str | None = None,
    doc_id: str | None = None,
) -> dict[str, Any]:
    return {
        "id": f"qa:{source}:{key}",
        "source": source,
        "kind": kind or ("choice" if options else "free"),
        "prompt": {
            "question": question,
            "instruction": None,
            "options": [{"text": o, "src_pos": i} for i, o in enumerate(options)],
            "context_mode": "embedded" if doc_id else "none",
        },
        "answer": {"text": answer_text, "choice_index": choice, "label": None},
        "evidence": [],
        "doc_ref": {"doc_id": doc_id, "src_key": "context", "src_value": key, "resolved": True}
        if doc_id
        else None,
        "group_id": f"{source}:g:{key}",
        "metadata": {"subset": subset, "src": {}, "src_split": "none", "origin_method": "human"},
        "triage": {"flags": [], "exclude_reason": None, "dup_group": None},
    }


# ── 합성 벤치(원천 bench_fx — 하위 s1·s2·s3) ──
def bench_records() -> list[dict[str, Any]]:
    out = []
    for i in range(10):
        out.append(
            rec(
                "bench_fx",
                f"a{i:02d}",
                "s1" if i % 2 else "s2",
                f"가상 문항 {i}번 — 보기 중 바람에 가장 가까운 것은 무엇인가",
                [f"보기 하나 {i}", f"보기 둘 {i}", f"보기 셋 {i}"],
            )
        )
    for i in range(6):
        out.append(
            rec(
                "bench_fx",
                f"b{i:02d}",
                "s3",
                f"합성 단답 문항 {i}번: 가상의 섬 이름은 무엇인가",
                [],
                choice=None,
                answer_text=f"가상섬{i}",
            )
        )
    # 기계 선거름 넷(같은 보기·빈 보기·정답이 보기 밖·질문 없음)
    out.append(
        rec(
            "bench_fx",
            "p1",
            "s1",
            "같은 보기가 둘 있는 합성 문항입니다",
            ["같은 글", "같은  글", "다른 글"],
        )
    )
    out.append(
        rec(
            "bench_fx",
            "p2",
            "s1",
            "빈 보기가 있는 합성 문항입니다",
            ["채운 보기", " ", "또 다른 보기"],
        )
    )
    out.append(
        rec(
            "bench_fx",
            "p3",
            "s2",
            "정답이 보기 밖인 합성 문항입니다",
            ["갑 보기", "을 보기"],
            choice=None,
            answer_text="병 보기",
        )
    )
    out.append(rec("bench_fx", "p4", "s2", None, ["가 보기", "나 보기"]))
    # 지문 문항(doc_ref — bench_text 가 있어야 함)
    out.append(
        rec(
            "bench_fx",
            "c1",
            "s2",
            "지문을 읽고 답하는 합성 문항입니다",
            ["예", "아니오"],
            doc_id="bench_fx:ctx:c1",
        )
    )
    # 하위 s9 — 어느 단위에도 안 듦
    out.append(rec("bench_fx", "z1", "s9", "단위 밖 합성 문항입니다", ["하나", "둘"]))
    return out


BENCH_DOCS = [
    {
        "id": "bench_fx:ctx:c1",
        "source": "bench_fx",
        "text": "합성 지문: 바닷가 마을에 작은 등대가 하나 서 있었다고 가정한다.",
    }
]
UNITS = [
    {"unit": "fx_main", "mode": "sample", "n": 5, "subsets": ["s1", "s2"]},
    {"unit": "fx_short", "mode": "sample", "n": 3, "subsets": ["s3"]},
]


def bench_inputs(out: Path, *, rights=None) -> dict[str, Any]:
    q = qa(out, "bench-fx-qa", bench_records(), rights=rights or EVAL_ONLY)
    t = text(out, "bench-fx-text", BENCH_DOCS, rights=EVAL_ONLY)
    return {"bench_qa": FX.ref(out, q), "bench_text": [FX.ref(out, t)]}


def bench_params(out: Path, **kw: Any) -> dict[str, Any]:
    p = {
        "scope": "bench",
        "qc_seed": SEED,
        "units": json.loads(json.dumps(UNITS)),
        **bench_inputs(out),
    }
    p.update(kw)
    return p


# ── 합성 기출(원천 이름만 실제 키 — 글은 지어냄) ──
LAW_TEXT = "제1조(목적) 이 가상 규정은 합성 시험을 위하여 만든 문장으로서 어떠한 실제 규정과도 관계가 없다."


def exam_records() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    old, new = [], []
    for i in range(12):
        old.append(
            rec(
                "polqa_v1",
                f"y22-{i:02d}",
                "y22",
                f"합성 기출 연습 {i}번: 다음 가상 설명 중 옳은 것은 몇 번째인가",
                [
                    f"가상 설명 가 {i}",
                    f"가상 설명 나 {i}",
                    f"가상 설명 다 {i}",
                    f"가상 설명 라 {i}",
                ],
            )
        )
    # 보기가 가상 규정 글을 그대로 옮긴 문항(지문 파일에서 그 창은 빠져야 함)
    old.append(
        rec(
            "polqa_v1",
            "y22-law",
            "y22",
            "다음 가상 규정 글로 옳은 것은",
            [LAW_TEXT, "틀린 가상 문장 하나입니다"],
        )
    )
    for i in range(5):
        new.append(
            rec(
                "polqa_v1_heldout",
                f"y26-{i:02d}",
                "y26",
                f"합성 최신 연습 {i}번: 가상의 절차에서 맞는 순서는 무엇인가",
                [f"순서 갑 {i}", f"순서 을 {i}", f"순서 병 {i}", f"순서 정 {i}"],
                doc_id=f"polqa_v1_heldout:ctx:{i}" if i == 0 else None,
            )
        )
    gate = [r["id"] for r in old[:6]] + ["qa:polqa_v1:y22-law"]
    return old, new, gate


def exam_inputs(out: Path) -> dict[str, Any]:
    old, new, gate = exam_records()
    a = qa(out, "polqa-v1-qa", old, rights=EVAL_ONLY)
    b = qa(out, "polqa-v1-heldout-qa", new, rights=EVAL_ONLY)
    t = text(
        out,
        "polqa-v1-heldout-text",
        [
            {
                "id": "polqa_v1_heldout:ctx:0",
                "source": "polqa_v1_heldout",
                "text": "합성 지문: 가상의 절차는 세 단계로 이루어진다고 가정한다.",
            }
        ],
        rights=EVAL_ONLY,
    )
    lr = clean(
        out, "law-clean", [{"id": "law:fx", "source": "law", "text": "# 가상 규정\n\n" + LAW_TEXT}]
    )
    return {
        "exam_qa": [FX.ref(out, a), FX.ref(out, b)],
        "exam_text": [FX.ref(out, t)],
        "law_ref": [FX.ref(out, lr)],
        "gate_ids": {
            "exam_split": {"gate_ids": sorted(gate), "gate_ids_sha256": sha_ids(gate)},
            "tasks": {},
        },
        "gate_ids_sha256": sha_ids(gate),
        "final_heldout_sources": ["polqa_v1_heldout"],
        "_gate": gate,
        "_new": [r["id"] for r in new],
    }


def polqa_params(out: Path, **kw: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    ins = exam_inputs(out)
    p = {
        "scope": "polqa",
        "qc_seed": SEED,
        **{k: v for k, v in ins.items() if not k.startswith("_")},
    }
    p.update(kw)
    return p, ins


# ── 합성 떼어 둔 몫 묶음(held_suite) ──
def held_line(
    iid: str, task: str, text_: str, expected: list[str], *, src: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "id": iid,
        "task": task,
        "group_id": f"g:{iid}",
        "stratum": "fx",
        "reason": "fx",
        "prompt": {"text": text_},
        "context": None,
        "expected": expected,
        "gold": {"answer": expected},
        "verifier": {"ref": "set-f1-1", "args": {}, "sha256": "0" * 64},
        "answer_in_prompt": False,
        "exposure": {"source_text": "held_out"},
        "block_view": {"question": text_, "answer": ", ".join(expected)},
        "src": dict(src or {}),
    }


def held_suite(
    out: Path,
    task: str,
    lines: list[dict[str, Any]],
    *,
    measures: dict[str, Any] | None = None,
    name: str | None = None,
) -> Path:
    ls = sorted(lines, key=lambda x: (x["id"], x["task"]))
    head = {"task": task, "rule": f"fx-{task}", "inputs": []}

    def write(p: Path) -> None:
        (p / "held_suite.json").write_text(json.dumps(head, ensure_ascii=False), encoding="utf-8")
        (p / "items").mkdir()
        if ls:
            (p / "items" / "shard_000000.jsonl.zst").write_bytes(FX._zst(ls))  # noqa: SLF001

    return FX.commit(
        out,
        tool="eval",
        name=name or f"held-{task}",
        type_="held_suite",
        params={"fx": task, "n": len(ls)},
        write=write,
        parents=[],
        rights=EVAL_ONLY,
        measures=measures,
        command="heldsuite",
    )


def case_lines() -> list[dict[str, Any]]:
    out = []
    for i in range(6):
        t = f"합성 사실관계 {i}: 가상의 인물이 가상의 장소에서 가상의 물건을 옮겼다고 가정한다."
        out.append(held_line(f"case:{i:02d}", "case_charges", t, [f"가상 항목 {i}"]))
        out.append(held_line(f"case:{i:02d}", "case_articles", t, [f"가상 조항 {i}"]))
    return out


def deadline_lines(rule_ids: list[str], per: int = 4) -> list[dict[str, Any]]:
    out = []
    for rid in rule_ids:
        for k in range(per):
            out.append(
                held_line(
                    f"deadline:{rid}:t{k}:2025-03-0{k + 1}",
                    "deadline",
                    f"합성 기한 상황 {k}번 — 가상의 기간이 끝나는 날은?",
                    [f"2025-03-1{k}"],
                    src={"rule_id": rid, "start": f"2025-03-0{k + 1}"},
                )
            )
    return out


def held_params(out: Path, art: Path, *, law: Path, **kw: Any) -> dict[str, Any]:
    p = {"scope": "held", "qc_seed": SEED, "held": FX.ref(out, art), "law_ref": [FX.ref(out, law)]}
    p.update(kw)
    return p


def law_art(out: Path) -> Path:
    return clean(
        out, "law-clean", [{"id": "law:fx", "source": "law", "text": "# 가상 규정\n\n" + LAW_TEXT}]
    )


# ── 실행·읽기 ──
def run(
    tmp: Path, out: Path, command: str, params: dict[str, Any], tag: str, *, extra=None, env=None
):
    return S.run_cmd(tmp, out, command, params, tag, extra=extra, env=env)


def read_sheet(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """(머리, rows, key) — rows 는 key 의 item_id 를 이어 붙인 보기(디스크 rows 에는 원 문항 id 가 없음 — D2-0571 ②). 디스크 꼴은 read_disk_rows."""
    from pmodel_eval import forms as FM  # noqa: PLC0415

    keys = FM.read_sharded(d, "key")[0]
    rows = FM.read_sharded(d, "rows")[0]
    assert [x["row_id"] for x in rows] == [k["row_id"] for k in keys]
    return (
        json.loads((d / "sheet.json").read_text(encoding="utf-8")),
        [{**x, "item_id": k["item_id"]} for x, k in zip(rows, keys, strict=True)],
        keys,
    )


def read_disk_rows(d: Path) -> list[dict[str, Any]]:
    from pmodel_eval import forms as FM  # noqa: PLC0415

    return FM.read_sharded(d, "rows")[0]


def read_qc(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    from pmodel_eval import forms as FM  # noqa: PLC0415

    return json.loads((d / "qc.json").read_text(encoding="utf-8")), FM.read_sharded(d, "rows")[0]


def measures(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


# ── 판정 파일·열람 장부 짓기 ──
RULE_CHECKS = None


def judge_line(
    row: dict[str, Any],
    judge: str,
    *,
    verdict: str = "pass",
    blind: str | None = "match",
    codes: list[str] | None = None,
    session: str | None = None,
    basis: Any = None,
    gold_ok: bool | None = None,
) -> dict[str, Any]:
    model = "claude-opus-5-5" if judge == "agent-A" else "claude-sonnet-5-5"
    ok = verdict == "pass"
    checks = dict.fromkeys(row["checks"], ok)
    if not ok and gold_ok is None:
        gold_ok = True
    if row["family"] == "rule":
        blind = None
    return {
        "row_id": row["row_id"],
        "judge": judge,
        "model": model,
        "session": session or f"{judge}-s1",
        "judged_at": "2026-11-20T01:00:00Z",
        "prompt_sha256": "",
        "blind": blind,
        "gold_ok": True if gold_ok is None else gold_ok,
        "checks": checks if gold_ok is not False or ok else {c: True for c in row["checks"]},
        "verdict": verdict,
        "codes": list(codes if codes is not None else ([] if ok else ["ambiguous"])),
        "basis": basis,
    }


def ledger(
    rows: list[dict[str, Any]],
    *,
    sessions: dict[str, list[str]] | None = None,
    sealed: bool = False,
    judged: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """판정자마다 세션 하나(전 행) — 사건 시각은 순서대로."""
    first, last = rows[0]["row_id"], rows[-1]["row_id"]
    out = []
    for j, model in (("agent-A", "claude-opus-5-5"), ("agent-B", "claude-sonnet-5-5")):
        s = f"{j}-s1"
        out += [
            {
                "event": "open_rows",
                "session": s,
                "judge": j,
                "model": model,
                "at": "2026-11-20T00:00:00Z",
                "rows": [first, last],
            },
            {
                "event": "commit_blind",
                "session": s,
                "at": "2026-11-20T00:10:00Z",
                "blind_sha256": "1" * 64,
            },
            {
                "event": "open_key",
                "session": s,
                "at": "2026-11-20T00:20:00Z",
                "rows": [first, last],
            },
            {
                "event": "close_session",
                "session": s,
                "at": "2026-11-20T00:30:00Z",
                "judged": (judged or {}).get(s, len(rows)),
            },
        ]
        if sealed:
            out.append({"event": "close_round", "judge": j, "at": "2026-11-20T00:40:00Z"})
    return out


def write_review(
    base: Path,
    sheet_dir: Path,
    lines: list[dict[str, Any]],
    events: list[dict[str, Any]],
    *,
    prompt: str = "합성 판정 지시문입니다 — 글은 작업 폴더 밖에 두지 않습니다.\n",
) -> dict[str, Any]:
    """판정 파일·지시문 사본·열람 장부를 base/reviews 에 쓰고 config 꼴 review 칸을 돌려줌(경로는 base 기준 상대)."""
    head = json.loads((sheet_dir / "sheet.json").read_text(encoding="utf-8"))
    cid = json.loads((sheet_dir / "manifest.json").read_text(encoding="utf-8"))["content_id"]
    stem = f"{head['scope'].replace(':', '-')}-{cid.split(':')[-1][:12]}"
    d = base / "reviews"
    d.mkdir(parents=True, exist_ok=True)
    praw = prompt.encode("utf-8")
    psha = sha(praw)
    (d / f"{stem}.prompt.txt").write_bytes(praw)
    body = "".join(
        json.dumps({**x, "prompt_sha256": x["prompt_sha256"] or psha}, ensure_ascii=False) + "\n"
        for x in lines
    ).encode("utf-8")
    (d / f"{stem}.jsonl").write_bytes(body)
    acc = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events).encode("utf-8")
    (d / f"{stem}.access.jsonl").write_bytes(acc)
    return {
        "filled_path": f"reviews/{stem}.jsonl",
        "filled_sha256": sha(body),
        "access_path": f"reviews/{stem}.access.jsonl",
        "access_sha256": sha(acc),
        "judges": 2,
    }


def all_pass(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [judge_line(r, j) for r in rows for j in ("agent-A", "agent-B")]


BENCH_QC = {"defect_upper_max": 0.5, "defect_rule": "agreed", "stages": [3, 5]}
