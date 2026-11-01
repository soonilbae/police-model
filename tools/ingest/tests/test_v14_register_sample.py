# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 글), 음성 대조 출력 증거
"""ingest 계약 판 14 묶음 A(ingest.md §19.3·§19.4) 독립 시험(test-engineer) — N6 register_files · N7 RLHF 를 입력으로 쓰는 run 없음 · N8 표본(glob 층화·모든 파일 열 판정·by_glob·기존 어댑터 선택 불변) · N9 회귀 · N10 잠금.

기대값은 문안에서 이 파일이 따로 계산한다(표본 고르기는 독립 오라클 origin_rules.sample_pick — NFC 경로 sha256 순). 글은 모두 지어낸 것.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import shutil
import subprocess

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v9_lib as V
import v14_lib as X
import yaml
from pmodel_testing import artifacts as A
from pmodel_testing import origin_rules as R

S121, SBK, S114, SRL = "aihub_121_corpus", "aihub_books", "aihub_114", "aihub_rlhf"
LOC121 = X.location(S121)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def el(i):
    return {
        "data_id": f"d{i}",
        "data_file": f"f{i}.txt",
        "data_title": "제목",
        "data_type": "t",
        "data_year": 2020,
        "collected_date": "2020-01-01",
        "data_institution": "기관",
        "data_author": "a",
        "data_source": "s",
        "data_ccl": "CC BY",
        "data_count": 3,
        "data_category": "c",
        "contents": f"본문 {i} 입니다.",
    }


def doc121(ids):
    return {
        "dataset_info": {"augmentation_type": "None", "augmentation_id": "0"},
        "data_info": [el(i) for i in ids],
    }


def files121(n_ts=3, n_vs=3, recs=3):
    f = {}
    for n in range(n_ts):
        f[X.fill(LOC121[0], "A", f"AB01-00-{n:02d}")] = doc121([n * 10 + j for j in range(recs)])
    for n in range(n_vs):
        f[X.fill(LOC121[1], "B", f"AB01-00-{n + 50:02d}")] = doc121(
            [500 + n * 10 + j for j in range(recs)]
        )
    return f


# ═══════════════════ N6 — register_files ═══════════════════
def test_n6_rlhf_register_only_rows_flagged_with_counts_and_no_text_or_qa():
    loc = X.location(SRL)
    f = {}
    for g in loc:
        if "*" in g:
            for n in (1, 2):
                f[X.fill(g, f"r{n}")] = [{"a": i} for i in range(3)]
        else:
            f[g] = [{"a": i} for i in range(4)]
    r = X.ok(X.run(SRL, f, over={"register_only": True}, tag="rlhf"))
    assert set(r.arts) == {"raw"}, (
        f"register_files 는 raw 만 낸다(text·qa 산출물 없음): {sorted(r.arts)}"
    )
    rows = {x["path"]: x for x in V.raw_rows(r)}
    assert set(rows) == set(f)
    for rel, x in rows.items():
        b = (r.corpus / rel).read_bytes()
        assert x["sha256"] == sha(b) and x["size"] == len(b), rel
        assert (
            x["triage"]["exclude_reason"] == "register_only"
            and "register_only" in x["triage"]["flags"]
        ), (rel, x["triage"])
    m = V.measures(r, "raw")
    total = sum(len(v) for v in f.values())
    assert m["ingest.records_read"] == total, "레코드 수는 셈만(JSON 배열 길이 합)"
    assert m["ingest.records_register_only_excluded"] == total
    led = m["ingest.ledger"]
    assert (
        led["records_excluded"]["register_only"] == total
        and led["records_emitted"] == 0
        and led["files_registered"] == len(f)
    ), led
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n6_114_out_of_scope_rows_are_marked_out_of_scope():
    loc = X.location(S114)
    f = {X.fill(loc[0], f"k{n}"): [{"x": i} for i in range(2 + n)] for n in (1, 2)}
    r = X.ok(X.run(S114, f, over={"out_of_scope_mode": "register_only"}, tag="k114"))
    assert set(r.arts) == {"raw"}
    for x in V.raw_rows(r):
        assert x["triage"]["exclude_reason"] == "out_of_scope", x["triage"]
    m = V.measures(r, "raw")
    assert m["ingest.records_out_of_scope_excluded"] == sum(len(v) for v in f.values())
    assert m["ingest.records_register_only_excluded"] is None, (
        "켜기 값(register_only)을 안 썼으면 null"
    )
    assert not X.W.oracle_problems(r)


def test_n6_with_neither_register_only_nor_out_of_scope_is_param_not_applicable():
    """조용히 다 내지 않는다: register_files 에 켜기 값도 범위 밖 하위도 없으면 거부."""
    loc = X.location(S114)
    f = {X.fill(loc[0], f"k{n}"): [{"x": 1}] for n in (1, 2)}
    r = X.run(
        S114,
        f,
        over={"out_of_scope_subsets": None, "out_of_scope_mode": None},
        sample={"files": 1},
        tag="k114_none",
    )
    assert r.proc.returncode == 2 and "param_not_applicable" in X.errors(r), (
        X.errors(r),
        r.proc.stdout[-400:],
    )


# ═══════════════════ N7 — 레시피 어느 run 도 aihub-rlhf 를 입력으로 쓰지 않음 ═══════════════════
def test_n7_no_recipe_run_consumes_the_rlhf_artifacts():
    rec = yaml.safe_load((G.ROOT / "recipes/police/recipe.yaml").read_text(encoding="utf-8"))
    consumed: list[str] = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "consumes":
                    consumed.extend(str(x) for x in _flat(v))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    def _flat(v):
        if isinstance(v, dict):
            for x in v.values():
                yield from _flat(x)
        elif isinstance(v, list):
            for x in v:
                yield from _flat(x)
        else:
            yield v

    walk(rec)
    assert consumed, "전제: consumes 가 하나도 안 읽힘(파서 오류)"
    bad = [c for c in consumed if "aihub-rlhf" in c or "aihub_rlhf" in c]
    assert not bad, f"RLHF 산출물을 입력으로 쓰는 run 이 있음: {bad}"
    # 짝 대조: 같은 방식으로 다른 산출물 이름은 읽힌다
    assert any("ingest" in c for c in consumed)
    # RLHF 는 raw 만 낸다 — 레시피 outputs 에도 text·qa 이름이 없다
    outs = [
        r
        for st in rec["stages"].values()
        if isinstance(st, dict)
        for r in st.get("runs", [])
        if r.get("id") == SRL
    ]
    assert outs and set(outs[0]["outputs"]) == {"raw"}, outs[0]["outputs"]


# ═══════════════════ N8 — 표본 ═══════════════════
def picked_paths(r) -> set[str]:
    return {x["path"] for x in V.raw_rows(r)}


def oracle_pick_per_glob(files: list[str], globs: list[str], sample: dict) -> set[str]:
    """glob 마다 따로(경로 해시 순 앞 N, fraction 이면 ceil(p × 그 glob 의 파일 수), 최소 1)."""
    out: set[str] = set()
    for g in globs:
        mine = [f for f in files if fnmatch.fnmatchcase(f, g)]
        out |= set(R.sample_pick(mine, sample))
    return out


@pytest.mark.parametrize(
    "sample",
    [{"files": 1}, {"files": 2}, {"fraction": 0.5}, {"fraction": 0.1}],
    ids=lambda s: str(s),
)
def test_n8_files_and_fraction_are_applied_per_glob(sample):
    f = files121(3, 3)
    r = X.ok(
        X.run(
            S121,
            f,
            over={"augmentation_types_allowed": ["None"]},
            sample={**sample, "rows_per_file": 1},
            tag=f"strat{sample}",
        )
    )
    want = oracle_pick_per_glob(list(f), LOC121, sample)
    assert picked_paths(r) == want, sorted(picked_paths(r) ^ want)
    # 어느 glob 도 빠지지 않는다(패턴마다 ≥ 1)
    for g in LOC121:
        assert any(fnmatch.fnmatchcase(p, g) for p in picked_paths(r)), g
    smp = V.measures(r, "raw")["ingest.sample"]
    assert smp["by_glob"] == {
        g: len([p for p in want if fnmatch.fnmatchcase(p, g)]) for g in LOC121
    }, smp["by_glob"]
    assert sum(smp["by_glob"].values()) == smp["files_sampled"] == len(want)
    for kind in ("raw", "text"):
        assert V.measures(r, kind)["ingest.sample"]["by_glob"] == smp["by_glob"], kind


def test_n8_by_glob_is_null_for_existing_adapters_and_selection_is_unchanged_from_version_12(
    tmp_path,
):
    from test_v13_compat import BASELINE_COMMIT

    base = tmp_path / "base"
    base.mkdir()
    p = subprocess.run(
        f"git -C {G.ROOT} archive {BASELINE_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        pytest.skip("기준 커밋 소스를 꺼내지 못함")
    key = "hf_smoltalk2_qwen3"  # location 이 둘(SFT·Preference)인 기존 어댑터 — 층화가 아니라 전체에서 고름
    corp, _ = V.corpus(key)
    got = {}
    for tag, src in (("old", base / "tools/ingest/src"), ("new", L.src_base())):
        out = V.fresh_dir(f"n8_{tag}") / "out"
        proc = L._exec(
            key,
            corp,
            out,
            params=V.MK.params(key, sample={"files": 2}),
            extra=(),
            src=src,
            timeout=300,
            name="p.json",
        )
        assert proc.returncode == 0, proc.stdout[-500:]
        arts = V._arts(out, key, {"files": 2})
        got[tag] = (
            {x["path"] for x in A.read_index(arts["raw"])},
            G.measures(arts["raw"])["ingest.sample"],
        )
    assert got["old"][0] == got["new"][0], "기존 어댑터의 표본 선택이 바뀜(승인 근거가 흔들림)"
    assert got["new"][1]["by_glob"] is None, "층화 어댑터가 아니면 by_glob = null"
    assert "by_glob" not in got["old"][1]


def test_n8_column_check_looks_at_every_file_not_only_the_sampled_ones():
    """precheck 는 패턴마다 첫·끝 파일을 먼저 보고 나머지는 raw 단계의 훑기가 본다 — 깨뜨리는 파일은 경로 순 가운데이고 표본(files:1)에 안 고르는 것."""
    f = files121(5, 3)
    ts = sorted(p for p in f if "TS_01_" in p)
    middle = ts[1:-1]
    picked = oracle_pick_per_glob(list(f), LOC121, {"files": 1})
    victim = next(p for p in middle if p not in picked)
    f[victim] = {"unknown_top": [1]}
    r = X.run(
        S121,
        f,
        over={"augmentation_types_allowed": ["None"]},
        sample={"files": 1, "rows_per_file": 1},
        tag="allfiles",
    )
    assert victim not in picked and victim not in (ts[0], ts[-1])
    assert r.proc.returncode == 2 and "input_schema_mismatch" in X.errors(r), (
        "고르지 않은 가운데 파일의 열 위반을 놓침"
    )


def test_n8_rows_per_file_on_container_elements_keeps_the_ledger_closed():
    f = files121(2, 2, recs=4)
    for rows in (1, 3, 10):
        r = X.ok(
            X.run(
                S121,
                f,
                over={"augmentation_types_allowed": ["None"]},
                sample={"files": 1, "rows_per_file": rows},
                tag=f"rows{rows}",
            )
        )
        n_files = len(picked_paths(r))
        want = n_files * min(rows, 4)
        smp = V.measures(r, "text")["ingest.sample"]
        assert smp["records_read"] == want and smp["rows_per_file"] == rows, (rows, smp)
        assert (
            smp["records_in_sampled_files"] == n_files * 4
            and smp["records_unread"] == n_files * 4 - want
        ), smp
        led = V.measures(r, "text")["ingest.ledger"]
        assert (
            led["records_read"] == want
            and led["files_sampled_out"] + led["files_registered"] == led["files_located"]
        ), led
        assert not X.W.oracle_problems(r), (rows, X.W.oracle_problems(r))


def test_n8_books_two_globs_each_get_a_sampled_file():
    loc = X.location(SBK)

    def para(i):
        return {
            "id": i,
            "info": {"kdc": "800"},
            "sentences": [{"original_text": f"문장 {i}"}, {"original_text": f"둘째 {i}"}],
        }

    f = {
        X.fill(loc[0], f"1{n}", "A", str(n)): {
            "chunk_number": n,
            "paragraphs": [para(f"t{n}a"), para(f"t{n}b")],
        }
        for n in (1, 2, 3)
    }
    f |= {
        X.fill(loc[1], f"2{n}", "B", str(n)): {
            "chunk_number": n,
            "paragraphs": [para(f"v{n}a"), para(f"v{n}b")],
        }
        for n in (1, 2, 3)
    }
    r = X.ok(X.run(SBK, f, sample={"files": 1, "rows_per_file": 1}, tag="bk_strat"))
    assert picked_paths(r) == oracle_pick_per_glob(list(f), loc, {"files": 1})
    assert len(V.docs(r)) == 2, "고른 파일 둘 × 읽은 행 1"


# ═══════════════════ N9 — 회귀(news_mrc·criminal 등 r4b 합성 원천) ═══════════════════
def test_n9_r4b_adapters_payload_bytes_equal_version_12(tmp_path):
    import importlib.util

    from test_v13_compat import BASELINE_COMMIT, compare_runs

    base = tmp_path / "base"
    base.mkdir()
    p = subprocess.run(
        f"git -C {G.ROOT} archive {BASELINE_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        pytest.skip("기준 커밋 소스를 꺼내지 못함")
    spec = importlib.util.spec_from_file_location("v7lib", G.FIXTURES / "v7_te" / "v7lib.py")
    v7m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v7m)
    import ingest_v3_lib as V3

    corpus = tmp_path / "corpus"
    v7m.r4b_module().build(corpus)
    rec = V3.copy_recipe(
        tmp_path / "recipe", sources_edit=v7m.news_sha_edit, single_config=True
    )  # 판 12 옛 shim 은 나눈 설정을 못 읽음
    runs = {}
    keys = ["aihub_criminal", "aihub_admin", "aihub_019", "aihub_trustbench", "aihub_news_mrc"]
    for tag, src in (("old", base / "tools/ingest/src"), ("new", L.src_base())):
        out = tmp_path / f"out_{tag}"
        args = ["--recipe", str(rec), "--out", str(out)] + [
            a for k in keys for a in ("--source", k)
        ]
        r = G.run_register(corpus, out, tmp_path / f"w_{tag}", recipe=rec, args=args, src=src)
        assert r.returncode == 0, f"{tag}: {r.stdout[-700:]}{r.stderr[-300:]}"
        runs[tag] = {n: v[0] for n, v in G.find_artifacts(out).items()}
    bad = compare_runs(runs["old"], runs["new"])
    assert set(runs["old"]) == set(runs["new"]) and len(runs["new"]) >= 8
    assert not bad, bad[:5]


# ═══════════════════ N10 — 잠금 ═══════════════════
def _sample_then(key, files, over, tag):
    """합성 corpus 에 부분 표본(파일 하나·행 1)을 먼저 돌려 승인 근거를 만들고 (corpus, out, raw id, 같은 out 에 도는 함수)를 돌려준다."""
    c = X.corpus_at(files)
    out = V.fresh_dir(f"n10_{tag}") / "out"
    n = [0]

    def go(params, extra=()):
        n[0] += 1
        return L._exec(
            key,
            c,
            out,
            params=params,
            extra=extra,
            src=L.src_base(),
            timeout=300,
            name=f"{tag}{n[0]}.json",
        )

    s = go(X.params(key, sample={"files": 1, "rows_per_file": 1}, **over))
    assert s.returncode == 0, s.stdout[-700:]
    return c, out, L.sample_raw_id(out, key), go


def test_n10_lock_refuses_unapproved_full_run_effectively_full_sample_and_incomplete_sample():
    f = files121(3, 3)
    over = {"augmentation_types_allowed": ["None"]}
    c, out, rid, go = _sample_then(S121, f, over, "lock")
    full = lambda **kw: go(X.params(S121, **{**over, **kw}))  # noqa: E731
    ap = f"D2-0254@{rid}"
    # ① 승인 값 없음
    r1 = full()
    st = json.loads((out / "_runs/register" / S121 / "status.json").read_text(encoding="utf-8"))
    names = {x["error"] for x in st["failures"]}
    assert r1.returncode == 2 and "full_run_not_approved" in names, (r1.returncode, names)
    # ② 실질 전체 표본(모든 파일 · 행 상한 ≥ 최대 레코드 수)도 승인 요구
    for shape in ({"fraction": 1}, {"files": 9}, {"rows_per_file": 99}):
        r = full(sample=shape)
        stx = json.loads(
            (out / "_runs/register" / S121 / "status.sample.json").read_text(encoding="utf-8")
        )
        assert r.returncode == 2 and "full_run_not_approved" in {
            x["error"] for x in stx["failures"]
        }, (shape, r.returncode)
    # ③ 맞는 승인은 통과(짝 대조)
    assert full(full_run_approval=ap).returncode == 0
    # ④ 표본 전 단계 미완(text 산출물 없음) → 승인 거부
    c2, out2, rid2, go2 = _sample_then(S121, f, over, "lock2")
    for d in (out2 / "ingest" / "aihub-121-corpus-text").glob("*/manifest.json"):
        shutil.rmtree(d.parent)
    r = go2(X.params(S121, **over, full_run_approval=f"D2-0254@{rid2}"))
    st2 = json.loads((out2 / "_runs/register" / S121 / "status.json").read_text(encoding="utf-8"))
    msg = next((x["message"] for x in st2["failures"] if x["error"] == "full_run_not_approved"), "")
    assert r.returncode == 2 and "text" in msg, (r.returncode, msg[:200])


def test_n10_register_files_is_not_locked_because_it_only_registers_raw_rows():
    """register_files 는 raw 만 내는 값싼 등록(문항·문서 없음)이라 표본 전용 잠금을 걸지 않는다(Q2-134 (마) 조정) — 승인 값 없이 전체 실행이 돌고, 승인 값을 주면 param_not_applicable."""
    loc = X.location(S114)
    f = {X.fill(loc[0], f"k{n}"): [{"x": i} for i in range(3)] for n in (1, 2, 3)}
    c = X.corpus_at(f)
    out = V.fresh_dir("n10_k114") / "out"
    r = L._exec(
        S114,
        c,
        out,
        params=X.params(S114, out_of_scope_mode="register_only"),
        extra=(),
        src=L.src_base(),
        timeout=300,
        name="p.json",
    )
    assert r.returncode == 0, r.stdout[-600:]
    out2 = V.fresh_dir("n10_k114b") / "out"
    r2 = L._exec(
        S114,
        c,
        out2,
        params=X.params(
            S114, out_of_scope_mode="register_only", full_run_approval="D2-0254@0123456789ab"
        ),
        extra=(),
        src=L.src_base(),
        timeout=300,
        name="p.json",
    )
    st = json.loads((out2 / "_runs/register" / S114 / "status.json").read_text(encoding="utf-8"))
    assert r2.returncode == 2 and "param_not_applicable" in {x["error"] for x in st["failures"]}
