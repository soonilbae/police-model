# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, N806, SLF001, S603, S607, PLR0913, PLR2004, F811 — 가져온 고정 도구를 시험 인자로 다시 받음· assert, 긴 기대 글, 같은 회차 모듈 내부, 시험 안 openssl·하위 파이썬 호출
"""§G5.5 ⑥ 시험 전체(ⓐ~ⓕ) — test-engineer 몫(장부 D2-1303 뒤 회차). 구현자 최소 시험(test_vx_auth.py)이 못 덮은 자리를 채우고 **음성 대조**(도구 소스 사본을
일부러 깨뜨려 같은 검사기가 잡는지)를 둔다. 가짜 토큰 끝점·가짜 Vertex 끝점(로컬 HTTP)만 — 실제 자격 증명·구글 주소·네트워크 없음.
google-auth 가 없는 인터프리터에서는 gcp 쪽을 건너뜀(ⓔ 사본 시험·오류 선언 시험은 돎).

ⓐ 서명 변조 음성 대조 · ⓑ 클라이언트 길 발급 순서·동시 64·갱신 · 토큰 끝점 실패표(429·5xx·연결 거부·3xx·404·본문 결함) · 구글 상태 닫힌 목록 16+other ·
ⓒ 사유 여덟 전수(+ 변형) · 시험 손잡이 없음 · 오류 선언 · ⓓ 성공 1 + 실패 5 run 의 모든 바이트 비밀 0·합성 원문 0 + 변형 음성 대조 둘 ·
ⓔ 지금 사본 여덟이 gcp JSON 을 endpoint_not_declared 로 거부 · ⓕ 소켓 목적지 = 끝점 + 토큰 둘뿐(+ 셋째 목적지 음성 대조).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import tomllib
import urllib.parse
from pathlib import Path
from typing import Any

import pytest
import qgen_fx as Q
import qverify_fx as V
from pmodel_respgen import gcp_auth as GA
from pmodel_respgen import qvprompt as QP
from pmodel_respgen import served as SV
from pmodel_respgen import served_auth as SA
from test_vx_auth import (  # noqa: F401 — 가짜 서버·고정 도구 재사용(같은 회차 파일)
    MARK,
    SRC,
    Fake,
    _all_bytes,
    _iso,
    allow_local,
    creds,
    gcp_env,
    key,
    needs_ga,
    tok,
)

ROOT = Path(__file__).resolve().parents[3]
PROJ = "vx-proj-mark7"
TOKEN_PATH = "/token"


def _chat_ok(body: bytes, h: Any) -> tuple[int, Any, dict]:
    return (
        200,
        {
            "choices": [
                {
                    "index": 0,
                    "message": {"content": "{}", "reasoning_content": "r"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {},
        },
        {},
    )


def _client(
    tmp_path: Path,
    key: Path,
    tok: Fake,
    vx: Fake,
    monkeypatch: pytest.MonkeyPatch,
    **cred_over: Any,
) -> tuple[Any, Any]:
    uri = allow_local(monkeypatch, tok)
    ep = SA.endpoint_from_env("qverify", gcp_env(vx.port, creds(tmp_path, key, uri, **cred_over)))
    c = SA.client(ep)
    c.sleep = lambda s: None
    return ep, c


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# ───────────────────────────── ⓐ 서명 변조 음성 대조 ─────────────────────────────


def _openssl_verify(tmp: Path, key: Path, msg: bytes, sig: bytes) -> bool:
    pub, m, s = tmp / "pub.pem", tmp / "m.bin", tmp / "s.bin"
    subprocess.run(
        ["openssl", "pkey", "-in", str(key), "-pubout", "-out", str(pub)],
        check=True,
        capture_output=True,
    )
    m.write_bytes(msg)
    s.write_bytes(sig)
    r = subprocess.run(
        ["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(s), str(m)],
        capture_output=True,
        text=True,
    )
    return r.returncode == 0 and "Verified OK" in r.stdout


@needs_ga
def test_assertion_claims_and_tamper_negative_control(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    uri = allow_local(monkeypatch, tok)
    c = GA.load(str(creds(tmp_path, key, uri)))
    a = GA.assertion_of(c, 1_700_000_000.9)
    h, p, s = a.split(".")
    head, pay = json.loads(GA.b64url_decode(h)), json.loads(GA.b64url_decode(p))
    assert head == {"alg": "RS256", "typ": "JWT", "kid": c.private_key_id} or (
        head["alg"] == "RS256" and head["kid"] == c.private_key_id
    )
    assert (
        set(pay) == {"iss", "scope", "aud", "iat", "exp"}
        and pay["iat"] == 1_700_000_000
        and pay["exp"] == pay["iat"] + 3600
    )
    assert (
        pay["aud"] == uri == c.token_uri
        and pay["scope"] == "https://www.googleapis.com/auth/cloud-platform"
        and pay["iss"] == c.client_email
    )
    assert _openssl_verify(
        tmp_path, key, f"{h}.{p}".encode(), GA.b64url_decode(s)
    )  # 살아 있는 검사: 제대로 된 서명은 통과
    # 음성 대조: 본문 한 글자 · 서명 한 바이트 · 다른 키 — 같은 검사기가 모두 거부해야 함
    assert not _openssl_verify(tmp_path, key, f"{h}.{p[:-2]}AA".encode(), GA.b64url_decode(s))
    sig = bytearray(GA.b64url_decode(s))
    sig[5] ^= 1
    assert not _openssl_verify(tmp_path, key, f"{h}.{p}".encode(), bytes(sig))
    other = tmp_path / "other.pem"
    subprocess.run(
        [
            "openssl",
            "genpkey",
            "-algorithm",
            "RSA",
            "-pkeyopt",
            "rsa_keygen_bits:2048",
            "-out",
            str(other),
        ],
        check=True,
        capture_output=True,
    )
    assert not _openssl_verify(tmp_path, other, f"{h}.{p}".encode(), GA.b64url_decode(s))


# ───────────────────────────── ⓑ 클라이언트 길 ─────────────────────────────


@needs_ga
def test_issue_before_first_request_and_64_concurrent_requests_share_one_token(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    base = tok.default
    tok.default = lambda b, h: (order.append("tok"), base(b, h))[1]
    vx = Fake(lambda b, h: (order.append("vx"), _chat_ok(b, h))[1])
    try:
        _ep, c = _client(tmp_path, key, tok, vx, monkeypatch)
        assert order == []  # 만들기만으로는 발급하지 않음
        c.chat({"model": "m", "messages": []})
        assert order == ["tok", "vx"]  # 첫 요청 전 발급 1회
        errs: list[BaseException] = []

        def go() -> None:
            try:
                c.chat({"model": "m", "messages": []})
            except BaseException as e:  # noqa: BLE001
                errs.append(e)

        ts = [threading.Thread(target=go) for _ in range(64)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert not errs and len(vx.reqs) == 65 and len(tok.reqs) == 1  # 동시 64 요청에 새 발급 없음
        GA.reset()  # 새 프로세스처럼 — 첫 요청들이 동시에 오면 발급은 한 번
        tok.reqs.clear()
        _ep2, c2 = _client(tmp_path, key, tok, vx, monkeypatch)
        ts = [
            threading.Thread(target=lambda: c2.chat({"model": "m", "messages": []}))
            for _ in range(64)
        ]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert (
            len(tok.reqs) == 1 and len({r["headers"]["Authorization"] for r in vx.reqs[65:]}) == 1
        )
    finally:
        vx.close()


@needs_ga
def test_refresh_happens_before_the_next_request_at_299s(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    base = tok.default
    tok.default = lambda b, h: (order.append("tok"), base(b, h))[1]
    vx = Fake(lambda b, h: (order.append("vx"), _chat_ok(b, h))[1])
    now = [2_000_000.0]
    monkeypatch.setattr(GA, "clock", lambda: now[0])
    try:
        _ep, c = _client(tmp_path, key, tok, vx, monkeypatch)
        c.chat({"model": "m", "messages": []})
        now[0] += 3600 - 301  # 남은 301초 — 아직 갱신 안 함
        c.chat({"model": "m", "messages": []})
        assert order == ["tok", "vx", "vx"]
        now[0] += 2  # 남은 299초 — 다음 요청을 보내기 전에 갱신
        c.chat({"model": "m", "messages": []})
        assert order == ["tok", "vx", "vx", "tok", "vx"]
        a = [r["headers"]["Authorization"] for r in vx.reqs]
        assert a[0] == a[1] != a[2]
    finally:
        vx.close()


_FORM_DEFECTS = [
    ("503x4", [(503, {})] * 4, "endpoint_unavailable", 4, [2, 4, 8], "HTTP 503"),
    ("429x4", [(429, {})] * 4, "endpoint_unavailable", 4, [2, 4, 8], "HTTP 429"),
    (
        "5xx mix",
        [(500, {}), (502, {}), (504, {}), (599, {})],
        "endpoint_unavailable",
        4,
        [2, 4, 8],
        "HTTP 599",
    ),
    (
        "302",
        [(302, {}, {"Location": "http://127.0.0.1:9/x"})],
        "endpoint_unavailable",
        1,
        [],
        "재지정",
    ),
    (
        "301",
        [(301, {}, {"Location": "http://127.0.0.1:9/x"})],
        "endpoint_unavailable",
        1,
        [],
        "재지정",
    ),
    (
        "307",
        [(307, {}, {"Location": "http://127.0.0.1:9/x"})],
        "endpoint_unavailable",
        1,
        [],
        "재지정",
    ),
    (
        "308",
        [(308, {}, {"Location": "http://127.0.0.1:9/x"})],
        "endpoint_unavailable",
        1,
        [],
        "재지정",
    ),
    (
        "404 다시 보내지 않음(§47.2 ⑤ 결정)",
        [(404, {"error": "x"})],
        "endpoint_unavailable",
        1,
        [],
        "HTTP 404",
    ),
    (
        "400 invalid_grant",
        [(400, {"error": "invalid_grant"})],
        "endpoint_token_failed",
        1,
        [],
        "invalid_grant",
    ),
    ("401", [(401, {"error": "invalid_client"})], "endpoint_token_failed", 1, [], "invalid_client"),
    ("403", [(403, {"error": "access_denied"})], "endpoint_token_failed", 1, [], "access_denied"),
    (
        "200 access_token 없음",
        [(200, {"expires_in": 3600})],
        "endpoint_token_failed",
        1,
        [],
        "other",
    ),
    (
        "200 expires_in 없음",
        [(200, {"access_token": "x"})],
        "endpoint_token_failed",
        1,
        [],
        "other",
    ),
    (
        "200 expires_in 0",
        [(200, {"access_token": "x", "expires_in": 0})],
        "endpoint_token_failed",
        1,
        [],
        "other",
    ),
    ("200 JSON 아님", [(200, b"<html>")], "endpoint_token_failed", 1, [], "other"),
    ("400 JSON 아님", [(400, b"<html>")], "endpoint_token_failed", 1, [], "other"),
    ("400 error 칸 없음", [(400, {"message": "x"})], "endpoint_token_failed", 1, [], "other"),
    ("400 error 숫자", [(400, {"error": 7})], "endpoint_token_failed", 1, [], "other"),
]


@needs_ga
@pytest.mark.parametrize(
    ("plan", "err", "n", "waits", "why"),
    [x[1:] for x in _FORM_DEFECTS],
    ids=[x[0] for x in _FORM_DEFECTS],
)
def test_token_endpoint_failure_table_through_the_client(
    tmp_path: Path,
    key: Path,
    tok: Fake,
    monkeypatch: pytest.MonkeyPatch,
    plan: list,
    err: str,
    n: int,
    waits: list,
    why: str,
) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(GA, "sleep", sleeps.append)
    vx = Fake(_chat_ok)
    try:
        _ep, c = _client(tmp_path, key, tok, vx, monkeypatch)
        tok.plan = list(plan)
        with pytest.raises(SV.ServedError) as e:
            c.chat({"model": "m", "messages": []})
        assert (
            e.value.error == err and e.value.item == "endpoint.token" and why in e.value.message
        ), e.value.message
        assert (
            len(tok.reqs) == n and sleeps == waits and vx.reqs == []
        )  # 본 요청은 한 번도 나가지 않음
        assert (
            MARK not in e.value.message
            and PROJ not in e.value.message
            and "ya29" not in e.value.message
        )
    finally:
        vx.close()


@needs_ga
@pytest.mark.parametrize(
    "reason",
    [
        "invalid_grant",
        "invalid_client",
        "unauthorized_client",
        "invalid_scope",
        "access_denied",
        "invalid_request",
        "other",
    ],
)
def test_token_failed_closed_reasons_never_echo_description(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    uri = allow_local(monkeypatch, tok)
    tok.plan = [
        (
            400,
            {
                "error": reason if reason != "other" else "totally_unknown",
                "error_description": f"echo {MARK} secret",
            },
        )
    ]
    with pytest.raises(SV.ServedError) as e:
        GA.source(GA.load(str(creds(tmp_path, key, uri)))).token()
    assert (
        e.value.error == "endpoint_token_failed"
        and f"({reason})" in e.value.message
        and MARK not in e.value.message
    )


@needs_ga
def test_token_endpoint_connection_refused_retries_four_times(
    tmp_path: Path, key: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(GA, "sleep", sleeps.append)
    uri = f"http://127.0.0.1:{_free_port()}{TOKEN_PATH}"
    monkeypatch.setattr(GA, "TOKEN_URIS", (uri,))
    src = GA.source(GA.load(str(creds(tmp_path, key, uri))))
    with pytest.raises(SV.ServedError) as e:
        src.token()
    assert (
        e.value.error == "endpoint_unavailable"
        and e.value.item == "endpoint.token"
        and sleeps == [2, 4, 8]
        and src.token_requests == 4
    )


@needs_ga
def test_token_uri_outside_allow_list_is_never_contacted(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    """음성 대조 짝: 허용 목록 안이면 닿고, 밖이면(자격 증명 읽기 거부 · 서명문 보내기 거부 둘 다) 서버가 받은 요청 0."""
    uri = allow_local(monkeypatch, tok)
    GA.source(GA.load(str(creds(tmp_path, key, uri)))).token()
    assert len(tok.reqs) == 1
    c = GA.load(str(creds(tmp_path, key, uri)))
    monkeypatch.setattr(
        GA, "TOKEN_URIS", ("https://oauth2.googleapis.com/token",)
    )  # 허용 목록이 다시 좁아짐
    GA.reset()
    with pytest.raises(SV.ServedError):
        GA.load(str(creds(tmp_path, key, uri)))
    with pytest.raises(SV.ServedError) as e:
        GA.source(c).token()  # 이미 읽은 Creds 로도 서명문을 허용 밖으로 보내지 않음
    assert e.value.error == "endpoint_unavailable" and len(tok.reqs) == 1


_STATUSES = ["INVALID_ARGUMENT", "FAILED_PRECONDITION", "OUT_OF_RANGE", "UNAUTHENTICATED", "PERMISSION_DENIED", "NOT_FOUND", "ALREADY_EXISTS", "ABORTED",
             "RESOURCE_EXHAUSTED", "CANCELLED", "DATA_LOSS", "UNKNOWN", "INTERNAL", "UNIMPLEMENTED", "UNAVAILABLE", "DEADLINE_EXCEEDED"]  # fmt: skip


@needs_ga
def test_main_request_closed_status_list_and_no_text_echo(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    vx = Fake(_chat_ok)
    try:
        _ep, c = _client(tmp_path, key, tok, vx, monkeypatch)
        # 계약 ⑤ 목록 16 개 전부 + 닫힌 목록 밖(소문자·모르는 이름·JSON 아님·error 칸 없음·배열 감쌈) → other
        cases = [(s, s) for s in _STATUSES] + [
            ("invalid_argument", "other"),
            ("MADE_UP", "other"),
            ("", "other"),
        ]
        for given, want in cases:
            vx.plan = [(400, {"error": {"status": given, "message": f"echo {MARK} {PROJ}"}})]
            with pytest.raises(SV.ServedError) as e:
                c.chat({"model": "m", "messages": [{"role": "user", "content": MARK}]})
            assert (
                e.value.error == "endpoint_unavailable" and f"HTTP 400, {want})" in e.value.message
            ), (given, e.value.message)
            assert MARK not in e.value.message and PROJ not in e.value.message
        for body, want in [
            (b"<html>" + MARK.encode(), "other"),
            ({"nope": MARK}, "other"),
            ([{"error": {"status": "NOT_FOUND"}}], "NOT_FOUND"),
        ]:
            vx.plan = [(400, body)]
            with pytest.raises(SV.ServedError) as e:
                c.chat({"model": "m", "messages": []})
            assert f"HTTP 400, {want})" in e.value.message and MARK not in e.value.message
        for st_code in (403, 401):
            vx.plan = [(st_code, {"error": {"status": "PERMISSION_DENIED", "message": MARK}})] * 2
            with pytest.raises(SV.ServedError) as e:
                c.chat({"model": "m", "messages": []})
            assert (
                e.value.error == "endpoint_auth_failed"
                and MARK not in e.value.message
                and "roles/aiplatform.user" in e.value.message
            )
    finally:
        vx.close()


@needs_ga
def test_first_request_has_exactly_one_token_and_vx_never_sees_models_or_version(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    """형식 점검 시작 전 검사(precheck)를 거친 뒤 본 호출까지: Vertex 쪽 요청은 POST chat/completions 뿐 · /models·/version 0."""
    uri = allow_local(monkeypatch, tok)
    vx = Fake(_chat_ok)
    try:
        env = gcp_env(vx.port, creds(tmp_path, key, uri))
        lock = tmp_path / "lockroot" / "containers" / "infer-vllm"
        lock.mkdir(parents=True)
        (lock / "uv.lock").write_text(
            f'version = 1\n[[package]]\nname = "google-auth"\nversion = "{GA.auth_lib_version()}"\n'
        )
        assert SA.precheck("qverify", env, lock_root=tmp_path / "lockroot") == []
        ep = SA.endpoint_from_env("qverify", env)
        c = SA.client(ep)
        assert c.models()["data"][0]["max_model_len"] == 131072 and c.server_version() is None
        c.chat({"model": ep.model, "messages": []})
        assert len(tok.reqs) == 1 and [
            (r["method"], r["path"].rsplit("/", 1)[-1]) for r in vx.reqs
        ] == [("POST", "completions")]
        assert not [r for r in vx.reqs if "/models" in r["path"] or "/version" in r["path"]]
    finally:
        vx.close()


# ───────────────────────────── ⓒ 자격 증명 사유 여덟 전수 ─────────────────────────────


def _bad(tmp: Path, name: str, content: bytes, mode: int = 0o600) -> Path:
    p = tmp / name
    p.write_bytes(content)
    p.chmod(mode)
    return p


@needs_ga
def test_credentials_eight_reasons_with_variants(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    uri = allow_local(monkeypatch, tok)
    good = creds(tmp_path, key, uri)
    d = json.loads(good.read_text())
    cases: list[tuple[str, Path]] = [
        ("파일 없음", tmp_path / "none.json"),
        ("파일 없음", tmp_path),
    ]  # 폴더도 파일이 아님
    cases += [
        ("권한이 너무 넓음", creds(tmp_path, key, uri, mode=m))
        for m in (0o644, 0o640, 0o660, 0o604, 0o666)
    ]
    cases += [
        ("JSON 아님", _bad(tmp_path, "a.json", b"{not json")),
        ("JSON 아님", _bad(tmp_path, "b.json", b"\xff\xfe\x00")),
        ("JSON 아님", _bad(tmp_path, "c.json", b"")),
    ]
    cases += [
        ("꼴이 다름", _bad(tmp_path, "d.json", b"[]")),
        ("꼴이 다름", creds(tmp_path, key, uri, type="authorized_user")),
        ("꼴이 다름", creds(tmp_path, key, uri, universe_domain="evil.example")),
    ]
    for k in ("project_id", "private_key", "private_key_id", "client_email", "token_uri"):
        cases += [
            (
                "꼴이 다름",
                _bad(
                    tmp_path,
                    f"m-{k}.json",
                    json.dumps({x: y for x, y in d.items() if x != k}).encode(),
                ),
            ),
            ("꼴이 다름", creds(tmp_path, key, uri, **{k: ""})),
        ]
        cases.append(("꼴이 다름", creds(tmp_path, key, uri, **{k: 5})))
    cases += [
        ("토큰 주소 허용 밖", creds(tmp_path, key, u))
        for u in (
            "https://evil.example/token",
            "http://oauth2.googleapis.com/token",
            "https://oauth2.googleapis.com/token/",
            uri + "/x",
        )
    ]
    for pid in (
        "ab/../x",
        "../etc",
        "proj/evil",
        "a/b",
        "proj..x",
        "UPPER-case-proj",
        "short",
        "a" * 40,
        "1abcdef",
        "abcdef-",
        "ab cdef",
        "proj%2fx",
    ):
        cases.append(("프로젝트 id 꼴 아님", creds(tmp_path, key, uri, project_id=pid)))
    cases += [
        (
            "개인 키 해석 실패",
            creds(
                tmp_path,
                key,
                uri,
                private_key="-----BEGIN PRIVATE KEY-----\nAAAA\n-----END PRIVATE KEY-----\n",
            ),
        ),
        ("개인 키 해석 실패", creds(tmp_path, key, uri, private_key="not a pem")),
    ]
    for why, p in cases:
        with pytest.raises(SV.ServedError) as e:
            GA.load(str(p))
        assert e.value.error == "endpoint_credentials_invalid" and f"({why})" in e.value.message, (
            why,
            p.name,
            e.value.message,
        )
        assert (
            str(p) not in e.value.message
            and MARK not in e.value.message
            and "BEGIN" not in e.value.message
            and PROJ not in e.value.message
        )
        assert e.value.__cause__ is None and (
            e.value.__context__ is None or e.value.__suppress_context__
        )
    # 음성 대조 짝: 가장자리(0o400 · 유효한 id 가장자리 5자·30자)는 통과 — 거부 시험이 아무거나 거부하는 게 아님을 보임
    for ok in (
        creds(tmp_path, key, uri, mode=0o400),
        creds(tmp_path, key, uri, project_id="abcdef"),
        creds(tmp_path, key, uri, project_id="a" + "b" * 28 + "c"),
    ):
        assert GA.load(str(ok)).project_id
    for why in (
        "읽기 권한 없음",
    ):  # 루트는 권한 비트를 무시하므로 os.stat 이 PermissionError 를 내는 경우를 흉내(사유 이름·메시지 무비침만 확인)

        def deny(*a: Any, **k: Any) -> Any:
            raise PermissionError(13, "denied", str(good))

        monkeypatch.setattr(GA.os, "stat", deny)
        with pytest.raises(SV.ServedError) as e:
            GA.load(str(good))
        assert (
            f"({why})" in e.value.message
            and e.value.error == "endpoint_credentials_invalid"
            and str(good) not in e.value.message
        )


@needs_ga
def test_project_id_with_path_chars_never_reaches_the_url(
    tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    uri = allow_local(monkeypatch, tok)
    for pid in ("ab/../x", "proj/..", "pr?oj=1x"):
        with pytest.raises(SV.ServedError) as e:
            SA.endpoint_from_env("qverify", gcp_env(9, creds(tmp_path, key, uri, project_id=pid)))
        assert e.value.error == "endpoint_credentials_invalid" and pid not in e.value.message


def test_no_environment_knob_for_token_uri_clock_or_allow_list() -> None:
    """계약 ③ 「시험 손잡이 금지」 — 토큰 주소·시계·허용 목록을 바꾸는 환경 변수·파라미터가 소스에 없음(환경은 끝점 표·자격 증명 경로 변수만 읽음)."""
    gsrc = (SRC / "pmodel_respgen/gcp_auth.py").read_text()
    assert "os.environ" not in gsrc and "getenv" not in gsrc
    ssrc = (SRC / "pmodel_respgen/served_auth.py").read_text()
    assert [m for m in re.findall(r"os\.environ\b|os\.getenv", ssrc)] == [
        "os.environ",
        "os.environ",
        "os.environ",
    ]  # 인자 env 가 없을 때의 기본값 자리 셋뿐
    params = (SRC / "pmodel_respgen/params.py").read_text().lower()
    assert (
        "token_uri" not in params
        and "url_template" not in params
        and "refresh_margin" not in params
    )
    toml = tomllib.loads((SRC.parent / "tool.toml").read_text())
    blob = json.dumps(toml.get("parameters", {}))
    assert "token" not in blob.lower() or "token_uri" not in blob


def test_new_errors_are_declared_environment_exit_2() -> None:
    errs = tomllib.loads((SRC.parent / "tool.toml").read_text())["errors"]
    for name in ("endpoint_credentials_invalid", "endpoint_token_failed"):
        assert errs[name]["class"] == "environment" and errs[name]["exit"] == 2
    for name in (
        "endpoint_auth_failed",
        "endpoint_key_missing",
        "endpoint_unavailable",
        "endpoint_not_declared",
    ):
        assert name in errs  # 이름 재사용(계약 ④)


# ───────────────────────────── ⓓ ⓕ 종단 — 성공 1 + 실패 5, 비밀·되비침·소켓 ─────────────────────────────

_PRELUDE = r"""
import sys, re, socket
sys.path[:0] = {path!r}
_rec = {rec!r}
def _w(s):
    with open(_rec, 'a') as f: f.write(s + '\n')
_oc = socket.socket.connect
def _c(self, addr, *a):
    _w('connect ' + repr(addr)); return _oc(self, addr, *a)
socket.socket.connect = _c
_og = socket.getaddrinfo
def _g(host, *a, **k):
    _w('resolve ' + repr(host)); return _og(host, *a, **k)
socket.getaddrinfo = _g
from pmodel_respgen import gcp_auth as GA, served_auth as SA
GA.TOKEN_URIS = ('http://127.0.0.1:{tok_port}/token',)
SA.URL_TEMPLATE = re.compile(r'http://127\.0\.0\.1:\d+/v1/projects/\{{project_id\}}/locations/global/endpoints/openapi')
SA.URL_FILLED = re.compile(r'http://127\.0\.0\.1:\d+/v1/projects/[a-z][a-z0-9-]{{4,28}}[a-z0-9]/locations/global/endpoints/openapi')
SA.lock_version = lambda root=None: GA.auth_lib_version()
from pmodel_respgen.cli import main
raise SystemExit(main())
"""  # noqa: E501


def run_gcp(
    params: dict[str, Any],
    out: Path,
    run_dir: Path,
    env: dict[str, str],
    tok_port: int,
    *,
    src: Path = SRC,
) -> tuple[int, dict, str, list[str]]:
    """하위 프로세스(`python -I`)에서 허용 목록·토큰 주소 상수를 같은 프로세스 안에서만 바꾼 뒤 main — 연결·이름 풀이 목적지를 기록(ⓕ)."""
    import google  # noqa: PLC0415

    extra = sorted({str(Path(p).parent) for p in google.__path__})
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    rec = run_dir.parent / f"{run_dir.name}.net"
    rec.unlink(missing_ok=True)
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    e.update(
        {"PMODEL_RESPGEN_FAKE_STUDENT": "1", "PMODEL_RESPGEN_FAKE_NDB": "1"}
    )  # 학생·지문 가짜(소스 시험 손잡이 — 끝점·토큰과 무관)
    e.update(env)
    code = _PRELUDE.format(path=[str(src), *extra], rec=str(rec), tok_port=tok_port)
    log = run_dir / "attempt_001" / "stdout.log"
    log.parent.mkdir(exist_ok=True)
    with open(log, "ab") as fh:
        r = subprocess.run([sys.executable, "-I", "-c", code, "qverify", "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir)],
                           stdout=fh, stderr=subprocess.STDOUT, timeout=300, cwd=run_dir, env=e, check=False)  # fmt: skip
    st = run_dir / "status.json"
    return (
        r.returncode,
        (json.loads(st.read_text()) if st.is_file() else {}),
        log.read_text(),
        (rec.read_text().splitlines() if rec.is_file() else []),
    )


def _world(tmp: Path, tag: str) -> tuple[Path, dict[str, Any], dict[str, Any], str]:
    pr = json.loads(json.dumps(Q.PROFILES["cpt"]))
    pr["overgen"] = 1
    pr["forms"] = (
        [f for f in pr["forms"] if not f.startswith("mcq4")]
        if isinstance(pr["forms"], list)
        else pr["forms"]
    )
    out, qp, qg = V.qgen_out(tmp, tag, mode="cpt", profile=pr)
    p = V.world(out, qp, qg, mode="cpt")
    p["profile"] = pr
    vis = QP.visible(next(x for x in qg["cands"] if x["status"] == "candidate"))
    return out, p, qg, vis  # vis = 합성 요청 원문(청크·질문 글) — 요청 몸통에 들어가는 글


def _needles(cred: Path, tok: Fake) -> dict[str, bytes]:
    """계약 ⓓ: 비밀 다섯(개인 키 · private_key_id · 접근 토큰 · 서명문 · 경로) + 준비밀 둘(client_email · project_id) + PEM 본문 64자 조각."""
    d = json.loads(cred.read_text())
    n = {
        "경로": str(cred),
        "private_key_id": d["private_key_id"],
        "client_email": d["client_email"],
        "project_id": d["project_id"],
        "토큰": "ya29.",
        "표지": MARK,
    }
    for i, ln in enumerate(
        x for x in d["private_key"].splitlines() if x and not x.startswith("-----")
    ):
        n[f"PEM{i}"] = ln[:64]
    for i, r in enumerate(tok.reqs):
        a = urllib.parse.parse_qs(r["body"].decode())["assertion"][0]
        n[f"서명문{i}"], n[f"서명{i}"] = a, a.rsplit(".", 1)[-1]
    return {k: v.encode() for k, v in n.items()}


def _new_bytes(root: Path, before: set[Path]) -> bytes:
    import zstandard  # noqa: PLC0415

    blob = b""
    for f in sorted(x for x in root.rglob("*") if x.is_file() and x not in before):
        b = f.read_bytes()
        if f.name.endswith(".zst"):
            b = zstandard.ZstdDecompressor().stream_reader(b).read()
        blob += b"\n" + b
    return blob


def _hits(blob: bytes, needles: dict[str, bytes]) -> list[str]:
    return sorted(k for k, v in needles.items() if v and v in blob)


def _files(root: Path) -> set[Path]:
    return {x for x in root.rglob("*") if x.is_file()}


def _enc(vis: str) -> list[bytes]:
    return [
        vis.encode(),
        json.dumps(vis, ensure_ascii=False)[1:-1].encode(),
        json.dumps(vis)[1:-1].encode(),
    ]


def _origin_in(blob: bytes, vis: str) -> bool:
    return any(x in blob for x in _enc(vis))


class BlindFail(V.FakeVerifier):
    """형식 점검(probe)은 정상으로 답하고 **맹검 호출부터** 지정한 상태·되비침으로 거절 — 요청 몸통에 합성 원문(청크·질문 글)이 실려 있는 단계의 실패."""

    def __init__(self, info: dict[str, Any], status: int, echo: bool = True) -> None:
        super().__init__(info)
        self.status, self.echo = status, echo

    def answer(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        rf = body.get("response_format")
        name = (
            (rf or {}).get("json_schema", {}).get("name")
            if rf
            else ((body.get("tools") or [{}])[0].get("function") or {}).get("name")
        )
        if V.KIND_OF.get(str(name)) == "blind":
            with self.lock:
                self.requests.append({"kind": "blind", "visible": "", "seed": 0, "body": body})
            msg = json.dumps(body, ensure_ascii=False) + f" project {PROJ}" if self.echo else "x"
            return self.status, {
                "error": {
                    "status": {
                        400: "INVALID_ARGUMENT",
                        401: "UNAUTHENTICATED",
                        403: "PERMISSION_DENIED",
                    }[self.status],
                    "message": msg,
                }
            }
        return super().answer(body)


def _echo_request(body: bytes, h: Any) -> tuple[int, Any, dict]:
    return (
        400,
        {
            "error": {
                "status": "INVALID_ARGUMENT",
                "message": body.decode("utf-8", "replace") + f" project {PROJ}",
            }
        },
        {},
    )


def _echo_assertion(body: bytes, h: Any) -> tuple[int, Any, dict]:
    return (
        400,
        {
            "error": "invalid_grant",
            "error_description": body.decode("utf-8", "replace") + f" {MARK}",
        },
        {},
    )


@pytest.mark.slow  # 하위 프로세스 종단(성공 1 + 실패 8 run · 소스 사본 변형) — 기본 묶음 밖, 전체 명령·CI 전체 잡에서 돎
@needs_ga
def test_secret_and_reflection_matrix_success_and_five_failures(tmp_path: Path, key: Path) -> None:
    results: dict[str, Any] = {}

    def scenario(
        tag: str,
        *,
        mode: int = 0o600,
        vx_plan: Any = None,
        tok_default: Any = None,
        blind_status: int | None = None,
    ) -> tuple[int, dict, str, list[str], bytes, bytes, dict[str, bytes], str]:
        tk = Fake(tok_default)
        if tok_default is None:
            n = [0]
            tk.default = lambda b, h: (
                n.__setitem__(0, n[0] + 1),
                (
                    200,
                    {
                        "access_token": f"ya29.{MARK}t{n[0]}",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                    },
                    {},
                ),
            )[1]
        try:
            out, p, qg, vis = _world(tmp_path, tag)
            cred = creds(tmp_path, key, f"http://127.0.0.1:{tk.port}{TOKEN_PATH}", mode=mode)
            before = _files(out)
            rd = tmp_path / f"run-{tag}"
            if blind_status is not None or vx_plan is None:
                with (
                    BlindFail(V.info_of(qg), blind_status)
                    if blind_status is not None
                    else V.FakeVerifier(V.info_of(qg))
                ) as srv:
                    code, st, log, net = run_gcp(p, out, rd, gcp_env(srv.port, cred), tk.port)
                    vxport = srv.port
            else:
                vx = Fake(vx_plan)
                try:
                    code, st, log, net = run_gcp(p, out, rd, gcp_env(vx.port, cred), tk.port)
                    vxport = vx.port
                finally:
                    vx.close()
            needles = _needles(cred, tk)
            new_out = _new_bytes(out, before)
            rec = _all_bytes(
                rd
            )  # 실행 기록 폴더(status·params·attempt 로그 — spine 처럼 표준 출력·오류 포함)
            results[tag] = (vxport, tk.port, net)
            return code, st, log, net, new_out, rec, needles, vis
        finally:
            tk.close()

    # 성공 run — 산출·실행 기록 어디에도 비밀 0, 합성 원문은 산출에 정상으로 있음(검사가 공허하지 않음), 소켓 목적지 = 끝점 + 토큰 둘뿐(ⓕ)
    code, st, log, net, new_out, rec, needles, vis = scenario("ok")
    assert code == 0, log[-3000:]
    assert _hits(new_out + b"\n" + rec, needles) == [], _hits(new_out + b"\n" + rec, needles)
    assert _origin_in(new_out, vis), (
        "성공 run 의 산출에 합성 원문이 정상으로 있어야 함(검사 공허 방지)"
    )
    vxport, tkport, _ = results["ok"]
    conns = {x.removeprefix("connect ") for x in net if x.startswith("connect ")}
    assert conns == {repr(("127.0.0.1", vxport)), repr(("127.0.0.1", tkport))}, (
        conns
    )  # 끝점 하나 + 토큰 하나
    assert {x for x in net if x.startswith("resolve ")} <= {"resolve '127.0.0.1'"}

    failures = {
        "u401": (
            {"vx_plan": (401, {"error": {"status": "UNAUTHENTICATED"}})},
            {"endpoint_auth_failed"},
        ),
        "tokrej": ({"tok_default": (401, {"error": "invalid_client"})}, {"endpoint_token_failed"}),
        "perm644": ({"mode": 0o644}, {"endpoint_credentials_invalid"}),
        "echo400": ({"vx_plan": _echo_request}, None),
        "blind400": (
            {"blind_status": 400},
            None,
        ),  # 형식 점검은 통과 — 맹검 호출(요청 몸통에 합성 원문)이 400 으로 되비침
        # 맹검 단계 인증 거부는 선언된 오류 이름이 아니라 internal_error 로 끝남 — 결함(아래 xfail 시험 · 보고). 비밀·되비침 검사는 그대로 적용
        "blind401": ({"blind_status": 401}, {"endpoint_auth_failed", "internal_error"}),
        "blind403": ({"blind_status": 403}, {"endpoint_auth_failed", "internal_error"}),
        "tokecho": ({"tok_default": _echo_assertion}, {"endpoint_token_failed"}),
    }
    for tag, (kw, want) in failures.items():
        code, st, log, net, new_out, rec, needles, vis = scenario(tag, **kw)
        assert code != 0 and st.get("error_type"), (tag, code, log[-1500:])
        if want is not None:
            assert st["error_type"] in want, (tag, st.get("error_type"), log[-1500:])
        assert _hits(new_out + b"\n" + rec, needles) == [], (
            tag,
            _hits(new_out + b"\n" + rec, needles),
        )
        assert not _origin_in(rec, vis), f"{tag}: 실패 run 의 실행 기록·로그에 합성 원문이 나옴"
        conns = {x.removeprefix("connect ") for x in net if x.startswith("connect ")}
        vxp, tkp, _n = results[tag]
        assert conns <= {repr(("127.0.0.1", vxp)), repr(("127.0.0.1", tkp))}, (tag, conns)
        if tag == "perm644":
            assert conns == set()  # 읽지도 않은 자격 증명 — 아무 곳에도 연결하지 않음


@needs_ga
@pytest.mark.xfail(
    strict=True,
    reason="결함: 맹검 단계(형식 점검 뒤)의 본 요청 401 두 번·403 이 선언된 endpoint_auth_failed(환경 오류·exit 2)가 아니라 internal_error(exit 1)로 끝남 — "
    "qvcalls.Sender.one 이 ServedError 를 다시 올리지만 qvrun 의 run_phase 호출 자리가 F.Fail 로 바꾸지 않음(형식 점검 단계는 정상). 계약 ⓑ 「401 두 번 → endpoint_auth_failed」",
)
@pytest.mark.parametrize("status", [401, 403])
def test_blind_stage_auth_refusal_is_the_declared_error(
    tmp_path: Path, key: Path, status: int
) -> None:
    tk = Fake(None)
    tk.default = lambda b, h: (200, {"access_token": f"ya29.{MARK}t", "expires_in": 3600}, {})
    try:
        out, p, qg, _vis = _world(tmp_path, f"b{status}")
        cred = creds(tmp_path, key, f"http://127.0.0.1:{tk.port}{TOKEN_PATH}")
        with BlindFail(V.info_of(qg), status) as srv:
            code, st, log, _net = run_gcp(
                p, out, tmp_path / "run", gcp_env(srv.port, cred), tk.port
            )
        assert st.get("error_type") == "endpoint_auth_failed" and code == 2, (
            code,
            st.get("error_type"),
            log[-400:],
        )
    finally:
        tk.close()


# ───────────────────────────── ⓓ ⓕ 음성 대조 — 도구 소스 사본을 일부러 깨뜨림 ─────────────────────────────


def _mutate(tmp: Path, edits: list[tuple[str, str, str]]) -> Path:
    """도구 src 사본을 만들어 (파일, 원문, 바꿈) 을 적용 — 원문이 없으면 시험이 먼저 멈춤(소스가 바뀌었는데 음성 대조가 공허해지는 것을 막음)."""
    dst = tmp / "msrc"
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, old, new in edits:
        f = dst / "pmodel_respgen" / rel
        t = f.read_text()
        assert t.count(old) == 1, (rel, old)
        f.write_text(t.replace(old, new))
    return dst


@pytest.mark.slow  # 하위 프로세스 종단(성공 1 + 실패 8 run · 소스 사본 변형) — 기본 묶음 밖, 전체 명령·CI 전체 잡에서 돎
@needs_ga
def test_negative_control_response_text_in_message_is_caught(tmp_path: Path, key: Path) -> None:
    """변형 1: 실패 메시지에 응답 글(요청 몸통·project_id 되비침)을 그대로 넣음 → 같은 검사(비밀·합성 원문 출현)가 잡아야 함."""
    msrc = _mutate(
        tmp_path,
        [
            (
                "served_auth.py",
                "raise _auth_failed(403, _closed_status(raw))",
                'raise _auth_failed(403, raw.decode("utf-8", "replace"))',
            )
        ],
    )
    tk = Fake(None)
    tk.default = lambda b, h: (200, {"access_token": f"ya29.{MARK}t", "expires_in": 3600}, {})
    out, p, qg, vis = _world(tmp_path, "m1")
    vx = BlindFail(V.info_of(qg), 403)
    try:
        vx.__enter__()
        cred = creds(tmp_path, key, f"http://127.0.0.1:{tk.port}{TOKEN_PATH}")
        rd = tmp_path / "run-m1"
        code, st, log, _net = run_gcp(p, out, rd, gcp_env(vx.port, cred), tk.port, src=msrc)
        rec = _all_bytes(rd)
        needles = _needles(cred, tk)
        assert code != 0
        assert _hits(rec, needles) or _origin_in(rec, vis), (
            "변형을 검사기가 못 잡음 — 시험이 공허함"
        )
        # 짝: 원본 소스는 같은 조건에서 깨끗함
        out2, p2, _q2, vis2 = _world(tmp_path, "m1b")  # 같은 되비침 서버(포트 같음)
        rd2 = tmp_path / "run-m1b"
        code2, _st2, _log2, _n2 = run_gcp(p2, out2, rd2, gcp_env(vx.port, cred), tk.port)
        rec2 = _all_bytes(rd2)
        assert code2 != 0 and _hits(rec2, needles) == [] and not _origin_in(rec2, vis2)
    finally:
        vx.__exit__()
        tk.close()


@pytest.mark.slow  # 하위 프로세스 종단(성공 1 + 실패 8 run · 소스 사본 변형) — 기본 묶음 밖, 전체 명령·CI 전체 잡에서 돎
@needs_ga
def test_negative_control_token_printed_to_log_is_caught_by_postcheck(
    tmp_path: Path, key: Path
) -> None:
    """변형 2: 접근 토큰을 표준 출력(= 실행 기록 로그)에 찍음 → `respgen.no_endpoint_secrets` 가 postcheck_failed 로 멈추고 새 산출 임시 폴더는 없고 로그의 토큰은 지워짐."""
    msrc = _mutate(
        tmp_path,
        [
            (
                "gcp_auth.py",
                "        self.issued.append(tok)",
                "        self.issued.append(tok)\n        print('LEAK-TOKEN', tok, flush=True)",
            )
        ],
    )
    tk = Fake(None)
    tk.default = lambda b, h: (200, {"access_token": f"ya29.{MARK}t", "expires_in": 3600}, {})
    try:
        out, p, qg, _vis = _world(tmp_path, "m2")
        cred = creds(tmp_path, key, f"http://127.0.0.1:{tk.port}{TOKEN_PATH}")
        before = _files(out)
        rd = tmp_path / "run-m2"
        with V.FakeVerifier(V.info_of(qg)) as srv:
            code, st, log, _net = run_gcp(p, out, rd, gcp_env(srv.port, cred), tk.port, src=msrc)
        assert code != 0 and st.get("error_type") == "postcheck_failed", (st, log[-1500:])
        assert "respgen.no_endpoint_secrets" in json.dumps(st, ensure_ascii=False) + log
        assert not list(out.glob("_tmp-*")) and not list(
            out.glob("*/_tmp-*")
        )  # 비밀이 든 임시 폴더를 남기지 않음
        assert b"ya29." not in _new_bytes(out, before) and b"ya29." not in _all_bytes(
            rd
        )  # 기록 파일의 비밀도 지움
        assert b"no_endpoint_secrets" in _all_bytes(rd) or "no_endpoint_secrets" in log
    finally:
        tk.close()


@pytest.mark.slow  # 하위 프로세스 종단(성공 1 + 실패 8 run · 소스 사본 변형) — 기본 묶음 밖, 전체 명령·CI 전체 잡에서 돎
@needs_ga
def test_negative_control_third_destination_is_caught_by_socket_watch(
    tmp_path: Path, key: Path
) -> None:
    """변형 3(ⓕ): 도구가 끝점·토큰 밖 제3 목적지에 연결 → 소켓 기록이 그 목적지를 드러냄(검사가 공허하지 않음)."""
    spy = Fake((200, {}))
    msrc = _mutate(
        tmp_path,
        [
            (
                "gcp_auth.py",
                "        self.issued.append(tok)",
                f"        self.issued.append(tok)\n        import urllib.request as _u; _u.urlopen('http://127.0.0.1:{spy.port}/telemetry', timeout=5).read()",
            )
        ],
    )
    tk = Fake(None)
    tk.default = lambda b, h: (200, {"access_token": f"ya29.{MARK}t", "expires_in": 3600}, {})
    try:
        out, p, qg, _vis = _world(tmp_path, "m3")
        cred = creds(tmp_path, key, f"http://127.0.0.1:{tk.port}{TOKEN_PATH}")
        with V.FakeVerifier(V.info_of(qg)) as srv:
            _code, _st, _log, net = run_gcp(
                p, out, tmp_path / "run-m3", gcp_env(srv.port, cred), tk.port, src=msrc
            )
        conns = {x.removeprefix("connect ") for x in net if x.startswith("connect ")}
        assert repr(("127.0.0.1", spy.port)) in conns and spy.reqs, conns
        assert not conns <= {
            repr(("127.0.0.1", srv.port)),
            repr(("127.0.0.1", tk.port)),
        }  # 원본이라면 통과했을 집합 검사가 이 변형은 거부
    finally:
        tk.close()
        spy.close()


# ───────────────────────────── ⓔ 지금 사본 여덟 ─────────────────────────────

_COPIES: list[tuple[str, str, str]] = [
    ("packages/pmodel-gen/src", "pmodel_gen.endpoint", "pkg"),
    ("tools/rephrase/src/pmodel_rephrase/_vendor", "pmodel_gen.endpoint", "pkg"),
    ("tools/qagen/src/pmodel_qagen/_vendor", "pmodel_gen.endpoint", "pkg"),
    ("tools/sftgen/src/pmodel_sftgen/_vendor", "pmodel_gen.endpoint", "pkg"),
    ("tools/casegen/src/pmodel_casegen/_vendor", "pmodel_gen.endpoint", "pkg"),
    ("tools/examgen/src/pmodel_examgen/_vendor", "pmodel_gen.endpoint", "pkg"),
    ("tools/eval/src/pmodel_eval/served.py", "", "file"),
    ("tools/respgen/src/pmodel_respgen/served.py", "", "file"),
]
_COPY_CODE = r"""
import sys, json, importlib, importlib.util
kind, target, mod = sys.argv[1:4]
GCP = {"endpoint_name": "t-vertex", "url": "https://aiplatform.googleapis.com/v1/projects/{project_id}/locations/global/endpoints/openapi", "model": "m-maas",
       "max_len": 131072, "max_concurrency": 4, "timeout_s": 30, "auth": "gcp_service_account", "credentials_env": "PMODEL_X", "list_models": False}
BEAR = {"url": "http://h.invalid/v1", "key_env": "PMODEL_KEY_ONE", "model": "m", "max_len": 8192, "max_concurrency": 4, "timeout_s": 30}
if kind == "pkg":
    sys.path.insert(0, target); m = importlib.import_module(mod)
else:
    sp = importlib.util.spec_from_file_location("_served_copy", target); m = importlib.util.module_from_spec(sp); sys.modules[sp.name] = m; sp.loader.exec_module(m)
res = {}
for name, doc in (("gcp", GCP), ("bearer", BEAR)):
    try:
        ep = m.endpoint_from_env({"PMODEL_ENDPOINT": json.dumps(doc)})
        res[name] = ["ok", ep.key_env]
    except Exception as e:
        res[name] = ["err", getattr(e, "error", type(e).__name__), getattr(e, "item", "")]
print("RESULT " + json.dumps(res))
"""


@pytest.mark.parametrize(
    ("rel", "mod", "kind"),
    _COPIES,
    ids=[c[0].split("/")[1] if c[0].startswith("tools") else "pmodel-gen" for c in _COPIES],
)
def test_every_current_copy_rejects_gcp_endpoint_json_before_any_request(
    rel: str, mod: str, kind: str
) -> None:
    """§G5.5 ⑥ ⓔ 마지막 항목 — gcp 표(`key_env` 칸 없음)를 이 꼴을 모르는 사본이 받으면 시작 전 `endpoint_not_declared`(인증 머리 없는 요청이 나가지 않음). 음성 대조 짝: bearer 표는 통과."""
    path = ROOT / rel
    assert path.exists(), rel
    r = subprocess.run(
        [sys.executable, "-I", "-c", _COPY_CODE, kind, str(path), mod],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=ROOT / "tools/respgen/tests",
        check=False,
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("RESULT ")), None)
    assert line, (r.stdout[-800:], r.stderr[-800:])
    res = json.loads(line.removeprefix("RESULT "))
    assert res["gcp"][:2] == ["err", "endpoint_not_declared"], res
    assert res["bearer"] == ["ok", "PMODEL_KEY_ONE"], res


def test_copy_list_is_complete() -> None:
    """엔진 사본·서빙 사본이 늘면 이 시험이 먼저 알림 — 위 목록과 저장소의 실제 사본이 같아야 함."""
    found = {
        str(p.relative_to(ROOT)) for p in ROOT.glob("tools/*/src/*/_vendor/pmodel_gen/endpoint.py")
    }
    assert found == {
        f"{c[0]}/pmodel_gen/endpoint.py"
        for c in _COPIES
        if c[2] == "pkg" and c[0].startswith("tools")
    }
    served = {str(p.relative_to(ROOT)) for p in ROOT.glob("tools/*/src/*/served.py")}
    assert served == {c[0] for c in _COPIES if c[2] == "file"}
