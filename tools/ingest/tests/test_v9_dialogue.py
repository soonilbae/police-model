# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201 — 한글 문장, print 는 음성 대조 출력 증거
"""ingest 계약 판 9 시험 ② — 대화·선호 어댑터: oasst2(§14.3 ②)·hf_sft_chat(§14.3 ④) (test-engineer).

기대값은 fixtures/v9_te/make_v9.py 의 입력 행에서 계약 문안대로 따로 계산한다(경로 = parent_id 사슬 등).
"""

from __future__ import annotations

import pytest
import v9_lib as V

OA = "hf_oasst2"
ST = "hf_smoltalk2_qwen3"
OA_PREFIX = "instruct/oa/data"
ROLE_MAP = {"prompter": "user", "assistant": "assistant"}


# ═══════════════════ oasst2 ═══════════════════
@pytest.fixture(scope="module")
def oa():
    return V.ok(V.run(OA), "oasst2 꼴")


def _oa_all() -> dict[str, tuple[str, dict]]:
    return {
        r["message_id"]: (f"{OA_PREFIX}/{f}", r) for f, rows in V.MK.OA_FILES.items() for r in rows
    }


def _oa_path(mid: str) -> list[dict]:
    allm = _oa_all()
    chain = []
    cur = mid
    while cur is not None:
        chain.append(allm[cur][1])
        cur = allm[cur][1]["parent_id"]
    return chain[::-1]


def _assistants() -> list[str]:
    return [m for m, (_p, r) in _oa_all().items() if r["role"] == "assistant"]


def test_oa_artifacts_raw_and_qa_only(oa):
    assert set(oa.arts) == {"raw", "qa"}, f"oasst2 는 raw+qa 만 낸다: {sorted(oa.arts)}"


def test_oa_one_record_per_assistant_message_and_prompter_has_none(oa):
    """T4: assistant 메시지 수 = 기록 수. prompter 행은 자기 기록이 없다(경로 안 발화로만)."""
    got = V.by_id(V.recs(oa))
    want = {f"qa:{OA}:{m}" for m in _assistants()}
    assert set(got) == want, (
        f"기록 id 차이: 더 {sorted(set(got) - want)} 덜 {sorted(want - set(got))}"
    )
    assert len(want) == 4
    for mid, (_p, r) in _oa_all().items():
        if r["role"] == "prompter":
            assert f"qa:{OA}:{mid}" not in got, f"prompter {mid} 가 기록이 됨"


def test_oa_dialogue_is_the_parent_chain_regardless_of_row_order(oa):
    """T4: 경로 = parent_id 사슬(루트부터). fixture 는 자식이 부모보다 앞에 놓임 — 위상 순서에 기대면 틀린다."""
    got = V.by_id(V.recs(oa))
    bad = []
    for mid in _assistants():
        rec = got[f"qa:{OA}:{mid}"]
        chain = _oa_path(mid)
        d = rec["dialogue"]
        want_msgs = [
            {
                "pos": i,
                "session": None,
                "turn": i + 1,
                "speaker": m["role"],
                "role": ROLE_MAP[m["role"]],
                "text": V.nfc(m["text"]),
                "src_id": m["message_id"],
                "refs": [],
            }
            for i, m in enumerate(chain)
        ]
        if rec["kind"] != "dialogue":
            bad.append((mid, "kind", rec["kind"]))
        if d["conversation_id"] != mid:
            bad.append((mid, "conversation_id", d["conversation_id"]))
        if d["messages"] != want_msgs:
            bad.append((mid, "messages", d["messages"], want_msgs))
        if rec["group_id"] != chain[0]["message_tree_id"]:
            bad.append((mid, "group_id", rec["group_id"]))
        if rec["doc_ref"] is not None or rec["prompt"]["context_mode"] != "none":
            bad.append((mid, "doc_ref/context_mode", rec["doc_ref"], rec["prompt"]["context_mode"]))
    assert not bad, bad[:3]


def test_oa_every_response_gets_its_own_path_siblings_not_ranked_away(oa):
    """§14.3 ②: 순위로 경로를 고르지 않는다 — 같은 부모의 형제 응답(A1·A1b — 하나는 deleted)이 모두 기록이 된다."""
    got = V.by_id(V.recs(oa))
    assert f"qa:{OA}:A1" in got and f"qa:{OA}:A1b" in got
    paths = {
        tuple(m["src_id"] for m in got[f"qa:{OA}:{m}"]["dialogue"]["messages"])
        for m in ("A1", "A1b")
    }
    assert paths == {("R1", "A1"), ("R1", "A1b")}


def test_oa_metadata_basic_fields(oa):
    got = V.by_id(V.recs(oa))
    raw_id = {x["path"]: x["id"] for x in V.raw_rows(oa)}
    bad = []
    for mid in _assistants():
        path, row = _oa_all()[mid]
        m = got[f"qa:{OA}:{mid}"]["metadata"]
        split = "train" if "/train-" in path else "val"
        for k, want in (
            ("subset", "conversation"),
            ("src_item_id", mid),
            ("src_split", split),
            ("raw_file_id", raw_id[path]),
            ("origin_method", "human"),
        ):
            if m[k] != want:
                bad.append((mid, k, m[k], want))
    assert not bad, bad


def test_oa_src_flattens_nested_and_adds_path_lists(oa):
    """§14.3 ②: src = assistant 행의 열 전부(text 제외) — 중첩은 잎 이름으로, 겹치는 잎(name·count)은 <부모>.<잎>. + 경로 발화별 값 넷."""
    got = V.by_id(V.recs(oa))
    bad = []
    for mid in _assistants():
        src = got[f"qa:{OA}:{mid}"]["metadata"]["src"]
        row = _oa_all()[mid][1]
        chain = _oa_path(mid)
        for forbidden in ("text", "detoxify", "emojis", "labels"):
            if forbidden in src:
                bad.append((mid, f"src 에 {forbidden} 가 있음(본문·중첩 객체는 펴서 둠)"))
        for k in (
            "message_id",
            "parent_id",
            "role",
            "lang",
            "rank",
            "deleted",
            "review_result",
            "message_tree_id",
            "user_id",
            "tree_state",
        ):
            if src.get(k, "<없음>") != row[k]:
                bad.append((mid, k, src.get(k, "<없음>"), row[k]))
        for leaf, val in row["detoxify"].items():
            if src.get(leaf, "<없음>") != val:
                bad.append((mid, f"detoxify 잎 {leaf}", src.get(leaf, "<없음>")))
        for k, val in (
            ("emojis.name", row["emojis"]["name"]),
            ("emojis.count", row["emojis"]["count"]),
            ("labels.name", row["labels"]["name"]),
            ("labels.count", row["labels"]["count"]),
            ("value", row["labels"]["value"]),  # 겹치지 않는 잎은 잎 이름 그대로
        ):
            if src.get(k, "<없음>") != val:
                bad.append((mid, k, src.get(k, "<없음>"), val))
        for k, col in (
            ("path_lang", "lang"),
            ("path_rank", "rank"),
            ("path_deleted", "deleted"),
            ("path_review_result", "review_result"),
        ):
            if src.get(k, "<없음>") != [m[col] for m in chain]:
                bad.append((mid, k, src.get(k, "<없음>"), [m[col] for m in chain]))
    assert not bad, bad[:6]
    a2 = got[f"qa:{OA}:A2"]["metadata"]["src"]
    assert a2["path_lang"] == ["ko", "ko", "en", "ko"] and a2["path_review_result"] == [
        True,
        True,
        False,
        True,
    ]
    assert got[f"qa:{OA}:A1b"]["metadata"]["src"]["path_deleted"] == [False, True]


def test_oa_ledger_counts_prompters_as_without_output(oa):
    """§14.3 ②: prompter 행 → qa_records_without_output. 보존식: read = excluded + emitted + without_output."""
    mq = V.measures(oa, "qa")
    n_rows = len(_oa_all())
    n_asst, n_prom = len(_assistants()), n_rows - len(_assistants())
    led = mq["ingest.ledger"]
    assert (led["records_read"], led["records_emitted"], led["records_without_output"]) == (
        n_rows,
        n_asst,
        n_prom,
    ), led
    assert mq["ingest.qa_records_without_output"] == n_prom
    assert mq["ingest.qa_records"] == n_asst == mq["ingest.qa_items_read"]
    assert led["units_emitted"] == {"qa_records": n_asst}


def test_oa_measures_dialogue_and_categorical(oa):
    mq = V.measures(oa, "qa")
    nz = lambda d: {k: v for k, v in d.items() if v}  # noqa: E731
    assert nz(mq["ingest.qa_by_kind"]) == {"dialogue": 4}
    assert nz(mq["ingest.qa_by_subset"]) == {"conversation": 4}
    assert nz(mq["ingest.qa_by_src_split"]) == {"train": 3, "val": 1}
    assert mq["ingest.qa_dialogue_messages"]["max"] == 4
    assert nz(mq["ingest.qa_messages_by_role"]) == {"user": 5, "assistant": 5}
    assert mq["ingest.qa_role_unmapped"] == {}, "대응표 안인데 unmapped 가 비지 않음"
    card = mq["ingest.qa_label_cardinality"]
    assert {"lang", "rank", "deleted", "review_result"} <= set(card), sorted(card)


def test_oa_independent_oracles_and_product_postcheck_clean(oa):
    assert not V.oracle_problems(oa), V.oracle_problems(oa)
    probs = {k: V.postcheck(k, a, oa) for k, a in oa.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def test_oa_rejects_rows_per_file(tmp_path):
    """T9: 트리를 끊으므로 oasst2 는 행 단위 표본을 받지 않는다 → param_not_applicable. 파일 단위 표본은 받는다."""
    corpus, _ = V.corpus(OA)
    p = V.MK.params(OA, sample={"rows_per_file": 2})["params"]
    fail = V.precheck(p, corpus, tmp_path / "out")
    hit = [f for f in fail if f.error == "param_not_applicable"]
    print("oasst2 rows_per_file →", [(f.item, f.error, f.message[:80]) for f in hit[:1]])
    assert hit and "rows_per_file" in " ".join(f"{f.item} {f.message}" for f in hit)
    ok_fail = V.precheck(V.MK.params(OA, sample={"files": 1})["params"], corpus, tmp_path / "out")
    assert not ok_fail, [(f.error, f.message[:100]) for f in ok_fail]


def test_oa_files_only_sample_runs():
    r = V.ok(V.run(OA, sample={"files": 1}), "oasst2 files:1")
    mq = V.measures(r, "qa")
    assert mq["ingest.sample"]["rows_per_file"] is None
    assert not V.oracle_problems(r), V.oracle_problems(r)


# ═══════════════════ hf_sft_chat (smoltalk2 꼴) ═══════════════════
@pytest.fixture(scope="module")
def st():
    return V.ok(V.run(ST), "smoltalk2 꼴")


def _st_rel(name: str) -> str:
    """독립 오라클: location 의 두 glob → 공통 디렉터리 instruct/smol → <rel> = SFT/…·Preference/…"""
    assert V.common_prefix(V.MK.SOURCES[ST]["location"]) == "instruct/smol"
    return name


def _subset(rel: str) -> str:
    base = rel.rsplit("/", 1)[-1]
    return base.rsplit("-", 3)[0]


def test_st_artifacts_raw_and_qa_only(st):
    assert set(st.arts) == {"raw", "qa"}


def test_st_dialogue_records_ids_roles_and_think_marks_kept(st):
    """§14.3 ④·§14.2 ⑩: 대화 기록 — id·conversation_id = group_id = <rel>:<위치>, role 대응(밖 = other), 생각 구간 표지 그대로."""
    got = V.by_id(V.recs(st))
    rel = _st_rel(V.MK.SMOL_AYA)
    bad = []
    for pos, row in enumerate(V.MK.SMOL_CHAT_FILES[V.MK.SMOL_AYA], 1):
        rec = got.get(f"qa:{ST}:{rel}:{pos}")
        if rec is None:
            bad.append((pos, "기록 없음"))
            continue
        want_msgs = [
            {
                "pos": i,
                "session": None,
                "turn": i + 1,
                "speaker": m["role"],
                "role": m["role"] if m["role"] in ("user", "assistant", "system") else "other",
                "text": V.nfc(m["content"]),
                "src_id": None,
                "refs": [],
            }
            for i, m in enumerate(row["messages"])
        ]
        d = rec["dialogue"]
        if (rec["kind"], d["conversation_id"], rec["group_id"]) != (
            "dialogue",
            f"{rel}:{pos}",
            f"{rel}:{pos}",
        ):
            bad.append(
                (
                    pos,
                    "kind/conversation_id/group_id",
                    rec["kind"],
                    d["conversation_id"],
                    rec["group_id"],
                )
            )
        if d["messages"] != want_msgs:
            bad.append((pos, "messages", d["messages"]))
        m = rec["metadata"]
        if (m["subset"], m["src_split"], m["src_item_id"].rsplit(":", 1)[-1]) != (
            _subset(rel),
            "none",
            str(pos),
        ):
            bad.append((pos, "metadata", m["subset"], m["src_split"], m["src_item_id"]))
    assert not bad, bad[:4]
    first = got[f"qa:{ST}:{rel}:1"]["dialogue"]["messages"][1]["text"]
    assert first == "<think>생각 구간</think>대화 답 하나", first


def test_st_src_is_source_plus_template_leaves(st):
    got = V.by_id(V.recs(st))
    rel = _st_rel(V.MK.SMOL_AYA)
    for pos, row in enumerate(V.MK.SMOL_CHAT_FILES[V.MK.SMOL_AYA], 1):
        src = got[f"qa:{ST}:{rel}:{pos}"]["metadata"]["src"]
        want = {"source": row["source"], **row["chat_template_kwargs"]}
        assert src == want, f"pos {pos}: {src} ≠ {want}"


def test_st_preference_records_and_three_turn_row_is_parse_error(st):
    """§14.3 ④·T5: 선호 기록 = ranking 둘(chosen 1위 src_pos 0·rejected 2위 src_pos 1). 세 턴 chosen 은 records_parse_error 1 — 실행은 성공."""
    assert st.proc.returncode == 0
    got = V.by_id(V.recs(st))
    rel = _st_rel(V.MK.SMOL_PREF)
    prefs = {i: r for i, r in enumerate(V.MK.SMOL_PREF_ROWS, 1)}
    bad_pos = [i for i, r in prefs.items() if len(r["chosen"]) != 2]
    assert bad_pos == [3]
    for pos, row in prefs.items():
        rid = f"qa:{ST}:{rel}:{pos}"
        if pos in bad_pos:
            assert rid not in got, "선호 모양 밖 레코드가 기록이 됨"
            continue
        rec = got[rid]
        assert rec["kind"] == "preference" and rec["prompt"]["question"] == row["prompt"]
        assert rec["answer"]["ranking"] == [
            {"text": row["chosen"][-1]["content"], "src_pos": 0, "rank": 1},
            {"text": row["rejected"][-1]["content"], "src_pos": 1, "rank": 2},
        ], rec["answer"]["ranking"]
        assert (
            rec["metadata"]["subset"] == _subset(rel)
            and rec["metadata"]["src"]["source"] == row["source"]
        )
        assert rec["group_id"], "group_id 가 비어 있음"
    mq = V.measures(st, "qa")
    assert mq["ingest.records_parse_error"] == 1, mq["ingest.records_parse_error"]
    assert mq["ingest.ledger"]["records_excluded"]["parse_error"] == 1


def test_st_register_only_subsets_get_no_records_and_raw_marks_them(st):
    """T7: register_only_subsets 의 하위는 raw 행 exclude_reason = register_only, QA 기록 없음, 장부는 레코드 수로."""
    raw = {x["path"]: x for x in V.raw_rows(st)}
    ro_files = {V.MK.SMOL_TABLE, V.MK.SMOL_SYSCHAT}
    for f in ro_files:
        assert raw[f"instruct/smol/{f}"]["triage"]["exclude_reason"] == "register_only", f
    for f in (V.MK.SMOL_AYA, V.MK.SMOL_PREF):
        assert raw[f"instruct/smol/{f}"]["triage"]["exclude_reason"] is None, f
    ro_subsets = {_subset(f) for f in ro_files}
    got = V.recs(st)
    assert not [r["id"] for r in got if r["metadata"]["subset"] in ro_subsets]
    n_ro = sum(len(V.MK.SMOL_CHAT_FILES[f]) for f in ro_files)
    mq = V.measures(st, "qa")
    led = mq["ingest.ledger"]
    n_all = sum(len(v) for v in V.MK.SMOL_CHAT_FILES.values()) + len(V.MK.SMOL_PREF_ROWS)
    assert led["records_excluded"]["register_only"] == n_ro == 3
    assert led["records_read"] == n_all
    assert led["records_emitted"] == 3 + 3 and led["records_without_output"] == 0, led
    assert all(raw[p]["sha256"] == V.file_sha(st.corpus, p)[0] for p in raw)


def test_st_role_measures_and_categorical(st):
    mq = V.measures(st, "qa")
    assert mq["ingest.qa_role_unmapped"] == {"tool": 1}
    assert mq["ingest.qa_messages_by_role"].get("other") == 1
    card = mq["ingest.qa_label_cardinality"]
    assert {"source", "enable_thinking"} <= set(card), sorted(card)


def test_st_independent_oracles_and_product_postcheck_clean(st):
    assert not V.oracle_problems(st), V.oracle_problems(st)
    probs = {k: V.postcheck(k, a, st) for k, a in st.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def test_st_rows_per_file_sample_reads_first_m_of_each_file():
    """T2: smoltalk2 꼴 rows:1 — 고른 파일(전부)마다 앞 1 레코드. 등록만 하위 파일도 레코드 수는 꼬리 행 수."""
    r = V.ok(V.run(ST, sample={"rows_per_file": 1}), "smol rows:1")
    mq = V.measures(r, "qa")
    smp = mq["ingest.sample"]
    n_all = sum(len(v) for v in V.MK.SMOL_CHAT_FILES.values()) + len(V.MK.SMOL_PREF_ROWS)
    assert smp["records_in_sampled_files"] == n_all and smp["rows_per_file"] == 1
    led = mq["ingest.ledger"]
    assert led["records_read"] + smp["records_unread"] == n_all, (led, smp)
    got = V.recs(r)
    # 파일 넷에서 앞 1 행만: aya 대화 1, 선호 1 (등록만 하위는 기록 없음)
    assert sorted(x["kind"] for x in got) == ["dialogue", "preference"], [x["id"] for x in got]
    assert not V.oracle_problems(r), V.oracle_problems(r)


def test_st_answer_position_hist_counts_preference_first_candidate_position(st):
    """measure 문안: preference 는 「1위 후보 위치」 — chosen 이 src_pos 0 이고 1위(선호 기록 셋 모두)."""
    hist = V.measures(st, "qa")["ingest.qa_answer_position_hist"]
    assert hist.get("preference", {}).get("0") == 3, hist
