# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 MRT2 자기 시험(docs/tools/sft.md §42.34 B — 병합 왕복 (나) 재설계 merge-rt-2) — 구현자의 최소 시험. 계약 시험·골든은 test-engineer 몫.

빠른 묶음(workspace 환경 — torch·GPU 없음): 끝 사유 넷 분류 · 판정 1~4 · it_srw 2차 꼴(+2 통과·표시) · +2 경계 · +3 실패 ·
  다른 끝 토큰·빈 출력 하나 늘면 실패 · 반례(턴 끝 한 줄만 다른 끝 토큰으로 — 옛 규칙 통과·새 규칙 실패) · 보류 문구의 끝 사유 표 ·
  끝난 파일럿 줄 기록(logs/merge_roundtrip.jsonl — 생성 id·끝 사유만, 글 없음)을 새 규칙으로 다시 센 결과(보고용 — 판정·승인에 쓰지 않음, 산출이 없으면 건너뜀).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from pmodel_sft import cli  # noqa: E402

ROOT = HERE.parents[2]
TE, EOS = 106, 1  # 턴 끝 id · 다른 끝 id
STOP = {TE, EOS, 7}
TAG = f"{cli.MRT_RULE}(병합 내보내기 왕복)"
CAP = cli.MRT_MAX_NEW


def c4(turn_end: int, other_stop: int, length_cap: int, empty: int) -> dict[str, int]:
    return {
        "turn_end": turn_end,
        "other_stop": other_stop,
        "length_cap": length_cap,
        "empty": empty,
    }


def old_rule_ok(pre: dict[str, int], post: dict[str, int], agree: float) -> bool:
    """merge-rt-1 (나)(sft.md §42.16 옛 문장 — 비교용): 턴 끝 ⓠ ≥ ⓟ − 1 · 빈 출력 ⓠ ≤ ⓟ · 첫 토큰 일치 ≥ 0.9."""
    return (
        post["turn_end"] >= pre["turn_end"] - 1 and post["empty"] <= pre["empty"] and agree >= 0.9
    )


def test_rule_name_and_constants():
    assert cli.MRT_RULE == "merge-rt-2"
    assert cli.MRT_REASONS == ("turn_end", "other_stop", "length_cap", "empty")
    assert (cli.MRT_CAP_TOL, cli.MRT_CAP_TOL_STATUS) == (2, "fixed")
    assert cli.MRT_FIRST_AGREE == 0.9 and cli.MRT_ROWS == 32 and CAP == 256


@pytest.mark.parametrize(
    ("gen", "reason"),
    [
        ([5, 6, TE], "turn_end"),
        ([5, 6, EOS], "other_stop"),
        ([5] * CAP, "length_cap"),
        (
            [TE],
            "empty",
        ),  # 첫 생성 토큰이 턴 끝 — 턴 끝이 아니라 빈 출력(옛 measure 는 둘 다에 셌음)
        ([EOS], "empty"),
        ([5, 7], "other_stop"),
        ([7], "empty"),
        ([], "empty"),
    ],
)
def test_end_reason_four(gen, reason):
    assert cli.end_reason4(gen, STOP, TE) == reason


def test_end_reason_turn_end_needs_stop_list():
    """턴 끝 id 가 끝 목록에 없으면(eos_ok 거짓 — (다)가 따로 잡음) 상한에서 우연히 턴 끝으로 끝나도 턴 끝이 아님."""
    assert cli.end_reason4([5] * (CAP - 1) + [TE], {EOS}, TE) == "length_cap"


def test_reason_counts_partition_rows():
    gens = [[5, TE]] * 28 + [[5, EOS]] * 1 + [[5] * CAP] * 2 + [[TE]]
    c = cli.reason_counts(gens, STOP, TE)
    assert c == c4(28, 1, 2, 1) and sum(c.values()) == len(gens) == 32


def test_srw_second_attempt_shape_passes_with_note():
    """it_srw 2차 꼴(D2-1115): 턴 끝 30 → 28 · 상한 2 → 4 · 첫 토큰 31/32 — 옛 규칙은 보류, 새 규칙은 통과 + 표시."""
    pre, post, agree = c4(30, 0, 2, 0), c4(28, 0, 4, 0), 31 / 32
    assert not old_rule_ok(pre, post, agree)
    fields, probs = cli.judge_generation(pre, post, agree, 32, TAG)
    assert probs == []
    assert fields == {
        "length_cap_note": True,
        "length_cap_tol": {"value": 2, "status": "fixed"},
    }


@pytest.mark.parametrize(
    ("d", "ok", "note"),
    [(-1, True, False), (0, True, False), (1, True, True), (2, True, True), (3, False, True)],
)
def test_length_cap_boundary(d, ok, note):
    pre = c4(28, 0, 4, 0)
    post = c4(28 - d, 0, 4 + d, 0)
    fields, probs = cli.judge_generation(pre, post, 1.0, 32, TAG)
    assert (probs == []) is ok, probs
    assert fields["length_cap_note"] is note
    if not ok:
        assert any(
            "새 토큰 상한 256" in x and f"{d}줄 많음" in x and "허용 2줄" in x for x in probs
        ), probs


def test_plus_three_fails_with_reason_table():
    pre, post = c4(30, 0, 2, 0), c4(27, 0, 5, 0)
    _f, probs = cli.judge_generation(pre, post, 1.0, 32, TAG)
    assert len(probs) == 2 and all(x.startswith(TAG + " (나)") for x in probs)
    table = probs[-1]
    assert table == (
        f"{TAG} (나) 끝 사유 표(병합 전 → 내보낸 폴더 모델, 32줄): "
        "턴 끝 30 → 27 · 다른 끝 토큰 0 → 0 · 새 토큰 상한(256) 닿음 2 → 5 · 빈 출력 0 → 0"
    )


@pytest.mark.parametrize(("empty", "other", "ok"), [(2, 3, True), (3, 3, False), (2, 4, False)])
def test_nonzero_stop_boundaries(empty, other, ok):
    before = c4(25, 3, 2, 2)
    after = c4(30 - other - empty, other, 2, empty)
    _, problems = cli.judge_generation(before, after, 1.0, 32, TAG)
    assert (problems == []) is ok


def test_other_stop_one_more_fails():
    _f, probs = cli.judge_generation(c4(30, 1, 1, 0), c4(29, 2, 1, 0), 1.0, 32, TAG)
    assert any("다른 끝 토큰으로 멈춘 생성 2/32" in x and "병합 전 1/32" in x for x in probs), probs
    assert "끝 사유 표" in probs[-1]


def test_empty_one_more_fails():
    _f, probs = cli.judge_generation(c4(31, 0, 1, 0), c4(30, 0, 1, 1), 1.0, 32, TAG)
    assert any("빈 출력" in x and "1/32" in x and "병합 전 0/32" in x for x in probs), probs


@pytest.mark.parametrize(
    ("agree", "ok"),
    [(0.9, True), (0.899999, False), (29 / 32, True), (28 / 32, False), (None, False)],
)
def test_first_token_agree(agree, ok):
    _f, probs = cli.judge_generation(c4(32, 0, 0, 0), c4(32, 0, 0, 0), agree, 32, TAG)
    assert (probs == []) is ok, probs


def test_counterexample_rules_not_nested():
    """반례(plan-reviewer 191015Z): 턴 끝 한 줄만 다른 끝 토큰으로 바뀌고 나머지가 같으면 옛 규칙 통과 · 새 규칙 실패 — 두 규칙은 포함 관계가 아님."""
    pre_g = [[5, TE]] * 32
    post_g = [[5, EOS]] + [[5, TE]] * 31
    pre, post = cli.reason_counts(pre_g, STOP, TE), cli.reason_counts(post_g, STOP, TE)
    assert old_rule_ok(pre, post, 1.0)
    _f, probs = cli.judge_generation(pre, post, 1.0, 32, TAG)
    assert probs and "다른 끝 토큰" in probs[0]


def test_log_end_words_unchanged():
    """줄 기록의 끝 사유 낱말은 merge-rt-1 때와 같음(옛 기록과 한 자로 읽힘)."""
    assert cli.MRT_LOG_END == {
        "turn_end": "turn_end",
        "other_stop": "eos",
        "length_cap": "length",
        "empty": "empty",
    }


# ── 끝난 파일럿 줄 기록 재판정(보고용 — sft.md §42.34 B 「끝난 run」: 판정·승인에 쓰지 않음) ──
_FROM_LOG = {v: k for k, v in cli.MRT_LOG_END.items()}


def rejudge_log(art: Path) -> dict[str, object]:
    """끝난 산출의 logs/merge_roundtrip.jsonl(생성 id·끝 사유)에 새 규칙을 적용 — measures.json 의 옛 칸과 대조."""
    rows = [
        json.loads(x) for x in (art / "logs" / "merge_roundtrip.jsonl").read_text().splitlines()
    ]
    pre = dict.fromkeys(cli.MRT_REASONS, 0)
    post = dict.fromkeys(cli.MRT_REASONS, 0)
    for r in rows:
        pre[_FROM_LOG[r["pre"]["end"]]] += 1
        post[_FROM_LOG[r["post"]["end"]]] += 1
    agree = sum(1 for r in rows if r["pre"]["gen"][:1] == r["post"]["gen"][:1]) / len(rows)
    fields, probs = cli.judge_generation(pre, post, agree, len(rows), TAG)
    old = json.loads((art / "measures.json").read_text())["sft.merge_roundtrip"]
    return {
        "pre": pre,
        "post": post,
        "agree": agree,
        "fields": fields,
        "probs": probs,
        "old": old,
        "rows": len(rows),
    }


def _finished_merge_rt1() -> list[Path]:
    out = []
    for f in sorted((ROOT / "output" / "sft").glob("*/*/logs/merge_roundtrip.jsonl")):
        art = f.parents[1]
        m = json.loads((art / "measures.json").read_text()).get("sft.merge_roundtrip") or {}
        if m.get("rule") == "merge-rt-1":
            out.append(art)
    return out


FINISHED = _finished_merge_rt1()


@pytest.mark.skipif(not FINISHED, reason="끝난 merge-rt-1 산출 없음(output/sft)")
@pytest.mark.parametrize("art", FINISHED, ids=lambda a: a.parent.name)
def test_finished_pilots_pass_new_rule(art):
    r = rejudge_log(art)
    old = r["old"]
    # 줄 기록에서 다시 센 수 = 옛 measure 칸(빈 출력 0 인 산출이라 턴 끝 뜻이 같음)
    assert (
        r["pre"]["empty"] == old["empty"]["pre"] == 0
        and r["post"]["empty"] == old["empty"]["post"] == 0
    )
    assert (
        r["pre"]["turn_end"] == old["turn_end_stops"]["pre"]
        and r["post"]["turn_end"] == old["turn_end_stops"]["post"]
    )
    assert (
        r["pre"]["length_cap"] == old["length_cap"]["pre"]
        and r["post"]["length_cap"] == old["length_cap"]["post"]
    )
    assert abs(r["agree"] - old["first_token_agree"]) < 1e-9
    assert sum(r["post"].values()) == r["rows"] == old["rows"]
    assert r["probs"] == [], r["probs"]
