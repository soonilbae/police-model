# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""경계 검사·표본·재사용(빠른 묶음): precheck 전수(§2.4.1 — 한 번에 모아 보고)·오류 이름(§2.5)·`--sample`/`--limit`(§5.1)·
같은 명령 두 번 = 재사용(output.by_key)·S-norows·input_is_sample. 입력은 작은 합성 raw_files(파일 몇 개)라 한 번에 1~2초.
"""

from __future__ import annotations

import math

import pdf2md_te_lib as L
import pytest


def _pre(*a, **kw):
    """시작 전 검사에서 멈출 실행 — 승인용 표본을 먼저 돌리지 않음(멈출 실행이라 승인이 필요 없고 빠른 묶음 시간을 아낌; 승인 없음은
    full_run_not_approved 를 더할 뿐 기대 오류 이름의 부분집합 판정은 그대로)."""
    return L.run_convert(*a, approve=False, **kw)


SMALL = ["two_column", "spacing_fail", "invisible_text", "strip", "scan_only"]


def _md_dirs(out):
    d = out / "pdf2md" / L.OUT_NAME
    return sorted(p for p in d.iterdir() if p.is_dir()) if d.is_dir() else []


def _stopped(run, *codes):
    assert run.rc == 2, f"precheck 실패는 끝 코드 2(§2.5):\n{run}"
    assert run.status and run.status["state"] == "failed", run
    got = set(run.codes())
    assert set(codes) <= got, f"오류 이름 {sorted(got)} ⊉ {codes}\n{run}"
    assert not _md_dirs(run.out), (
        "precheck 실패인데 산출물 디렉터리가 생김(manifest 없는 자리도 안 됨)"
    )


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    base = tmp_path_factory.mktemp("small")
    corpus, out, ref, ents = L.make_input(base, SMALL)
    return {"base": base, "corpus": corpus, "out": out, "ref": ref, "ents": ents}


def test_norows_message_says_route_assignment(tmp_path):
    """S-norows: route 가 모두 null(지금 ingest 산출물 꼴) → 끝 코드 2·no_rows_selected·문구에 「경로 배정」."""
    corpus, out, ref, _ = L.make_input(
        tmp_path, SMALL, rows_over={n: {"convert": None, "route": None} for n in SMALL}
    )
    run = _pre(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    _stopped(run, "no_rows_selected")
    assert "경로 배정" in run.text() + str(run.status), (
        "회복 문구가 원인(ingest 경로 배정 없음)을 말하지 않음"
    )


def test_route_format_violation(tmp_path):
    """inputs.route_format: 고른 행의 format 이 pdf·image 밖 → input_route_format(상류 계약 위반)."""
    corpus, out, ref, _ = L.make_input(tmp_path, SMALL, rows_over={"strip": {"fmt": "hwp"}})
    run = _pre(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    _stopped(run, "input_route_format")


def test_unrouted_rows_are_counted_not_converted(tmp_path):
    """고르는 행 = convert ∧ route = pdf2md — 그 밖 행은 세기만(ledger rows_not_routed), 레코드 없음."""
    over = {
        "scan_only": {"convert": None, "route": None},
        "strip": {"convert": True, "route": "hwp2md"},
    }
    corpus, out, ref, ents = L.make_input(tmp_path, SMALL, rows_over=over)
    run = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    assert run.rc == 0, run
    recs = L.records(run.art)
    assert set(recs) == {f"raw:{ents[n]['rel']}" for n in SMALL if n not in over}
    led = L.measures(run.art)["pdf2md.ledger"]
    assert led["rows_in"] == 5 and led["rows_not_routed"] == 2 and led["files_selected"] == 3, led


@pytest.mark.parametrize(
    ("over", "codes"),
    [
        ({"tier": "decide_after_pilot"}, ["tier_undecided"]),
        ({"tier": "basic"}, ["param_value_not_implemented"]),
        ({"engine": "mineru", "engine_version": None}, ["param_not_applicable"]),
        ({"engine_version": "4.0.11"}, ["param_not_applicable"]),  # fake ⇒ 판 없음
        ({"source": "synth"}, ["param_not_applicable"]),  # raw 와 파일럿 방식을 함께
        ({"bogus_key": 1}, ["param_invalid"]),
        ({"sample": {"files": 0}}, ["param_invalid"]),
        ({"respace": "sometimes"}, ["param_invalid"]),
    ],
)
def test_param_errors(small, tmp_path, over, codes):
    run = _pre(
        tmp_path, L.base_params(raw=small["ref"], **over), corpus=small["corpus"], out=small["out"]
    )
    _stopped(run, *codes)


def test_precheck_collects_all_problems_at_once(small, tmp_path):
    """D2-0048: 시작 전 검사는 전수 — 등급 미정과 엔진 적용 위반을 한 번에(첫 실패에서 멈추지 않음)."""
    run = _pre(
        tmp_path,
        L.base_params(raw=small["ref"], tier="decide_after_pilot", engine_version="4.0.11"),
        corpus=small["corpus"],
        out=small["out"],
    )
    _stopped(run, "tier_undecided", "param_not_applicable")


@pytest.mark.slow  # 빠른 묶음 시간 예산(+30초) 때문에 전체 명령으로
def test_rights_store_denied(tmp_path):
    rights = dict(L.RAW.RIGHTS_OK, store="deny")
    corpus, out, ref, _ = L.make_input(tmp_path, SMALL, rights=rights)
    run = _pre(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    _stopped(run, "rights_store_denied")


@pytest.mark.slow  # 빠른 묶음 시간 예산(+30초) 때문에 전체 명령으로
def test_missing_source_file_stops(tmp_path):
    """소비자 경계 검사(raw_files requires entry.files_exist_size_match): 원천 파일이 없으면 시작 전에 멈춤 — manifest 없음."""
    corpus, out, ref, ents = L.make_input(tmp_path, SMALL)
    (corpus / ents["strip"]["rel"]).unlink()
    run = _pre(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    assert run.rc == 2 and not _md_dirs(out), run
    assert set(run.codes()) & {"artifact_check_failed", "input_missing"}, run.codes()


def test_input_is_sample(tmp_path):
    """표본 raw_files 를 전체 실행의 입력으로 → input_is_sample. 같은 입력을 표본 실행으로는 받음(§2.4.1 inputs.not_sample)."""
    corpus, out, ref, _ = L.make_input(tmp_path, SMALL, sample={"files": 5})
    _stopped(
        _pre(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out, tag="full"),
        "input_is_sample",
    )
    ok = L.run_convert(
        tmp_path, L.base_params(raw=ref, sample={"files": 5}), corpus=corpus, out=out, tag="smp"
    )
    assert ok.rc == 0, ok


def test_same_command_twice_reuses(small, tmp_path):
    """output.by_key: 같은 명령 두 번 = 두 번째는 실행하지 않고 같은 산출물(cached = true), 새 판 없음."""
    p = L.base_params(raw=small["ref"])
    a = L.run_convert(tmp_path, p, corpus=small["corpus"], out=small["out"], tag="a")
    b = L.run_convert(tmp_path, p, corpus=small["corpus"], out=small["out"], tag="b")
    assert a.rc == 0 and b.rc == 0, (a, b)
    assert b.status["md"] == a.status["md"] and b.status["cached"]["md"] is True, b.status
    assert len(_md_dirs(small["out"])) == 1
    assert L.manifest(b.art)["content_id"] == L.manifest(a.art)["content_id"]


def test_sample_files_picks_sha256_path_order(small, tmp_path):
    """S-sample: --sample files:2 → NFC 상대경로 sha256 순 앞 2개, status.sample.json, measures sample·extrapolated_full 값, 장부 files_sampled_out = 3."""
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=small["ref"], sample={"files": 2}),
        corpus=small["corpus"],
        out=small["out"],
    )
    assert run.rc == 0, run
    assert (run.run_dir / "status.sample.json").is_file() and not (
        run.run_dir / "status.json"
    ).exists()
    rels = [e["rel"] for e in small["ents"].values()]
    want = {f"raw:{r}" for r in L.sha_path_order(rels)[:2]}
    assert set(L.records(run.art)) == want
    m = L.measures(run.art)
    assert m["pdf2md.sample"] is not None and m["pdf2md.extrapolated_full"] is not None, m[
        "pdf2md.sample"
    ]
    assert m["pdf2md.extrapolated_full"].get("basis") == "bytes_linear", m[
        "pdf2md.extrapolated_full"
    ]
    led = m["pdf2md.ledger"]
    assert led["files_sampled_out"] == 3 and led["files_limited_out"] == 0, led


@pytest.mark.slow  # 빠른 묶음 시간 예산(+30초) 때문에 전체 명령으로
def test_sample_fraction_ceil(small, tmp_path):
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=small["ref"], sample={"fraction": 0.5}),
        corpus=small["corpus"],
        out=small["out"],
    )
    assert run.rc == 0, run
    rels = [e["rel"] for e in small["ents"].values()]
    assert set(L.records(run.art)) == {
        f"raw:{r}" for r in L.sha_path_order(rels)[: math.ceil(0.5 * 5)]
    }


def test_limit_takes_id_order_inside_sample(small, tmp_path):
    """--limit 1: 고른(표본이면 표본 안의) 행을 id 순 앞 1개. 표본 3개 안의 가장 작은 id 하나."""
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=small["ref"], sample={"files": 3}, limit=1),
        corpus=small["corpus"],
        out=small["out"],
    )
    assert run.rc == 0, run
    rels = L.sha_path_order([e["rel"] for e in small["ents"].values()])[:3]
    assert list(L.records(run.art)) == [f"raw:{min(rels)}"]
    led = L.measures(run.art)["pdf2md.ledger"]
    assert led["files_sampled_out"] == 2 and led["files_limited_out"] == 2, led
    only = L.run_convert(
        tmp_path,
        L.base_params(raw=small["ref"], limit=1),
        corpus=small["corpus"],
        out=small["out"],
        tag="lim",
    )
    assert only.rc == 0 and list(L.records(only.art)) == [
        f"raw:{min(e['rel'] for e in small['ents'].values())}"
    ], only


@pytest.mark.slow  # 빠른 묶음 시간 예산(+30초) 때문에 전체 명령으로
def test_sample_artifact_cannot_feed_full_run_downstream(small, tmp_path):
    """표본 산출물 표시: resolved_config 본문 params 의 sample 이 null 이 아님 → spine is_sample_artifact 가 참(하류 입력 불가)."""
    import sys

    sys.path.insert(0, str(L.ROOT / "packages/pmodel-core/src"))
    from pmodel_core import manifest as M

    run = L.run_convert(
        tmp_path,
        L.base_params(raw=small["ref"], sample={"files": 1}),
        corpus=small["corpus"],
        out=small["out"],
    )
    assert run.rc == 0, run
    assert M.is_sample_artifact(M.read_manifest(run.art), run.art)
    assert not M.validate_manifest(M.read_manifest(run.art), run.art)
