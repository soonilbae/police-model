# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, E501 — 모듈 한 글자 별칭, 원천 이름 S, 지어낸 기록 글이 긴 줄
"""respgen 합성 fixture — 지어낸 원천 하나(fx_src)의 trainset 꼴 지시학습 기록과 둘레 산출물(정제 문서·보존 목록·차단목록·체크포인트·검증기 묶음).

실데이터·실존 인물·기출 문항 글을 쓰지 않는다. 대상 표 RW_SCOPE_V1 의 꼴마다 기록을 하나 이상 두고, 경계 사례를 하나씩:
- mrc_choice 지문 안에 「I. 개요」 줄(보기 덩이로 잘못 읽으면 안 됨 — 첫 구현이 실데이터 016·151 에서 208건을 잘못 거부 ㉠)
- mrc_span 여러 줄 스팬(실데이터 2,442건 ㉠ — 한 줄로 접어 답 줄)
- reference_articles 의 「제」 없는 조 표기 → gold_unverifiable(실데이터 233건 ㉠)
- 대상 밖 꼴 둘(open·summary) — 그대로 통과
- 가짜 엔진 고장 손잡이용 mrc_boolean 여덟(fault-*)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from pmodel_respgen import _frame as F
from pmodel_respgen import consts as K
from pmodel_respgen._vendor import manifest as M

TOOL_SRC = Path(__file__).resolve().parents[1] / "src"
ALLOW = dict.fromkeys(M.RIGHT_ACTIONS, "allow")
REV = "a" * 40
REAL_BUNDLE = {
    "verify_version": "vf-3",
    "tree_digest": "9d19f53e3e90993ac2fc15f59c0fbe2044f34f6fd74357b329f18248502cc1c3",
    "verifiers": [
        {"ref": k, "sha256": v, "family": None, "deps": [], "answer_format": ""}
        for k, v in K.VERIFIERS_V1.items()
    ],
    "aliases": {},
    "probes": {},
}
FAULTS = {
    "mrc_boolean:fault-1": "no_line",
    "mrc_boolean:fault-2": "wrong",
    "mrc_boolean:fault-3": "long",
    "mrc_boolean:fault-4": "english",
    "mrc_boolean:fault-5": "think",
    "mrc_boolean:fault-6": "think_open",
    "mrc_boolean:fault-7": "truncated",
    "mrc_boolean:fault-8": "trailing",
}
#: 고장 꼴 → 기대 처분(None = 통과)
FAULT_EXPECT = {
    "no_line": "no_answer_line",
    "wrong": "answer_mismatch",
    "long": "too_long",
    "english": "lang",
    "think": None,
    "think_open": "no_answer_line",
    "truncated": "too_long",
    "trailing": "too_long",
}


def write_artifact(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    shards: dict[str, list[list[dict[str, Any]]]] | None = None,
    jsons: dict[str, Any] | None = None,
    parents: list[dict[str, str]] | None = None,
    rights: dict[str, str] | None = None,
) -> dict[str, str]:
    """shards = {하위 폴더: [샤드별 줄 목록]} — 샤드 경계를 시험이 정함(재개 시험이 샤드 둘을 씀)."""
    w = M.ArtifactWriter(out, tool=tool, name=name)
    for sub, parts in (shards or {}).items():
        for i, rows in enumerate(parts):
            F.write_jsonl_zst(w.path / sub / f"shard_{i:06d}.jsonl.zst", rows)
    for fname, doc in (jsons or {}).items():
        F.write_json(w.path / fname, doc)
    body = {
        "tool": tool, "tool_version": "0.0.0", "role": "fixture", "command": "fixture", "contract_version": 1,
        "params": {"fixture": name}, "params_hash_excludes": [], "parents_in_run": {},
    }  # fmt: skip
    ps = parents or []
    body["parents_in_run"] = {x["role"]: x["content_id"] for x in ps}
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, {})
    key = M.derivation_key(
        parents=ps, params_hash=M.params_hash(body["params"]), resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool, tool_version="0.0.0", engine=None, engine_versions=None, contract_version=1, source_digest=None,
        image_digest=None, tokenizer_line=None, chat_line=None, seed=None,
    )  # fmt: skip
    final = w.commit(
        {
            "contract_version": 1, "resumed_from": None, "derivation_key": key, "name": name, "type": type_,
            "provenance_class": "derived", "parents": ps,
            "producer": {"tool": tool, "tool_version": "0.0.0", "engine": None, "engine_versions": None, "image_digest": None, "git_sha": None},
            "params_hash": M.params_hash(body["params"]), "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None, "chat_line": None, "rights": rights or ALLOW, "measures": M.MEASURES_NAME,
        }
    )  # fmt: skip
    m = M.read_manifest(final)
    return {
        "ref": f"art://{tool}/{name}@fixture",
        "content_id": m["content_id"],
        "path": "<output>/" + final.relative_to(out).as_posix(),
    }


LAW = "# 가상등록법\n\n## 제1조(목적)\n이 법은 가상의 등록 절차를 정한다.\n\n## 제2조(등록 기간)\n등록대상자는 주소를 정한 날부터 30일 이내에 등록하여야 한다.\n\n## 제3조(신고)\n등록한 사람은 주소가 바뀌면 신고하여야 한다.\n"


def _meta(task: str, form: str, family: str, *, doc: str, unit: str | None, mode: str, answer: str, polarity: str | None = None,
          span: list[int] | None = None, source: str = "fx_src") -> dict[str, Any]:  # fmt: skip
    t: dict[str, Any] = {"family": family, "form": form, "share_tags": []}
    if polarity is not None:
        t["polarity"] = polarity
    if span is not None:
        t["evidence_span"] = span
    return {
        "source": source, "source_doc_id": doc, "unit_key": unit, "group_id": f"g:{doc}", "split": "train", "rule_version": "fx-1",
        "qa": {"question": "지어낸 질문", "answer": answer}, "task": t, "qa_ref": None,
        "context": {"doc_id": doc, "mode": mode, "chars": 0}, "exposure_key": f"{doc}#{unit or ''}",
    }  # fmt: skip


def rec(rid: str, task: str, user: str, asst: str, meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": rid,
        "task_name": task,
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": asst}],
        "meta": meta,
    }


PASSAGE = "# 가상 마을 소식\n\nI. 개요\n\n가상 마을은 올해 봄에 도서관을 새로 열었다. 개관일은 4월 2일이었다.\n\n질문: 가상 마을이 새로 연 시설은 무엇이야"


def base_records(source: str = "fx_src") -> list[dict[str, Any]]:
    """대상 표 꼴마다 하나 이상 + 경계 사례 + 대상 밖 둘(id 순 정렬 전)."""
    S = source
    r = [
        rec("article_number:law:FX1:제2조", "article_number",
            "「가상등록법」에서 「등록 기간」을(를) 정한 조문은 무엇입니까?\nA. 제1조\nB. 제2조\nC. 제3조\nD. 제4조\n답:", "B. 제2조",
            _meta("article_number", "mcq", "norm", doc="law:FX1", unit="제2조", mode="none", answer="제2조", source=S)),
        rec("mrc_choice:qa:fx:1", "mrc_choice",
            f"다음 글을 읽고 보기 가운데 질문의 답을 고르십시오.\n\n{PASSAGE}\nA. 체육관\nB. 도서관\nC. 시장\nD. 공원\n답:", "B. 도서관",
            _meta("mrc_choice", "mcq", "reading", doc="fx:doc:1", unit=None, mode="embedded", answer="도서관", source=S)),
        rec("mrc_boolean:qa:fx:1", "mrc_boolean",
            "다음 글을 읽고 질문에 「예」 또는 「아니오」로 답하십시오.\n\n가상 마을은 봄에 도서관을 열었다.\n\n질문: 가상 마을은 도서관을 열었어", "예",
            _meta("mrc_boolean", "polarity", "reading", doc="fx:doc:2", unit=None, mode="embedded", answer="예", polarity="예", source=S)),
        rec("holding_polarity:prec:FX9:판시사항#1", "holding_polarity",
            "다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n가상의 처분이 재량권을 넘었는지 여부\n「적극」 또는 「소극」으로 답하십시오.", "소극",
            _meta("holding_polarity", "polarity", "case", doc="prec:FX9", unit="판시사항#1", mode="none", answer="소극", polarity="소극", source=S)),
        rec("aihub_115_issue:qa:fx:1", "aihub_115_issue",
            "다음 글을 읽고 질문의 쟁점에 대한 판단(긍정 또는 부정), 그 근거, 참조조문을 쓰십시오.\n\n가상 재결서 글\n\n질문: 가상의 처분이 위법한가?",
            "판단: 부정\n근거: 가상 처분은 법령에 따른 것이어서 위법하다고 할 수 없다.\n참조조문: 가상등록법 제2조",
            _meta("aihub_115_issue", "polarity", "case", doc="fx:adj:1", unit=None, mode="doc", answer="부정", polarity="부정", span=[11, 40], source=S)),
        rec("mrc_span:qa:fx:1", "mrc_span",
            "다음 글을 읽고 질문에 답하십시오. 글에서 답을 찾을 수 없으면 「답 없음」이라고 답하십시오.\n\n가상 마을 도서관은 4월 2일에 열었다.\n\n질문: 도서관은 언제 열었어", "4월 2일",
            _meta("mrc_span", "span", "reading", doc="fx:doc:3", unit=None, mode="embedded", answer="4월 2일", source=S)),
        rec("mrc_span:qa:fx:2", "mrc_span",
            "다음 글을 읽고 질문에 답하십시오. 글에서 답을 찾을 수 없으면 「답 없음」이라고 답하십시오.\n\n안내 창구 : 가상 마을\n회관 1층\n\n질문: 안내 창구는 어디야", "가상 마을\n회관 1층",
            _meta("mrc_span", "span", "reading", doc="fx:doc:4", unit=None, mode="embedded", answer="가상 마을\n회관 1층", source=S)),
        rec("mrc_unanswerable:qa:fx:1", "mrc_unanswerable",
            "다음 글을 읽고 질문에 답하십시오. 글에서 답을 찾을 수 없으면 「답 없음」이라고 답하십시오.\n\n가상 마을은 도서관을 열었다.\n\n질문: 도서관장은 누구야", "답 없음",
            _meta("mrc_unanswerable", "unanswerable", "reading", doc="fx:doc:5", unit=None, mode="embedded", answer="답 없음", source=S)),
        rec("article_cloze:law:FX1:제2조:30일", "article_cloze",
            "다음 「가상등록법」 제2조(등록 기간)의 빈칸(＿＿)에 들어갈 값은 무엇입니까?\n등록대상자는 주소를 정한 날부터 ＿＿ 이내에 등록하여야 한다.", "30일",
            _meta("article_cloze", "cloze", "norm", doc="law:FX1", unit="제2조", mode="unit", answer="30일", source=S)),
        rec("charge_names:qa:fx:1", "charge_names",
            "다음 형사 사건의 기초사실을 읽고 죄명을 모두 적으십시오.\n\n지어낸 기초사실 글", "가상죄, 다른가상죄",
            _meta("charge_names", "set", "label", doc="fx:judg:1", unit=None, mode="embedded", answer="가상죄, 다른가상죄", source=S)),
        rec("reference_articles:qa:fx:1", "reference_articles",
            "다음 사건의 기초사실을 읽고 적용될 법령 조문을 모두 적으십시오.\n\n지어낸 기초사실 글", "가상등록법 시행령 61조",
            _meta("reference_articles", "set", "case", doc="fx:judg:2", unit=None, mode="embedded", answer="가상등록법 시행령 61조", source=S)),
        rec("deadline_calc:law:FX1:제2조:r1", "deadline_calc",
            "2021년 5월 6일에 가상 처분을 알았다. 마지막 날은 언제인가?\n\n참고 조문:\n- 가상법 제2조: 30일 안에 한다.",
            "1. 기산점: 2021년 5월 6일.\n2. 만료일: 2021년 6월 5일.\n답: 2021-06-05",
            _meta("deadline_calc", "date", "calc", doc="law:FX1", unit="제2조", mode="unit", answer="2021-06-05", source=S)),
        rec("criminal_statute_qa:qa:fx:1", "criminal_statute_qa",
            "[근거 조문] 「가상등록법」 제3조\n등록한 사람은 주소가 바뀌면 신고하여야 한다.\n\n질문: 주소가 바뀌면 어떻게 하나요?", "가상등록법 제3조에 따라 신고하여야 합니다.",
            _meta("criminal_statute_qa", "open", "norm", doc="law:FX1", unit="제3조", mode="unit", answer="가상등록법 제3조에 따라 신고하여야 합니다.", source=S)),
        rec("holding_to_summary:prec:FX9:판결요지", "holding_to_summary",
            "다음 판시사항에 대한 판결요지를 쓰십시오.\n가상의 처분이 재량권을 넘었는지 여부(소극)", "가상의 처분은 재량권 안에 있다.",
            _meta("holding_to_summary", "summary", "case", doc="prec:FX9", unit="판결요지", mode="none", answer="가상의 처분은 재량권 안에 있다.", source=S)),
    ]  # fmt: skip
    for rid in FAULTS:
        r.append(rec(rid, "mrc_boolean",
                     "다음 글을 읽고 질문에 「예」 또는 「아니오」로 답하십시오.\n\n가상 마을은 봄에 도서관을 열었다.\n\n질문: 가상 마을은 시장을 열었어", "아니오",
                     _meta("mrc_boolean", "polarity", "reading", doc=f"fx:doc:{rid}", unit=None, mode="embedded", answer="아니오", polarity="아니오", source=S)))  # fmt: skip
    return sorted(r, key=lambda x: x["id"])


def checkpoint_json(*, repo: str = "fx/instruct", rev: str = REV, chat: str = "from_tokenizer", off: str = "template_kwarg",
                    license_: str = "Apache-2.0", family: str = "qwen") -> dict[str, Any]:  # fmt: skip
    return {
        "arch": "qwen3", "dtype": "bf16", "format": "hf", "model_family": family, "params": 1000, "step": 0, "tokens_seen": 0,
        "declaration": {"arch": "qwen3", "chat_template": chat, "license": license_, "released": "2025-01-01",
                        "thinking": {"default": "on", "off_method": off, "off_value": "enable_thinking" if off != "none" else None}},
        "init": {"mode": "pretrained", "repo": repo, "revision": rev}, "source": {"repo": repo, "revision": rev, "receipt": None},
        "tokenizer_line": "sha256:" + "0" * 64,
    }  # fmt: skip


def world(out: Path, *, records: list[dict[str, Any]] | None = None, shards: int = 1, ckpt: dict[str, Any] | None = None,
          bundle: dict[str, Any] | None = None, evidence: bool = True) -> dict[str, Any]:  # fmt: skip
    """출력 루트에 둘레 산출물을 짓고 rewrite 파라미터를 돌려준다."""
    clean = write_artifact(out, tool="prep", name="fx-clean", type_="clean_text_jsonl",
                           shards={"documents": [[{"id": "law:FX1", "source": "law", "text": LAW, "metadata": {}}]]})  # fmt: skip
    reg = write_artifact(
        out, tool="pbench", name="fx-ids", type_="id_registry", shards={"units": [[]]}
    )
    blk = write_artifact(
        out, tool="pbench", name="fx-blocklist", type_="blocklist", jsons={"blocklist.json": {}}
    )
    rows = records if records is not None else base_records()
    k = max(1, (len(rows) + shards - 1) // shards)
    parts = [rows[i : i + k] for i in range(0, len(rows), k)]
    recs = write_artifact(out, tool="trainset", name="fx-sft", type_="sft_jsonl", shards={"records": parts},
                          parents=[{"role": "clean", "content_id": clean["content_id"]}, {"role": "registry", "content_id": reg["content_id"]},
                                   {"role": "blocklist", "content_id": blk["content_id"]}])  # fmt: skip
    model = write_artifact(
        out,
        tool="ckpt",
        name="fx-instruct",
        type_="checkpoint_hf",
        jsons={"checkpoint.json": ckpt or checkpoint_json()},
    )
    ver = write_artifact(
        out,
        tool="trainset",
        name="fx-verifiers",
        type_="verifier",
        jsons={"verifiers.json": bundle or REAL_BUNDLE},
    )
    return {
        "records": recs, "model": model, "verifier": ver, "evidence": [clean] if evidence else None,
        "pairs": {"fx-base": "fx-instruct"}, "primary": "fx-base", "deploy_start": None,
        "models": {
            "fx-base": {"repo": "fx/base", "revision": REV, "kind": "base", "family": "qwen", "license": "Apache-2.0"},
            "fx-instruct": {"repo": "fx/instruct", "revision": REV, "kind": "instruct", "family": "qwen", "license": "Apache-2.0",
                            "chat_template": "from_tokenizer", "thinking": {"default": "on", "off_method": "template_kwarg", "off_value": "enable_thinking"}},
        },
        "prohibited_models": ["gpt", "claude", "gemini", "llama"],
        "form": "rationale_then_answer_line", "keep": "answer_match_only", "engine": "fake", "batch": 4, "seed": 0,
    }  # fmt: skip


def run(
    params: dict[str, Any],
    out: Path,
    run_dir: Path,
    *,
    env: dict[str, str] | None = None,
    extra: tuple[str, ...] = (),
) -> tuple[int, dict, str]:
    import os  # noqa: PLC0415

    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    e.update(env or {})
    r = subprocess.run(
        [sys.executable, "-I", "-c",
         f"import sys; sys.path.insert(0, {str(TOOL_SRC)!r}); from pmodel_respgen.cli import main; raise SystemExit(main())",
         "rewrite", "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir), *extra],
        capture_output=True, text=True, timeout=300, cwd=run_dir, env=e,
    )  # fmt: skip
    st = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    return r.returncode, (json.loads(st.read_text()) if st.is_file() else {}), r.stdout + r.stderr


def precheck_doc(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "precheck.json").read_text())
