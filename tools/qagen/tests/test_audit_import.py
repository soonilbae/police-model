# SPDX-License-Identifier: Apache-2.0
"""개발 묶음 반입(엔진 설계 §E9.10 (가)·qagen.md §14) — 문답 시트 꼴 훅과 엔진 `audit.build`.

- 라벨만 있는 판(audit6 꼴)이 `(sheet, id)` 로 앞 판(옛 판정 프롬프트 꼴) 행에 붙고 `superseded` 에 적힘 · 옛 qa-v1 라벨은 defect null
- 참거짓 꼴: 시트 글(코드가 바꾼 거짓 진술) ≠ 장부 시도 글 → 통과분 레코드의 보인 글로 장부 위치에 이어짐(GE53, `matched = false`, `text_is_judge_input = true`)
- 섞인 폴더(열쇠 task)의 다른 도구 몫과 그 라벨은 빠짐"""

from __future__ import annotations

import json
from types import SimpleNamespace

from pmodel_qagen import _frame as F
from pmodel_qagen import auditsheet as AS
from pmodel_qagen import gencore  # noqa: F401 — 엔진에 실행 틀을 묶음(bind)
from pmodel_qagen._vendor.pmodel_gen import audit as AU
from pmodel_qagen._vendor.pmodel_gen.canon import sha_hex

SLOT = "admrul:7#k33f8de93-00001@10-14~truefalse"
TRUE_STMT = "규칙 제3조에 따라 위원회는 15일 이내에 소집한다."
FALSE_STMT = "규칙 제3조에 따라 위원회는 30일 이내에 소집한다."
OLD = "조각 id: law:1#k33f8de93-00002@5-9\n<원문>\n원문\n</원문>\n<후보>\n진술: 바뀐 진술\n정답: 거짓\n바꾼 값: 5일 → 9일\n</후보>\n판정"


def _jl(path, rows):
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


class _Inp:
    def __init__(self, d, cid, params=None):
        self.dir, self.content_id, self._p = d, cid, params or {}

    def params(self):
        return self._p


def _folders(root):
    a = root / "auditP"  # 옛 꼴 + task 로 섞임
    a.mkdir(parents=True)
    _jl(
        a / "sheet.jsonl",
        [
            {"id": "V1", "task": "qagen", "prompt_seen_by_judge": OLD},
            {"id": "V2", "task": "rephrase", "prompt_seen_by_judge": "x"},
        ],
    )
    _jl(
        a / "key.jsonl",
        [
            {
                "id": "V1",
                "task": "qagen",
                "pair": "qwen→oss판정",
                "unit_id": "law:1#k33f8de93-00002@5-9",
                "status": "generated",
                "outcome": "pass",
            },
            {
                "id": "V2",
                "task": "rephrase",
                "pair": "qwen→oss판정",
                "unit_id": "law:1#k33f8de93-00002",
                "outcome": "pass",
            },
        ],
    )
    for rev in ("A", "B"):
        _jl(
            a / f"labels_{rev}.jsonl",
            [
                {"id": "V1", "verdict": "fail", "reasons": "[]", "note": ""},
                {"id": "V2", "verdict": "pass", "reasons": "[]", "note": ""},
            ],
        )
    s = root / "auditS"  # 라벨만 있는 판
    s.mkdir()
    for rev, st in (("A", "fail"), ("B", "fail")):
        _jl(
            s / f"labels_{rev}.jsonl",
            [
                {
                    "sheet": "auditP",
                    "id": "V1",
                    "strict": st,
                    "strict_reasons": "['implausible_false_value']",
                    "soft": "['key_not_named']",
                    "note": "n",
                }
            ],
        )
    n = root / "auditN"  # 지금 꼴 — 참거짓 거짓 진술
    n.mkdir()
    _jl(
        n / "sheet1.jsonl",
        [
            {
                "id": "M1",
                "form": "truefalse",
                "source": "admrul",
                "chunk_text": "원문 조각",
                "question": FALSE_STMT,
                "answer": "거짓",
            }
        ],
    )
    _jl(
        n / "key.jsonl",
        [{"id": "M1", "layer": "accepted", "key": SLOT, "form": "truefalse", "reasons": "None"}],
    )
    for rev in ("A", "B"):
        _jl(
            n / f"labels_{rev}.jsonl",
            [
                {
                    "sheet": "auditN",
                    "id": "M1",
                    "strict": "ok",
                    "strict_reasons": "[]",
                    "soft": "[]",
                    "note": "",
                }
            ],
        )
    return root


def _origins(tmp_path):
    u = tmp_path / "units"
    u.mkdir()
    F.write_json(
        u / "units.json",
        {
            "tool": "qagen",
            "model": {"name": "qwen3-5-122b-a10b"},
            "judge_model": {"name": "gpt-oss-120b"},
        },
    )
    F.write_sharded(
        u / "units",
        [
            {
                "id": "admrul:7#k33f8de93-00001",
                "kind": "unit",
                "status": "generated",
                "attempts": [],
            },
            {
                "id": SLOT,
                "kind": "slot",
                "chunk_id": "admrul:7#k33f8de93-00001",
                "status": "generated",
                "attempts": [
                    {
                        "attempt": 0,
                        "unit_key": "sha256:s0",
                        "text_sha256": sha_hex(TRUE_STMT),
                        "c1_failed": [],
                    }
                ],
                "c2": {"outcome": "pass"},
            },
        ],
    )
    t = tmp_path / "texts"
    t.mkdir()
    F.write_sharded(
        t / "records",
        [
            {
                "id": "truefalse:x",
                "messages": [
                    {"role": "user", "content": FALSE_STMT},
                    {"role": "assistant", "content": "거짓"},
                ],
                "meta": {
                    "gen": {
                        "unit_key": "sha256:s0",
                        "form": "truefalse",
                        "answer": {"start": 10, "end": 14},
                    }
                },
            }
        ],
    )
    return [_Inp(u, "merkle:sha256:" + "1" * 64)], [_Inp(t, "merkle:sha256:" + "2" * 64)]


def test_old_candidate_and_label_schemes():
    row = AS.sheet_row(
        {"id": "V1", "task": "qagen", "prompt_seen_by_judge": OLD},
        {"pair": "oss→qwen판정", "unit_id": "law:1#k33f8de93-00002@5-9", "outcome": "fail"},
    )
    assert (row["text"], row["fields"]["answer"], row["fields"]["form"]) == (
        "바뀐 진술",
        "거짓",
        "truefalse",
    )
    assert (row["layer"], row["gen_model"], row["judge_model"]) == (
        "judge_fail",
        "gpt-oss-120b",
        "qwen3-5-122b-a10b",
    )
    assert (
        row["fields"]["answer_span"] == {"start": 5, "end": 9}
        and row["chunk_id"] == "law:1#k33f8de93-00002"
    )
    assert AS.sheet_row({"id": "V2", "task": "rephrase"}, None) is None
    assert (
        AS.scheme_of({"strict": "ok"}) == "qa-v2" and AS.scheme_of({"verdict": "fail"}) == "qa-v1"
    )
    assert AS.stratum("md:policecorpus/data/pdf/kci/1/x.pdf#k33f8de93-00001", None) == "kci"
    assert AS.stratum(None, "police_investigation_textbook") == "textbook"


def test_new_pass_topup_sheet_row():
    """새 통과분 추가 라벨 꼴(audit17 — D2-0486 ③): 후보 블록 글 · 층위 new_pass · 열쇠의 판정 항목 id."""
    row = AS.sheet_row(
        {
            "id": "T1",
            "source": "admrul",
            "original": "원문 글",
            "candidate": "질문: 무엇입니까?\n정답 구절: 4명",
        },
        {
            "id": "T1",
            "item_id": "sha256:ab",
            "arms": ["single"],
            "unit_id": "admrul:1#k33f8de93-00005@3-5",
        },
    )
    assert (row["text"], row["fields"]["answer"], row["source_text"]) == (
        "무엇입니까?",
        "4명",
        "원문 글",
    )
    assert (row["layer"], row["item_id"], row["chunk_id"]) == (
        "new_pass",
        "sha256:ab",
        "admrul:1#k33f8de93-00005",
    )


def test_build_label_only_round_and_changed_text(tmp_path):
    root = _folders(tmp_path / "a")
    units, texts = _origins(tmp_path)
    tool = SimpleNamespace(
        name="qagen", audit_marker="qa", audit_task="qagen", audit_hooks=AS.HOOKS
    )
    p = SimpleNamespace(rounds=["auditP", "auditS", "auditN"], audit_dir=str(root))
    b = AU.build(tool, p, units, texts)
    rows = {r["row_id"]: r for r in b.rows}
    assert sorted(rows) == ["auditN:M1", "auditP:V1"], (
        "다른 도구 몫(V2)은 빠지고, 라벨만 있는 판은 행을 만들지 않음"
    )
    assert b.head["superseded"] == [{"round": "auditP", "by": "auditS"}]
    lb = {(x["row_id"], x["round"], x["reviewer"]): x for x in b.labels}
    assert lb[("auditP:V1", "auditP", "A")]["defect"] is None, "옛 qa-v1 은 판정 비교에 안 씀"
    assert lb[("auditP:V1", "auditS", "A")]["defect"] is True and lb[("auditP:V1", "auditS", "A")][
        "soft"
    ] == ["key_not_named"]
    assert len(b.labels) == 6
    m = rows["auditN:M1"]
    assert m["origin"]["content_id"] == units[0].content_id
    assert (
        m["origin"]["unit_id"],
        m["origin"]["attempt"],
        m["origin"]["matched"],
        m["origin"]["how"],
    ) == (SLOT, 0, False, "record"), (
        "시트 글(바뀐 거짓 진술) ≠ 시도 글 — 통과분 레코드의 보인 글로 장부 위치에 이어짐(GE53)"
    )
    assert m["buildable"] and m["request"]["slot"] == {
        "form": "truefalse",
        "answer_span": {"start": 10, "end": 14},
        "stratum": "admrule",
    }
    assert m["request"]["attempt_fields"]["text_is_judge_input"] is True
    old = rows["auditP:V1"]
    assert (
        old["origin"]["content_id"] is None
        and old["request"]["attempt_fields"]["text_is_judge_input"] is True
    )
    assert old["buildable"] and old["stratum"] == "law"
    assert AU.labels_join_problems(b.rows, b.labels) == [] and AU.text_sha_problems(b.rows) == []
    assert (
        AU.origin_problems(
            b.rows,
            {
                units[0].content_id: {
                    SLOT: {"attempts": [{"attempt": 0, "text_sha256": sha_hex(TRUE_STMT)}]}
                }
            },
        )
        == []
    )
