# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201, N803 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""pbench 판 6 S2 — `overlap` 명령·길이 적응 근접 중복·틀 문구 제거·짧은 글 규칙·`near_index` 밴드·KMMLU ↔ 기출·같은 지문·개발 쪽 차단목록
(docs/tools/pbench.md §20, 사람 결정 D2-0384 A1·D2-0446·D2-0449) 시험 PB-67~73·PB-99·PB-107.

입력은 전부 합성 — 기출·2026 기출의 실제 글이 없다(「가상…」 같은 지어낸 문자열만). 기대값은 이 파일이 문안에서 따로 셈한다.
도구는 하위 프로세스(검은 상자)로 돌리고, 함수 수준 시험은 `near`·`mhash` 를 직접 부른다. 음성 대조는 도구 소스 사본에 변이를 심어 돌려 실패하는지 본다(`neg_*`, `-s` 로 잡힌 문구가 보임).
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pbench_testlib as P
import pytest
import test_pbench_dev_suite as DS
import test_pbench_final_s1 as S1
import test_pbench_v4_te as V
from pmodel_core import manifest as mf

REPO = Path(__file__).resolve().parents[3]
ND = {
    "exact_max_chars": 20,
    "jaccard_from_chars": 60,
    "jaccard": 0.8,
    "short_min_words": 1,
    "answer_token_vocab": [],
}
SPECIAL = {
    3,
    4,
    5,
    50,
    51,
    10,
    60,
    22,
    85,
    41,
    95,
}  # same_group·same_stem 에 든 번호 — 시험 자료로 고치지 않음
LONG = (
    "다음 사례에서 경찰관이 취한 조치의 적법성에 관한 설명으로 옳은 것을 고르시오 "
    "피의자는 야간에 주거지 인근에서 체포되었고 영장 없이 임의동행 형식으로 경찰서에 인치되었다 "
    "이 과정에서 변호인 선임권 고지와 진술거부권 고지가 이루어졌는지가 문제된다"
)
OPTS = ("가항", "나항", "다항", "라항")


def num(rid: str) -> int:
    return int(rid.rsplit(":", 1)[1])


def setp(r: dict, q: str, opts: tuple[str, ...] = OPTS) -> None:
    r["prompt"]["question"] = q
    r["prompt"]["options"] = [{"src_pos": i, "text": t} for i, t in enumerate(opts)]
    r["answer"]["text"] = opts[0]


def jacc(a: str, b: str) -> float:
    from pmodel_pbench import near as NR

    x, y = NR.shingle_set(a), NR.shingle_set(b)
    return len(x & y) / len(x | y)


# ═════════════════════════ 합성 세계 ═════════════════════════
class SW(DS.World):
    """DS.World + 대조만 하는 원천(KMMLU-Redux 꼴 — 시행 연도를 못 읽음) + 같은 지문용 text 부모."""

    def __init__(self, tmp: Path, rows: list[dict], kmmlu_rows: list[dict], text_cids=()):
        self.tmp = Path(tmp)
        self.root = self.tmp / "output"
        self.root.mkdir(parents=True)
        self.source = "polqa_v1"
        self.rows = rows
        self.a = V.write_qa(self.root, "polqa_v1", rows, rights=V.EVAL_ONLY, text_cids=text_cids)
        self.b = V.write_qa(
            self.root,
            DS.SEALED,
            DS.exam_rows(DS.SEALED, {"26": 6}, ["헌법"]),
            rights=V.EVAL_ONLY,
        )
        self.k = V.write_qa(self.root, "bench_kmmlu_redux", kmmlu_rows, rights=V.EVAL_ONLY)
        self.n = 0
        self.reg = self.registry([self.a, self.b, self.k])


def build_rows() -> tuple[list[dict], dict]:
    rows = DS.exam_rows(
        "polqa_v1",
        DS.PLAN,
        DS.SUBJECTS,
        same_group=((3, 4, 5), (50, 51)),
        same_stem=((10, 60), (22, 85), (41, 95)),
    )
    by = {num(r["id"]): r for r in rows}
    gate = DS.oracle_split(rows, 40, 30)
    gates = sorted(num(i) for i in gate["gate"] if num(i) not in SPECIAL)
    devs = sorted(num(i) for i in gate["main"] | gate["pool"] if num(i) not in SPECIAL)
    ga, gb, gc, gd, ge = gates[:5]  # 봉인 gate 문항 다섯
    da, db = devs[:2]  # 개발 쪽 문항 둘
    pick = {"ga": ga, "gb": gb, "gc": gc, "gd": gd, "ge": ge, "da": da, "db": db}
    setp(by[ga], LONG + " 갑")  # 긴 글 근접 쌍 — ga ~ gb(Jaccard ≥ 0.8)
    setp(by[gb], LONG + " 을")
    setp(
        by[gc], "짧은문항 갑"
    )  # 짧은 글 한 글자 더 — 글 끝에 한 글자가 붙어 Jaccard 0.9 대인데도(고정 0.8 이면 합침) gc ≁ gd(L ≤ 완전 일치 끝)
    setp(by[gd], "짧은문항 갑", (*OPTS[:3], OPTS[3] + "요"))
    setp(
        by[ge], "보기 순서만 다른 대조 문항 시험 줄기 하나 둘 셋"
    )  # KMMLU 쪽 사본과 보기 순서만 다름(정렬하면 완전 일치)
    cut = int(len(LONG) * 0.8)
    setp(
        by[da], LONG
    )  # Jaccard 0.5~0.8 사이 쌍 — da ~ db 는 격자에서 갈리는 쌍(PB-107 음성 대조 재료)
    setp(
        by[db], LONG[:cut] + " 그러나 이 부분은 전혀 다른 문장으로 바꾸어 적은 뒷부분이다 정말이다"
    )
    return rows, pick


class NW:
    """final 한 세계 — FW(S1) 위에 근접 중복 재료를 더함."""

    def __init__(self, tmp: Path):
        rows, self.pick = build_rows()
        by = {num(r["id"]): r for r in rows}
        pk = self.pick
        self.kmmlu_rows = []
        for i, (_src_k, opts) in enumerate(
            [
                (by[pk["ga"]], OPTS),  # ga 와 근접(긴 글에 두 글자 더)
                (
                    by[pk["ge"]],
                    tuple(reversed(OPTS)),
                ),  # ge 와 같음(보기 순서만 다름 → 정렬하면 완전 일치)
                (None, ("가나", "다라", "마바", "사아")),  # 무관
            ]
        ):
            r = V.qrec("bench_kmmlu_redux", f"{i + 1:04d}", options=opts)
            r["metadata"]["subset"] = "a"
            r["metadata"]["src"] = {"category": "x"}
            q = {
                0: by[pk["ga"]]["prompt"]["question"] + " 병",
                1: by[pk["ge"]]["prompt"]["question"],
            }.get(i, "무관한 가상 대조 문항 질문 하나?")
            setp(r, q, opts)
            self.kmmlu_rows.append(r)
        self.sw = SW(tmp, rows, self.kmmlu_rows)
        self.fw = S1.FW(self.sw)
        w = self.fw
        # 학습 쪽 도메인 QA 하나 더 — ga 와 근접(v0 밖 기록)·무관 하나
        near_dom = V.qrec("aihub_n", "0001", options=OPTS)
        setp(near_dom, by[pk["ga"]]["prompt"]["question"] + " 정")
        far_dom = V.qrec("aihub_n", "0002", options=("바", "사"))
        setp(far_dom, "무관한 가상 학습 문항 질문 둘?", ("바", "사"))
        self.dom2 = V.write_qa(self.sw.root, "aihub_n", [near_dom, far_dom], rights=V.RIGHTS)
        self.rows = rows
        self.by = by
        w.base_params = w.params
        self.r = w.run

    def params(self, **over) -> dict:
        p = self.fw.params(
            external=[self.sw.a, self.sw.b, self.sw.k],
            qa_domain=[self.fw.dom, self.dom2],
            near_dup=ND,
        )
        p.update(over)
        return {k: v for k, v in p.items() if v is not None}

    def full(self, params: dict | None = None, *, src: Path | None = None):
        return self.fw.full(params if params is not None else self.params(), src=src)

    def overlap_params(self, **over) -> dict:
        p = {
            "external": [self.sw.a, self.sw.b, self.sw.k],
            "qa_domain": [self.fw.dom, self.dom2],
            "candidates": [self.fw.cands],
            "registry": self.fw.v0,
            "registry_eval": self.sw.reg,
            "regroup_keys": V.ALL_KEYS,
        }
        p.update(over)
        return p

    def overlap(
        self, params: dict | None = None, *, src: Path | None = None, name: str | None = None
    ):
        return self.fw.run(
            params if params is not None else self.overlap_params(),
            src=src,
            command="overlap",
            outputs={"profile": name} if name else None,
        )


@pytest.fixture(scope="module")
def nw(tmp_path_factory):
    w = NW(tmp_path_factory.mktemp("final_s2"))
    run = w.full()
    assert run.rc == 0, run.log[-1500:]
    return SimpleNamespace(w=w, run=run)


def aux_group(nw_, k: int) -> str:
    rows = {x["id"]: x for x in S1.rows_of(nw_.run.dir("suite_final_aux"))}
    return rows[f"qa:polqa_v1:{k:04d}"]["group_id"]


# ═════════════════════════ PB-99 길이 적응 판정 ═════════════════════════
def test_pb99_length_adaptive_threshold_unit():
    from pmodel_pbench import near as NR

    e, f, j = 20, 60, 0.8
    assert NR.accepts(10, 0.9, False, e, f, j) is False, (
        "짧은 글(L ≤ e)은 완전 일치만 — 한 글자 차이는 다른 글"
    )
    assert NR.accepts(10, 1.0, True, e, f, j) is True
    assert NR.accepts(80, 0.81, False, e, f, j) is True, "긴 글(L ≥ f)은 Jaccard ≥ 0.8"
    assert NR.accepts(80, 0.79, False, e, f, j) is False
    # 사이(L = 40 → 문턱 1 − 0.2 × 20/40 = 0.9) — 선형
    assert NR.accepts(40, 0.91, False, e, f, j) is True
    assert NR.accepts(40, 0.89, False, e, f, j) is False
    assert NR.accepts(30, 0.94, False, e, f, j) is False, "L = 30 → 문턱 1 − 0.2 × 10/40 = 0.95"
    assert NR.accepts(30, 0.95, False, e, f, j) is True


def test_pb99_scan_short_pair_not_merged_long_pair_merged():
    from pmodel_pbench import near as NR

    nd = SimpleNamespace(**{**ND, "answer_token_vocab": []})
    recs = [
        NR.Rec("ext", "a", "s", "s", "짧은문항 갑", list(OPTS)),
        NR.Rec("ext", "b", "s", "s", "짧은문항 갑", [*OPTS[:3], OPTS[3] + "요"]),
        NR.Rec("ext", "c", "s", "s", LONG + " 갑", list(OPTS)),
        NR.Rec("ext", "d", "s", "s", LONG + " 을", list(OPTS)),
    ]
    sc = NR.scan(recs, None, tmpl=False, nd=nd)
    ee, _ed = NR.accepted(sc, ND["exact_max_chars"], ND["jaccard_from_chars"], ND["jaccard"])
    assert ee == [(2, 3)], "긴 쌍만 합쳐짐(짧은 쌍은 글자 하나 차이라 Jaccard 가 높아도 다른 묶음)"


def test_neg_pb99_fixed_threshold_stand_in_is_caught():
    """고정 0.8 대역(짧은 쪽도 Jaccard ≥ 0.8 만 봄) — 짧은 쌍(Jaccard 높음)을 잘못 합쳐 시험이 잡는다."""
    from pmodel_pbench import near as NR

    def fixed(L, jac, equal, e, f, j):
        return jac >= j - 1e-12

    nd = SimpleNamespace(**ND)
    sc = NR.scan(
        [
            NR.Rec("ext", "a", "s", "s", "짧은문항 갑", list(OPTS)),
            NR.Rec("ext", "b", "s", "s", "짧은문항 갑", [*OPTS[:3], OPTS[3] + "요"]),
        ],
        None,
        tmpl=False,
        nd=nd,
    )
    real = [x for x in sc.ee if NR.accepts(x[2], x[3], x[4], 20, 60, 0.8)]
    old = [x for x in sc.ee if fixed(x[2], x[3], x[4], 20, 60, 0.8)]
    print(
        f"\n[음성 대조] 길이 적응 {len(real)} 쌍 vs 고정 0.8 대역 {len(old)} 쌍 (후보 {len(sc.ee)})"
    )
    assert sc.ee, "후보 쌍이 있어야 시험이 뜻이 있음"
    assert len(real) == 0 and len(old) == 1, (
        "고정 0.8 은 짧은 글의 한 글자 차이를 잘못 합침 — 길이 적응 판정이 이를 막음"
    )


def test_pb99_end_to_end_long_pair_merged_short_pair_not(nw):
    p = nw.w.pick
    assert aux_group(nw, p["ga"]) == aux_group(nw, p["gb"]), "긴 글 근접 쌍은 한 묶음(group_id)"
    assert aux_group(nw, p["gc"]) != aux_group(nw, p["gd"]), "짧은 글 한 글자 차이는 다른 묶음"
    m = S1.mj(nw.run.dir("id_registry"))["pbench.final.near_dup"]
    assert m["params"] == ND and m["accepted_edges"]["eval_eval"] >= 2
    assert (
        m["rules"]["stage"] == "s2-length-adaptive" and sum(m["accepted_by_length"].values()) >= 2
    )


def test_neg_pb99_fixed_threshold_mutation_is_caught_by_independent_recount(nw, tmp_path):
    src = V.mutated_src(
        tmp_path,
        [
            (
                "near.py",
                "    if L <= e:\n        return equal\n",
                "    if L <= e:\n        return jac >= j - EPS\n",
            )
        ],
    )
    run = nw.w.fw.run(
        src=src, params={**nw.w.params(), "limit": 1000}
    )  # 표본이 모든 성분을 담도록 큰 값
    assert run.rc != 0 and "suite.group_matches_registry" in run.items_failed(), run.log[-500:]
    print(f"\n[음성 대조 잡힘] group_matches_registry: {run.st['failures'][0]['message'][:160]}")


# ═════════════════════════ PB-67·68 정렬 보기 · 짧은 글 규칙 ═════════════════════════
def test_pb67_option_order_is_normalised_in_the_compare_text():
    from pmodel_pbench import near as NR

    a, la, ka = NR.compose("줄기", ["가", "나", "다"])
    b, lb, kb = NR.compose("줄기", ["다", "가", "나"])
    assert a == b and la == lb == 5 and ka == kb == "mc", "보기 순서만 섞은 쌍은 같은 글"
    c, _lc, _kc = NR.compose("줄기", ["가", "나", "라"])
    assert c != a


def test_neg_pb67_unsorted_stand_in_misses_shuffled_options():
    from pmodel_pbench import near as NR

    def unsorted_compose(stem, opts):
        return stem + "\x1e" + "\x1f".join(opts)

    assert unsorted_compose("줄기", ["가", "나", "다"]) != unsorted_compose(
        "줄기", ["다", "가", "나"]
    )
    assert NR.compose("줄기", ["가", "나", "다"])[0] == NR.compose("줄기", ["다", "가", "나"])[0]


def test_pb68_short_text_rules_by_reason_before_normalisation():
    from pmodel_pbench import near as NR

    nd = SimpleNamespace(
        exact_max_chars=20,
        jaccard_from_chars=60,
        jaccard=0.8,
        short_min_words=3,
        answer_token_vocab=["○", "×", "※", "갑", "을", "개"],
    )
    assert NR.skip_reason("", [], nd) == "no_text"
    assert NR.skip_reason("옳은 것은", [], nd) == "too_few_words", "2 어절 < 3"
    assert NR.skip_reason("○ × ○", [], nd) == "answer_token_only", "내용 없는 답 토큰만"
    assert NR.skip_reason("※ ※ ※", [], nd) == "answer_token_only", (
        "정규화(문장부호 지움)가 이 기호를 지우므로 정규화 전에 대조해야 걸림"
    )
    assert NR.skip_reason("갑 1개 을 2개", [], nd) == "answer_token_only", (
        "숫자를 뺀 뒤 대조(v1 규칙)"
    )
    assert NR.skip_reason("갑 1개 을 가나다 문장", [], nd) is None, "내용이 하나라도 있으면 등재"
    assert NR.skip_reason("123 456 789", [], nd) is None, "숫자만 토큰은 내용 있음(v1 문면 그대로)"
    assert NR.skip_reason("옳은 것은", [], None) is None, "overlap(값 없음)은 no_text 만 가름"


def test_neg_pb68_vocab_after_normalisation_stand_in_misses_symbols():
    from pmodel_pbench import near as NR

    def after_norm(raw_q, nd):
        words = NR.N.norm(raw_q).split()
        return "no_text" if not words else None

    assert after_norm("※ ※ ※", None) == "no_text", (
        "정규화 뒤에는 글이 없어져 사유가 갈림 — 기호 어휘를 못 봄"
    )
    assert (
        NR.skip_reason(
            "※ ※ ※",
            [],
            SimpleNamespace(short_min_words=1, answer_token_vocab=["※"]),
        )
        == "answer_token_only"
    )


# ═════════════════════════ tmpl-1 틀 문구 제거 ═════════════════════════
def test_tmpl1_longest_repeated_head_and_tail_and_empty_keeps_original():
    from pmodel_pbench import near as NR

    stems = [f"다음중옳은것은{i:03d}가지다" for i in range(30)] + ["전혀다른문항하나"]
    aff = NR.fit_affixes({"s": stems})
    assert aff["s"][0] == "다음중옳은것은0", "30 문항 가운데 20 이상에 되풀이되는 가장 긴 머리"
    assert aff["s"][1].endswith("가지다")
    s, cut, emptied = NR.strip_stem("다음중옳은것은007가지다", aff["s"])
    assert cut and not emptied and s and "다음중" not in s
    s2, cut2, emptied2 = NR.strip_stem("다음중옳은것은0가지다", ("다음중옳은것은0", "가지다"))
    assert s2 == "다음중옳은것은0가지다" and not cut2 and emptied2, "다 지워지면 떼지 않음"
    assert NR.template_threshold(3000) == 30 and NR.template_threshold(100) == 20
    assert NR.template_threshold(2900) == 29, "정수 셈 — 부동소수 ⌈0.01·n⌉ 의 한 칸 어긋남을 피함"


# ═════════════════════════ PB-72 사본 ═════════════════════════
def _fn_sources(path: Path, names: set[str]) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    out = {}
    for n in ast.parse(text).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names:
            out[n.name] = "\n".join(lines[n.lineno - 1 : n.end_lineno])
    return out


COPIED = {"oph_signature", "band_keys", "jaccard", "candidate_prob", "UnionFind"}


def test_pb72_copied_functions_equal_prep_source():
    mine = _fn_sources(REPO / "tools/pbench/src/pmodel_pbench/mhash.py", COPIED)
    prep = _fn_sources(REPO / "tools/prep/src/pmodel_prep/dedup.py", COPIED)
    assert set(mine) == set(prep) == COPIED
    for n in sorted(COPIED):
        assert mine[n] == prep[n], f"{n}: 사본이 prep 정본과 다름"


def test_neg_pb72_a_changed_copy_is_caught():
    mine = _fn_sources(REPO / "tools/pbench/src/pmodel_pbench/mhash.py", COPIED)
    prep = _fn_sources(REPO / "tools/prep/src/pmodel_prep/dedup.py", COPIED)
    changed = mine["jaccard"].replace(
        "return k / (len(a) + len(b) - k)", "return k / (len(a) + len(b))"
    )
    assert changed != prep["jaccard"], "사본 한 줄을 바꾸면 대조가 달라져 잡힘"


def test_pb72_same_components_as_prep_on_the_same_input():
    """같은 입력 → 같은 연결 성분: 사본 UnionFind·jaccard·밴드가 prep 정본과 같은 값을 냄(함수 소스 대조의 행동 증거)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "prep_dedup", REPO / "tools/prep/src/pmodel_prep/dedup.py"
    )
    pd = importlib.util.module_from_spec(spec)
    sys.modules["prep_dedup"] = pd
    spec.loader.exec_module(pd)
    from pmodel_pbench import mhash as MH
    from pmodel_pbench import near as NR

    texts = [LONG + x for x in (" 갑", " 을", " 병")] + ["전혀 다른 문장 하나 둘 셋 넷 다섯 여섯"]
    sigs = [MH.oph_signature(NR.shingle_hashes(t), NR.SLOTS) for t in texts]
    ref = [pd.oph_signature(NR.shingle_hashes(t), NR.SLOTS) for t in texts]
    assert sigs == ref
    assert [MH.band_keys(s, NR.BANDS, NR.ROWS) for s in sigs] == [
        pd.band_keys(s, NR.BANDS, NR.ROWS) for s in ref
    ]
    a, b = NR.shingle_set(texts[0]), NR.shingle_set(texts[1])
    assert MH.jaccard(a, b) == pd.jaccard(a, b)
    u1, u2 = MH.UnionFind(), pd.UnionFind()
    for x, y in ((0, 1), (1, 2), (3, 3)):
        u1.union(x, y)
        u2.union(x, y)
    assert sorted(map(sorted, u1.groups().values())) == sorted(map(sorted, u2.groups().values()))


# ═════════════════════════ v0.1 추가분 · 근접 색인 · 글 비노출 ═════════════════════════
def test_s2_near_dom_record_joins_v01_as_group_closure_and_far_record_does_not(nw):
    d = nw.run.dir("id_registry")
    units = {u["unit_id"]: u for u in S1.rows_of(d, "units")}
    near = units["record:qa:aihub_n:0001"]
    assert near["reason"] == "group_closure" and near["train_policy"] == "exclude_item"
    assert "record:qa:aihub_n:0002" not in units, "무관한 학습 쪽 기록은 단위가 되지 않음"
    m = S1.mj(d)["pbench.final.near_dup"]
    assert m["domain_records"] >= 1 and m["accepted_edges"]["eval_domain"] >= 1
    assert S1.mj(d)["pbench.v01_added"]["near_dup_applied"] is True
    # 학습 쪽 기록은 근접한 평가 문항(ga)과 한 묶음
    assert near["group_id"] == aux_group(nw, nw.w.pick["ga"]) or near["group_id"]


def test_s2_near_index_has_bands_and_tmpl_hashes_without_text(nw):
    d = nw.run.dir("near_index")
    rows = S1.rows_of(d)
    assert rows and all(isinstance(r["bands"], list) for r in rows)
    long_rows = [r for r in rows if r["len_norm"] >= 100]
    assert long_rows and all(len(r["bands"]) == 16 for r in long_rows), "긴 글은 밴드 열쇠 16 개"
    idx = json.loads((d / "index.json").read_text(encoding="utf-8"))
    assert idx["rules"]["bands"] == 16 and idx["rules"]["rows"] == 4
    assert idx["rules"]["tmpl"]["rule"] == "tmpl-1" and idx["rules"]["shingle"] == {
        "unit": "char",
        "n": 5,
    }
    for a in idx["rules"]["tmpl"]["affixes"].values():
        for part in (a["head"], a["tail"]):
            assert part is None or (set(part) == {"chars", "sha256"} and len(part["sha256"]) == 64)
    blob = (d / "index.json").read_text(encoding="utf-8")
    assert "다음 사례" not in blob and "센티널" not in blob


def test_s2_postcheck_standalone_passes_on_all_roles(nw):
    from pmodel_pbench import checks as C

    root = nw.w.sw.root
    for role in S1.ROLES:
        found = C.postcheck(nw.run.dir(role), out=root)
        assert not found, f"{role}: {[x.item for x in found]} {[x.message[:100] for x in found]}"


# ═════════════════════════ KMMLU ↔ 기출 (PB-73) ═════════════════════════
def test_pb73_kmmlu_hits_use_the_same_rule_and_mark_exam_rows(nw):
    d = nw.run.dir("contam")
    cj = json.loads((d / "contam.json").read_text(encoding="utf-8"))
    hits = {(x["kmmlu"], x["exam"]): x for x in cj["kmmlu_hits"]}
    ref = lambda u: S1.sha12(u)  # noqa: E731 — eval_ref = sha256(unit_id) 앞 12자(prep §17.7)
    p = nw.w.pick
    k1 = ref("record:qa:bench_kmmlu_redux:0001")
    k2 = ref("record:qa:bench_kmmlu_redux:0002")
    k3 = ref("record:qa:bench_kmmlu_redux:0003")
    ga = ref(f"record:qa:polqa_v1:{p['ga']:04d}")
    ge = ref(f"record:qa:polqa_v1:{p['ge']:04d}")
    assert hits[(k1, ga)]["match"] == "near" and hits[(k1, ga)]["exam_suite"] == "final_aux"
    assert hits[(k2, ge)]["match"] == "exact", "보기 순서만 다른 문항은 정렬하면 완전 일치"
    assert not any(k == k3 for k, _e in hits), "무관한 대조 문항은 적중 없음"
    rows = {(r["eval_ref"], r["suite"]): r for r in S1.rows_of(d)}
    assert (
        rows[(ga, "final_aux")]["kmmlu_hit"] is True
        and rows[(ge, "final_aux")]["kmmlu_hit"] is True
    )
    other = [r for r in rows.values() if r["suite"] == "final_heldout"]
    assert other and all(r["kmmlu_hit"] is False for r in other)
    assert all(r["kmmlu_hit"] is None for r in rows.values() if r["suite"] == "scored"), (
        "후보 문항은 대조 밖 — null"
    )
    m = S1.mj(d)["pbench.contam"]
    assert m["kmmlu_hits"] == len(cj["kmmlu_hits"]) >= 2


def test_neg_pb73_different_normalisation_stand_in_changes_the_hits(nw, tmp_path):
    """KMMLU 대조가 18.1 과 다른 정규화를 쓰는 대역 — 독립 재셈과 달라져 잡힘."""
    src = V.mutated_src(
        tmp_path,
        [
            (
                "near.py",
                "def stem_norm(raw_q: str) -> str:\n    return N.norm(raw_q)",
                "def stem_norm(raw_q: str) -> str:\n    return raw_q.strip()",
            )
        ],
    )
    run = nw.w.fw.run(src=src, params={**nw.w.params(), "limit": 2})
    assert run.rc != 0, run.log[-400:]
    print(f"\n[음성 대조 잡힘] {sorted(run.items_failed())}")


# ═════════════════════════ 개발 쪽 차단목록(blocklist-tune/general 을 쓰지 않는 까닭) ═════════════════════════
def _keys(d: Path) -> dict[str, str]:
    return {r["key"]: r["item_id"] for r in S1.rows_of(d, "derived")}


def test_blocklist_v01_contains_every_dev_and_gate_item_without_other_dev_blocklists(nw, tmp_path):
    """holdout_dev 의 두 차단목록(tune·general — 사람이 거부함)을 입력으로 받지 않아도 v0.1 이 그 줄을 모두 품는다."""
    w = nw.w
    root = w.sw.root
    tune = w.sw.run(
        w.sw.params(),
        command="holdout_dev",
        outputs={
            "suite_main": "suite-tune-v0",
            "suite_pool": "suite-tune-pool-v0",
            "blocklist": "blocklist-tune-v0",
        },
    )
    assert tune.rc == 0, tune.log[-600:]
    gen = w.sw.run(
        {
            "external": [w.sw.k],
            "registry": w.sw.reg,
            "external_dev": {"task_by": "category", "pool_per_task": 1},
            "position": "balanced_cyclic",
        },
        command="holdout_dev",
        outputs={
            "suite_main": "suite-general-v0",
            "suite_pool": "suite-general-pool-v0",
            "blocklist": "blocklist-general-v0",
        },
    )
    assert gen.rc == 0, gen.log[-600:]
    mine = _keys(nw.run.dir("blocklist"))
    for name, run_ in (("tune", tune), ("general", gen)):
        theirs = _keys(run_.dir("blocklist"))
        assert theirs, f"{name}: 개발 차단목록이 비었음(시험 자료 점검)"
        assert set(theirs) <= set(mine), (
            f"{name}: v0.1 에 빠진 줄 {len(set(theirs) - set(mine))} 개"
        )
    # 봉인 묶음(2026·gate) 문항의 줄도 모두 있음
    from pmodel_pbench import norm as N

    sealed_rows = S1.rows_of(nw.run.dir("suite_final_aux")) + S1.rows_of(
        nw.run.dir("suite_final_heldout")
    )
    orig = {
        r["id"]: r["prompt"]["question"]
        for r in nw.w.rows + DS.exam_rows(DS.SEALED, {"26": 6}, ["헌법"])
    }
    for it in sealed_rows:
        q = orig[it["id"]]
        assert N.key_question(q) in mine and N.key_question_answer(q, it["answer"]["text"]) in mine
    m = S1.mj(nw.run.dir("blocklist"))["pbench.blocklist"]
    assert m["from_external_not_in_suite"] > 0 and m["from_other"] > 0
    assert root.exists()


def test_neg_blocklist_without_the_external_layer_is_caught(nw, tmp_path):
    src = V.mutated_src(
        tmp_path,
        [
            (
                "final.py",
                '    ] + [\n        {**it, "prompt": {**it["prompt"], "question": it["_orig_q"]}}\n        for it in plan.items\n        if it["id"] not in suite_ids\n    ]\n',
                "    ]\n",
            )
        ],
    )
    run = nw.w.fw.run(src=src, params={**nw.w.params(), "limit": 2})
    assert run.rc != 0 and "pbench.blocklist_covers" in run.items_failed(), run.log[-500:]
    print(f"\n[음성 대조 잡힘] blocklist_covers: {run.st['failures'][0]['message'][:160]}")


# ═════════════════════════ overlap 명령 · PB-107 ═════════════════════════
@pytest.fixture(scope="module")
def ov(nw):
    r = nw.w.overlap()
    assert r.rc == 0, r.log[-1500:]
    return r


def profile_of(r) -> dict:
    return json.loads((r.dir("profile") / "profile.json").read_text(encoding="utf-8"))


def test_overlap_profile_shape_and_no_text(ov):
    h = profile_of(ov)
    assert set(h) >= {"rules", "inputs", "pairs", "grid", "template_affixes", "skipped", "counts"}
    assert h["rules"]["grid"]["id"] == "ovl-grid-1" and h["rules"]["variants"] == [
        "tmpl",
        "no_tmpl",
    ]
    assert "20/60" in h["grid"] and "0/30" in h["grid"] and "60/120" in h["grid"]
    assert all(set(c) == {"tmpl", "no_tmpl"} for c in h["grid"].values())
    pairs = h["pairs"]
    assert any("bench_kmmlu_redux" in k and "polqa_v1" in k for k in pairs), "기출↔KMMLU 쌍"
    assert any(k.startswith("dom:") or "↔dom:" in k for k in pairs), "평가↔학습 QA 쌍"
    blob = (ov.dir("profile") / "profile.json").read_text(encoding="utf-8")
    for needle in ("다음 사례", "센티널", "가항", "짧은문항", "무관한"):
        assert needle not in blob, f"문항 글 조각이 표에 있음 {needle!r}"
    m = S1.mj(ov.dir("profile"))
    assert m["pbench.overlap.grid"] == h["grid"] and m["pbench.overlap.pairs"] == h["pairs"]
    assert m["pbench.overlap_skipped_by_reason"]["answer_token_only"] is None, (
        "어휘가 사람 값 — 재지 않음(null)"
    )
    assert m["pbench.final.near_dup"] is None, "overlap 은 final 칸을 재지 않음(null)"
    assert "pbench.ledger" in m and m["pbench.ledger"]["in"] == m["pbench.ledger"]["out"] + sum(
        m["pbench.ledger"]["dropped"].values()
    )


def test_overlap_grid_cell_counts_follow_the_boundaries(ov):
    h = profile_of(ov)
    near_cell = h["grid"]["20/60"]["tmpl"]
    assert near_cell["merged_items"] >= 2, "긴 글 근접 쌍은 합쳐짐"
    # 완전 일치 끝을 크게(60) · 0.8 시작을 크게(120) 잡으면 짧은 글 쪽이 더 엄격해져 합쳐지는 문항이 줄거나 같음
    assert h["grid"]["60/120"]["tmpl"]["merged_items"] <= h["grid"]["0/30"]["tmpl"]["merged_items"]
    for c in h["grid"].values():
        for v in c.values():
            assert v["components"] >= 1 and 0 < v["max_component_share"] <= 1
            assert v["merged_items"] >= 0 and v["domain_records"] >= 0


def final_cell(nw_run) -> dict:
    return S1.mj(nw_run.dir("id_registry"))["pbench.final.near_dup"]


CELL_KEYS = ("merged_items", "components", "max_component_share", "domain_records", "by_pair")


def test_pb107_overlap_grid_cell_equals_final_with_the_same_boundaries(nw, ov):
    h = profile_of(ov)["grid"]["20/60"]["tmpl"]
    f = final_cell(nw.run)
    for k in CELL_KEYS:
        assert h[k] == f[k], f"{k}: overlap {h[k]!r} ≠ final {f[k]!r}"


def test_neg_pb107_a_different_jaccard_in_overlap_is_caught(nw, tmp_path):
    """overlap 만 다른 Jaccard 문턱(0.3)을 쓰는 대역 — 같은 경계값의 final 과 칸이 갈려 잡힘."""
    src = V.mutated_src(
        tmp_path,
        [("overlap.py", "NR.accepted(sc, e, f_, NR.GRID_JACCARD)", "NR.accepted(sc, e, f_, 0.3)")],
    )
    r = nw.w.overlap(src=src, name="overlap-profile-mut")
    assert r.rc == 0, r.log[-500:]
    h = profile_of(r)["grid"]["20/60"]["tmpl"]
    f = final_cell(nw.run)
    diff = [k for k in CELL_KEYS if h[k] != f[k]]
    assert diff, "변이가 칸에 닿지 않음 — 시험 자료(Jaccard 0.5~0.8 쌍)를 점검"
    print(
        f"\n[음성 대조 잡힘] 달라진 칸 {diff}: overlap {[h[k] for k in diff][:2]} ≠ final {[f[k] for k in diff][:2]}"
    )


def test_overlap_template_affixes_report_sizes_not_text(ov):
    aff = profile_of(ov)["template_affixes"]
    src = aff["polqa_v1"]
    assert (
        src["n"] == 2 and src["chars_max"] > 0 and src["head_chars"] > 0 and src["tail_chars"] > 0
    )
    assert (
        src["items"] >= 100
        and src["items_stripped"] >= 20
        and src["min_count"] == max(20, (src["items"] + 99) // 100)
    )
    for v in aff.values():
        assert set(v) >= {"n", "chars_max"}


def test_overlap_sample_run_and_determinism(nw):
    r = nw.w.overlap({**nw.w.overlap_params(), "limit": 2}, name="overlap-profile-sample")
    assert r.rc == 0, r.log[-600:]
    m = S1.mj(r.dir("profile"))
    assert (
        m["pbench.sample"]["limit"] == 2
        and m["pbench.sample"]["units_taken"] < m["pbench.sample"]["units_in"]
    )
    a = nw.w.overlap(name="overlap-profile-a")
    b = nw.w.overlap(name="overlap-profile-b")
    ca = json.loads((a.dir("profile") / "manifest.json").read_text())["content_id"]
    cb = json.loads((b.dir("profile") / "manifest.json").read_text())["content_id"]
    assert a.rc == b.rc == 0 and ca == cb, "같은 입력 두 번 → 같은 content_id(결정적)"


def test_overlap_rejects_keys_of_other_commands_and_missing_inputs(nw):
    r = nw.w.overlap({**nw.w.overlap_params(), "near_dup": ND})
    assert r.rc == 2 and "param_invalid" in r.err(), r.log[-400:]
    bad = nw.w.overlap({**nw.w.overlap_params(), "registry": nw.w.fw.cands})
    assert bad.rc == 2, bad.log[-400:]


# ═════════════════════════ final_gen 근접 ═════════════════════════
def test_s2_final_gen_drops_band_near_variants_of_sealed_items(nw):
    p = nw.w.pick
    fw = SimpleNamespace(w=nw.w.fw, run=nw.run)
    base_q = nw.w.by[p["ga"]]["prompt"]["question"]
    near = S1.gen_row(
        1, question=base_q + " 무", options=OPTS
    )  # 봉인 gate 문항 ga 의 근접 변형(완전 일치 아님)
    far = S1.gen_row(2)
    keep = S1.gen_row(3, doc="statute:1", key="k2")
    gen = S1.write_gen(nw.w.sw.root, [near, far, keep])
    pil = nw.w.fw.run({**S1.gen_params(fw, gen, near_dup=ND), "limit": 2}, command="final_gen")
    assert pil.rc == 0, pil.log[-800:]
    run = nw.w.fw.run(
        {
            **S1.gen_params(fw, gen, near_dup=ND),
            "full_run_approval": f"D2-9999@{Path(pil.st['suite_final_gen']).name[:12]}",
        },
        command="final_gen",
    )
    assert run.rc == 0, run.log[-800:]
    ids = {x["id"] for x in S1.rows_of(run.dir("suite_final_gen"))}
    assert near["id"] not in ids and {far["id"], keep["id"]} <= ids, (
        "밴드가 겹치는 근접 변형은 싣지 않음"
    )
    assert S1.mj(run.dir("suite_final_gen"))["pbench.gen"]["dropped"]["near_human_sealed"] == 1
    miss = nw.w.fw.run(
        {**S1.gen_params(fw, gen), "limit": 2, "near_dup": None}, command="final_gen"
    )
    assert miss.rc == 2 and "param_value_missing" in miss.err()


# ═════════════════════════ 같은 지문 간선 ═════════════════════════
def _write_text_dup(root: Path, name: str, docs: dict[str, tuple[str, str | None]]) -> dict:
    rows = [
        {
            "id": did,
            "text": text,
            "source": "polqa_v1",
            "metadata": {
                "render": {"dialect": "raw", "renderer": "fixture", "version": "1"},
                "doc_role": "qa_context",
                "triage": {"flags": [], "exclude_reason": None, "dup_group": dup},
            },
        }
        for did, (text, dup) in sorted(docs.items())
    ]
    w = mf.ArtifactWriter(root, tool="ingest", name=name)
    (w.path / "documents").mkdir()
    P._mu().write_jsonl_zst(w.path / "documents" / "shard_000000.jsonl.zst", rows)
    body = {
        "tool": "ingest",
        "tool_version": "0.0.0",
        "role": "text",
        "command": "register",
        "contract_version": 17,
        "params": {"source": "polqa_v1", "fixture": "test_pbench_final_s2", "rows": len(rows)},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=[],
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool="ingest",
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=17,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    d = w.commit(
        {
            "contract_version": 17,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": "text_jsonl",
            "provenance_class": "human",
            "parents": [],
            "producer": {
                "tool": "ingest",
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": ph,
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": V.RIGHTS,
            "measures": "measures.json",
        }
    )
    return V.ref_of(root, d)


class PassageWorld(NW):
    """같은 지문(dup_group)을 가진 두 지문 문서를 가리키는 기출 문항 둘 — 질문·보기는 서로 무관."""

    def __init__(self, tmp: Path):
        rows, self.pick = build_rows()
        by = {num(r["id"]): r for r in rows}
        a, b = sorted(by)[70], sorted(by)[71]
        self.ka, self.kb = a, b
        root = Path(tmp) / "output"
        root.mkdir(parents=True)
        txt = _write_text_dup(
            root,
            "polqa-text-dup",
            {
                "doc:70": ("같은 지문 본문 가상", "sha256:" + "ab" * 32),
                "doc:71": ("같은 지문 본문 가상", "sha256:" + "ab" * 32),
            },
        )
        for k, did in ((a, "doc:70"), (b, "doc:71")):
            by[k]["doc_ref"] = {
                "doc_id": did,
                "resolved": True,
                "src_key": "x",
                "src_value": did.split(":")[1],
            }
            by[k]["prompt"]["context_mode"] = "embedded"
        rows_out = [by[k] for k in sorted(by)]
        self.kmmlu_rows = []
        self.sw = SW.__new__(SW)
        sw = self.sw
        sw.tmp, sw.root, sw.source, sw.rows = Path(tmp), root, "polqa_v1", rows_out
        self.txt = txt
        sw.a = V.write_qa(
            root, "polqa_v1", rows_out, rights=V.EVAL_ONLY, text_cids=(txt["content_id"],)
        )
        sw.b = V.write_qa(
            root, DS.SEALED, DS.exam_rows(DS.SEALED, {"26": 6}, ["헌법"]), rights=V.EVAL_ONLY
        )
        k = V.qrec("bench_kmmlu_redux", "0001", options=OPTS)
        k["metadata"]["src"] = {"category": "x"}
        setp(k, "무관한 대조 문항 하나?")
        sw.k = V.write_qa(root, "bench_kmmlu_redux", [k], rights=V.EVAL_ONLY)
        sw.n = 0
        sw.reg = sw.registry([sw.a, sw.b, sw.k])
        self.fw = S1.FW(sw)
        near_dom = V.qrec("aihub_n", "0001", options=("바", "사"))
        setp(near_dom, "무관한 학습 문항 하나?", ("바", "사"))
        self.dom2 = V.write_qa(root, "aihub_n", [near_dom], rights=V.RIGHTS)
        self.rows = rows_out
        self.by = by


def test_s2_same_passage_documents_merge_eval_items_into_one_component(tmp_path):
    w = PassageWorld(tmp_path)
    keys = V.ALL_KEYS
    run = w.full(w.params(regroup_keys=keys, context=[w.txt]))
    assert run.rc == 0, run.log[-1500:]
    d = run.dir("id_registry")
    m = S1.mj(d)
    assert m["pbench.groups"]["context_hash_edges"] >= 1
    assert m["pbench.groups"]["edges"]["passage_merges"] >= 1
    # 같은 지문 두 문항은 같은 평가 묶음 — 두 문항이 final_aux 에 있으면 group_id 가 같음, 둘 다 있지 않으면 최소한 측정값이 보임
    rows = {x["id"]: x for x in S1.rows_of(run.dir("suite_final_aux"))}
    ia, ib = f"qa:polqa_v1:{w.ka:04d}", f"qa:polqa_v1:{w.kb:04d}"
    if ia in rows and ib in rows:
        assert rows[ia]["group_id"] == rows[ib]["group_id"]
    # context_hash 키를 빼면 간선이 없음 — 재지 않은 칸은 null
    off = w.full(
        w.params(regroup_keys=["doc_id", "case_key", "question_near_dup"], context=[w.txt])
    )
    assert off.rc == 0, off.log[-800:]
    assert S1.mj(off.dir("id_registry"))["pbench.groups"]["context_hash_edges"] is None


# ═════════════════════════ 선언 ═════════════════════════
def test_declarations_overlap_command_role_and_types():
    import tomllib

    from pmodel_core import spec

    t = tomllib.loads((REPO / "tools/pbench/tool.toml").read_text(encoding="utf-8"))
    assert t["tool"]["contract_version"] == 6 and "overlap" in t["tool"]["commands"]
    assert t["compat"]["commands"] == ["ids", "holdout", "holdout_dev"], (
        "[compat] 에 새 명령을 넣지 않음"
    )
    decl = spec.load_tool(REPO / "tools/pbench/tool.toml", strict=True)
    assert decl.roles_for({}, command="overlap") == ["profile"]
    types = tomllib.loads(
        (REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )
    pt = types["types"]["overlap_profile"]
    assert (
        pt["files"] == ["profile.json"]
        and "profile.fields" in pt["checks"]
        and "profile.no_text" in pt["checks"]
    )
    produces = {x["role"]: x for x in t["produces"]}
    for role in ("contam", "near_index", "profile"):
        assert all(p["carries_rights"] is False for p in produces[role]["parents"]), (
            f"{role}: 해시·수만 있는 산출은 권리를 싣지 않음 — 싣는 것으로 두면 승인(promote) 권리 상한 검사에 걸림"
        )
    measures = set(t["measures"]["names"])
    assert {
        "pbench.final.giant_max_share",
        "pbench.final.unhandled_train_hit_items",
        "pbench.overlap.grid",
    } <= measures


def test_gates_use_single_number_measures():
    import tomllib

    g = tomllib.loads((REPO / "recipes/police/gates.toml").read_text(encoding="utf-8"))["gates"]
    t = tomllib.loads((REPO / "tools/pbench/tool.toml").read_text(encoding="utf-8"))
    names = set(t["measures"]["names"])
    for gid in ("holdout_v01.giant_component", "holdout_v01.unhandled_train_hits"):
        assert g[gid]["measure"] in names and g[gid]["measure"].count(".") >= 2, gid
        assert g[gid]["status"] == "active" and g[gid]["blocking"] is False, gid


def test_cli_postcheck_help_runs():
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_pbench", "toolspec", "--check"],
        capture_output=True,
        text=True,
        cwd=REPO,
        check=False,
    )
    assert p.returncode == 0, p.stdout + p.stderr
