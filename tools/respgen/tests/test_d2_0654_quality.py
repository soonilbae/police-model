# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004, T201 — 모듈 한 글자 별칭, assert, 시험 수치, 음성 대조 출력
"""D2-0654 회차 — 구현자 최소 자기 시험(계약 시험·골든은 test-engineer 몫).

① 빈칸 과제(article_cloze) 근거 뒷받침 rw-evidence-1 — 빈칸 표지 없음 + 근거에 답 글 → 아니면 evidence_unsupported
③ deadline_calc 원 응답 유지 rw-keep-1 — 모델 없이 마지막 줄만 정규 꼴, applied = true(mix 꼴 충족), model·engine null
+ 문맥 상한 rw-ctx-1 — 렌더한 프롬프트 토큰 + 출력 상한 > max_model_len 이면 엔진에 보내지 않고 prompt_too_long
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest
import respgen_fx as X
from pmodel_respgen import _frame as F
from pmodel_respgen import checks as C
from pmodel_respgen import consts as K
from pmodel_respgen import rewrite as R
from pmodel_respgen._vendor import manifest as M
from pmodel_respgen.engines import fake as FE

CLOZE = "article_cloze:law:FX1:제2조:30일"
CALC = "deadline_calc:law:FX1:제2조:r1"
LONG = "mrc_span:qa:fx:long"


def _rows(d: Path) -> dict[str, dict]:
    return {r["id"]: r for r in F.iter_shards(d / "records")}


def _drops(rep: Path) -> dict[str, str]:
    return {
        json.loads(x)["id"]: json.loads(x)["reason"]
        for _, x in F.read_lines(rep / "dropped.jsonl.zst")
    }


def _run(
    tmp: Path, name: str, faults: dict, records: list | None = None
) -> tuple[Path, dict, Path, Path]:
    out = tmp / name / "out"
    p = X.world(out, records=records)
    env = {"PMODEL_RESPGEN_FAKE_FAULT": json.dumps(faults)}
    code, st, log = X.run(p, out, tmp / name / "run", env=env)
    assert code == 0, log
    return out, st, out / st["rewritten"], out / st["report"]


def _gold(rid: str) -> R.Gold:
    return R.gold(next(r for r in X.base_records() if r["id"] == rid))


# ── ① 규칙 단위 ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "want", "ok"),
    [
        ("주소를 정한 날부터 30일 이내에 등록한다.\n답: 30일", "30일", True),
        ("주소를 정한 날부터 30 일 이내에 등록한다.\n답: 30일", "30일", True),  # 공백
        ("１,０００만원 이하의 벌금에 처한다.\n답: 1000만원", "1000만원", True),  # 전각·자릿수 쉼표
        ("주소를 정한 날부터 ＿＿ 이내에 등록한다.\n답: 30일", "30일", False),  # 빈칸 남음
        ("30일 안에 ＿＿ 한다.\n답: 30일", "30일", False),  # 답이 있어도 빈칸이 남으면
        ("기간은 __ 이다. 30일.\n답: 30일", "30일", False),  # 밑줄 빈칸
        ("주소를 정한 날부터 일정 기간 안에 등록한다.\n답: 30일", "30일", False),  # 답 글 없음
        ("답: 30일", "30일", False),  # 근거 없음
        (
            "근거는 130일이다.\n답: 30일",
            "30일",
            False,
        ),  # 더 큰 수 안의 숫자는 답 글이 아님(앞 경계)
        ("근거는 제30일이다.\n답: 30일", "30일", True),  # 앞이 숫자가 아니면 포함
        ("근거는 1.30일이다.\n답: 30일", "30일", False),  # 소수 안
        (
            "다음과 같다. 1. 1년의 범위에서 정한다.\n답: 1년",
            "1년",
            True,
        ),  # 목록 번호 「1.」 뒤 공백 — 소수가 아님(실표본 ㉠)
        ("1,000 만원 이하\n답: 1000만원", "1000만원", True),  # 답 글 사이 공백 허용
        ("간사는 심의회에 한 명씩 둔다.\n답: 1명", "1명", True),  # 고유어 수 + 세는 말(실표본 ㉡)
        ("위원 두 명을 둔다.\n답: 1명", "1명", False),
        ("한국의 위원을 둔다.\n답: 1명", "1명", False),  # 「한국」의 「한」은 수가 아님
        # 날짜의 일도 답(빈칸이 「6월 ＿＿까지」 — 실표본 ㉠)
        ("다음 해 6월 30일까지 공시한다.\n답: 30일", "30일", True),
    ],
)
def test_evidence_supported_rule(text: str, want: str, ok: bool) -> None:
    assert R.evidence_supported(text, want) is ok


def test_keep_text_rule() -> None:
    g = _gold(CALC)
    assert g.line == "답: 2021-06-05"
    body = "1. 기산점: 2021년 5월 6일.\n2. 만료일: 2021년 6월 5일."
    assert (
        R.keep_text(body + "\n답: 2021-06-05", g) == body + "\n답: 2021-06-05"
    )  # 이미 정규 꼴 — 그대로
    assert (
        R.keep_text(body + "\n답 : 2021. 6. 5.\n\n", g) == body + "\n답: 2021-06-05"
    )  # 마지막 답 줄만 바꿈
    assert R.keep_text(body, g) == body + "\n답: 2021-06-05"  # 답 줄 없음 — 덧붙임
    rec = next(r for r in X.base_records() if r["id"] == CALC)
    v = R.keep(rec, g)
    assert v.ok and v.text == rec["messages"][1]["content"]
    # 정답 검사 = 맞춘 답 줄을 검증기로 대조(원 정답 칸에서 지은 정규 꼴이라 늘 맞음 — 원 응답 본문의 계산은 생산자 trainset 몫)
    bad = copy.deepcopy(rec)
    bad["messages"][1]["content"] = body + "\n답: 2021-06-06"
    v2 = R.keep(bad, g)
    assert v2.ok and v2.text.endswith("\n답: 2021-06-05")


# ── 종단(가짜 엔진) ───────────────────────────────────────────────────────────


def test_cloze_pass_and_keep_end_to_end(tmp_path: Path) -> None:
    out, _st, rec, rep = _run(tmp_path, "ok", X.FAULTS)
    rows = _rows(rec)
    c = rows[CLOZE]
    assert c["meta"]["rewrite"]["applied"] and "30일" in c["messages"][1]["content"].split("\n")[0]
    d = rows[CALC]
    src = next(r for r in X.base_records() if r["id"] == CALC)
    rw = d["meta"]["rewrite"]
    assert rw["applied"] is True and rw["prompt_ref"] == K.KEEP_ID
    assert rw["model"] is None and rw["engine"] is None
    assert d["messages"][1]["content"] == src["messages"][1]["content"]  # 단계별 응답 그대로
    assert d["messages"][0]["content"] == R.user_turn(src)  # 사용자 턴 규칙은 그대로(날짜 꼬리)
    doc = json.loads((rep / "report.json").read_text())
    assert set(doc["counts"]["dropped"]) == set(K.DROP_REASONS)
    assert doc["counts"]["dropped"]["evidence_unsupported"] == 0
    assert doc["counts"]["dropped"]["prompt_too_long"] == 0
    assert doc["by_task"]["deadline_calc"]["passed"] == 1
    ctx = json.loads((rec / "logs" / "context_limit.json").read_text())
    assert ctx["kept_original"] == {"rule": K.KEEP_ID, "records": 1} and ctx["prompt_too_long"] == 0
    assert C.postcheck(rec, out) == [] and C.postcheck(rep, out) == []


@pytest.mark.parametrize("mode", ["blank_left", "no_answer_in_evidence", "empty_evidence"])
def test_cloze_unsupported_dropped(tmp_path: Path, mode: str) -> None:
    out, _st, rec, rep = _run(tmp_path, mode, {**X.FAULTS, CLOZE: mode})
    assert CLOZE not in _rows(rec)  # 원 응답으로 되채우지 않음
    assert _drops(rep)[CLOZE] == "evidence_unsupported"
    doc = json.loads((rep / "report.json").read_text())
    assert doc["counts"]["dropped"]["evidence_unsupported"] == 1
    assert C.postcheck(rec, out) == [] and C.postcheck(rep, out) == []


def test_cloze_rule_negative_control(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """음성 대조 — 규칙을 끄면(대상 과제 없음) 빈칸 남은 근거가 그대로 통과함: 잡는 것은 이 규칙."""
    g = _gold(CLOZE)
    raw = "조문은 ＿＿ 이내에 하도록 정한다.\n답: 30일"
    assert R.accept(raw, g, truncated=False).reason == "evidence_unsupported"
    monkeypatch.setattr(K, "EVIDENCE_RULE_TASKS", ())
    v = R.accept(raw, g, truncated=False)
    assert v.ok
    print("음성 대조[근거 규칙 끔] → 빈칸 남은 근거가 통과:", v.text.replace("\n", " / "))


def _long_record() -> dict:
    base = next(r for r in X.base_records() if r["id"] == "mrc_span:qa:fx:1")
    r = copy.deepcopy(base)
    r["id"] = LONG
    r["meta"]["source_doc_id"] = "fx:doc:long"
    r["meta"]["context"]["doc_id"] = "fx:doc:long"
    r["messages"][0]["content"] = r["messages"][0]["content"].replace(
        "가상 마을 도서관은 4월 2일에 열었다.",
        "가상 마을 소식. " * 400 + "가상 마을 도서관은 4월 2일에 열었다.",
    )
    return r


def test_prompt_too_long_dropped_before_engine(tmp_path: Path) -> None:
    """문맥 상한(가짜 — 글자) 4,000 · 출력 상한 384 → 렌더 프롬프트 3,616 글자를 넘는 기록만 엔진에 가지 않고 prompt_too_long."""
    recs = sorted([*X.base_records(), _long_record()], key=lambda x: x["id"])
    out, _st, rec, rep = _run(tmp_path, "ctx", {**X.FAULTS, "*max_model_len": 4000}, records=recs)
    assert _drops(rep)[LONG] == "prompt_too_long" and LONG not in _rows(rec)
    doc = json.loads((rep / "report.json").read_text())
    assert doc["counts"]["dropped"]["prompt_too_long"] == 1
    assert doc["counts"]["in"] == len(recs)
    ctx = json.loads((rec / "logs" / "context_limit.json").read_text())
    assert ctx["max_model_len"] == 4000 and ctx["prompt_limit"] == 4000 - K.RW_MAX_NEW_V1
    assert ctx["prompt_too_long"] == 1 and ctx["prompt_tokens_dropped"]["max"] > ctx["prompt_limit"]
    assert C.postcheck(rec, out) == [] and C.postcheck(rep, out) == []
    # 같은 재료에 상한을 넉넉히 → 빠지지 않음(음성 대조: 빠짐은 상한 때문)
    _o, _s, rec2, rep2 = _run(
        tmp_path, "ctx-big", {**X.FAULTS, "*max_model_len": 100000}, records=recs
    )
    assert LONG in _rows(rec2) and LONG not in _drops(rep2)


def test_fake_engine_refuses_over_context(monkeypatch: pytest.MonkeyPatch) -> None:
    """음성 대조 — 가짜 엔진도 실엔진(vLLM)처럼 문맥 상한을 넘는 프롬프트를 받으면 실행 전체가 죽음(019 사고 재현).
    그래서 위 종단 시험이 0 으로 끝난 것은 그 기록이 엔진에 가지 않았다는 뜻."""

    monkeypatch.setenv(FE.FAULT_ENV, json.dumps({"*max_model_len": 1000}))
    e = FE.FakeEngine(batch=4, seed=0)
    assert e.max_model_len() == 1000 and e.count_prompts(["가나다"]) == [3]
    assert (
        e.versions()["fake"] != FE.FAKE_VERSION
    )  # 상한은 판 문자열에 듦(빠지는 기록이 달라지므로)
    with pytest.raises(ValueError, match="maximum context length"):
        e.generate([("x", "가" * 1001)])
    print("음성 대조[상한 넘는 프롬프트를 엔진에 보냄] → 실행 전체 실패(ValueError)")


# ── 종료 검사 음성 대조 ───────────────────────────────────────────────────────


def _tamper(rec: Path, fn) -> Path:
    bad = rec.parent / (M.TMP_DIR_PREFIX + "tamper")
    shutil.copytree(rec, bad)
    (bad / M.MANIFEST_NAME).unlink()
    sh = bad / "records" / "shard_000000.jsonl.zst"
    rows = [json.loads(x) for _, x in F.read_lines(sh)]
    fn(rows)
    F.write_jsonl_zst(sh, rows)
    return bad


def _by(rows: list, rid: str) -> dict:
    return next(r for r in rows if r["id"] == rid)


@pytest.mark.parametrize(
    ("case", "fn", "item"),
    [
        (
            "빈칸 근거로 바꿈",
            lambda rows: _by(rows, CLOZE)["messages"][1].update(
                content="조문은 ＿＿ 이내에 한다.\n답: 30일"
            ),
            "rewrite.reverified",
        ),
        (
            "답 없는 근거로 바꿈",
            lambda rows: _by(rows, CLOZE)["messages"][1].update(
                content="조문은 기간을 정한다.\n답: 30일"
            ),
            "rewrite.reverified",
        ),
        (
            "유지 과제 본문을 줄임",
            lambda rows: _by(rows, CALC)["messages"][1].update(
                content="만료일은 6월 5일이다.\n답: 2021-06-05"
            ),
            "rewrite.passthrough_bytes",
        ),
        (
            "유지 과제에 모델 이름",
            lambda rows: _by(rows, CALC)["meta"]["rewrite"].update(model={"name": "x"}),
            "rewrite.passthrough_bytes",
        ),
        (
            "유지 과제 표지를 rw-1 로",
            lambda rows: _by(rows, CALC)["meta"]["rewrite"].update(prompt_ref=K.PROMPT_ID),
            "rewrite.passthrough_bytes",
        ),
        (
            "재작성 과제에 유지 표지",
            lambda rows: _by(rows, CLOZE)["meta"]["rewrite"].update(prompt_ref=K.KEEP_ID),
            "rewrite.meta_unchanged",
        ),
    ],
)
def test_postcheck_negative_d2_0654(tmp_path: Path, case: str, fn, item: str) -> None:
    out, _st, rec, _rep = _run(tmp_path, "pc", X.FAULTS)
    bad = _tamper(rec, fn)
    got = {x.item for x in C.postcheck(bad, out)}
    assert item in got, (case, got)
    print(f"음성 대조[{case}] →", item)


def test_constants_consistent() -> None:
    """빠짐 사유 순서: 생성 전 셋(option_markers·gold_unverifiable·prompt_too_long) → 채택 넷 → 근거 규칙(맨 끝)."""
    assert K.DROP_REASONS[:3] == ("option_markers", "gold_unverifiable", "prompt_too_long")
    assert K.DROP_REASONS[-1] == "evidence_unsupported"
    assert (
        K.RW_SCOPE_V1["deadline_calc"]["form"] == "date" and "date" in K.FORMS
    )  # 꼴은 대상 그대로(mix 사본 불변)
    for k in ("keep", "evidence_rule", "ctx_rule"):
        assert k in K.CONST_VERSIONS
