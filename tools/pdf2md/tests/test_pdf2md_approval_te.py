# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""전체 실행 승인(계약 판 1.4 D2-0185 ② — precheck params.full_run_approved, 오류 full_run_not_approved)과 입력 방식(params.input_mode).

전체 실행(표본 아님)은 `full_run_approval = D2-NNNN@<파일럿 표본 산출물 id 12자>` 가 있고 그 표본이 pdf2md 표본 산출물이며 같은 원천·등급·
contract_version·소스 digest·엔진 정체일 때만 돈다. 승인 값은 cache_ignore — 산출물 정체(derivation_key·content_id)에 들지 않는다.
결정 번호는 시험용 자리표시 `D2-9999`.
"""

from __future__ import annotations

import shutil

import pdf2md_te_lib as L
import pytest

SET = ["two_column", "invisible_text"]


def _pilot(base, ref, corpus, out, *, tag="pilot", extra_env=None, **over):
    r = L.run_convert(
        base,
        L.base_params(**{"raw": ref, "sample": {"files": 1}, **over}),
        corpus=corpus,
        out=out,
        tag=tag,
        extra_env=extra_env,
        approve=False,
        out_name=f"{L.OUT_NAME}-pilot",
    )
    assert r.rc == 0 and r.art is not None, r
    return r


def _full(base, ref, corpus, out, approval, *, tag="full", out_name=L.OUT_NAME, **over):
    p = L.base_params(raw=ref, **over)
    if approval is not None:
        p["full_run_approval"] = approval
    return L.run_convert(base, p, corpus=corpus, out=out, tag=tag, approve=False, out_name=out_name)


def _rejected(run):
    assert run.rc == 2 and "full_run_not_approved" in run.codes(), run
    assert run.art is None


@pytest.fixture
def inp(tmp_path):
    corpus, out, ref, ents = L.make_input(tmp_path, SET)
    return tmp_path, ref, corpus, out


def test_full_run_without_approval_rejected(inp):
    base, ref, corpus, out = inp
    _rejected(_full(base, ref, corpus, out, None))


@pytest.mark.slow  # 실행 넷 — 빠른 묶음 예산
def test_full_run_with_matching_pilot_passes_and_approval_not_in_identity(inp):
    """맞는 표본으로 승인 → 통과. 다른 표본 id 로 승인해도 같은 derivation_key·content_id(승인 값은 정체 밖)이고 두 번째는 재사용."""
    base, ref, corpus, out = inp
    p1 = _pilot(base, ref, corpus, out, tag="p1")
    a = _full(base, ref, corpus, out, f"{L.TEST_DECISION}@{p1.art.name}", tag="a")
    assert a.rc == 0, a
    p2 = _pilot(
        base, ref, corpus, out, tag="p2", sample=None, limit=1
    )  # 다른 표본(limit) — 다른 id
    assert p2.art.name != p1.art.name
    out2 = base / "out2"
    shutil.copytree(out, out2, ignore=shutil.ignore_patterns(L.OUT_NAME))
    b = _full(base, ref, corpus, out2, f"D2-9998@{p2.art.name}", tag="b")
    assert b.rc == 0, b
    ma, mb = L.manifest(a.art), L.manifest(b.art)
    assert ma["derivation_key"] == mb["derivation_key"] and ma["content_id"] == mb["content_id"], (
        "승인 값이 산출물 정체에 들어감"
    )
    import sys

    sys.path.insert(0, str(L.ROOT / "packages/pmodel-core/src"))
    from pmodel_core import manifest as M

    body = M.read_resolved_config(a.art / "resolved_config.yaml")["body"]
    assert (
        "full_run_approval" not in body["params"]
        and "full_run_approval" in body["params_hash_excludes"]
    ), body["params_hash_excludes"]


@pytest.mark.slow
def test_approval_pointing_to_non_sample_artifact_rejected(inp):
    base, ref, corpus, out = inp
    p1 = _pilot(base, ref, corpus, out)
    ok = _full(base, ref, corpus, out, f"{L.TEST_DECISION}@{p1.art.name}", tag="ok")
    assert ok.rc == 0, ok
    out2 = base / "out2"
    shutil.copytree(out, out2, ignore=shutil.ignore_patterns(f"{L.OUT_NAME}-pilot"))
    _rejected(
        _full(
            base,
            ref,
            corpus,
            out2,
            f"{L.TEST_DECISION}@{ok.art.name}",
            tag="bad",
            out_name="other-md",
        )
    )


@pytest.mark.slow
def test_approval_missing_artifact_rejected(inp):
    base, ref, corpus, out = inp
    _rejected(_full(base, ref, corpus, out, f"{L.TEST_DECISION}@0123456789ab"))


@pytest.mark.slow
def test_approval_other_tier_rejected(inp):
    base, ref, corpus, out = inp
    p = _pilot(base, ref, corpus, out, tier="standard")
    _rejected(_full(base, ref, corpus, out, f"{L.TEST_DECISION}@{p.art.name}"))


@pytest.mark.slow
def test_approval_other_engine_identity_rejected(inp):
    """엔진 정체가 다른 표본(4.0.11 사전 파일럿으로 4.0.12 전체를 여는 꼴 — fake 에서는 손잡이가 판 문자열을 바꿈)으로는 거부."""
    base, ref, corpus, out = inp
    p = _pilot(base, ref, corpus, out, extra_env={"PMODEL_PDF2MD_FAKE_DEADLINE_S": "5"})
    assert "deadline" in L.manifest(p.art)["producer"]["engine_versions"]["fake"]
    _rejected(_full(base, ref, corpus, out, f"{L.TEST_DECISION}@{p.art.name}"))


@pytest.mark.slow
def test_approval_other_source_rejected(tmp_path):
    corpus, out, ref, _ = L.make_input(tmp_path / "a", SET)
    corpus_b, out_b, ref_b, _ = L.make_input(
        tmp_path / "b", SET, source="synth2", raw_name="synth2-raw"
    )
    shutil.copytree(out_b / "ingest", out / "ingest", dirs_exist_ok=True)
    p = _pilot(tmp_path / "b", ref_b, corpus_b, out)
    _rejected(_full(tmp_path / "a", ref, corpus, out, f"{L.TEST_DECISION}@{p.art.name}"))


@pytest.mark.slow
def test_approval_bad_pattern_is_param_invalid(inp):
    base, ref, corpus, out = inp
    run = _full(base, ref, corpus, out, "approved")
    assert run.rc == 2 and set(run.codes()) & {"param_invalid", "full_run_not_approved"}, run


# ── S1: 승인 값은 쉼표로 이은 여러 항목(원천마다 파일럿 표본 산출물이 다름) — 하나라도 맞으면 통과 ─────────────────────────────


def test_approval_value_accepts_comma_separated_items():
    """full_run_approval 패턴: 한 항목 · 쉼표(뒤 공백 허용)로 이은 여러 항목은 통과, 항목 꼴이 틀린 것이 하나라도 있으면 param_invalid 꼴."""
    from pmodel_pdf2md import checks as C
    from pmodel_pdf2md.params import ConvertParams

    ok = "D2-0001@0123456789ab"
    for v in (ok, f"{ok},D2-0002@abcdef012345", f"{ok}, D2-0002@abcdef012345,D2-0003@fedcba987654"):
        assert ConvertParams(**L.base_params(full_run_approval=v)).full_run_approval == v
    for v in (
        "",
        ",",
        f"{ok},",
        f",{ok}",
        f"{ok};D2-0002@abcdef012345",
        f"{ok},D2-0002@xyz",
        "D2-1@0123456789ab",
    ):
        with pytest.raises(Exception):  # noqa: B017, PT011 — pydantic ValidationError
            ConvertParams(**L.base_params(full_run_approval=v))
    assert C.approval_items(f"{ok}, D2-0002@abcdef012345,{ok}") == [ok, "D2-0002@abcdef012345"]


@pytest.mark.slow
def test_approval_multi_item_passes_if_any_item_matches(inp):
    """S1: 이 실행과 맞는 표본이 항목 중 하나(앞·뒤 어디든)면 통과, 맞지 않는 항목(없는 산출물·다른 등급 표본)이 섞여 있어도 됨."""
    base, ref, corpus, out = inp
    good = _pilot(base, ref, corpus, out, tag="good")
    other = _pilot(base, ref, corpus, out, tag="other", tier="standard")
    ghost = f"D2-9997@{'0123456789ab'}"
    g, o = f"{L.TEST_DECISION}@{good.art.name}", f"D2-9998@{other.art.name}"
    for tag, val in (("first", f"{g},{o}"), ("last", f"{ghost}, {o}, {g}")):
        out_k = base / f"out_{tag}"
        shutil.copytree(out, out_k, ignore=shutil.ignore_patterns(L.OUT_NAME))
        run = _full(base, ref, corpus, out_k, val, tag=tag)
        assert run.rc == 0, (tag, run)


@pytest.mark.slow
def test_approval_multi_item_all_wrong_rejected_and_each_item_reported(inp):
    """S1: 항목이 모두 맞지 않으면 거부(full_run_not_approved), 항목마다 무엇이 다른지 메시지에 모두 적힘."""
    base, ref, corpus, out = inp
    other = _pilot(base, ref, corpus, out, tag="other", tier="standard")
    ghost = "D2-9997@0123456789ab"
    bad = f"D2-9998@{other.art.name}"
    run = _full(base, ref, corpus, out, f"{ghost},{bad}")
    _rejected(run)
    text = run.proc.stderr + json_dump(run.status)
    assert ghost in text and bad in text, text[-1500:]


def json_dump(x) -> str:
    import json

    return json.dumps(x, ensure_ascii=False)


def test_normal_mode_without_raw_not_applicable(inp):
    """판 1.4: 보통 단계(파일럿 입력 없음)에서 raw 가 없으면 param_not_applicable(입력 방식이 하나도 아님)."""
    base, ref, corpus, out = inp
    run = L.run_convert(
        base, L.base_params(sample={"files": 1}), corpus=corpus, out=out, approve=False
    )
    assert run.rc == 2 and "param_not_applicable" in run.codes(), run


# ── S-approval-cap(판 1.6 D2-0190 ②): 승인 없는 표본은 고른 파일 수 ≤ sample_cap(그 원천의 파일럿 수)일 때만 ─────────────────

CAP_SET = ["two_column", "invisible_text", "strip", "scan_only"]


@pytest.fixture
def cap_inp(tmp_path):
    corpus, out, ref, _ = L.make_input(tmp_path, CAP_SET)
    return tmp_path, ref, corpus, out


def _cap_run(cap_inp, tag, **over):
    base, ref, corpus, out = cap_inp
    return L.run_convert(
        base,
        L.base_params(**{"raw": ref, "sample_cap": 2, **over}),
        corpus=corpus,
        out=out,
        tag=tag,
        approve=False,
    )


def test_approval_cap_within_passes(cap_inp):
    run = _cap_run(cap_inp, "ok", sample={"files": 2})
    assert run.rc == 0, run


@pytest.mark.parametrize(
    "over",
    [
        pytest.param({"sample": {"files": 3}}, id="files-cap+1"),
        pytest.param({"sample": {"fraction": 1}}, id="fraction-1", marks=pytest.mark.slow),
        pytest.param({"limit": 3}, id="big-limit", marks=pytest.mark.slow),
        pytest.param(
            {"sample": {"files": 1}, "sample_cap": None}, id="cap-null", marks=pytest.mark.slow
        ),
    ],
)
def test_approval_cap_exceeded_rejected(cap_inp, over):
    """파일럿 수 + 1 · fraction:1 · 큰 --limit · sample_cap null(그 원천 파일럿 수 미정) → 승인 없이는 full_run_not_approved."""
    run = _cap_run(cap_inp, "x", **over)
    _rejected(run)


@pytest.mark.slow
def test_approval_cap_exceeded_but_approved_passes(cap_inp):
    """상한을 넘는 표본이라도 맞는 승인이 있으면 돎(승인은 cap 과 독립)."""
    base, ref, corpus, out = cap_inp
    p = _cap_run(cap_inp, "pilot", sample={"files": 2})
    assert p.rc == 0, p
    run = _cap_run(
        cap_inp, "big", sample={"files": 4}, full_run_approval=f"{L.TEST_DECISION}@{p.art.name}"
    )
    assert run.rc == 0, run
