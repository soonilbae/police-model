# SPDX-License-Identifier: Apache-2.0
"""기계별 설정 `pmodel.toml` 과 오프라인 env.

경로의 기준은 **pmodel.toml 이 있는 디렉터리**다. 코드 위치(`Path(__file__)`)를 기준으로 삼지 않는다 — worktree 마다 조용히 갈라진다(v1 paths.py).
탐색: env `PMODEL_CONFIG` → 시작 디렉터리에서 위로 `pmodel.toml`. 덮기: env `PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK`. 모든 경로에 출처를 붙인다.
원천 레지스트리 몫(spine.md §4 R1·R3·R5~R7)도 여기: `load_sources`·`source_entry_params`·`check_run_outputs`·`check_run_source`·`run_enable`·
`promotion_problems`·`extrapolation_alerts`.
"""
from __future__ import annotations

import copy
import difflib
import json
import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

from pmodel_core.errors import ConfigError, Problem, ProblemsMixin
from pmodel_core.manifest import (
    MEASURES_NAME,
    RESOLVED_CONFIG_NAME,
    RIGHT_ACTIONS,
    RIGHT_LEVELS,
    ManifestError,
    check_name,
    check_path_origin,
    is_sample_artifact,
    read_manifest,
    read_resolved_config,
)
from pmodel_core.spec import ToolDecl, TypeRegistry, default_registry

CONFIG_FILENAME = "pmodel.toml"
CONFIG_ENV = "PMODEL_CONFIG"

#: 경로 키 → 덮어쓰는 env, pmodel.toml 에 키가 없을 때의 기본 이름(pmodel.toml 옆)
PATH_KEYS: dict[str, tuple[str, str]] = {"corpus_dir": ("PMODEL_CORPUS", "corpus"), "output_dir": ("PMODEL_OUTPUT", "output"),
                                         "work_dir": ("PMODEL_WORK", "work")}
OTHER_KEYS = frozenset({"recipe", "hosts", "images", "endpoints", "env_file"})
KNOWN_KEYS = frozenset(PATH_KEYS) | OTHER_KEYS
#: `[hosts.<이름>]` 의 닫힌 키(spine.md §5.4 ssh 실행기) — 주소·계정·원격 경로는 기계별 값이라 pmodel.toml 에만 둔다.
HOST_REQUIRED = ("ssh", "root", "python", "output_dir")
HOST_KEYS = (*HOST_REQUIRED, "corpus_dir", "work_dir", "images")
#: `[endpoints."<등록부 이름>"]` 의 닫힌 키(generation-common.md §G5.2) — 원격 모델 끝점. 주소·인증 변수 **이름**은 기계별 값(run_key 밖).
ENDPOINT_REQUIRED = ("url", "model", "max_len")       # + 인증 꼴별 변수 이름 칸 하나(ENDPOINT_AUTH)
#: 인증 꼴(§G5.5) → 그 꼴의 변수 이름 칸. `auth` 를 안 적으면 bearer_env(지금 동작 그대로).
ENDPOINT_AUTH = {"bearer_env": "key_env", "gcp_service_account": "credentials_env"}
BEARER_ONLY, GCP_ONLY = ("key_env",), ("credentials_env", "stands_for", "tools", "commands")      # 꼴마다 다른 키 — 섞으면 거부(§G5.5 ①)
ENDPOINT_KEYS = (*ENDPOINT_REQUIRED, *BEARER_ONLY, *GCP_ONLY, "auth", "serves_repo", "list_models", "max_concurrency", "timeout_s")
#: gcp_service_account 표를 받을 수 있는 (도구 → 명령) — 그 꼴을 구현한 도구·명령만(§G5.5 ②). 같은 도구의 다른 명령(끝점 교사 등)은 기존 bearer 표를 받는다.
GCP_AUTH_COMMANDS: Mapping[str, tuple[str, ...]] = {"respgen": ("qverify", "qanswer")}
GCP_AUTH_TOOLS = tuple(GCP_AUTH_COMMANDS)
ENDPOINT_DEFAULTS: Mapping[str, int] = {"max_concurrency": 8, "timeout_s": 300}
ENDPOINT_ENV = "PMODEL_ENDPOINT"     # 도구가 끝점 정보를 받는 env(JSON — 키 **값** 없음)
PAIRED_ENDPOINT_ENV = "PMODEL_PAIRED_ENDPOINT"   # 짝 모델(파라미터 paired_models 가 가리킴 — 예: 교차 판정 모델)의 끝점 env(같은 꼴)
ENV_FILE_DEFAULT = ".env"            # pmodel.toml 의 env_file 이 없을 때 pmodel.toml 옆에서 찾는 인증 파일(없어도 오류 아님)
_KEY_ENV = re.compile(r"^[A-Z_][A-Z0-9_]*$")
#: gcp_service_account 끝점 url 의 허용 목록 — Vertex 의 전역(`aiplatform.googleapis.com`)·지역(`<지역>-aiplatform.googleapis.com`) 호스트와
#: `/v1/projects/{project_id}/locations/<지역>/endpoints/openapi[/…]` 경로뿐(포트·계정 정보·질의·조각 없음). 다른 목적지는 시작 전에 거부 — 자격 증명이 엉뚱한 곳으로 가지 않게.
_GCP_URL = re.compile(r"https://(?:[a-z0-9-]+-)?aiplatform\.googleapis\.com/v1/projects/\{project_id\}/locations/[a-z0-9-]+/endpoints/openapi(?:/(?!\.\.?(?:/|$))[A-Za-z0-9._~-]+)*/?")


@dataclass(frozen=True)
class EndpointEntry:
    name: str           # = config 모델 등록부(base_model.models)의 이름
    url: str
    model: str
    max_len: int
    key_env: str | None = None          # bearer_env 의 인증 키가 든 환경 변수의 **이름**(값이 아님)
    max_concurrency: int = 8
    timeout_s: float = 300
    auth: str | None = None             # 적은 그대로(없으면 None = bearer_env) — 적지 않은 새 키는 도구에 넘기지 않으려고 구분함
    credentials_env: str | None = None  # gcp_service_account 의 자격 증명 파일 **경로**가 든 환경 변수의 이름(경로도 pmodel.toml 에 쓰지 않음)
    serves_repo: str | None = None
    list_models: bool | None = None
    stands_for: str | None = None       # gcp 만 — 이 표가 대신하는 등록부 이름(표 이름이 아님)
    tools: tuple[str, ...] | None = None    # gcp 만 — 이 표를 받는 도구(⊆ GCP_AUTH_TOOLS)
    commands: tuple[str, ...] | None = None  # gcp 만 — 그 도구 안에서 받는 명령(없으면 GCP_AUTH_COMMANDS 가 허용하는 전부)

    @property
    def auth_kind(self) -> str:
        return self.auth or "bearer_env"

    @property
    def secret_var(self) -> str:
        """이 끝점의 비밀(키 또는 자격 증명 경로)이 든 환경 변수의 **이름**."""
        return getattr(self, ENDPOINT_AUTH[self.auth_kind]) or ""

    def public(self) -> dict[str, Any]:
        """도구에 넘기는 꼴(PMODEL_ENDPOINT 의 JSON) — 키 값은 이 객체에 없다. bearer 는 적지 않은 새 키 없이 지금 바이트 그대로,
        gcp 는 `key_env` 칸 없이 `endpoint_name`(표 이름)·`auth`·`credentials_env` — 이 꼴을 모르는 사본은 key_env 를 못 찾아 시작 전에 멈춘다(§G5.5 ②).
        `stands_for`·`tools`·`commands` 는 길 고르기용이라 넘기지 않음."""
        d = {k: getattr(self, k) for k in ("url", "model", "max_len", "max_concurrency", "timeout_s")}
        d[ENDPOINT_AUTH[self.auth_kind]] = self.secret_var
        if self.auth_kind != "bearer_env":
            d["endpoint_name"] = self.name
        d |= {k: v for k in ("auth", "serves_repo", "list_models") if (v := getattr(self, k)) is not None}
        return d


@dataclass(frozen=True)
class HostEntry:
    name: str
    ssh: str            # ssh 목적지 `user@addr` — argv 한 칸
    root: str           # 원격 저장소 루트(절대경로)
    python: str         # 원격 인터프리터(절대경로)
    output_dir: str     # 원격에서 본 같은 출력 루트(공유 디스크, Q2-102 잠정)
    corpus_dir: str | None = None
    work_dir: str | None = None
    images: Mapping[str, str] = field(default_factory=dict)    # 이미지 → 원격 인터프리터(vertical-slice §A11 S3)

#: 오프라인 env(D2-0043) — config `compute.offline` 이 true 일 때 도구 실행에 주입(`compute.network_stages` 단계만 뺌). 바깥 값을 덮어쓴다.
#: 목록의 원본: .claude/skills/smoke-and-repro/SKILL.md 절차 1.
OFFLINE_ENV: Mapping[str, str] = {"HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "UV_OFFLINE": "1",
                                   "WANDB_MODE": "offline"}


@dataclass(frozen=True)
class Settings:
    config_file: Path | None
    corpus_dir: Path
    output_dir: Path
    work_dir: Path
    recipe: str | None = None
    hosts: Mapping[str, HostEntry] = field(default_factory=dict)
    #: 도구 [tool].image → 이 기계의 인터프리터(pmodel.toml `[images."<image>"] python`, 상대경로는 pmodel.toml 기준 — S3)
    images: Mapping[str, Path] = field(default_factory=dict)
    #: 등록부 이름 → 원격 끝점(pmodel.toml `[endpoints."<이름>"]`). 인증 파일: `env_file`(절대화됨, 없으면 pmodel.toml 옆 .env — 없어도 오류 아님),
    #: `env_file_explicit` 은 pmodel.toml 이 직접 적었는지(적었는데 없으면 끝점을 쓸 때 멈춤).
    endpoints: Mapping[str, EndpointEntry] = field(default_factory=dict)
    env_file: Path | None = None
    env_file_explicit: bool = False
    #: 키 → 값의 출처("env PMODEL_OUTPUT" / "pmodel.toml (<경로>)" / "기본값(pmodel.toml 옆 …)"). 세 키 모두 필수 —
    #: run_context 의 paths origin 꼴(manifest.check_path_origin)을 만족해야 한다(빈 출처가 화면·기록에 새지 않게).
    origins: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for key in PATH_KEYS:
            try:
                check_path_origin(self.origins.get(key))
            except ManifestError as e:
                raise ConfigError(f"경로 {key} 의 출처(origin)가 없거나 틀림: {e}") from e

    def path(self, key: str) -> Path:
        if key not in PATH_KEYS:
            raise KeyError(f"모르는 경로 키: {key} (아는 것: {', '.join(PATH_KEYS)})")
        return getattr(self, key)


def leaf_values(d: Any, at: str = "") -> dict[str, Any]:
    """설정 값의 잎 → {점 경로: 값}. 점 경로는 키를 `.` 로 이어 붙인 **표시용 글**이다 — 키에 `.` 가 든 이름(등록부 모델 이름 qwen3.5-… 꼴)은 이 글을 다시 쪼개
    찾을 수 없으므로 값은 항상 여기서 같이 들고 다닌다(감사 S4). 빈 표·목록·스칼라가 잎."""
    if not isinstance(d, Mapping) or not d:
        return {at: d}
    return {k2: v2 for k, v in d.items() for k2, v2 in leaf_values(v, f"{at}.{k}" if at else str(k)).items()}


def find_config(start: Path | None = None, env: Mapping[str, str] | None = None) -> Path | None:
    env = os.environ if env is None else env
    explicit = env.get(CONFIG_ENV, "").strip()
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_file():
            raise SettingsMissing(Problem("config_invalid", f"환경 변수 {CONFIG_ENV} 가 가리키는 파일이 없음: {p} — {CONFIG_ENV} 를 지우거나 "
                                          "있는 pmodel.toml 경로로 바꿈", f"환경 변수 {CONFIG_ENV}", "같은 명령", "env"))
        return p.resolve()
    d = (Path(start) if start is not None else Path.cwd()).resolve()
    for cand in (d, *d.parents):
        p = cand / CONFIG_FILENAME
        if p.is_file():
            return p
    return None


def _read_toml(p: Path) -> dict:
    try:
        with open(p, "rb") as f:
            doc = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{p} 를 읽지 못함 — TOML 문법: {e}") from e
    unknown = sorted(set(doc) - KNOWN_KEYS)
    if unknown:
        raise ConfigError(
            f"{p}: 모르는 키 {', '.join(unknown)}\n"
            f"  아는 키: {', '.join(sorted(KNOWN_KEYS))}. 오타를 고침(모르는 키는 무시하지 않음)."
        )
    for k in PATH_KEYS:
        if k in doc and (not isinstance(doc[k], str) or not doc[k].strip()):
            raise ConfigError(f"{p}: {k} 는 비어 있지 않은 문자열이어야 함 (값 {doc[k]!r})")
    if "recipe" in doc and not isinstance(doc["recipe"], str):
        raise ConfigError(f"{p}: recipe 는 문자열이어야 함")
    doc["hosts"] = _hosts(p, doc.get("hosts", {}))
    im = doc.get("images", {})
    if not isinstance(im, Mapping) or any(not isinstance(v, Mapping) or set(v) != {"python"} or not isinstance(v["python"], str)
                                          or not v["python"].strip() for v in im.values()):
        raise ConfigError(f"{p}: images 는 [images.\"<이미지>\"] 표마다 python = \"<인터프리터 경로>\" 하나 (값 {im!r})")
    doc["images"] = {k: (p.parent / Path(v["python"]).expanduser()).absolute() for k, v in im.items()}
    doc["endpoints"] = _endpoints(p, doc.get("endpoints", {}))
    if "env_file" in doc and (not isinstance(doc["env_file"], str) or not doc["env_file"].strip()):
        raise ConfigError(f"{p}: env_file 은 비어 있지 않은 경로 문자열이어야 함 (값 {doc['env_file']!r}) — 이 파일 옆 기준 상대경로나 절대경로")
    if "env_file" in doc:      # 저장소 안의 인증 파일은 git 이 제외하는 이름 `.env` 만(경로 값은 되풀이하지 않음 — §G5.2 정정)
        f, root = (p.parent / Path(doc["env_file"]).expanduser()).absolute(), Path(os.path.realpath(p.parent))
        for q in (Path(os.path.normpath(f)), Path(os.path.realpath(f))):
            if q.is_relative_to(root) and q.name != ENV_FILE_DEFAULT:
                raise ConfigError(f"{p}: env_file — 저장소 안의 인증 파일은 {ENV_FILE_DEFAULT} 만(다른 이름은 git 이 제외하지 않음) — 이름을 {ENV_FILE_DEFAULT} 로 하거나 저장소 밖 경로로 고침")
    return doc


def _endpoints(p: Path, raw: Any) -> dict[str, EndpointEntry]:
    if not isinstance(raw, Mapping):
        raise ConfigError(f"{p}: endpoints 는 [endpoints.\"<등록부 이름>\"] 표여야 함")
    out = {}
    for name, e in raw.items():
        at = f"{p}: [endpoints.\"{name}\"]"
        if not isinstance(e, Mapping):
            raise ConfigError(f"{at}: 표여야 함 — 키 {', '.join(ENDPOINT_KEYS)}(필수 {', '.join(ENDPOINT_REQUIRED)} + 인증 꼴의 변수 이름 칸)")
        auth = e.get("auth", "bearer_env")
        if not isinstance(auth, str) or auth not in ENDPOINT_AUTH:
            raise ConfigError(f"{at}: auth 는 {' · '.join(ENDPOINT_AUTH)} 중 하나(안 적으면 bearer_env)")
        gcp = auth == "gcp_service_account"
        var, others = ENDPOINT_AUTH[auth], (BEARER_ONLY if gcp else GCP_ONLY)
        if mixed := [k for k in others if k in e]:
            raise ConfigError(f"{at}: auth = {auth} 인 표에 다른 인증 꼴의 키 {mixed} 를 섞음 — 이 꼴의 변수 이름 칸은 {var} 하나")
        need = (*ENDPOINT_REQUIRED, var, *(("stands_for", "tools") if gcp else ()))
        bad, miss = sorted(set(e) - set(ENDPOINT_KEYS)), [k for k in need if k not in e]
        if bad or miss:
            raise ConfigError(f"{at}: 모르는 키 {bad} · 빠진 키 {miss} — 아는 키 {', '.join(ENDPOINT_KEYS)}(필수 {', '.join(need)})")
        url = e["url"]
        if gcp:      # 허용 목록 밖은 되풀이하지 않고 거부(주소에 계정 식별자가 든 입력일 수 있음)
            if not isinstance(url, str) or not _GCP_URL.fullmatch(url):
                raise ConfigError(f"{at}: gcp_service_account 끝점의 url 이 허용 꼴이 아님 — https://[<지역>-]aiplatform.googleapis.com/v1/projects/{{project_id}}/locations/<지역>/endpoints/openapi 만"
                                  "(호스트·경로 허용 목록, 포트·`user:pass@`·질의 없이; 자리표 {project_id} 는 도구가 자격 증명으로 채움)")
        else:
            u = urlsplit(url) if isinstance(url, str) else None
            if u is None or u.scheme not in ("http", "https") or not u.hostname or u.username or u.password or any(c.isspace() for c in url):
                shown = "" if u is not None and (u.username or u.password) else f" = {url!r}"      # 키가 든 주소는 되풀이하지 않음
                raise ConfigError(f"{at}: url{shown} — http(s)://<주소>[:포트]/v1 꼴(공백·`user:pass@` 없이 — 인증 키는 url 에 쓰지 않음)")
            if re.search(r"[{}]", url):
                raise ConfigError(f"{at}: url 의 `{{`·`}}` — bearer_env 끝점의 url 에는 자리표를 쓰지 않음")
        if not isinstance(e[var], str) or not _KEY_ENV.match(e[var]):
            what = "자격 증명 파일의 **경로가 든 환경 변수의 이름**" if gcp else "인증 키가 든 **환경 변수의 이름**"
            raise ConfigError(f"{at}: {var} 는 {what}(대문자·숫자·`_`, 예 PMODEL_KEY_QWEN) — {'경로' if gcp else '키'} 값을 적지 않음")
        if not isinstance(e["model"], str) or not e["model"].strip():
            raise ConfigError(f"{at}: model = {e['model']!r} — 끝점이 서빙하는 모델 id 문자열")
        if "serves_repo" in e and (not isinstance(e["serves_repo"], str) or not e["serves_repo"].strip()):
            raise ConfigError(f"{at}: serves_repo = {e['serves_repo']!r} — 등록부 repo 와 같은 가중치라는 선언(비어 있지 않은 문자열)")
        if "list_models" in e and not isinstance(e["list_models"], bool):
            raise ConfigError(f"{at}: list_models = {e['list_models']!r} — true 또는 false")
        if gcp:
            _gcp_route_keys(at, name, e)
        for k in (k for k in ("max_len", "max_concurrency", "timeout_s") if k in e):
            v = e[k]
            if isinstance(v, bool) or not (isinstance(v, int) or (k == "timeout_s" and isinstance(v, float))) or v <= 0:
                raise ConfigError(f"{at}: {k} = {v!r} — {'양수(초)' if k == 'timeout_s' else '양의 정수'}")
        out[name] = EndpointEntry(name=name, **{**ENDPOINT_DEFAULTS, **{k: tuple(v) if isinstance(v, list) else v for k, v in e.items()}})
    seen: dict[tuple[str, str, str], str] = {}
    for g in (x for x in out.values() if x.auth_kind == "gcp_service_account"):
        for key in ((g.stands_for, t, c) for t in g.tools or () for c in _gcp_commands(g, t)):
            if key in seen:
                raise ConfigError(f"{p}: gcp_service_account 표 [endpoints.\"{seen[key]}\"]·[endpoints.\"{g.name}\"] 가 같은 등록부 이름·도구·명령을 대신함 — 하나만")
            seen[key] = g.name
    return out


def _gcp_route_keys(at: str, name: str, e: Mapping[str, Any]) -> None:
    """gcp 표의 길 고르기 키(`stands_for`·`tools`·`commands`)와 `list_models` 검사(§G5.5 ①)."""
    sf, tools, cmds = e["stands_for"], e["tools"], e.get("commands")
    if not isinstance(sf, str) or not sf.strip() or sf == name:
        raise ConfigError(f"{at}: stands_for 는 이 표가 대신하는 등록부 이름(비어 있지 않은 문자열, 표 이름과 달라야 함)")
    if not (isinstance(tools, list) and tools and all(isinstance(t, str) for t in tools) and len(set(tools)) == len(tools) and set(tools) <= set(GCP_AUTH_TOOLS)):
        raise ConfigError(f"{at}: tools 는 비어 있지 않은 목록, 이 꼴을 받는 도구 {list(GCP_AUTH_TOOLS)} 안의 이름만")
    if cmds is not None:
        ok = {c for t in tools for c in GCP_AUTH_COMMANDS[t]}
        if not (isinstance(cmds, list) and cmds and all(isinstance(c, str) for c in cmds) and len(set(cmds)) == len(cmds) and set(cmds) <= ok):
            raise ConfigError(f"{at}: commands 는 비어 있지 않은 목록, 이 꼴을 받는 명령 {sorted(ok)} 안의 이름만(안 적으면 그 전부)")
    if e.get("list_models") is True:
        raise ConfigError(f"{at}: gcp_service_account 끝점은 list_models = true 를 쓸 수 없음 — 관리형 끝점은 모델 목록 API 가 없어 표의 model·max_len 을 선언값으로 씀(안 적으면 false)")


def _gcp_commands(g: EndpointEntry, tool: str) -> tuple[str, ...]:
    """gcp 표 `g` 가 도구 `tool` 에서 받는 명령 — `commands`(없으면 전부) 와 GCP_AUTH_COMMANDS[tool] 의 교집합."""
    return tuple(c for c in GCP_AUTH_COMMANDS.get(tool, ()) if g.commands is None or c in g.commands)


def endpoint_for(s: Settings, name: str, tool: str | None = None, command: str | None = None) -> EndpointEntry | None:
    """등록부 이름 `name`, 실행 중인 도구·명령에 줄 끝점 표 — `stands_for = name` 이고 `tools ∋ tool`·`commands ∋ command` 인 gcp 표가 있으면 그 표,
    없으면 `[endpoints."name"]`(bearer 만 — gcp 표는 이름으로 직접 잡히지 않음). 그래서 같은 이름이라도 respgen 의 검증 명령만 gcp 표를 받음."""
    if tool is not None and command is not None:
        for g in s.endpoints.values():
            if g.auth_kind == "gcp_service_account" and g.stands_for == name and tool in (g.tools or ()) and command in _gcp_commands(g, tool):
                return g
    e = s.endpoints.get(name)
    return e if e is not None and e.auth_kind != "gcp_service_account" else None

def endpoint_env(s: Settings, name: str, *, tool: str | None = None, command: str | None = None, with_secret: bool = True,
                 env_name: str = ENDPOINT_ENV) -> dict[str, str]:
    """등록부 이름 `name` 의 끝점이 있으면 도구 프로세스에 더할 env — `PMODEL_ENDPOINT`(JSON, 키 값 없음)와, `with_secret` 이면 인증 파일에서 읽은
    비밀 변수(bearer 는 `key_env`, gcp 는 `credentials_env`) **하나**(다른 줄은 쓰지 않음; 파일에 없으면 바깥 env 가 그대로 이김). 끝점이 없으면 {}(그 판단은 도구 precheck 몫 — spine 은 분야를 모름).
    키 값은 이 함수의 반환 env 에만 있고 어떤 기록·메시지에도 쓰지 않는다."""
    e = endpoint_for(s, name, tool, command)
    if e is None:
        return {}
    out = {env_name: json.dumps(e.public(), sort_keys=True, ensure_ascii=False)}
    if with_secret:
        v = _env_file_value(s, e.secret_var)
        if e.auth_kind == "gcp_service_account":      # 파일은 열지 않음 — 값(경로)의 꼴만 봄(안 열어도 되는 검사는 여기서, 읽기·권한은 도구 몫)
            _check_credentials_path(s, e.secret_var, v if v is not None else os.environ.get(e.secret_var))
        if v is not None:
            out[e.secret_var] = v
    return out


def _check_credentials_path(s: Settings, var: str, v: str | None) -> None:
    """자격 증명 경로 값: 절대 경로 · 저장소 루트(pmodel.toml 디렉터리)·output_dir·work_dir·corpus_dir 밖(심볼릭 링크는 푼 뒤). 빈 값은 도구가 `endpoint_key_missing`.
    메시지에는 경로 값을 쓰지 않고 변수 이름만 — 경로는 비밀이다(§G5.5 ⑤)."""
    if not v:
        return
    try:
        why = None if os.path.isabs(v) else "절대 경로가 아님"
        if why is None:
            real, roots = Path(os.path.realpath(v)), [s.config_file.parent if s.config_file else None, s.output_dir, s.work_dir, s.corpus_dir]
            if any(r is not None and real.is_relative_to(Path(os.path.realpath(r))) for r in roots):
                why = "저장소 루트·산출·작업·코퍼스 폴더 안"
    except (OSError, ValueError, RuntimeError):
        why = "경로를 풀 수 없음"
    if why:
        raise ConfigError(f"끝점 자격 증명 경로 변수 {var} 의 값이 쓸 수 없는 꼴({why}) — 저장소 밖 절대 경로로 고침(경로 값은 화면·기록에 쓰지 않음)")


def _env_file_value(s: Settings, key: str) -> str | None:
    f = s.env_file
    if f is None:
        return None
    if not f.is_file():
        if s.env_file_explicit:
            raise ConfigError(f"pmodel.toml env_file {f} 가 없음 — 인증 변수 {key} 를 넣은 파일을 만들거나 env_file 줄을 지움(키 값은 이 파일이나 환경 변수에만 둠)")
        return None
    val = None
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        k, eq, v = line.strip().removeprefix("export ").partition("=")
        if eq and k.strip() == key:      # 같은 변수가 여럿이면 마지막 줄(셸 `source` 와 같음)
            v = v.strip()
            val = v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"" else re.split(r"\s+#", v, maxsplit=1)[0].strip()
    return val


def _hosts(p: Path, raw: Any) -> dict[str, HostEntry]:
    if not isinstance(raw, Mapping):
        raise ConfigError(f"{p}: hosts 는 [hosts.<이름>] 표여야 함")
    out = {}
    for name, h in raw.items():
        at, h = f"{p}: [hosts.{name}]", h if isinstance(h, Mapping) else {}
        bad, miss = sorted(set(h) - set(HOST_KEYS)), [k for k in HOST_REQUIRED if k not in h]
        if bad or miss:
            raise ConfigError(f"{at}: 모르는 키 {bad} · 빠진 키 {miss} — 아는 키 {', '.join(HOST_KEYS)}(필수 {', '.join(HOST_REQUIRED)})")
        im = h.get("images", {})
        if not isinstance(im, Mapping) or any(not isinstance(v, str) or not v.startswith("/") or any(c in v for c in " \t\n'\"") for v in im.values()):
            raise ConfigError(f"{at}: images = {im!r} — {{\"<이미지>\" = \"<원격 인터프리터 절대경로>\"}}")
        for k, v in ((k, v) for k, v in h.items() if k != "images"):
            if not isinstance(v, str) or not v.strip() or any(c in v for c in " \t\n'\"") or (k != "ssh" and not v.startswith("/")):
                raise ConfigError(f"{at}: {k} = {v!r} — 공백·따옴표 없는 문자열" + ("" if k == "ssh" else ", 원격 절대경로"))
        out[name] = HostEntry(name=name, **h)
    return out


class SettingsMissing(ProblemsMixin, ConfigError):  # noqa: N818
    """기계 설정 자리를 정할 수 없음 — settings_missing(pmodel.toml 없음) 또는 config_invalid 갈래 env(PMODEL_CONFIG 가 없는 파일)."""


def load_settings(start: Path | None = None, env: Mapping[str, str] | None = None) -> Settings:
    """pmodel.toml 과 env 로 경로를 푼다. 둘 다 없어 경로를 정할 수 없으면 멈춘다."""
    env = os.environ if env is None else env
    cfg = find_config(start, env)
    doc = _read_toml(cfg) if cfg is not None else {}
    base = cfg.parent if cfg is not None else None
    values: dict[str, Path] = {}
    origins: dict[str, str] = {}
    missing: list[str] = []
    for key, (env_name, default_name) in PATH_KEYS.items():
        ev = env.get(env_name, "").strip()
        if ev:
            values[key] = Path(ev).expanduser().resolve()
            origins[key] = f"env {env_name}"
        elif key in doc:
            p = Path(doc[key]).expanduser()
            values[key] = (p if p.is_absolute() else base / p).resolve()  # type: ignore[operator]
            origins[key] = f"pmodel.toml ({cfg})"
        elif base is not None:
            values[key] = (base / default_name).resolve()
            origins[key] = f"기본값(pmodel.toml 옆 {default_name}/)"
        else:
            missing.append(env_name)
    if missing:     # pmodel.toml 을 못 찾음(PMODEL_CONFIG 가 없는 파일을 가리키는 갈래는 find_config 의 config_invalid) — §5.11.6 ②
        at = str(Path(start or Path.cwd()).resolve())
        raise SettingsMissing(Problem("settings_missing", f"경로를 정할 수 없다 — 찾지 못한 파일: {CONFIG_FILENAME}(찾은 곳: {at} 와 그 위) · "
                                      f"환경 변수 {'·'.join(missing)} 도 없음", at, "같은 명령"))
    return Settings(
        config_file=cfg,
        corpus_dir=values["corpus_dir"],
        output_dir=values["output_dir"],
        work_dir=values["work_dir"],
        recipe=doc.get("recipe"),
        hosts=doc.get("hosts", {}),
        images=doc.get("images", {}),
        endpoints=doc.get("endpoints", {}),
        env_file=(base / Path(doc.get("env_file", ENV_FILE_DEFAULT)).expanduser()).absolute() if base is not None else None,
        env_file_explicit="env_file" in doc,
        origins=origins,
    )


def describe(settings: Settings) -> list[dict[str, object]]:
    """지금 쓰는 경로·출처·존재 여부. 화면(`pmodel status` 머리말 등)이 그대로 쓴다."""
    return [
        {
            "key": key,
            "path": str(settings.path(key)),
            "origin": settings.origins[key],
            "exists": settings.path(key).exists(),
        }
        for key in PATH_KEYS
    ]


def offline_env(base: Mapping[str, str] | None = None) -> dict[str, str]:
    """도구 subprocess 에 넘길 env. `base`(기본 os.environ) 사본에 오프라인 값을 **강제**한다."""
    out = dict(os.environ if base is None else base)
    out.update(OFFLINE_ENV)
    return out


# ── 원천 레지스트리(sources.toml) → 도구 파라미터 (설계 §6.6, §7 권리 레지스트리) ─────────

#: 원천 항목 키 → 같은 이름이 아닌 도구 파라미터. 언제나 옮긴다.
SOURCE_RENAMED = {"adapter": "adapter", "location": "inputs", "id_fields": "id_fields"}
#: 있을 때만 같은 이름의 파라미터로 옮기는 키(R3: QA 원천의 origin_method·origin_model·qa_id_fields·out_of_scope_subsets,
#: D2-0061·D2-0072 ①; R5: 검토 수준·구성요소 출처·제3자 표지·등록만 하위·split 색인 — 생산자 계약 판 7).
SOURCE_PASSTHROUGH = ("attachments", "join", "origin_method", "origin_model", "qa_id_fields", "out_of_scope_subsets",
                      "review", "origin_parts", "third_party_excerpt", "register_only_subsets", "split_index",
                      "meta_index", "language_index", "language_script_subsets", "record_exclusions")
#: 파라미터로 가지 않는 키 — resolved_config source_review 로 가는 것과 기록용.
SOURCE_REVIEW_KEYS = ("pending_human_decision", "basis")
SOURCE_INFO_KEYS = ("format", "retention", "cutoff", "license", "terms_url", "terms_sha256", "basis_note")
SOURCE_ENTRY_KEYS = (*SOURCE_RENAMED, *SOURCE_PASSTHROUGH, *RIGHT_ACTIONS, *SOURCE_REVIEW_KEYS, *SOURCE_INFO_KEYS)
SOURCE_TOP_KEYS = ("schema_version", "actions")
#: origin_model 을 적을 수 있는 origin_method 값(llm_permitted 는 필수, llm_prohibited 는 선택).
ORIGIN_MODEL_METHODS = ("llm_permitted", "llm_prohibited")


@dataclass(frozen=True)
class SourceRegistry:
    entries: Mapping[str, Mapping[str, Any]]
    source: str
    problems: tuple[str, ...] = ()

    def entry(self, key: str) -> Mapping[str, Any]:
        if key not in self.entries:
            near = difflib.get_close_matches(key, list(self.entries), n=3)
            raise ConfigError(
                f"원천 레지스트리에 원천 {key!r} 가 없음 — 적히지 않은 원천은 쓸 수 없음(D2-0034).\n"
                f"  {'가까운 이름: ' + ', '.join(near) if near else '원천 키: ' + ', '.join(sorted(self.entries))} ({self.source})"
            )
        return self.entries[key]


def _check_source_entry(key: str, e: Mapping[str, Any], problems: list[str]) -> None:
    at = f"[{key}]"
    for k in e:
        if k not in SOURCE_ENTRY_KEYS:
            near = difflib.get_close_matches(k, SOURCE_ENTRY_KEYS, n=1, cutoff=0.7)
            problems.append(f"{at}: 모르는 키 {k!r}" + (f" — {near[0]!r} 의 오타인가?" if near else "") + " (모르는 키는 무시하지 않음)")
    if not isinstance(e.get("adapter"), str) or not e.get("adapter"):
        problems.append(f"{at}: adapter 가 비어 있지 않은 문자열이어야 함 (값 {e.get('adapter')!r})")
    loc = e.get("location")
    if not (isinstance(loc, list) and loc and all(isinstance(x, str) and x for x in loc)):
        problems.append(f"{at}: location 은 비지 않은 문자열 목록(corpus_dir 기준 상대 glob)이어야 함 (값 {loc!r})")
    else:
        for x in loc:
            r = _relative_path_problem(x)
            if r is not None:
                problems.append(f"{at}: location {x!r} — {r}")
    for a in RIGHT_ACTIONS:
        if a in e and e[a] not in RIGHT_LEVELS:
            problems.append(f"{at}: {a} = {e[a]!r} ∉ {{{', '.join(RIGHT_LEVELS)}}}")
    if not isinstance(e.get("pending_human_decision"), bool):
        problems.append(f"{at}: pending_human_decision(true|false) 이 "
                        f"{'없음' if 'pending_human_decision' not in e else '참·거짓 값이 아님'} — 모든 원천 항목에 필수 "
                        f"— 사람 결정: 권리를 사람이 확정했으면 false, 아니면 true, 근거는 basis 에 적는다")
    for k in ("id_fields", "qa_id_fields", "out_of_scope_subsets"):
        if k in e and not isinstance(e[k], list):
            problems.append(f"{at}: {k} 는 목록이어야 함 (값 {e[k]!r})")
    if "origin_method" in e and (not isinstance(e["origin_method"], str) or not e["origin_method"]):
        problems.append(f"{at}: origin_method 는 비어 있지 않은 문자열 (값 {e['origin_method']!r})")
    if "origin_model" in e and (not isinstance(e["origin_model"], str) or not e["origin_model"].strip()):
        problems.append(f"{at}: origin_model 은 비어 있지 않은 문자열(생성 모델 이름 — 앞뒤 공백을 뗀 뒤) (값 {e['origin_model']!r})")
    # origin_model 짝(계약 판 6 D2-0072 ①, 판 7 §12.8 ⑩): llm_permitted 면 필수, llm_prohibited 면 선택(밝혀진 모델 이름), 그 밖에는 없음
    # — 빠지면 레코드마다 null 이 조용히 실린다.
    if e.get("origin_method") == "llm_permitted" and "origin_model" not in e:
        problems.append(f"{at}: origin_method = llm_permitted 인데 origin_model 이 없다 — 생성 모델 이름을 origin_model 에 적음")
    if "origin_model" in e and e.get("origin_method") not in ORIGIN_MODEL_METHODS:
        now = e["origin_method"] if isinstance(e.get("origin_method"), str) and e["origin_method"] else "없음"
        problems.append(f"{at}: origin_model 은 origin_method = llm_permitted(필수)·llm_prohibited(선택) 일 때만 적는다"
                        f"(지금 origin_method: {now}) — 그 원천 항목에서 origin_model 을 지우거나 origin_method 를 확인한다")
    for k in ("attachments", "join"):
        if k in e and not isinstance(e[k], Mapping):
            problems.append(f"{at}: {k} 는 표여야 함 (값 {e[k]!r})")
    if "meta_index" in e:
        problems += _meta_index_problems(at, e.get("meta_index"))


def load_sources(path: Path, *, strict: bool = False) -> SourceRegistry:
    """원천 레지스트리를 읽는다. 모르는 키·틀린 권리 값·빠진 필수 키는 로드 때 `.problems`(strict 면 ConfigError)."""
    p = Path(path)
    try:
        with open(p, "rb") as f:
            doc = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(f"원천 레지스트리를 읽지 못함: {p} — {e}") from e
    problems: list[str] = []
    entries: dict[str, Mapping[str, Any]] = {}
    for k, v in doc.items():
        if isinstance(v, Mapping):
            _check_source_entry(k, v, problems)
            entries[k] = v
        elif k not in SOURCE_TOP_KEYS:
            problems.append(f"{p}: 모르는 최상위 키 {k!r} (아는 것: {', '.join(SOURCE_TOP_KEYS)})")
    if "actions" in doc and list(doc["actions"]) != list(RIGHT_ACTIONS):
        problems.append(f"{p}: actions {doc['actions']!r} ≠ spine 의 행위 {len(RIGHT_ACTIONS)}개 {list(RIGHT_ACTIONS)!r}")
    reg = SourceRegistry(entries=entries, source=str(p), problems=tuple(problems))
    if strict and problems:
        raise ConfigError(f"{p}: 원천 레지스트리 문제:\n  " + "\n  ".join(problems))
    return reg


def source_entry_params(reg: SourceRegistry, key: str) -> tuple[dict[str, Any], dict[str, str]]:
    """run 의 `source_entry` → (도구 파라미터, origin). origin 은 모두 `recipe`(그 값을 끌어온 배선이 레시피의 run, §6.6).

    rights 는 원천 항목에 적힌 행위만 옮긴다(적히지 않은 행위 = deny 는 읽는 쪽 규칙) — 원천 항목의 명시 값과 기본값을
    구분해 기록하기 위함(D2-0072 ⑧; 7개를 deny 로 채워도 params_hash 는 같다 — 도구의 파라미터 기본값이 이미 deny).
    """
    e = reg.entry(key)
    params: dict[str, Any] = {"source": key}
    for src, dst in SOURCE_RENAMED.items():
        v = e.get(src)
        params[dst] = list(v) if isinstance(v, list) else ([] if v is None and src == "id_fields" else copy.deepcopy(v))
    params["rights"] = {a: e[a] for a in RIGHT_ACTIONS if a in e}
    for k in SOURCE_PASSTHROUGH:
        if k in e:
            params[k] = copy.deepcopy(e[k])
    return params, {k: "recipe" for k in params}


def source_review(reg: SourceRegistry, key: str) -> dict[str, Any]:
    """resolved_config 의 `source_review` — 원천 항목의 권리 확정 여부(실행을 막지 않음, status 의 「권리 미결」)."""
    e = reg.entry(key)
    if not isinstance(e.get("pending_human_decision"), bool):
        raise ConfigError(f"{reg.source} 의 [{key}] 에 pending_human_decision(true|false) 이 없거나 참·거짓 값이 아님 "
                          f"— 사람 결정: 권리를 사람이 확정했으면 false, 아니면 true, 근거는 basis 에 적는다")
    basis = e.get("basis")
    return {"source": key, "pending_human_decision": e["pending_human_decision"],
            "basis": list(basis) if isinstance(basis, list) else basis}


def output_name_hint(params: Mapping[str, Any], role: str) -> str:
    """outputs 에 적을 산출물 이름의 꼴 — 원천 키의 `_` → `-` 에 `-<역할>`(설계 §6.3 이름 문법). 원천이 없으면 자리표시."""
    src = params.get("source")
    return f"{src.replace('_', '-')}-{role}" if isinstance(src, str) and src else "<산출물 이름>"


def check_run_outputs(decl: ToolDecl, params: Mapping[str, Any], outputs: Mapping[str, Any], *, command: str | None = None,
                      recipe: str | Path, stage: str, run_id: str) -> list[str]:
    """레시피 run 의 `outputs` 키 집합 = 그 run 에서 생기는 역할 집합(R1). 빈 목록 = 맞음.

    문구는 어느 파일(`recipe`)의 어느 단계·run 인지와 고칠 꼴을 적는다 — 셋 다 기본값 없이 받는다(「?」 금지).
    """
    at = f"{recipe} stages.{stage} 의 run {run_id}"
    try:
        want = decl.roles_for(params, command=command)
    except ValueError as e:
        return [f"{at}: {e}"]
    out = []
    for r in want:
        if r not in outputs:
            p = decl.produce(r)
            why = f"(어댑터 {params.get('adapter')!r} 가 [adapters].{p.adapter_in} 에 듦)" if p.adapter_in else "(언제나 생김)"
            hint = output_name_hint(params, r)
            out.append(f"{at}: outputs 에 역할 {r!r} 가 없다 {why} — 그 run 의 outputs 에 `{r}: {hint}` 를 적음"
                       f"{'(원천 키의 `_`→`-` + `-' + r + '`)' if hint != '<산출물 이름>' else ''}")
    for r in outputs:
        if r not in want:
            if r in decl.roles():
                p = decl.produce(r)
                why = f"명령 {command} 에서 생기지 않는다([[produces]].commands {list(p.commands)} 밖)" if p.adapter_in is None \
                    else f"이 어댑터({params.get('adapter')!r})에서 생기지 않는다([adapters].{p.adapter_in} 밖)"
                out.append(f"{at}: 역할 {r!r} 은 {why} — 그 run 의 outputs 에서 지움")
            else:
                out.append(f"{at}: outputs 의 {r!r} 는 {decl.name} 의 [[produces]] 역할이 아니다 (역할: {', '.join(decl.roles())})")
    for r, name in outputs.items():
        try:
            check_name(str(name))
        except ManifestError as e:
            out.append(f"{at}: outputs.{r} — {e}")
    return out


# ── run 이 쓰는 원천 항목의 새 키(R5, 생산자 계약 판 7 §12.3·§12.6·§12.8 ①) ─────────────────────

#: review 가 필수인 origin_method 값 — 모델이 만든 기록은 원천의 사람 검토 공정을 적는다(검토가 없으면 level = none).
REVIEW_REQUIRED_METHODS = ("llm_permitted", "llm_assisted")
REVIEW_KEYS = ("level", "by", "coverage")
SPLIT_INDEX_KEYS = ("path", "sha256", "key_column", "split_column", "subset_column", "split_map")
SPLIT_INDEX_OPTIONAL = ("subset_column",)
#: meta_index 의 닫힌 키(§13.4 ①·§13.10 표·spine.md §4 R5).
META_INDEX_KEYS: frozenset[str] = frozenset({"path", "sha256", "source"})
#: split 색인 자리 — 원천 디렉터리(location 의 고정 앞부분이나 그 위) 아래의 반입 파일 목록.
SPLIT_INDEX_TAIL = ("_intake", "members.tsv")
#: 닫힌 목록 이름(types.toml 의 enums) — 값은 사전에서 읽는다(spine 에 값을 두지 않음).
ENUM_ORIGIN_METHOD, ENUM_ORIGIN_PART, ENUM_REVIEW_LEVEL, ENUM_REVIEW_BY = (
    "origin_method", "origin_part", "review_level", "review_by")
_GLOB_CHARS = "*?["


def _static_dir(glob: str) -> PurePosixPath:
    """location glob 의 첫 와일드카드 앞 디렉터리(와일드카드가 없으면 그 파일의 디렉터리)."""
    parts = PurePosixPath(glob).parts
    head = []
    for p in parts:
        if any(c in p for c in _GLOB_CHARS):
            break
        head.append(p)
    else:
        head = head[:-1]
    return PurePosixPath(*head) if head else PurePosixPath(".")


def _carries_review(decl: ToolDecl, params: Mapping[str, Any], types: TypeRegistry) -> bool:
    """그 run 이 review 를 싣는 타입(enums 에 review_level 이 있는 타입이나 그 하위)을 내나."""
    holders = [t for t, s in types.types.items()
               if isinstance(s.extra.get("enums"), Mapping) and ENUM_REVIEW_LEVEL in s.extra["enums"]]
    try:
        roles = decl.roles_for(params)
    except ValueError:  # 어댑터 문제는 check_run_outputs 가 보고한다
        return False
    tys = [decl.produce(r).type for r in roles]
    return any(types.has(t) and any(types.is_a(t, h) for h in holders) for t in tys)


def _id_field_problems(at: str, key: str, items: list) -> list[str]:
    out = []
    for i, it in enumerate(items):
        f = it.get("field") if isinstance(it, Mapping) else None
        where = f"{at}: {key}[{i}].field = {f!r}"
        if not isinstance(f, str) or not f:
            out.append(f"{where} — 비어 있지 않은 문자열이어야 함")
        elif "[" in f or "]" in f:
            out.append(f"{where} — 배열 경로는 쓰지 않음. metadata.src 에 펴진 키 이름(배열 원소의 필드는 잎 이름)을 적음")
        elif f.count(".") > 1 or not all(f.split(".")):
            out.append(f"{where} — 점은 잎 이름이 겹칠 때의 `<바로 위 부모>.<잎>` 한 번만 씀")
    return out


def _str_list(v: Any) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) and x for x in v)


def check_run_source(decl: ToolDecl, reg: SourceRegistry, key: str, params: Mapping[str, Any], *,
                     recipe: str | Path, stage: str, run_id: str, types: TypeRegistry | None = None) -> list[str]:
    """레시피 run 이 원천 `key` 를 source_entry 로 쓸 때 그 원천 항목의 판 7 키를 본다(R5). 빈 목록 = 맞음.

    로드(load_sources)가 아니라 run 이 쓸 때만 본다 — run 이 없는 원천 행은 그 어댑터 회차에 채운다. `params` 는 그 run 의
    도구 파라미터(source_entry_params 결과 + params_from_config). 닫힌 목록 값은 타입 사전(types)의 enums 에서 읽는다.
    """
    types = default_registry() if types is None else types
    at = f"{recipe} stages.{stage} 의 run {run_id}: {reg.source} [{key}]"
    e = reg.entry(key)
    out: list[str] = []
    enums: dict[str, tuple[str, ...]] = {}
    for n in (ENUM_ORIGIN_METHOD, ENUM_ORIGIN_PART, ENUM_REVIEW_LEVEL, ENUM_REVIEW_BY):
        try:
            enums[n] = types.enum(n)
        except KeyError as x:
            out.append(f"{at}: {x.args[0]}")
    methods, parts = enums.get(ENUM_ORIGIN_METHOD), enums.get(ENUM_ORIGIN_PART)
    om = e.get("origin_method")
    if om is not None and methods is not None and om not in methods:
        out.append(f"{at}: origin_method = {om!r} ∉ {{{', '.join(methods)}}}")
    for k in ("id_fields", "qa_id_fields"):
        if isinstance(e.get(k), list):
            out += _id_field_problems(at, k, e[k])
    rv = e.get("review")
    if "review" in e:
        if not isinstance(rv, Mapping) or set(rv) != set(REVIEW_KEYS):
            out.append(f"{at}: review 는 {{{', '.join(REVIEW_KEYS)}}} 세 키의 표여야 한다 (값 {rv!r})")
        else:
            for k, n in (("level", ENUM_REVIEW_LEVEL), ("by", ENUM_REVIEW_BY)):
                if n in enums and rv[k] not in enums[n]:
                    out.append(f"{at}: review.{k} = {rv[k]!r} ∉ {{{', '.join(enums[n])}}}")
            if not isinstance(rv["coverage"], list) or not all(isinstance(x, str) for x in rv["coverage"]):
                out.append(f"{at}: review.coverage 는 문자열 목록(원천 설명서의 검토 단계 서술) (값 {rv['coverage']!r})")
    elif om in REVIEW_REQUIRED_METHODS and _carries_review(decl, params, types):
        out.append(f"{at}: origin_method = {om} 인 원천인데 review 가 없다 — 원천 설명서의 사람 검토 공정을 "
                   f"review = {{ level, by, coverage = [...] }} 로 적음(검토 공정이 없으면 level = \"none\", by = \"unknown\", coverage = [])")
    op = e.get("origin_parts")
    if "origin_parts" in e:
        if not isinstance(op, Mapping):
            out.append(f"{at}: origin_parts 는 표여야 함 (값 {op!r})")
        else:
            for k, v in op.items():
                if parts is not None and k not in parts:
                    out.append(f"{at}: origin_parts 의 키 {k!r} ∉ {{{', '.join(parts)}}}")
                if methods is not None and v not in methods:
                    out.append(f"{at}: origin_parts.{k} = {v!r} ∉ {{{', '.join(methods)}}}")
    tp = e.get("third_party_excerpt")
    if "third_party_excerpt" in e:
        if not _str_list(tp):
            out.append(f"{at}: third_party_excerpt 는 구성요소 이름 목록이어야 함 (값 {tp!r})")
        elif parts is not None and (bad := [x for x in tp if x not in parts]):
            out.append(f"{at}: third_party_excerpt 의 {bad} ∉ {{{', '.join(parts)}}}")
    ro = e.get("register_only_subsets")
    if "register_only_subsets" in e:
        if not _str_list(ro):
            out.append(f"{at}: register_only_subsets 는 하위 이름 목록이어야 함 (값 {ro!r})")
        elif both := sorted(set(ro) & set(e.get("out_of_scope_subsets") or [])):
            out.append(f"{at}: 하위 {both} 가 register_only_subsets 와 out_of_scope_subsets 둘에 있음 — 한쪽에만 둠"
                       f"(등록만 = 언제나 등록만, 범위 밖 = 사람이 include 로 바꿀 수 있음)")
    if "split_index" in e:
        out += _split_index_problems(at, e.get("split_index"), e.get("location"))
    if "record_exclusions" in e:
        out += _record_exclusions_problems(at, e.get("record_exclusions"))
    return out


#: record_exclusions 원소의 필수 키(+선택 pair)와 까닭의 닫힌 값 — 꼴만 본다(원천에 있는 id 인지·쌍의 일치는 도구 precheck 의 일).
RECORD_EXCLUSION_REQUIRED = ("id", "reason", "decision")
RECORD_EXCLUSION_REASONS = ("answer_conflict", "duplicate_item")


def _record_exclusions_problems(at: str, ex: Any) -> list[str]:
    """record_exclusions 꼴 — 목록, 원소마다 {id, reason, decision}(+선택 pair) 비지 않은 문자열, reason 은 닫힌 값."""
    if not isinstance(ex, list):
        return [f"{at}: record_exclusions 는 {{id, reason, decision}}(+ 선택 pair) 표의 목록이어야 함 (값 {ex!r})"]
    out = []
    for i, x in enumerate(ex):
        w, keys = f"{at}: record_exclusions[{i}]", set(x) if isinstance(x, dict) else set()
        if not isinstance(x, dict) or set(RECORD_EXCLUSION_REQUIRED) - keys or keys - {*RECORD_EXCLUSION_REQUIRED, "pair"}:
            out.append(f"{w} 는 {{id, reason, decision}}(+ 선택 pair) 표여야 함 (값 {x!r})")
            continue
        out += [f"{w}.{k} 는 비어 있지 않은 문자열 (값 {x[k]!r})" for k in (*RECORD_EXCLUSION_REQUIRED, "pair") if k in x and not (isinstance(x[k], str) and x[k].strip())]
        if isinstance(x["reason"], str) and x["reason"] not in RECORD_EXCLUSION_REASONS:
            out.append(f"{w}.reason = {x['reason']!r} ∉ {{{', '.join(RECORD_EXCLUSION_REASONS)}}}")
    return out


def _relative_path_problem(val: str) -> str | None:
    """절대경로이거나 '..' 성분을 가지면 이유 문자열 반환, 그렇지 않으면 None.

    빈 문자열 여부는 호출 전에 따로 검사한다.
    location 항목·meta_index.path 가 공유한다(같은 기준·같은 함수, D2-0054).
    """
    sp = PurePosixPath(val)
    if sp.is_absolute():
        return "절대경로 — corpus_dir 기준 상대경로만 씀"
    if ".." in sp.parts:
        return "'..' 성분 포함 — 상위 디렉터리 탈출 금지"
    return None


def _meta_index_problems(at: str, mi: Any) -> list[str]:
    """meta_index 꼴 검사 — 로드 시점(§13.4 ①·spine.md §4 R5). 빈 목록 = 맞음.

    꼴: `{path: str, sha256: 64자리 소문자 hex, source: str}`. 그 밖 키 거부.
    path 는 corpus_dir 기준 상대경로여야 한다(절대경로·'..' 성분 거부).
    """
    if not isinstance(mi, Mapping) or set(mi) != META_INDEX_KEYS:
        return [f"{at}: meta_index 는 {{{', '.join(sorted(META_INDEX_KEYS))}}} 세 키의 표여야 함 (값 {mi!r})"]
    out = []
    if not isinstance(mi["path"], str) or not mi["path"]:
        out.append(f"{at}: meta_index.path 는 비어 있지 않은 문자열 (값 {mi['path']!r})")
    else:
        reason = _relative_path_problem(mi["path"])
        if reason is not None:
            out.append(f"{at}: meta_index.path = {mi['path']!r} — {reason}")
    sha = mi["sha256"]
    if not isinstance(sha, str) or len(sha) != 64 or not sha or set(sha) - set("0123456789abcdef"):
        out.append(f"{at}: meta_index.sha256 는 소문자 64 hex (값 {sha!r})")
    if not isinstance(mi["source"], str) or not mi["source"]:
        out.append(f"{at}: meta_index.source 는 비어 있지 않은 문자열 (값 {mi['source']!r})")
    return out


def _split_index_problems(at: str, si: Any, location: Any) -> list[str]:
    need = [k for k in SPLIT_INDEX_KEYS if k not in SPLIT_INDEX_OPTIONAL]
    if not isinstance(si, Mapping) or [k for k in need if k not in si] or set(si) - set(SPLIT_INDEX_KEYS):
        return [f"{at}: split_index 는 {', '.join(need)}(+ 선택 {', '.join(SPLIT_INDEX_OPTIONAL)}) 의 표여야 한다 (값 {si!r})"]
    out = []
    p = si["path"]
    sp = PurePosixPath(p) if isinstance(p, str) and p else None
    if sp is None or sp.is_absolute() or ".." in sp.parts or sp.parts[-2:] != SPLIT_INDEX_TAIL or len(sp.parts) < 3:
        out.append(f"{at}: split_index.path = {p!r} — corpus_dir 기준 상대경로 `<원천 디렉터리>/{'/'.join(SPLIT_INDEX_TAIL)}` 여야 함")
    else:
        home = PurePosixPath(*sp.parts[:-2])
        dirs = [_static_dir(g) for g in location if isinstance(g, str)] if isinstance(location, list) else []
        if not any(home == d or home in d.parents for d in dirs):
            out.append(f"{at}: split_index.path = {p!r} 가 이 원천 location 의 디렉터리({', '.join(map(str, dirs)) or '없음'}) "
                       f"또는 그 위에 있지 않음 — 그 원천의 반입 목록만 씀")
    if not isinstance(si["sha256"], str) or len(si["sha256"]) != 64 or set(si["sha256"]) - set("0123456789abcdef"):
        out.append(f"{at}: split_index.sha256 은 소문자 64 hex (값 {si['sha256']!r}) — 바이트 대조는 도구 precheck")
    for k in ("key_column", "split_column"):
        if not isinstance(si[k], str) or not si[k]:
            out.append(f"{at}: split_index.{k} 는 비어 있지 않은 열 이름 (값 {si[k]!r})")
    if "subset_column" in si and (not isinstance(si["subset_column"], str) or not si["subset_column"]):
        out.append(f"{at}: split_index.subset_column 은 열 이름(없으면 키를 적지 않음) (값 {si['subset_column']!r})")
    sm = si["split_map"]
    if not isinstance(sm, Mapping) or not sm or not all(isinstance(v, str) and v for v in sm.values()):
        out.append(f"{at}: split_index.split_map 은 {{원천 값 = 분할 이름}} 표여야 함 (값 {sm!r})")
    return out


# ── enabled_by 의 실행 값(R6, §12.8 ③) ──────────────────────────────────────────

#: enabled_by 가 가리키는 config 값 중 실행하는 둘. 그 밖의 모든 값(false·없음·그 밖의 문자열) = 건너뜀.
ENABLED_REGISTER_ONLY = "register_only"
#: 등록만 실행에서 spine 이 넣는 도구 파라미터 — 레시피가 직접 주지 않는다.
REGISTER_ONLY_PARAM = "register_only"


@dataclass(frozen=True)
class RunEnable:
    run: bool
    inject: Mapping[str, Any]        # spine 이 넣는 도구 파라미터
    problems: tuple[str, ...] = ()   # 레시피 오류(있으면 run = False)
    note: str = ""                   # 건너뜀 이유·경고(화면용)


def run_enable(decl: ToolDecl, value: Any, given: Any, *, enabled_by: str, recipe: str | Path, stage: str,
               run_id: str, forced: bool = False) -> RunEnable:
    """run 을 돌리나 — `value` = enabled_by 가 가리키는 config 값, `given` = 레시피가 그 run 에 주는 파라미터 이름들.

    true = 실행, "register_only" = 실행하되 도구 파라미터 register_only = true 를 spine 이 넣음(도구 [parameters] 에 없으면
    레시피 오류), 그 밖 = 건너뜀. `forced`(직접 지정 실행)도 묶음 스위치와 등록만 경계를 넘지 않는다.
    """
    at = f"{recipe} stages.{stage} 의 run {run_id}"
    probs = []
    if REGISTER_ONLY_PARAM in set(given):
        probs.append(f"{at}: 파라미터 {REGISTER_ONLY_PARAM!r} 는 spine 이 넣는다 — 레시피에서 지우고, 등록만 실행은 "
                     f"{enabled_by} 의 config 값을 \"{ENABLED_REGISTER_ONLY}\" 로 둠")
    if value is True:
        return RunEnable(not probs, {}, tuple(probs))
    if value == ENABLED_REGISTER_ONLY:
        if REGISTER_ONLY_PARAM not in decl.parameters:
            probs.append(f"{at}: {enabled_by} = \"{ENABLED_REGISTER_ONLY}\" 인데 도구 {decl.name} 의 [parameters] 에 "
                         f"{REGISTER_ONLY_PARAM!r} 가 없다 — 이 도구는 등록만 실행을 받지 않음(config 값을 true 나 false 로)")
        return RunEnable(not probs, {REGISTER_ONLY_PARAM: True}, tuple(probs), "등록만(원천 파일만 등록, 문서·기록 없음)")
    shown = "없음" if value is None else repr(value)
    return RunEnable(False, {}, tuple(probs), f"건너뜀: {enabled_by} = {shown} (실행 값은 true·\"{ENABLED_REGISTER_ONLY}\")")


# ── 표본 산출물(R7, 설계 §2.3 규칙 9) ───────────────────────────────────────────

#: 배수(전체 실행이 표본 외삽값의 몇 배를 넘으면 알리나)는 코드에 두지 않는다 — config `compute.extrapolation_alert_factor`
#: 한 곳(설계 원칙 10, D2-0093·D2-0135 ⑥). 호출자(spine 실행기)가 읽어 `factor` 로 준다.
EXTRAPOLATED_MEASURES = ("wall_seconds", "peak_rss_mb")
TEST_KNOBS = ".test_knobs"     # measure `<도구>.test_knobs` — 시험용 env 가 켜진 실행의 표지(vertical-slice §A6·§A11 S6)


def test_knobs_of(artifact_dir: Path) -> dict | None:
    """산출물 measures 의 `<도구>.test_knobs` 중 null 이 아닌 것({measure 이름: 값}). 없으면 None. 못 읽은 measures 는 표지 없음으로 치지 않음."""
    try:
        meas = json.loads((Path(artifact_dir) / MEASURES_NAME).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return {"measures.json": f"읽지 못함 — {e}"}
    hit = {k: v for k, v in meas.items() if k.endswith(TEST_KNOBS) and v is not None} if isinstance(meas, dict) else {"measures.json": "표가 아님"}
    return hit or None


def promotion_problems(artifact_dir: Path) -> list[str]:
    """승격 사건을 받기 전 검사 — 표본 실행 산출물은 받지 않는다. 빈 목록 = 받을 수 있음."""
    d = Path(artifact_dir)
    try:
        m = read_manifest(d)
        if m is None:
            return [f"manifest 가 없다 — 완료된 산출물이 아님: {d}"]
        if is_sample_artifact(m, d):
            ps = read_resolved_config(d / RESOLVED_CONFIG_NAME)["body"]["params"]     # 실제 쓴 옵션 이름(§5.18.3)
            o = "·".join(f"--{k}" for k in ("sample", "limit") if ps.get(k) is not None)
            return [f"표본 실행({o})으로 만든 산출물이라 승격 사건을 받지 않는다: {d} — 그 단계를 {o} 없이 다시 돌려 만든 전체 산출물을 승격함"]
    except ManifestError as e:
        return [f"승격 대상이 표본 산출물인지 판정하지 못했다 — 받지 않는다: {e}"]
    if (k := test_knobs_of(d)) is not None:
        return [f"시험 손잡이(시험용 env)가 켜진 실행의 산출물이라 승격 사건을 받지 않는다: {d} — {k} · 그 env 없이 다시 돌려 만든 산출물을 승격함"]
    return []


def extrapolation_alerts(tool: str, sample_measures: Mapping[str, Any], full_measures: Mapping[str, Any], *,
                         factor: float | None) -> list[str]:
    """표본 실행의 `<도구>.extrapolated_full` 과 전체 실행의 `<도구>.wall_seconds`·`<도구>.peak_rss_mb` 대조(공용 이름 규약).

    알림만 낸다(막지 않음). 한쪽 값이 없으면 「같다」가 아니라 「대조하지 못함」 줄을 낸다. 표본 외삽에 키가 없는 축은 대조하지 않는다.
    """
    if not isinstance(factor, (int, float)) or isinstance(factor, bool) or factor <= 0:
        return [f"대조하지 못함: 배수 compute.extrapolation_alert_factor = {factor!r} 가 양수가 아님(config.yaml)"]
    ext = sample_measures.get(f"{tool}.extrapolated_full")
    if not isinstance(ext, Mapping):
        return [f"대조하지 못함: 표본 실행 measures 에 {tool}.extrapolated_full 이 없음"]
    axes = [k for k in EXTRAPOLATED_MEASURES if k in ext]      # 대조 축 = 표본 외삽에 키가 있는 것만(없는 축은 줄을 내지 않음 — 도구가 그 외삽을 내지 않는다고 정한 것)
    if not axes:
        return [f"대조하지 못함: 표본 실행 measures 의 {tool}.extrapolated_full 에 {'·'.join(EXTRAPOLATED_MEASURES)} 키가 하나도 없음"]
    out = []
    for k in axes:
        e, f = ext.get(k), full_measures.get(f"{tool}.{k}")
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (e, f)):
            out.append(f"대조하지 못함: {k} — 외삽값 {e!r}, 전체 실행 {tool}.{k} = {f!r}")
        elif not e:      # 표본 측정값 0 — 외삽에 뜻이 없음(알림 없음, spine.md §5.11.6 ⑥)
            continue
        elif f > factor * e:
            out.append(f"알림: 전체 실행의 {k} = {f} 가 표본 외삽값 {e} 의 {factor:g}배를 넘음 — 표본이 원천을 "
                       f"대표하지 못했을 수 있음(설계 원칙 10)")
    return out
