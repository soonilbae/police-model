# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N802, N812, S101, PLR2004, E501 — http.server 처리기 이름, 모듈 한 글자 별칭, assert, 시험 수치, 긴 줄
"""끝점 채점(engine = openai_http — docs/tools/eval.md §44, 구현 회차 EV-srv) 구현자 최소 시험 — 가짜 끝점(이 시험 프로세스의 http.server · 127.0.0.1).

합성 문항(gen_support — 질문의 ⟦X⟧ 힌트를 가짜 끝점이 읽어 「답: X」)·GPU 없음. 계약 시험·넓은 음성 대조·레시피 시험 예외는 test-engineer 몫.
다른 엔진의 바이트 불변은 기존 골든(EV-20 test_eval_forms · 생성 채점 test_eval_adapter::test_generation_bytes_unchanged_without_adapter)이 맡는다.
"""

from __future__ import annotations

import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS  # noqa: E402

sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval import checks  # noqa: E402
from pmodel_eval import genscore as G  # noqa: E402
from pmodel_eval import servedflow as SF  # noqa: E402

FX, KF, M = GS.FX, GS.KF, GS.M
KEY = "fx-eval-secret-0000"
ENTRY = {
    "repo": "fx/served", "revision": None, "kind": "instruct", "family": "qwen", "license": "Apache-2.0",
    "thinking": {"default": "on", "off_method": "template_kwarg", "off_value": "enable_thinking"},
    "chat_template_kwargs": {"enable_thinking": False},
}  # fmt: skip
HINT = re.compile(r"⟦([A-Z])⟧")
THINK_I, TRUNC_I, LONG_I = 1, 2, 3  # 문항 번호 g001(생각 칸) · g002(잘림) · g003(문맥 초과 400)


class FakeServer:
    """OpenAI 호환 가짜 끝점 — 요청을 기록하고 질문의 ⟦X⟧ 로 답함. 첫 chat 요청은 429(재요청 시험)."""

    def __init__(
        self, *, auth_fail: bool = False, model_id: str = "fx-served", first_429: bool = True
    ) -> None:
        self.requests: list[tuple[str, str, str | None, Any]] = []
        self.auth_fail, self.model_id, self.first_429 = auth_fail, model_id, first_429
        self._lock = threading.Lock()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                return None

            def _send(self, code: int, doc: Any) -> None:
                data = json.dumps(doc, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                outer.requests.append(("GET", self.path, self.headers.get("Authorization"), None))
                if outer.auth_fail:
                    return self._send(401, {"error": "no"})
                if self.path == "/version":
                    return self._send(200, {"version": "0.0.fx"})
                return self._send(
                    200, {"object": "list", "data": [{"id": outer.model_id, "max_model_len": 8192}]}
                )

            def do_POST(self) -> None:
                body = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8")
                )
                with outer._lock:
                    outer.requests.append(
                        ("POST", self.path, self.headers.get("Authorization"), body)
                    )
                    if outer.first_429:
                        outer.first_429 = False
                        return self._send(429, {"error": "busy"})
                u = body["messages"][-1]["content"]
                hint = HINT.search(u)
                text, think, fin = (
                    f"풀이 한 줄.\n답: {hint.group(1) if hint else '?'}",
                    None,
                    "stop",
                )
                if f"가상 문항 {THINK_I}:" in u:
                    think = "먼저 보기를 따져 본다."
                elif f"가상 문항 {TRUNC_I}:" in u:
                    text, fin = "풀이가 길어 끝나지 않", "length"
                elif f"가상 문항 {LONG_I}:" in u:
                    return self._send(
                        400,
                        {
                            "error": {
                                "message": "This model's maximum context length is 8192 tokens."
                            }
                        },
                    )
                msg = {"role": "assistant", "content": text, "reasoning_content": think}
                return self._send(200, {"choices": [{"index": 0, "message": msg, "finish_reason": fin}],
                                        "usage": {"prompt_tokens": 50, "completion_tokens": 9}})  # fmt: skip

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> FakeServer:
        self.t.start()
        return self

    def __exit__(self, *a: Any) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def env_for(port: int, *, url: str | None = None, key: str | None = KEY) -> dict[str, str]:
    ep = {"url": url or f"http://127.0.0.1:{port}/v1", "key_env": "PMODEL_KEY_FX", "model": "fx-served", "max_len": 8192,
          "max_concurrency": 4, "timeout_s": 30}  # fmt: skip
    e = {"PMODEL_ENDPOINT": json.dumps(ep)}
    if key:
        e["PMODEL_KEY_FX"] = key
    return e


def served_params(out: Path, suite: Path, **extra: Any) -> dict[str, Any]:
    p: dict[str, Any] = {
        "suite": FX.ref(out, suite), "model": {**ENTRY, "name": "fx-served-reg", "use": "baseline"},
        "engine": "openai_http", "scoring": ["generate_parse"], "position": "balanced_cyclic", "bootstrap_n": 200,
    }  # fmt: skip
    p.update(extra)
    return p


def run(tmp: Path, out: Path, params: dict, tag: str, env: dict, precheck_only: bool = False):
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"results": f"res-{tag}"},
        "params": params,
    }
    r = KF.run_tool("eval", "evaluate", b, out, tmp / "runs" / tag, python=Path(sys.executable), env=env,
                    extra=["--precheck-only"] if precheck_only else None)  # fmt: skip
    art = None
    if r.returncode == 0 and not precheck_only:
        art = out / KF.status(tmp / "runs" / tag, sample=params.get("limit") is not None)["results"]
    return r, art


def world(tmp: Path, n: int = 8, tier: str = "main") -> tuple[Path, Path, list[dict[str, Any]]]:
    out = tmp / "o"
    items = GS.gen_items(n)
    return out, FX.make_suite(out, tier=tier, items=items, name="suite"), items


def test_served_end_to_end(tmp_path: Path) -> None:
    out, suite, items = world(tmp_path)
    with FakeServer() as srv:
        r, art = run(tmp_path, out, served_params(out, suite), "a", env_for(srv.port))
    assert r.returncode == 0, r.stderr + r.stdout
    posts = [b for m, _p, _a, b in srv.requests if m == "POST"]
    assert len(posts) == len(items) + 1  # 문항마다 한 번 + 429 다시 보냄 한 번
    th = G.Thinking("off", "template_kwarg", "enable_thinking", {"enable_thinking": False}, None)
    want = {
        json.dumps(
            G.messages(it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]], th),
            ensure_ascii=False,
        )
        for it in items
    }
    assert {
        json.dumps(b["messages"], ensure_ascii=False) for b in posts
    } == want  # 요청 messages 바이트 = render-7 messages
    for b in posts:
        assert (b["model"], b["temperature"], b["max_tokens"], b["seed"], b["n"]) == (
            "fx-served",
            0.0,
            G.GEN_MAX_V1,
            0,
            1,
        )
        assert b["chat_template_kwargs"] == {"enable_thinking": False}
    assert all(a == f"Bearer {KEY}" for _m, _p, a, _b in srv.requests)
    rows = [json.loads(x) for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    by = {r["item_id"]: r for r in rows}
    assert [r["problem_idx"] for r in rows] == list(range(len(rows)))
    long_id = items[LONG_I]["id"]
    assert long_id not in by and len(rows) == len(items) - 1
    for it in items:
        if it["id"] == long_id:
            continue
        rr = by[it["id"]]
        assert rr["prompt"] == G.user_turn(
            it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]]
        )
        assert rr["chat_line"] is None and rr["prompt_hash"] == SF.messages_hash(
            [{"role": "user", "content": rr["prompt"]}]
        )
        assert rr["scoring_details"]["think_leak"] is (it["id"] == items[THINK_I]["id"])
        assert rr["scoring_details"]["truncated"] is (it["id"] == items[TRUNC_I]["id"])
    assert (
        by[items[0]["id"]]["reward"] == 1.0 and by[items[TRUNC_I]["id"]]["extracted_answer"] is None
    )
    bundle = json.loads((art / "bundle.json").read_text(encoding="utf-8"))
    assert (
        bundle["model_content_id"] is None
        and bundle["render"]["id"] == "render-7c"
        and bundle["render"]["chat_template_sha256"] is None
    )
    assert bundle["served"] == {"name": "fx-served-reg", "repo": "fx/served", "revision": None, "revision_verified": False,
                                "endpoint_model": "fx-served", "max_len": 8192, "engine_version": "0.0.fx"}  # fmt: skip
    assert bundle["dropped_items"] == [{"item_id": long_id, "reason": "prompt_too_long"}]
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    sm = meas["eval.served"]
    assert (sm["calls"], sm["resent"], sm["think_leak"], sm["endpoint_model"]) == (
        len(items),
        1,
        1,
        "fx-served",
    )
    assert meas["eval.ledger"]["dropped"]["prompt_too_long"] == 1
    assert [x["role"] for x in M.read_manifest(art)["parents"]] == ["suite"]
    assert checks.postcheck(art, root=out) == []
    for f in art.rglob("*"):  # url·키 글자가 산출 어디에도 없음
        if f.is_file():
            b = f.read_bytes()
            assert b"127.0.0.1" not in b and KEY.encode() not in b, f


def test_served_postcheck_negative(tmp_path: Path) -> None:
    """음성 대조 — 결과 줄 think_leak 칸을 지우면 eval.served_shape, bundle 의 model_content_id 를 채우면 results.bundle."""
    import shutil  # noqa: PLC0415

    out, suite, _items = world(tmp_path)
    with FakeServer() as srv:
        r, art = run(tmp_path, out, served_params(out, suite), "a", env_for(srv.port))
    assert r.returncode == 0, r.stderr
    p = checks.EvalParams.model_validate(
        M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    )
    bad = tmp_path / "bad"
    shutil.copytree(art, bad)
    rows = [json.loads(x) for x in (bad / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    rows[0]["scoring_details"].pop("think_leak")
    (bad / "results.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows),
        encoding="utf-8",
    )
    assert any("eval.served_shape" in x for x in checks.postcheck(bad, params=p, root=out))
    bad2 = tmp_path / "bad2"
    shutil.copytree(art, bad2)
    b = json.loads((bad2 / "bundle.json").read_text(encoding="utf-8"))
    b["model_content_id"] = "merkle:sha256:" + "0" * 64
    (bad2 / "bundle.json").write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    assert any(x.startswith("results.bundle") for x in checks.postcheck(bad2, params=p, root=out))


def test_served_precheck_negative(tmp_path: Path) -> None:
    out, suite, _items = world(tmp_path)
    model = GS.make_model(out)
    p = served_params(out, suite)
    with FakeServer() as srv:
        env = env_for(srv.port)
        cases = [
            ({**p, "model": FX.ref(out, model)}, env, "inputs.served_no_model"),
            ({**p, "scoring": ["letter_likelihood"]}, env, "params.served"),
            ({**p, "thinking": "on"}, env, "params.served"),
            ({**p, "batch_invariant": "best_effort"}, env, "params.served"),
            (
                {
                    **p,
                    "model": {
                        **ENTRY,
                        "chat_template_kwargs": {"enable_thinking": True},
                        "name": "x",
                        "use": "baseline",
                    },
                },
                env,
                "thinking_cannot_be_disabled",
            ),
            (p, env_for(srv.port, key=None), "endpoint_key_missing"),
            (p, {}, "endpoint_not_declared"),
        ]
        for i, (pp, e, word) in enumerate(cases):
            r, _ = run(tmp_path, out, pp, f"n{i}", e, precheck_only=True)
            assert r.returncode == 2 and word in r.stdout + r.stderr, (
                word,
                (r.stdout + r.stderr)[-1500:],
            )
        n_before = len(srv.requests)
        r, _ = run(
            tmp_path,
            out,
            p,
            "far",
            env_for(srv.port, url="http://10.0.0.1:8000/v1"),
            precheck_only=True,
        )
        assert (
            r.returncode == 2
            and "endpoint_not_local" in r.stdout + r.stderr
            and "10.0.0.1" not in r.stdout + r.stderr
        )
        assert len(srv.requests) == n_before  # 바깥 주소면 끝점을 부르지 않음
        r, _ = run(tmp_path, out, p, "ok", env, precheck_only=True)
        assert r.returncode == 0, r.stdout + r.stderr
    with FakeServer(model_id="other") as srv:
        r, _ = run(tmp_path, out, p, "mm", env_for(srv.port), precheck_only=True)
        assert r.returncode == 2 and "endpoint_model_mismatch" in r.stdout + r.stderr
    with FakeServer(auth_fail=True) as srv:
        r, _ = run(tmp_path, out, p, "auth", env_for(srv.port), precheck_only=True)
        assert r.returncode == 2 and "endpoint_auth_failed" in r.stdout + r.stderr
    sealed = FX.make_suite(out, tier="final_heldout", items=GS.gen_items(4), name="sealed")
    with FakeServer() as srv:
        r, _ = run(
            tmp_path,
            out,
            served_params(out, sealed),
            "sealed",
            env_for(srv.port),
            precheck_only=True,
        )
        assert (
            r.returncode == 2
            and "inputs.served_no_model" in r.stdout + r.stderr
            and "봉인" in r.stdout + r.stderr
        )
        assert [x for x in srv.requests if x[0] == "POST"] == []


def test_served_copy_same_bytes_as_respgen() -> None:
    """served.py 는 respgen 과 같은 바이트의 사본(공용 코드 자리 규칙 — 고치면 둘 다)."""
    root = HERE.parents[2]
    a = (root / "tools/eval/src/pmodel_eval/served.py").read_bytes()
    b = (root / "tools/respgen/src/pmodel_respgen/served.py").read_bytes()
    assert a == b
