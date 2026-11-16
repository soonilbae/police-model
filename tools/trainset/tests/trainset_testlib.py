# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 한 글자 별칭 · 길이 L
"""trainset build 합성 fixture — 가상의 법령·판례 정제 문서와 그 둘레 산출물(표시 겹·보존 목록 v0·v0.1·차단목록·근접 색인·검증기 묶음).

실데이터를 쓰지 않는다(글은 모두 지어낸 가상 조문·가상 판례). 경계마다 걸리는 문서를 하나씩 둔다:
- prec:P2 — 보존 목록의 문서째 단위(항목 열쇠 빈 값, exclude_item) → T6·T7·T8 모두 held_out(TS-15 문서 단위)
- prec:P3 — 표시 겹의 평가 겹침(item) → 학습 뷰에서 빠짐 → marked
- prec:P4 — 차단목록 id 층 문서째 → blocklist
- prec:P5 — 판시사항 쟁점이 봉인 문항과 같은 글 → 근접 색인 완전 일치 → eval_similar
- prec:P6 — 판결요지·참조조문 없음 → section_missing
- prec:P7 — 판결요지 과제의 질문이 봉인 문항과 한 글자만 다름 → 근접 밴드 → eval_similar
- law:L1 제5조 — 보존 항목(v0) → held_out, 그 오답 보기 셋(씨앗 0) → distractor_of_held_out
- law:L1 제9조 — v0.1 에만 있는 보존 항목 → held_out_v01
- law:L2 제3조 — 차단목록 파생 층 열쇠(질문 + 정답) → article_number 만 blocklist
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from pmodel_trainset import _frame as F
from pmodel_trainset import bundle as B
from pmodel_trainset import doctasks as D
from pmodel_trainset import nearhash as NH
from pmodel_trainset._vendor import manifest as M

TOOL_SRC = Path(__file__).resolve().parents[1] / "src"
ALLOW = dict.fromkeys(M.RIGHT_ACTIONS, "allow")


def write_artifact(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    shards: dict[str, list[dict[str, Any]]] | None = None,
    jsons: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    parents: list[dict[str, str]] | None = None,
    rights: dict[str, str] | None = None,
    contract_version: int = 1,
    measures: dict[str, Any] | None = None,
) -> dict[str, str]:
    w = M.ArtifactWriter(out, tool=tool, name=name)
    for sub, rows in (shards or {}).items():
        F.write_sharded(w.path / sub, rows)
    for fname, doc in (jsons or {}).items():
        F.write_json(w.path / fname, doc)
    body = {
        "tool": tool,
        "tool_version": "0.0.0",
        "role": "fixture",
        "command": "fixture",
        "contract_version": contract_version,
        "params": params or {"fixture": name},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, measures or {})
    ps = parents or []
    key = M.derivation_key(
        parents=ps,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=contract_version,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    final = w.commit(
        {
            "contract_version": contract_version,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "derived",
            "parents": ps,
            "producer": {
                "tool": tool,
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights or ALLOW,
            "measures": M.MEASURES_NAME,
        }
    )
    m = M.read_manifest(final)
    return {
        "ref": f"art://{tool}/{name}@fixture",
        "content_id": m["content_id"],
        "path": "<output>/" + final.relative_to(out).as_posix(),
    }


# ───────────────────────────── 가상 문서 ─────────────────────────────

LAW1_ARTS = [
    ("제1조", "목적", "이 법은 가상 질서의 유지를 목적으로 한다."),
    (
        "제2조",
        "신고의 기한",
        "신고인은 사유가 생긴 날부터 30일 이내에 관할 관청에 신고하여야 한다.",
    ),
    ("제3조", "보관의 기간", "보관자는 물건을 6개월 동안 보관하고 그 뒤에 처분할 수 있다."),
    ("제4조", "출입의 제한", "누구든지 지정된 구역에 허가 없이 출입하여서는 아니 된다."),
    (
        "제5조",
        "보호의 조치",
        "담당자는 보호가 필요한 사람을 24시간을 넘지 아니하는 범위에서 보호할 수 있다.",
    ),
    ("제6조", "기록의 열람", "기록은 이해관계인이 청구하면 7일 이내에 열람하게 하여야 한다."),
    ("제7조", "수수료", "열람을 청구하는 사람은 1,000원의 수수료를 낸다."),
    (
        "제8조",
        "위원회의 구성",
        "위원회는 위원장 1명과 위원 9명으로 구성한다. 위원 9명 가운데 3명은 공무원으로 한다.",
    ),
    ("제9조", "보고의 의무", "관청은 매년 3월 31일까지 실적을 보고하여야 한다."),
    ("제10조", "벌칙", "제4조를 위반한 사람은 100만원 이하의 과태료를 부과한다."),
    ("제11조", None, "삭제"),
]
LAW2_ARTS = [
    ("제1조", "목적", "이 법은 가상 시설의 안전을 목적으로 한다."),
    ("제2조", "점검의 주기", "관리자는 시설을 2년마다 점검하고, 점검 기록은 2년 동안 둔다."),
    ("제3조", "점검 결과의 통보", "점검자는 점검을 마친 날부터 14일 이내에 결과를 통보한다."),
    ("제4조", "시설의 개선", "통보를 받은 관리자는 90일 이내에 시설을 개선하여야 한다."),
    ("제5조", "교육의 실시", "관리자는 종사자에게 연 4회 교육을 실시한다."),
    ("제6조", "자료의 보존", "관리자는 점검 자료를 5년간 보존하여야 한다."),
]


def law_text(arts: list[tuple[str, str | None, str]]) -> str:
    parts = []
    for key, title, body in arts:
        parts.append(f"## {key}({title})" if title else f"## {key}")
        parts.append("")
        parts.append(body)
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


ISSUE_P1 = [
    "가상 구역에 허가 없이 들어간 사람을 곧바로 퇴거시킬 수 있는지 여부(적극)",
    "보관 기간이 지나기 전에 물건을 처분한 행위가 위법한지 여부(소극)",
]
ISSUE_P5 = "가상 위원회의 의결 없이 내린 처분의 효력을 다툴 수 있는지 여부(적극)"
HOLDING_P7 = "보호 조치를 취한 담당자가 그 경위를 기록하지 아니한 경우 그 조치 전체가 위법하게 되는지 여부에 관하여 판단한 사례"


def prec_text(holding: str, summary: str | None, refs: str | None) -> str:
    parts = ["## 판시사항", "", holding, ""]
    if summary is not None:
        parts += ["## 판결요지", "", summary, ""]
    if refs is not None:
        parts += ["## 참조조문", "", refs, ""]
    parts += ["## 전문", "", "### 주문", "", "상고를 기각한다.", ""]
    return "\n".join(parts)


def precedents() -> list[tuple[str, str]]:
    p1 = "\n".join(f"[{i}] {s}" for i, s in enumerate(ISSUE_P1, 1))
    return [
        (
            "P1",
            prec_text(
                p1,
                "[1] 허가 없이 들어간 사람은 퇴거시킬 수 있다. [2] 보관 기간 전 처분은 위법하지 않다.",
                "[1] 가상법 제4조 / [2] 같은 법 제3조",
            ),
        ),
        (
            "P2",
            prec_text(
                "보존된 판례의 쟁점이 무엇인지 여부(소극)",
                "보존된 판례의 요지이다.",
                "가상법 제2조",
            ),
        ),
        (
            "P3",
            prec_text(
                "평가 문항과 겹친 판례의 쟁점인지 여부(적극)",
                "표시 겹이 가리킨 요지이다.",
                "가상법 제6조",
            ),
        ),
        (
            "P4",
            prec_text(
                "차단목록에 든 판례의 쟁점인지 여부(소극)",
                "차단목록 판례의 요지이다.",
                "가상시설법 제2조",
            ),
        ),
        ("P5", prec_text(ISSUE_P5, "위원회 의결 없는 처분은 다툴 수 있다.", "가상법 제8조")),
        ("P6", prec_text("요지가 없는 판례의 쟁점에 관한 사례", None, None)),
        (
            "P7",
            prec_text(
                HOLDING_P7,
                "기록하지 아니하였다는 사정만으로 조치 전체가 위법하게 되지는 않는다.",
                "가상법 제5조, 제6조",
            ),
        ),
        (
            "P8",
            prec_text(
                "참조조문의 법령 이름을 알 수 없는 판례의 쟁점인지 여부(소극)",
                "법령 이름 없는 참조조문의 요지이다.",
                "제3조, 제4조",
            ),
        ),
    ] + [
        (
            f"P{k}",
            prec_text(
                f"가상 시설 사건 {k} 에서 관리자의 책임 범위에 관한 사례",
                f"관리자는 사건 {k} 에서 책임을 진다.",
                f"가상시설법 제{k - 7}조",
            ),
        )
        for k in range(9, 14)
    ]


def _doc(did: str, source: str, kind: str, text: str, src: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": did,
        "source": source,
        "text": text,
        "metadata": {
            "doc_kind": kind,
            "src": src,
            "render": {"dialect": "md-v1", "renderer": "fixture", "version": "1"},
        },
        "attributes": {},
        "page_spans": [],
        "labels": {
            "quality_bucket": "unjudged",
            "relevance_tier": "U",
            "exclude_reason": None,
            "pii": {"rules": "pii-1", "masked": {}},
        },
    }


def law_docs() -> list[dict[str, Any]]:
    return [
        _doc(
            "law:L1",
            "law",
            "law_main",
            law_text(LAW1_ARTS),
            {"법령명_한글": "가상법", "법령키": "L1"},
        ),
        _doc(
            "law:L2",
            "law",
            "law_main",
            law_text(LAW2_ARTS),
            {"법령명_한글": "가상시설법", "법령키": "L2"},
        ),
    ]


def prec_docs() -> list[dict[str, Any]]:
    return [
        _doc(f"prec:{k}", "precedent", "precedent", t, {"판례정보일련번호": k})
        for k, t in precedents()
    ]


# ───────────────────────────── 둘레 산출물 ─────────────────────────────


def _units(extra_v01: bool) -> list[dict[str, Any]]:
    us = [
        {"unit_id": "doc:prec:P2", "kind": "doc", "source": "precedent", "doc_id": "prec:P2", "item_key": None,
         "group_id": "group:P2", "reason": "duty_precedent", "train_policy": "exclude_item"},
        {"unit_id": "item:law:L1#제5조", "kind": "item", "source": "law", "doc_id": "law:L1", "item_key": "제5조",
         "group_id": "group:L1#제5조", "reason": "item_sample", "train_policy": "exclude_item"},
        {"unit_id": "record:qa:x:1", "kind": "record", "source": "aihub_115", "doc_id": "qa:x:1", "item_key": None,
         "group_id": "group:x1", "reason": "group_closure", "train_policy": "exclude_item"},
        {"unit_id": "record:qa:aihub_115:D1", "kind": "record", "source": "aihub_115", "doc_id": "qa:aihub_115:D1",
         "item_key": None, "group_id": "group:D1", "reason": "group_closure", "train_policy": "exclude_doc"},
        {"unit_id": "doc:aihub_115:adjud:A13", "kind": "doc", "source": "aihub_115", "doc_id": "aihub_115:adjud:A13",
         "item_key": None, "group_id": "group:D1", "reason": "group_closure", "train_policy": "exclude_doc"},
    ]  # fmt: skip
    if extra_v01:
        us.append(
            {"unit_id": "item:law:L1#제9조", "kind": "item", "source": "law", "doc_id": "law:L1", "item_key": "제9조",
             "group_id": "group:L1#제9조", "reason": "item_sample", "train_policy": "exclude_item"}
        )  # fmt: skip
    return sorted(us, key=lambda u: u["unit_id"])


def registry(out: Path, name: str, version: str, extra_v01: bool) -> dict[str, str]:
    us = _units(extra_v01)
    head = {
        "version": version,
        "purpose": "study",
        "rules_version": "fixture",
        "seed": 0,
        "regroup_keys": [],
        "sources": ["aihub_115", "law", "precedent"],
        "inputs": [],
        "counts": {"units": len(us)},
    }
    return write_artifact(
        out,
        tool="pbench",
        name=name,
        type_="id_registry",
        shards={"units": us},
        jsons={"registry.json": head},
    )


def clean(
    out: Path, source: str, docs: list[dict[str, Any]], reg: dict[str, str]
) -> dict[str, str]:
    return write_artifact(
        out,
        tool="prep",
        name=f"{source}-clean",
        type_="clean_text_jsonl",
        shards={"documents": sorted(docs, key=lambda d: d["id"])},
        params={"fixture": f"{source}-clean", "pii_mask": [], "registry": reg},
        parents=[{"role": "registry", "content_id": reg["content_id"]}],
        contract_version=2,
    )


def marks(
    out: Path, cleans: list[dict[str, str]], prec_cid: str, prec_text3: str
) -> dict[str, str]:
    k = prec_text3.find("평가 문항과 겹친")
    entry = {
        "id": "prec:P3",
        "unit": "doc",
        "source": "precedent",
        "input": prec_cid,
        "dup": None,
        "eval": {"kind": "item", "spans": [{"start": k, "end": k + 10}], "eval_refs": ["e1"]},
        "flags": [],
        "hygiene": None,
    }
    head = {
        "rules": {"fixture": True},
        "inputs": [{"content_id": c["content_id"]} for c in cleans],
        "counts": {"marked_docs": 1, "marked_records": 0},
    }
    return write_artifact(
        out,
        tool="prep",
        name="clean-marks",
        type_="clean_marks",
        shards={"marks": [entry]},
        jsons={"marks.json": head},
    )


def blocklist(
    out: Path, name: str, *, ids: list[dict[str, Any]], derived: list[dict[str, Any]]
) -> dict[str, str]:
    head = {
        "norm_version": "norm-1",
        "key_rule": "fixture",
        "layers": {"ids": len(ids), "derived": len(derived)},
        "inputs": [],
    }
    return write_artifact(
        out,
        tool="pbench",
        name=name,
        type_="blocklist",
        shards={
            "ids": sorted(ids, key=lambda r: r["unit_id"]),
            "derived": sorted(derived, key=lambda r: r["key"]),
        },
        jsons={"blocklist.json": head},
    )


def near_entries() -> list[dict[str, Any]]:
    """봉인 문항 둘 — P5 극성 쟁점과 같은 글(보기 포함 꼴), P7 판결요지 질문에서 한 글자 바꾼 글(밴드)."""
    rows = []
    q5 = D.POLARITY_TMPL.format(issue=ISSUE_P5.removesuffix("(적극)").strip())
    text, L, _ = NH.compose(NH.norm(q5), sorted(NH.norm(o) for o in D.POLARITY_OPTIONS))
    rows.append(
        {
            "bands": NH.bands_of(text),
            "eval_ref": "e5",
            "exact_key": NH.exact_key(text),
            "len_norm": L,
            "suite": "x",
        }
    )
    q7 = D.SUMMARY_TMPL.format(holding=HOLDING_P7).replace("담당자", "담당관")
    n7 = NH.norm(q7)
    rows.append(
        {
            "bands": NH.bands_of(n7),
            "eval_ref": "e7",
            "exact_key": NH.exact_key(n7),
            "len_norm": len(n7),
            "suite": "x",
        }
    )
    return rows


def near_index(out: Path, rules: dict[str, Any] | None = None) -> dict[str, str]:
    head = {"counts": {"items": 2}, "rules": rules or {**NH.RULES, "tmpl": {"affixes": {}}}}
    return write_artifact(
        out,
        tool="pbench",
        name="near-index-v01",
        type_="overlap_index",
        shards={"items": near_entries()},
        jsons={"index.json": head},
    )


def verifier_bundle(out: Path) -> dict[str, str]:
    return write_artifact(
        out, tool="trainset", name="trainset-verifiers", type_="verifier", jsons={B.FILE: B.build()}
    )


def build_params(refs: dict[str, Any], tasks: list[str], **kw: Any) -> dict[str, Any]:
    p = {
        **refs,
        "tasks": tasks,
        "law_qa_context": "unit",
        "polarity_balance": "natural",
        "interp_polarity_gate": {"sample_n": 100, "reviewers": 2, "max_error_rate": 0.05, "filled_path": None, "filled_sha256": None},
        "rule_calc": {"per_rule_max": None, "reviewers": None, "filled_path": None, "filled_sha256": None},
        "mrc_unanswerable_pairs": True,
        "qa_quality": {"context_dependent": "attach_or_drop", "instruction_only": "drop", "answer_not_in_context": "drop",
                       "question_echo_top1": "drop", "max_answer_chars_sft": 4000},
        "civil_prec_qa": "cited_article_must_exist_in_statute",
        "civil_qa_uses": ["sft", "fewshot"],
        "llm_generated_policy": {"reviewed_llm_train": "allow", "expert_full_reviewed_eval": "allow",
                                 "eval_audit_max_error_rate": 0.05, "prohibited_models": []},
        "unknown_origin": "register_only",
        "share_tags_known": ["criminal_statute_qa", "aihub_115_criminal_issue"],
        "police_ministries": ["경찰청"],
        "near_dup": {"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 3,
                     "answer_token_vocab": ["O", "X", "예", "아니오"]},
    }  # fmt: skip
    p.update(kw)
    return p


def make_world(out: Path) -> dict[str, dict[str, Any]]:
    """출력 루트에 합성 상류를 짓고 원천별 build 파라미터를 돌려줌({"law": params, "precedent": params})."""
    reg = registry(out, "id-registry-study-v0", "v0", extra_v01=False)
    regf = registry(out, "id-registry-v01", "v0.1", extra_v01=True)
    pdocs = prec_docs()
    c_law = clean(out, "law", law_docs(), reg)
    c_prec = clean(out, "precedent", pdocs, reg)
    p3 = next(d["text"] for d in pdocs if d["id"] == "prec:P3")
    mk = marks(out, [c_law, c_prec], c_prec["content_id"], p3)
    law2_q = D.ARTICLE_TMPL.format(law="가상시설법", title="점검 결과의 통보")
    bl = blocklist(
        out,
        "blocklist-v01",
        ids=[
            {
                "unit_id": "doc:prec:P4",
                "doc_id": "prec:P4",
                "item_key": None,
                "train_policy": "exclude_item",
            }
        ],
        derived=[
            {
                "key": NH.key_question_answer(law2_q, "제3조"),
                "kind": "question_answer",
                "item_id": "x",
            }
        ],
    )
    ni = near_index(out)
    vb = verifier_bundle(out)
    common = {
        "marks": mk,
        "registry": reg,
        "registry_final": regf,
        "blocklist": bl,
        "near_index": ni,
        "verifiers": vb,
    }
    return {
        "law": build_params({**common, "clean": c_law}, ["article_number", "article_cloze"]),
        "precedent": build_params(
            {**common, "clean": c_prec},
            ["holding_to_summary", "holding_polarity", "reference_articles"],
        ),
    }


def run(
    command: str,
    params: dict[str, Any],
    out: Path,
    run_dir: Path,
    *,
    src: Path | None = None,
    extra: list[str] = (),
) -> tuple[int, dict, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    s = str(src or TOOL_SRC)
    r = subprocess.run(
        [sys.executable, "-I", "-c",
         f"import sys; sys.path.insert(0, {s!r}); from pmodel_trainset.cli import main; raise SystemExit(main())",
         command, "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir), *extra],
        capture_output=True, text=True, timeout=300, cwd=run_dir,
    )  # fmt: skip
    sample = params.get("limit") is not None
    st = run_dir / ("status.sample.json" if sample else "status.json")
    return r.returncode, (json.loads(st.read_text()) if st.is_file() else {}), r.stdout + r.stderr


def records(out: Path, rel: str) -> list[dict[str, Any]]:
    return list(F.iter_shards(out / rel / "records"))
