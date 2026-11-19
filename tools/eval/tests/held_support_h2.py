# SPDX-License-Identifier: Apache-2.0
"""eval heldsuite H2 시험 재료(eval.md §21.3.2 ③④⑥) — 115 쟁점 반입·지문 문서, 기한 계산 판정 시트·판정 파일·trainset 학습 산출 꼴.

글은 모두 합성(지어낸 이름·문장)이다. 예외 하나: 기한 계산의 법령 조 글은 trainset 시험 fixture `trainset_calcfix.LAW_ARTS`
(공공 저작물인 법령 원문 — 조 글 sha256 이 규칙표 값과 같아야 시작 전 검사 inputs.rule_articles_present 를 지남)를 그 자리에서 읽어 쓴다(옮겨 적지 않음).
원천 이름(aihub_115·law)과 원천 칸 이름(class_name·reference_rules·evidence.summ_pass·법령명_한글)은 도구가 키로 읽는 값이라 그대로 둔다.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import held_support as HSP

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "trainset" / "tests"))

import trainset_calcfix as CFX  # noqa: E402

FX = HSP.FX


# ── 115 쟁점 판단 · 근거 충실성 ──


def rec115(
    key: str,
    *,
    cls: str = "형사A(생활형)",
    pol: str = "yes",
    refs: str = "가나법 제3조",
    q: str | None = None,
    ev: str = "증거 문장은 여기에 있다.",
    doc: str | None = None,
    resolved: bool = True,
) -> dict[str, Any]:
    did = doc or f"aihub_115:prec:{key}"
    return {
        "id": f"qa:aihub_115:{key}",
        "source": "aihub_115",
        "kind": "boolean",
        "prompt": {
            "question": q if q is not None else f"합성 쟁점 {key} 은 인정되는가?",
            "instruction": None,
            "options": [],
            "context_mode": "ref",
        },
        "answer": {"polarity": pol, "label": None},
        "evidence": [
            {"src_field": "summ_contxt", "text": "요약 맥락 합성 글.", "start": None, "end": None},
            {"src_field": "summ_pass", "text": ev, "start": None, "end": None},
        ],
        "group_id": f"aihub_115:{key}",
        "doc_ref": {"doc_id": did if resolved else None, "resolved": resolved},
        "triage": {"exclude_reason": None, "flags": []},
        "metadata": {
            "subset": "issue_qa",
            "src": {"class_name": cls, "reference_rules": refs, "caseNo": key},
        },
    }


def passage115(key: str, *, body: str, ref: str = "가나법 제3조") -> dict[str, Any]:
    text = "\n".join(
        [
            f"# 합성 사건 [{key}]",
            "",
            "## 판시사항",
            "",
            "합성 판시 글.",
            "",
            "## 판결요지",
            "",
            "요지에만 있는 고유문장XQ.",
            "",
            "## 참조조문",
            "",
            ref,
            "",
            "## 판례내용",
            "",
            "### 이유",
            "",
            body,
            "",
        ]
    )
    return {
        "id": f"aihub_115:prec:{key}",
        "source": "aihub_115",
        "text": text,
        "metadata": {"doc_kind": "precedent"},
        "labels": {"exclude_reason": None},
        "attributes": {},
    }


# ── 기한 계산 ──


def law_docs() -> list[dict[str, Any]]:
    """규칙표가 인용하는 조의 법령 문서(trainset 시험 fixture 의 조 글 — sha256 이 규칙표 값과 같음)."""
    docs = []
    for i, (law, arts) in enumerate(sorted(CFX.LAW_ARTS.items())):
        body = "\n\n".join(f"## {a} ({t})\n{b}" for a, t, b in arts)
        docs.append(
            {
                "id": f"law:C{i:02d}",
                "source": "law",
                "text": f"# {law}\n\n{body}",
                "metadata": {"doc_kind": "law_main", "src": {"법령명_한글": law}},
                "labels": {"exclude_reason": None},
                "attributes": {},
            }
        )
    return docs


def make_sheet(
    out: Path,
    *,
    name: str = "trainset-rule-table-sheet",
    skip: tuple[str, ...] = ("license_objection_60d",),
) -> Path:
    """rule_table 틀 판정 시트 꼴(audit_sheet) — 공휴일 표 행(해마다)·규칙 행(skip 밖). 열쇠는 지금 판의 사본으로 다시 계산한 값(관문이 대조)."""
    from pmodel_eval import calctasks as CT  # noqa: PLC0415
    from pmodel_eval import datecalc as DC  # noqa: PLC0415
    from pmodel_eval import holidays as HD  # noqa: PLC0415
    from pmodel_eval import rules_calc as R  # noqa: PLC0415

    vers = {
        "rule": R.RULE_VERSION,
        "datecalc": DC.DATECALC_VERSION,
        "holidays": HD.HOLIDAYS_VERSION,
        "templates": R.TEMPLATE_VERSION,
    }
    rows, keys = [], []
    n = 0
    for y in range(HD.YEAR_MIN, HD.YEAR_MAX + 1):
        n += 1
        rid = f"row-{n:04d}"
        rows.append(
            {
                "row_id": rid,
                "kind": "holidays",
                "rule_id": f"holidays-{y}",
                "claim": "합성",
                "evidence": [],
            }
        )
        keys.append({"row_id": rid, "kind": "holidays", "rule_id": f"holidays-{y}", "start": None,
                     "expected": CT.holiday_digest(y), **vers})  # fmt: skip
    for r in R.RULES:
        if r["rule_id"] in skip:
            continue
        n += 1
        rid = f"row-{n:04d}"
        rows.append(
            {
                "row_id": rid,
                "kind": "rule",
                "rule_id": r["rule_id"],
                "claim": "합성",
                "evidence": [],
            }
        )
        keys.append({"row_id": rid, "kind": "rule", "rule_id": r["rule_id"], "start": None,
                     "expected": R.rule_digest(r), **vers})  # fmt: skip

    def write(p: Path) -> None:
        (p / "rows").mkdir()
        (p / "key").mkdir()
        (p / "rows" / "shard_000000.jsonl.zst").write_bytes(HSP._zst(rows))  # noqa: SLF001
        (p / "key" / "shard_000000.jsonl.zst").write_bytes(HSP._zst(keys))  # noqa: SLF001
        (p / "sheet.json").write_text(
            json.dumps(
                {
                    "stage": "sheet",
                    "seed": 0,
                    "frame": "rule_table",
                    "model": None,
                    "counts": {"rows": len(rows)},
                },
                sort_keys=True,
            ),  # fmt: skip
            encoding="utf-8",
        )

    return FX.commit(
        out,
        tool="trainset",
        name=name,
        type_="audit_sheet",
        params={"fx": name, "skip": list(skip)},
        write=write,
        parents=[],
        command="sheet",
    )


def judgments(sheet: Path, path: Path, *, reject: tuple[str, ...] = ()) -> tuple[str, str]:
    """두 판정자의 판정 파일(에이전트 판정 JSONL) — reject 규칙의 행만 「틀림」. 반환 = (경로, sha256)."""
    from pmodel_eval import heldsrc_review as RV  # noqa: PLC0415

    _h, _rows, keys = RV.read_sheet(sheet)
    lines = []
    for judge in ("agent-a", "agent-b"):
        for k in keys:
            lines.append(
                json.dumps(
                    {"row_id": k["row_id"], "verdict": "틀림" if k["rule_id"] in reject else "맞음",
                     "basis": "합성 대조", "judge": judge, "model": "fixture-model",
                     "judged_at": "2026-11-19T10:00:00+09:00",
                     "prompt_sha256": hashlib.sha256(b"prompt").hexdigest()},
                    ensure_ascii=False,
                )
            )  # fmt: skip
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path), hashlib.sha256(path.read_bytes()).hexdigest()


def calc_train_rec(
    rule_id: str, tmpl: str, start: str, question: str, *, rl: bool
) -> dict[str, Any]:
    user = question + (
        "\n\n마지막 줄에 「답: YYYY-MM-DD」 꼴로 날짜를 적으십시오."
        if rl
        else "\n\n참고 조문:\n- 합성"
    )
    msgs = [{"role": "user", "content": user}]
    if not rl:
        msgs.append({"role": "assistant", "content": "합성 풀이\n답: 2021-01-01"})
    return {
        "id": f"deadline_calc:law:C00:제1조:{rule_id}:{tmpl}:{start}",
        "messages": msgs,
        "meta": {"qa": {"question": question, "answer": "2021-01-01"}},
        "task_name": "deadline_calc",
    }


def make_calc_train(
    out: Path, *, name: str, type_: str, sheet_cid: str | None, records: list[dict[str, Any]]
) -> Path:
    """trainset 법령 run 산출 꼴(sft_jsonl·rl_tasks) — 판정 시트는 부모가 아니고 resolved_config 입력 참조(params.calc_sheet)에만."""
    recs = sorted(records, key=lambda r: r["id"])

    def write(p: Path) -> None:
        (p / "records").mkdir()
        if recs:
            (p / "records" / "shard_000000.jsonl.zst").write_bytes(HSP._zst(recs))  # noqa: SLF001

    params = {
        "fx": name,
        "calc_sheet": None
        if sheet_cid is None
        else {
            "ref": "art://trainset/trainset-rule-table-sheet@v1",
            "content_id": sheet_cid,
            "path": "<output>/x",
        },
    }
    return FX.commit(
        out,
        tool="trainset",
        name=name,
        type_=type_,
        params=params,
        write=write,
        parents=[],
        command="build",
    )
