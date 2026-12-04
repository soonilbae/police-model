# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 별칭(NS·NC·NDB·NF)
"""mix 판 15 ③ — 다섯 평가 몫 근접 지문 차단 ndb-1·ndb-text-1(docs/tools/mix.md §54, 회차 MX-ndb) 구현자 최소 자기 시험 ① 단위.
계약·골든·넓은 음성 대조는 test-engineer 몫. 끝까지(명령) 시험은 test_mix_ndb_e2e.py.

① 공용 사본: nearcopy 모듈 여섯 = pbench 출처 조각 sha256(이름별) · 생성기 copies_diff 빈 목록 · 음성 대조(한 글자 바꾼 사본은 잡힘) ·
   같은 입력에서 pbench gen.near_human 과 같은 판정(출처 함수를 직접 부름) · 고정 지시 글 표 = eval·trainset 출처 상수 · 표 sha 기록.
② 판정: 완전 일치 · 보기 순서·지시문만 다름 = 같은 판정 · 밴드 2 = 아님 / 3 = 적중 · 길이 비 경계 0.5(같으면 적중, 미만이면 아님) ·
   짧은 글은 완전 일치만 · 틀 머리 붙은 글은 색인의 틀 조각으로 떼어 맞춤 · 판정(near_human)과 셈(explain)이 어긋나지 않음.
③ 꺼내기: 구조 칸 → 그것 · 없으면 사용자 턴마다(지시·「질문:」 떼고 보기 표지 줄 = 보기) · 대조 불가 · 셈(turn_scanned_no_struct 등).
④ 목록 적재: 옛 판(leakprint-1) 거부 · 몫 하나 빠짐 · 수 모자람 · 중복 · 글 칸 · near_dup 없음 · 규칙 판 다름 → 각 검사 이름.
⑤ respgen 인터페이스(NdbRule·ndb_rule) 꼴.
"""

from __future__ import annotations

import ast
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import ndb_support as NS
import pytest
from pmodel_mix import ndb as NDB
from pmodel_mix import nearcopy as NC

REPO = NS.REPO
PB = REPO / "tools" / "pbench" / "src" / "pmodel_pbench"

# ───────────────────────────── ① 공용 사본 ─────────────────────────────


@pytest.mark.parametrize("mod", sorted(NC.COPIED))
def test_copies_equal_pbench_source(mod: str) -> None:
    """사본 sha 대조 — 옮긴 상수 줄·함수·클래스 소스가 pbench 출처와 한 글자도 다르지 않음(이름 모두 있음)."""
    src, names = NC.COPIED[mod]
    mine = NC.segments((NC.HERE / f"{mod}.py").read_text(encoding="utf-8"), names)
    theirs = NC.segments((PB / src).read_text(encoding="utf-8"), names)
    assert set(mine) == set(theirs) == set(names), (mod, set(names) - set(mine))
    assert NC.digest(mine) == NC.digest(theirs) == NC.sources_sha256()[mod]
    print(f"사본 {mod}.py sha256 {NC.digest(mine)}")  # noqa: T201


def test_copies_diff_empty_and_negative_control(tmp_path: Path) -> None:
    assert NC.copies_diff() == []
    # 음성 대조: 사본 한 줄(정렬)을 바꾼 소스 트리 → copies_diff 가 near.py 를 잡음
    src = tmp_path / "src"
    shutil.copytree(NC.HERE.parent.parent, src)
    p = src / "pmodel_mix" / "nearcopy" / "near.py"
    s = p.read_text(encoding="utf-8")
    bad = s.replace("Q.OPT_SEP.join(sorted(opts_norm))", "Q.OPT_SEP.join(opts_norm)", 1)
    assert bad != s
    p.write_text(bad, encoding="utf-8")
    code = f"from pmodel_mix import nearcopy as C; print(C.copies_diff(__import__('pathlib').Path({str(REPO)!r})))"
    r = subprocess.run(
        [sys.executable, "-c", code],
        env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert "near.py" in r.stdout, r.stdout
    print("음성 대조[사본 한 줄 변경] →", r.stdout.strip())  # noqa: T201


def test_same_verdict_as_pbench_near_human() -> None:
    """같은 입력에서 pbench gen.near_human(출처)과 사본의 판정이 같음 — 무작위 변형 300 개(완전 일치·글자 바꿈·보기 섞음·잘라냄)."""
    sys.path.append(str(REPO / "tools" / "pbench" / "src"))
    from pmodel_pbench import gen as PG  # noqa: PLC0415 — 시험에서만 출처를 직접 부름

    rng = random.Random(11)
    base = [
        (f"가상 사례 {k} 에서 갑의 가상 행위에 대한 설명으로 가장 적절한 것은 무엇인가", [f"가상 보기 {k} {c}" for c in "가나다라"])
        for k in range(20)
    ]  # fmt: skip
    planted = {"dev_299": [NS.row("dev_299", k, q, o) for k, (q, o) in enumerate(base[:10])]}
    planted["aux_1000"] = [
        NS.row("aux_1000", 1, NS.HEAD + base[10][0], base[10][1]),
        NS.row("aux_1000", 2, "짧은 글", []),
    ]
    rows = NS.rows_with(planted)
    j = NDB.Judge(rows, NS.rules(), NS.NEAR_DUP)
    idx = PG.NearIdx(rows, NS.rules())

    class ND:
        def __init__(self) -> None:
            for k, v in NS.NEAR_DUP.items():
                setattr(self, k, v)

        def missing(self) -> list[str]:
            return []

    hits = 0
    for t in range(300):
        q, o = base[t % len(base)]
        o = list(o)
        kind = t % 5
        if kind == 1:
            q = q.replace("가상", "가싱", 1)
        elif kind == 2:
            rng.shuffle(o)
        elif kind == 3:
            q = q[: len(q) // 2]
        elif kind == 4:
            q, o = NS.HEAD + q, []
        it = {
            "prompt": {"question": q, "options": [{"text": x} for x in o]},
            "answer": {"text": ""},
        }
        want = PG.near_human(it, idx, set(), ND())
        assert j.verdict(q, o) == want, (t, q)
        assert (j.hit(q, o) is not None) == want
        hits += want
    assert 0 < hits < 300, hits  # 한쪽에 붙지 않음(자 의심)
    print(f"near_human 대조 300 — 적중 {hits}")  # noqa: T201


def _const(path: Path, name: str) -> str:
    t = ast.parse(path.read_text(encoding="utf-8"))
    got = [
        ast.literal_eval(n.value)
        for n in t.body
        if isinstance(n, ast.Assign)
        and len(n.targets) == 1
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id == name
    ]
    assert len(got) == 1, (path, name)
    return got[0]


INST_SRC = {
    "eval:genscore": REPO / "tools/eval/src/pmodel_eval/genscore.py",
    "trainset:doctasks": REPO / "tools/trainset/src/pmodel_trainset/doctasks.py",
    "trainset:calctasks": REPO / "tools/trainset/src/pmodel_trainset/calctasks.py",
    "trainset:qatasks": REPO / "tools/trainset/src/pmodel_trainset/qatasks.py",
    "respgen:qvprompt": REPO / "tools/respgen/src/pmodel_respgen/qvprompt.py",  # 판 16 MX-qg(D2-1105)
}


def test_instruction_table_equals_sources_and_sha() -> None:
    for k, v in NDB.NDB_INSTRUCTIONS_V1.items():
        mod, name = k.rsplit(".", 1)
        assert _const(INST_SRC[mod], name) == v, k
    assert NDB.instructions_sha256() == NDB.NDB_INSTRUCTIONS_SHA256_V1
    # 음성 대조: 표 한 글자를 바꾸면 기록 sha 와 다름
    bad = dict(
        NDB.NDB_INSTRUCTIONS_V1, **{"eval:genscore.GEN_INST_V1": "다음 문제를 읽고 답하십시오."}
    )
    assert NDB.instructions_sha256(bad) != NDB.NDB_INSTRUCTIONS_SHA256_V1


# ───────────────────────────── ② 판정 ─────────────────────────────

Q = "가상 사례 일번 에서 갑의 가상 행위에 대한 설명으로 가장 적절한 것은 무엇인가 하는 물음이다"
OPTS = ["가상 보기 가", "가상 보기 나", "가상 보기 다", "가상 보기 라"]


def _judge(planted: dict[str, list[dict]]) -> NDB.Judge:
    return NDB.Judge(NS.rows_with(planted), NS.rules(), NS.NEAR_DUP)


def test_exact_and_order_and_instruction_invariance() -> None:
    j = _judge({"dev_299": [NS.row("dev_299", 1, Q, OPTS)]})
    assert j.hit(Q, OPTS) == ("exact", ["dev_299"])
    assert j.hit(Q, list(reversed(OPTS))) == ("exact", ["dev_299"])
    # 사용자 턴 꼴(지시·「질문:」·보기 표지)만 다른 같은 문항 — 지시 두 가지 · 보기 순서 바꿈 → 같은 판정
    for turn in (
        NS.render7(Q, OPTS),
        NS.render7(Q, [OPTS[2], OPTS[0], OPTS[3], OPTS[1]]),
        "질문: " + Q + "\n" + "\n".join(f"{c} {o}" for c, o in zip("①②③④", OPTS, strict=True)),
        Q
        + "\n"
        + "\n".join(f"({c}) {o}" for c, o in zip("가나다라", OPTS, strict=True))
        + NDB.NDB_INSTRUCTIONS_V1["trainset:doctasks.RL_TAIL"],
    ):
        t = NDB.record_texts(
            {"messages": [{"role": "user", "content": turn}], "meta": {"qa": None}}
        )
        assert len(t) == 1 and not t[0].struct
        assert (t[0].question, sorted(t[0].options)) == (Q, sorted(OPTS)), turn
        assert j.hit(t[0].question, t[0].options) == ("exact", ["dev_299"])
    # 음성 대조: 지시를 떼지 않으면 완전 일치가 아님(꺼내기가 판정의 일부임을 보임)
    raw = NS.render7(Q, OPTS)
    h = j.hit(raw, [])
    assert h is None or h[0] == "band"


def _band_rows(q: str, k: int, le: int) -> list[dict]:
    """학습 글 q 의 밴드 가운데 k 개만 같고(나머지는 다른 값) 길이 le 인 목록 줄 — 완전 일치 열쇠는 다름."""
    b = NS.bands_of(q)
    assert len(b) == 16
    other = [(x ^ 0x5A5A5A5A5A5A) & ((1 << 64) - 1) for x in b]
    return [
        {
            "part": "sealed_418",
            "eval_ref": NS.ref_of("sealed_418", 7),
            "len_norm": le,
            "exact_key": "sha256:" + "f" * 64,
            "bands": b[:k] + other[k:],
        }
    ]


def test_band_count_and_length_ratio_boundary() -> None:
    q = Q  # 보기 없는 글(변형 둘이 같은 글)
    n = NS.norm_len(q)
    for k, le, want in (
        (2, n, None),  # 밴드 2 = 적중 아님
        (3, n, ("band", ["sealed_418"])),  # 밴드 3 = 적중
        (16, 2 * n, ("band", ["sealed_418"])),  # 길이 비 = 0.5 정확히 → 적중
        (16, 2 * n + 1, None),  # 길이 비 < 0.5 → 아님
        (3, (n + 1) // 2, ("band", ["sealed_418"])),  # 목록 쪽이 짧아도 0.5 이상이면 적중
        (3, n // 2 - 1, None),
    ):
        j = _judge({"sealed_418": _band_rows(q, k, le)})
        assert j.hit(q, []) == want, (k, le, n)


def test_short_text_exact_only() -> None:
    short = "짧은 가상물음"  # 어절 2 < short_min_words 3
    b = NS.bands_of(short)
    rows = [
        {"part": "aux_1000", "eval_ref": NS.ref_of("aux_1000", 1), "len_norm": NS.norm_len(short),
         "exact_key": "sha256:" + "e" * 64, "bands": b},
    ]  # fmt: skip
    assert (
        _judge({"aux_1000": rows}).hit(short, []) is None
    )  # 밴드 16 이 다 같아도 짧은 글은 밴드 판정 없음
    assert _judge({"aux_1000": [NS.row("aux_1000", 2, short, [])]}).hit(short, []) == (
        "exact",
        ["aux_1000"],
    )
    # 음성 대조: 어절 셋이면 같은 밴드 줄로 적중
    long3 = "짧은 가상물음 셋째어절"
    rows3 = [{**rows[0], "len_norm": NS.norm_len(long3), "bands": NS.bands_of(long3)}]
    assert _judge({"aux_1000": rows3}).hit(long3, []) == ("band", ["aux_1000"])


def test_template_head_stripped_by_affix_hash() -> None:
    """색인의 틀 조각(글자 수 + sha256)과 맞는 머리를 뗀 변형으로 맞춤 — 머리 없는 목록 줄과 완전 일치."""
    j = _judge({"frozen_dev_505": [NS.row("frozen_dev_505", 3, Q, OPTS)]})
    assert j.hit(NS.HEAD + Q, OPTS) == ("exact", ["frozen_dev_505"])
    jn = NDB.Judge(
        NS.rows_with({"frozen_dev_505": [NS.row("frozen_dev_505", 3, Q, OPTS)]}),
        NS.rules(head=False),
        NS.NEAR_DUP,
    )
    h = jn.hit(NS.HEAD + Q, OPTS)
    assert h is None or h[0] == "band"  # 틀 조각이 없는 색인이면 완전 일치 아님(음성 대조)


def test_multi_part_hit_reports_all_parts() -> None:
    j = _judge(
        {
            "dev_299": [NS.row("dev_299", 1, Q, OPTS)],
            "sealed_996": [NS.row("sealed_996", 1, Q, OPTS)],
        }
    )
    assert j.hit(Q, OPTS) == ("exact", ["dev_299", "sealed_996"])


# ───────────────────────────── ③ 꺼내기 · 셈 ─────────────────────────────


def _rec(rid: str, *, q: str | None, turns: list[str], src: str = "fx") -> dict:
    msgs = []
    for t in turns:
        msgs += [{"role": "user", "content": t}, {"role": "assistant", "content": "응답"}]
    return {
        "id": rid,
        "messages": msgs,
        "meta": {"source": src, "qa": {"question": q, "answer": "a"} if q else None},
    }


def _opts(r: dict) -> dict:
    r["meta"]["qa"]["options"] = [{"text": o} for o in OPTS]
    return r


def test_record_texts_struct_turns_unscannable() -> None:
    # 구조 칸이 있으면 그것만(사용자 턴은 보지 않음) · 보기 = meta.qa.options[].text
    r = _rec("a", q=Q, turns=["다른 사용자 턴"])
    r["meta"]["qa"]["options"] = [{"text": o, "src_pos": i} for i, o in enumerate(OPTS)]
    t = NDB.record_texts(r)
    assert [(x.question, x.options, x.struct) for x in t] == [(Q, tuple(OPTS), True)]
    # 없으면 사용자 턴마다(다턴)
    t = NDB.record_texts(_rec("b", q=None, turns=["첫 턴 가상 글", NS.render7(Q, OPTS)]))
    assert [x.struct for x in t] == [False, False] and t[1].question == Q
    # 지시 글만 있는 턴 → 대조할 글 없음 · 빈 기록
    only = NDB.NDB_INSTRUCTIONS_V1["eval:genscore.GEN_INST_V1"]
    assert NDB.record_texts(_rec("c", q=None, turns=[only])) == []
    assert NDB.record_texts({"messages": [], "meta": {"qa": None}}) == []
    # blend 문답 꼴(qa): question → 없으면 instruction · 규칙 문답 보기 = 기록 qa.options
    g = {"meta": {"qa": {"question": None, "instruction": "가상 지시 글"}}}
    assert NDB.record_texts(g, "qa")[0].question == "가상 지시 글"
    rq = {"qa": {"question": Q, "options": OPTS}, "meta": {"qa": {"question": Q, "answer": "x"}}}
    assert NDB.record_texts(rq, "qa")[0].options == tuple(OPTS)
    assert NDB.record_texts({"meta": {"qa": {"question": None}}}, "qa") == []
    # 선호 쌍 = prompt 의 사용자 턴
    pair = {"prompt": [{"role": "user", "content": NS.render7(Q, OPTS)}], "meta": {"qa": None}}
    assert NDB.record_texts(pair)[0].question == Q


def test_tally_measure_counts() -> None:
    rows = NS.rows_with(
        {
            "dev_299": [NS.row("dev_299", 1, Q, OPTS)],
            "sealed_418": _band_rows(
                "가상 다른 물음 글 길게 적은 지어낸 문장 하나",
                16,
                NS.norm_len("가상 다른 물음 글 길게 적은 지어낸 문장 하나"),
            ),
        }
    )
    lst = NDB.LeakList(
        "merkle:sha256:" + "1" * 64,
        {p: {"items": n} for p, n in NS.PARTS.items()},
        rows,
        NS.rules(),
        NDB.NearDup.of(NS.NEAR_DUP),
    )
    t = NDB.Tally(NDB.Judge.of(lst))
    recs = [
        _opts(_rec("s1", q=Q, turns=["x"], src="a")),  # 구조 칸 · 완전 일치
        _rec(
            "t1",
            q=None,
            turns=["인사 가상 글", "가상 다른 물음 글 길게 적은 지어낸 문장 하나"],
            src="b",
        ),  # 턴 · 밴드
        _rec("t2", q=None, turns=["걸리지 않는 가상 사용자 글 여러 어절"], src="b"),  # 턴 · 통과
        _rec(
            "u1", q=None, turns=[NDB.NDB_INSTRUCTIONS_V1["eval:genscore.GEN_INST_V1"]], src="c"
        ),  # 대조 불가
        _rec("s2", q="통과하는 가상 구조 질문 글", turns=["x"], src="a"),
    ]
    got = [t.scan(r, r["meta"]["source"]) for r in recs]
    assert got == ["hit", "hit", None, "unscannable", None]
    m = t.measure(lst)
    assert m["checked_records"] == 5 and m["checked_texts"] == 5 and m["unscannable"] == 1
    assert m["hits"] == {
        "by_part": {
            "dev_299": 1,
            "frozen_dev_505": 0,
            "sealed_418": 1,
            "sealed_996": 0,
            "aux_1000": 0,
        },
        "exact": 1,
        "band": 1,
    }
    assert (
        m["dropped"] == 3
        and m["by_source"] == {"a": 1, "b": 1, "c": 1}
        and m["unscannable_by_source"] == {"c": 1}
    )
    assert m["turn_scanned_no_struct"]["records"] == 2  # t1·t2(대조 불가 u1 은 글이 없어 밖)
    long_ = "가상 다른 물음 글 길게 적은 지어낸 문장 하나"
    lens = sorted(
        NS.norm_len(*x)
        for x in (
            (Q, OPTS),
            ("인사 가상 글",),
            (long_,),
            ("걸리지 않는 가상 사용자 글 여러 어절",),
            ("통과하는 가상 구조 질문 글",),
        )
    )
    assert m["train_text_len"] == {"p50": lens[2], "max": lens[-1]}
    nos = sorted(
        NS.norm_len(x) for x in ("인사 가상 글", long_, "걸리지 않는 가상 사용자 글 여러 어절")
    )
    assert m["turn_scanned_no_struct"]["norm_len"] == {"p50": nos[1], "max": nos[-1]}
    assert m["hit_train_text_len"] == {
        "p50": min(NS.norm_len(Q, OPTS), NS.norm_len(long_)),
        "max": max(NS.norm_len(Q, OPTS), NS.norm_len(long_)),
    }
    assert NDB.measure_problems(m, lst) == []
    bad = {**m, "dropped": 2}
    assert NDB.measure_problems(bad, lst)  # 음성 대조
    # 값이 없으면 null(0 아님)
    assert NDB.Tally(NDB.Judge.of(lst)).measure(lst)["train_text_len"] == {"p50": None, "max": None}


# ───────────────────────────── ④ 목록 적재 ─────────────────────────────


def _rows() -> list[dict]:
    return NS.rows_with({"dev_299": [NS.row("dev_299", 1, Q, OPTS)]})


def _load(d: Path) -> list[str]:
    lst, probs = NDB.load_list(d, "merkle:sha256:" + "2" * 64)
    assert (lst is None) == bool(probs)
    return [i for i, _m in probs]


def test_load_list_ok_and_rejections(tmp_path: Path) -> None:
    NS.write_list(tmp_path / "ok", _rows())
    assert _load(tmp_path / "ok") == []
    NS.write_list(tmp_path / "old", _rows(), rule="leakprint-1")
    assert _load(tmp_path / "old") == ["inputs.leak_list_parts"]
    rows = [r for r in _rows() if r["part"] != "sealed_996"]
    NS.write_list(
        tmp_path / "nopart",
        rows,
        parts={p: v for p, v in json_parts(_rows()).items() if p != "sealed_996"},
    )
    assert set(_load(tmp_path / "nopart")) == {"inputs.leak_list_parts"}
    short = _rows()[:-1]  # 몫 하나 줄 하나 모자람(머리 items 는 그대로)
    NS.write_list(tmp_path / "short", short, parts=json_parts(_rows()))
    assert _load(tmp_path / "short") == ["inputs.leak_list_parts"]
    dup = _rows()
    dup[1] = {**dup[1], "eval_ref": dup[0]["eval_ref"]}  # 하나 빼고 하나 중복(줄 수 같음)
    NS.write_list(tmp_path / "dup", dup)
    assert _load(tmp_path / "dup") == ["inputs.leak_list_parts"]
    txt = _rows()
    txt[0] = {**txt[0], "question": "글 칸"}
    NS.write_list(tmp_path / "txt", txt)
    assert _load(tmp_path / "txt") == ["inputs.leak_list_no_text"]
    NS.write_list(tmp_path / "nond", _rows(), near_dup=None)
    assert _load(tmp_path / "nond") == ["inputs.leak_list_parts"]
    NS.write_list(tmp_path / "ndnull", _rows(), near_dup={**NS.NEAR_DUP, "short_min_words": None})
    assert _load(tmp_path / "ndnull") == ["inputs.leak_list_parts"]
    NS.write_list(tmp_path / "rules", _rows(), rules_doc={**NS.rules(), "bands": 8})
    assert _load(tmp_path / "rules") == ["inputs.leak_list_parts"]


def json_parts(rows: list[dict]) -> dict:
    by: dict[str, int] = {}
    for r in rows:
        by[r["part"]] = by.get(r["part"], 0) + 1
    return {
        p: {"suite": "s", "source_content_id": "c", "items": by.get(p, 0), "expected": n}
        for p, n in NS.PARTS.items()
    }


# ───────────────────────────── ⑤ respgen 인터페이스 ─────────────────────────────


def test_respgen_interface() -> None:
    class L:  # respgen qvleak.LeakList 꼴(near_dup = dict)
        rows = NS.rows_with({"dev_299": [NS.row("dev_299", 1, Q, OPTS)]})
        rules = NS.rules()
        near_dup = dict(NS.NEAR_DUP)

    r = NDB.NdbRule(L())
    assert r.name == "ndb-1" and r.near_dup == NS.NEAR_DUP
    assert r.hit(Q, list(reversed(OPTS))) == ("exact", "dev_299")
    assert r.hit("통과하는 가상 질문 글 여러 어절", []) is None
    assert NDB.ndb_rule(L(), NS.render7(Q, OPTS)) == (True, "exact:dev_299")
    assert NDB.ndb_rule(L(), "통과하는 가상 질문 글 여러 어절") == (False, "miss")
    assert NDB.ndb_rule(L(), NDB.NDB_INSTRUCTIONS_V1["eval:genscore.GEN_INST_V1"]) == (
        True,
        "no_text",
    )


# ───────────────────────────── ⑥ 141636Z·141912Z 조건 ─────────────────────────────


def test_pairs_ordered_hash_order_and_source() -> None:
    """근거 해시 = (from, id) 쌍을 학습 입력 순서대로 — 순서만 바꾸면 다른 값 · 같은 id 다른 출처면 다른 값. 보조(정렬) 해시는 순서 무관."""
    p = [("base", "r:2"), ("base", "r:1"), ("replay", "g:1")]
    q = [p[1], p[0], p[2]]
    assert NDB.pairs_ordered_sha256(p) != NDB.pairs_ordered_sha256(q)
    assert NDB.pairs_set_sha256(p) == NDB.pairs_set_sha256(q)
    src = [("base", "x"), ("replay", "y")]
    swapped = [("replay", "x"), ("replay", "y")]
    assert NDB.pairs_ordered_sha256(src) != NDB.pairs_ordered_sha256(swapped)
    assert NDB.pairs_set_sha256(src) != NDB.pairs_set_sha256(swapped)
    # 보조 id 해시는 출처를 보지 않음 — 그래서 근거로 쓰지 않음(음성 대조)
    assert NDB.ids_sha256(i for _f, i in src) == NDB.ids_sha256(i for _f, i in swapped)


def test_near_allow_judges_per_source(tmp_path: Path) -> None:
    """같은 id 가 base·replay 둘 다에 있고 한쪽만 걸리면 걸리지 않은 쪽만 허용 — 허용 판정·집합은 (from, id) 단위."""
    from pmodel_mix import nearallow  # noqa: PLC0415
    from pmodel_mix.shards import write_jsonl_zst, write_sharded  # noqa: PLC0415

    def rec(rid: str, q: str) -> dict:
        return {"id": rid, "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": "a"}],
                "meta": {"source": "fx", "qa": None}}  # fmt: skip

    write_sharded(
        tmp_path / "base" / "records",
        [rec("x", Q), rec("y", "통과하는 가상 질문 글 여러 어절")],
        10,
    )
    write_sharded(
        tmp_path / "rep" / "records", [rec("x", "다른 가상 되새김 요청 글 여러 어절")], 10
    )
    rows = NS.rows_with({"dev_299": [NS.row("dev_299", 1, Q)]})
    lst = NDB.LeakList(
        "merkle:sha256:" + "3" * 64,
        {p: {"items": n} for p, n in NS.PARTS.items()},
        rows,
        NS.rules(),
        NDB.NearDup.of(NS.NEAR_DUP),
    )
    allowed, counts, _t, ordered = nearallow.compute(lst, tmp_path / "base", [tmp_path / "rep"])
    assert allowed == [("base", "y"), ("replay", "x")] and ordered == [
        ("base", "y"),
        ("replay", "x"),
    ]
    assert (counts["base_allowed"], counts["replay_allowed"]) == (1, 1)
    d = tmp_path / "allow"
    (d / "ids").mkdir(parents=True)
    (d / "allow.json").write_text(json.dumps(dict.fromkeys(nearallow.ALLOW_KEYS)), encoding="utf-8")
    write_jsonl_zst(d / "ids" / "shard_000000.jsonl.zst", nearallow.id_rows(allowed))
    _doc, sets = nearallow.read_allow(d)
    assert (
        "x" in sets["replay"] and "x" not in sets["base"]
    )  # 다른 출처의 같은 id 는 base 쪽 허용이 아님


SHORTS = [
    ("짧은 가상물음", []),  # 어절 2 < 3
    ("가 나", ["O", "X"]),  # 답 토큰 어휘만이 아님(가·나 는 어휘 밖) — 어절 넷
    ("O X 예", []),  # 답 토큰 어휘만
    ("셋 어절 글", []),  # 정규화 길이 ≤ 20 이지만 어절 셋 — 실제 분기는 밴드도 봄
    ("가상 질문 하나", ["예", "아니오"]),
    (NS.HEAD + "짧은 물음", []),  # 틀 머리 + 짧은 줄기
    ("", ["가상 보기 하나", "가상 보기 둘"]),
]


def test_short_text_branch_equals_pbench() -> None:
    """141636Z ② — 짧은 글 판정은 공용 함수(pbench gen.near_human)의 실제 분기 그대로(별도 20자 문턱 없음):
    목록 줄을 그 글 자체·밴드만 같은 줄·빈 밴드 줄로 심고 변형마다 사본 판정 = 출처 판정."""
    sys.path.append(str(REPO / "tools" / "pbench" / "src"))
    from pmodel_pbench import gen as PG  # noqa: PLC0415

    class ND:
        def __init__(self) -> None:
            for k, v in NS.NEAR_DUP.items():
                setattr(self, k, v)

        def missing(self) -> list[str]:
            return []

    planted = []
    for k, (q, o) in enumerate(SHORTS):
        planted.append(NS.row("aux_1000", k, q, o))
        if q.strip():
            planted.append({"part": "aux_1000", "eval_ref": NS.ref_of("aux_1000", 100 + k), "len_norm": NS.norm_len(q, o),
                            "exact_key": "sha256:" + f"{k:064x}", "bands": NS.bands_of(q, o)})  # fmt: skip
    rows = NS.rows_with({"aux_1000": planted})
    j = NDB.Judge(rows, NS.rules(), NS.NEAR_DUP)
    idx = PG.NearIdx(rows, NS.rules())
    seen = set()
    for q, o in [
        *SHORTS,
        *((q + " 덧붙임", o) for q, o in SHORTS),
        *((q, list(reversed(o))) for q, o in SHORTS),
    ]:
        it = {
            "prompt": {"question": q, "options": [{"text": x} for x in o]},
            "answer": {"text": ""},
        }
        want = PG.near_human(it, idx, set(), ND())
        h = j.hit(q, o)
        assert (h is not None) == want, (q, o)
        seen.add((h or ("none",))[0])
    assert {"exact", "band", "none"} <= seen, seen  # 세 갈래가 모두 나옴(자 의심)
