# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806, N812, S101, PLR2004, E501 — 모듈 별칭 NC, 모듈 한 글자 별칭, assert, 시험 수치, 긴 줄
"""qverify 지문 차단 `ndb-1` 공용 사본(respgen.md §35.13 ③ · mix.md §54.1) 최소 자기 시험.

① 사본 바이트 = mix 원본(`_ndb.COPY_FILES` 고정 지문 · mix `ndb.py` sha256 3f403698… — R-qg 보강 2 재동기화) · 옮긴 조각 = pbench 출처(mix 시험과 같은 조각 대조) · 음성 대조(한 줄 바꿈).
② 판정 단위: 완전 일치 · 밴드 · 짧은 글(목록 near_dup 다섯 칸이 판정에 넘어감) · 미적중 · 대조 불가 — 기대값은 pbench 출처 `gen.near_human` 을 직접 불러 따로 셈.
③ 종단: 실제 `ndb-1`(시험 손잡이 끔)로 qverify 를 돌려 처분(사유 blocklist · 꼬리표 ndb:exact|band)·머리 leak·measure respgen.qverify.leak·사후 검사 qgv.leak_zero.

**모든 글은 지어낸 것이다** — 어느 기출·벤치의 글도 옮기지 않았다(봉인·개발 기출 글은 읽지 않음).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import qverify_fx as V
from pmodel_respgen import _frame as F
from pmodel_respgen import _ndb
from pmodel_respgen import qvleak as LK
from pmodel_respgen import qvprompt as QP
from pmodel_respgen import qvrun as QR
from pmodel_respgen._ndb import ndb as ND
from pmodel_respgen._vendor import manifest as M
from test_qverify import _outcome, _setup, _unique

REPO = Path(__file__).resolve().parents[3]
MIX = REPO / "tools" / "mix" / "src" / "pmodel_mix"
PB_SRC = REPO / "tools" / "pbench" / "src"
if str(PB_SRC) not in sys.path:
    sys.path.append(
        str(PB_SRC)
    )  # 뒤에 붙임 — 도구 패키지 자리를 가리지 않게(시험만 출처를 직접 부름)
from pmodel_pbench import gen as PG  # noqa: E402
from pmodel_pbench import near as PNR  # noqa: E402
from pmodel_pbench import norm as PN  # noqa: E402

MIX_NDB_SHA256 = "3f40369807cad0247e2a7aac3b344d5621282bb9d91cff5a4b57a449b84c5a75"  # R-qg 보강 2 재동기화(mix MX-qg)
RULES = {"norm": "norm-1", "shingle": {"unit": "char", "n": 5}, "bands": 16, "rows": 4}
NEAR_DUP = {
    "exact_max_chars": 20,
    "jaccard_from_chars": 60,
    "jaccard": 0.8,
    "short_min_words": 6,
    "answer_token_vocab": ["O", "X"],
}


@pytest.fixture(autouse=True)
def _real_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    """이 파일은 실제 공용 사본을 씀 — 시험 손잡이(fake-ndb-0)를 끔."""
    monkeypatch.delenv(LK.FAKE_NDB_ENV, raising=False)


def _mix_nearcopy() -> Any:
    """mix nearcopy 생성기(조각 대조 함수 · pbench 출처 지문) — 경로로만 읽음(도구 사이 import 아님 — 시험 재료)."""
    spec = importlib.util.spec_from_file_location(
        "_mix_nearcopy_gen", MIX / "nearcopy" / "__init__.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ───────────────────────────── ① 사본 대조 ─────────────────────────────


def test_copies_bytes_equal_mix_origin() -> None:
    assert _ndb.COPY_FILES["ndb.py"] == MIX_NDB_SHA256
    for rel, want in _ndb.COPY_FILES.items():
        mine = hashlib.sha256((_ndb.HERE / rel).read_bytes()).hexdigest()
        theirs = hashlib.sha256((MIX / rel).read_bytes()).hexdigest()
        assert mine == theirs == want, rel
    assert _ndb.copies_diff() == []
    assert ND.RULE == "ndb-1" and LK.NDB_RULE is LK.SharedNdb and LK.SharedNdb.name == "ndb-1"
    print(f"사본 묶음 지문 {_ndb.copy_sha256()} · ndb.py {MIX_NDB_SHA256}")  # noqa: T201


@pytest.mark.parametrize("mod", ["norm", "mhash", "qaunits", "near", "final", "gen"])
def test_nearcopy_segments_equal_pbench_source(mod: str) -> None:
    """옮긴 상수 줄·함수·클래스 소스가 pbench 출처와 한 글자도 다르지 않음(mix 시험 test_copies_equal_pbench_source 와 같은 대조)."""
    NC = _mix_nearcopy()
    src, names = NC.COPIED[mod]
    mine = NC.segments((_ndb.HERE / "nearcopy" / f"{mod}.py").read_text(encoding="utf-8"), names)
    theirs = NC.segments((PB_SRC / "pmodel_pbench" / src).read_text(encoding="utf-8"), names)
    assert set(mine) == set(theirs) == set(names), (mod, set(names) - set(mine))
    assert NC.digest(mine) == NC.digest(theirs) == NC.sources_sha256()[mod]


def test_copy_one_line_changed_is_caught(tmp_path: Path) -> None:
    """음성 대조 — 사본 near.py 한 줄(보기 정렬)을 바꾸면 ① 고정 지문·mix 원본 대조(copies_diff)가 잡고 ② pbench 조각 지문도 갈림."""
    src = tmp_path / "src"
    shutil.copytree(_ndb.HERE.parent.parent, src, ignore=shutil.ignore_patterns("__pycache__"))
    p = src / "pmodel_respgen" / "_ndb" / "nearcopy" / "near.py"
    s = p.read_text(encoding="utf-8")
    bad = s.replace("Q.OPT_SEP.join(sorted(opts_norm))", "Q.OPT_SEP.join(opts_norm)", 1)
    assert bad != s
    p.write_text(bad, encoding="utf-8")
    code = f"from pmodel_respgen import _ndb; print(_ndb.copies_diff(__import__('pathlib').Path({str(REPO)!r})))"
    r = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(src)!r}); {code}"],
                       capture_output=True, text=True, timeout=60, check=True)  # fmt: skip
    assert "_ndb/nearcopy/near.py" in r.stdout and "고정 표" in r.stdout, r.stdout
    NC = _mix_nearcopy()
    names = NC.COPIED["near"][1]
    assert NC.digest(NC.segments(bad, names)) != NC.sources_sha256()["near"]
    print("음성 대조[사본 한 줄 변경] →", r.stdout.strip())  # noqa: T201


# ───────────────────────────── ② 판정 단위 ─────────────────────────────

PARTS = dict(V.LEAK_PARTS)


def _row(
    part: str, i: int, q: str, opts: Sequence[str] = (), *, nd: dict[str, Any] = NEAR_DUP
) -> dict[str, Any]:
    """평가 문항 하나의 지문 줄(eval leakprint 열린 몫 줄과 같은 규칙 — pbench 출처로 지음 · 짧은 글이면 bands = [])."""
    text, n_len, _k = PNR.compose(PN.norm(q), [PN.norm(o) for o in opts])

    class _ND:
        short_min_words = nd["short_min_words"]
        answer_token_vocab = nd["answer_token_vocab"]

    skip = PNR.skip_reason(q, list(opts), _ND)
    return {"part": part, "eval_ref": hashlib.sha256(f"fx:{part}:{i}".encode()).hexdigest()[:12], "len_norm": n_len,
            "exact_key": PNR.exact_key(text), "bands": [] if skip else list(PNR.bands_of(text) or [])}  # fmt: skip


def _rows(planted: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """몫마다 심은 줄 + 채움 줄(밴드 없음 · 맞을 일 없는 열쇠)로 기대 수를 채움."""
    out: list[dict[str, Any]] = []
    for part, n in PARTS.items():
        got = list(planted.get(part, []))
        k = 0
        while len(got) < n:
            h = hashlib.sha256(f"fill:{part}:{k}".encode()).hexdigest()
            got.append(
                {
                    "part": part,
                    "eval_ref": "f" + h[:11],
                    "len_norm": 40,
                    "exact_key": "sha256:" + h,
                    "bands": [],
                }
            )
            k += 1
        out += got
    return sorted(out, key=lambda r: (r["part"], r["eval_ref"]))


def _lst(rows: list[dict[str, Any]], nd: dict[str, Any] = NEAR_DUP) -> LK.LeakList:
    return LK.LeakList(
        "merkle:sha256:" + "a" * 64,
        {p: {"items": n, "expected": n} for p, n in PARTS.items()},
        rows,
        dict(RULES),
        dict(nd),
    )


def _pbench_hit(
    rows: list[dict[str, Any]], nd: dict[str, Any], q: str, opts: Sequence[str]
) -> bool:
    """독립 판정 — pbench gen.near_human(출처)을 직접 부름."""

    class _N:
        def __init__(self) -> None:
            for k, v in nd.items():
                setattr(self, k, v)

        def missing(self) -> list[str]:
            return []

    it = {"prompt": {"question": q, "options": [{"text": o} for o in opts]}, "answer": {"text": ""}}
    return bool(PG.near_human(it, PG.NearIdx(rows, dict(RULES)), set(), _N()))


LONG_Q = "가상 시험 문항: 가상 시청의 가상 공무원이 가상 민원을 처리하면서 가상 규정의 기간을 넘겼을 때 그 처분의 효력은 어떻게 되는지 고르시오"
LONG_OPTS = [
    "가상 처분은 처음부터 무효이다",
    "가상 처분은 취소할 수 있다",
    "가상 처분은 그대로 유효하다",
    "가상 처분은 다시 하여야 한다",
]
SHORT_Q = (
    "가상조례상 위반행위 과태료 부과기준은 무엇인가요"  # 어절 4 — short_min_words 6 이면 짧은 글
)


def test_judge_exact_band_short_miss() -> None:
    near_q = LONG_Q.replace("넘겼을 때", "넘긴 경우")  # 밴드 근접(완전 일치 아님)
    short_row = _row(
        "aux_1000", 0, SHORT_Q + "가", (), nd={**NEAR_DUP, "short_min_words": 1}
    )  # 밴드를 지닌 짧은 글 줄
    rows = _rows(
        {"sealed_418": [_row("sealed_418", 0, LONG_Q, LONG_OPTS)], "aux_1000": [short_row]}
    )
    lst = _lst(rows)
    rule = LK.SharedNdb(lst)
    assert (
        rule.name == "ndb-1" and rule.near_dup == NEAR_DUP
    )  # 목록 near_dup 다섯 칸이 그대로 넘어감
    # 완전 일치(보기 순서·공백이 달라도 정규화·정렬)
    assert rule.hit(LONG_Q + " ", list(reversed(LONG_OPTS))) == ("exact", "sealed_418")
    # 밴드
    assert _pbench_hit(rows, NEAR_DUP, near_q, LONG_OPTS)
    assert rule.hit(near_q, LONG_OPTS) == ("band", "sealed_418")
    # 미적중
    other = "가상 도시의 가상 도서관이 가상 책을 빌려줄 때 돌려받는 날짜를 정하는 가상 규칙은 어느 것인지 고르시오"
    assert not _pbench_hit(rows, NEAR_DUP, other, LONG_OPTS) and rule.hit(other, LONG_OPTS) is None
    # 짧은 글: 목록 문턱(short_min_words 6)이면 밴드 대조를 하지 않음 → 미적중 · 문턱을 1 로 준 목록이면 같은 글이 밴드로 걸림
    assert not _pbench_hit(rows, NEAR_DUP, SHORT_Q, []) and rule.hit(SHORT_Q, []) is None
    nd1 = {**NEAR_DUP, "short_min_words": 1}
    rule1 = LK.SharedNdb(_lst(rows, nd1))
    assert rule1.near_dup == nd1
    assert _pbench_hit(rows, nd1, SHORT_Q, []) and rule1.hit(SHORT_Q, []) == ("band", "aux_1000")
    # 받는 쪽 인터페이스 ndb_rule(사용자 턴 글 → ndb-text-1 꺼내기 → 판정)
    turn = QP.render7_user(LONG_Q, LONG_OPTS)
    assert ND.ndb_rule(lst, turn) == (True, "exact:sealed_418")
    assert ND.ndb_rule(lst, QP.render7_user(other, LONG_OPTS)) == (False, "miss")
    assert ND.ndb_rule(lst, QP.GEN_INST_V1 + QP.ANS_INST_V1) == (True, "no_text")


def test_compare_text_ndb_text_1() -> None:
    """대조 글 = 구조 칸의 ndb-text-1 ①(모든 용도 같음): 4지 = 질문 + 보기 · O/X = 진술 · 단답 = 질문 · 빈 글 = None."""
    assert LK.compare_text(LONG_Q, LONG_OPTS) == (LONG_Q, tuple(LONG_OPTS))
    assert LK.compare_text(OX_STMT, []) == (OX_STMT, ())
    assert LK.compare_text("  ", ["", " "]) is None
    # 같은 꺼내기를 공용 사본 record_texts(하류 mix 가 구조 칸 기록에 쓰는 함수)가 냄
    t = ND.record_texts(LK.struct_view(LONG_Q, LONG_OPTS), "turns")[0]
    assert (t.question, t.options, t.struct) == (LONG_Q, tuple(LONG_OPTS), True)


#: O/X 진술(29자 — §38.3 ① 의 합성 사례: 렌더 지시 줄이 붙으면 놓쳤던 길이)
OX_STMT = "가상 조례에 따르면 가상 시설 이용료는 시장이 정한다"


def test_ox_statement_hit_and_mcq_options_judgement_same() -> None:
    """plan-reviewer 161126Z ⓐ — ① 지시 줄 붙은 렌더(ox_k)였다면 놓쳤을 29자 진술이 구조 칸 꺼내기로 완전 일치 적중
    ② 4지 질문이 같고 보기만 다른 문항: qverify 판정(compare_text → ndb-1) = pbench 출처 판정 = 하류 꺼내기(record_texts) 판정."""
    rows = _rows(
        {
            "sealed_418": [_row("sealed_418", 0, OX_STMT, [])],
            "dev_299": [_row("dev_299", 0, LONG_Q, LONG_OPTS)],
        }
    )
    rule = LK.SharedNdb(_lst(rows))
    ct = LK.compare_text(OX_STMT, [])
    assert ct is not None and rule.hit(*ct) == ("exact", "sealed_418")
    # 〔R-qg 보강 2 — mix 판 16 MX-qg 재동기화〕 공용 사본이 O/X 지시 줄(QV_OX_STEM_V1)을 지시 글 목록에 더해 렌더 사용자 턴 꺼내기도 이제 적중(§38.3 ① 해소)
    rendered = ND.split_turn(f"질문: {QP.QV_OX_STEM_V1}\n{OX_STMT}{QP.ANS_INST_V1}")
    assert rule.hit(*rendered) == ("exact", "sealed_418")
    old = ND.split_turn(
        f"질문: 다음 진술의 참거짓을 판단하시오.\n{OX_STMT}{QP.ANS_INST_V1}"
    )  # 목록 밖 지시 줄이 붙은 렌더 턴 — 음성 대조: 지시 줄이 줄기에 남아 완전 일치가 아님(구조 칸 꺼내기만 지시 줄과 무관하게 완전 일치)
    assert old[0] != OX_STMT and rule.hit(*old) != ("exact", "sealed_418")
    other_opts = [
        "가상 처분은 효력이 없다",
        "가상 처분은 효력이 있다",
        "가상 처분은 다시 한다",
        "가상 처분은 고칠 수 있다",
    ]
    for opts in (LONG_OPTS, list(reversed(LONG_OPTS)), other_opts):
        ct2 = LK.compare_text(LONG_Q, opts)
        assert ct2 is not None
        mine = rule.hit(*ct2)
        t = ND.record_texts(LK.struct_view(LONG_Q, opts), "turns")[0]
        assert (
            (mine is not None)
            == _pbench_hit(rows, NEAR_DUP, LONG_Q, opts)
            == (rule.hit(t.question, t.options) is not None)
        )
    assert rule.hit(*LK.compare_text(LONG_Q, list(reversed(LONG_OPTS)))) == ("exact", "dev_299")  # type: ignore[misc]


def test_xmode_question_key_same_extraction() -> None:
    """용도 간 겹침 질문 열쇠: 후보(구조 칸 질문) · 학습 기록(구조 칸 meta.qa.question 또는 사용자 턴 — ndb-text-1)이 같은 줄기로 만남."""
    k = LK.stem_key(LONG_Q)
    assert k is not None
    with_struct = {
        "meta": {"qa": {"question": LONG_Q}},
        "messages": [{"role": "user", "content": "무시됨"}],
    }
    turn_only = {
        "meta": {},
        "messages": [
            {"role": "user", "content": QP.render7_user(LONG_Q, LONG_OPTS)},
            {"role": "assistant", "content": "답: A"},
        ],
    }
    assert LK.record_keys(with_struct)[0] == k == LK.record_keys(turn_only)[0]
    ox_turn = {
        "meta": {},
        "messages": [{"role": "user", "content": f"질문: {OX_STMT}{QP.ANS_INST_V1}"}],
    }
    assert LK.record_keys(ox_turn)[0] == LK.stem_key(OX_STMT)


def test_precheck_rules_mismatch_blocks_real_rule() -> None:
    """목록 rules 가 사본의 판(밴드 16 · 행 4 · 5-그램 · norm-1)과 다르면 실제 규칙에서 inputs.leak_rule(밴드가 조용히 0 이 되는 것을 막음)."""
    assert ND._rules_problem({**RULES, "bands": 8}) is not None  # noqa: SLF001
    assert ND._rules_problem(dict(RULES)) is None  # noqa: SLF001


# ───────────────────────────── ③ 종단(qverify — 실제 ndb-1) ─────────────────────────────


def _write_list(
    out: Path, rows: list[dict[str, Any]], name: str, rules: dict[str, Any] | None = None
) -> dict[str, str]:
    parts = {
        p: {"suite": p, "source_content_id": "merkle:sha256:" + "0" * 64, "items": n, "expected": n}
        for p, n in PARTS.items()
    }
    return V.write_artifact(out, tool="eval", name=name, type_="eval_leak_fingerprints", shards={"items": [rows]},
                            jsons={"list.json": {"rule": "leakprint-1b", "rules": dict(rules or RULES), "near_dup": dict(NEAR_DUP), "parts": parts}})  # fmt: skip


def _env(port: int) -> dict[str, str]:
    e = V.env(port)
    e.pop(LK.FAKE_NDB_ENV)
    return e


def test_qverify_real_ndb_end_to_end(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "n", "sft", mcq=True)
    u = [r for r in _unique(qg) if r["form"].startswith("mcq4")]
    assert len(u) >= 2
    a, b = u[0], u[1]
    oa = [str(o["text"]) for o in a["options"]]
    ob = [str(o["text"]) for o in b["options"]]
    # 평가 쪽 문항 글 = 원 질문 + 보기(렌더 지시 없음) — a 는 그대로(완전 일치), b 는 끝 글자 하나를 바꿈(밴드)
    qb = QP._q(b)  # noqa: SLF001
    qb2 = qb[:-1] + ("가" if qb[-1] != "가" else "나")
    rows = _rows(
        {
            "sealed_418": [_row("sealed_418", 0, QP._q(a), oa)],
            "dev_299": [_row("dev_299", 0, qb2, ob)],
        }
    )  # noqa: SLF001
    assert _pbench_hit(rows, NEAR_DUP, *LK.compare_text(QP._q(b), ob))  # type: ignore[misc]  # noqa: SLF001
    p["leak_list"] = _write_list(out, rows, "fx-leak-real")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, st, log = V.run(p, out, tmp_path / "n" / "qv", env=_env(srv.port))
        assert code == 0, log[-3000:]
        r = V.read(out, st)
        # 시작 전 검사: 같은 목록이라도 규칙 표가 사본 판과 다르면 실제 규칙에서 막힘
        p2 = {**p, "leak_list": _write_list(out, rows, "fx-leak-badrules", {**RULES, "rows": 8})}
        code2, _st2, log2 = V.run(
            p2, out, tmp_path / "n" / "qv2", env=_env(srv.port), extra=("--precheck-only",)
        )
        assert code2 == 2 and "inputs.leak_rule" in log2 and "규칙 표" in log2
    o_a, o_b = _outcome(r, a["id"]), _outcome(r, b["id"])
    assert (
        o_a["status"] == "dropped" and o_a["reason"] == "blocklist" and "ndb:exact" in o_a["tags"]
    )
    assert o_b["status"] == "dropped" and o_b["reason"] == "blocklist" and "ndb:band" in o_b["tags"]
    lk = r["header"]["leak"]
    assert (
        lk["rule"] == "ndb-1"
        and lk["list_content_id"] == p["leak_list"]["content_id"]
        and lk["checked_here"] is True
    )
    # 기대값은 pbench 출처 판정으로 따로 셈(합성 qgen 질문 글끼리 근접해 심은 줄 하나에 이웃이 함께 걸릴 수 있음 — mix MX-ndb 교훈)
    cands = {c["id"]: c for c in qg["cands"]}
    tagged = {
        o["id"]: next(t for t in o["tags"] if t.startswith("ndb:"))
        for o in r["outcomes"]
        if any(t.startswith("ndb:") for t in o["tags"])
    }

    def judged(cid: str) -> bool:
        c = cands[cid]
        ct = LK.compare_text(QP._q(c), [str(o["text"]) for o in c.get("options") or []])  # noqa: SLF001
        return ct is not None and _pbench_hit(rows, NEAR_DUP, *ct)

    assert all(judged(i) for i in tagged) and not any(judged(x["id"]) for x in r["records"])
    n_ex = sum(1 for t in tagged.values() if t == "ndb:exact")
    assert lk["hits"]["exact"] == n_ex == 1 and lk["hits"]["band"] == len(tagged) - n_ex >= 1
    assert sum(lk["hits"]["by_part"].values()) == len(tagged) and set(lk["hits"]["by_part"]) == {
        "dev_299",
        "sealed_418",
    }
    assert lk["unscannable"] == 0
    print(f"종단: 지문 적중 {dict(sorted(tagged.items()))} · 머리 hits {lk['hits']}")  # noqa: T201
    m = r["measures"]["respgen.qverify.leak"]
    assert (
        m["rule"] == "ndb-1"
        and m["hits"] == lk["hits"]
        and m["unscannable"] == 0
        and m["list_content_id"] == lk["list_content_id"]
    )
    assert m["checked"] >= 2
    assert {a["id"], b["id"]}.isdisjoint({x["id"] for x in r["records"]})
    assert QR.postcheck_dir(r["dir"], out) == []
    # 음성 대조: 밴드로 걸린 문항을 기록에 몰래 되돌리면 실제 규칙으로 다시 돌린 qgv.leak_zero·qv.leak_zero 가 잡음
    d = r["dir"].parent / (r["dir"].name + "x")
    shutil.copytree(r["dir"], d)
    (d / M.MANIFEST_NAME).unlink()
    recs = list(F.iter_shards(d / "records"))
    bad = json.loads(json.dumps(recs[0]))
    bad["id"] = b["id"]
    bad["messages"][0]["content"] = QP.user_turn(b)
    recs = sorted([*recs, bad], key=lambda x: x["id"])
    shutil.rmtree(d / "records")
    F.write_sharded(d / "records", recs)
    items = {x.item for x in QR.postcheck_dir(d, out)}
    assert {"qgv.leak_zero", "qv.leak_zero"} <= items


def test_leak_list_is_consumes_role() -> None:
    """계약 §35.23 선행 구현 순서 ④(D2-1092): leak_list = qverify 소비 역할(eval_leak_fingerprints · 필수 · 권리 없음) — 레시피 inputs 로 넘김.
    요구 꼴(leak.parts_complete·leak.fields)은 생산자 타입 checks 에 있음(소비 쪽 requires 칸 없음) · start_trained 도 소비 역할(R-qg 보강 2)."""
    import tomllib  # noqa: PLC0415

    tool = tomllib.loads((REPO / "tools/respgen/tool.toml").read_text(encoding="utf-8"))
    roles = {c["role"]: c for c in tool["consumes"]}
    c = roles["leak_list"]
    assert c == {
        "type": "eval_leak_fingerprints",
        "role": "leak_list",
        "commands": ["qverify", "inspect-sheet"],  # R-qg-insp(D2-1172) — 판정 시트의 탈락 문항 지문 대조
        "required": True,
        "carries_rights": False,
    }
    # 〔R-qg 보강 2 · §35.23 ④〕 start_trained 도 소비 역할(타입 sft_trained_ids — D2-1133) · RL 만 필수는 시작 전 검사(inputs.start_trained_pair)
    assert roles["start_trained"] == {
        "type": "sft_trained_ids",
        "role": "start_trained",
        "commands": ["qverify"],
        "required": False,
        "carries_rights": False,
    }
    types = tomllib.loads(
        (REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )["types"]
    assert {"leak.parts_complete", "leak.fields"} <= set(types["eval_leak_fingerprints"]["checks"])
    assert "ids.checkpoint_step_counted" in types["sft_trained_ids"]["checks"]
    # 역할 입력 값(spine 이 consumes 를 해석해 넣는 {ref, content_id, path})과 같은 꼴을 파라미터 모델이 받음
    assert set(QR.QverifyParams.model_fields["leak_list"].annotation.__args__[0].model_fields) == {
        "ref",
        "content_id",
        "path",
    }  # type: ignore[union-attr]
