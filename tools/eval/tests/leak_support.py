# SPDX-License-Identifier: Apache-2.0
"""eval leakprint(eval.md §48 — 회차 EV-leak) 시험 재료 — 가짜 열린 개발 묶음 둘 · 가짜 근접 색인(봉인 셋 해시).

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


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def norm1(s: str) -> str:
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(
        ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    )


def item(tag: str, i: int) -> dict[str, Any]:
    """가짜 객관식 문항 — 셋 중 하나는 틀 머리가 붙고, 일곱 중 하나는 짧은 글(어절 < 6 — 밴드 없음)."""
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


def open_items(tag: str, n: int) -> list[dict[str, Any]]:
    return [item(tag, i) for i in range(n)]


def dev_suite(out: Path, name: str, items: list[dict[str, Any]], *, tier: str = "main") -> Path:
    return FX.make_suite(out, tier=tier, items=items, name=name, rights=EVAL_ONLY)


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


def inputs(
    out: Path, *, tune_n: int = 299, pool_n: int = 505, rows=None, **kw: Any
) -> tuple[Path, Path, Path]:
    tune = dev_suite(out, "suite-tune-v0", open_items("t", tune_n))
    pool = dev_suite(out, "suite-tune-pool-v0", open_items("p", pool_n))
    ni = near_index(out, rows, **kw)
    return ni, tune, pool


def params(out: Path, ni: Path, devs: list[Path]) -> dict[str, Any]:
    return {"near_index": FX.ref(out, ni), "dev": [FX.ref(out, d) for d in devs]}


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
        for it in open_items(tag, n):
            out.add(it["prompt"]["question"])
            out.update(o["text"] for o in it["prompt"]["options"])
            out.add(it["answer"]["text"])
    return out
