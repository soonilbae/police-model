# SPDX-License-Identifier: Apache-2.0
"""§44 합성 채점. HTTP 전송 경계에서만 응답을 대신한다."""

import http.client
import io
import json
import sys
from email.message import Message
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]
import gen_support as fx
from pmodel_eval import checks, cli


@pytest.fixture
def endpoint(tmp_path, monkeypatch):
    calls = []
    state = {"failure": None, "retried": False}
    name = "fx-served"
    ep = dict(
        name=name,
        url="http://localhost:8123/v1",
        model="fx-wire",
        max_len=4096,
        max_concurrency=1,
        timeout_s=5,
        key_env="FX_CREDENTIAL",
    )
    monkeypatch.setenv("PMODEL_ENDPOINT", json.dumps(ep))
    monkeypatch.setenv("FX_CREDENTIAL", "synthetic-credential")
    for key in ("http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(key, raising=False)
        monkeypatch.delenv(key.upper(), raising=False)

    def request(conn, method, url, body=None, headers=None, **kwargs):
        conn.fx_request = (method, url, body)

    def response(conn):
        method, url, body = conn.fx_request
        status = 200
        if url.endswith("/models"):
            data = {"data": [{"id": ep["model"], "max_model_len": ep["max_len"]}]}
        elif url.endswith("/version"):
            data = {"version": "fx-version"}
        else:
            assert method == "POST" and url.endswith("/chat/completions")
            calls.append(json.loads(body))
            if state["failure"] and not state["retried"]:
                status = state["failure"]
                state["retried"] = True
            data = {
                "choices": [
                    {
                        "index": 0,
                        "message": {"content": "답: A", "reasoning_content": "합성"},
                        "finish_reason": "length",
                    }
                ],
                "usage": {"completion_tokens": 3},
            }
        result = io.BytesIO(json.dumps(data).encode())
        result.status = result.code = status
        result.reason = "합성"
        result.headers = result.msg = Message()
        result.info = lambda: result.headers
        return result

    monkeypatch.setattr(http.client.HTTPConnection, "request", request)
    monkeypatch.setattr(http.client.HTTPConnection, "getresponse", response)
    out = tmp_path / "out"
    suite = fx.FX.make_suite(out, items=fx.gen_items(2))
    params = dict(
        engine="openai_http",
        suite=fx.FX.ref(out, suite),
        scoring=["generate_parse"],
        position="balanced_cyclic",
        bootstrap_n=200,
        model=dict(
            fx.DECL_OFF_KWARG,
            kind="instruct",
            repo="fx/model",
            revision="1" * 40,
            name=name,
            use="baseline",
            chat_template_kwargs={"enable_thinking": False},
        ),
    )

    def run():
        path = tmp_path / "params.json"
        path.write_text(json.dumps({"params": params, "outputs": {"results": "fx"}}))
        run_dir = tmp_path / "run"
        run_dir.mkdir()
        code = cli.main(
            ["evaluate", "--params", str(path), "--out", str(out), "--run-dir", str(run_dir)]
        )
        return code, run_dir, out

    return run, calls, state, ep, params


def test_served_retry_and_postcheck(endpoint, monkeypatch):
    run, calls, state, _, _ = endpoint
    state["failure"] = 429
    code, run_dir, out = run()
    assert code == 0
    art = out / json.loads((run_dir / "status.json").read_text())["results"]
    assert len(calls) == 3 and calls[0] == calls[1]
    path = art / "results.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert [r["problem_idx"] for r in rows] == sorted(r["problem_idx"] for r in rows)
    assert rows[0]["prompt"] == (
        "다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오.\n\n"
        "질문: 가상 문항 0: 가상 규칙에 맞는 것은? ⟦A⟧\n"
        "A. 가상 보기 0-0\nB. 가상 보기 0-1\nC. 가상 보기 0-2\nD. 가상 보기 0-3\n\n"
        "마지막 줄에 「답: …」 꼴로 답을 적으십시오."
    )
    assert (
        rows[0]["prompt_hash"] == "c7446e5b634d1769b0a49b475bb5e9113b1372eabf47da2aaf1b8dc6253ad3c9"
    )
    assert len(rows) == 2
    for row, payload in zip(rows, calls[1:], strict=True):
        assert payload["messages"] == [{"role": "user", "content": row["prompt"]}]
        assert payload["max_tokens"] == 2048 and payload["seed"] == 0
        assert payload["chat_template_kwargs"] == {"enable_thinking": False}
        assert row["scoring_details"]["think_leak"] and row["scoring_details"]["truncated"]
        assert row["chat_line"] is None
    bundle = json.loads((art / "bundle.json").read_bytes())
    assert bundle["render"]["id"] == "render-7c" and bundle["model_content_id"] is None
    assert bundle["served"]["revision_verified"] is False
    measures = json.loads((art / "measures.json").read_bytes())["eval.served"]
    assert (
        measures["calls"],
        measures["resent"],
        measures["think_leak"],
        measures["truncated_rate"],
    ) == (2, 1, 2, 1)
    for filename in ("bundle.json", "results.jsonl", "measures.json"):
        raw = (art / filename).read_bytes()
        assert b"localhost" not in raw and b"synthetic-credential" not in raw
    assert checks.postcheck(art) == []
    rows[0]["chat_line"] = "합성 조작"
    path.chmod(0o644)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def detect():
        assert any("eval.served_shape" in issue for issue in checks.postcheck(art))

    detect()
    monkeypatch.setattr(checks, "postcheck", lambda _: [])
    with pytest.raises(AssertionError):
        detect()


@pytest.mark.parametrize("failure", ["endpoint_auth_failed"])  # 2026-12-04 D2-0983: endpoint_not_local 거부 제거(외부 끝점 허용)
def test_served_refusal(endpoint, monkeypatch, capsys, failure):
    run, calls, state, ep, _ = endpoint
    if failure == "endpoint_not_local":
        ep["url"] = "http://192.0.2.1/v1"
        monkeypatch.setenv("PMODEL_ENDPOINT", json.dumps(ep))
    else:
        state["failure"] = 401
    code, run_dir, _ = run()
    assert code != 0
    captured = capsys.readouterr()
    log = captured.out + captured.err
    assert failure in log, log
    assert len(calls) == (1 if failure == "endpoint_auth_failed" else 0)
    assert not (run_dir / "status.json").exists() or "results" not in json.loads(
        (run_dir / "status.json").read_bytes()
    )


def test_served_explicit_seed(endpoint):
    run, calls, _, _, params = endpoint
    params["seed"] = 7
    code, _, _ = run()
    assert code == 0
    assert calls and all(body["seed"] == 7 for body in calls)


@pytest.mark.parametrize("option", ["scoring", "adapter_scale", "batch_invariant"])
def test_invalid_served_parameter(endpoint, capsys, option):
    run, calls, _, _, params = endpoint
    params[option] = {
        "scoring": ["letter_likelihood"],
        "adapter_scale": 1.0,
        "batch_invariant": True,
    }[option]
    code, _, _ = run()
    assert code == 2 and "param_invalid" in capsys.readouterr().err
    assert not calls


@pytest.mark.parametrize(
    "invalid", ["final_heldout", "final_aux", "model_native", "shots", "models"]
)
def test_precheck_before_sending_items(endpoint, tmp_path, capsys, invalid):
    run, calls, _, ep, params = endpoint
    out = tmp_path / "out"
    if invalid.startswith("final_"):
        suite = fx.FX.make_suite(out, tier=invalid, items=fx.gen_items(1), name="fx-tier")
        params["suite"] = fx.FX.ref(out, suite)
    elif invalid == "models":
        ep["model"] = "fx-different"
    elif invalid == "shots":
        params[invalid] = params["suite"]
    else:
        params[invalid] = fx.FX.ref(out, fx.make_model(out))
    code, _, _ = run()
    expected = "endpoint_model_mismatch" if invalid == "models" else "input_invalid"
    assert code == 2 and expected in capsys.readouterr().err
    assert not calls


def test_local_generation_golden(tmp_path, monkeypatch):
    """끝점 구현 직전 같은 합성 입력으로 직접 잰 결과·묶음 바이트와 계측값 밖의 측정 항목."""
    import hashlib

    out = tmp_path / "out"
    suite = fx.FX.make_suite(out, items=fx.gen_items(2))
    params = fx.gen_params(out, suite, fx.make_model(out))
    path = tmp_path / "params.json"
    path.write_text(json.dumps({"params": params, "outputs": {"results": "fx"}}))
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")
    assert (
        cli.main(["evaluate", "--params", str(path), "--out", str(out), "--run-dir", str(run_dir)])
        == 0
    )
    art = out / json.loads((run_dir / "status.json").read_bytes())["results"]
    expected = {
        "results.jsonl": "187c4ca3351b9963324554984582172ced6e52554868350e08b3240a7fa9aee2",
        "bundle.json": "229b633eac2fdd03348b9bd175ce473216c57698195dbfa843e55c40da14221e",
    }
    for name, digest in expected.items():
        assert hashlib.sha256((art / name).read_bytes()).hexdigest() == digest, name
    measures = json.loads((art / "measures.json").read_bytes())
    for key in ("eval.wall_seconds", "eval.peak_rss_mb"):
        assert isinstance(measures.pop(key), (int, float))
    encoded = json.dumps(measures, sort_keys=True, ensure_ascii=False).encode()
    assert hashlib.sha256(encoded).hexdigest() == "8d3a6d42af7d826f0a2c6e25449182c2e7e88d3f22dad129dcfa912b2a521125"
