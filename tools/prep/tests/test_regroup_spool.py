# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, S101, E501 — 시험: 필요한 자리의 늦은 import·긴 줄
"""재묶음(regroup) — 입력이 id 문자열 순이라 같은 원본 파일(raw_file_id) 문단이 이어지지 않아도 되는 것(v1 사고가 아닌 v2 aihub_books 전체 실행 실패 2026-11-06).

합성 입력만. 기대값은 구현과 따로(itertools·정수 정렬로) 다시 셈한다(독립 자). 단위(섞인 입력·음성 대조·결정성·재개·일찍 알림)와
하위 프로세스 종단(끊었다 재개한 바이트가 처음부터 한 번에 돌린 것과 같음)을 본다.
"""

from __future__ import annotations

import itertools
import json
import random
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import prep_v2_world as W
import pytest
from pmodel_prep import clean as CL
from pmodel_prep import post
from pmodel_prep.shards import dumps, read_jsonl_zst
from test_subset_keep_rate import BOOK_RULE, _docs, _meas, full_run, make_world, params_for

RULE = SimpleNamespace(
    subset="unscramble",
    key=["raw_file_id", "src.kdc", "src.published_year", "src.birth_year", "src.jobs"],
    order="src.id",
    min_run=2,
)


def para(
    raw: str,
    no: int,
    *,
    kdc: str = "001",
    sub: str = "unscramble",
    tri: str | None = None,
    text: str | None = None,
) -> dict[str, Any]:
    """`aihub_books:unscramble:BOOK.<번호>:<kdc>` 꼴(ingest 와 같은 id 구성) — 번호가 문자열로 정렬되면 자릿수가 다른 번호가 섞인다."""
    src = {
        "subset": sub,
        "id": f"BOOK.{no}",
        "kdc": kdc,
        "published_year": 2000,
        "birth_year": 1950,
        "jobs": ["작가"],
    }
    meta: dict[str, Any] = {
        "raw_file_id": raw,
        "src": src,
        "triage": {"flags": [], "exclude_reason": tri},
    }
    return W.text_doc(
        f"b:{sub}:BOOK.{no}:{kdc}", text or f"{raw} 의 {no} 번째 문단입니다.", source="b", **meta
    )


def by_id(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(docs, key=lambda r: r["id"])


def mixed_input(seed: int = 7) -> list[dict[str, Any]]:
    """원본 파일 여섯 개 — 번호 대역의 자릿수가 달라 id 문자열 순에서 서로 끼어든다. 끊김·열쇠 바뀜·제외 표시·다른 하위셋 섞음."""
    rng = random.Random(seed)
    docs: list[dict[str, Any]] = []
    bases = [
        20001,
        200020,
        9995,
        99995,
        1000,
        1000000,
    ]  # R2·R3 은 자릿수 경계(9999→10000, 99999→100000)를 넘음
    for r, base in enumerate(bases):
        no = base
        for n_i in range(40):
            roll = (
                rng.random() if n_i >= 12 else 1.0
            )  # 처음 12 개는 끊김 없이(자릿수 경계를 넘는 묶음이 반드시 생기게)
            if roll < 0.12:
                no += 2  # 번호가 끊김
            elif roll < 0.2:
                docs.append(
                    para(f"R{r}", no, kdc="002")
                )  # 같은 번호대에 열쇠가 다른 문단 → 이어지지 않음
                no += 1
                continue
            elif roll < 0.25:
                docs.append(para(f"R{r}", no, tri="empty_body"))  # 상류가 제외 표시 → 대상 아님
                no += 1
                continue
            docs.append(para(f"R{r}", no))
            no += 1
        docs.append(para(f"R{r}", 5 + r, sub="numbered"))  # 다른 하위셋 — 대상 아님
    # 중복 번호(같은 번호 두 문단 — 다른 kdc 라 id 는 다름)
    docs.append(para("R0", 20003, kdc="009"))
    ids = {d["id"] for d in docs}
    assert len(ids) == len(docs)
    return by_id(docs)


def oracle(docs: list[dict[str, Any]], rule: Any = RULE) -> tuple[set[tuple[str, ...]], set[str]]:
    """독립 자 — (묶음들(문단 id 의 번호 순 튜플), 낱개 id). 원본 파일마다 번호(정수) 순으로 훑으며 번호가 +1 이고 열쇠가 같으면 잇는다."""
    cand = []
    for d in docs:
        m = d["metadata"]
        if m["src"]["subset"] != rule.subset or m["triage"]["exclude_reason"]:
            continue
        s = m["src"]
        cand.append(
            (
                m["raw_file_id"],
                int(s["id"].split(".")[1]),
                d["id"],
                (s["kdc"], s["published_year"], s["birth_year"], tuple(s["jobs"])),
            )
        )
    groups: set[tuple[str, ...]] = set()
    singles: set[str] = set()
    cand.sort(key=lambda t: (t[0], t[1], t[2]))
    for _raw, items in itertools.groupby(cand, key=lambda t: t[0]):
        seq = list(items)
        runs: list[list[tuple]] = []
        for t in seq:
            if runs and runs[-1][-1][1] + 1 == t[1] and runs[-1][-1][3] == t[3]:
                runs[-1].append(t)
            else:
                runs.append([t])
        for run in runs:
            if len(run) >= rule.min_run:
                groups.add(tuple(t[2] for t in run))
            else:
                singles.update(t[2] for t in run)
    return groups, singles


def run_stream(
    docs: list[dict[str, Any]], root: Path, *, rule: Any = RULE
) -> tuple[list[tuple[str, dict[str, Any], bool]], Counter[str], CL.RegroupSpool]:
    st: Counter[str] = Counter()
    spool = CL.RegroupSpool(root, rule)
    out = list(CL.regroup_stream(iter(docs), lambda: iter(docs), spool, rule, st))
    return out, st, spool


def digest(out: list[tuple[str, dict[str, Any], bool]]) -> bytes:
    return "\n".join(f"{w}\t{f}\t{dumps(r)}" for w, r, f in out).encode("utf-8")


def groups_of(out: list[tuple[str, dict[str, Any], bool]]) -> tuple[set[tuple[str, ...]], set[str]]:
    groups = {tuple(r["metadata"]["grouped_from"]) for w, r, _ in out if w == "excerpt"}
    singles = {
        r["id"]
        for w, r, f in out
        if w == "doc"
        and not f
        and r["metadata"]["src"]["subset"] == RULE.subset
        and not r["metadata"]["triage"]["exclude_reason"]
    }
    return groups, singles


# ───────────────────────── 단위 ─────────────────────────


def test_fixture_really_interleaves_raw_files() -> None:
    """재료 확인 — id 순으로 읽으면 같은 원본 파일이 이어지지 않음(= 옛 코드가 InputFailError 로 멈춘 모양)."""
    docs = mixed_input()
    seq = [
        k
        for k, _ in itertools.groupby(
            d["metadata"]["raw_file_id"]
            for d in docs
            if d["metadata"]["src"]["subset"] == "unscramble"
        )
    ]
    assert len(seq) > len(set(seq)), "원본 파일이 하나씩 이어져 있어 시험 재료가 못함"


def test_shuffled_by_id_input_regroups_per_raw_file(tmp_path: Path) -> None:
    docs = mixed_input()
    out, st, _sp = run_stream(docs, tmp_path / "s")
    want_groups, want_singles = oracle(docs)
    got_groups, got_singles = groups_of(out)
    assert want_groups and want_singles
    assert got_groups == want_groups
    assert got_singles == want_singles
    # 출력 순서 = id 순(엄격 증가), 입력 문서는 하나도 빠지지 않고 발췌만 더해짐
    ids = [r["id"] for _, r, _ in out]
    assert ids == sorted(set(ids)) and len(ids) == len(set(ids))
    assert [r["id"] for w, r, _ in out if w == "doc"] == [d["id"] for d in docs]
    # 묶인 문단 표시 = 묶음에 든 문단과 같음
    grouped_ids = {i for g in want_groups for i in g}
    assert {r["id"] for w, r, f in out if w == "doc" and f} == grouped_ids
    # 발췌: id = 번호 순 첫 문단 id + #grp, 본문 = 문단을 빈 줄로 이음(번호 순)
    text = {d["id"]: d["text"] for d in docs}
    for w, r, _ in out:
        if w == "excerpt":
            g = r["metadata"]["grouped_from"]
            assert (
                r["id"] == g[0] + "#grp"
                and r["text"] == "\n\n".join(text[i] for i in g)
                and r["source"] == "b"
            )
    # 셈
    assert st["regroup_excerpt_docs"] == len(want_groups)
    assert st["regroup_paragraphs.grouped"] == len(grouped_ids)
    assert st["regroup_paragraphs.singles"] == len(want_singles)
    assert st["buffer_max"] == max(
        Counter(
            d["metadata"]["raw_file_id"] for d in docs if CL.regroup_eligible(d, RULE) is not None
        ).values()
    )


def test_numeric_order_not_string_order(tmp_path: Path) -> None:
    """번호 99999 → 100000 은 숫자로는 이어지지만 id 문자열로는 `100000` 이 앞 — 숫자 순 정렬이라 한 묶음."""
    docs = by_id([para("R", 99998), para("R", 99999), para("R", 100000), para("R", 100001)])
    assert [d["id"] for d in docs][0].startswith(
        "b:unscramble:BOOK.100000"
    )  # 문자열 순으로는 100000 이 맨 앞
    out, _st, _sp = run_stream(docs, tmp_path / "n")
    groups, singles = groups_of(out)
    assert (
        groups == {tuple(f"b:unscramble:BOOK.{n}:001" for n in (99998, 99999, 100000, 100001))}
        and not singles
    )


def test_negative_control_without_numeric_sort_the_check_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """음성 대조 — 정렬을 끄고(도착 순) 같은 입력을 돌리면 독립 자와 어긋난다. 시험이 정렬을 실제로 보고 있다는 증거."""
    docs = mixed_input()
    want = oracle(docs)
    ok, _st, _sp = run_stream(docs, tmp_path / "on")
    assert groups_of(ok) == want
    monkeypatch.setattr(CL, "bundle_order", lambda nums, recs: list(range(len(recs))))
    off, _st2, _sp2 = run_stream(docs, tmp_path / "off")
    assert groups_of(off) != want


def test_deterministic_across_roots_and_flush_sizes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docs = mixed_input()
    a, _s, _p = run_stream(docs, tmp_path / "a")
    b, _s2, _p2 = run_stream(docs, tmp_path / "b")
    assert digest(a) == digest(b)
    # 메모리에 모으는 상한을 아주 작게 — 임시 파일에 압축 틀이 여럿 이어 붙어도 결과가 같음
    monkeypatch.setattr(CL, "SPOOL_FLUSH_BYTES", 300)
    c, _s3, _p3 = run_stream(docs, tmp_path / "c")
    assert digest(a) == digest(c)
    assert len(list((tmp_path / "c").glob("*.bin"))) == 2 and not list(
        (tmp_path / "c" / "spool").glob("*")
    )  # 묶은 원본 파일의 임시 파일은 지움


def test_reuse_finished_spool_and_rebuild_when_damaged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docs = mixed_input()
    root = tmp_path / "r"
    first, st1, sp1 = run_stream(docs, root)
    assert not sp1.reused and (root / "done.json").is_file()
    # 끝난 표가 있으면 임시 파일을 다시 만들지 않고 셈은 같음 — 입력 흘림(①)을 건드리지 않음을 보임
    monkeypatch.setattr(
        CL.RegroupSpool,
        "_spool",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("재개인데 임시 파일을 다시 만듦")),
    )
    st2: Counter[str] = Counter()
    sp2 = CL.RegroupSpool(root, RULE)
    second = list(CL.regroup_stream(iter(()), lambda: iter(docs), sp2, RULE, st2))
    assert sp2.reused and digest(first) == digest(second) and dict(st1) == dict(st2)
    monkeypatch.undo()
    # 임시 파일이 손상(크기 어긋남)되면 믿지 않고 처음부터
    with open(root / "flags.bin", "ab") as f:
        f.write(b"\0")
    third, st3, sp3 = run_stream(docs, root)
    assert not sp3.reused and digest(first) == digest(third) and dict(st1) == dict(st3)
    # 표가 없는(= 중간에 끊긴) 자리도 처음부터
    (root / "done.json").unlink()
    fourth, _st4, sp4 = run_stream(docs, root)
    assert not sp4.reused and digest(first) == digest(fourth)


def test_unsorted_input_is_reported_at_the_first_violation(tmp_path: Path) -> None:
    """입력이 id 순이 아니면 몇 시간 뒤가 아니라 첫 어긋남에서 바로 — 입력을 끝까지 읽지 않음."""
    docs = [para("R", 20000 + i) for i in range(2000)]  # id 순
    docs[6], docs[7] = docs[7], docs[6]
    consumed = 0

    def feed():
        nonlocal consumed
        for d in docs:
            consumed += 1
            yield d

    spool = CL.RegroupSpool(tmp_path / "u", RULE)
    with pytest.raises(CL.InputFailError, match="id 순이 아님"):
        list(CL.regroup_stream(feed(), lambda: iter(docs), spool, RULE, Counter()))
    assert consumed <= 8


def test_regroup_docs_without_spool_dir_use_and_remove_a_temp_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """spool_dir 를 안 주면(시험·개발 호출) 임시 디렉터리를 만들었다 지움."""
    import tempfile

    monkeypatch.setenv("TMPDIR", str(tmp_path))
    tempfile.tempdir = None
    try:
        docs = mixed_input()
        st: Counter[str] = Counter()
        run = SimpleNamespace(
            kind="text",
            cx=SimpleNamespace(rule=SimpleNamespace(regroup=RULE, commentary_from_qa=None)),
        )
        # plan_entries 는 iter_docs(디렉터리)를 읽으므로 입력 산출을 만든다
        from pmodel_prep.shards import write_sharded

        d = tmp_path / "in"
        write_sharded(d / "documents", docs, 10000)
        entries = list(CL.plan_entries(run, d, [], None, st))  # type: ignore[arg-type]
        assert len(entries) == len(docs) + len(oracle(docs)[0]) and st["in_docs"] == len(docs)
        assert not [p for p in tmp_path.iterdir() if p.name.startswith("prep-regroup-")]
    finally:
        tempfile.tempdir = None


# ───────────────────────── 종단(하위 프로세스) ─────────────────────────


def book_world(tmp_path: Path) -> dict[str, Any]:
    docs = [d for d in mixed_input() if d["metadata"]["src"]["subset"] == "unscramble"]
    for d in docs:  # 정제가 지우지 않을 만큼 긴 본문
        d["text"] = d["text"] + " 이어지는 글을 충분히 길게 씁니다. " * 2
    return {"docs": docs, "w": make_world(tmp_path / "w", docs, source="b")}


def test_e2e_interleaved_input_full_run_and_postcheck(tmp_path: Path) -> None:
    bw = book_world(tmp_path)
    w, docs = bw["w"], bw["docs"]
    st, d = full_run(w, params_for(w, BOOK_RULE), "ev")
    rows = _docs(d)
    want_groups, _singles = oracle(docs)
    got = {tuple(r["metadata"]["grouped_from"]) for r in rows if r["id"].endswith("#grp")}
    assert got == want_groups
    assert [r["id"] for r in rows] == sorted(r["id"] for r in rows)
    m = _meas(d)
    assert m["prep.regroup_excerpt_docs"] == len(want_groups)
    assert m["prep.regroup_paragraphs"]["grouped"] == sum(len(g) for g in want_groups)
    assert post.postcheck(d) == []
    assert not list((w["out"] / "_partial").glob("_postcheck-regroup-*"))


def test_e2e_kill_and_resume_gives_same_bytes_as_fresh(tmp_path: Path) -> None:
    bw = book_world(tmp_path)
    w, out = bw["w"], bw["w"]["out"]
    params = params_for(w, BOOK_RULE, shard_docs=40)
    sp = {**params, "limit": 10**6}
    rc, st, err = W.run_prep(out, tmp_path / "rs", "clean", sp, name="c")
    assert rc == 0, err
    fp = {**params, "limit": None, "full_run_approval": f"D2-0001@{(out / st['clean']).name}"}
    rc, _st, err = W.run_prep(
        out,
        tmp_path / "rk",
        "clean",
        fp,
        name="c",
        env={"PMODEL_PREP_BREAK": "crash_after_shards:2"},
    )
    assert rc == 75, err
    partial = list((out / "_partial").iterdir())
    done = [p / "regroup" / "done.json" for p in partial if (p / "regroup" / "done.json").is_file()]
    assert len(done) == 1, "죽은 실행이 재묶음 임시 자리의 끝난 표를 남겨야 함"
    rc, st2, err = W.run_prep(out, tmp_path / "rr", "clean", fp, name="c")
    assert rc == 0, err
    assert not done[
        0
    ].exists()  # 성공하면 임시 자리째 지움(재사용 자체는 단위 시험 test_reuse_… 가 봄)
    d = out / st2["clean"]
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    assert man["resumed_from"] is not None
    # 처음부터 한 번에(작업자 둘) 돌린 것과 같음 — 작업자 수·재개가 바이트를 바꾸지 않음
    rc, sst, err = W.run_prep(out, tmp_path / "rfs", "clean", sp, name="c-fresh")
    assert rc == 0, err
    rc, st3, err = W.run_prep(
        out,
        tmp_path / "rf",
        "clean",
        {**fp, "num_workers": 2, "full_run_approval": f"D2-0001@{(out / sst['clean']).name}"},
        name="c-fresh",
    )
    assert rc == 0, err
    fresh = out / st3["clean"]
    shards = sorted((d / "documents").glob("shard_*.jsonl.zst"))
    assert len(shards) >= 3
    assert [s.read_bytes() for s in shards] == [
        s.read_bytes() for s in sorted((fresh / "documents").glob("shard_*.jsonl.zst"))
    ]
    assert list(read_jsonl_zst(shards[-1]))  # 읽힘
