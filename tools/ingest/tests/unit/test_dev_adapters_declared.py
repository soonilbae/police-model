# SPDX-License-Identifier: Apache-2.0
"""`[adapters]` 대조(D2-0071 ③) — tool.toml `[adapters]` 가 정본이고 params 의 세 상수는 그 사본이다(개발 시험, tool-builder).

정본이 바뀌면(어댑터 구현·예약·산출물 선택성) 사본을 같이 고치지 않은 판이 여기서 걸린다. 오류 메시지의 구현 목록도 코드 상수에서
만들어지는지(문구 안 셋째 사본 금지) 본다.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from pmodel_ingest import checks, params
from pmodel_ingest.errors import ERRORS

TOOL_TOML = Path(__file__).resolve().parents[2] / "tool.toml"


def _adapters() -> dict:
    return tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))["adapters"]


def test_implemented_adapters_match_declaration():
    assert tuple(_adapters()["implemented"]) == params.IMPLEMENTED_ADAPTERS


def test_adapter_enum_is_implemented_plus_reserved_in_order():
    ad = _adapters()
    assert tuple(ad["implemented"]) + tuple(ad["reserved"]) == params.ADAPTERS


def test_produces_text_and_qa_match_declaration():
    ad = _adapters()
    assert tuple(ad["produces_text"]) == params.PRODUCES_TEXT
    assert tuple(ad["produces_qa"]) == params.PRODUCES_QA


def test_produces_lists_only_name_known_adapters():
    ad = _adapters()
    known = set(ad["implemented"]) | set(ad["reserved"])
    assert set(ad["produces_text"]) <= known and set(ad["produces_qa"]) <= known


def test_recovery_text_names_no_adapter():
    """회복 문구(errors.py = tool.toml [errors] 사본)에 어댑터 이름을 나열하지 않는다 — 목록의 정본은 [adapters] 하나."""
    rec = str(ERRORS["adapter_not_implemented"]["recovery"])
    leaked = [a for a in params.ADAPTERS if a in rec]
    assert not leaked, f"회복 문구에 어댑터 이름 {leaked}"


def test_not_implemented_message_lists_code_constant(tmp_path, monkeypatch):
    """adapter_not_implemented 메시지의 구현 목록 = 코드 상수(params.IMPLEMENTED)에서 만든 것.
    예약 이름이 남아 있으면 그것으로, 모두 구현으로 옮겨 갔으면(판 14 이후) 구현 목록에서 한 이름을 뺀 합성으로 같은 경로를 본다."""
    reserved = _adapters()["reserved"]
    if reserved:
        adapter = reserved[0]
    else:
        adapter = "bench_items"
        monkeypatch.setitem(
            checks.IMPLEMENTED,
            "adapter",
            tuple(x for x in checks.IMPLEMENTED["adapter"] if x != adapter),
        )
    raw = {
        "source": "x",
        "adapter": adapter,
        "inputs": ["*.json"],
        "id_fields": [],
        "rights": {"store": "allow"},
    }
    _p, fail, _info = checks.precheck(
        raw,
        tmp_path,
        tmp_path / "out",
        create_output=False,
        source_review={"source": "x", "pending_human_decision": False, "basis": None},
    )
    msg = next(f.message for f in fail if f.error == "adapter_not_implemented")
    want = checks.IMPLEMENTED["adapter"] if not reserved else params.IMPLEMENTED_ADAPTERS
    assert msg.endswith("이 판의 구현: " + "·".join(str(x) for x in want)), msg
    assert adapter not in want


# ── 계약 판 6 파라미터 origin_model(precheck params.adapter_applicability) ──
def _qa_raw(**kw) -> dict:
    base = {
        "source": "aihub_mrc016",
        "adapter": "mrc016",
        "inputs": ["*.json"],
        "id_fields": [],
        "rights": {"store": "allow"},
        "qa_extract": "all",
        "origin_method": "human",
        "qa_id_fields": [{"subset": "all", "field": "question_id", "nullable": False}],
    }
    return {**base, **kw}


def _applicability(tmp_path, raw) -> list[str]:
    _p, fail, _i = checks.precheck(
        raw,
        tmp_path,
        tmp_path / "out",
        create_output=False,
        source_review={"source": raw["source"], "pending_human_decision": False, "basis": None},
    )
    return [f.message for f in fail if f.item == "params.adapter_applicability"]


def test_origin_model_required_iff_llm_permitted(tmp_path):
    assert any(
        "origin_model" in m
        for m in _applicability(tmp_path, _qa_raw(origin_method="llm_permitted"))
    )
    assert any(
        "origin_model" in m
        for m in _applicability(tmp_path, _qa_raw(origin_method="llm_permitted", origin_model="  "))
    )
    assert not _applicability(
        tmp_path, _qa_raw(origin_method="llm_permitted", origin_model="가상모델-1")
    )
    assert any(
        "origin_model" in m for m in _applicability(tmp_path, _qa_raw(origin_model="가상모델-1"))
    )
    assert not _applicability(tmp_path, _qa_raw())


# ── dialect (c): 표 바로 뒤 빈 줄 없이 붙은 줄(GFM 이 표 행으로 흡수) ──
def test_dialect_c_catches_line_glued_after_table():
    t = "| a | b |\n|---|---|\n| 1 | 2 |"
    assert any("흡수" in p for p in checks.dialect_problems(f"# 제목\n\n{t}\n붙은 문장"))
    assert not checks.dialect_problems(f"# 제목\n\n{t}\n\n떨어진 문장")
    assert not checks.dialect_problems(f"# 제목\n\n{t}\n## 다음 절")
    assert not checks.dialect_problems(
        f"- 항목\n\n  {t.replace(chr(10), chr(10) + '  ')}\n- 다음 항목"
    )
