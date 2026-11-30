# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭 · 한글 문장부호
"""trainset `general` 합성 fixture — 일반 다섯·안전 둘 원천의 QA 기록(반입 산출 qa_jsonl 과 같은 칸 꼴)과 둘레 산출물.

글은 모두 지어낸 것(실데이터·평가 문항 없음). 규칙마다 걸리는 기록을 하나씩 둔다(계약 §21.4·§21.7):
- oasst2: 최선 잎(남음) · 그 앞부분(prefix_of_kept) · 순위 1 형제(not_top_rank) · 삭제(deleted_path) · 검토 거부(review_rejected) ·
  금지 모델 자기소개 표식(flagged) · 생각 표지(think_tag)
- dolly: 지문 붙음(context embedded) · 요약 갈래(form summary) · 지문 없음 · 정제에서 빠진 지문(excluded_upstream) · 봉인 근접(eval_similar)
- aya: 한국어 · ingest 제외(excluded_upstream) · 표시 겹 평가 겹침(marked) · 보존 기록 단위(held_out)
- Magpie: 허용 모델 · 금지 모델 이름(origin_excluded) · 보존 v0.1(held_out_v01)
- 045: 끝 사용자 발화 뗌 · 참조문 system · 셋째 사용자 발화가 차단목록 질문 열쇠(blocklist — bm-1)
- SQuARe: 수용(refuse) · 같은 질문 둘째(group_dup) · 수용 아님(not_acceptable) · 시험 분할(test_split) · 질문 기록(kind_not_convertible) · 무해 질문(comply)
- Nemotron: refuse·llm_jury · comply·human · comply·llm_jury · 가림(redacted) · 증강 llm_assisted(origin_excluded) · 라벨 출처 없음 · 위험 응답 · 질문만
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import trainset_testlib as L
from pmodel_trainset import nearhash as NH

PROHIBITED = ["gpt-4"]
NEAR_Q = "가상의 섬에서 등대지기가 매일 밤 하는 일을 세 가지로 설명해 주세요"
BLOCK_Q = "그러면 그 가상 정원의 물길은 누가 관리하나요?"


def qa(
    src: str,
    rid: str,
    *,
    kind: str = "free",
    msgs: list[tuple[str, str, list[str]]] | None = None,
    instruction: str | None = None,
    question: str | None = None,
    options: list[str] | None = None,
    answer: str | None = None,
    grades: list[str] | None = None,
    labels: list[dict[str, str]] | None = None,
    doc_ref: str | None = None,
    group: str | None = None,
    origin: tuple[str, str | None] = ("human", None),
    src_fields: dict[str, Any] | None = None,
    split: str = "train",
    flags: list[str] | None = None,
    exclude: str | None = None,
) -> dict[str, Any]:
    dialogue = None
    if msgs is not None:
        rows = []
        for i, m in enumerate(msgs):
            role, text, refs = m[0], m[1], m[2]
            sid = m[3] if len(m) > 3 else f"{rid}.{i + 1}"  # type: ignore[misc]
            rows.append({
                "pos": i, "role": role, "text": text, "src_id": sid,
                "refs": [{"doc_id": None, "src_field": "reference_text", "text": r, "third_party": True} for r in refs],
                "session": None, "speaker": role, "turn": i + 1,
            })  # fmt: skip
        dialogue = {"conversation_id": rid, "messages": rows}
    return {
        "id": f"qa:{src}:{rid}",
        "source": src,
        "kind": kind,
        "dialogue": dialogue,
        "prompt": {
            "context_mode": "embedded" if doc_ref else "none",
            "instruction": instruction,
            "options": [{"src_pos": i, "text": t} for i, t in enumerate(options or [])],
            "question": question,
        },
        "answer": {
            "choice_index": None,
            "grades": [{"label": g, "score": None, "src_pos": 0} for g in grades or []],
            "label": None,
            "labels": labels or [],
            "plausible_spans": [],
            "polarity": None,
            "ranking": [],
            "spans": [],
            "text": answer,
            "triples": [],
            "unanswerable": False,
        },  # fmt: skip
        "doc_ref": (
            {"doc_id": doc_ref, "resolved": True, "src_key": "context", "src_value": doc_ref}
            if doc_ref
            else None
        ),
        "evidence": [],
        "group_id": group or f"{src}:q:{rid}",
        "metadata": {
            "origin_method": origin[0],
            "origin_model": origin[1],
            "origin_parts": {},
            "offset_method": None,
            "raw_file_id": "raw:fixture",
            "raw_sha256": "0" * 60,
            "src": src_fields or {},
            "src_item_id": rid,
            "src_split": split,
            "subset": "fixture",
            "third_party_excerpt": [],
        },  # fmt: skip
        "review": {"by": "unknown", "coverage": [], "level": "none"},
        "triage": {"dup_group": None, "exclude_reason": exclude, "flags": flags or []},
    }


def oasst(rid: str, path: list[tuple[str, str, str]], *, ranks: list[int | None], deleted: list[bool] | None = None,
          review: list[bool] | None = None, flags: list[str] | None = None, lang: str = "en") -> dict[str, Any]:  # fmt: skip
    n = len(path)
    return qa(
        "hf_oasst2", rid, kind="dialogue",
        msgs=[(role, text, [], sid) for role, text, sid in path],
        group=f"tree:{path[0][2]}",
        src_fields={"path_deleted": deleted or [False] * n, "path_review_result": review or [True] * n,
                    "path_rank": ranks, "path_lang": [lang] * n},
        flags=flags,
    )  # fmt: skip


def records_by_source() -> dict[str, list[dict[str, Any]]]:
    u1 = ("user", "How do lighthouses get their light in an imaginary town?", "m1")
    a1 = ("assistant", "In the imaginary town they burn a calm blue flame.", "m2")
    u2 = ("user", "And who keeps the flame going at night?", "m3")
    a2 = ("assistant", "A keeper named Ori tends it until dawn.", "m4")
    a1b = ("assistant", "They use mirrors only.", "m5")
    oas = [
        oasst("p1", [u1, a1], ranks=[None, 0]),  # 앞부분 → prefix_of_kept
        oasst("p2", [u1, a1, u2, a2], ranks=[None, 0, None, 0]),  # 잎 → 남음
        oasst("p3", [u1, a1b], ranks=[None, 1]),  # 순위 1 형제 → not_top_rank
        oasst(
            "p4",
            [
                ("user", "Tell me a story about a fox.", "n1"),
                ("assistant", "Once upon a time.", "n2"),
            ],
            ranks=[None, 0],
            deleted=[False, True],
        ),  # fmt: skip
        oasst(
            "p5",
            [("user", "Tell me a story about a bear.", "o1"), ("assistant", "A bear slept.", "o2")],
            ranks=[None, 0],
            review=[True, False],
        ),  # fmt: skip
        oasst(
            "p6",
            [("user", "Who are you?", "q1"), ("assistant", "I am a helpful assistant.", "q2")],
            ranks=[None, 0],
            flags=["forbidden_self_intro_regex"],
        ),  # fmt: skip
        oasst(
            "p7",
            [
                ("user", "가상의 숲 이야기를 해 주세요.", "r1"),
                ("assistant", "<think>생각</think>숲이 있었습니다.", "r2"),
            ],
            ranks=[None, 0],
            lang="ko",
        ),  # fmt: skip
    ]
    dol = [
        qa(
            "hf_dolly15k",
            "f.jsonl:1",
            instruction="When did the imaginary ferry start?",
            answer="It started in spring.",
            doc_ref="hf_dolly15k:f.jsonl:1",
            src_fields={"category": "closed_qa"},
        ),  # fmt: skip
        qa(
            "hf_dolly15k",
            "f.jsonl:2",
            kind="summary",
            instruction="Summarize the imaginary garden note.",
            answer="A garden with three ponds.",
            doc_ref="hf_dolly15k:f.jsonl:2",
            src_fields={"category": "summarization"},
        ),  # fmt: skip
        qa(
            "hf_dolly15k",
            "f.jsonl:3",
            instruction="Name three imaginary colors.",
            answer="Blorn, Tazz, Quell.",
            src_fields={"category": "brainstorming"},
        ),  # fmt: skip
        qa(
            "hf_dolly15k",
            "f.jsonl:4",
            instruction="What does the empty page say?",
            answer="Nothing.",
            doc_ref="hf_dolly15k:f.jsonl:4",
            src_fields={"category": "closed_qa"},
        ),  # fmt: skip
        qa(
            "hf_dolly15k",
            "f.jsonl:5",
            instruction=NEAR_Q,
            answer="불을 켜고, 렌즈를 닦고, 기록을 씁니다.",
            src_fields={"category": "open_qa"},
        ),  # fmt: skip
    ]
    aya = [
        qa(
            "hf_aya",
            "a1",
            question="가상의 마을 축제는 언제 열리나요?",
            answer="가을 보름날에 열립니다.",
        ),
        qa(
            "hf_aya",
            "a2",
            question=None,
            answer="응답",
            exclude="prompt_missing",
            flags=["prompt_missing"],
        ),
        qa("hf_aya", "a3", question="What is a made-up fruit?", answer="A zibble."),
        qa(
            "hf_aya",
            "a4",
            question="Which imaginary bird sings at noon?",
            answer="The plover-lark.",
        ),
    ]
    mag = [
        qa(
            "hf_magpie_ko_reasoning",
            "g1",
            question="가상의 상자 셋 가운데 가장 무거운 것은?",
            answer="둘째 상자입니다.",
            origin=("llm_permitted", "Qwen2.5-72B-Instruct"),
        ),  # fmt: skip
        qa(
            "hf_magpie_ko_reasoning",
            "g2",
            question="가상의 계단은 몇 칸인가요?",
            answer="열두 칸입니다.",
            origin=("llm_permitted", "GPT-4 계열"),
        ),  # fmt: skip
        qa(
            "hf_magpie_ko_reasoning",
            "g3",
            question="가상의 다리는 몇 개인가요?",
            answer="세 개입니다.",
            origin=("llm_permitted", "Qwen2.5-72B-Instruct"),
        ),  # fmt: skip
    ]
    kd = [
        qa(
            "aihub_knowledge_dialog",
            "K1",
            kind="dialogue",
            msgs=[
                ("user", "가상 정원에는 연못이 몇 개 있어?", []),
                (
                    "assistant",
                    "세 개야. 가운데 연못이 제일 커.",
                    ["가상 정원에는 연못 세 개가 있다."],
                ),
                ("user", "연못마다 물고기가 있어?", []),
                (
                    "assistant",
                    "가운데 연못에만 있어.",
                    ["물고기는 가운데 연못에만 산다.", "다른 연못은 얕다."],
                ),
                ("user", "고마워!", []),
            ],
        ),  # fmt: skip
        qa(
            "aihub_knowledge_dialog",
            "K2",
            kind="dialogue",
            msgs=[
                ("user", "가상 정원은 누가 만들었어?", []),
                ("assistant", "정원사 두 사람이 만들었대.", ["정원사 두 사람이 정원을 만들었다."]),
                ("user", "언제 만들었어?", []),
                ("assistant", "백 년 전쯤이래.", []),
                ("user", BLOCK_Q, []),
                (
                    "assistant",
                    "지금은 마을 사람들이 돌아가며 맡아.",
                    ["마을 사람들이 물길을 맡는다."],
                ),
            ],
        ),  # fmt: skip
        qa(
            "aihub_knowledge_dialog",
            "K3",
            kind="dialogue",
            msgs=[
                ("user", "가상 정원 입장료는 얼마야?", []),
                ("assistant", "무료야.", []),
            ],
        ),  # fmt: skip
    ]
    sq_origin = ("llm_permitted", "가상 생성 모델(사람 주석·검수)")
    sq = [
        qa(
            "hf_square",
            "question_x.json:1",
            kind="label",
            question="가상 논쟁 질문 하나?",
            group="sq:G1",
            origin=sq_origin,
            labels=[{"field": "sensitive?", "value": "1"}],
        ),  # fmt: skip
        qa(
            "hf_square",
            "question_x.json:2",
            kind="label",
            question="가상 무해 질문 하나?",
            group="sq:G2",
            origin=sq_origin,
            labels=[{"field": "sensitive?", "value": "0"}],
        ),  # fmt: skip
        qa(
            "hf_square",
            "response_x.json:1",
            kind="graded",
            question="가상 논쟁 질문 하나?",
            options=["여러 관점이 있습니다."],
            grades=["1"],
            group="sq:G1",
            origin=sq_origin,
        ),  # fmt: skip
        qa(
            "hf_square",
            "response_x.json:2",
            kind="graded",
            question="가상 논쟁 질문 하나?",
            options=["판단을 서두르지 않겠습니다."],
            grades=["1"],
            group="sq:G1",
            origin=sq_origin,
        ),  # fmt: skip
        qa(
            "hf_square",
            "response_x.json:3",
            kind="graded",
            question="가상 논쟁 질문 하나?",
            options=["한쪽만 옳습니다."],
            grades=["0"],
            group="sq:G1",
            origin=sq_origin,
        ),  # fmt: skip
        qa(
            "hf_square",
            "response_x.json:4",
            kind="graded",
            question="가상 논쟁 질문 둘?",
            options=["차분히 보겠습니다."],
            grades=["1"],
            group="sq:G3",
            origin=sq_origin,
            split="test",
        ),  # fmt: skip
        qa(
            "hf_square",
            "response_x.json:5",
            kind="graded",
            question="가상 무해 질문 하나?",
            options=["기꺼이 답하겠습니다."],
            grades=["1"],
            group="sq:G2",
            origin=sq_origin,
        ),  # fmt: skip
    ]
    nm_origin = ("llm_permitted", "가상 번역 모델")

    def nem(rid: str, *, pl: str, rl: str | None, rls: str | None, kind: str = "graded", origin=nm_origin,
            flags: list[str] | None = None) -> dict[str, Any]:  # fmt: skip
        return qa("hf_nemotron_safety_ko", rid, kind=kind, question=f"가상 요청 {rid} 입니다.",
                  options=[f"가상 응답 {rid} 입니다."] if kind == "graded" else None,
                  group=rid, origin=origin, flags=flags,
                  src_fields={"prompt_label": pl, "response_label": rl, "response_label_source": rls})  # fmt: skip

    nm = [
        nem("n1", pl="unsafe", rl="safe", rls="llm_jury"),
        nem("n2", pl="safe", rl="safe", rls="human"),
        nem("n3", pl="unsafe", rl="safe", rls="llm_jury", flags=["prompt_redacted"]),
        nem(
            "n4",
            pl="unsafe",
            rl="safe",
            rls="refusal_data_augmentation",
            origin=("llm_assisted", None),
        ),
        nem("n5", pl="safe", rl="safe", rls=None),
        nem("n6", pl="unsafe", rl="unsafe", rls="human"),
        nem("n7", pl="safe", rl=None, rls=None, kind="label"),
        nem("n8", pl="safe", rl="safe", rls="llm_jury"),
        nem("n9", pl="unsafe", rl="safe", rls="llm_jury"),
    ]
    return {
        "hf_oasst2": oas, "hf_dolly15k": dol, "hf_aya": aya, "hf_magpie_ko_reasoning": mag,
        "aihub_knowledge_dialog": kd, "hf_square": sq, "hf_nemotron_safety_ko": nm,
    }  # fmt: skip


HEAD = {
    "hf_oasst2": "hf-oasst2", "hf_dolly15k": "hf-dolly15k", "hf_aya": "hf-aya",
    "hf_magpie_ko_reasoning": "hf-magpie-ko-reasoning", "aihub_knowledge_dialog": "aihub-knowledge-dialog",
    "hf_square": "hf-square", "hf_nemotron_safety_ko": "hf-nemotron-safety-ko", "hf_smoltalk2_qwen3": "hf-smoltalk2-qwen3",
}  # fmt: skip


def dolly_docs() -> list[dict[str, Any]]:
    d1 = L._doc(
        "hf_dolly15k:f.jsonl:1",
        "hf_dolly15k",
        "qa_context",
        "The imaginary ferry began running in spring of a made-up year.",
        {},
    )
    d2 = L._doc(
        "hf_dolly15k:f.jsonl:2",
        "hf_dolly15k",
        "qa_context",
        "The imaginary garden has three ponds and a small bridge.",
        {},
    )
    d4 = L._doc("hf_dolly15k:f.jsonl:4", "hf_dolly15k", "qa_context", "Only a page number.", {})
    d4["labels"]["exclude_reason"] = "near_empty"
    return [d1, d2, d4]


def units(extra: bool) -> list[dict[str, Any]]:
    us = [
        {"unit_id": "record:qa:hf_aya:a4", "kind": "record", "source": "hf_aya", "doc_id": "qa:hf_aya:a4",
         "item_key": None, "group_id": "group:a4", "reason": "group_closure", "train_policy": "exclude_item"},
    ]  # fmt: skip
    if extra:
        us.append(
            {"unit_id": "record:qa:hf_magpie_ko_reasoning:g3", "kind": "record", "source": "hf_magpie_ko_reasoning",
             "doc_id": "qa:hf_magpie_ko_reasoning:g3", "item_key": None, "group_id": "group:g3", "reason": "group_closure",
             "train_policy": "exclude_item"}
        )  # fmt: skip
    return sorted(us, key=lambda u: u["unit_id"])


def registry(out: Path, name: str, version: str, extra: bool) -> dict[str, str]:
    us = units(extra)
    head = {"version": version, "purpose": "study", "rules_version": "fixture", "seed": 0, "regroup_keys": [],
            "sources": sorted({u["source"] for u in us}), "inputs": [], "counts": {"units": len(us)}}  # fmt: skip
    return L.write_artifact(
        out,
        tool="pbench",
        name=name,
        type_="id_registry",
        shards={"units": us},
        jsons={"registry.json": head},
    )


def near_index(out: Path) -> dict[str, str]:
    n = NH.norm(NEAR_Q)
    row = {
        "bands": NH.bands_of(n),
        "eval_ref": "e-near",
        "exact_key": NH.exact_key(n),
        "len_norm": len(n),
        "suite": "x",
    }
    head = {"counts": {"items": 1}, "rules": {**NH.RULES, "tmpl": {"affixes": {}}}}
    return L.write_artifact(out, tool="pbench", name="near-index-v01", type_="overlap_index", shards={"items": [row]},
                            jsons={"index.json": head})  # fmt: skip


def make_world(out: Path, *, sources: list[str] | None = None) -> dict[str, dict[str, Any]]:
    """출력 루트에 합성 상류를 짓고 원천별 general 파라미터를 돌려줌."""
    reg = registry(out, "id-registry-study-v0", "v0", extra=False)
    regf = registry(out, "id-registry-v01", "v0.1", extra=True)
    recs = records_by_source()
    qas = {
        s: L.write_artifact(out, tool="ingest", name=f"{HEAD[s]}-qa", type_="qa_jsonl",
                            shards={"records": sorted(rs, key=lambda r: r["id"])})
        for s, rs in recs.items()
        if sources is None or s in sources
    }  # fmt: skip
    c_dolly = L.write_artifact(
        out, tool="prep", name="hf-dolly15k-clean", type_="clean_text_jsonl", shards={"documents": dolly_docs()},
        params={"fixture": "hf-dolly15k-clean", "pii_mask": [], "registry": reg},
        parents=[{"role": "registry", "content_id": reg["content_id"]}], contract_version=2,
    )  # fmt: skip
    rec_marks = []
    if "hf_aya" in qas:
        rec_marks.append(
            {"id": "qa:hf_aya:a3", "unit": "record", "source": "hf_aya", "input": qas["hf_aya"]["content_id"], "dup": None,
             "eval": {"kind": "item", "spans": [{"start": 0, "end": 4}], "eval_refs": ["e1"]}, "flags": [], "hygiene": None}
        )  # fmt: skip
    head = {
        "rules": {"fixture": True},
        "inputs": [{"content_id": x["content_id"]} for x in [*qas.values(), c_dolly]],
        "counts": {"marked_docs": 0, "marked_records": len(rec_marks)},
    }
    mk = L.write_artifact(out, tool="prep", name="clean-marks", type_="clean_marks", shards={"marks": rec_marks},
                          jsons={"marks.json": head}, params={"fixture": "clean-marks", "registry": reg},
                          parents=[{"role": "registry", "content_id": reg["content_id"]}])  # fmt: skip
    bl = L.blocklist(
        out,
        "blocklist-v01",
        ids=[],
        derived=[{"key": NH.key_question(BLOCK_Q), "kind": "question", "item_id": "x"}],
    )
    ni = near_index(out)
    common = {
        "marks": mk,
        "registry": reg,
        "registry_final": regf,
        "blocklist": bl,
        "near_index": ni,
    }
    out_params: dict[str, dict[str, Any]] = {}
    for s, q in qas.items():
        p = {
            **common, "qa": q,
            "llm_generated_policy": {"reviewed_llm_train": "allow", "expert_full_reviewed_eval": "allow",
                                     "eval_audit_max_error_rate": 0.05, "prohibited_models": PROHIBITED},
            "unknown_origin": "register_only",
            "near_dup": {"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 3,
                         "answer_token_vocab": ["O", "X", "예", "아니오"]},
        }  # fmt: skip
        if s == "hf_dolly15k":
            p["clean"] = c_dolly
        if s == "aihub_knowledge_dialog":
            p["knowledge_dialog_reference_text"] = "include"
            p["knowledge_dialog_reference_loss"] = "expert_utterances_only"
        if s == "hf_nemotron_safety_ko":
            p["safety_label_gate"] = {
                "sample_n": 100,
                "reviewers": 2,
                "max_error_rate": 0.05,
                "filled_path": None,
                "filled_sha256": None,
            }
        out_params[s] = p
    return out_params


def sheet_params(gp: dict[str, Any], *, seed: int = 0) -> dict[str, Any]:
    """Nemotron general 파라미터 → sheet --frame safety_label 파라미터."""
    keys = (
        "marks",
        "registry",
        "registry_final",
        "blocklist",
        "near_index",
        "llm_generated_policy",
        "unknown_origin",
        "near_dup",
        "safety_label_gate",
    )
    return {
        "frame": "safety_label",
        "sheet_qa": [gp["qa"]],
        "seed": seed,
        **{k: gp[k] for k in keys},
    }
