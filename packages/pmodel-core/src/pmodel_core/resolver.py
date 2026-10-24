# SPDX-License-Identifier: Apache-2.0
"""`art://<도구>/<이름>@<별칭>`·`${art:<참조>,<필드>}` 해석기(spine.md §5.3). 별칭 = `v<N>`(`_versions.jsonl`)·`approved`·
`gate_passed`(`:<범위>`) — 승격 별칭은 **승격 장부의 마지막 promote**(「가장 최근」 디렉터리를 보지 않음, `latest` 거부 — v1 D6).
순서: 판 → manifest(재해시 없음) → 표본 거부 → 철회 차단(조상까지) → `{ref, content_id, path}`(path = 자리표시 `<output>/…`)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config, registry
from . import manifest as mf
from .decisions import Decision
from .errors import Problem, ProblemsMixin, UserError

OUTPUT_PLACEHOLDER = "<output>"
_SEG = r"[a-z0-9][a-z0-9-]*"
_REF = re.compile(rf"^art://({_SEG})/({_SEG}(?:\.{_SEG})?)@(v[1-9][0-9]*|approved|gate_passed)(?::({_SEG}))?$")
_FIELD = re.compile(r"^\$\{art:([^,{}]+),([^,{}]+)\}$")
REF_HELP = "art://<도구>/<이름>@<v<N> | approved | gate_passed>[:<범위>]"


class RefError(ProblemsMixin, UserError):
    """`ref_invalid`(2) · `ref_unresolved`·`input_is_sample`·`input_is_test_artifact`(7)."""


class UpstreamRevoked(ProblemsMixin, UserError):  # noqa: N818 — 이름은 계약(spine.md §5.1)
    """`upstream_revoked`(1) — 해석한 산출물이나 그 조상이 철회됨."""


@dataclass(frozen=True)
class ArtRef:
    text: str
    tool: str
    name: str
    alias: str
    scope: str | None

    @property
    def version(self) -> int | None:
        return int(self.alias[1:]) if self.alias.startswith("v") else None


@dataclass(frozen=True)
class Resolved:
    ref: str
    content_id: str
    path: Path
    manifest: dict


def _err(code: str, msg: str, where: str, nxt: str) -> RefError:
    return RefError(Problem(code, msg, where, nxt))


def parse_ref(s: str) -> ArtRef:
    m = _REF.match(s) if isinstance(s, str) else None
    if m is None:
        why = "`latest` 는 쓰지 않음(가장 최근 해석 금지 — 판 v<N> 이나 승격 별칭)" if isinstance(s, str) and s.endswith("@latest") else \
            f"꼴은 {REF_HELP}"
        raise _err("ref_invalid", f"산출물 참조 {s!r} 를 읽지 못함 — {why}", "recipe.yaml 그 run 의 consumes·params_from_art", "같은 명령")
    if m.group(3).startswith("v") and m.group(4):
        raise _err("ref_invalid", f"{s!r}: 판 v<N> 에는 범위를 붙이지 않음", "recipe.yaml", "같은 명령")
    return ArtRef(s, m.group(1), m.group(2), m.group(3), m.group(4))


def _id12(cid: str) -> str:
    return cid[len(mf.CONTENT_ID_PREFIX):][:mf.ID_DIR_LEN]


def target_content_id(output_dir: Path, r: ArtRef) -> str | None:
    if r.version is not None:
        try:
            rows = mf.read_versions(Path(output_dir) / r.tool / r.name)
        except mf.ManifestError as e:
            raise _err("ref_unresolved", f"{r.text}: 판 번호 장부를 읽지 못함 — {e}", f"{r.tool}/{r.name}/_versions.jsonl", "장부를 확인") from e
        return next((x["content_id"] for x in rows if x["version"] == r.version), None)
    return registry.alias_target(output_dir, r.tool, r.name, r.alias, r.scope)


def resolve(output_dir: Path, ref: str, *, consumer_is_sample: bool, accept_risk: Decision | None,
            stage: str | None = None, action: str = "resolve") -> Resolved:
    """`action` = 철회 차단 경로 — report·serve 단계의 입력은 그 경로로 막는다(문구·accept-risk 범위가 경로마다 다름)."""
    r = parse_ref(ref)
    out = Path(output_dir)
    cid = target_content_id(out, r)
    if cid is None:
        how = ("승인된 판 없음 — pmodel decide 에서 그 산출물을 승인" if r.alias == "approved" else
               "판정 기준을 통과해 승격된 판 없음" if r.alias == "gate_passed" else f"장부에 없는 판: {r.alias}")
        raise _err("ref_unresolved", f"{ref}: {how}", f"{r.tool}/{r.name}",
                   "pmodel decide" if r.alias == "approved" else "pmodel status")
    d = out / r.tool / r.name / _id12(cid)
    try:
        m = mf.read_manifest(d)
    except mf.ManifestError as e:
        raise _err("ref_unresolved", f"{ref}: manifest 를 읽지 못함 — {e}", str(d), "pmodel status") from e
    if m is None or m.get("content_id") != cid:
        gone = (out / "_retired" / r.tool / r.name / _id12(cid)).is_dir()
        why = "은퇴한 판 — 다시 만들거나 되살림(_retired/ 에서 제자리로)" if gone else "그 판의 산출물 디렉터리가 없음(지워졌거나 다른 내용)"
        raise _err("ref_unresolved", f"{ref} → {_id12(cid)}: {why}", str(d), "pmodel status")
    if (why := mf.sample_input_problem(m, d, consumer_is_sample=consumer_is_sample)) is not None:
        raise _err("input_is_sample", f"{ref}: {why}", str(d), "pmodel status")
    test_knobs_guard(ref, d)
    if probs := registry.guard(out, [cid], action=action, accept_risk=accept_risk, stage=stage):
        raise UpstreamRevoked([Problem(p.code, f"{ref}: {p.message}", p.where, p.next) for p in probs])
    return Resolved(ref, cid, d, m)


def test_knobs_guard(ref: str, d: Path) -> None:
    """S6 — 시험 손잡이가 켜진 실행의 산출물은 하류 입력이 되지 않음(표본 사슬로 푼 것도)."""
    if (k := config.test_knobs_of(d)) is not None:
        raise _err("input_is_test_artifact", f"{ref}: 시험 손잡이가 켜진 실행의 산출물 — {k}", str(d), "pmodel status")


def art_param(r: Resolved, output_dir: Path | None = None) -> dict:
    """도구 파라미터에 고정하는 값 — path 는 자리표시 `<output>/…`(절대경로 아님)."""
    return {"ref": r.ref, "content_id": r.content_id, "path": "/".join([OUTPUT_PLACEHOLDER, *r.path.parts[-3:]])}


def split_field(expr: str) -> tuple[str, str]:
    """`${art:<참조>,<필드>}` → (참조, 필드). 필드 = content_id · path · manifest 최상위 필드 · `measures.<이름>`."""
    m = _FIELD.match(expr.strip()) if isinstance(expr, str) else None
    if m is None:
        raise _err("ref_invalid", f"{expr!r}: 꼴은 ${{art:{REF_HELP},<필드>}}", "recipe.yaml params_from_art", "같은 명령")
    ref, fld = m.group(1).strip(), m.group(2).strip()
    if not (fld in ("content_id", "path") or fld in mf.MANIFEST_FIELDS or fld.startswith("measures.")):
        raise _err("ref_invalid", f"{expr}: 모르는 필드 {fld!r} — content_id·path·manifest 필드·measures.<이름>",
                   "recipe.yaml params_from_art", "같은 명령")
    parse_ref(ref)
    return ref, fld


def field_of(res: Resolved, fld: str) -> Any:
    """해석한 산출물의 필드 값. 없거나 null 이면 실패 — 안 잰 값을 넣지 않는다."""
    if fld == "content_id":
        return res.content_id
    if fld == "path":
        return art_param(res)["path"]
    if fld.startswith("measures."):
        try:
            meas = json.loads((res.path / mf.MEASURES_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meas = {}
        val = meas.get(fld[len("measures."):]) if isinstance(meas, dict) else None
    else:
        val = res.manifest.get(fld)
    if val is None:
        raise _err("ref_unresolved", f"{res.ref},{fld}: 값이 없거나 null — 안 잰 값을 넣지 않음", str(res.path), "그 산출물을 만든 단계를 확인")
    return val


def resolve_field(output_dir: Path, expr: str, **kw: Any) -> Any:
    """`${art:<참조>,<필드>}` → 값."""
    ref, fld = split_field(expr)
    return field_of(resolve(output_dir, ref, **kw), fld)


def art_refs(node: Any) -> list[dict]:
    """값 안의 art 참조 `{ref, content_id, path}`(깊이 무관)."""
    if isinstance(node, dict):
        if {"ref", "content_id", "path"} <= set(node):
            return [node]
        return [x for v in node.values() for x in art_refs(v)]
    return [x for v in node for x in art_refs(v)] if isinstance(node, list) else []
