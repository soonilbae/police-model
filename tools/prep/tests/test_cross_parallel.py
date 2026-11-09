# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, S101, E501, S311 — 시험: 필요한 자리의 늦은 import·긴 줄·결정적 난수
"""`cross` 병렬 판의 동일성 시험 — 지금 판(병렬화 전, master 1721eee)의 코드로 떠 둔 golden(`fixtures/cross_golden_s*.json`)과
**일꾼 1개·여러 개·작업 조각을 잘게 쪼갠 경우 모두** 같은 산출(표시 줄·measures 의 셈·marks.json·D 단계 셈·표본 쌍·중간 조각 분할 해시)이 나와야 한다.
가짜 문서·QA·평가 문항만 쓴다(`cross_synth.py`). golden 만드는 법: `fixtures/make_cross_golden.py`."""

from __future__ import annotations

import hashlib
import json
import random
import shutil
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

import cross_synth as S
import pytest
from pmodel_prep import cross as CX
from pmodel_prep import cross_par as PAR
from pmodel_prep import cross_run, post
from pmodel_prep import dedup as DD
from pmodel_prep.shards import read_jsonl_zst, shard_paths, write_jsonl_zst

FIX = Path(__file__).parent / "fixtures"
WORLDS = {11: 64, 12: 1000}  # seed → 원천별 정제 산출의 샤드당 문서 수


def _golden(seed: int) -> dict[str, Any]:
    return json.loads((FIX / f"cross_golden_s{seed}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def worlds(tmp_path_factory: pytest.TempPathFactory) -> dict[int, dict[str, Any]]:
    return {
        seed: S.build_world(tmp_path_factory.mktemp(f"w{seed}"), seed=seed, clean_shard_docs=sd)
        for seed, sd in WORLDS.items()
    }


def _canon(doc: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(doc, ensure_ascii=False, sort_keys=True))
    # D2-0409 길이 상한(max_compare_chars)은 golden 을 뜬 뒤 생긴 설정 — 합성 글은 모두 상한보다 훨씬 짧아 판정에 닿지 않으므로 규칙 칸에서만 뺀다
    guard = ((out.get("marks_json") or {}).get("rules") or {}).get("near_dup", {}).get("guard")
    if isinstance(guard, dict):
        guard.pop("max_compare_chars", None)
    pairs = (out.get("measures") or {}).get("prep.near_dup_pairs")
    if isinstance(pairs, dict) and pairs.get("guard_too_long") == 0:
        pairs.pop("guard_too_long")  # 같은 이유 — 상한에 걸린 판정이 0 일 때만
    return out


def _knobs(monkeypatch: pytest.MonkeyPatch, piece: int, jac: int, guard: int, rounds: int) -> None:
    monkeypatch.setattr(PAR, "PIECE_BYTES", piece)
    monkeypatch.setattr(CX, "JAC_CHUNK", jac)
    monkeypatch.setattr(CX, "GUARD_CHUNK", guard)
    monkeypatch.setattr(CX, "GUARD_ROUNDS", rounds)


# 일꾼 수 · 작업 조각 크기(바이트) · Jaccard 조각 쌍 수 · guard 조각 · guard 회차 상한(1 = 곧바로 부모가 직접 계산하는 길)
CASES = [
    (11, 1, PAR.PIECE_BYTES, CX.JAC_CHUNK, CX.GUARD_CHUNK, CX.GUARD_ROUNDS),
    (11, 5, 30_000, 7, 5, 12),
    (12, 3, 90_000, 50, 3, 1),
    (12, 4, 5_000, 3, 2, 2),
    (12, 1, 5_000, 3, 2, 2),
]


@pytest.mark.parametrize(("seed", "workers", "piece", "jac", "guard", "rounds"), CASES)
def test_marks_and_measures_equal_golden_for_any_workers_and_pieces(
    worlds: dict[int, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    seed: int,
    workers: int,
    piece: int,
    jac: int,
    guard: int,
    rounds: int,
) -> None:
    """표시 줄(marks 샤드 내용)·measures 의 셈·marks.json·D 단계 셈·표본 쌍·샤드 줄 수가 golden 과 같다."""
    _knobs(monkeypatch, piece, jac, guard, rounds)
    got = S.run_inproc(worlds[seed], f"g{seed}-{workers}-{piece}-{rounds}", workers=workers)
    want = _golden(seed)
    have = _canon(S.golden_doc(got))
    for k in want:
        if k == "phases":
            continue
        assert have[k] == want[k], k
    # 이 세계가 갈래를 실제로 지나는지(시험이 빈 껍데기가 아님) — golden 이 가진 셈으로 본다
    st = want["dedup_st"]
    assert st["near_verified"] > 50 and st["near_guard_rejected"] > 10 and st["exact_groups"] > 10
    assert want["measures"]["prep.eval_overlap_spans"]["passage"] > 0
    assert want["measures"]["prep.eval_overlap_spans"]["citation_under_80"] > 0


@pytest.mark.parametrize(
    ("seed", "workers", "piece"), [(11, 3, 40_000), (12, 1, 7_000), (12, 6, 7_000)]
)
def test_intermediate_pieces_equal_golden_including_sampled_numbering(
    worlds: dict[int, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    seed: int,
    workers: int,
    piece: int,
) -> None:
    """A·Q·D·E 네 단계의 중간 산출 — 분할(32)별 조각 파일을 이은 바이트의 줄 수·sha256, 단계 셈, 문서 위치표, 합친 표시 줄.
    `mod3` 은 문서·기록의 1/3 만 처리하는 표본 경로(건너뛴 문서도 번호는 셈)."""
    _knobs(monkeypatch, piece, 11, 7, 12)
    want = _golden(seed)["phases"]
    for tag, mod in (("all", None), ("mod3", 3)):
        got = S.phase_dump(
            worlds[seed],
            f"{tag}{workers}-{piece}",
            subset_mod=mod,
            ctl=PAR.Control(workers=workers),
        )
        assert _canon(got) == want[tag], tag


def _marks_hash(d: Path) -> list[str]:
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in shard_paths(d / "marks")]


def test_marks_shard_bytes_identical_between_one_and_many_workers(
    worlds: dict[int, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """파일 바이트(압축된 샤드)까지 같다 — 일꾼 수가 산출 정체성에 들지 않는다는 선언(cache_ignore)의 근거."""
    w = worlds[11]
    _knobs(monkeypatch, 20_000, 9, 4, 12)
    a = S.run_inproc(w, "bytes-a", workers=1)
    b = S.run_inproc(w, "bytes-b", workers=7)
    assert _marks_hash(a["dir"]) == _marks_hash(b["dir"]) != []
    assert a["dir"].name == b["dir"].name, "산출물 id(content_id 앞 12자)도 같아야 함"


# ───────────────────────── 광고 반복 줄(문서 순서에 의존하는 셈) ─────────────────────────


def test_ad_line_count_with_small_cap_matches_sequential_reference(
    worlds: dict[int, dict[str, Any]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """원천마다 처음 N 개 서로 다른 줄까지만 세는 규칙은 문서 순서에 의존 — 조각이 남긴 줄 해시를 문서 순서로 다시 세어 순차 기준과 같음."""
    from pmodel_prep import checks

    w = worlds[11]
    findings, ctx = checks.precheck(w["cp"], w["out"], command="cross")
    assert not findings
    cp = CX.prepare(ctx)
    cap = 120
    ref: dict[str, Counter[int]] = {}
    for ci, a in enumerate(cp.cleans):
        src = cp.sources[ci]
        if not bool(((cp.p.source_rules or {}).get(src)).ad):
            continue
        c = ref.setdefault(src, Counter())
        from pmodel_prep.outread import iter_out

        for rec, _attrs in iter_out(a.dir):
            if len(c) < cap:
                for ln in {x.strip() for x in rec["text"].split("\n") if len(x.strip()) >= 10}:
                    c[zlib.crc32(ln.encode("utf-8"))] += 1
    assert any(len(c) >= cap for c in ref.values()), "시험이 상한에 닿아야 뜻이 있음"
    monkeypatch.setattr(CX, "AD_LINES_CAP", cap)
    for workers, piece in ((1, PAR.PIECE_BYTES), (4, 6_000)):
        monkeypatch.setattr(PAR, "PIECE_BYTES", piece)
        wd = tmp_path / f"wd{workers}"
        wd.mkdir()
        st, _loc, _n = CX.phase_docs(cp, wd, None, PAR.Control(workers=workers))
        for src, c in ref.items():
            assert st[f"ad_lines_seen.{src}"] == len(c)
            assert st[f"ad_lines_repeated.{src}"] == sum(1 for v in c.values() if v >= 2)
            assert st[f"ad_lines_capped.{src}"] == (1 if len(c) >= cap else 0)


# ───────────────────────── 이어 하기 ─────────────────────────


def test_killed_midway_resumes_finished_pieces_and_result_is_identical(
    worlds: dict[int, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """조각 receipt 를 몇 개 남기고 일부러 죽인 뒤 다시 돌리면 끝난 조각은 재사용하고(manifest resumed_from) 결과는 golden 과 같다."""
    w = worlds[12]
    _knobs(monkeypatch, 15_000, 20, 4, 12)
    saves = {"n": 0}
    orig = PAR.Resume.save

    def dying(self: PAR.Resume, i: int, res: dict[str, Any]) -> None:
        orig(self, i, res)
        saves["n"] += 1
        if saves["n"] == 6:
            raise RuntimeError("일부러 죽임")

    monkeypatch.setattr(PAR.Resume, "save", dying)
    with pytest.raises(RuntimeError, match="일부러 죽임"):
        S.run_inproc(w, "resume-x", workers=3)
    monkeypatch.setattr(PAR.Resume, "save", orig)
    got = S.run_inproc(w, "resume-x", workers=2)
    man = json.loads((got["dir"] / "manifest.json").read_text(encoding="utf-8"))
    assert man.get("resumed_from"), "끝난 조각 receipt 를 재사용했다는 기록이 있어야 함"
    want = _golden(12)
    have = _canon(S.golden_doc(got))
    for k in want:
        if k != "phases":
            assert have[k] == want[k], k


# ───────────────────────── 진행 표시 ─────────────────────────


def test_progress_lines_and_file_show_phase_amount_and_elapsed(
    worlds: dict[int, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(PAR, "PROGRESS_SECONDS", 0.0)
    _knobs(monkeypatch, 30_000, 50, 8, 12)
    w = worlds[11]
    S.run_inproc(w, "progress-x", workers=2)
    err = capfd.readouterr().err
    assert (
        "[A 문서 훑기 — 서명·평가 대조] 시작" in err
        and "[D3 정확 Jaccard]" in err
        and "종료 검사" in err
    )
    line = next(x for x in err.splitlines() if "[A 문서 훑기 — 서명·평가 대조] 끝" in x)
    assert "/" in line and "(100.0%)" in line and "단계 경과" in line and "전체 경과" in line
    pj = json.loads((w["tmp"] / "rx_progress-x" / "progress.json").read_text(encoding="utf-8"))
    assert (
        pj["workers"] == 2 and pj["phase"] and pj["elapsed_seconds"] >= 0 and pj["phases_finished"]
    )
    assert {x["name"] for x in pj["phases_finished"]} >= {
        "A 문서 훑기 — 줄 수 세기",
        "E 평가 겹침 판정",
    }


# ───────────────────────── 작업 조각 나누기·작업자 풀 ─────────────────────────


def test_pieces_cover_every_line_exactly_once_in_order_and_skip_blank(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [{"id": f"d{i:04d}", "text": "가" * (i % 37 + 1)} for i in range(500)]
    path = tmp_path / "shard_000000.jsonl.zst"
    write_jsonl_zst(path, rows)
    # 빈 줄이 낀 샤드도 같은 줄 수·순서(읽기 쪽이 빈 줄을 건너뜀)
    monkeypatch.setattr(PAR, "PIECE_BYTES", 700)
    c = PAR.count_shard(str(path))
    assert c["n"] == 500 and len(c["pieces"]) > 5
    got = [r for i0, i1, _b in c["pieces"] for r in PAR.iter_range(path, i0, i1)]
    assert got == rows == list(read_jsonl_zst(path))
    assert c["pieces"][0][0] == 0 and c["pieces"][-1][1] == 500
    assert all(a[1] == b[0] for a, b in zip(c["pieces"], c["pieces"][1:], strict=False))


def _boom(x: int) -> int:
    if x == 3:
        raise ValueError("조각 3 에서 실패")
    return x * x


def test_worker_exception_propagates_and_results_keep_input_order() -> None:
    ctl = PAR.Control(workers=3)
    with PAR.Workers(ctl) as pool:
        assert pool.map(abs, [-5, 4, -3, 2, -1, 0, 7], label="순서") == [5, 4, 3, 2, 1, 0, 7]
    with pytest.raises(ValueError, match="조각 3"), PAR.Workers(ctl) as pool:
        pool.map(_boom, list(range(8)), label="실패")


# ───────────────────────── guard 판정을 모아 돌리는 적용 ─────────────────────────


def _naive(nd: Any, pa: list[int], pb: list[int], ver: list[list[Any]], f: Any) -> Any:
    """병렬 판 이전의 D3 루프를 그대로 옮긴 기준 — guard 를 하나씩 직접 부른다."""
    uf = DD.UnionFind()
    best_j: dict[int, float] = {}
    acc: list[tuple[int, int, float]] = []
    need: set[int] = set()
    comps: dict[int, set[int]] = {}
    rej = 0
    for pos, jac in ver:
        a, b = pa[pos], pb[pos]
        ra = uf.find(a) if a in uf.p else a
        rb = uf.find(b) if b in uf.p else b
        ga, gb = comps.get(ra, {a}), comps.get(rb, {b})
        if ga != gb and (
            len(ga | gb) > nd.guard.component_max_docs or any(not f(x, y) for x in ga for y in gb)
        ):
            rej += 1
            continue
        combined = ga | gb
        uf.union(a, b)
        comps.pop(ra, None)
        comps.pop(rb, None)
        comps[uf.find(a)] = combined
        for x in (a, b):
            best_j[x] = max(best_j.get(x, 0.0), jac)
            need.add(x)
        acc.append((a, b, jac))
    return uf.p, best_j, acc, need, rej


def _graph(seed: int) -> tuple[list[int], list[int], list[list[Any]], Any]:
    rnd = random.Random(seed)
    n = rnd.randint(8, 40)
    pa: list[int] = []
    pb: list[int] = []
    for _ in range(rnd.randint(10, 120)):
        a, b = sorted(rnd.sample(range(n), 2))
        pa.append(a)
        pb.append(b)
    ver = [[i, round(rnd.uniform(0.8, 1.0), 4)] for i in range(len(pa)) if rnd.random() < 0.85]
    p_false = rnd.choice([0.0, 0.1, 0.3])

    def f(x: int, y: int) -> bool:  # 순수·대칭 — 진짜 guard 판정이 그러함(아래 시험)
        lo, hi = (x, y) if x < y else (y, x)
        return zlib.crc32(f"{seed}:{lo}:{hi}".encode()) / 2**32 >= p_false

    return pa, pb, ver, f


@pytest.mark.parametrize("rounds", [1, 2, 3, 12])
@pytest.mark.parametrize("below", [0, 6, 10_000])
def test_guard_batching_equals_one_by_one_application_on_random_graphs(
    rounds: int, below: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """무작위 간선·무작위(순수·대칭) guard 에서 모아 돌리는 적용 = 하나씩 직접 부른 순차 적용 — 회차 상한이 1(곧바로 직접)이어도, 직접 계산으로 넘어가는 문턱이 어떻든."""
    from types import SimpleNamespace

    monkeypatch.setattr(CX, "GUARD_DIRECT_BELOW", below)
    nd = SimpleNamespace(guard=SimpleNamespace(component_max_docs=6))
    for seed in range(40):
        pa, pb, ver, f = _graph(seed)
        want = _naive(nd, pa, pb, ver, f)
        calls: list[int] = []

        def evaluate(
            qs: list[tuple[int, int]], rnd_no: int, _f: Any = f, _c: list[int] = calls
        ) -> list[bool]:
            _c.append(len(qs))
            return [_f(x, y) for x, y in qs]

        uf, best, acc, need, rej = CX._apply_with_guard(nd, pa, pb, ver, evaluate, f, rounds)
        assert (uf.p, best, acc, need, rej) == want, seed


@pytest.mark.parametrize("cap", [2, 3, 6, 32])
def test_component_split_application_equals_one_by_one_application(cap: int) -> None:
    """간선의 연결 성분별로 나눠 적용(작은 성분은 쌍 전부를 먼저 계산, 큰 성분만 모아 돌리기) = 순차 적용 — 성분 상한이 작아 큰 성분이 많은 경우부터 모두 작은 경우까지."""
    from types import SimpleNamespace

    nd = SimpleNamespace(guard=SimpleNamespace(component_max_docs=cap))
    saw_small = 0
    for seed in range(60):
        pa, pb, ver, f = _graph(seed)
        want = _naive(nd, pa, pb, ver, f)
        evaluated: list[int] = []

        def evaluate(
            qs: list[tuple[int, int]], rnd_no: int, _f: Any = f, _e: list[int] = evaluated
        ) -> list[bool]:
            _e.append(len(qs))
            return [_f(x, y) for x, y in qs]

        uf, best, acc, need, rej = CX._apply_by_component(nd, pa, pb, ver, evaluate, f)
        # 받아들인 쌍의 줄 순서만 다름(성분별로 모음) — 뒤에서 열쇠 해시로 정렬하므로 결과에 쓰이지 않음. 합침 상태·문서별 최대 값·셈은 같아야 함
        assert (uf.p, best, sorted(acc), need, rej) == (
            want[0],
            want[1],
            sorted(want[2]),
            want[3],
            want[4],
        ), (cap, seed)
        saw_small += bool(evaluated)
    assert saw_small > 0


def test_real_guard_pair_is_symmetric_so_pair_keys_may_be_unordered() -> None:
    """캐시 열쇠를 (작은 번호, 큰 번호)로 접는 근거 — 길이 비·서지 정체성·비공유 구간 판정 모두 두 글에 대칭."""
    from types import SimpleNamespace

    guard = SimpleNamespace(
        length_ratio_min=0.95, max_unmatched_chars=30, legal_sources=["precedent"]
    )
    r = random.Random(4)
    ids = [
        ((), None, None),
        (("2010고단1",), "법원", "20100101"),
        (("2010고단1",), "법원", "20100202"),
        (("2011고단9",), None, None),
        (("2010고단1",), None, None),
    ]
    cases = 0
    for _ in range(300):
        base = S.text(r, r.randint(1, 6))
        a = DD.shingle_text(base)
        b = DD.shingle_text(
            S.edit(r, base, r.randint(0, 3)) if r.random() < 0.7 else S.text(r, r.randint(1, 6))
        )
        if r.random() < 0.2:
            b = DD.shingle_text(S.insert_block(r, base, r.choice([20, 80, 120])))
        ia, ib = r.choice(ids), r.choice(ids)
        sa, sb = r.choice(["precedent", "web", "precedent"]), r.choice(["web", "precedent"])
        x = DD.guard_pair(a, b, ia, ib, sa, sb, guard)
        y = DD.guard_pair(b, a, ib, ia, sb, sa, guard)
        assert x == y
        cases += 1
    assert cases == 300


# ───────────────────────── 음성 대조: 입력을 다시 읽는 종료 검사가 여전히 잡는다 ─────────────────────────


def _rewrite_marks(d: Path, edit: Any) -> None:
    rows = [r for sp in shard_paths(d / "marks") for r in read_jsonl_zst(sp)]
    rows = edit(rows)
    for sp in shard_paths(d / "marks"):
        sp.unlink()
    write_jsonl_zst(d / "marks" / "shard_000000.jsonl.zst", rows)


_NEG_RUN: dict[str, Any] = {}


def _tampered(worlds: dict[int, dict[str, Any]], tag: str, edit: Any) -> list[tuple[str, str]]:
    w = worlds[11]
    if "got" not in _NEG_RUN:  # 한 번 돌린 산출을 사본으로 여러 번 망가뜨림
        _NEG_RUN["got"] = S.run_inproc(w, "neg-base", workers=2)
    got = _NEG_RUN["got"]
    dst = w["tmp"] / f"neg_copy_{tag}"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(got["dir"], dst)
    assert post.postcheck(dst, out=w["out"]) == [] or tag == "none", (
        "복사본은 망가뜨리기 전에 통과해야 함"
    )
    _rewrite_marks(dst, edit)
    return post.postcheck(dst, out=w["out"])


def test_postcheck_negative_controls_still_catch_tampering(
    worlds: dict[int, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    _knobs(monkeypatch, 25_000, 50, 8, 12)

    def ghost(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows.append({**next(r for r in rows if r["unit"] == "doc"), "id": "doc:없는-문서"})
        rows.sort(key=lambda r: (r["id"], r["unit"]))
        return rows

    assert any(n == "prep.marks_reference_inputs" for n, _m in _tampered(worlds, "ghost", ghost))

    def low_jac(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        r = next(r for r in rows if r.get("dup") and r["dup"]["kind"] == "near")
        r["dup"]["jaccard"] = 0.5
        return rows

    assert any(n == "prep.near_dup_verified" for n, _m in _tampered(worlds, "jac", low_jac))

    def fake_eval(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for r in rows:
            if r["unit"] == "doc" and not r.get("eval") and r["id"].startswith("aihub_books:"):
                r["eval"] = {
                    "kind": "passage",
                    "spans": [{"start": 0, "end": 1}],
                    "eval_refs": ["000000000000"],
                }
                break
        else:
            r = next(r for r in rows if r["unit"] == "doc" and not r.get("eval"))
            r["eval"] = {
                "kind": "passage",
                "spans": [{"start": 0, "end": 1}],
                "eval_refs": ["000000000000"],
            }
        return rows

    probs = _tampered(worlds, "eval", fake_eval)
    assert any(n == "prep.eval_overlap_rule" for n, _m in probs)

    def drop_flag(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        r = next(r for r in rows if r["unit"] == "record" and "hygiene_fail" in r["flags"])
        r["flags"] = ["labeler_instruction"] if "labeler_instruction" in r["flags"] else []
        r["hygiene"] = None
        return rows

    assert any(n == "prep.qa_hygiene_rule" for n, _m in _tampered(worlds, "flag", drop_flag))


def test_run_cross_unused_names_exist() -> None:
    """공개 이름이 남아 있다(다른 모듈·시험이 가져다 씀)."""
    assert callable(cross_run._sample_ids) and callable(CX.merged_rows) and CX.P_PART == 32
