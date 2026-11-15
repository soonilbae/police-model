# SPDX-License-Identifier: Apache-2.0
"""개발 묶음 반입 `audit_import`(엔진 설계 §E9.10 (가)·도구 계약 §14) — 다르게쓰기 감사 시트 꼴 셋을 도구 CLI 로 끝까지(원격 0).

가짜 감사 폴더: 옛 판정 프롬프트 꼴 + 두 도구가 섞여 열쇠 task 로 가르는 판(audit5 꼴) · 지금 꼴 rp-v2(audit12 꼴, 숨은 하위 폴더 포함) · 몫 표지로 섞인 판(audit4 꼴).
원본 단위 장부 하나에 지금 꼴 행의 글이 시도 1 로 있다 → 장부 위치로 이어짐."""

from __future__ import annotations

import json

import pytest
import rephrase_testlib as T
from pmodel_rephrase import _frame as F
from pmodel_rephrase import gencore  # noqa: F401 — 엔진에 실행 틀을 묶음(bind)
from pmodel_rephrase._vendor import manifest as M  # noqa: F401
from pmodel_rephrase._vendor.pmodel_gen import audit as AU
from pmodel_rephrase._vendor.pmodel_gen.canon import sha_hex

SRC = (
    "제1조(목적) 이 규칙은 경찰교육발전위원회의 조직 및 운영에 관한 사항을 규정함을 목적으로 한다."
)
TXT = "제1조(목적)\n「이 규칙은 경찰교육발전위원회의 조직 및 운영에 관한 사항을 규정함을 목적으로 한다」 이 규칙의 목적이다."
OLD_PROMPT = "조각 id: law:1#k33f8de93-00001\n문체: explanatory\n<원문>\n원문 글입니다.\n</원문>\n<후보>\n다르게 쓴 글입니다.\n</후보>\n<기계 검사>\n…\n</기계 검사>\n판정하십시오."


def _jl(path, rows):
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


def make_audit_dir(root):
    o = root / "auditO"  # 옛 꼴 + 열쇠 task 로 섞인 판
    o.mkdir(parents=True)
    _jl(
        o / "sheet.jsonl",
        [
            {"id": "V001", "task": "rephrase", "prompt_seen_by_judge": OLD_PROMPT},
            {
                "id": "V002",
                "task": "qagen",
                "prompt_seen_by_judge": "<후보>\n질문: 무엇?\n정답 구절: 그것\n</후보>",
            },
        ],
    )
    _jl(
        o / "key.jsonl",
        [
            {
                "id": "V001",
                "task": "rephrase",
                "pair": "qwen→oss판정",
                "unit_id": "law:1#k33f8de93-00001",
                "status": "generated",
                "outcome": "pass",
            },
            {
                "id": "V002",
                "task": "qagen",
                "pair": "oss→qwen판정",
                "unit_id": "law:1#k33f8de93-00001@1-2",
                "status": "check_failed",
                "outcome": "fail",
            },
        ],
    )
    for rev, v in (("A", "fail"), ("B", "pass")):
        _jl(
            o / f"labels_{rev}.jsonl",
            [
                {"id": "V001", "verdict": v, "reasons": "['fact_dropped']", "note": "n"},
                {"id": "V002", "verdict": "pass", "reasons": "[]", "note": ""},
            ],
        )
    n = root / "auditN"  # 지금 꼴 rp-v2
    n.mkdir()
    _jl(
        n / "sheet.jsonl",
        [
            {
                "id": "R001",
                "source": "law",
                "original": SRC,
                "rewrite": TXT,
                "style": "quoted_explain",
                "audience": "officer",
            }
        ],
    )
    _jl(
        n / "key.jsonl",
        [{"id": "R001", "piece_id": "law:1#k33f8de93-00002~r00", "attempt": "1", "novel": "None"}],
    )
    for rev, v in (("A", "fail"), ("B", "fail")):
        _jl(
            n / f"labels_{rev}.jsonl",
            [
                {
                    "sheet": "auditN",
                    "id": "R001",
                    "verdict": v,
                    "reasons": "['fact_changed']",
                    "notes": "['too_close']",
                    "note": "x",
                }
            ],
        )
    (n / ".claude" / "agent-memory").mkdir(parents=True)
    (n / ".claude" / "agent-memory" / "m.md").write_text("감사 중 기록", encoding="utf-8")
    m = root / "auditM"  # 몫 표지로 섞인 판
    m.mkdir()
    _jl(
        m / "sheet_rp.jsonl",
        [
            {
                "id": "R001",
                "source": "law",
                "original": SRC,
                "rewrite": "또 다른 글",
                "style": "plain_language",
                "audience": "citizen",
            }
        ],
    )
    _jl(
        m / "key_rp.jsonl",
        [
            {
                "id": "R001",
                "task": "rephrase",
                "pair": "oss→qwen판정",
                "unit_id": "law:1#k33f8de93-00003",
                "status": "generated",
                "outcome": "pass",
            }
        ],
    )
    _jl(
        m / "labels_rp_A.jsonl",
        [{"id": "R001", "verdict": "defective", "reasons": "[]", "note": ""}],
    )
    _jl(m / "sheet_qa.jsonl", [{"id": "Q001", "task": "qagen", "prompt_seen_by_judge": "x"}])
    _jl(m / "labels_qa_A.jsonl", [{"id": "Q001", "verdict": "pass"}])
    return root


def make_origin_units(out):
    lines = [
        {
            "id": "law:1#k33f8de93-00002",
            "kind": "unit",
            "unit_id": "law:1#k33f8de93-00002",
            "status": "generated",
            "stage": None,
            "reasons": [],
            "piece_ids": ["law:1#k33f8de93-00002~r00"],
            "attempts": [
                {
                    "attempt": 0,
                    "unit_key": "sha256:k0",
                    "text_sha256": sha_hex("첫 시도 글"),
                    "c1_failed": [{"check": "rp.numbers", "detail": ""}],
                },
                {
                    "attempt": 1,
                    "unit_key": "sha256:k1",
                    "text_sha256": sha_hex(TXT),
                    "c1_failed": [],
                },
            ],
            "c2": {"outcome": "pass"},
        }
    ]

    def write(d):
        F.write_json(
            d / "units.json",
            {
                "tool": "rephrase",
                "model": {"name": "qwen3-5-122b-a10b"},
                "judge_model": {"name": "gpt-oss-120b"},
            },
        )
        F.write_sharded(d / "units", lines)
        F.write_sharded(d / "calls", [])

    return T._write(
        out,
        "rephrase",
        "rephrase-pilot-units.qwen3-5-122b-a10b",
        "generation_units",
        write,
        {"seed": 0, "styles": ["explanatory"], "audiences": ["officer"]},
    )


@pytest.fixture
def setup(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    adir = make_audit_dir(tmp_path / "audits")
    units = make_origin_units(out)
    p = {"rounds": ["auditO", "auditN", "auditM"], "audit_dir": str(adir), "origin_units": [units]}
    return out, adir, p


def _pins(st):
    msg = st["failures"][0]["message"]
    return json.loads(msg[msg.index("): {") + 3 :])


def test_audit_import_end_to_end(setup, tmp_path):
    out, adir, p = setup
    rc, st, _log = T.run("audit_import", p, out, tmp_path / "r0")
    assert (rc, st["error_type"]) == (2, "audit_source_changed"), (
        "고정 목록이 비면 목록을 내어 줌(GE63)"
    )
    pins = _pins(st)
    assert set(pins["auditN"]) == {
        "sheet.jsonl",
        "key.jsonl",
        "labels_A.jsonl",
        "labels_B.jsonl",
    }, "숨은 하위 폴더는 고정 대상 아님"
    rc, st, log = T.run("audit_import", {**p, "audit_pins": pins}, out, tmp_path / "r1")
    assert rc == 0, log[-2000:]
    d = T.art_dir(out, "rephrase", "rephrase-dev-audit")
    head, rows, labels = AU.read_dev_audit(d)
    by = {r["row_id"]: r for r in rows}
    assert sorted(by) == ["auditM:R001", "auditN:R001", "auditO:V001"], (
        "다른 도구 몫(task·몫 표지)은 빠짐"
    )
    old = by["auditO:V001"]
    assert (old["text"], old["source_text"], old["style"]) == (
        "다르게 쓴 글입니다.",
        "원문 글입니다.",
        "explanatory",
    )
    assert (old["layer"], old["gen_model"], old["judge_model"]) == (
        "judge_pass",
        "qwen3-5-122b-a10b",
        "gpt-oss-120b",
    )
    assert (old["buildable"], old["unbuildable_reason"]) == (False, "no_origin"), (
        "독자가 없고 원본도 없음"
    )
    new = by["auditN:R001"]
    assert new["origin"]["content_id"] == p["origin_units"][0]["content_id"]
    assert (
        new["origin"]["unit_id"],
        new["origin"]["attempt"],
        new["origin"]["unit_key"],
        new["origin"]["matched"],
    ) == (
        "law:1#k33f8de93-00002",
        1,
        "sha256:k1",
        True,
    ), "장부 위치 = 글 sha 가 같은 시도"
    assert new["buildable"] and new["request"]["axes"] == {
        "style": "quoted_explain",
        "audience": "officer",
    }
    assert new["stratum"] == "law" and new["chunk_id"] == "law:1#k33f8de93-00002"
    mix = by["auditM:R001"]
    assert (mix["buildable"], mix["unbuildable_reason"]) == (False, "self_judged"), (
        "생성 모델 = 원본 장부의 판정 모델(gpt-oss)"
    )
    assert {(lb["row_id"], lb["scheme"], lb["defect"]) for lb in labels} == {
        ("auditO:V001", "rp-v1", True),
        ("auditO:V001", "rp-v1", False),
        ("auditN:R001", "rp-v2", True),
        ("auditM:R001", "rp-v1b", True),
    }
    lb = next(x for x in labels if x["row_id"] == "auditN:R001" and x["reviewer"] == "A")
    assert (lb["raw_label"], lb["reasons"], lb["soft"]) == ("fail", ["fact_changed"], ["too_close"])
    assert head["counts"] == {
        "rows": 3,
        "buildable": 1,
        "unbuildable": {"no_origin": 1, "self_judged": 1},
    }
    ms = F.read_json(d / "measures.json")
    assert ms["rephrase.dev_audit.counts"]["judge_compare_rows"] == {"labelled": 2, "buildable": 1}
    # 개발 명령 postcheck(기존 산출 단독 재검사) · 소비자 경계 재검사
    from pmodel_rephrase import checks as CK  # noqa: PLC0415 — 시험 안에서만

    assert CK.postcheck(d, out=out) == []
    assert AU.dev_audit_boundary_problems(d) == []
    # 결정적 — 같은 입력이면 같은 열쇠(캐시)
    rc, st, _ = T.run("audit_import", {**p, "audit_pins": pins}, out, tmp_path / "r2")
    assert rc == 0 and st["cached"] == {"dev_audit": True}


def test_audit_import_negative_controls(setup, tmp_path):
    out, adir, p = setup
    _rc, st, _ = T.run("audit_import", p, out, tmp_path / "r0")
    pins = _pins(st)
    # 고정 파일 한 바이트 바꿈 → audit_source_changed
    f = adir / "auditN" / "labels_B.jsonl"
    f.write_text(f.read_text(encoding="utf-8").replace("fail", "fai1"), encoding="utf-8")
    rc, st, _ = T.run("audit_import", {**p, "audit_pins": pins}, out, tmp_path / "r1")
    assert (rc, st["error_type"]) == (2, "audit_source_changed")
    assert "auditN/labels_B.jsonl: 고정" in st["failures"][0]["message"]
    # 시트에 없는 id 의 라벨 → audit_join_failed
    f.write_text(
        f.read_text(encoding="utf-8")
        + json.dumps({"sheet": "auditN", "id": "R999", "verdict": "ok"})
        + "\n",
        encoding="utf-8",
    )
    _rc, st, _ = T.run("audit_import", p, out, tmp_path / "r2")
    rc, st, _ = T.run("audit_import", {**p, "audit_pins": _pins(st)}, out, tmp_path / "r3")
    assert (rc, st["error_type"]) == (2, "audit_join_failed")
    # 판 이름이 폴더와 다름 → devaudit.rounds_declared
    rc, st, _ = T.run("audit_import", {**p, "rounds": ["auditX"]}, out, tmp_path / "r4")
    assert rc == 2 and "devaudit.rounds_declared" in json.dumps(st["failures"], ensure_ascii=False)


def test_audits_forbidden_only_for_generate(tmp_path, setup):
    """GE81 — 감사 입력 금지 검사는 generate 에만. rejudge 는 audits 를 받아도 이 검사로 막히지 않는다."""
    out, _adir, _p = setup
    c, r, b = T.standard_inputs(out, 1)
    audit_ref = {
        "ref": "art://rephrase/rephrase-dev-audit@v1",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/rephrase/rephrase-dev-audit/x",
    }
    rc, _st, _ = T.run(
        "generate",
        T.params(c, r, b, audits=[audit_ref]),
        out,
        tmp_path / "g",
        extra=["--precheck-only"],
    )
    fl = (tmp_path / "g" / "precheck.json").read_text(encoding="utf-8")
    assert rc == 2 and "audit.forbidden_in_pilot" in fl
    rc, _st, _ = T.run(
        "rejudge",
        {
            "chunks": c,
            "registry": r,
            "blocklist": b,
            "base": audit_ref,
            "audits": [audit_ref],
            "judge_arm": {"mode": "current", "kind": "reference"},
            "model": T.model(),
        },
        out,
        tmp_path / "j",
        extra=["--precheck-only"],
    )
    pj = tmp_path / "j" / "precheck.json"
    assert rc != 0 and pj.is_file(), "rejudge 시작 전 검사는 다른 이유(입력 없음)로 멈춤"
    assert "audit.forbidden_in_pilot" not in pj.read_text(encoding="utf-8")


def test_new_pass_topup_sheet_row():
    """새 통과분 추가 라벨 꼴(audit16 — D2-0486 ③): source 는 원천 이름, 원문은 original · 층위 new_pass · 열쇠의 판정 항목 id."""
    from pmodel_rephrase import auditsheet as AS  # noqa: PLC0415

    row = AS.sheet_row(
        {"id": "P1", "source": "md", "original": "원문 글", "candidate": "후보 글"},
        {
            "id": "P1",
            "item_id": "sha256:cd",
            "arms": ["aligned"],
            "unit_id": "md:policecorpus/textbook/a.pdf#k33f8de93-00047",
        },
    )
    assert (row["text"], row["source_text"], row["source"]) == ("후보 글", "원문 글", "md")
    assert (row["layer"], row["item_id"]) == ("new_pass", "sha256:cd")
    assert AS.stratum(row["chunk_id"], row["source"]) == "textbook"
    old = AS.sheet_row(
        {"id": "C1", "style": "plain_language", "source": "원문", "candidate": "글"},
        {"c1_failed": "[]"},
    )
    assert old["source_text"] == "원문" and "item_id" not in old, "C1 탈락 꼴(audit8)은 그대로"
