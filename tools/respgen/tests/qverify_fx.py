# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501 — 지어낸 글이 긴 줄
"""qverify(판 5 — respgen.md §35.11~§35.16 · 구현 회차 R-qg2) 합성 fixture — 가짜 gpt-oss 끝점(로컬 HTTP 대역)과 둘레 산출물.

실데이터·실존 법령 글·기출 문항 글을 쓰지 않는다(qgen_fx 의 가상 법령). 네트워크 없이 127.0.0.1 의 임시 포트만 쓴다.

가짜 끝점(`FakeVerifier`): 요청의 구조 출력 이름(json_schema.name · 도구 이름)으로 호출 종류를 가르고, 요청 글의 [응시자에게 보이는 글] 을
시험이 넘긴 정답 표(`info` — 보이는 글 → {form, hint, gold})에서 찾아 답한다. 손잡이 `plan[(종류, 보이는 글, 씨앗 | None)]` 로 한 호출의 답을 바꿈:
맹검 = 답 글 · "__length__"(finish_reason length) · "__empty__"(빈 본문) · "__bad__"(JSON 아님) · "__400__"(요청 거부 — 결측 connect) ·
유일성 = "same_quote"(오답 반박에 같은 구절) · "no_quote"(인용 없음) · 축 = "yes"(실패) · "contradict"(라벨·이유 모순).
전역 손잡이: model_id · max_len · no_json_schema(response_format 거부 → 도구 호출로 고정) · no_reasoning(추론 글 없음 → 형식 점검 실패) · fail_kinds(그 종류 전부 400).
"""

from __future__ import annotations

import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import qgen_fx as Q
import respgen_fx as X
import self_fx as SX

KEY = "fx-key-not-secret"
SERVED = "fx/oss-120b"
KIND_OF = {"qv_blind": "blind", "qv_probe": "probe", "qv_uniq": "uniq", "qv_axis_scope_narrow": "axis.scope_narrow",
           "qv_axis_modality_same": "axis.modality_same", "qv_axis_general_knowledge": "axis.general_knowledge",
           # 판 3 인용 축 넷(§35.36 ③ — R-qv3)
           "qv_axis_scope_terms": "axis.scope_terms", "qv_axis_modality_quote": "axis.modality_quote",
           "qv_axis_source_identifiable": "axis.source_identifiable", "qv_axis_question_determinate": "axis.question_determinate"}  # fmt: skip
VERIFY = {"method": "blind2", "method_compare": None, "mismatch_rule": "two_mismatch_drop", "effort": "medium", "max_tokens": 8192,
          "temperature": 1.0, "seeds": [11, 12], "missing_retry": 1, "missing_max_share": 0.05, "abort_after_consecutive_failures": 20,
          "probe_calls": 2}  # fmt: skip
MODEL = {"name": "fx-oss", "use": "generator", "repo": SERVED, "revision": None, "kind": "instruct", "family": "gpt-oss", "license": "Apache-2.0",
         "thinking": {"default": "on", "off_method": "none", "reasoning_channel": "separate"}, "chat_template_kwargs": {},
         "request_fields": {"reasoning_effort": "low"}}  # fmt: skip
LEAK_PARTS = {"dev_299": 299, "frozen_dev_505": 505, "sealed_418": 418, "sealed_996": 996, "aux_1000": 1000}


def _between(text: str, a: str, b: str) -> str:
    i = text.find(a)
    j = text.find(b, i + len(a))
    return text[i + len(a) : j] if i >= 0 and j >= 0 else ""


class FakeVerifier:
    """OpenAI 호환 가짜 판정자 — 요청을 기록하고 정답 표·손잡이로 답함."""

    def __init__(self, info: dict[str, dict[str, Any]] | None = None, **knobs: Any) -> None:
        self.info = dict(info or {})
        self.plan: dict[tuple[str, str, int | None], Any] = {}
        self.knobs = {"model_id": SERVED, "max_len": 131072, "no_json_schema": False, "no_reasoning": False, "fail_kinds": set(), **knobs}
        self.requests: list[dict[str, Any]] = []
        self.lock = threading.Lock()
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
                return self._send(200, {"object": "list", "data": [{"id": outer.knobs["model_id"], "max_model_len": outer.knobs["max_len"]}]})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
                code, doc = outer.answer(body)
                return self._send(code, doc)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> FakeVerifier:
        self.t.start()
        return self

    def __exit__(self, *a: Any) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    # ── 응답 ──
    def answer(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        rf = body.get("response_format")
        if rf is not None and self.knobs["no_json_schema"]:
            return 400, {"error": {"message": "response_format json_schema is not supported"}}
        name = (rf or {}).get("json_schema", {}).get("name") if rf else ((body.get("tools") or [{}])[0].get("function") or {}).get("name")
        kind = KIND_OF.get(str(name), "?")
        prompt = body["messages"][0]["content"]
        vis = _between(prompt, "[응시자에게 보이는 글]\n", "\n[/응시자에게 보이는 글]")
        src = _between(prompt, "[판정용 근거 원문 — 응시자는 보지 못함]\n", "\n[/판정용 근거 원문]")
        seed = int(body.get("seed") or 0)
        with self.lock:
            self.requests.append({"kind": kind, "visible": vis, "seed": seed, "body": body})
        if kind in self.knobs["fail_kinds"]:
            return 400, {"error": {"message": "fake refusal"}}
        knob = self.plan.get((kind, vis, seed), self.plan.get((kind, vis, None)))
        if knob == "__400__":
            return 400, {"error": {"message": "fake refusal"}}
        finish = "stop"
        if knob == "__length__":
            payload, finish = '{"answer": "', "length"
        elif knob == "__empty__":
            payload = ""
        elif knob == "__bad__":
            payload = "답은 모르겠습니다"
        else:
            payload = json.dumps(self.payload(kind, vis, src, knob), ensure_ascii=False)
        msg: dict[str, Any] = {"role": "assistant", "content": payload, "reasoning_content": None if self.knobs["no_reasoning"] else "원문을 차례로 대조했다."}
        if rf is None:  # 도구 호출 꼴
            msg["content"] = None
            msg["tool_calls"] = [{"id": "c1", "type": "function", "function": {"name": name, "arguments": payload}}]
        usage = {"prompt_tokens": len(prompt) // 4, "completion_tokens": 9, "completion_tokens_details": {"reasoning_tokens": 5}}
        return 200, {"choices": [{"index": 0, "message": msg, "finish_reason": finish}], "usage": usage}

    def payload(self, kind: str, vis: str, src: str, knob: Any) -> dict[str, Any]:
        it = self.info.get(vis, {})
        if isinstance(knob, dict):  # 판 3 시험 — 구조 출력을 그대로 줌
            return dict(knob)
        if kind == "probe":
            return {"answer": "A"}
        if kind == "blind":
            return {"answer": knob if isinstance(knob, str) else it.get("say", it.get("gold", "?"))}
        lines = []
        for ln in src.split("\n"):
            s = ln.strip()
            if len(s) >= 4 and s not in lines:
                lines.append(s)
        if kind == "uniq":
            form = it.get("form", "")
            labels = ["A", "B", "C", "D"] if form.startswith("mcq4") else ["1", "2"] if form == "ox_pair" else ["진술"]
            items = []
            for i, lb in enumerate(labels):
                q = lines[i % len(lines)] if lines else ""
                if knob == "same_quote":
                    q = lines[0]
                if knob == "no_quote":
                    q = ""
                items.append({"option": lb, "verdict": "틀림", "quote": q})
            return {"items": items}
        if kind == "axis.scope_narrow":
            if knob == "yes":
                return {"omitted": "예", "missing_quote": lines[0]}
            if knob == "contradict":
                return {"omitted": "아니오", "missing_quote": lines[0]}
            return {"omitted": "아니오", "missing_quote": ""}
        if kind == "axis.modality_same":
            if knob == "yes":
                return {"same": "아니오", "source_modality": "하여야", "question_modality": "할 수 있다"}
            return {"same": "예", "source_modality": "하여야", "question_modality": "하여야"}
        if kind == "axis.general_knowledge":
            return {"general": "아니오" if knob == "yes" else "예", "reason": "법령의 일반 규정"}
        # 판 3 인용 축(R-qv3) — 기본 = 결함 신호 없음 · "yes" = 결함 신호 · "badquote" = 원문에 없는 인용(결측 quote)
        head = vis.strip().split("\n")[0][:8] if vis.strip() else ""
        if kind == "axis.scope_terms":
            if knob == "badquote":
                return {"terms": [{"source_quote": "원문에없는구절xyz", "question_quote": head}]}
            return {"terms": [{"source_quote": lines[0] if lines else "", "question_quote": "" if knob == "yes" else head}]} if lines else {"terms": []}
        if kind == "axis.modality_quote":
            return {"source_quote": "", "question_quote": ""}
        if kind == "axis.source_identifiable":
            return {"question_marker": "", "source_target": ""} if knob == "yes" else {"question_marker": head, "source_target": ""}
        if kind == "axis.question_determinate":
            return {"answer_kind": "기타", "basis_quote": "", "answers": []}
        return {}


# ───────────────────────────── 둘레 산출물 ─────────────────────────────


def env(port: int, **over: str) -> dict[str, str]:
    ep = {"url": f"http://127.0.0.1:{port}/v1", "key_env": "PMODEL_KEY_FX", "model": SERVED, "max_len": 131072, "max_concurrency": 4, "timeout_s": 30}
    e = {"PMODEL_ENDPOINT": json.dumps(ep), "PMODEL_KEY_FX": KEY, "PMODEL_RESPGEN_FAKE_STUDENT": "1", "PMODEL_RESPGEN_FAKE_NDB": "1"}
    e.update(over)
    return e


def leak_rows(extra: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """다섯 몫 지문 줄(글 없음 — 가짜 해시). extra = {exact_key: 몫} 은 그 몫의 첫 줄 exact_key 를 갈음(적중 시험)."""
    rows = []
    swap = dict(extra or {})
    for part, n in LEAK_PARTS.items():
        for i in range(n):
            h = hashlib.sha256(f"{part}:{i}".encode()).hexdigest()
            key = "sha256:" + h
            for k, pt in list(swap.items()):
                if pt == part and i == 0:
                    key = k
                    swap.pop(k)
                    break
            rows.append({"part": part, "eval_ref": h[:12], "len_norm": 40, "exact_key": key, "bands": [i % 97, (i * 7) % 89]})
    return sorted(rows, key=lambda r: (r["eval_ref"], r["part"]))


#: list.json near_dup(짧은 글 문턱 — eval leakprint 가 near_index 를 지은 pbench 실행의 params.near_dup 을 옮김 · 값은 시험용)
NEAR_DUP = {"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 6, "answer_token_vocab": ["ㄱ", "ㄴ", "ㄷ", "ㄹ"]}


def write_leak(out: Path, *, extra: dict[str, str] | None = None, drop_part: str | None = None, text_col: bool = False, name: str = "fx-leak",
               rule: str = "leakprint-1b", near_dup: bool = True) -> dict[str, str]:  # fmt: skip
    rows = leak_rows(extra)
    parts = {p: {"suite": p, "source_content_id": "merkle:sha256:" + "0" * 64, "items": n, "expected": n} for p, n in LEAK_PARTS.items()}
    if drop_part:
        rows = [r for r in rows if r["part"] != drop_part]
        parts.pop(drop_part)
    if text_col:
        rows[0] = {**rows[0], "text": "글 칸"}
    return X.write_artifact(out, tool="eval", name=name, type_="eval_leak_fingerprints", shards={"items": [rows]},
                            jsons={"list.json": {"rule": rule, "rules": {"norm": "norm-1"}, **({"near_dup": dict(NEAR_DUP)} if near_dup else {}), "parts": parts}})  # fmt: skip


def write_artifact(out: Path, *, tool: str, name: str, type_: str, jsons: dict[str, Any] | None = None,
                   shards: dict[str, list[list[dict[str, Any]]]] | None = None) -> dict[str, str]:  # fmt: skip
    """respgen_fx.write_artifact 와 같되 하위 폴더의 json(예: lists/trained.json)도 씀."""
    from pmodel_respgen import _frame as F  # noqa: PLC0415
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    w = M.ArtifactWriter(out, tool=tool, name=name)
    for sub, parts in (shards or {}).items():
        for i, rows in enumerate(parts):
            F.write_jsonl_zst(w.path / sub / f"shard_{i:06d}.jsonl.zst", rows)
    for fname, doc in (jsons or {}).items():
        (w.path / fname).parent.mkdir(parents=True, exist_ok=True)
        F.write_json(w.path / fname, doc)
    body = {"tool": tool, "tool_version": "0.0.0", "role": "fixture", "command": "fixture", "contract_version": 1,
            "params": {"fixture": name}, "params_hash_excludes": [], "parents_in_run": {}}  # fmt: skip
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, {})
    key = M.derivation_key(parents=[], params_hash=M.params_hash(body["params"]), resolved_config_sha256=M.resolved_config_sha256(body=body),
                           tool=tool, tool_version="0.0.0", engine=None, engine_versions=None, contract_version=1, source_digest=None,
                           image_digest=None, tokenizer_line=None, chat_line=None, seed=None)  # fmt: skip
    final = w.commit({"contract_version": 1, "resumed_from": None, "derivation_key": key, "name": name, "type": type_, "provenance_class": "derived",
                      "parents": [], "producer": {"tool": tool, "tool_version": "0.0.0", "engine": None, "engine_versions": None, "image_digest": None,
                                                  "git_sha": None},
                      "params_hash": M.params_hash(body["params"]), "resolved_config": M.RESOLVED_CONFIG_NAME, "tokenizer_line": None,
                      "chat_line": None, "rights": X.ALLOW, "measures": M.MEASURES_NAME})  # fmt: skip
    m = M.read_manifest(final)
    return {"ref": f"art://{tool}/{name}", "content_id": m["content_id"], "path": "<output>/" + final.relative_to(out).as_posix()}


def student_ckpt() -> dict[str, Any]:
    c = X.checkpoint_json(repo="fx/student12", rev="c" * 40, family="gemma")
    return c


def qgen_out(tmp: Path, name: str, *, mode: str, **over: Any) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """qgen(가짜 엔진)을 먼저 돌려 후보 산출을 짓고 (출력 루트, qgen 파라미터, qgen 산출 읽기)를 돌려줌."""
    out = tmp / name / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode=mode, **over)
    code, st, log = Q.run(p, out, tmp / name / "qgrun")
    assert code == 0, log[-3000:]
    return out, p, Q.read(out, st) | {"status": st}


def world(out: Path, qp: dict[str, Any], qg: dict[str, Any], *, mode: str, leak: dict[str, str] | None = None, **over: Any) -> dict[str, Any]:  # fmt: skip
    """qverify 파라미터 — qgen 과 같은 청크·보존 목록 · 차단목록·지문 목록·검증기·학생."""
    cands = {"ref": "art://respgen/x", "content_id": qg["manifest"]["content_id"], "path": "<output>/" + qg["status"]["qgen"]}
    blk = X.write_artifact(out, tool="pbench", name="fx-blk", type_="blocklist", shards={"derived": [[]], "ids": [[]]},
                           jsons={"blocklist.json": {"norm_version": "norm-1", "layers": {"ids": 0, "derived": 0}}})  # fmt: skip
    ver = X.write_artifact(out, tool="trainset", name="fx-verifiers", type_="verifier", jsons={"bundle.json": {"verifiers": []}})
    stu = X.write_artifact(out, tool="ckpt", name="fx-student", type_="checkpoint_hf", jsons={"checkpoint.json": student_ckpt()})
    p: dict[str, Any] = {
        "cands": cands, "chunks": list(qp["chunks"]), "registry": qp["registry"], "blocklist": blk, "leak_list": write_leak(out, extra=leak),
        "verifier": ver, "student": stu, "model": json.loads(json.dumps(MODEL)), "profile": json.loads(json.dumps(Q.PROFILES[mode])),
        "verify": dict(VERIFY), "checks_report_only": list(Q.REPORT_ONLY_PILOT), "verifiers": ["fx-oss"], "reference_verifiers": ["fx-ref"],
        "audit_seed": 0, "audit_n": 150, "seed": 0,
    }  # fmt: skip
    p.update(over)
    return p


def info_of(qg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """채택 후보 → 보이는 글 표(가짜 판정자의 정답 표)."""
    from pmodel_respgen import qgrun as QG  # noqa: PLC0415
    from pmodel_respgen import qvprompt as QP  # noqa: PLC0415

    out: dict[str, dict[str, Any]] = {}
    for r in qg["cands"]:
        if r["status"] != "candidate":
            continue
        _t, hint, gold = QG.shown_of(r)
        say = {"ox_pair": gold, "truefalse": gold, "letter": gold, "ox": gold}.get(hint, gold)
        out[QP.visible(r)] = {"id": r["id"], "form": r["form"], "hint": hint, "gold": gold, "say": say, "rec": r}
    return out


def wrong_of(v: dict[str, Any]) -> str:
    """그 후보에서 정답과 다른 답 하나(맹검 어긋남 손잡이)."""
    h, g = v["hint"], v["gold"]
    if h == "letter":
        return "A" if g != "A" else "B"
    if h == "ox":
        return "X" if g == "O" else "O"
    if h == "ox_pair":
        return "OO"
    if h == "truefalse":
        return "거짓" if g == "참" else "참"
    return "전혀 다른 값 999"


def run(params: dict[str, Any], out: Path, run_dir: Path, *, env: dict[str, str] | None = None, extra: tuple[str, ...] = ()) -> tuple[int, dict, str]:  # fmt: skip
    return SX.run("qverify", params, out, run_dir, env=env, extra=extra)


def read(out: Path, status: dict[str, Any]) -> dict[str, Any]:
    from pmodel_respgen import _frame as F  # noqa: PLC0415

    d = out / status["qverify"]
    r = out / status["qv_report"]
    return {
        "dir": d, "rep_dir": r,
        "header": json.loads((d / "qverify.json").read_text()),
        "records": list(F.iter_shards(d / "records")),
        "calls": list(F.iter_shards(d / "calls")),
        "measures": json.loads((d / "measures.json").read_text()),
        "manifest": json.loads((d / "manifest.json").read_text()),
        "report": json.loads((r / "report.json").read_text()),
        "outcomes": list(F.iter_shards(r / "outcomes")),
        "rep_manifest": json.loads((r / "manifest.json").read_text()),
    }  # fmt: skip
