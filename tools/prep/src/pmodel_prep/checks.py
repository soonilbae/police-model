# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·A·P·T·S)·계약 예외 이름(Fail)
"""시작 전 검사(precheck)와 종료 검사(postcheck) — tool.toml [precheck].items·[[produces]].postcheck 의 이름 그대로.

precheck 는 시작 전 전수 조사(D2-0048): 실패를 모두 모아 돌려준다(앞 항목이 무너져 뒤 항목을 볼 수 없으면 거기서 멈춤).
postcheck 는 타입 경계 검사(checks ∪ requires) + 도구 고유 검사 — 통과해야만 manifest 를 쓴다.
"""

from __future__ import annotations

import io
import json
import re
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import zstandard
from pydantic import ValidationError

from . import TOOL, rules, textrules
from . import artifacts as A
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import IMPLEMENTED, OUTDATED, CleanParams
from .shards import iter_shards
from .typechecks import Problems, registry_problems, text_family_problems

TEXT_TYPE = "text_jsonl"
REGISTRY_TYPE = "id_registry"
OUT_TYPE = "clean_text_jsonl"
ROLE = "clean"


@dataclass
class Finding:
    item: str
    error: str
    message: str


@dataclass
class Ctx:
    """precheck 가 모은 것 — 실행이 그대로 씀(두 번 읽지 않게)."""

    params: CleanParams | None = None
    text_dir: Path | None = None
    reg_dir: Path | None = None
    text_m: dict[str, Any] = field(default_factory=dict)
    reg_m: dict[str, Any] = field(default_factory=dict)
    reg_head: dict[str, Any] | None = None
    reg_units: list[dict[str, Any]] = field(default_factory=list)
    id_fields: list[dict[str, Any]] | None = None
    reg_is_sample: bool = False
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    hit_how: str = ""
    # 외삽 고정 몫(prep.md §16): R1 을 시작한 단조 시각과 R1 둘레 시간 — 산출물에는 쓰지 않음
    r1_started: float | None = None
    r1_seconds: float = 0.0


def _input(
    out: Path, role: str, ref: Any, want_type: str, f: list[Finding]
) -> tuple[Path | None, dict[str, Any]]:
    try:
        d = A.art_dir(out, ref.path)
    except ValueError as e:
        f.append(Finding("inputs.manifest", "input_missing", f"{role}: {e}"))
        return None, {}
    m = None
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except (M.ManifestError, OSError, ValueError) as e:
        f.append(
            Finding("inputs.manifest", "input_missing", f"{role}: manifest 를 읽지 못함 — {e}")
        )
        return None, {}
    if m is None:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{role}: 산출물이 없다({ref.path} — manifest 없음)",
            )
        )
        return None, {}
    if m.get("content_id") != ref.content_id:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{role}: content_id 가 파라미터와 다르다({m.get('content_id')} ≠ {ref.content_id})",
            )
        )
        return None, {}
    if m.get("type") != want_type:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{role}: 타입 {m.get('type')!r} ≠ 선언 {want_type!r}",
            )
        )
        return None, {}
    return d, m


def _sample_problem(m: Mapping[str, Any], d: Path, *, consumer_is_sample: bool) -> str | None:
    """inputs.not_sample — 판정은 spine 공용 규칙(manifest.is_sample_artifact), 문구는 이 도구의 표본 옵션 `--limit`(공통 §A5, D2-0191 ①)."""
    if consumer_is_sample or not M.is_sample_artifact(m, d):
        return None
    name = m.get("name") or d
    return (
        f"입력 `{name}` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다"
    )


def precheck(
    raw_params: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[Finding], Ctx]:
    """시작 전 전수 조사. key_of(ctx) → (derivation_key, body) 를 주면 output.by_key 까지 본다(cli 가 줌)."""
    f: list[Finding] = []
    ctx = Ctx()
    out = Path(out)
    old = sorted(set(raw_params) & set(OUTDATED))
    for k in old:
        f.append(Finding("params.outdated", "param_invalid", f"없어진 키 {k!r} — {OUTDATED[k]}"))
    try:
        p = CleanParams.model_validate(dict(raw_params))
    except ValidationError as e:
        errs = e.errors(include_url=False)
        for x in errs:
            role = str(x["loc"][0]) if x["loc"] else ""
            if x["type"] == "missing" and role in (
                "text",
                "registry",
            ):  # 필수 parent 가 없음(prep.md §12 PR-05)
                f.append(
                    Finding(
                        "inputs.manifest",
                        "input_missing",
                        f"필수 입력 {role} 이 없다 — {role} 산출물 참조를 넘깁니다",
                    )
                )
            else:
                f.append(
                    Finding(
                        "params.schema",
                        "param_invalid",
                        f"{'.'.join(map(str, x['loc']))}: {x['msg']}",
                    )
                )
        f.sort(key=lambda x: x.error != "input_missing")
        return f, ctx
    ctx.params = p
    for k, allowed in IMPLEMENTED.items():
        v = getattr(p, k)
        bad = [x for x in (v if isinstance(v, list) else [v]) if x not in allowed]
        if bad:
            f.append(
                Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"{k} = {bad} 은 이 판에서 구현되지 않았습니다(구현된 값: {allowed})",
                )
            )
    consumer_sample = p.limit is not None
    ctx.text_dir, ctx.text_m = _input(out, "text", p.text, TEXT_TYPE, f)
    ctx.reg_dir, ctx.reg_m = _input(out, "registry", p.registry, REGISTRY_TYPE, f)
    for role, d, m in (("text", ctx.text_dir, ctx.text_m), ("registry", ctx.reg_dir, ctx.reg_m)):
        if d is None:
            continue
        try:
            why = _sample_problem(m, d, consumer_is_sample=consumer_sample)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(Finding("inputs.not_sample", "input_is_sample", f"{role}: {why}"))
    if ctx.text_dir is None or ctx.reg_dir is None:
        return f, ctx
    ctx.reg_is_sample = A.is_sample(ctx.reg_m, ctx.reg_dir)
    ctx.id_fields = A.resolved_params(ctx.text_dir).get("id_fields")
    for name, msg in text_family_problems(ctx.text_dir, clean=False, id_fields=ctx.id_fields):
        f.append(Finding("inputs.boundary_recheck", "input_invalid", f"text {name}: {msg}"))
    probs, ctx.reg_head, ctx.reg_units = registry_problems(ctx.reg_dir)
    for name, msg in probs:
        f.append(Finding("inputs.boundary_recheck", "input_invalid", f"registry {name}: {msg}"))
    ctx.r1_started = time.monotonic()  # R1 — 원천 이름을 모으려 documents 전체를 훑음(prep.md §16)
    sources = sorted({str(r.get("source")) for r in iter_shards(ctx.text_dir / "documents")})
    ctx.r1_seconds = time.monotonic() - ctx.r1_started
    reg_sources = set((ctx.reg_head or {}).get("sources") or [])
    if miss := [s for s in sources if s not in reg_sources]:
        f.append(
            Finding(
                "inputs.registry_covers_source",
                "input_invalid",
                f"registry.json.sources 에 이 원천 {miss} 가 없다 — 다른 원천으로 만든 보존 판",
            )
        )
    if ctx.text_m.get("content_id") not in {
        x.get("content_id") for x in ctx.reg_m.get("parents") or []
    }:
        f.append(
            Finding(
                "inputs.registry_covers_source",
                "input_invalid",
                "registry 의 parents 에 이 text 산출물이 없다 — 다른 판의 text 로 만든 보존 판",
            )
        )
    if ctx.text_m.get("provenance_class") != "human":
        f.append(
            Finding(
                "inputs.provenance_human",
                "input_invalid",
                f"text 의 provenance_class = {ctx.text_m.get('provenance_class')!r} — 판 1 은 human 원천만",
            )
        )
    for msg in A.revoked_problems(out, [ctx.text_m["content_id"], ctx.reg_m["content_id"]]):
        f.append(Finding("upstream.revoked", "upstream_revoked", msg))
    if (ctx.text_m.get("rights") or {}).get("store", "deny") == "deny":
        f.append(
            Finding("rights.store_allowed", "rights_action_denied", "text 의 rights.store = deny")
        )
    try:
        out.mkdir(parents=True, exist_ok=True)
        probe = out / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        f.append(
            Finding("output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없다: {e}")
        )
    if key_of is not None and not f:
        ctx.key, ctx.body = key_of(ctx)
        hit, how = K.lookup(out, ctx.key, tool=TOOL, name=key_of.name)  # type: ignore[attr-defined]
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                f.append(
                    Finding(
                        "output.by_key",
                        "artifact_check_failed",
                        f"재사용하려던 완성본 {hit.name} 이 manifest 와 다르다: {vp[:3]}",
                    )
                )
            else:
                ctx.hit, ctx.hit_how = hit, how
    return f, ctx


# ───────────────────────────── postcheck ─────────────────────────────

_ABS = re.compile(r"(?<![\w<>.])/(?:home|DATA|tmp|raid|root|mnt|Users|var|opt|srv|data)/")


def _abs_problems(d: Path, roots: list[str]) -> list[str]:
    probs = []
    for rel, p in M.content_files(d):
        data = p.read_bytes()
        if rel.endswith(".zst"):
            data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
        s = data.decode("utf-8", errors="replace")
        for r in roots:
            if r and r in s:
                probs.append(f"{rel}: 출력·저장소 루트 절대경로가 있음")
                break
        else:  # 일반 경로 꼴은 문서 본문(판결문 속 「/data/…」 같은 실제 글)에는 걸지 않음 — 이 기계의 루트만 위에서 걸러짐
            if not rel.startswith("documents/") and (m := _ABS.search(s)):
                probs.append(f"{rel}: 절대경로 꼴 {s[max(0, m.start() - 10) : m.end() + 20]!r}")
    ms = d / M.MEASURES_NAME
    if ms.is_file() and any(r and r in ms.read_text(encoding="utf-8") for r in roots):
        probs.append("measures.json: 절대경로가 있음")
    return probs


def _ledger_problems(led: Any) -> list[str]:
    if not isinstance(led, Mapping) or not all(
        k in led for k in ("in", "out", "dropped", "by_input")
    ):
        return [f"prep.ledger 꼴이 아님: {led!r}"]
    p = []
    if led["in"] != led["out"] + sum(led["dropped"].values()):
        p.append(f"in {led['in']} ≠ out {led['out']} + Σ dropped {sum(led['dropped'].values())}")
    for k, v in (led.get("by_input") or {}).items():
        if v.get("in") != v.get("out") + sum((v.get("dropped") or {}).values()):
            p.append(f"by_input.{k}: in ≠ out + Σ dropped")
    if sum(v.get("in", 0) for v in (led.get("by_input") or {}).values()) != led["in"]:
        p.append("Σ by_input.in ≠ in")
    return p


def selected_inputs(
    text_dir: Path, params: CleanParams, reg_units: list[dict[str, Any]], reg_is_sample: bool
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """이 실행이 정제하는 입력 문서(문서 id 순)와 표본 measure(전체 실행이면 None)."""
    docs = list(iter_shards(text_dir / "documents"))
    if params.limit is None:
        return docs, None
    unit_of = {d["id"]: rules.unit_key(d) for d in docs}
    reg_docs = {u["doc_id"] for u in reg_units} if reg_is_sample else None
    taken, st = rules.choose_units(unit_of, params.limit, reg_docs)
    chosen = [d for d in docs if unit_of[d["id"]] in taken]
    # units_* = 문서(장부 단위 — 외삽 비율의 자, 공통 §A3·§A4), select_units_* = 고르는 단위(법령키·판례·행정규칙 일련번호, §A7)
    return chosen, {
        "limit": params.limit,
        "units_in": len(docs),
        "units_taken": len(chosen),
        "select_units_in": st["units_in"],
        "select_units_taken": st["units_taken"],
        "registry_units_added": st["registry_units_added"],
    }


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
    timing: dict[str, float] | None = None,
) -> Problems:
    """산출물 하나의 종료 검사 전수. commit 전(임시 디렉터리)에는 out·measures·params_raw 를 넘기고, 단독 재검사에서는
    산출물의 resolved_config·measures.json·manifest 를 읽는다(out = 산출물의 세 단계 위).
    `timing` 을 주면 `r3_seconds`(입력 다시 읽기 R3 둘레 시간 — 외삽 고정 몫, prep.md §16)를 채움. 산출물에는 쓰지 않음."""
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: Problems = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        rc_probs = M.check_resolved_body(body)
        if body.get("tool") != TOOL or body.get("role") != ROLE:
            rc_probs.append(f"본문 tool·role = {body.get('tool')}·{body.get('role')}")
        probs += [("artifact.resolved_config", x) for x in rc_probs]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    try:
        p = CleanParams.model_validate(raw)
    except ValidationError as e:
        return [*probs, ("artifact.resolved_config", f"params 가 스키마에 맞지 않음: {e}")]
    meas = dict(measures) if measures is not None else A.read_measures(d)
    if set(meas) != set(MEASURES_MEANING["names"]):
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ [measures].names: 빠짐 {sorted(set(MEASURES_MEANING['names']) - set(meas))}, 남음 {sorted(set(meas) - set(MEASURES_MEANING['names']))}",
            )
        )
    if mf is not None:
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
    text_dir, reg_dir = A.art_dir(out, p.text.path), A.art_dir(out, p.registry.path)
    if not (text_dir / M.MANIFEST_NAME).is_file() or not (reg_dir / M.MANIFEST_NAME).is_file():
        return [
            *probs,
            ("prep.docs_preserved", "입력 산출물(text·registry)을 찾지 못해 다시 대조할 수 없다"),
        ]
    id_fields = A.resolved_params(text_dir).get("id_fields")
    probs += text_family_problems(
        d, clean=True, id_fields=id_fields, clean_params=raw, measures=meas
    )
    _rp, _head, units = registry_problems(reg_dir)
    reg_m = M.read_manifest(reg_dir) or {}
    t_r3 = time.monotonic()  # R3 — 같은 selected_inputs 를 다시 불러 산출물과 대조(prep.md §16)
    inputs, sample = selected_inputs(text_dir, p, units, A.is_sample(reg_m, reg_dir))
    if timing is not None:
        timing["r3_seconds"] = time.monotonic() - t_r3
    outputs = list(iter_shards(d / "documents"))
    if [r["id"] for r in outputs] != [r["id"] for r in inputs]:
        probs.append(
            (
                "prep.docs_preserved",
                f"문서 id 목록·순서가 입력과 다름(입력 {len(inputs)}, 출력 {len(outputs)})",
            )
        )
    reg_doc_ids = {u["doc_id"] for u in units}
    by_id = {r["id"]: r for r in outputs}
    tots = []
    box_doc, pii_doc, meta_bad, label_bad = [], [], [], []
    for rin in inputs:
        exp, st = rules.clean_doc(
            rin,
            pii_mask=p.pii_mask,
            pii_keep=p.pii_keep,
            box_convert=p.box_tables == "normalize_to_gfm",
        )
        part = rules.empty_totals()
        rules.add_stats(part, st, in_registry=rin["id"] in reg_doc_ids)
        tots.append(part)
        got = by_id.get(rin["id"])
        if got is None:
            continue
        if M.canonical_json(got.get("metadata")) != M.canonical_json(rin.get("metadata")):
            meta_bad.append(rin["id"])
        lab = got.get("labels") or {}
        if (
            lab.get("quality_bucket") != rules.QUALITY_UNJUDGED
            or lab.get("relevance_tier") != rules.TIER_UNJUDGED
            or lab.get("exclude_reason") != exp["labels"]["exclude_reason"]
            or lab.get("page_basis") is not None
            or got.get("page_spans") != []
            or got.get("attributes") != {}
        ):
            label_bad.append(rin["id"])
        if got.get("text") != exp["text"]:
            skel = re.sub(r"\[PII:[a-z_]+\]", "\x00", got.get("text") or "")
            if skel == re.sub(r"\[PII:[a-z_]+\]", "\x00", exp["text"]):
                pii_doc.append(f"{rin['id']}: 가린 범주가 규칙 재적용과 다름")
            elif len(textrules.box_blocks(got.get("text") or "")) != sum(st["kept"].values()) or (
                got.get("text") or ""
            ).count("\n| ---") != exp["text"].count("\n| ---"):
                box_doc.append(f"{rin['id']}: 남은 괘선 블록·GFM 표 수가 규칙 재적용과 다름")
            else:
                pii_doc.append(
                    f"{rin['id']}: 본문이 규칙 재적용(표 정규화 → 마스킹) 결과와 다름 — 표·가린 자리 밖 글자일 수도 있음"
                )
        if (lab.get("pii") or {}).get("masked") != st["masked"]:
            pii_doc.append(
                f"{rin['id']}: labels.pii.masked {(lab.get('pii') or {}).get('masked')} ≠ 재탐지 {st['masked']}"
            )
    tot = rules.merge_totals(tots, p.pii_mask)
    if meta_bad:
        probs.append(("prep.metadata_unchanged", f"{len(meta_bad)}건 — {meta_bad[:5]}"))
    if label_bad:
        probs.append(
            (
                "prep.labels_rule",
                f"{len(label_bad)}건 — 판 1 라벨(U·unjudged·page_spans []·attributes {{}})이 아님: {label_bad[:5]}",
            )
        )
    bt = meas.get("prep.box_tables") or {}
    if bt != {
        "candidates": tot["candidates"],
        "normalized": tot["normalized"],
        "kept": tot["kept"],
    }:
        box_doc.append(
            f"measure prep.box_tables {bt} ≠ 재판정 {{candidates {tot['candidates']}, normalized {tot['normalized']}, kept {tot['kept']}}}"
        )
    if box_doc:
        probs.append(("prep.box_tables_recheck", f"{len(box_doc)}건 — {box_doc[:5]}"))
    want_pii = {**tot["masked"], "protected": tot["protected"]}
    if meas.get("prep.pii") != want_pii:
        pii_doc.append(f"measure prep.pii {meas.get('prep.pii')} ≠ 재탐지 {want_pii}")
    if pii_doc:
        probs.append(("prep.pii_recheck", f"{len(pii_doc)}건 — {pii_doc[:5]}"))
    probs += [("prep.ledger_closure", x) for x in _ledger_problems(meas.get("prep.ledger"))]
    led = meas.get("prep.ledger") or {}
    if isinstance(led, Mapping) and (
        led.get("in") != len(inputs) or led.get("out") != len(outputs)
    ):
        probs.append(
            (
                "prep.ledger_closure",
                f"장부 in·out {led.get('in')}·{led.get('out')} ≠ 입력·출력 문서 {len(inputs)}·{len(outputs)}",
            )
        )
    if (meas.get("prep.sample") is None) != (sample is None):
        probs.append(("prep.ledger_closure", "prep.sample 이 표본 실행 여부와 맞지 않음"))
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("prep.no_absolute_paths", x) for x in _abs_problems(d, roots)]
    return probs


def postcheck_json(probs: Problems) -> list[dict[str, str]]:
    return [{"item": n, "error": "postcheck_failed", "message": m} for n, m in probs]


def dumps(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True)
