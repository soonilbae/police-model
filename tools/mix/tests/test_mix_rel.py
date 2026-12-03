# SPDX-License-Identifier: Apache-2.0
"""blend 판 14(mix.md §46 — 회차 MX-rel) 자기 시험(tool-builder — 계약·수용·음성 대조 정식 시험은 test-engineer 회차가 따로 씀).

① 순수 함수: date-norm-1 · 일련번호 읽기 · rel-1 판정(칸 둘 「그리고」·값 목록·목록 × 꼬리·공백 차이·칸 없음 = 기본·글 아님 = 맞지 않음) ·
   xdup-1 확인(사건번호 먼저 · 날짜 읽지 못함 · 칸 없음 = 생략 · 법원명은 보고만).
② 합성 재료(rel_fixture) 시작 전 검사: 등급·표집 몫·저관련 분모 · 원천 간 같은 판결 처분(사유별) · 표집 전 처분(seed 를 바꿔도 같은 판결 두 사본이 함께
   남지 않음) · 담금질 문답 몫(도달 · 미달 share_unmet 메시지 칸 · per_1k.anneal 「대체됨」) · 묶음 상한 · 값 검사(param_invalid 셋 · source_unassigned).
③ 전체 실행 + 사후 검사 넷 통과, 음성 대조(산출을 하나씩 망가뜨리면 해당 사후 검사가 잡음).
④ [compat] 골든: 판 14 파라미터 없는 blend 는 판 13 코드(git 기준 트리 V13_REV)와 산출 바이트가 같음(measures 시간 칸 밖 — content_id 는 시간 칸을 담음).
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import blend_fixture as BF
import pytest
import rel_fixture as RF
from pmodel_mix import blendmix
from pmodel_mix import relmix as RX
from pmodel_mix.params import BlendParams, Relevance
from pmodel_mix.shards import read_jsonl_zst, write_jsonl_zst

REPO = Path(__file__).resolve().parents[3]
#: 판 13 코드(이 회차 바로 앞 — 판 14 배선 커밋 D2-0954)
V13_REV = "4aa3d37"
TIME = ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full")


# ───────────────────────────── ① 순수 함수 ─────────────────────────────


@pytest.mark.parametrize(
    "v",
    [
        "1984-12-26",
        "19841226",
        19841226,
        "1984. 12. 26.",
        "1984.12.26",
        "1984/12/26",
        "1984년 12월 26일",
        "1984년12월26일",
        " 1984-12-26 ",
    ],
)
def test_date_norm_same_day(v: Any) -> None:
    assert RX.date_norm(v) == (1984, 12, 26)


@pytest.mark.parametrize(
    "v",
    [
        "1984-13-01",
        "1984-02-30",
        "84-12-26",
        "１９８４１２２６",
        "1984-12",
        "",
        None,
        True,
        "1984-12-26 선고",
    ],
)
def test_date_norm_unread(v: Any) -> None:
    assert RX.date_norm(v) is None


def test_serial_reads_int_and_digit_text_only() -> None:
    assert RX.serial_of(100004) == "100004"
    assert RX.serial_of(" 064437 ") == "064437"  # 앞자리 0 그대로(글 같음 비교)
    assert RX.serial_of("12a") is None and RX.serial_of(True) is None and RX.serial_of(None) is None


def _rec(src: dict[str, Any], **md: Any) -> dict[str, Any]:
    return {"metadata": {"src": src, **md}}


def test_grader_and_list_suffix_whitespace_and_default() -> None:
    rel = Relevance.model_validate(
        {
            "classes": {
                "core": {"tier": "direct", "epochs": 4, "sample_share": 1.0},
                "ind": {"tier": "indirect", "epochs": 1},
                "unrel": {"tier": "unrelated", "epochs": 1},
            },
            "lists": {"laws": {"names": ["형법", "경찰관 직무집행법"], "suffixes": ["", "시행령"]}},
            "rules": [
                {
                    "source": "law",
                    "when": {
                        "doc_kind": ["law_main"],
                        "metadata.src.법령명_한글": {"list": "laws"},
                    },
                    "class": "core",
                },
                {"source": "law", "when": {"doc_kind": ["law_addenda"]}, "class": "unrel"},
            ],
            "source_default": {"law": "ind"},
        }
    )
    g = RX.Grader(rel)
    law = {"doc_kind": "law_main"}
    assert g.grade({**law, **_rec({"법령명_한글": "형법"})}, "law") == ("core", False)
    assert g.grade({**law, **_rec({"법령명_한글": "형법 시행령"})}, "law") == ("core", False)
    assert g.grade({**law, **_rec({"법령명_한글": "경찰관직무집행법시행령"})}, "law") == (
        "core",
        False,
    )  # 공백 차이
    assert g.grade({**law, **_rec({"법령명_한글": "형법 시행규칙"})}, "law") == (
        "ind",
        True,
    )  # 꼬리에 없음
    # 「그리고」: 칸 하나만 맞으면 다음 규칙·기본
    assert g.grade({"doc_kind": "law_addenda", **_rec({"법령명_한글": "형법"})}, "law") == (
        "unrel",
        False,
    )
    assert g.grade(_rec({"법령명_한글": "형법"}), "law") == (
        "ind",
        True,
    )  # doc_kind 칸 없음 = 맞지 않음
    assert g.grade({"doc_kind": 7, **_rec({"법령명_한글": "형법"})}, "law") == (
        "ind",
        True,
    )  # 글 아님
    assert g.grade(_rec({}), "kci") == (None, False)  # 기본도 없음 → 호출자가 source_unassigned


def test_confirm_order_and_reasons() -> None:
    k = RX.KeeperInfo(
        "prec:1", {"사건번호": "84누135", "선고일자": 19841226, "법원명": "대법원"}, None
    )
    assert RX.confirm(
        {"사건번호": "84누 135", "선고일자": "1984-12-26", "법원명": "대법원"}, k
    ) == ("both", None, False)
    assert RX.confirm({"사건번호": "84누136", "선고일자": "bad"}, k)[:2] == (
        "mismatch",
        "case_number",
    )
    assert RX.confirm({"사건번호": "84누135", "선고일자": "1984-13-01"}, k)[:2] == (
        "mismatch",
        "date_unread",
    )
    assert RX.confirm({"사건번호": "84누135", "선고일자": "1984-12-27"}, k)[:2] == (
        "mismatch",
        "date",
    )
    assert RX.confirm({"사건번호": "84누135"}, k)[:2] == ("serial_only", None)  # 날짜 생략
    assert (
        RX.confirm({"사건번호": "84누135", "선고일자": "19841226", "법원명": "서울고법"}, k)[2]
        is True
    )
    k2 = RX.KeeperInfo(
        "prec:2", {"사건번호": "84누135", "선고일자": None}, None
    )  # 남길 쪽 날짜 null = 칸 없음
    assert RX.confirm({"사건번호": "84누135", "선고일자": "1984-13-01"}, k2)[:2] == (
        "serial_only",
        None,
    )


def test_xdup_late_keeper_counted() -> None:
    xd = RX.XDup("precedent", ["aihub_115"])
    xd.decide("a:1", "aihub_115", {"src": {"판례일련번호": 1}})
    xd.keeper_doc("p:1", {"src": {"판례정보일련번호": 1}}, None)
    assert xd.late_keeper == 1


# ───────────────────────────── ② 시작 전 검사(합성 재료) ─────────────────────────────


@pytest.fixture(scope="module")
def rw(tmp_path_factory: pytest.TempPathFactory) -> RF.World:
    return RF.World(tmp_path_factory.mktemp("rel"))


def _pre(w: RF.World, **kw: Any) -> tuple[list[Any], Any]:
    over = kw.pop("over", {})
    v = RF.rel_views(**kw)
    return blendmix.precheck(RF.rel_params(w, v, **over), w.out)


def test_relevance_classes_epochs_and_default(rw: RF.World) -> None:
    f, ctx = _pre(rw, relevance=RF.RELEVANCE)
    assert f == [], [x.message for x in f]
    by = {(d.source, d.group) for d in ctx.docs.values()}
    assert ("law", "core_law") in by and ("kci", "kci") in by
    # 판례 사건 종류: 형사 → criminal, 일반행정(재료 앞 둘) → 기본 indirect(원천 기본)
    prec = {d.id: (d.group, d.rel_default) for d in ctx.docs.values() if d.source == "precedent"}
    assert prec["precedent:0000"] == ("indirect", True) and prec["precedent:0002"] == (
        "criminal",
        False,
    )
    occ: dict[str, int] = {}
    for u in ctx.plan.units:
        if not u.cb:
            occ[u.doc] = occ.get(u.doc, 0) + 1
    ep = RX.Grader(RF.RELEVANCE).epochs()
    assert all(n == ep[ctx.docs[d].group] for d, n in occ.items())


def test_epochs_zero_class_excludes(rw: RF.World) -> None:
    rel = copy.deepcopy(RF.RELEVANCE)
    # 사건 종류가 규칙에 없는 판례(재료 앞 둘 — 일반행정)
    rel["source_default"]["precedent"] = "excluded"
    f, ctx = _pre(rw, relevance=rel)
    assert f == [], [x.message for x in f]
    assert {"precedent:0000", "precedent:0001"} <= ctx.excluded_docs
    assert not ({"precedent:0000", "precedent:0001"} & set(ctx.docs))
    assert sum(v["dropped"]["excluded_group"] for v in ctx.doc_ledger.values()) == 2


def test_class_sample_share_one_keeps_all(rw: RF.World) -> None:
    f, ctx = _pre(rw, relevance=RF.RELEVANCE, doc_sample_share=0.3)
    assert f == [], [x.message for x in f]
    laws = {d.id for d in ctx.docs.values() if d.source == "law"}
    assert len(laws) == 7  # 8 − v0.1 exclude_doc 1 — core_law 등급 몫 1.0 이라 표집하지 않음
    assert ctx.sampled_out and all(not i.startswith("law:") for i in ctx.sampled_out)


def test_param_invalid_and_unassigned(rw: RF.World) -> None:
    f, _ = _pre(rw, relevance=RF.RELEVANCE, over={"epochs_max": {"law": 1}})
    assert any(x.error == "param_invalid" and "epochs_max" in x.message for x in f)
    f, _ = _pre(rw, aqa=0.25, closed_book=False)
    assert any(x.error == "param_invalid" and "closed_book_qa" in x.message for x in f)
    bad = {"g": {"forms": ["article_numbr"], "max_share": 0.1}}
    f, _ = _pre(rw, groups=bad)
    assert any(x.error == "param_invalid" and "article_numbr" in x.message for x in f)
    rel = copy.deepcopy(RF.RELEVANCE)
    del rel["source_default"]["kci"]
    f, _ = _pre(rw, relevance=rel)
    assert any(x.error == "source_unassigned" and "`kci`" in x.message for x in f)


def test_xdup_dispositions(rw: RF.World) -> None:
    f, ctx = _pre(rw, relevance=RF.RELEVANCE, xdup=RF.XDUP)
    assert f == [], [x.message for x in f]
    assert ctx.xdup.dropped == RF.DROPPED
    assert not (RF.DROPPED & set(ctx.docs)) and set(ctx.docs) >= RF.KEPT
    st = ctx.xdup.measure()["sources"]["aihub_115"]
    assert st["confirmed"] == {"both": 4, "serial_only": 1}
    assert st["kept_mismatch"] == {"case_number": 1, "date": 1, "date_unread": 1}
    assert st["keeper_excluded"]["excluded_upstream"] == 1 and st["no_keeper"] == 1
    assert st["court_differs"] == 1 and st["docs_with_link"] == 9 and st["linked"] == 8


def test_xdup_before_sampling_any_seed(rw: RF.World) -> None:
    """표집 전 처분 — seed 를 바꿔도 같은 판결 두 사본(남길 쪽·지울 쪽)이 함께 남지 않음."""
    rel = copy.deepcopy(RF.RELEVANCE)
    # 논문 조건(kci_gate always)이 표집으로 흔들리지 않게
    rel["classes"]["kci"]["sample_share"] = 1.0
    for seed in ("s1", "s2", "s3"):
        f, ctx = _pre(
            rw,
            relevance=rel,
            xdup=RF.XDUP,
            doc_sample_share=0.5,
            over={"doc_sample_seed": seed},
        )
        assert f == [], [x.message for x in f]
        assert ctx.xdup.dropped == RF.DROPPED  # 표집과 무관하게 같은 처분
        assert not (RF.DROPPED & (set(ctx.docs) | ctx.sampled_out))


def test_aqa_reached_and_per1k_replaced(rw: RF.World) -> None:
    f, ctx = _pre(rw, relevance=RF.RELEVANCE, aqa=0.25, closed_book=True)
    assert f == [], [x.message for x in f]
    m = ctx.plan.qa_anneal
    assert abs(m["realized"] - 0.25) <= 0.01 and m["per_1k_anneal_replaced"] == 400.0
    row = ctx.plan.shares["qa_per_1k.anneal"]
    assert row["kind"] == "replaced" and row["enforced"] is False


def test_aqa_unmet_message(rw: RF.World) -> None:
    f, ctx = _pre(rw, relevance=RF.RELEVANCE, aqa=0.9, closed_book=True)
    un = [x for x in f if x.error == "share_unmet" and "aqa-1" in x.message]
    assert len(un) == 1
    for word in ("실현", "모자란 문답 토큰", "꼴별 남은 풀", "걸린 상한", "처분"):
        assert word in un[0].message


def test_group_cap_per_branch(rw: RF.World) -> None:
    f, ctx = _pre(rw, relevance=RF.RELEVANCE, groups=RF.GROUPS)
    assert f == [], [x.message for x in f]
    rows = {k: v for k, v in ctx.plan.shares.items() if ".group.article_ref" in k}
    assert rows and all(v["numerator"] <= 0.1 * v["denominator"] + 1e-9 for v in rows.values())
    assert all(v["floor_items"] == 0 for v in rows.values())
    assert ctx.plan.qa_groups["article_ref"]["dropped_rows"] > 0


# ───────────────────────────── ③ 전체 실행 · 사후 검사 · 음성 대조 ─────────────────────────────


@pytest.fixture(scope="module")
def full(rw: RF.World) -> tuple[Path, dict[str, Any]]:
    v = RF.rel_views(
        relevance=RF.RELEVANCE, xdup=RF.XDUP, aqa=0.25, groups=RF.GROUPS, closed_book=True
    )
    p = RF.rel_params(rw, v)
    rc, st, err = BF.run_blend(rw, rw.root / "run-full", p, name="rel-full")
    assert rc == 0, (st, err[-2000:])
    return rw.out / st["binidx"], p


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def test_full_run_outputs(full: tuple[Path, dict[str, Any]], rw: RF.World) -> None:
    d, _p = full
    assert blendmix.postcheck(d, out=rw.out) == []
    m = _meas(d)
    assert {"mix.relevance", "mix.cross_dup", "mix.qa_anneal", "mix.qa_form_groups"} <= set(m)
    assert json.loads((d / "manifest.json").read_text())["contract_version"] == 14
    bl = json.loads((d / "blend.json").read_text())
    assert bl["relevance"]["rule"] == "rel-1"
    rows = list(read_jsonl_zst(d / "docs.jsonl.zst"))
    assert all("relevance_class" in r for r in rows)
    assert not ({r["doc_id"] for r in rows} & RF.DROPPED)
    assert m["mix.blend_ledger"]["docs"]["dropped"]["cross_dup"] == len(RF.DROPPED)
    tiers = m["mix.relevance"]["tiers"]
    assert abs(sum(t["share"] for t in tiers.values()) - 1.0) < 1e-9


def _copy(d: Path, tmp: Path) -> Path:
    c = tmp / "copy" / d.name
    shutil.copytree(d, c)
    return c


def _rewrite_docs(c: Path, fn: Any) -> None:
    rows = list(read_jsonl_zst(c / "docs.jsonl.zst"))
    rows = fn(rows)
    write_jsonl_zst(c / "docs.jsonl.zst", rows)


def test_negative_relevance_class_flip(
    full: tuple[Path, dict[str, Any]], rw: RF.World, tmp_path: Path
) -> None:
    d, _p = full
    c = _copy(d, tmp_path)

    def flip(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for r in rows:
            if r["kind"] == "domain" and r["source"] == "kci":
                r["relevance_class"] = "indirect"
                break
        return rows

    _rewrite_docs(c, flip)
    names = {n for n, _m in blendmix.postcheck(c, out=rw.out)}
    assert "mix.relevance_recount" in names


def test_negative_cross_dup_revived(full: tuple[Path, dict[str, Any]], rw: RF.World) -> None:
    d, p = full
    raw = json.loads(
        json.dumps(blendmix.body_and_key(BlendParams.model_validate(p), None)[0]["params"])
    )
    alive = {r["doc_id"] for r in read_jsonl_zst(d / "docs.jsonl.zst")}
    assert blendmix.cross_dup_recount(d, rw.out, raw, _meas(d), alive, None) == []
    got = blendmix.cross_dup_recount(d, rw.out, raw, _meas(d), alive | {"aihub_115:0000"}, None)
    assert any("산출에 남음" in x for x in got)


def test_negative_group_cap_and_aqa(full: tuple[Path, dict[str, Any]], rw: RF.World) -> None:
    d, p = full
    raw = blendmix.body_and_key(BlendParams.model_validate(p), None)[0]["params"]
    m = _meas(d)
    tight = copy.deepcopy(raw)
    tight["qa_form_group_caps"]["article_ref"]["max_share"] = 0.0
    qrows = {r["id"]: r for r in read_jsonl_zst(d / "qa_items.jsonl.zst")}
    used = {q: int(r["count"]) for q, r in qrows.items()}
    assert blendmix.form_group_recount(raw, m, qrows, used) == []
    assert any("> 상한" in x for x in blendmix.form_group_recount(tight, m, qrows, used))
    qa = m["mix.qa_anneal"]
    assert (
        blendmix.qa_anneal_recount(raw, m, qa["phase_tokens"], qa["qa_tokens"], qa["by_form"]) == []
    )
    assert blendmix.qa_anneal_recount(
        raw, m, qa["phase_tokens"], qa["qa_tokens"] - 50, qa["by_form"]
    )


# ───────────────────────────── ④ [compat] 골든 ─────────────────────────────


def _v13_src(tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(
            ["git", "-C", str(REPO), "archive", V13_REV, "tools/mix/src", "tools/mix/tool.toml"],
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    d = tmp / "v13"
    d.mkdir()
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    return d / "tools" / "mix" / "src"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.mark.parametrize("closed_book", [False, True])
def test_golden_no_v14_params_equals_v13_code(tmp_path: Path, closed_book: bool) -> None:
    src13 = _v13_src(tmp_path)
    if src13 is None:
        pytest.skip(f"git archive {V13_REV} 를 만들 수 없음(저장소 밖)")
    w = BF.World(tmp_path / "w")
    v = BF.config_views({"cpt.closed_book_qa": closed_book})
    p = w.params(v)
    env13 = {
        "PYTHONPATH": os.pathsep.join(filter(None, (str(src13), os.environ.get("PYTHONPATH"))))
    }
    got = {}
    for tag, env in (("v13", env13), ("v14", None)):
        rc, st, err = BF.run_blend(w, tmp_path / f"run-{tag}", p, name=f"golden-{tag}", env=env)
        assert rc == 0, (tag, st, err[-1500:])
        got[tag] = w.out / st["binidx"]
    a, b = got["v13"], got["v14"]
    files = sorted(
        x.relative_to(a).as_posix()
        for x in a.rglob("*")
        if x.is_file()
        and x.relative_to(a).parts[0] != "logs"
        and x.name not in ("manifest.json", "measures.json")
    )
    assert files == sorted(
        x.relative_to(b).as_posix()
        for x in b.rglob("*")
        if x.is_file()
        and x.relative_to(b).parts[0] != "logs"
        and x.name not in ("manifest.json", "measures.json")
    )
    for f in files:
        assert _sha(a / f) == _sha(b / f), f
    ma, mb = _meas(a), _meas(b)
    for k in TIME:
        ma.pop(k, None), mb.pop(k, None)
    assert ma == mb
    fa, fb = (json.loads((x / "manifest.json").read_text()) for x in (a, b))
    assert fa["contract_version"] == fb["contract_version"] == 11
    assert fa["params_hash"] == fb["params_hash"]
