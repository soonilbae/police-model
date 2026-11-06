# SPDX-License-Identifier: Apache-2.0
"""게이트 3값 판정·blocking/advisory·frozen(spine.md §5.6). 규칙의 적용은 자동, 변경은 사람(v1). 기준값은 config 를 가리키기만.
판정 순서는 INDETERMINATE 먼저: 꺼짐 → 기준 미정 → 표본 부족 → 미측정(0 아님) → 모양 오류 → 구간 → 점 비교. 모르는 키는 로드 오류."""
from __future__ import annotations

import hashlib
import math
import operator
import re
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import registry
from .decisions import Decision
from .errors import ConfigError, Problem, ProblemsMixin, UserError
from .manifest import MEASURES_NAME, canonical_json, file_sha256, is_sample_artifact, read_manifest

PASS, FAIL, INDETERMINATE = "PASS", "FAIL", "INDETERMINATE"
GATE_RULES_VERSION = 1
OPS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt, "==": operator.eq}
STATUSES = ("active", "pending_tool")
REQUIRED = ("stage", "role", "measure", "op", "blocking", "status")
KEYS = (*REQUIRED, "threshold_ref", "threshold", "structural", "ci_low", "ci_high", "n_measure", "n_min_ref",
        "enabled_by", "frozen", "frozen_version", "frozen_decision", "basis", "summary")
PAIRS = (("ci_low", "ci_high"), ("n_measure", "n_min_ref"), ("frozen_version", "frozen_decision"))
#: gate_version 에 드는 선언 칸(없는 선택 칸은 null) — spine.md §5.6
VERSIONED = ("stage", "role", "measure", "op", "structural", "ci_low", "ci_high", "n_measure", "enabled_by", "blocking")
_PART = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_MEASURE = re.compile(r"^[a-z0-9][a-z0-9-]*\.[a-z0-9_][a-z0-9_.-]*$")
_MISSING = object()


class GateSpecError(ProblemsMixin, ConfigError):
    """gates.toml 모양·폐포 오류(끝 코드 2, `gate_spec_invalid`)."""


class GateFrozenChanged(ProblemsMixin, UserError):  # noqa: N818 — 계약 이름(spine.md §5.1)
    """고정된 게이트의 기준이 결정 없이 바뀜 — 판정하지 않는다(끝 코드 1, `gate_frozen_changed`)."""


@dataclass(frozen=True)
class Gate:
    id: str
    stage: str
    role: str
    measure: str
    op: str
    blocking: bool
    status: str
    frozen: bool
    spec: dict[str, Any]


@dataclass(frozen=True)
class GateSet:
    path: Path
    gates: dict[str, Gate]

    def __iter__(self) -> Iterator[Gate]:
        return iter(self.gates.values())


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    outcome: str | None          # None = 꺼짐(enabled_by) — 판정하지 않음, 기록하지 않음
    value: Any
    threshold: Any
    reason: str
    gate_version: str
    blocking: bool

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def cfg_value(cfg: Mapping, dotted: str) -> Any:
    """점 경로의 값. 키가 없으면 `_MISSING`(null 과 가른다)."""
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, Mapping) or part not in node:
            return _MISSING
        node = node[part]
    return node


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _spec_problems(gid: str, s: Any, config: Mapping, stages: Mapping, tools: Mapping) -> list[str]:
    if not isinstance(s, dict):
        return ["표가 아님"]
    parts = gid.split(".")
    rules = [(len(parts) != 2 or not all(_PART.match(x) for x in parts) or parts[0] != s.get("stage"),
              "id 는 `<stage>.<이름>`(조각마다 [a-z0-9][a-z0-9_-]*, 앞 조각 = stage)"),
             (s.get("op") not in OPS, f"op {s.get('op')!r} ∉ {{{', '.join(OPS)}}}"),
             (s.get("status") not in STATUSES, f"status {s.get('status')!r} ∉ {{{', '.join(STATUSES)}}}"),
             (("threshold_ref" in s) == ("threshold" in s), "threshold_ref 와 threshold 중 하나만"),
             (("threshold" in s) != (s.get("structural") is True), "threshold 는 structural = true 와 짝(사람 값이 아닌 구조 규칙만)"),
             (bool(s.get("frozen")) != ("frozen_version" in s), "frozen = true 는 frozen_version·frozen_decision 과 짝"),
             ("ci_low" in s and s.get("op") == "==", "op == 에는 구간(ci_low·ci_high)을 걸 수 없음")]
    out = [f"모르는 키 {k!r}" for k in s if k not in KEYS] + [f"필수 키 {k!r} 없음" for k in REQUIRED if k not in s]
    out += [m for bad, m in rules if bad] + [f"{a} 와 {b} 는 짝" for a, b in PAIRS if (a in s) != (b in s)]
    out += [f"{k} 는 true/false" for k in ("blocking", "frozen", "structural") if k in s and not isinstance(s[k], bool)]
    out += [f"{k} 는 비어 있지 않은 문자열" for k in KEYS if k not in ("blocking", "frozen", "structural", "threshold")
            and k in s and (not isinstance(s[k], str) or not s[k])]
    out += [f"{k} {s[k]!r} 는 `<도구>.<이름>`" for k in ("measure", "ci_low", "ci_high", "n_measure")
            if isinstance(s.get(k), str) and not _MEASURE.match(s[k])]
    out += [f"{k} = {s[k]!r} 가 config.yaml 에 키로 없다" for k in ("threshold_ref", "n_min_ref", "enabled_by")
            if isinstance(s.get(k), str) and cfg_value(config, s[k]) is _MISSING]
    if s.get("status") == "active" and not out:
        st = stages.get(s["stage"])
        decl = tools.get(st.get("tool")) if isinstance(st, Mapping) else None
        if decl is None:
            return [f"stage {s['stage']!r} 가 recipe 에 없거나 그 도구의 tool.toml 을 읽지 못함"]
        if s["role"] not in decl.roles():
            out.append(f"role {s['role']!r} 가 도구 {decl.name} 의 [[produces]] 역할이 아님({', '.join(decl.roles())})")
        out += [f"{k} {s[k]!r} 가 도구 {decl.name} 의 [measures].names 에 없음(생산자 없는 측정값)"
                for k in ("measure", "ci_low", "ci_high", "n_measure") if k in s and s[k] not in decl.measures]
    return out


def load_gates(path: Path, *, config: Mapping, recipe: Mapping, tools: Mapping) -> GateSet:
    """폐포까지 검사. `recipe` = recipe.yaml 문서, `tools` = 도구 이름 → spec.ToolDecl."""
    p, nxt = Path(path), "같은 명령"
    try:
        doc = tomllib.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"schema_version": 1, "gates": {}}
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise GateSpecError(Problem("gate_spec_invalid", f"읽지 못함 — {e}", str(p), nxt)) from e
    msgs = [f"최상위 키 {k!r} 를 모름" for k in doc if k not in ("schema_version", "gates")]
    msgs += [] if doc.get("schema_version") == 1 else [f"schema_version 은 1 (값 {doc.get('schema_version')!r})"]
    probs = [Problem("gate_spec_invalid", m, str(p), nxt) for m in msgs]
    raw, out = doc.get("gates") or {}, {}
    for gid, s in (raw.items() if isinstance(raw, dict) else ()):
        if msgs := _spec_problems(gid, s, config, recipe.get("stages") or {}, tools):
            probs += [Problem("gate_spec_invalid", m, f"{p} [gates.\"{gid}\"]", nxt) for m in msgs]
        else:
            out[gid] = Gate(gid, *(s[k] for k in REQUIRED), bool(s.get("frozen")), dict(s))   # 필드 순서 = REQUIRED
    if probs:
        raise GateSpecError(probs)
    return GateSet(p, out)


def enabled(gate: Gate, config: Mapping) -> bool:
    ref = gate.spec.get("enabled_by")
    return ref is None or cfg_value(config, ref) is True


def active_for(gates: GateSet, stage: str, role: str | None = None, *, config: Mapping | None = None) -> list[Gate]:
    """판정·승격에 세는 게이트: active, 그 단계·역할(None = 전부), config 를 주면 켜진 것만."""
    return [g for g in gates if g.status == "active" and g.stage == stage and role in (None, g.role)
            and (config is None or enabled(g, config))]


def thresholds(gate: Gate, config: Mapping) -> tuple[Any, Any]:
    s = gate.spec
    t = s["threshold"] if s.get("structural") else cfg_value(config, s["threshold_ref"])
    n = cfg_value(config, s["n_min_ref"]) if "n_min_ref" in s else None
    return (None if t is _MISSING else t), (None if n is _MISSING else n)


def gate_version(gate: Gate, threshold: Any, n_min: Any = None) -> str:
    """판정·승격에 닿는 칸 + 해석한 기준값만(§5.6) — status·basis·summary·frozen*·참조 키 이름은 판을 바꾸지 않는다."""
    body = {"rules": GATE_RULES_VERSION, "id": gate.id, "threshold": threshold, "n_min": n_min,
            **{k: gate.spec.get(k) for k in VERSIONED}}
    return "sha256:" + hashlib.sha256(canonical_json(body)).hexdigest()


def current_version(gate: Gate, config: Mapping) -> str:
    return gate_version(gate, *thresholds(gate, config))


preregistration_version = current_version   # 사전 등록 때 frozen_version 에 적을 값(frozen 은 판에 들지 않음)


def evaluate(gate: Gate, measures: Mapping[str, Any], *, config: Mapping) -> GateResult:
    s = gate.spec
    t, n_min = thresholds(gate, config)
    ver = gate_version(gate, t, n_min)
    if gate.frozen and ver != s["frozen_version"]:
        raise GateFrozenChanged(Problem("gate_frozen_changed", f"고정된 판정 기준 {gate.id} — 기준이 바뀜(판정하지 않음)",
                                        f"gates.toml [gates.\"{gate.id}\"]", "pmodel decide"))
    if t is not None and not (_num(t) or (gate.op == "==" and isinstance(t, bool))):
        raise GateSpecError(Problem("gate_spec_invalid", f"기준값 {s.get('threshold_ref')} = {t!r} 가 수가 아님",
                                    "config.yaml", "같은 명령"))

    def res(outcome: str | None, reason: str, value: Any = None) -> GateResult:
        return GateResult(gate.id, outcome, value, t, reason, ver, gate.blocking)

    if not enabled(gate, config):
        return res(None, f"꺼짐 — config {s['enabled_by']} 가 true 가 아님")
    if t is None or ("n_measure" in s and n_min is None):
        return res(INDETERMINATE, f"기준 미정 — config {s.get('threshold_ref') if t is None else s['n_min_ref']}")
    if "n_measure" in s and (not _num(n := measures.get(s["n_measure"])) or n < n_min):
        return res(INDETERMINATE, f"표본 부족 — {s['n_measure']} = {'값 없음' if n is None else n} < {n_min}")
    v = measures.get(gate.measure)
    if v is None:
        return res(INDETERMINATE, f"미측정 — {gate.measure}")
    if not (_num(v) or (gate.op == "==" and isinstance(v, bool))):
        return res(INDETERMINATE, f"모양 오류 — {gate.measure} = {v!r} 는 수가 아님(도구 결함)")
    f = OPS[gate.op]
    if "ci_low" in s:
        lo, hi = measures.get(s["ci_low"]), measures.get(s["ci_high"])
        if not (_num(lo) and _num(hi)):
            return res(INDETERMINATE, f"미측정 — {s['ci_low']}·{s['ci_high']}" if lo is None or hi is None
                       else f"모양 오류 — 구간 [{lo!r}, {hi!r}] 가 수가 아님(도구 결함)", v)
        near, far = (lo, hi) if gate.op in (">=", ">") else (hi, lo)
        oc = PASS if f(near, t) else FAIL if not f(far, t) else INDETERMINATE
        return res(oc, f"구간 [{lo}, {hi}] " + {PASS: "전체가 충족", FAIL: "전체가 어긴다", INDETERMINATE: "가 기준에 걸친다"}[oc]
                   + f" ({gate.op} {t})", v)
    return res(PASS if f(v, t) else FAIL, f"{gate.measure} = {v} {gate.op} {t}: {'충족' if f(v, t) else '미달'}", v)


def record(output_dir: Path, artifact_dir: Path, result: GateResult) -> str:
    """gate_eval 사건(불변 — 다시 판정하면 새 줄). 꺼진 게이트(outcome None)·manifest 없는 산출물은 기록하지 않는다."""
    d = Path(artifact_dir)
    if result.outcome not in (PASS, FAIL, INDETERMINATE) or (m := read_manifest(d)) is None:
        raise ValueError(f"판정하지 않은 결과이거나 manifest 가 없음: {result.gate_id} ({result.reason}) {d}")
    mp = d / MEASURES_NAME
    ref = {"path": "/".join((*d.parts[-3:], MEASURES_NAME)), "sha256": file_sha256(mp)} if mp.is_file() else None
    return registry.append(output_dir, "gate_evals", {
        "event": "gate_eval", "content_id": m["content_id"], "gate_id": result.gate_id, "gate_version": result.gate_version,
        "measures_ref": ref, "value": result.value, "threshold": result.threshold, "outcome": result.outcome,
        "reason": result.reason, "blocking": result.blocking, "sample": is_sample_artifact(m, d)})


def covers(d: Decision, gate_id: str, version: str) -> bool:
    """gate_change 결정이 그 게이트의 그 판을 덮나 — refs 는 게이트 하나(gate_id·gate_version) 또는 목록(gates: {게이트: 판})."""
    r = d.refs
    return d.kind == "gate_change" and ((r.get("gate_id") == gate_id and r.get("gate_version") == version)
                                        or (r.get("gates") or {}).get(gate_id) == version)


def opening_gates(gates: GateSet, stage: str, config: Mapping) -> list[Gate]:
    """봉인 열기의 사전 등록 번호가 가리키는 게이트 — 그 단계의 켜진 막는 고정 게이트(decide 와 issue 가 같이 씀)."""
    return [g for g in active_for(gates, stage, config=config) if g.blocking and g.frozen]


def opening_ok(pre: str | None, fixed: list[Gate], decisions: list[Decision] | None, config: Mapping) -> bool:
    """봉인 열기의 사전 등록 번호 조건 **하나**(decide 가 받을 때·issue 가 열 때 같음): `pre` 가 장부의 gate_change 결정이고,
    그 단계 고정 게이트(비지 않음) 모두의 frozen_decision 이 그 번호이며, 그 결정이 게이트마다 고정한 판을 덮음."""
    hit = next((d for d in decisions or () if d.id == pre), None)
    return bool(fixed) and hit is not None and {g.spec["frozen_decision"] for g in fixed} == {pre} \
        and all(covers(hit, g.id, g.spec["frozen_version"]) for g in fixed)


def frozen_problems(gates: GateSet, *, config: Mapping, decisions: list[Decision] | None) -> list[Problem]:
    """고정 게이트: 지금 판 = frozen_version, frozen_decision = 그 판의 gate_change 결정. 장부를 못 읽으면(None) 없다(v1)."""
    out = []
    for g in (g for g in gates if g.frozen):
        fv, fd, ver = g.spec["frozen_version"], g.spec["frozen_decision"], current_version(g, config)
        why = [f"기준이 바뀜(지금 {ver}, 고정 {fv})"] if ver != fv else []
        if not any(d.id == fd and covers(d, g.id, fv) for d in decisions or ()):
            why.append("결정 장부를 읽지 못함" if decisions is None else f"결정 {fd} — 이 판정 기준·이 판의 고정 기준 변경(gate_change) 결정이 아님")
        out += [Problem("gate_frozen_changed", f"고정된 판정 기준 {g.id}: {w}", f"{gates.path} [gates.\"{g.id}\"]", "pmodel decide")
                for w in why]
    return out
