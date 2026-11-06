# SPDX-License-Identifier: Apache-2.0
"""레시피 묶음 — 읽는 순서·config 병합·단계 계획·run_key(spine.md §5.2·§5.4). 순서 고정: ① outdated(스키마보다 먼저)
② config ⊕ config.local ③ tool.toml ④ recipe.yaml ⑤ sources.toml ⑥ gates.toml. 기준 = pmodel.toml 자리. 도구 기본값은 넣지 않고
spine 이 넣은 키만 origin 에. run_key 에는 실행기·호스트·경로·시간·env·accept-risk·토큰·게이트를 넣지 않는다."""
from __future__ import annotations

import copy
import difflib
import hashlib
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

from . import (
    access,
    config,
    decisions,
    eachmodel,
    executor,
    flows,
    gates,
    outdated,
    registry,
    resolver,
    rights,
    spec,
)
from .errors import ConfigError, PmodelError, Problem, ProblemsMixin
from .manifest import ManifestError, canonical_json, read_manifest, tree_digest

RUN_RULES_VERSION = 1
RECIPE_TOP = ("schema_version", "name", "description", "requires", "stages")
STAGE_KEYS = ("tool", "command", "runs", "kind", "opens_sealed", "variants", "seeds", "extends", "description", "sample_only")
RUN_KEYS = ("id", "enabled_by", "source_entry", "params_from_config", "consumes", "params_from_art", "outputs", "sample_from_config",
            eachmodel.MODEL, eachmodel.EMPTY)    # 뒤 둘은 each_model 을 펼칠 때 spine 이 넣는 내부 키(레시피에 직접 쓰면 expand 가 거부)
STAGE_KINDS = ("report", "serve")
SAMPLE_KEYS = ("sample", "limit")
NXT = "같은 명령"
_MISSING = object()
SAMPLE_CHAIN = True     # 표본 사슬(vertical-slice §A11 S1) — 시험용 분기(음성 대조)에서만 끔


class RecipeError(ProblemsMixin, ConfigError):
    """레시피 묶음 오류 — 첫 문제 코드가 끝 코드를 정한다(대개 `recipe_invalid`, 2)."""


@dataclass
class RecipeBundle:
    root: Path
    recipe_dir: Path
    config: dict
    config_origin: dict[str, str]
    recipe: dict
    sources: config.SourceRegistry | None
    gates: gates.GateSet
    types: spec.TypeRegistry
    tools: dict[str, spec.ToolDecl]
    settings: config.Settings | None = None   # 출력·원천 루트와 [hosts] — 실행기가 읽음
    outdated_rules: tuple = ()                # 레시피 outdated.toml + spine RULES(`pmodel tool -c` 도 씀)
    flow: flows.Flow | None = None
    flow_stages: tuple[str, ...] | None = None

    def stages(self) -> list[str]:
        return list(self.flow_stages) if self.flow_stages is not None else list(self.recipe.get("stages") or {})

    def stage(self, name: str) -> dict:
        if name not in (st := self.recipe.get("stages") or {}):
            near = difflib.get_close_matches(name, list(st), n=2)
            raise _bad(f"없는 단계: {name}" + (f" — 가까운 이름: {', '.join(near)}" if near else "") + f" (단계: {', '.join(st)})",
                       "명령 줄의 단계 이름", "input_invalid", f"pmodel run {near[0]}" if near else "pmodel status")
        return st[name]


@dataclass
class RunPlan:
    stage: str
    run_id: str
    tool: str
    command: str
    params: dict
    origin: dict[str, str]
    source_review: dict | None
    outputs: dict[str, str]
    inputs: dict[str, str]
    run_key: str
    base_key: str
    components: dict
    executor: str
    kind: str | None
    sealed_tier: str | None
    alerts: list[Problem] = field(default_factory=list)
    skipped: str | None = None          # 건너뜀 이유(enabled_by) — 그 밖의 필드는 비어 있을 수 있음
    input_tiers: dict[str, str] = field(default_factory=dict)
    sample_inputs: dict[str, str] = field(default_factory=dict)   # 표본 사슬로 푼 입력 → `<도구>/<이름>/<id12>`(S1)


def _bad(msg: str, where: str, code: str = "recipe_invalid", nxt: str = NXT) -> RecipeError:
    return RecipeError(Problem(code, msg, where, nxt))


def _read(p: Path, kind: str) -> Any:
    try:
        return tomllib.loads(p.read_text(encoding="utf-8")) if kind == "toml" else (yaml.safe_load(p.read_text(encoding="utf-8")) or {})
    except (OSError, tomllib.TOMLDecodeError, yaml.YAMLError) as e:
        raise _bad(f"읽지 못함 — {e}", str(p)) from e


def cfg_get(cfg: Mapping, dotted: str, *default: Any) -> Any:
    """점 경로 값. 없으면 KeyError — default 를 주면 그것."""
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, Mapping) or part not in node:
            if default:
                return default[0]
            raise KeyError(dotted)
        node = node[part]
    return node


def _leaves(d: Any, at: str, tag: str) -> dict[str, str]:
    if not isinstance(d, Mapping) or not d:
        return {at: tag}
    return {k2: v2 for k, v in d.items() for k2, v2 in _leaves(v, f"{at}.{k}" if at else str(k), tag).items()}


def combine_config(parts: Sequence[tuple[str, Mapping]]) -> tuple[dict, dict[str, str], list[tuple[str, str, str]]]:
    """`config.yaml` ⊕ `config/*.yaml`(이름 순) 깊이 합침 — 순수 함수(ingest shim 이 같은 규칙의 사본을 씀, ingest.md §22.1). parts = [(파일 이름, 문서)].
    매핑끼리는 재귀(키 집합이 겹치지 않을 때만), 그 밖이 두 파일에 있으면 겹침. → (합친 설정, 잎 점 경로 → `config:<파일>`, [(점 경로, 먼저 파일, 나중 파일)])."""
    merged, where, dups = {}, {}, []

    def go(dst: dict, src: Mapping, at: str, name: str) -> None:
        for k, v in src.items():
            p = f"{at}.{k}" if at else str(k)
            if k not in dst:
                dst[k] = copy.deepcopy(v)
                where.update(_leaves(v, p, f"config:{name}"))
            elif isinstance(dst[k], dict) and isinstance(v, Mapping):
                go(dst[k], v, p, name)
            else:
                dups.append((p, next((w for q, w in where.items() if q == p or q.startswith(p + ".")), "?").removeprefix("config:"), name))

    for name, doc in parts:
        go(merged, doc or {}, "", name)
    return merged, where, dups


def read_base_config(rdir: Path) -> dict:
    """`config.yaml` ⊕ `config/*.yaml`(config.local 제외) 합친 값 — 설정 파일을 직접 읽는 도구·시험·스크립트용(겹치면 ConfigError)."""
    parts = [(p.name, _read(p, "yaml")) for p in (rdir / "config.yaml", *sorted((rdir / "config").glob("*.yaml"))) if p.is_file()]
    merged, _, dups = combine_config(parts)
    if dups:
        raise ConfigError(f"설정 키 {dups[0][0]} 가 {dups[0][1]} 와 {dups[0][2]} 두 파일에 있음")
    return merged


def merge_config(base: Mapping, local: Mapping, base_origin: Mapping[str, str] | None = None) -> tuple[dict, dict[str, str]]:
    """config.local.yaml 은 config.yaml 에 있는 키의 값만 바꾼다(dict 는 재귀, list·스칼라는 치환, `~키` 삭제 없음).
    돌려주는 origin = 잎 점 경로 → `config` | `config_local`."""
    origin: dict[str, str] = {}
    probs: list[Problem] = []

    def go(b: Mapping, loc: Mapping, at: str) -> dict:
        out = {}
        for k, v in b.items():
            p = f"{at}.{k}" if at else str(k)
            if k not in loc:
                out[k] = v
                origin.update(_leaves(v, p, "config"))
            elif isinstance(v, Mapping) and isinstance(loc[k], Mapping):
                out[k] = go(v, loc[k], p)
            else:
                out[k] = loc[k]
                origin.update(_leaves(loc[k], p, "config_local"))
        for k in (k for k in loc if k not in b):
            p, near = f"{at}.{k}" if at else str(k), difflib.get_close_matches(str(k), [str(x) for x in b], n=1)
            why = " — `~키` 삭제는 받지 않음(값 변경만)" if str(k).startswith("~") else (f" — {near[0]!r} 인가?" if near else "")
            probs.append(Problem("config_unknown_key", f"config.local.yaml 의 {p} 는 config.yaml 에 없는 키{why}", f"config.local.yaml {p}", NXT))
        return out

    merged = go(base or {}, local or {}, "")
    if probs:
        raise RecipeError(probs)
    return merged, {k: (base_origin or {}).get(k, v) if v == "config" else v for k, v in origin.items()}      # 잎의 파일 이름은 logs 용(plan.origin 은 그대로 config)


def _recipe_problems(doc: Any, where: str, tools: Mapping, cfg: Mapping | None = None) -> list[Problem]:
    def bad(m: str) -> Problem:
        return Problem("recipe_invalid", m, where, NXT)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("stages"), Mapping):
        return [bad("recipe.yaml 에 stages 표가 없음")]
    out = [bad(f"모르는 최상위 키 {k!r}") for k in doc if k not in RECIPE_TOP]
    opened: dict[str, str] = {}
    for sname, st in doc["stages"].items():
        at = f"stages.{sname}"
        if not isinstance(st, Mapping):
            out.append(bad(f"{at} 가 표가 아님"))
            continue
        decl = tools.get(st.get("tool"))
        out += [bad(f"{at}: 모르는 키 {k!r} (아는 키: {', '.join(STAGE_KEYS)})") for k in st if k not in STAGE_KEYS]
        out += [bad(f"{at}.kind = {st.get('kind')!r} ∉ {{{', '.join(STAGE_KINDS)}}}")] if st.get("kind") not in (None, *STAGE_KINDS) else []
        if (t := st.get("opens_sealed")) is not None:
            why = (f"∉ {{{', '.join(access.SEALED)}}}" if t not in access.SEALED else f"이 tier 를 여는 단계는 하나뿐({opened[t]} 이 이미 엶)"
                   if t in opened else "final_heldout 은 kind: report 단계만 엶" if t == "final_heldout" and st.get("kind") != "report" else "")
            out += [bad(f"{at}.opens_sealed = {t!r}: {why}")] if why else []
            opened.setdefault(t, sname)
        out += [bad(f"{at}.sample_only = {st['sample_only']!r} — true 또는 false")] if "sample_only" in st and type(st["sample_only"]) is not bool else []
        if decl is not None and st.get("command") not in decl.commands:
            out.append(bad(f"{at}.command = {st.get('command')!r} 가 도구 {decl.name} 의 commands({', '.join(decl.commands)})에 없음"))
        runs = st.get("runs")
        if not isinstance(runs, list) or not runs:
            out.append(bad(f"{at}.runs 는 비지 않은 목록"))
            continue
        ids = [r.get("id") for r in runs if isinstance(r, Mapping)]
        out += [bad(f"{at}: run id 중복 {i!r}") for i in sorted({i for i in ids if ids.count(i) > 1}, key=str)]
        for r in runs:
            if not isinstance(r, Mapping) or not isinstance(r.get("id"), str) or not r["id"]:
                out.append(bad(f"{at}: run 마 id(문자열)가 있어야 함"))
                continue
            out += [bad(f"{at} 의 run {r['id']}: 모르는 키 {k!r}") for k in r if k not in RUN_KEYS]
            out += [bad(f"{at} 의 run {r['id']}: {k} 는 표") for k in ("params_from_config", "consumes", "params_from_art", "outputs")
                    if k in r and not isinstance(r[k], Mapping)]
            if "sample_from_config" in r and (not isinstance(k := r["sample_from_config"], str) or (cfg is not None and cfg_get(cfg, k, _MISSING) is _MISSING)):
                out.append(bad(f"{at} 의 run {r['id']}: sample_from_config = {r['sample_from_config']!r} — config.yaml 에 있는 점 경로 키여야 함"))
            if decl is not None and isinstance(r.get("consumes") or {}, Mapping):
                out += [bad(m) for m in consume_problems(decl, st.get("command"), r.get("consumes") or {}, f"{at} 의 run {r['id']}")]
    return out


def consume_problems(decl: spec.ToolDecl, command: str | None, cons: Mapping, at: str) -> list[str]:
    """레시피 consumes 가 그 명령의 [[consumes]] 와 맞나(S2 목록·S4 명령별) — 필수 ⊆ 키 ⊆ 그 명령이 받는 역할."""
    took = {c.role: c for c in decl.consume_decls if c.takes(command)}
    need, other = {c.role for c in took.values() if c.required}, {c.role for c in decl.consume_decls} - set(took)
    out = [f"{at}: consumes.{k} — 도구 {decl.name} 의 명령 {command} 은 이 입력을 받지 않음(그 [[consumes]].commands 밖)" for k in cons if k in other]
    if set(cons) - set(took) - other or need - set(cons):
        out.append(f"{at}: consumes 키 {sorted(cons)} — 필수 {sorted(need)} ⊆ 키 ⊆ 도구 {decl.name} 의 명령 {command} 이 받는 역할 {sorted(took)}")
    for k, v in cons.items():
        if k in took and took[k].many and not (isinstance(v, list) and v and all(isinstance(x, str) for x in v) and len(set(v)) == len(v)):
            out.append(f"{at}: consumes.{k} 는 참조 목록([ref, …], 비지 않고 같은 참조 두 번 없이 — [[consumes]].many = true)")
        elif k in took and not took[k].many and not isinstance(v, str):
            out.append(f"{at}: consumes.{k} 는 참조 하나 — 목록은 [[consumes]].many = true 인 역할만")
    return out


def _nonstr_keys(d: Any, at: str) -> list[tuple[str, Any]]:
    if isinstance(d, list):
        return [x for i, v in enumerate(d) for x in _nonstr_keys(v, f"{at}[{i}]")]
    if not isinstance(d, Mapping):
        return []
    return [x for k, v in d.items() for x in ([(at or ".", k)] if not isinstance(k, str) else _nonstr_keys(v, f"{at}.{k}".lstrip(".")))]


def load_bundle(settings: config.Settings, *, recipe: str | None = None) -> RecipeBundle:
    """묶음 로드 — 모든 spine 진입점이 이것을 먼저 부른다(outdated 가 스키마보다 먼저)."""
    if settings.config_file is None or not (name := recipe or settings.recipe):
        raise _bad("저장소 루트·레시피를 정할 수 없음 — pmodel.toml(recipe 키)을 찾지 못함", "pmodel.toml",
                   nxt="저장소 루트에서 `cp pmodel.toml.example pmodel.toml`")
    root = Path(settings.config_file).parent
    rdir = Path(name) if "/" in name else root / "recipes" / name
    files = {"config": rdir / "config.yaml", "config_local": rdir / "config.local.yaml", "recipe": rdir / "recipe.yaml",
             "sources": rdir / "sources.toml", "gates": rdir / "gates.toml"}
    if not files["recipe"].is_file():
        raise _bad(f"레시피가 없음: {files['recipe']}", "pmodel.toml recipe")
    for p in sorted((rdir / "config").glob("*.yaml")):      # 나눈 설정 — `config/` 밖의 다른 yaml 은 읽지 않음(ingest.md §22.1)
        files[f"config/{p.name}"] = p
    docs = {k: (_read(p, "toml" if p.suffix == ".toml" else "yaml") if p.is_file() else {}) for k, p in files.items()}
    if bad := [Problem("config_invalid" if n.startswith("config") else "recipe_invalid", f"키 {k!r} 가 문자열이 아님 — YAML 1.1 은 on·off·yes·no 를 참·거짓으로 읽음(따옴표로 감쌈)",
                       f"{files[n]} {at}", NXT) for n, d in docs.items() for at, k in _nonstr_keys(d, "")]:
        raise RecipeError(bad)                       # 조용히 다른 키가 되는 것을 로드 때 막는다
    rules = outdated.load_rules(rdir)                                        # ① 규칙 표 먼저, 스키마 검사보다 먼저
    if old := [p for k, d in docs.items() if isinstance(d, Mapping)
               for p in outdated.check(d, scope="config" if k.startswith("config") else k, where=str(files[k]), rules=rules)]:
        raise outdated.OutdatedKeyError(old)
    base, base_origin, dups = combine_config([("config.yaml", docs["config"]), *((k[7:], d) for k, d in docs.items() if k.startswith("config/"))])
    if dups:
        raise RecipeError([Problem("config_duplicate_key", f"설정 키 {p} 가 {a} 와 {b} 두 파일에 있음", f"{rdir}/config/{b}", NXT) for p, a, b in dups])
    cfg, origin = merge_config(base, docs["config_local"], base_origin)             # ②
    tools: dict[str, spec.ToolDecl] = {}
    types = spec.default_registry()
    for st in (docs["recipe"].get("stages") or {}).values() if isinstance(docs["recipe"], Mapping) else ():
        if isinstance(t := st.get("tool") if isinstance(st, Mapping) else None, str) and t not in tools:
            if not (p := root / "tools" / t / "tool.toml").is_file():
                raise _bad(f"도구 {t} 의 tool.toml 이 없음: {p}", "recipe.yaml 의 tool 이름·저장소", "tool_not_found")
            try:
                tools[t] = spec.load_tool(p, types, strict=True)
            except ConfigError as e:
                raise _bad(str(e), str(p)) from e
    docs["recipe"], eprobs = eachmodel.expand(docs["recipe"], cfg, str(files["recipe"]))   # ②-b each_model → 정적 run(없으면 그대로)
    if eprobs:
        raise RecipeError(eprobs)
    if probs := _recipe_problems(docs["recipe"], str(files["recipe"]), tools, cfg):   # ③
        raise RecipeError(probs)
    try:
        src = config.load_sources(files["sources"], strict=True) if files["sources"].is_file() else None    # ④
    except ConfigError as e:
        raise _bad(str(e), str(files["sources"])) from e
    gs = gates.load_gates(files["gates"], config=cfg, recipe=docs["recipe"], tools=tools)                # ⑥
    bundle = RecipeBundle(root, rdir, cfg, origin, docs["recipe"], src, gs, types, tools, settings, rules)
    flows.activate(bundle)
    return bundle


def run_key(components: Mapping) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(components)).hexdigest()


def key_params(params: Mapping, decl: spec.ToolDecl) -> dict:
    """run_key 에 넣는 파라미터. cache_ignore 는 항상 빼고, 표본 전용 파라미터는 표본 없는 실행에서만 뺀다(§5.18.6 E3).
    본문(resolved_config)은 도구가 그대로 둔다 — 이 함수는 실행 키만 바꾼다."""
    drop = set(decl.cache_ignore)
    if all(params.get(k) is None for k in SAMPLE_KEYS):
        drop.update(decl.sample_only_params)
    return {k: v for k, v in params.items() if k not in drop}


def sample_option(decl: spec.ToolDecl) -> str | None:
    """그 도구가 받는 표본 옵션(안내 글자 — §A5, D2-0191 ①). 없으면 None."""
    smp = "--sample files:<N>" + ("[,rows:<M>]" if decl.sample_rows else "")
    return next((o for k, o in (("limit", "--limit <N>"), ("sample", smp)) if k in decl.parameters), None)


def sample_args(decl: spec.ToolDecl, sample: dict | None, limit: int | None, again: str | None = None) -> dict:
    """표본 실행 인자 → 도구 파라미터. 도구 [parameters] 에 그 키가 없으면 sample_not_supported(조용히 무시하지 않음).
    `again` = 다시 낼 명령 머리 — 도구가 다른 표본 옵션을 받으면 그 옵션을 붙인 줄을 다음 명령으로."""
    if bad := [k for k, v in (("sample", sample), ("limit", limit)) if v is not None and k not in decl.parameters]:
        msg, at = f"도구 {decl.name} — 받지 않는 옵션: --{bad[0]}([parameters] 에 {bad[0]} 없음)", "명령 줄의 --sample/--limit"
        if (opt := sample_option(decl)) is None:
            raise RecipeError(Problem("sample_not_supported", msg, at, "옵션 없이 같은 명령"))
        raise RecipeError(Problem("sample_not_supported", f"{msg} — 이 도구의 표본 옵션: {opt}", at,
                                  f"{again} {opt.partition('[')[0].replace('<N>', '1')}" if again else "옵션 없이 같은 명령", "other"))
    return {k: v for k, v in (("sample", sample), ("limit", limit)) if v is not None}


def sample_count(bundle: RecipeBundle, stage: str, run_id: str) -> int:
    """run 의 표본 수(§5.18.2) — `sample_from_config` 가 가리키는 config 값: 정수 N 이면 N, 표 목록이면 원소마다 count 의 합. 키가 없거나 null 이면 1."""
    key = next((r.get("sample_from_config") for r in bundle.stage(stage)["runs"] if r["id"] == run_id), None)
    v = cfg_get(bundle.config, key, None) if key else None
    n = sum(x["count"] for x in v) if isinstance(v, list) and v and all(isinstance(x, Mapping) and type(x.get("count")) is int for x in v) else v
    if v is not None and not (type(n) is int and n >= 1):
        raise _bad(f"stages.{stage} 의 run {run_id}: sample_from_config = {key} 의 값 {v!r} — 1 이상 정수이거나 정수 count 를 가진 표의 목록이어야 함",
                   str(bundle.recipe_dir / "config.yaml"))
    return 1 if v is None else n


def plan_stage(bundle: RecipeBundle, stage: str, *, sample: dict | None, limit: int | None, run_ids: list[str] | None,
               accept_risk: Any, chain: tuple[frozenset, dict] | None = None) -> list[RunPlan]:
    """단계의 run 마다 계획(파라미터·입력 해석·run_key). 레시피·참조 오류는 예외, 꺼진 run 은 skipped 로.
    `chain` = 표본 사슬 안에서 상류 run 의 base_key 를 다시 셈(표본 인자 없이 표본 입력 규칙으로 — S1, 안에서만 씀)."""
    st = bundle.stage(stage)
    decl = bundle.tools[st["tool"]]
    where = str(bundle.recipe_dir / "recipe.yaml")
    runs = st["runs"]
    if run_ids and (unknown := [i for i in run_ids if i not in [r["id"] for r in runs]]):
        raise _bad(f"단계 {stage} 에 없는 실행: {', '.join(unknown)} (실행: {', '.join(r['id'] for r in runs)})", where)
    if st.get("opens_sealed") and (sample is not None or limit is not None):     # 표본도 봉인 문항을 본다 — 되돌릴 수 없음(D2-0145 ③)
        ids = [d.id for d in decisions.load(bundle.recipe_dir) if d.kind == "open_sealed" and d.refs.get("stage") == stage]
        raise _bad(f"단계 {stage} — 표본 실행을 받지 않는 봉인 시험 단계: {spec.kn('tier', st['opens_sealed'])}", "명령 줄의 --sample/--limit",
                   "sealed_sample_refused", f"pmodel run {stage} --open-sealed {ids[-1]}" if ids else "pmodel decide")
    smp = sample_args(decl, sample, limit, f"pmodel run {stage}" + "".join(f" --run {i}" for i in run_ids or []))
    purpose = (bundle.config.get("project") or {}).get("purpose", "")
    rn = f"recipes/{bundle.recipe_dir.name}"
    rfix = f"{rn}/config.local.yaml 의 project.purpose · {rn}/sources.toml 의 그 원천"
    ex = executor.choose(bundle, stage).kind
    kw = {"consumer_is_sample": sample is not None or limit is not None or chain is not None, "accept_risk": accept_risk, "stage": stage,
          "action": st.get("kind") or "resolve"}   # report·serve 단계는 그 경로로 차단(§5.5 네 경로)
    top = chain is None      # 사람이 낸 표본 실행 자체(상류 base_key 다시 셈이 아님)
    chain = chain or (frozenset({stage}), {}) if kw["consumer_is_sample"] else None
    out = []
    for r in runs:
        if run_ids and r["id"] not in run_ids:
            continue
        at = f"stages.{stage} 의 run {r['id']}"
        params, origin, review, alerts = {}, {}, None, []
        given = [*(r.get("params_from_config") or {}), *(r.get("consumes") or {}), *(r.get("params_from_art") or {})]
        if "enabled_by" in r:
            en = config.run_enable(decl, cfg_get(bundle.config, r["enabled_by"], None), given, enabled_by=r["enabled_by"], recipe=where, stage=stage, run_id=r["id"],
                                   forced=bool(run_ids))
            if en.problems:
                raise RecipeError([Problem("recipe_invalid", x, where, NXT) for x in en.problems])
            if not en.run:
                out.append(RunPlan(stage, r["id"], decl.name, st["command"], {}, {}, None, dict(r.get("outputs") or {}), {},
                                   "", "", {}, ex, st.get("kind"), None, [], en.note))
                continue
            params.update(en.inject)
            origin.update(dict.fromkeys(en.inject, "recipe"))
        if (why := r.get(eachmodel.EMPTY)) is not None:      # each_model 목록이 비었음(미정) — 막지 않고 건너뜀으로
            out.append(RunPlan(stage, r["id"], decl.name, st["command"], {}, {}, None, dict(r.get("outputs") or {}), {}, "", "", {}, ex, st.get("kind"), None, [], why))
            continue
        if (key := r.get("source_entry")) is not None:
            if bundle.sources is None:
                raise _bad(f"{at}: source_entry 를 쓰는데 sources.toml 이 없음", where)
            try:
                p, o = config.source_entry_params(bundle.sources, key)
                review = config.source_review(bundle.sources, key)
            except ConfigError as e:
                raise _bad(f"{at}: {e}", str(bundle.recipe_dir / "sources.toml")) from e
            params, origin = {**params, **p}, {**origin, **o}
            if review.get("pending_human_decision"):
                alerts.append(Problem("rights_pending", f"{at}: 원천 {key} 의 권리가 사람 결정 전(pending_human_decision)",
                                      str(bundle.recipe_dir / "sources.toml"), "권리를 확정하면 false 로"))
        for pname, dotted in (r.get("params_from_config") or {}).items():
            try:
                params[pname] = cfg_get(bundle.config, dotted)
            except KeyError:
                raise _bad(f"{at}: params_from_config.{pname} = {dotted} 가 config.yaml 에 없음", where) from None
            under = [v for k, v in bundle.config_origin.items() if k == dotted or k.startswith(dotted + ".")]
            origin[pname] = "config_local" if "config_local" in under else "config"
        if (mm := r.get(eachmodel.MODEL)) is not None:      # each_model 이 펼친 run — 파라미터 model = 등록부 항목 + name·use(run_key 에 들어 선언 변경을 반영)
            if "model" not in decl.parameters:
                raise _bad(f"{at}: 도구 {decl.name} 의 [parameters] 에 model 이 없음 — each_model 은 파라미터 model 에 등록부 항목을 넣음", where)
            try:
                params["model"], origin["model"] = eachmodel.model_param(bundle.config, bundle.config_origin, mm)
            except ValueError as e:
                raise _bad(f"{at}: {e}", str(bundle.recipe_dir / "config.yaml")) from e
        msgs = config.check_run_outputs(decl, params, r.get("outputs") or {}, recipe=where, stage=stage, run_id=r["id"],
                                       command=st["command"])
        if key is not None:
            msgs += config.check_run_source(decl, bundle.sources, key, params, recipe=where, stage=stage, run_id=r["id"],
                                            types=bundle.types)
        if msgs:
            raise RecipeError([Problem("recipe_invalid", x, where, NXT) for x in msgs])
        rprobs = rights.purpose_problems(params.get("rights"), action=None, purpose=purpose, where=f"원천 {key} · 단계 {stage} · 실행 {r['id']}",
                                         fix=rfix) if key is not None else []
        inputs, tiers, cons, smi = {}, {}, r.get("consumes") or {}, {}
        if msgs := consume_problems(decl, st["command"], cons, at):
            raise RecipeError([Problem("recipe_invalid", x, where, NXT) for x in msgs])
        roles = {c.role: c for c in decl.consume_decls}
        # 전체 실행 승인을 받는 run(도구 [run].approval_param 을 레시피가 실음)의 표본은 승격된 전체 판을 먼저 —
        # 승인 검사가 표본과 전체 실행의 입력이 같기를 요구하므로(D2-0382). 승격 판이 없으면 표본 사슬 그대로.
        pf = top and chain is not None and decl.approval_param is not None and decl.approval_param in given
        resolved = _consume_inputs(bundle, cons, roles, kw, chain, smi, sample_option(decl), pf)
        for role, refs in cons.items():
            many, vals = roles[role].many, []
            for i, ref in enumerate(refs if roles[role].many else [refs]):
                k = f"{role}[{i}]" if many else role
                res = resolved[k]
                actual, expected = res.manifest.get("type"), roles[role].type
                if actual not in bundle.types.types or not bundle.types.is_a(actual, expected):
                    raise _bad(f"{at}.{role}: 입력 타입 {actual!r}, 기대 타입 {expected!r}", where, "input_invalid")
                if res.content_id in (inputs.get(f"{role}[{j}]") for j in range(i)):
                    raise _bad(f"{at}: consumes.{role} 의 두 참조가 같은 산출물 {res.content_id[:19]} — 하나만 둠", where)
                vals.append(resolver.art_param(res))
                inputs[k] = res.content_id
                try:
                    if (t := access.read_tier(res.path)) is not None:
                        tiers[k] = t
                except access.AccessDenied as e:      # 모양이 틀린 access.json 을 「봉인 아님」으로 치지 않음
                    raise _bad(f"{at}: 입력 {ref} — {e}", str(res.path), "ref_invalid") from e
                if (act := roles[role].action_for(st["command"])) is not None:
                    rprobs += rights.purpose_problems(res.manifest.get("rights"), action=act, purpose=purpose,
                                                      where=f"단계 {stage} · 실행 {r['id']} · 입력 {k}({ref})", fix=rfix)
            params[role], origin[role] = vals if many else vals[0], "art"
        for pname, expr in (r.get("params_from_art") or {}).items():
            ref, fld = resolver.split_field(expr)
            res = _input(bundle, ref, f"params_from_art.{pname}", kw, chain, smi, sample_option(decl), pf)
            params[pname], origin[pname] = resolver.field_of(res, fld), "art"
            inputs[f"params_from_art.{pname}"] = res.content_id
        if rprobs:
            raise RecipeError(rprobs)
        sealed = next((t for t in tiers.values() if t in access.SEALED), None)
        if sealed is not None and st.get("opens_sealed") != sealed:
            raise _bad(f"{at}: 입력이 봉인 tier {sealed} 인데 이 단계는 그 tier 를 열 수 없음(opens_sealed = {st.get('opens_sealed')})",
                       where, "sealed_stage_mismatch")
        params.update(smp)
        origin.update(dict.fromkeys(smp, "dotlist"))
        if decl.run_protocol is None:      # 알림은 where 가 화면에 없으므로 문서 자리를 message 에(§5.11.6 ③)
            alerts.append(Problem("tool_protocol_missing", f"단계 {stage} 의 실행 {r['id']} — 도구 {decl.name} — 단독 명령: docs/tools/{decl.name}.md 1절",
                                  f"docs/tools/{decl.name}.md 1절", ""))
        comp = {"rules": RUN_RULES_VERSION, "stage": stage, "run_id": r["id"], "tool": decl.name, "tool_version": decl.tool_version,
                "contract_version": decl.contract_version, "command": st["command"],
                "source_digest": tree_digest([bundle.root / p for p in decl.source_include], bundle.root),
                "params": key_params(params, decl), "inputs": inputs}
        base = {k: v for k, v in comp.items() if k != "inputs"}   # 「같은 명령·같은 설정」만 — 입력 판·자리는 뺌(§A11 S1b)
        base["params"] = {k: _ref_only(v) for k, v in comp["params"].items() if k not in SAMPLE_KEYS}
        out.append(RunPlan(stage, r["id"], decl.name, st["command"], params, origin, review, dict(r.get("outputs") or {}), inputs,
                           run_key(comp), run_key(base), comp, ex, st.get("kind"), sealed, alerts, None, tiers, smi))
    return out


def _ref_only(v: Any) -> Any:
    """art 참조 `{ref, content_id, path}` → ref 글자(깊이 무관) — base_key 용(S1b)."""
    if isinstance(v, dict):
        return v["ref"] if {"ref", "content_id", "path"} <= set(v) else {k: _ref_only(x) for k, x in v.items()}
    return [_ref_only(x) for x in v] if isinstance(v, list) else v


def _consume_inputs(
    bundle: RecipeBundle,
    cons: dict,
    roles: dict,
    kw: dict,
    chain: tuple | None,
    smi: dict,
    opt: str | None,
    prefer_full: bool = False,
) -> dict[str, resolver.Resolved]:
    """표본 우선으로 풀되 함께 받는 파생 입력의 부모가 현재 별칭이면 그 판을 함께 받는다.

    임의의 과거 부모를 찾아 붙이지 않는다. 현재 참조로 해석·철회 검사를 통과한 판만 후보이며,
    서로 맞는 표본 사슬과 전체 실행의 선택 규칙은 그대로 유지한다.
    """
    refs = {
        f"{role}[{i}]" if roles[role].many else role: ref
        for role, value in cons.items()
        for i, ref in enumerate(value if roles[role].many else [value])
    }
    chosen = {key: _input(bundle, ref, key, kw, chain, smi, opt, prefer_full) for key, ref in refs.items()}
    if chain is None or not smi:
        return chosen
    current = {}
    for key in smi.keys() & chosen.keys():
        try:
            current[key] = resolver.resolve(bundle.settings.output_dir, refs[key], **kw)
        except resolver.RefError:
            continue  # 별칭이 없는 표본 사슬도 유효하다. 선택한 입력의 철회 검사는 _input 에서 한다.
    for _ in range(len(current)):
        parents = {
            p["content_id"] for res in chosen.values() for p in res.manifest.get("parents", [])
        }
        changed = False
        for key, res in current.items():
            if (
                chosen[key].content_id != res.content_id
                and res.content_id in parents
                and chosen[key].content_id not in parents
            ):
                chosen[key] = res
                smi.pop(key, None)
                changed = True
        if not changed:
            break
    return chosen


def _input(bundle: RecipeBundle, ref: str, key: str, kw: dict, chain: tuple | None, smi: dict, opt: str | None,
           prefer_full: bool = False) -> resolver.Resolved:
    """입력 참조 하나 — 표본 실행이면 표본 사슬(S1 ①)을 먼저, 없으면 지금 규칙(②). 표본 판으로 푼 것은 smi 에 적음(화면·plan.json).
    표본 입력 거부 문구의 옵션 이름은 이 도구가 받는 표본 옵션 `opt`(manifest 공용 문구는 그대로 — §A5, D2-0191 ①)."""
    if prefer_full:      # 승인 받는 run 의 표본 — 지금 규칙(승격 판)이 풀리면 그것(D2-0382), 아니면 아래 표본 사슬
        try:
            return resolver.resolve(bundle.settings.output_dir, ref, **kw)
        except resolver.RefError as e:
            if e.code not in ("input_is_sample", "ref_unresolved"):
                raise
    if chain is not None and SAMPLE_CHAIN and (res := sample_upstream(bundle, ref, chain, kw)) is not None:
        smi[key] = "/".join(res.path.parts[-3:])
        return res
    try:
        return resolver.resolve(bundle.settings.output_dir, ref, **kw)
    except resolver.RefError as e:
        if e.code != "input_is_sample":
            raise
        raise resolver.RefError([replace(p, message=p.message.replace("`--sample`", f"`{opt}`") if opt else p.message.split(" 표본으로 끝까지")[0])
                                 for p in e.problems]) from None


def sample_upstream(bundle: RecipeBundle, ref: str, chain: tuple[frozenset, dict], kw: dict) -> resolver.Resolved | None:
    """S1 ① — 표본 실행의 입력: 그 이름을 내는 레시피 run 에서, 지금 레시피로 다시 센 base_key 와 같은 마지막 **완료** 표본 attempt 의
    그 역할 산출물. 없으면 None(② 지금 규칙 — 승격 별칭). 상류 base_key 도 표본 사슬로 셈(chain = 지난 단계·찾은 것 기억).
    철회 차단(조상까지)은 지금 규칙 그대로 — 막히면 예외(조용히 다른 판을 고르지 않음)."""
    seen, memo = chain
    if ref not in memo:
        memo[ref] = None
        memo[ref] = _sample_find(bundle, resolver.parse_ref(ref), ref, seen, memo)
    if (res := memo[ref]) is not None and (probs := registry.guard(bundle.settings.output_dir, [res.content_id], action=kw["action"],
                                                                   accept_risk=kw["accept_risk"], stage=kw["stage"])):
        raise resolver.UpstreamRevoked([Problem(p.code, f"{ref}: {p.message}", p.where, p.next) for p in probs])
    return res


def _sample_find(bundle: RecipeBundle, r: resolver.ArtRef, ref: str, seen: frozenset, memo: dict) -> resolver.Resolved | None:
    out = bundle.settings.output_dir
    for s, st in (bundle.recipe.get("stages") or {}).items():
        for run in (st.get("runs") or []) if st.get("tool") == r.tool and s not in seen else []:
            if (role := next((k for k, v in (run.get("outputs") or {}).items() if v == r.name), None)) is None:
                continue
            try:
                base = plan_stage(bundle, s, sample=None, limit=None, run_ids=[run["id"]], accept_risk=None, chain=(seen | {s}, memo))[0].base_key
                rd = out / "_runs" / s / run["id"]
                a = next((a for a in reversed(executor.Executor.detect(rd).attempts) if executor.is_sample_plan(a.plan)
                          and a.plan.get("base_key") == base and executor.attempt_complete(out, a.dir)), None)
                v = (executor.read_record(rd / "status.sample.json") or {}).get(role) if a is not None else None
                m = read_manifest(d := out.joinpath(*Path(v).parts[-3:])) if isinstance(v, str) else None
            except (PmodelError, ManifestError):     # 상류를 지금 계획할 수 없거나 기록이 깨짐 → 그 후보는 없는 것(② 로)
                continue
            if m is not None:
                resolver.test_knobs_guard(ref, d)    # 표지 있는 표본 판은 ② 로 가지 않고 그대로 거부(S6)
                return resolver.Resolved(ref, m["content_id"], d, m)
    return None


def producer_stage(bundle: RecipeBundle, tool: str, name: str) -> str | None:
    """그 도구·이름을 outputs 에 적은 단계 — 「먼저 할 단계」 안내용."""
    return next((s for s, st in (bundle.recipe.get("stages") or {}).items() if st.get("tool") == tool
                 and any(name in (r.get("outputs") or {}).values() for r in st.get("runs") or [])), None)

