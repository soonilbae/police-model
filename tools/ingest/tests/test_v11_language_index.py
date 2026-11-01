# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 11 언어 물려받기(ingest.md §16.4) 독립 시험(test-engineer) — T27 판정 · T28 음성 대조.

기대값은 §16.4 문안에서 이 파일이 따로 계산한다: 대상 하위(aya_dataset_Qwen3_32B_think)의 대화 레코드마다 **첫 사용자 발화**(NFC)를 색인의 key_column 글(NFC)에서 찾아
language_column 값 **집합**(null·빈 문자열도 값 하나)을 얻고, 일치가 있고 그 값 전부가 languages_allowed 안일 때만 기록을 낸다.
일치 없음·사용자 발화 없음·값 하나라도 밖 → 등록만(register_only_language). 정규화 범위 = 양쪽 NFC 만(공백은 그대로). 대상 밖 하위(선호·등록만 하위)는 판정 안 함.
"""

from __future__ import annotations

import copy
import unicodedata
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import v9_lib as V
import v10_lib as W
import v11_lib as X

KEY = "hf_smoltalk2_qwen3"
SUB = "aya_dataset_Qwen3_32B_think"
ALLOWED = ["kor", "eng"]
IDX1 = "instruct/aya_idx/train-00000-of-00001.parquet"
IDX2 = "instruct/aya_idx/test-00000-of-00001.parquet"
AYA_FILE = V.MK.SMOL_AYA  # SFT/aya_dataset_… .parquet (corpus 기준은 instruct/smol/ 아래)
AYA_REL = "instruct/smol/" + AYA_FILE
PREF_REL = "instruct/smol/" + V.MK.SMOL_PREF
NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731
_m = V.MK._m

# ── 색인(Aya 꼴: inputs · targets · language_code) ──
IDX_ROWS_1 = [
    ("한국어 질문 A", "kor"),
    ("English question B", "eng"),
    ("Pregunta C", "spa"),  # 밖
    ("두 언어 질문 D", "kor"),
    ("Bilingual G", "kor"),
]
IDX_ROWS_2 = [
    ("두 언어 질문 D", "fra"),  # D: kor + fra → 하나라도 밖이면 등록만
    ("Bilingual G", "eng"),  # G: kor + eng → 둘 다 안 → 냄
    ("한국어 질문 A", "kor"),  # 같은 글·같은 언어 한 번 더 → 값 집합은 하나
    ("한국어 질문 E", "kor"),  # 색인은 NFC — 레코드는 NFD(아래 6번) → NFC 로 맞춰야 일치
    (NFD("영어 대신 한국어 질문 H"), "eng"),  # 색인은 NFD — 레코드는 NFC(아래 13번) → 일치
    ("Null language Z", None),  # 값이 null → 목록 밖
]
# ── 대상 하위 대화 13(행 번호 1..13): (messages 의 (role, content) 목록, 기대: 냄 여부, 기대 판정 갈래) ──
CASES: list[tuple[list[tuple[str, str]], bool, str]] = [
    ([("user", "한국어 질문 A"), ("assistant", "답 1")], True, "one"),
    ([("user", "English question B"), ("assistant", "답 2")], True, "one"),
    ([("user", "Pregunta C"), ("assistant", "답 3")], False, "one"),  # 스페인어
    ([("user", "두 언어 질문 D"), ("assistant", "답 4")], False, "multi"),  # kor+fra
    ([("user", "없는 질문 F"), ("assistant", "답 5")], False, "none"),
    (
        [("user", NFD("한국어 질문 E")), ("assistant", "답 6")],
        True,
        "one",
    ),  # 레코드 NFD ↔ 색인 NFC → 일치
    (
        [("user", " 한국어 질문 A "), ("assistant", "답 7")],
        False,
        "none",
    ),  # 앞뒤 공백만 다름 → 일치 안 함
    (
        [("system", "시스템"), ("user", "English question B"), ("assistant", "답 8")],
        True,
        "one",
    ),  # 첫 사용자 발화
    ([("system", "시스템만"), ("assistant", "답 9")], False, "none"),  # 사용자 발화 없음
    ([("user", "Bilingual G"), ("assistant", "답 10")], True, "multi"),  # kor+eng 둘 다 안
    ([("user", "Null language Z"), ("assistant", "답 11")], False, "one"),  # null 값 하나 → 밖
    (
        [
            ("user", "한국어 질문 A"),
            ("assistant", "답 12"),
            ("user", "English question B"),
            ("assistant", "답 12b"),
        ],
        True,
        "one",
    ),  # 첫 사용자 발화만 봄
    (
        [("user", "영어 대신 한국어 질문 H"), ("assistant", "답 13")],
        True,
        "one",
    ),  # 레코드 NFC ↔ 색인 NFD
]
PREF_PROMPTS = [
    "Pregunta C",
    "No match H",
]  # 대상 밖(선호) — 색인에 있는 스페인어 글이어도 판정하지 않음


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def oracle(
    index_rows: list[tuple[str | None, str | None]], allowed: list[str]
) -> dict[int, tuple[bool, str]]:
    """행 번호 → (냄 여부, 갈래) — §16.4 문안 그대로(제품 함수 없음)."""
    langs: dict[str, set] = {}
    for k, v in index_rows:
        if k is None:
            continue
        langs.setdefault(nfc(k), set()).add(v)
    out = {}
    for i, (msgs, _e, _b) in enumerate(CASES, 1):
        first = next((c for r, c in msgs if r == "user"), None)
        got = langs.get(nfc(first)) if first is not None else None
        if not got:
            out[i] = (False, "none")
        else:
            ok = all(isinstance(v, str) and v != "" and v in allowed for v in got)
            out[i] = (ok, "multi" if len(got) > 1 else "one")
    return out


def test_oracle_matches_hand_written_expectations():
    """오라클 자체의 점검 — 위 CASES 의 손으로 적은 기대와 같다."""
    o = oracle(IDX_ROWS_1 + IDX_ROWS_2, ALLOWED)
    for i, (_, emit, branch) in enumerate(CASES, 1):
        assert o[i] == (emit, branch), (i, o[i], emit, branch)


# ═══════════════════ 합성 corpus ═══════════════════
def _write_idx(path: Path, rows) -> None:
    V.MK.write_parquet(path, [{"inputs": k, "targets": "답", "language_code": c} for k, c in rows])


def build(base: Path, *, rows1=None, rows2=None, keycol="inputs") -> tuple[Path, dict]:
    """smoltalk2 합성 corpus + Aya 꼴 색인 두 parquet. (corpus, language_index 파라미터)."""
    import pyarrow as pa

    c = base / "corpus"
    V.MK.build(c, KEY)
    chat_schema = pa.schema(
        [
            ("messages", V.MK.MSG_TYPE),
            ("chat_template_kwargs", V.MK.KW_TYPE),
            ("source", pa.string()),
        ]
    )
    pref_schema = pa.schema(
        [
            ("chosen", V.MK.MSG_TYPE),
            ("rejected", V.MK.MSG_TYPE),
            ("prompt", pa.string()),
            ("chat_template_kwargs", V.MK.KW_TYPE),
            ("source", pa.string()),
        ]
    )
    rows = [
        {
            "messages": [_m(r, t) for r, t in msgs],
            "chat_template_kwargs": V.MK.KW,
            "source": f"s{i}",
        }
        for i, (msgs, _e, _b) in enumerate(CASES, 1)
    ]
    V.MK.write_parquet(c / AYA_REL, rows, schema=chat_schema, row_group_size=4)
    prefs = [
        {
            "prompt": p,
            "chosen": [_m("user", p), _m("assistant", "선택")],
            "rejected": [_m("user", p), _m("assistant", "거절")],
            "chat_template_kwargs": V.MK.KW,
            "source": "p",
        }
        for p in PREF_PROMPTS
    ]
    V.MK.write_parquet(c / PREF_REL, prefs, schema=pref_schema, row_group_size=2)
    r1, r2 = rows1 or IDX_ROWS_1, rows2 or IDX_ROWS_2
    if keycol == "inputs":
        _write_idx(c / IDX1, r1)
        _write_idx(c / IDX2, r2)
    else:  # 열 이름이 다른 색인(음성)
        V.MK.write_parquet(c / IDX1, [{"question": k, "language_code": v} for k, v in r1])
        V.MK.write_parquet(c / IDX2, [{"question": k, "language_code": v} for k, v in r2])
    return c, index_param(c)


def index_param(c: Path, **kw) -> dict:
    paths = [IDX1, IDX2]
    d = {
        "paths": paths,
        "sha256": [V.file_sha(c, p)[0] for p in paths],
        "key_column": "inputs",
        "language_column": "language_code",
        "subsets": [SUB],
    }
    d.update(kw)
    return d


_BASE: dict[str, Any] = {}


def base_run():
    """기본 합성 corpus 에 languages_allowed=[kor, eng] + language_index 로 전체 실행(승인은 run_qa 가 표본으로 자동 마련)."""
    if "r" not in _BASE:
        c, idx = build(V.fresh_dir("t27"))
        over = {"languages_allowed": ALLOWED, "language_index": idx}
        _BASE["r"] = V.ok(V.run(KEY, corp=c, over=over, tag="t27"), "T27 기본")
        _BASE["c"], _BASE["idx"] = c, idx
    return _BASE["r"]


def aya_rec_rows(r) -> set[int]:
    pref = f"qa:{KEY}:{AYA_FILE}:"
    return {int(x["id"][len(pref) :]) for x in V.recs(r) if x["id"].startswith(pref)}


# ═══════════════════ T27 — 판정 ═══════════════════
def test_t27_records_emitted_exactly_those_whose_inherited_languages_are_all_allowed():
    r = base_run()
    o = oracle(IDX_ROWS_1 + IDX_ROWS_2, ALLOWED)
    want = {i for i, (ok, _b) in o.items() if ok}
    got = aya_rec_rows(r)
    print("낸 행:", sorted(got), "기대:", sorted(want))
    assert want == {1, 2, 6, 8, 10, 12, 13}, "오라클이 손으로 적은 기대와 다름"
    assert got == want, f"빠짐 {sorted(want - got)} · 넘침 {sorted(got - want)}"


def test_t27_register_only_rows_are_in_raw_and_counted_in_the_ledger_not_in_qa():
    r = base_run()
    o = oracle(IDX_ROWS_1 + IDX_ROWS_2, ALLOWED)
    drop = {i for i, (ok, _b) in o.items() if not ok}
    assert len(drop) == 6
    led = W.led(r, "qa")
    assert led["records_excluded"]["register_only_language"] == len(drop), led
    m = V.measures(r, "qa")
    assert m["ingest.records_language_register_only"] == len(drop)
    # 보존식(독립 오라클) — 표본 아닌 전체 실행의 장부
    probs = V.oracle_problems(r)
    assert not probs, probs
    # 대상 밖 하위(선호)는 색인에 같은 글(스페인어)이 있어도 낸다 — 판정 안 함
    pref_ids = {x["id"] for x in V.recs(r) if x["kind"] == "preference"}
    assert len(pref_ids) >= len(PREF_PROMPTS), pref_ids


def test_t27_language_index_measure_counts_are_the_recount():
    r = base_run()
    o = oracle(IDX_ROWS_1 + IDX_ROWS_2, ALLOWED)
    qi = V.measures(r, "qa")["ingest.qa_language_index"]
    print("qa_language_index =", qi)
    n_one = sum(1 for _i, (_ok, b) in o.items() if b == "one")
    n_multi = sum(1 for _i, (_ok, b) in o.items() if b == "multi")
    n_none = sum(1 for _i, (_ok, b) in o.items() if b == "none")
    keys = {nfc(k) for k, _ in IDX_ROWS_1 + IDX_ROWS_2}
    assert (n_one, n_multi, n_none) == (8, 2, 3)
    assert qi["index_files"] == 2
    assert qi["index_rows"] == len(IDX_ROWS_1) + len(IDX_ROWS_2) == 11
    assert qi["index_keys"] == len(keys) == 8
    assert qi["records_judged"] == len(CASES) == 13, "대상 밖 하위(선호·등록만 하위)가 판정에 섞임"
    assert (qi["matched_one"], qi["matched_multi"], qi["unmatched"]) == (n_one, n_multi, n_none)
    assert qi["emitted"] == 7
    assert (
        qi["records_judged"] - qi["emitted"]
        == V.measures(r, "qa")["ingest.records_language_register_only"]
    )


def test_t27_other_sides_have_null_language_index_and_register_only_counts():
    """qa 쪽 measure 는 raw·text 산출물에서 null(닫힌 목록 ①), 다른 두 산출물의 register_only_language 칸은 raw 에서 언제나 0."""
    r = base_run()
    m_raw = V.measures(r, "raw")
    assert m_raw["ingest.qa_language_index"] is None
    assert m_raw["ingest.ledger"]["records_excluded"]["register_only_language"] == 0


def test_t27_without_language_index_the_same_corpus_has_null_measure():
    """짝: language_index = null 이고 languages_allowed 도 없으면 qa_language_index 는 null, 판정 없음(옛 동작 — aya 하위 13건 전부 냄)."""
    c, _idx = build(V.fresh_dir("t27_none"))
    r = V.ok(V.run(KEY, corp=c, tag="t27_none"))
    assert V.measures(r, "qa")["ingest.qa_language_index"] is None
    assert V.measures(r, "qa")["ingest.records_language_register_only"] is None
    assert aya_rec_rows(r) == set(range(1, len(CASES) + 1))


def test_t27_allowed_list_changes_the_outcome_both_languages_must_be_inside():
    """languages_allowed=[kor] 만이면 영어 레코드도 등록만 — 「전부 안」이 단독 언어에서도 맞다."""
    c, idx = build(V.fresh_dir("t27_kor"))
    r = V.ok(
        V.run(
            KEY, corp=c, over={"languages_allowed": ["kor"], "language_index": idx}, tag="t27_kor"
        )
    )
    o = oracle(IDX_ROWS_1 + IDX_ROWS_2, ["kor"])
    want = {i for i, (ok, _b) in o.items() if ok}
    assert want == {1, 6, 12}
    assert aya_rec_rows(r) == want


def test_t27_index_source_change_makes_a_new_output():
    """색인 파일을 바꾸고 sha256 도 고치면(= 정당한 갱신) 이 원천의 산출물이 새로 — 캐시 키에 색인 sha256 이 든다. 바뀐 색인대로 판정이 바뀐다."""
    c1, idx1 = build(V.fresh_dir("t27_a"))
    r1 = V.ok(
        V.run(
            KEY, corp=c1, over={"languages_allowed": ALLOWED, "language_index": idx1}, tag="t27_a"
        )
    )
    rows1 = [(k, "kor" if k == "Pregunta C" else v) for k, v in IDX_ROWS_1]  # 스페인어 → 한국어
    c2, idx2 = build(V.fresh_dir("t27_b"), rows1=rows1)
    assert idx1["sha256"] != idx2["sha256"]
    r2 = V.ok(
        V.run(
            KEY, corp=c2, over={"languages_allowed": ALLOWED, "language_index": idx2}, tag="t27_b"
        )
    )
    assert r1.arts["qa"].name != r2.arts["qa"].name
    assert 3 not in aya_rec_rows(r1) and 3 in aya_rec_rows(r2)
    # 같은 corpus 에서 sha256 값만 틀리게 고친 파라미터는 실행 전에 거부(T28) — 키에 든다는 증거는 위 두 산출물 이름이 다름


def test_t27_tampering_with_emitted_records_is_caught_by_item_closure(tmp_path):
    """산출물 변조 음성: (a) 낸 기록 하나를 지움 (b) 등록만이어야 할 레코드 기록을 끼워 넣음 → postcheck qa_item_closure."""
    r = base_run()
    sc = V.scratch(r, tmp_path / "a")
    V.rewrite_shards(
        sc["qa"],
        "records",
        lambda rows: rows.remove(next(x for x in rows if x["id"].endswith(f"{AYA_FILE}:1"))),
    )
    probs = V.postcheck("qa", sc["qa"], r, sc)
    print("기록 삭제 →", [p[:100] for p in probs][:3])
    assert W.hits(probs, "qa_item_closure"), probs
    # (b) 등록만 레코드(행 3 — 스페인어) 의 기록을 만들어 끼움: 행 1 기록을 복제해 id 만 바꿈
    sc2 = V.scratch(r, tmp_path / "b")

    def add(rows):
        src = next(x for x in rows if x["id"].endswith(f"{AYA_FILE}:1"))
        dup = copy.deepcopy(src)
        dup["id"] = f"qa:{KEY}:{AYA_FILE}:3"
        rows.append(dup)

    V.rewrite_shards(sc2["qa"], "records", add)
    probs2 = V.postcheck("qa", sc2["qa"], r, sc2)
    print("기록 끼움 →", [p[:100] for p in probs2][:3])
    assert W.hits(probs2, "qa_item_closure"), probs2


def test_t27_tampering_with_language_index_measure_is_caught(tmp_path):
    """measure 의 칸(emitted)을 거짓으로 고치면 postcheck 가 다시 센 값과 달라 잡는다(qa_item_closure ③)."""
    r = base_run()
    sc = V.scratch(r, tmp_path / "m")
    V.set_measure(
        sc["qa"], "ingest.qa_language_index", lambda d: {**d, "emitted": d["emitted"] + 1}
    )
    probs = V.postcheck("qa", sc["qa"], r, sc)
    print("측정값 변조 →", [p[:120] for p in probs][:3])
    assert probs, "qa_language_index.emitted 변조가 통과함"
    assert (
        W.hits(probs, "qa_item_closure")
        or W.hits(probs, "ledger_closure")
        or W.hits(probs, "qa_language")
    ), probs


# ═══════════════════ T28 — 음성 대조(precheck) ═══════════════════
def _sample_precheck(over_fn, *, corp=None, tag="") -> tuple[Any, Path]:
    """표본 실행으로 precheck 만 보고 싶을 때(승인 영향 없음)."""
    c, idx = build(V.fresh_dir(f"t28{tag}")) if corp is None else corp
    over = over_fn(c, copy.deepcopy(idx))
    out = X.fresh(f"t28{tag}")
    p = X.mkparams(KEY, sample={"files": 1}, **over)
    r = X.go(KEY, c, out, p)
    return r, out


def test_t28_wrong_sha256_is_language_index_changed():
    def over(c, idx):
        idx["sha256"] = [idx["sha256"][0], "0" * 64]
        return {"languages_allowed": ALLOWED, "language_index": idx}

    r, out = _sample_precheck(over, tag="sha")
    errs = X.failure_errors(out, KEY)
    print("sha256 틀림 →", r.returncode, errs)
    assert r.returncode == 2 and "language_index_changed" in errs
    assert G.find_artifacts(out) == {}


def test_t28_file_edited_after_pinning_is_language_index_changed():
    """sha256 은 맞게 박았는데 그 뒤 원천 파일이 바뀜(= 같은 효과)."""
    c, idx = build(V.fresh_dir("t28e"))
    _write_idx(c / IDX1, IDX_ROWS_1 + [("추가 행", "kor")])
    out = X.fresh("t28e")
    r = X.go(
        KEY,
        c,
        out,
        X.mkparams(KEY, sample={"files": 1}, languages_allowed=ALLOWED, language_index=idx),
    )
    assert r.returncode == 2 and "language_index_changed" in X.failure_errors(out, KEY)


def test_t28_missing_column_is_input_schema_mismatch():
    c, _ = build(V.fresh_dir("t28c"), keycol="question")
    idx = index_param(c)  # key_column = inputs 인데 파일에는 question 만
    out = X.fresh("t28c")
    r = X.go(
        KEY,
        c,
        out,
        X.mkparams(KEY, sample={"files": 1}, languages_allowed=ALLOWED, language_index=idx),
    )
    errs = X.failure_errors(out, KEY)
    print("열 없음 →", errs)
    assert r.returncode == 2 and "input_schema_mismatch" in errs


def test_t28_missing_language_column_is_input_schema_mismatch():
    c, idx = build(V.fresh_dir("t28lc"))
    idx["language_column"] = "language_name"  # 파일에 없는 열
    out = X.fresh("t28lc")
    r = X.go(
        KEY,
        c,
        out,
        X.mkparams(KEY, sample={"files": 1}, languages_allowed=ALLOWED, language_index=idx),
    )
    assert r.returncode == 2 and "input_schema_mismatch" in X.failure_errors(out, KEY)


def test_t28_missing_file_is_input_missing():
    c, idx = build(V.fresh_dir("t28m"))
    (c / IDX2).unlink()
    out = X.fresh("t28m")
    r = X.go(
        KEY,
        c,
        out,
        X.mkparams(KEY, sample={"files": 1}, languages_allowed=ALLOWED, language_index=idx),
    )
    assert r.returncode == 2 and "input_missing" in X.failure_errors(out, KEY)


def test_t28_language_index_without_allowed_list_is_param_not_applicable():
    def over(c, idx):
        return {"language_index": idx}

    r, out = _sample_precheck(over, tag="nolist")
    assert r.returncode == 2 and "param_not_applicable" in X.failure_errors(out, KEY), r.stdout[
        -600:
    ]


def test_t28_allowed_list_alone_on_hf_sft_chat_is_param_not_applicable():
    def over(c, idx):
        return {"languages_allowed": ALLOWED}

    r, out = _sample_precheck(over, tag="noidx")
    assert r.returncode == 2 and "param_not_applicable" in X.failure_errors(out, KEY), r.stdout[
        -600:
    ]


def test_t28_language_index_on_another_adapter_is_param_not_applicable():
    corp, _ = V.corpus("hf_aya")
    out = X.fresh("t28o")
    idx = {
        "paths": ["x.parquet"],
        "sha256": ["0" * 64],
        "key_column": "inputs",
        "language_column": "language_code",
        "subsets": [SUB],
    }
    r = X.go("hf_aya", corp, out, X.mkparams("hf_aya", sample={"files": 1}, language_index=idx))
    assert r.returncode == 2 and "param_not_applicable" in X.failure_errors(out, "hf_aya"), (
        r.stdout[-600:]
    )


def test_t28_unknown_subset_name_is_rejected():
    def over(c, idx):
        idx["subsets"] = ["no_such_subset_Qwen3"]
        return {"languages_allowed": ALLOWED, "language_index": idx}

    r, out = _sample_precheck(over, tag="sub")
    errs = X.failure_errors(out, KEY)
    print("모르는 하위 →", errs)
    assert r.returncode == 2 and errs & {"param_not_applicable", "param_invalid"}


def test_t28_register_only_is_not_confusable_with_the_new_error_names():
    """declared errors 에 두 이름이 있고 회복 문구가 비어 있지 않다."""
    import tomllib

    errs = tomllib.loads((G.TOOL / "tool.toml").read_text(encoding="utf-8"))["errors"]
    for name in ("full_run_not_approved", "language_index_changed"):
        assert name in errs and errs[name]["recovery"].strip(), name
