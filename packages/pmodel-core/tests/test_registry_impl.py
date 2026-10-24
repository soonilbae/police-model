# SPDX-License-Identifier: Apache-2.0
"""registry.py 단위 시험 — 사건 장부·승격·별칭·철회·네 경로 차단(수용 시험 A10·A15 는 test-engineer)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil

import pytest
from pmodel_core import decisions as D
from pmodel_core import manifest as M
from pmodel_core import registry as G

ALLOW = dict.fromkeys(M.RIGHT_ACTIONS, "allow")
V1 = "sha256:" + "1" * 64


def art(out, tool, name, data, *, parents=(), rights=None, sample=False, measures=None):
    """작은 산출물 하나(도구가 하는 순서: 내용 → resolved_config → commit). parent 는 params 의 art 참조로 정체성에 넣음."""
    params = {
        "x": data,
        "sample": {"files": 1} if sample else None,
        "inputs": {
            p["role"]: {
                "ref": "art://t/n@v1",
                "content_id": p["content_id"],
                "path": "<output>/t/n/x",
            }
            for p in parents
        },
    }
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": "r",
        "command": "c",
        "contract_version": 1,
        "parents_in_run": {},
        "params": params,
        "params_hash_excludes": [],
    }
    w = M.ArtifactWriter(out, tool=tool, name=name)
    (w.path / "data.txt").write_text(data, encoding="utf-8")
    if measures is not None:
        (w.path / M.MEASURES_NAME).write_text(json.dumps(measures), encoding="utf-8")
    M.write_resolved_config(w.path, body=body)
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": "sha256:" + hashlib.sha256(data.encode()).hexdigest(),
            "name": name,
            "type": "t",
            "provenance_class": "derived",
            "parents": list(parents),
            "producer": {
                "tool": tool,
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(params),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": ALLOW if rights is None else rights,
            "measures": M.MEASURES_NAME if measures is not None else None,
        }
    )


def cid(d):
    return M.read_manifest(d)["content_id"]


@pytest.fixture
def chain(tmp_path):
    """조부모 a → 부모 b → 자식 c."""
    out = tmp_path / "out"
    a = art(out, "ta", "items", "a")
    b = art(out, "tb", "mid", "b", parents=[{"role": "src", "content_id": cid(a)}])
    c = art(out, "tc", "top", "c", parents=[{"role": "src", "content_id": cid(b)}])
    return out, a, b, c


def _pass_eval(out, d, gate="make.items_min", ver=V1, outcome="PASS", sample=False):
    return G.append(
        out,
        "gate_evals",
        {
            "event": "gate_eval",
            "content_id": cid(d),
            "gate_id": gate,
            "gate_version": ver,
            "outcome": outcome,
            "sample": sample,
        },
    )


def _revoke(out, d, why="오염"):
    return G.revoke(out, content_id=cid(d), decision_id="R-00000001", reason=why, actor="decide")


# ── 장부 ────────────────────────────────────────────────────────────────


def test_append_read_event_id_from_content(tmp_path):
    eid = G.append(tmp_path, "access", {"event": "query", "tier": "easy"})
    rows = G.read(tmp_path, "access")
    assert (
        [r["event_id"] for r in rows] == [eid]
        and eid == G.event_id(rows[0])
        and eid.startswith("ev:")
    )
    with pytest.raises(ValueError):
        G.append(tmp_path, "nope", {"event": "x"})
    with pytest.raises(ValueError):
        G.append(tmp_path, "access", {"event": "x", "event_id": "ev:1"})


@pytest.mark.parametrize(
    "bad", ["{깨짐", json.dumps({"event": "query", "event_id": "ev:0000000000000000", "ts": "t"})]
)
def test_broken_or_edited_line_stops(tmp_path, bad):
    G.append(tmp_path, "access", {"event": "query"})
    p = tmp_path / G.REGISTRY_DIR / "access.jsonl"
    p.write_text(p.read_text() + bad + "\n")
    with pytest.raises(G.RegistryError) as e:
        G.read(tmp_path, "access")
    assert e.value.code == "registry_invalid"
    with pytest.raises(G.RegistryError):
        G.append(tmp_path, "access", {"event": "query"})


# ── 승격 ────────────────────────────────────────────────────────────────


def test_gate_passed_promote_and_alias(chain):
    out, a, *_ = chain
    ev = _pass_eval(out, a)
    pid = G.promote(
        out,
        artifact_dir=a,
        alias="gate_passed",
        scope=None,
        outcome="PASS",
        gate_eval_ids=[ev],
        decision_id=None,
        actor="run",
        gate_versions={"make.items_min": V1},
    )
    assert G.alias_target(out, "ta", "items", "gate_passed") == cid(a)
    assert G.alias_target(out, "ta", "items", "approved") is None
    doc = json.loads((out / "ta" / "items" / G.ALIASES_FILE).read_text())
    assert doc["aliases"][0]["event_id"] == pid and doc["aliases"][0]["revoked"] is False


# 옛 기대(P0 spine 2회차 되돌림 1회차에 갱신): 거부 message 에 낱말 「gate_version」·「PASS」 — 화면 누출 금지(spine.md §5.11.1 ①·§5.11.6 ③)와
# 부딪혀, 같은 성질(거부 사유가 그 판정 기준과 판정 결과·기준 판을 가려 말함)을 문제 코드·where·기준 id·사유가 서로 다름으로 단언.
REFUSALS = {
    "기준 판이 다름": ("sha256:" + "2" * 64, "PASS", False),
    "판정이 통과 아님": (V1, "FAIL", False),
    "표본 판정": (V1, "PASS", True),
}


def _refusal(out, a, ver, outcome, sample):
    ev = _pass_eval(out, a, ver=ver, outcome=outcome, sample=sample)
    with pytest.raises(G.PromotionRefused) as e:
        G.promote(
            out,
            artifact_dir=a,
            alias="gate_passed",
            scope=None,
            outcome="PASS",
            gate_eval_ids=[ev],
            decision_id=None,
            actor="run",
            gate_versions={"make.items_min": V1},
        )
    return ev, e.value


@pytest.mark.parametrize("case", list(REFUSALS))
def test_gate_passed_refused_without_current_pass(chain, case):
    """거부 사유는 받지 않은 판정 기록(그 기록의 판정 결과·기준 판은 gate_evals 의 값)과 판정 기준을 가리킨다."""
    out, a, *_ = chain
    ev, e = _refusal(out, a, *REFUSALS[case])
    msgs = [p.message for p in e.problems]
    assert (
        e.code == "promotion_refused"
        and e.problems
        and {p.code for p in e.problems} == {"promotion_refused"}
    )
    assert any(ev in m for m in msgs), f"받지 않은 판정 기록 {ev} 을 가리키지 않음: {msgs}"
    assert any("make.items_min" in m for m in msgs), f"판정 기준을 말하지 않음: {msgs}"
    assert all(p.where == str(a) for p in e.problems), [p.where for p in e.problems]
    rec = next(
        x
        for x in G.read(out, "gate_evals")
        if x.get("event_id", x.get("id")) == ev or ev in json.dumps(x)
    )
    assert (rec["gate_version"], rec["outcome"]) == REFUSALS[case][
        :2
    ]  # 판정 결과·기준 판은 기록의 값으로
    assert G.read(out, "promotions") == []


@pytest.mark.parametrize("case", list(REFUSALS))
def test_gate_passed_refusal_message_has_no_internal_keys(chain, case):
    """승격 거부 message 는 화면에 그대로 나감(decide·run 의 「무엇이」) — 판정 3값·필드 이름을 쓰지 않음(spine.md §5.11.1 ①·§5.11.6 ③,
    재감사 R4). 판정 결과·기준 판은 위 시험처럼 판정 기록(gate_evals)이 정본."""
    out, a, *_ = chain
    _, e = _refusal(out, a, *REFUSALS[case])
    bad = [
        m
        for p in e.problems
        for m in [p.message]
        if re.search(
            r"(?<![A-Za-z0-9_])(PASS|FAIL|INDETERMINATE|gate_version|content_id|frozen)(?![A-Za-z0-9_])",
            m,
        )
    ]
    assert bad == [], bad


def test_gate_passed_needs_every_blocking_gate(chain):
    out, a, *_ = chain
    ev = _pass_eval(out, a)
    with pytest.raises(G.PromotionRefused, match="other.gate"):
        G.promote(
            out,
            artifact_dir=a,
            alias="gate_passed",
            scope=None,
            outcome="PASS",
            gate_eval_ids=[ev],
            decision_id=None,
            actor="run",
            gate_versions={"make.items_min": V1, "other.gate": V1},
        )


def test_approved_needs_approve_decision(chain, tmp_path):
    out, a, b, _ = chain
    rd = tmp_path / "recipe"
    d_ok = D.record(
        rd,
        kind="approve",
        decision="승인",
        evidence="e",
        approved_by="p",
        refs={"content_id": cid(a)},
    )
    d_other = D.record(
        rd,
        kind="approve",
        decision="승인",
        evidence="e",
        approved_by="p",
        refs={"content_id": cid(b)},
    )
    kw = {
        "artifact_dir": a,
        "alias": "approved",
        "scope": "paper",
        "outcome": None,
        "gate_eval_ids": [],
        "actor": "decide",
        "recipe_dir": rd,
    }
    with pytest.raises(G.PromotionRefused, match="approve 결정이 아니다"):
        G.promote(out, decision_id=d_other.id, **kw)
    with pytest.raises(G.PromotionRefused, match="결정 번호"):
        G.promote(out, decision_id=None, **kw)
    G.promote(out, decision_id=d_ok.id, **kw)
    assert G.alias_target(out, "ta", "items", "approved", "paper") == cid(a)
    assert G.alias_target(out, "ta", "items", "approved") is None


def test_alias_is_last_promote_not_newest_artifact(tmp_path):
    out = tmp_path
    a1, a2 = art(out, "ta", "items", "one"), art(out, "ta", "items", "two")
    for d in (a1,):
        G.promote(
            out,
            artifact_dir=d,
            alias="gate_passed",
            scope=None,
            outcome="PASS",
            gate_eval_ids=[_pass_eval(out, d)],
            decision_id=None,
            actor="run",
            gate_versions={"make.items_min": V1},
        )
    assert M.read_manifest(a2)["version"] == 2  # 더 새 판이 있어도
    assert G.alias_target(out, "ta", "items", "gate_passed") == cid(a1)
    for d in (a2, a1):  # 마지막 사건이 이긴다(판 번호가 아니라 파일 순서)
        G.promote(
            out,
            artifact_dir=d,
            alias="gate_passed",
            scope=None,
            outcome="PASS",
            gate_eval_ids=[_pass_eval(out, d)],
            decision_id=None,
            actor="run",
            gate_versions={"make.items_min": V1},
        )
        assert G.alias_target(out, "ta", "items", "gate_passed") == cid(d)


def test_sample_artifact_refused(tmp_path):
    d = art(tmp_path, "ta", "items", "s", sample=True)
    with pytest.raises(G.PromotionRefused, match="표본"):
        G.promote(
            tmp_path,
            artifact_dir=d,
            alias="gate_passed",
            scope=None,
            outcome="PASS",
            gate_eval_ids=[_pass_eval(tmp_path, d)],
            decision_id=None,
            actor="run",
            gate_versions={"make.items_min": V1},
        )


def test_rights_escalation_refused_control_parent_excluded(tmp_path):
    out = tmp_path
    data = art(out, "ta", "items", "d", rights={**ALLOW, "train": "poc_only"})
    ctrl = art(out, "ta", "ids", "i", rights={})
    pars = [{"role": "data", "content_id": cid(data)}, {"role": "ids", "content_id": cid(ctrl)}]
    hi = art(out, "tb", "train", "hi", parents=pars, rights=ALLOW)
    ok = art(out, "tb", "train", "ok", parents=pars, rights={**ALLOW, "train": "poc_only"})
    kw = {
        "alias": "gate_passed",
        "scope": None,
        "outcome": "PASS",
        "decision_id": None,
        "actor": "run",
        "gate_versions": {"make.items_min": V1},
        "carries_rights": {"data": True, "ids": False},
    }
    with pytest.raises(G.PromotionRefused, match="rights.train"):
        G.promote(out, artifact_dir=hi, gate_eval_ids=[_pass_eval(out, hi)], **kw)
    G.promote(out, artifact_dir=ok, gate_eval_ids=[_pass_eval(out, ok)], **kw)
    with pytest.raises(
        G.PromotionRefused, match="rights.store"
    ):  # carries_rights 를 안 주면 제어 parent 까지 넣음(엄격)
        G.promote(
            out,
            artifact_dir=ok,
            gate_eval_ids=[_pass_eval(out, ok)],
            **{**kw, "carries_rights": None},
        )


# ── 철회·차단 ──────────────────────────────────────────────────────────────


def test_revoked_grandparent_blocks_all_four_paths(chain):
    out, a, b, c = chain
    _revoke(out, a)
    for action in ("resolve", "promote", "report", "serve"):
        probs = G.guard(out, [cid(c)], action=action, accept_risk=None)
        assert [p.code for p in probs] == ["upstream_revoked"] and "2대 위" in probs[0].message
    with pytest.raises(G.PromotionRefused) as e:
        G.promote(
            out,
            artifact_dir=c,
            alias="gate_passed",
            scope=None,
            outcome="PASS",
            gate_eval_ids=[_pass_eval(out, c)],
            decision_id=None,
            actor="run",
            gate_versions={"make.items_min": V1},
        )
    assert e.value.code == "upstream_revoked"
    assert (
        G.guard(out, [cid(a)], action="resolve", accept_risk=None)[0].message.count("산출물 자신")
        == 1
    )


def test_revoke_idempotent_and_marks_alias(chain):
    out, a, *_ = chain
    G.promote(
        out,
        artifact_dir=a,
        alias="gate_passed",
        scope=None,
        outcome="PASS",
        gate_eval_ids=[_pass_eval(out, a)],
        decision_id=None,
        actor="run",
        gate_versions={"make.items_min": V1},
    )
    e1 = _revoke(out, a)
    assert _revoke(out, a, why="다시") == e1
    assert (
        json.loads((out / "ta" / "items" / G.ALIASES_FILE).read_text())["aliases"][0]["revoked"]
        is True
    )
    with pytest.raises(G.RegistryError):
        G.revoke(
            out,
            content_id="merkle:sha256:" + "e" * 64,
            decision_id="R-1",
            reason="x",
            actor="decide",
        )


def test_missing_ancestor_is_not_no_revoke(chain):
    out, a, b, c = chain
    gone = cid(a)
    shutil.rmtree(a)  # 은퇴가 아니라 사라짐
    r = G.revoked_ancestors(out, cid(c))
    assert [(x.content_id, x.unverified) for x in r] == [(gone, True)]
    assert (
        G.guard(out, [cid(c)], action="resolve", accept_risk=None)[0].code == "lineage_unverified"
    )


def test_retired_ancestor_still_followed(chain):
    out, a, b, c = chain
    _revoke(out, a)
    dst = out / "_retired" / "ta" / "items"
    dst.mkdir(parents=True)
    shutil.move(str(a), str(dst / a.name))
    assert [x.content_id for x in G.revoked_ancestors(out, cid(c)) if not x.unverified] == [
        M.read_manifest(dst / a.name)["content_id"]
    ]


def test_accept_risk_opens_only_listed(chain, tmp_path):
    out, a, b, c = chain
    _revoke(out, a)
    rd = tmp_path / "recipe"
    dec = D.record(
        rd,
        kind="accept_risk",
        decision="무시",
        evidence="e",
        approved_by="p",
        refs={"content_ids": [cid(a)], "actions": ["report"]},
    )
    assert G.guard(out, [cid(c)], action="report", accept_risk=dec) == []
    assert G.guard(out, [cid(c)], action="serve", accept_risk=dec)[0].code == "upstream_revoked"
    used = [r for r in G.read(out, "promotions") if r["event"] == "accept_risk_used"]
    assert len(used) == 1 and used[0]["content_ids"] == [cid(a)] and used[0]["action"] == "report"
    _revoke(out, b)  # 다른 철회 상류는 그대로 막힘
    assert [p.where for p in G.guard(out, [cid(c)], action="report", accept_risk=dec)] == [cid(b)]


def test_accept_risk_stage_bound(chain, tmp_path):
    out, a, _, c = chain
    _revoke(out, a)
    dec = D.record(
        tmp_path / "r",
        kind="accept_risk",
        decision="무시",
        evidence="e",
        approved_by="p",
        refs={"content_ids": [cid(a)], "actions": ["report"], "stage": "report"},
    )
    assert G.guard(out, [cid(c)], action="report", accept_risk=dec, stage="report") == []
    assert G.guard(out, [cid(c)], action="report", accept_risk=dec, stage="other") != []
    assert G.guard(out, [cid(c)], action="report", accept_risk=dec) != []  # 단계를 모르면 열지 않음


def test_promotion_problems_is_promote_precheck_without_writes(chain, tmp_path):
    """decide 가 approve 결정을 쓰기 전에 부르는 사전 검사 — promote 의 거부 사유(철회 상류·표본·권리 상승)를 쓰기 없이 본다."""
    out, a, b, c = chain
    kw = {"alias": "approved"}
    assert G.promotion_problems(out, artifact_dir=c, **kw) == []  # 결정 번호 확인은 promote 몫
    _revoke(out, a)
    s = art(out, "ta", "items", "s", sample=True)
    hi = art(
        out,
        "tb",
        "up",
        "hi",
        parents=[{"role": "src", "content_id": cid(art(out, "ta", "low", "l", rights={}))}],
    )
    before = sorted(p.read_text() for p in (out / G.REGISTRY_DIR).glob("*.jsonl"))
    assert [p.code for p in G.promotion_problems(out, artifact_dir=c, **kw)] == ["upstream_revoked"]
    assert "표본" in G.promotion_problems(out, artifact_dir=s, **kw)[0].message
    assert "rights." in G.promotion_problems(out, artifact_dir=hi, **kw)[0].message
    rd = tmp_path / "r"
    ar = D.record(
        rd,
        kind="accept_risk",
        decision="무시",
        evidence="e",
        approved_by="p",
        refs={"content_ids": [cid(a)], "actions": ["promote"]},
    )
    assert G.promotion_problems(out, artifact_dir=c, accept_risk=ar, **kw) == []
    assert (
        sorted(p.read_text() for p in (out / G.REGISTRY_DIR).glob("*.jsonl")) == before
    )  # 쓰기 없음(accept_risk_used 도)
    ok = D.record(
        rd,
        kind="approve",
        decision="승인",
        evidence="e",
        approved_by="p",
        refs={"content_id": cid(c)},
    )
    G.promote(
        out,
        artifact_dir=c,
        alias="approved",
        scope=None,
        outcome=None,
        gate_eval_ids=[],
        decision_id=ok.id,
        actor="decide",
        recipe_dir=rd,
        accept_risk=ar,
    )
    assert [r["event"] for r in G.read(out, "promotions")][-2:] == ["accept_risk_used", "promote"]
