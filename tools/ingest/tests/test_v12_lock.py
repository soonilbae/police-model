# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 12 잠금 강화(ingest.md §17.3 ⑥⑦) 독립 시험(test-engineer) — T36.

⑥ 실질 전체 표본(고른 파일 = location 의 모든 파일 이고 행 상한이 없거나 고른 파일 각각의 최대 레코드 수 이상)은 전체 실행으로 보고 승인을 요구한다.
   승인 근거 ⓐ 강화: 승인 값이 가리킨 표본이 실질 전체 표본이면 근거가 아니다.
⑦ 승인 조건 ⓔ: 승인 값이 가리킨 표본 raw 와 같은 실행의 모든 단계 산출물(text·qa)이 완성돼 있어야 한다.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import ingest_golden_lib as G
import ingest_v3_lib as V3
import pytest
import v9_lib as V
import v10_lib as W
import v11_lib as X

DO = "hf_dolly15k"
AY = "hf_aya"


def _sample_of(d: Path):
    return (V3.read_resolved(d)[1].get("params") or {}).get("sample")


def _raw_with(out, key, sample):
    for d in X.artifact_dirs(out, key):
        if _sample_of(d) == sample:
            return d.name
    return None


def _refused(key, corp, sample):
    out = X.fresh("t36")
    r = X.go(key, corp, out, X.mkparams(key, sample=sample))
    errs = X.failure_errors(out, key)
    return r, errs, out


# DOLLY: 파일 1개, AYA(v10 합성): 파일 2개 × 4행
DOLLY_REFUSED = [
    {"fraction": 1},
    {"files": 5},
    {"fraction": 0.5},
    {"rows_per_file": 100},
    {"files": 1, "rows_per_file": 100},
]
AYA_REFUSED = [
    {"files": 2},
    {"files": 7},
    {"fraction": 1},
    {"rows_per_file": 4},
    {"rows_per_file": 5},
    {"files": 2, "rows_per_file": 9},
]
AYA_PASSING = [
    {"files": 1},
    {"files": 1, "rows_per_file": 100},
    {"fraction": 0.5},
    {"rows_per_file": 3},
    {"files": 2, "rows_per_file": 3},
    {"fraction": 1, "rows_per_file": 2},
]


@pytest.mark.parametrize("sample", DOLLY_REFUSED, ids=[str(s) for s in DOLLY_REFUSED])
def test_t36_dolly_effectively_full_samples_need_approval(sample):
    corp, _ = V.corpus(DO)
    r, errs, out = _refused(DO, corp, sample)
    print(sample, "→", r.returncode, errs)
    assert r.returncode == 2 and "full_run_not_approved" in errs, (r.stdout + r.stderr)[-600:]
    msg = next(f["message"] for f in X.failures(out, DO) if f["error"] == "full_run_not_approved")
    assert "전체" in msg and "--sample" in msg, msg
    assert G.find_artifacts(out) == {}


@pytest.mark.parametrize("sample", AYA_REFUSED, ids=[str(s) for s in AYA_REFUSED])
def test_t36_aya_effectively_full_samples_need_approval(sample):
    r, errs, _out = _refused(AY, W.corpus("aya"), sample)
    assert r.returncode == 2 and "full_run_not_approved" in errs, (
        sample,
        (r.stdout + r.stderr)[-500:],
    )


@pytest.mark.parametrize("sample", AYA_PASSING, ids=[str(s) for s in AYA_PASSING])
def test_t36_partial_samples_pass_without_approval(sample):
    r, errs, _out = _refused(AY, W.corpus("aya"), sample)
    assert r.returncode == 0 and not errs, (sample, (r.stdout + r.stderr)[-800:])


def test_t36_effectively_full_sample_runs_with_a_valid_approval_but_cannot_be_a_basis():
    corp = W.corpus("aya")
    out = X.fresh("t36_basis")
    rid = X.sample_run(AY, corp, out, sample={"files": 1})
    appr = X.approval_of(rid)
    # 실질 전체 표본(fraction:1)은 승인 값이 있으면 돈다(전체 실행과 같은 판정)
    r = X.go(AY, corp, out, X.mkparams(AY, sample={"fraction": 1}, approval=appr))
    assert r.returncode == 0, (r.stdout + r.stderr)[-800:]
    full_like = _raw_with(out, AY, {"fraction": 1})
    assert full_like and full_like != rid
    # 그 산출물의 id 로는 승인할 수 없다(ⓐ)
    r2 = X.go(AY, corp, out, X.mkparams(AY, approval=X.approval_of(full_like)))
    errs = X.failure_errors(out, AY)
    print("실질 전체 표본으로 승인 →", r2.returncode, errs)
    assert r2.returncode == 2 and "full_run_not_approved" in errs
    # 짝 대조: 진짜 부분 표본의 id 로는 통과
    assert X.go(AY, corp, out, X.mkparams(AY, approval=appr)).returncode == 0


def test_t36_approval_needs_every_stage_of_the_sample_to_be_complete():
    corp, _ = V.corpus(DO)
    out = X.fresh("t36_e")
    rid = X.sample_run(DO, corp, out)
    appr = X.approval_of(rid)
    qa = [d for d in X.artifact_dirs(out, DO, "qa")]
    text = [d for d in X.artifact_dirs(out, DO, "text")]
    assert qa and text
    # (1) qa 산출물을 지움(후검사 실패·미완 흉내 — 완성 산출물이 없는 상태)
    for d in qa:
        shutil.rmtree(d)
    r = X.go(DO, corp, out, X.mkparams(DO, approval=appr))
    errs = X.failure_errors(out, DO)
    msg = next(
        (f["message"] for f in X.failures(out, DO) if f["error"] == "full_run_not_approved"), ""
    )
    print("qa 없음 →", r.returncode, errs, msg[:140])
    assert r.returncode == 2 and "full_run_not_approved" in errs
    assert "qa" in msg, f"어느 단계가 없는지가 메시지에 없음: {msg}"
    # (2) 표본을 다시 돌려 끝까지 통과시키면 같은 승인이 선다(짝 대조) — manifest 가 돌아옴
    X.sample_run(DO, corp, out)
    assert X.go(DO, corp, out, X.mkparams(DO, approval=appr)).returncode == 0
    # (3) text 산출물을 지워도 거부
    out2 = X.fresh("t36_e2")
    rid2 = X.sample_run(DO, corp, out2)
    for d in X.artifact_dirs(out2, DO, "text"):
        shutil.rmtree(d)
    r2 = X.go(DO, corp, out2, X.mkparams(DO, approval=X.approval_of(rid2)))
    msg2 = next(
        (f["message"] for f in X.failures(out2, DO) if f["error"] == "full_run_not_approved"), ""
    )
    assert r2.returncode == 2 and "text" in msg2, (r2.returncode, msg2)


def test_t36_qa_only_adapter_needs_only_its_qa_stage():
    key = "hf_square"
    corp, _ = V.corpus(key)
    out = X.fresh("t36_sq")
    rid = X.sample_run(key, corp, out)
    assert not X.artifact_dirs(out, key, "text"), "square 는 text 를 내지 않음(전제)"
    assert X.go(key, corp, out, X.mkparams(key, approval=X.approval_of(rid))).returncode == 0
    out2 = X.fresh("t36_sq2")
    rid2 = X.sample_run(key, corp, out2)
    for d in X.artifact_dirs(out2, key, "qa"):
        shutil.rmtree(d)
    r = X.go(key, corp, out2, X.mkparams(key, approval=X.approval_of(rid2)))
    assert r.returncode == 2 and "full_run_not_approved" in X.failure_errors(out2, key)
