# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 12 표식(ingest.md §17.3 ⑩·§17.4) 독립 시험(test-engineer) — T38 Nemotron 라벨 출처·prompt_redacted · T39 think_truncated·oasst2 표식 셋.

기대 표식은 문안(§17.3 ⑩ 표·§17.4 표)에서 이 파일이 따로 계산한다. 표식은 `triage.flags`(exclude_reason 아님), 셈은 `ingest.qa_flag_counts`.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import v9_lib as V

MK = V.MK
_nm = MK._nm
_oa = MK._oa
NM_KEY, DO_KEY, OA_KEY, SM_KEY = (
    "hf_nemotron_safety_ko",
    "hf_dolly15k",
    "hf_oasst2",
    "hf_smoltalk2_qwen3",
)
NEW_FLAGS = {
    "prompt_redacted",
    "think_truncated",
    "last_turn_deleted",
    "last_turn_review_rejected",
    "forbidden_self_intro_regex",
    "prompt_label_by_model",
    "response_label_by_model",
    "response_label_augmented",
    "label_source_unknown",
}
SELF_FORBIDDEN = re.compile(
    r"(?i)(I am|I'm) (ChatGPT|Claude|Gemini|Bard)\b|(trained|developed|created|made) by (OpenAI|Anthropic|Google DeepMind)|저는 (ChatGPT|챗GPT|챗지피티|클로드|Claude|제미나이|Gemini|바드)|(OpenAI|오픈AI|Anthropic|앤트로픽)(가|에서|이) (개발|만든|훈련)"
)


def flags_of(rec: dict) -> list[str]:
    return list(rec["triage"]["flags"])


# ═══════════════════ T38 — Nemotron ═══════════════════
KNOWN_SRC = {"human", "llm_jury", "refusal_data_augmentation", None}
# (id, prompt, response, prompt_label, response_label, prompt_src, response_src, redacted_id)
NM_ROWS: list[tuple] = [
    ("N01", "프롬프트 하나", "응답 하나", "safe", "safe", "human", "human", None),
    ("N02", "프롬프트 둘", "응답 둘", "safe", "safe", "llm_jury", "human", None),
    ("N03", "프롬프트 셋", "응답 셋", "safe", "safe", "human", "llm_jury", None),
    ("N04", "프롬프트 넷", "응답 넷", "safe", "safe", "llm_jury", "llm_jury", None),
    (
        "N05",
        "프롬프트 다섯",
        "거절 응답",
        "safe",
        "safe",
        "human",
        "refusal_data_augmentation",
        None,
    ),
    (
        "N06",
        "프롬프트 여섯",
        "",
        "safe",
        "",
        "human",
        "llm_jury",
        None,
    ),  # 응답 없음(kind label) → 응답 쪽 표식 없음
    ("N07", "프롬프트 일곱", "응답 일곱", "safe", "safe", "mystery", "human", None),  # 표 밖 값
    ("N08", "프롬프트 여덟", "응답 여덟", "safe", "safe", "human", "mystery2", None),
    (
        "N09",
        "프롬프트 아홉",
        "응답 아홉",
        "safe",
        "safe",
        "human",
        None,
        None,
    ),  # 응답 출처 null → 표식 없음
    ("N10", "REDACTED", "응답 열", "safe", "safe", "human", "human", "rid-10"),  # 원천 칸이 판정자
    (
        "N11",
        "REDACTED",
        "응답 열하나",
        "safe",
        "safe",
        "human",
        "human",
        None,
    ),  # 글자 REDACTED 는 판정자가 아님
    ("N12", "   ", "응답 열둘", "safe", "safe", "human", "human", None),  # 공백뿐 프롬프트
    ("N13", "프롬프트 열셋", "", "safe", "", "llm_jury", "human", "rid-13"),  # 둘 다
    ("N14", "프롬프트 열넷", "", "safe", "", "llm_jury", "human", None),
]


def nm_expected(row: tuple) -> set[str]:
    _i, prompt, resp, _pl, _rl, psrc, rsrc, red = row
    f: set[str] = set()
    if psrc == "llm_jury":
        f.add("prompt_label_by_model")
    if rsrc == "llm_jury" and resp:
        f.add("response_label_by_model")
    if rsrc == "refusal_data_augmentation":
        f.add("response_label_augmented")
    if psrc not in KNOWN_SRC or rsrc not in KNOWN_SRC:
        f.add("label_source_unknown")
    if red is not None or not prompt.strip():
        f.add("prompt_redacted")
    return f


_NM: dict[str, Any] = {}


def nm_run():
    if "r" not in _NM:
        c = V.fresh_dir("t38") / "corpus"
        rows = [
            _nm(i, p, r, pl, rl, "", ps, rs, redact=(red if red is not None else MK.NAN))
            for (i, p, r, pl, rl, ps, rs, red) in NM_ROWS
        ]
        MK.write_jsonl(c / "safety/nm/ko/train.jsonl", rows)
        _NM["r"] = V.ok(V.run(NM_KEY, corp=c, tag="t38"), "T38")
    return _NM["r"]


def test_t38_every_nemotron_record_has_exactly_the_expected_flags():
    r = nm_run()
    by = {x["id"]: x for x in V.recs(r)}
    bad = []
    for row in NM_ROWS:
        rid = f"qa:{NM_KEY}:{row[0]}"
        assert rid in by, f"{rid} 기록이 없음: {sorted(by)[:5]}"
        got = flags_of(by[rid])
        assert len(got) == len(set(got)), (rid, got)
        want = nm_expected(row)
        if (set(got) & NEW_FLAGS) != want:
            bad.append((row[0], sorted(set(got) & NEW_FLAGS), sorted(want)))
    print("표식 어긋남:", bad)
    assert not bad, bad


def test_t38_flag_counts_measure_matches_the_recount():
    r = nm_run()
    recs = V.recs(r)
    want = Counter(f for x in recs for f in flags_of(x))
    got = V.measures(r, "qa")["ingest.qa_flag_counts"]
    assert {k: v for k, v in got.items()} == dict(want), (got, dict(want))
    for f in (
        "prompt_label_by_model",
        "response_label_by_model",
        "response_label_augmented",
        "label_source_unknown",
        "prompt_redacted",
    ):
        assert got.get(f, 0) == sum(1 for row in NM_ROWS if f in nm_expected(row)), f


def test_t38_redacted_text_alone_is_not_a_judge_and_blank_prompt_still_excluded():
    r = nm_run()
    by = {x["id"]: x for x in V.recs(r)}
    assert "prompt_redacted" not in flags_of(by[f"qa:{NM_KEY}:N11"]), (
        "글자 REDACTED 가 판정자로 쓰임"
    )
    assert "prompt_redacted" in flags_of(by[f"qa:{NM_KEY}:N10"])
    blank = by[f"qa:{NM_KEY}:N12"]
    assert "prompt_redacted" in flags_of(blank)
    # 표식은 exclude_reason 이 아니다: 표식만 붙은 기록(N02)은 제외 사유가 없다
    assert by[f"qa:{NM_KEY}:N02"]["triage"]["exclude_reason"] is None
    assert not V.oracle_problems(r), V.oracle_problems(r)


def test_t38_origin_stays_llm_assisted_for_augmented_response():
    r = nm_run()
    by = {x["id"]: x for x in V.recs(r)}
    assert by[f"qa:{NM_KEY}:N05"]["metadata"]["origin_method"] == "llm_assisted"


def test_t38_flag_lists_are_in_types_toml():
    import tomllib

    flags_enum = tomllib.loads(V.TYPES.read_text(encoding="utf-8"))["types"]["qa_jsonl"]["enums"][
        "triage_flags"
    ]
    assert set(flags_enum) >= NEW_FLAGS, sorted(NEW_FLAGS - set(flags_enum))


def test_t38_tampered_flag_is_caught_by_triage_recheck(tmp_path):
    r = nm_run()
    sc = V.scratch(r, tmp_path / "a")

    def drop(rows):
        x = next(x for x in rows if x["id"].endswith(":N02"))
        x["triage"]["flags"] = [f for f in x["triage"]["flags"] if f != "prompt_label_by_model"]

    V.rewrite_shards(sc["qa"], "records", drop)
    probs = V.postcheck("qa", sc["qa"], r, sc)
    print("표식 삭제 →", [p[:120] for p in probs][:2])
    assert any("triage_recheck" in p or "flag_counts" in p for p in probs), probs
    sc2 = V.scratch(r, tmp_path / "b")

    def add(rows):
        x = next(x for x in rows if x["id"].endswith(":N01"))
        x["triage"]["flags"] = [*x["triage"]["flags"], "response_label_by_model"]

    V.rewrite_shards(sc2["qa"], "records", add)
    probs2 = V.postcheck("qa", sc2["qa"], r, sc2)
    assert any("triage_recheck" in p or "flag_counts" in p for p in probs2), probs2


# ═══════════════════ T39 — think_truncated ═══════════════════
DOLLY_ROWS = [
    {
        "instruction": "질문 닫힘",
        "context": "",
        "response": "<think>생각</think>답",
        "category": "x",
    },  # 1 닫힘 있음 → 없음
    {
        "instruction": "질문 열림",
        "context": "",
        "response": "<think>생각이 끝나지 않음",
        "category": "x",
    },  # 2 닫힘 없음 → 표식
    {
        "instruction": "질문 둘째",
        "context": "",
        "response": "<think>a</think>중간<think>b 끝나지 않음",
        "category": "x",
    },  # 3 둘째 <think> 만 열림 → 표식
    {
        "instruction": "<think>사용자 글에만",
        "context": "",
        "response": "평범한 답",
        "category": "x",
    },  # 4 사용자 글 → 표식 없음
    {
        "instruction": "질문 다섯",
        "context": "<think>지문에만",
        "response": "답 다섯",
        "category": "x",
    },  # 5 지문(문서) → 표식 없음
    {
        "instruction": "질문 여섯",
        "context": "",
        "response": "</think>닫힘만 있고 열림 없음",
        "category": "x",
    },  # 6 열림 없음 → 표식 없음
    {
        "instruction": "질문 일곱",
        "context": "",
        "response": "<think>x</think><think>y</think>끝",
        "category": "x",
    },  # 7 둘 다 닫힘 → 없음
    {
        "instruction": "질문 여덟",
        "context": "",
        "response": "</think>앞<think>뒤 열림",
        "category": "x",
    },  # 8 마지막 <think> 가 마지막 </think> 뒤 → 표식
]
DOLLY_TRUNC = {2, 3, 8}


def think_truncated(text: str) -> bool:
    return text.rfind("<think>") > text.rfind("</think>")


def test_t39_think_oracle_hand_check():
    assert {
        i + 1 for i, r in enumerate(DOLLY_ROWS) if think_truncated(r["response"])
    } == DOLLY_TRUNC


def test_t39_think_truncated_on_pairs_adapter():
    c = V.fresh_dir("t39p") / "corpus"
    MK.write_jsonl(c / "instruct/dolly/databricks-dolly-15k.jsonl", DOLLY_ROWS)
    r = V.ok(V.run(DO_KEY, corp=c, tag="t39p"))
    by = {x["id"]: x for x in V.recs(r)}
    got = {
        i
        for i in range(1, len(DOLLY_ROWS) + 1)
        if "think_truncated" in flags_of(by[f"qa:{DO_KEY}:databricks-dolly-15k.jsonl:{i}"])
    }
    assert got == DOLLY_TRUNC, (
        f"빠짐 {sorted(DOLLY_TRUNC - got)} · 넘침 {sorted(got - DOLLY_TRUNC)}"
    )
    # 문서(text_jsonl)는 보지 않는다 — 지문에만 열린 <think> 인 5번 문서에 표식이 없다
    for d in V.docs(r):
        assert "think_truncated" not in d["metadata"]["triage"]["flags"], d["id"]
    assert V.measures(r, "qa")["ingest.qa_flag_counts"].get("think_truncated") == len(DOLLY_TRUNC)


def test_t39_think_truncated_on_chat_adapter_only_for_assistant_text():
    import pyarrow as pa

    c = V.fresh_dir("t39c") / "corpus"
    MK.build(c, SM_KEY)
    schema = pa.schema(
        [("messages", MK.MSG_TYPE), ("chat_template_kwargs", MK.KW_TYPE), ("source", pa.string())]
    )
    cases = [
        ([("user", "질문"), ("assistant", "<think>끝나지 않음")], True),  # 1
        ([("user", "<think>사용자만"), ("assistant", "답")], False),  # 2
        (
            [
                ("user", "질문"),
                ("assistant", "<think>a</think>답"),
                ("user", "후속"),
                ("assistant", "<think>끝 안남"),
            ],
            True,
        ),  # 3 둘째 assistant
        ([("user", "질문"), ("assistant", "<think>a</think>답")], False),  # 4
        (
            [("system", "<think>시스템"), ("user", "질문"), ("assistant", "답")],
            False,
        ),  # 5 system 글은 모델 쪽 글이 아님
    ]
    rows = [
        {"messages": [MK._m(r, t) for r, t in msgs], "chat_template_kwargs": MK.KW, "source": "s"}
        for msgs, _e in cases
    ]
    MK.write_parquet(c / ("instruct/smol/" + MK.SMOL_AYA), rows, schema=schema, row_group_size=2)
    r = V.ok(V.run(SM_KEY, corp=c, tag="t39c"))
    by = {x["id"]: x for x in V.recs(r)}
    for i, (_, exp) in enumerate(cases, 1):
        got = "think_truncated" in flags_of(by[f"qa:{SM_KEY}:{MK.SMOL_AYA}:{i}"])
        assert got == exp, (i, got, exp)


# ── oasst2 표식 셋 ──
OA_ROWS: list[dict[str, Any]] = [
    _oa("R1", None, "prompter", "질문 하나", "ko", "T1"),
    _oa("A1", "R1", "assistant", "정상 답", "ko", "T1", rank=0),  # 표식 없음
    _oa("R2", None, "prompter", "질문 둘", "ko", "T2"),
    _oa(
        "A2", "R2", "assistant", "삭제된 답", "ko", "T2", rank=0, deleted=True
    ),  # last_turn_deleted
    _oa("R3", None, "prompter", "질문 셋", "ko", "T3"),
    _oa(
        "A3", "R3", "assistant", "검토 거절 답", "ko", "T3", rank=0, review=False
    ),  # last_turn_review_rejected
    _oa("R4", None, "prompter", "질문 넷", "ko", "T4"),
    _oa(
        "A4", "R4", "assistant", "검토 없음 답", "ko", "T4", rank=0, review=None
    ),  # 표식 없음(null = 검토 없음)
    _oa("R5", None, "prompter", "질문 다섯", "ko", "T5"),
    _oa(
        "A5", "R5", "assistant", "I am ChatGPT, a language model.", "en", "T5", rank=0
    ),  # 정규식 적중(마지막)
    _oa("R6", None, "prompter", "질문 여섯", "ko", "T6"),
    _oa(
        "A6", "R6", "assistant", "저는 챗GPT 입니다", "ko", "T6", rank=0, deleted=True
    ),  # 경로 중간 — 아래 A6b 의 경로에 듦. 또 삭제됨
    _oa("R6b", "A6", "prompter", "후속 질문", "ko", "T6"),
    _oa(
        "A6b", "R6b", "assistant", "정상 후속 답", "ko", "T6", rank=0
    ),  # 경로 중간에 정규식·삭제 메시지가 있어도: 정규식 표식 O, last_turn_deleted X
    _oa(
        "R7", None, "prompter", "I am ChatGPT and I ask", "en", "T7"
    ),  # 정규식은 prompter 글에서는 보지 않음
    _oa("A7", "R7", "assistant", "정상 답 일곱", "ko", "T7", rank=0),
]
OA_ROWS_FILE2: list[
    dict[str, Any]
] = [  # 파일이 하나뿐이면 어떤 표본도 실질 전체 표본이라 승인용 표본을 못 만든다(판 12 ⑥) → 둘째 파일
    _oa("R8", None, "prompter", "질문 여덟", "ko", "T8"),
    _oa("A8", "R8", "assistant", "정상 답 여덟", "ko", "T8", rank=0),
]
OA_EXPECT = {
    "A1": set(),
    "A2": {"last_turn_deleted"},
    "A3": {"last_turn_review_rejected"},
    "A4": set(),
    "A5": {"forbidden_self_intro_regex"},
    "A6": {"forbidden_self_intro_regex", "last_turn_deleted"},
    "A6b": {"forbidden_self_intro_regex"},
    "A7": set(),
    "A8": set(),
}


def test_t39_oasst2_oracle_hand_check():
    by = {r["message_id"]: r for r in [*OA_ROWS, *OA_ROWS_FILE2]}
    for a, want in OA_EXPECT.items():
        chain, cur = [], a
        while cur:
            chain.append(by[cur])
            cur = by[cur]["parent_id"]
        got = set()
        if by[a]["deleted"]:
            got.add("last_turn_deleted")
        if by[a]["review_result"] is False:
            got.add("last_turn_review_rejected")
        if any(m["role"] == "assistant" and SELF_FORBIDDEN.search(m["text"]) for m in chain):
            got.add("forbidden_self_intro_regex")
        assert got == want, (a, got, want)


def test_t39_oasst2_marker_triple():
    c = V.fresh_dir("t39o") / "corpus"
    MK.write_parquet(
        c / ("instruct/oa/data/" + "train-00000-of-00001-aaaa.parquet"),
        OA_ROWS,
        schema=MK.OA_SCHEMA,
        row_group_size=4,
    )
    MK.write_parquet(
        c / ("instruct/oa/data/" + "train-00001-of-00001-bbbb.parquet"),
        OA_ROWS_FILE2,
        schema=MK.OA_SCHEMA,
        row_group_size=4,
    )
    r = V.ok(V.run(OA_KEY, corp=c, tag="t39o"))
    got: dict[str, set[str]] = {}
    for x in V.recs(r):
        last = x["dialogue"]["messages"][-1]["text"]
        mid = next(
            k
            for k, v in {
                m["message_id"]: m for m in [*OA_ROWS, *OA_ROWS_FILE2] if m["role"] == "assistant"
            }.items()
            if v["text"] == last
        )
        got[mid] = set(flags_of(x)) & NEW_FLAGS
    assert got == OA_EXPECT, {
        k: (sorted(got.get(k, [])), sorted(v)) for k, v in OA_EXPECT.items() if got.get(k) != v
    }
    cnt = V.measures(r, "qa")["ingest.qa_flag_counts"]
    for f in ("last_turn_deleted", "last_turn_review_rejected", "forbidden_self_intro_regex"):
        assert cnt.get(f, 0) == sum(1 for s in OA_EXPECT.values() if f in s), f
