# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, S101, PLR2004 — 모듈 한 글자 별칭(변수 L·D·Q·CT 포함), assert, 시험 수치
"""respgen 최소 자기 시험(구현 회차 R1) — 가짜 엔진 종단·음성 대조·결정성·샤드 단위 재개·규칙 단위.

계약 시험·골든·넓은 음성 대조는 test-engineer 몫(docs/tools/respgen.md §13 R1). 여기는 구현자가 「도는지」와 「잡히는지」만 본다.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import respgen_fx as X
from pmodel_respgen import _frame as F
from pmodel_respgen import checks as C
from pmodel_respgen import consts as K
from pmodel_respgen import inputs as I
from pmodel_respgen import rewrite as R
from pmodel_respgen import toolspec
from pmodel_respgen._vendor import manifest as M

FAULT_ENV = {"PMODEL_RESPGEN_FAKE_FAULT": json.dumps(X.FAULTS)}
ROOT = Path(__file__).resolve().parents[3]


def _rows(d: Path, sub: str = "records") -> list[dict]:
    return list(F.iter_shards(d / sub))


def _done(tmp: Path, name: str = "a", **kw) -> tuple[Path, dict, Path, Path]:
    out = tmp / name / "out"
    p = X.world(
        out,
        **{k: v for k, v in kw.items() if k in ("records", "shards", "ckpt", "bundle", "evidence")},
    )
    p.update({k: v for k, v in kw.items() if k in ("limit", "batch", "seed")})
    code, st, log = X.run(p, out, tmp / name / "run", env=kw.get("env", FAULT_ENV))
    assert code == 0, log
    return out, st, out / st["rewritten"], out / st["report"]


# ── 종단(가짜 엔진) ───────────────────────────────────────────────────────────


def test_end_to_end_dispositions(tmp_path: Path) -> None:
    out, st, rec, rep = _done(tmp_path)
    doc = json.loads((rep / "report.json").read_text())
    c = doc["counts"]
    n = len(X.base_records())
    assert c["in"] == n and c["passed_through"] == 2
    assert c["in"] == c["rewritten"] + c["passed_through"] + sum(c["dropped"].values())
    drops = {
        json.loads(ln)["id"]: json.loads(ln)["reason"]
        for _, ln in F.read_lines(rep / "dropped.jsonl.zst")
    }
    for (
        rid,
        mode,
    ) in X.FAULTS.items():  # 음성 대조: 고장 꼴마다 정해진 사유로 잡힘(think 는 지운 뒤 통과)
        assert drops.get(rid) == X.FAULT_EXPECT[mode], (rid, mode, drops.get(rid))
    assert drops["reference_articles:qa:fx:1"] == "gold_unverifiable"
    assert doc["think_leak"] == 2
    rows = {r["id"]: r for r in _rows(rec)}
    # 대상 밖은 그대로(messages 같음 + applied false)
    src = {r["id"]: r for r in X.base_records()}
    for rid in ("criminal_statute_qa:qa:fx:1", "holding_to_summary:prec:FX9:판결요지"):
        assert rows[rid]["messages"] == src[rid]["messages"]
        assert rows[rid]["meta"]["rewrite"] == {"applied": False}
    # 대상·통과는 마지막 줄이 정규 꼴, evidence_span 은 null, 생성 모델 이름이 적힘(D2-0068 ①)
    a = rows["article_number:law:FX1:제2조"]
    assert a["messages"][1]["content"].splitlines()[-1] == "답: B"
    assert a["meta"]["rewrite"]["model"]["name"] == "fx-instruct"
    assert rows["aihub_115_issue:qa:fx:1"]["meta"]["task"]["evidence_span"] is None
    assert rows["mrc_span:qa:fx:2"]["messages"][1]["content"].endswith("답: 가상 마을 회관 1층")
    # 지문 안 「I. 개요」 줄을 보기로 읽지 않음
    assert rows["mrc_choice:qa:fx:1"]["messages"][1]["content"].endswith("답: B")
    assert not list((out / "_partial").glob("*")), "commit 뒤 부분 산출이 남음"
    assert C.postcheck(rec, out) == [] and C.postcheck(rep, out) == []


def test_deterministic_twice(tmp_path: Path) -> None:
    """결정적 가짜 엔진 — 다른 출력 루트에서 두 번 돌려 content_id 가 같음."""
    _o1, _s1, r1, p1 = _done(tmp_path, "a")
    _o2, _s2, r2, p2 = _done(tmp_path, "b")
    cid = lambda d: M.read_manifest(d)["content_id"]  # noqa: E731
    assert cid(r1) == cid(r2) and cid(p1) == cid(p2)


def test_kill_and_resume(tmp_path: Path) -> None:
    """샤드 둘 — 두 번째 샤드 생성 중에 SIGKILL → 다시 돌리면 첫 샤드는 부분 산출에서 이어 받고 결과는 한 번에 돈 것과 같음."""
    out = tmp_path / "k" / "out"
    p = X.world(out, shards=2)
    p["batch"] = 64  # 샤드마다 generate 한 번
    env = {"PMODEL_RESPGEN_FAKE_FAULT": json.dumps({**X.FAULTS, "*kill_after": 2})}
    code, st, log = X.run(p, out, tmp_path / "k" / "run1", env=env)
    assert code != 0 and not st, log  # 죽어서 status 도 없음
    parts = list((out / "_partial").glob("*/rewrite/gen_*.jsonl.zst"))
    assert [x.name for x in parts] == ["gen_000000.jsonl.zst"], parts
    code, st, log = X.run(p, out, tmp_path / "k" / "run2", env=FAULT_ENV)
    assert code == 0, log
    resumed = M.read_manifest(out / st["rewritten"])
    assert resumed["resumed_from"] is not None
    _o, _s, fresh, _r = _done(tmp_path, "f", shards=2, batch=64)
    assert resumed["content_id"] == M.read_manifest(fresh)["content_id"]


def test_sample_limit(tmp_path: Path) -> None:
    out, st, rec, rep = _done(tmp_path, limit=5)
    doc = json.loads((rep / "report.json").read_text())
    assert doc["counts"]["in"] == 5
    meas = json.loads((rec / "measures.json").read_text())
    assert meas["respgen.sample"]["units_taken"] == 5
    assert meas["respgen.extrapolated_full"]["basis"]["by"] == "기록"


# ── 시작 전 검사 음성 대조 ────────────────────────────────────────────────────


def _pre(tmp: Path, mutate=None, **kw) -> list[str]:
    out = tmp / "out"
    p = X.world(out, **kw)
    if mutate:
        mutate(p)
    code, _st, log = X.run(p, out, tmp / "run", extra=("--precheck-only",))
    if code == 0:
        return []
    return [f"{x['error']}@{x['item']}" for x in X.precheck_doc(tmp / "run")["failures"]]


def test_precheck_passes_clean_world(tmp_path: Path) -> None:
    assert _pre(tmp_path) == []


@pytest.mark.parametrize(
    ("case", "kw", "mutate", "want"),
    [
        (
            "짝 아닌 모델",
            {"ckpt": X.checkpoint_json(repo="fx/other")},
            None,
            "rewriter_not_pair@model.is_pair",
        ),
        (
            "금지 계열 이름",
            {"ckpt": X.checkpoint_json(repo="fx/llama-like")},
            lambda p: p["models"]["fx-instruct"].update(repo="fx/llama-like"),
            "model_output_not_allowed@model.output_use_allowed",
        ),
        (
            "금지 계열 등록부",
            {},
            lambda p: p["models"]["fx-instruct"].update(family="Llama"),
            "model_output_not_allowed@model.output_use_allowed",
        ),
        (
            "생각 못 끔",
            {"ckpt": X.checkpoint_json(off="none")},
            None,
            "thinking_cannot_be_disabled@model.instruct_declared",
        ),
        (
            "틀 없음",
            {"ckpt": X.checkpoint_json(chat="none")},
            None,
            "model_declaration_missing@model.instruct_declared",
        ),
        (
            "판 미고정",
            {"ckpt": X.checkpoint_json(rev="main")},
            lambda p: p["models"]["fx-instruct"].update(revision="main"),
            "input_invalid@model.revision_pinned",
        ),
        (
            "주 모델 비어 있음",
            {},
            lambda p: p.update(primary=None),
            "param_value_missing@params.values_present",
        ),
        (
            "사람 값 밖",
            {},
            lambda p: p.update(form="answer_only"),
            "param_invalid@params.form_known",
        ),
        ("근거 입력 없음", {"evidence": False}, None, "input_invalid@evidence.covers"),
        (
            "검증기 빠짐",
            {
                "bundle": {
                    **X.REAL_BUNDLE,
                    "verifiers": [v for v in X.REAL_BUNDLE["verifiers"] if v["ref"] != "mcq-1"],
                }
            },
            None,
            "verifier_missing@verifier.covers_scope",
        ),
        (
            "검증기 판 다름",
            {"bundle": {**X.REAL_BUNDLE, "verify_version": "vf-4"}},
            None,
            "verifier_missing@verifier.covers_scope",
        ),
    ],
)
def test_precheck_negative(tmp_path: Path, case: str, kw: dict, mutate, want: str) -> None:
    got = _pre(tmp_path, mutate, **kw)
    assert want in got, (case, got)


def test_precheck_unknown_task_and_two_sources(tmp_path: Path) -> None:
    rows = X.base_records()
    rows.append(
        X.rec(
            "zz_new_task:1",
            "zz_new_task",
            "질문",
            "A. 가",
            X._meta("zz_new_task", "mcq", "norm", doc="d", unit=None, mode="none", answer="가"),
        )
    )
    rows.append(
        X.rec(
            "zz_other:1",
            "criminal_statute_qa",
            "질문",
            "답",
            X._meta(
                "criminal_statute_qa",
                "open",
                "norm",
                doc="d2",
                unit=None,
                mode="none",
                answer="답",
                source="other_src",
            ),
        )
    )
    got = _pre(tmp_path, records=sorted(rows, key=lambda r: r["id"]))
    assert (
        "input_invalid@inputs.scope_known" in got and "input_invalid@inputs.single_source" in got
    ), got


def test_precheck_vllm_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """실엔진 환경 검사 — GPU 를 쓰지 않고 주입(GPU 없음·잠금 파일 없음)."""
    out = tmp_path / "out"
    p = X.world(out)
    p["engine"] = "vllm"
    pr, _ = C.validate(p)
    L, f = I.load(pr, out)
    assert L is not None and not f
    monkeypatch.setattr(C, "GPU_INFO", lambda: [])
    monkeypatch.setattr(I, "lock_versions", lambda root=None: None)
    items = {(x.error, x.item) for x in C.env_findings(L, out)}
    assert ("gpu_unavailable", "env.gpu") in items
    assert ("engine_version_mismatch", "env.engine_pins") in items
    monkeypatch.setattr(C, "GPU_INFO", lambda: [{"index": 0, "total_mb": 0}])
    assert ("gpu_unavailable", "env.gpu") in {(x.error, x.item) for x in C.env_findings(L, out)}


# ── 종료 검사 음성 대조(산출을 일부러 망가뜨림) ─────────────────────────────


def _tamper(rec: Path, fn) -> Path:
    bad = rec.parent / (M.TMP_DIR_PREFIX + "tamper")
    shutil.copytree(rec, bad)
    (bad / M.MANIFEST_NAME).unlink()
    sh = bad / "records" / "shard_000000.jsonl.zst"
    rows = [json.loads(x) for _, x in F.read_lines(sh)]
    fn(rows)
    F.write_jsonl_zst(sh, rows)
    return bad


@pytest.mark.parametrize(
    ("case", "fn", "item"),
    [
        (
            "답 줄 바꿈",
            lambda rows: next(r for r in rows if r["meta"]["rewrite"]["applied"])["messages"][
                1
            ].update(content="근거.\n답: Z"),
            "rewrite.reverified",
        ),
        (
            "사용자 턴 바꿈",
            lambda rows: next(r for r in rows if r["meta"]["rewrite"]["applied"])["messages"][
                0
            ].update(content="다른 질문"),
            "rewrite.user_turn_rule",
        ),
        (
            "meta 바꿈",
            lambda rows: rows[0]["meta"].update(group_id="g:x"),
            "rewrite.meta_unchanged",
        ),
        (
            "대상 밖 응답 바꿈",
            lambda rows: next(r for r in rows if not r["meta"]["rewrite"]["applied"])["messages"][
                1
            ].update(content="바뀐 응답"),
            "rewrite.passthrough_bytes",
        ),
        (
            "생각 구간 남김",
            lambda rows: next(r for r in rows if r["meta"]["rewrite"]["applied"])["messages"][
                1
            ].update(content="<think>x</think>근거.\n답: B"),
            "messages.no_think",
        ),
        ("기록 하나 지움", lambda rows: rows.pop(0), "rewrite.ledger_balanced"),
    ],
)
def test_postcheck_negative(tmp_path: Path, case: str, fn, item: str) -> None:
    out, _st, rec, _rep = _done(tmp_path)
    bad = _tamper(rec, fn)
    got = {x.item for x in C.postcheck(bad, out)}
    assert item in got, (case, got)


# ── 규칙 단위 ────────────────────────────────────────────────────────────────


def test_options_trailing_block_only() -> None:
    user = "지문\nI. 개요\n본문\n질문: 무엇\nA. 가\nB. 나\n답:"
    assert [o["key"] for o in R.options(user)] == ["A", "B"]


def test_relabel_circled_markers() -> None:
    new, letter = R.relabel_markers("질문\n① 가\n② 나\n③ 다", "②")
    assert new.endswith("A. 가\nB. 나\nC. 다") and letter == "B"
    with pytest.raises(R.MarkerError):
        R.relabel_markers("질문\n① 가\n③ 다", "①")


def test_sentences_and_hangul() -> None:
    assert R.sentences("2021. 7. 12. 개정된 조문을 따른다.") == 1
    assert R.sentences("첫째다. 둘째다. 셋째다. 넷째다.") == 4
    assert R.hangul_share("") is None  # 없음 ≠ 0
    assert R.hangul_share("The answer is clear.") == 0.0


def test_lookup_evidence_in_prompt(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = X.world(out)
    pr, _ = C.validate(p)
    L, _f = I.load(pr, out)
    texts = I.article_texts(L, I.lookup_needed(L, None))
    r = next(x for x in X.base_records() if x["task_name"] == "article_number")
    g = R.gold(r)
    pr_text = R.prompt(g, R.evidence_text(r, R.evidence_kind(r), texts.get(R.lookup_key(r))))
    assert "「가상등록법」 제2조(등록 기간)" in pr_text and "[정답]\n답: B" in pr_text


def test_ans_tail_is_trainset_text() -> None:
    """사본 대조(정본 = trainset RL 꼬리) — 같은 글. eval render-7 의 ans-inst-1 사본은 eval V1 회차가 두면 계약 시험이 함께 대조."""
    import importlib  # noqa: PLC0415
    import sys  # noqa: PLC0415

    sys.path.insert(0, str(ROOT / "tools/trainset/src"))
    D = importlib.import_module("pmodel_trainset.doctasks")
    Q = importlib.import_module("pmodel_trainset.qatasks")
    CT = importlib.import_module("pmodel_trainset.calctasks")
    assert K.ANS_TAIL_V1 == {
        "general": D.RL_TAIL,
        "set": Q.SET_RL_TAIL,
        "issue": Q.ISSUE_RL_TAIL,
        "date": CT.RL_TAIL,
    }


def test_shared_modules_identical() -> None:
    src = Path(C.__file__).resolve().parent
    for name, other in (
        ("_frame.py", "tools/trainset/src/pmodel_trainset/_frame.py"),
        ("articles.py", "tools/derive/src/pmodel_derive/articles.py"),
    ):
        assert (src / name).read_bytes() == (ROOT / other).read_bytes(), name


def test_toolspec_copies_match() -> None:
    assert toolspec.compare() == [] and toolspec.copies_diff() == []
