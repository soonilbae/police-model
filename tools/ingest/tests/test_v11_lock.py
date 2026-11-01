# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 11 잠금(ingest.md §16.2) 독립 시험(test-engineer) — T20 잠금 범위 · T21 승인 판정.

- 기대값: §16.2 문안에서 따로 — 판 9 어댑터 여섯(replay·oasst2·hf_sft_pairs·hf_sft_chat·square·nemotron_safety)을 표본 없이 돌리면
  승인 값(`D2-NNNN@<표본 raw id 12자>`)이 있어야 하고, 그 12자로 시작하는 **표본 실행** 완성 산출물이 같은 output_dir 에 있고 같은 원천·같은
  설정·같은 도구(계약 판·소스)여야 한다. 옛 어댑터는 영향 없음(값이 있으면 param_not_applicable).
- 실행: 합성 corpus(fixtures/v9_te/make_v9.py)에 `register --params`(정식 진입)를 소켓 차단 subprocess 로. 승인 시험은 run_qa 의 자동 승인을 끄고
  표본 → 승인 값 → 전체를 명시적으로 돌린다.
"""

from __future__ import annotations

import shutil

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v9_lib as V
import v11_lib as X

DOLLY = "hf_dolly15k"
LOCKED = list(X.LOCKED_SOURCES.items())  # (어댑터, 원천)
IDS = [a for a, _ in LOCKED]


def _refused(out, key) -> dict:
    st = X.status_of(out, key)
    assert st is not None, "status.json 이 없음"
    return st


# ═══════════════════ T20 — 잠금 범위 ═══════════════════
@pytest.mark.parametrize(("adapter", "key"), LOCKED, ids=IDS)
def test_t20_full_run_without_approval_is_refused_by_precheck(adapter, key):
    corp, _ = V.corpus(key)
    out = X.fresh(f"t20_{adapter}")
    r = X.go(key, corp, out, X.mkparams(key))
    print(f"[{adapter}] 승인 없이 전체 →", r.returncode, X.failure_errors(out, key))
    assert r.returncode == 2, f"끝 코드 2 여야 함: {r.returncode}\n{r.stdout[-800:]}"
    st = _refused(out, key)
    assert st["error_type"] == "precheck"
    hit = [f for f in st["failures"] if f["error"] == "full_run_not_approved"]
    assert hit, st["failures"]
    assert hit[0]["item"] == "params.full_run_approved"
    assert hit[0]["message"].strip(), "메시지에 이유가 비어 있음"
    assert G.find_artifacts(out) == {}, "거부했는데 산출물이 생김"


@pytest.mark.parametrize(("adapter", "key"), LOCKED, ids=IDS)
def test_t20_same_source_sample_run_passes_without_approval(adapter, key):
    corp, _ = V.corpus(key)
    out = X.fresh(f"t20s_{adapter}")
    r = X.go(key, corp, out, X.mkparams(key, sample=X.sample_for(key)))
    assert r.returncode == 0, f"{r.stdout[-1500:]}\n{r.stderr[-800:]}"
    assert X.failure_errors(out, key) == set()
    assert X.status_of(out, key, "status.sample.json")["state"] == "completed"
    assert L.sample_raw_id(out, key), "표본 raw 산출물이 없음"


def test_t20_null_approval_value_equals_missing_value():
    key = DOLLY
    corp, _ = V.corpus(key)
    out = X.fresh("t20_null")
    p = X.mkparams(key)
    p["params"]["full_run_approval"] = None
    r = X.go(key, corp, out, p)
    assert r.returncode == 2 and "full_run_not_approved" in X.failure_errors(out, key)


def test_t20_register_only_run_is_locked_too():
    """등록만 원천(stack-edu 꼴)도 replay 어댑터라 같이 잠김 — 원천 이름·성질을 코드에 두지 않음."""
    key = "hf_stack_edu"
    corp, _ = V.corpus(key)
    out = X.fresh("t20_ro")
    r = X.go(key, corp, out, X.mkparams(key))
    assert r.returncode == 2 and "full_run_not_approved" in X.failure_errors(out, key)


def test_t20_old_adapter_full_run_passes_and_value_is_not_applicable(tmp_path):
    """옛 어댑터(p115): 표본·승인 없이 전체 → 통과(잠금 영향 없음). 같은 어댑터에 승인 값 → param_not_applicable."""
    mk = L.te_module()
    corpus = mk.build(tmp_path / "corpus", "main")
    out = tmp_path / "out"
    r = L.run_qa("p115", corpus, out, approve=False)
    assert r.returncode == 0, f"옛 어댑터가 막힘: {r.stdout[-1200:]}\n{r.stderr[-600:]}"
    assert "full_run_not_approved" not in r.stdout + r.stderr
    p = mk.params("p115")
    p["params"]["full_run_approval"] = "D2-0254@0123456789ab"
    out2 = tmp_path / "out2"
    r2 = L.run_qa("p115", corpus, out2, params=p, approve=False)
    st = G.status_json(out2, p["params"]["source"]) or {}
    names = {f["error"] for f in st.get("failures", [])}
    print("옛 어댑터에 승인 값 →", r2.returncode, names)
    assert r2.returncode == 2 and "param_not_applicable" in names, st
    assert "full_run_not_approved" not in names


def test_t20_sample_run_of_locked_adapter_ignores_the_value_even_if_garbage():
    """표본 실행은 승인 값을 보지 않는다(없는 id 여도 통과) — 잠금은 「표본 없는 실행」만."""
    key = DOLLY
    corp, _ = V.corpus(key)
    out = X.fresh("t20_garbage")
    p = X.mkparams(key, sample=X.sample_for(key), approval="D2-0254@000000000000")
    r = X.go(key, corp, out, p)
    assert r.returncode == 0, f"{r.stdout[-1500:]}"


# ═══════════════════ T21 — 승인 판정 ═══════════════════
def _sampled(name: str, key: str = DOLLY, **over):
    corp, _ = V.corpus(key)
    out = X.fresh(name)
    rid = X.sample_run(key, corp, out, **over)
    return corp, out, rid


def test_t21_approval_with_the_samples_raw_id_passes_and_is_recorded_outside_identity():
    key = DOLLY
    corp, out, rid = _sampled("t21_ok")
    appr = X.approval_of(rid)
    r = X.go(key, corp, out, X.mkparams(key, approval=appr))
    assert r.returncode == 0, f"맞는 승인이 거부됨\n{r.stdout[-1800:]}\n{r.stderr[-800:]}"
    full = X.full_raw_id(out, key)
    assert full and full != rid, "전체 실행 raw 산출물이 표본과 구별되지 않음"
    # 기록: 정체(content_id) 밖 logs/run_context.json 에 승인 값이 남는다(params_ignored)
    rc_dir = next(d for d in X.artifact_dirs(out, key) if d.name == full)
    ctx = (rc_dir / "logs" / "run_context.json").read_text(encoding="utf-8")
    assert appr in ctx, "승인 값이 run_context 에 남지 않음"
    import ingest_v3_lib as V3

    body = V3.read_resolved(rc_dir)[1]
    assert appr not in str(body), "승인 값이 resolved_config(정체)에 들어감"


def test_t21_negative_wrong_approvals_are_each_refused_with_a_reason():
    key = DOLLY
    corp, out, rid = _sampled("t21_neg")
    # ① 없는 id
    p_missing = X.mkparams(key, approval="D2-0254@000000000000")
    # ② 다른 원천 표본의 id(같은 out 에 aya 표본)
    aya_corp, _ = V.corpus("hf_aya")
    aya_rid = X.sample_run("hf_aya", aya_corp, out)
    p_other = X.mkparams(key, approval=X.approval_of(aya_rid))
    # ③ languages_allowed 를 바꾼 뒤 — 같은 원천을 언어 목록을 달리해 표본 → 다른 설정의 표본 id 로 승인
    aya2 = X.fresh("t21_lang")
    aya_s = X.sample_run("hf_aya", aya_corp, aya2, languages_allowed=["kor"])
    cases = {
        "없는 id": (out, key, p_missing, V.corpus(key)[0]),
        "다른 원천 표본 id": (out, key, p_other, V.corpus(key)[0]),
    }
    msgs: dict[str, str] = {}
    for name, (o, k, p, c) in cases.items():
        r = X.go(k, c, o, p)
        errs = X.failure_errors(o, k)
        print(f"[{name}] →", r.returncode, errs)
        assert r.returncode == 2 and "full_run_not_approved" in errs, (name, r.stdout[-800:])
        msgs[name] = next(
            f["message"] for f in X.failures(o, k) if f["error"] == "full_run_not_approved"
        )
        assert X.full_raw_id(o, k) is None, f"{name}: 거부했는데 전체 산출물이 생김"
    # ③ 언어 목록을 바꾼 전체 실행
    r = X.go(
        "hf_aya",
        aya_corp,
        aya2,
        X.mkparams("hf_aya", approval=X.approval_of(aya_s), languages_allowed=["kor", "eng"]),
    )
    assert r.returncode == 2 and "full_run_not_approved" in X.failure_errors(aya2, "hf_aya"), (
        r.stdout[-800:]
    )
    m3 = next(
        f["message"] for f in X.failures(aya2, "hf_aya") if f["error"] == "full_run_not_approved"
    )
    assert "languages_allowed" in m3, f"무엇이 다른지가 메시지에 없음: {m3}"
    msgs["언어 목록이 다름"] = m3
    # 대조: 같은 설정으로는 통과
    r_ok = X.go(
        "hf_aya",
        aya_corp,
        aya2,
        X.mkparams("hf_aya", approval=X.approval_of(aya_s), languages_allowed=["kor"]),
    )
    assert r_ok.returncode == 0, r_ok.stdout[-1200:]
    # 이유 문장이 서로 다름(한 문장을 돌려쓰지 않음)
    assert len(set(msgs.values())) == len(msgs), msgs


def test_t21_negative_pointing_at_a_full_run_artifact_is_refused():
    key = DOLLY
    corp, out, rid = _sampled("t21_full")
    assert X.go(key, corp, out, X.mkparams(key, approval=X.approval_of(rid))).returncode == 0
    full = X.full_raw_id(out, key)
    r = X.go(key, corp, out, X.mkparams(key, approval=X.approval_of(full)))
    errs = X.failure_errors(out, key)
    print("전체 실행 산출물 id 로 승인 →", r.returncode, errs)
    assert r.returncode == 2 and "full_run_not_approved" in errs, r.stdout[-800:]


def test_t21_negative_sample_of_another_source_planted_under_this_source_is_refused():
    """다른 원천의 표본 산출물을 이 원천의 raw 디렉터리에 옮겨 놓아도(이름이 12자로 시작) 원천이 달라 거부."""
    key = DOLLY
    corp, out, _rid = _sampled("t21_plant")
    aya_corp, _ = V.corpus("hf_aya")
    aya_rid = X.sample_run("hf_aya", aya_corp, out)
    src = next(d for d in X.artifact_dirs(out, "hf_aya") if d.name == aya_rid)
    dst = out / "ingest" / "hf-dolly15k-raw" / aya_rid
    shutil.copytree(src, dst)
    r = X.go(key, corp, out, X.mkparams(key, approval=X.approval_of(aya_rid)))
    errs = X.failure_errors(out, key)
    print("다른 원천 표본을 옮겨 놓음 →", r.returncode, errs)
    assert r.returncode == 2 and "full_run_not_approved" in errs, r.stdout[-800:]


def test_t21_negative_sample_made_by_another_tool_source_is_refused(tmp_path):
    """도구 소스 digest 가 다른 표본(흉내): 소스 사본 끝에 주석 한 줄을 더한 도구로 표본 → 진짜 도구로 승인 → 거부(같은 contract_version 이어도)."""
    key = DOLLY
    corp, _ = V.corpus(key)
    out = X.fresh("t21_src")
    other = L.copy_src(tmp_path / "othersrc")
    reg = other / "pmodel_ingest" / "register.py"
    reg.write_text(
        reg.read_text(encoding="utf-8") + "\n# te: 소스 digest 만 다르게\n", encoding="utf-8"
    )
    rid = X.sample_run(key, corp, out, src=other)
    r = X.go(key, corp, out, X.mkparams(key, approval=X.approval_of(rid)))
    errs = X.failure_errors(out, key)
    print("다른 소스로 만든 표본으로 승인 →", r.returncode, errs)
    assert r.returncode == 2 and "full_run_not_approved" in errs, r.stdout[-800:]
    # 대조: 같은 소스(복사본)로 표본을 만들고 그 복사본으로 전체를 돌리면 통과 — 거부 이유가 「소스 digest」뿐임을 보임
    out2 = X.fresh("t21_src_ok")
    rid2 = X.sample_run(key, corp, out2, src=other)
    r2 = X.go(key, corp, out2, X.mkparams(key, approval=X.approval_of(rid2)), src=other)
    assert r2.returncode == 0, r2.stdout[-1000:]


@pytest.mark.parametrize(
    "bad",
    [
        "D2-54@0123456789ab",
        "d2-0254@0123456789ab",
        "D2-0254@0123456789a",
        "D2-0254@0123456789abc",
        "D2-0254@0123456789AB",
        "D2-0254 0123456789ab",
        "승인",
        "",
    ],
)
def test_t21_malformed_value_is_param_invalid(bad):
    key = DOLLY
    corp, _ = V.corpus(key)
    out = X.fresh("t21_bad")
    r = X.go(key, corp, out, X.mkparams(key, approval=bad))
    st = X.status_of(out, key) or {}
    names = V.error_names(st)
    print(f"꼴 틀림 {bad!r} →", r.returncode, names)
    assert r.returncode != 0
    assert "param_invalid" in names, (names, r.stdout[-600:])
    assert "full_run_not_approved" not in names, "꼴이 틀리면 승인 판정까지 가지 않는다"


def test_t21_two_runs_differing_only_in_approval_value_have_the_same_identity():
    """cache_ignore: 승인 값(결정 번호 포함)만 다른 두 전체 실행은 같은 산출물 id."""
    key = DOLLY
    ids = []
    for i, decision in enumerate(("D2-0254", "D2-0301")):
        corp, out, rid = _sampled(f"t21_id{i}")
        assert (
            X.go(key, corp, out, X.mkparams(key, approval=X.approval_of(rid, decision))).returncode
            == 0
        )
        ids.append((rid, X.full_raw_id(out, key)))
    assert ids[0][0] == ids[1][0], "같은 입력의 표본 id 가 다름(결정성)"
    assert ids[0][1] == ids[1][1] and ids[0][1], f"승인 값이 정체에 들어감: {ids}"


def test_t21_second_identical_command_after_approval_is_resumed_not_rerun():
    """승인 뒤 같은 명령 두 번 = 재개(둘째는 실행 없음) — 잠금이 캐시 재사용을 막지 않는다."""
    key = DOLLY
    corp, out, rid = _sampled("t21_resume")
    p = X.mkparams(key, approval=X.approval_of(rid))
    assert X.go(key, corp, out, p).returncode == 0
    r2 = X.go(key, corp, out, p)
    assert r2.returncode == 0 and "재사용 3/3" in r2.stdout, r2.stdout[-1000:]
