# SPDX-License-Identifier: Apache-2.0
"""EG2c(조율자 처분 D2-0708 ①② — docs/tools/examgen.md §19) 구현자 최소 자기 시험 — 닻 고르기의 과목 목표·「그 밖」 상한·조마다 상한. 모델 호출 0.

① 셋 모두 null 이면 옛 고르기와 같은 닻(같은 코드 길) ② 과목 목표 = 풀에 있는 과목만으로 다시 나눈 비중 · 몫 합 = T − 그 밖 예약 · 모자람은 short
③ 「그 밖」 ≤ 고른 전체 × r ④ 조마다 상한 — 한 조 ≤ ⌊고른 전체 × a⌋(음성 대조: 상한을 끄면 쏠림이 남음) · EX1e 전 장 단위 주제는 조 밖
⑤ 시작 전 param_invalid — 「그 밖」 열쇠 · 비중 모두 0 · anchor_quota 와 함께 ⑥ 결정적(같은 seed 같은 닻)."""

from __future__ import annotations

import json
import math
from collections import Counter
from types import SimpleNamespace
from typing import Any

import eg_testlib as L
from pmodel_examgen import checks as CK
from pmodel_examgen import plan as PL

HELD = PL.held_index(set())


def _row(
    i: int, subject: str, *, family: str = "norm", topic: str = "001692", unit: str | None = None
) -> dict[str, Any]:
    uk = unit if unit is not None else f"제{i}조"
    return {
        "id": f"law:{subject}:{i}#0-10",
        "anchor": {"doc_id": f"law:{subject}:{i}", "text": f"{subject} 문장 {i} 은 이러하다."},
        "meta": {"source": "law" if family == "norm" else "precedent", "family": family, "subject": subject,
                 "topic_key": topic, "unit_key": uk if family == "norm" else None},
    }  # fmt: skip


def _pool() -> list[dict[str, Any]]:
    rows = [_row(i, "그 밖", topic="009999") for i in range(600)]
    rows += [_row(1000 + i, "경찰학", topic="001111") for i in range(150)]
    rows += [_row(2000 + i, "형법") for i in range(80)]
    rows += [_row(3000 + i, "헌법", topic="001444") for i in range(20)]
    return rows


def _plan(rows, **kw):
    base = {"seed": 3, "anchor_quota": None, "limit": None, "true_vet": False}
    base.update(kw)
    return PL.plan_units(SimpleNamespace(params=SimpleNamespace(**base)), rows, HELD)


def _chosen(plan):
    return [u for u in plan.units if u.skip_reason is None]


TG = {
    "헌법": 18,
    "경찰학": 18,
    "형사법": 16,
    "형사소송법": 13,
    "형법": 12,
    "경찰행정학": 10,
    "경찰실무": 10,
    "범죄학": 5,
}


def test_null_params_keep_old_selection():
    """셋 모두 null(또는 칸 없음 — 옛 params) → 옛 고르기와 같은 닻·targets 칸 없음."""
    rows = _pool()
    for lim in (None, 50):
        old = _plan(rows, limit=lim)
        new = _plan(
            rows, limit=lim, subject_targets=None, subject_other_max=None, article_share_max=None
        )
        assert [u.id for u in old.units] == [u.id for u in new.units]
        assert old.by_subject == new.by_subject
        assert old.targets is None and new.targets is None


def test_subject_targets_renormalize_within_pool_and_report_short():
    rows = _pool()
    p = _plan(rows, limit=200, subject_targets=TG, subject_other_max=0.10)
    c = Counter(u.subject for u in _chosen(p))
    t = p.targets
    # 풀에 있는 과목만(헌법 18·경찰학 18·형법 12 = 48)으로 다시 나눔: 몫 = (200 − 20) × 비중/48
    want = {s: v["want"] for s, v in t["by_subject"].items() if s != "그 밖"}
    assert sum(want.values()) == 180
    assert want == {"헌법": 68, "경찰학": 67, "형법": 45} or want == {
        "헌법": 67,
        "경찰학": 68,
        "형법": 45,
    }
    assert (
        c["헌법"] == 20 and t["by_subject"]["헌법"]["short"] == want["헌법"] - 20
    )  # 풀이 모자람 — 다른 과목으로 돌리지 않음
    assert c["경찰학"] == want["경찰학"] and c["형법"] == 45
    assert t["not_in_pool"] == ["경찰실무", "경찰행정학", "범죄학", "형사법", "형사소송법"]
    # 「그 밖」 ≤ 고른 전체의 10%
    assert (
        c["그 밖"] <= math.floor(0.10 * len(_chosen(p)) + 1e-9) + 1
        and c["그 밖"] / len(_chosen(p)) <= 0.10 + 1e-9
    )
    assert p.by_subject["그 밖"]["chosen"] == c["그 밖"]


def test_other_cap_alone_and_no_cap_fills_rest():
    rows = _pool()
    p = _plan(rows, subject_other_max=0.10)  # 목표 없이 상한만 — 과목 닻 전부 + 그 밖 ≤ 10%
    c = Counter(u.subject for u in _chosen(p))
    assert c["경찰학"] == 150 and c["형법"] == 80 and c["헌법"] == 20
    assert c["그 밖"] == math.floor(250 * 0.10 / 0.90 + 1e-9)
    q = _plan(rows, limit=200, subject_targets=TG)  # 상한 null — 그 밖이 남은 자리를 채움
    cq = Counter(u.subject for u in _chosen(q))
    # 몫 헌법 75(풀 20)·경찰학 75·형법 50 → 과목 145 + 그 밖 55 = 200
    assert (cq["헌법"], cq["경찰학"], cq["형법"], cq["그 밖"]) == (20, 75, 50, 55)


def test_article_cap_and_negative_control():
    """한 조(형법 제355조 흉내)에 닻 60% — 상한 5% 를 주면 한 조 ≤ ⌊고른 전체 × 0.05⌋, 끄면 쏠림이 그대로(음성 대조)."""
    rows = [_row(i, "형법", unit="제355조") for i in range(300)]
    rows += [_row(1000 + i, "형법", unit=f"제{i % 40 + 1}조") for i in range(200)]
    off = _plan(rows, limit=100)
    top_off = Counter(PL.article_key(u) for u in _chosen(off)).most_common(1)[0][1]
    assert top_off / len(_chosen(off)) > 0.3
    on = _plan(rows, limit=100, article_share_max=0.05)
    n = len(_chosen(on))
    per = Counter(PL.article_key(u) for u in _chosen(on))
    assert max(per.values()) <= max(1, math.floor(n * 0.05 + 1e-9))
    assert on.targets["article"]["max_share"] <= 0.05 + 1e-9
    assert (
        on.targets["by_subject"]["형법"]["short"] is None
    )  # 목표 없는 실행 — 모자람 칸은 null(0 아님)


def test_article_key_skips_chapter_topics_and_text():
    case_art = _row(1, "형법", family="case", topic="001692:제355조")
    case_chap = _row(2, "형법", family="case", topic="001692:제1편제2장")
    text = _row(3, "경찰실무", family="text", topic="경찰 업무")
    text["meta"]["family"] = "text"
    us = _plan([case_art, case_chap, text], article_share_max=0.5).units
    keys = {u.id: PL.article_key(u) for u in us}
    assert keys[case_art["id"]] == "001692:제355조"
    assert keys[case_chap["id"]] is None and keys[text["id"]] is None


def test_deterministic_and_seed_sensitive():
    rows = _pool()
    kw = {"limit": 120, "subject_targets": TG, "subject_other_max": 0.1, "article_share_max": 0.05}
    a = [u.id for u in _plan(rows, **kw).units]
    b = [u.id for u in _plan(rows, **kw).units]
    c = [u.id for u in _plan(rows, seed=4, **kw).units]
    assert a == b and a != c


def _findings(**over):
    pool = {
        "ref": "art://trainset/x",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/trainset/x/0",
    }
    reg = {
        "ref": "art://pbench/r",
        "content_id": "merkle:sha256:" + "1" * 64,
        "path": "<output>/pbench/r/0",
    }
    blk = {
        "ref": "art://pbench/b",
        "content_id": "merkle:sha256:" + "2" * 64,
        "path": "<output>/pbench/b/0",
    }
    _p, f = CK.validate(L.params(pool, reg, blk, **over), "generate")
    return [x for x in f if x.item == "params.subject_targets"]


def test_precheck_rejects_bad_targets():
    assert not _findings(subject_targets=TG, subject_other_max=0.1, article_share_max=0.05)
    assert _findings(subject_targets={"그 밖": 0.1, "헌법": 1})  # 그 밖은 상한으로만
    assert _findings(subject_targets={"헌법": 0, "형법": 0})  # 비중 모두 0
    assert _findings(subject_targets=TG, anchor_quota={"헌법": 3})  # 함께 못 줌
    _p, f = CK.validate(
        L.params({"ref": "a", "content_id": "c", "path": "p"}, {"ref": "a", "content_id": "c", "path": "p"},
                 {"ref": "a", "content_id": "c", "path": "p"}, article_share_max=0.0),
        "generate",
    )  # fmt: skip
    assert any(x.error == "param_invalid" for x in f)  # 0 은 받지 않음(gt 0)


def _gen(tmp, knobs=None, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    pool, reg, blk = L.standard_inputs(out)
    p = L.params(pool, reg, blk, **over)
    rc, _st, log = L.run("generate", p, out, tmp / "run", knobs=knobs)
    return out, p, rc, log


def _chosen_ids(out):
    u = L.art_dir(out, "examgen", "examgen-pilot-units")
    return sorted(ln["id"] for ln in L.rows(u, "units") if ln["status"] != "skipped")


def test_targets_run_end_to_end_and_resume(tmp_path):
    """가짜 끝점 — 과목 목표·조 상한을 준 run 이 사후 검사까지 통과하고 measure targets 를 씀 · 보낸 호출 5 뒤 죽였다가 같은 명령이 이어 받아 같은 닻."""
    kw = {
        "subject_targets": {"경찰학": 1, "형법": 1},
        "subject_other_max": 0.2,
        "article_share_max": 0.5,
        "limit": 4,
    }
    out, _p, rc, log = _gen(tmp_path / "a", **kw)
    assert rc == 0, log[-2000:]
    got = _chosen_ids(out)
    ms = json.loads((L.art_dir(out, "examgen", "examgen-pilot") / "measures.json").read_text())
    assert got and ms["examgen.anchors"]["targets"]["chosen"] == len(got)
    out2, p2, rc2, _ = _gen(tmp_path / "b", knobs={"die_after_sent": 5}, **kw)
    assert rc2 != 0
    rc3, _st, log3 = L.run("generate", p2, out2, tmp_path / "b" / "run2")
    assert rc3 == 0, log3[-2000:]
    assert _chosen_ids(out2) == got
