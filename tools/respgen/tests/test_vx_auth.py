# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, N806, SLF001, S603, S607 — assert, 긴 기대 글, 모듈 별칭, 같은 회차 모듈 내부, 시험 안 openssl 호출
"""R-vx(respgen.md §35.34 · generation-common.md §G5.5) 구현자 최소 시험 — 가짜 토큰 끝점·가짜 Vertex 끝점(로컬 HTTP)만, 실제 자격 증명·구글 주소 없음.
계약 오라클 전체(§G5.5 ⑥ ⓐ~ⓕ)·음성 대조 확장은 test-engineer 몫. google-auth 가 없는 인터프리터에서는 건너뜀(gcp 쪽만 — qv-compare·bearer 불변은 돎).

자격 증명 사유 · 서명문(JWT) 머리·본문·서명(openssl 공개 키 검증) · 발급 1회(동시 64) · 만료 299초 전 갱신 · 토큰 503 넷 = 시도 4 · 토큰 400 사유 ·
재지정 거부 · 본 요청 401 한 번 갱신 · 401 두 번 · 403 · 400 되비침 없음 · /models 안 부름 · 명령 거름(selfrw 거부) · bearer 길 바이트 그대로 ·
재개 표지 · 비밀 검사기 음성 대조 · gcp qverify 종단(머리 칸 · 비용 줄 transport · 비밀 0) · qv-compare 뒤바뀜 셈.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import qgen_fx as Q
import qverify_fx as V
from pmodel_respgen import gcp_auth as GA
from pmodel_respgen import qvcompare as QVC
from pmodel_respgen import qvprompt as QP
from pmodel_respgen import served as SV
from pmodel_respgen import served_auth as SA

ROOT = Path(__file__).resolve().parents[3]
SRC = Path(__file__).resolve().parents[1] / "src"
HAVE_GA = True
try:
    import google.auth.crypt  # noqa: F401
except ImportError:  # pragma: no cover — 실행 이미지(infer-vllm)에는 잠금으로 들어감
    HAVE_GA = False
needs_ga = pytest.mark.skipif(not HAVE_GA, reason="google-auth 없음 — gcp 쪽 시험은 실행 이미지 인터프리터에서")

MARK = "VXMARK7q"  # 비밀·준비밀에 박는 고유 표지


# ───────────────────────────── 가짜 서버 ─────────────────────────────


class Fake:
    """로컬 HTTP — plan(앞에서부터 꺼냄, 비면 default)으로 (상태, 몸통, 머리) 응답 · 요청 기록."""

    def __init__(self, default: Any) -> None:
        self.default, self.plan, self.reqs = default, [], []
        self.lock = threading.Lock()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                return None

            def _do(self) -> None:
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else b""
                with outer.lock:
                    outer.reqs.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body})
                    r = outer.plan.pop(0) if outer.plan else outer.default
                res = tuple(r(body, self.headers) if callable(r) else r)
                st, doc, hd = res if len(res) == 3 else (*res, {})
                data = doc if isinstance(doc, bytes) else json.dumps(doc).encode()
                self.send_response(st)
                for k, v in dict(hd or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = _do  # noqa: N815 — http.server 처리기 이름

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def _tok_ok(i: list[int]) -> Any:
    def f(body: bytes, h: Any) -> tuple[int, Any, dict]:
        i[0] += 1
        return 200, {"access_token": f"ya29.{MARK}tok{i[0]}", "expires_in": 3600, "token_type": "Bearer"}, {}

    return f


@pytest.fixture
def key(tmp_path: Path) -> Path:
    if shutil.which("openssl") is None:  # pragma: no cover
        pytest.skip("openssl 없음")
    k = tmp_path / "k.pem"
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", str(k)], check=True, capture_output=True)
    return k


@pytest.fixture
def tok() -> Iterator[Fake]:
    t = Fake(None)
    t.default = _tok_ok([0])
    yield t
    t.close()


@pytest.fixture(autouse=True)
def _iso(monkeypatch: pytest.MonkeyPatch) -> None:
    GA.reset()
    monkeypatch.setattr(GA, "sleep", lambda s: None)


def creds(tmp: Path, key: Path, uri: str, mode: int = 0o600, **over: Any) -> Path:
    d = {"type": "service_account", "project_id": "vx-proj-mark7", "private_key_id": f"kid{MARK}0123456789",
         "private_key": key.read_text(), "client_email": f"sa-{MARK}@vx-proj-mark7.iam.gserviceaccount.com", "token_uri": uri,
         "universe_domain": "googleapis.com"}  # fmt: skip
    d.update(over)
    p = tmp / f"sa-{len(list(tmp.glob('sa-*')))}.json"
    p.write_text(json.dumps(d))
    p.chmod(mode)
    return p


def allow_local(monkeypatch: pytest.MonkeyPatch, tok: Fake) -> str:
    uri = f"http://127.0.0.1:{tok.port}/token"
    monkeypatch.setattr(GA, "TOKEN_URIS", (uri,))
    monkeypatch.setattr(SA, "URL_TEMPLATE", re.compile(r"http://127\.0\.0\.1:\d+/v1/projects/\{project_id\}/locations/global/endpoints/openapi"))
    monkeypatch.setattr(SA, "URL_FILLED", re.compile(r"http://127\.0\.0\.1:\d+/v1/projects/[a-z][a-z0-9-]{4,28}[a-z0-9]/locations/global/endpoints/openapi"))
    return uri


def gcp_env(port: int, cred: Path, **over: Any) -> dict[str, str]:
    ep = {"endpoint_name": "fx-oss-vertex", "url": f"http://127.0.0.1:{port}/v1/projects/{{project_id}}/locations/global/endpoints/openapi",
          "model": "fx/oss-120b-maas", "max_len": 131072, "max_concurrency": 4, "timeout_s": 30, "auth": "gcp_service_account",
          "credentials_env": "PMODEL_GCP_FX", "list_models": False, "serves_repo": V.SERVED}  # fmt: skip
    ep.update(over)
    return {"PMODEL_ENDPOINT": json.dumps(ep), "PMODEL_GCP_FX": str(cred)}


# ───────────────────────────── 자격 증명 · 서명문 · 발급 ─────────────────────────────


@needs_ga
def test_load_reasons(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    uri = allow_local(monkeypatch, tok)
    cases = {
        "파일 없음": tmp_path / "none.json",
        "권한이 너무 넓음": creds(tmp_path, key, uri, mode=0o644),
        "꼴이 다름": creds(tmp_path, key, uri, type="authorized_user"),
        "토큰 주소 허용 밖": creds(tmp_path, key, "https://evil.example/token"),
        "프로젝트 id 꼴 아님": creds(tmp_path, key, uri, project_id="ab/../x"),
        "개인 키 해석 실패": creds(tmp_path, key, uri, private_key="-----BEGIN PRIVATE KEY-----\nAAAA\n-----END PRIVATE KEY-----\n"),
    }
    bad = tmp_path / "notjson.json"
    bad.write_text("{not json")
    bad.chmod(0o600)
    cases["JSON 아님"] = bad
    for why, p in cases.items():
        with pytest.raises(SV.ServedError) as e:
            GA.load(str(p))
        assert e.value.error == "endpoint_credentials_invalid" and why in e.value.message
        assert str(p) not in e.value.message and MARK not in e.value.message
        assert e.value.__cause__ is None and (e.value.__context__ is None or e.value.__suppress_context__)


@needs_ga
def test_assertion_signed_and_single_flight(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    uri = allow_local(monkeypatch, tok)
    c = GA.load(str(creds(tmp_path, key, uri)))
    assert MARK not in repr(c) and MARK not in str(c)
    src = GA.source(c)
    got: list[str] = []
    ts = [threading.Thread(target=lambda: got.append(src.token())) for _ in range(64)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(tok.reqs) == 1 and len(set(got)) == 1  # 동시 64 요청에 발급 1회
    form = dict(x.split("=", 1) for x in tok.reqs[0]["body"].decode().split("&"))
    jwt = form["assertion"]
    h, p, s = jwt.split(".")
    head = json.loads(GA.b64url_decode(h))
    pay = json.loads(GA.b64url_decode(p))
    assert head["alg"] == "RS256" and head["kid"] == c.private_key_id
    assert pay["iss"] == c.client_email and pay["aud"] == uri and pay["scope"] == "https://www.googleapis.com/auth/cloud-platform"
    assert pay["exp"] - pay["iat"] == 3600
    pub, msg, sig = tmp_path / "pub.pem", tmp_path / "m", tmp_path / "s"
    subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-out", str(pub)], check=True, capture_output=True)
    msg.write_bytes(f"{h}.{p}".encode())
    sig.write_bytes(GA.b64url_decode(s))
    v = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(sig), str(msg)], capture_output=True, text=True)
    assert v.returncode == 0 and "Verified OK" in v.stdout


@needs_ga
def test_refresh_margin(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    uri = allow_local(monkeypatch, tok)
    now = [1_000_000.0]
    monkeypatch.setattr(GA, "clock", lambda: now[0])
    src = GA.source(GA.load(str(creds(tmp_path, key, uri))))
    t1 = src.token()
    now[0] += 3600 - 301
    assert src.token() == t1 and len(tok.reqs) == 1
    now[0] += 2  # 남은 수명 299초
    assert src.token() != t1 and len(tok.reqs) == 2


@needs_ga
@pytest.mark.parametrize(("plan", "err", "n", "why"), [
    ([(503, {"error": "x"})] * 4, "endpoint_unavailable", 4, "HTTP 503"),
    ([(400, {"error": "invalid_grant", "error_description": f"echo {MARK}"})], "endpoint_token_failed", 1, "invalid_grant"),
    ([(400, {"error": "weird", "error_description": MARK})], "endpoint_token_failed", 1, "other"),
])
def test_token_endpoint_failures(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch, plan: list, err: str, n: int, why: str) -> None:
    uri = allow_local(monkeypatch, tok)
    tok.plan = list(plan)
    src = GA.source(GA.load(str(creds(tmp_path, key, uri))))
    with pytest.raises(SV.ServedError) as e:
        src.token()
    assert e.value.error == err and why in e.value.message and e.value.item == "endpoint.token"
    assert len(tok.reqs) == n and MARK not in e.value.message


@needs_ga
def test_token_redirect_not_followed(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    uri = allow_local(monkeypatch, tok)
    other = Fake((200, {"access_token": "stolen", "expires_in": 3600}))
    try:
        tok.plan = [(302, {}, {"Location": f"http://127.0.0.1:{other.port}/token"})]
        src = GA.source(GA.load(str(creds(tmp_path, key, uri))))
        with pytest.raises(SV.ServedError) as e:
            src.token()
        assert e.value.error == "endpoint_unavailable" and other.reqs == []
    finally:
        other.close()


# ───────────────────────────── 본 요청 ─────────────────────────────


def _chat_ok(body: bytes, h: Any) -> tuple[int, Any, dict]:
    return 200, {"choices": [{"index": 0, "message": {"content": "{}", "reasoning_content": "r"}, "finish_reason": "stop"}], "usage": {}}, {}


@needs_ga
def test_client_auth_and_closed_errors(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    allow_local(monkeypatch, tok)
    vx = Fake(_chat_ok)
    try:
        env = gcp_env(vx.port, creds(tmp_path, key, f"http://127.0.0.1:{tok.port}/token"))
        ep = SA.endpoint_from_env("qverify", env)
        assert isinstance(ep, SA.GcpEndpoint) and "vx-proj-mark7" not in repr(ep)
        c = SA.client(ep)
        c.sleep = lambda s: None
        assert c.models() == {"data": [{"id": "fx/oss-120b-maas", "max_model_len": 131072}]} and c.server_version() is None
        vx.plan = [(401, {"error": {"status": "UNAUTHENTICATED"}}), _chat_ok]
        r = c.chat({"model": ep.model, "messages": []})
        assert r.tries == 1 and len(tok.reqs) == 2  # 401 한 번 → 새 발급 → 같은 요청 한 번
        auth = [x["headers"].get("Authorization") for x in vx.reqs]
        assert auth[0] != auth[1] and all(a.startswith(f"Bearer ya29.{MARK}") for a in auth)
        assert vx.reqs[0]["path"] == "/v1/projects/vx-proj-mark7/locations/global/endpoints/openapi/chat/completions"
        vx.plan = [(401, {}), (401, {})]
        with pytest.raises(SV.ServedError) as e:
            c.chat({"model": ep.model, "messages": []})
        assert e.value.error == "endpoint_auth_failed"
        n_tok = len(tok.reqs)
        vx.plan = [(403, {"error": {"status": "PERMISSION_DENIED", "message": MARK}})]
        with pytest.raises(SV.ServedError) as e:
            c.chat({"model": ep.model, "messages": []})
        assert e.value.error == "endpoint_auth_failed" and "PERMISSION_DENIED" in e.value.message and len(tok.reqs) == n_tok
        vx.plan = [(400, {"error": {"status": "INVALID_ARGUMENT", "message": f"bad request echo {MARK} vx-proj-mark7"}})]
        with pytest.raises(SV.ServedError) as e:
            c.chat({"model": ep.model, "messages": [{"role": "user", "content": MARK}]})
        assert e.value.error == "endpoint_unavailable" and "INVALID_ARGUMENT" in e.value.message
        assert MARK not in e.value.message and "vx-proj-mark7" not in e.value.message
        other = Fake(_chat_ok)
        try:
            vx.plan = [(307, {}, {"Location": f"http://127.0.0.1:{other.port}/x"})]
            with pytest.raises(SV.ServedError) as e:
                c.chat({"model": ep.model, "messages": []})
            assert e.value.error == "endpoint_unavailable" and other.reqs == []
        finally:
            other.close()
        vx.plan = [(503, {})] * 4
        with pytest.raises(SV.ServedError):
            c.chat({"model": ep.model, "messages": []})
        assert c.tally.n["n_5xx"] == 4 and c.tally.n["n_exhausted"] == 1 and c.tally.n["n_4xx"] == 1
        assert all(x["method"] == "POST" for x in vx.reqs)  # /models·/version 을 부르지 않음
    finally:
        vx.close()


@needs_ga
def test_routing_and_precheck(tmp_path: Path, key: Path, tok: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    allow_local(monkeypatch, tok)
    cred = creds(tmp_path, key, f"http://127.0.0.1:{tok.port}/token")
    env = gcp_env(9, cred)
    for cmd in ("selfrw", "selfgen", "rewrite"):
        with pytest.raises(SV.ServedError) as e:
            SA.endpoint_from_env(cmd, env)
        assert e.value.error == "endpoint_not_declared" and "검증 호출에만" in e.value.message
    with pytest.raises(SV.ServedError) as e:
        SA.endpoint_from_env("qverify", gcp_env(9, cred, list_models=True))
    assert e.value.error == "endpoint_not_declared"
    with pytest.raises(SV.ServedError) as e:
        SA.endpoint_from_env("qverify", gcp_env(9, cred, url="https://evil.example/v1/projects/{project_id}/locations/global/endpoints/openapi"))
    assert e.value.error == "endpoint_not_declared" and "evil" not in e.value.message
    with pytest.raises(SV.ServedError) as e:
        SA.endpoint_from_env("qanswer", {**env, "PMODEL_GCP_FX": ""})
    assert e.value.error == "endpoint_key_missing"
    lock = tmp_path / "lockroot" / "containers" / "infer-vllm"
    lock.mkdir(parents=True)
    (lock / "uv.lock").write_text(f'version = 1\n[[package]]\nname = "google-auth"\nversion = "{GA.auth_lib_version()}"\n')
    assert SA.precheck("qverify", env, lock_root=tmp_path / "lockroot") == [] and len(tok.reqs) == 1  # 시작 전 발급 한 번
    (lock / "uv.lock").write_text('version = 1\n[[package]]\nname = "google-auth"\nversion = "0.0.1"\n')
    got = SA.precheck("qverify", env, lock_root=tmp_path / "lockroot")
    assert [x[:2] for x in got] == [("endpoint.auth_lib", "engine_version_mismatch")]


def test_bearer_path_unchanged() -> None:
    env = V.env(9)
    assert SA.endpoint_from_env("qverify", env) == SV.endpoint_from_env(env)
    assert type(SA.client(SV.endpoint_from_env(env))) is SV.Client
    assert SA.served_extra(SV.endpoint_from_env(env)) == {}
    assert SA.endpoint_from_env("selfrw", env) == SV.endpoint_from_env(env)


def test_guard_partial(tmp_path: Path) -> None:
    ep = SV.endpoint_from_env(V.env(9))
    part = tmp_path / "p"
    (part / "gen").mkdir(parents=True)
    (part / "claim").mkdir()
    (part / "claim" / "chunk_000000.jsonl.zst").write_bytes(b"x")
    assert SA.guard_partial(part, ep, keep=("gen",)) is True  # 표지 없음(이 규칙 전 부분 산출) → 이어 받지 않음
    assert (part / "gen").is_dir() and not (part / "claim").exists()
    (part / "claim").mkdir()
    assert SA.guard_partial(part, ep, keep=("gen",)) is False and (part / "claim").is_dir()  # 같은 표지 → 그대로
    other = SV.Endpoint(url=ep.url, key_env=ep.key_env, model="other", max_len=ep.max_len)
    assert SA.guard_partial(part, other) is True and not (part / "gen").exists()


def test_secret_scan_negative_control(tmp_path: Path) -> None:
    import zstandard  # noqa: PLC0415

    tmpd, rd = tmp_path / "_tmp-x", tmp_path / "run"
    (tmpd / "records").mkdir(parents=True)
    (rd / "attempt_001").mkdir(parents=True)
    (tmpd / "records" / "s.jsonl.zst").write_bytes(zstandard.ZstdCompressor().compress(f"tok ya29.{MARK}abc".encode()))
    (rd / "attempt_001" / "stdout.log").write_text(f"line {MARK}secretpath\n")
    vals = [("접근 토큰", f"ya29.{MARK}abc"), ("자격 증명 경로", f"{MARK}secretpath")]
    hits = SA.secret_hits([tmpd, rd], vals)
    assert {(h[0].name, h[1]) for h in hits} == {("s.jsonl.zst", "접근 토큰"), ("stdout.log", "자격 증명 경로")}
    SA.scrub(hits, [tmpd])
    assert not tmpd.exists() and MARK not in (rd / "attempt_001" / "stdout.log").read_text()
    assert SA.secret_hits([tmp_path], vals) == []


# ───────────────────────────── 종단: gcp qverify ─────────────────────────────


def _run_gcp(params: dict[str, Any], out: Path, run_dir: Path, env: dict[str, str], tok_port: int) -> tuple[int, dict, str]:
    """하위 프로세스 안에서 허용 목록·토큰 주소 상수를 바꾼 뒤 main(시험 손잡이 금지 규칙 — 같은 프로세스 안에서만 바꿈)."""
    import google  # noqa: PLC0415

    extra = sorted({str(Path(p).parent) for p in google.__path__})
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    e.update(env)
    code = (
        f"import sys, re; sys.path[:0] = {[str(SRC), *extra]!r}\n"
        "from pmodel_respgen import gcp_auth as GA, served_auth as SA\n"
        f"GA.TOKEN_URIS = ('http://127.0.0.1:{tok_port}/token',)\n"
        r"SA.URL_TEMPLATE = re.compile(r'http://127\.0\.0\.1:\d+/v1/projects/\{project_id\}/locations/global/endpoints/openapi')" "\n"
        r"SA.URL_FILLED = re.compile(r'http://127\.0\.0\.1:\d+/v1/projects/[a-z][a-z0-9-]{4,28}[a-z0-9]/locations/global/endpoints/openapi')" "\n"
        "SA.lock_version = lambda root=None: GA.auth_lib_version()\n"
        "from pmodel_respgen.cli import main\nraise SystemExit(main())\n"
    )
    log = run_dir / "attempt_001" / "stdout.log"  # spine 처럼 표준 출력·오류를 실행 기록 파일로 바로 받음(도구 사후 검사가 그 파일도 봄)
    log.parent.mkdir(exist_ok=True)
    with open(log, "ab") as fh:
        r = subprocess.run([sys.executable, "-I", "-c", code, "qverify", "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir)],
                           stdout=fh, stderr=subprocess.STDOUT, timeout=300, cwd=run_dir, env=e, check=False)  # fmt: skip
    st = run_dir / "status.json"
    return r.returncode, (json.loads(st.read_text()) if st.is_file() else {}), log.read_text()


def _all_bytes(*roots: Path) -> bytes:
    import zstandard  # noqa: PLC0415

    out = b""
    for root in roots:
        for f in sorted(x for x in root.rglob("*") if x.is_file()):
            b = f.read_bytes()
            if f.name.endswith(".zst"):
                b = zstandard.ZstdDecompressor().stream_reader(b).read()
            out += b
    return out


@needs_ga
def test_gcp_qverify_end_to_end(tmp_path: Path, key: Path, tok: Fake) -> None:
    pr = json.loads(json.dumps(Q.PROFILES["cpt"]))
    pr["overgen"] = 1
    pr["forms"] = [f for f in pr["forms"] if not f.startswith("mcq4")] if isinstance(pr["forms"], list) else pr["forms"]
    out, qp, qg = V.qgen_out(tmp_path, "g", mode="cpt", profile=pr)
    p = V.world(out, qp, qg, mode="cpt")
    p["profile"] = pr
    cred = creds(tmp_path, key, f"http://127.0.0.1:{tok.port}/token")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        env = {**gcp_env(srv.port, cred), "PMODEL_RESPGEN_FAKE_STUDENT": "1", "PMODEL_RESPGEN_FAKE_NDB": "1"}
        code, st, log = _run_gcp(p, out, tmp_path / "run", env, tok.port)
    assert code == 0, log[-3000:]
    r = V.read(out, st)
    sv = r["header"]["verifier"]["served"]
    assert sv["auth"] == "gcp_service_account" and sv["models_source"] == "declared" and len(sv["endpoint_fp"]) == 16
    assert sv["auth_lib"].startswith("google-auth-") and sv["endpoint_model"] == "fx/oss-120b-maas"
    assert r["header"]["verifier"]["name"] == "fx-oss" and r["header"]["verifier"]["served_model"] == "fx/oss-120b-maas"
    cost = [json.loads(x)["respgen.attempt_cost"] for x in log.splitlines() if x.startswith('{"respgen.attempt_cost"')]
    assert cost and set(cost[-1]["transport"]) >= {"n_429", "n_5xx", "n_connect", "n_exhausted"}
    blob = _all_bytes(out, tmp_path / "run")
    for s in (MARK.encode(), b"vx-proj-mark7", str(cred).encode(), b"ya29."):
        assert s not in blob, s
    assert len(tok.reqs) >= 1


# ───────────────────────────── qv-compare ─────────────────────────────


def test_qv_compare_counts_flips(tmp_path: Path) -> None:
    pr = json.loads(json.dumps(Q.PROFILES["cpt"]))
    pr["overgen"] = 1
    pr["forms"] = [f for f in pr["forms"] if not f.startswith("mcq4")] if isinstance(pr["forms"], list) else pr["forms"]
    out, qp, qg = V.qgen_out(tmp_path, "c", mode="cpt", profile=pr)
    p = V.world(out, qp, qg, mode="cpt")
    p["profile"] = pr
    out_b, out_c = tmp_path / "outb", tmp_path / "outc"
    shutil.copytree(out, out_b)
    shutil.copytree(out, out_c)
    info = V.info_of(qg)
    vis: dict[str, list] = {}
    for x in qg["cands"]:
        if x["status"] == "candidate":
            vis.setdefault(QP.visible(x), []).append(x)
    uniq = [xs[0] for xs in vis.values() if len(xs) == 1]
    victim = uniq[0]
    with V.FakeVerifier(info) as srv:
        code, st_a, log = V.run(p, out, tmp_path / "ra", env=V.env(srv.port))
        assert code == 0, log[-2000:]
        srv.plan[("blind", QP.visible(victim), None)] = V.wrong_of(info[QP.visible(victim)])  # B 에서만 두 번 어긋남 → 채택→탈락
        code, st_b, log = V.run(p, out_b, tmp_path / "rb", env=V.env(srv.port))
        assert code == 0, log[-2000:]
        srv.plan.clear()
        pc = {**p, "verify": {**p["verify"], "seeds": [21, 22]}}  # 씨앗만 다름(자기 흔들림 짝 꼴)
        code, st_c, log = V.run(pc, out_c, tmp_path / "rc", env=V.env(srv.port))
        assert code == 0, log[-2000:]
    a, b = out / st_a["qverify"], out_b / st_b["qv_report"]  # 한쪽은 검증 문답 산출, 한쪽은 보고 산출로 줘도 짝을 찾음
    r = QVC.compare(a, b)
    assert r["flips"]["accept_to_drop"] == 1 and r["flips"]["drop_to_accept"] == 0 and r["focus_ids"] == [victim["id"]]
    assert r["fixed"] is True and r["calls"]["request_sha_differs"] == 0 and r["population"] > 0
    assert r["calls"]["blind"]["agree"] < r["calls"]["blind"]["compared"]
    same = QVC.compare(a, out / st_a["qv_report"])
    assert same["flips"]["total"] == 0 and same["calls"]["blind"]["rate"] == 1.0
    c_strict = QVC.compare(a, out_c / st_c["qverify"])
    c_loose = QVC.compare(a, out_c / st_c["qverify"], ignore_seed=True)
    assert c_strict["fixed"] is False and c_strict["calls"]["request_sha_differs"] > 0
    assert c_loose["fixed"] is True and c_loose["calls"]["seed_only_differs"] == c_strict["calls"]["request_sha_differs"]
    assert QVC.main([str(a), str(out_c / st_c["qverify"])]) == 2 and QVC.main([str(a), str(out_c / st_c["qverify"]), "--ignore-seed"]) == 0
    txt = json.dumps(r, ensure_ascii=False)
    assert QP.visible(victim)[:20] not in txt  # 글은 내지 않음


# ───────────────────────────── inspect-sheet focus_ids ─────────────────────────────


def test_inspect_sheet_focus_ids(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """focus_ids 를 주면 층마다 그 id 전부(그 밖 0) · 머리 focus_ids 칸 · 사후 검사 통과 · 모집단 밖 id·sha 다름은 시작 전 거부 · 안 주면 지금 시트 그대로."""
    import hashlib  # noqa: PLC0415

    import self_fx as SX  # noqa: PLC0415
    import test_qg_inspect as TI  # noqa: PLC0415
    from pmodel_respgen import _frame as F  # noqa: PLC0415
    from pmodel_respgen import insprun as R  # noqa: PLC0415
    from pmodel_respgen import qvleak as LK  # noqa: PLC0415

    out, sp, _p = TI._world(tmp_path)
    rep = out / sp["verify_report"]["path"].removeprefix("<output>/")
    oc = list(F.iter_shards(rep / "outcomes"))
    acc = sorted(o["id"] for o in oc if o["status"] in ("pass", "pass_split"))
    drop = sorted(o["id"] for o in oc if o["status"] == "dropped" and o.get("reason") == "blind_mismatch")
    focus = [acc[0], *drop]
    rd = tmp_path / "shf"
    rd.mkdir()
    fj = rd / "vx0.json"
    fj.write_text(json.dumps({"rule": "qv-cmp-1", "focus_ids": focus}))
    sha = hashlib.sha256(fj.read_bytes()).hexdigest()
    code, st, log = SX.run("inspect-sheet", {**sp, "focus_ids": {"path": "vx0.json", "sha256": sha}}, out, rd, env={LK.FAKE_NDB_ENV: "1"})
    assert code == 0, log[-3000:]
    sdir = out / st["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    key = json.loads((sdir / "key.json").read_text())
    assert {k["id"] for k in key["items"]} == set(focus)
    assert sh["focus_ids"] == {"rule": "qv-cmp-1", "sha256": sha, "n": len(focus)}
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")
    monkeypatch.chdir(rd)  # 다시 짓기는 집중 목록 파일을 실행 때와 같은 자리(저장소 뿌리 기준)에서 다시 읽음
    assert R.sheet_postcheck_dir(sdir, out) == []
    # 안 주면 칸 없음(지금 바이트)
    code, st0, log = SX.run("inspect-sheet", sp, out, tmp_path / "sh0", env={LK.FAKE_NDB_ENV: "1"})
    assert code == 0 and "focus_ids" not in json.loads((out / st0["insp_sheet"] / "sheet.json").read_text())
    # 거부: 모집단 밖 id · sha 다름
    fj.write_text(json.dumps({"focus_ids": ["nope-id"]}))
    sha2 = hashlib.sha256(fj.read_bytes()).hexdigest()
    code, _st, log = SX.run("inspect-sheet", {**sp, "focus_ids": {"path": "vx0.json", "sha256": sha2}}, out, rd, env={LK.FAKE_NDB_ENV: "1"})
    assert code != 0 and "params.focus_ids" in log
    code, _st, log = SX.run("inspect-sheet", {**sp, "focus_ids": {"path": "vx0.json", "sha256": sha}}, out, rd, env={LK.FAKE_NDB_ENV: "1"})
    assert code != 0 and "sha256" in log
