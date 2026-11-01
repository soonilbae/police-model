# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415 — 한글 문자열은 의도, 제품·무거운 모듈은 검사 함수 안에서 늦게 import
"""계약 판 3 시험의 공용 도구(test-engineer). 검사 함수는 「문제 목록」을 돌려준다 — 양성 시험은 빈 목록을,
음성 대조는 일부러 깨뜨린 입력에서 비지 않은 목록을 확인한다(같은 함수로 둘 다 — 검사기가 실제로 잡는지 보이려고).

기대값의 출처: docs/tools/ingest.md 계약 판 3(§2.2 resolved_config·run_context, §2.5 status.json, §2.6 measures,
§3 연혁 판 수지, §4.1 정규화 2), 설계 architecture.md §6.3·§6.6, tool.toml. 구현을 보고 정하지 않았다.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import ingest_golden_lib as G

TOOL_TOML = G.TOOL / "tool.toml"
FIX = G.FIXTURES


def tool_doc() -> dict:
    with open(TOOL_TOML, "rb") as f:
        return tomllib.load(f)


# ── 산출물 읽기 ──────────────────────────────────────────────────────────────


def ident(art: Path) -> dict[str, Any]:
    m = G.manifest(art)
    return {"content_id": m["content_id"], "derivation_key": m["derivation_key"]}


def idents(out: Path, names: list[str] | None = None) -> dict[str, dict[str, Any]]:
    arts = G.find_artifacts(out)
    return {n: ident(G.one(arts, n)) for n in sorted(names or arts)}


def compare_idents(a: dict, b: dict, *, keys=("content_id", "derivation_key")) -> list[str]:
    probs = []
    if sorted(a) != sorted(b):
        probs.append(f"산출물 이름 집합이 다름: {sorted(a)} ≠ {sorted(b)}")
    for n in sorted(set(a) & set(b)):
        for k in keys:
            if a[n][k] != b[n][k]:
                probs.append(f"{n}.{k}: {a[n][k][:40]}… ≠ {b[n][k][:40]}…")
    return probs


RESOLVED = "resolved_config.yaml"
RUN_CONTEXT = Path("logs") / "run_context.json"


def read_resolved(art: Path) -> tuple[list[str], dict]:
    """(머리 주석 줄들, 본문 JSON). 본문은 주석이 아닌 줄을 이어 JSON 으로 읽는다(설계 §6.6 「키 정렬 JSON 본문」)."""
    text = (art / RESOLVED).read_text(encoding="utf-8")
    lines = text.splitlines()
    head = []
    for ln in lines:
        if ln.startswith("#"):
            head.append(ln)
        else:
            break
    body = json.loads("\n".join(lines[len(head) :]))
    return head, body


def read_run_context(art: Path) -> dict | None:
    p = art / RUN_CONTEXT
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


# ── 검사: resolved_config 닫힌 목록 · run_context 필수 키 (설계 §6.6, ingest.md §2.2) ─────────────────────────────

BODY_REQUIRED = {
    "tool",
    "tool_version",
    "role",
    "command",
    "contract_version",
    "params",
    "params_hash_excludes",
    "parents_in_run",
}  # 규칙 판 6(D2-0070)
BODY_ALLOWED = BODY_REQUIRED | {
    "source_review",
    "source_inventory",
}  # 계약 판 7: source_inventory(raw — spine RESOLVED_OPTIONAL_KEYS)
RUN_CONTEXT_REQUIRED = {"argv", "recipe", "origin", "paths", "re_run", "host"}
RUN_CONTEXT_OPTIONAL = {"dotlist", "pmodel_core", "params_ignored", "started", "finished"}
ORIGIN_LAYERS = {
    "tool_default",
    "config",
    "config_local",
    "recipe",
    "dotlist",
    "art",
    "params_file",
}
HEADER_RE = (
    re.compile(r"^# pmodel resolved_config \(manifest rules (\d+)\)$"),
    re.compile(
        r"^# re-run: (.+) resolved_config\.yaml$"
    ),  # 꼴은 규칙 판마다 — 판 5 꼴은 RERUN_V5 로 따로 시험
    re.compile(r"^# tool: (\[.*\])$"),
)
HEX64 = re.compile(r"^[0-9a-f]{64}$")
RERUN_V5 = "# re-run: pmodel tool {tool} {command} -c resolved_config.yaml"  # 설계 §6.6(규칙 판 5), tool·command = 본문 값
PATH_ORIGIN = re.compile(
    r"^(인자|env|pmodel\.toml|기본값)($|[ (])"
)  # ingest.md §2.2(판 4) — 닫힌 네 값으로 시작


def resolved_config_problems(art: Path) -> list[str]:
    """resolved_config.yaml: 머리 = 고정 세 줄(실행 문맥 없음), 본문 최상위 키 = 닫힌 목록(ingest 는 source_review 필수),
    re_run_tool·origin 없음, params 에 cache_ignore 키 없음, params_hash_excludes = tool.toml cache_ignore,
    manifest.params_hash = 본문 params 의 정규화 해시, manifest.resolved_config = 이 파일, files[] 에 이 파일이 있음."""
    from pmodel_core import manifest as CM

    name = f"{art.parent.name}/{art.name}"
    p = art / RESOLVED
    if not p.is_file():
        return [f"{name}: resolved_config.yaml 없음"]
    head, body = read_resolved(art)
    probs = []
    if len(head) != 3:
        probs.append(f"{name}: 머리 주석이 {len(head)}줄(고정 세 줄이어야 함): {head}")
    for i, rx in enumerate(HEADER_RE):
        if i < len(head) and not rx.match(head[i]):
            probs.append(f"{name}: 머리 {i + 1}째 줄 모양이 다름: {head[i]!r}")
    m = G.manifest(art)
    if (
        len(head) >= 3
        and (mt := HEADER_RE[2].match(head[2]))
        and json.loads(mt.group(1)) != [m["producer"]["tool"], m["producer"]["tool_version"]]
    ):
        probs.append(f"{name}: tool 줄 {mt.group(1)} ≠ manifest producer")
    if (
        len(head) >= 1
        and (m1 := HEADER_RE[0].match(head[0]))
        and int(m1.group(1)) != CM.MANIFEST_RULES_VERSION
    ):
        probs.append(f"{name}: 규칙 판 {m1.group(1)} ≠ pmodel_core {CM.MANIFEST_RULES_VERSION}")
    keys = set(body)
    if keys - BODY_ALLOWED:
        probs.append(f"{name}: 본문에 닫힌 목록 밖 키 {sorted(keys - BODY_ALLOWED)}")
    if BODY_REQUIRED - keys:
        probs.append(f"{name}: 본문 필수 키 없음 {sorted(BODY_REQUIRED - keys)}")
    if "source_review" not in body:
        probs.append(f"{name}: source_review 없음(원천을 읽는 도구 ingest 는 필수, 설계 §6.6)")
    elif set(body["source_review"] or {}) != {"source", "pending_human_decision", "basis"}:
        probs.append(f"{name}: source_review 키 {sorted(body['source_review'] or {})}")
    cache_ignore = tool_doc()["tool"]["cache_ignore"]
    params = body.get("params") or {}
    left = [k for k in cache_ignore if k in params]
    if left:
        probs.append(
            f"{name}: 본문 params 에 cache_ignore 키 {left}(run_context.params_ignored 로)"
        )
    if body.get("params_hash_excludes") != cache_ignore:
        probs.append(
            f"{name}: params_hash_excludes {body.get('params_hash_excludes')} ≠ tool.toml cache_ignore {cache_ignore}"
        )
    if m.get("params_hash") != CM.params_hash(params):
        probs.append(f"{name}: manifest params_hash ≠ 본문 params 의 정규화 해시")
    if m.get("resolved_config") != RESOLVED:
        probs.append(f"{name}: manifest.resolved_config = {m.get('resolved_config')!r}")
    if RESOLVED not in {f["path"] for f in m.get("files", [])}:
        probs.append(f"{name}: resolved_config.yaml 이 files[](content_id 대상)에 없음")
    if body.get("contract_version") != tool_doc()["tool"]["contract_version"]:
        probs.append(f"{name}: 본문 contract_version {body.get('contract_version')} ≠ tool.toml")
    return probs


def run_context_problems(art: Path, *, out_root: Path, via: str) -> list[str]:
    """logs/run_context.json 필수 키·값 모양. via = 'recipe'(shim — 층 표기) | 'params'(--params — 전부 params_file, recipe null)."""
    name = f"{art.parent.name}/{art.name}"
    rc = read_run_context(art)
    if rc is None:
        return [f"{name}: logs/run_context.json 없음"]
    probs = []
    keys = set(rc)
    if RUN_CONTEXT_REQUIRED - keys:
        probs.append(f"{name}: run_context 필수 키 없음 {sorted(RUN_CONTEXT_REQUIRED - keys)}")
    if keys - RUN_CONTEXT_REQUIRED - RUN_CONTEXT_OPTIONAL:
        probs.append(
            f"{name}: run_context 에 목록 밖 키 {sorted(keys - RUN_CONTEXT_REQUIRED - RUN_CONTEXT_OPTIONAL)}"
        )
    argv = rc.get("argv")
    if not isinstance(argv, list) or not argv:
        probs.append(f"{name}: argv 가 목록이 아님/빔: {argv!r}")
    elif str(out_root) not in argv and not any(str(out_root) in str(a) for a in argv):
        probs.append(f"{name}: argv 가 실제 명령 줄이 아님(준 --out {out_root} 이 없음): {argv}")
    origin = rc.get("origin")
    if not isinstance(origin, dict) or not origin:
        probs.append(f"{name}: origin 이 비었거나 객체가 아님: {origin!r}")
    else:
        bad = {k: v for k, v in origin.items() if v not in ORIGIN_LAYERS}
        if bad:
            probs.append(f"{name}: origin 값이 층 목록 밖 {bad}")
        if via == "params" and set(origin.values()) != {"params_file"}:
            probs.append(
                f"{name}: --params 실행의 origin 은 전부 params_file 이어야 함: {sorted(set(origin.values()))}"
            )
        if via == "recipe" and "params_file" in origin.values():
            probs.append(f"{name}: --recipe 실행인데 origin 에 params_file")
    recipe = rc.get("recipe", "∅")
    if via == "recipe" and not (
        isinstance(recipe, dict)
        and set(recipe) == {"path", "sha256"}
        and HEX64.match(str(recipe.get("sha256")))
    ):
        probs.append(f"{name}: --recipe 실행의 recipe 는 {{path, sha256(64 hex)}}: {recipe!r}")
    if via == "params" and recipe is not None:
        probs.append(f"{name}: --params 실행의 recipe 는 null: {recipe!r}")
    paths = rc.get("paths")
    if not isinstance(paths, dict) or not {"corpus_dir", "output_dir"} <= set(paths):
        probs.append(f"{name}: paths 에 corpus_dir·output_dir 가 없음: {paths!r}")
    else:
        for k, v in paths.items():
            if not (
                isinstance(v, dict)
                and set(v) == {"path", "origin"}
                and Path(str(v.get("path"))).is_absolute()
            ):
                probs.append(f"{name}: paths.{k} 는 {{path(절대), origin}}: {v!r}")
            elif not PATH_ORIGIN.match(str(v.get("origin"))):
                probs.append(
                    f"{name}: paths.{k}.origin {v.get('origin')!r} 이 인자·env·pmodel.toml·기본값 중 하나로 시작하지 않음"
                    "(그 뒤는 비거나 공백·`(` 로 시작, 계약 판 4 §2.2)"
                )
        op = (paths.get("output_dir") or {}).get("path")
        if op and Path(op).resolve() != out_root.resolve():
            probs.append(f"{name}: paths.output_dir {op} ≠ 실제 출력 루트 {out_root}")
    if not isinstance(rc.get("re_run"), str) or not rc.get("re_run"):
        probs.append(f"{name}: re_run 이 빈 문자열/없음")
    if "params_ignored" in rc:
        ci = set(tool_doc()["tool"]["cache_ignore"])
        if not isinstance(rc["params_ignored"], dict) or set(rc["params_ignored"]) - ci:
            probs.append(f"{name}: params_ignored 는 cache_ignore 키만: {rc['params_ignored']!r}")
    m = G.manifest(art)
    if any(f["path"].startswith("logs/") for f in m.get("files", [])):
        probs.append(f"{name}: logs/ 가 files[](content_id 대상)에 들어감")
    return probs


def origin_of(rc: dict, param: str) -> str | None:
    o = rc.get("origin") or {}
    return o.get(param, o.get(f"params.{param}"))


# ── 레시피 사본 · 소스 사본 ────────────────────────────────────────────────────────


def copy_recipe(
    dst: Path, *, sources_edit=None, config_local: str | None = None, single_config: bool = False
) -> Path:
    """recipes/police 를 dst 로 복사하고 sources.toml 을 sources_edit(text → text)로 고치거나 config.local.yaml 을 둔다.
    single_config = 설정을 나누기 전 꼴(config/*.yaml 을 합쳐 config.yaml 한 파일로 쓰고 config/ 를 지움) — 판 12 옛 shim 처럼 나눈 설정을 못 읽는 옛 소스를 돌릴 때."""
    shutil.copytree(G.ROOT / "recipes/police", dst)
    if single_config:
        import yaml
        from pmodel_core.recipe import read_base_config

        merged = read_base_config(dst)
        shutil.rmtree(dst / "config")
        (dst / "config.yaml").write_text(
            yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
    if sources_edit is not None:
        p = dst / "sources.toml"
        before = p.read_text(encoding="utf-8")
        after = sources_edit(before)
        assert after != before, "sources.toml 고침이 아무것도 바꾸지 않음(시험 준비 오류)"
        tomllib.loads(after)  # 고친 뒤에도 TOML 이어야 함
        p.write_text(after, encoding="utf-8")
    if config_local is not None:
        (dst / "config.local.yaml").write_text(config_local, encoding="utf-8")
    return dst


def set_in_section(text: str, section: str, key: str, value: str) -> str:
    """TOML 텍스트에서 [section] 안의 `key = …` 한 줄의 값을 바꾼다(주석·나머지 바이트 보존)."""
    out, cur, done = [], None, False
    for ln in text.splitlines(keepends=True):
        s = ln.strip()
        if s.startswith("[") and s.endswith("]") and not s.startswith("[["):
            cur = s[1:-1].strip()
        if cur == section and not done and re.match(rf"^{re.escape(key)}\s*=", s):
            tail = ln[len(ln.rstrip("\r\n")) :]
            ln = f"{key} = {value}{tail}"
            done = True
        out.append(ln)
    assert done, f"[{section}] {key} 줄을 찾지 못함"
    return "".join(out)


def mutated_src(dst: Path, rel: str, old: str, new: str) -> Path | None:
    """제품 소스를 dst 로 복사하고 rel 파일의 old 를 new 로 바꾼 사본(음성 대조). old 가 없으면 None(대상이 바뀜)."""
    src = dst / "src"
    shutil.copytree(G.TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / rel
    s = f.read_text(encoding="utf-8")
    if old not in s:
        return None
    f.write_text(s.replace(old, new, 1), encoding="utf-8")
    return src


# ── 검사: 연혁 판 (ingest.md §2.3·§3·§5, tool.toml [measures]) ─────────────────────────────────


def history_problems(out: Path, exp: dict, *, mode: str) -> list[str]:
    """mode = register_only: 연혁 판 레코드의 문서(main·부칙·별표) 0, raw 행 exclude_reason = flag = noncurrent_version,
    text measures records_history_excluded = 연혁 판 레코드 수(exp hist_records), 수지 닫힘. mode = include: 문서가 있고 flag noncurrent_version, 건수 0."""
    from pmodel_testing import artifacts as A

    arts = G.find_artifacts(out)
    probs = []
    docs = A.read_documents(G.one(arts, "admrul-text"))
    rows = {r["id"]: r for r in A.read_index(G.one(arts, "admrul-raw"))}
    mt = G.measures(G.one(arts, "admrul-text"))
    mr = G.measures(G.one(arts, "admrul-raw"))
    pre = exp["hist_prefix"]
    hist_docs = [d for d in docs if d["id"] == pre or d["id"].startswith(pre + ":")]
    row = rows.get(exp["hist_raw_id"])
    tri = (row or {}).get("triage") or {}
    if row is None:
        probs.append(f"연혁 판 원천 파일의 raw 행 없음: {exp['hist_raw_id']}(등록은 해야 함)")
    if mode == "register_only":
        if hist_docs:
            probs.append(f"register_only 인데 연혁 판 문서가 나옴: {[d['id'] for d in hist_docs]}")
        leaked = [s for s in exp["hist_text"] if any(s in d["text"] for d in docs)]
        if leaked:
            probs.append(f"연혁 판 본문이 다른 문서로 새어 나옴: {leaked}")
        if row is not None:
            if tri.get("exclude_reason") != "noncurrent_version":
                probs.append(
                    f"raw 행 exclude_reason {tri.get('exclude_reason')!r} ≠ noncurrent_version"
                )
            if "noncurrent_version" not in (tri.get("flags") or []):
                probs.append(
                    f"raw 행 flags 에 noncurrent_version 없음(exclude_reason ⊆ flags): {tri.get('flags')}"
                )
        nh = exp.get("hist_records", 1)
        if mt.get("ingest.records_history_excluded") != nh:
            probs.append(
                f"text records_history_excluded {mt.get('ingest.records_history_excluded')!r} ≠ {nh}"
            )
        rx = {k: v for k, v in (mr.get("ingest.raw_exclude_reason_counts") or {}).items() if v}
        if rx.get("noncurrent_version") != nh:
            probs.append(
                f"raw_exclude_reason_counts.noncurrent_version {rx.get('noncurrent_version')!r} ≠ {nh}"
            )
    else:
        got = sorted(d["id"] for d in hist_docs)
        if got != sorted(exp["hist_ids_include"]):
            probs.append(f"include 인데 연혁 판 문서 {got} ≠ {sorted(exp['hist_ids_include'])}")
        for d in hist_docs:
            fl = ((d.get("metadata") or {}).get("triage") or {}).get("flags") or []
            if "noncurrent_version" not in fl:
                probs.append(f"{d['id']}: include 인데 flag noncurrent_version 없음: {fl}")
        main = next((d for d in hist_docs if d["id"] == pre), None)
        if main is not None:
            t = (main.get("metadata") or {}).get("triage") or {}
            if "superseded_version" not in (t.get("flags") or []):
                probs.append(
                    f"{pre}: 같은 행정규칙ID 에 현행 판이 있는데 superseded_version 없음: {t.get('flags')}"
                )
            if t.get("exclude_reason") is not None:
                probs.append(
                    f"{pre}: include 의 연혁 판은 flag 만(exclude_reason 없음): {t.get('exclude_reason')!r}"
                )
        if row is not None and tri.get("exclude_reason") == "noncurrent_version":
            probs.append("include 인데 raw 행 exclude_reason = noncurrent_version")
        if mt.get("ingest.records_history_excluded") != 0:
            probs.append(
                f"include 인데 records_history_excluded {mt.get('ingest.records_history_excluded')!r} ≠ 0"
            )
    if not any(d["id"] == exp["cur_doc"] for d in docs):
        probs.append(f"현행 판 문서 {exp['cur_doc']} 가 없음")
    # 수지(§3): main 문서 + 파싱 실패 + 스텁 + 연혁 판 제외 = 읽은 레코드
    mains = sum(1 for d in docs if (d.get("metadata") or {}).get("doc_kind") == "admrul_main")
    stub_records = sum(
        1
        for r in rows.values()
        if (r.get("origin") or {}).get("subtype") == "record"
        and ((r.get("triage") or {}).get("exclude_reason") == "response_stub")
    )
    hist = mt.get("ingest.records_history_excluded") or 0
    lhs = mains + (mt.get("ingest.records_parse_error") or 0) + stub_records + hist
    if lhs != mt.get("ingest.records_read"):
        probs.append(
            f"수지: main {mains} + 파싱 실패 + 스텁 {stub_records} + 연혁 {hist} = {lhs} ≠ 읽은 레코드 "
            f"{mt.get('ingest.records_read')}"
        )
    return probs


# ── 검사: 짝 없는 표 태그 뒤 문장 보존(결함 A) ─────────────────────────────────────────────

_HANGUL = re.compile(r"[가-힣]")


def tag_loss_problems(doc_text: str, sentences: list[str], source_strings: list[str]) -> list[str]:
    """표 태그 뒤 문장이 그대로 남고, 표 태그 잔재가 없고, 원천 한글 음절이 줄지 않음(이중 오라클)."""
    from collections import Counter

    probs = [f"문장 손실: {s!r}" for s in sentences if s not in doc_text]
    if re.search(r"</?table\b", doc_text, re.IGNORECASE):
        probs.append("표 태그 잔재가 text 에 남음")
    src = Counter(_HANGUL.findall("".join(source_strings)))
    got = Counter(_HANGUL.findall(doc_text))
    lost = {ch: n - got.get(ch, 0) for ch, n in src.items() if got.get(ch, 0) < n}
    if lost:
        probs.append(
            f"원천 한글 음절이 줄어듦(음절: 모자란 수) {dict(sorted(lost.items())[:12])} 합 {sum(lost.values())}"
        )
    return probs


# ── 검사: measures_meaning.json = tool.toml [measures] 줄 주석의 기계적 사본(§2.6) ───────────────────────


def declared_measure_comments() -> tuple[dict[str, str], str]:
    """tool.toml 원문에서 ([measures].names 이름 → 그 줄 주석 + 이어지는 주석 줄), [measures] 머리 주석 블록)."""
    lines = TOOL_TOML.read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    # 머리 블록 = [measures] 바로 위의 연속 주석 줄(구분선 줄 제외)
    j = start - 1
    head = []
    while j >= 0 and lines[j].lstrip().startswith("#"):
        head.append(lines[j])
        j -= 1
    head = [ln.lstrip()[1:].strip() for ln in reversed(head) if "─" not in ln]
    out: dict[str, str] = {}
    i = start + 1
    while not lines[i].lstrip().startswith("names"):
        i += 1
    i += 1
    cur = None
    while i < len(lines) and lines[i].strip() != "]":
        ln = lines[i]
        m = re.match(r'^\s*"([^"]+)"\s*,?\s*(?:#(.*))?$', ln)
        if m:
            cur = m.group(1)
            out[cur] = (m.group(2) or "").strip()
        elif ln.strip().startswith("#") and cur is not None:
            out[cur] = (out[cur] + " " + ln.strip()[1:].strip()).strip()
        i += 1
    return out, " ".join(head)


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _strings_in(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings_in(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings_in(v)]
    return []


def _find_name_map(doc: Any, names: set[str]) -> dict | None:
    """measures_meaning.json 안에서 measure 이름들을 키로 가진 객체(최상위 또는 한 단계 아래)."""
    if isinstance(doc, dict) and names <= set(doc):
        return doc
    if isinstance(doc, dict):
        for v in doc.values():
            if isinstance(v, dict) and names <= set(v):
                return v
    return None


def handwritten_strings(doc: Any) -> list[str]:
    """사본의 문자열 값 중 tool.toml 원문(공백 무시)에 없는 것 — 「기계적으로 옮긴 것만 담음, 손으로 쓴 설명을 더하지 않음」(§2.6)."""

    def sq(
        t: str,
    ) -> str:  # 공백과 주석 표지 `#` 를 빼고 비교(주석이 여러 줄로 이어질 때 줄머리 `#` 가 끼므로)
        return _squash(t).replace("#", "")

    toml = sq(TOOL_TOML.read_text(encoding="utf-8"))
    return [x for x in _strings_in(doc) if sq(x) and sq(x) not in toml]


def measures_meaning_problems(doc: Any) -> list[str]:
    declared, head = declared_measure_comments()
    names = list(tool_doc()["measures"]["names"])
    probs = []
    if sorted(declared) != sorted(names):
        return [
            f"(시험 파서 오류) 주석에서 읽은 이름 ≠ names: {sorted(set(names) ^ set(declared))}"
        ]
    nm = _find_name_map(doc, set(names))
    if nm is None:
        return ["measures_meaning.json 에 [measures].names 전부를 키로 가진 객체가 없음"]
    for n in names:
        v = nm.get(n)
        want = declared[n]
        if want == "":
            if v not in ("", None):
                probs.append(
                    f"{n}: tool.toml 에 주석이 없는데 사본에 설명 {str(v)[:60]!r}(손으로 쓴 설명 금지)"
                )
            continue
        if not isinstance(v, str) or _squash(v) != _squash(want):
            probs.append(f"{n}: 사본 {str(v)[:70]!r} ≠ tool.toml 주석 {want[:70]!r}")
    extra = set(nm) - set(names)
    if extra:
        probs.append(f"이름 사본에 names 밖 키 {sorted(extra)}")
    # 값 뜻·null 닫힌 목록 주석(머리 블록)도 옮겨져야 함 — 그 블록의 핵심 문장 둘
    blob = _squash(" ".join(_strings_in(doc)))
    for frag in ("null = 재지 않음", "records_history_excluded ⇔ params.history_versions = null"):
        if _squash(frag) in _squash(head) and _squash(frag) not in blob:
            probs.append(f"값 뜻·null 닫힌 목록 주석이 사본에 없음: {frag!r}")
    return probs


# ── 명령 다시 돌리기(run_context.re_run) ─────────────────────────────────────────────


def rerun_args(re_run: str, *, new_out: Path, base_dirs: list[Path]) -> list[str]:
    """re_run 명령 줄에서 `register` 뒤 인자를 뽑고 --out 을 새 루트로 바꾼다. 상대 경로 인자는 base_dirs 에서 찾아 절대로."""
    import shlex

    toks = shlex.split(re_run)
    if "register" not in toks:
        raise AssertionError(f"re_run 에 register 명령이 없음: {re_run!r}")
    args = toks[toks.index("register") + 1 :]
    res, i, had_out = [], 0, False
    path_flags = {"--params", "--recipe", "--corpus-dir", "--raw"}
    while i < len(args):
        a = args[i]
        if a == "--out" and i + 1 < len(args):
            res += ["--out", str(new_out)]
            had_out = True
            i += 2
            continue
        if a.startswith("--out="):
            res.append(f"--out={new_out}")
            had_out = True
            i += 1
            continue
        if a in path_flags and i + 1 < len(args):
            v = args[i + 1]
            if not Path(v).is_absolute():
                for b in base_dirs:
                    if (b / v).exists():
                        v = str((b / v).resolve())
                        break
            res += [a, v]
            i += 2
            continue
        res.append(a)
        i += 1
    if not had_out:
        res += ["--out", str(new_out)]
    return res


def git_check_ignored(paths: list[str]) -> dict[str, bool]:
    """저장소 루트 기준 상대 경로 → git 이 무시하는가(`git check-ignore --no-index`, 파일이 없어도 규칙으로 판정)."""
    res = {}
    for p in paths:
        r = subprocess.run(
            ["git", "-C", str(G.ROOT), "check-ignore", "-q", "--no-index", p],
            capture_output=True,
            text=True,
        )
        if r.returncode not in (0, 1):
            raise RuntimeError(f"git check-ignore 실패({r.returncode}): {r.stderr}")
        res[p] = r.returncode == 0
    return res


# ── 계약 판 4: 목록 항목 안의 블록(ingest.md §4.1 「박스문자 표」) — 렌더러 출력 규칙의 독립 판정 ─────────────────

_ITEM = re.compile(r"^((?:  )*)- ")
_FENCE_LINE = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")


def find_fence(text: str, content: list[str]) -> tuple[int, int, int] | None:
    """접두를 뗀 내용이 content 와 같은 울타리 블록 → (여는 줄 번호, 닫는 줄 번호, 접두 칸 수). 줄 번호는 0부터."""
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        m = _FENCE_LINE.match(ln)
        if not m or not m.group(2).startswith("`") or m.group(3).strip() not in ("text", ""):
            continue
        pre = len(m.group(1))
        n = len(content)
        if i + n + 1 >= len(lines):
            continue
        body = lines[i + 1 : i + 1 + n]
        close = lines[i + 1 + n]
        if (
            close == " " * pre + m.group(2)
            and all(b.startswith(" " * pre) for b in body)
            and [b[pre:] for b in body] == content
        ):
            return i, i + 1 + n, pre
    return None


def item_block_problems(
    text: str,
    *,
    item_first: str,
    depth: int,
    kind: str,
    content=None,
    rows=None,
    after: str | None = None,
    next_item: str | None = None,
) -> list[str]:
    """목록 항목(첫 줄에 item_first, 깊이 depth) 바로 뒤의 블록: 모든 줄(울타리 포함) 앞 2d+2 칸, 앞뒤 빈 줄 하나,
    접두 뗀 줄 = 원문(kind=fence: content) 또는 GFM 행(kind=table: rows), 블록 뒤 같은 들여쓰기 이어 쓰기 after,
    다음 항목 next_item 은 그 깊이의 `- ` 줄."""
    lines = text.split("\n")
    ind = "  " * depth
    pre = 2 * depth + 2
    idx = next(
        (i for i, ln in enumerate(lines) if ln.startswith(ind + "- ") and item_first in ln), None
    )
    if idx is None:
        return [f"항목 줄 `{ind}- …{item_first}` 없음(깊이 {depth})"]
    probs = []
    j = idx + 1
    if j >= len(lines) or lines[j] != "":
        return [
            f"{item_first!r} 항목 줄 다음이 빈 줄이 아님: {lines[j] if j < len(lines) else '∅'!r}"
        ]
    j += 1
    start = j
    if kind == "fence":
        if lines[j] != " " * pre + "```text":
            return [f"{item_first!r} 블록 여는 울타리가 `{' ' * pre}```text` 가 아님: {lines[j]!r}"]
        k = j + 1
        while k < len(lines) and lines[k] != " " * pre + "```":
            k += 1
        if k >= len(lines):
            return [f"{item_first!r} 블록 닫는 울타리(접두 {pre}칸) 없음"]
        body = lines[j + 1 : k]
        bad = [b for b in body if not b.startswith(" " * pre)]
        if bad:
            probs.append(f"울타리 안 줄에 접두 {pre}칸이 없음: {bad[:2]}")
        if [b[pre:] for b in body] != content:
            probs.append(
                "접두 뗀 울타리 안 줄 ≠ 원문(정규화 1~5):\n"
                + "\n".join(
                    f"  기대 {a!r}\n  실제 {b!r}"
                    for a, b in zip(content, [b[pre:] for b in body] + [""] * 20, strict=False)
                    if a != b
                )
            )
        end = k
    else:
        k = j
        while k < len(lines) and lines[k].startswith(" " * pre + "|"):
            k += 1
        tbl = lines[j:k]
        if len(tbl) < 3:
            return [f"{item_first!r} 뒤에 접두 {pre}칸 GFM 표가 없음: {lines[j : j + 3]}"]
        got = [
            [c.strip() for c in ln[pre:].strip().strip("|").split("|")]
            for ln in tbl
            if not re.match(r"^\|[\s:|-]+\|$", ln[pre:].strip())
        ]
        if got != rows:
            probs.append(f"GFM 행 {got} ≠ {rows}")
        end = k - 1
    if end + 1 >= len(lines) or lines[end + 1] != "":
        probs.append(f"블록 뒤가 빈 줄이 아님: {lines[end + 1] if end + 1 < len(lines) else '∅'!r}")
    if after is not None:
        nxt = lines[end + 2] if end + 2 < len(lines) else None
        if nxt != " " * pre + after:
            probs.append(f"블록 뒤 이어 쓰기 줄이 `{' ' * pre}{after}` 가 아님: {nxt!r}")
    if next_item is not None and not any(ln == ind + "- " + next_item for ln in lines[end:]):
        probs.append(f"다음 항목 `{ind}- {next_item}` 줄이 없음")
    del start
    return probs


_MD_PROBE = r"""
import json, sys
from markdown_it import MarkdownIt
md = MarkdownIt("commonmark").enable("table")
out = []
for t in json.load(sys.stdin):
    src = t.split(chr(10))
    stack, res = [], []
    for tk in md.parse(t):
        if tk.type == "list_item_open":
            stack.append(src[tk.map[0]].strip() if tk.map else None)
        elif tk.type == "list_item_close":
            stack.pop()
        elif tk.type in ("fence", "table_open", "code_block"):
            res.append({"type": tk.type, "item": stack[-1] if stack else None, "depth": len(stack),
                        "content": tk.content if tk.type != "table_open" else None})
    out.append(res)
json.dump(out, sys.stdout, ensure_ascii=False)
"""


def python_with_markdown_it() -> str | None:
    """markdown-it 이 깔린 시스템 python3(venv 밖). `uv run` 아래에서는 PATH 첫 python3 이 venv 라(markdown-it 없음) 그것을
    건너뛰고 PATH 를 차례로 본다 — 예전에는 venv python3 만 보고 조용히 skip 했다(2026-10-16 발견)."""
    venv = os.environ.get("VIRTUAL_ENV") or str(G.ROOT / ".venv")
    for d in os.environ.get("PATH", "").split(os.pathsep):
        cand = Path(d) / "python3"
        if (
            not d
            or str(Path(d).resolve()).startswith(str(Path(venv).resolve()))
            or not cand.is_file()
        ):
            continue
        try:
            r = subprocess.run(
                [str(cand), "-I", "-c", "import markdown_it"], capture_output=True, timeout=30
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0:
            return str(cand)
    return None


def commonmark_blocks(texts: list[str]) -> list[list[dict]] | None:
    """독립 CommonMark 파서(markdown-it, 시스템 python3 -I — venv 에는 없음)로 블록과 그 부모 목록 항목의 첫 원문 줄
    (`- ` 포함, 앞 공백 뗌). 부모는 그 블록을 담은 가장 안쪽 list_item. 파서가 없으면 None."""
    py = python_with_markdown_it()
    if not py:
        return None
    r = subprocess.run(
        [py, "-I", "-c", _MD_PROBE],
        input=json.dumps(texts, ensure_ascii=False),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)


def mutated_src_append(dst: Path, rel: str, code: str) -> Path:
    """제품 소스 사본의 rel 파일 끝에 code 를 덧붙임(음성 대조 — 모듈 전역 이름을 덮어써 구현 문자열에 덜 묶임)."""
    src = dst / "src"
    shutil.copytree(G.TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / rel
    f.write_text(f.read_text(encoding="utf-8") + "\n" + code + "\n", encoding="utf-8")
    return src
