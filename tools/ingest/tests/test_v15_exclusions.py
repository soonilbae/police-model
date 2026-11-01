# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""ingest 계약 판 15(ingest.md §21, D2-0273·0274·0276) 독립 시험(test-engineer) — C1 기록 제외 · C2 음성 · C3 다른 어댑터 · C4 목록 없는 run 회귀 · C5 목록 짓기 결정성 · C9 호환.

KBL 꼴 합성 축소판: 형법 변호사시험 두 해 파일(criminal2019·criminal2020)의 같은 위치 문항 다섯 쌍(정답 다름 셋 + 같음 둘) + 짝 없는 여섯째. 기대값은 §21.1·§21.2 문안에서 이 파일이 따로 계산한다.
(외삽 C6~C8·C10 은 test_v15_extrapolation.py)
"""

from __future__ import annotations

import hashlib
import resource
import subprocess
import sys
import unicodedata

import ingest_golden_lib as G
import pytest
import v9_lib as V
import v14_lib as X

KEY = "bench_kbl"
LOC = X.location(KEY)
REL19, REL20 = "bar_exam/criminal/criminal2019.json", "bar_exam/criminal/criminal2020.json"
DEC = "D2-0273"
NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731


def bar_rows(year: int):
    rows = []
    for n in range(1, 7):
        same = n <= 5
        q = f"공통 문항 {n}?" if same else f"{year}년에만 있는 문항 {n}?"
        if year == 2020 and same:
            q = NFD(f"공통  문항 {n}? ")  # 공백·NFD 잡음 — W 정규화 뒤 같아야 함
        gt = {
            1: ("A", "B"),
            2: ("B", "C"),
            3: ("C", "D"),
            4: ("C", "C"),
            5: ("E", "E"),
            6: ("A", "A"),
        }[n][0 if year == 2019 else 1]
        r = {
            "no": f"문 {n}.",
            "question": q,
            "A": f"보기 {n}가",
            "B": f"보기 {n}나",
            "C": f"보기 {n}다",
            "D": f"보기 {n}라",
            "E": f"보기 {n}마",
            "gt": gt,
            "query": f"지문 {year}-{n}",
        }
        rows.append(r)
    return rows


def kbl_files():
    know = [
        {"doc-id": i, "question": f"지식 문항 {i}?", "label": "A", "A": "가", "B": "나", "C": "다"}
        for i in (1, 2)
    ]
    reas = [
        {"doc-id": i, "question": f"추론 문항 {i}?", "label": "B", "A": "예", "B": "아니오"}
        for i in (1, 2)
    ]
    return {
        X.fill(LOC[0], "kbl_k"): know,
        X.fill(LOC[1], "kbl_r"): reas,
        X.fill(LOC[2], "criminal", "criminal2019"): bar_rows(2019),
        X.fill(LOC[2], "criminal", "criminal2020"): bar_rows(2020),
    }


def item(rel, n):
    return f"{rel}:{n}"


def good_list():
    ex = []
    for n in (1, 2, 3):
        ex.append(
            {
                "id": item(REL19, n),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL20, n),
            }
        )
        ex.append(
            {
                "id": item(REL20, n),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL19, n),
            }
        )
    for n in (4, 5):
        ex.append(
            {
                "id": item(REL20, n),
                "reason": "duplicate_item",
                "decision": DEC,
                "pair": item(REL19, n),
            }
        )
    return sorted(ex, key=lambda x: x["id"])


def run(ex=None, **kw):
    over = {"qa_extract": "all", **kw}
    if ex is not None:
        over["record_exclusions"] = ex
    return X.run(KEY, kbl_files(), over=over, tag=repr(ex)[:200] + repr(kw))


def err_names(r):
    return X.errors(r)


# ═══════════════════ C1 — 목록의 기록은 내지 않음 ═══════════════════
def test_c1_listed_records_are_not_emitted_as_qa_or_context_documents():
    r = X.ok(run(good_list()))
    ids = {x["metadata"]["src_item_id"] for x in V.recs(r)}
    want = {item(REL19, 4), item(REL19, 5), item(REL19, 6), item(REL20, 6)}
    bar = {i for i in ids if i.startswith("bar_exam/")}
    assert bar == want, f"빠짐 {sorted(want - bar)} · 넘침 {sorted(bar - want)}"
    assert len(ids) == 4 + 4, "지식·추론 문항 넷은 그대로"
    # 지문 문서도 없음 — 문서 id 는 `<source>:<src_item_id>`
    doc_ids = {d["id"] for d in V.docs(r)}
    for rel, n in [
        (REL19, 1),
        (REL19, 2),
        (REL19, 3),
        (REL20, 1),
        (REL20, 2),
        (REL20, 3),
        (REL20, 4),
        (REL20, 5),
    ]:
        assert f"{KEY}:{item(rel, n)}" not in doc_ids, (
            f"제외한 기록의 지문 문서가 나옴: {item(rel, n)}"
        )
    assert {f"{KEY}:{item(REL19, n)}" for n in (4, 5, 6)} | {f"{KEY}:{item(REL20, 6)}"} <= doc_ids
    # exclude_reason 으로 남기지 않는다(기록 자체가 없음) — types.toml 닫힌 목록을 건드리지 않는 까닭
    assert all((x["triage"]["exclude_reason"] or "") != "declared" for x in V.recs(r))
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_c1_ledger_declared_column_and_measure_counts_with_sorted_ids():
    r = X.ok(run(good_list()))
    ids_sorted = sorted(x["id"] for x in good_list())
    for kind in ("text", "qa"):
        m = V.measures(r, kind)
        led = m["ingest.ledger"]
        assert led["records_excluded"]["declared"] == 8, (kind, led)
        d = m["ingest.records_declared_excluded"]
        assert d == {
            "total": 8,
            "by_reason": {"answer_conflict": 6, "duplicate_item": 2},
            "by_decision": {DEC: 8},
            "ids": ids_sorted,
        }, (kind, d)
    raw = V.measures(r, "raw")
    assert raw["ingest.ledger"]["records_excluded"]["declared"] == 0, "raw 는 0"
    assert raw["ingest.records_declared_excluded"]["total"] == 0, raw[
        "ingest.records_declared_excluded"
    ]
    # 보존식: qa 장부에서 읽은 12+4 = 16 = 제외 8 + 낸 8
    q = V.measures(r, "qa")["ingest.ledger"]
    assert (
        q["records_read"] == 16 and q["records_emitted"] == 8 and q["records_without_output"] == 0
    ), q


def test_c1_without_a_list_nothing_is_excluded_and_the_measure_is_null():
    r = X.ok(run(None))
    assert len(V.recs(r)) == 4 + 12
    for kind in ("raw", "text", "qa"):
        assert V.measures(r, kind)["ingest.records_declared_excluded"] is None, kind
        assert V.measures(r, kind)["ingest.ledger"]["records_excluded"]["declared"] == 0


def test_c1_the_exclusion_changes_the_output_identity_only_because_params_changed():
    a = X.ok(run(None))
    b = X.ok(run(good_list()))
    assert a.arts["qa"].name != b.arts["qa"].name
    assert a.arts["raw"].name != b.arts["raw"].name, (
        "params(제외 목록)가 바뀌었으므로 raw 도 새 산출물(§21 머리)"
    )


def test_c1_postcheck_catches_a_tampered_qa_that_brings_an_excluded_record_back(tmp_path):
    import copy

    r = X.ok(run(good_list()))
    sc = V.scratch(r, tmp_path / "t")

    def add(rows):
        src = next(x for x in rows if x["metadata"]["src_item_id"] == item(REL19, 4))
        dup = copy.deepcopy(src)
        dup["id"] = f"qa:{KEY}:{item(REL19, 1)}"
        dup["metadata"]["src_item_id"] = item(REL19, 1)
        rows.append(dup)
        rows.sort(key=lambda x: x["id"])

    V.rewrite_shards(sc["qa"], "records", add)
    probs = V.postcheck("qa", sc["qa"], r, sc)
    print("제외 기록 되살림 →", [p[:110] for p in probs][:2])
    assert any("qa_item_closure" in p or "ledger_closure" in p for p in probs), probs


# ═══════════════════ C2 — 음성 ═══════════════════
def mutate_list(fn):
    ex = [dict(x) for x in good_list()]
    fn(ex)
    return ex


UNMATCHED = {
    "id 가 원천에 없음": lambda ex: ex[0].update({"id": item(REL19, 99)}),
    "pair 가 원천에 없음": lambda ex: ex[0].update({"pair": item(REL20, 99)}),
    "쌍의 질문이 다름": lambda ex: [
        x.update({"pair": item(REL20, 6)}) for x in ex if x["id"] == item(REL19, 1)
    ],
    # 위 사례는 정답 조건도 함께 어긋나 다른 검사가 가릴 수 있다 — 아래 둘은 한 조건만 어긋나게 짠 격리 사례
    "쌍의 질문만 다름(정답 다르고 양쪽 목록에 있음)": lambda ex: (
        ex.__setitem__(
            slice(None), [x for x in ex if x["id"] not in (item(REL19, 2), item(REL20, 2))]
        ),
        ex.append(
            {
                "id": item(REL19, 2),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL20, 6),
            }
        ),
        ex.append(
            {
                "id": item(REL20, 6),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL19, 2),
            }
        ),
    ),
    "answer_conflict 쌍인데 정답만 같음(양쪽 목록에 있음)": lambda ex: (
        ex.__setitem__(slice(None), [x for x in ex if x["id"] != item(REL20, 4)]),
        ex.append(
            {
                "id": item(REL19, 4),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL20, 4),
            }
        ),
        ex.append(
            {
                "id": item(REL20, 4),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL19, 4),
            }
        ),
    ),
    "answer_conflict 인데 한쪽만 목록": lambda ex: ex.__delitem__(
        next(i for i, x in enumerate(ex) if x["id"] == item(REL19, 1))
    ),
    "answer_conflict 인데 정답이 같음": lambda ex: ex.extend(
        [
            {
                "id": item(REL19, 4),
                "reason": "answer_conflict",
                "decision": DEC,
                "pair": item(REL20, 4),
            }
        ]
    ),
    "duplicate_item 인데 정답이 다름": lambda ex: [
        x.update({"reason": "duplicate_item"}) for x in ex if x["id"] == item(REL20, 1)
    ],
    "duplicate_item 인데 pair 가 목록에도 있음": lambda ex: ex.append(
        {"id": item(REL19, 4), "reason": "duplicate_item", "decision": DEC, "pair": item(REL20, 4)}
    ),
}


@pytest.mark.parametrize("name", list(UNMATCHED), ids=list(UNMATCHED))
def test_c2_list_that_does_not_match_the_source_is_record_exclusion_unmatched(name):
    ex = mutate_list(UNMATCHED[name])
    r = run(ex)
    print(name, "→", r.proc.returncode, err_names(r))
    assert r.proc.returncode == 2 and "record_exclusion_unmatched" in err_names(r), (
        name,
        err_names(r),
        r.proc.stdout[-500:],
    )
    assert not r.arts


def test_c2_unmatched_is_also_checked_on_sample_runs_for_the_whole_list():
    ex = mutate_list(UNMATCHED["쌍의 질문이 다름"])
    r = X.run(
        KEY,
        kbl_files(),
        over={"qa_extract": "all", "record_exclusions": ex},
        sample={"files": 1, "rows_per_file": 1},
        tag="unmatched_sample",
    )
    assert r.proc.returncode == 2 and "record_exclusion_unmatched" in X.errors(r), (
        "표본 실행에서도 목록 전수를 원천과 대조"
    )


MALFORMED = {
    "까닭 셋째 값": lambda ex: ex[0].update({"reason": "third_reason"}),
    "결정 번호 꼴 틀림": lambda ex: ex[0].update({"decision": "D2-12"}),
    "결정 번호 앞글자": lambda ex: ex[0].update({"decision": "d2-0273"}),
    "id 겹침": lambda ex: ex.append(dict(ex[0])),
    "id == pair": lambda ex: ex[0].update({"pair": ex[0]["id"]}),
    "키 하나 모자람": lambda ex: ex[0].pop("pair"),
    "모르는 키": lambda ex: ex[0].update({"note": "x"}),
}


@pytest.mark.parametrize("name", list(MALFORMED), ids=list(MALFORMED))
def test_c2_malformed_entries_are_param_invalid(name):
    ex = mutate_list(MALFORMED[name])
    r = run(ex)
    print(name, "→", r.proc.returncode, err_names(r))
    assert (
        r.proc.returncode == 2
        and "param_invalid" in err_names(r)
        and "record_exclusion_unmatched" not in err_names(r)
    ), (name, err_names(r))


def test_c2_good_list_is_the_control_for_every_negative_above():
    assert run(good_list()).proc.returncode == 0


# ═══════════════════ C3 — 다른 어댑터 ═══════════════════
def test_c3_record_exclusions_on_another_adapter_is_param_not_applicable():
    corp, _ = V.corpus("hf_dolly15k")
    out = V.fresh_dir("c3") / "out"
    p = V.MK.params(
        "hf_dolly15k",
        sample={"files": 1, "rows_per_file": 1},
        record_exclusions=[
            {"id": "a:1", "reason": "duplicate_item", "decision": DEC, "pair": "a:2"}
        ],
    )
    from ingest_qa_te_lib import _exec, src_base

    proc = _exec(
        "hf_dolly15k", corp, out, params=p, extra=(), src=src_base(), timeout=300, name="c3.json"
    )
    import v11_lib as X11

    assert proc.returncode == 2 and "param_not_applicable" in X11.failure_errors(
        out, "hf_dolly15k"
    ), proc.stdout[-500:]


# ═══════════════════ C4 — 목록 없는 run 의 바이트·해시 ═══════════════════
def test_c4_empty_list_equals_no_list_bytes_and_params_hash():
    a = X.ok(run(None))
    b = X.ok(run([]))
    for k in ("raw", "text", "qa"):
        assert a.arts[k].name == b.arts[k].name, f"{k}: 빈 목록이 산출물 정체를 바꿈"
        assert G.manifest(a.arts[k])["params_hash"] == G.manifest(b.arts[k])["params_hash"]


def test_c4_params_hash_payload_omits_the_default_list():
    from pmodel_ingest.params import RegisterParams

    d = X.params(KEY, qa_extract="all")["params"]
    h0 = RegisterParams.model_validate(d).hashed()
    assert "record_exclusions" not in h0
    h1 = RegisterParams.model_validate({**d, "record_exclusions": good_list()}).hashed()
    assert "record_exclusions" in h1 and len(h1["record_exclusions"]) == 8, (
        "목록이 있으면 해시 재료에 든다"
    )


def test_c4_existing_adapters_payload_bytes_still_equal_version_12(tmp_path):
    """판 15 는 더하기만 — 기존 어댑터 산출 바이트가 판 12 와 같다(B12·N9 와 같은 증거를 판 15 코드로 다시)."""
    from test_v13_compat import BASELINE_COMMIT, compare_runs

    base = tmp_path / "b"
    base.mkdir()
    p = subprocess.run(
        f"git -C {G.ROOT} archive {BASELINE_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        pytest.skip("기준 커밋 소스를 꺼내지 못함")
    import ingest_qa_te_lib as L

    key = "hf_square"
    corp, _ = V.corpus(key)
    runs = {}
    for tag, src in (("old", base / "tools/ingest/src"), ("new", L.src_base())):
        out = V.fresh_dir(f"c4_{tag}") / "out"
        assert L.run_qa(key, corp, out, params=V.MK.params(key), src=src).returncode == 0
        runs[tag] = V._arts(out, key)
    assert not compare_runs(runs["old"], runs["new"])


# ═══════════════════ C5 — 목록 짓기 결정성(실데이터 기계) ═══════════════════
SCRIPT = G.ROOT / "work/ingest-ga/excl/build_exclusions.py"
OUTS = [
    G.ROOT / "work/ingest-ga/excl/record_exclusions.toml",
    G.ROOT / "work/ingest-ga/excl/record_exclusions.srcid.toml",
]
PINNED_SRCID_SHA = "143896980a61ac5c7c666e84000e76cccb0fd79e78f5494c564aa4892b9281d4"  # ingest.md §21.1 ㉠ sha256sum


@pytest.mark.skipif(
    not (G.ROOT / "corpus/eval/KBL/bar_exam/criminal/criminal2019.json").is_file()
    or not SCRIPT.is_file(),
    reason="실제 corpus(KBL)·목록 짓기 스크립트가 없는 기계",
)
def test_c5_build_script_twice_gives_the_same_bytes_and_counts():
    def limit():
        resource.setrlimit(
            resource.RLIMIT_AS, (4_000_000_000, 4_000_000_000)
        )  # 문서의 ulimit -v 4000000(KB)

    sums, outs = [], []
    for _ in range(2):
        p = subprocess.run(
            [sys.executable, "-I", str(SCRIPT)],
            capture_output=True,
            text=True,
            cwd=G.ROOT,
            preexec_fn=limit,
            timeout=600,
        )
        if p.returncode != 0 and "output/ingest/bench-kbl-qa" in (p.stdout + p.stderr):
            pytest.skip("대조용 기존 KBL qa 산출물(output/)이 이 기계에 없음")
        assert p.returncode == 0, (p.stdout + p.stderr)[-800:]
        outs.append(p.stdout)
        sums.append([hashlib.sha256(f.read_bytes()).hexdigest() for f in OUTS])
    assert sums[0] == sums[1], "두 번 지은 목록이 다름(결정성)"
    assert (
        "40" in outs[0]
        and "33" in outs[0]
        and "answer_conflict 33" in outs[0]
        and "duplicate_item 7" in outs[0]
    ), outs[0][-400:]
    assert sums[0][1] == PINNED_SRCID_SHA, "목록 사본이 §21.1 에 박은 sha256 과 다름"
    assert (
        len(
            [
                ln
                for ln in OUTS[1].read_text(encoding="utf-8").splitlines()
                if ln.strip().startswith("{")
            ]
        )
        == 73
    )


# ═══════════════════ C9 — 판 12~14 산출물 호환 ═══════════════════
def test_c9_older_version_artifacts_pass_the_current_standalone_postcheck(tmp_path):
    """기준 커밋(판 12)의 진짜 산출물 + 지금 코드로 만든 묶음 A 산출물(판 14 몫)을 지금 단독 재검사로."""
    import shutil

    import test_v13_compat as C13

    base = tmp_path / "b"
    base.mkdir()
    p = subprocess.run(
        f"git -C {G.ROOT} archive {C13.BASELINE_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        pytest.skip("기준 커밋 소스를 꺼내지 못함")
    _out, corp, arts = C13._old_run(base / "tools/ingest/src", "hf_dolly15k", "c9")
    for kind, d in arts.items():
        probs = C13._recheck(d, corp)
        assert not probs, (kind, probs[:2])
    # since: 판 14 이하 산출물에 판 15 의 새 measure 를 요구하지 않는다
    from pmodel_ingest import checks

    assert "ingest.records_declared_excluded" not in checks.measure_names_at(14)
    assert "ingest.records_declared_excluded" in checks.measure_names_at(15)
    shutil.rmtree(tmp_path / "b", ignore_errors=True)
