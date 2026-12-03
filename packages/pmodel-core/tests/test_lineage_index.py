# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N802 — 시험 이름이 한글
"""SP-lineage — 계보 색인(프로세스 수명 메모)이 옛 glob 판과 같은 답을 내고, 낡은 색인으로 「찾지 못함」을 내지 않음.

기준 = 옛 `find_dir`(매 호출 glob) 를 그대로 옮긴 `_ref_find` — 모든 장면에서 새 판과 같아야 한다.
"""

from __future__ import annotations

import contextlib
import json
import shutil
from pathlib import Path

import pytest
from pmodel_core import decisions as D
from pmodel_core import manifest as M
from pmodel_core import registry as G
from test_registry_impl import art, cid


def _ref_find(out: Path, c: str) -> Path | None:
    """옛 구현(glob 판) — 비교 기준."""
    k = c[len(M.CONTENT_ID_PREFIX):][: M.ID_DIR_LEN]
    for m in sorted(
        (*Path(out).glob(f"[!_]*/[!_]*/{k}/{M.MANIFEST_NAME}"),
         *(Path(out) / G.RETIRED_DIR).glob(f"[!_]*/[!_]*/{k}/{M.MANIFEST_NAME}")),
        key=lambda x: (G.RETIRED_DIR in x.parts, x),
    ):
        with contextlib.suppress(M.ManifestError):
            if (M.read_manifest(m.parent) or {}).get("content_id") == c:
                return m.parent
    return None


def _ref_ancestors(out: Path, content_id: str) -> list:
    """옛 revoked_ancestors(옛 find_dir·manifest 읽기 그대로)."""
    revs, res, seen, queue = G.revoked_ids(out), [], {content_id}, [(content_id, 0)]
    while queue:
        c, depth = queue.pop(0)
        if (r := revs.get(c)) is not None:
            res.append(G.Revoked(c, depth, r.get("reason") or "", r["event_id"], r.get("decision_id")))
        d = _ref_find(out, c)
        if d is None:
            res.append(G.Revoked(c, depth, "계보를 확인하지 못함 — manifest 를 찾지 못함(철회 여부 모름)", unverified=True))
            continue
        new = [p["content_id"] for p in M.read_manifest(d).get("parents") or [] if p["content_id"] not in seen]
        seen.update(new)
        queue += [(x, depth + 1) for x in new]
    return sorted(res, key=lambda r: (r.depth, r.content_id, r.unverified))


@pytest.fixture(autouse=True)
def _fresh():
    G.forget_index()
    yield
    G.forget_index()


@pytest.fixture
def chain(tmp_path):
    out = tmp_path / "out"
    a = art(out, "ta", "items", "a")
    b = art(out, "tb", "mid", "b", parents=[{"role": "src", "content_id": cid(a)}])
    c = art(out, "tc", "top", "c", parents=[{"role": "src", "content_id": cid(b)}])
    return out, a, b, c


def _same(out, *cids):
    for c in cids:
        assert G.find_dir(out, c) == _ref_find(out, c), c
        assert G.revoked_ancestors(out, c) == _ref_ancestors(out, c), c


def test_색인이_옛_glob_판과_같은_답(chain):
    out, a, b, c = chain
    _same(out, cid(a), cid(b), cid(c))
    assert G.find_dir(out, cid(c)) == c
    G.revoke(out, content_id=cid(a), decision_id="R-aaaaaaaa", reason="나쁨", actor="t")
    _same(out, cid(a), cid(b), cid(c))
    assert [r.depth for r in G.revoked_ancestors(out, cid(c))] == [2]


@pytest.mark.parametrize("recheck", [1.0, 0.0])
def test_같은_뿌리는_한_번만_걷는다(chain, monkeypatch, recheck):
    out, a, b, c = chain
    monkeypatch.setattr(G, "_RECHECK_S", recheck)      # 0 = 맞는 쪽도 매번 디렉터리 상태를 잼 — 달라진 게 없으면 다시 걷지 않아야 함
    n = []
    real = G._scan
    monkeypatch.setattr(G, "_scan", lambda o: n.append(1) or real(o))
    for _ in range(5):
        G.revoked_ancestors(out, cid(c))
        G.find_dir(out, cid(a))
    assert len(n) == 1       # 색인 적중 — 매 호출 훑지 않음(옛 판은 호출마다 glob)


def test_걸음_메모_뒤에_조상이_사라지면_재기에서_알아본다(chain, monkeypatch):
    out, a, b, c = chain
    monkeypatch.setattr(G, "_RECHECK_S", 0.0)
    assert G.revoked_ancestors(out, cid(c)) == []       # 걸음 메모가 생김
    shutil.rmtree(a)
    got = G.revoked_ancestors(out, cid(c))
    assert [(r.depth, r.unverified) for r in got] == [(2, True)]
    assert got == _ref_ancestors(out, cid(c))


def test_없는_조상은_다시_걸어보고도_없을_때만_unverified(chain):
    out, a, b, c = chain
    ghost = "merkle:sha256:" + "ab" * 32
    assert G.find_dir(out, ghost) is None
    rs = G.revoked_ancestors(out, ghost)
    assert [(r.content_id, r.unverified) for r in rs] == [(ghost, True)]
    _same(out, ghost)


def test_같은_프로세스에서_새_산출_뒤_조회는_찾는다(chain):
    out, a, b, c = chain
    G.revoked_ancestors(out, cid(c))        # 색인을 만듦
    d = art(out, "td", "newer", "d", parents=[{"role": "src", "content_id": cid(c)}])
    assert G.find_dir(out, cid(d)) == d      # 낡은 색인으로 못 찾음을 내지 않음
    assert [r.unverified for r in G.revoked_ancestors(out, cid(d))] == []
    new_tool = art(out, "te", "x", "e")      # 새 도구 디렉터리도
    assert G.find_dir(out, cid(new_tool)) == new_tool


def test_조상이_나중에_생기면_unverified_가_풀린다(tmp_path):
    out = tmp_path / "out"
    base = art(out, "ta", "items", "a")
    parent = {"role": "src", "content_id": cid(base)}
    shutil.rmtree(base)                          # 조상이 아직 없는 곳에서 자식을 먼저 본다
    child = art(out, "tb", "mid", "b", parents=[parent])
    assert [r.unverified for r in G.revoked_ancestors(out, cid(child))] == [True]
    art(out, "ta", "items", "a")                 # 같은 내용 → 같은 자리
    assert G.revoked_ancestors(out, cid(child)) == []
    _same(out, cid(child))


def test_사라진_산출물은_낡은_경로를_돌려주지_않는다(chain):
    out, a, b, c = chain
    ca = cid(a)
    assert G.find_dir(out, ca) == a
    shutil.rmtree(a)
    assert G.find_dir(out, ca) is None
    assert G.find_dir(out, ca) == _ref_find(out, ca)
    assert [r.depth for r in G.revoked_ancestors(out, cid(c)) if r.unverified] == [2]


def test_retired_는_일반_자리_뒤_그리고_일반_자리가_새로_생기면_그쪽(chain):
    out, a, b, c = chain
    k = M.ID_DIR_LEN
    dest = out / G.RETIRED_DIR / "ta" / "items" / a.name
    dest.parent.mkdir(parents=True)
    shutil.move(str(a), str(dest))               # 은퇴(사람이 mv)
    assert len(a.name) == k
    assert G.find_dir(out, cid(dest)) == dest == _ref_find(out, cid(dest))
    again = art(out, "ta", "items", "a")         # 같은 내용을 다시 만듦 → 일반 자리
    assert again == a
    assert G.find_dir(out, cid(a)) == a          # 색인엔 retired 뿐이었다 — 일반 자리 우선(옛 판과 같음)
    assert G.find_dir(out, cid(a)) == _ref_find(out, cid(a))


def test_옮겨진_일반_자리는_색인_뒤에도_retired_를_찾는다(chain):
    out, a, b, c = chain
    ca = cid(a)
    assert G.find_dir(out, ca) == a          # 색인에는 일반 자리
    dest = out / G.RETIRED_DIR / "ta" / "items" / a.name
    dest.parent.mkdir(parents=True)
    shutil.move(str(a), str(dest))
    assert G.find_dir(out, ca) == dest == _ref_find(out, ca)


def test_id12_충돌은_content_id_로_가른다(chain):
    out, a, b, c = chain
    fake = "merkle:sha256:" + cid(a)[len(M.CONTENT_ID_PREFIX):][: M.ID_DIR_LEN] + "0" * 52
    assert fake != cid(a)
    twin = out / "tz" / "other" / a.name         # 같은 id12 자리에 다른 content_id
    twin.mkdir(parents=True)
    (twin / M.MANIFEST_NAME).write_text(json.dumps({"content_id": fake, "parents": []}), encoding="utf-8")
    assert G.find_dir(out, fake) == twin == _ref_find(out, fake)
    assert G.find_dir(out, cid(a)) == a == _ref_find(out, cid(a))
    # 색인을 만든 뒤에 충돌 상대가 생겨도 (정렬상 뒤) 같은 답
    twin2 = out / "tzz" / "other" / a.name
    twin2.mkdir(parents=True)
    (twin2 / M.MANIFEST_NAME).write_text(json.dumps({"content_id": fake, "parents": []}), encoding="utf-8")
    _same(out, fake, cid(a), cid(c))


def test_깨진_manifest_후보는_건너뛴다(chain):
    out, a, b, c = chain
    fake = "merkle:sha256:" + cid(a)[len(M.CONTENT_ID_PREFIX):][: M.ID_DIR_LEN] + "1" * 52
    bad = out / "t0" / "broken" / a.name
    bad.mkdir(parents=True)
    (bad / M.MANIFEST_NAME).write_text("{ 깨짐", encoding="utf-8")
    assert G.find_dir(out, cid(a)) == a == _ref_find(out, cid(a))
    assert G.find_dir(out, fake) is None
    _same(out, cid(c))


def test_manifest_요약은_파일_상태로_검증되고_걸음_메모는_forget_으로_버려진다(chain):
    out, a, b, c = chain
    G.revoke(out, content_id=cid(a), decision_id="R-aaaaaaaa", reason="나쁨", actor="t")
    assert [r.depth for r in G.revoked_ancestors(out, cid(c))] == [2]
    p = b / M.MANIFEST_NAME
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["parents"] = []                           # 손으로 고침(manifest 는 불변이 계약 — 크기가 달라짐)
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert G._find(out, cid(b))[1][1] == []       # 요약은 파일 상태(크기·mtime)가 달라져 다시 읽음
    G.forget_index()                              # 계보 걸음 메모는 불변을 믿으므로 버려야 바뀜
    assert G.revoked_ancestors(out, cid(c)) == []
    assert G.revoked_ancestors(out, cid(c)) == _ref_ancestors(out, cid(c))


def test_철회_장부가_바뀌면_답이_바뀐다(chain):
    out, a, b, c = chain
    assert G.revoked_ancestors(out, cid(c)) == []
    G.revoke(out, content_id=cid(b), decision_id="R-bbbbbbbb", reason="b 나쁨", actor="t")
    assert [(r.depth, r.content_id) for r in G.revoked_ancestors(out, cid(c))] == [(1, cid(b))]
    G.revoke(out, content_id=cid(a), decision_id="R-aaaaaaaa", reason="a 나쁨", actor="t")
    assert [r.depth for r in G.revoked_ancestors(out, cid(c))] == [1, 2]
    _same(out, cid(c))


def test_forget_index_는_색인을_버린다(chain, monkeypatch):
    out, a, b, c = chain
    G.find_dir(out, cid(a))
    assert G._INDEX
    G.forget_index(out)
    assert not G._INDEX
    G.find_dir(out, cid(a))
    G.forget_index()
    assert not G._INDEX and not G._SUMMARY


def test_guard_와_권리_상한_경로가_색인을_쓴다(chain):
    out, a, b, c = chain
    G.revoke(out, content_id=cid(a), decision_id="R-aaaaaaaa", reason="나쁨", actor="t")
    probs = G.guard(out, [cid(c)], action="resolve", accept_risk=None)
    assert [p.code for p in probs] == ["upstream_revoked"]
    m = M.read_manifest(c)
    carry, missing = G._parent_rights(out, m, None)
    assert missing == [] and len(carry) == 1
    shutil.rmtree(b)
    carry, missing = G._parent_rights(out, m, None)
    assert carry == [] and len(missing) == 1


# ── 장부 메모(사건 장부 · 별칭 · 결정 장부) ───────────────────────────────────


def _promote_event(tool, name, content_id, alias, decision_id):
    return {"event": "promote", "tool": tool, "name": name, "content_id": content_id, "alias": alias, "scope": None,
            "outcome": None, "gate_eval_ids": [], "decision_id": decision_id, "actor": "decide"}


def test_장부_읽기는_파일이_같으면_다시_파싱하지_않고_덧붙이면_바로_본다(chain, monkeypatch):
    out, a, b, c = chain
    G.append(out, "promotions", {"event": "note"})
    n = []
    real = G._parse
    monkeypatch.setattr(G, "_parse", lambda p: n.append(1) or real(p))
    first = G.read(out, "promotions")
    for _ in range(4):
        assert G.read(out, "promotions") == first
    assert len(n) == 1
    G.append(out, "promotions", {"event": "note", "n": 2})      # 덧붙임 = 파일 상태가 달라짐
    assert len(G.read(out, "promotions")) == len(first) + 1


def test_장부를_손으로_고치면_메모가_있어도_멈춘다(chain):
    out, a, b, c = chain
    G.append(out, "promotions", {"event": "note"})
    assert G.read(out, "promotions")
    p = out / G.REGISTRY_DIR / "promotions.jsonl"
    p.write_text(p.read_text(encoding="utf-8").replace('"note"', '"nope-nope"'), encoding="utf-8")   # event_id 가 내용과 달라짐
    with pytest.raises(G.RegistryError, match="깨진 줄"):
        G.read(out, "promotions")
    with pytest.raises(G.RegistryError):
        G.revoked_ids(out)


def test_별칭_표는_승격이_더해지면_바뀐다(chain):
    out, a, b, c = chain
    assert G.alias_target(out, "ta", "items", "approved") is None and G.aliases(out) == []
    G.append(out, "promotions", _promote_event("ta", "items", cid(a), "approved", "R-aaaaaaaa"))
    assert G.alias_target(out, "ta", "items", "approved") == cid(a)
    assert [x["content_id"] for x in G.aliases(out)] == [cid(a)]
    G.append(out, "promotions", _promote_event("ta", "items", cid(b), "approved", "R-bbbbbbbb"))
    assert G.alias_target(out, "ta", "items", "approved") == cid(b)      # 마지막 promote 사건
    assert G.alias_target(out, "ta", "items", "gate_passed") is None


def test_결정_장부_로드는_같은_파일이면_다시_검사하지_않고_바뀌면_바로_본다(tmp_path, monkeypatch):
    kw = {"kind": "approve", "decision": "승인", "evidence": "근거", "approved_by": "운영자"}
    d1 = D.record(tmp_path, refs={"content_id": "merkle:sha256:" + "a" * 64}, **kw)
    n = []
    real = D._problems
    monkeypatch.setattr(D, "_problems", lambda p, r: n.append(1) or real(p, r))
    for _ in range(4):
        assert D.load(tmp_path) == [d1]
    assert len(n) == 1                                    # 메모 적중
    d2 = D.record(tmp_path, refs={"content_id": "merkle:sha256:" + "b" * 64}, **kw)
    assert D.load(tmp_path) == [d1, d2]                   # 덧붙임은 바로 보임
    p = tmp_path / D.LEDGER
    p.write_text(p.read_text(encoding="utf-8").replace('"승인"', '"고침고침고침"', 1), encoding="utf-8")   # 손으로 고침(크기가 달라짐) → id 불일치
    with pytest.raises(D.DecisionError):
        D.load(tmp_path)
    with pytest.raises(D.DecisionError):                  # 틀린 장부는 메모하지 않아 매번 멈춘다
        D.load(tmp_path)
