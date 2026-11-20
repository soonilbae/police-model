# ruff: noqa: T201, PLC0415 — CLI 는 화면 출력이 일이다; 무거운 모듈은 하위 명령 안에서 늦게 import
"""CLI — `python -m pmodel_ingest register …` (tool.toml entry = pmodel_ingest.cli:main).

정식 경로: spine 이 레시피를 해석해 `{params, source_review}` 를 넘긴다 → `register --params <file.json>`(산출물의
`resolved_config.yaml` 도 그대로 받는다 — 같은 실행을 다시 하는 명령, 같은 내용이면 같은 content_id).
개발 경로 `register --recipe recipes/police [--source law …]` 는 **spine 실행기(`pmodel run register`)의 대역(shim)**이다:
recipe.yaml 의 register 단계 run 마다 — enabled_by(config `sources.use.*`)가 true 인 것만, source_entry 의 sources.toml
원천 항목을 params 로 옮기고, params_from_config 의 config 값(convert.amend_tags·sources.use.admrul_history_versions)을
넣고, outputs 의 이름을 쓴다. YAML 은 들여쓰기 블록의 스칼라만 읽는 최소 판독기로 읽는다(PyYAML 무의존).
spine 실행기가 생기면 이 경로를 지운다.
종료코드: tool.toml [errors] 의 exit(precheck·경로 문제 2, 실행·postcheck 실패 1), 성공 0.
상태는 `<out>/_runs/register/<source>/status.json`(error_type = tool.toml [errors] 이름). `--precheck-only` 는 쓰지 않는다.
실행 문맥(실제 명령 줄·레시피 sha·경로와 출처·층 표기·재실행 명령)은 산출물의 `logs/run_context.json`.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import sys
import time
import tomllib
import traceback
from pathlib import Path
from typing import Any

from . import __version__, chunkerr
from .errors import exit_code, recovery

RIGHT_ACTIONS = ("download", "store", "train", "evaluate", "rag_index", "serve_output", "distribute",
                 "serve_passage", "cross_border_process", "release_weights")
# pmodel.toml 규약 — spine pmodel_core.config 와 같은 동작(도구는 spine 을 import 하지 않으므로 동작만 맞춤)
CONFIG_FILENAME = "pmodel.toml"
CONFIG_ENV = "PMODEL_CONFIG"
PATH_KEYS = {"corpus_dir": ("PMODEL_CORPUS", "corpus"), "output_dir": ("PMODEL_OUTPUT", "output"),
             "work_dir": ("PMODEL_WORK", "work")}
KNOWN_KEYS = frozenset(PATH_KEYS) | {"recipe"}
# spine 이 받는 키 중 shim 이 처리하지 않는 것 — 없어도 되고, 있어도 오류가 아님(spine config.py OTHER_KEYS 에서 recipe 만 뺀 것).
# spine 과 같은 집합인지는 tests/test_ingest_pmodel_toml_keys.py 가 spine 상수와 대조해 고정한다.
_SPINE_TOLERATED_KEYS = frozenset({"images", "hosts", "endpoints", "env_file"})


class CliError(Exception):
    """사용자가 고칠 수 있는 문제 — traceback 없이 「무엇이 / 어떻게」 한 줄 + 종료코드."""

    def __init__(self, error: str, message: str) -> None:
        super().__init__(message)
        self.error, self.message = error, message


# ── 경로(pmodel.toml) ──────────────────────────────────────────────────
def find_config() -> Path | None:
    explicit = os.environ.get(CONFIG_ENV, "").strip()
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_file():
            raise CliError("paths_unknown", f"{CONFIG_ENV} 가 가리키는 파일이 없다: {p} — {CONFIG_ENV} 를 지우거나 "
                                            "올바른 pmodel.toml 경로로 바꾼다")
        return p.resolve()
    d = Path.cwd().resolve()
    for cand in (d, *d.parents):
        if (cand / CONFIG_FILENAME).is_file():
            return cand / CONFIG_FILENAME
    return None


def read_config(p: Path) -> dict[str, Any]:
    try:
        doc = tomllib.loads(p.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise CliError("paths_unknown", f"{p} 를 읽지 못했다 — TOML 문법: {e}") from e
    unknown = sorted(set(doc) - KNOWN_KEYS - _SPINE_TOLERATED_KEYS)
    if unknown:
        raise CliError("paths_unknown", f"{p}: 모르는 키 {', '.join(unknown)} — 아는 키: "
                                        f"{', '.join(sorted(KNOWN_KEYS))}. 오타를 고친다(모르는 키는 무시하지 않는다)")
    for k in PATH_KEYS:
        if k in doc and (not isinstance(doc[k], str) or not doc[k].strip()):
            raise CliError("paths_unknown", f"{p}: {k} 는 비어 있지 않은 문자열이어야 한다 (값 {doc[k]!r})")
    return doc


def resolve_dirs(args: argparse.Namespace, need: tuple[str, ...] = ("corpus_dir", "output_dir")
                 ) -> tuple[dict[str, Path], dict[str, str], Path | None]:
    """경로: 인자(--corpus-dir·--out) → env(PMODEL_CORPUS·PMODEL_OUTPUT) → pmodel.toml → pmodel.toml 옆 기본값.

    반환: (경로, 출처, pmodel.toml 기준 디렉터리). 모르면 「cp pmodel.toml.example pmodel.toml」 안내와 함께 멈춘다.
    """
    cfg = find_config()
    doc = read_config(cfg) if cfg is not None else {}
    base = cfg.parent if cfg is not None else None
    flags = {"corpus_dir": getattr(args, "corpus_dir", None), "output_dir": getattr(args, "out", None)}
    vals: dict[str, Path] = {}
    origins: dict[str, str] = {}
    missing: list[str] = []
    for key in need:
        env_name, default = PATH_KEYS[key]
        if flags.get(key):
            vals[key], origins[key] = Path(flags[key]).expanduser().resolve(), "인자"
        elif os.environ.get(env_name, "").strip():
            vals[key], origins[key] = Path(os.environ[env_name]).expanduser().resolve(), f"env {env_name}"
        elif key in doc:
            p = Path(doc[key]).expanduser()
            vals[key], origins[key] = (p if p.is_absolute() else base / p).resolve(), f"pmodel.toml ({cfg})"  # type: ignore[operator]
        elif base is not None:
            vals[key], origins[key] = (base / default).resolve(), f"기본값(pmodel.toml 옆 {default}/)"
        else:
            missing.append(key)
    if missing:
        raise CliError("paths_unknown", f"{'·'.join(missing)} 를 모른다 — pmodel.toml 을 찾지 못했다(현재 디렉터리와 그 위, "
                                        f"env {CONFIG_ENV}). 저장소 루트에서 `cp pmodel.toml.example pmodel.toml` 하거나 "
                                        "--corpus-dir·--out 를 준다")
    return vals, origins, base


# ── 레시피 shim(spine 대역) ─────────────────────────────────────────────
def yaml_scalars(path: Path) -> dict[tuple[str, ...], str]:
    """config.yaml 의 들여쓰기 블록 매핑에서 스칼라만 (키 경로 → 값) 으로. 목록·흐름 매핑은 건너뛴다(shim 전용)."""
    out: dict[tuple[str, ...], str] = {}
    if not path.is_file():
        return out
    stack: list[tuple[int, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip() or line.lstrip().startswith("- ") or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, _, val = line.strip().partition(":")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        val = val.strip()
        if not val:
            stack.append((indent, key.strip()))
        elif not val.startswith(("{", "[")):
            out[(*[k for _, k in stack], key.strip())] = val.strip("'\"")
    return out


def yaml_key_paths(path: Path) -> list[tuple[str, ...]]:
    """블록 매핑의 모든 키 경로(값이 매핑인 키 포함, 원천 순서). 목록 원소 줄은 건너뛴다(shim 전용)."""
    out: list[tuple[str, ...]] = []
    if not path.is_file():
        return out
    stack: list[tuple[int, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip() or line.lstrip().startswith("- ") or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, _, val = line.strip().partition(":")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        out.append((*[k for _, k in stack], key.strip()))
        if not val.strip():
            stack.append((indent, key.strip()))
    return out


def config_files(recipe_dir: Path) -> list[tuple[Path, str]]:
    """설정 파일 층(ingest.md §22.1 — spine 로더와 같은 규칙): `config.yaml` ⊕ `config/*.yaml`(이름 순) — [(경로, origin 표기)]. config.local.yaml 은 따로(마지막, 덮음).
    origin = `config`(config.yaml)·`config:<파일 이름>`(config/*.yaml) — logs 에만 쓰고 정체(resolved_config)에는 안 들어감. `config/` 밖의 다른 yaml 은 읽지 않음."""
    out = [(recipe_dir / "config.yaml", "config")]
    d = recipe_dir / "config"
    if d.is_dir():
        out += [(p, f"config:{p.name}") for p in sorted(d.glob("*.yaml"))]
    return out


def check_config_duplicates(recipe_dir: Path) -> None:
    """같은 키 경로(잎, 또는 잎을 가진 매핑과 그 잎)가 두 파일에서 정의되면 거부(config_duplicate_key — spine 로더와 같은 규칙, ingest.md §22.1).
    매핑이 두 파일에 걸치는 것은 키 집합이 겹치지 않을 때뿐(예 `sources` — `use` 만 공통 파일)."""
    seen: list[tuple[str, set[tuple[str, ...]], set[tuple[str, ...]]]] = []   # (이름, 모든 키 경로, 잎 경로)
    for p, _lay in config_files(recipe_dir):
        paths = yaml_key_paths(p)
        allp = set(paths)
        leaves = {k for k in allp if not any(o != k and o[: len(k)] == k for o in allp)}
        for name, other_all, other_leaves in seen:
            dup = sorted((leaves & other_all) | (other_leaves & allp))
            if dup:
                raise CliError("param_invalid", f"config_duplicate_key: 같은 키가 두 설정 파일에 있다 — {name} 과 {p.name}: {'.'.join(dup[0])}"
                                                " — 한 키는 한 파일에만 둔다(ingest.md §22.1)")
        seen.append((p.name, allp, leaves))


def check_config_local(recipe_dir: Path) -> None:
    """config.local.yaml 의 키는 config.yaml·config/*.yaml 에 있는 키만(설계 §6.6 — 없는 키·오타는 무시하지 않고 거부). 값의 검사는 precheck."""
    local = recipe_dir / "config.local.yaml"
    if not local.is_file():
        return
    known = {k for p, _l in config_files(recipe_dir) for k in yaml_key_paths(p)}
    dotted = sorted(".".join(k) for k in known)
    bad = [k for k in yaml_key_paths(local) if k not in known]
    if bad:
        lines = []
        for k in bad:
            d = ".".join(k)
            near = difflib.get_close_matches(d, dotted, n=2, cutoff=0.75)
            lines.append(f"{d}" + (f" (비슷한 키: {', '.join(near)})" if near else ""))
        raise CliError("param_invalid", f"{local} 에 config.yaml 에 없는 키가 있다: {'; '.join(lines)} — 오타를 고치거나 "
                                        "줄을 지운다(없는 키는 무시하지 않고 거부, 설계 §6.6). 값을 바꿀 수 있는 키는 config.yaml 에 있는 것뿐")


def yaml_flow_list(path: Path) -> dict[tuple[str, ...], list[str]]:
    """config.yaml 에서 흐름 목록([A, B, C] 꼴) 값만 (키 경로 → 항목 목록) 으로(shim 전용)."""
    import re as _re
    out: dict[tuple[str, ...], list[str]] = {}
    if not path.is_file():
        return out
    stack: list[tuple[int, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip() or line.lstrip().startswith("- ") or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, _, val = line.strip().partition(":")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        val = val.strip()
        if not val:
            stack.append((indent, key.strip()))
        elif val.startswith("[") and val.endswith("]"):
            items = [s.strip().strip("'\"") for s in _re.split(r",\s*", val[1:-1].strip()) if s.strip()]
            out[(*[k for _, k in stack], key.strip())] = items
    return out


def config_value(recipe_dir: Path, *keys: str) -> tuple[str | list[str] | None, str]:
    """config.yaml → config.local.yaml(덮음) 순으로 키 경로 하나의 스칼라·흐름목록과 그 층(origin: config·config_local·tool_default).
    흐름 목록([A, B]) 이면 list[str] 을 반환하고, 스칼라면 str 을 반환한다. 없으면 None·"tool_default" 를 반환한다."""
    val: str | list[str] | None = None
    layer = "tool_default"
    for p, lay in (*config_files(recipe_dir), (recipe_dir / "config.local.yaml", "config_local")):
        v: str | list[str] | None = yaml_scalars(p).get(tuple(keys))
        if v is None:
            v = yaml_flow_list(p).get(tuple(keys))
        if v is not None:
            val, layer = v, lay
    return val, layer


#: (원천, 파라미터) → 그 값이 온 config/<파일>.yaml 이름 — 운영자 안내문 전용(origin 의 층 이름은 manifest 규칙의 고정 집합이라 파일 이름을 못 실음)
ORIGIN_FILES: dict[tuple[str, str], str] = {}


def _where_file(where: dict[str, str], layer: str, source: str = "", param: str = "") -> str:
    """운영자가 고칠 설정 파일 이름 — config/*.yaml 에서 온 값이면 `config/<파일>`."""
    f = ORIGIN_FILES.get((source, param))
    return f"config/{f}" if f and layer == "config" else where.get(layer, "config.yaml")


def recipe_runs(recipe_dir: Path) -> list[dict[str, Any]]:
    """recipe.yaml 의 `stages.register.runs` 목록 — id·enabled_by·source_entry·params_from_config·outputs(shim 전용 최소 판독기).

    들여쓰기 블록만 읽는다: `- id: …` 가 run 하나를 열고, 그 아래 스칼라와 한 단계 중첩 매핑(params_from_config·outputs).
    """
    p = recipe_dir / "recipe.yaml"
    if not p.is_file():
        raise CliError("param_invalid", f"레시피 디렉터리에 recipe.yaml 이 없다: {recipe_dir} — --recipe recipes/police 처럼 준다")
    runs: list[dict[str, Any]] = []
    reg_indent = runs_indent = None
    cur: dict[str, Any] | None = None
    sub: str | None = None
    sub_indent = 0
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        body = line.strip()
        if reg_indent is None:
            if body == "register:":
                reg_indent = indent
            continue
        if indent <= reg_indent:
            break  # register 단계 끝
        if runs_indent is None:
            if body == "runs:":
                runs_indent = indent
            continue
        if indent <= runs_indent:
            break
        if body.startswith("- "):
            cur = {"params_from_config": {}, "outputs": {}}
            runs.append(cur)
            sub = None
            body = body[2:].strip()
            indent += 2
        if cur is None or ":" not in body:
            continue
        key, _, val = body.partition(":")
        key, val = key.strip(), val.strip().strip("'\"")
        if sub is not None and indent > sub_indent:
            cur[sub][key] = val
            continue
        sub = None
        if not val:
            sub, sub_indent = key, indent
            cur.setdefault(key, {})
        else:
            cur[key] = val
    return runs


def _sources(recipe_dir: Path) -> dict[str, Any]:
    st = recipe_dir / "sources.toml"
    if not st.is_file():
        raise CliError("param_invalid", f"레시피 디렉터리에 sources.toml 이 없다: {recipe_dir} — --recipe recipes/police 처럼 준다")
    return tomllib.loads(st.read_text(encoding="utf-8"))


SOURCE_PASSTHROUGH = ("attachments", "join", "origin_method", "origin_model", "qa_id_fields", "out_of_scope_subsets",
                      "review", "origin_parts", "third_party_excerpt", "register_only_subsets", "split_index",
                      "meta_index", "language_index", "language_script_subsets", "record_exclusions")   # 판 11 language_index(§16.4)·판 12 language_script_subsets(§17.5)·판 15 record_exclusions(§21.1) — spine config.SOURCE_PASSTHROUGH 와 같은 목록(사본)


def params_from_run(recipe_dir: Path, run: dict[str, Any], *, register_only: bool = False
                    ) -> tuple[dict[str, Any], dict[str, str]]:
    """recipe 의 run 하나 → (params, origin). spine 의 source_entry·params_from_config 해석을 흉내(설계 §6.6).
    register_only = enabled_by 값이 "register_only"(spine R6) — 레시피가 아니라 이 해석 단계가 파라미터를 넣는다."""
    reg = _sources(recipe_dir)
    source = run.get("source_entry") or run.get("id")
    e = reg.get(source)
    if not isinstance(e, dict):
        keys = sorted(k for k, v in reg.items() if isinstance(v, dict))
        raise CliError("param_invalid", f"sources.toml 에 원천 `{source}` 가 없다 — 적히지 않은 원천은 쓸 수 없다(D2-0034). "
                                        f"sources.toml 의 원천 키: {', '.join(keys)}")
    p: dict[str, Any] = {
        "source": source, "adapter": e.get("adapter"), "inputs": list(e.get("location") or []),
        "rights": {a: e[a] for a in RIGHT_ACTIONS if a in e},
        "id_fields": list(e.get("id_fields") or []),
    }
    origin = {k: "recipe" for k in p}
    # 있을 때만 같은 이름으로 옮기는 키 — spine pmodel_core.config.SOURCE_PASSTHROUGH 와 같은 규칙(R3, D2-0061)
    for k in SOURCE_PASSTHROUGH:
        if k in e:
            p[k], origin[k] = e[k], "recipe"
    pfc = run.get("params_from_config") or {}
    if "register_only" in pfc:   # §12.8 ③·spine R6: register_only 는 spine 만 넣음
        raise CliError("param_invalid", f"recipe.yaml 의 run {run.get('id')} 이 params_from_config 로 register_only 를 준다 — "
                                        "register_only 는 spine 이 enabled_by 값(\"register_only\")에서 넣는 파라미터라 레시피가 "
                                        "직접 줄 수 없다. 그 줄을 지우고 config.yaml 의 켜기 키를 register_only 로 둔다")
    for param, dotted in pfc.items():
        val, layer = config_value(recipe_dir, *dotted.split("."))
        if isinstance(val, str) and val.strip().lower() in ("null", "~"):   # config 의 `키: null` — 최소 판독기는 글자로 읽으므로 여기서 값 없음으로
            val = None
        p[param] = val
        if layer.startswith("config:"):   # config/<파일>.yaml 층 — manifest 규칙의 origin 층 이름은 config(고정 집합)이라 층만 적고 파일 이름은 안내용 표에
            ORIGIN_FILES[(source, param)] = layer.split(":", 1)[1]
            layer = "config"
        origin[param] = layer
    if register_only:
        p["register_only"], origin["register_only"] = True, "config"   # enabled_by 의 config 값에서
    # spine R5: origin_method ∈ {llm_permitted, llm_assisted} 인 QA 원천을 run 이 쓰면 원천 항목에 review 필수
    from .params import PRODUCES_QA

    if e.get("adapter") in PRODUCES_QA and e.get("origin_method") in ("llm_permitted", "llm_assisted") and "review" not in e:
        raise CliError("param_invalid", f"sources.toml [{source}] 은 origin_method = {e.get('origin_method')} 인 QA 원천인데 "
                                        "review(검수 수준 {level, by, coverage}) 가 없다 — 원천 문서(데이터 설명서)의 검수 절차를 "
                                        "보고 그 원천 항목에 review 를 적는다(모르면 level = \"none\", by = \"unknown\")")
    return p, origin


def source_review_of(recipe_dir: Path, source: str) -> dict[str, Any]:
    """resolved_config 최상위 source_review — sources.toml 원천 항목의 권리 확정 여부 그대로(§2.2). 실행할 때마다 다시 읽는다."""
    e = _sources(recipe_dir).get(source) or {}
    if not isinstance(e.get("pending_human_decision"), bool):
        raise CliError("param_invalid", f"{recipe_dir / 'sources.toml'} 의 [{source}] 에 pending_human_decision(true|false) 이 "
                                        f"{'없다' if 'pending_human_decision' not in e else '참·거짓 값이 아니다'} — 모든 원천 항목에 "
                                        "필수(권리가 사람 결정으로 확정됐는지). 확정됐으면 false, 초안이면 true 를 적는다")
    basis = e.get("basis")
    return {"source": source, "pending_human_decision": e.get("pending_human_decision"),
            "basis": list(basis) if isinstance(basis, list) else basis}


def plan_from_recipe(recipe_dir: Path, wanted: list[str] | None) -> list[tuple[dict[str, Any], bool]]:
    """돌릴 (run, register_only) — recipe.yaml register 의 run 중 enabled_by 값이 true(실행) 또는 register_only(실행하되 등록만,
    spine R6)인 것. 그 밖의 값은 건너뜀. `--source` 로 직접 지정하면 false 도 「주의」하고 돌리지만 register_only 를 넘지는 않음."""
    _sources(recipe_dir)
    check_config_duplicates(recipe_dir)
    check_config_local(recipe_dir)
    runs = recipe_runs(recipe_dir)
    by_id = {r.get("id"): r for r in runs}
    if wanted:
        unknown = [w for w in wanted if w not in by_id]
        if unknown:
            reg = _sources(recipe_dir)
            keys = sorted(k for k, v in reg.items() if isinstance(v, dict))
            raise CliError("param_invalid",
                           f"--source {', '.join(unknown)}: recipe.yaml 의 register 단계에 그 run 이 없다. "
                           f"돌릴 수 있는 원천: {', '.join(by_id)} (sources.toml 의 원천 키: {', '.join(keys)}). "
                           "어댑터가 없는 원천(aihub_* 등)은 이 판에서 돌릴 수 없다")
        chosen = []
        for r in (by_id[w] for w in wanted):
            val, _ = config_value(recipe_dir, *str(r.get("enabled_by", "")).split("."))
            v = str(val).lower() if val is not None else ""
            if v == "register_only":
                print(f"   {r['id']}: {r.get('enabled_by')} = register_only — 등록만 한다(--source 로 지정해도 넘지 않음)")
            elif v != "true":
                print(f"   주의: {r['id']} 는 {r.get('enabled_by')} = {val if val is not None else '없음'} 이지만 "
                      "--source 로 지정했으므로 돌린다")
            chosen.append((r, v == "register_only"))
        return chosen
    chosen = []
    for r in runs:
        val, _ = config_value(recipe_dir, *str(r.get("enabled_by", "")).split("."))
        v = str(val).lower() if val is not None else ""
        if v not in ("true", "register_only"):
            why = "꺼짐" if v in ("false", "") else "실행하는 값은 true·register_only 뿐(recipe.yaml enabled_by)"
            print(f"   {r.get('id')}: {why}({r.get('enabled_by')} = {val if val is not None else '없음'}) — 건너뜀")
            continue
        chosen.append((r, v == "register_only"))
    return chosen


def load_params_file(path: Path) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """params JSON, `{params, source_review}` 꾸러미, 또는 산출물의 resolved_config.yaml(머리 주석 + JSON 본문)."""
    p, review, _outs = load_params_bundle(path)
    return p, review


def load_params_bundle(path: Path) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, str]]:
    """load_params_file + spine 꾸러미(spine.md §5.4 `{bundle_version, params, source_review?, origin, recipe, outputs: {역할: 이름}, stage, run_id}`)의
    산출물 이름 `outputs`(raw·text·qa → 이름). 꾸러미가 아니면 빈 dict."""
    if not path.is_file():
        raise CliError("param_invalid", f"--params 파일이 없다: {path}")
    text = path.read_text(encoding="utf-8")
    try:
        body = json.loads("".join(ln for ln in text.splitlines(True) if not ln.lstrip().startswith("#")))
    except json.JSONDecodeError as e:
        raise CliError("param_invalid", f"--params 를 JSON 으로 읽지 못했다: {path} — {e}") from e
    if isinstance(body, dict) and isinstance(body.get("params"), dict):
        outs = body.get("outputs")
        return body["params"], body.get("source_review"), ({str(k): str(v) for k, v in outs.items()} if isinstance(outs, dict) else {})
    return body, None, {}


def recovery_for(error: str, params_file: str | None) -> str:
    """회복 안내. --params 단독 실행에서 값 문제면 레시피가 아니라 그 파일을 가리킨다(값을 준 곳을 고친다)."""
    if params_file and error in ("param_invalid", "param_not_applicable", "rights_unknown_action"):
        return (f"--params 로 준 파일의 그 키를 고칩니다: {params_file} (레시피를 거치지 않은 단독 실행. "
                "그 파일이 산출물의 resolved_config.yaml 이면 그 산출물을 만든 레시피 값 — recipes/<이름>/ — 을 고쳐 다시 돌립니다)")
    return recovery(error)


# ── status.json ────────────────────────────────────────────────────────
def status_name(sample: Any) -> str:
    """표본 실행은 status.sample.json(§12.4 — 지금 쓰는 전체 산출물의 status.json 을 덮지 않음)."""
    return "status.sample.json" if sample else "status.json"


def write_status(out: Path, source: str, doc: dict[str, Any], name: str = "status.json", run_dir: Path | None = None) -> None:
    d = run_dir if run_dir is not None else out / "_runs" / "register" / source
    try:
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass  # output 에 쓸 수 없는 경우 — 화면 보고가 전부(output_not_writable)


#: 실행 끝 줄(계약 판 10 §15.4)의 문안 — 정본은 packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml `[screen.run]` 의
#: sample_rows·sample_files·register_only. 이 도구는 spine 패키지에 의존하지 않으므로 사본을 두고 시험(tests/unit/test_hf_impl_selfcheck.py)이
#: 글자 그대로 대조한다.
SCREEN_RUN = {
    "sample_rows": "      표본 실행({shape}): 읽은 {read} / 전체 {total} 행(고른 파일 {files_sampled}/{files_located}개) — 전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨) — {status}",
    "sample_files": "      표본 실행({shape}): 파일 {files_sampled}/{files_located}개, 읽은 {read} 행 — 전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨) — {status}",
    "register_only": "      등록만 — 문서·기록 0건(원본 목록에만 올림)",
    "language_register_only": "      언어 거름 — 허용 언어 밖이라 등록만: {n}건(기록을 내지 않고 원본 목록에만)",
    "sample_estimate": "      전체 실행 예상(표본에서 환산): 시간 약 {wall}초(후검사 포함, 기동·사전 점검 {fixed}초)",
    "sample_estimate_unreliable": "      (이 예상은 표본이 작아 믿기 어렵습니다 — 읽은 행 {read}개·변하는 몫 {var}초. 원천별 권장 표본은 README 표)",
}

#: 판 15(D2-0276 §21.4) 하한 규칙 — 읽은 레코드가 이보다 적거나 변동 몫(단계 시간 − 고정 몫의 합)이 이보다 짧으면 예상이 믿기 어려움
RELIABLE_MIN_RECORDS = 1000
RELIABLE_MIN_VARIABLE_SECONDS = 1.0


def estimate_basis(raw_dir: Path | None, *dirs: Path | None) -> tuple[int | None, float]:
    """(표본의 읽은 레코드 수, 변동 몫 합 = Σ단계 max(단계 시간 − extrapolated_full.fixed_seconds, 0)) — measures.json 에서. 읽지 못하면 (None, 0)."""
    read = None
    var = 0.0
    for d in (raw_dir, *dirs):
        if d is None:
            continue
        try:
            m = json.loads((d / "measures.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d is raw_dir:
            read = (m.get("ingest.sample") or {}).get("records_read")
        ex = m.get("ingest.extrapolated_full")
        if isinstance(ex, dict):
            var += max(float(m.get("ingest.wall_seconds") or 0.0) - float(ex.get("fixed_seconds") or 0.0), 0.0)
    return read, var


def estimate_reliable(read: int | None, var: float) -> bool:
    return read is not None and read >= RELIABLE_MIN_RECORDS and var >= RELIABLE_MIN_VARIABLE_SECONDS


def sample_shape_text(sample: dict[str, Any] | None, typed: str | None = None) -> str:
    """끝 줄의 <꼴> — sample 파라미터를 되돌린 정규형 하나(files|fraction 먼저, 그다음 rows. 예 `rows:7,files:2` → `files:2,rows:7`).
    spine runner._sample_text 와 같은 문자열(ingest.md §15.4, D2-0253 ④). typed(친 글자)는 쓰지 않는다 — 옛 호출부 호환용 자리."""
    s = sample or {}
    return ",".join(f"{'rows' if k == 'rows_per_file' else k}:{s[k]}" for k in ("files", "fraction", "rows_per_file") if k in s)


def end_screen_lines(params: Any, raw_dir: Path | None, status_path: Path, typed: str | None, *, text_dir: Path | None = None,
                     qa_dir: Path | None = None, status_doc: dict[str, Any] | None = None) -> list[str]:
    """실행 끝 문장(§15.4·판 11 §16.5) — 표본 실행이면 sample_rows(records_in_sampled_files 가 있을 때) 또는 sample_files, 등록만이면 register_only,
    `ingest.records_language_register_only` 가 null 이 아니면 language_register_only(qa 산출물 값, qa 가 없으면 text — 표본·전체 모두),
    표본 실행이면 상태 파일의 run_estimate·timings.outside_stage_seconds 로 sample_estimate(숫자는 정수).
    표본 값은 raw 산출물 measures.json 의 `ingest.sample`(공용 이름 규약 <도구>.sample)에서."""
    lines: list[str] = []
    if params.sample and raw_dir is not None:
        try:
            smp = json.loads((raw_dir / "measures.json").read_text(encoding="utf-8")).get("ingest.sample") or {}
        except (OSError, ValueError):
            smp = {}
        need = ("files_sampled", "files_located", "records_read")
        if all(smp.get(k) is not None for k in need):
            vals = {"shape": sample_shape_text(params.sample, typed), "read": smp["records_read"],
                    "files_sampled": smp["files_sampled"], "files_located": smp["files_located"], "status": str(status_path)}
            if smp.get("records_in_sampled_files") is not None:
                lines.append(SCREEN_RUN["sample_rows"].format(total=smp["records_in_sampled_files"], **vals))
            else:
                lines.append(SCREEN_RUN["sample_files"].format(**vals))
    if params.register_only:
        lines.append(SCREEN_RUN["register_only"])
    for d in (qa_dir, text_dir):   # 판 11: qa 가 있으면 qa 산출물 값, 없으면 text 산출물 값 — null 이면 내지 않음
        if d is None:
            continue
        try:
            n = json.loads((d / "measures.json").read_text(encoding="utf-8")).get("ingest.records_language_register_only")
        except (OSError, ValueError):
            n = None
        if n is not None:
            lines.append(SCREEN_RUN["language_register_only"].format(n=n))
            break
    ex = (status_doc or {}).get("run_estimate")
    fixed = ((status_doc or {}).get("timings") or {}).get("outside_stage_seconds")
    if params.sample and isinstance(ex, dict) and ex.get("wall_seconds") is not None and fixed is not None:
        lines.append(SCREEN_RUN["sample_estimate"].format(wall=round(ex["wall_seconds"]), fixed=round(fixed)))
        if ex.get("reliable") is False:   # 판 15(D2-0276): 표본이 작아 예상을 믿기 어려움 — 값은 숨기지 않고 한 줄 덧붙임
            read, var = estimate_basis(raw_dir, text_dir, qa_dir)
            lines.append(SCREEN_RUN["sample_estimate_unreliable"].format(read=read if read is not None else 0, var=f"{var:.1f}"))
    return lines


def run_timings(res: Any, timings: dict[str, float], seconds: float, sampled: bool) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """run 상태 파일의 `timings`·`run_estimate`(계약 판 11 §16.3 — 감사 RP21 로 `fixed_seconds`→`outside_stage_seconds`, `extrapolated_full`→`run_estimate`; measures 쪽 이름은 그대로) — 산출물 밖(측정이 후검사보다 뒤라 measures.json 에 못 넣음).
    timings = {raw|text|qa: {stage_seconds(그 산출물의 ingest.wall_seconds), postcheck_seconds(그 산출물 후검사 시간)}, outside_stage_seconds(= seconds − Σ(둘))}.
    이번 실행에서 새로 만들지 않은(재사용) 산출물은 두 칸 null — 이번 실행이 쓴 시간이 아니라서. run_estimate(표본 실행만) =
    {wall_seconds = outside_stage_seconds + Σ_단계(그 단계 measures 의 extrapolated_full.wall_seconds + postcheck_seconds × multiplier), 메모리 칸 없음(판 12 §17.2)}."""
    out: dict[str, Any] = {}
    ex_wall = 0.0
    spent = 0.0
    for role, d in (("raw", res.raw_dir), ("text", res.text_dir), ("qa", res.qa_dir)):
        if d is None:
            continue
        fresh = not res.cached.get(role, False)
        try:
            m = json.loads((d / "measures.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            m = {}
        stage = round(float(m.get("ingest.wall_seconds") or 0.0), 1) if fresh else None
        pc = round(float(timings.get(f"{role}_postcheck_seconds") or 0.0), 1) if fresh else None
        out[role] = {"stage_seconds": stage, "postcheck_seconds": pc}
        spent += (stage or 0.0) + (pc or 0.0)
        ex = m.get("ingest.extrapolated_full")
        if sampled and isinstance(ex, dict):
            mult = float(ex.get("multiplier") or 1.0)
            if ex.get("basis") == "bytes_parse_rows_build":   # 판 15: 후검사는 원천을 다시 통째로 읽으므로 짓기 몫(행 비) 배율이 아니라 바이트 비
                br = float(((m.get("ingest.sample") or {}).get("byte_ratio")) or 0.0)
                mult = 1.0 / br if br > 0 else mult
            ex_wall += float(ex.get("wall_seconds") or 0.0) + (pc or 0.0) * mult
    fixed = round(max(0.0, seconds - spent), 1)
    out["outside_stage_seconds"] = fixed
    if not sampled:
        return out, None
    read, var = estimate_basis(res.raw_dir, res.text_dir, res.qa_dir)
    return out, {"wall_seconds": round(fixed + ex_wall, 1), "reliable": estimate_reliable(read, var)}


def failure_doc(state: str, failures: list[dict[str, Any]]) -> dict[str, Any]:
    """status.json 규약(tool.toml [errors] 머리 주석): precheck 실패면 error_type = "precheck", failures[].error = 이름."""
    return {"state": state, "error_type": "precheck",
            "exit_code": 2,  # precheck 실패는 종료코드 2(ingest.md §2.5) — 항목의 오류 이름과 무관
            "failures": failures}


def completion_line(src: str, roles: dict[str, str], cached: dict[str, bool], how: dict[str, str], secs: float) -> str:
    """완료 줄 — 재사용/새로 만든 수를 먼저, 역할마다 자리와 캐시 조회의 이유(keyindex.lookup 의 사람 말 그대로)."""
    n, reused = len(roles), sum(1 for k in roles if cached.get(k))
    made = n - reused
    head = (f"재사용 {reused}/{n}(새로 만든 것 없음)" if made == 0 else
            f"새로 만듦 {made}/{n}(재사용 없음)" if reused == 0 else f"재사용 {reused}/{n} · 새로 만듦 {made}/{n}")
    t = f"{secs:.1f}초" if secs < 10 else f"{secs:.0f}초"
    # 이유는 keyindex 의 사람 말 그대로 — 못 찾은 이유(MISS_*)는 「… — 새로 만듦」으로 끝나므로 재사용일 때만 머리를 붙인다
    body = "\n".join(f"   {k} = {v} — {('재사용: ' if cached.get(k) else '') + how.get(k, '')}" for k, v in roles.items())
    return f"완료 {src}: {head} ({t})\n{body}"


# ── 명령 ────────────────────────────────────────────────────────────────
def _argv(args: argparse.Namespace) -> list[str]:
    """실제 명령 줄(run_context.argv) — 비밀 가림은 write_run_context 가 한다."""
    prog = Path(sys.argv[0]).name if sys.argv and sys.argv[0] else "pmodel-ingest"
    head = ["python", "-m", "pmodel_ingest"] if prog in ("__main__.py", "-m", "-c", "") else [prog]
    return head + list(getattr(args, "_argv", []) or [])


def _fetch_first(raw_params: dict[str, Any], corpus: Path, out: Path, src: str, st_name: str, run_dir: Path | None,
                 params_file: str | None) -> tuple[dict[str, Any] | None, int]:
    """판 19(§25) — 내려받기 명세가 있는 실행의 첫머리: 명세·권리·location 대조를 먼저 보고(받기 전에 멈출 것은 멈춤) 파일을 갖춘다.
    반환 (보고 | None, 끝 코드 — 0 이면 이어서 시작 전 검사). 파라미터 형식 오류는 여기서 멈추지 않고 시작 전 검사가 한꺼번에 알림."""
    from pydantic import ValidationError

    from . import checks, fetch
    from .params import RegisterParams

    try:
        p = RegisterParams.model_validate(raw_params)
    except ValidationError:
        return None, 0
    if p.fetch is None:
        return None, 0
    probs: list[tuple[str, str, str]] = []
    if p.adapter != "bench_items":
        probs.append(("params.adapter_applicability", "param_not_applicable", f"fetch 는 bench_items 만 — 지금 {p.adapter}"))
    if p.rights.download != "allow":
        probs.append(("rights.download_allowed", "rights_download_denied",
                      f"원천 {p.source} 에 내려받기 명세(fetch)가 있는데 권리 download = {p.rights.download}"))
    probs += [("inputs.fetch_covers", "input_schema_mismatch", m) for m in checks.fetch_cover_problems(p, corpus)]
    if probs:
        print("내려받기 전 검사 실패 — 받지 않는다:", *[f"  - [{i}] {m}" for i, _n, m in probs], sep="\n", file=sys.stderr)
        print(f"  → {recovery_for(probs[0][1], params_file)}", file=sys.stderr)
        doc = failure_doc("precheck_failed", [{"item": i, "error": n, "message": m, "recovery": recovery_for(n, params_file)} for i, n, m in probs])
        write_status(out, src, doc, st_name, run_dir)
        return None, int(doc["exit_code"])
    try:
        rep = fetch.ensure(p.fetch, corpus)
    except fetch.FetchError as e:
        print(f"실패({e.name}): {e.what}", *[f"  - {x}" for x in e.details[:20]], sep="\n", file=sys.stderr)
        print(f"  → {recovery(e.name)}", file=sys.stderr)
        write_status(out, src, {"state": "failed", "error_type": e.name, "exit_code": exit_code(e.name), "message": e.what,
                                "failures": e.details, "recovery": recovery(e.name)}, st_name, run_dir)
        return None, exit_code(e.name)
    print(f"   내려받기: {rep['repo']}@{rep['revision'][:12]} → corpus_dir/{rep['dest']} — 파일 {rep['files']} 중 받음 {rep['downloaded']}"
          f"({rep['bytes']:,} 바이트) · 이미 있음 {rep['reused']} · 기록 {rep['record']}", flush=True)
    return rep, 0


def cmd_register(args: argparse.Namespace) -> int:
    from . import checks, register

    dirs, origins, _base = resolve_dirs(args)
    corpus, out = dirs["corpus_dir"], dirs["output_dir"]
    print(f"pmodel-ingest {__version__}  corpus_dir={corpus} [{origins['corpus_dir']}]  "
          f"output_dir={out} [{origins['output_dir']}]")
    recipe_ref: dict[str, str] | None = None
    value_where: dict[str, dict[str, str]] = {}  # 원천 → 파라미터 → 운영자가 고칠 자리(파일·키)
    params_file: str | None = None
    # (params, source_review, origin, raw 이름, text 이름)
    plist: list[tuple[dict[str, Any], dict[str, Any] | None, dict[str, str], str | None, str | None, str | None]] = []
    if args.params:
        params_file = str(Path(args.params).expanduser().resolve())
        raw, review, bundle_outs = load_params_bundle(Path(args.params))
        plist.append((raw, review, {}, bundle_outs.get("raw"), bundle_outs.get("text"), bundle_outs.get("qa")))
    else:
        recipe = Path(args.recipe).expanduser()
        if not recipe.is_dir():
            raise CliError("param_invalid", f"레시피 디렉터리가 없다: {recipe} — --recipe recipes/police 처럼 준다")
        for run, reg_only in plan_from_recipe(recipe, args.source):
            p, origin = params_from_run(recipe, run, register_only=reg_only)
            outs = run.get("outputs") or {}
            plist.append((p, source_review_of(recipe, p["source"]), origin, outs.get("raw"), outs.get("text"), outs.get("qa")))
            where = {"config": "config.yaml", "config_local": "config.local.yaml", "tool_default": "config.yaml(값 없음)"}
            pfc = run.get("params_from_config") or {}
            value_where[p["source"]] = {
                k: (f"{_where_file(where, origin.get(k, ''), p['source'], k)} 의 {pfc[k]}" if k in pfc
                    else f"sources.toml [{p['source']}]") for k in p}
        ry = (recipe / "recipe.yaml").resolve()
        recipe_ref = {"path": str(ry), "sha256": hashlib.sha256(ry.read_bytes()).hexdigest()}
    if not plist:
        print("돌릴 원천이 없다(recipe 의 register run 이 모두 꺼짐).")
        return 0
    if args.sample:
        smp = parse_sample(args.sample)
        for raw_params, _r, origin, *_ in plist:
            if isinstance(raw_params, dict):
                raw_params["sample"] = smp
                origin["sample"] = "dotlist"   # 명령 줄 덮어쓰기 층
    rc = 0
    run_dir = Path(args.run_dir).expanduser() if getattr(args, "run_dir", None) else None
    for raw_params, review, origin, out_raw, out_text, out_qa in plist:
        src = str(raw_params.get("source")) if isinstance(raw_params, dict) else "unknown"
        st_name = status_name(raw_params.get("sample") if isinstance(raw_params, dict) else None)
        stem = src.replace("_", "-")  # 산출물 이름 문법(설계 §6.3): 원천 키의 _ → -
        raw_name = args.raw_name or out_raw or f"{stem}-raw"
        text_name = args.text_name or out_text or f"{stem}-text"
        qa_name = args.qa_name or out_qa or f"{stem}-qa"
        print(f"== ingest register: {src}", flush=True)
        t0 = time.time()
        fetched: dict[str, Any] | None = None
        if isinstance(raw_params, dict) and raw_params.get("fetch") and not args.precheck_only:   # 판 19(§25): 내려받기는 실행 첫머리(시작 전 검사가 파일을 읽으므로)
            fetched, frc = _fetch_first(raw_params, corpus, out, src, st_name, run_dir, params_file)
            if frc:
                rc = max(rc, frc)
                continue
        params, fail, info = checks.precheck(
            raw_params if isinstance(raw_params, dict) else {}, corpus, out, raw_name=raw_name, text_name=text_name,
            qa_name=qa_name,
            source_review=review,
            value_origin=(f"--params 파일 {params_file}" if params_file
                          else value_where.get(src) or "sources.toml·config.yaml·recipe.yaml"),
            create_output=not args.precheck_only, how_out=(pre_how := {}), run_dir=run_dir)
        for f in info:
            print(f"   {f.line()}")
        if fail or params is None:
            print("precheck 실패 — 시작하지 않는다:", *[f"  - {f.line()}" for f in fail], sep="\n", file=sys.stderr)
            print(f"  → {recovery_for(fail[0].error or 'internal_error', params_file)}", file=sys.stderr)
            doc = failure_doc("precheck_failed", [{"item": f.item, "error": f.error, "message": f.message,
                                                   "recovery": recovery_for(f.error or "internal_error", params_file)}
                                                  for f in fail])
            if not args.precheck_only:  # 시작 전 검사만은 status.json 을 만들거나 바꾸지 않는다(§2.5)
                write_status(out, src, doc, st_name, run_dir)
            rc = max(rc, doc["exit_code"])
            continue
        if args.precheck_only:
            print("precheck 통과(--precheck-only — status.json 은 바꾸지 않음)")
            continue
        workers = args.workers or params.num_workers or min(16, os.cpu_count() or 1)
        env = register.Env(
            corpus=corpus, out=out, raw_name=raw_name, text_name=text_name, qa_name=qa_name, workers=workers,
            stop_after_chunks=args.stop_after_chunks, argv=_argv(args), recipe=recipe_ref,
            # --params 단독 실행은 설정 해석을 거치지 않았으므로 전부 params_file(설계 §6.6 ⑧), shim 은 층 표기
            origin={k: ("params_file" if params_file else origin.get(k, "tool_default")) for k in params.model_dump()},
            paths={"corpus_dir": {"path": str(corpus), "origin": origins["corpus_dir"]},
                   "output_dir": {"path": str(out), "origin": origins["output_dir"]}},
            source_review=review, precheck_how=pre_how, run_dir=run_dir)
        write_status(out, src, {"state": "running", "error_type": None, "exit_code": None,
                                "notes": [f.line() for f in info]}, st_name, run_dir)
        try:
            res = register.run(params, env)
        except register.IngestError as e:
            print(f"실패({e.name}): {e.what}", *[f"  - {x}" for x in e.details[:40]], sep="\n", file=sys.stderr)
            print(f"  → {recovery(e.name)}", file=sys.stderr)
            write_status(out, src, {"state": "failed", "error_type": e.name, "exit_code": exit_code(e.name),
                                    "message": e.what, "failures": e.details, "recovery": recovery(e.name), **e.extra}, st_name, run_dir)
            rc = max(rc, exit_code(e.name))
            continue
        except Exception as e:  # noqa: BLE001 — 묶음 밖(병합·쓰기)의 예외: 쓰기 오류 둘은 이름으로, 그 밖은 화면엔 한 줄·traceback 은 status.json 에
            nm = chunkerr.classify(e)
            if nm == "internal_error":
                print(f"실패(internal_error): {type(e).__name__}: {e} — traceback 은 {out}/_runs/register/{src}/status.json",
                      file=sys.stderr)
            else:
                print(f"실패({nm}): {type(e).__name__}: {e}", f"  → {recovery(nm)}", sep="\n", file=sys.stderr)
            write_status(out, src, {"state": "failed", "error_type": nm, "exit_code": exit_code(nm),
                                    "message": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc(),
                                    "recovery": recovery(nm)}, st_name, run_dir)
            rc = max(rc, exit_code(nm))
            continue
        # 계약 판 5: 그 run 에서 생기는 역할의 키만(raw 는 언제나, text·qa 는 어댑터가 낼 때) — 내지 않는 역할은 null 로도 적지 않음
        made = {"raw": res.raw_dir, "text": res.text_dir, "qa": res.qa_dir}
        roles = {k: str(v) for k, v in made.items() if v is not None}
        status_roles = roles
        if run_dir is not None:   # protocol 1: status 에는 출력 루트 기준 상대경로 <도구>/<이름>/<id 12자>(spine.md §5.4) — 화면은 절대경로 그대로
            status_roles = {k: Path(v).resolve().relative_to(out.resolve()).as_posix() if Path(v).is_absolute() else v for k, v in roles.items()}
        # cached: 내는 역할마다 언제나 true(재사용)/false(새로 만듦) — 빈 dict 로 「처음」을 뜻하지 않는다
        cached = {k: bool(res.cached.get(k, False)) for k in roles}
        secs = time.time() - t0
        tm, extrap = run_timings(res, env.timings, round(secs, 1), bool(params.sample))
        done = {"state": "completed", "error_type": None, "exit_code": 0, **status_roles, "cached": cached, "seconds": round(secs, 1),
                "timings": tm, **({"run_estimate": extrap} if extrap is not None else {}), **({"fetch": fetched} if fetched is not None else {})}
        write_status(out, src, done, st_name, run_dir)
        print(completion_line(src, roles, cached, res.how, secs))
        for ln in end_screen_lines(params, res.raw_dir, (run_dir if run_dir is not None else out / "_runs" / "register" / src) / st_name, args.sample,
                                   text_dir=res.text_dir, qa_dir=res.qa_dir, status_doc=done):
            print(ln)
    return rc


def cmd_postcheck(args: argparse.Namespace) -> int:
    from . import checks

    art = Path(args.artifact)
    if not (art / "manifest.json").is_file():
        raise CliError("param_invalid", f"산출물이 아니다(manifest.json 없음): {art} — output/ingest/<이름>/<id>/ 를 준다 "
                                        "(지금 판 = 그 이름 디렉터리의 _versions.jsonl 에서 version 이 가장 큰 줄)")
    if args.raw:
        rm = Path(args.raw) / "manifest.json"
        if not rm.is_file():
            raise CliError("param_invalid", f"--raw 가 산출물이 아니다(manifest.json 없음): {args.raw} — --raw 를 빼면 "
                                            "text_jsonl 의 manifest.parents 로 찾는다")
        try:
            rman = json.loads(rm.read_text(encoding="utf-8"))
            aman = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            rman, aman = {}, {}
        rtype = rman.get("type")
        if rtype != "raw_files":
            raise CliError("param_invalid", f"--raw 에 {rtype} 산출물을 줬다: {args.raw} — raw_files 산출물"
                                            "(output/ingest/<원천>-raw/<id>)을 주거나 --raw 를 빼면 manifest.parents 로 찾는다")
        want = [p.get("content_id") for p in aman.get("parents", []) if p.get("role") == "raw"]
        if want and rman.get("content_id") not in want:
            raise CliError("param_invalid", f"--raw 가 이 text_jsonl 의 parent 가 아니다: {args.raw} "
                                            f"({rman.get('content_id')} ≠ parent {want[0]}) — --raw 를 빼면 "
                                            "manifest.parents 로 맞는 raw_files 를 찾는다")
    corpus = None
    if args.corpus_dir:
        corpus = Path(args.corpus_dir).expanduser().resolve()
        if not corpus.is_dir():
            raise CliError("paths_unknown", f"--corpus-dir 가 없다: {corpus} — 이 기계의 원천 위치를 준다")
    from ._vendor import manifest as M  # noqa: N812 — vendored manifest 관례(spine.md §3)

    # 먼저 바이트를 manifest files[] 와 대조 — 바뀐·잘린 파일을 이름으로 알리고, 깨진 샤드를 열다 traceback 이 나지 않게
    probs = M.verify_dir(art)
    used: dict[str, Path] = {}
    if not probs:
        try:
            probs = checks.postcheck(art, corpus=corpus, raw_dir=Path(args.raw) if args.raw else None, used_parents=used)
        except Exception as e:  # noqa: BLE001 — 읽기 예외(깨진 압축·JSON 등)는 검사 실패로 알린다(traceback 금지, §2.5)
            probs = [f"산출물을 읽지 못했다: {type(e).__name__}: {str(e)[:300]}"]
    # 어느 parent 로 대조했는지 한 줄(같은 이름 아래 판이 여럿이면 엉뚱한 판과 대조하지 않았는지 사람이 보게)
    if used:
        where = "  ".join(f"{k} = {v}" for k, v in used.items())
    elif (M.read_manifest(art) or {}).get("type") == "raw_files":
        where = "없음(raw_files 는 parent 가 없고 원천과 대조)"
    else:
        where = "정하지 못함(아래 문제 참고)"
    print(f"검사에 쓴 parent: {where}")
    for p in probs:
        print(f"  - {p.strip()}")
    if not probs:
        print("postcheck 통과")
        return 0
    # 단독 재검사 실패는 artifact_check_failed(register 문맥의 postcheck_failed 가 아님, ingest.md §2.5). status.json 은 쓰지 않음
    print(f"  → {recovery('artifact_check_failed')}")
    print(f"postcheck 실패 {len(probs)}건 (artifact_check_failed)", file=sys.stderr)
    return exit_code("artifact_check_failed")


def cmd_toolspec(args: argparse.Namespace) -> int:
    from .toolspec import compare, copies_diff, parameters_table, sync_copies, write_parameters

    if args.write:
        write_parameters(Path(args.tool_toml))
        print("tool.toml [parameters] 를 RegisterParams 에서 다시 만들었다")
        return 0
    if args.sync_copies:
        sync_copies(Path(args.tool_toml))
        print("errors.py·meaning.py 를 tool.toml 에서 다시 만들었다")
        return 0
    if args.check:
        diffs = compare(Path(args.tool_toml))
        for d in diffs:
            print(f"  - {d}")
        print("tool.toml [parameters] ↔ RegisterParams: " + ("같음" if not diffs else f"다름 {len(diffs)}"))
        cdiffs = copies_diff(Path(args.tool_toml))
        for d in cdiffs:
            print(f"  - {d}")
        print("tool.toml [errors]·[measures] ↔ 도구 안 사본: " + ("같음" if not cdiffs else f"다름 {len(cdiffs)}"))
        return 0 if not (diffs or cdiffs) else 1
    print(json.dumps(parameters_table(), ensure_ascii=False, indent=2))
    return 0


def parse_sample(v: str) -> dict[str, Any]:
    """`--sample files:N` · `fraction:p` · `rows:M` 또는 `files:N,rows:M` · `fraction:p,rows:M` → 파라미터 sample(§12.4·§14.4 — 꼴 검사는
    precheck params.sample_shape). rows 는 고른 파일마다 앞 M 레코드만 읽는 행 단위 표본(rows_per_file)."""
    out: dict[str, Any] = {}
    for part in v.split(","):
        mode, _, val = part.strip().partition(":")
        key = {"files": "files", "fraction": "fraction", "rows": "rows_per_file", "rows_per_file": "rows_per_file"}.get(mode)
        try:
            if key is None or key in out:
                raise ValueError(mode)
            out[key] = float(val) if key == "fraction" else int(val)
        except ValueError:
            raise CliError("param_invalid", f"--sample {v!r} — files:<정수 ≥ 1>·fraction:<0 초과 1 이하>·rows:<정수 ≥ 1> 로 주고 "
                                            "files|fraction 에 rows 를 붙일 수 있다(예 --sample files:200, --sample files:1,rows:2000)") from None
    return out


def _nonneg_int(v: str) -> int:
    try:
        n = int(v)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"정수가 아니다: {v!r}") from e
    if n < 0:
        raise argparse.ArgumentTypeError(f"0 이상이어야 한다(0 = 자동): {n}")
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pmodel-ingest", description="원천 등록·NFC·방언 v1 렌더·census (docs/tools/ingest.md)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("register", help="원천 하나(또는 레시피의 원천들) → raw_files + text_jsonl")
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("--params", help="spine 이 해석한 params JSON 파일, 또는 산출물의 resolved_config.yaml(같은 실행 다시)")
    g.add_argument("--recipe", help="(spine 대역) 레시피 디렉터리 — sources.toml 원천 항목 + config.yaml sources.use·convert.amend_tags")
    r.add_argument("--source", action="append", help="--recipe 와 함께: 원천 키(여러 번). 없으면 sources.use 가 true 이고 구현된 원천 전부")
    r.add_argument("--corpus-dir", help="원천 루트(없으면 env PMODEL_CORPUS → pmodel.toml corpus_dir)")
    r.add_argument("--out", help="output 루트 — 산출물은 <out>/ingest/<이름>/<id>/ (없으면 env PMODEL_OUTPUT → pmodel.toml output_dir)")
    r.add_argument("--run-dir", help="spine 실행 규약(spine.md §5.4)의 run 디렉터리 — status.json·by_key.jsonl 을 여기에 씀(없으면 <out>/_runs/register/<원천>/). "
                                     "주면 status 의 산출물 경로를 출력 루트 기준 상대경로 ingest/<이름>/<id 12자> 로 적음")
    r.add_argument("--precheck-only", action="store_true", help="시작 전 검사만(재사용될 완성본도 알려 줌)")
    r.add_argument("--workers", type=_nonneg_int, default=0,
                   help="병렬 워커 수. 기본 0 = 자동(min(16, CPU 수)). 결과(content_id)에는 영향이 없다")
    r.add_argument("--raw-name", help="raw_files 산출물 이름(기본 <source>-raw)")
    r.add_argument("--text-name", help="text_jsonl 산출물 이름(기본 <source>-text)")
    r.add_argument("--qa-name", help="qa_jsonl 산출물 이름(기본 <source>-qa, QA 어댑터만)")
    r.add_argument("--sample", help="표본 실행(§12.4·§14.4): files:N 또는 fraction:p, 행 단위는 ,rows:M 을 붙이거나 rows:M 만 — 산출물·status 가 따로(status.sample.json), 하류 전체 실행의 입력이 못 됨")
    r.add_argument("--stop-after-chunks", type=int, default=None, help=argparse.SUPPRESS)  # 재개 시험용
    r.set_defaults(func=cmd_register)
    pc = sub.add_parser("postcheck", help="확정된 산출물 하나를 다시 전수 검사")
    pc.add_argument("--artifact", required=True, help="output/ingest/<이름>/<id>/")
    pc.add_argument("--raw", help="text_jsonl 이면 parent raw_files 디렉터리(없으면 manifest.parents 로 찾음)")
    pc.add_argument("--corpus-dir", help="원천 루트(없으면 산출물의 logs/run_context.json → PMODEL_CORPUS → pmodel.toml)")
    pc.set_defaults(func=cmd_postcheck)
    ts = sub.add_parser("toolspec", help="RegisterParams → tool.toml [parameters] (생성·대조)")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true", help="tool.toml [parameters] 를 RegisterParams 에서 다시 씀(생성물)")
    ts.add_argument("--sync-copies", action="store_true", help=argparse.SUPPRESS)  # 개발용: tool.toml → errors.py·meaning.py
    ts.add_argument("--tool-toml", default=str(Path(__file__).resolve().parents[2] / "tool.toml"))
    ts.set_defaults(func=cmd_toolspec)
    args = ap.parse_args(argv)
    args._argv = list(sys.argv[1:] if argv is None else argv)
    try:
        return int(args.func(args))
    except CliError as e:
        print(f"실패({e.error}): {e.message}", file=sys.stderr)
        return exit_code(e.error)


if __name__ == "__main__":
    raise SystemExit(main())
