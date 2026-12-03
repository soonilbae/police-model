# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N802, N812, S101, PLR2004, E501 — http.server 처리기 이름, 모듈 한 글자 별칭, assert, 시험 수치
"""selfrw 교사 거부 표집(판 4 보강 2 R-tch — docs/tools/respgen.md §28) 최소 자기 시험 + 학생 없는 rejection 골든(§28.6 ⓐ).

가짜 교사(지역 — 가짜 엔진)·가짜 끝점(이 시험 프로세스의 http.server — 127.0.0.1)·가짜 학생 토크나이저(토큰 = UTF-8 바이트 — 가짜 교사의 글자 셈과 일부러 다름).
계약 시험·mix sft-overlay 받기·넓은 음성 대조는 test-engineer 몫. 여기는 「도는지」와 「잡히는지」만.
"""

from __future__ import annotations

import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import compat_golden as G
import respgen_fx as X
import self_fx as S
from pmodel_respgen import _frame as F
from pmodel_respgen import consts as K
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrules as SR
from pmodel_respgen._vendor import manifest as M

SRC = Path(__file__).resolve().parents[1] / "src"
#: R-tch 직전 HEAD(011bf68 — 판 4 보강 R-srj)의 학생 없는 rejection 값 — 재현: python tools/respgen/tests/compat_golden.py <archive>/tools/respgen/src <작업 폴더> <결과 json> --selfrj
#: (2026-12-03 두 번 재어 같음)
SRJ_GOLDEN = {
    "full": {
        "selfrw": "merkle:sha256:e9af27fa70cba918c438c61d116b2e83e96ec7f8313c940a3350c4ca3d25da44",
        "srw_report": "merkle:sha256:1999c94a0290904d9db856dd47823e36b8bb90d7b20e6c1f04a67b14d2f0ed4d",
    },
    "sample": {
        "selfrw": "merkle:sha256:5d9705322cb5c0bfa6ebedf57e26677c82b4d7f85ad1151f6efdaeda1e2a9c69",
        "srw_report": "merkle:sha256:a55b409e4902e397b4a3fe4dbc5142d0e22c2ab4a27e60f9f5dbab37b0007deb",
    },
}
ART = "article_number:law:FX1:제2조"  # 답 줄 「답: B」
BOOL = "mrc_boolean:qa:fx:1"  # 답 줄 「답: 예」
EX1 = "exam_fx:qa:1"  # 답 줄 「답: (3)」 — 사용자 턴에 「④ 라」
EX2 = "exam_fx:qa:2"  # 답 줄 「답: 2」
TEACHER_ENTRY = {**S.ENTRY, "repo": "fx/teacher"}
SERVED_ENTRY = {
    "repo": "fx/served", "revision": None, "kind": "instruct", "family": "qwen", "license": "Apache-2.0",
    "thinking": {"default": "on", "off_method": "template_kwarg", "off_value": "enable_thinking"},
    "chat_template_kwargs": {"enable_thinking": False},
}  # fmt: skip
KEY = "fx-secret-key-0000"


def ckpt_art(out: Path, name: str, repo: str, *, template: bool = True) -> dict[str, str]:
    """체크포인트 산출(checkpoint.json + 선택 tokenizer/tokenizer_config.json 의 채팅 틀) — respgen_fx.write_artifact 와 같은 commit 꼴."""
    w = M.ArtifactWriter(out, tool="ckpt", name=name)
    c = X.checkpoint_json(repo=repo, family="gemma")
    c["bos"] = {"prefix_ids": [2], "source": "chat_template_head"}
    F.write_json(w.path / "checkpoint.json", c)
    if template:
        (w.path / "tokenizer").mkdir()
        F.write_json(
            w.path / "tokenizer" / "tokenizer_config.json", {"chat_template": "{{ messages }}"}
        )
    body = {"tool": "ckpt", "tool_version": "0.0.0", "role": "fixture", "command": "fixture", "contract_version": 1,
            "params": {"fixture": name}, "params_hash_excludes": [], "parents_in_run": {}}  # fmt: skip
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, {})
    key = M.derivation_key(parents=[], params_hash=M.params_hash(body["params"]), resolved_config_sha256=M.resolved_config_sha256(body=body),
                           tool="ckpt", tool_version="0.0.0", engine=None, engine_versions=None, contract_version=1, source_digest=None,
                           image_digest=None, tokenizer_line=None, chat_line=None, seed=None)  # fmt: skip
    final = w.commit({
        "contract_version": 1, "resumed_from": None, "derivation_key": key, "name": name, "type": "checkpoint_hf",
        "provenance_class": "derived", "parents": [],
        "producer": {"tool": "ckpt", "tool_version": "0.0.0", "engine": None, "engine_versions": None, "image_digest": None, "git_sha": None},
        "params_hash": M.params_hash(body["params"]), "resolved_config": M.RESOLVED_CONFIG_NAME,
        "tokenizer_line": None, "chat_line": None, "rights": X.ALLOW, "measures": M.MEASURES_NAME,
    })  # fmt: skip
    return {"ref": f"art://ckpt/{name}@fixture", "content_id": M.read_manifest(final)["content_id"],
            "path": "<output>/" + final.relative_to(out).as_posix()}  # fmt: skip


def rej_params(out: Path, **over: Any) -> dict[str, Any]:
    p = S.srw_world(out)
    p.pop("facts_keep_min")
    p.pop("evidence")
    p["mode"] = "rejection"
    p.update(over)
    return p


def local_params(out: Path, **over: Any) -> dict[str, Any]:
    p = rej_params(out)
    p.update(model=ckpt_art(out, "fx-teacher", "fx/teacher"), student=ckpt_art(out, "fx-student", "fx/it"),
             rewriter="fx-teacher", rewriter_entry=dict(TEACHER_ENTRY))  # fmt: skip
    p.update(over)
    return p


def knobs(extra: dict[str, Any] | None = None) -> dict[str, str]:
    return {S.FAULT_ENV: json.dumps({**G.SRJ_KNOBS, **(extra or {})}, ensure_ascii=False)}


def run_ok(
    out: Path, run_dir: Path, params: dict[str, Any], env: dict[str, str]
) -> tuple[Path, Path]:
    code, st, log = S.run("selfrw", params, out, run_dir, env=env)
    assert code == 0, log
    return out / st["selfrw"], out / st["srw_report"]


def rows_of(d: Path) -> dict[str, dict]:
    return {r["id"]: r for r in F.iter_shards(d / "records")}


def measures(d: Path) -> dict[str, Any]:
    return json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))


# ───────────────────────────── 학생 없는 rejection — 바이트 불변(§28.6 ⓐ) ─────────────────────────────


def test_rejection_no_student_bytes_same_as_head(tmp_path: Path) -> None:
    assert G.golden_selfrj(SRC, tmp_path / "g") == SRJ_GOLDEN


def test_samples_one_same_as_null(tmp_path: Path) -> None:
    """samples = 1 은 본문에서 빠짐 — samples 없는 run 과 같은 content_id(표본 꼴)."""
    out = tmp_path / "out"
    rec, rep = run_ok(out, tmp_path / "run", rej_params(out, limit=6, samples=1), knobs())
    got = {
        "selfrw": M.read_manifest(rec)["content_id"],
        "srw_report": M.read_manifest(rep)["content_id"],
    }
    assert got == SRJ_GOLDEN["sample"]


def test_golden_catches_unpopped_samples(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 본문의 samples 빼기를 지우면 학생 없는 rejection 의 content_id 가 갈림(골든이 잡음)."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "selfrun.py"
    text = f.read_text(encoding="utf-8")
    old = 'if params.get("samples", "x") in (None, 1):'
    assert old in text
    f.write_text(text.replace(old, 'if params.get("samples", "x") == "never":'), encoding="utf-8")
    got = G.golden_selfrj(src, tmp_path / "g", cases=("sample",))
    assert got["sample"]["selfrw"] != SRJ_GOLDEN["sample"]["selfrw"]


# ───────────────────────────── 지역 교사(가짜 엔진) ─────────────────────────────


def _art_conv_chars() -> int:
    """ART 의 채택 기록(가짜 풀이 + 원 답 줄)을 가짜 렌더 꼴로 센 글자 수 — 가짜 교사 셈(글자). 학생(바이트)은 이보다 큼(한글)."""
    user = next(r for r in S.mixed_records() if r["id"] == ART)["messages"][0]["content"]
    new = "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다.\n답: B"
    return len(f"<|user|>\n{user}\n<|assistant|>\n{new}\n")


def test_local_teacher_meta_and_student_lengths(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = local_params(out)
    rec, rep = run_ok(out, tmp_path / "run", p, knobs())
    rows = rows_of(rec)
    sr = rows[ART]["meta"]["selfrw"]
    assert sr["applied"] is True and sr["rule_ref"] == K.SRJ_RULE_ID
    assert sr["model"] == {
        "name": "fx-teacher",
        "repo": "fx/teacher",
        "revision": X.REV,
        "content_id": p["model"]["content_id"],
    }
    assert sr["student"] == {"name": "fx-student", "content_id": p["student"]["content_id"]}
    assert "samples" not in sr["gen"] and sr["gen"]["temperature"] == 0
    # 학생 없는 기록 꼴 칸 + student 하나 · 다른 meta 는 입력과 같음(mix selfrw.meta_unchanged)
    m = M.read_manifest(rec)
    assert [x["role"] for x in m["parents"]] == ["mixed", "model", "student"]
    meas = measures(rec)
    t = meas["respgen.selfrw.teacher"]
    assert t == {
        "mode": "local",
        "name": "fx-teacher",
        "student": "fx-student",
        "samples": 1,
        "served": None,
    }
    # len_tokens 는 학생 토크나이저(바이트) — 새 응답 길이가 글자 수보다 큼
    new_text = rows[ART]["messages"][1]["content"]
    assert (
        meas["respgen.selfrw.len_tokens"]["new"]["max"]
        >= len(new_text.encode("utf-8"))
        > len(new_text)
    )
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    assert doc["teacher"] == {"mode": "local", "name": "fx-teacher", "student": "fx-student"}
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []
    # seq_over 는 학생 셈 — 글자 수(교사 셈)로는 들어가는 seq_len 에서 학생(바이트)으로는 넘음
    out2 = tmp_path / "out2"
    seq = _art_conv_chars()
    rec2, _ = run_ok(out2, tmp_path / "run2", local_params(out2, seq_len=seq), knobs())
    assert rows_of(rec2)[ART]["meta"]["selfrw"] == {"applied": False, "reason": "seq_over"}
    out3 = tmp_path / "out3"
    rec3, _ = run_ok(
        out3, tmp_path / "run3", rej_params(out3, seq_len=seq), knobs()
    )  # 학생 없는(자기) run 은 같은 seq_len 에서 통과
    assert rows_of(rec3)[ART]["meta"]["selfrw"]["applied"] is True


def test_local_teacher_postcheck_negative(tmp_path: Path) -> None:
    """음성 대조 — 적용 기록 하나의 student.content_id 를 바꾸면 selfrw.student_single, 학생 없는 보고에 teacher 칸을 넣으면 report.shape."""
    out = tmp_path / "out"
    rec, _rep = run_ok(out, tmp_path / "run", local_params(out), knobs())
    bad = tmp_path / "bad" / "_tmp-rec"
    shutil.copytree(rec, bad)
    (bad / M.MANIFEST_NAME).unlink()
    rows = list(F.iter_shards(bad / "records"))
    hit = next(r for r in rows if r["meta"]["selfrw"].get("applied"))
    hit["meta"]["selfrw"]["student"]["content_id"] = "merkle:sha256:" + "f" * 64
    F.write_jsonl_zst(F.shard_paths(bad / "records")[0], rows)
    assert any(f.item == "selfrw.student_single" for f in SC.srw_records_postcheck(bad, out))
    out2 = tmp_path / "out2"
    _r2, rep2 = run_ok(out2, tmp_path / "run2", rej_params(out2), knobs())
    bad2 = tmp_path / "bad2" / "_tmp-rep"
    shutil.copytree(rep2, bad2)
    (bad2 / M.MANIFEST_NAME).unlink()
    doc = json.loads((bad2 / "report.json").read_text(encoding="utf-8"))
    doc["teacher"] = {"mode": "local", "name": "x", "student": "y"}
    (bad2 / "report.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert any(f.item == "report.shape" for f in SC.srw_report_postcheck(bad2, out2))


def test_samples_k4_first_pass_and_sample0_reason(tmp_path: Path) -> None:
    """srj-2 — 표본 번호 순 처음 통과한 하나 채택(sample_index) · 모두 실패면 표본 0 의 사유 · accepted_at."""
    out = tmp_path / "out"
    k4 = {
        BOOL: ["answer=아니오", "answer=예", "answer=예"],
        ART: ["answer=A", "answer=C|english", "answer=D"],
        EX1: "answer=3",
    }
    rec, rep = run_ok(
        out, tmp_path / "run", local_params(out, samples=4, sample_temperature=1.0), knobs(k4)
    )
    rows = rows_of(rec)
    sb = rows[BOOL]["meta"]["selfrw"]
    assert sb["applied"] is True and sb["rule_ref"] == K.SRJ2_RULE_ID
    assert sb["gen"] == {
        "temperature": 1.0,
        "seed": 0,
        "max_new": 1024,
        "samples": 4,
        "sample_index": 1,
    }
    assert rows[EX1]["meta"]["selfrw"]["gen"]["sample_index"] == 0
    assert rows[ART]["meta"]["selfrw"] == {
        "applied": False,
        "reason": "answer_mismatch",
    }  # 표본 0 의 사유(표본 1 은 lang 이지만)
    rj = measures(rec)["respgen.selfrw.rejection"]
    assert rj["accepted_at"] == {"0": 1, "1": 1, "2": 0, "3": 0} and rj["accepted"] == 2
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []


def test_teacher_precheck_negative(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = local_params(out)
    cases = [
        ({"mode": None}, "params.teacher_mode", "mode = rejection 일 때만"),
        ({"samples": 4}, "params.teacher_mode", "sample_temperature"),
        ({"sample_temperature": 0.7}, "params.teacher_mode", "samples > 1 일 때만"),
        ({"engine": "openai_http"}, "params.teacher_mode", "engine = openai_http"),
        ({"rewriter_entry": {**TEACHER_ENTRY, "repo": "fx/other"}}, "model.matches_entry", "교사"),
        (
            {"student": ckpt_art(out, "fx-student-bare", "fx/it", template=False)},
            "student.declared",
            "채팅 틀",
        ),
        ({"model": None}, "inputs.generator_one", "생성 모델이 없습니다"),
    ]
    for i, (over, item, words) in enumerate(cases):
        code, _st, log = S.run(
            "selfrw", {**p, **over}, out, tmp_path / f"r{i}", extra=("--precheck-only",)
        )
        assert code == 2 and item in log and words in log, (over, log[-1500:])
    code, _st, log = S.run("selfrw", p, out, tmp_path / "ok", extra=("--precheck-only",))
    assert code == 0, log


# ───────────────────────────── 끝점 교사(가짜 끝점 — 127.0.0.1) ─────────────────────────────


class FakeServer:
    """OpenAI 호환 가짜 끝점 — 요청을 기록하고 사용자 턴 글로 답을 정함. 첫 chat 요청은 429(재요청 시험)."""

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
                return self._send(
                    200, {"object": "list", "data": [{"id": outer.model_id, "max_model_len": 4096}]}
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
                u = body["messages"][0]["content"]
                think, fin = None, "stop"
                if "가상등록법" in u:
                    text = "1단계: 조문을 살핀다.\n답: B"
                elif "④ 라" in u:
                    text, think = "답: 3", "먼저 보기를 따져 본다."
                elif "② 나" in u:
                    return self._send(
                        400,
                        {
                            "error": {
                                "message": "This model's maximum context length is 4096 tokens."
                            }
                        },
                    )
                else:
                    text = "1단계: 글을 살핀다.\n답: 예"
                msg = {"role": "assistant", "content": text, "reasoning_content": think}
                return self._send(200, {"choices": [{"index": 0, "message": msg, "finish_reason": fin}],
                                        "usage": {"prompt_tokens": 11, "completion_tokens": 7}})  # fmt: skip

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> FakeServer:
        self.t.start()
        return self

    def __exit__(self, *a: Any) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def served_env(port: int, *, url: str | None = None, key: str | None = KEY) -> dict[str, str]:
    ep = {"url": url or f"http://127.0.0.1:{port}/v1", "key_env": "PMODEL_KEY_FX", "model": "fx-served", "max_len": 4096,
          "max_concurrency": 4, "timeout_s": 30}  # fmt: skip
    env = {"PMODEL_ENDPOINT": json.dumps(ep), "PMODEL_RESPGEN_FAKE_STUDENT": "1"}
    if key:
        env["PMODEL_KEY_FX"] = key
    return env


def served_params(out: Path, **over: Any) -> dict[str, Any]:
    p = rej_params(out)
    p.pop("rewriter")
    p.pop("rewriter_entry")
    p.update(model={**SERVED_ENTRY, "name": "fx-served-reg", "use": "generator"}, student=ckpt_art(out, "fx-student", "fx/it"),
             engine="openai_http")  # fmt: skip
    p.update(over)
    return p


def test_served_teacher_end_to_end(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = served_params(out)
    with FakeServer() as srv:
        rec, rep = run_ok(out, tmp_path / "run", p, served_env(srv.port))
    posts = [b for m, _p, _a, b in srv.requests if m == "POST"]
    src = {r["id"]: r for r in S.mixed_records()}
    users = {r["messages"][0]["content"] for r in src.values() if SR.split_kind(r) == "answer_line"}
    assert {
        b["messages"][0]["content"] for b in posts
    } == users  # 답 줄 기록만 · 사용자 턴 바이트 그대로
    for b in posts:
        assert b["messages"] == [{"role": "user", "content": b["messages"][0]["content"]}]
        assert (b["model"], b["temperature"], b["n"], b["max_tokens"], b["seed"]) == (
            "fx-served",
            0.0,
            1,
            1024,
            0,
        )
        assert b["chat_template_kwargs"] == {"enable_thinking": False}
    assert all(a == f"Bearer {KEY}" for _m, _p, a, _b in srv.requests)
    rows = rows_of(rec)
    sr = rows[ART]["meta"]["selfrw"]
    assert (
        sr["applied"] is True
        and sr["model"]["content_id"] is None
        and sr["model"]["name"] == "fx-served-reg"
    )
    assert (
        sr["model"]["served"] == {"endpoint_model": "fx-served", "max_len": 4096}
        and sr["model"]["revision_verified"] is False
    )
    assert sr["engine"]["name"] == "openai_http"
    assert rows[EX1]["meta"]["selfrw"] == {
        "applied": False,
        "reason": "think_leak",
    }  # reasoning_content 가 비지 않음
    assert rows[EX2]["meta"]["selfrw"] == {
        "applied": False,
        "reason": "prompt_too_long",
    }  # 끝점 400(문맥 초과)
    assert [x["role"] for x in M.read_manifest(rec)["parents"]] == ["mixed", "student"]
    t = measures(rec)["respgen.selfrw.teacher"]
    n_ans = sum(1 for r in src.values() if SR.split_kind(r) == "answer_line")
    assert len(posts) == n_ans + 1  # 답 줄 기록마다 한 번 + 429 다시 보냄 한 번
    assert t["mode"] == "served" and t["served"]["calls"] == n_ans and t["served"]["resent"] == 1
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []
    # url·키 글자가 산출 어디에도 없음
    for d in (rec, rep):
        for f in d.rglob("*"):
            if f.is_file():
                b = f.read_bytes()
                assert b"127.0.0.1" not in b and KEY.encode() not in b, f


def test_served_precheck_negative(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = served_params(out)
    with FakeServer(auth_fail=True) as srv:
        code, _st, log = S.run(
            "selfrw", p, out, tmp_path / "a", env=served_env(srv.port), extra=("--precheck-only",)
        )
    assert code == 2 and "endpoint_auth_failed" in log, log[-1500:]
    with FakeServer(model_id="other") as srv:
        code, _st, log = S.run(
            "selfrw", p, out, tmp_path / "b", env=served_env(srv.port), extra=("--precheck-only",)
        )
    assert code == 2 and "endpoint_model_mismatch" in log, log[-1500:]
    with FakeServer() as srv:
        code, _st, log = S.run("selfrw", p, out, tmp_path / "c", env=served_env(srv.port, url="http://10.0.0.1:8000/v1"),
                               extra=("--precheck-only",))  # fmt: skip
        assert code == 2 and "endpoint_not_local" in log and "10.0.0.1" not in log, log[-1500:]
        code, _st, log = S.run(
            "selfrw",
            p,
            out,
            tmp_path / "d",
            env=served_env(srv.port, key=None),
            extra=("--precheck-only",),
        )
        assert code == 2 and "endpoint_key_missing" in log, log[-1500:]
        assert srv.requests == []  # 바깥 주소·키 없음이면 끝점을 부르지 않음
        code, _st, log = S.run(
            "selfrw",
            {**p, "rewriter": "x"},
            out,
            tmp_path / "e",
            env=served_env(srv.port),
            extra=("--precheck-only",),
        )
        assert code == 2 and "params.teacher_mode" in log, log[-1500:]
        code, _st, log = S.run("selfrw", {k: v for k, v in p.items() if k != "student"}, out, tmp_path / "f", env=served_env(srv.port),
                               extra=("--precheck-only",))  # fmt: skip
        assert code == 2 and "inputs.generator_one" in log, log[-1500:]
    code, _st, log = S.run("selfrw", p, out, tmp_path / "g", env={}, extra=("--precheck-only",))
    assert code == 2 and "endpoint_not_declared" in log, log[-1500:]
