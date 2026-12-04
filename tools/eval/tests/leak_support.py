# SPDX-License-Identifier: Apache-2.0
"""eval leakprint(eval.md §48·§50 — 회차 EV-leak·EV-leak2) 시험 재료 — 가짜 원 반입(qa_jsonl) · 가짜 열린 개발 묶음 둘(일부 문항은 지문을 접음) ·
가짜 근접 색인(봉인 셋 해시).

**모든 글은 지어낸 것이다** — 어느 기출·벤치의 글도 옮기지 않았다. 묶음 이름(suite-tune-v0·suite-tune-pool-v0)과 봉인 suite 이름은
도구가 몫을 가르는 키라 그 꼴만 따름. 몫 크기는 계약 상수(299·505·418·996·1,000) 그대로 짓는다(작게 줄이는 손잡이 없음).
"""

from __future__ import annotations

import hashlib
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import forms_support as S  # noqa: E402
import qc_support as QS  # noqa: E402

FX, KF = S.FX, S.KF
EVAL_ONLY = QS.EVAL_ONLY
SOURCE = "fx_exam"
#: 틀 문구(머리) — 원문과 정규화 뒤(색인에는 정규화 글의 글자 수·sha256 만)
HEAD = "다음 가상 지문을 읽고 답하시오. "
NEAR_DUP = {
    "exact_max_chars": 20,
    "jaccard_from_chars": 60,
    "jaccard": 0.8,
    "short_min_words": 6,
    "answer_token_vocab": ["ㄱ", "ㄴ", "ㄷ", "ㄹ"],
}
SEALED_SIZES = {"final_heldout": 418, "final_aux": 996, "scored": 1000}
#: pbench devsuite.fold_context 의 구분(지문 + 빈 줄 + 질문)
CONTEXT_SEP = "\n\n"
#: 열린 몫 밖 반입 기록에 심는 표지 — 산출·로그·오류 글 어디에도 나오면 안 됨(§50.1 시험)
MARKER = "몫밖표지QX7Z가상"


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def norm1(s: str) -> str:
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(
        ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    )


def folds(i: int) -> bool:
    """다섯 중 하나(짧은 글 문항은 빼고)는 묶음에서 지문이 접힌 문항."""
    return i % 5 == 1 and i % 7 != 3


def context(tag: str, i: int) -> str:
    return f"가상 지문 {tag}{i}: " + "가상의 사건 경과를 길게 적은 지어낸 글이다. " * 6


def item(tag: str, i: int) -> dict[str, Any]:
    """가짜 객관식 문항(접기 전 — 원 반입 질문 그대로) — 셋 중 하나는 틀 머리가 붙고, 일곱 중 하나는 짧은 글(어절 < 6 — 밴드 없음)."""
    if i % 7 == 3:
        q = f"가상{tag}{i}"
        opts = ["ㄱ", "ㄴ", "ㄷ"]
    else:
        q = f"가상 사례 {tag}-{i} 에서 갑의 가상 행위에 대한 설명으로 가장 적절한 것은?"
        if i % 3 == 0:
            q = HEAD + q
        opts = [
            f"가상 보기 {tag}{i} 가",
            f"가상 보기 {tag}{i} 나",
            f"가상 보기 {tag}{i} 다",
            f"가상 보기 {tag}{i} 라",
        ]
    ci = i % len(opts)
    return {
        "id": f"{SOURCE}:{tag}:{i:05d}",
        "task": f"external:{SOURCE}:fx",
        "item_origin": "human",
        "record_source": "human",
        "reviewed_by": None,
        "source": SOURCE,
        "source_doc_id": None,
        "unit_key": None,
        "group_id": f"group:{tag}:{i}",
        "prompt": {
            "question": q,
            "options": [{"text": o, "key": str(j)} for j, o in enumerate(opts)],
        },
        "answer": {"choice_index": ci, "text": opts[ci]},
        "scoring": "choice",
        "exposure": {"question": "unknown", "source_text": "external"},
    }


def suite_item(tag: str, i: int) -> dict[str, Any]:
    """묶음 줄 — 접는 문항은 질문 앞에 지문을 접음(pbench devsuite.fold_context 꼴)."""
    it = item(tag, i)
    if folds(i):
        it["prompt"]["question"] = context(tag, i) + CONTEXT_SEP + it["prompt"]["question"]
    return it


def orig_items(tag: str, n: int) -> list[dict[str, Any]]:
    """접기 전 문항(원 반입 질문)."""
    return [item(tag, i) for i in range(n)]


def open_items(tag: str, n: int) -> list[dict[str, Any]]:
    """묶음 줄(일부 접힘)."""
    return [suite_item(tag, i) for i in range(n)]


def n_folded(n: int) -> int:
    return sum(1 for i in range(n) if folds(i))


def record(it: dict[str, Any]) -> dict[str, Any]:
    """문항 → 가짜 반입 기록(qa_jsonl 줄 — 도구는 id·prompt.question 만 봄)."""
    return {
        "id": it["id"],
        "kind": "choice",
        "source": it["source"],
        "prompt": {
            "question": it["prompt"]["question"],
            "options": [{"text": o["text"], "src_pos": o["key"]} for o in it["prompt"]["options"]],
        },
        "answer": dict(it["answer"]),
        "metadata": {"origin_method": "human", "subset": "fx"},
        "triage": {"exclude_reason": None},
    }


def outside_records(n: int = 30) -> list[dict[str, Any]]:
    """열린 몫 밖 기록(같은 반입에 들었으나 두 묶음에 없는 것) — 질문·보기·정답·id 에 표지를 심음."""
    out = []
    for k in range(n):
        it = item("x", k)
        it["id"] = f"{SOURCE}:{MARKER}:{k:05d}"
        it["prompt"]["question"] = f"{MARKER} 질문 {k} " + it["prompt"]["question"]
        for o in it["prompt"]["options"]:
            o["text"] = f"{MARKER}{o['text']}"
        it["answer"]["text"] = it["prompt"]["options"][it["answer"]["choice_index"]]["text"]
        out.append(record(it))
    return out


def qa_import(out: Path, records: list[dict[str, Any]], *, name: str = "polqa-fx-qa") -> Path:
    rs = sorted(records, key=lambda r: r["id"])

    def write(p: Path) -> None:
        (p / "records").mkdir()
        (p / "records" / "shard_000000.jsonl.zst").write_bytes(FX._zst(rs))  # noqa: SLF001

    return FX.commit(
        out,
        tool="ingest",
        name=name,
        type_="qa_jsonl",
        params={"fx": name, "n": len(rs), "r": sha(json.dumps(rs, sort_keys=True))},
        write=write,
        parents=[],
        rights=EVAL_ONLY,
        command="qa",
    )


def dev_suite(
    out: Path,
    name: str,
    items: list[dict[str, Any]],
    *,
    tier: str = "main",
    external: list[str] | None = None,
) -> Path:
    """가짜 열린 개발 묶음(eval_suite) — suite.json inputs 에 지은 반입(external content_id)을 적음(계보 검사 재료)."""
    items = sorted(items, key=lambda it: it["id"])
    tasks: dict[str, dict[str, Any]] = {}
    for it in items:
        t = tasks.setdefault(
            it["task"],
            {"n": 0, "scoring": "choice", "position_counts": [0] * len(it["prompt"]["options"])},
        )
        t["n"] += 1
        t["position_counts"][it["answer"]["choice_index"]] += 1
    ins = [{"role": "external", "content_id": c} for c in external or []]

    def write(p: Path) -> None:
        (p / "items").mkdir()
        if items:
            (p / "items" / "shard_000000.jsonl.zst").write_bytes(FX._zst(items))  # noqa: SLF001
        (p / "access.json").write_text(json.dumps({"tier": tier}))
        (p / "suite.json").write_text(
            json.dumps(
                {
                    "tier": tier,
                    "suite_rules_version": "test",
                    "seed": 0,
                    "tasks": tasks,
                    "inputs": ins,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )

    return FX.commit(
        out,
        tool="pbench",
        name=name,
        type_="eval_suite",
        params={"limit": None, "tier": tier, "external": external or []},
        write=write,
        parents=[],
        rights=EVAL_ONLY,
        command="dev",
    )


def cid(art: Path) -> str:
    return json.loads((art / "manifest.json").read_text(encoding="utf-8"))["content_id"]


def rules(**over: Any) -> dict[str, Any]:
    h = norm1(HEAD)
    r: dict[str, Any] = {
        "tmpl": {
            "rule": "tmpl-1",
            "min_share": 0.01,
            "min_count": 20,
            "affixes": {SOURCE: {"head": {"chars": len(h), "sha256": sha(h)}, "tail": None}},
        },
        "norm": "norm-1",
        "shingle": {"unit": "char", "n": 5},
        "bands": 16,
        "rows": 4,
        "stage": "s2-length-adaptive",
    }
    r.update(over)
    return r


def sealed_rows(sizes: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """가짜 근접 색인 줄 — 해시·길이·밴드 열쇠만(글 없음). 열 개 중 하나는 밴드 없음(짧은 글)."""
    rows = []
    for suite, n in (sizes or SEALED_SIZES).items():
        for k in range(n):
            h = sha(f"fx-sealed:{suite}:{k}")
            bands = [] if k % 10 == 9 else [int(sha(f"{h}:{b}")[:15], 16) for b in range(16)]
            rows.append(
                {
                    "eval_ref": h[:12],
                    "suite": suite,
                    "len_norm": 30 + k % 50,
                    "exact_key": "sha256:" + sha(f"fx-key:{suite}:{k}"),
                    "bands": bands,
                }
            )
    rows.sort(key=lambda r: (r["eval_ref"], r["suite"]))
    return rows


def near_index(
    out: Path,
    rows: list[dict[str, Any]] | None = None,
    *,
    rules_doc: dict[str, Any] | None = None,
    near_dup: dict[str, Any] | None = NEAR_DUP,
    name: str = "near-index-fx",
) -> Path:
    rs = sealed_rows() if rows is None else rows
    head = {"rules": rules_doc or rules(), "inputs": [], "counts": {"items": len(rs)}}

    def write(p: Path) -> None:
        (p / "index.json").write_text(
            json.dumps(head, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (p / "items").mkdir()
        (p / "items" / "shard_000000.jsonl.zst").write_bytes(FX._zst(rs))  # noqa: SLF001

    params: dict[str, Any] = {"fx": name, "n": len(rs), "r": sha(json.dumps(head, sort_keys=True))}
    if near_dup is not None:
        params["near_dup"] = near_dup
    return FX.commit(
        out,
        tool="pbench",
        name=name,
        type_="overlap_index",
        params=params,
        write=write,
        parents=[],
        rights=EVAL_ONLY,
        command="final",
    )


def base_records(tune_n: int = 299, pool_n: int = 505) -> list[dict[str, Any]]:
    """두 묶음 문항의 원 반입 기록(접기 전 질문)."""
    return [record(it) for it in orig_items("t", tune_n) + orig_items("p", pool_n)]


def inputs(
    out: Path,
    *,
    tune_n: int = 299,
    pool_n: int = 505,
    rows=None,
    records: list[dict[str, Any]] | None = None,
    **kw: Any,
) -> tuple[Path, Path, Path, Path]:
    """(near_index, 묶음 299, 묶음 505, 원 반입). records 를 주면 그 기록으로 반입을 지음(기본 = 두 묶음 문항의 원 기록 전부)."""
    qa = qa_import(out, base_records() if records is None else records)
    ext = [cid(qa)]
    tune = dev_suite(out, "suite-tune-v0", open_items("t", tune_n), external=ext)
    pool = dev_suite(out, "suite-tune-pool-v0", open_items("p", pool_n), external=ext)
    ni = near_index(out, rows, **kw)
    return ni, tune, pool, qa


def params(out: Path, ni: Path, devs: list[Path], qas: list[Path]) -> dict[str, Any]:
    return {
        "near_index": FX.ref(out, ni),
        "dev": [FX.ref(out, d) for d in devs],
        "qa": [FX.ref(out, q) for q in qas],
    }


def run(tmp: Path, out: Path, p: dict[str, Any], tag: str, *, precheck_only: bool = False):
    """(결과, 산출 폴더 | None, status | precheck.json)."""
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"leak_list": f"leak-list-{tag}"},
        "params": p,
    }
    run_dir = tmp / "runs" / tag
    r = KF.run_tool(
        "eval",
        "leakprint",
        b,
        out,
        run_dir,
        python=Path(sys.executable),
        extra=["--precheck-only"] if precheck_only else None,
    )
    st = None
    for nm in ("status.json", "precheck.json"):
        f = run_dir / nm
        if f.is_file():
            st = json.loads(f.read_text(encoding="utf-8"))
            break
    art = out / st["leak_list"] if r.returncode == 0 and st and "leak_list" in st else None
    return r, art, st


def fixture_texts() -> set[str]:
    """시험 재료의 문항 글(질문·보기·정답) 전부 — 산출에 없어야 함."""
    out: set[str] = set()
    for tag, n in (("t", 299), ("p", 505)):
        for it in open_items(tag, n) + orig_items(tag, n):
            out.add(it["prompt"]["question"])
            out.update(o["text"] for o in it["prompt"]["options"])
            out.add(it["answer"]["text"])
        out.update(context(tag, i) for i in range(n) if folds(i))
    return out
