# SPDX-License-Identifier: Apache-2.0
"""끝점 인증 꼴 `gcp_service_account` 의 토큰 — 서비스 계정 자격 증명 검사 · 서명 · 발급 · 갱신(generation-common.md §G5.5 ③ · respgen.md §35.34 ③).

respgen 에만 있는 모듈(사본 없음 — eval 의 `served.py` 사본은 바꾸지 않음). 검증 호출(qverify·qanswer)의 Vertex AI 끝점만 이 길을 쓴다.

- **자격 증명 읽기** `load(path)`: 권한(그룹·기타 비트 없음) · JSON · `type = service_account` · 칸 다섯 · `token_uri ∈ TOKEN_URIS` · `universe_domain`
  (있으면 googleapis.com) · `project_id` 꼴 · 개인 키 해석(`google-auth` 의 `crypt.RSASigner` — 서명은 라이브러리가 함). 실패 → `endpoint_credentials_invalid`
  (닫힌 사유 여덟 — 경로·내용은 메시지에 쓰지 않음).
- **발급**: 서명문(JWT — 머리 `alg RS256`·`kid`, 본문 `iss`·`scope`·`aud = token_uri`·`iat`·`exp`)은 `google.auth.jwt.encode`(라이브러리 서명) ·
  토큰 주소로 보내기는 이 모듈의 전송(표준 라이브러리 urllib · 프록시 무시 · 재지정 거부 · `TOKEN_URIS` 밖이면 보내지 않음 · 시간 한도 30초).
  〔설계 범위 안의 결정 — 구현 기록 §47〕 라이브러리 `Credentials.refresh(어댑터)` 를 쓰지 않는 까닭: ⓐ 라이브러리 안쪽 재시도(지수 대기 3회)가 우리
  재시도와 겹쳐 총 시도 수가 계약(4)을 넘음 ⓑ 라이브러리 서명문의 `aud` 는 토큰 주소가 아니라 구글 상수로 고정 — 계약 시험 ⓐ 는 `aud = token_uri`.
- **갱신**: 수명 = 응답 `expires_in`(3600 을 가정하지 않음) · 남은 수명이 `REFRESH_MARGIN_S` 아래면 다음 요청 전에 새로 발급 · 프로세스당 토큰 하나 ·
  잠금 안에서 한 번만 발급(single-flight) · 메모리에만.
- **토큰 끝점 응답**: 400·401·403 → `endpoint_token_failed`(사유 = OAuth `error` 가 닫힌 목록이면 그 값, 아니면 other — `error_description`·응답 글은
  쓰지 않음) · 연결 오류·시간 초과·429·5xx → 2·4·8 초 대기로 3번 다시(총 시도 4) 뒤 `endpoint_unavailable` · 3xx → `endpoint_unavailable`(재지정 거부).
- **시험 손잡이 없음**: `TOKEN_URIS`·시계·대기를 바꾸는 환경 변수·파라미터를 두지 않음 — 시험은 같은 프로세스 안에서 모듈 상수(`TOKEN_URIS`·`clock`·`sleep`)를 바꿈.
- 비밀(개인 키 · `private_key_id` · 접근 토큰 · 서명문 · 자격 증명 경로)과 준비밀(`client_email` · `project_id`)은 `repr` 에 넣지 않고, 하위 예외는
  원인 사슬을 끊어(`from None`) 만든 메시지만 올린다. `secret_values()` 는 산출 비밀 검사(`respgen.no_endpoint_secrets`)의 재료.
"""

from __future__ import annotations

import base64
import json
import os
import re
import stat
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .served import ServedError

#: 서명문을 보내도 되는 토큰 주소(계약 상수 — pmodel.toml 에 없음 · 환경 변수로 바꾸지 못함)
TOKEN_URIS: tuple[str, ...] = ("https://oauth2.googleapis.com/token",)
#: 남은 수명이 이 초 아래면 다음 요청 전에 새로 발급(라이브러리 기본 여유값을 쓰지 않음)
REFRESH_MARGIN_S = 300
SCOPES = ("https://www.googleapis.com/auth/cloud-platform",)
ASSERTION_LIFETIME_S = 3600  # 서명문 유효 시간(구글 상한 1시간) — 접근 토큰 수명은 응답 값
TOKEN_TIMEOUT_S = 30.0
TOKEN_WAITS = (2, 4, 8)  # 일시 오류 뒤 대기(초) — 총 시도 = 1 + 3
PROJECT_ID = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
UNIVERSE = "googleapis.com"
REQUIRED = ("project_id", "private_key", "private_key_id", "client_email", "token_uri")
#: OAuth 오류 칸 `error` 의 닫힌 목록 — 그 밖은 other
OAUTH_ERRORS = ("invalid_grant", "invalid_client", "unauthorized_client", "invalid_scope", "access_denied", "invalid_request")
GRANT_TYPE = "urn:ietf:params:oauth:grant-type:jwt-bearer"
AUTH_LIB = "google-auth"

#: 시계·대기 — 시험이 같은 프로세스에서 바꾸는 자리(환경 변수 없음)
clock: Callable[[], float] = time.time
sleep: Callable[[float], None] = time.sleep

_CRED_MSG = (
    "끝점 자격 증명 파일을 쓸 수 없습니다({why}) — 인증 파일의 그 변수에 서비스 계정 키 파일의 절대 경로를 적고 파일 권한을 600 으로 둔 뒤 같은 명령. "
    "파일 내용·경로는 화면·로그에 쓰지 않습니다"
)


def _cred_fail(why: str) -> ServedError:
    return ServedError("endpoint_credentials_invalid", _CRED_MSG.format(why=why), "endpoint.credentials")


def _token_fail(reason: str) -> ServedError:
    return ServedError(
        "endpoint_token_failed",
        f"구글 인증 서버가 접근 토큰 발급을 거부했습니다({reason}) — invalid_grant 면 이 기계 시계가 맞는지(UTC 동기)와 서비스 계정 키가 폐기되지 않았는지 확인한 뒤 같은 명령",
        "endpoint.token",
    )


def _token_unreachable(last: str) -> ServedError:
    return ServedError(
        "endpoint_unavailable",
        f"토큰 끝점에 닿지 못함({last}) — 이 기계에서 구글 인증 서버로 나가는 연결을 확인한 뒤 같은 명령",
        "endpoint.token",
    )


@dataclass(frozen=True, repr=False, eq=False)
class Creds:
    """읽은 서비스 계정 자격 증명 — 비밀을 쥐므로 repr 은 꼴만."""

    path: str
    project_id: str
    client_email: str
    private_key_id: str
    token_uri: str
    pem_lines: tuple[str, ...]
    signer: Any = field(compare=False)

    def __repr__(self) -> str:
        return "<gcp 서비스 계정 자격 증명>"

    __str__ = __repr__


def load(path: str) -> Creds:
    """자격 증명 파일 → Creds(§G5.5 ③ 「자격 증명 읽기」). 실패 → ServedError(endpoint_credentials_invalid · 닫힌 사유)."""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        raise _cred_fail("파일 없음") from None
    except PermissionError:
        raise _cred_fail("읽기 권한 없음") from None
    except (OSError, ValueError):
        raise _cred_fail("파일 없음") from None
    if not stat.S_ISREG(st.st_mode):
        raise _cred_fail("파일 없음")
    if st.st_mode & 0o077:
        raise _cred_fail("권한이 너무 넓음")
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except PermissionError:
        raise _cred_fail("읽기 권한 없음") from None
    except OSError:
        raise _cred_fail("파일 없음") from None
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise _cred_fail("JSON 아님") from None
    if not isinstance(d, dict) or d.get("type") != "service_account" or any(not isinstance(d.get(k), str) or not d.get(k) for k in REQUIRED):
        raise _cred_fail("꼴이 다름")
    if "universe_domain" in d and d.get("universe_domain") != UNIVERSE:
        raise _cred_fail("꼴이 다름")
    if d["token_uri"] not in TOKEN_URIS:
        raise _cred_fail("토큰 주소 허용 밖")
    if not PROJECT_ID.fullmatch(d["project_id"]):
        raise _cred_fail("프로젝트 id 꼴 아님")
    try:
        from google.auth import crypt  # noqa: PLC0415 — gcp 끝점일 때만(bearer 실행은 이 꾸러미를 import 하지 않음)

        signer = crypt.RSASigner.from_service_account_info(d)
    except ImportError:
        raise ServedError(
            "engine_version_mismatch",
            f"{AUTH_LIB} 가 이 실행 환경에 없습니다 — containers/infer-vllm 잠금대로 환경을 다시 맞춘 뒤 같은 명령",
            "endpoint.auth_lib",
        ) from None
    except Exception:  # noqa: BLE001 — 라이브러리 예외 글에 키 조각이 들 수 있어 사유만
        raise _cred_fail("개인 키 해석 실패") from None
    pem = tuple(
        x.strip() for x in d["private_key"].splitlines() if x.strip() and not x.strip().startswith("-----")
    )
    return Creds(path, d["project_id"], d["client_email"], d["private_key_id"], d["token_uri"], pem, signer)


def auth_lib_version() -> str | None:
    """설치된 google-auth 판(없으면 None)."""
    import importlib.metadata  # noqa: PLC0415

    try:
        return importlib.metadata.version(AUTH_LIB)
    except importlib.metadata.PackageNotFoundError:
        return None


# ───────────────────────────── 전송(토큰 주소만) ─────────────────────────────


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """3xx 를 따르지 않음 — urllib 이 그 상태 코드의 HTTPError 를 올림(목적지는 열지 않음)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]  # noqa: ANN001, ARG002, PLR0913
        return None


def opener() -> urllib.request.OpenerDirector:
    """프록시 무시 · 재지정 거부 opener(토큰 주소·본 요청 공용)."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def _post_token(op: urllib.request.OpenerDirector, uri: str, assertion: str) -> tuple[int, bytes]:
    if uri not in TOKEN_URIS:  # 허용 밖 주소로는 서명문을 보내지 않음
        raise _token_unreachable("토큰 주소 허용 밖")
    data = urllib.parse.urlencode({"grant_type": GRANT_TYPE, "assertion": assertion}).encode("ascii")
    req = urllib.request.Request(uri, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with op.open(req, timeout=TOKEN_TIMEOUT_S) as r:
            return int(r.status), r.read()
    except urllib.error.HTTPError as e:
        try:
            body = e.read() or b""
        except OSError:
            body = b""
        return int(e.code), body


def _oauth_reason(body: bytes) -> str:
    try:
        d = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return "other"
    err = d.get("error") if isinstance(d, dict) else None
    return err if isinstance(err, str) and err in OAUTH_ERRORS else "other"


def assertion_of(c: Creds, now: float) -> str:
    """서명문(JWT) — 라이브러리 서명. aud = 자격 증명의 token_uri(TOKEN_URIS 안)."""
    from google.auth import jwt  # noqa: PLC0415

    iat = int(now)
    payload = {"iss": c.client_email, "scope": " ".join(SCOPES), "aud": c.token_uri, "iat": iat, "exp": iat + ASSERTION_LIFETIME_S}
    tok = jwt.encode(c.signer, payload)
    return tok.decode("ascii") if isinstance(tok, bytes) else str(tok)


class TokenSource:
    """프로세스당 하나(자격 증명마다) — 발급·갱신·single-flight. 발급한 토큰·서명문은 비밀 검사 재료로 메모리에만 쥠."""

    def __init__(self, c: Creds) -> None:
        self.c = c
        self._lock = threading.Lock()
        self._tok: str | None = None
        self._exp = 0.0
        self._op = opener()
        self.issued: list[str] = []  # 발급한 모든 토큰(비밀 검사 재료)
        self.assertions: list[str] = []  # 보낸 모든 서명문(비밀 검사 재료)
        self.token_requests = 0  # 토큰 주소로 보낸 요청 수(시험 ⓑ — 총 시도 수)

    def __repr__(self) -> str:
        return "<gcp 토큰 공급>"

    def token(self) -> str:
        """쓸 토큰 — 없거나 남은 수명 < REFRESH_MARGIN_S 면 잠금 안에서 한 번 발급(다른 요청은 기다렸다 같은 토큰)."""
        with self._lock:
            if self._tok is None or self._exp - clock() < REFRESH_MARGIN_S:
                self._issue()
            assert self._tok is not None
            return self._tok

    def invalidate(self, tok: str) -> None:
        """본 요청 401 — 쥔 토큰이 그 토큰이면 버림(동시 401 여럿이 발급을 여러 번 부르지 않게)."""
        with self._lock:
            if self._tok == tok:
                self._tok, self._exp = None, 0.0

    def _issue(self) -> None:
        last = ""
        for k in range(len(TOKEN_WAITS) + 1):
            a = assertion_of(self.c, clock())
            self.assertions.append(a)
            self.token_requests += 1
            try:
                st, body = _post_token(self._op, self.c.token_uri, a)
            except (OSError, ValueError) as e:  # 연결 거부·시간 초과(URLError 는 OSError)
                st, body, last = 0, b"", type(e).__name__
            if st == 200:
                self._accept(body)
                return
            if 300 <= st < 400:
                raise _token_unreachable(f"재지정 HTTP {st} — 따르지 않음")
            if st in (400, 401, 403):
                raise _token_fail(_oauth_reason(body))
            if st and not (st == 429 or 500 <= st <= 599):
                raise _token_unreachable(f"HTTP {st}")
            last = last if not st else f"HTTP {st}"
            if k < len(TOKEN_WAITS):
                sleep(TOKEN_WAITS[k])
        raise _token_unreachable(f"{len(TOKEN_WAITS) + 1} 번 시도 — 마지막 {last}")

    def _accept(self, body: bytes) -> None:
        try:
            d = json.loads(body.decode("utf-8"))
            tok, life = d["access_token"], d["expires_in"]
        except (ValueError, UnicodeDecodeError, KeyError, TypeError):
            raise _token_fail("other") from None
        if not isinstance(tok, str) or not tok or isinstance(life, bool) or not isinstance(life, (int, float)) or life <= 0:
            raise _token_fail("other")
        self._tok, self._exp = tok, clock() + float(life)
        self.issued.append(tok)


_SOURCES: dict[tuple[str, str], TokenSource] = {}
_SOURCES_LOCK = threading.Lock()


def source(c: Creds) -> TokenSource:
    """자격 증명 → 이 프로세스의 토큰 공급(시작 전 검사가 발급한 토큰을 본 실행이 그대로 씀)."""
    key = (c.path, c.private_key_id)
    with _SOURCES_LOCK:
        s = _SOURCES.get(key)
        if s is None:
            s = _SOURCES[key] = TokenSource(c)
        return s


def reset() -> None:
    """이 프로세스의 토큰 공급을 모두 버림(시험용 — 같은 프로세스 안)."""
    with _SOURCES_LOCK:
        _SOURCES.clear()


def secret_values() -> list[tuple[str, str]]:
    """(종류, 값) — 이 프로세스가 쥔 비밀·준비밀 전부(§G5.5 ⑤ 산출 비밀 검사). 종류 이름만 밖으로 나감."""
    out: list[tuple[str, str]] = []
    with _SOURCES_LOCK:
        srcs = list(_SOURCES.values())
    for s in srcs:
        c = s.c
        out += [("자격 증명 경로", c.path), ("private_key_id", c.private_key_id), ("client_email", c.client_email), ("project_id", c.project_id)]
        out += [("개인 키 본문", x) for x in c.pem_lines if len(x) >= 16]
        out += [("접근 토큰", t) for t in s.issued]
        out += [("서명문", a) for a in s.assertions]
        out += [("서명문 서명", a.rsplit(".", 1)[-1]) for a in s.assertions if "." in a]
    return [(k, v) for k, v in out if v]


def b64url_decode(s: str) -> bytes:
    """시험·진단용 — JWT 조각 풀기."""
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
