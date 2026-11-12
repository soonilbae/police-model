# SPDX-License-Identifier: Apache-2.0
"""each_model — config 모델 목록에서 레시피 run 을 펼치는 장치(설계 §6.6 `variants` 를 config 목록으로 만드는 것 · §5.0.5 ⑫ · ckpt.md §13.1 ⓐⓑ).
로드 때 한 번 펼쳐 정적 run 으로 만든다 — `each_model` 키가 없는 run 은 이 모듈이 한 글자도 바꾸지 않으므로 그 run_key·base_key 는 그대로다.
펼친 run: id = 이름의 `.` → `-` 한 것(갈래 이름), outputs 이름 = `<이름>.<갈래>`, 파라미터 `model` = 등록부 항목 + `name`·`use`(run_key 에 들어
모델 선언이 바뀌면 그 run 만 새 키). 모델 계열·크기는 모른다 — 이름과 등록부 항목만 다룬다(D2-0383)."""
from __future__ import annotations

import copy
import difflib
import re
from collections.abc import Mapping
from typing import Any

from . import config
from .errors import Problem
from .resolver import _REF

EACH = "each_model"
MODEL = "_model"        # 펼친 run 의 표지 {name, use, list} — plan_stage 가 파라미터 `model` 로 바꿈(레시피에 직접 쓰지 못함)
EMPTY = "_empty"        # 목록이 비어 아무 run 도 안 생긴 단계의 자리표시 run — 건너뜀 이유 글(미정은 막지 않는 알려진 공백)
REGISTRY = "base_model.models"
USES = ("candidate", "baseline", "primary", "generator")      # generator = 원격 끝점으로 글을 만드는 모델(생성 단계 — generation-common.md §G11 S-G7)
_VARIANT = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_MISS = object()
_ART = re.compile(r"art://\S+?@\S+?(?=[,}]|$)")


def _dig(cfg: Any, dotted: str) -> Any:
    for part in dotted.split("."):
        if not isinstance(cfg, Mapping) or part not in cfg:
            return _MISS
        cfg = cfg[part]
    return cfg


def _names(cfg: Mapping, key: str, bad: Any) -> list[str]:
    """목록 키의 값 → 이름들. 목록·문자열 하나(이름 간접 참조)·null(미정 = 빈 목록). 그 밖의 모양은 bad(메시지)."""
    v = _dig(cfg, key)
    if v is _MISS:
        bad(f"each_model.list = {key} 가 config.yaml 에 없는 키")
        return []
    if v is None:
        return []
    names = [v] if isinstance(v, str) else v
    if not isinstance(names, list) or not all(isinstance(x, str) and x for x in names) or len(set(names)) != len(names):
        bad(f"config {key} = {v!r} — 등록부 이름의 목록(같은 이름 두 번 없이)이거나 이름 하나여야 함")
        return []
    reg = _dig(cfg, REGISTRY)
    for n in names:
        if not isinstance(reg, Mapping) or not isinstance(reg.get(n), Mapping):
            near = difflib.get_close_matches(n, list(reg) if isinstance(reg, Mapping) else [], n=1)
            bad(f"config {key} 의 이름 {n!r} 가 모델 등록부({REGISTRY})에 없음" + (f" — {near[0]!r} 인가?" if near else "")
                + f". 등록부에 항목을 더하거나 {key} 에서 뺌")
    return names


def _vref(ref: Any, tool_names: Mapping[tuple[str, str], set[str]], variant: str, at: str, bad: Any) -> Any:
    """펼친 단계가 상류 펼친 산출을 이름만으로 가리키면 **같은 이름의 갈래**를 읽는다."""
    m = _REF.match(ref) if isinstance(ref, str) else None
    if m is None or (m[1], m[2]) not in tool_names:
        return ref
    if variant not in tool_names[m[1], m[2]]:
        bad(f"{at}: {ref} — 상류 단계가 이 모델 이름({variant})을 펼치지 않음(상류 each_model 목록에도 같은 이름이 있어야 함)")
        return ref
    return ref.replace(f"/{m[2]}@", f"/{m[2]}.{variant}@", 1)


def _rewire(refs: Mapping, produced: Mapping[tuple[str, str], set[str]], variant: str, at: str, bad: Any) -> dict:
    """consumes·params_from_art 의 참조를 같은 이름 갈래로 — 참조 목록과 `${art:<참조>,<필드>}` 식 안의 참조도."""
    def one(x: Any) -> Any:
        if isinstance(x, list):
            return [one(i) for i in x]
        return _ART.sub(lambda m: _vref(m[0], produced, variant, at, bad), x) if isinstance(x, str) else x
    return {a: one(ref) for a, ref in refs.items()}


def expand(doc: Any, cfg: Mapping, where: str) -> tuple[Any, list[Problem]]:
    """recipe 문서 → (each_model 을 펼친 문서, 문제들). each_model 이 없으면 같은 문서 객체를 그대로 돌려준다."""
    stages = doc.get("stages") if isinstance(doc, Mapping) else None
    runs_of = lambda st: [r for r in (st.get("runs") if isinstance(st, Mapping) else None) or [] if isinstance(r, Mapping)]  # noqa: E731
    if not isinstance(stages, Mapping):
        return doc, []
    probs: list[Problem] = []

    def bad(m: str) -> None:
        probs.append(Problem("recipe_invalid", m, where, "같은 명령"))

    for sname, st in stages.items():        # 내부 키는 each_model 이 없는 레시피에서도 거부 — `_empty` 로 run 을 조용히 건너뛰는 길을 막음
        for r in runs_of(st):
            if (k := next((k for k in (MODEL, EMPTY) if k in r), None)) is not None:
                bad(f"stages.{sname} 의 run {r.get('id')}: {k} 는 펼칠 때 spine 이 넣는 내부 키 — 레시피에 직접 쓰지 않음")
    if not any(EACH in r for st in stages.values() for r in runs_of(st)):
        return doc, probs

    made: dict[str, list[dict]] = {}                     # 단계 → 펼친 템플릿 [{body, names, use, list}]
    produced: dict[tuple[str, str], set[str]] = {}       # (도구, 기본 산출물 이름) → 펼친 갈래들
    for sname, st in stages.items():
        for r in runs_of(st):
            at = f"stages.{sname} 의 run {r.get('id')}"
            bad_here = lambda m, at=at: bad(f"{at}: {m}")  # noqa: E731
            if EACH not in r:
                continue
            e = r[EACH]
            if not isinstance(e, Mapping) or set(e) != {"list", "use"} or not isinstance(e["list"], str) or e["use"] not in USES:
                bad_here(f"{EACH} 는 {{list: <config 목록 키>, use: {' | '.join(USES)}}} (값 {e!r})")
                continue
            if "model" in (r.get("params_from_config") or {}):
                bad_here("each_model 은 파라미터 model 을 넣는다 — params_from_config.model 과 함께 쓸 수 없음")
            names = _names(cfg, e["list"], bad_here)
            for role, out in (r.get("outputs") or {}).items() if isinstance(r.get("outputs"), Mapping) else ():
                if not isinstance(out, str) or "." in out:
                    bad_here(f"outputs.{role} = {out!r} — each_model run 의 산출물 이름은 갈래 없이 기본 이름 하나(`.<갈래>` 는 spine 이 붙임)")
                else:
                    produced.setdefault((st.get("tool"), out), set()).update(n.replace(".", "-") for n in names)
            made.setdefault(sname, []).append({"run": r, "names": names, "use": e["use"], "list": e["list"]})
    new: dict[str, Any] = {}
    for sname, st in stages.items():
        runs, seen = [], {}
        for r in runs_of(st):
            if EACH not in r:
                for k in ("consumes", "params_from_art"):
                    for ref in (r.get(k) or {}).values() if isinstance(r.get(k), Mapping) else ():
                        if isinstance(ref, str) and (m := _REF.match(ref)) and (m[1], m[2]) in produced:
                            bad(f"stages.{sname} 의 run {r.get('id')}: {ref} — 모델별로 펼친 산출물이라 이름에 갈래가 있음({m[2]}.<갈래>). 갈래를 적거나 이 run 도 each_model 로")
                runs.append(r)
                continue
            t = next((t for t in made.get(sname, []) if t["run"] is r), None)
            if t is None:
                continue
            for n in t["names"]:
                v = n.replace(".", "-")
                at = f"stages.{sname} 의 run {r.get('id')}"
                if not _VARIANT.match(v):
                    bad(f"{at}: 모델 이름 {n!r} 의 갈래 이름 {v!r} 가 규칙([a-z0-9][a-z0-9-]*)에 맞지 않음 — 등록부 이름을 소문자·숫자·`-`·`.` 로")
                    continue
                body = {k: copy.deepcopy(x) for k, x in r.items() if k != EACH}
                body["id"] = v
                if isinstance(r.get("outputs"), Mapping):
                    body["outputs"] = {role: f"{o}.{v}" for role, o in r["outputs"].items()}
                for k in ("consumes", "params_from_art"):
                    if isinstance(r.get(k), Mapping):
                        body[k] = _rewire(r[k], produced, v, at, bad)
                body[MODEL] = {"name": n, "use": t["use"], "list": t["list"]}
                if v in seen:       # 한 단계의 여러 목록에 같은 이름 → run 하나(use 는 후보가 이김 — 후보 요건이 기준점 요건을 포함)
                    old = runs[seen[v]]
                    if old[MODEL]["name"] != n:
                        bad(f"{at}: 모델 이름 {old[MODEL]['name']!r} 와 {n!r} 가 같은 갈래 이름 {v!r} 가 됨 — 등록부 이름을 `.`→`-` 해도 겹치지 않게")
                    elif {k: x for k, x in old.items() if k not in ("id", MODEL)} != {k: x for k, x in body.items() if k not in ("id", MODEL)}:
                        bad(f"{at}: 같은 모델 이름 {n!r} 를 두 each_model 이 서로 다른 배선으로 펼침 — 한 단계 안에서는 같은 배선이어야 run 하나로 합쳐짐")
                    elif t["use"] == "candidate":
                        old[MODEL]["use"] = "candidate"
                    continue
                seen[v] = len(runs)
                runs.append(body)
        if not runs and made.get(sname):      # 목록이 모두 비었음(미정) — 단계를 없애지 않고 건너뜀으로 보임
            t = made[sname][0]
            runs.append({**{k: x for k, x in t["run"].items() if k != EACH}, EMPTY: f"건너뜀: config {t['list']} 가 비어 있음(미정 — 모델 이름을 적으면 펼쳐짐)"})
        new[sname] = {**st, "runs": runs} if made.get(sname) else st
    return {**doc, "stages": new}, probs


def model_param(cfg: Mapping, origin: Mapping[str, str], mm: Mapping) -> tuple[dict, str]:
    """펼친 run 의 파라미터 `model` — 등록부 항목 + `name`·`use`. (값, 출처 층). 이름이 사라졌으면 KeyError(펼친 뒤 config 가 바뀐 경우는 없음 — 같은 로드)."""
    key = f"{REGISTRY}.{mm['name']}"      # 이름에 `.` 가 들어 있을 수 있어(qwen3.5 꼴) 점 경로로 찾지 않고 등록부 표에서 이름으로 찾음
    raw = _dig(cfg, REGISTRY)[mm["name"]]
    entry = copy.deepcopy(dict(raw))
    if clash := sorted({"name", "use"} & set(entry)):
        raise ValueError(f"config {key} 에 {clash} 키가 있음 — spine 이 name·use 를 넣는 자리와 겹침")
    under = {origin.get(p) for p in config.leaf_values(raw, key)}      # 잎 경로 정확 일치 — `m` 과 `m.one` 이 같이 있어도 접두 비교로 섞이지 않음
    return {**entry, "name": mm["name"], "use": mm["use"]}, "config_local" if "config_local" in under else "config"
