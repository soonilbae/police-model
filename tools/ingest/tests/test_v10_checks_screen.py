# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문장, 제품 모듈 늦게 import, print 는 음성 대조 출력 증거
"""ingest 계약 판 10(ingest.md §15) 시험 ③ — 열 확인 범위(T18)·실행 끝 화면(T19) (test-engineer).

T18 §15.5 ⑤: square·nemotron_safety(·hf_sft_pairs jsonl)의 열 확인은 첫·끝 파일만이 아니라 **모든 파일** — 가운데 파일의 열을 깨뜨리면
    precheck inputs.schema_probe 가 input_schema_mismatch 로 잡는다(파일 3~8개라 비용이 작음).
T19 §15.4: 표본 실행 끝에 cli_ko.toml [screen.run] 의 sample_rows(행 단위)·sample_files(파일 단위) 문장 — 읽은 N·전체 M = measure 값 —
    등록만 원천 끝에 register_only 문장. ingest 단독 shim(`python -m pmodel_ingest register`) 몫만 여기서 시험한다.
    spine(`pmodel run`)의 같은 끝 화면은 spine 회차 몫(`--sample` 꼴 다섯·fraction 범위와 함께) — 여기서는 문안 정본(cli_ko.toml)의 칸 이름만 대조.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import v9_lib as V
import v10_lib as W

SQ, NM, DO, SE, FW2, AY = (
    "hf_square",
    "hf_nemotron_safety_ko",
    "hf_dolly15k",
    "hf_stack_edu",
    "hf_fineweb2_kor",
    "hf_aya",
)


def _clone(key: str, tmp: Path) -> Path:
    dst = tmp / "corpus"
    shutil.copytree(V.corpus(key)[0], dst)
    return dst


def _pre(key: str, corpus: Path, tmp: Path, **over):
    return V.precheck(V.MK.params(key, **over)["params"], corpus, tmp / "out")


def _brief(fail):
    return [(f.item, f.error, f.message[:100]) for f in fail]


# ═══════════════════ T18 — 모든 파일의 열 확인 ═══════════════════
def _break_json_array(path: Path, key: str) -> None:
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows[0].pop(key)
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def _break_jsonl_first_line(path: Path, key: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    assert f'"{key}"' in lines[0], (path, key)
    lines[0] = lines[0].replace(f'"{key}"', f'"{key}_x"', 1)
    path.write_text("".join(lines), encoding="utf-8")


# SQuARe 는 question_·response_ 두 묶음으로 열을 확인하므로 묶음마다 파일이 셋은 있어야 「가운데」가 생긴다 — 둘씩인 기본 fixture 에 한 개씩 더한다
SQ_EXTRA = {
    "question_test_annotations.json": "question_train_annotations.json",
    "response_valid_annotations.json": "response_train_annotations.json",
}
SQ_FILES = sorted([*V.MK.SQ_FILES, *SQ_EXTRA], key=V.nfc)  # 경로 오름차순
SQ_DIR = "safety/sq/with_raw_annotations"


def _sq_clone(tmp: Path) -> Path:
    c = _clone(SQ, tmp)
    for new, src in SQ_EXTRA.items():
        shutil.copy(c / SQ_DIR / src, c / SQ_DIR / new)
    return c


def _sq_middle(name: str) -> bool:
    """묶음(question_·response_) 안에서 가운데인가."""
    grp = sorted((n for n in SQ_FILES if n.split("_")[0] == name.split("_")[0]), key=V.nfc)
    return grp.index(name) not in (0, len(grp) - 1)


NM_FILES = sorted(V.MK.NM_FILES, key=V.nfc)


def _sq_key(name: str) -> str:
    return "question" if name.startswith("question_") else "response"


@pytest.mark.parametrize("name", SQ_FILES, ids=[f"{i}:{n}" for i, n in enumerate(SQ_FILES)])
def test_t18_square_schema_break_in_any_file_is_input_schema_mismatch(tmp_path, name):
    """6 파일(묶음마다 셋) 중 어느 것이든(묶음 안 가운데 포함) 배열 첫 원소의 열이 깨지면 잡는다. 짝 대조: 깨지지 않은 사본은 통과."""
    c = _sq_clone(tmp_path)
    assert not _pre(SQ, c, tmp_path), "짝 대조: 손대지 않은 사본이 이미 실패"
    _break_json_array(c / SQ_DIR / name, _sq_key(name))
    fail = _pre(SQ, c, tmp_path)
    hit = [f for f in fail if f.error == "input_schema_mismatch"]
    pos = "가운데" if _sq_middle(name) else "첫·끝"
    print(f"SQuARe 열 깨짐[{pos} {name}] →", _brief(hit[:1]))
    assert hit, f"{name}({pos}): input_schema_mismatch 가 없음 — {_brief(fail)}"
    assert {f.item for f in hit} == {"inputs.schema_probe"}, _brief(hit)


@pytest.mark.parametrize("name", NM_FILES, ids=[f"{i}:{n}" for i, n in enumerate(NM_FILES)])
def test_t18_nemotron_schema_break_in_any_file_is_input_schema_mismatch(tmp_path, name):
    c = _clone(NM, tmp_path)
    assert not _pre(NM, c, tmp_path), "짝 대조: 손대지 않은 사본이 이미 실패"
    _break_jsonl_first_line(c / "safety/nm/ko" / name, "prompt")
    fail = _pre(NM, c, tmp_path)
    hit = [f for f in fail if f.error == "input_schema_mismatch"]
    pos = "가운데" if 0 < NM_FILES.index(name) < len(NM_FILES) - 1 else "첫·끝"
    print(f"Nemotron 열 깨짐[{pos} {name}] →", _brief(hit[:1]))
    assert hit, f"{name}({pos}): input_schema_mismatch 가 없음 — {_brief(fail)}"
    assert {f.item for f in hit} == {"inputs.schema_probe"}, _brief(hit)


def test_t18_hf_sft_pairs_jsonl_middle_file_is_checked(tmp_path):
    """hf_sft_pairs 의 jsonl 모양(dolly 꼴)도 모든 파일 — 같은 내용 파일 셋을 두고 가운데 것만 깨뜨림."""
    c = _clone(DO, tmp_path)
    d = c / "instruct/dolly"
    src = d / "databricks-dolly-15k.jsonl"
    names = ["a_part.jsonl", "b_part.jsonl", "c_part.jsonl"]
    for n in names:
        shutil.copy(src, d / n)
    src.unlink()
    over = {"inputs": ["instruct/dolly/*_part.jsonl"]}
    assert not _pre(DO, c, tmp_path, **over), "짝 대조: 손대지 않은 셋이 이미 실패"
    _break_jsonl_first_line(d / names[1], "instruction")
    fail = _pre(DO, c, tmp_path, **over)
    hit = [f for f in fail if f.error == "input_schema_mismatch"]
    print("dolly 꼴 가운데 파일 열 깨짐 →", _brief(hit[:1]))
    assert hit, f"가운데 jsonl 의 열 깨짐을 못 잡음 — {_brief(fail)}"


def test_t18_break_message_names_the_broken_file(tmp_path):
    """오류 문장이 어느 파일인지 말해야 고칠 수 있다(경계 검사의 값) — 가운데 파일 이름이 메시지에 있다."""
    name = next(n for n in SQ_FILES if _sq_middle(n))
    c = _sq_clone(tmp_path)
    _break_json_array(c / SQ_DIR / name, _sq_key(name))
    msg = " ".join(f.message for f in _pre(SQ, c, tmp_path) if f.error == "input_schema_mismatch")
    assert name in msg or name.rsplit(".", 1)[0] in msg, msg[:300]


def test_t18_precheck_reports_two_broken_middle_files_at_once(tmp_path):
    """한 번에 모아 보고: 가운데 파일 둘이 각각 깨지면 둘 다 메시지에 있다(첫 실패에서 멈추지 않음)."""
    c = _sq_clone(tmp_path)
    mids = [n for n in SQ_FILES if _sq_middle(n)]
    assert len(mids) == 2
    for name in mids:
        _break_json_array(c / SQ_DIR / name, _sq_key(name))
    msg = " ".join(f.message for f in _pre(SQ, c, tmp_path) if f.error == "input_schema_mismatch")
    missing = [n for n in mids if n not in msg and n.rsplit(".", 1)[0] not in msg]
    assert not missing, f"가운데 파일 {missing} 가 보고에 없음: {msg[:300]}"


# ═══════════════════ T19 — 실행 끝 화면 ═══════════════════
def _out(r) -> str:
    return r.proc.stdout + r.proc.stderr


def test_t19_cli_ko_declares_the_three_sentences_with_the_declared_fields():
    run = W.cli_ko()["screen"]["run"]
    fields = lambda s: set(re.findall(r"\{(\w+)\}", s))  # noqa: E731
    assert fields(run["sample_rows"]) == {
        "shape",
        "read",
        "total",
        "files_sampled",
        "files_located",
        "status",
    }
    assert fields(run["sample_files"]) == {
        "shape",
        "files_sampled",
        "files_located",
        "read",
        "status",
    }
    assert fields(run["register_only"]) == set()
    assert run["register_only"].strip() == "등록만 — 문서·기록 0건(원본 목록에만 올림)"
    # 이름 규약: 위 칸의 값은 <도구>.sample measure 의 키에서(tool.toml 이 같은 키 이름을 선언)
    import tomllib

    tool = (W.G.TOOL / "tool.toml").read_text(encoding="utf-8")
    assert tomllib.loads(tool)  # 파싱 가능
    for k in ("files_sampled", "files_located", "records_read", "records_in_sampled_files"):
        assert k in tool, f"tool.toml ingest.sample 선언에 {k} 가 없음"


def test_t19_shim_row_sample_sentence_has_read_and_total_from_the_measures():
    """`--sample files:1,rows:2` → 「표본 실행(files:1,rows:2): 읽은 2 / 전체 4 행(고른 파일 1/2개) — 전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨) — …status.sample.json」."""
    shape = "files:1,rows:2"
    r = V.ok(W.run_cli("aya", extra=("--sample", shape)), "shim 행 표본")
    read, total, chosen = V.sample_rows(
        W.AYA_LANG_FILES, W.AYA_PREFIX, {"files": 1, "rows_per_file": 2}
    )
    exp = dict(shape=shape, read=len(read), total=total, files_sampled=len(chosen), files_located=2)
    assert (exp["read"], exp["total"]) == (2, 4)
    # 기대 숫자 = 독립 계산 = 산출물 measure(같은 값을 화면이 말해야 함)
    for k in ("raw", "text", "qa"):
        smp = V.measures(r, k)["ingest.sample"]
        assert (
            smp["records_read"],
            smp["records_in_sampled_files"],
            smp["files_sampled"],
            smp["files_located"],
        ) == (exp["read"], exp["total"], exp["files_sampled"], exp["files_located"]), (k, smp)
    tmpl = W.cli_ko()["screen"]["run"]["sample_rows"].strip()
    want = tmpl.split(" — {status}")[0].format(**exp)
    out = _out(r)
    print("shim 끝 화면 →", [ln for ln in out.splitlines() if "표본 실행" in ln][:1])
    assert want in out, f"표본 끝 문장이 없음. 기대: {want!r}\n실제 끝: {out[-600:]}"
    line = next(ln for ln in out.splitlines() if want in ln)
    assert (
        "전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨)" in line
        and "status.sample.json" in line
    ), line


def test_t19_shim_file_sample_uses_the_files_sentence():
    """행 단위가 아닌 표본(records_in_sampled_files = null)은 sample_files 문장 — 「파일 1/2개, 읽은 N 행」."""
    shape = "files:1"
    r = V.ok(W.run_cli("aya", extra=("--sample", shape)), "shim 파일 표본")
    read, _total, chosen = V.sample_rows(W.AYA_LANG_FILES, W.AYA_PREFIX, {"files": 1})
    exp = dict(shape=shape, read=len(read), files_sampled=len(chosen), files_located=2)
    tmpl = W.cli_ko()["screen"]["run"]["sample_files"].strip()
    want = tmpl.split(" — {status}")[0].format(**exp)
    out = _out(r)
    print("shim 파일 표본 끝 화면 →", [ln for ln in out.splitlines() if "표본 실행" in ln][:1])
    assert want in out, f"기대: {want!r}\n실제 끝: {out[-500:]}"
    row_total = re.compile(
        r"전체 \d+ 행"
    )  # 행 문장의 「읽은 N / 전체 M 행」 — 파일 표본 문장에는 없음(새 문구의 「전체 실행」과 다름)
    assert "읽은 " in want and not row_total.search(want)
    # 행 문장이 섞여 나오지 않음
    assert not row_total.search("".join(ln for ln in out.splitlines() if "표본 실행" in ln))


def test_t19_full_run_has_no_sample_sentence():
    r = V.ok(W.run_cli("aya"), "shim 전체 실행")
    assert "표본 실행(" not in _out(r), "전체 실행인데 표본 문장이 나옴"
    assert "등록만 — 문서·기록 0건" not in _out(r)


def test_t19_register_only_source_prints_the_register_only_sentence():
    """등록만 원천(stack-edu 꼴: register_only = true) 끝에 「등록만 — 문서·기록 0건(원본 목록에만 올림)」. 짝 대조: 일반 원천에는 없음."""
    r = V.ok(W.run_cli(SE), "shim 등록만")
    want = W.cli_ko()["screen"]["run"]["register_only"].strip()
    print("등록만 끝 화면 →", [ln for ln in _out(r).splitlines() if "등록만" in ln][:2])
    assert want in _out(r), f"등록만 문장이 없음: {_out(r)[-500:]}"
    for other in (W.run_cli(FW2), W.run_cli("aya")):
        V.ok(other)
        assert want not in _out(other), f"{other.key}: 등록만이 아닌데 등록만 문장이 나옴"


def test_t19_register_only_sentence_matches_artifacts_zero_documents():
    """문장이 거짓이 아님 — 등록만 원천의 text·qa 산출물에 문서가 정말 0 이다."""
    r = V.ok(W.run_cli(SE), "shim 등록만")
    assert V.docs(r) == [], "「문서 0건」인데 문서가 있음"


# ── 끝 화면의 <꼴> 은 친 글자가 아니라 정규형(files|fraction 먼저, rows 나중, 수는 값으로 — ingest.md §15.4·spine.md §5.4, D2-0253 ④) ──
# (친 글자, 정규형, 같은 뜻의 sample dict) — 정규형·dict 는 이 파일이 손으로 적은 기대값
CANON_CASES = [
    (
        "rows:7,files:1",
        "files:1,rows:7",
        {"files": 1, "rows_per_file": 7},
    ),  # 판 12 ⑥: files:2(전부)+rows:7(≥ 최대 4)은 실질 전체 표본이라 승인이 필요 — 일부 파일로
    ("fraction:0.10,rows:2", "fraction:0.1,rows:2", {"fraction": 0.1, "rows_per_file": 2}),
    ("rows:3,fraction:0.50", "fraction:0.5,rows:3", {"fraction": 0.5, "rows_per_file": 3}),
    ("fraction:0.50", "fraction:0.5", {"fraction": 0.5}),
]


def _shape_in(out: str) -> str:
    m = re.search(r"표본 실행\(([^)]*)\):", out)
    assert m, f"표본 끝 문장이 없음: {out[-400:]}"
    return m.group(1)


@pytest.mark.parametrize(("typed", "canon", "_d"), CANON_CASES, ids=[c[0] for c in CANON_CASES])
def test_t19_shim_shape_is_canonical_not_typed(typed, canon, _d):
    r = V.ok(W.run_cli("aya", extra=("--sample", typed)), f"shim {typed}")
    out = r.proc.stdout + r.proc.stderr
    shape = _shape_in(out)
    print(f"끝 화면 꼴 [{typed}] → {shape}")
    assert shape == canon, f"친 글자 {typed!r} → 기대 정규형 {canon!r}, 실제 {shape!r}"
    assert f"표본 실행({typed})" not in out, "친 글자 그대로 냄"
    # 나머지 문장은 measure 값으로 채워짐(문안은 cli_ko.toml)
    smp = V.measures(r, "raw")["ingest.sample"]
    run = W.cli_ko()["screen"]["run"]
    key = "sample_rows" if smp.get("records_in_sampled_files") is not None else "sample_files"
    want = (
        run[key]
        .strip()
        .split(" — {status}")[0]
        .format(
            shape=canon,
            read=smp["records_read"],
            total=smp.get("records_in_sampled_files"),
            files_sampled=smp["files_sampled"],
            files_located=smp["files_located"],
        )
    )
    assert want in out, f"기대 {want!r}\n실제 {out[-500:]}"


@pytest.mark.parametrize(("typed", "canon", "d"), CANON_CASES, ids=[c[0] for c in CANON_CASES])
def test_t19_shim_shape_equals_spine_runner_shape(typed, canon, d):
    """같은 sample dict 에서 spine runner 의 표기(`_sample_text`)와 shim 끝 화면의 표기가 한 글자도 다르지 않다(import 만 — spine 코드는 안 고침)."""
    from pmodel_core import runner

    spine = runner._sample_text(d)
    r = V.ok(W.run_cli("aya", extra=("--sample", typed)), f"shim {typed}")
    shim = _shape_in(r.proc.stdout + r.proc.stderr)
    print(f"spine {spine!r} / shim {shim!r}")
    assert spine == shim == canon, (spine, shim, canon)
