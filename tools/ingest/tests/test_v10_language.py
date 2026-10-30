# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문장, 제품 모듈 늦게 import, print 는 음성 대조 출력 증거
"""ingest 계약 판 10(ingest.md §15) 시험 ① — 언어 허용 목록 `languages_allowed`(T11·T12·T13·T17) (test-engineer).

기대값은 v10_lib 의 합성 입력 행에서 §15.2 문안대로 따로 계산한다(제품 함수를 판정에 쓰지 않는다).
  T11 Aya 꼴: language_code ∈ 목록인 행만 기록 · 장부 register_only_language · 보존식 · raw 행 그대로
  T12 oasst2 꼴: assistant 마다 **경로의 모든 발화** lang ∈ 목록 — 중간 발화 하나만 밖이어도 대화 제외
  T13 음성 대조: 적용 불가 어댑터·빈 목록·잘못된 꼴 · 목록 밖 언어가 기록으로 새면 qa_item_closure 가 잡음 · 장부·measure 조작이 ledger_closure 에 잡힘
  T17 oasst2 경로 대조: 경로 안 같은 길이 두 발화의 순서·내용 바꿔치기 → qa_item_closure(회차 1 xfail 탐침의 통과판)
오류·검사 이름은 tool.toml 에서 grep 한 것(param_not_applicable·param_invalid·params.adapter_applicability·params.schema·inputs.schema_probe·
ingest.qa_item_closure·ingest.ledger_closure)만 쓴다. 짝 대조: 모든 음성은 같은 준비에서 옳은 입력·손대지 않은 산출물은 통과함을 함께 본다.
"""

from __future__ import annotations

import json

import pytest
import v9_lib as V
import v10_lib as W

AY, OA = W.AY, W.OA
CLEAN_NAMES = (
    "artifact.files_listed",
    "artifact.resolved_config",
)  # 사본 변조가 일으키는 부수 실패(이 시험의 관심 밖)


def _rel(path: str, key: str) -> str:
    return V.rel_of(path, V.MK.SOURCES[key]["location"])


# ═══════════════════ T11 — Aya 꼴 ═══════════════════
@pytest.fixture(scope="module")
def aya_f():
    return V.ok(W.run("aya", over={"languages_allowed": W.ALLOWED_AYA}), "aya 언어 거름")


@pytest.fixture(scope="module")
def aya_all():
    return V.ok(W.run("aya"), "aya 거르지 않음")


def _aya_ids(allowed: list[str] | None) -> set[str]:
    return {
        f"qa:{AY}:{_rel(p, AY)}:{pos}"
        for p, pos, row in W.aya_rows()
        if allowed is None or W.aya_in_list(row, allowed)
    }


def test_t11_filtered_records_are_exactly_the_in_list_rows(aya_f):
    """기록 = 언어 값이 목록 안인 행 다섯. id 의 위치는 원천 파일 안 위치 그대로(거른 뒤 다시 매기지 않음 — 거르는 설정을 바꿔도 같은 행은 같은 id)."""
    got = W.rec_ids(aya_f)
    want = _aya_ids(W.ALLOWED_AYA)
    assert got == want, f"더 {sorted(got - want)} / 덜 {sorted(want - got)}"
    assert len(want) == 5 and len(W.aya_rows()) == 8
    langs = {r["metadata"]["src"]["language_code"] for r in V.recs(aya_f)}
    assert langs == set(W.ALLOWED_AYA), f"목록 밖 언어가 기록으로 샘: {langs}"


def test_t11_unfiltered_control_emits_all_eight_rows(aya_all):
    """짝 대조: languages_allowed 가 없으면(null) 여덟 행 모두 — 위 시험이 「거름 때문에 줄었다」를 보임."""
    assert W.rec_ids(aya_all) == _aya_ids(None)
    assert len(W.rec_ids(aya_all)) == 8
    for kind in ("raw", "text", "qa"):
        assert V.measures(aya_all, kind)["ingest.records_language_register_only"] is None, (
            f"{kind}: languages_allowed = null 인데 measure 가 null 이 아님(없음 ≠ 0)"
        )


def test_t11_raw_rows_unchanged_by_language_filter(aya_f, aya_all):
    """raw 행은 언어를 보지 않는다 — 거르든 안 거르든 같은 행·exclude_reason 없음(한 파일에 언어가 섞여 파일 단위 표시는 거짓이 됨)."""
    a, b = V.raw_rows(aya_f), V.raw_rows(aya_all)
    assert len(a) == len(b) == 2
    assert a == b, "언어 거름이 raw 행을 바꿈"
    assert all(not x.get("exclude_reason") for x in a), [x.get("exclude_reason") for x in a]


def test_t11_ledgers_close_and_name_the_language_reason(aya_f):
    """장부: text·qa 의 records_excluded.register_only_language = 밖 수(3), raw 는 0. ② 보존식이 text·qa 에서 닫힘."""
    lq, lt, lr = W.led(aya_f, "qa"), W.led(aya_f, "text"), W.led(aya_f, "raw")
    assert lq["records_read"] == lt["records_read"] == lr["records_read"] == 8
    assert lq["records_excluded"]["register_only_language"] == 3, lq
    assert lt["records_excluded"]["register_only_language"] == 3, lt
    assert lr["records_excluded"].get("register_only_language", 0) == 0, lr
    assert lq["records_emitted"] == 5 and lq["records_without_output"] == 0, lq
    assert lq["units_emitted"] == {"qa_records": 5}
    for k, led in (("qa", lq), ("text", lt), ("raw", lr)):
        assert led["records_read"] == (
            sum(led["records_excluded"].values())
            + led["records_emitted"]
            + led["records_without_output"]
        ), (k, led)
        assert not W.ledger_problems(led), (k, W.ledger_problems(led))
    # measure 쪽: text·qa = 밖 수, raw = 0(없음 아님)
    assert V.measures(aya_f, "qa")["ingest.records_language_register_only"] == 3
    assert V.measures(aya_f, "text")["ingest.records_language_register_only"] == 3
    assert V.measures(aya_f, "raw")["ingest.records_language_register_only"] == 0


def test_t11_qa_record_closure_includes_language_column(aya_f):
    """③ 보존식: 기록 + 등록만 언어 + … = 원천 레코드. ingest.qa_records·qa_items_read 도 낸 수."""
    mq = V.measures(aya_f, "qa")
    assert mq["ingest.qa_records"] == 5
    assert (
        mq["ingest.qa_records"] + mq["ingest.records_language_register_only"]
        == mq["ingest.records_read"]
        == 8
    )


def test_t11_clean_outputs_pass_all_checks(aya_f):
    assert not W.oracle_problems(aya_f), W.oracle_problems(aya_f)
    probs = {k: V.postcheck(k, a, aya_f) for k, a in aya_f.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def test_language_filter_changes_derivation_identity(aya_f, aya_all):
    """languages_allowed 는 파라미터라 params_hash·content_id 에 들어간다(거른 산출물과 안 거른 산출물이 섞여 재사용되지 않음)."""
    for k in ("raw", "qa"):
        ma, mb = V.G.manifest(aya_f.arts[k]), V.G.manifest(aya_all.arts[k])
        assert ma["params_hash"] != mb["params_hash"], f"{k}: params_hash 가 같음"
    assert (
        V.G.manifest(aya_f.arts["qa"])["content_id"]
        != V.G.manifest(aya_all.arts["qa"])["content_id"]
    )


# ═══════════════════ T12 — oasst2 꼴(경로의 모든 발화) ═══════════════════
OA_LISTS = [["ko", "en"], ["ko"], ["en", "de", "fr", "ko"]]


@pytest.fixture(scope="module")
def oa_f():
    return V.ok(W.run("oasst2", over={"languages_allowed": W.ALLOWED_OA}), "oasst2 언어 거름")


@pytest.fixture(scope="module")
def oa_all():
    return V.ok(W.run("oasst2"), "oasst2 거르지 않음")


@pytest.mark.parametrize("allowed", OA_LISTS, ids=["-".join(a) for a in OA_LISTS])
def test_t12_record_emitted_iff_every_utterance_on_path_is_in_list(allowed):
    r = V.ok(W.run("oasst2", over={"languages_allowed": allowed}), f"oasst2 {allowed}")
    got = {i.rsplit(":", 1)[-1] for i in W.rec_ids(r)}
    want = set(W.oa_expected_emitted(allowed))
    print(f"oasst2 {allowed}: 낸 기록 {sorted(got)}")
    assert got == want, f"{allowed}: 더 {sorted(got - want)} / 덜 {sorted(want - got)}"


def test_t12_middle_utterance_alone_excludes_the_dialogue(oa_f):
    """경로 중간 발화(P2 = de)만 목록 밖인 잎 A2(잎 lang = ko, 목록 안) → 기록 없음. 같은 트리의 A1(경로 전부 ko)은 있음."""
    ids = {i.rsplit(":", 1)[-1] for i in W.rec_ids(oa_f)}
    assert W.oa_by_id()["A2"]["lang"] == "ko" and W.oa_by_id()["P2"]["lang"] == "de"
    assert "A2" not in ids, "중간 발화가 목록 밖인데 대화가 기록이 됨(잎 언어만 본 구현)"
    assert "A1" in ids
    # 같은 이유로 뿌리·잎 한쪽만 밖인 것들도 없음
    assert {"A4", "A5", "A6", "A7"}.isdisjoint(ids), ids
    assert ids == {"A1", "A3"}, ids  # A3 = en 질문 → ko 답: 언어가 달라도 모두 목록 안이면 냄


def test_t12_unfiltered_control_emits_every_assistant(oa_all):
    ids = {i.rsplit(":", 1)[-1] for i in W.rec_ids(oa_all)}
    assert ids == set(W.oa_assistants()) and len(ids) == 7
    assert V.measures(oa_all, "qa")["ingest.records_language_register_only"] is None


def test_t12_prompters_stay_without_output_not_language_excluded(oa_f, oa_all):
    """prompter 레코드는 지금처럼 기록을 내지 않음(qa_records_without_output) — 언어 사유로 세지 않는다(assistant 만 셈)."""
    n_prom = sum(1 for r in W.OA_LANG_ROWS if r["role"] == "prompter")
    assert n_prom == 8
    for r in (oa_f, oa_all):
        mq = V.measures(r, "qa")
        assert mq["ingest.qa_records_without_output"] == n_prom
        assert all(not i.rsplit(":", 1)[-1].startswith(("R", "P")) for i in W.rec_ids(r)), (
            "prompter 가 기록이 됨"
        )
    lq = W.led(oa_f, "qa")
    n_rows = len(W.OA_LANG_ROWS)
    n_excl = len(W.oa_assistants()) - len(W.oa_expected_emitted(W.ALLOWED_OA))
    assert n_rows == 15 and n_excl == 5
    assert (lq["records_read"], lq["records_emitted"], lq["records_without_output"]) == (
        n_rows,
        2,
        n_prom,
    ), lq
    assert lq["records_excluded"]["register_only_language"] == n_excl, lq
    assert not W.ledger_problems(lq)
    mq = V.measures(oa_f, "qa")
    assert mq["ingest.records_language_register_only"] == n_excl
    assert V.measures(oa_f, "raw")["ingest.records_language_register_only"] == 0
    assert mq["ingest.qa_records"] + mq["ingest.records_language_register_only"] + n_prom == n_rows


def test_t12_emitted_dialogue_is_the_full_path(oa_f):
    """낸 기록의 대화는 원천 경로 그대로(거름이 발화를 빼지 않음)."""
    got = V.by_id(V.recs(oa_f))
    for mid in ("A1", "A3"):
        msgs = got[f"qa:{OA}:{mid}"]["dialogue"]["messages"]
        want = [(x["message_id"], x["text"]) for x in W.oa_path(mid)]
        assert [(m["src_id"], m["text"]) for m in msgs] == want, mid


def test_t12_clean_outputs_pass_all_checks(oa_f):
    assert not W.oracle_problems(oa_f), W.oracle_problems(oa_f)
    probs = {k: V.postcheck(k, a, oa_f) for k, a in oa_f.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


# ═══════════════════ T13 — 음성 대조(입력 쪽) ═══════════════════
NOT_APPLICABLE = [
    "hf_fineweb2_kor",  # replay — 언어 칸을 거름으로 쓰지 않음(FineWeb-2 language 는 문서 열일 뿐)
    "hf_smoltalk2_qwen3",  # hf_sft_chat
    "hf_square",
    "hf_nemotron_safety_ko",
]
NO_LANG_SHAPE = [  # hf_sft_pairs 인데 모양이 inputs_targets 가 아님 → 언어 칸이 없음
    "hf_dolly15k",
    "hf_yisang_stem_code",
    "hf_magpie_ko_reasoning",
]


def _pre(key: str, tmp, **over):
    return V.precheck(V.MK.params(key, **over)["params"], V.corpus(key)[0], tmp / "out")


def _brief(fail):
    return [(f.item, f.error, f.message[:90]) for f in fail]


@pytest.mark.parametrize("key", NOT_APPLICABLE + NO_LANG_SHAPE)
def test_t13_languages_allowed_on_adapter_without_language_column_is_not_applicable(tmp_path, key):
    fail = _pre(key, tmp_path, languages_allowed=["ko"])
    hit = [
        f
        for f in fail
        if f.error == "param_not_applicable" and "languages_allowed" in f"{f.item} {f.message}"
    ]
    print(f"languages_allowed 적용 불가[{key}] →", _brief(hit[:1]))
    assert hit, f"{key}: param_not_applicable 이 없음 — {_brief(fail)}"
    assert not _pre(key, tmp_path), f"짝 대조: {key} 는 languages_allowed 없이 통과해야 함"


def test_t13_applicable_adapters_accept_the_list(tmp_path):
    """짝 대조: Aya(inputs_targets)·oasst2 에는 값이 통과하고, 명시한 null 도 통과(= 거르지 않음)."""
    assert not _pre(AY, tmp_path, languages_allowed=W.ALLOWED_AYA), "Aya 가 목록을 거부함"
    assert not _pre(OA, tmp_path, languages_allowed=W.ALLOWED_OA), "oasst2 가 목록을 거부함"
    assert not _pre(AY, tmp_path, languages_allowed=None)
    assert not _pre(OA, tmp_path, languages_allowed=None)


BAD_LISTS = [[], "kor", [1], {"kor": 1}, ["kor", None], 5]


@pytest.mark.parametrize("value", BAD_LISTS, ids=[json.dumps(v) for v in BAD_LISTS])
def test_t13_empty_or_malformed_list_is_param_invalid(tmp_path, value):
    """빈 목록(= 모든 언어 밖, 아무것도 안 냄)·문자열·비문자열 항목은 param_invalid. (min_items = 1 은 tool.toml 선언)"""
    fail = _pre(AY, tmp_path, languages_allowed=value)
    hit = [
        f
        for f in fail
        if f.error == "param_invalid" and "languages_allowed" in f"{f.item} {f.message}"
    ]
    print(f"languages_allowed 꼴 음성[{value!r}] →", _brief(hit[:1]))
    assert hit, f"{value!r}: param_invalid 가 없음 — {_brief(fail)}"


def test_t13_empty_list_end_to_end_exit_2_and_no_artifact():
    r = W.run("aya", over={"languages_allowed": []})
    assert r.proc.returncode == 2, (r.proc.returncode, r.proc.stderr[-400:])
    st = V.status(r, "status.sample.json") or V.status(r)
    assert st and "param_invalid" in V.error_names(st), st
    assert V.G.find_artifacts(r.out) == {}, "precheck 실패인데 산출물이 생김"


def test_t13_not_applicable_end_to_end_exit_2_and_no_artifact():
    r = V.run("hf_fineweb2_kor", over={"languages_allowed": ["ko"]})
    assert r.proc.returncode == 2
    st = V.status(r, "status.sample.json") or V.status(r)
    assert st and "param_not_applicable" in V.error_names(st), st
    assert V.G.find_artifacts(r.out) == {}


def test_t13_schema_probe_requires_the_language_column(tmp_path):
    """Aya 꼴인데 language_code 열이 없는 원천에 목록을 주면 inputs.schema_probe 가 잡는다(열이 없어 판정할 수 없음) — 열은 있는데 목록이 없으면 통과."""
    import shutil

    import pyarrow.parquet as pq

    c = tmp_path / "corpus"
    shutil.copytree(W.corpus("aya"), c)
    for f in sorted((c / W.AYA_PREFIX).glob("*.parquet")):
        pq.write_table(pq.read_table(f).drop(["language_code"]), f)
    p = V.MK.params(AY, languages_allowed=W.ALLOWED_AYA)["params"]
    fail = V.precheck(p, c, tmp_path / "out")
    print("language_code 열 없음 →", _brief(fail[:2]))
    assert fail, "언어 칸이 없는데 precheck 가 통과함"
    assert {f.error for f in fail} & {"input_schema_mismatch", "param_not_applicable"}, _brief(fail)


# ═══════════════════ T13 — 음성 대조(산출물 쪽: 언어가 기록으로 새면 잡히는가) ═══════════════════
def _swap_records(art, donor_art, ids: set[str] | None = None, *, drop: set[str] = frozenset()):
    """art 의 기록에 donor(거르지 않은 실행)의 기록을 ids 만큼 더하고 drop 만큼 뺀다(id 순 유지)."""
    donor = {x["id"]: x for x in V.A.read_records(donor_art)}

    def fn(rows):
        keep = [x for x in rows if x["id"] not in drop]
        have = {x["id"] for x in keep}
        keep += [donor[i] for i in sorted(ids or ()) if i not in have]
        keep.sort(key=lambda x: x["id"])
        rows[:] = keep

    V.rewrite_shards(art, "records", fn)


def test_t13_leaked_out_of_list_aya_record_is_caught_by_qa_item_closure(aya_f, aya_all, tmp_path):
    """언어 판정을 끈 구현이 만들 산출물(목록 밖 deu 행이 기록으로 샘)을 흉내 — 원천을 다시 읽어 언어를 다시 판정하는 qa_item_closure 가 잡아야."""
    clean = {k: V.postcheck(k, a, aya_f) for k, a in aya_f.arts.items()}
    assert not any(clean.values()), f"짝 대조: 손대지 않은 산출물이 이미 실패 {clean}"
    leaked = {i for i in W.rec_ids(aya_all) if i not in W.rec_ids(aya_f)}
    assert len(leaked) == 3
    s = V.scratch(aya_f, tmp_path)
    _swap_records(s["qa"], aya_all.arts["qa"], leaked)
    probs = V.postcheck("qa", s["qa"], aya_f, s)
    hit = W.hits(probs, "ingest.qa_item_closure")
    print("목록 밖 Aya 기록이 샘 →", hit[:1] or probs[:2])
    assert hit, f"qa_item_closure 가 잡지 못함 — {probs[:4]}"


def test_t13_missing_in_list_aya_record_is_caught_by_qa_item_closure(aya_f, tmp_path):
    """반대 방향: 목록 안인데 기록이 빠져도(낸 기록 ≠ 다시 고른 집합) 잡힌다."""
    victim = sorted(W.rec_ids(aya_f))[0]
    s = V.scratch(aya_f, tmp_path)
    V.rewrite_shards(
        s["qa"],
        "records",
        lambda rows: rows.__setitem__(slice(None), [x for x in rows if x["id"] != victim]),
    )
    probs = V.postcheck("qa", s["qa"], aya_f, s)
    hit = W.hits(probs, "ingest.qa_item_closure")
    print("목록 안 기록이 빠짐 →", hit[:1] or probs[:2])
    assert hit, f"qa_item_closure 가 잡지 못함 — {probs[:4]}"


def test_t13_leaked_mid_language_oasst2_dialogue_is_caught(oa_f, oa_all, tmp_path):
    """중간 발화만 밖인 대화(A2)가 기록으로 새면 — 잎 언어만 보는 구현의 산출물 — qa_item_closure 가 잡는다."""
    s = V.scratch(oa_f, tmp_path)
    _swap_records(s["qa"], oa_all.arts["qa"], {f"qa:{OA}:A2"})
    probs = V.postcheck("qa", s["qa"], oa_f, s)
    hit = W.hits(probs, "ingest.qa_item_closure")
    print("경로 중간이 목록 밖인 oasst2 기록이 샘 →", hit[:1] or probs[:2])
    assert hit, f"qa_item_closure 가 잡지 못함 — {probs[:4]}"


LEDGER_TAMPER = [
    (
        "qa 장부 register_only_language 3 → 0",
        "qa",
        "ingest.ledger",
        lambda led: {
            **led,
            "records_excluded": {**led["records_excluded"], "register_only_language": 0},
        },
    ),
    (
        "text 장부 register_only_language +1",
        "text",
        "ingest.ledger",
        lambda led: {
            **led,
            "records_excluded": {
                **led["records_excluded"],
                "register_only_language": led["records_excluded"]["register_only_language"] + 1,
            },
        },
    ),
    (
        "measure records_language_register_only 3 → 4",
        "qa",
        "ingest.records_language_register_only",
        lambda v: v + 1,
    ),
    (
        "measure records_language_register_only 3 → null(없음)",
        "qa",
        "ingest.records_language_register_only",
        lambda v: None,
    ),
]


@pytest.mark.parametrize(
    ("name", "kind", "key", "fn"), LEDGER_TAMPER, ids=[x[0] for x in LEDGER_TAMPER]
)
def test_t13_language_ledger_and_measure_tampering_is_caught(aya_f, tmp_path, name, kind, key, fn):
    s = V.scratch(aya_f, tmp_path)
    V.set_measure(s[kind], key, fn)
    probs = V.postcheck(kind, s[kind], aya_f, s)
    hit = W.hits(probs, "ingest.ledger_closure") + W.hits(probs, "ingest.qa_record_closure")
    print(f"장부 조작[{name}] →", hit[:1] or probs[:2])
    assert hit, f"{name}: ledger_closure·qa_record_closure 가 잡지 못함 — {probs[:4]}"


# ═══════════════════ T17 — oasst2 경로 재구성 대조(회차 1 xfail 탐침의 통과판) ═══════════════════
def _msgs(rows, mid):
    return next(x for x in rows if x["id"] == f"qa:{OA}:{mid}")["dialogue"]["messages"]


def _swap_texts(rows):
    m = _msgs(rows, "A1")
    m[0]["text"], m[1]["text"] = m[1]["text"], m[0]["text"]


def _swap_messages(rows):
    m = _msgs(rows, "A1")
    m[0], m[1] = m[1], m[0]


def _swap_src_ids(rows):
    m = _msgs(rows, "A1")
    m[0]["src_id"], m[1]["src_id"] = m[1]["src_id"], m[0]["src_id"]


def _other_text(rows):
    _msgs(rows, "A1")[0]["text"] = "원천에 없는 발화"


def _other_role(rows):
    m = _msgs(rows, "A1")
    m[0]["role"] = "assistant"


PATH_TAMPER = [
    ("같은 길이 두 발화의 text 만 맞바꿈", _swap_texts),
    ("같은 길이 두 발화를 통째로 맞바꿈(순서)", _swap_messages),
    ("두 발화의 src_id 만 맞바꿈", _swap_src_ids),
    ("발화 하나의 글자를 원천에 없는 것으로", _other_text),
    ("발화 하나의 role 을 바꿈", _other_role),
]


def test_t17_texts_have_equal_length_so_char_sum_cannot_catch_swap():
    """전제(헛통과 막음): A1 경로의 두 발화 글자 수가 같다 — 글자 수 합 대조로는 위 바꿔치기를 못 잡음."""
    r1, a1 = (x["text"] for x in W.oa_path("A1"))
    assert len(r1) == len(a1) and r1 != a1


@pytest.mark.parametrize(("name", "fn"), PATH_TAMPER, ids=[x[0] for x in PATH_TAMPER])
def test_t17_tampered_path_is_caught_by_qa_item_closure(oa_f, tmp_path, name, fn):
    clean = V.postcheck("qa", oa_f.arts["qa"], oa_f)
    assert not clean, f"짝 대조: 손대지 않은 산출물이 이미 실패 {clean[:3]}"
    s = V.scratch(oa_f, tmp_path)
    V.rewrite_shards(s["qa"], "records", fn)
    probs = V.postcheck("qa", s["qa"], oa_f, s)
    hit = W.hits(probs, "ingest.qa_item_closure")
    print(f"경로 변조[{name}] →", hit[:1] or probs[:2])
    assert hit, f"{name}: qa_item_closure 가 잡지 못함 — {probs[:4]}"
