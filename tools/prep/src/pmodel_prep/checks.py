# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415, SIM102 — 모듈 한 글자 별칭(M·K·A·P·T·S)·계약 예외 이름(Fail)
"""시작 전 검사(precheck) — tool.toml [precheck].items 의 이름 그대로(docs/tools/prep.md §17.14).

precheck 는 시작 전 전수 조사(D2-0048): 실패를 모두 모아 돌려준다(앞 항목이 무너져 뒤 항목을 볼 수 없으면 거기서 멈춤).
종료 검사(postcheck)는 `post.py`. 이 파일은 두 명령(`clean`·`cross`)의 precheck 와 그 둘이 함께 쓰는 입력 읽기 틀.
"""

from __future__ import annotations

import io
import re
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import zstandard
from pydantic import ValidationError

from . import TOOL, regmod
from . import artifacts as A
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .params import (
    CACHE_IGNORE,
    OUTDATED,
    REQUIRED,
    PrepParams,
    SourceRule,
    implemented_problems,
    template_problems,
)
from .shards import iter_shards
from .tables import SYMBOL_CATEGORIES, TableError, TableSet, check_one, load_all, read_tsv
from .typechecks import Problems, registry_problems, text_family_problems
from .typechecks2 import digits_problems, md_docs_problems, qa_light_problems

TEXT_TYPE = "text_jsonl"
MD_TYPE = "md_docs"
QA_TYPE = "qa_jsonl"
REGISTRY_TYPE = "id_registry"
DIGITS_TYPE = "page_digits_jsonl"
CLEAN_TYPE = "clean_text_jsonl"
OUT_CLEAN = "clean_text_jsonl"
OUT_MARKS = "clean_marks"
ROLE_CLEAN = "clean"
ROLE_MARKS = "marks"
PROVENANCE_OK = (
    "human",
    "derived",
    "synthetic",
    "llm_permitted",
    "llm_assisted",
    "llm_prohibited",
    "unknown",
    "machine_noise",
    "mixed",
)
ROOT = Path(__file__).resolve().parents[4]


@dataclass
class Finding:
    item: str
    error: str
    message: str


@dataclass
class InputArt:
    role: str
    ref: Any
    dir: Path
    m: dict[str, Any]


@dataclass
class Ctx:
    """precheck 가 모은 것 — 실행이 그대로 씀(두 번 읽지 않게)."""

    command: str = "clean"
    read_only_inputs: bool = False
    params: PrepParams | None = None
    root: Path = ROOT
    # clean
    kind: str = ""  # text | md
    body_in: InputArt | None = None
    qa_in: InputArt | None = None
    digits_in: InputArt | None = None
    source: str = ""
    ts: TableSet | None = None
    marks: regmod.Marks | None = None
    md_origin: str = "human"
    overlap: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    # 공통
    reg_in: InputArt | None = None
    reg_head: dict[str, Any] | None = None
    reg_units: list[dict[str, Any]] = field(default_factory=list)
    reg_is_sample: bool = False
    id_fields: list[dict[str, Any]] | None = None
    # cross
    clean_ins: list[InputArt] = field(default_factory=list)
    clean_sources: list[str] = field(default_factory=list)
    qa_ins: list[InputArt] = field(default_factory=list)
    eval_reg: InputArt | None = None
    eval_head: dict[str, Any] | None = None
    eval_qa_ins: list[InputArt] = field(default_factory=list)
    # 실행 키
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    hit_how: str = ""
    # 외삽 고정 몫(prep.md §16): 입력 경계 재검사(R1) 둘레 시간 — 산출물에는 쓰지 않음
    r1_started: float | None = None
    r1_seconds: float = 0.0
    sample_inputs: bool = False


# ───────────────────────────── 입력 읽기 틀 ─────────────────────────────


def _as_list(v: Any) -> list[Any]:
    if v is None:
        return []
    return list(v) if isinstance(v, list) else [v]


def _input(out: Path, role: str, ref: Any, want_type: str, f: list[Finding]) -> InputArt | None:
    try:
        d = A.art_dir(out, ref.path)
    except ValueError as e:
        f.append(Finding("inputs.manifest", "input_missing", f"{role}: {e}"))
        return None
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except (M.ManifestError, OSError, ValueError) as e:
        f.append(
            Finding("inputs.manifest", "input_missing", f"{role}: manifest 를 읽지 못함 — {e}")
        )
        return None
    if m is None:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{role}: 산출물이 없다({ref.path} — manifest 없음)",
            )
        )
        return None
    if m.get("content_id") != ref.content_id:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{role}: content_id 가 파라미터와 다르다({m.get('content_id')} ≠ {ref.content_id})",
            )
        )
        return None
    if m.get("type") != want_type:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{role}: 타입 {m.get('type')!r} ≠ 선언 {want_type!r}",
            )
        )
        return None
    return InputArt(role, ref, d, m)


def _sample_problem(m: Mapping[str, Any], d: Path, *, consumer_is_sample: bool) -> str | None:
    """inputs.not_sample — 판정은 spine 공용 규칙(manifest.is_sample_artifact), 문구는 이 도구의 표본 옵션 `--limit`(공통 §A5)."""
    if consumer_is_sample or not M.is_sample_artifact(m, d):
        return None
    name = m.get("name") or d
    return (
        f"입력 `{name}` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다"
    )


def source_of(out: Path, art: InputArt, *, depth: int = 3) -> str | None:
    """입력 산출물이 어느 원천(sources.toml id)의 것인지 — resolved_config 의 params.source, 없으면 raw 부모를 거슬러(최대 depth 단계)."""
    seen: set[str] = set()
    queue: list[tuple[Path, dict[str, Any], int]] = [(art.dir, art.m, 0)]
    while queue:
        d, m, lv = queue.pop(0)
        cid = str(m.get("content_id"))
        if cid in seen:
            continue
        seen.add(cid)
        src = A.resolved_params(d).get("source")
        if isinstance(src, str) and src:
            return src
        if lv >= depth:
            continue
        for p in m.get("parents") or []:
            pd = A.find_dir(out, str(p.get("content_id")))
            if pd is not None:
                pm = M.read_manifest(pd) or {}
                queue.append((pd, pm, lv + 1))
    return None


def first_doc_source(d: Path, sub: str = "documents") -> str | None:
    for r in iter_shards(d / sub):
        s = r.get("source")
        return s if isinstance(s, str) and s else None
    return None


# ───────────────────────────── 파라미터 ─────────────────────────────


def _loc_is_rule(loc: tuple[Any, ...]) -> bool:
    return bool(loc) and str(loc[0]) in ("source_rule", "source_rules")


def validate(command: str, raw: Mapping[str, Any]) -> tuple[PrepParams | None, list[Finding]]:
    """params.outdated · params.schema(명령별 필수 키·꼴 문자열) · params.implemented."""
    f: list[Finding] = []
    for k in sorted(set(raw) & set(OUTDATED)):
        f.append(Finding("params.outdated", "param_invalid", f"없어진 키 {k!r} — {OUTDATED[k]}"))
    try:
        p = PrepParams.model_validate(dict(raw))
    except ValidationError as e:
        for x in e.errors(include_url=False):
            loc = tuple(x["loc"])
            where = ".".join(map(str, loc))
            if _loc_is_rule(loc):
                f.append(
                    Finding(
                        "inputs.source_rule_known",
                        "source_rule_invalid",
                        f"원천 규칙 {where}: {x['msg']}",
                    )
                )
            else:
                f.append(Finding("params.schema", "param_invalid", f"{where}: {x['msg']}"))
        return None, f
    for k in REQUIRED[command]:
        if (
            getattr(p, k) in (None, [])
            and k
            in (
                "hygiene",
                "tables",
                "table_rules",
                "ad_marking",
                "near_dup",
                "eval_overlap",
                "source_rules",
            )
            or (getattr(p, k) is None)
        ):
            if k in ("registry", "registry_eval", "clean", "eval_qa"):
                continue  # 입력 역할 — inputs.manifest 가 봄
            f.append(
                Finding("params.schema", "param_invalid", f"{command} 에 필수 파라미터 {k} 가 없음")
            )
    if command == "cross" and p.subset_keep_rate is not None:
        f.append(
            Finding(
                "params.schema",
                "param_invalid",
                "subset_keep_rate: cross 에는 쓰지 않는다(부분집합은 clean 의 큰 일반 원천에만 — 이미 걸러진 clean 산출물을 입력으로 받는다)",
            )
        )
    if p.hygiene is not None:
        for msg in template_problems(p.hygiene.mask_surrogate):
            f.append(Finding("params.schema", "param_invalid", msg))
        extra = [c for c in p.hygiene.symbol_keep_categories if c not in SYMBOL_CATEGORIES]
        if extra:
            f.append(
                Finding(
                    "params.schema",
                    "param_invalid",
                    f"hygiene.symbol_keep_categories 에 모르는 범주 {extra}",
                )
            )
        ch = p.hygiene.mask_surrogate.synthetic.CHARGE
        lo, hi = ch.n_range
        if lo > hi or all("{man}" in x for x in ch.forms) and -(-lo // 10000) > hi // 10000:
            f.append(
                Finding(
                    "params.schema",
                    "param_invalid",
                    "hygiene.mask_surrogate.synthetic.CHARGE: n_range 안에 쓸 수 있는 꼴이 없음",
                )
            )
    for path, bad, allowed in implemented_problems(p):
        f.append(
            Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"{path} = {bad} 은 이 판에서 구현되지 않았습니다(구현된 값: {allowed})",
            )
        )
    return p, f


def approval_problems(p: PrepParams, out: Path, name: str, command: str, key_fn: Any) -> list[str]:
    """승인 값 `D2-NNNN@<id12>` 의 표본이 지금 실행과 같은 입력(content_id)·파라미터(limit·cache_ignore 밖)·도구 판으로 만든 표본 산출물인가
    (pbench `full_run_approval` 과 같은 꼴 — 결정 장부는 읽지 않음)."""
    val = p.full_run_approval or ""
    dec, _, id12 = val.partition("@")
    d = Path(out) / TOOL / name / id12
    head = f"승인 값 {val}"
    if not (d / M.MANIFEST_NAME).is_file():
        return [f"{head}: 표본 산출물 {TOOL}/{name}/{id12} 가 출력 루트에 없음"]
    try:
        m = M.read_manifest(d) or {}
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError) as e:
        return [f"{head}: 표본 산출물을 읽지 못함 — {e}"]
    sp = dict(body.get("params") or {})
    diffs: list[str] = []
    if sp.get("limit") is None:
        diffs.append("표본 실행 산출물이 아님(limit = null)")
    drop = {"limit", *CACHE_IGNORE}
    refs = ("text", "md", "qa", "registry", "digits", "cleans", "registry_eval", "eval_qa")

    def nn(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: nn(x) for k, x in v.items() if x is not None}
        if isinstance(v, list):
            return [nn(x) for x in v]
        return v

    def ident(d_: Mapping[str, Any]) -> dict[str, Any]:
        o: dict[str, Any] = {}
        for k, v in d_.items():
            if k in drop or v is None:
                continue
            if k in refs:
                v = (
                    [x.get("content_id") for x in v]
                    if isinstance(v, list)
                    else (v or {}).get("content_id")
                )
            o[k] = nn(v)
        return o

    a, b = ident(sp), ident(p.model_dump(mode="json"))
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            diffs.append(f"파라미터 {k} 가 다름")
    from . import CONTRACT_VERSION, TOOL_VERSION

    if (
        body.get("contract_version") != CONTRACT_VERSION
        or m.get("contract_version") != CONTRACT_VERSION
        or (m.get("producer") or {}).get("tool_version") != TOOL_VERSION
    ):
        diffs.append("도구 판(tool_version·contract_version)이 다름")
    elif key_fn is not None:
        try:
            now_key = key_fn(
                body,
                [
                    {"role": x["role"], "content_id": x["content_id"]}
                    for x in m.get("parents") or []
                ],
            )
            # 지금 도구 소스로 다시 돌린 표본이 같은 바이트로 정착하면 manifest 는 처음 것 그대로이고 새 키는 색인 포인터로만 남음 — 그 포인터가 이 표본을 가리키면 같은 판
            if now_key != m.get("derivation_key"):
                hit, _ = K.lookup(out, now_key, tool=TOOL, name=name)
                if hit is None or hit.resolve() != d.resolve():
                    diffs.append("도구 소스가 다름(표본을 만든 뒤 도구 코드가 바뀜)")
        except (KeyError, M.ManifestError) as e:
            diffs.append(f"표본의 캐시 키를 다시 셈하지 못함: {e}")
    return [f"{head}({dec}): 표본 {id12} 과 지금 실행이 다름 — {x}" for x in diffs]


# ───────────────────────────── precheck ─────────────────────────────


def precheck(
    raw_params: Mapping[str, Any],
    out: Path,
    *,
    command: str = "clean",
    key_of: Any = None,
    read_only_inputs: bool = False,
) -> tuple[list[Finding], Ctx]:
    """시작 전 전수 조사. key_of(ctx) → (derivation_key, body) 를 주면 output.by_key 까지 본다(cli 가 줌)."""
    out = Path(out)
    ctx = Ctx(command=command, read_only_inputs=read_only_inputs)
    p, f = validate(command, raw_params)
    if p is None or any(x.item == "params.schema" for x in f):
        f.sort(key=lambda x: x.error != "input_missing")
        return f, ctx
    ctx.params = p
    if command == "clean":
        _precheck_clean(p, out, ctx, f, key_of)
    else:
        _precheck_cross(p, out, ctx, f, key_of)
    return f, ctx


def _tables(p: PrepParams, ctx: Ctx, f: list[Finding]) -> None:
    if p.group_enabled is False:
        f.append(
            Finding(
                "params.group_enabled",
                "input_invalid",
                "원천 묶음이 꺼져 있습니다. clean.open_groups 설정을 확인하세요.",
            )
        )
    if p.page_join is not None:
        from .pagejoin import load_dictionary

        try:
            dictionary = load_dictionary(p.page_join.dictionary, ctx.root)
            if p.page_join.min_frequency < dictionary.min_frequency:
                raise ValueError("사전 생성 최소빈도보다 낮은 이음 문턱")
        except (OSError, ValueError) as e:
            f.append(
                Finding(
                    "inputs.page_join_dictionary",
                    "input_invalid",
                    f"쪽 이음 사전을 확인하세요: {e}",
                )
            )
    assert p.tables is not None and p.hygiene is not None
    ts, errs = load_all(
        p.tables, ctx.root, symbol_keep_categories=tuple(p.hygiene.symbol_keep_categories)
    )
    for e in errs:
        fix = (
            f"clean.tables.{e.name}.sha256"
            if not e.name.startswith("pua.")
            else f"clean.tables.pua.{e.name[4:]}.sha256"
        )
        why = {
            "missing": "파일이 없음",
            "digest": "sha256 이 설정과 다름",
            "null": "설정의 sha256 이 비어 있음",
            "format": "형식이 틀림",
        }[e.reason]
        f.append(
            Finding(
                "inputs.tables_digest"
                if e.reason in ("missing", "digest", "null")
                else "inputs.tables_format",
                "table_file_invalid",
                f"대응표 `{e.name}` 을(를) 쓸 수 없습니다 — {why}: {e.detail}. 표를 고쳤다면 `sha256sum <파일>` 값을 `sha256:` 을 붙여 설정 `{fix}` 에 옮겨 적고(prep.md §17.3.1 순서), 고친 적이 없다면 저장소의 그 파일을 되돌린 뒤 같은 명령을 다시 실행합니다",
            )
        )
    if not errs:
        # (kind, form) 마다 두 방식에 값이 있나 + surrogate_names 목록 이름
        ms = p.hygiene.mask_surrogate
        for tag, (kind, form) in sorted(ts.mask_tag_map.items()):
            if kind == "UNK":
                continue
            try:
                if kind == "NUMBER":
                    getattr(ms.synthetic.NUMBER, form)
                    getattr(ms.court.NUMBER, form)
                elif kind == "PHONE":
                    getattr(ms.synthetic.PHONE, form)
                elif kind == "DATE":
                    getattr(ms.court.DATE, "birth" if form == "birth" else "date")
            except AttributeError:
                f.append(
                    Finding(
                        "inputs.tables_format",
                        "table_file_invalid",
                        f"대응표 mask_tag_map 의 {tag}({kind}/{form}) 에 설정 hygiene.mask_surrogate 두 방식의 값이 없음",
                    )
                )
    ctx.ts = ts


def _precheck_clean(p: PrepParams, out: Path, ctx: Ctx, f: list[Finding], key_of: Any) -> None:
    consumer_sample = p.limit is not None
    if (p.text is None) == (p.md is None):
        f.append(
            Finding(
                "inputs.one_body",
                "input_combo_invalid",
                "본문 입력이 text 와 md 에 둘 다 있거나 둘 다 없다",
            )
        )
    ctx.kind = "text" if p.text is not None else "md"
    body_ref = p.text if p.text is not None else p.md
    if body_ref is not None:
        ctx.body_in = _input(
            out, ctx.kind, body_ref, TEXT_TYPE if ctx.kind == "text" else MD_TYPE, f
        )
    qa_refs = _as_list(p.qa)
    if len(qa_refs) > 1:
        f.append(
            Finding("params.schema", "param_invalid", "clean 의 qa 는 참조 하나(여럿은 cross)")
        )
    if qa_refs:
        ctx.qa_in = _input(out, "qa", qa_refs[0], QA_TYPE, f)
    if p.registry is None:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                "필수 입력 registry 가 없다 — 연구용 보존 목록(art://pbench/id-registry-study-v0@approved)을 consumes 에 둔다",
            )
        )
    else:
        ctx.reg_in = _input(out, "registry", p.registry, REGISTRY_TYPE, f)
    if p.digits is not None:
        ctx.digits_in = _input(out, "digits", p.digits, DIGITS_TYPE, f)
    _tables(p, ctx, f)
    rule = p.source_rule
    # 원천 규칙(이름·edition)
    if rule is None:
        f.append(
            Finding(
                "inputs.source_rule_declared",
                "source_rule_invalid",
                "이 원천의 정제 규칙 `clean.source_rules.<원천>` 이 없음 — 레시피 run 의 params_from_config.source_rule 을 확인",
            )
        )
    elif rule.edition is None:
        f.append(
            Finding(
                "inputs.source_rule_declared",
                "source_rule_invalid",
                "edition 이 없음 — canonical(정본)·processed(가공본)·web(웹) 가운데 하나를 적습니다",
            )
        )
    if (rule is not None and rule.doc_license is not None) != (p.ccl_train_allowed is not None):
        f.append(
            Finding(
                "params.license_param",
                "param_invalid",
                "doc_license 원천에만 ccl_train_allowed(replay.ccl_train_allowed)를 줍니다(둘 중 하나만 있음)",
            )
        )
    # 입력 검사
    ins = [x for x in (ctx.body_in, ctx.qa_in, ctx.reg_in, ctx.digits_in) if x is not None]
    for a in ins:
        try:
            why = _sample_problem(a.m, a.dir, consumer_is_sample=consumer_sample)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(Finding("inputs.not_sample", "input_is_sample", f"{a.role}: {why}"))
    if ctx.body_in is None or ctx.reg_in is None:
        return
    bi, ri = ctx.body_in, ctx.reg_in
    ctx.sample_inputs = any(A.is_sample(x.m, x.dir) for x in ins)
    ctx.reg_is_sample = A.is_sample(ri.m, ri.dir)
    ctx.id_fields = A.resolved_params(bi.dir).get("id_fields") if ctx.kind == "text" else None
    prov = bi.m.get("provenance_class")
    if prov not in PROVENANCE_OK:
        f.append(
            Finding(
                "inputs.provenance_passthrough",
                "input_invalid",
                f"입력의 provenance_class = {prov!r} 가 spine 의 닫힌 목록 밖",
            )
        )
    ctx.md_origin = str(prov)
    # 경계 재검사(샤드마다 흘려서 — 전량 적재 없음)
    ctx.r1_started = time.monotonic()
    if ctx.kind == "text":
        for name, msg in text_family_problems(bi.dir, clean=False, id_fields=ctx.id_fields):
            f.append(Finding("inputs.boundary_recheck", "input_invalid", f"text {name}: {msg}"))
    else:
        for name, msg in md_docs_problems(bi.dir):
            f.append(Finding("inputs.boundary_recheck", "input_invalid", f"md {name}: {msg}"))
    if ctx.qa_in is not None:
        for name, msg in qa_light_problems(ctx.qa_in.dir):
            f.append(Finding("inputs.boundary_recheck", "input_invalid", f"qa {name}: {msg}"))
    probs, ctx.reg_head, ctx.reg_units = registry_problems(ri.dir)
    for name, msg in probs:
        item = "inputs.registry_units_known" if name == "unit.enums" else "inputs.boundary_recheck"
        f.append(Finding(item, "input_invalid", f"registry {name}: {msg}"))
    if ctx.digits_in is not None:
        dm = [
            x.get("content_id")
            for x in ctx.digits_in.m.get("parents") or []
            if x.get("role") == "md"
        ]
        if ctx.kind == "md" and dm and bi.m.get("content_id") not in dm:
            f.append(
                Finding(
                    "inputs.digits_match",
                    "input_invalid",
                    "digits 의 md 부모가 이 run 의 md 입력과 다름(다른 판 md 의 쪽 숫자를 붙이지 않게)",
                )
            )
        for name, msg in digits_problems(
            ctx.digits_in.dir, bi.m.get("content_id") if ctx.kind == "md" else None
        ):
            item = (
                "inputs.digits_match" if name == "digits.md_matches" else "inputs.boundary_recheck"
            )
            f.append(Finding(item, "input_invalid", f"digits {name}: {msg}"))
    ctx.r1_seconds = time.monotonic() - ctx.r1_started
    # 원천 이름
    src = source_of(out, bi) or first_doc_source(bi.dir)
    if not src:
        f.append(
            Finding(
                "inputs.qa_same_source",
                "input_invalid",
                "입력의 원천 이름을 알 수 없음(resolved_config 의 params.source 도 문서의 source 도 없음)",
            )
        )
        src = ""
    ctx.source = src
    # 연구용 보존 목록
    if regmod.registry_kind(ctx.reg_head) != "study":
        f.append(
            Finding(
                "inputs.registry_study",
                "input_invalid",
                "registry 가 연구용 판이 아님(purpose = study 이고 평가 사유가 없어야 함 — 배선 판·평가 판·섞인 판은 clean 이 받지 않음)",
            )
        )
    elif src:
        ctx.marks = regmod.build(ctx.reg_head or {}, ctx.reg_units, src)
        if ctx.marks.has_source and not regmod.lineage_ok(
            out, ctx.reg_head or {}, str(bi.m.get("content_id")), bi.m
        ):
            f.append(
                Finding(
                    "inputs.registry_lineage",
                    "input_invalid",
                    "registry.json.inputs 에 이 입력도, 같은 raw 부모의 QA 또는 변환 MD의 text 형제도 없음 — 다른 판으로 만든 보존 목록",
                )
            )
        n_rec = ctx.marks.units["record"]
        if (
            n_rec or (rule is not None and rule.commentary_from_qa is not None)
        ) and ctx.qa_in is None:
            f.append(
                Finding(
                    "inputs.qa_needed",
                    "input_missing",
                    f'원천 `{src}` 의 보존 기록 `{n_rec}` 건을 지문 문서에 옮기려면 같은 원천의 문답 기록이 입력에 있어야 합니다. 레시피 `recipes/police/recipe.yaml` 단계 `clean` 의 run `{src}` 의 `consumes` 에 `qa: "art://ingest/<원천 키>-qa@approved"` 한 줄을 더한 뒤 같은 명령을 다시 실행합니다',
                )
            )
    if ctx.qa_in is not None and src:
        qsrc = source_of(out, ctx.qa_in)
        if qsrc and qsrc != src:
            f.append(
                Finding(
                    "inputs.qa_same_source",
                    "input_invalid",
                    f"qa 의 원천 {qsrc!r} ≠ 본문 입력의 원천 {src!r}",
                )
            )
    if rule is not None and rule.table_digit_check:
        if ctx.digits_in is None and ctx.kind == "md":
            f.append(
                Finding(
                    "inputs.digits_needed",
                    "input_missing",
                    "원천 규칙 table_digit_check 가 있는데 digits(변환이 잰 쪽 숫자 재현율) 입력이 없음 — 레시피 consumes 에 `digits: art://pdf2md/<원천>-digits@approved`",
                )
            )
    # 원천 규칙 세부(exclude_docs·겹침 목록)
    if rule is not None and rule.exclude_docs:
        ids = {r["id"] for r in iter_shards(bi.dir / "documents")}
        miss = [x.id for x in rule.exclude_docs if x.id not in ids]
        if miss:
            f.append(
                Finding(
                    "inputs.exclude_docs_present",
                    "source_rule_invalid",
                    f"exclude_docs 의 id {miss} 가 입력에 없음(오타 막기)",
                )
            )
    if rule is not None and rule.page_overlap_list is not None:
        ctx.overlap = _load_overlap(rule, ctx, f)
    for msg in A.revoked_problems(out, [x.m["content_id"] for x in ins]):
        f.append(Finding("upstream.revoked", "upstream_revoked", msg))
    for a in (bi, ctx.qa_in):
        if a is None:
            continue
        rt = a.m.get("rights") or {}
        if rt.get("store", "deny") == "deny":
            f.append(
                Finding(
                    "rights.store_allowed",
                    "rights_action_denied",
                    f"{a.role} 의 rights.store = deny",
                )
            )
        if rt.get("train", "deny") == "deny":
            f.append(
                Finding(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{a.role} 의 rights.train = deny — 학습 금지 원천은 정제가 받지 않음",
                )
            )
    _tail(p, out, ctx, f, key_of, "clean")


def _load_overlap(rule: SourceRule, ctx: Ctx, f: list[Finding]) -> dict[str, list[tuple[int, int]]]:
    pl = rule.page_overlap_list
    assert pl is not None
    from .docclean import _overlap_ranges

    class _R:
        path, sha256 = pl.path, pl.sha256

    try:
        path = check_one("page_overlap_list", _R, ctx.root)
        rows = read_tsv(path, ("name", pl.column), optional=_optional_cols(path))
    except TableError as e:
        f.append(
            Finding(
                "inputs.overlap_list_digest",
                "table_file_invalid",
                f"겹침 목록을 쓸 수 없음 — {e.detail}",
            )
        )
        return {}
    except ValueError as e:
        f.append(
            Finding(
                "inputs.overlap_list_digest", "table_file_invalid", f"겹침 목록 형식이 틀림 — {e}"
            )
        )
        return {}
    out: dict[str, list[tuple[int, int]]] = {}
    for n, r in rows:
        name = r["name"].strip()
        if name in out:
            f.append(
                Finding(
                    "inputs.overlap_list_digest",
                    "table_file_invalid",
                    f"겹침 목록의 name {name!r} 가 유일하지 않음(줄 {n})",
                )
            )
        out[name] = _overlap_ranges(r[pl.column])
    return out


def _optional_cols(path: Path) -> tuple[str, ...]:
    head = path.read_text(encoding="utf-8").split("\n", 1)[0].split("\t")
    return tuple(head)


def _precheck_cross(p: PrepParams, out: Path, ctx: Ctx, f: list[Finding], key_of: Any) -> None:
    consumer_sample = p.limit is not None
    for i, ref in enumerate(_as_list(p.cleans)):
        a = _input(out, f"clean[{i}]", ref, CLEAN_TYPE, f)
        if a is not None:
            ctx.clean_ins.append(a)
    for i, ref in enumerate(_as_list(p.qa)):
        a = _input(out, f"qa[{i}]", ref, QA_TYPE, f)
        if a is not None:
            ctx.qa_ins.append(a)
    if p.registry is not None:
        ctx.reg_in = _input(out, "registry", p.registry, REGISTRY_TYPE, f)
    else:
        f.append(Finding("inputs.manifest", "input_missing", "필수 입력 registry 가 없다"))
    if p.registry_eval is not None:
        ctx.eval_reg = _input(out, "registry_eval", p.registry_eval, REGISTRY_TYPE, f)
    else:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                "필수 입력 registry_eval 이 없다 — 평가 목록(art://pbench/id-registry-eval-v0@approved)",
            )
        )
    for i, ref in enumerate(_as_list(p.eval_qa)):
        a = _input(out, f"eval_qa[{i}]", ref, QA_TYPE, f)
        if a is not None:
            ctx.eval_qa_ins.append(a)
    if not ctx.clean_ins and p.cleans is None:
        f.append(
            Finding("inputs.manifest", "input_missing", "필수 입력 cleans(정제 산출 여럿)이 없다")
        )
    if p.tables is not None and p.hygiene is not None:
        _tables(p, ctx, f)
    allin = [*ctx.clean_ins, *ctx.qa_ins, *ctx.eval_qa_ins] + [
        x for x in (ctx.reg_in, ctx.eval_reg) if x is not None
    ]
    for a in allin:
        try:
            why = _sample_problem(a.m, a.dir, consumer_is_sample=consumer_sample)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(Finding("inputs.not_sample", "input_is_sample", f"{a.role}: {why}"))
    if ctx.reg_in is None or ctx.eval_reg is None:
        return
    ctx.sample_inputs = any(A.is_sample(x.m, x.dir) for x in allin)
    probs, ctx.reg_head, ctx.reg_units = registry_problems(ctx.reg_in.dir)
    for name, msg in probs:
        f.append(Finding("inputs.boundary_recheck", "input_invalid", f"registry {name}: {msg}"))
    eprobs, ctx.eval_head, _eu = registry_problems(ctx.eval_reg.dir)
    for name, msg in eprobs:
        f.append(
            Finding("inputs.boundary_recheck", "input_invalid", f"registry_eval {name}: {msg}")
        )
    if regmod.registry_kind(ctx.reg_head) != "study":
        f.append(Finding("inputs.registry_study", "input_invalid", "registry 가 연구용 판이 아님"))
    if regmod.registry_kind(ctx.eval_head) != "eval":
        f.append(
            Finding(
                "inputs.eval_list",
                "input_invalid",
                "registry_eval 이 평가 목록이 아님(purpose = study · counts 가 평가 사유만 · inputs 의 역할이 모두 qa)",
            )
        )
    # clean 산출 계약·같은 registry
    for a in ctx.clean_ins:
        prod = a.m.get("producer") or {}
        if prod.get("tool") != TOOL or int(a.m.get("contract_version") or 0) < 2:
            f.append(
                Finding(
                    "inputs.clean_contract",
                    "input_invalid",
                    f"{a.role}: prep 계약 판 2 산출이 아님(tool={prod.get('tool')}, contract_version={a.m.get('contract_version')})",
                )
            )
            continue
        rids = {
            x.get("content_id") for x in a.m.get("parents") or [] if x.get("role") == "registry"
        }
        if ctx.reg_in.m.get("content_id") not in rids:
            f.append(
                Finding(
                    "inputs.clean_same_registry",
                    "input_invalid",
                    f"{a.role}: registry 부모가 이 run 의 registry 와 다름",
                )
            )
        src = first_doc_source(a.dir) or ""
        sr = (p.source_rules or {}).get(src)
        if sr is None or sr.edition is None:
            f.append(
                Finding(
                    "inputs.source_rule_declared",
                    "source_rule_invalid",
                    f"{a.role}: 원천 `{src}` 의 정제 규칙·edition 이 없음",
                )
            )
        ctx.clean_sources.append(src)
    # 학습 qa 입력 원천의 항목 — 빈 `{}` 도 됨(edition 은 묻지 않음, prep.md §17.14). 평가 쪽(eval_qa)은 묻지 않음.
    # 산출물 하나 = 원천 하나(ingest 한 번)라 첫 기록의 원천으로 본다(clean 입력의 first_doc_source 와 같은 방식)
    for a in ctx.qa_ins:
        qsrc = first_doc_source(a.dir, "records")
        if qsrc is not None and (p.source_rules or {}).get(qsrc) is None:
            f.append(
                Finding(
                    "inputs.source_rule_declared",
                    "source_rule_invalid",
                    f"{a.role}: 학습 qa 원천 `{qsrc}` 의 `clean.source_rules` 항목이 없음(빈 `{{}}` 도 됨 — edition 은 묻지 않음)",
                )
            )
    editions = set(p.eval_overlap.citation_editions) if p.eval_overlap else set()
    if editions and not any(
        ((p.source_rules or {}).get(s) or SourceRule()).edition in editions
        for s in ctx.clean_sources
    ):
        f.append(
            Finding(
                "inputs.canonical_present",
                "input_missing",
                f"citation_editions {sorted(editions)} 원천의 clean 입력이 하나도 없음",
            )
        )
    for a in ctx.qa_ins:
        if (a.m.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                Finding(
                    "inputs.qa_train_side",
                    "input_invalid",
                    f"{a.role}: 학습 금지 qa(평가 전용)가 학습 쪽에 섞임",
                )
            )
    want = {
        x.get("content_id")
        for x in (ctx.eval_head or {}).get("inputs") or []
        if x.get("role") == "qa"
    }
    got = {a.m.get("content_id") for a in ctx.eval_qa_ins}
    if want != got:
        f.append(
            Finding(
                "inputs.eval_qa_matches_list",
                "input_invalid",
                f"eval_qa 의 content_id 집합이 평가 목록의 qa 집합과 다름(목록 {len(want)}개·받은 것 {len(got)}개)",
            )
        )
    for a in ctx.eval_qa_ins:
        if (a.m.get("rights") or {}).get("evaluate", "deny") == "deny":
            f.append(
                Finding(
                    "rights.evaluate_allowed",
                    "rights_action_denied",
                    f"{a.role}: rights.evaluate = deny",
                )
            )
    for msg in A.revoked_problems(out, [x.m["content_id"] for x in allin]):
        f.append(Finding("upstream.revoked", "upstream_revoked", msg))
    _tail(p, out, ctx, f, key_of, "cross")


def _tail(p: PrepParams, out: Path, ctx: Ctx, f: list[Finding], key_of: Any, command: str) -> None:
    if not ctx.read_only_inputs:
        try:
            out.mkdir(parents=True, exist_ok=True)
            probe = out / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
            probe.mkdir()
            probe.rmdir()
        except OSError as e:
            f.append(
                Finding(
                    "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없다: {e}"
                )
            )
    if command == "cross":
        try:
            import shutil

            free = shutil.disk_usage(out).free
            need = sum(int(x.m.get("size_bytes") or 0) for x in ctx.clean_ins) * 3
            if need and free < need:
                f.append(
                    Finding(
                        "output.disk_space",
                        "disk_full",
                        f"조각 파일 자리 {need} 바이트가 필요한데 남은 공간 {free}",
                    )
                )
        except OSError:
            pass
    if key_of is not None and not f:
        ctx.key, ctx.body = key_of(ctx)
        if p.limit is None:
            if p.full_run_approval is None:
                f.append(
                    Finding(
                        "params.full_run_approved",
                        "full_run_not_approved",
                        "표본 실행이 아닌데 전체 실행 승인 값(full_run_approval = D2-NNNN@<표본 산출물 id 12자>)이 비었음",
                    )
                )
            else:
                for m in approval_problems(
                    p, out, key_of.name, command, getattr(key_of, "key_fn", None)
                ):  # type: ignore[attr-defined]
                    f.append(Finding("params.full_run_approved", "full_run_not_approved", m))
        if not f:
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


_ABS = re.compile(r"(?<![\w<>.])/(?:home|DATA|tmp|raid|root|mnt|Users|var|opt|srv|data)/")


def _abs_problems(d: Path, roots: list[str]) -> list[str]:
    """산출물 안에 이 기계의 루트(출력·저장소) 절대경로가 있나. 문서·표시 줄(학습 글)에는 실제 글의 경로 꼴이 있을 수 있어 일반 경로 꼴은 그 밖의 파일에만 건다."""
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
        else:
            if not (rel.startswith("documents/") or rel.startswith("marks/")) and (
                m := _ABS.search(s)
            ):
                probs.append(f"{rel}: 절대경로 꼴 {s[max(0, m.start() - 10) : m.end() + 20]!r}")
    for rel in ("measures.json", "marks.json"):
        f = d / rel
        if f.is_file() and any(r and r in f.read_text(encoding="utf-8") for r in roots):
            probs.append(f"{rel}: 절대경로가 있음")
    return probs


def postcheck_json(probs: Problems) -> list[dict[str, str]]:
    return [{"item": n, "error": "postcheck_failed", "message": m} for n, m in probs]
