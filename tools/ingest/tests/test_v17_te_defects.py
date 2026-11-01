# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 17(ingest.md §22.4·§22.10) 작은 결함 시험(test-engineer) — SD1(빈 발화)·SD3(위키문헌 제목)·SD4(회귀: 기본값에서 출력 불변). SD2(독해 중복)는 파라미터가 들어오면.

새 파라미터(`empty_message`·`title_case_scope`)는 기본 null = 지금 동작이라 params 해시에서 빠지고 기존 산출물은 바이트·params 해시가 같다(SD4 가 기준 커밋 소스와 대조).
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v9_lib as V
import v13_lib as W
import v14_lib as X14
import v16_data as D
import v16_lib as X
from test_v13_compat import compare_runs
from test_v14_docs import S121, el, info

ROOT = G.ROOT
HEAD_COMMIT = "HEAD"  # 판 16 까지를 담은 커밋(이 회차 전 마지막 커밋) — 판 17 의 새 파라미터가 기본값일 때 그 위에서 출력이 같아야 함


# ═══════════════════ SD1 — 빈 발화 ═══════════════════
TECH = "aihub_tech_multisession"
TLOC = X14.location(TECH)[0]


def tech_files() -> dict:
    t = D.turn
    return {
        X.fill(TLOC, "001"): D.tech(
            "TECH-001.json",
            "m1",
            "speaker1",
            "speaker2",
            [[t("speaker1", "정상 질문"), t("speaker2", "정상 답")]],
        ),
        X.fill(TLOC, "002"): D.tech(
            "TECH-002.json",
            "m2",
            "speaker1",
            "speaker2",
            [
                [
                    t("speaker1", "첫 질문"),
                    t("speaker2", ""),
                    t("speaker1", "둘째 질문"),
                    t("speaker2", "둘째 답"),
                ]
            ],
        ),
        X.fill(TLOC, "003"): D.tech(
            "TECH-003.json",
            "m3",
            "speaker1",
            "speaker2",
            [[t("speaker1", "  "), t("speaker2", "")]],
        ),  # 발화가 모두 빔
        X.fill(TLOC, "004"): D.tech(
            "TECH-004.json",
            "m4",
            "speaker1",
            "speaker2",
            [[t("speaker1", "넷째 질문"), t("speaker2", "  \n "), t("speaker2", "넷째 답")]],
        ),  # 공백뿐 발화
    }


def tech_run(**over):
    return X14.run(
        TECH,
        tech_files(),
        over={"qa_extract": "all", **over},
        approve=True,
        tag=str(sorted(over.items())),
    )


def _msgs(rec):
    return rec["dialogue"]["messages"]


def test_sd1_default_keeps_the_old_behaviour_one_empty_utterance_fails_the_whole_session():
    r = X14.ok(tech_run())
    assert {x["metadata"]["src_item_id"] for x in V.recs(r)} == {"TECH-001"}
    assert V.measures(r, "qa")["ingest.ledger"]["records_excluded"]["parse_error"] == 3, (
        "빈 발화가 든 세션 셋(002·003·004)이 통째로 형식 오류"
    )
    r2 = X14.ok(tech_run(empty_message="error"))
    assert {x["id"] for x in V.recs(r2)} == {x["id"] for x in V.recs(r)}, (
        "empty_message=error 는 기본과 같음"
    )


def test_sd1_drop_keeps_the_session_without_the_empty_message_and_flags_it():
    r = X14.ok(tech_run(empty_message="drop"))
    by = {x["metadata"]["src_item_id"]: x for x in V.recs(r)}
    assert set(by) == {"TECH-001", "TECH-002", "TECH-004"}, "발화가 모두 빈 003 만 형식 오류"
    m2 = _msgs(by["TECH-002"])
    assert [m["text"] for m in m2] == ["첫 질문", "둘째 질문", "둘째 답"] and [
        m["role"] for m in m2
    ] == ["user", "user", "assistant"]
    assert [m["pos"] for m in m2] == [0, 1, 2], "pos 는 실린 메시지로 0 부터 다시"
    assert [m["turn"] for m in m2] == [1, 3, 4], (
        "원천 차례(turn)는 그대로 — 빈 발화가 있던 자리 2 가 비어 있음"
    )
    m4 = _msgs(by["TECH-004"])
    assert (
        [m["text"] for m in m4] == ["넷째 질문", "넷째 답"]
        and [m["turn"] for m in m4] == [1, 3]
        and [m["pos"] for m in m4] == [0, 1]
    ), "공백뿐 발화도 빈 발화"
    assert by["TECH-002"]["triage"]["flags"] == ["empty_message_dropped"] and by["TECH-004"][
        "triage"
    ]["flags"] == ["empty_message_dropped"]
    assert (
        by["TECH-001"]["triage"]["flags"] == []
        and by["TECH-002"]["triage"]["exclude_reason"] is None
    )
    assert V.measures(r, "qa")["ingest.qa_flag_counts"]["empty_message_dropped"] == 2
    assert V.measures(r, "qa")["ingest.ledger"]["records_excluded"]["parse_error"] == 1


def test_sd1_negative_control_a_drop_that_renumbers_turn_is_caught(tmp_path):
    """음성 대조: 빈 발화를 건너뛰며 turn 도 새로 매기는 도구 사본은 위 시험의 turn 기대([1,3,4])를 깬다 — 시험이 원천 차례를 보고 있음."""
    mut = L.copy_src(tmp_path / "m")
    f = mut / "pmodel_ingest" / "adapters" / "jsonqa.py"
    t = f.read_text(encoding="utf-8")
    key = '"turn": ti'
    if key not in t:
        pytest.skip("jsonqa.py 의 turn 줄이 바뀜 — 변이를 새로 지어야 함")
    f.write_text(t.replace('"turn": ti', '"turn": len(metas) + 1', 1), encoding="utf-8")
    r = X14.run(
        TECH,
        tech_files(),
        over={"qa_extract": "all", "empty_message": "drop"},
        approve=True,
        src=mut,
        tag="sd1mut",
    )
    if r.proc.returncode != 0:
        return  # 독립 재검사가 먼저 걸렸어도 잡힌 것
    by = {x["metadata"]["src_item_id"]: x for x in V.recs(r)}
    assert [m["turn"] for m in _msgs(by["TECH-002"])] != [1, 3, 4]


# ═══════════════════ SD2 — 독해 중복 ═══════════════════
MRC = "aihub_mrc151"
MLOC = X14.location(MRC)


def _el(did: str, tag: str, answer: str = "글") -> dict:
    return D.doc151(
        did,
        [
            D.para151(
                f"{did}c",
                f"{tag} 지문 글입니다",
                [D.q151(f"Q{tag}", 1, f"{tag} 질문", answer, len(f"{tag} 지문 "))],
            )
        ],
    )


def mrc_files() -> dict:
    a = _el("DA", "가")
    return {
        X.fill(MLOC[0], "span_extraction"): {
            "Dataset": {},
            "data": [a, _el("DB", "나"), dict(a), _el("DA", "가", answer="지")],
        },  # 셋째 = 첫째와 같은 내용, 넷째 = 같은 문서·문항 id 에 다른 정답(중복 아님)
        X.fill(MLOC[0], "text_entailment"): {
            "Dataset": {},
            "data": [dict(a), _el("DC", "다")],
        },  # 다른 파일의 같은 내용도 둘째 이후
        X.fill(MLOC[1], "span_extraction"): {"Dataset": {}, "data": [_el("DV", "검")]},
    }


def mrc_run(**over):
    return X14.ok(
        X14.run(
            MRC,
            mrc_files(),
            over={"qa_extract": "all", **over},
            approve=True,
            tag=f"mrc{sorted(over.items())}",
        )
    )


def test_sd2_default_keeps_duplicate_records_and_counts_none():
    r = mrc_run()
    led = V.measures(r, "qa")["ingest.ledger"]
    assert led["records_excluded"]["duplicate_record"] == 0 and led["records_read"] == 7
    ids = sorted(x["id"] for x in V.recs(r))
    assert (
        ids.count("qa:aihub_mrc151:Q가") == 1
        and "qa:aihub_mrc151:Q가:2" in ids
        and "qa:aihub_mrc151:Q가:3" in ids
    ), ids  # 중복 레코드의 문항도 나가 id 에 :2·:3


def test_sd2_drop_counts_each_later_duplicate_record_and_keeps_the_first_occurrence_only():
    r = mrc_run(drop_duplicate_records=True)
    led = V.measures(r, "qa")["ingest.ledger"]
    assert led["records_excluded"]["duplicate_record"] == 2, (
        "같은 내용의 둘째(같은 파일)·셋째(다른 파일) 레코드 둘"
    )
    assert led["records_read"] == 7
    ids = sorted(x["id"] for x in V.recs(r))
    assert [i for i in ids if i.startswith("qa:aihub_mrc151:Q가")] == [
        "qa:aihub_mrc151:Q가",
        "qa:aihub_mrc151:Q가:2",
    ], "첫 출현 하나와 정답이 다른 레코드(중복 아님 — 같은 문항 id 라 :2)만"
    assert len(ids) == 5, ids  # 가(첫 출현)·나·가(다른 정답)·다·검
    docs = [d["id"] for d in V.docs(r)]
    assert len(docs) == len(set(docs)), "문서 id 가 겹침"


def test_sd2_negative_control_a_duplicate_check_on_the_id_alone_is_caught(tmp_path):
    """음성 대조: 내용이 아니라 문서 id 만 같으면 중복으로 보는 사본은 정답이 다른 레코드까지 버려 위 개수를 깬다."""
    mut = L.copy_src(tmp_path / "m")
    f = mut / "pmodel_ingest" / "qaflow.py"
    t = f.read_text(encoding="utf-8")
    old = 'return hashlib.sha256(json.dumps(e, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()'
    if old not in t:
        pytest.skip("qaflow.record_signature 가 바뀜 — 변이를 새로 지어야 함")
    f.write_text(t.replace(old, 'return str(e.get("doc_id"))', 1), encoding="utf-8")
    r = X14.run(
        MRC,
        mrc_files(),
        over={"qa_extract": "all", "drop_duplicate_records": True},
        approve=True,
        src=mut,
        tag="mrcmut",
    )
    if r.proc.returncode != 0:
        return  # 독립 재검사가 먼저 걸렸어도 잡힌 것
    assert V.measures(r, "qa")["ingest.ledger"]["records_excluded"]["duplicate_record"] != 2


# ═══════════════════ SD3 — 위키문헌 판결 제목 ═══════════════════
LOC121 = X14.location(S121)
HEON = ["헌가", "헌나", "헌다", "헌라", "헌마", "헌바", "헌사", "헌아"]


def wiki_files():
    ts = [
        el(1, "법원 다 사건", title="2001다12345", inst="위키문헌"),
        el(5, "법원 도 사건", title="2018도1234", inst="위키문헌"),
        el(6, "사건번호 꼴이 아닌 위키 제목", title="민법", inst="위키문헌"),
        el(7, "다른 기관의 헌재 꼴", title="2019헌마9", inst="국가기관"),
    ]
    ts += [
        el(20 + i, f"헌재 {code}", title=f"20{10 + i}{code}{i + 1}", inst="위키문헌")
        for i, code in enumerate(HEON)
    ]
    return {
        X.fill(LOC121[0], "A", "AB01-00-01"): {"dataset_info": info(), "data_info": ts},
        X.fill(LOC121[1], "B", "AB01-00-02"): {
            "dataset_info": info(),
            "data_info": [el(9, "검증 쪽 본문")],
        },
    }


def wiki_texts(scope):
    over = {
        "augmentation_types_allowed": ["None"],
        **({"title_case_scope": scope} if scope else {}),
    }
    r = X14.ok(X14.run(S121, wiki_files(), over=over, approve=True, tag=f"wiki{scope}"))
    return {d["text"] for d in V.docs(r)}, r


COURT_FILTERED = {"법원 다 사건", "법원 도 사건"}
HEON_TEXTS = {f"헌재 {c}" for c in HEON}
KEPT_ALWAYS = {"사건번호 꼴이 아닌 위키 제목", "다른 기관의 헌재 꼴", "검증 쪽 본문"}


@pytest.mark.parametrize("scope", [None, "all"])
def test_sd3_default_filters_every_court_and_constitutional_case_title(scope):
    texts, _r = wiki_texts(scope)
    assert texts == KEPT_ALWAYS, sorted(texts ^ KEPT_ALWAYS)


def test_sd3_court_only_keeps_all_eight_constitutional_case_codes_and_still_filters_court_cases():
    texts, _r = wiki_texts("court_only")
    assert texts == KEPT_ALWAYS | HEON_TEXTS, sorted(texts ^ (KEPT_ALWAYS | HEON_TEXTS))
    assert not (texts & COURT_FILTERED)


def test_sd3_negative_control_court_only_that_filters_nothing_or_everything_is_caught(tmp_path):
    """음성 대조: 헌재 구분 정규식이 아무것도 못 잡는 사본은 헌재 결정이 거름에 남아(문서 없음) 위 기대를 깬다."""
    mut = L.copy_src(tmp_path / "m")
    f = mut / "pmodel_ingest" / "adapters" / "jsonrec.py"
    t = f.read_text(encoding="utf-8")
    old = 'CONSTITUTIONAL_CASE = re.compile(r"^\\d{2,4}헌")'
    if old not in t:
        pytest.skip("jsonrec.py 의 헌재 정규식이 바뀜 — 변이를 새로 지어야 함")
    f.write_text(
        t.replace(old, 'CONSTITUTIONAL_CASE = re.compile(r"^$NEVER")', 1), encoding="utf-8"
    )
    over = {"augmentation_types_allowed": ["None"], "title_case_scope": "court_only"}
    r = X14.run(S121, wiki_files(), over=over, approve=True, src=mut, tag="wikimut")
    assert r.proc.returncode != 0 or {d["text"] for d in V.docs(r)} != KEPT_ALWAYS | HEON_TEXTS


# ═══════════════════ SD4 — 회귀: 기본값에서 출력·params 해시 불변 ═══════════════════
def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, G.FIXTURES / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def head_src(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("head_src")
    p = subprocess.run(
        f"git -C {ROOT} archive {HEAD_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/ingest/src/pmodel_ingest").is_dir():
        pytest.skip(f"기준 커밋 {HEAD_COMMIT} 소스를 꺼내지 못함")
    return base / "tools/ingest/src"


B_KEYS = [
    "aihub_civil",
    "aihub_mrc151",
    "aihub_rag",
    "aihub_tech_multisession",
    "aihub_assembly",
    "aihub_civil_complaint",
    "aihub_public_complaint",
    "aihub_summary_report",
    "aihub_knowledge_dialog",
    "aihub_empathy_dialog",
    "aihub_national_archives",
]


@pytest.fixture(scope="module")
def sd4_corpus(tmp_path_factory) -> Path:
    c = tmp_path_factory.mktemp("sd4") / "corpus"
    for _k, (files, _pre) in D.b_world(ROOT / "recipes" / "police").items():
        X.put(c, files)
    for k in (*X14.SYNTH_KEYS_DOC, *X14.SYNTH_KEYS_REG):
        X14.build_synthetic(c, k)
    _load("make_v13", "v13_dev/make_v13.py").build_all(c)
    return c


OVER = {
    "aihub_assembly": {"out_of_scope_mode": "register_only"},
    "aihub_national_archives": {"out_of_scope_mode": "register_only"},
    "aihub_114": {"out_of_scope_mode": "register_only"},
    "aihub_rlhf": {"register_only": True},
}  # 레시피가 config(qa.out_of_scope·켜기 값)에서 넣는 값 — 꾸러미 직접 호출이라 시험이 줌


def _params(key):
    over = OVER.get(key, {})
    return (
        X14.params(key, **over)
        if key in (*X14.SYNTH_KEYS_DOC, *X14.SYNTH_KEYS_REG)
        else W.params(key, **over)
    )


@pytest.mark.parametrize(
    "key", [*B_KEYS, *X14.SYNTH_KEYS_DOC, *X14.SYNTH_KEYS_REG, "bench_kbl", "bench_kobbq"]
)
def test_sd4_defaults_keep_payload_bytes_and_params_hash_of_the_previous_version(
    head_src, sd4_corpus, tmp_path, key
):
    runs, man = {}, {}
    for tag, src in (("old", head_src), ("new", L.src_base())):
        out = tmp_path / f"out_{tag}"
        proc = L.run_qa(key, sd4_corpus, out, params=_params(key), src=src)
        assert proc.returncode == 0, f"{tag}: {proc.stdout[-700:]}{proc.stderr[-300:]}"
        runs[tag] = V._arts(out, key)
        man[tag] = {k: G.manifest(v)["params_hash"] for k, v in runs[tag].items()}
    assert set(runs["old"]) == set(runs["new"])
    assert not compare_runs(runs["old"], runs["new"]), compare_runs(runs["old"], runs["new"])[:3]
    assert man["old"] == man["new"], "새 파라미터가 기본값인데 params 해시가 달라짐"
