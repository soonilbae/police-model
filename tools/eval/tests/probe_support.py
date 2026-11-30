# SPDX-License-Identifier: Apache-2.0
"""망각 문항(probe — eval.md §30) 시험 재료 — 합성 벤치 반입·개발 묶음·체크포인트만.

**모든 글은 지어낸 것이다** — 어느 기출(2026 포함)·벤치의 글도 옮기지 않았다. 원천 이름(bench_kmmlu_redux 등)과 과목·자격·분야 칸 값
(「법」 든 과목 이름·자격 4종·law)은 규칙 fp-1 이 키로 읽는 값이라 그 꼴만 흉내 낸다.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import forms_support as FMS  # noqa: E402
import gen_support as GS  # noqa: E402
import qc_support as QS  # noqa: E402

FX, KF = GS.FX, GS.KF
EVAL_ONLY = QS.EVAL_ONLY
SEED = "fqc-test"


def _r(source: str, key: str, subset: str, src: dict[str, Any], k: int = 4, c: int = 0, kind=None):
    opts = [f"가상 보기 {key}-{j}" for j in range(k)]
    r = QS.rec(
        source,
        key,
        subset,
        f"가상 문항 {key}: 맞는 것은?",
        opts if kind != "free" else [],
        choice=c if kind != "free" else None,
        kind=kind,
    )
    r["metadata"]["src"] = src
    return r


def bench_sets() -> dict[str, list[dict[str, Any]]]:
    redux = [
        _r("bench_kmmlu_redux", f"x{i}", "kmmlu_redux", {"category": "가상분야"}, c=i % 4)
        for i in range(6)
    ]
    pro = (
        [
            _r(
                "bench_kmmlu_pro",
                f"n{i}",
                "kmmlu_pro",
                {"subject": "가상과목", "license_name": "가상자격"},
                k=5,
                c=i % 5,
            )
            for i in range(4)
        ]
        + [
            _r(
                "bench_kmmlu_pro",
                f"l{i}",
                "kmmlu_pro",
                {"subject": "가상법개론", "license_name": "변호사"},
                k=5,
                c=i % 5,
            )
            for i in range(3)
        ]
        + [
            _r(
                "bench_kmmlu_pro",
                f"o{i}",
                "kmmlu_pro",
                {"subject": "가상세법", "license_name": "세무사"},
                k=5,
            )
            for i in range(2)
        ]
    )
    hae = (
        [_r("bench_haerae", f"h{i}", "general_knowledge-0", {}, k=5, c=i % 5) for i in range(4)]
        + [_r("bench_haerae", f"c{i}", "csat_law-0", {}, k=5) for i in range(2)]
        + [_r("bench_haerae", "f0", "proverbs_denoising-0", {}, kind="free")]
    )
    mmlu = [
        _r(
            "bench_mmlu_pro",
            f"m{i}",
            "test-0",
            {"category": "law" if i < 2 else "math"},
            k=6,
            c=i % 6,
        )
        for i in range(6)
    ]
    return {"redux": redux, "pro": pro, "hae": hae, "mmlu": mmlu}


def make_benches(out: Path) -> dict[str, Path]:
    return {k: QS.qa(out, f"bench-{k}-qa", v, rights=EVAL_ONLY) for k, v in bench_sets().items()}


def dev_items() -> list[dict[str, Any]]:
    items = GS.gen_items(8, task="external:polqa_v1:가상과목", hint=False)
    for it in items:
        it["source"] = "polqa_v1"
        it["id"] = it["id"].replace("external:polqa_v1:가상과목:", "qa:polqa_v1:가상-")
    return items


def make_dev(out: Path, *, tier: str = "main") -> list[Path]:
    items = dev_items()
    return [
        FX.make_suite(out, items=items[:5], name="dev-tune", tier=tier),
        FX.make_suite(out, items=items[5:], name="dev-pool", tier=tier),
    ]


def probe_params(
    out: Path, model: Path, benches: dict[str, Path], dev: list[Path] | None = None, **extra: Any
) -> dict[str, Any]:
    p: dict[str, Any] = {
        "model": FX.ref(out, model),
        "watch": [FX.ref(out, a) for a in benches.values()],
        "qc_seed": SEED,
    }
    if dev:
        p["dev"] = [FX.ref(out, a) for a in dev]
    p.update(extra)
    return p


def run_probe(
    tmp: Path,
    out: Path,
    params: dict,
    tag: str,
    env: dict | None = None,
    precheck_only: bool = False,
):
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"probe": f"probe-{tag}"},
        "params": params,
    }
    r = KF.run_tool(
        "eval", "probe", b, out, tmp / "runs" / tag, python=Path(sys.executable),
        env={"PMODEL_EVAL_ENGINE": "fake", **(env or {})}, extra=["--precheck-only"] if precheck_only else None,
    )  # fmt: skip
    art = None
    if r.returncode == 0 and not precheck_only:
        art = out / KF.status(tmp / "runs" / tag, sample=params.get("limit") is not None)["probe"]
    return r, art


# ── [compat] 골든(eval.md §34.5) — 고치기 전 코드에서도 돌아야 하므로 기존 재료만 쓴다 ──


def probe_digest(art: Path) -> str:
    """내용 파일 지문(logs·manifest·measures.json 제외 — measures 는 걸린 시간·메모리 칸이 돌 때마다 다름) + measure eval.probe 값."""
    tb: dict[str, Any] = {k: v for k, v in FMS.tree_bytes(art).items() if k != "measures.json"}
    tb["measure"] = json.loads((art / "measures.json").read_text(encoding="utf-8")).get(
        "eval.probe"
    )
    return hashlib.sha256(
        json.dumps(tb, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def probe_chain(tmp: Path) -> dict[str, tuple[str, str]]:
    """망각 문항 둘(기반 render-1 · 채팅 틀 선언 render-3)을 합성 재료로 지어 run 마다 (content_id, 내용 지문).

    레시피 단계 forgetting_probe_gemma 의 두 run(base·it)과 같은 꼴: 감시 넷(보기 수 4·5·6 혼합 — EV-fix 가 고친 경우) + 개발 묶음 둘.
    """
    out = tmp / "out"
    benches = make_benches(out)
    dev = make_dev(out)
    got: dict[str, tuple[str, str]] = {}
    for tag, decl in (("base", GS.DECL_BASE), ("it", GS.DECL_OFF_KWARG)):
        model = GS.make_model(out, name=tag, decl=decl)
        r, art = run_probe(tmp, out, probe_params(out, model, benches, dev), tag)
        assert r.returncode == 0 and art is not None, r.stderr
        m = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
        got[tag] = (m["content_id"], probe_digest(art))
    return got
