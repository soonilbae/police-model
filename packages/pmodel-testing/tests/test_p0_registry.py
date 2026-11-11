# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""P0 spine 수용 시험 — 승격·철회·해석·색인·권리(docs/tools/spine.md §5.14 A09·A10·A12·A15·A17·A18).

decide 는 비대화형 `pmodel decide <항목 id> --choose <선택> --evidence <근거> --by <승인자>`(§5.11). test-engineer(S2-T).
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from pmodel_testing import smoke

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
R_ID = re.compile(r"R-[0-9a-f]{8}")


def _ok(r: smoke.Result, rc: int = 0) -> smoke.Result:
    assert r.rc == rc, str(r)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", str(r)
    return r


def items(root: Path) -> list[dict]:
    r = smoke.pmodel(root, "decide", "--json")
    assert r.doc is not None, str(r)
    return list((r.doc.get("result") or {}).get("items") or [])


def item(root: Path, prefix: str, needle: str | None = None) -> dict:
    hits = [
        i
        for i in items(root)
        if str(i.get("id", "")).startswith(prefix + "-")
        and (needle is None or needle in json.dumps(i, ensure_ascii=False))
    ]
    assert hits, f"decide 항목 {prefix}-…({needle}) 이 없다: {items(root)}"
    return hits[0]


def choose(root: Path, item_id: str, choice: str, *extra: str) -> smoke.Result:
    return smoke.pmodel(
        root,
        "decide",
        item_id,
        "--choose",
        choice,
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
        *extra,
        "--json",
    )


def promotes(root: Path, name: str, alias: str | None = None) -> list[dict]:
    return [
        e
        for e in smoke.ledger(root, "promotions")
        if e.get("event") == "promote"
        and e.get("name") == name
        and (alias is None or e.get("alias") == alias)
    ]


def cid_of(root: Path, tool: str, name: str) -> str:
    return smoke.manifest(smoke.only_artifact(root, tool, name))["content_id"]


def id12(cid: str) -> str:
    return cid.split(":")[-1][:12]


def revoke(root: Path, tool: str, name: str) -> None:
    """철회 요청(§5.11 decide 항목 revoke): `--revoke <도구>/<이름>/<id12> --reason` 에 선택 revoke·근거·승인자를 한 번에."""
    cid = cid_of(root, tool, name)
    r = smoke.pmodel(
        root,
        "decide",
        "--revoke",
        f"{tool}/{name}/{id12(cid)}",
        "--reason",
        "시험 철회",
        "--choose",
        "revoke",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
        "--json",
    )
    assert r.rc == 0, str(r)
    assert any(
        e.get("event") == "revoke" and e.get("content_id") == cid
        for e in smoke.ledger(root, "promotions")
    )


@pytest.fixture
def flowed(tmp_path) -> Path:
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    return root


# ── A15 자동 승격은 blocking 게이트가 있는 단계만 ───────────────────────────────


def test_a15_auto_promotion_rules(flowed):
    for r in ("easy", "main", "gate", "final"):
        assert len(promotes(flowed, f"items-{r}", "gate_passed")) == 1, r
        ev = promotes(flowed, f"items-{r}", "gate_passed")[0]
        assert ev["actor"] == "run" and ev["decision_id"] is None and ev["gate_eval_ids"]
    assert promotes(flowed, "results-easy") == [], "advisory 만 있는 evaluate 가 승격됨"
    it = item(flowed, "approve", cid_of(flowed, "stub-b", "results-easy"))
    assert it


def test_a15_blocking_fail_no_promotion_exit_1(tmp_path):
    root = smoke.make_repo(tmp_path)
    smoke.set_local(root, {"gates_tiny": {"items_min": 1000}})
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert r.rc == 1 and "gate_failed" in r.codes, str(r)
    assert promotes(root, "items-easy") == []
    assert item(root, "approve", cid_of(root, "stub-a", "items-easy"))


def test_a15_pending_tool_blocking_gate_not_counted(tmp_path):
    root = smoke.make_repo(tmp_path)
    gp = smoke.recipe_dir(root) / "gates.toml"
    with open(gp, "a", encoding="utf-8") as f:
        f.write(
            '\n[gates."evaluate.future"]\nstage = "evaluate"\nrole = "results"\nmeasure = "stub-b.accuracy"\nop = ">="\n'
            'threshold_ref = "gates_tiny.accuracy_advisory"\nblocking = true\nfrozen = false\nstatus = "pending_tool"\n'
            'basis = "시험"\nsummary = "아직 도구 계약 없음"\n'
        )
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    r = _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    print("A15(pending_tool blocking): evaluate 승격 =", promotes(root, "results-easy"))
    assert promotes(root, "results-easy") == [] and r.rc == 0


# ── A09 해석기 ───────────────────────────────────────────────────────────────


def test_a09_resolver_forms_and_rejections(flowed):
    from pmodel_core import manifest as M
    from pmodel_core import resolver as Rv

    out = flowed / "output"
    easy = cid_of(flowed, "stub-a", "items-easy")
    kw = {"consumer_is_sample": False, "accept_risk": None}
    assert Rv.resolve(out, "art://stub-a/items-easy@v1", **kw).content_id == easy
    assert Rv.resolve(out, "art://stub-a/items-easy@gate_passed", **kw).content_id == easy
    res = Rv.resolve(out, "art://stub-a/items-easy@gate_passed", **kw)
    assert Rv.art_param(res, out)["path"] == f"<output>/stub-a/items-easy/{id12(easy)}"
    assert Rv.resolve_field(out, "${art:art://stub-a/items-easy@v1,content_id}", **kw) == easy
    assert (
        Rv.resolve_field(out, "${art:art://stub-a/items-easy@v1,measures.stub-a.items}", **kw) == 12
    )
    # approved:paper — decide 승인 결정 + 범위 승격
    from pmodel_core import decisions as D
    from pmodel_core import registry as Rg

    d = D.record(
        smoke.recipe_dir(flowed),
        kind="approve",
        decision="논문용 승인",
        evidence="e",
        approved_by="t",
        refs={"content_id": easy},
    )
    Rg.promote(
        out,
        artifact_dir=smoke.only_artifact(flowed, "stub-a", "items-easy"),
        alias="approved",
        scope="paper",
        outcome=None,
        gate_eval_ids=[],
        decision_id=d.id,
        actor="decide",
        recipe_dir=smoke.recipe_dir(flowed),
    )
    assert Rv.resolve(out, "art://stub-a/items-easy@approved:paper", **kw).content_id == easy
    for bad in (
        "art://stub-a/items-easy@latest",
        "art://stub-a/items-easy@best",
        "art://stub-a/items_easy@v1",
    ):
        with pytest.raises(Rv.RefError) as ei:
            Rv.resolve(out, bad, **kw)
        assert ei.value.code == "ref_invalid", bad
    with pytest.raises(Rv.RefError):  # measures 의 null(전체 실행의 extrapolated_full)은 해석 실패
        Rv.resolve_field(
            out, "${art:art://stub-a/items-easy@v1,measures.stub-a.extrapolated_full}", **kw
        )
    body = M.read_resolved_config(
        smoke.only_artifact(flowed, "stub-b", "results-easy") / "resolved_config.yaml"
    )["body"]
    assert body["params"]["suite"]["content_id"] == easy


def _latest_version_cid(out: Path, tool: str, name: str) -> str:
    """음성 대조 대역: 「가장 최근」 해석(판 번호 장부의 마지막)."""
    from pmodel_core import manifest as M

    return M.read_versions(out / tool / name)[-1]["content_id"]


def test_a09_alias_is_ledger_not_latest(flowed):
    from pmodel_core import resolver as Rv

    out = flowed / "output"
    first = cid_of(flowed, "stub-a", "items-easy")
    smoke.set_local(
        flowed, {"stub": {"score": 0.11}, "gates_tiny": {"items_min": 1000}}
    )  # 새 판 + 게이트 FAIL → 승격 없음
    assert smoke.pmodel(flowed, "run", "make", "--run", "easy", "--json").rc == 1
    got = Rv.resolve(
        out, "art://stub-a/items-easy@gate_passed", consumer_is_sample=False, accept_risk=None
    ).content_id
    latest = _latest_version_cid(out, "stub-a", "items-easy")
    print("음성 대조 A09(가장 최근 대역):", id12(latest), "≠ 별칭", id12(got))
    assert got == first and latest != first


# ── A10 철회 상류 네 경로 ─────────────────────────────────────────────────────


def test_a10_four_paths_blocked_and_accept_risk_opens_report_only(flowed):
    for name in ("items-easy", "items-final"):
        revoke(flowed, "stub-a", name)
    r1 = smoke.pmodel(flowed, "run", "evaluate", "--json")  # ① 해석
    it = item(flowed, "approve", cid_of(flowed, "stub-b", "results-easy"))
    r2 = choose(flowed, it["id"], "approve")  # ② 승격
    r3 = smoke.pmodel(flowed, "run", "report", "--json")  # ③ report
    r4 = smoke.pmodel(flowed, "run", "serve", "--json")  # ④ serve
    for k, r in enumerate((r1, r2, r3, r4), 1):
        print(f"A10 경로 {k}: rc={r.rc} codes={r.codes} next={r.next}")
        assert r.rc == 1 and "upstream_revoked" in r.codes, (k, str(r))
        assert any(n.startswith("pmodel decide revoked-") for n in r.next), (k, r.next)
    assert promotes(flowed, "results-easy") == []
    # accept-risk(report) → ③만 열림
    final = cid_of(flowed, "stub-a", "items-final")
    rv = next(
        (
            i
            for i in items(flowed)
            if str(i.get("id", "")).startswith("revoked-")
            and i.get("stage") == "report"
            and final in json.dumps(i)
        ),
        None,
    )
    assert rv is not None, items(flowed)
    d = _ok(choose(flowed, rv["id"], "accept_risk"))
    nxt = [n for n in d.next if "--accept-risk" in n]
    assert nxt, d.next
    rid = R_ID.search(nxt[0]).group(0)
    from pmodel_core import decisions as D

    dec = D.get(smoke.recipe_dir(flowed), rid)
    assert dec.kind == "accept_risk"
    print("A10 accept_risk refs:", dec.refs)
    r3b = smoke.pmodel(flowed, "run", "report", "--accept-risk", rid, "--json")
    assert "upstream_revoked" not in r3b.codes, str(r3b)
    assert any(e.get("event") == "accept_risk_used" for e in smoke.ledger(flowed, "promotions"))
    for again in (
        smoke.pmodel(flowed, "run", "serve", "--accept-risk", rid, "--json"),
        smoke.pmodel(flowed, "run", "evaluate", "--accept-risk", rid, "--json"),
    ):
        assert again.rc == 1 and "upstream_revoked" in again.codes, str(again)


def _chain(tmp_path: Path) -> tuple[Path, list[str]]:
    """합성 계보 A → B → C(각각 parent 하나) — 철회는 A(조부모)에."""
    from pmodel_core import manifest as M

    out = tmp_path / "output"
    cids: list[str] = []
    for i, name in enumerate(("aa", "bb", "cc")):
        params = (
            {"i": i}
            if not cids
            else {
                "up": {
                    "ref": f"art://t/{('aa', 'bb')[i - 1]}@v1",
                    "content_id": cids[-1],
                    "path": "<output>/x",
                }
            }
        )
        body = {
            "tool": "t",
            "tool_version": "0.1.0",
            "role": "r",
            "command": "c",
            "contract_version": 1,
            "params": params,
            "params_hash_excludes": [],
            "parents_in_run": {},
        }
        parents = [] if not cids else [{"role": "up", "content_id": cids[-1]}]
        key = M.derivation_key(
            parents=parents,
            params_hash=M.params_hash(params),
            resolved_config_sha256=M.resolved_config_sha256(body=body),
            tool="t",
            tool_version="0.1.0",
            engine=None,
            engine_versions=None,
            contract_version=1,
            source_digest=None,
            image_digest=None,
            tokenizer_line=None,
            chat_line=None,
            seed=None,
        )
        w = M.ArtifactWriter(out, tool="t", name=name)
        (w.path / "x.txt").write_text(name, encoding="utf-8")
        M.write_resolved_config(w.path, body=body)
        d = w.commit(
            {
                "contract_version": 1,
                "resumed_from": None,
                "derivation_key": key,
                "name": name,
                "type": "smoke_items",
                "provenance_class": "derived",
                "parents": parents,
                "producer": {
                    "tool": "t",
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
                "rights": {},
                "measures": None,
            }
        )
        cids.append(M.read_manifest(d)["content_id"])
    return out, cids


def _direct_parent_guard(out: Path, cid: str) -> list[str]:
    """음성 대조 대역: 자신과 직계 parent 만 보는 guard."""
    from pmodel_core import manifest as M
    from pmodel_core import registry as Rg

    revs = Rg.revoked_ids(out)
    d = Rg.find_dir(out, cid)
    ids = [cid, *[p["content_id"] for p in M.read_manifest(d)["parents"]]]
    return [x for x in ids if x in revs]


def test_a10_grandparent_revoke_blocks_all_paths(tmp_path):
    from pmodel_core import registry as Rg

    out, (a, _b, c) = _chain(tmp_path)
    Rg.revoke(out, content_id=a, decision_id="R-00000001", reason="시험", actor="decide")
    for action in ("resolve", "promote", "report", "serve"):
        probs = Rg.guard(out, [c], action=action, accept_risk=None)
        assert [p.code for p in probs] == ["upstream_revoked"], (action, probs)
    print("음성 대조 A10(직계만 보는 guard):", _direct_parent_guard(out, c))
    assert _direct_parent_guard(out, c) == []


def test_a10_missing_ancestor_is_not_clean(tmp_path):
    from pmodel_core import registry as Rg

    out, (a, _b, c) = _chain(tmp_path)
    shutil.rmtree(Rg.find_dir(out, a))
    probs = Rg.guard(out, [c], action="resolve", accept_risk=None)
    assert [p.code for p in probs] == ["lineage_unverified"], (
        probs
    )  # 못 찾은 조상 = 「철회 없음」 아님(§5.5, 끝 코드 1)


# ── A12 easy·main 조회 횟수 ───────────────────────────────────────────────────


def _easy_queries(root: Path) -> int:
    return sum(
        1
        for e in smoke.ledger(root, "access")
        if e.get("event") == "query" and e.get("tier") == "easy"
    )


def test_a12_query_count(flowed):
    assert _easy_queries(flowed) == 1
    _ok(smoke.pmodel(flowed, "run", "evaluate", "--json"))  # 재사용 — 세지 않음
    assert _easy_queries(flowed) == 1, "재사용 실행을 조회로 셈"
    smoke.set_local(
        flowed, {"stub": {"score": 0.61}}
    )  # 설정만 바꿔 문항 새 판 → evaluate 새 run_key
    _ok(smoke.pmodel(flowed, "run", "make", "--run", "easy", "--json"))
    _ok(smoke.pmodel(flowed, "run", "evaluate", "--json"))
    assert _easy_queries(flowed) == 2
    s = _ok(smoke.pmodel(flowed, "show", "access", "--json"))
    print("A12 show access:", json.dumps(s.doc["result"], ensure_ascii=False)[:400])
    assert "2" in json.dumps(s.doc["result"]) and "easy" in json.dumps(s.doc["result"])


# ── A17 registry.db 재생성 ───────────────────────────────────────────────────


def test_a17_index_rebuild_same_digest_and_other_root(flowed, tmp_path):
    from pmodel_core import index as I

    revoke(flowed, "stub-a", "items-main")
    r1 = _ok(smoke.pmodel(flowed, "index", "--json"))
    d1 = r1.doc["result"]["digest"]
    db = flowed / "output/_registry/registry.db"
    db.unlink()
    d2 = _ok(smoke.pmodel(flowed, "index", "--json")).doc["result"]["digest"]
    assert d1 == d2
    assert _ok(smoke.pmodel(flowed, "index", "--check", "--json")).rc == 0
    other = tmp_path / "옮긴 곳"
    shutil.copytree(flowed / "output", other / "output")
    shutil.copytree(smoke.recipe_dir(flowed), other / "recipe")
    (other / "output/_registry/registry.db").unlink()
    assert I.digest(I.build(other / "output", other / "recipe")) == d1
    # 음성 대조: 만든 시각을 meta 에 넣는 대역
    import sqlite3

    con = sqlite3.connect(other / "output/_registry/registry.db")
    con.execute("INSERT INTO meta(key, value) VALUES ('created', '2026-10-22T00:00:00Z')")
    con.commit()
    con.close()
    bad = I.digest(other / "output/_registry/registry.db")
    print("음성 대조 A17(meta 에 시각):", bad[:20], "≠", d1[:20])
    assert bad != d1
    chk = smoke.pmodel(flowed, "index", "--check", "--json")
    assert chk.rc == 0


# ── A18 권리 ────────────────────────────────────────────────────────────────


def test_a18_rights_escalation_refused(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    _ok(
        smoke.pmodel(
            root, "run", "evaluate", "--json", extra_env={"PMODEL_STUB_BREAK": "rights_escalate"}
        )
    )
    it = item(root, "approve", cid_of(root, "stub-b", "results-easy"))
    r = choose(root, it["id"], "approve")
    print(
        "A18 권리 상승 승인:",
        r.rc,
        r.codes,
        [p["message"][:80] for p in (r.doc or {}).get("problems", [])],
    )
    assert r.rc == 1 and "promotion_refused" in r.codes, str(r)
    assert "도구 결함" in r.stdout
    assert promotes(root, "results-easy") == []


def test_a18_deploy_blocks_poc_only_source(tmp_path):
    root = smoke.make_repo(tmp_path)
    smoke.set_local(root, {"project": {"purpose": "deploy"}})
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert r.rc == 2 and "rights_purpose_blocked" in r.codes, str(r)
    assert smoke.trace_count(root) == 0


def _pair(tmp_path: Path, parent_rights: dict, child_rights: dict) -> tuple[Path, Path]:
    """합성 parent(권리 parent_rights) → child(권리 child_rights, parent 역할 ids)."""
    from pmodel_core import manifest as M

    out = tmp_path / "output"
    dirs, cid = [], None
    for name, rts in (("pp", parent_rights), ("ch", child_rights)):
        params = (
            {"n": name}
            if cid is None
            else {"ids": {"ref": "art://t/pp@v1", "content_id": cid, "path": "<output>/t/pp"}}
        )
        body = {
            "tool": "t",
            "tool_version": "0.1.0",
            "role": "r",
            "command": "c",
            "contract_version": 1,
            "params": params,
            "params_hash_excludes": [],
            "parents_in_run": {},
        }
        parents = [] if cid is None else [{"role": "ids", "content_id": cid}]
        w = M.ArtifactWriter(out, tool="t", name=name)
        (w.path / "x.txt").write_text(name, encoding="utf-8")
        M.write_resolved_config(w.path, body=body)
        key = M.derivation_key(
            parents=parents,
            params_hash=M.params_hash(params),
            resolved_config_sha256=M.resolved_config_sha256(body=body),
            tool="t",
            tool_version="0.1.0",
            engine=None,
            engine_versions=None,
            contract_version=1,
            source_digest=None,
            image_digest=None,
            tokenizer_line=None,
            chat_line=None,
            seed=None,
        )
        d = w.commit(
            {
                "contract_version": 1,
                "resumed_from": None,
                "derivation_key": key,
                "name": name,
                "type": "smoke_items",
                "provenance_class": "derived",
                "parents": parents,
                "producer": {
                    "tool": "t",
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
                "rights": rts,
                "measures": None,
            }
        )
        cid = M.read_manifest(d)["content_id"]
        dirs.append(d)
    return dirs[0], dirs[1]


def test_a18_promote_control_parent_not_in_ceiling(tmp_path):
    """승격 경로(registry.promote)도 제어 parent(carries_rights = false)를 상한에 넣지 않는다 — 넣으면 train 이 deny 가 됨."""
    from pmodel_core import decisions as D
    from pmodel_core import manifest as M
    from pmodel_core import registry as Rg

    rd = tmp_path / "recipe"
    _pp, ch = _pair(tmp_path, {}, {"train": "allow", "store": "allow"})
    cid = M.read_manifest(ch)["content_id"]
    d = D.record(
        rd, kind="approve", decision="승인", evidence="e", approved_by="t", refs={"content_id": cid}
    )
    kw = {
        "artifact_dir": ch,
        "alias": "approved",
        "scope": None,
        "outcome": None,
        "gate_eval_ids": [],
        "decision_id": d.id,
        "actor": "decide",
        "recipe_dir": rd,
    }
    with pytest.raises(Rg.PromotionRefused):  # 권리를 나르는 parent 면 상승 — 거부
        Rg.promote(tmp_path / "output", carries_rights={"ids": True}, **kw)
    assert Rg.promote(tmp_path / "output", carries_rights={"ids": False}, **kw).startswith("ev:")


def test_registry_broken_line_stops(tmp_path):
    """§5.5 「깨진 줄은 건너뛰지 않고 멈춤」 — RegistryError, 문제 코드 registry_invalid."""
    from pmodel_core import registry as Rg

    p = tmp_path / "_registry" / "promotions.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text('{"event": "promote"}\n{깨진 줄\n', encoding="utf-8")
    with pytest.raises(Rg.RegistryError) as ei:
        Rg.read(tmp_path, "promotions")
    assert ei.value.code == "registry_invalid"


def test_a10_accept_risk_opens_only_named_path_and_stage(tmp_path):
    """guard 단위: accept_risk 결정(actions = [report], stage report)은 그 경로·그 단계만 연다(runner 앞단 거르기와 따로 확인)."""
    from pmodel_core import decisions as D
    from pmodel_core import registry as Rg

    out, (a, _b, c) = _chain(tmp_path)
    Rg.revoke(out, content_id=a, decision_id="R-00000001", reason="시험", actor="decide")
    d = D.record(
        tmp_path / "recipe",
        kind="accept_risk",
        decision="철회 상류 무시",
        evidence="e",
        approved_by="t",
        refs={"content_ids": [a], "actions": ["report"], "stage": "report"},
    )
    assert Rg.guard(out, [c], action="report", accept_risk=d, stage="report") == []
    used = [e for e in Rg.read(out, "promotions") if e.get("event") == "accept_risk_used"]
    assert len(used) == 1 and used[0]["decision_id"] == d.id
    for action, stage in (
        ("serve", "report"),
        ("resolve", "report"),
        ("promote", "report"),
        ("report", "serve"),
    ):
        probs = Rg.guard(out, [c], action=action, accept_risk=d, stage=stage)
        assert [p.code for p in probs] == ["upstream_revoked"], (action, stage, probs)
