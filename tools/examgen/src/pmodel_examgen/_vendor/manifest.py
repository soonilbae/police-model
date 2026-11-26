# vendored from: packages/pmodel-core/src/pmodel_core/manifest.py
# sha256: 2f0b2201b2736ceedd8e92901b976689371242cb65d89884f04b259f094818d0
"""산출물 manifest — 쓰기 규약(S4)·정체성(content_id)·계보(derivation_key).

이 파일은 **stdlib 만** 쓴다. 도구는 이 파일을 `pmodel_<도구>/_vendor/manifest.py` 로 그대로 복사해
쓰고 pmodel-core 를 의존성에 넣지 않는다(설계 §2.3 규칙 1). 그래서 pmodel_core 의 다른 모듈을
import 하지 않는다. 규칙을 바꾸면 `MANIFEST_RULES_VERSION` 을 올린다 — 이 값은 derivation_key 에
들어가므로 규칙이 바뀌면 캐시가 맞지 않게 된다.

규약 (docs/design/architecture.md §6.3, D2-0044, D2-0053):

- 쓰기: `<output_dir>/_tmp-<uuid>/` 에 내용을 쓰고 → manifest.json 을 **마지막에** 쓰고 →
  `<output_dir>/<tool>/<name>/<content_id 앞 12자>/` 로 rename. manifest 가 없는 디렉터리는
  존재하지 않는 것이다.
- content_id: 디렉터리의 모든 파일 − {최상위 manifest.json, measures.json, logs/, 어디서든 *.tmp}.
  resolved_config.yaml 은 포함. 리프 행 = `<NFC 상대경로>\\0<size>\\0<sha256>`, 경로 정렬,
  루트 = sha256("\\n".join(행)). mtime·uid 는 넣지 않는다.
- resolved_config.yaml = 고정 머리 세 줄(규칙 판·본문의 함수) + 키 정렬 JSON 본문. 실행 문맥(argv·dotlist·
  레시피 경로/sha256·origin·루트 경로·호스트·시각)은 정체성이 아니므로 `logs/run_context.json` 에(D2-0059①).
- derivation_key: 명시 인자만으로 만든다. 선언에 없는 것을 붙이지 않는다(v1 해시 사슬 사고).
  정체성 입력 ⊆ 캐시 키 입력: 쓸 resolved_config.yaml 바이트의 sha256 이 키에 들어간다(§6.3, D2-0059).
- 계보 ⊆ 정체성(판 6, D2-0070): manifest.parents 의 모든 항목은 resolved_config 본문에 있다 — 같은 실행 안의
  parent 는 `parents_in_run: {역할: content_id}`, 다른 도구의 parent 는 params 안 art 참조 `{ref, content_id, path}`.
  그래서 parent 가 다르면 content_id 가 다르고, 같은 content_id 에 정착할 때 처음 manifest 의 parents 가 틀릴 수 없다.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import socket
import unicodedata
import uuid
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

#: 이 파일의 규칙 판. content_id·derivation_key·검사 규칙이 바뀌면 올린다.
MANIFEST_RULES_VERSION = 7
# 2: rights 행위 7개(§7). 3: 판 번호 장부(_versions.jsonl), resolved_config 머리.
# 4: resolved_config 머리는 규칙 판·단계·본문의 함수 세 줄뿐(실행 문맥 → logs/run_context.json), 본문 닫힌
#    키 목록, derivation_key 에 resolved_config_sha256, 이름 문법 `[a-z0-9][a-z0-9-]*` (+ 갈래 `.<variant>` 하나),
#    장부 이전 판을 장부에 옮겨 적음 (D2-0059, §6.3·§6.6)
# 5: 재실행 머리 = `# re-run: pmodel tool <tool> <command> -c resolved_config.yaml`(본문 값, 단계 인자 없음),
#    본문 tool·command 문법, run_context paths 의 origin 꼴·절대경로 검사 (§5.3·§6.6, 감사 M1·L2)
# 6: 본문 필수 키 `parents_in_run`(같은 실행의 parent 역할 → content_id, 없으면 {}) — 정체성·derivation_key 에
#    본문 digest 로 들어감. manifest.parents ⊆ 본문(parents_in_run ∪ params 의 art 참조) 교차 검사, parents 가
#    있으면 resolved_config 필수 (D2-0070, §6.3·§6.6)
# 7: rights 행위 10개(serve_passage·cross_border_process·release_weights, D2-0102 ⑧·D2-0111 ①), provenance_class 9값
#    (출처 값·mixed), 본문 선택 키 `source_inventory`(원천 목록 digest — 캐시 키에 본문 digest 로 듦), 표본 산출물 판정
#    `is_sample_artifact` 와 공용 오류 `input_is_sample` (생산자 계약 판 7, spine.md §4 R4·R7·R8·R9)

MANIFEST_NAME = "manifest.json"
MEASURES_NAME = "measures.json"
RESOLVED_CONFIG_NAME = "resolved_config.yaml"
LOGS_DIR = "logs"
#: 실행 문맥 기록(정체성 밖) — `<artifact>/logs/run_context.json`.
RUN_CONTEXT_NAME = "run_context.json"
TMP_SUFFIX = ".tmp"
TMP_DIR_PREFIX = "_tmp-"
#: 이름 디렉터리의 판 번호 장부 — 덧붙이기만 한다. 지워진 판의 번호를 다른 내용에 다시 주지 않는다.
VERSIONS_LEDGER = "_versions.jsonl"

#: content_id 에서 빼는 최상위 이름. 하위 디렉터리의 같은 이름은 내용으로 센다.
EXCLUDED_TOP_FILES = frozenset({MANIFEST_NAME, MEASURES_NAME})
EXCLUDED_TOP_DIRS = frozenset({LOGS_DIR})
#: 소스 digest 에서 빼는 것(캐시 파일).
SOURCE_EXCLUDED_DIRS = frozenset({"__pycache__"})
SOURCE_EXCLUDED_SUFFIXES = (".pyc", TMP_SUFFIX)

CONTENT_ID_PREFIX = "merkle:sha256:"
KEY_PREFIX = "sha256:"
ID_DIR_LEN = 12

#: 행위별 권리(설계 §7 권리 레지스트리, D2-0034·0039). 끝 셋은 판 7(D2-0102 ⑧ — 지문 제시·국외 처리·가중치 공개).
RIGHT_ACTIONS = (
    "download", "store", "train", "evaluate", "rag_index", "serve_output", "distribute",
    "serve_passage", "cross_border_process", "release_weights",
)
RIGHT_LEVELS = ("deny", "poc_only", "allow")  # 격자 순서. 없는 키 = deny
#: 산출물 단위 생성 출처 등급. 판 7 에서 기록의 출처 값과 `mixed`(기록마다 다름 — 기록을 읽고 거른다)를 더함.
PROVENANCE_CLASSES = (
    "human", "derived", "synthetic",
    "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise", "mixed",
)
PRODUCER_FIELDS = ("tool", "tool_version", "engine", "engine_versions", "image_digest", "git_sha")

#: §6.3 표의 필드 전부. 모르는 필드는 거부한다(도구 고유 값은 measures.json 으로).
MANIFEST_FIELDS = (
    "content_id", "files", "contract_version", "resumed_from", "derivation_key",
    "name", "version", "type", "provenance_class", "parents", "producer",
    "params_hash", "resolved_config", "tokenizer_line", "chat_line", "rights",
    "measures", "created", "host",
)
#: commit() 이 계산해 채우는 필드 — 호출자가 주면 거부한다.
COMPUTED_FIELDS = frozenset({"content_id", "files", "version", "created", "host"})

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
#: 이름·갈래 문법(§6.6). 점·밑줄·슬래시가 없으므로 `<name>.<variant>` 를 거꾸로 풀 수 있다.
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_CHUNK = 1 << 20


class ManifestError(Exception):
    """manifest 규약 위반 — 산출물을 남기지 않는다."""


# ── 정체성 ────────────────────────────────────────────────────────────────


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def file_sha256(path: Path, *, fsync: bool = False) -> str:
    """파일 sha256 hex. fsync=True 면 읽은 뒤 디스크에 내려 쓴다(rename 전 내구성)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(_CHUNK):
            h.update(chunk)
        if fsync:
            os.fsync(f.fileno())
    return h.hexdigest()


def _walk_files(
    root: Path,
    *,
    top_files: frozenset[str],
    top_dirs: frozenset[str],
    any_dirs: frozenset[str],
    suffixes: tuple[str, ...],
) -> list[tuple[str, Path]]:
    """(NFC 상대경로, 실제 경로) 목록, 경로 정렬. 심볼릭 링크는 거부한다."""
    root = Path(root)
    if not root.is_dir():
        raise ManifestError(f"디렉터리가 아니다: {root}")
    out: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        d = Path(dirpath)
        is_top = d == root
        keep_dirs = []
        for name in dirnames:
            p = d / name
            if p.is_symlink():
                raise ManifestError(f"심볼릭 링크는 산출물에 둘 수 없다: {p}")
            if name in any_dirs or (is_top and name in top_dirs):
                continue
            keep_dirs.append(name)
        dirnames[:] = keep_dirs
        for name in filenames:
            p = d / name
            if p.is_symlink():
                raise ManifestError(f"심볼릭 링크는 산출물에 둘 수 없다: {p}")
            if (is_top and name in top_files) or name.endswith(suffixes):
                continue
            rel = _nfc(p.relative_to(root).as_posix())
            out.append((rel, p))
    out.sort(key=lambda x: x[0])
    seen: set[str] = set()
    for rel, _ in out:
        if rel in seen:  # NFD/NFC 로만 다른 두 이름
            raise ManifestError(f"NFC 정규화하면 같아지는 경로가 둘이다: {rel}")
        seen.add(rel)
    return out


def content_files(root: Path) -> list[tuple[str, Path]]:
    """content_id 에 들어가는 파일 목록."""
    return _walk_files(
        root,
        top_files=EXCLUDED_TOP_FILES,
        top_dirs=EXCLUDED_TOP_DIRS,
        any_dirs=frozenset(),
        suffixes=(TMP_SUFFIX,),
    )


def file_entries(root: Path, *, fsync: bool = False) -> list[dict[str, Any]]:
    """manifest 의 files[] — [{path, size, sha256}], 경로 정렬."""
    return [
        {"path": rel, "size": p.stat().st_size, "sha256": file_sha256(p, fsync=fsync)}
        for rel, p in content_files(root)
    ]


def _merkle_root(entries: Iterable[Mapping[str, Any]]) -> str:
    rows = sorted(
        f"{_nfc(str(e['path']))}\0{int(e['size'])}\0{e['sha256']}" for e in entries
    )
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def content_id_from_entries(entries: Iterable[Mapping[str, Any]]) -> str:
    return CONTENT_ID_PREFIX + _merkle_root(entries)


def content_id(root: Path) -> str:
    """디렉터리의 content_id (`merkle:sha256:<hex>`)."""
    return content_id_from_entries(file_entries(root))


def tree_digest(paths: Iterable[Path], base: Path) -> str:
    """소스 digest — derivation_key 의 `source_digest`(tool.toml [source] include).

    경로는 `base`(호출자가 pmodel.toml 위치 등으로 준다) 상대. __pycache__·*.pyc 제외.
    """
    base = Path(base).resolve()
    entries: list[dict[str, Any]] = []
    for p in paths:
        p = Path(p).resolve()
        if p.is_file():
            files = [(p.name, p)]
        else:
            files = _walk_files(
                p,
                top_files=frozenset(),
                top_dirs=frozenset(),
                any_dirs=SOURCE_EXCLUDED_DIRS,
                suffixes=SOURCE_EXCLUDED_SUFFIXES,
            )
        for _, f in files:
            try:
                rel = f.relative_to(base).as_posix()
            except ValueError as e:
                raise ManifestError(f"소스가 기준 디렉터리 밖이다: {f} (기준 {base})") from e
            entries.append({"path": rel, "size": f.stat().st_size, "sha256": file_sha256(f)})
    seen: dict[str, Mapping[str, Any]] = {}
    for e in entries:
        seen[_nfc(e["path"])] = e
    return KEY_PREFIX + _merkle_root(seen.values())


# ── 계보 ──────────────────────────────────────────────────────────────────


def canonical_json(obj: Any) -> bytes:
    """키 정렬·공백 없는 JSON 바이트. 해시 입력은 전부 이것으로 만든다."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def _drop_none(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {str(k): _drop_none(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, (list, tuple)):
        return [_drop_none(v) for v in obj]
    return obj


def params_hash(params: Mapping[str, Any]) -> str:
    """정규화된 파라미터의 해시. None 값은 재귀로 뺀다(경로·호스트·시간 제외는 호출자 몫)."""
    return KEY_PREFIX + hashlib.sha256(canonical_json(_drop_none(params))).hexdigest()


def _check_parents(parents: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    out = []
    for p in parents:
        if set(p) != {"role", "content_id"}:
            raise ManifestError(f"parents 항목은 role·content_id 둘만 가진다: {dict(p)}")
        if not isinstance(p["role"], str) or not p["role"]:
            raise ManifestError(f"parents.role 이 비었다: {dict(p)}")
        if not is_content_id(p["content_id"]):
            raise ManifestError(f"parents.content_id 형식이 틀렸다: {p['content_id']!r}")
        out.append({"role": p["role"], "content_id": p["content_id"]})
    out.sort(key=lambda x: (x["role"], x["content_id"]))
    return out


def art_ref_content_ids(node: Any) -> set[str]:
    """params 안 art 참조(§6.6 `{ref, content_id, path}`)의 content_id 들 — 다른 도구 parent 가 정체성에 든 자리."""
    out: set[str] = set()
    if isinstance(node, Mapping):
        if "ref" in node and is_content_id(node.get("content_id")):
            out.add(node["content_id"])
        for v in node.values():
            out |= art_ref_content_ids(v)
    elif isinstance(node, (list, tuple)):
        for v in node:
            out |= art_ref_content_ids(v)
    return out


def lineage_problems(parents: Any, body: Mapping[str, Any]) -> list[str]:
    """계보 ⊆ 정체성(판 6, D2-0070): manifest.parents 와 resolved_config 본문의 대조. 빈 목록이면 통과.

    ① 본문 parents_in_run 의 (역할, content_id) 는 모두 manifest.parents 에 있다(정체성이 말하는 parent 를 기록이 뺌 X)
    ② manifest.parents 의 항목은 모두 parents_in_run[역할] 이거나 params 안 art 참조의 content_id 다 — 아니면 그 parent
       는 정체성 밖이라, 같은 내용이 다른 parent 로 다시 만들어질 때 처음 manifest 의 parents 가 남는다.
    """
    pir = body.get("parents_in_run")
    if not isinstance(parents, list) or not isinstance(pir, Mapping):
        return []
    got = {(p.get("role"), p.get("content_id")) for p in parents if isinstance(p, Mapping)}
    probs = [f"resolved_config.parents_in_run 의 {r}={c} 가 manifest.parents 에 없다"
             for r, c in sorted(pir.items()) if (r, c) not in got]
    arts = art_ref_content_ids(body.get("params"))
    for r, c in sorted(got, key=lambda x: (str(x[0]), str(x[1]))):
        if pir.get(r) != c and c not in arts:
            probs.append(f"manifest.parents 의 {r}={c} 가 정체성에 없다 — resolved_config 본문의 parents_in_run(같은 실행) "
                         f"이나 params 의 art 참조(다른 도구)에 적어야 한다(D2-0070)")
    return probs


def derivation_key(
    *,
    parents: Iterable[Mapping[str, Any]],
    params_hash: str,
    resolved_config_sha256: str | None,
    tool: str,
    tool_version: str,
    engine: str | None,
    engine_versions: Mapping[str, str] | None,
    contract_version: int,
    source_digest: str | None,
    image_digest: str | None,
    tokenizer_line: str | None,
    chat_line: str | None,
    seed: int | None,
) -> str:
    """캐시 키(D2-0031·0044). 모든 인자는 기본값이 없다 — 해당 없음은 None 을 명시한다.

    제외(의도): 실행기·호스트·시간·num_workers·저장소 git_sha. 기록은 manifest 에 남기되
    키에는 넣지 않는다(기록과 판정의 분리).

    resolved_config_sha256 = `resolved_config_sha256(body=…)` — 쓸 파일 바이트의 sha256 이고 실행
    전에 계산된다. resolved_config 를 쓰지 않는 도구만 None. 정체성 입력 ⊆ 캐시 키 입력(§6.3): 본문(예: 원천의
    권리 확정 여부)이 바뀌면 content_id 가 바뀌므로 키도 바뀌어야 한다. 본문에 cache_ignore 키가 없으므로 예외가 없다.
    같은 실행의 parent(본문 parents_in_run, 판 6)도 이 digest 로 들어간다 — 따로 인자를 두지 않는다. parents 가 있는데
    resolved_config_sha256 이 None 이면 거부한다(parent 가 정체성에 들 자리가 없다, D2-0070).
    """
    if not is_key(params_hash):
        raise ManifestError(f"params_hash 형식이 틀렸다: {params_hash!r}")
    if resolved_config_sha256 is not None and not is_key(resolved_config_sha256):
        raise ManifestError(f"resolved_config_sha256 형식이 틀렸다: {resolved_config_sha256!r}")
    if not isinstance(contract_version, int) or contract_version < 1:
        raise ManifestError(f"contract_version 은 1 이상 정수: {contract_version!r}")
    parents = _check_parents(parents)
    if parents and resolved_config_sha256 is None:
        raise ManifestError("parents 가 있으면 resolved_config_sha256 이 있어야 한다 — parent 는 resolved_config 본문으로 "
                            "정체성에 든다(D2-0070)")
    payload = {
        "manifest_rules_version": MANIFEST_RULES_VERSION,
        "parents": parents,
        "params_hash": params_hash,
        "resolved_config_sha256": resolved_config_sha256,
        "tool": tool,
        "tool_version": tool_version,
        "engine": engine,
        "engine_versions": dict(engine_versions) if engine_versions is not None else None,
        "contract_version": contract_version,
        "source_digest": source_digest,
        "image_digest": image_digest,
        "tokenizer_line": tokenizer_line,
        "chat_line": chat_line,
        "seed": seed,
    }
    return KEY_PREFIX + hashlib.sha256(canonical_json(payload)).hexdigest()


# ── resolved_config.yaml · run_context.json (§6.6, D2-0059①) ─────────────

RESOLVED_HEADER_TITLE = "# pmodel resolved_config"
#: 머리 첫 줄 — 산출물을 만든 규칙 판을 담는다(판 3 은 실행 문맥 줄이 더 붙어 있었다).
_HEADER_FIRST = re.compile(r"^# pmodel resolved_config \(manifest rules (\d+)\)$")
#: 본문 command 문법 — 머리 re-run 줄 한 칸에 들어가므로 공백·줄바꿈이 없어야 한다(argv 를 숨겨 넣지 못하게).
_COMMAND = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_RERUN_PREFIX = "# re-run: pmodel tool "
_RERUN_SUFFIX = f" -c {RESOLVED_CONFIG_NAME}"
_TOOL_PREFIX = "# tool: "
#: 본문 최상위 키(닫힌 목록, §6.6). 그 밖의 키는 거부한다.
RESOLVED_REQUIRED_KEYS = (
    "tool", "tool_version", "role", "command", "contract_version", "params", "params_hash_excludes",
    "parents_in_run",
)
RESOLVED_OPTIONAL_KEYS = ("source_review", "source_inventory")
SOURCE_REVIEW_KEYS = ("source", "pending_human_decision", "basis")
#: 원천 목록(판 7, R8) — 원천을 읽는 도구가 센다. spine 은 꼴만 본다. 원천 바이트 해시는 넣지 않는다(키 계산이 원천 전량 읽기가 됨).
SOURCE_INVENTORY_KEYS = ("digest", "files", "bytes", "sidecars")
#: run_context.json 의 origin 값(설정 층, §6.6 ⑧).
ORIGIN_LAYERS = ("tool_default", "config", "config_local", "recipe", "dotlist", "art", "params_file")
PATH_KEYS = ("corpus_dir", "output_dir", "work_dir")
#: paths.<루트>.origin 의 머리(닫힌 네 값, §6.6). 뒤는 비거나 공백·`(` 로 시작하는 사람용 설명.
PATH_ORIGIN_HEADS = ("인자", "env", "pmodel.toml", "기본값")
_SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD")


def mask_secret_arg(arg: str) -> str:
    """`이름=값` 에서 이름에 KEY/TOKEN/SECRET/PASSWORD 가 들면 값을 가린다(§6.6)."""
    name, sep, _ = arg.partition("=")
    if sep and any(w in name.upper() for w in _SECRET_WORDS):
        return f"{name}=***"
    return arg


def _has_dotted(node: Any, dotted: str) -> bool:
    for part in dotted.split("."):
        if not isinstance(node, Mapping) or part not in node:
            return False
        node = node[part]
    return True


def check_resolved_body(body: Any) -> list[str]:
    """resolved_config 본문 규약(§6.6) 위반 목록. 빈 목록이면 통과."""
    if not isinstance(body, Mapping):
        return ["본문이 JSON 객체가 아니다"]
    probs = []
    missing = [k for k in RESOLVED_REQUIRED_KEYS if k not in body]
    unknown = sorted(set(body) - set(RESOLVED_REQUIRED_KEYS) - set(RESOLVED_OPTIONAL_KEYS))
    if missing:
        probs.append(f"본문 최상위 키가 없다: {', '.join(missing)}")
    if unknown:
        probs.append(f"본문 최상위에 닫힌 목록 밖 키: {', '.join(unknown)} (실행 문맥은 logs/run_context.json 에)")
    for k in ("tool", "tool_version", "role", "command"):
        if k in body and (not isinstance(body[k], str) or not body[k]):
            probs.append(f"본문 {k}: 비어 있지 않은 문자열이어야 한다")
    if isinstance(body.get("tool"), str) and body["tool"] and not _NAME.match(body["tool"]):
        probs.append(f"본문 tool: 도구 이름 규칙([a-z0-9][a-z0-9-]*)에 맞지 않는다: {body['tool']!r}")
    if isinstance(body.get("command"), str) and body["command"] and not _COMMAND.match(body["command"]):
        probs.append(f"본문 command: 명령 이름 규칙([a-z0-9][a-z0-9_-]*)에 맞지 않는다 — 인자를 섞지 않는다: "
                     f"{body['command']!r}")
    cv = body.get("contract_version")
    if "contract_version" in body and (not isinstance(cv, int) or isinstance(cv, bool) or cv < 1):
        probs.append("본문 contract_version: 1 이상 정수여야 한다")
    if "params" in body and not isinstance(body["params"], Mapping):
        probs.append("본문 params: 객체여야 한다")
    ex = body.get("params_hash_excludes")
    if "params_hash_excludes" in body:
        if not isinstance(ex, list) or not all(isinstance(x, str) and x for x in ex):
            probs.append("본문 params_hash_excludes: 문자열 목록이어야 한다")
        else:
            left = [x for x in ex if _has_dotted(body.get("params"), x)]
            if left:
                probs.append(f"cache_ignore 키가 본문 params 에 남아 있다(빼고 run_context 의 params_ignored 에): "
                             f"{', '.join(left)}")
    if "parents_in_run" in body:
        pir = body["parents_in_run"]
        if not isinstance(pir, Mapping):
            probs.append("본문 parents_in_run: 객체(같은 실행의 parent 역할 → content_id, 없으면 {})여야 한다")
        else:
            for r, c in pir.items():
                if not isinstance(r, str) or not r:
                    probs.append(f"본문 parents_in_run: 역할이 비어 있지 않은 문자열이어야 한다 (값 {r!r})")
                elif r == body.get("role"):
                    probs.append(f"본문 parents_in_run: 자기 역할 {r!r} 을 parent 로 적었다")
                if not is_content_id(c):
                    probs.append(f"본문 parents_in_run.{r}: merkle:sha256:<64 hex> 가 아니다 (값 {c!r})")
    if "source_review" in body:
        sr = body["source_review"]
        if not isinstance(sr, Mapping) or set(sr) != set(SOURCE_REVIEW_KEYS):
            probs.append(f"본문 source_review: 키는 {'·'.join(SOURCE_REVIEW_KEYS)} 셋이어야 한다 (값 {sr!r})")
    if "source_inventory" in body:
        probs.extend(_source_inventory_problems(body["source_inventory"]))
    return probs


def _nonneg_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _source_inventory_problems(inv: Any) -> list[str]:
    at = "본문 source_inventory"
    if not isinstance(inv, Mapping) or set(inv) != set(SOURCE_INVENTORY_KEYS):
        return [f"{at}: 키는 {'·'.join(SOURCE_INVENTORY_KEYS)} 넷이어야 한다 (값 {inv!r})"]
    probs = []
    if not is_key(inv["digest"]):
        probs.append(f"{at}.digest: sha256:<64 hex> 가 아니다 (값 {inv['digest']!r})")
    for k in ("files", "bytes"):
        if not _nonneg_int(inv[k]):
            probs.append(f"{at}.{k}: 0 이상 정수여야 한다 (값 {inv[k]!r})")
    sc = inv["sidecars"]
    if not isinstance(sc, list):
        return [*probs, f"{at}.sidecars: 목록이어야 한다 (값 {sc!r})"]
    seen: set[str] = set()
    for i, s in enumerate(sc):
        if not (isinstance(s, Mapping) and set(s) == {"path", "sha256"} and isinstance(s["path"], str) and s["path"]
                and isinstance(s["sha256"], str) and _HEX64.match(s["sha256"])):
            probs.append(f"{at}.sidecars[{i}]: {{path(비지 않은 문자열), sha256(64 hex)}} 꼴이 아니다 (값 {s!r})")
        elif s["path"] in seen:
            probs.append(f"{at}.sidecars[{i}]: 같은 path 가 두 번 — {s['path']!r}")
        else:
            seen.add(s["path"])
    return probs


def render_resolved_config(*, body: Mapping[str, Any]) -> str:
    """resolved_config.yaml 의 전체 텍스트 — 고정 머리 세 줄 + 키 정렬 JSON 본문(YAML 1.2 의 부분집합).

    머리 세 줄은 규칙 판·본문(tool, command, tool_version)의 함수라 같은 내용이면 같은 바이트다. 재실행 줄은
    개발용 `pmodel tool <tool> <command> -c resolved_config.yaml`(§5.3) — 레시피 단계 이름은 받지 않는다.
    argv·dotlist·레시피 경로/sha256·pmodel-core 판·호스트·시각은 쓰지 않는다(→ write_run_context).
    """
    probs = check_resolved_body(body)
    if probs:
        raise ManifestError("resolved_config 본문 규약(§6.6) 위반:\n  " + "\n  ".join(probs))
    head = (
        f"{RESOLVED_HEADER_TITLE} (manifest rules {MANIFEST_RULES_VERSION})\n"
        f"{_RERUN_PREFIX}{body['tool']} {body['command']}{_RERUN_SUFFIX}\n"
        f"{_TOOL_PREFIX}{json.dumps([body['tool'], body['tool_version']], ensure_ascii=False)}\n"
    )
    return head + json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


def resolved_config_sha256(*, body: Mapping[str, Any]) -> str:
    """derivation_key 의 resolved_config_sha256 — 쓸 파일 바이트의 sha256(`sha256:<hex>`). 실행 전에 계산된다."""
    return KEY_PREFIX + hashlib.sha256(render_resolved_config(body=body).encode("utf-8")).hexdigest()


def write_resolved_config(artifact_dir: Path, *, body: Mapping[str, Any]) -> Path:
    """resolved_config.yaml 을 **한 번만** 쓴다(write-once, 재개 때 보존)."""
    p = Path(artifact_dir) / RESOLVED_CONFIG_NAME
    text = render_resolved_config(body=body)
    try:
        with open(p, "x", encoding="utf-8") as f:  # 있으면 FileExistsError — 덮어쓰지 않는다
            f.write(text)
    except FileExistsError as e:
        raise ManifestError(f"resolved_config.yaml 은 한 번만 쓴다(이미 있음): {p}") from e
    return p


def resolved_rules_version(text: str) -> int | None:
    """resolved_config 첫 줄의 규칙 판. 머리가 없으면 None(규칙 판 3 이전에 만든 것)."""
    m = _HEADER_FIRST.match(text.split("\n", 1)[0])
    return int(m.group(1)) if m else None


def read_resolved_config(path: Path) -> dict[str, Any]:
    """resolved_config.yaml 을 읽어 `{rules_version, tool, command, body}` 로. 옛 판·모양 위반이면 멈춘다.

    머리 re-run 줄은 본문 tool·command 로 다시 렌더한 것과 같아야 한다 — argv·dotlist 를 덧붙인 줄은 거부.
    """
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise ManifestError(f"resolved_config 를 읽지 못했다: {path} — {e}") from e
    rv = resolved_rules_version(text)
    if rv != MANIFEST_RULES_VERSION:
        # 조사: 받침 있는 읽기(이전·0 영·3 삼·6 육)는 「으로」, 나머지(4 사·ㄹ 받침 1·7·8 포함)는 「로」.
        which, ro = ("3 이전", "으로") if rv is None else (str(rv), "으로" if str(rv)[-1] in "036" else "로")
        raise ManifestError(
            f"규칙 판 {which} {ro} 만든 resolved_config 다(현재 판 "
            f"{MANIFEST_RULES_VERSION}) — 현재 규칙으로 판정하지 않는다. 다시 만들거나 은퇴시킨다: {path}"
        )
    rows = text.split("\n", 3)
    if len(rows) < 4 or not rows[1].startswith(_RERUN_PREFIX) or not rows[2].startswith(_TOOL_PREFIX):
        raise ManifestError(f"resolved_config 머리 2·3 줄이 규약(re-run·tool)에 맞지 않는다: {path}")
    try:
        tool = json.loads(rows[2][len(_TOOL_PREFIX):])
        body = json.loads(rows[3])
    except ValueError as e:
        raise ManifestError(f"resolved_config 머리 tool 줄 또는 본문이 JSON 이 아니다: {path} — {e}") from e
    probs = check_resolved_body(body)
    if probs:
        raise ManifestError(f"resolved_config 본문 규약(§6.6) 위반: {path}\n  " + "\n  ".join(probs))
    if tool != [body["tool"], body["tool_version"]]:
        raise ManifestError(f"resolved_config 머리 tool 줄 {tool!r} ≠ 본문 {[body['tool'], body['tool_version']]!r}")
    want_rerun = f"{_RERUN_PREFIX}{body['tool']} {body['command']}{_RERUN_SUFFIX}"
    if rows[1] != want_rerun:
        raise ManifestError(f"resolved_config 머리 re-run 줄이 본문 값과 다르다(argv·dotlist 는 logs/run_context.json 에): "
                            f"{rows[1]!r} ≠ {want_rerun!r}: {path}")
    if render_resolved_config(body=body) != text:
        raise ManifestError(f"resolved_config 가 규약 렌더(머리 세 줄 + 키 정렬 JSON)와 바이트가 다르다: {path}")
    return {"rules_version": rv, "tool": tool, "command": body["command"], "body": body}


def check_path_origin(origin: Any) -> None:
    """paths.<루트>.origin 꼴(§6.6): 닫힌 네 값(인자·env·pmodel.toml·기본값) 중 하나로 시작하고, 뒤는 비거나
    공백 또는 `(` 로 시작하는 한 줄 설명. 어기면 멈춘다(빈 문자열·임의 표기가 조용히 남지 않게)."""
    if isinstance(origin, str) and "\n" not in origin:
        for head in PATH_ORIGIN_HEADS:
            rest = origin[len(head):] if origin.startswith(head) else None
            if rest is not None and (rest == "" or rest[0] in " ("):
                return
    raise ManifestError(
        f"paths origin 이 규칙에 맞지 않는다: {origin!r} — {'·'.join(PATH_ORIGIN_HEADS)} 중 하나로 시작하고 "
        f"뒤는 비거나 공백·'(' 로 시작해야 한다")


def write_run_context(
    artifact_dir: Path,
    *,
    argv: Iterable[str],
    recipe: Mapping[str, Any] | None,
    origin: Mapping[str, str],
    paths: Mapping[str, Mapping[str, Any]],
    re_run: str,
    dotlist: Iterable[str] | None = None,
    pmodel_core: str | None = None,
    params_ignored: Mapping[str, Any] | None = None,
    started: str | None = None,
    finished: str | None = None,
) -> Path:
    """`logs/run_context.json` — 실행 문맥(§6.6, D2-0059①). content_id·derivation_key 밖. write-once.

    필수(기본값 없음): argv(비밀 가림)·recipe `{path, sha256}`|None·origin(점 경로 → 층)·paths
    (`corpus_dir/output_dir/work_dir` → `{path(절대경로), origin}`, origin 꼴은 `check_path_origin`)·re_run.
    host 는 자동. 선택은 None 이면 적지 않는다.
    """
    if recipe is not None and (
        not isinstance(recipe, Mapping) or set(recipe) != {"path", "sha256"}
        or not isinstance(recipe["path"], str) or not _HEX64.match(str(recipe["sha256"]))
    ):
        raise ManifestError(f"recipe 는 null 이거나 {{path, sha256(64 hex)}}: {recipe!r}")
    if not isinstance(origin, Mapping) or any(v not in ORIGIN_LAYERS for v in origin.values()):
        raise ManifestError(f"origin 값은 {'/'.join(ORIGIN_LAYERS)} 중 하나: {origin!r}")
    if not isinstance(paths, Mapping) or set(paths) - set(PATH_KEYS) or not all(
            isinstance(v, Mapping) and set(v) == {"path", "origin"} for v in paths.values()):
        raise ManifestError(f"paths 는 {'/'.join(PATH_KEYS)} → {{path, origin}}: {paths!r}")
    for key, v in paths.items():
        check_path_origin(v["origin"])
        if not isinstance(v["path"], str) or not os.path.isabs(v["path"]):
            raise ManifestError(f"paths.{key}.path 는 절대경로 문자열이어야 한다: {v['path']!r}")
    if not isinstance(re_run, str) or not re_run:
        raise ManifestError("re_run 이 비었다")
    doc: dict[str, Any] = {
        "argv": [mask_secret_arg(a) for a in argv],
        "recipe": dict(recipe) if recipe is not None else None,
        "origin": dict(origin),
        "paths": {k: dict(v) for k, v in paths.items()},
        "re_run": re_run,
        "host": socket.gethostname(),
    }
    optional = {
        "dotlist": [mask_secret_arg(a) for a in dotlist] if dotlist is not None else None,
        "pmodel_core": pmodel_core,
        "params_ignored": dict(params_ignored) if params_ignored is not None else None,
        "started": started,
        "finished": finished,
    }
    doc.update({k: v for k, v in optional.items() if v is not None})
    logs = Path(artifact_dir) / LOGS_DIR
    logs.mkdir(exist_ok=True)
    p = logs / RUN_CONTEXT_NAME
    try:
        with open(p, "x", encoding="utf-8") as f:
            f.write(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n")
    except FileExistsError as e:
        raise ManifestError(f"run_context.json 은 한 번만 쓴다(이미 있음): {p}") from e
    return p


def artifact_rules_version(artifact_dir: Path) -> int | None:
    """산출물을 만든 manifest 규칙 판(resolved_config 머리 첫 줄). 파일이나 머리가 없으면 None."""
    p = Path(artifact_dir) / RESOLVED_CONFIG_NAME
    if not p.is_file():
        return None
    return resolved_rules_version(p.read_text(encoding="utf-8"))


# ── 검사 ──────────────────────────────────────────────────────────────────


def is_content_id(v: Any) -> bool:
    return (
        isinstance(v, str)
        and v.startswith(CONTENT_ID_PREFIX)
        and bool(_HEX64.match(v[len(CONTENT_ID_PREFIX):]))
    )


def is_key(v: Any) -> bool:
    return isinstance(v, str) and v.startswith(KEY_PREFIX) and bool(_HEX64.match(v[len(KEY_PREFIX):]))


def check_tool_name(tool: str) -> None:
    """도구 이름: `[a-z0-9][a-z0-9-]*` (갈래 없음)."""
    if not isinstance(tool, str) or not _NAME.match(tool):
        raise ManifestError(f"도구 이름이 규칙([a-z0-9][a-z0-9-]*)에 맞지 않는다: {tool!r}")


def check_name(name: str) -> None:
    """산출물 이름: `<name>` 또는 갈래 `<name>.<variant>`(점 하나), 둘 다 `[a-z0-9][a-z0-9-]*`(§6.6).

    슬래시·밑줄·대문자·점 둘 이상은 거부한다 — 이름에서 갈래를 거꾸로 풀 수 있어야 한다.
    """
    if not isinstance(name, str) or not name:
        raise ManifestError("산출물 이름이 비었다")
    parts = name.split(".")
    if len(parts) > 2 or not all(_NAME.match(p) for p in parts):
        raise ManifestError(
            f"산출물 이름이 규칙(<name> 또는 <name>.<variant>, 각각 [a-z0-9][a-z0-9-]*)에 맞지 않는다: {name!r}"
        )


def validate_manifest(m: Mapping[str, Any], artifact_dir: Path | None = None) -> list[str]:
    """§6.3 규약 위반 목록. 빈 목록이면 통과. artifact_dir 를 주면 참조 파일 존재도 본다."""
    problems: list[str] = []
    if not isinstance(m, Mapping):
        return ["manifest 가 JSON 객체가 아니다"]
    missing = [k for k in MANIFEST_FIELDS if k not in m]
    unknown = sorted(set(m) - set(MANIFEST_FIELDS))
    if missing:
        problems.append(f"필드가 없다: {', '.join(missing)}")
    if unknown:
        problems.append(f"모르는 필드: {', '.join(unknown)} (도구 고유 값은 measures.json 에)")

    def bad(field: str, why: str) -> None:
        problems.append(f"{field}: {why} (값 {m.get(field)!r})")

    if "content_id" in m and not is_content_id(m["content_id"]):
        bad("content_id", "merkle:sha256:<64 hex> 가 아니다")
    for k in ("derivation_key", "params_hash"):
        if k in m and not is_key(m[k]):
            bad(k, "sha256:<64 hex> 가 아니다")
    if m.get("resumed_from") is not None and not is_key(m["resumed_from"]):
        bad("resumed_from", "null 이거나 sha256:<64 hex> 여야 한다")
    files = m.get("files")
    if "files" in m:
        if not isinstance(files, list):
            bad("files", "목록이 아니다")
        else:
            for i, e in enumerate(files):
                ok = (
                    isinstance(e, Mapping)
                    and set(e) == {"path", "size", "sha256"}
                    and isinstance(e["path"], str)
                    and isinstance(e["size"], int)
                    and isinstance(e["sha256"], str)
                    and bool(_HEX64.match(e["sha256"]))
                )
                if not ok:
                    problems.append(f"files[{i}]: {{path, size, sha256}} 모양이 아니다: {e!r}")
            if is_content_id(m.get("content_id")) and all(isinstance(e, Mapping) for e in files):
                try:
                    if content_id_from_entries(files) != m["content_id"]:
                        problems.append("content_id 가 files[] 에서 다시 계산한 값과 다르다")
                except (KeyError, ValueError, TypeError):
                    pass
    cv = m.get("contract_version")
    if "contract_version" in m and (not isinstance(cv, int) or isinstance(cv, bool) or cv < 1):
        bad("contract_version", "1 이상 정수여야 한다")
    if "name" in m:
        try:
            check_name(m["name"])
        except ManifestError as e:
            problems.append(f"name: {e}")
    v = m.get("version")
    if "version" in m and (not isinstance(v, int) or isinstance(v, bool) or v < 1):
        bad("version", "1 이상 정수여야 한다")
    if "type" in m and (not isinstance(m["type"], str) or not m["type"]):
        bad("type", "비어 있지 않은 문자열이어야 한다")
    if "provenance_class" in m and m["provenance_class"] not in PROVENANCE_CLASSES:
        bad("provenance_class", f"{'/'.join(PROVENANCE_CLASSES)} 중 하나여야 한다")
    if "parents" in m:
        if not isinstance(m["parents"], list):
            bad("parents", "목록이 아니다")
        else:
            try:
                _check_parents(m["parents"])
            except (ManifestError, TypeError, AttributeError) as e:
                problems.append(f"parents: {e}")
    prod = m.get("producer")
    if "producer" in m:
        if not isinstance(prod, Mapping):
            bad("producer", "객체가 아니다")
        else:
            pm = [k for k in PRODUCER_FIELDS if k not in prod]
            pu = sorted(set(prod) - set(PRODUCER_FIELDS))
            if pm:
                problems.append(f"producer: 필드가 없다: {', '.join(pm)}")
            if pu:
                problems.append(f"producer: 모르는 필드: {', '.join(pu)}")
            for k in ("tool", "tool_version"):
                if k in prod and (not isinstance(prod[k], str) or not prod[k]):
                    problems.append(f"producer.{k}: 비어 있지 않은 문자열이어야 한다")
            ev = prod.get("engine_versions")
            if ev is not None and not isinstance(ev, Mapping):
                problems.append("producer.engine_versions: null 이거나 객체여야 한다")
    for k in ("tokenizer_line", "chat_line"):
        if k in m and m[k] is not None and not isinstance(m[k], str):
            bad(k, "null 이거나 문자열이어야 한다")
    rights = m.get("rights")
    if "rights" in m:
        if not isinstance(rights, Mapping):
            bad("rights", "객체가 아니다")
        else:
            for act, lvl in rights.items():
                if act not in RIGHT_ACTIONS:
                    problems.append(f"rights: 모르는 행위 {act!r} (아는 것: {', '.join(RIGHT_ACTIONS)})")
                if lvl not in RIGHT_LEVELS:
                    problems.append(f"rights.{act}: 값은 {'/'.join(RIGHT_LEVELS)} 중 하나 (값 {lvl!r})")
    for k, fname in (("resolved_config", RESOLVED_CONFIG_NAME), ("measures", MEASURES_NAME)):
        if k not in m or m[k] is None:
            continue
        if m[k] != fname:
            bad(k, f"null 이거나 {fname!r} 여야 한다")
        elif artifact_dir is not None and not (Path(artifact_dir) / fname).is_file():
            problems.append(f"{k}: {fname} 를 가리키는데 파일이 없다")
        elif artifact_dir is not None and k == "resolved_config":
            try:
                rc = read_resolved_config(Path(artifact_dir) / fname)
            except ManifestError as e:
                problems.append(f"resolved_config: {e}")
            else:
                body, pair = rc["body"], rc["tool"]
                if isinstance(prod, Mapping) and [prod.get("tool"), prod.get("tool_version")] != pair:
                    problems.append(f"resolved_config: 본문 tool {pair!r} ≠ producer "
                                    f"{[prod.get('tool'), prod.get('tool_version')]!r}")
                if body["contract_version"] != m.get("contract_version"):
                    problems.append("resolved_config: contract_version 이 manifest 와 다르다")
                if is_key(m.get("params_hash")) and params_hash(body["params"]) != m["params_hash"]:
                    problems.append("resolved_config: params_hash 가 본문 params 에서 다시 계산한 값과 다르다")
                problems.extend(f"계보: {p}" for p in lineage_problems(m.get("parents"), body))
    if (
        m.get("resolved_config") == RESOLVED_CONFIG_NAME
        and isinstance(files, list)
        and not any(isinstance(e, Mapping) and e.get("path") == RESOLVED_CONFIG_NAME for e in files)
    ):
        problems.append("resolved_config.yaml 이 content_id(files[]) 에 들어가 있지 않다")
    if "resolved_config" in m and m["resolved_config"] is None and isinstance(m.get("parents"), list) and m["parents"]:
        problems.append("계보: parents 가 있는데 resolved_config 가 null 이다 — parent 가 정체성(content_id)에 들 자리가 "
                        "없다(D2-0070)")
    for k in ("created", "host"):
        if k in m and (not isinstance(m[k], str) or not m[k]):
            bad(k, "비어 있지 않은 문자열이어야 한다")
    return problems


# ── 읽기 ──────────────────────────────────────────────────────────────────


def read_manifest(artifact_dir: Path) -> dict[str, Any] | None:
    """manifest 를 읽는다. 없으면 None — 그 디렉터리는 존재하지 않는 것이다."""
    p = Path(artifact_dir) / MANIFEST_NAME
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ManifestError(f"manifest 를 읽지 못했다: {p} — {e}") from e
    if not isinstance(doc, dict):
        raise ManifestError(f"manifest 가 JSON 객체가 아니다: {p}")
    return doc


def is_complete(artifact_dir: Path) -> bool:
    return (Path(artifact_dir) / MANIFEST_NAME).is_file()


# ── 표본 산출물 (판 7, spine.md §4 R7 — 설계 §2.3 규칙 9) ────────────────────

#: resolved_config 본문 params 의 최상위 키 중 하나라도 null 이 아니면 표본 실행 산출물이다.
SAMPLE_PARAM_KEYS = ("sample", "limit")
#: 공용 오류 — 소비 도구가 같은 이름·분류·끝 코드를 쓴다(도구 tool.toml [errors] 와 같아야 함).
INPUT_IS_SAMPLE = "input_is_sample"
INPUT_IS_SAMPLE_CLASS = "input"
INPUT_IS_SAMPLE_EXIT = 2


def is_sample_artifact(manifest: Mapping[str, Any], artifact_dir: Path) -> bool:
    """표본 실행(`--sample` 등)으로 만든 산출물인가 — 본문 params 의 `sample`·`limit` 이 null 이 아님.

    판정 근거는 manifest 가 가리키는 resolved_config 본문뿐이다(파라미터는 manifest 에 없음). resolved_config 가 null 이면
    파라미터를 기록하지 않은 도구라 표본이 아니다. 가리키는 파일을 읽지 못하거나 규칙 판이 다르면 멈춘다(모름 ≠ 아님).
    """
    if manifest.get("resolved_config") is None:
        return False
    params = read_resolved_config(Path(artifact_dir) / RESOLVED_CONFIG_NAME)["body"]["params"]
    return any(params.get(k) is not None for k in SAMPLE_PARAM_KEYS)


def input_is_sample_message(name: str) -> str:
    """`input_is_sample` 의 회복 문구(생산자 계약 판 7 §12.4 문안)."""
    return (f"입력 `{name}` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. "
            "원천 단계를 `--sample` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. "
            "표본으로 끝까지 시험하려면 이 명령에도 같은 `--sample` 을 붙입니다")


def sample_input_problem(manifest: Mapping[str, Any], artifact_dir: Path, *, consumer_is_sample: bool) -> str | None:
    """소비 도구 precheck 용: 전체 실행이 표본 산출물을 입력으로 받으면 회복 문구, 아니면 None(표본 실행끼리는 허용)."""
    if consumer_is_sample or not is_sample_artifact(manifest, artifact_dir):
        return None
    return input_is_sample_message(str(manifest.get("name") or artifact_dir))


def verify_dir(artifact_dir: Path) -> list[str]:
    """산출물을 다시 해시해 manifest 와 대조한다. 빈 목록이면 일치.

    manifest 가 없으면 「같다」가 아니라 「없다」를 보고한다.
    """
    artifact_dir = Path(artifact_dir)
    m = read_manifest(artifact_dir)
    if m is None:
        return [f"manifest 가 없다(완료되지 않은 디렉터리): {artifact_dir}"]
    problems = validate_manifest(m, artifact_dir)
    actual = file_entries(artifact_dir)
    if content_id_from_entries(actual) != m.get("content_id"):
        problems.append("디스크의 내용이 manifest.content_id 와 다르다")
        recorded = {e.get("path"): e for e in m.get("files") or [] if isinstance(e, Mapping)}
        now = {e["path"]: e for e in actual}
        for path in sorted(set(recorded) | set(now)):
            a, b = recorded.get(path), now.get(path)
            if a is None:
                problems.append(f"  기록에 없는 파일: {path}")
            elif b is None:
                problems.append(f"  사라진 파일: {path}")
            elif a.get("sha256") != b["sha256"] or a.get("size") != b["size"]:
                problems.append(f"  바뀐 파일: {path}")
    return problems


# ── 쓰기 (S4) ─────────────────────────────────────────────────────────────


def _fsync_dir(d: Path) -> None:
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_json_atomic(path: Path, doc: Mapping[str, Any]) -> None:
    tmp = path.with_name(path.name + TMP_SUFFIX)
    data = json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def artifact_dir_for(output_dir: Path, tool: str, name: str, cid: str) -> Path:
    """최종 위치 `<output_dir>/<tool>/<name>/<content_id hex 앞 12자>/`."""
    check_tool_name(tool)
    check_name(name)
    if not is_content_id(cid):
        raise ManifestError(f"content_id 형식이 틀렸다: {cid!r}")
    return Path(output_dir) / tool / name / cid[len(CONTENT_ID_PREFIX):][:ID_DIR_LEN]


def read_versions(name_dir: Path) -> list[dict[str, Any]]:
    """판 번호 장부의 줄들. 깨진 줄은 건너뛰지 않고 멈춘다(번호 재사용의 씨앗이 된다)."""
    p = Path(name_dir) / VERSIONS_LEDGER
    if not p.is_file():
        return []
    rows = []
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise ManifestError(f"판 번호 장부가 깨졌다: {p}:{i} — {e}") from e
        if not (isinstance(row, dict) and isinstance(row.get("version"), int)
                and is_content_id(row.get("content_id"))):
            raise ManifestError(f"판 번호 장부 줄 모양이 틀렸다: {p}:{i}: {line!r}")
        rows.append(row)
    return rows


def _assign_version(name_dir: Path, cid: str) -> tuple[int, bool]:
    """(판 번호, 장부에 새로 적어야 하나). 호출자는 장부 잠금을 잡고 있어야 한다.

    먼저 장부에 없는 남은 산출물(장부 이전 판, 장부 기록 전 중단분)을 장부에 옮겨 적는다 —
    그 판을 나중에 지워도 번호와 내용의 짝이 장부에 남는다(D2-0059⑤ 「번호 보존」).
    같은 content_id 가 장부에 있으면 그 번호를 그대로 쓴다(v<N> → 같은 내용, 불변).
    아니면 장부의 최댓값 + 1 — 지워진 판의 번호는 다시 나오지 않는다.
    """
    rows = read_versions(name_dir)
    by_cid = {r["content_id"]: r["version"] for r in rows}
    by_ver = {r["version"]: r["content_id"] for r in rows}
    if name_dir.is_dir():
        found = []
        for child in sorted(name_dir.iterdir()):
            if not child.is_dir() or child.name.startswith(TMP_DIR_PREFIX):
                continue
            try:
                m = read_manifest(child)
            except ManifestError:
                continue
            if m is None or not isinstance(m.get("version"), int) or not is_content_id(m.get("content_id")):
                continue
            found.append((m["version"], m["content_id"], child))
        for ver, mcid, child in sorted(found, key=lambda x: x[0]):
            if mcid in by_cid:
                continue
            if ver in by_ver:
                raise ManifestError(
                    f"판 번호 {ver} 가 두 내용에 붙어 있다: 장부 {by_ver[ver]} / 산출물 {child} ({mcid})\n"
                    "고치지 않는다 — 사람이 확인한다."
                )
            _append_version(name_dir, ver, mcid)
            by_cid[mcid], by_ver[ver] = ver, mcid
    if cid in by_cid:
        return by_cid[cid], False
    return max(by_ver, default=0) + 1, True


def _append_version(name_dir: Path, version: int, cid: str) -> None:
    line = json.dumps({"version": version, "content_id": cid}, sort_keys=True) + "\n"
    with open(Path(name_dir) / VERSIONS_LEDGER, "a", encoding="utf-8") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())


class ArtifactWriter:
    """S4 쓰기 규약. `path` 에 내용을 쓰고 `commit(fields)` 로 확정한다.

    실패하면 `_tmp-<uuid>/` 가 남는다(manifest 가 없으니 읽는 쪽에는 없는 것이고, 로그를
    사람이 볼 수 있다). 자동으로 지우지 않는다.
    """

    def __init__(self, output_dir: Path, *, tool: str, name: str) -> None:
        check_tool_name(tool)
        check_name(name)
        self.output_dir = Path(output_dir)
        self.tool = tool
        self.name = name
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.output_dir / f"{TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        self.path.mkdir()
        self.committed: Path | None = None

    def commit(self, fields: Mapping[str, Any]) -> Path:
        if self.committed is not None:
            raise ManifestError("이미 commit 했다")
        given = set(fields)
        clash = sorted(given & COMPUTED_FIELDS)
        if clash:
            raise ManifestError(f"commit 이 계산하는 필드를 넘겼다: {', '.join(clash)}")
        if (self.path / MANIFEST_NAME).exists():
            raise ManifestError("manifest.json 은 commit 만 쓴다 — 내용 쓰기 중에 만들지 마라")
        entries = file_entries(self.path, fsync=True)
        cid = content_id_from_entries(entries)
        final = artifact_dir_for(self.output_dir, self.tool, self.name, cid)

        existing = read_manifest(final) if final.exists() else None
        if existing is not None:
            return self._settle_existing(final, existing, cid)
        if final.exists():
            raise ManifestError(
                f"manifest 없는 디렉터리가 최종 자리를 막고 있다: {final}\n"
                "지우지 않는다 — 사람이 확인한 뒤 치운다."
            )
        doc = dict(fields)
        doc.update(
            content_id=cid,
            files=entries,
            version=1,  # 자리표시 — 검사를 장부 잠금 전에 끝내려고. 실제 번호는 아래에서
            created=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            host=socket.gethostname(),
        )
        if doc.get("name") != self.name:
            raise ManifestError(f"fields.name({doc.get('name')!r}) ≠ 쓰기 이름({self.name!r})")
        prod = doc.get("producer")
        if isinstance(prod, Mapping) and prod.get("tool") != self.tool:
            raise ManifestError(f"producer.tool({prod.get('tool')!r}) ≠ 쓰기 도구({self.tool!r})")
        problems = validate_manifest(doc, self.path)
        if problems:
            raise ManifestError(
                "manifest 규약 위반 — 산출물을 남기지 않는다:\n  " + "\n  ".join(problems)
            )
        name_dir = final.parent
        name_dir.mkdir(parents=True, exist_ok=True)
        with open(name_dir / VERSIONS_LEDGER, "a", encoding="utf-8") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)  # 번호 매기기 ~ rename 을 한 사람씩
            existing = read_manifest(final) if final.exists() else None
            if existing is not None:  # 잠금을 기다리는 사이 같은 내용이 들어왔다
                return self._settle_existing(final, existing, cid)
            version, new_entry = _assign_version(name_dir, cid)
            doc["version"] = version
            if new_entry:
                _append_version(name_dir, version, cid)  # 번호를 먼저 태운다(실패해도 재사용 안 함)
            _write_json_atomic(self.path / MANIFEST_NAME, doc)  # ★ 마지막 쓰기
            _fsync_dir(self.path)
            try:
                os.rename(self.path, final)
            except OSError:
                existing = read_manifest(final) if final.exists() else None
                if existing is None:
                    raise
                return self._settle_existing(final, existing, cid)
            _fsync_dir(name_dir)
        self.committed = final
        return final

    def _settle_existing(self, final: Path, existing: Mapping[str, Any], cid: str) -> Path:
        if existing.get("content_id") != cid:
            raise ManifestError(
                f"최종 자리에 다른 content_id 가 있다(앞 {ID_DIR_LEN}자 충돌): {final}\n"
                f"  있는 것 {existing.get('content_id')}\n  새 것   {cid}"
            )
        shutil.rmtree(self.path)  # 같은 내용이 이미 있다 — 멱등
        self.committed = final
        return final

    def abort(self) -> None:
        """쓰던 것을 버린다(명시적으로 부를 때만)."""
        if self.committed is None and self.path.exists():
            shutil.rmtree(self.path)
