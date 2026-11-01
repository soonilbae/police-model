# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 12 선호 쌍 글자 기준(ingest.md §17.5) 독립 시험(test-engineer) — T40.

기대값은 §17.5 문안에서 이 파일이 따로 계산한다: 대상 하위(선호 모양)의 프롬프트(NFC)에서 글자(유니코드 일반 범주 L*)를 세어
냄 ⇔ 글자 수 ≥ 1 이고 허용 글자 비율 ≥ 0.5. 허용 글자는 languages_allowed 에서 유도(kor·ko → 한글 블록, eng·en → 라틴 블록).
글자 없음·비율 미만은 등록만. 대응표 밖 값이 목록에 있으면 param_not_applicable.
"""

from __future__ import annotations

import unicodedata
from typing import Any

import pytest
import v9_lib as V
import v11_lib as X

KEY = "hf_smoltalk2_qwen3"
SUB = "tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think"
PREF_REL = "instruct/smol/" + V.MK.SMOL_PREF
_m = V.MK._m

# 독립 오라클(문안 그대로 — 제품 함수를 쓰지 않는다)
HANGUL = [(0x1100, 0x11FF), (0x3130, 0x318F), (0xA960, 0xA97F), (0xAC00, 0xD7A3), (0xD7B0, 0xD7FF)]
LATIN = [
    (0x41, 0x5A),
    (0x61, 0x7A),
    (0xC0, 0x24F),
    (0x1E00, 0x1EFF),
    (0xFF21, 0xFF3A),
    (0xFF41, 0xFF5A),
]
SCRIPT = {"kor": HANGUL, "ko": HANGUL, "eng": LATIN, "en": LATIN}


def judge(prompt: str, allowed: list[str]) -> tuple[bool, str]:
    """(냄 여부, 갈래) — 갈래 emit | no_letters | below_ratio."""
    ranges = [r for a in allowed for r in SCRIPT[a]]
    letters = [
        c for c in unicodedata.normalize("NFC", prompt) if unicodedata.category(c).startswith("L")
    ]
    if not letters:
        return False, "no_letters"
    ok = sum(1 for c in letters if any(lo <= ord(c) <= hi for lo, hi in ranges))
    return (ok / len(letters) >= 0.5), ("emit" if ok / len(letters) >= 0.5 else "below_ratio")


PROMPTS: list[str] = [
    "안녕하세요 질문입니다",  # 1 한글 → 냄
    "What is love?",  # 2 라틴 → 냄
    "Привет как дела",  # 3 키릴 → 등록만(below)
    "12345 !!! ??",  # 4 글자 없음 → 등록만(no_letters)
    "ab вг",  # 5 라틴 2 + 키릴 2 = 정확히 0.5 → 냄
    "ab вгд",  # 6 2/5 = 0.4 → 등록만
    "ㄱㄴㄷ 가나다 abc",  # 7 호환 자모(U+3131…)도 한글 블록, 한글+라틴 합산 → 냄
    "Café déjà vu",  # 8 강세 라틴(U+00E9) → 라틴 블록 → 냄
    "ＡＢＣ ｄｅｆ",  # 9 전각 라틴 → 냄
    "",  # 10 빈 프롬프트 → 글자 없음 → 등록만
    unicodedata.normalize(
        "NFD", "한글 프롬프트 NFD"
    ),  # 11 NFD → NFC 로 맞춘 뒤 판정(조합 자모는 U+1100 블록이라 NFC 전이어도 한글) → 냄
    "你好 世界 text",  # 12 한자 4 + 라틴 4 = 0.5 → 냄
    "你好吗 世界 ab",  # 13 한자 5 + 라틴 2 → 0.29 → 등록만
]


def pref_rows(prompts: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "prompt": p,
            "chosen": [_m("user", p), _m("assistant", "선택")],
            "rejected": [_m("user", p), _m("assistant", "거절")],
            "chat_template_kwargs": V.MK.KW,
            "source": "p",
        }
        for p in prompts
    ]


def build(base, prompts=PROMPTS):
    """실제 배선과 같은 짝: aya 하위는 language_index(합성 Aya 색인) · 선호 하위는 language_script_subsets. 선호 파일만 이 시험의 프롬프트로 바꾼다."""
    import pyarrow as pa
    import test_v11_language_index as LI

    c, idx = LI.build(base)
    pref_schema = pa.schema(
        [
            ("chosen", V.MK.MSG_TYPE),
            ("rejected", V.MK.MSG_TYPE),
            ("prompt", pa.string()),
            ("chat_template_kwargs", V.MK.KW_TYPE),
            ("source", pa.string()),
        ]
    )
    V.MK.write_parquet(c / PREF_REL, pref_rows(prompts), schema=pref_schema, row_group_size=4)
    return c, idx


def pref_ids(r) -> set[int]:
    pre = f"qa:{KEY}:{V.MK.SMOL_PREF}:"
    return {int(x["id"][len(pre) :]) for x in V.recs(r) if x["id"].startswith(pre)}


_RUNS: dict[tuple, Any] = {}


def run(allowed=("kor", "eng"), subsets=(SUB,)):
    k = (tuple(allowed), tuple(subsets))
    if k not in _RUNS:
        c, idx = build(V.fresh_dir("t40"))
        over = {
            "languages_allowed": list(allowed),
            "language_index": idx,
            "language_script_subsets": list(subsets),
        }
        _RUNS[k] = V.ok(V.run(KEY, corp=c, over=over, tag="t40" + str(k)), "T40")
    return _RUNS[k]


def test_oracle_hand_check():
    exp = {i + 1: judge(p, ["kor", "eng"]) for i, p in enumerate(PROMPTS)}
    emit = {i for i, (ok, _b) in exp.items() if ok}
    assert emit == {1, 2, 5, 7, 8, 9, 11, 12}, emit
    assert [exp[i][1] for i in (3, 6, 13)] == ["below_ratio"] * 3 and [
        exp[i][1] for i in (4, 10)
    ] == ["no_letters"] * 2


def test_t40_pairs_are_emitted_exactly_by_the_letter_rule():
    r = run()
    exp = {i + 1: judge(p, ["kor", "eng"]) for i, p in enumerate(PROMPTS)}
    want = {i for i, (ok, _b) in exp.items() if ok}
    got = pref_ids(r)
    print("낸 선호 쌍:", sorted(got), "기대:", sorted(want))
    assert got == want, f"빠짐 {sorted(want - got)} · 넘침 {sorted(got - want)}"


def test_t40_measure_counts_and_ledger():
    r = run()
    exp = [judge(p, ["kor", "eng"]) for p in PROMPTS]
    qs = V.measures(r, "qa")["ingest.qa_language_script"]
    print("qa_language_script =", qs)
    assert qs == {
        "records_judged": len(PROMPTS),
        "no_letters": sum(1 for _o, b in exp if b == "no_letters"),
        "below_ratio": sum(1 for _o, b in exp if b == "below_ratio"),
        "emitted": sum(1 for o, _b in exp if o),
    }, qs
    n_drop = len(PROMPTS) - qs["emitted"]
    # 같은 칸(records_language_register_only)에 aya 하위의 색인 판정 몫(test_v11_language_index 의 기대)이 함께 든다
    import test_v11_language_index as LI

    idx_drop = sum(
        1 for _i, (ok, _b) in LI.oracle(LI.IDX_ROWS_1 + LI.IDX_ROWS_2, LI.ALLOWED).items() if not ok
    )
    assert V.measures(r, "qa")["ingest.records_language_register_only"] == n_drop + idx_drop
    assert (
        V.measures(r, "qa")["ingest.ledger"]["records_excluded"]["register_only_language"]
        == n_drop + idx_drop
    )
    assert not V.oracle_problems(r), V.oracle_problems(r)
    assert V.measures(r, "raw")["ingest.qa_language_script"] is None, (
        "qa 쪽 measure 는 raw 에서 null"
    )


def test_t40_only_the_target_subset_is_judged():
    """대상 하위가 아닌 하위(SFT aya·등록만 하위)는 글자 판정 대상이 아니다 — judged 에 섞이지 않는다."""
    r = run()
    assert V.measures(r, "qa")["ingest.qa_language_script"]["records_judged"] == len(PROMPTS)
    # SFT aya 하위는 언어 색인이 판정한다(글자 판정이 아님): 그 몫은 test_v11_language_index 의 기대와 같다
    import test_v11_language_index as LI

    want = {i for i, (ok, _b) in LI.oracle(LI.IDX_ROWS_1 + LI.IDX_ROWS_2, LI.ALLOWED).items() if ok}
    assert LI.aya_rec_rows(r) == want, "SFT aya 하위가 글자 판정으로 줄거나 늘었음"


def test_t40_allowed_list_derives_the_allowed_scripts():
    r = run(allowed=("kor",))
    exp = {i + 1: judge(p, ["kor"]) for i, p in enumerate(PROMPTS)}
    want = {i for i, (ok, _b) in exp.items() if ok}
    assert 2 not in want and 1 in want
    assert pref_ids(r) == want
    r2 = run(allowed=("en", "ko"))  # 동의어(ko·en)도 같은 글자 종류
    assert pref_ids(r2) == pref_ids(run())


def test_t40_allowed_value_outside_the_table_is_param_not_applicable():
    c, idx = build(V.fresh_dir("t40_neg"))
    out = X.fresh("t40_neg")
    p = X.mkparams(
        KEY,
        sample={"files": 1},
        languages_allowed=["kor", "deu"],
        language_index=idx,
        language_script_subsets=[SUB],
    )
    r = X.go(KEY, c, out, p)
    errs = X.failure_errors(out, KEY)
    print("대응표 밖 값 →", r.returncode, errs)
    assert r.returncode == 2 and "param_not_applicable" in errs


@pytest.mark.parametrize(
    ("over", "why"),
    [
        ({"language_script_subsets": [SUB]}, "languages_allowed 없이"),
        (
            {"languages_allowed": ["kor", "eng"], "language_script_subsets": ["no_such_subset"]},
            "모르는 하위",
        ),
    ],
)
def test_t40_pair_conditions(over, why):
    c, idx = build(V.fresh_dir("t40_pair"))
    out = X.fresh("t40_pair")
    r = X.go(KEY, c, out, X.mkparams(KEY, sample={"files": 1}, language_index=idx, **over))
    errs = X.failure_errors(out, KEY)
    print(why, "→", r.returncode, errs)
    assert r.returncode == 2 and errs & {"param_not_applicable", "param_invalid"}, why


def test_t40_script_subsets_on_another_adapter_is_not_applicable():
    corp, _ = V.corpus("hf_aya")
    out = X.fresh("t40_other")
    r = X.go(
        "hf_aya",
        corp,
        out,
        X.mkparams(
            "hf_aya", sample={"files": 1}, languages_allowed=["kor"], language_script_subsets=[SUB]
        ),
    )
    assert r.returncode == 2 and "param_not_applicable" in X.failure_errors(out, "hf_aya")


def test_t40_tampering_is_caught_by_item_closure(tmp_path):
    import copy

    r = run()
    # (a) 낸 기록 하나를 지움 (b) 등록만이어야 할 프롬프트(3번 — 키릴)의 기록을 끼움
    sc = V.scratch(r, tmp_path / "a")
    V.rewrite_shards(
        sc["qa"],
        "records",
        lambda rows: rows.remove(next(x for x in rows if x["id"].endswith(f"{V.MK.SMOL_PREF}:1"))),
    )
    probs = V.postcheck("qa", sc["qa"], r, sc)
    print("기록 삭제 →", [p[:100] for p in probs][:2])
    assert any("qa_item_closure" in p for p in probs), probs

    sc2 = V.scratch(r, tmp_path / "b")

    def add(rows):
        src = next(x for x in rows if x["id"].endswith(f"{V.MK.SMOL_PREF}:1"))
        dup = copy.deepcopy(src)
        dup["id"] = f"qa:{KEY}:{V.MK.SMOL_PREF}:3"
        rows.append(dup)

    V.rewrite_shards(sc2["qa"], "records", add)
    probs2 = V.postcheck("qa", sc2["qa"], r, sc2)
    assert any("qa_item_closure" in p for p in probs2), probs2
    sc3 = V.scratch(r, tmp_path / "c")
    V.set_measure(
        sc3["qa"], "ingest.qa_language_script", lambda d: {**d, "below_ratio": d["below_ratio"] + 1}
    )
    probs3 = V.postcheck("qa", sc3["qa"], r, sc3)
    assert probs3, "measure 변조가 통과함"
