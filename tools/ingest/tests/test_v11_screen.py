# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 11 끝 화면 두 줄(ingest.md §16.5) 독립 시험(test-engineer) — T29.

- `language_register_only`: `ingest.records_language_register_only` 가 null 이 아닌 run(표본·전체 모두)의 끝에 n = 그 measure 값(qa 산출물, 없으면 text).
- `sample_estimate`: 표본 실행 끝에 상태 파일(status.sample.json)의 run_estimate·timings.outside_stage_seconds 값(정수, 천 단위 구분 없음). 전체 실행에는 없음.
- 사본(cli.SCREEN_RUN) ↔ cli_ko.toml `[screen.run]` 글자 대조. 문안은 cli_ko.toml 에서 서식을 만들어 stdout 에 들어 있는지 본다(기대 문장을 이 파일에 옮겨 적지 않음).
"""

from __future__ import annotations

import re
from pathlib import Path

import v9_lib as V
import v10_lib as W

ALLOWED = W.ALLOWED_AYA  # ["kor", "eng"] — 합성 Aya 12행 중 목록 밖(deu·fra·None) 3행


def _out(r) -> str:
    return r.proc.stdout + r.proc.stderr


def _run_tmpl() -> dict:
    return W.cli_ko()["screen"]["run"]


def _fields(s: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", s))


# ── 문안 선언 ──
def test_t29_cli_ko_declares_the_two_new_sentences_with_declared_fields():
    run = _run_tmpl()
    assert _fields(run["language_register_only"]) == {"n"}
    assert _fields(run["sample_estimate"]) == {"wall", "fixed"}, (
        "판 12: 메모리 문구(peak_mb)가 사라짐"
    )
    assert "MB" not in run["sample_estimate"] and "메모리" not in run["sample_estimate"], (
        "판 12: 예상 줄에 메모리가 없다(시간만)"
    )
    assert "후검사 포함" in run["sample_estimate"]


def test_t29_product_copy_equals_cli_ko_toml_letter_for_letter():
    from pmodel_ingest import cli

    run = _run_tmpl()
    for key, text in cli.SCREEN_RUN.items():
        assert key in run, f"cli_ko.toml [screen.run] 에 {key} 가 없음"
        assert text == run[key].rstrip("\n"), (
            f"{key}: 사본과 cli_ko.toml 이 글자 그대로 같지 않음\n사본: {text!r}\ntoml: {run[key]!r}"
        )
    for key in ("language_register_only", "sample_estimate"):
        assert key in cli.SCREEN_RUN, f"제품 사본에 {key} 가 없음"


# ── 언어 거름 줄 ──
def _lang_line(n: int) -> str:
    return _run_tmpl()["language_register_only"].strip().format(n=n)


def test_t29_language_line_in_a_full_run_equals_the_measure():
    r = V.ok(
        W.run_cli("aya", over={"languages_allowed": ALLOWED}, tag="t29_full"),
        "Aya 전체 + 언어 목록",
    )
    n = V.measures(r, "qa")["ingest.records_language_register_only"]
    assert n == 3, f"합성 Aya 에서 목록 밖은 deu·fra·None 3행: {n}"
    want = _lang_line(n)
    print("끝 화면 →", [ln for ln in _out(r).splitlines() if "언어 거름" in ln])
    assert want in _out(r), f"기대 {want!r}\n실제 끝: {_out(r)[-700:]}"
    assert _out(r).count(want) == 1, "같은 줄이 두 번 나옴"


def test_t29_language_line_in_a_sample_run_equals_the_measure_of_the_sample():
    r = V.ok(
        W.run_cli(
            "aya",
            over={"languages_allowed": ALLOWED},
            extra=("--sample", "files:1,rows:4"),
            tag="t29_s",
        ),
        "Aya 표본 + 언어 목록",
    )
    n = V.measures(r, "qa")["ingest.records_language_register_only"]
    assert n is not None
    assert _lang_line(n) in _out(r), f"기대 {_lang_line(n)!r}\n{_out(r)[-700:]}"


def test_t29_no_language_line_when_languages_allowed_is_null():
    r = V.ok(W.run_cli("aya", tag="t29_nolist"), "Aya 전체, 목록 없음")
    assert V.measures(r, "qa")["ingest.records_language_register_only"] is None
    assert "언어 거름" not in _out(r), "측정이 null 인데 줄이 나옴"


def test_t29_language_line_follows_the_list_not_a_constant():
    """목록을 넓히면(deu·fra 포함) 목록 밖은 값 없음 행 하나뿐 — 줄의 n 이 그만큼(1)으로 바뀐다."""
    r = V.ok(
        W.run_cli("aya", over={"languages_allowed": ["kor", "eng", "deu", "fra"]}, tag="t29_wide"),
        "Aya, 언어 넷 허용",
    )
    n = V.measures(r, "qa")["ingest.records_language_register_only"]
    assert n == 1, n
    assert _lang_line(1) in _out(r) and _lang_line(3) not in _out(r)


# ── 전체 실행 예상 줄 ──
def _estimate_candidates(r) -> set[str]:
    st = V.status(r, "status.sample.json")
    ex, fixed = st["run_estimate"], st["timings"]["outside_stage_seconds"]
    assert set(ex) == {"wall_seconds", "reliable"}, ex  # 판 15: reliable 칸
    tmpl = _run_tmpl()["sample_estimate"].strip()

    def ints(x: float) -> set[int]:
        return {int(x), int(x + 0.5)}

    return {tmpl.format(wall=w, fixed=f) for w in ints(ex["wall_seconds"]) for f in ints(fixed)}


def test_t29_sample_run_prints_the_estimate_line_from_the_status_file():
    r = V.ok(W.run_cli("aya", extra=("--sample", "files:1,rows:2"), tag="t29_est"), "Aya 표본")
    cands = _estimate_candidates(r)
    out = _out(r)
    line = next((ln for ln in out.splitlines() if "전체 실행 예상" in ln), None)
    print("예상 줄 →", line)
    assert line is not None, f"표본 끝에 예상 줄이 없음\n{out[-700:]}"
    assert line.strip() in cands, f"상태 파일 값과 다름\n실제 {line!r}\n후보 {sorted(cands)[:3]}"
    # 숫자는 정수(소수점·천 단위 구분 없음)
    nums = re.findall(r"\d[\d,.]*", line)
    assert all(re.fullmatch(r"\d+", x) for x in nums), nums


def test_t29_full_run_has_no_estimate_line():
    r = V.ok(W.run_cli("aya", tag="t29_est_full"), "Aya 전체")
    assert "전체 실행 예상" not in _out(r)


# ── 상수 대조: 합성 실행은 시간이 0 초 안팎이라 숫자가 구분되지 않는다 — 손으로 준 상태 파일 값으로 서식을 고정 ──
def _lines(sample, status_doc, **kw):
    from types import SimpleNamespace

    from pmodel_ingest import cli

    params = SimpleNamespace(sample=sample, register_only=False)
    return cli.end_screen_lines(
        params, None, Path("/x/status.sample.json"), None, status_doc=status_doc, **kw
    )


def test_t29_const_estimate_line_numbers_come_from_the_status_file_as_integers():
    doc = {"run_estimate": {"wall_seconds": 1234.6}, "timings": {"outside_stage_seconds": 7.4}}
    lines = _lines({"files": 1}, doc)
    est = [ln for ln in lines if "전체 실행 예상" in ln]
    assert est == [_run_tmpl()["sample_estimate"].format(wall=1235, fixed=7)], est
    assert "1,235" not in est[0], "천 단위 구분 없음"


def test_t29_const_no_estimate_line_for_a_full_run_or_without_status_values():
    doc = {"run_estimate": {"wall_seconds": 10.0}, "timings": {"outside_stage_seconds": 1.0}}
    assert not [ln for ln in _lines(None, doc) if "전체 실행 예상" in ln], (
        "전체 실행(sample 없음)에는 예상 줄이 없다"
    )
    assert not [
        ln
        for ln in _lines({"files": 1}, {"timings": {"outside_stage_seconds": 1.0}})
        if "전체 실행 예상" in ln
    ]
    assert not [ln for ln in _lines({"files": 1}, None) if "전체 실행 예상" in ln]


def test_t29_const_language_line_prefers_qa_over_text_and_zero_is_not_null(tmp_path):
    import json

    qa, text = tmp_path / "qa", tmp_path / "text"
    qa.mkdir()
    text.mkdir()
    (qa / "measures.json").write_text(
        json.dumps({"ingest.records_language_register_only": 0}), encoding="utf-8"
    )
    (text / "measures.json").write_text(
        json.dumps({"ingest.records_language_register_only": 5}), encoding="utf-8"
    )
    got = [ln.strip() for ln in _lines(None, None, qa_dir=qa, text_dir=text) if "언어 거름" in ln]
    assert got == [_lang_line(0)], (
        f"qa 값(0)이 아니라 text 값이 나오거나 0 을 null 처럼 생략함: {got}"
    )
    (qa / "measures.json").write_text(
        json.dumps({"ingest.records_language_register_only": None}), encoding="utf-8"
    )
    got2 = [ln for ln in _lines(None, None, qa_dir=qa, text_dir=text) if "언어 거름" in ln]
    print("qa null →", got2)
    (text / "measures.json").write_text(
        json.dumps({"ingest.records_language_register_only": None}), encoding="utf-8"
    )
    assert not [ln for ln in _lines(None, None, qa_dir=qa, text_dir=text) if "언어 거름" in ln], (
        "둘 다 null 인데 줄이 나옴"
    )
