# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 몽키패치·환경 변수 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""rephrase 순수 함수 시험 — 메인 .venv(파이썬 3.14)에서 돈다. langchain·httpx·deepagents 없이.

GN-08(numnorm-1 일곱 꼴) · GN-09(정리 clean-gen-1) · RP-01(결정적 검사 다섯 + 음성 대조) · 열쇠 정규화 · 인용 재대조 · 판정 검사 · 시드 · 비밀 탐지."""

from __future__ import annotations

import copy
import re

import pytest
from pmodel_rephrase import factcheck as FC
from pmodel_rephrase import gencore as G

LAW = "경찰관은 6시간을 초과하여 머물게 하여서는 아니 된다. 3년 이상 5년 이하의 징역에 처한다. 30일 이내에 신고하여야 한다. 다만, 부득이한 사유가 있으면 그러하지 아니하다."


def toks(t: str) -> list[str]:
    return [v.token for v in FC.values(t)]


# ───────────────────────────── GN-08 numnorm-1 ─────────────────────────────


def test_numnorm_seven_forms_same_value():
    assert toks("1,000원") == toks("1천원") == ["1000원"]
    assert toks("1만 2천 원") == toks("12,000원") == ["12000원"]
    assert toks("3억원") == ["300000000원"] and toks("1천만원") == ["10000000원"]
    assert toks("삼십일 이내") == toks("三十日 이내") == toks("30일 이내") == ["30일"]
    assert toks("2024. 3. 1.") == toks("2024년 3월 1일") == toks("2024-03-01") == ["D:2024-03-01"]
    assert toks("3분의 1") == toks("1/3") == ["F:1/3"]
    assert toks("10퍼센트") == toks("10프로") == toks("10%") == ["10%"]
    assert toks("３０일") == ["30일"]  # 전각
    assert toks("3~5년") == toks("3년 내지 5년") == ["3년", "5년"]


def test_numnorm_words_that_are_not_numbers():
    assert toks("일반적으로 이상이다") == []
    assert toks("사회질서를 해치는 일조권") == []
    assert toks("제3조 제2항에 따라") == []  # 조문 번호는 값이 아님(no_new_entities 가 봄)
    assert toks("1. 첫째 항목\n2. 둘째 항목") == []  # 줄머리 목록 번호는 값이 아님


def test_numnorm_negative_control_unit_less_hangul_numerals(monkeypatch):
    """④ 를 단위어 없이 적용한 대역 → 「일반」에서 1 이 생겨 원문 대조가 깨짐(잡힘)."""
    real = FC.values
    assert "1" not in "".join(toks("일반"))
    loose = re.compile(r"(?P<n>[영공일이삼사오육칠팔구십백천만]+)(?P<sp>)(?P<u>)")
    monkeypatch.setattr(FC, "_HAN_NUM", loose)
    assert any(v.startswith("1") for v in toks("일반"))
    assert FC.check_numbers("일반적으로 처벌한다", "일반적으로 처벌한다").status in ("pass", "skip")
    assert FC.check_numbers("일반적으로 처벌한다", "보통 처벌한다").failed, (
        "느슨한 대역은 멀쩡한 글을 탈락시킴 — 기준 판은 단위어 앞에서만"
    )
    monkeypatch.undo()
    assert real("일반") == []


# ───────────────────────────── RP-01 결정적 검사 ─────────────────────────────


def run(src, out, **kw):
    return {
        r.check: r
        for r in FC.run_checks(src, out, legal_quoted=kw.pop("legal_quoted", False), **kw)
    }


def test_numbers_fixture_pairs():
    ok = "경찰관은 6시간이 넘도록 머물게 해서는 안 된다. 3년 이상 5년 이하의 징역이다. 30일 이내에 신고해야 한다. 다만 부득이하면 제외한다."
    assert not [r for r in run(LAW, ok).values() if r.failed and r.check == "rp.numbers"]
    assert run(LAW, ok.replace("6시간", "7시간"))["rp.numbers"].failed
    assert run(LAW, ok.replace("30일", "20일"))["rp.numbers"].failed
    assert run(LAW, ok + " 100만 원을 낸다.")["rp.numbers"].failed, "새로 생긴 값도 탈락"
    assert run("값이 없는 글이다.", "값이 없는 글이다.")["rp.numbers"].status == "skip", (
        "원문에 값이 없으면 skip(통과 1.0 이 아님)"
    )


def test_boundary_pairs_catch_term_swap_and_move():
    base = "3년 이상 5년 이하의 징역에 처하고 30일 이내에 신고한다."
    assert run(base, base)["rp.boundary_pairs"].status == "pass"
    assert run(base, base.replace("이상", "초과"))["rp.boundary_pairs"].failed
    assert run(base, base.replace("이상", "넘게"))["rp.boundary_pairs"].failed
    assert run(base, "5년 이상 3년 이하의 징역에 처하고 30일 이내에 신고한다.")[
        "rp.boundary_pairs"
    ].failed, "짝이 다른 수치로 옮겨감"
    assert (
        run(base, "3년 이상 5년 이하로 처하고 신고는 30일 이내에 한다.")["rp.boundary_pairs"].status
        == "pass"
    ), "어순은 보지 않음"


def test_modality_polarity_proviso():
    assert run(LAW, LAW.replace("하여야 한다", "할 수 있다"))["rp.modality"].failed
    assert run(LAW, LAW.replace("하여서는 아니 된다", "하여도 된다"))["rp.modality"].failed
    assert run(LAW, LAW)["rp.modality"].status == "pass"
    assert run("처벌한다. 허가하지 아니한다.", "처벌하지 아니한다. 허가하지 아니한다.")[
        "rp.polarity"
    ].failed
    assert run("처벌한다.", "처벌한다.")["rp.polarity"].status == "skip"
    assert (
        run(
            LAW,
            LAW.replace("다만, 부득이한 사유가 있으면 그러하지 아니하다.", "부득이하면 예외다."),
        )["rp.proviso"].status
        == "pass"
    )
    assert run(LAW, LAW.replace("다만, 부득이한 사유가 있으면 그러하지 아니하다.", ""))[
        "rp.proviso"
    ].failed, "단서가 빠짐"
    assert run("신고한다.", "다만 신고한다.")["rp.proviso"].failed, "원문에 없는 단서가 생김"


def test_no_new_entities():
    src = "제5조에 따라 경찰관 직무집행법을 적용한다. 피고인 김철수는 부인했다."
    assert run(src, src)["rp.no_new_entities"].status == "pass"
    assert run(src, src + " 제7조도 같다.")["rp.no_new_entities"].failed
    assert run(src, src + " 형사소송법에 따른다.")["rp.no_new_entities"].failed
    assert run(src, src.replace("김철수", "이영희"))["rp.no_new_entities"].failed
    # 약칭 → 정식 이름(law_full_name 표)은 새 개체가 아님
    assert not run(
        "경직법에 따른다.", "경찰관직무집행법에 따른다.", known_names=["경찰관직무집행법"]
    )["rp.no_new_entities"].failed


def test_law_verbatim_and_length():
    src = "경찰관은 수상한 행동을 합리적으로 판단하여 질문할 수 있다."
    assert (
        FC.check_law_verbatim(
            src, "핵심은 「수상한 행동을 합리적으로 판단하여 질문할 수 있다」 는 점이다."
        ).status
        == "pass"
    )
    assert (
        FC.check_law_verbatim(
            src, "핵심은 「수상한  행동을  합리적으로 판단하여 질문할 수 있다」 이다."
        ).status
        == "pass"
    ), "공백만 다른 인용은 통과(RP-02)"
    assert FC.check_law_verbatim(
        src, "핵심은 「수상한 행동을 합리적으로 판단하여 질문해야 한다」 이다."
    ).failed
    assert FC.check_law_verbatim(src, "인용 없는 풀이다.").failed
    assert (
        FC.check_length_ratio("가" * 100, "가" * 40).failed
        and FC.check_length_ratio("가" * 100, "가" * 210).failed
    )
    assert FC.check_length_ratio("가" * 100, "가" * 100).status == "pass"


def test_negative_control_disabled_check_leaves_broken_variant():
    """각 검사를 끈 대역 → 망친 변종이 통과해 남는다(그래서 postcheck 의 따로 import 한 재검사가 필요함)."""
    broken = LAW.replace("30일", "20일")
    assert any(r.failed for r in FC.run_checks(LAW, broken, legal_quoted=False))
    off = [r for r in FC.run_checks(LAW, broken, legal_quoted=False, only={"rp.length_ratio"})]
    assert not any(r.failed for r in off)


def test_break_fact_changes_text_and_is_deterministic():
    for t in (LAW, "처벌한다.", "5년 이하다."):
        a, b = FC.break_fact(t), FC.break_fact(t)
        assert a == b and a is not None and a[0] != t
    assert FC.break_fact("사실이 없다") is None


def test_checks_digest_stable():
    assert FC.checks_digest() == FC.checks_digest()


# ───────────────────────────── GN-09 정리 ─────────────────────────────


def test_cleanup_removes_added_annotation_but_keeps_source_annotation():
    src = "첫 문장이다.\n※ 원문 각주: 7일 이내에 신고한다.\n마지막이다."
    gen = "다음은 원문을 다시 쓴 글입니다:\n첫 문장이다.\n※ 원문 각주: 7일 이내에 신고한다.\n※ 참고: 이 글은 다시 쓴 것입니다.\n마지막이다.\n이상입니다"
    out, rem = G.clean_generated(gen, src)
    kinds = sorted(r["kind"] for r in rem)
    assert kinds == ["annotation", "head", "tail"]
    assert "※ 원문 각주: 7일 이내에 신고한다." in out and "참고: 이 글은" not in out
    out2, rem2 = G.clean_generated(src, src)
    assert out2 == src and rem2 == []
    o3, r3 = G.clean_generated("앞 문장이다 (※ 편집 주) 뒤 문장이다.", "앞 문장이다 뒤 문장이다.")
    assert "※" not in o3 and r3 and r3[0]["kind"] == "annotation"


def test_cleanup_wrapper_and_negative_control_without_source_check():
    out, rem = G.clean_generated('"결과 글이다."', "원문")
    assert out == "결과 글이다." and rem[0]["kind"] == "wrapper"
    out, rem = G.clean_generated("```\n결과 글이다.\n```", "원문")
    assert out == "결과 글이다."
    # 원문 대조 없이 모두 걷는 대역은 원문의 각주 숫자를 지워 사실 보존 검사에 걸린다
    src = "본문이다.\n※ 단, 7일 이내이다."
    naive = "\n".join(ln for ln in src.split("\n") if not ln.lstrip().startswith("※"))
    assert FC.check_numbers(src, naive).failed
    assert not FC.check_numbers(src, G.clean_generated(src, src)[0]).failed


def test_detectors():
    assert G.is_refusal("죄송하지만 이 글은 다시 쓸 수 없습니다.") and not G.is_refusal(
        "경찰관은 질문할 수 있다."
    )
    assert G.is_empty_form("   ") and G.is_empty_form("…") and not G.is_empty_form("내용이 있다")
    raw = {
        "choices": [{"message": {"content": "x", "reasoning_content": "생각"}}],
        "usage": {"completion_tokens": 5},
    }
    assert G.think_leak([raw], "x")
    raw2 = {"choices": [{"message": {"content": "abc"}}], "usage": {"completion_tokens": 900}}
    assert G.think_leak([raw2], "abc") and not G.think_leak(
        [{"choices": [{"message": {"content": "abc"}}], "usage": {"completion_tokens": 3}}], "abc"
    )
    assert G.think_leak(
        [{"choices": [{"message": {"content": "<think>흠</think>글"}}], "usage": {}}], "글"
    )


# ───────────────────────────── 인용 · 판정 ─────────────────────────────


def test_verify_quote_normalizes_and_rejects_short():
    src = "경찰관은  수상한 행동을\n합리적으로 판단하여 질문할 수 있다."
    r = G.verify_quote("수상한 행동을 합리적으로", src)
    assert r["found"] and r["end"] - r["start"] == len("수상한 행동을 합리적으로")
    assert not G.verify_quote("원문에 없는 문장입니다", src)["found"]
    assert not G.verify_quote("가", src)["found"], "너무 짧은 인용은 인정하지 않음"


def _j(verdict="pass", reasons=(), quotes=(("주장", "경찰관은 수상한 행동을"),)):
    return {
        "verdict": verdict,
        "reasons": list(reasons),
        "quotes": [{"claim": c, "quote": q} for c, q in quotes],
    }


def test_check_judge_recollates_quotes_and_enum():
    src = "경찰관은 수상한 행동을 합리적으로 판단한다."
    assert G.check_judge(_j(), src, G.RJ_REASONS_V1).outcome == "pass"
    assert (
        G.check_judge(
            _j(quotes=(("주장", "원문에 전혀 없는 문장 ZZZ"),)), src, G.RJ_REASONS_V1
        ).outcome
        == "c2.quote_missing"
    )
    assert G.check_judge(_j(quotes=()), src, G.RJ_REASONS_V1).outcome == "c2.no_quote"
    assert G.check_judge(_j("fail", ["not_a_reason"]), src, G.RJ_REASONS_V1).outcome == "c2.parse"
    assert (
        G.check_judge(_j("pass", ["meaning_changed"]), src, G.RJ_REASONS_V1).outcome == "c2.parse"
    ), "pass 인데 이유가 있음"
    assert G.check_judge(_j("fail", []), src, G.RJ_REASONS_V1).outcome == "c2.parse", (
        "fail 인데 이유가 없음"
    )
    assert G.check_judge(_j("fail", ["meaning_changed"]), src, G.RJ_REASONS_V1).outcome == "fail"
    assert (
        G.check_judge(None, src, G.RJ_REASONS_V1, status="call_limit").outcome
        == "c2.judge_incomplete"
    )
    assert G.check_judge(None, src, G.RJ_REASONS_V1, status="no_structured").outcome == "c2.parse"


# ───────────────────────────── 열쇠 · 시드 · 비밀 ─────────────────────────────


def _req(call_id="call_abc123"):
    return {
        "model": "m",
        "tools": None,
        "tool_choice": None,
        "response_format": None,
        "sampling": {"temperature": 0},
        "extra_body": {},
        "seed": 1,
        "messages": [
            {"role": "user", "content": "u"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {"name": "t", "arguments": "{}"},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": call_id, "content": "r"},
        ],
    }


def test_call_key_ignores_random_tool_call_ids_but_not_content():
    a, b = (
        G.call_key("m", "n", _req("call_abc123")),
        G.call_key("m", "n", _req("chatcmpl-tool-ZZZ999")),
    )
    assert a == b
    r = _req()
    r["messages"][2]["content"] = "다른 결과"
    assert G.call_key("m", "n", r) != a
    r2 = copy.deepcopy(_req())
    r2["sampling"]["temperature"] = 0.5
    assert G.call_key("m", "n", r2) != a and G.call_key("other", "n", _req()) != a
    # 음성 대조: 난수 id 를 남기는 대역은 같은 호출에 다른 열쇠를 줌 — 시험이 이 차이를 보는지
    import hashlib

    naive = lambda r: hashlib.sha256(G.canonical(r).encode()).hexdigest()  # noqa: E731
    assert naive(_req("call_abc123")) != naive(_req("chatcmpl-tool-ZZZ999"))


def test_seed_deterministic_and_distinct_by_cell_turn():
    def s(**k):
        return G.seed_for(
            "rephrase",
            7,
            "u1",
            "explanatory/officer",
            k.get("attempt", 0),
            k.get("cell", "gen"),
            k.get("turn", 0),
        )  # noqa: E731

    assert (
        s() == s()
        and len({s(), s(turn=1), s(cell="judge"), s(attempt=1)}) == 4
        and 0 <= s() < 2**32
    )


def test_secret_scan():
    assert not G.secrets_problems(
        [("a", "정상 글")], key_values=["sk-secretvalue"], urls=["http://x:8000/v1"]
    )
    assert G.secrets_problems([("a", 'headers: {"Authorization": "Bearer abc"}')])
    assert G.secrets_problems([("a", "키는 sk-secretvalue 이다")], key_values=["sk-secretvalue"])
    assert G.secrets_problems([("a", "주소 http://x:8000/v1 이다")], urls=["http://x:8000/v1"])
    assert not any(
        "sk-secretvalue" in p
        for p in G.secrets_problems(
            [("a", "키는 sk-secretvalue 이다")], key_values=["sk-secretvalue"]
        )
    ), "메시지에 키 값을 싣지 않음"


def test_skill_loader_validates_header(tmp_path):
    d = tmp_path / "s-a"
    d.mkdir()
    (d / "SKILL.md").write_text(
        '---\nname: s-a\ndescription: "설명: 값"\nmetadata:\n  version: 2\n---\n본문\n',
        encoding="utf-8",
    )
    sk = G.load_skill(tmp_path, "s-a")
    assert sk.version == 2 and sk.body == "본문" and len(sk.sha256) == 64
    (d / "SKILL.md").write_text(
        "---\nname: s-a\ndescription: x\nmetadata:\n  version: one\n---\n본문\n", encoding="utf-8"
    )
    with pytest.raises(G.GenError):
        G.load_skill(tmp_path, "s-a")
    with pytest.raises(G.GenError):
        G.load_skill(tmp_path, "missing")


def test_commit_free_helpers_quantiles():
    assert G.quantiles([1, 2, 3, 4], (0.5, 0.9)) == {"p50": 2, "p90": 4}
    assert G.quantiles([]) == {"p50": None, "p90": None}
    assert G.pct(1, 0) is None and G.pct(1, 4) == 0.25


# ───────────────────────────── 용도(purpose) 등록표 ─────────────────────────────


def test_purpose_closed_list_and_registry():
    assert G.check_purpose(None) is None and G.check_purpose("cpt") == "cpt"
    for name in ("sft", "rl", "bench"):
        with pytest.raises(G.GenError) as ei:
            G.check_purpose(name)
        assert ei.value.error == "purpose_not_open" and "아직 열지 않았습니다" in ei.value.message
    with pytest.raises(G.GenError) as ei:
        G.check_purpose("pretrain")
    assert ei.value.error == "param_invalid"
    spec = G.PurposeSpec("sft", lambda *a: [], lambda *a: [], (), "x", lambda *a, **k: {}, "t")
    with pytest.raises(G.GenError):
        G.register_purpose(spec)  # 열린 목록 밖의 이름은 등록도 못 함
    with pytest.raises(G.GenError):
        G.purpose_spec("sft")


def test_take_spread_round_robins_strata():
    from pmodel_rephrase import units as U

    items = [("a", 1), ("a", 2), ("a", 3), ("b", 4), ("c", 5), ("c", 6)]
    got = U.take_spread(items, 4, lambda x: x[0])
    assert got == [
        ("a", 1),
        ("a", 2),
        ("b", 4),
        ("c", 5),
    ]  # 층마다 하나씩 돈 뒤 둘째 바퀴, 입력 순서 유지
    assert U.take_spread(items, 99, lambda x: x[0]) == items
    assert items[:4] != got  # 옛 「앞 N개」와 다름 — 한 층 몰림 방지


def test_numnorm2_structure_numbers_and_native_numerals():
    """numnorm-2: 동그라미·항·호·글 안 목록 번호는 값이 아님(새 번호만 실패), 고유어 수사·단위 없는 수 짝짓기."""
    ok = FC.check_numbers
    assert not ok(
        "① 2이상의 과는 다음과 같다.1. 큰 부서2. 많은 부서",
        "제1항: 두 개 이상의 과 — 큰 부서, 많은 부서",
    ).failed
    assert not ok("23. 기타 사항", "제23호 기타 사항").failed
    assert not ok("세 명이 참여", "3명이 참여").failed
    assert not ok("벌금 100만 원", "벌금 백만 원").failed
    # 음성 대조: 새 구조 번호·바뀐 값은 잡힘
    assert ok("① 경찰은 할 수 있다.", "제4항에 따라 경찰은 할 수 있다.").failed
    assert ok("세 명이 참여", "4명이 참여").failed
    assert ok("금리 3.5%", "금리 3.6%").failed
    assert ok("5일 이내 3회", "5일 이내 2회").failed


def test_numnorm2_heading_and_table_row_numbers():
    """제목 번호·표 첫 칸 행 번호는 구조 번호, 다른 칸의 수는 값(바뀌면 잡힘)."""
    src = "### 5. KICS 사용\n\n| 1 | 내사중지 | 25 |\n| 2 | 내사종결 | 30 |\n"
    assert not FC.check_numbers(src, "5. KICS 사용: 1) 내사중지 25건, 2) 내사종결 30건").failed
    assert FC.check_numbers(src, src.replace("25", "26")).failed
    assert FC.check_numbers(src, src.replace("### 5.", "### 9.")).failed


# ───────────────────────────── fc-3 자연스러움(rp.fluency) ─────────────────────────────

FSRC = "제1조에 따라 신고를 하여야 한다. 신고는 서면으로 한다. 기한은 30일이다."


def _fl(out, src=FSRC, **kw):
    return FC.check_fluency(src, out, **kw)


def test_fluency_ids_and_version():
    assert FC.CHECKER_VERSION == "fc-10"
    assert FC.CHECK_IDS[-9:] == (
        "rp.fluency",
        "rp.conditions",
        "rp.table_rows",
        "rp.format_artifacts",
        "rp.hedges",
        "rp.legal_terms",
        "rp.structure_added",
        "rp.broken_chars",
        "rp.structured_keep",
    )
    assert [r.check for r in FC.run_checks(FSRC, FSRC, legal_quoted=False)] == list(FC.CHECK_IDS)


def test_fluency_a_foreign_script_hanja_and_kana():
    assert _fl("신고를 하여야 한다. 申告는 서면으로 한다.").failed  # 새 한자
    assert _fl("신고를 하여야 한다. これは 서면으로 한다.").failed  # 새 가나
    # 음성 대조: 원문과 한자 수가 같으면 통과, 더 많으면 탈락, 원문에 가나가 있으면 가나도 허용
    src = "신고(申告)를 하여야 한다. 서면(書面)으로 한다. 기한은 30일이다."
    assert not _fl("신고(申告)를 해야 한다. 서면(書面)으로 한다. 기한은 30일이다.", src).failed
    assert _fl("신고(申告)를 해야 한다. 서면(書面)으로 한다. 기한(期限)은 30일이다.", src).failed
    assert not _fl("ほん 신고를 해야 한다. 서면으로 한다.", "ほん 신고를 하여야 한다.").failed


def test_fluency_b_mixed_speech_level_and_quote_table_exemptions():
    mixed = "신고를 하여야 한다. 서면으로 한다. 기한은 30일입니다. 이를 따릅니다."
    r = _fl(mixed)
    assert r.failed and "b 어체 혼용" in r.detail
    # 음성 대조: 소수 1문장(<2)이면 통과 · 한 어체뿐이면 통과
    assert not _fl("신고를 하여야 한다. 서면으로 한다. 기한은 30일이다. 이를 따릅니다.").failed
    assert not _fl("신고를 하여야 합니다. 서면으로 합니다. 기한은 30일입니다.").failed
    # 「」 안 인용·표 줄·코드는 세지 않음
    quoted = "법은 「신고를 하여야 합니다. 이를 어기면 처벌합니다.」라고 정한다. 서면으로 한다. 기한은 30일이다."
    assert not _fl(quoted).failed
    table = "| 구분 | 내용입니다. |\n| 가 | 나입니다. |\n```\n실행합니다.\n```\n신고를 해야 한다. 서면으로 한다."
    assert not _fl(table).failed
    # 닫는 따옴표를 건너 문장 끝을 읽음 · 물음 합니다체
    assert FC.speech_level_counts('그는 "신고한다." 라고 했다. 기한은 언제입니까?') == {
        "handa": 1,
        "hamnida": 1,
    }


def test_fluency_c_expected_level():
    hamnida = "신고를 하여야 합니다. 서면으로 합니다. 기한은 30일입니다."
    assert not _fl(hamnida).failed  # 어체를 안 정하면 통과
    r = _fl(hamnida, speech_level="handa")
    assert r.failed and "c 기대 어체(한다체)" in r.detail
    assert not _fl(hamnida, speech_level="hamnida").failed
    assert _fl(FSRC, speech_level="hamnida").failed
    assert not _fl(FSRC, speech_level="handa").failed
    # 분류된 문장 3 개 미만이면 다수결을 믿지 않음
    assert not _fl("신고를 하여야 합니다. 서면으로 합니다.", speech_level="handa").failed


def test_fluency_d_repeated_sentence_and_source_repeat_exempt():
    rep = "신고는 반드시 서면으로 해야 하는 절차이다. 신고는 반드시 서면으로 해야 하는 절차이다. 기한은 30일이다."
    r = _fl(rep)
    assert r.failed and "d 반복 문장" in r.detail
    # 음성 대조: 원문이 그 문장을 두 번 가졌으면(부칙 반복) 통과 · 20자 미만 짧은 문장은 무시
    src2 = "이 법은 공포한 날부터 시행한다. 이 법은 공포한 날부터 시행한다. 기한은 30일이다."
    assert not _fl(src2, src2).failed
    assert not _fl("기한은 30일이다. 기한은 30일이다. 서면으로 한다.").failed
    # 파일럿 실측: 원문 부칙의 반복 문장을 표현만 조금 바꿔 되풀이한 것은 옮긴 반복(자카드 ≥ 0.5)이라 통과
    addenda = "이 규칙은 발령한 날부터 시행한다. " * 3 + "기한은 30일이다."
    moved = (
        "이 규칙은 발령한 날로부터 시행된다. 이 규칙은 발령한 날로부터 시행된다. 기한은 30일이다."
    )
    assert not _fl(moved, addenda).failed
    # 음성 대조: 원문에 반복이 없으면 같은 출력이 탈락 · 원문 반복과 닮지 않은 문장은 탈락
    assert "d 반복 문장" in _fl(moved, "이 규칙은 발령한 날부터 시행한다. 기한은 30일이다.").detail
    assert "d 반복 문장" in _fl(rep, addenda).detail
    # 공백 개수 차이는 같은 문장으로 셈
    assert _fl(
        "신고는 반드시  서면으로 해야 하는 절차이다. 신고는 반드시 서면으로 해야 하는 절차이다."
    ).failed


def test_fluency_skip_when_too_short_and_latin_is_report_only():
    assert _fl("신고를 해야 한다.").status == "skip"
    assert _fl("申告").failed, "너무 짧아도 a 신호가 있으면 탈락"
    out = "The MCP server 신고는 한다. 서면으로 한다."
    assert FC.fluency_signals(FSRC, out)["new_latin_words"] == 3
    assert not _fl(out).failed, "새 영문 낱말은 기록만(탈락 아님)"
    assert FC.fluency_signals(FSRC, FSRC) == {
        "foreign_script": 0,
        "mixed_level": 0,
        "wrong_level": 0,
        "repeated": 0,
        "new_latin_words": 0,
        "classified": 3,
        "handa": 3,
        "hamnida": 0,
    }


def test_fluency_negative_control_without_hamnida_detector(monkeypatch):
    """합니다체 판별을 끈 대역 → 합니다체 문장이 분류되지 않아 혼용을 놓침(기준 판은 잡음)."""
    two = "신고를 하여야 한다. 서면으로 한다. 기한은 30일입니다. 이를 따릅니다. 끝납니다."
    assert _fl(two).failed
    monkeypatch.setattr(FC, "_END_HAMNIDA", re.compile(r"(?!)"))
    assert not _fl(two).failed, "합니다체 판별을 끈 대역은 혼용을 놓침"


def test_judge_reason_unnatural_korean_allowed_and_in_skill():
    from pmodel_rephrase import units as U

    assert "unnatural_korean" in G.RJ_REASONS_V1 and "unnatural_korean" in G.QJ_REASONS_V1
    src = "원문 글이 여기에 있습니다 여러 문장으로"
    j = {
        "verdict": "fail",
        "reasons": ["unnatural_korean"],
        "quotes": [{"claim": "주장", "quote": "원문 글이 여기에 있습니다"}],
    }
    assert G.check_judge(j, src, G.RJ_REASONS_V1).outcome == "fail"
    assert G.check_judge({**j, "reasons": ["made_up"]}, src, G.RJ_REASONS_V1).outcome == "c2.parse"
    assert U.JUDGE_SCHEMA["properties"]["reasons"]["items"]["enum"][-2:] == [
        "unnatural_korean",
        "other",
    ]
    body = G.load_skill(U.SKILLS_DIR, "rj-base").body
    assert "unnatural_korean" in body and "어체 혼용" in body


def test_numnorm2_section_chapter_step_footnote_are_structure():
    """370조각 파일럿: 절 번호·장·단계·각주 표지·따옴표 앞 목록 번호는 구조 번호(새 번호만 실패)."""
    ok = FC.check_numbers
    assert not ok("연속체2.3.1. 비례의 원칙", "비례의 원칙").failed
    assert not ok('다음과 같다1. "경찰교육기관"이란', "경찰교육기관이란").failed
    assert not ok("가. (1단계 : 평가) 나. (2단계 : 판단)", "평가 단계와 판단 단계").failed
    assert not ok("제3장 개별 물리력", "개별 물리력").failed
    assert not ok("이후의 판례38)들은 의문을", "이후 판례들은 의문을").failed
    # 음성 대조: 새 절·단계 번호와 값 변경은 잡힘
    assert ok("2.3.1. 비례", "9.9.9. 비례").failed
    assert ok("3단계 이상", "5단계 이상").failed
    assert ok("금리 3.5%", "금리 3.6%").failed
