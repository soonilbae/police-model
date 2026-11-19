# SPDX-License-Identifier: Apache-2.0
"""eval heldsuite(eval.md §21.3 — 구현 회차 H1) 시험 재료 — 합성 보존 목록·반입 기록·정제 문서·trainset 산출. 원천 글은 하나도 옮기지 않았다(지어낸 이름·문장뿐).

원천 이름(aihub_019·aihub_criminal·aihub_admin·law·precedent)과 원천 칸 이름(caseField·caseNm·relateLaword·facts.bsisFacts·smClass·title·법령명_한글)은
도구가 키로 읽는 값이라 그대로 두고, 글은 모두 합성이다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import forms_support as S

FX = S.FX
ALLOW = FX.ALLOW


def _zst(rows):
    return FX._zst(rows)  # noqa: SLF001


def make_records(out: Path, *, name: str, records: list[dict[str, Any]]) -> Path:
    recs = sorted(records, key=lambda r: r["id"])

    def write(p: Path) -> None:
        (p / "records").mkdir()
        if recs:
            (p / "records" / "shard_000000.jsonl.zst").write_bytes(_zst(recs))

    return FX.commit(
        out,
        tool="ingest",
        name=name,
        type_="qa_jsonl",
        params={"fx": name, "n": len(recs)},
        write=write,
        parents=[],
        command="register",
    )


def make_docs(out: Path, *, name: str, docs: list[dict[str, Any]]) -> Path:
    ds = sorted(docs, key=lambda d: d["id"])

    def write(p: Path) -> None:
        (p / "documents").mkdir()
        if ds:
            (p / "documents" / "shard_000000.jsonl.zst").write_bytes(_zst(ds))

    return FX.commit(
        out,
        tool="prep",
        name=name,
        type_="clean_text_jsonl",
        params={"fx": name, "n": len(ds)},
        write=write,
        parents=[],
        command="clean",
    )


def make_registry(
    out: Path,
    units: list[dict[str, Any]],
    *,
    parents: list[str],
    version: str = "v0.1",
    name: str = "id-registry-v01",
) -> Path:
    us = sorted(units, key=lambda u: u["unit_id"])

    def write(p: Path) -> None:
        (p / "units").mkdir()
        if us:
            (p / "units" / "shard_000000.jsonl.zst").write_bytes(_zst(us))
        counts: dict[str, int] = {}
        for u in us:
            counts[u["reason"]] = counts.get(u["reason"], 0) + 1
        (p / "registry.json").write_text(
            json.dumps(
                {
                    "version": version,
                    "purpose": "study",
                    "rules_version": "test",
                    "seed": 0,
                    "regroup_keys": [],
                    "sources": sorted({u["source"] for u in us}),
                    "inputs": [],
                    "counts": counts,
                },
                sort_keys=True,
            )
        )

    return FX.commit(
        out,
        tool="pbench",
        name=name,
        type_="id_registry",
        params={
            "fx": [u["unit_id"] for u in us],
            "version": version,
            "qa_domain": [
                {"ref": "art://ingest/x@v1", "content_id": c, "path": "<output>/x"} for c in parents
            ],
        },
        write=write,
        parents=[{"role": "qa_domain", "content_id": c} for c in parents],
        command="ids",
    )


def make_train(out: Path, *, name: str, qa: Path, registry_final: str | None) -> Path:
    """trainset 지시학습 산출 꼴 — 부모에 qa(반입)는 있고 보존 목록은 없음(실제 승인 산출 꼴), resolved_config 입력 참조에 registry_final."""
    qm = json.loads((qa / "manifest.json").read_text(encoding="utf-8"))

    def write(p: Path) -> None:
        (p / "records").mkdir()

    params: dict[str, Any] = {
        "qa": {"ref": "art://ingest/x@v1", "content_id": qm["content_id"], "path": "<output>/x"},
        "registry_final": None
        if registry_final is None
        else {
            "ref": "art://pbench/id-registry-v01@v2",
            "content_id": registry_final,
            "path": "<output>/y",
        },
    }
    return FX.commit(
        out,
        tool="trainset",
        name=name,
        type_="sft_jsonl",
        params=params,
        write=write,
        parents=[{"role": "qa", "content_id": qm["content_id"]}],
        command="build",
    )


# ── 019(실제 사건 적용) ──


def rec019(
    key: str,
    *,
    field: str = "2",
    charges: str = "가짜죄, 나짜죄",
    refs=("가나법 제3조",),
    facts=("갑은 을에게 물건을 건넸다.",),
    resolved: bool = True,
) -> dict[str, Any]:
    return {
        "id": f"qa:aihub_019:{key}",
        "source": "aihub_019",
        "kind": "label",
        "prompt": {"question": None, "instruction": None, "options": [], "context_mode": "ref"},
        "answer": {"text": None},
        "group_id": f"aihub_019:{key}",
        "doc_ref": {"doc_id": f"aihub_019:doc:{key}" if resolved else None, "resolved": resolved},
        "triage": {"exclude_reason": None, "flags": []},
        "metadata": {
            "subset": "judgment",
            "src": {
                "caseField": field,
                "caseNm": charges,
                "relateLaword": list(refs),
                "facts": {"bsisFacts": list(facts)},
                "trailField": "1",
                "judmnAdjuDe": "2015.03.04",
                "dcss": "고유판단문자열ZQX",
            },
        },
    }


def unit(
    kind: str,
    source: str,
    doc_id: str,
    reason: str,
    *,
    item_key: str | None = None,
    group: str | None = None,
    policy: str = "exclude_item",
) -> dict[str, Any]:
    uid = f"item:{doc_id}#{item_key}" if kind == "item" else f"{kind}:{doc_id}"
    return {
        "unit_id": uid,
        "kind": kind,
        "source": source,
        "doc_id": doc_id,
        "item_key": item_key,
        "group_id": group or f"g:{doc_id}",
        "reason": reason,
        "train_policy": policy,
    }


# ── 법령 근거 찾기 ──

LAW_DOCS = [
    {
        "id": "law:A1",
        "source": "law",
        "text": "# 가나법\n\n## 제1조(목적)\n이 법은 시험을 위한 것이다.\n\n## 제3조(신고)\n누구든지 신고하여야 한다.\n\n## 제5조(허가)\n허가를 받아야 한다.\n",
        "metadata": {"doc_kind": "law_main", "src": {"법령명_한글": "가나법"}},
        "labels": {"exclude_reason": None},
        "attributes": {},
    },
    {
        "id": "law:B2",
        "source": "law",
        "text": "# 다라법\n\n## 제2조(정의)\n정의를 둔다.\n\n## 제7조(벌칙)\n벌을 준다.\n",
        "metadata": {"doc_kind": "law_main", "src": {"법령명_한글": "다라법"}},
        "labels": {"exclude_reason": None},
        "attributes": {},
    },
    {
        "id": "law:B2:addenda",
        "source": "law",
        "text": "# 다라법 부칙\n\n## 제1조(시행일)\n공포한 날부터 시행한다.\n",
        "metadata": {"doc_kind": "law_addenda", "src": {"법령명_한글": "다라법"}},
        "labels": {"exclude_reason": None},
        "attributes": {},
    },
]


def lawqa(
    source: str,
    key: str,
    *,
    title: str,
    sm: str,
    q: str,
    excluded: str | None = None,
    subset: str = "law_qa",
) -> dict[str, Any]:
    return {
        "id": f"qa:{source}:{key}",
        "source": source,
        "kind": "open",
        "prompt": {"question": q, "instruction": None, "options": [], "context_mode": "none"},
        "answer": {"text": "합성 답"},
        "group_id": f"{source}:law:{key}",
        "doc_ref": None,
        "triage": {"exclude_reason": excluded, "flags": []},
        "metadata": {"subset": subset, "src": {"title": title, "smClass": sm}},
    }


# ── 판례 참조조문 ──


def prec_doc(did: str, *, holding: str | None, ref: str | None) -> dict[str, Any]:
    parts = [f"# 합성 사건 [{did}]", ""]
    if holding is not None:
        parts += ["## 판시사항", "", holding, ""]
    parts += ["## 판결요지", "", "합성 요지.", ""]
    if ref is not None:
        parts += ["## 참조조문", "", ref, ""]
    return {
        "id": did,
        "source": "precedent",
        "text": "\n".join(parts),
        "metadata": {"doc_kind": "precedent"},
        "labels": {"exclude_reason": None},
        "attributes": {},
    }


def held_params(**kw: Any) -> dict[str, Any]:
    return dict(kw)


def run(tmp: Path, out: Path, params: dict[str, Any], tag: str, *, extra=None, env=None):
    return S.run_cmd(tmp, out, "heldsuite", params, tag, extra=extra, env=env)


def read_suite(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    from pmodel_eval import forms as FM  # noqa: PLC0415

    return json.loads((d / "held_suite.json").read_text(encoding="utf-8")), FM.read_sharded(
        d, "items"
    )[0]
