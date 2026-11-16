# SPDX-License-Identifier: Apache-2.0
"""eval 문항 꼴 표지(eval.md §18) 시험 재료 — 합성 qa_jsonl·평가 묶음·실행기. 2026 기출을 포함한 어떤 원천 글도 옮기지 않았다(지어낸 문장뿐).

원천 이름(polqa_v1·polqa_v1_heldout·bench_kbl·bench_kcl)과 하위 과제 이름은 과제표 tm-1 이 키로 쓰는 값이라 그대로 두고, 글은 모두 합성이다.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "cpt" / "tests"))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402

CFG = {
    "sheet_per_stratum": {"case": 3, "other": 3},
    "sheet_per_task": 2,
    "criteria": {
        "pooled_precision_wilson_lo_min": 0.9,
        "precision_min": 0.9,
        "miss_max": 0.1,
    },
    "polqa_first": True,
    "judgments_path": None,
    "judgments_sha256": None,
}
LEGAL = "법적 판단"


def qa_rec(
    source: str,
    key: str,
    subset: str,
    question: str | None,
    options: list[str],
    type2: str | None = None,
    answer_text: str | None = None,
) -> dict[str, Any]:
    return {
        "id": f"qa:{source}:{key}",
        "source": source,
        "kind": "choice" if options else "prompt_only",
        "prompt": {
            "question": question,
            "instruction": None,
            "options": [{"text": o, "src_pos": i} for i, o in enumerate(options)],
            "context_mode": "none",
        },
        "answer": {"text": answer_text, "choice_index": 0 if options else None},
        "group_id": f"{source}:g:{key}",
        "metadata": {
            "subset": subset,
            "src": {"type2": type2} if type2 is not None else {},
            "src_split": "none",
            "origin_method": "human",
        },
    }


def make_qa(
    out: Path, source: str, records: list[dict[str, Any]], *, name: str | None = None
) -> Path:
    recs = sorted(records, key=lambda r: r["id"])

    def write(p: Path) -> None:
        (p / "records").mkdir()
        if recs:
            (p / "records" / "shard_000000.jsonl.zst").write_bytes(FX._zst(recs))

    return FX.commit(
        out,
        tool="ingest",
        name=name or f"{source.replace('_', '-')}-qa",
        type_="qa_jsonl",
        params={"fx": source, "n": len(recs)},
        write=write,
        parents=[],
        command="register",
    )


# 합성 글 — 신호 하나씩만 가진 문항과 신호 없는 문항(「그 정을 알면서」·「사례금」은 음성 함정)
TEXTS = [
    (
        "다음 중 옳은 것은?",
        [
            "甲은 가상 의무를 이행하였다",
            "가상 의무는 없다",
            "가상 기한은 지났다",
            "가상 신고는 유효하다",
        ],
    ),  # 보기에만 기호 → case
    (
        "그 정을 알면서 가상 물건을 취득한 경우 가상 죄가 성립하는가?",
        ["성립한다", "성립하지 않는다", "경우에 따라 다르다", "알 수 없다"],
    ),  # other
    (
        "다음 사례에서 가상 처분의 적법 여부는?",
        ["적법하다", "위법하다", "취소할 수 있다", "무효이다"],
    ),  # case_phrase
    (
        "가상 사례금을 받은 경우의 가상 규정은?",
        ["제1조", "제2조", "제3조", "제4조"],
    ),  # other(사례금)
    (
        "경찰관 A는 가상 현장에서 가상 조치를 하였다. 이 조치의 적법 여부는?",
        ["적법", "위법", "무효", "취소"],
    ),  # person_latin
    (
        "가상 제도의 취지로 옳은 것은?",
        ["가상 취지 가", "가상 취지 나", "가상 취지 다", "가상 취지 라"],
    ),  # other
]
EXPECT = ["case", "other", "case", "other", "case", "other"]
TYPE2 = ["PRECEDENT", "STATUTE", "DOCTRINE", "APPLY", None, "SOMETHING_ELSE"]


def polqa_records(source: str = "polqa_v1", n: int = 24, tag: str = "p") -> list[dict[str, Any]]:
    out = []
    for i in range(n):
        q, opts = TEXTS[i % 6]
        out.append(
            qa_rec(
                source,
                f"{tag}-{i:03d}",
                f"경찰공채-22-{i % 3 + 1}/fx",
                f"[{tag}{i}] {q}",
                [f"{o} ({tag}{i})" for o in opts],
                TYPE2[i % 6],
                answer_text=f"{opts[0]} ({tag}{i})",
            )
        )
    return out


def kbl_records() -> list[dict[str, Any]]:
    out = []
    for i in range(6):
        q, opts = TEXTS[i]
        out.append(
            qa_rec(
                "bench_kbl",
                f"bar-{i}",
                "bar_exam/civil/civil2012",
                f"[bar{i}] {q}",
                [f"{o} (bar{i})" for o in opts],
            )
        )
    for i in range(4):
        out.append(
            qa_rec(
                "bench_kbl",
                f"rea-{i}",
                "reasoning/kbl_causal_reasoning_qa_v0.1",
                f"[rea{i}] 가상 인과 질문 {i}",
                [f"보기{j} (rea{i})" for j in range(4)],
            )
        )
    for i in range(3):
        out.append(
            qa_rec(
                "bench_kbl",
                f"con-{i}",
                "knowledge/kbl_legal_concept_qa_v0.1",
                f"[con{i}] 가상 개념 질문 {i}",
                [f"개념{j} (con{i})" for j in range(4)],
            )
        )
    for i in range(3):
        out.append(
            qa_rec(
                "bench_kbl",
                f"off-{i}",
                "knowledge/kbl_offense_component_qa_v0.1",
                f"[off{i}] 가상 구성요건 질문 {i}",
                [f"요건{j} (off{i})" for j in range(4)],
            )
        )
    return out


def kcl_records() -> list[dict[str, Any]]:
    out = []
    for i in range(4):
        q, opts = TEXTS[i]
        out.append(
            qa_rec(
                "bench_kcl",
                f"mc-{i}",
                "kcl_mcqa/test-00000-of-00001",
                f"[mc{i}] {q}",
                [f"{o} (mc{i})" for o in opts],
            )
        )
    for i in range(2):
        out.append(
            qa_rec(
                "bench_kcl",
                f"es-{i}",
                "kcl_essay/test-00000-of-00001",
                f"[es{i}] 가상 서술형 질문",
                [],
            )
        )
    return out


def suite_item(rec: dict[str, Any], task: str, *, answer: int = 0) -> dict[str, Any]:
    """qa 기록과 같은 id·원천·글을 가진 평가 묶음 문항(pbench 가 하는 일의 합성판)."""
    opts = [o["text"] for o in rec["prompt"]["options"]]
    return {
        "id": rec["id"],
        "task": task,
        "item_origin": "human",
        "record_source": "human",
        "reviewed_by": None,
        "source": rec["source"],
        "source_doc_id": None,
        "unit_key": None,
        "group_id": rec["group_id"],
        "prompt": {
            "question": rec["prompt"]["question"],
            "options": [{"text": o, "key": str(j)} for j, o in enumerate(opts)],
        },
        "answer": {"choice_index": answer, "text": opts[answer]},
        "scoring": "choice",
        "exposure": {"question": "unknown", "source_text": "external"},
    }


def make_pool(
    out: Path, recs: list[dict[str, Any]], *, tier: str = "main", name: str = "pool", rights=None
) -> Path:
    items = [suite_item(r, f"external:{r['source']}") for r in recs if r["prompt"]["options"]]
    return FX.make_suite(out, tier=tier, items=items, name=name, rights=rights)


def refs(out: Path, arts: list[Path]) -> list[dict[str, str]]:
    return [FX.ref(out, a) for a in arts]


def forms_params(
    out: Path, qa: list[Path], pool: list[Path] | None = None, **extra: Any
) -> dict[str, Any]:
    p: dict[str, Any] = {"qa": refs(out, qa), "item_forms": json.loads(json.dumps(CFG))}
    if pool:
        p["pool"] = refs(out, pool)
    p.update(extra)
    return p


def run_cmd(
    tmp: Path, out: Path, command: str, params: dict[str, Any], tag: str, *, extra=None, env=None
):
    b = {"bundle_version": 1, "origin": {}, "recipe": None, "outputs": {}, "params": params}
    r = KF.run_tool(
        "eval",
        command,
        b,
        out,
        tmp / "runs" / tag,
        python=Path(sys.executable),
        extra=extra,
        env=env,
    )
    st = None
    f = (
        tmp
        / "runs"
        / tag
        / ("status.sample.json" if params.get("limit") is not None else "status.json")
    )
    if f.is_file():
        st = json.loads(f.read_text(encoding="utf-8"))
    return r, st


def art_of(out: Path, st: dict[str, Any], role: str) -> Path:
    return out / st[role]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def tree_bytes(d: Path) -> dict[str, str]:
    """산출물 폴더의 내용 파일 해시(logs·manifest 제외 — manifest 는 만든 때·출력 위치 칸을 가짐, 내용 정체성은 content_id 가 대신함)."""
    return {
        p.relative_to(d).as_posix(): sha(p.read_bytes())
        for p in sorted(d.rglob("*"))
        if p.is_file() and p.relative_to(d).parts[0] != "logs" and p.name != "manifest.json"
    }
