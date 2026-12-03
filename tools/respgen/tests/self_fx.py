# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501 — 지어낸 기록 글이 긴 줄
"""selfrw·selfgen 합성 fixture(판 3 — docs/tools/respgen.md §21·§22). 실데이터·기출 문항 글을 쓰지 않는다.

- 혼합(mixed_training_jsonl): 답 줄 기록(대상 표 과제 — 객관식·예/아니오, 표 밖 과제 — 보기 원 숫자) · 자유 글(수치·조문) · 다턴 · evidence_span 있는 기록
  · 고장 손잡이용 기록(fault-*). 부모 = 보존 ID 목록·차단 목록·정제 문서(계보 검사 재료).
- 일반 지시(general_sft_jsonl): 한 턴 · 다턴(뒤 턴 버림) · system 참조문(045 꼴) · 고장 손잡이용.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import respgen_fx as X

TOOL_SRC = Path(__file__).resolve().parents[1] / "src"
FAULT_ENV = "PMODEL_RESPGEN_FAKE_FAULT"
TAIL = "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오."


def _mmeta(
    task: str,
    form: str,
    family: str,
    *,
    doc: str,
    unit: str | None = None,
    mode: str = "none",
    span: list[int] | None = None,
    rw: bool = True,
) -> dict[str, Any]:
    t: dict[str, Any] = {"family": family, "form": form, "share_tags": []}
    if span is not None:
        t["evidence_span"] = span
    m: dict[str, Any] = {
        "source": "fx_src", "source_doc_id": doc, "unit_key": unit, "group_id": f"g:{doc}", "split": "train", "rule_version": "fx-1",
        "qa": {"question": "지어낸 질문", "answer": "지어낸 답"}, "task": t, "qa_ref": None,
        "context": {"doc_id": doc, "mode": mode, "chars": 0}, "exposure_key": f"{doc}#{unit or ''}",
        "mix": {"bucket": "domain", "generated": False, "input": "human[0]", "police": True, "reading": False, "repeat": 0},
    }  # fmt: skip
    if rw:
        m["rewrite"] = {"applied": True, "model": None, "prompt_ref": "rw-1"}
    return m


def _rec(
    rid: str,
    task: str,
    user: str,
    asst: str,
    meta: dict[str, Any],
    msgs: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    return {
        "id": rid,
        "task_name": task,
        "messages": msgs
        or [{"role": "user", "content": user}, {"role": "assistant", "content": asst}],
        "meta": meta,
    }


BOOL_USER = (
    "다음 글을 읽고 질문에 「예」 또는 「아니오」로 답하십시오.\n\n가상 마을은 봄에 도서관을 열었다.\n\n질문: 가상 마을은 도서관을 열었어"
    + TAIL
)
FREE_ASST = (
    "가상등록법 제2조에 따라 주소를 정한 날부터 30일 이내에 등록하고, 수수료 1,000원을 냅니다."
)

#: 답 줄 고장 → 기대 사유(None = 적용)
SRW_FAULTS_ANSWER = {
    "mrc_boolean:fault-no_line": ("no_line", "no_answer_line"),
    "mrc_boolean:fault-wrong": ("wrong", "answer_mismatch"),
    "mrc_boolean:fault-think": ("think", "think_leak"),
    "mrc_boolean:fault-think_empty": ("think_empty", None),
    "mrc_boolean:fault-think_tag": ("think_tag", "think_leak"),
    "mrc_boolean:fault-truncated": ("truncated", "too_long"),
    "mrc_boolean:fault-empty": ("empty", "empty"),
    "mrc_boolean:fault-english": ("english", "lang"),
    "mrc_boolean:fault-trailing": ("trailing", "no_answer_line"),
    "mrc_boolean:fault-new_article": ("new_article", None),
}
#: 자유 글 고장
SRW_FAULTS_FREE = {
    "open_qa:fault-drop_number": ("drop_number", "facts_lost"),
    "open_qa:fault-english": (
        "english",
        "facts_lost",
    ),  # 영어 글은 숫자·조문을 잃음 — 처음 걸린 사유 facts_lost(lang 보다 앞)
}


def mixed_records() -> list[dict[str, Any]]:
    r = [
        _rec("article_number:law:FX1:제2조", "article_number",
             "「가상등록법」에서 「등록 기간」을(를) 정한 조문은 무엇입니까?\nA. 제1조\nB. 제2조\nC. 제3조\nD. 제4조" + TAIL,
             "「가상등록법」 제2조가 등록 기간을 정한다.\n답: B", _mmeta("article_number", "mcq", "norm", doc="law:FX1", unit="제2조")),
        _rec("mrc_boolean:qa:fx:1", "mrc_boolean", BOOL_USER, "글에 도서관을 열었다고 적혀 있다.\n답: 예",
             _mmeta("mrc_boolean", "polarity", "reading", doc="fx:doc:1", mode="embedded")),
        _rec("exam_fx:qa:1", "exam_fx", "다음 가운데 옳은 것은?\n① 가\n② 나\n③ 다\n④ 라", "풀이: 셋째가 옳다.\n답: (3)",
             _mmeta("exam_fx", "mcq", "norm", doc="fx:exam:1", rw=False)),
        _rec("exam_fx:qa:2", "exam_fx", "다음 가운데 옳은 것은?\n① 가\n② 나", "답: 2",
             _mmeta("exam_fx", "mcq", "norm", doc="fx:exam:2", rw=False)),
        _rec("open_qa:qa:1", "open_qa", "주소를 정하면 언제까지 등록하나요?", FREE_ASST,
             _mmeta("open_qa", "open", "norm", doc="fx:open:1", rw=False)),
        _rec("open_qa:qa:2", "open_qa", "등록 절차를 설명해 주세요.", "등록은 주소지 관청에서 합니다. 신분증을 가져갑니다.",
             _mmeta("open_qa", "open", "norm", doc="fx:open:2", rw=False, span=[0, 10])),
        _rec("dialog:qa:1", "dialog", "", "", _mmeta("dialog", "open", "norm", doc="fx:dlg:1", rw=False),
             msgs=[{"role": "system", "content": "참고 자료"}, {"role": "user", "content": "물음"}, {"role": "assistant", "content": "대답"}]),
    ]  # fmt: skip
    for rid in SRW_FAULTS_ANSWER:
        r.append(_rec(rid, "mrc_boolean", BOOL_USER, "글에 도서관을 열었다고 적혀 있다.\n답: 예",
                      _mmeta("mrc_boolean", "polarity", "reading", doc=f"fx:doc:{rid}", mode="embedded")))  # fmt: skip
    for rid in SRW_FAULTS_FREE:
        r.append(
            _rec(
                rid,
                "open_qa",
                "주소를 정하면 언제까지 등록하나요?",
                FREE_ASST,
                _mmeta("open_qa", "open", "norm", doc=f"fx:{rid}", rw=False),
            )
        )
    return sorted(r, key=lambda x: x["id"])


def many_mixed(n: int) -> list[dict[str, Any]]:
    """덩이 여럿(SRW_CHUNK_V1 = 256)용 — 같은 꼴 예/아니오 기록 n 개."""
    return [
        _rec(f"mrc_boolean:bulk:{i:05d}", "mrc_boolean", BOOL_USER, "글에 도서관을 열었다고 적혀 있다.\n답: 예",
             _mmeta("mrc_boolean", "polarity", "reading", doc=f"fx:bulk:{i}", mode="embedded"))
        for i in range(n)
    ]  # fmt: skip


def _common(out: Path) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    clean = X.write_artifact(out, tool="prep", name="fx-clean", type_="clean_text_jsonl",
                             shards={"documents": [[{"id": "law:FX1", "source": "law", "text": X.LAW, "metadata": {}}]]})  # fmt: skip
    reg = X.write_artifact(
        out, tool="pbench", name="fx-ids", type_="id_registry", shards={"units": [[]]}
    )
    blk = X.write_artifact(
        out, tool="pbench", name="fx-blocklist", type_="blocklist", jsons={"blocklist.json": {}}
    )
    return clean, reg, blk


def _lineage(
    clean: dict[str, str], reg: dict[str, str], blk: dict[str, str]
) -> list[dict[str, str]]:
    return [{"role": "clean", "content_id": clean["content_id"]}, {"role": "registry", "content_id": reg["content_id"]},
            {"role": "blocklist", "content_id": blk["content_id"]}]  # fmt: skip


def ckpt_json() -> dict[str, Any]:
    c = X.checkpoint_json(repo="fx/it", family="gemma")
    c["bos"] = {"prefix_ids": [2], "source": "chat_template_head"}
    return c


ENTRY = {"repo": "fx/it", "revision": X.REV, "kind": "instruct", "family": "gemma", "license": "Apache-2.0",
         "chat_template": "from_tokenizer", "thinking": {"default": "off", "off_method": "template_kwarg", "off_value": "enable_thinking"}}  # fmt: skip


def srw_world(
    out: Path,
    *,
    records: list[dict[str, Any]] | None = None,
    mixed_type: str = "mixed_training_jsonl",
) -> dict[str, Any]:
    clean, reg, blk = _common(out)
    rows = records if records is not None else mixed_records()
    mixed = X.write_artifact(out, tool="mix", name="fx-mix", type_=mixed_type, shards={"records": [rows]},
                             parents=_lineage(clean, reg, blk))  # fmt: skip
    model = X.write_artifact(
        out,
        tool="ckpt",
        name="fx-it",
        type_="checkpoint_hf",
        jsons={"checkpoint.json": ckpt_json()},
    )
    ver = X.write_artifact(
        out,
        tool="trainset",
        name="fx-verifiers",
        type_="verifier",
        jsons={"verifiers.json": X.REAL_BUNDLE},
    )
    return {
        "mixed": mixed, "model": model, "verifier": ver, "evidence": [clean],
        "rewriter": "fx-it", "rewriter_entry": dict(ENTRY), "prohibited_models": ["gpt", "claude", "gemini", "llama"],
        "max_new": 1024, "facts_keep_min": 1.0, "on_fail": "keep_original", "seq_len": 4096,
        "num_engines": 1, "engine": "fake", "batch": 4, "seed": 0,
    }  # fmt: skip


# ── selfgen ──────────────────────────────────────────────────────────────────


def _gmeta(doc: str, *, family: str = "general", safety: str | None = None) -> dict[str, Any]:
    return {
        "source": "fx_general", "source_doc_id": doc, "unit_key": None, "group_id": f"g:{doc}", "split": "train", "rule_version": "general-1",
        "qa": None, "task": {"family": family, "form": "open", "share_tags": [], "safety": safety},
        "qa_ref": {"qa_id": doc, "source": "fx_general"}, "context": None, "origin": {"method": "human", "model": None}, "exposure_key": f"qa:{doc}",
    }  # fmt: skip


SG_FAULTS = {"general_instruction:fx:fault-think": ("think", "think_leak"), "general_instruction:fx:fault-truncated": ("truncated", "too_long"),
             "general_instruction:fx:fault-empty": ("empty", "empty"), "general_instruction:fx:fault-think_empty": ("think_empty", None)}  # fmt: skip


def general_records(n_single: int = 12) -> list[dict[str, Any]]:
    r = [
        {"id": f"general_instruction:fx:{i:03d}", "task_name": "general_instruction",
         "messages": [{"role": "user", "content": f"지어낸 요청 {i} 를 설명해 주세요."}, {"role": "assistant", "content": f"지어낸 원 응답 {i}."}],
         "meta": _gmeta(f"fx:g:{i}")}
        for i in range(n_single)
    ]  # fmt: skip
    r.append({"id": "general_dialogue:fx:multi", "task_name": "general_dialogue",
              "messages": [{"role": "user", "content": "첫 물음"}, {"role": "assistant", "content": "첫 대답"},
                           {"role": "user", "content": "둘째 물음"}, {"role": "assistant", "content": "둘째 대답"}],
              "meta": _gmeta("fx:g:multi")})  # fmt: skip
    r.append({"id": "general_dialogue:fx:sys", "task_name": "general_dialogue",
              "messages": [{"role": "system", "content": "지어낸 참고 자료 글"}, {"role": "user", "content": "자료를 요약해 줘"},
                           {"role": "assistant", "content": "요약 대답"}, {"role": "user", "content": "더"}, {"role": "assistant", "content": "더 대답"}],
              "meta": _gmeta("fx:g:sys")})  # fmt: skip
    for rid in SG_FAULTS:
        r.append({"id": rid, "task_name": "general_instruction",
                  "messages": [{"role": "user", "content": "지어낸 요청"}, {"role": "assistant", "content": "지어낸 원 응답"}], "meta": _gmeta(rid)})  # fmt: skip
    return sorted(r, key=lambda x: x["id"])


def sg_world(
    out: Path, *, records: list[dict[str, Any]] | None = None, type_: str = "general_sft_jsonl"
) -> dict[str, Any]:
    clean, reg, blk = _common(out)
    rows = records if records is not None else general_records()
    recs = X.write_artifact(out, tool="trainset", name="fx-general-sft", type_=type_, shards={"records": [rows]},
                            parents=_lineage(clean, reg, blk))  # fmt: skip
    model = X.write_artifact(
        out,
        tool="ckpt",
        name="fx-it",
        type_="checkpoint_hf",
        jsons={"checkpoint.json": ckpt_json()},
    )
    return {
        "records": recs, "model": model, "generator": "fx-it", "generator_entry": dict(ENTRY), "deploy_start": "fx-it", "pair": "fx-it",
        "prohibited_models": ["gpt", "claude", "gemini", "llama"], "take": 1000, "num_engines": 1, "engine": "fake", "batch": 4, "seed": 0,
    }  # fmt: skip


def run(command: str, params: dict[str, Any], out: Path, run_dir: Path, *, env: dict[str, str] | None = None,
        extra: tuple[str, ...] = (), src: Path = TOOL_SRC) -> tuple[int, dict, str]:  # fmt: skip
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    e.update(env or {})
    code = f"import sys; sys.path.insert(0, {str(src)!r}); from pmodel_respgen.cli import main; raise SystemExit(main())"
    r = subprocess.run([sys.executable, "-I", "-c", code, command, "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir), *extra],
                       capture_output=True, text=True, timeout=300, cwd=run_dir, env=e, check=False)  # fmt: skip
    st = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    return r.returncode, (json.loads(st.read_text()) if st.is_file() else {}), r.stdout + r.stderr


def faults_env(
    *maps: dict[str, tuple[str, Any]], extra: dict[str, Any] | None = None
) -> dict[str, str]:
    d: dict[str, Any] = {rid: mode for m in maps for rid, (mode, _want) in m.items()}
    d.update(extra or {})
    return {FAULT_ENV: json.dumps(d, ensure_ascii=False)}
