# SPDX-License-Identifier: Apache-2.0
"""mix `count`(판 4, docs/tools/mix.md §14) 시험 — 작은 가짜 입력·작은 토크나이저만(census_fixture.py).

정답은 두 겹: ① census_fixture.oracle() — 제품 코드를 쓰지 않는 손 구현 ② 같은 입력의 `mix cpt` 토큰 합·`checks.dataset_items`(cpt 입력 길).
음성 대조: 표시(중복 비대표·평가 겹침·예약)가 센 값에서 정확히 그 문서들만 빼는지, 일부러 깨뜨린 소스 사본이 잡히는지(slow).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_v2_support as S
import pytest
from pmodel_mix import census, checks, rules
from pmodel_mix import partial as P
from pmodel_mix import prepview as V
from pmodel_mix.errors import Fail
from pmodel_mix.meaning import MEASURES_MEANING
from pmodel_mix.shards import read_jsonl_zst, write_jsonl_zst

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "fixtures" / "census_cpt_golden.json"
NOCACHE = {
    "PMODEL_MIX_BREAK": "none"
}  # 시험 손잡이(값이 죽기 명령이 아님) — 캐시 재사용을 끄고 다시 계산


@pytest.fixture(scope="module")
def cw(tmp_path_factory: pytest.TempPathFactory) -> CF.World:
    return CF.World(tmp_path_factory.mktemp("census_world"))


@pytest.fixture(scope="module")
def base(cw: CF.World) -> dict[str, Any]:
    rc, st, err = CF.run_count(
        cw.out, cw.root / "run-base", cw.params(num_workers=1), name="census-base"
    )
    assert rc == 0, err
    assert st is not None
    return {"status": st, "census": CF.load_census(cw.out, st), "dir": cw.out / st["census"]}


def _entry_vs_oracle(got: dict[str, Any], want: dict[str, Any]) -> None:
    for k in ("docs_in", "docs_kept", "chars_in", "chars_kept", "tokens_text"):
        assert got[k] == want[k], (k, got[k], want[k])
    assert got["dropped_by_reason"] == want["dropped"]
    assert got["tokens_kept"] == want["tokens_text"] + want["docs_kept"]


def _by_source(o: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for t in o.values():
        for s, v in t["by_source"].items():
            a = out.setdefault(
                s,
                {
                    "docs_in": 0,
                    "docs_kept": 0,
                    "chars_in": 0,
                    "chars_kept": 0,
                    "tokens_text": 0,
                    "dropped": {"excluded_upstream": 0, "doc_role": 0, "exclude_doc": 0},
                },
            )
            for k in ("docs_in", "docs_kept", "chars_in", "chars_kept", "tokens_text"):
                a[k] += v[k]
            for r, n in v["dropped"].items():
                a["dropped"][r] += n
    return out


# ───────────────────────────── 정답 대조 ─────────────────────────────


def test_census_equals_handwritten_oracle(cw, base):
    c, o = base["census"], CF.oracle(cw)
    assert list(c["by_input"]) == list(o) or set(c["by_input"]) == set(o)
    for name, want in o.items():
        _entry_vs_oracle(c["by_input"][name], want)
        assert c["by_input"][name]["excluded_upstream_causes"] == dict(
            sorted(want["causes"].items())
        )
    for s, want in _by_source(o).items():
        _entry_vs_oracle(c["by_source"][s], want)
    assert set(c["by_source"]) == {"alpha", "beta", "beta_b", "gamma", "web_x"}
    tot = c["totals"]
    for k in ("docs_in", "docs_kept", "chars_in", "chars_kept", "tokens_text"):
        assert tot[k] == CF.sums(o, k)
    # 독립 자: 입력 글자 수는 이 시험이 만든 문서 글자 수의 합 그대로(거름·토큰화와 무관한 값)
    assert tot["chars_in"] == sum(len(d["text"]) for ds in cw.docs.values() for d in ds)
    assert tot["docs_in"] == sum(len(ds) for ds in cw.docs.values())


def test_missing_is_null_not_zero(cw, base):
    """「없음」은 0 이 아님 — 남은 글이 없는 원천의 글자/토큰 비는 null(0 이 아님), 토큰 합계는 0."""
    web = base["census"]["by_source"]["web_x"]
    assert web["docs_kept"] == 0 and web["tokens_kept"] == 0 and web["chars_per_token"] is None
    assert base["census"]["totals"]["chars_per_token"] is not None
    m = json.loads((base["dir"] / "measures.json").read_text())
    assert m["mix.chars_per_token"]["by_source"]["web_x"] is None


def test_census_equals_cpt_tokens(cw, base, tmp_path):
    """같은 입력의 `mix cpt`(corpus 만)가 넣는 토큰·문서 수와 count 의 칸이 같음 — 거름이 같은 길."""
    rc, st, err = CF.run_cpt(cw, cw.root / "run-cpt")
    assert rc == 0, err
    m = json.loads((cw.out / st["binidx"] / "measures.json").read_text())
    c = base["census"]
    assert m["mix.tokens_total"] == c["totals"]["tokens_kept"]
    for name, ds in m["mix.datasets"].items():
        assert ds["docs"] == c["by_input"][name]["docs_kept"]
        assert ds["tokens"] == c["by_input"][name]["tokens_kept"]
        assert ds["chars"] == c["by_input"][name]["chars_kept"]
    led = m["mix.ledger"]["dropped"]
    for r in rules.CORPUS_DROP_REASONS:
        assert led[r] == c["totals"]["dropped_by_reason"][r]


def _ctx(cw: CF.World, **over: Any) -> checks.Ctx:
    findings, ctx = checks.precheck(cw.params(**over), cw.out, command="count")
    assert not findings, [f.message for f in findings]
    return ctx


def test_census_equals_dataset_items(cw, base):
    """cpt 의 입력 단위 길(`checks.dataset_items`, 샤드 대역·일꾼 없음)과 문서 하나씩 `encode` 한 값이 census 칸과 같음."""
    ctx = _ctx(cw)
    tok = cw.tokenizer()
    for x in ctx.of("corpus"):
        items, n_all = checks.dataset_items(x, ctx)
        kept = [t for _i, why, t, _r in items if why is None]
        e = base["census"]["by_input"][x.name]
        assert (e["docs_in"], e["docs_kept"], e["chars_kept"]) == (
            n_all,
            len(kept),
            sum(map(len, kept)),
        )
        assert e["tokens_text"] == sum(
            len(tok.encode(t, add_special_tokens=False).ids) for t in kept
        )


# ───────────────────────────── 음성 대조 — 표시가 센 값에서 그 문서들만 뺌 ─────────────────────────────


def test_marks_remove_exactly_the_marked_docs(cw, base):
    rc, st, err = CF.run_count(
        cw.out,
        cw.root / "run-nomarks",
        cw.params(marks=False, num_workers=1),
        name="census-nomarks",
    )
    assert rc == 0, err
    nm = CF.load_census(cw.out, st)
    o_nm, o_m = CF.oracle(cw, marks=False), CF.oracle(cw, marks=True)
    for (
        name,
        want,
    ) in o_nm.items():  # 표시를 안 읽으면 원본 문서 그대로(속성 구간·예약 문서도 뷰 몫이라 안 적용 — cpt 와 같은 갈래)
        _entry_vs_oracle(nm["by_input"][name], want)
    assert nm["events"] == {}
    # 표시 있음 − 표시 없음: 정확히 중복 비대표 둘(alpha:0002·gamma:0000)·예약 중복(alpha:0005)·평가 겹침(beta:0003)·예약 문서 속성(gamma:0001) 다섯이 빠짐
    assert nm["totals"]["docs_kept"] - base["census"]["totals"]["docs_kept"] == 5
    dropped = {k: base["census"]["by_input"][n]["docs_kept"] for n, k in ((n, n) for n in o_m)}
    assert dropped == {n: o_m[n]["docs_kept"] for n in o_m}
    ev = base["census"]["events"]
    assert (
        ev["duplicate"],
        ev["reserved_duplicate"],
        ev["eval_overlap"],
        ev["reserved_doc"],
        ev["eval_passage"],
    ) == (3, 1, 1, 1, 1)
    assert ev["page_role:toc"] == 1 and ev["attribute:table_cpt_excluded"] == 1
    assert (
        ev["attribute:table_excluded"] == 3
    )  # beta 둘·gamma 하나(옛 정책) — alpha 는 새 표 정책이라 안 셈
    causes = base["census"]["by_input"]
    assert causes["alpha-clean"]["excluded_upstream_causes"] == {
        "label:empty_body": 1,
        "view:duplicate": 1,
        "view:reserved_duplicate": 1,
    }
    assert causes["beta-clean"]["excluded_upstream_causes"] == {"view:eval_overlap": 1}
    assert causes["gamma-clean"]["excluded_upstream_causes"] == {
        "view:duplicate": 1,
        "view:reserved_doc": 1,
    }  # 중복+평가 겹침이 겹친 문서는 먼저 걸린 원인(중복)으로
    assert causes["web-clean"]["excluded_upstream_causes"] == {"excluded_source": 4}


def test_passage_and_attribute_spans_shorten_kept_docs(cw, base):
    """평가 지문·속성 구간은 문서를 빼지 않고 글만 줄임 — chars_kept < 같은 문서의 원문 글자 수(표 구간·그림 구간)."""
    c = base["census"]["by_input"]
    assert (
        c["beta-clean"]["docs_kept"] == 6
        and c["beta-clean"]["chars_kept"] < c["beta-clean"]["chars_in"] - 0
    )
    o = CF.oracle(cw)["beta-clean"]
    assert o["chars_kept"] == c["beta-clean"]["chars_kept"]


def test_view_cause_order_matches_prepview():
    """VIEW_CAUSES 순서 = `prepview.documents` 가 사유를 처음 정하는 순서(mark_drop → reserved_doc → surrogate → empty_view)."""
    src = (HERE.parent / "src/pmodel_mix/prepview.py").read_text(encoding="utf-8")
    order = [
        src.index(f'reason = reason or "{c}"')
        for c in ("reserved_doc", "surrogate_comparison", "empty_view")
    ]
    assert order == sorted(order)
    assert census.VIEW_CAUSES[5:] == ("reserved_doc", "surrogate_comparison", "empty_view")
    # mark_drop 안 순서: 예약 중복 → 중복 → 평가 겹침 → hygiene_fail → mask_tag
    base_mark = {"id": "x", "dup": None, "eval": None, "flags": []}
    first = {
        "reserved_duplicate": {
            **base_mark,
            "dup": {"of_reserved": True, "rep_id": "y"},
            "eval": {"kind": "item"},
            "flags": ["hygiene_fail", "mask_tag"],
        },
        "duplicate": {
            **base_mark,
            "dup": {"of_reserved": False, "rep_id": "y"},
            "eval": {"kind": "item"},
            "flags": ["hygiene_fail", "mask_tag"],
        },
        "eval_overlap": {
            **base_mark,
            "eval": {"kind": "item"},
            "flags": ["hygiene_fail", "mask_tag"],
        },
        "hygiene_fail": {**base_mark, "flags": ["hygiene_fail", "mask_tag"]},
        "mask_tag": {**base_mark, "flags": ["mask_tag"]},
    }
    for cause, mark in first.items():
        assert V.mark_drop(mark) == cause
    assert census.VIEW_CAUSES[:5] == tuple(first)


def test_exclude_surrogate_branch_matches_cpt(tmp_path):
    """표시(marks) 없이 가상 값 비교 분기(`exclude_surrogate`)만 켠 뷰 경로 — 가상 값 문서가 빠지고 cpt 와 같은 토큰."""
    w = CF.World(tmp_path / "w", marks=False)
    sur = {"pmodel__prep__surrogate": [[0, 1, 1]]}
    docs = [CF.make_doc("sur", n, attrs=sur if n in (1, 3) else None) for n in range(5)]
    clean = CF.make_clean(w.out, "sur-clean", docs, w.reg, per_shard=2)
    for flag, kept in ((False, 5), (True, 3)):
        over = {"corpus": [w.ref(clean)], "marks": False, "exclude_surrogate": flag}
        rc, st, err = CF.run_count(
            w.out, w.root / f"c{flag}", w.params(**over), name=f"s-{int(flag)}"
        )
        assert rc == 0, err
        c = CF.load_census(w.out, st)
        assert c["totals"]["docs_kept"] == kept
        if flag:
            assert c["events"] == {"surrogate_comparison": 2}
            assert c["by_input"]["sur-clean"]["excluded_upstream_causes"] == {
                "view:surrogate_comparison": 2
            }
        rc, st, err = CF.run_cpt(w, w.root / f"p{flag}", name=f"p-{int(flag)}", **over)
        assert rc == 0, err
        m = json.loads((w.out / st["binidx"] / "measures.json").read_text())
        assert m["mix.tokens_total"] == c["totals"]["tokens_kept"]


# ───────────────────────────── 결정성·일꾼·재개 ─────────────────────────────


def test_workers_do_not_change_the_bytes(cw, base):
    """일꾼 수(1 = 한 프로세스, 3, 자동)가 달라도 census.json·shards.jsonl.zst 바이트가 같고, 일꾼을 실제로 나눠 씀."""
    ref = {n: (base["dir"] / n).read_bytes() for n in ("census.json", "shards.jsonl.zst")}
    for i, w in enumerate((2, 3, 0)):
        rc, st, err = CF.run_count(
            cw.out,
            cw.root / f"run-w{i}",
            cw.params(num_workers=w),
            name=f"census-w{i}",
            env=NOCACHE,
        )
        assert rc == 0, err
        d = cw.out / st["census"]
        assert {n: (d / n).read_bytes() for n in ref} == ref
        m = json.loads((d / "measures.json").read_text())
        assert m["mix.count_workers"]["tasks"] == 7  # 샤드 3 + 2 + 1 + 1
        want = min(w, 7) if w else min(7, census.AUTO_WORKERS_MAX, len(os.sched_getaffinity(0)))
        assert m["mix.count_workers"]["workers"] == want
        assert m["mix.peak_rss_mb"] > 0 and m["mix.wall_seconds"] > 0


def test_cached_rerun_reuses_the_artifact(cw, base):
    rc, st, err = CF.run_count(
        cw.out, cw.root / "run-again", cw.params(num_workers=2), name="census-base"
    )
    assert rc == 0, err
    assert st["cached"] == {"census": True} and st["census"] == base["status"]["census"]


def _children_alive(parent_cmd_marker: str) -> list[str]:
    r = subprocess.run(["ps", "-eo", "pid,ppid,args"], capture_output=True, text=True, check=True)
    return [ln for ln in r.stdout.splitlines() if parent_cmd_marker in ln and "ps -eo" not in ln]


def test_crash_then_resume(tmp_path):
    """일부러 죽였다가(샤드 둘 뒤) 이어서 — 끝난 샤드는 다시 안 세고 결과는 안 죽은 실행과 같음, 일꾼이 고아로 남지 않음(v1 16.6 GPU-h 사고)."""
    w = CF.World(tmp_path / "w")
    p = w.params(num_workers=2)
    rc, _st, err = CF.run_count(
        w.out, w.root / "r1", p, name="census-r", env={"PMODEL_MIX_BREAK": "crash_after_chunks:2"}
    )
    assert rc == 75, err
    receipts = sorted(w.out.glob("_partial/*/count/*.receipt.json"))
    assert len(receipts) >= 2
    assert not list(w.out.glob("mix/census/*/manifest.json"))  # 죽은 실행은 manifest 를 쓰지 않음
    time.sleep(1.0)
    assert _children_alive(str(w.out)) == []  # 일꾼 고아 0(PDEATHSIG)
    rc, st, err = CF.run_count(w.out, w.root / "r2", p, name="census-r")
    assert rc == 0, err
    man = json.loads((w.out / st["census"] / "manifest.json").read_text())
    assert man["resumed_from"] is not None
    assert not list(w.out.glob("_partial/*"))  # 완성하면 부분 산출물을 지움
    got = CF.load_census(w.out, st)
    # 안 죽은 실행(같은 입력의 다른 세계)과 값이 같음
    w2 = CF.World(tmp_path / "w2")
    rc, st2, err = CF.run_count(w2.out, w2.root / "r", w2.params(num_workers=1), name="census-r")
    assert rc == 0, err
    assert got == CF.load_census(w2.out, st2)


# ───────────────────────────── 표본(--limit) ─────────────────────────────


def test_limit_sample_uses_cpt_ranking(cw):
    rc, st, err = CF.run_count(
        cw.out, cw.root / "run-limit", cw.params(limit=3, num_workers=2), name="census-limit"
    )
    assert rc == 0, err
    c = CF.load_census(cw.out, st)
    d = cw.out / st["census"]
    m = json.loads((d / "measures.json").read_text())
    assert m["mix.sample"] == {"limit": 3, "units_in": 24, "units_taken": 12}
    ext = m["mix.extrapolated_full"]
    assert (
        ext["basis"]["ratio"] == 2.0
        and ext["memory_rule"] == "per_worker"
        and ext["wall_seconds"] >= m["mix.wall_seconds"]
    )
    for name, docs in cw.docs.items():
        want_ids = rules.take_sample([x["id"] for x in docs], 3)
        assert c["by_input"][name]["docs_in"] == 3
        rows = [r for r in _shard_rows(d) if r["input"] == name]
        got_ids = {i for r in rows for i in r.get("selected", [])}
        assert got_ids == want_ids  # cpt 와 같은 표본 순위(sha256("sample:"+id) 앞 N)
    # 표본의 거름·토큰도 cpt 입력 길과 같음
    ctx = _ctx(cw, limit=3)
    tok = cw.tokenizer()
    for x in ctx.of("corpus"):
        items, n_all = checks.dataset_items(x, ctx)
        kept = [t for _i, why, t, _r in items if why is None]
        e = c["by_input"][x.name]
        assert (e["docs_in"], e["docs_kept"]) == (len(items), len(kept))
        assert e["tokens_text"] == sum(
            len(tok.encode(t, add_special_tokens=False).ids) for t in kept
        )


def _shard_rows(d: Path) -> list[dict[str, Any]]:
    return list(read_jsonl_zst(d / "shards.jsonl.zst"))


# ───────────────────────────── 시작 전 검사·입력 거부 ─────────────────────────────


def _fail(
    rc: int, st: dict[str, Any] | None, err: str, *, error: str, item: str | None = None
) -> None:
    assert rc == 2, (rc, err)
    assert st is not None and st["error_type"] == error, st
    if item is not None:
        assert item in {f["item"] for f in st["failures"]}, st["failures"]


def test_precheck_only_passes(cw):
    rc, _st, err = CF.run_count(
        cw.out, cw.root / "run-pre", cw.params(), name="census-pre", precheck_only=True
    )
    assert rc == 0, err


def test_count_rejects_derived_and_blocklist(cw):
    for extra in (
        {
            "blocklist": cw.ref(
                CF.make_blocklist(cw) if not hasattr(cw, "blocklist") else cw.blocklist, "b"
            )
        },
        {"derived": [cw.ref(cw.cleans["alpha-clean"], "d")]},
    ):
        rc, st, err = CF.run_count(
            cw.out, cw.root / "run-rej", cw.params(**extra), name="census-rej"
        )
        _fail(rc, st, err, error="param_invalid", item="params.schema")


def test_rights_deny_is_rejected(cw):
    deny = CF.make_clean(
        cw.out,
        "deny-clean",
        cw.docs["alpha-clean"],
        cw.reg,
        per_shard=3,
        rights={**dict.fromkeys(CF.mf.RIGHT_ACTIONS, "allow"), "train": "deny"},
    )
    p = cw.params(marks=False)
    p["corpus"] = [cw.ref(deny)]
    rc, st, err = CF.run_count(cw.out, cw.root / "run-deny", p, name="census-deny")
    _fail(rc, st, err, error="rights_action_denied", item="rights.train_allowed")


def test_tokenizer_probe_mismatch(cw):
    bad = CF.X.make_tokenizer_line(cw.out, cw.snap, name="census-tok-bad", tamper_probe=True)
    p = cw.params(tokenizer=cw.ref(bad, "t"))
    rc, st, err = CF.run_count(cw.out, cw.root / "run-tok", p, name="census-tok")
    _fail(rc, st, err, error="edges_tokenizer_mismatch", item="tokenizer.probes_match")


def test_prep2_clean_requires_marks(tmp_path):
    w = CF.World(tmp_path / "w", clean_version=2)
    rc, st, err = CF.run_count(w.out, w.root / "r", w.params(marks=False), name="c")
    _fail(rc, st, err, error="input_invalid", item="inputs.boundary_recheck")
    assert "marks.inputs_cover" in json.dumps(st["failures"])
    rc, st, err = CF.run_count(w.out, w.root / "r2", w.params(), name="c2")  # 표시를 주면 통과
    assert rc == 0, err


def test_marks_entry_for_missing_doc_fails_globally(tmp_path):
    """일꾼은 샤드 하나만 봐 prepview 의 「표시가 가리킨 문서가 입력에 있나」 검사를 끔 — 부모의 입력 전체 검사가 대신함."""
    w = CF.World(tmp_path / "w", marks=False)
    marks = CF.make_marks(
        w.out,
        w.cleans,
        [
            {
                "input": "alpha-clean",
                "id": "alpha:9999",
                "source": "alpha",
                "dup": CF.dup("alpha:0001"),
            }
        ],
    )
    rc, st, err = CF.run_count(
        w.out, w.root / "r", {**w.params(marks=False), "marks": w.ref(marks, "marks")}, name="c"
    )
    assert rc == 2, err
    assert st["error_type"] == "input_invalid" and "missing clean document id" in st["message"]


def test_marks_record_entry_on_clean_input_fails(tmp_path):
    w = CF.World(tmp_path / "w", marks=False)
    marks = CF.make_marks(
        w.out,
        w.cleans,
        [{"input": "alpha-clean", "id": "alpha:0001", "unit": "record", "source": "alpha"}],
    )
    rc, st, err = CF.run_count(
        w.out, w.root / "r", {**w.params(marks=False), "marks": w.ref(marks, "marks")}, name="c"
    )
    assert rc == 2, err
    assert (
        st["error_type"] == "input_invalid"
        and "record entry refers to clean document input" in st["message"]
    )


def test_unordered_ids_are_rejected(tmp_path):
    w = CF.World(tmp_path / "w", marks=False)
    docs = list(w.docs["alpha-clean"])
    bad = CF.commit_art(
        w.out,
        tool="prep",
        name="unordered-clean",
        type_="clean_text_jsonl",
        parents=[{"role": "registry", "content_id": CF.mf.read_manifest(w.reg)["content_id"]}],
        write=lambda p: CF.write_sharded(p / "documents", [docs[1], docs[0], docs[2]], 3),
        params={"registry": CF.X.ref(w.out, w.reg, "r")},
        measures={"prep.box_tables": {"kept": {"fixture": 0}}},
    )
    p = w.params(marks=False)
    p["corpus"] = [w.ref(bad)]
    rc, st, err = CF.run_count(w.out, w.root / "r", p, name="c")
    assert rc == 2, err
    assert st["error_type"] == "input_invalid" and "record.order_by_id" in st["message"]


def test_sample_input_needs_limit_and_is_taken_whole(cw):
    """표본으로 만든 정제는 limit 없는 실행의 입력이 못 됨(inputs.not_sample) — limit 이 있으면 그 입력은 표본으로 다시 자르지 않고 전부 셈(cpt 와 같음)."""
    sample = CF.make_clean(
        cw.out,
        "sample-clean",
        cw.docs["beta-clean"],
        cw.reg,
        per_shard=4,
        extra_params={"limit": 5},
    )
    p = cw.params(marks=False)
    p["corpus"] = [cw.ref(sample)]
    rc, st, err = CF.run_count(cw.out, cw.root / "run-sin", p, name="census-sin")
    _fail(rc, st, err, error="input_is_sample", item="inputs.not_sample")
    rc, st, err = CF.run_count(cw.out, cw.root / "run-sin2", {**p, "limit": 2}, name="census-sin2")
    assert rc == 0, err
    c = CF.load_census(cw.out, st)
    assert c["by_input"]["sample-clean"]["docs_in"] == len(
        cw.docs["beta-clean"]
    )  # 입력이 이미 표본 — 다시 자르지 않음
    assert c["inputs"][0]["sampled"] is False


# ───────────────────────────── 사후 검사 ─────────────────────────────


def test_postcheck_standalone_ok_and_no_training_data(cw, base):
    names = sorted(p.name for p in base["dir"].iterdir())
    assert names == [
        "census.json",
        "logs",
        "manifest.json",
        "measures.json",
        "resolved_config.yaml",
        "shards.jsonl.zst",
    ]
    assert not list(base["dir"].rglob("*.bin")) and not list(base["dir"].rglob("*.idx"))
    r = subprocess.run(
        [
            CF.sys.executable,
            "-m",
            "pmodel_mix",
            "postcheck",
            str(base["dir"]),
            "--out",
            str(cw.out),
        ],
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                filter(None, (str(CF.MIX_SRC), os.environ.get("PYTHONPATH")))
            ),
        },
        cwd=CF.REPO,
    )
    assert r.returncode == 0, r.stderr
    man = json.loads((base["dir"] / "manifest.json").read_text())
    assert (
        man["type"] == "token_census"
        and man["tokenizer_line"] == base["census"]["tokenizer"]["line"]
    )
    assert [p["role"] for p in man["parents"]] == ["corpus"] * 4 + [
        "registry",
        "tokenizer",
        "marks",
    ]
    assert man["rights"]["train"] == "allow"


def _postcheck_names(d: Path, out: Path) -> set[str]:
    return {n for n, _m in census.postcheck(d, out=out)}


def test_postcheck_catches_tampered_census(cw, base, tmp_path):
    """합계만 고친 census → sums_closed, 샤드 줄까지 맞춰 고친(안 닫힌 곳 없는) 거짓 census → 독립 재셈(count_recount)이 잡음."""
    d1 = tmp_path / "t1" / "mix" / "census" / "x1"
    shutil.copytree(base["dir"], d1)
    c = json.loads((d1 / "census.json").read_text())
    c["totals"]["tokens_text"] += 1
    (d1 / "census.json").write_text(
        json.dumps(c, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    assert "census.sums_closed" in _postcheck_names(d1, cw.out)
    # 완전히 닫힌 거짓: 한 샤드 줄·그 입력·원천·합계에 같은 +7 토큰
    d2 = tmp_path / "t2" / "mix" / "census" / "x2"
    shutil.copytree(base["dir"], d2)
    c = json.loads((d2 / "census.json").read_text())
    rows = _shard_rows(d2)
    r = next(r for r in rows if r["input"] == "alpha-clean" and r["docs_kept"])
    r["tokens_text"] += 7
    r["by_source"]["alpha"]["tokens_text"] += 7
    for e in (
        c["by_input"]["alpha-clean"],
        c["by_input"]["alpha-clean"]["by_source"]["alpha"],
        c["by_source"]["alpha"],
        c["totals"],
    ):
        e["tokens_text"] += 7
        e["tokens_kept"] += 7
        e["chars_per_token"] = round(e["chars_kept"] / e["tokens_text"], 4)
    (d2 / "census.json").write_text(
        json.dumps(c, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    write_jsonl_zst(d2 / "shards.jsonl.zst", rows)
    probs = census.postcheck(d2, out=cw.out)
    assert "mix.count_recount" in {n for n, _m in probs}
    # 샤드 줄·입력·원천·합계가 서로 닫혀 있어 그 닫힘 검사는 통과 — 남은 sums_closed 는 고치지 않은 measure 와의 불일치뿐
    closed = [m for n, m in probs if n == "census.sums_closed"]
    assert closed and all(m.startswith("mix.") for m in closed), closed


# ───────────────────────────── cpt 는 바뀌지 않음 ─────────────────────────────


def test_cpt_bytes_unchanged_by_count(cw):
    """판 4 가 cpt 의 출력 규칙을 바꾸지 않음([compat] 근거) — 판 3 코드(커밋 aafa8e1)로 같은 합성 입력에 낸 bin·idx·blend·문서 목록의 sha256 과 같음."""
    gold = json.loads(GOLDEN.read_text(encoding="utf-8"))
    rc, st, err = CF.run_cpt(cw, cw.root / "run-cpt-golden", name="census-cpt-golden")
    assert rc == 0, err
    d = cw.out / st["binidx"]
    got = {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
        and (p.suffix in (".bin", ".idx") or p.name in ("blend.json", "docs.jsonl.zst"))
    }
    # 판 5(D2-0419)가 blend.json 에 더한 `bos_prefix_ids`(빈 접두) 칸만 뺀 같은 직렬화의 해시가 판 3 의 것과 같음(나머지는 test_bos_prefix.py 가 판 4 골든으로 지킴)
    blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    assert blend.pop("bos_prefix_ids") == []
    got["blend.json"] = hashlib.sha256(
        (json.dumps(blend, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    ).hexdigest()
    assert got == gold["files"]


# ───────────────────────────── 선언 ─────────────────────────────


def test_measure_names_declared_in_tool_toml():
    names = set(MEASURES_MEANING["names"])
    from pmodel_mix import ovmix, rlmix  # noqa: PLC0415 — 판 7 M3 · 판 12 MX-ov

    assert (
        names
        == checks.CPT_MEASURES
        | checks.COUNT_MEASURES
        | checks.SFT_MEASURES
        | checks.BLEND_MEASURES
        | rlmix.RL_MEASURES
        | ovmix.PICK_MEASURES
        | ovmix.OVERLAY_MEASURES
        | frozenset(checks.BLEND_V14_MEASURES)  # 판 14 §46 — blend 가 그 파라미터를 준 run 만 냄
        | checks.NDB_MEASURES  # 판 15 §54.4 — 근접 지문 차단을 켠 run·near-allow 만 냄
        | checks.SWAP_ONLY_MEASURES  # 판 16 §55.2 — swap-apply 만 냄(mix.gen_swap · MX-qg tool-builder 가 더함 · test-engineer 확인 요청)
    )  # 판 7: sft(M1)·blend(M2)·rl(M3) 명령의 measure 가 더해짐 · 판 12: sft-pick·sft-overlay(§42)
    assert names >= checks.COUNT_ONLY_MEASURES and not (
        checks.COUNT_ONLY_MEASURES & checks.CPT_MEASURES
    )
    assert all(MEASURES_MEANING["names"][n].strip() for n in checks.COUNT_MEASURES)


def test_unit_resolve_workers_and_tally_closure():
    assert census.resolve_workers(1, 100) == 1
    assert census.resolve_workers(8, 3) == 3
    assert 1 <= census.resolve_workers(0, 1000) <= census.AUTO_WORKERS_MAX
    t = census.new_tally()
    s = census.new_tally()
    s.update(docs_in=3, docs_kept=2, chars_in=30, chars_kept=20, tokens_text=7)
    s["dropped"]["doc_role"] = 1
    census.add_tally(t, s)
    census.add_tally(t, s)
    f = census.finish_tally(t)
    assert (f["docs_in"], f["docs_kept"], f["tokens_kept"]) == (6, 4, 18)
    assert f["chars_per_token"] == round(40 / 14, 4)
    assert census.finish_tally(census.new_tally())["chars_per_token"] is None


def test_dead_worker_is_reported_with_a_way_to_resume(tmp_path, monkeypatch):
    """일꾼이 갑자기 죽으면(메모리 부족 강제 종료 등) 파이썬 예외 더미가 아니라 internal_error 와 이어 가는 길을 알림."""
    monkeypatch.setattr(census, "_run_job", lambda job: os._exit(9))
    part = P.Partial(tmp_path, "sha256:" + "ab" * 32, "count")
    jobs = [
        {"kind": "row", "name": f"j{i}", "sig": "s", "i": 0, "k": 0, "selected": None, "size": i}
        for i in range(4)
    ]
    with pytest.raises(Fail) as ei:
        census._run_jobs(part, jobs, 2, crash_after=0, knobs=None)
    assert (
        ei.value.error_type == "internal_error"
        and "일꾼 프로세스가 갑자기 끝남" in ei.value.message
    )
    assert _children_alive(str(tmp_path)) == []


def test_tree_rss_counts_this_process():
    t = census.TreeRss(interval=0.0)
    t.tick()
    assert t.peak_kb > 1000 and t.stop() > 1.0


# ───────────────────────────── 음성 대조 — 일부러 깨뜨린 소스 사본(slow) ─────────────────────────────


def _mutant(tmp_path: Path, edits: dict[str, list[tuple[str, str]]], name: str) -> Path:
    return S.mutant_src(tmp_path, edits, name=name)


@pytest.mark.slow
@pytest.mark.parametrize(
    ("label", "edits", "item"),
    [
        (
            "ignore_marks",
            {"census.py": [("_ShardMarks(ctx.marks) if ctx.marks is not None else None", "None")]},
            "mix.count_recount",
        ),
        (
            "no_eos_in_tokens_kept",
            {
                "census.py": [
                    (
                        '"tokens_kept": t["tokens_text"] + t["docs_kept"] * per_doc,',
                        '"tokens_kept": t["tokens_text"],',
                    )
                ]
            },
            "census.sums_closed",
        ),
        (
            "reversed_sample_rank",
            {
                "census.py": [
                    (
                        "top = heapq.nsmallest(limit, ((R.sample_rank(d), d) for d in ids))",
                        "top = heapq.nlargest(limit, ((R.sample_rank(d), d) for d in ids))",
                    )
                ]
            },
            "mix.count_recount",
        ),
        (
            "original_reason_ignored",
            {
                "census.py": [
                    (
                        "reason = R.corpus_reason(rec, o_reason, allowed, ex_doc, excluded_sources=excl)",
                        "reason = R.corpus_reason(rec, None, allowed, ex_doc, excluded_sources=excl)",
                    )
                ]
            },
            "mix.count_recount",
        ),
    ],
)
def test_mutants_are_caught(tmp_path, label, edits, item):
    """census.py 를 한 곳씩 깨뜨린 사본이 사후 검사·cpt 대조로 잡힘 — 깨뜨린 사본의 실행은 postcheck_failed(끝 코드 1) 이거나 값이 정답과 다름."""
    w = CF.World(tmp_path / "w")
    src = _mutant(tmp_path, edits, label)
    over: dict[str, Any] = {"limit": 3} if label == "reversed_sample_rank" else {}
    rc, st, err = CF.run_count(
        w.out, w.root / "r", w.params(num_workers=1, **over), name="m", src=src
    )
    assert rc == 1 and st is not None and st["error_type"] == "postcheck_failed", (rc, err[-800:])
    assert item in {f["item"] for f in st["failures"]}, st["failures"]


@pytest.mark.slow
def test_mutant_without_global_marks_check_passes_silently(tmp_path):
    """음성 대조 — 부모의 입력 전체 검사를 뺀 사본은 존재하지 않는 문서를 가리키는 표시를 조용히 통과시킴(그래서 검사가 필요)."""
    w = CF.World(tmp_path / "w", marks=False)
    marks = CF.make_marks(
        w.out,
        w.cleans,
        [
            {
                "input": "alpha-clean",
                "id": "alpha:9999",
                "source": "alpha",
                "dup": CF.dup("alpha:0001"),
            }
        ],
    )
    p = {**w.params(marks=False), "marks": w.ref(marks, "marks")}
    edits = {
        "census.py": [
            (
                "    if ctx.marks is None:\n        return\n    docs: Counter",
                "    return\n    docs: Counter",
            ),
            # 독립 재셈은 작은 입력을 통째로 다시 읽어 이 결함도 잡음 — 큰 입력에서는 샤드만 다시 세므로 그 길을 끈 사본으로 부모 검사의 몫만 봄
            ("FULL_RECOUNT_MAX_BYTES = 32 * 1024 * 1024", "FULL_RECOUNT_MAX_BYTES = 0"),
        ]
    }
    src = _mutant(tmp_path, edits, "noglobal")
    rc, _st, err = CF.run_count(w.out, w.root / "r", p, name="m", src=src)
    assert rc == 0, err
