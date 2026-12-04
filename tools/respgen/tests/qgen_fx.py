# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501 — 지어낸 원문 글이 긴 줄
"""qgen(판 5 — respgen.md §35) 합성 fixture — 지어낸 가상 법령 하나(두 청크)와 둘레 산출물(체크포인트·보존 목록·정제 문서).

실데이터·실존 법령 글·기출 문항 글을 쓰지 않는다. 같은 문서 두 청크라 문서 풀(4지 오답·거짓 값)이 청크를 건너 채워진다:
- 30일 이내(제2조) · 14일 이내(제4조) · 60일 이내(제5조) · 90일 이내(제6조) — 「~이내」 오답은 정답보다 작은 값만(시점 포함 금지) → 4지는 90일 이내 자리만 섬
- 「등록공관」 정의(제3조) — 역방향·구절 꼴 재료
- 제7조는 「제2조」를 가리킴(같은 청크 밖 조 — 근거 닫기 재료, 정제 문서에서 찾음)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import respgen_fx as X
import self_fx as SX

DOC = "law:QGFX1"
TITLE = "가상등록법"
CH1 = (
    f"# {TITLE}\n\n## 제2조(등록 기간)\n\n등록대상자는 주소를 정한 날부터 30일 이내에 등록하여야 한다.\n\n"
    '## 제3조(정의)\n\n"등록공관"이란 재외국민의 등록을 받는 기관을 말한다.\n'
)
CH2 = (
    "## 제4조(신고)\n\n등록관청은 신고를 받으면 14일 이내에 처리하여야 한다.\n\n"
    "## 제5조(보고)\n\n등록관청은 처리 결과를 60일 이내에 보고하여야 한다.\n\n"
    "## 제6조(정리)\n\n등록관청은 등록 서류를 90일 이내에 정리하여야 한다.\n"
)
CH3 = "## 제7조(특례)\n\n제2조에 따른 등록을 하려는 사람은 주소를 정한 날부터 30일 이내에 신청서를 내야 한다.\n"
DOC_TEXT = CH1 + "\n" + CH2 + "\n" + CH3
SRC = {"법령명_한글": TITLE, "법령명약칭": ""}
REV = "b" * 40
#: 첫 파일럿 설정의 「보고만」 목록(config qgen.yaml 초안 — qg.* 다섯 + qv.axis.* 셋)
REPORT_ONLY_PILOT = [
    "qg.scope_kept", "qg.distractor_rules", "qg.option_len_cv", "qg.scenario_decides", "qg.seed_copy",
    "qv.axis.scope_narrow", "qv.axis.modality_same", "qv.axis.general_knowledge",
]  # fmt: skip
PROFILES: dict[str, dict[str, Any]] = {
    "cpt": {"mode": "cpt", "max_facts_per_chunk": 6, "forms_per_fact": 2, "four_form_min_share": 0.7, "answer_form": "span_sentence",
            "overgen": 2, "blind_solves": 1, "audit_max_error": 0.02,
            "forms": {"law": ["value_q", "list_q", "tf_fix", "reverse_q", "apply_q", "mcq4_v"], "manual": ["span_q", "value_q", "tf_fix", "mcq4_v"]}},
    "sft": {"mode": "sft", "max_facts_per_chunk": 4, "overgen": 3, "blind_solves": 2, "form_shares": {"mcq4": 0.6, "ox": 0.2, "short": 0.2},
            "scenario_mcq_max_share": 0.15, "seed_k": 3, "audit_max_error": 0.05, "forms": ["mcq4_v", "mcq4_p", "ox_k", "value_q", "ox_a", "mcq4_a"]},
    "rl": {"mode": "rl", "max_facts_per_chunk": 4, "overgen": 3, "blind_solves": 2, "audit_max_error": 0.02, "forms": ["value_q", "list_q", "mcq4_v", "ox_pair"]},
}  # fmt: skip


def chunk_row(
    n: int, text: str, start: int, *, stratum: str | None = "law", split: str = "opt"
) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "chunk": {"rule": "chunk-1", "rule_digest": "fx000001", "doc_id": DOC, "n": n, "start": start, "end": start + len(text),
                  "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "chars": len(text),
                  "boundary": "article", "short": False},
        "doc_kind": "law_main", "source_doc_id": DOC, "src": dict(SRC),
    }  # fmt: skip
    if stratum is not None:
        meta["chunk"]["pilot"] = {"stratum": stratum, "split": split}
    return {"id": f"{DOC}#kfx000001-{n:05d}", "source": "law", "text": text, "metadata": meta}


def chunks() -> list[dict[str, Any]]:
    s2 = len(CH1) + 1
    s3 = s2 + len(CH2) + 1
    return [chunk_row(1, CH1, 0), chunk_row(2, CH2, s2), chunk_row(3, CH3, s3)]


def ckpt_json() -> dict[str, Any]:
    c = X.checkpoint_json(repo="fx/gen31", rev=REV, family="gemma")
    c["declaration"]["thinking"] = {
        "default": "off",
        "off_method": "template_kwarg",
        "off_value": "enable_thinking",
    }
    return c


def world(out: Path, *, mode: str = "cpt", rows: list[dict[str, Any]] | None = None, units: list[dict[str, Any]] | None = None,
          report_only: list[str] | None = None, evidence: bool = True, **over: Any) -> dict[str, Any]:  # fmt: skip
    """출력 루트에 둘레 산출물을 짓고 qgen 파라미터를 돌려준다."""
    ch = X.write_artifact(out, tool="chunk", name="fx-qg-chunks", type_="source_chunks", shards={"documents": [rows or chunks()]},
                          jsons={"chunks.json": {"command": "sample", "rule": "chunk-1", "rule_digest": "fx000001"}})  # fmt: skip
    gen = X.write_artifact(
        out,
        tool="ckpt",
        name="fx-gen31",
        type_="checkpoint_hf",
        jsons={"checkpoint.json": ckpt_json()},
    )
    reg = X.write_artifact(out, tool="pbench", name="fx-qg-ids", type_="id_registry", shards={"units": [units or []]},
                           jsons={"registry.json": {"version": "v1", "purpose": "wiring"}})  # fmt: skip
    p: dict[str, Any] = {
        "chunks": [ch], "generator": gen, "registry": reg,
        "generator_name": "fx-gen31",
        "generator_entry": {"repo": "fx/gen31", "revision": REV, "kind": "instruct", "family": "gemma", "license": "Apache-2.0",
                            "chat_template": "from_tokenizer", "thinking": {"default": "off", "off_method": "template_kwarg", "off_value": "enable_thinking"}},
        "prohibited_models": ["gpt", "claude", "gemini", "llama"],
        "mode": mode, "profile": json.loads(json.dumps(PROFILES[mode])),
        "checks_report_only": list(REPORT_ONLY_PILOT if report_only is None else report_only),
        "self_solve_k": 2, "engine_max_model_len": 10240, "think_max_new": 4096, "max_new": 1024,
        "num_engines": 1, "engine": "fake", "batch": 4, "seed": 0,
    }  # fmt: skip
    if evidence:
        clean = X.write_artifact(out, tool="prep", name="fx-qg-clean", type_="clean_text_jsonl",
                                 shards={"documents": [[{"id": DOC, "source": "law", "text": DOC_TEXT, "metadata": {}}]]})  # fmt: skip
        p["evidence"] = [clean]
    p.update(over)
    return p


def run(
    params: dict[str, Any],
    out: Path,
    run_dir: Path,
    *,
    env: dict[str, str] | None = None,
    extra: tuple[str, ...] = (),
) -> tuple[int, dict, str]:
    return SX.run("qgen", params, out, run_dir, env=env, extra=extra)


def faults(m: dict[str, Any]) -> dict[str, str]:
    from pmodel_respgen.engines.fake import FAULT_ENV  # noqa: PLC0415

    return {FAULT_ENV: json.dumps(m, ensure_ascii=False)}


def read(out: Path, status: dict[str, Any]) -> dict[str, Any]:
    """산출 디렉터리의 내용 — {dir, header, facts, cands, calls, measures}."""
    from pmodel_respgen import _frame as F  # noqa: PLC0415

    d = out / status["qgen"]
    return {
        "dir": d,
        "header": json.loads((d / "qgen.json").read_text()),
        "facts": list(F.iter_shards(d / "facts")),
        "cands": list(F.iter_shards(d / "candidates")),
        "calls": list(F.iter_shards(d / "calls")),
        "measures": json.loads((d / "measures.json").read_text()),
        "manifest": json.loads((d / "manifest.json").read_text()),
    }
