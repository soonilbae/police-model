# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501 — 지어낸 글이 긴 줄
"""qanswer(판 5 — respgen.md §35.12 · 구현 회차 R-qg3) 합성 fixture — qgen(가짜 31B) → qverify(가짜 gpt-oss) → qanswer(가짜 31B 생각 켬 + 가짜 주장 대조).

실데이터·실존 법령 글·기출 문항 글을 쓰지 않는다(qgen_fx 의 가상 법령). 네트워크 없이 127.0.0.1 의 임시 포트만 쓴다.

가짜 판정자(`FakeClaims` — qverify_fx.FakeVerifier 를 넓힘): 구조 출력 이름 qa_claim 이면 [풀이 문장] 의 번호마다 판정 — 기본 = supported + 근거 원문 첫 줄 인용
(원문에 그대로 있음). 손잡이 `claim_plan[(근거 원문에 든 표지 글, 씨앗 | None)]`: contradict(첫 문장 모순) · unsupported(첫 문장 근거 없음) ·
bad_quote(supported 인데 원문에 없는 인용 → not_in_source) · no_claim(전부 no_claim) · drop_number(번호 하나 빠짐 → 결측 form) ·
__length__ · __empty__ · __bad__ · __400__. 표지 글 = 청크 글에만 있는 조각(CH_MARK — 근거 닫기로 제7조 청크에 붙는 제2조 글과 겹치지 않는 것).
그 밖의 호출(형식 사전 점검 qv_probe 등)은 FakeVerifier 그대로.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import qgen_fx as Q
import qverify_fx as V
import self_fx as SX

CH_MARK = {
    "ch1": '"등록공관"이란',
    "ch2": "제4조(신고)",
    "ch3": "제7조(특례)",
}  # 청크 글에만 있는 조각(근거 닫기로 붙는 제2조 글과 겹치지 않게)
#: SFT 프로필(4지 빼고 — qverify 의 qv.balance 가 작은 표본의 4지를 막지 않게: R-qg2 기억) · 자리마다 후보 하나
PROFILE_SFT: dict[str, Any] = {**json.loads(json.dumps(Q.PROFILES["sft"])), "overgen": 1, "forms": ["ox_k", "value_q", "ox_a"],
                               "form_shares": {"mcq4": 0.0, "ox": 0.5, "short": 0.5}}  # fmt: skip


def _between(text: str, a: str, b: str) -> str:
    i = text.find(a)
    j = text.find(b, i + len(a))
    return text[i + len(a) : j] if i >= 0 and j >= 0 else ""


class FakeClaims(V.FakeVerifier):
    """qverify 가짜 판정자 + 풀이 주장 대조(qa_claim)."""

    def __init__(self, info: dict[str, dict[str, Any]] | None = None, **knobs: Any) -> None:
        super().__init__(info, **knobs)
        self.claim_plan: dict[tuple[str, int | None], str] = {}
        self.claims: list[dict[str, Any]] = []

    def answer(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        rf = body.get("response_format")
        name = (
            (rf or {}).get("json_schema", {}).get("name")
            if rf
            else ((body.get("tools") or [{}])[0].get("function") or {}).get("name")
        )
        if name != "qa_claim":
            return super().answer(body)
        prompt = body["messages"][0]["content"]
        sents = [
            ln.split(". ", 1)[1] if ". " in ln else ln
            for ln in _between(prompt, "[풀이 문장]\n", "\n[/풀이 문장]").split("\n")
            if ln.strip()
        ]
        src = _between(
            prompt, "[판정용 근거 원문 — 풀이를 쓴 사람은 보지 못함]\n", "\n[/판정용 근거 원문]"
        )
        seed = int(body.get("seed") or 0)
        knob = None
        for (mark, sd), v in self.claim_plan.items():
            if mark in src and sd in (None, seed):
                knob = v
                if sd == seed:
                    break
        with self.lock:
            self.claims.append({"seed": seed, "sentences": sents, "knob": knob, "body": body})
        if knob == "__400__":
            return 400, {"error": {"message": "fake refusal"}}
        finish = "stop"
        if knob == "__length__":
            payload, finish = '{"items": [', "length"
        elif knob == "__empty__":
            payload = ""
        elif knob == "__bad__":
            payload = "판정할 수 없습니다"
        else:
            quote = next(
                (
                    ln.strip()
                    for ln in src.split("\n")
                    if len(ln.strip()) >= 4 and not ln.startswith("#")
                ),
                "",
            )
            items = [
                {"sentence": str(i), "label": "supported", "quote": quote}
                for i in range(1, len(sents) + 1)
            ]
            if knob == "contradict" and items:
                items[0] = {"sentence": "1", "label": "contradicted", "quote": ""}
            elif knob == "unsupported" and items:
                items[0] = {"sentence": "1", "label": "not_in_source", "quote": ""}
            elif knob == "bad_quote" and items:
                items[0] = {
                    "sentence": "1",
                    "label": "supported",
                    "quote": "원문 어디에도 없는 지어낸 구절이다",
                }
            elif knob == "no_claim":
                items = [
                    {"sentence": x["sentence"], "label": "no_claim", "quote": ""} for x in items
                ]
            elif knob == "drop_number" and items:
                items = items[1:]
            payload = json.dumps({"items": items}, ensure_ascii=False)
        msg: dict[str, Any] = {
            "role": "assistant",
            "content": payload,
            "reasoning_content": "문장마다 원문을 대조했다.",
        }
        if rf is None:
            msg["content"] = None
            msg["tool_calls"] = [
                {"id": "c1", "type": "function", "function": {"name": name, "arguments": payload}}
            ]
        usage = {
            "prompt_tokens": len(prompt) // 4,
            "completion_tokens": 7,
            "completion_tokens_details": {"reasoning_tokens": 3},
        }
        return 200, {
            "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": usage,
        }


def verified(
    tmp: Path, name: str, *, mode: str = "sft", profile: dict[str, Any] | None = None
) -> dict[str, Any]:
    """qgen → qverify(가짜 판정자 — 정답 표대로 모두 일치) → {out, qp(qgen 파라미터), vp(qverify 파라미터), qg, qv(qverify 산출 읽기)}."""
    pr = json.loads(
        json.dumps(
            profile or (PROFILE_SFT if mode == "sft" else {**Q.PROFILES[mode], "overgen": 1})
        )
    )
    out, qp, qg = V.qgen_out(tmp, name, mode=mode, profile=pr)
    vp = V.world(out, qp, qg, mode=mode)
    vp["profile"] = pr
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, st, log = V.run(vp, out, tmp / name / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]
    return {"out": out, "qp": qp, "vp": vp, "qg": qg, "qv": V.read(out, st), "qv_status": st}


def world(w: dict[str, Any], **over: Any) -> dict[str, Any]:
    """qanswer 파라미터 — qverify 와 같은 청크·보존 목록·검증기·학생 · qgen 과 같은 31B · 판정자 = 가짜 gpt-oss."""
    qp, vp, qv = w["qp"], w["vp"], w["qv"]
    items = {
        "ref": "art://respgen/qv",
        "content_id": qv["manifest"]["content_id"],
        "path": "<output>/" + w["qv_status"]["qverify"],
    }
    p: dict[str, Any] = {
        "items": items, "generator": qp["generator"], "student": vp["student"], "chunks": list(qp["chunks"]), "registry": qp["registry"],
        "verifier": vp["verifier"], "evidence": list(qp.get("evidence") or []), "model": json.loads(json.dumps(V.MODEL)),
        "generator_name": qp["generator_name"], "generator_entry": json.loads(json.dumps(qp["generator_entry"])),
        "prohibited_models": list(qp["prohibited_models"]), "profile": json.loads(json.dumps(vp["profile"])), "verify": dict(V.VERIFY),
        "audit_seed": 0, "audit_n": 150, "engine_max_model_len": 10240, "think_max_new": 4096, "max_new": 1024, "seq_len": 8192,
        "num_engines": 1, "engine": "fake", "batch": 4, "seed": 0,
    }  # fmt: skip
    p.update(over)
    return p


def env(port: int, faults: dict[str, Any] | None = None, **over: str) -> dict[str, str]:
    e = V.env(port, **over)
    if faults:
        e.update(Q.faults(faults))
    return e


def run(params: dict[str, Any], out: Path, run_dir: Path, *, env: dict[str, str] | None = None, extra: tuple[str, ...] = ()) -> tuple[int, dict, str]:  # fmt: skip
    return SX.run("qanswer", params, out, run_dir, env=env, extra=extra)


def read(out: Path, status: dict[str, Any]) -> dict[str, Any]:
    from pmodel_respgen import _frame as F  # noqa: PLC0415

    d = out / status["qanswer"]
    r = out / status["qa_report"]
    return {
        "dir": d, "rep_dir": r,
        "header": json.loads((d / "qanswer.json").read_text()),
        "records": list(F.iter_shards(d / "records")),
        "calls": list(F.iter_shards(d / "calls")),
        "measures": json.loads((d / "measures.json").read_text()),
        "manifest": json.loads((d / "manifest.json").read_text()),
        "report": json.loads((r / "report.json").read_text()),
        "outcomes": list(F.iter_shards(r / "outcomes")),
        "rep_manifest": json.loads((r / "manifest.json").read_text()),
    }  # fmt: skip


def items_of(w: dict[str, Any]) -> list[dict[str, Any]]:
    return list(w["qv"]["records"])


def chunk_of(rec: dict[str, Any]) -> str:
    """기록의 청크 표지 이름(ch1·ch2·ch3)."""
    n = int(str(rec["meta"]["gen"]["unit_id"]).rsplit("-", 1)[1])
    return f"ch{n}"


def gold_answer(rec: dict[str, Any]) -> str:
    """답 줄의 답 글(answer-line-1 이 뽑는 글 — 가짜 31B 손잡이 answer=<답>)."""
    return str(rec["messages"][1]["content"]).split(":", 1)[1].strip()


def copy_out(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst, symlinks=True)
    return dst
