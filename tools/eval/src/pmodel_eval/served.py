# SPDX-License-Identifier: Apache-2.0
"""끝점 엔진 `openai_http` — 우리 서버가 서빙하는 등록부 모델의 OpenAI 호환 채팅 API(표준 라이브러리만 — 새 의존 없음).

respgen selfrw 끝점 교사(docs/tools/respgen.md §28)와 eval evaluate 끝점 채점(docs/tools/eval.md §44)이 **같은 바이트의 사본**을 둔다
(도구끼리 import 하지 않음 — 공용 코드 자리 규칙). 고치면 두 사본을 함께 고친다(시험이 두 파일의 바이트 같음을 봄).

- 끝점 표: spine 이 env `PMODEL_ENDPOINT`(JSON — url·key_env·model·max_len·max_concurrency·timeout_s, 키 **값** 없음)와 인증 변수 하나를 줌
  (runner `_endpoint_env` — 파라미터 model 이 `name` 있는 등록부 항목일 때만). 기계 값이라 열쇠·기록 밖 — url·키·호스트 이름은 산출 어디에도 적지 않는다.
- 시작 전 검사 다섯(eval §44.5 · respgen §28.4): endpoint.declared(표 있음·프록시 변수 없음) · endpoint.key(인증 변수 있음) ·
  endpoint.local_only(url 호스트가 이 기계 — 127.0.0.1·localhost·::1, **학습 기록·평가 문항을 이 기계 밖으로 보내지 않음**) ·
  endpoint.models(GET <url>/models 에 끝점 표 model 이 있고 max_model_len = max_len). 바깥 주소면 /models 도 부르지 않는다(키가 밖으로 나가지 않게).
- 전송: 프록시 환경 변수를 따르지 않음(ProxyHandler 빈 표) · 전송 오류(연결·시간 초과·429·5xx)는 같은 요청을 다시(≤ MAX_RESEND, 대기 2^k 초) ·
  연속 실패 FAIL_STREAK → endpoint_unavailable(같은 명령으로 재개 — 부르는 쪽이 다 쓴 몫을 디스크에 둠) · 401/403 → endpoint_auth_failed ·
  400 의 문맥 길이 초과 → PromptTooLongError(부르는 쪽이 prompt_too_long 으로 셈) · 그 밖 4xx → endpoint_unavailable(요청 꼴 오류 — 글 앞 200 자).
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

#: 산출의 엔진 판(engine.version) — 이 파일의 전송 규칙 판
CLIENT_VERSION = "openai-http-urllib-1"
ENDPOINT_ENV = "PMODEL_ENDPOINT"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
PROXY_VARS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
MAX_RESEND = 3
FAIL_STREAK = 20
#: 등록부 request_fields 가 덮으면 안 되는 최상위 칸(pmodel-gen endpoint.RESERVED_REQUEST_FIELDS 와 같은 목록)
RESERVED_REQUEST_FIELDS = frozenset(
    {
        "model", "messages", "seed", "tools", "tool_choice", "response_format", "temperature", "top_p", "top_k",
        "presence_penalty", "max_tokens", "max_completion_tokens", "stream", "n", "stop", "chat_template_kwargs",
    }
)  # fmt: skip
#: vLLM 이 문맥 상한을 넘는 요청에 돌려주는 400 글의 표지(소문자 비교)
_CTX_MARKS = ("maximum context length", "context length", "max_model_len", "too long")


class ServedError(Exception):
    """시작 전 검사·전송 실패 — error = 도구 오류 이름(tool.toml [errors]), item = 검사 이름."""

    def __init__(self, error: str, message: str, item: str = "endpoint.reachable") -> None:
        super().__init__(message)
        self.error, self.message, self.item = error, message, item


class PromptTooLongError(Exception):
    """끝점이 문맥 상한 초과로 거부한 요청(HTTP 400) — 부르는 쪽이 그 문항을 prompt_too_long 으로 셈. tries·latency_ms = 보낸 셈(전송 measure)."""

    def __init__(self, message: str, tries: int = 1, latency_ms: float = 0.0) -> None:
        super().__init__(message)
        self.tries, self.latency_ms = tries, latency_ms


@dataclass(frozen=True)
class Endpoint:
    url: str
    key_env: str
    model: str
    max_len: int
    max_concurrency: int = 8
    timeout_s: float = 300.0

    @property
    def key(self) -> str | None:
        return os.environ.get(self.key_env) or None


def endpoint_from_env(env: Mapping[str, str] | None = None, var: str = ENDPOINT_ENV) -> Endpoint:
    env = os.environ if env is None else env
    raw = env.get(var)
    if not raw:
        raise ServedError(
            "endpoint_not_declared",
            f'이 모델의 끝점 표가 이 기계 설정에 없습니다 — env {var}(spine 이 pmodel.toml [endpoints."<등록부 이름>"] 에서 넘김)가 비었습니다',
            "endpoint.declared",
        )
    try:
        d = json.loads(raw)
        ep = Endpoint(
            url=str(d["url"]),
            key_env=str(d["key_env"]),
            model=str(d["model"]),
            max_len=int(d["max_len"]),
            max_concurrency=int(d.get("max_concurrency", 8)),
            timeout_s=float(d.get("timeout_s", 300)),
        )
    except (ValueError, KeyError, TypeError) as e:
        raise ServedError(
            "endpoint_not_declared",
            f"{var} 를 읽지 못합니다({type(e).__name__}) — url·key_env·model·max_len 필요",
            "endpoint.declared",
        ) from e
    if ep.max_concurrency < 1:
        raise ServedError(
            "endpoint_not_declared",
            "끝점 표 max_concurrency 는 1 이상이어야 합니다",
            "endpoint.declared",
        )
    return ep


def is_local(url: str) -> bool:
    """url 의 호스트가 이 기계(루프백 이름·주소)인가."""
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return False
    return host in LOCAL_HOSTS


def precheck(
    env: Mapping[str, str] | None = None, *, client_factory: Callable[[Endpoint], Any] | None = None
) -> list[tuple[str, str, str]]:
    """시작 전 검사 다섯 → [(항목, 오류 이름, 메시지)](통과면 빈 목록). 바깥 주소·키 없음이면 끝점을 부르지 않는다."""
    env = os.environ if env is None else env
    try:
        ep = endpoint_from_env(env)
    except ServedError as e:
        return [(e.item, e.error, e.message)]
    out: list[tuple[str, str, str]] = []
    px = sorted(k for k in PROXY_VARS if env.get(k))
    if px:
        out.append(("endpoint.declared", "endpoint_unavailable",
                    f"프록시 환경 변수 {px} 가 있습니다 — 끝점에는 프록시 없이 바로 닿아야 합니다(이 도구는 프록시를 따르지 않음). 그 변수를 지운 뒤 같은 명령"))  # fmt: skip
    if not ep.key:
        out.append(("endpoint.key", "endpoint_key_missing",
                    f"인증 키 변수 {ep.key_env} 이 비어 있습니다 — 저장소 밖 인증 파일(pmodel.toml 의 env_file)에 그 변수를 적은 뒤 같은 명령. 키 값은 화면·로그에 쓰지 않습니다"))  # fmt: skip
    if not is_local(ep.url):
        out.append(("endpoint.local_only", "endpoint_not_local",
                    "끝점 표의 url 호스트가 이 기계(127.0.0.1·localhost·::1)가 아닙니다 — 기록·문항을 이 기계 밖으로 보내지 않습니다(url 은 적지 않음)"))  # fmt: skip
    if out:
        return out
    try:
        c = client_factory(ep) if client_factory else Client(ep)
        models = c.models()
    except ServedError as e:
        return [("endpoint.models", e.error, e.message)]
    rows = models.get("data") if isinstance(models, Mapping) else None
    row = next((r for r in rows or [] if isinstance(r, Mapping) and r.get("id") == ep.model), None)
    if row is None or (
        row.get("max_model_len") is not None and row.get("max_model_len") != ep.max_len
    ):
        got = [(r.get("id"), r.get("max_model_len")) for r in rows or [] if isinstance(r, Mapping)][
            :3
        ]
        out.append(("endpoint.models", "endpoint_model_mismatch",
                    f"끝점이 서빙하는 모델 {got} 이 끝점 표의 model·max_len({ep.model!r}, {ep.max_len})과 다릅니다 — 끝점 표를 서버에 맞추거나 서버를 확인"))  # fmt: skip
    return out


def extra_body(
    chat_template_kwargs: Mapping[str, Any] | None, request_fields: Mapping[str, Any] | None
) -> dict[str, Any]:
    """등록부 항목 → 요청 최상위 칸 — chat_template_kwargs(틀 변수) + request_fields(예약 칸은 덮지 못함 — ValueError)."""
    rf = dict(request_fields or {})
    bad = sorted(set(rf) & RESERVED_REQUEST_FIELDS)
    if bad:
        raise ValueError(f"request_fields 가 예약된 칸을 덮을 수 없습니다: {bad}")
    return {"chat_template_kwargs": dict(chat_template_kwargs or {}), **rf}


def chat_body(
    ep_model: str, messages: Sequence[Mapping[str, str]], *, max_tokens: int, seed: int, n: int = 1, temperature: float = 0.0,
    chat_template_kwargs: Mapping[str, Any] | None = None, request_fields: Mapping[str, Any] | None = None,
) -> dict[str, Any]:  # fmt: skip
    """요청 몸통 — {model, messages, temperature, max_tokens, seed, n, (n > 1 이면 top_p 1), chat_template_kwargs, **request_fields}."""
    body: dict[str, Any] = {
        "model": ep_model,
        "messages": [dict(m) for m in messages],
        "temperature": temperature,
        "max_tokens": int(max_tokens),
        "seed": int(seed),
        "n": int(n),
    }
    if n > 1:
        body["top_p"] = 1.0
    body.update(extra_body(chat_template_kwargs, request_fields))
    return body


@dataclass(frozen=True)
class Choice:
    text: str  # message.content(없으면 빈 글)
    think: str | None  # reasoning_content(또는 reasoning) — 비지 않았을 때만
    truncated: bool  # finish_reason == length


def choices(raw: Mapping[str, Any]) -> list[Choice]:
    """응답 → 선택지 목록(index 순)."""
    out = []
    for c in sorted(raw.get("choices") or [], key=lambda c: int(c.get("index") or 0)):
        m = c.get("message") or {}
        th = m.get("reasoning_content")
        if th is None:
            th = m.get("reasoning")
        out.append(
            Choice(
                str(m.get("content") or ""),
                th if isinstance(th, str) and th.strip() else None,
                c.get("finish_reason") == "length",
            )
        )
    return out


@dataclass
class ChatResult:
    raw: dict[str, Any]
    tries: int
    latency_ms: float


@dataclass
class Client:
    """끝점 하나 — 전송 재요청·연속 실패 셈(스레드 안전). sleep 은 시험이 바꿀 수 있는 자리."""

    ep: Endpoint
    sleep: Callable[[float], None] = time.sleep
    _streak: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _url(self, path: str) -> str:
        return self.ep.url.rstrip("/") + "/" + path.lstrip("/")

    def _send(self, method: str, path: str, body: Mapping[str, Any] | None) -> tuple[int, bytes]:
        headers = {"Content-Type": "application/json"}
        if self.ep.key:
            headers["Authorization"] = f"Bearer {self.ep.key}"
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self._url(path), data=data, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=self.ep.timeout_s) as r:
                return int(r.status), r.read()
        except urllib.error.HTTPError as e:
            return int(e.code), e.read() or b""

    def models(self) -> dict[str, Any]:
        try:
            st, data = self._send("GET", "models", None)
        except (OSError, ValueError) as e:  # 연결 거부·시간 초과(URLError 는 OSError)
            raise ServedError(
                "endpoint_unavailable",
                f"끝점에 닿지 못했습니다({type(e).__name__}) — 서버가 떠 있는지 확인한 뒤 같은 명령",
                "endpoint.models",
            ) from e
        if st in (401, 403):
            raise ServedError(
                "endpoint_auth_failed",
                f"끝점이 인증을 거부했습니다(HTTP {st}) — 인증 파일의 키를 확인한 뒤 같은 명령",
                "endpoint.models",
            )
        if st != 200:
            raise ServedError(
                "endpoint_unavailable",
                f"끝점 /models 가 HTTP {st} 를 돌려줬습니다 — 서버를 확인한 뒤 같은 명령",
                "endpoint.models",
            )
        try:
            return dict(json.loads(data.decode("utf-8")))
        except (ValueError, TypeError) as e:
            raise ServedError(
                "endpoint_unavailable",
                "끝점 /models 응답이 JSON 객체가 아닙니다",
                "endpoint.models",
            ) from e

    def server_version(self) -> str | None:
        """서버 판(vLLM `GET /version` — url 끝 /v1 앞 뿌리). 닿지 못하거나 꼴이 다르면 None(산출에 null — 재지 못함)."""
        base = self.ep.url.rstrip("/")
        root = base[: -len("/v1")] if base.endswith("/v1") else base
        headers = {"Authorization": f"Bearer {self.ep.key}"} if self.ep.key else {}
        req = urllib.request.Request(root + "/version", headers=headers, method="GET")
        try:
            with self._opener.open(req, timeout=min(30.0, self.ep.timeout_s)) as r:
                d = json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError):
            return None
        v = d.get("version") if isinstance(d, dict) else None
        return v if isinstance(v, str) and v else None

    def _fail(self, why: str) -> None:
        with self._lock:
            self._streak += 1
            n = self._streak
        if n >= FAIL_STREAK:
            raise ServedError(
                "endpoint_unavailable",
                f"끝점 전송이 연속 {n} 번 실패했습니다(마지막 {why}) — 서버를 확인한 뒤 같은 명령(다 쓴 몫은 이어 받음)",
                "endpoint.transport",
            )

    def chat(self, body: Mapping[str, Any]) -> ChatResult:
        last = ""
        for k in range(MAX_RESEND + 1):
            t0 = time.monotonic()
            try:
                st, data = self._send("POST", "chat/completions", body)
            except (OSError, ValueError) as e:
                st, data, last = 0, b"", type(e).__name__
            lat = round((time.monotonic() - t0) * 1000, 1)
            if st == 200:
                with self._lock:
                    self._streak = 0
                try:
                    return ChatResult(dict(json.loads(data.decode("utf-8"))), k + 1, lat)
                except (ValueError, TypeError) as e:
                    raise ServedError(
                        "endpoint_unavailable",
                        "끝점 응답이 JSON 객체가 아닙니다",
                        "endpoint.transport",
                    ) from e
            if st in (401, 403):
                raise ServedError(
                    "endpoint_auth_failed",
                    f"끝점이 인증을 거부했습니다(HTTP {st}) — 인증 파일의 키를 확인한 뒤 같은 명령",
                    "endpoint.transport",
                )
            if st == 400 and any(m in data.decode("utf-8", "replace").lower() for m in _CTX_MARKS):
                with self._lock:
                    self._streak = 0
                raise PromptTooLongError(data.decode("utf-8", "replace")[:200], k + 1, lat)
            if st and not (st == 429 or 500 <= st <= 599):
                raise ServedError(
                    "endpoint_unavailable",
                    f"끝점이 요청을 거부했습니다(HTTP {st}: {data.decode('utf-8', 'replace')[:200]!r}) — 요청 꼴·서버를 확인",
                    "endpoint.transport",
                )
            last = last if not st else f"HTTP {st}"
            self._fail(last)
            if k < MAX_RESEND:
                self.sleep(2 ** (k + 1))
        raise ServedError(
            "endpoint_unavailable",
            f"끝점 전송 재요청 {MAX_RESEND} 번을 다 썼습니다(마지막 {last}) — 서버를 확인한 뒤 같은 명령(다 쓴 몫은 이어 받음)",
            "endpoint.transport",
        )

    def chat_many(
        self, bodies: Sequence[Mapping[str, Any]], workers: int
    ) -> list[ChatResult | PromptTooLongError]:
        """여럿을 동시에(workers ≤ 끝점 max_concurrency) — 결과 순서 = 입력 순서. 문맥 초과는 그 자리에 PromptTooLongError, 그 밖 실패는 올림."""

        def one(b: Mapping[str, Any]) -> ChatResult | PromptTooLongError:
            try:
                return self.chat(b)
            except PromptTooLongError as e:
                return e

        n = max(1, min(int(workers), self.ep.max_concurrency, len(bodies) or 1))
        if n == 1:
            return [one(b) for b in bodies]
        with ThreadPoolExecutor(max_workers=n) as ex:
            return list(ex.map(one, bodies))
