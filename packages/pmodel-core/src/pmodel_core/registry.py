# SPDX-License-Identifier: Apache-2.0
"""사건 장부 `_registry/{promotions,gate_evals,access}.jsonl`·승격·별칭·철회·네 경로 차단(spine.md §5.5). 덧붙이기만(flock+fsync),
깨진 줄은 멈춤, 사건 id 는 내용 파생. 별칭 = 마지막 promote 사건(「가장 최근 산출물」 아님). 못 찾은 조상은 「철회 없음」이 아님."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import config, rights
from . import decisions as dec
from . import manifest as mf
from .errors import ArtifactError, Problem, ProblemsMixin, UserError
from .retire import RETIRED_DIR
from .spec import kn, nm

REGISTRY_DIR = "_registry"
LEDGERS = ("promotions", "gate_evals", "access")
ALIASES = ("approved", "gate_passed")
ALIASES_FILE = "_aliases.json"
PASS = "PASS"
_SCOPE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_VERB = {"resolve": "입력으로 해석", "promote": "승격", "report": "report 단계 입력", "serve": "serve 단계 입력"}


class RegistryError(ProblemsMixin, ArtifactError):
    """사건 장부가 깨졌거나 기록할 수 없다(끝 코드 2)."""


class PromotionRefused(ProblemsMixin, UserError):  # noqa: N818 — 계약 이름(spine.md §5.1)
    """승격 거부(끝 코드 1 — `pmodel decide` 로)."""


@dataclass(frozen=True)
class Revoked:
    content_id: str              # 철회된 조상(또는 계보를 확인하지 못한 조상)
    depth: int                   # 0 = 질의한 산출물 자신
    reason: str
    event_id: str | None = None
    decision_id: str | None = None
    unverified: bool = False     # True = manifest 를 찾지 못해 철회 여부를 확인하지 못함


def _path(output_dir: Path, ledger: str) -> Path:
    if ledger not in LEDGERS:
        raise ValueError(f"모르는 장부 {ledger!r} (장부: {', '.join(LEDGERS)})")
    return Path(output_dir) / REGISTRY_DIR / f"{ledger}.jsonl"


def event_id(rec: Mapping[str, Any]) -> str:
    return "ev:" + hashlib.sha256(mf.canonical_json({k: v for k, v in rec.items() if k != "event_id"})).hexdigest()[:16]


def _parse(p: Path) -> list[dict]:
    rows = []
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        try:
            r = json.loads(line) if line.strip() else None
            ok = r is None or (isinstance(r, dict) and isinstance(r.get("event"), str) and r.get("event_id") == event_id(r))
        except ValueError:
            ok = False
        if not ok:
            raise RegistryError(Problem("registry_invalid", "깨진 줄이거나 event_id 가 내용과 다름(손으로 고친 줄)", f"{p}:{i}",
                                        "같은 명령"))
        rows += [r] if r is not None else []
    return rows


_LEDGER: dict[Path, tuple[tuple[int, int, int] | None, list[dict]]] = {}      # 장부 경로 → (파일 상태, 파싱한 줄) — 프로세스 수명 메모(SP-lineage)
_DERIVED: dict[tuple[Path, str], tuple[tuple[int, int, int] | None, Any]] = {}    # (장부 경로, 이름) → (파일 상태, 장부에서 파생한 값)


def _ledger(output_dir: Path, ledger: str) -> tuple[Path, tuple[int, int, int] | None, list[dict]]:
    """(경로, 파일 상태, 줄 전체). 파일 상태(inode·크기·mtime)가 같으면 다시 파싱하지 않음(줄마다 event_id 해시 — 장부 600줄에 호출 수만 번이던
    비용). 상태를 먼저 재고 읽으므로 메모는 그 상태보다 낡지 않다. 깨진 줄이면 메모하지 않고 멈춤."""
    p = _path(output_dir, ledger)
    try:
        st = os.stat(p)
    except OSError:
        return p, None, []
    sig = (st.st_ino, st.st_size, st.st_mtime_ns)
    if (hit := _LEDGER.get(p)) is not None and hit[0] == sig:
        return p, sig, hit[1]
    rows = _parse(p) if p.is_file() else []
    _LEDGER[p] = (sig, rows)
    return p, sig, rows


def read(output_dir: Path, ledger: str) -> list[dict]:
    """장부 전체(줄 dict 는 읽기 전용으로 쓴다)."""
    return list(_ledger(output_dir, ledger)[2])


def _derived(output_dir: Path, ledger: str, name: str, fn: Any) -> Any:
    """장부에서 파생한 값을 장부 상태가 같은 동안 메모. 돌려주는 값은 읽기 전용."""
    p, sig, rows = _ledger(output_dir, ledger)
    if (hit := _DERIVED.get((p, name))) is not None and hit[0] == sig:
        return hit[1]
    _DERIVED[(p, name)] = (sig, v := fn(rows))
    return v


def append(output_dir: Path, ledger: str, record: Mapping[str, Any]) -> str:
    """사건 한 줄(ts 가 없으면 지금). 잠금 아래 장부 전체를 다시 읽어 깨진 줄·같은 사건이 없을 때만 쓴다."""
    rec = dict(record)
    if "event_id" in rec or not isinstance(rec.get("event"), str):
        raise ValueError(f"사건은 event 를 갖고 event_id 를 갖지 않음: {rec!r}")
    rec.setdefault("ts", datetime.now(UTC).isoformat(timespec="microseconds"))
    rec["event_id"] = eid = event_id(rec)
    p = _path(output_dir, ledger)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        if any(r["event_id"] == eid for r in _parse(p)):
            raise RegistryError(Problem("registry_invalid", f"같은 사건이 이미 있음: {eid}", str(p), "같은 명령"))
        fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return eid


def _id12(cid: str) -> str:
    return cid[len(mf.CONTENT_ID_PREFIX):][:mf.ID_DIR_LEN]


# ── 프로세스 수명 색인(읽기만 — SP-lineage) ──────────────────────────────────
# 조상 계보를 걸을 때마다 output 전체를 glob 하면 한 번에 수십 분이 걸렸다(find_dir 4만 번 × 전체 훑기). 뿌리마다 한 번 걷은 색인
# {id12 → manifest 경로(일반 먼저·경로순, `_retired/` 뒤)} · manifest 요약(content_id·parents·rights)·계보 걸음을 메모리에만 둔다.
# 낡은 색인으로 「찾지 못함(unverified)」을 내지 않는다: 못 찾음·사라진 후보·`_retired/` 에서만 찾음은 디렉터리 상태(이름·mtime·하위 개수)가
# 달라졌는지 다시 재고 달라졌으면 다시 걷는다. 맞는 쪽도 1초에 한 번 같은 재기를 한다. 다른 프로세스가 쓴 것은 이 재기로 알아본다.
_INDEX_LOCK = threading.RLock()
_RECHECK_S = 1.0


class _Idx:
    """한 output 뿌리의 색인. 다시 걸으면 새 객체가 되어 `walks`(계보 걸음 메모)도 함께 버려진다."""
    __slots__ = ("at", "ids", "sig", "walks")

    def __init__(self, ids: dict[str, list[Path]], sig: tuple, at: float) -> None:
        self.ids, self.sig, self.at, self.walks = ids, sig, at, {}


_INDEX: dict[str, _Idx] = {}
_SUMMARY: dict[Path, tuple[tuple[int, int, int], tuple[Any, Any, Any]]] = {}


def forget_index(output_dir: Path | None = None) -> None:
    """색인·manifest 요약·장부 메모를 버린다(산출물을 새로 쓴 프로세스가 부름 — 다른 프로세스에는 영향 없음). None = 전부."""
    with _INDEX_LOCK:
        for k in [k for k in _INDEX if output_dir is None or k == str(Path(output_dir))]:
            del _INDEX[k]
        if output_dir is None:
            _SUMMARY.clear()
            _LEDGER.clear()


def _subdirs(p: Path, hidden: bool = False) -> list[Path]:
    try:
        with os.scandir(p) as it:
            return [p / e.name for e in it if (hidden or not e.name.startswith("_")) and e.is_dir()]
    except OSError:
        return []


def _scan(out: Path) -> dict[str, list[Path]]:
    """`glob("[!_]*/[!_]*/<id>/manifest.json")` 를 일반 뿌리와 `_retired/` 에서 한 번에 — 같은 후보, 같은 정렬."""
    idx: dict[str, list[Path]] = {}
    for root in (out, out / RETIRED_DIR):
        for tool in _subdirs(root):
            for name in _subdirs(tool):
                for child in _subdirs(name, hidden=True):
                    if (m := child / mf.MANIFEST_NAME).is_file():
                        idx.setdefault(child.name, []).append(m)
    return {k: sorted(v, key=lambda x: (RETIRED_DIR in x.parts, x)) for k, v in idx.items()}


def _dir_sig(out: Path) -> tuple:
    """뿌리·도구·이름 디렉터리의 (경로, mtime, 하위 디렉터리 수) — 산출물 디렉터리가 생기거나 사라지면 달라진다(`<id>` 안은 보지 않음)."""
    rows = []
    for root in (out, out / RETIRED_DIR):
        for d in (root, *(n for t in _subdirs(root) for n in (t, *_subdirs(t)))):
            try:
                st = os.stat(d)
                rows.append((str(d), st.st_mtime_ns, st.st_nlink))
            except OSError:
                rows.append((str(d), 0, 0))
    return tuple(rows)


def _index(out: Path, *, check: bool = False) -> _Idx:
    """색인. check = 지금 디렉터리 상태를 다시 재서 달라졌으면 다시 걷는다(아니면 1초에 한 번만 잼)."""
    with _INDEX_LOCK:
        ix, now = _INDEX.get(k := str(out)), time.monotonic()
        if ix is None or check or now - ix.at > _RECHECK_S:
            sig = _dir_sig(out)             # 걷기 전에 잰다 — 걷는 동안의 변화는 다음 재기가 알아본다
            if ix is None or sig != ix.sig:
                ix = _INDEX[k] = _Idx(_scan(out), sig, now)
            ix.at = now
        return ix


def _summary(m: Path) -> tuple[Any, Any, Any]:
    """manifest 의 (content_id, parents, rights). 파일 상태(inode·크기·mtime)가 같으면 메모. 못 읽으면 `mf.ManifestError`·`OSError`."""
    st = os.stat(m)
    sig = (st.st_ino, st.st_size, st.st_mtime_ns)
    if (hit := _SUMMARY.get(m)) is not None and hit[0] == sig:
        return hit[1]
    doc = mf.read_manifest(m.parent) or {}
    _SUMMARY[m] = (sig, row := (doc.get("content_id"), doc.get("parents"), doc.get("rights")))
    return row


def _find(output_dir: Path, cid: str) -> tuple[Path, tuple[Any, Any, Any]] | None:
    """(manifest 가 있는 디렉터리, manifest 요약). 색인에서 일반 자리의 후보 하나가 바로 맞을 때만 그대로 믿고, 그 밖에는 상태를 다시 재서 정한다."""
    out, k12 = Path(output_dir), _id12(cid)
    for check in (False, True):
        stale = False
        for m in _index(out, check=check).ids.get(k12, ()):
            try:
                row = _summary(m)
            except OSError:
                stale = True        # 색인 뒤에 사라지거나 옮겨짐
                continue
            except mf.ManifestError:
                continue
            if row[0] == cid:
                if check or not (stale or RETIRED_DIR in m.parts):
                    return m.parent, row
                break               # 일반 자리가 새로 생겼을 수 있음
    return None


def find_dir(output_dir: Path, cid: str) -> Path | None:
    """`<output>/<도구>/<이름>/<id>/` 또는 `_retired/` 아래에서 manifest 의 content_id 가 같은 디렉터리. 없으면 None."""
    return None if (hit := _find(output_dir, cid)) is None else hit[0]


def revoked_ids(output_dir: Path) -> dict[str, dict]:
    return dict(_derived(output_dir, "promotions", "revoked", lambda rows: {r["content_id"]: r for r in rows if r["event"] == "revoke"}))


def _walk(output_dir: Path, content_id: str) -> tuple[tuple[str, int, bool], ...]:
    """자신과 조상의 (content_id, 깊이, manifest 를 찾았나). 너비 우선, 처음 만난 순서."""
    ix = _index(Path(output_dir))
    if (hit := ix.walks.get(content_id)) is not None:
        return hit
    out, seen, queue = [], {content_id}, [(content_id, 0)]
    while queue:
        cid, depth = queue.pop(0)
        found = _find(output_dir, cid)
        out.append((cid, depth, found is not None))
        if found is not None:
            new = [p["content_id"] for p in found[1][1] or [] if p["content_id"] not in seen]
            seen.update(new)
            queue += [(c, depth + 1) for c in new]
    if all(x[2] for x in out):       # 못 찾은 조상이 있는 걸음은 메모하지 않음(다음엔 상태를 다시 재서 정함)
        ix.walks[content_id] = tuple(out)
    return tuple(out)


def revoked_ancestors(output_dir: Path, content_id: str) -> list[Revoked]:
    """그 산출물 자신과 모든 조상 중 철회된 것, 그리고 manifest 를 찾지 못해 확인하지 못한 조상(unverified)."""
    revs, out = revoked_ids(output_dir), []
    for cid, depth, found in _walk(output_dir, content_id):
        if (r := revs.get(cid)) is not None:
            out.append(Revoked(cid, depth, r.get("reason") or "", r["event_id"], r.get("decision_id")))
        if not found:
            out.append(Revoked(cid, depth, "계보를 확인하지 못함 — manifest 를 찾지 못함(철회 여부 모름)", unverified=True))
    return sorted(out, key=lambda r: (r.depth, r.content_id, r.unverified))


def guard(output_dir: Path, content_ids: Iterable[str], *, action: str, accept_risk: dec.Decision | None,
          stage: str | None = None, record: bool = True) -> list[Problem]:
    """네 경로(resolve·promote·report·serve) 차단. accept_risk 는 적힌 철회 id·경로(·단계)만 열고, 열 때 사건을 남긴다(record)."""
    if action not in dec.GUARD_ACTIONS:
        raise ValueError(f"모르는 경로 {action!r} (경로: {', '.join(dec.GUARD_ACTIONS)})")
    probs, lifted, targets, lift, ar = [], set(), sorted(set(content_ids)), set(), accept_risk
    if ar is not None and ar.kind != "accept_risk":
        probs.append(Problem("decision_invalid", f"{ar.id} — 위험 감수(accept_risk) 결정이 아님({ar.kind})", "명령 줄(--accept-risk)", "pmodel decide", "ref"))
    elif ar is not None and action in (ar.refs.get("actions") or ()) and ar.refs.get("stage") in (None, stage):
        lift = set(ar.refs.get("content_ids") or ())
    for cid in targets:
        for r in revoked_ancestors(output_dir, cid):
            if r.content_id in lift:
                lifted.add(r.content_id)
                continue
            who = "산출물 자신" if r.depth == 0 else f"{r.depth}대 위 조상 {_id12(r.content_id)}"      # 12자를 두 번 내지 않음(U2-3)
            what = r.reason if r.unverified else f"철회됨(이유: {r.reason})"
            probs.append(Problem("lineage_unverified" if r.unverified else "upstream_revoked",
                                 f"{_id12(cid)}: {who} — {what} — {_VERB[action]} 막음",
                                 r.content_id, "pmodel decide"))
    if lifted and accept_risk is not None and record:
        append(output_dir, "promotions", {"event": "accept_risk_used", "action": action, "decision_id": accept_risk.id,
                                          "content_ids": sorted(lifted), "targets": targets, "stage": stage})
    return probs


def _parent_rights(output_dir: Path, m: Mapping, carries_rights: Mapping[str, bool] | None) -> tuple[list, list[str]]:
    ds = [(p, _find(output_dir, p["content_id"])) for p in m.get("parents") or []
          if carries_rights is None or carries_rights.get(p["role"], True)]        # 제어 parent 는 상한에 넣지 않음
    return ([h[1][2] for _, h in ds if h is not None],
            [f"parent {p['role']} {_id12(p['content_id'])} 의 manifest 가 없어 권리 상한을 확인하지 못함" for p, h in ds if h is None])


def _decided(recipe_dir: Path, decision_id: str, kind: str, cid: str | None) -> list[str]:
    """그 결정이 이 산출물의 <kind> 결정인가(장부를 못 읽으면 아님)."""
    try:
        d = dec.get(recipe_dir, decision_id)
    except dec.DecisionError as e:
        return [p.message for p in e.problems]
    return [] if d.kind == kind and d.refs.get("content_id") == cid else [f"결정 {decision_id} 는 이 산출물의 {kind} 결정이 아니다"]


def _gate_problems(output_dir: Path, cid: str, ids: list[str], current: Mapping[str, str] | None) -> list[str]:
    if current is None:
        return [f"{kn('alias', 'gate_passed')} 인데 지금 기준 판 표를 받지 못해 판정 기록을 확인하지 못함"]
    ev = {r["event_id"]: r for r in read(output_dir, "gate_evals")}
    good = {e: ev[e]["gate_id"] for e in ids if e in ev and ev[e].get("content_id") == cid and ev[e].get("outcome") == PASS
            and not ev[e].get("sample") and current.get(ev[e].get("gate_id")) == ev[e].get("gate_version")}
    return ([] if ids else [f"{kn('alias', 'gate_passed')} 인데 판정 기록 없음"]) \
        + [f"판정 기록 {e} — 이 산출물·지금 기준 판의 {nm('outcome', PASS)} 기록이 아님" for e in ids if e not in good] \
        + [f"판정 기준 {g} 의 {nm('outcome', PASS)} 기록 없음" for g in sorted(set(current) - set(good.values()))]


def promotion_problems(output_dir: Path, *, artifact_dir: Path, alias: str, outcome: str | None = None,
                       gate_eval_ids: Iterable[str] = (), actor: str = "decide", accept_risk: dec.Decision | None = None,
                       gate_versions: Mapping[str, str] | None = None, carries_rights: Mapping[str, bool] | None = None,
                       stage: str | None = None) -> list[Problem]:
    """promote 의 거부 사유 전부(결정 번호 확인만 빼고), **쓰기 없음** — decide 가 approve 를 쓰기 전에. carries_rights None = 엄격."""
    d, nxt, m = Path(artifact_dir), "pmodel decide", None
    with contextlib.suppress(mf.ManifestError):
        m = mf.read_manifest(d)
    if m is None:
        return [Problem("promotion_refused", f"manifest 가 없거나 읽지 못함 — 완료된 산출물이 아님: {d}", str(d), nxt)]
    cid, tool, name = m.get("content_id"), (m.get("producer") or {}).get("tool"), m.get("name")
    probs = guard(output_dir, [cid], action="promote", accept_risk=accept_risk, stage=stage, record=False) \
        if mf.is_content_id(cid) else []
    if msgs := list(mf.validate_manifest(m, d)):
        return probs + [Problem("promotion_refused", f"manifest 검사 실패: {x}", str(d), nxt) for x in msgs]
    msgs = config.promotion_problems(d)
    if d.parts[-3:] != (tool, name, _id12(cid)):
        msgs.append(f"디렉터리 자리 {'/'.join(d.parts[-3:])} 가 manifest 의 도구·이름·content_id 와 다름")
    carry, missing = _parent_rights(output_dir, m, carries_rights)
    try:
        msgs += missing + rights.ceiling_problems(m.get("rights"), carry)
    except ValueError as e:
        msgs.append(f"상류 권리를 읽지 못해 권리 상한을 확인하지 못함: {e}")
    if alias == "gate_passed":
        msgs += [] if (actor, outcome) == ("run", PASS) else [f"{kn('alias', 'gate_passed')} 은 실행이 {nm('outcome', PASS)} 일 때만 냄"]
        msgs += _gate_problems(output_dir, cid, list(gate_eval_ids), gate_versions)
    return probs + [Problem("promotion_refused", x, str(d), nxt) for x in msgs]


def promote(output_dir: Path, *, artifact_dir: Path, alias: str, scope: str | None, outcome: str | None,
            gate_eval_ids: list[str], decision_id: str | None, actor: str, accept_risk: dec.Decision | None = None,
            recipe_dir: Path | None = None, gate_versions: Mapping[str, str] | None = None,
            carries_rights: Mapping[str, bool] | None = None, stage: str | None = None) -> str:
    """gate_passed = run 의 자동(gate_versions = active blocking 게이트 → 지금 판), approved = decide(장부의 approve 결정)."""
    if alias not in ALIASES or (scope is not None and not _SCOPE.match(scope)):
        raise ValueError(f"별칭은 {'·'.join(ALIASES)}, 범위는 [a-z0-9][a-z0-9-]* (값 {alias!r}:{scope!r})")
    probs = promotion_problems(output_dir, artifact_dir=artifact_dir, alias=alias, outcome=outcome, gate_eval_ids=gate_eval_ids,
                               actor=actor, accept_risk=accept_risk, gate_versions=gate_versions, carries_rights=carries_rights,
                               stage=stage)
    m = (None if probs else mf.read_manifest(Path(artifact_dir))) or {}
    cid = m.get("content_id")
    msgs = ([f"{kn('alias', 'gate_passed')} 은 결정 번호 없이 실행이 냄"] if decision_id else []) if alias == "gate_passed" else (
        _decided(recipe_dir, decision_id, "approve", cid) if decision_id and recipe_dir else [f"{kn('alias', 'approved')} 은 {kn('decision_kind', 'approve')} 결정 번호가 있어야 함"])
    if probs := probs + [Problem("promotion_refused", x, str(artifact_dir), "pmodel decide") for x in msgs]:
        raise PromotionRefused(probs)
    if accept_risk is not None:            # 연 철회 상류를 accept_risk_used 로 남김
        guard(output_dir, [cid], action="promote", accept_risk=accept_risk, stage=stage)
    tool, name = m["producer"]["tool"], m["name"]
    eid = append(output_dir, "promotions", {"event": "promote", "tool": tool, "name": name, "content_id": cid, "alias": alias,
                                            "scope": scope, "outcome": outcome, "gate_eval_ids": list(gate_eval_ids),
                                            "decision_id": decision_id, "actor": actor})
    write_aliases(output_dir, tool, name)
    return eid


def revoke(output_dir: Path, *, content_id: str, decision_id: str, reason: str, actor: str,
           recipe_dir: Path | None = None) -> str:
    """철회 사건(영구). 이미 철회됐으면 그 사건 id. recipe_dir 를 주면 결정이 이 산출물의 revoke 인지 본다."""
    d = find_dir(output_dir, content_id) if mf.is_content_id(content_id) else None
    if d is None:
        raise RegistryError(Problem("ref_invalid", f"철회할 산출물을 찾지 못함: {content_id}", "pmodel decide --revoke",
                                    "pmodel show <도구>/<이름>"))
    if (old := revoked_ids(output_dir).get(content_id)) is not None:
        return old["event_id"]
    if recipe_dir is not None and (why := _decided(recipe_dir, decision_id, "revoke", content_id)):
        raise RegistryError(Problem("decision_invalid", why[0], dec.LEDGER, "pmodel decide"))
    eid = append(output_dir, "promotions", {"event": "revoke", "content_id": content_id, "reason": reason,
                                            "decision_id": decision_id, "actor": actor})
    write_aliases(output_dir, *d.parts[-3:-1])
    return eid


def _last_promotes(rows: list[dict]) -> list[dict]:
    last = {(r["tool"], r["name"], r["alias"], r.get("scope")): r for r in rows if r["event"] == "promote"}
    return [{"tool": t, "name": n, "alias": a, "scope": s, "content_id": r["content_id"], "event_id": r["event_id"]}
            for (t, n, a, s), r in sorted(last.items(), key=lambda kv: tuple(x or "" for x in kv[0]))]


def aliases(output_dir: Path) -> list[dict]:
    """(도구·이름·별칭·범위) 마다 마지막 promote 사건 — 해석기·`_aliases.json`·색인이 같이 쓰는 규칙."""
    return list(_derived(output_dir, "promotions", "aliases", _last_promotes))


def alias_target(output_dir: Path, tool: str, name: str, alias: str, scope: str | None = None) -> str | None:
    table = _derived(output_dir, "promotions", "alias_target",
                     lambda rows: {(a["tool"], a["name"], a["alias"], a["scope"]): a["content_id"] for a in _last_promotes(rows)})
    return table.get((tool, name, alias, scope))


def write_aliases(output_dir: Path, tool: str, name: str) -> None:
    """파생 포인터 `<도구>/<이름>/_aliases.json`(사람이 보는 사본 — 해석기는 장부를 읽음). 이름 디렉터리가 없으면 쓰지 않음."""
    home = Path(output_dir) / tool / name
    if not home.is_dir():
        return
    revs = revoked_ids(output_dir)
    rows = [{**a, "revoked": a["content_id"] in revs} for a in aliases(output_dir) if (a["tool"], a["name"]) == (tool, name)]
    tmp = home / f".{ALIASES_FILE}.tmp-{os.getpid()}"
    tmp.write_text(json.dumps({"derived_from": f"{REGISTRY_DIR}/promotions.jsonl", "aliases": rows},
                              ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, home / ALIASES_FILE)
