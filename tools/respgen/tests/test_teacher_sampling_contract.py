# SPDX-License-Identifier: Apache-2.0
"""§28 교사 계보와 한 번 표집의 호환 계약."""

import json

import pytest
import self_fx as fx
from pmodel_respgen import _frame as frame
from pmodel_respgen import selfchecks


def rejection(out):
    params = fx.srw_world(out)
    del params["facts_keep_min"], params["evidence"]
    params["mode"] = "rejection"
    return params


def make_student(out):
    template = "{% for m in messages %}{{ m.content }}{% endfor %}"
    return fx.X.write_artifact(
        out,
        tool="ckpt",
        name="fx-student",
        type_="checkpoint_hf",
        shards={"tokenizer": [[]]},
        jsons={
            "checkpoint.json": fx.X.checkpoint_json(repo="fx/student"),
            "tokenizer/tokenizer_config.json": {"chat_template": template},
            "tokenizer/tokenizer.json": {
                "model": {"type": "WordLevel", "vocab": {"[UNK]": 0}, "unk_token": "[UNK]"}
            },
        },
    )


def generate(tmp_path, params, tag):
    out = tmp_path / "out"
    env = {fx.FAULT_ENV: json.dumps({"article_number:law:FX1:제2조": "answer=B"})}
    code, status, log = fx.run("selfrw", params, out, tmp_path / tag, env=env)
    assert code == 0, log
    return [out / status[key] for key in ("selfrw", "srw_report")]


def test_single_sample_bytes(tmp_path):
    params = rejection(tmp_path / "out")

    def payload(tag, **over):
        records, report = generate(tmp_path, dict(params, **over), tag)
        expected_ids = [
            "merkle:sha256:426ac0a21e47aae1c95a2460cc74cbcca1c6e40312bd5af5a75faa96dce67b86",
            "merkle:sha256:90a074d9075aafb547b197c275b3a666d31ccfe9bd58ae1bd396eb87db5986be",
        ]
        assert [
            json.loads((d / "manifest.json").read_bytes())["content_id"] for d in (records, report)
        ] == expected_ids
        doc = json.loads((report / "report.json").read_bytes())
        assert "teacher" not in doc
        return [
            (report / "report.json").read_bytes(),
            *(p.read_bytes() for p in frame.shard_paths(records / "records")),
        ]

    expected = payload("default")
    assert payload("null", samples=None) == expected
    assert payload("one", samples=1) == expected


def test_student_lineage_recomputed(tmp_path, monkeypatch):
    out = tmp_path / "out"
    params = rejection(out)
    params["student"] = make_student(out)
    records, report = generate(tmp_path, params, "teacher")
    assert json.loads((report / "report.json").read_bytes())["teacher"]["mode"] == "local"
    assert selfchecks.srw_records_postcheck(records, out) == []
    (shard,) = frame.shard_paths(records / "records")
    rows = list(frame.iter_shards(records / "records"))
    accepted = [r["meta"]["selfrw"] for r in rows if r["meta"]["selfrw"].get("applied")]
    assert accepted
    for meta in accepted:
        assert meta["model"]["content_id"] == params["model"]["content_id"]
        assert meta["student"]["content_id"] == params["student"]["content_id"]
        meta["student"]["content_id"] = params["model"]["content_id"]
    shard.chmod(0o644)
    frame.write_jsonl_zst(shard, rows)

    def detect():
        assert any(
            f.item == "selfrw.student_single"
            for f in selfchecks.srw_records_postcheck(records, out)
        )

    detect()
    monkeypatch.setattr(selfchecks, "srw_records_postcheck", lambda *_: [])
    with pytest.raises(AssertionError):
        detect()


def test_served_four_samples(tmp_path, monkeypatch):
    import io
    import sys
    import urllib.request

    from pmodel_respgen import cli

    out = tmp_path / "out"
    params = rejection(out)
    del params["model"]
    params["student"] = make_student(out)
    entry = params.pop("rewriter_entry")
    del params["rewriter"], params["num_engines"]
    params.update(
        engine="openai_http",
        samples=4,
        sample_temperature=1.0,
        model=dict(
            entry, name="fx-srv", use="generator", chat_template_kwargs={"enable_thinking": False}
        ),
    )
    ep = dict(
        name="fx-srv",
        url="http://localhost:8123/v1",
        model="fx-wire",
        max_len=4096,
        max_concurrency=1,
        timeout_s=5,
        key_env="FX_CREDENTIAL",
    )
    monkeypatch.setenv("PMODEL_RESPGEN_FAKE_STUDENT", "1")
    monkeypatch.setenv("PMODEL_ENDPOINT", json.dumps(ep))
    monkeypatch.setenv("FX_CREDENTIAL", "synthetic-credential")
    for key in ("http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(key, raising=False)
        monkeypatch.delenv(key.upper(), raising=False)
    calls = []

    def reply(opener, request, *args, **kwargs):
        if request.full_url.endswith("/models"):
            data = {"data": [{"id": "fx-wire", "max_model_len": 4096}]}
        elif request.full_url.endswith("/version"):
            data = {"version": "fx"}
        else:
            assert request.full_url.endswith("/chat/completions")
            calls.append(json.loads(request.data))
            data = {
                "choices": [
                    {
                        "index": i,
                        "message": {
                            "content": f"합성 규칙에 따라 선택한 풀이 {i}입니다.\n답: B",
                            "reasoning_content": "합성" if i == 0 else "",
                        },
                        "finish_reason": "stop",
                    }
                    for i in range(4)
                ],
                "usage": {"completion_tokens": 24},
            }
        response = io.BytesIO(json.dumps(data).encode())
        response.status = 200
        return response

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", reply)
    path = tmp_path / "params.json"
    path.write_text(json.dumps({"params": params}))
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.setattr(
        sys,
        "argv",
        ["respgen", "selfrw", "--out", str(out), "--run-dir", str(run_dir), "--params", str(path)],
    )
    assert cli.main() == 0
    status = json.loads((run_dir / "status.json").read_bytes())
    rows = list(frame.iter_shards(out / status["selfrw"] / "records"))
    rec = next(r for r in rows if r["id"] == "article_number:law:FX1:제2조")
    source = next(r for r in fx.mixed_records() if r["id"] == rec["id"])
    assert any(c["messages"] == source["messages"][:1] for c in calls)
    assert all(c["n"] == 4 and c["temperature"] == 1 and c["seed"] == 0 for c in calls)
    meta = rec["meta"]["selfrw"]
    assert meta["applied"] and meta["gen"]["sample_index"] == 1 and meta["rule_ref"] == "srj-2"
    rejected = next(r for r in rows if r["id"] == "mrc_boolean:qa:fx:1")
    assert rejected["meta"]["selfrw"] == {"applied": False, "reason": "think_leak"}
    assert meta["model"]["content_id"] is None and meta["model"]["revision_verified"] is False
    assert meta["student"]["content_id"] == params["student"]["content_id"]


@pytest.mark.parametrize(
    "over", [{"samples": 0}, {"samples": 4}, {"samples": 1, "sample_temperature": 1.0}]
)
def test_invalid_sampling_pair(tmp_path, over):
    out = tmp_path / "out"
    params = rejection(out)
    params.update(over, student=make_student(out))
    code, status, log = fx.run("selfrw", params, out, tmp_path / "run")
    assert code == 2 and "param_invalid" in log
    assert "selfrw" not in status
