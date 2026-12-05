# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(GA·RC·SV — 호출 자리와 같은 이름)
"""끝점 인증 감싸개 `qv-vx-1`(respgen.md §35.34 ③ · generation-common.md §G5.5) — `served.py`(eval 과 같은 바이트의 사본)를 바꾸지 않고 그 앞에 둔다.

모든 끝점 호출 자리(qvcalls · qvrun · qarun · selfrun · selfchecks)가 `served.endpoint_from_env`·`served.Client`·`served.precheck` 대신 이것을 부른다.
- `auth` 가 없거나 `bearer_env` 면 `served` 그대로(바이트·동작 불변).
- `gcp_service_account` 면 **명령이 qverify·qanswer 일 때만** 받음(다른 명령 — selfrw 끝점 교사 — 은 endpoint_not_declared). url 의 자리표 `{project_id}` 를
  자격 증명 파일의 project_id 로 채우고 허용 목록으로 다시 검사 · 요청마다 `gcp_auth` 토큰 · 401 한 번은 갱신 뒤 같은 요청 한 번 · 403 = 바로 실패 ·
  재지정을 따르지 않음 · 실패 메시지 = 상태 코드 + 닫힌 사유만(응답 글을 넣지 않음) · `/models`·`/version` 을 부르지 않음(선언값).
- 시도별 전송 수(429 · 5xx · 연결 실패 · 그 밖 4xx · 재요청 소진)는 실행 기록 비용 줄(`respgen.attempt_cost.transport`)에 — gcp run 에서만.
- 끝점 표지 `endpoint_fp` 와 부분 산출 폴더의 `endpoint.json`(§G5.5 ⑦ 재개 — 표지가 다르거나 없으면 이어 받지 않음).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import gcp_auth as GA
from . import runcost as RC
from . import served as SV

RULE = "qv-vx-1"
GCP = "gcp_service_account"
BEARER = "bearer_env"
#: gcp 끝점을 받는 명령(spine GCP_AUTH_COMMANDS["respgen"] 와 같음 — 둘째 겹)
GCP_COMMANDS = ("qverify", "qanswer")
#: 자리표 그대로의 url 허용 목록(spine.md §5.24 정규식 그대로)
URL_TEMPLATE = re.compile(
    r"https://(?:[a-z0-9-]+-)?aiplatform\.googleapis\.com/v1/projects/\{project_id\}/locations/[a-z0-9-]+/endpoints/openapi(?:/(?!\.\.?(?:/|$))[A-Za-z0-9._~-]+)*/?"
)
#: 채운 url 의 허용 목록(자리표 자리 = 프로젝트 id 꼴)
URL_FILLED = re.compile(
    r"https://(?:[a-z0-9-]+-)?aiplatform\.googleapis\.com/v1/projects/[a-z][a-z0-9-]{4,28}[a-z0-9]/locations/[a-z0-9-]+/endpoints/openapi(?:/(?!\.\.?(?:/|$))[A-Za-z0-9._~-]+)*/?"
)
ENDPOINT_JSON = "endpoint.json"
FP_RULE = "endpoint-fp-1"
#: 구글 API 오류 꼴 error.status 의 닫힌 목록 — 그 밖은 other
GOOGLE_STATUS = (
    "INVALID_ARGUMENT", "FAILED_PRECONDITION", "OUT_OF_RANGE", "UNAUTHENTICATED", "PERMISSION_DENIED", "NOT_FOUND", "ALREADY_EXISTS",
    "ABORTED", "RESOURCE_EXHAUSTED", "CANCELLED", "DATA_LOSS", "UNKNOWN", "INTERNAL", "UNIMPLEMENTED", "UNAVAILABLE", "DEADLINE_EXCEEDED",
)  # fmt: skip
_GCP_ONLY_ERRORS = ("endpoint_token_failed", "endpoint_credentials_invalid")


def _not_declared(msg: str) -> SV.ServedError:
    return SV.ServedError("endpoint_not_declared", msg, "endpoint.declared")


@dataclass(frozen=True, repr=False)
class GcpEndpoint(SV.Endpoint):
    """gcp 끝점 — url 은 project_id 를 채운 값(준비밀이라 repr 에 넣지 않음). key_env 는 빈 이름(기본 Client 가 잡아도 Bearer 로 아무것도 안 나감)."""

    endpoint_name: str = ""
    credentials_env: str = ""
    serves_repo: str | None = None
    url_template: str = ""
    creds: Any = field(default=None, compare=False)

    def __repr__(self) -> str:
        return f"<gcp 끝점 {self.endpoint_name} model={self.model}>"

    __str__ = __repr__


def _raw(env: Mapping[str, str]) -> dict[str, Any] | None:
    raw = env.get(SV.ENDPOINT_ENV)
    if not raw:
        return None
    try:
        d = json.loads(raw)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def auth_of(env: Mapping[str, str] | None = None) -> str:
    """끝점 표의 인증 꼴(표가 없거나 못 읽으면 bearer_env — 그 뒤 served 가 지금 메시지로 거부)."""
    d = _raw(os.environ if env is None else env)
    return str(d.get("auth") or BEARER) if d is not None else BEARER


def _declared(d: Mapping[str, Any], command: str) -> dict[str, Any]:
    """gcp 표 꼴 검사(명령 · 허용 목록 · list_models) → 읽은 값. 값(주소)은 메시지에 되풀이하지 않음."""
    if command not in GCP_COMMANDS:
        raise _not_declared(f"Vertex 인증 끝점은 검증 호출에만 — 끝점 교사는 bearer_env 끝점(이 명령 {command} 은 gcp_service_account 끝점 표를 받지 않음)")
    try:
        v = {
            "url": str(d["url"]), "model": str(d["model"]), "max_len": int(d["max_len"]),
            "max_concurrency": int(d.get("max_concurrency", 8)), "timeout_s": float(d.get("timeout_s", 300)),
            "credentials_env": str(d["credentials_env"]), "endpoint_name": str(d.get("endpoint_name") or ""),
            "serves_repo": (str(d["serves_repo"]) if d.get("serves_repo") is not None else None),
        }  # fmt: skip
    except (KeyError, ValueError, TypeError) as e:
        raise _not_declared(f"{SV.ENDPOINT_ENV} 를 읽지 못합니다({type(e).__name__}) — gcp 끝점은 url·model·max_len·credentials_env 필요") from None
    if d.get("list_models") not in (None, False):
        raise _not_declared("gcp_service_account 끝점은 list_models = false 만(목록 API 가 없는 관리형 끝점)")
    if v["max_concurrency"] < 1:
        raise _not_declared("끝점 표 max_concurrency 는 1 이상이어야 합니다")
    if not URL_TEMPLATE.fullmatch(v["url"]):
        raise _not_declared("gcp_service_account 끝점의 url 이 허용 꼴이 아닙니다 — https://[<지역>-]aiplatform.googleapis.com/v1/projects/{project_id}/locations/<지역>/endpoints/openapi 만")
    if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", v["credentials_env"]):
        raise _not_declared("gcp_service_account 끝점의 credentials_env 는 환경 변수 이름이어야 합니다")
    return v


def _key_missing(var: str) -> SV.ServedError:
    return SV.ServedError(
        "endpoint_key_missing",
        f"자격 증명 경로 변수 {var} 이 비어 있습니다 — 저장소 밖 인증 파일(pmodel.toml 의 env_file)에 그 변수(서비스 계정 키 파일의 절대 경로)를 적은 뒤 같은 명령. 경로·키는 화면·로그에 쓰지 않습니다",
        "endpoint.key",
    )


def _build(v: Mapping[str, Any], creds: GA.Creds) -> GcpEndpoint:
    url = v["url"].replace("{project_id}", creds.project_id)
    if not URL_FILLED.fullmatch(url):
        raise SV.ServedError("endpoint_credentials_invalid", GA._CRED_MSG.format(why="프로젝트 id 꼴 아님"), "endpoint.credentials")
    return GcpEndpoint(url=url, key_env="", model=v["model"], max_len=v["max_len"], max_concurrency=v["max_concurrency"], timeout_s=v["timeout_s"],
                       endpoint_name=v["endpoint_name"], credentials_env=v["credentials_env"], serves_repo=v["serves_repo"],
                       url_template=v["url"], creds=creds)  # fmt: skip


def endpoint_from_env(command: str, env: Mapping[str, str] | None = None) -> SV.Endpoint:
    """bearer 면 served 그대로 · gcp 면 명령 검사 → 꼴 검사 → 자격 증명 → url 채움 → 허용 목록 재검사."""
    env = os.environ if env is None else env
    d = _raw(env)
    auth = str(d.get("auth") or BEARER) if d is not None else BEARER
    if auth == BEARER:
        return SV.endpoint_from_env(env)
    if auth != GCP:
        raise _not_declared("끝점 표의 auth 가 이 도구가 아는 꼴(bearer_env · gcp_service_account)이 아닙니다")
    assert d is not None
    v = _declared(d, command)
    path = env.get(v["credentials_env"]) or ""
    if not path:
        raise _key_missing(v["credentials_env"])
    return _build(v, GA.load(path))


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def lock_version(root: Path | None = None) -> str | None:
    """containers/infer-vllm/uv.lock 의 google-auth 판(잠금에 없거나 파일이 없으면 None)."""
    from . import inputs as IN  # noqa: PLC0415

    p = (IN.ROOT if root is None else root) / IN.LOCK
    if not p.is_file():
        return None
    d = tomllib.loads(p.read_text(encoding="utf-8"))
    return next((x.get("version") for x in d.get("package", []) if x.get("name") == GA.AUTH_LIB), None)


def precheck(command: str, env: Mapping[str, str] | None = None, *, client_factory: Callable[[SV.Endpoint], Any] | None = None,
             lock_root: Path | None = None) -> list[tuple[str, str, str]]:  # fmt: skip
    """bearer = served.precheck 그대로. gcp = endpoint.declared · endpoint.key · endpoint.credentials · endpoint.auth_lib · endpoint.token ·
    endpoint.models(선언값 — 늘 맞음). 앞 항목이 실패하면 뒤는 보지 않음(토큰을 발급하지 않음)."""
    env = os.environ if env is None else env
    d = _raw(env)
    auth = str(d.get("auth") or BEARER) if d is not None else BEARER
    if auth == BEARER:
        return SV.precheck(env, client_factory=client_factory)
    if auth != GCP:
        e = _not_declared("끝점 표의 auth 가 이 도구가 아는 꼴(bearer_env · gcp_service_account)이 아닙니다")
        return [(e.item, e.error, e.message)]
    assert d is not None
    try:
        v = _declared(d, command)
    except SV.ServedError as e:
        return [(e.item, e.error, e.message)]
    px = sorted(k for k in SV.PROXY_VARS if env.get(k))
    if px:
        return [("endpoint.declared", "endpoint_unavailable",
                 f"프록시 환경 변수 {px} 가 있습니다 — 끝점에는 프록시 없이 바로 닿아야 합니다(이 도구는 프록시를 따르지 않음). 그 변수를 지운 뒤 같은 명령")]  # fmt: skip
    path = env.get(v["credentials_env"]) or ""
    if not path:
        e = _key_missing(v["credentials_env"])
        return [(e.item, e.error, e.message)]
    try:
        ep = _build(v, GA.load(path))
    except SV.ServedError as e:
        return [(e.item, e.error, e.message)]
    have, want = GA.auth_lib_version(), lock_version(lock_root)
    if have is None or want is None or have != want:
        return [("endpoint.auth_lib", "engine_version_mismatch",
                 f"{GA.AUTH_LIB} 설치 판 {have} ≠ 이미지 잠금(containers/infer-vllm/uv.lock) 판 {want} — 잠금대로 환경을 다시 맞춘 뒤 같은 명령")]  # fmt: skip
    try:
        GA.source(ep.creds).token()  # 시작 전 발급 한 번 — 같은 프로세스의 본 실행이 그대로 씀
    except SV.ServedError as e:
        return [("endpoint.token", e.error, e.message)]
    return []


# ───────────────────────────── 전송 ─────────────────────────────


class _Tally:
    """시도별 전송 수(실행 기록 비용 줄 transport — gcp run 에서만)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.n = {"n_429": 0, "n_5xx": 0, "n_4xx": 0, "n_connect": 0, "n_exhausted": 0, "n_auth_refresh": 0}

    def add(self, k: str) -> None:
        with self.lock:
            self.n[k] += 1


_TALLY: _Tally | None = None
_TALLY_LOCK = threading.Lock()


def _tally() -> _Tally:
    """이 프로세스(= 한 시도)의 전송 수 하나 — 형식 점검·본 실행 Client 가 함께 셈 · 비용 줄 칸 transport 에 같은 dict 를 둠."""
    global _TALLY
    with _TALLY_LOCK:
        if _TALLY is None:
            _TALLY = _Tally()
        if RC.ATTEMPT.transport is not _TALLY.n:
            RC.ATTEMPT.transport = _TALLY.n
        return _TALLY


def _closed_status(body: bytes) -> str:
    """구글 API 오류 꼴 → error.status 가 닫힌 목록이면 그 값, 아니면 other(응답 글은 버림)."""
    try:
        d = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return "other"
    if isinstance(d, list) and d:
        d = d[0]
    e = d.get("error") if isinstance(d, dict) else None
    s = e.get("status") if isinstance(e, dict) else None
    return s if isinstance(s, str) and s in GOOGLE_STATUS else "other"


def _auth_failed(st: int, reason: str) -> SV.ServedError:
    return SV.ServedError(
        "endpoint_auth_failed",
        f"끝점이 인증을 거부했습니다(HTTP {st}, {reason}) — 서비스 계정에 Vertex AI 사용 권한(roles/aiplatform.user)과 그 모델의 사용 동의가 있는지 확인한 뒤 같은 명령",
        "endpoint.transport",
    )


class GcpClient(SV.Client):
    """gcp 끝점 하나 — served.Client 의 재요청·연속 실패 규칙을 따르되 인증 머리·재지정 거부·닫힌 실패 메시지·전송 수."""

    def __post_init__(self) -> None:
        assert isinstance(self.ep, GcpEndpoint)
        self._opener = GA.opener()
        self.src = GA.source(self.ep.creds)
        self.tally = _tally()

    def __repr__(self) -> str:
        return f"<gcp 끝점 전송 {self.ep.endpoint_name}>"  # type: ignore[attr-defined]

    def _open(self, method: str, path: str, data: bytes | None, tok: str) -> tuple[int, bytes]:
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {tok}"}
        req = urllib.request.Request(self._url(path), data=data, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=self.ep.timeout_s) as r:
                return int(r.status), r.read()
        except urllib.error.HTTPError as e:
            try:
                body = e.read() or b""
            except OSError:
                body = b""
            return int(e.code), body

    def _send(self, method: str, path: str, body: Mapping[str, Any] | None) -> tuple[int, bytes]:
        """200 → (200, 응답 바이트) · 그 밖 → (상태, 닫힌 사유 바이트) — 응답 글은 이 함수 밖으로 나가지 않음.
        401 한 번 = 토큰 버리고 새로 발급해 같은 요청 한 번 다시(재요청 횟수 밖) · 또 401·403 → endpoint_auth_failed · 3xx → endpoint_unavailable."""
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        tok = self.src.token()
        st, raw = self._open(method, path, data, tok)
        if st == 401:
            self.tally.add("n_auth_refresh")
            self.src.invalidate(tok)
            st, raw = self._open(method, path, data, self.src.token())
            if st == 401:
                raise _auth_failed(401, _closed_status(raw))
        if st == 403:
            raise _auth_failed(403, _closed_status(raw))
        if 300 <= st < 400:
            raise SV.ServedError("endpoint_unavailable", f"끝점이 재지정(HTTP {st})을 돌려줬습니다 — 따르지 않음. pmodel.toml 끝점 표의 url 을 확인한 뒤 같은 명령",
                                 "endpoint.transport")  # fmt: skip
        if st == 200:
            return st, raw
        return st, _closed_status(raw).encode("ascii")

    def models(self) -> dict[str, Any]:
        """목록 API 를 부르지 않음 — 끝점 표의 선언값(§G5.5 ①)."""
        return {"data": [{"id": self.ep.model, "max_model_len": self.ep.max_len}]}

    def server_version(self) -> str | None:
        return None

    def chat(self, body: Mapping[str, Any]) -> SV.ChatResult:
        """served.Client.chat 과 같은 재요청 규칙(≤ MAX_RESEND · 대기 2^k · 연속 실패 FAIL_STREAK) — 메시지는 상태 코드 + 닫힌 사유만.
        400 은 문맥 초과로 가르지 않고(응답 글을 읽지 않음) 요청 거부(endpoint_unavailable → 부르는 쪽 결측 connect)로 셈."""
        last = ""
        for k in range(SV.MAX_RESEND + 1):
            t0 = time.monotonic()
            try:
                st, data = self._send("POST", "chat/completions", body)
            except (OSError, ValueError) as e:  # 연결 거부·시간 초과
                st, data, last = 0, b"", type(e).__name__
                self.tally.add("n_connect")
            lat = round((time.monotonic() - t0) * 1000, 1)
            if st == 200:
                with self._lock:
                    self._streak = 0
                try:
                    return SV.ChatResult(dict(json.loads(data.decode("utf-8"))), k + 1, lat)
                except (ValueError, TypeError, UnicodeDecodeError):
                    raise SV.ServedError("endpoint_unavailable", "끝점 응답이 JSON 객체가 아닙니다", "endpoint.transport") from None
            reason = data.decode("ascii", "replace") if st else last
            if st and not (st == 429 or 500 <= st <= 599):
                self.tally.add("n_4xx")
                raise SV.ServedError("endpoint_unavailable", f"끝점이 요청을 거부했습니다(HTTP {st}, {reason}) — 요청 꼴·끝점 표를 확인", "endpoint.transport")
            if st == 429:
                self.tally.add("n_429")
            elif st:
                self.tally.add("n_5xx")
            last = f"HTTP {st}, {reason}" if st else last
            self._fail(last)
            if k < SV.MAX_RESEND:
                self.sleep(2 ** (k + 1))
        self.tally.add("n_exhausted")
        raise SV.ServedError(
            "endpoint_unavailable",
            f"끝점 전송 재요청 {SV.MAX_RESEND} 번을 다 썼습니다(마지막 {last}) — 끝점을 확인한 뒤 같은 명령(다 쓴 몫은 이어 받음)",
            "endpoint.transport",
        )


def client(ep: SV.Endpoint) -> SV.Client:
    """bearer → served.Client · gcp → GcpClient."""
    return GcpClient(ep) if isinstance(ep, GcpEndpoint) else SV.Client(ep)


def is_gcp(ep: SV.Endpoint | None) -> bool:
    return isinstance(ep, GcpEndpoint)


def stops_run(e: SV.ServedError) -> bool:
    """호출 하나의 결측이 아니라 실행 전체를 세우는 끝점 오류(인증 거부 · 토큰 발급 거부 · 자격 증명)."""
    return e.error == "endpoint_auth_failed" or e.error in _GCP_ONLY_ERRORS


# ───────────────────────────── 기록 · 재개 표지 ─────────────────────────────


def endpoint_fp(ep: SV.Endpoint) -> str:
    """끝점 표지(§G5.5 ⑦) — sha256(정규 JSON {auth, url(자리표 그대로), model, serves_repo, max_len}) 앞 16자. 비밀·준비밀 없음."""
    if isinstance(ep, GcpEndpoint):
        d = {"auth": GCP, "url": ep.url_template, "model": ep.model, "serves_repo": ep.serves_repo, "max_len": ep.max_len}
    else:
        d = {"auth": BEARER, "url": ep.url, "model": ep.model, "serves_repo": None, "max_len": ep.max_len}
    s = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def served_extra(ep: SV.Endpoint) -> dict[str, Any]:
    """산출 머리 served 에 더할 칸 — gcp 만(bearer 는 빈 dict — 바이트 불변)."""
    if not isinstance(ep, GcpEndpoint):
        return {}
    return {"auth": GCP, "models_source": "declared", "endpoint_fp": endpoint_fp(ep), "auth_lib": f"{GA.AUTH_LIB}-{GA.auth_lib_version()}"}


def repo_of(ep: SV.Endpoint) -> str:
    """형식 점검 ① 의 대조 이름 — gcp 의 serves_repo(있으면), 아니면 끝점 model."""
    return (ep.serves_repo if isinstance(ep, GcpEndpoint) and ep.serves_repo else None) or ep.model


def guard_partial(partial: Path, ep: SV.Endpoint, keep: Iterable[str] = ()) -> bool:
    """부분 산출 폴더의 끝점 표지 대조(§G5.5 ⑦) — 표지가 다르거나 없으면 그 폴더의 덩이(keep 이름 말고)를 하나도 이어 받지 않고 비운 뒤 새 표지를 씀.
    → 비웠는가. keep = 끝점과 무관한 덩이(qanswer 의 31B 생성 `gen`)."""
    fp = endpoint_fp(ep)
    keep = set(keep)
    jp = partial / ENDPOINT_JSON
    old: str | None = None
    if jp.is_file():
        try:
            old = str(json.loads(jp.read_text(encoding="utf-8")).get("endpoint_fp") or "")
        except (OSError, ValueError, AttributeError):
            old = ""
    wiped = False
    if old != fp and partial.is_dir():
        stale = [x for x in partial.iterdir() if x.name not in keep and x.name != ENDPOINT_JSON]
        if stale:
            for x in stale:
                shutil.rmtree(x) if x.is_dir() else x.unlink()
            wiped = True
            print(f"respgen: 끝점 표지가 달라 이어 받지 않음 — 앞 12자 {(old or '없음')[:12]} → {fp[:12]}", file=sys.stderr)  # noqa: T201 — 로그 한 줄(§G5.5 ⑦)
    partial.mkdir(parents=True, exist_ok=True)
    if old != fp:
        tmp = jp.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"rule": FP_RULE, "endpoint_fp": fp}, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(jp)
    return wiped


# ───────────────────────────── 산출 비밀 검사 ─────────────────────────────

SECRET_CHECK = "respgen.no_endpoint_secrets"


def _texts(paths: Iterable[Path]) -> Iterable[tuple[Path, bytes]]:
    import zstandard  # noqa: PLC0415

    for root in paths:
        if not root.exists():
            continue
        files = [root] if root.is_file() else sorted(x for x in root.rglob("*") if x.is_file())
        for f in files:
            try:
                b = f.read_bytes()
            except OSError:
                continue
            if f.name.endswith(".zst"):
                with contextlib.suppress(zstandard.ZstdError):
                    b = zstandard.ZstdDecompressor().stream_reader(b).read()
            yield f, b


def secret_hits(paths: Iterable[Path], values: Iterable[tuple[str, str]] | None = None) -> list[tuple[Path, str]]:
    """(파일, 비밀 종류) — 이 프로세스가 쥔 실제 비밀·준비밀 값(gcp_auth.secret_values)이 파일 바이트(zst 는 풀어서)에 나온 곳. 값은 돌려주지 않음."""
    vals = [(k, v.encode("utf-8")) for k, v in (GA.secret_values() if values is None else values) if v]
    out: list[tuple[Path, str]] = []
    if not vals:
        return out
    for f, b in _texts(paths):
        kinds = sorted({k for k, v in vals if v in b})
        out += [(f, k) for k in kinds]
    return out


def run_dir_of(argv: Iterable[str]) -> Path | None:
    """도구 argv 의 --run-dir 값(실행 기록 폴더 — spine 이 attempt_N/stdout.log 를 그 안에 씀)."""
    a = list(argv)
    for i, x in enumerate(a):
        if x == "--run-dir" and i + 1 < len(a):
            return Path(a[i + 1])
        if x.startswith("--run-dir="):
            return Path(x.split("=", 1)[1])
    return None


def scrub(hits: list[tuple[Path, str]], tmp_dirs: Iterable[Path]) -> None:
    """비밀이 나온 곳을 지움 — 새 산출 임시 폴더(_tmp-…)는 통째로, 실행 기록·로그 파일은 내용을 한 줄 표지로 바꿈(파일은 남김 — spine 이 계속 씀)."""
    for d in tmp_dirs:
        shutil.rmtree(d, ignore_errors=True)
    tmp = [Path(d).resolve() for d in tmp_dirs]
    for f, _k in hits:
        rf = f.resolve() if f.exists() else f
        if any(rf == t or t in rf.parents for t in tmp) or not f.exists():
            continue
        try:
            with open(f, "r+b") as h:
                h.truncate(0)
                h.write(f"[{SECRET_CHECK}: 비밀이 나와 이 파일 내용을 지움]\n".encode())
        except OSError:
            pass


def secret_findings(tmp_dir: Path, argv: Iterable[str]) -> list[Any]:
    """`respgen.no_endpoint_secrets`(§G5.5 ⑤ · §35.34 ⑦) — 새 산출 임시 폴더와 이 run 의 실행 기록 폴더(로그 포함)에 쥔 비밀이 나오면 실패.
    gcp 자격 증명을 읽지 않은 프로세스(bearer run)는 쥔 값이 없어 빈 목록. 나오면 임시 폴더를 지우고 기록 파일은 한 줄 표지로 바꾼 뒤
    Finding(메시지 = 파일 이름과 비밀 종류만)."""
    from . import _frame as F  # noqa: PLC0415

    vals = GA.secret_values()
    if not vals:
        return []
    rd = run_dir_of(argv)
    roots = [Path(tmp_dir)] + ([rd] if rd is not None else [])
    hits = secret_hits(roots, vals)
    if not hits:
        return []
    scrub(hits, [Path(tmp_dir)])

    def where(f: Path) -> str:
        for base, tag in ((Path(tmp_dir), "새 산출"), (rd, "실행 기록")):
            if base is not None:
                try:
                    return f"{tag}/{f.relative_to(base).as_posix()}"
                except ValueError:
                    pass
        return f.name

    rows = sorted({(where(f), k) for f, k in hits})
    msg = ", ".join(f"{w}({k})" for w, k in rows[:12]) + (f" 외 {len(rows) - 12}곳" if len(rows) > 12 else "")
    return [F.Finding(SECRET_CHECK, "postcheck_failed",
                      f"끝점 비밀이 산출·실행 기록에 나왔습니다 — {msg}. 새 산출 임시 폴더는 지웠고 그 기록 파일은 내용을 지웠습니다(도구 결함 — 보고)")]  # fmt: skip
