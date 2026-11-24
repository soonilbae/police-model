# SPDX-License-Identifier: Apache-2.0
"""eval trainblock(eval.md §34 — 회차 TB1) 시험 재료와 감시 묶음 호환 사슬.

**모든 글은 지어낸 것이다** — 어느 벤치·기출의 글도 옮기지 않았다. 원천 이름(bench_*)은 도구가 키로 읽는 값이라 그 꼴만 따름.
`watch_chain` 은 이 회차 **전** 코드에서도 돌아야 하므로(골든을 고치기 전 코드로 잼) 이 모듈은 새 모듈(trainblock·tbflow)을 import 하지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import forms_support as S  # noqa: E402
import probe_support as PS  # noqa: E402
import qc_support as QS  # noqa: E402

FX, KF = S.FX, S.KF
EVAL_ONLY = QS.EVAL_ONLY


def tree_digest(d: Path, measure: str | None = None) -> str:
    """내용 파일 지문(logs·manifest·measures.json 제외 — measures 는 걸린 시간·메모리 칸이 돌 때마다 다름) + 도구 measure 하나의 값."""
    tb = {k: v for k, v in S.tree_bytes(d).items() if k != "measures.json"}
    if measure is not None:
        tb["measure"] = json.loads((d / "measures.json").read_text(encoding="utf-8")).get(measure)
    return hashlib.sha256(
        json.dumps(tb, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def run_tool(
    tmp: Path, out: Path, command: str, role: str, p: dict, tag: str, *, extra=None, env=None
):
    """(결과, 산출 폴더 | None, status | precheck.json)."""
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {role: f"{role.replace('_', '-')}-{tag}"},
        "params": p,
    }
    run_dir = tmp / "runs" / tag
    r = KF.run_tool(
        "eval", command, b, out, run_dir, python=Path(sys.executable), extra=extra, env=env
    )
    st = None
    for nm in (
        "status.sample.json" if p.get("limit") is not None else "status.json",
        "precheck.json",
    ):
        f = run_dir / nm
        if f.is_file():
            st = json.loads(f.read_text(encoding="utf-8"))
            break
    art = out / st[role] if r.returncode == 0 and st and role in st else None
    return r, art, st


def watch_chain(tmp: Path) -> dict[str, tuple[str, str]]:
    """감시 묶음(watchsuite) 셋을 합성 반입으로 지어 벤치마다 (content_id, 내용 지문) — [compat] 골든 재료."""
    out = tmp / "out"
    sets = PS.bench_sets()
    for r in sets["mmlu"]:
        r["metadata"]["origin_method"] = "llm_assisted"
    got: dict[str, tuple[str, str]] = {}
    for k in ("redux", "pro", "mmlu"):
        art_in = QS.qa(out, f"bench-{k}-qa", sets[k], rights=PS.EVAL_ONLY)
        p = {"watch": [FX.ref(out, art_in)], "qc_seed": PS.SEED}
        r, art, _st = run_tool(tmp, out, "watchsuite", "watch_suite", p, k)
        assert r.returncode == 0 and art is not None, r.stderr
        m = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
        got[k] = (m["content_id"], tree_digest(art, "eval.watchsuite"))
    return got


def tb_chain(tmp: Path) -> tuple[str, str]:
    """trainblock 합성 반입으로 차단 목록 하나를 지어 (content_id, 내용 지문 + measure eval.trainblock) — [compat] 골든 재료."""
    out = tmp / "out"
    benches, suites = inputs(out)
    r, art, _st = run_tool(
        tmp, out, "trainblock", "blocklist", tb_params(out, benches, suites), "gold"
    )
    assert r.returncode == 0 and art is not None, r.stderr
    m = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    return m["content_id"], tree_digest(art, "eval.trainblock")


# ── trainblock 합성 반입·묶음 ──


def prompt_only(
    source: str, key: str, instruction: str | None, *, excluded: bool = False
) -> dict[str, Any]:
    r = QS.rec(source, key, "s", None, [], choice=None, kind="prompt_only")
    r["prompt"]["instruction"] = instruction
    if excluded:
        r["triage"]["exclude_reason"] = "prompt_missing"
    return r


def bench_a() -> list[dict[str, Any]]:
    """보기 꼴 — a1·a2 는 같은 줄기·다른 정답(흔한 질문 → 질문 열쇠 없음), a3·a4 는 같은 질문·같은 정답(되풀이)."""
    stem = "가상 줄기: 다음 중 옳은 것은?"
    return [
        QS.rec("bench_fxa", "a1", "s", stem, ["가상 보기 하나", "가상 보기 둘"], choice=0),
        QS.rec("bench_fxa", "a2", "s", stem, ["가상 보기 셋", "가상 보기 넷"], choice=1),
        QS.rec(
            "bench_fxa",
            "a3",
            "s",
            "가상 질문 셋은 무엇인가?",
            ["가상 답", "가상 오답"],
            choice=0,
            answer_text="가상 답",
        ),
        QS.rec(
            "bench_fxa", "a4", "s", "가상 질문 셋은 무엇인가 ?", ["가상 답", "다른 오답"], choice=0
        ),
    ]


def bench_b() -> list[dict[str, Any]]:
    """지시만 — 질문 칸이 비고 지시문 칸에 글(b1·b3 같은 지시 → 되풀이돼도 질문 열쇠), 제외 표시 기록 하나는 두 칸이 다 빔."""
    return [
        prompt_only("bench_fxb", "b1", "가상 지시: 세 문장으로 답하시오."),
        prompt_only("bench_fxb", "b2", "가상 지시: 표로 정리하시오."),
        prompt_only("bench_fxb", "b3", "가상 지시: 세 문장으로 답하시오."),
        prompt_only("bench_fxb", "b4", None, excluded=True),
    ]


def bench_c() -> list[dict[str, Any]]:
    """단답 — 정답 글이 수."""
    return [
        QS.rec(
            "bench_fxc", "c1", "s", "가상 계산: 9 더하기 9 는?", [], choice=None, answer_text="18"
        )
    ]


def suite_lines() -> list[dict[str, Any]]:
    """같은 문항 id 의 두 줄(줄 과제 둘) — 같은 block_view 라 열쇠는 한 벌."""
    t = "가상 묶음 질문: 이 가상 사안의 쟁점은?"
    a = QS.held_line("h1", "fx_a", t, ["가상 쟁점"])
    b = QS.held_line("h1", "fx_b", t, ["가상 쟁점"])
    return [a, b]


def held(
    out: Path,
    task: str,
    lines: list[dict[str, Any]],
    *,
    registry: str | None,
    name: str | None = None,
) -> Path:
    """QS.held_suite 와 같되 머리 inputs 에 보존 목록(registry) 역할을 적을 수 있음."""
    ls = sorted(lines, key=lambda x: (x["id"], x["task"]))
    head = {
        "task": task,
        "rule": f"fx-{task}",
        "inputs": [{"role": "registry", "content_id": registry}] if registry else [],
    }

    def write(p: Path) -> None:
        (p / "held_suite.json").write_text(json.dumps(head, ensure_ascii=False), encoding="utf-8")
        (p / "items").mkdir()
        (p / "items" / "shard_000000.jsonl.zst").write_bytes(FX._zst(ls))  # noqa: SLF001

    return FX.commit(
        out,
        tool="eval",
        name=name or f"held-{task.replace('_', '-')}",
        type_="held_suite",
        params={"fx": task, "n": len(ls), "reg": registry},
        write=write,
        parents=[],
        rights=EVAL_ONLY,
        command="heldsuite",
    )


def inputs(out: Path, *, rights_a=None) -> tuple[list[Path], list[Path]]:
    a = QS.qa(out, "bench-fxa-qa", bench_a(), rights=rights_a or EVAL_ONLY)
    b = QS.qa(out, "bench-fxb-qa", bench_b(), rights=EVAL_ONLY)
    c = QS.qa(out, "bench-fxc-qa", bench_c(), rights=EVAL_ONLY)
    s = held(out, "fx_task", suite_lines(), registry=None)
    return [a, b, c], [s]


def tb_params(
    out: Path, benches: list[Path], suites: list[Path] | None = None, **kw: Any
) -> dict[str, Any]:
    p: dict[str, Any] = {"bench_qa": [FX.ref(out, x) for x in benches]}
    if suites:
        p["suites"] = [FX.ref(out, x) for x in suites]
    p.update(kw)
    return p
