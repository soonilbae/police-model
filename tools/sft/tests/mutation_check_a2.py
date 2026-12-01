# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201
"""A2·G-13 계약 시험의 음성 대조 재현 스크립트(시험자 도구 — 제품 코드는 건드리지 않음).

작업 사본(저장소의 tools/sft · recipes/police · scripts/ops 일부)을 임시 폴더에 복사해 **한 군데씩** 깨뜨리고, 짝 시험(빠른 묶음)이 실패하는지 본다.
저장소 원본은 읽기만 한다. 모든 변이가 「시험 실패」로 잡히면 끝 코드 0, 하나라도 통과하면 1 (그 변이는 시험이 못 잡는 구멍).

    python3 tools/sft/tests/mutation_check_a2.py            # 전부
    python3 tools/sft/tests/mutation_check_a2.py g13        # 이름에 g13 이 든 것만

env: MUT_PYTHON(기본 sys.executable) · PYTHONPATH 는 core·train 패키지 경로를 이어 붙임.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PY = os.environ.get("MUT_PYTHON", sys.executable)

G13 = "tools/sft/tests/test_sft_g13_contract.py"
A2 = "tools/sft/tests/test_sft_a2_contract.py"
PF = "tools/sft/src/pmodel_sft/preflight.py"
TOOL = "tools/sft/tool.toml"
REC = "recipes/police/recipe.yaml"
CFG = "recipes/police/config/sft.yaml"

#: (이름, 파일, 옛 글, 새 글, 짝 시험 파일, -k 식, 전부 바꿈 여부)
MUTATIONS = [
    # ── G-13 허용식 (왕복 (가)·점검 ⑧ 이 같이 부르는 함수)
    ("g13-ratio-term-removed(바닥만)", PF, "    if e is None or MERGE_TOL_K * e <= MERGE_TOL_FLOOR:", "    if True:", G13, "not slow", False),
    ("g13-cap-removed", PF, "    elif MERGE_TOL_K * e >= MERGE_TOL_CAP:", "    elif False:", G13, "not slow", False),
    ("g13-k-times-5(배율 빠뜨림을 놓침)", PF, "MERGE_TOL_K * e", "5 * MERGE_TOL_K * e", G13, "not slow", True),
    ("g13-unmeasured-widens(없음→넓힘)", PF, "if la is not None and li is not None else None", "if la is not None and li is not None else 1.0", G13, "not slow", False),
    ("g13-cap-loosened(1e-1)", PF, "MERGE_TOL_CAP = 1e-2", "MERGE_TOL_CAP = 1e-1", G13, "not slow", False),
    ("g13-ok-always-true", PF, '"ok": d is not None and d <= tol,', '"ok": True,', G13, "not slow", False),
    # ── A2-0 선언
    ("a2-0-command-removed", TOOL, 'commands = ["train", "train-part", "train-keep", "preflight"]', 'commands = ["train", "train-part", "preflight"]', A2, "a2_0 and not negative", False),
    ("a2-0-precheck-save_epoch-removed", TOOL, '"params.save_epoch", ', "", A2, "a2_0 and not negative", False),
    ("a2-0-precheck-domain_same-removed", TOOL, '"edges.domain_same", ', "", A2, "a2_0 and not negative", False),
    ("a2-0-postcheck-save_point_listed-removed", TOOL, '"sft.save_point_listed", ', "", A2, "a2_0 and not negative", False),
    # ── A2-7 레시피·설정
    ("a2-7-command-train", REC, "    command: train-keep   # 〔A2", "    command: train   # 〔A2", A2, "a2_7 and not negative", False),
    ("a2-7-save_epoch-key-renamed", REC, "          save_epoch: sft.gemma_lora.save_epoch", "          save_epoch_x: sft.gemma_lora.save_epoch", A2, "a2_7 and not negative", True),
    ("a2-7-domain-reference-wrong", REC, 'domain_reference: ["art://eval/a0-gen-tune.gemma-4-12b-it@approved"]', 'domain_reference: ["art://eval/a0-gen-watch-haerae.gemma-4-12b-it@approved"]', A2, "a2_7 and not negative", False),
    ("a2-7-point-eval-reads-final", REC, 'model_native: "art://sft/sft-short-b0-lora-ep1-gemma-4-12b@approved"', 'model_native: "art://sft/sft-short-b0-lora-gemma-4-12b@approved"', A2, "a2_7 and not negative", False),
    ("a2-7-config-save_epoch-equals-epochs", CFG, "    save_epoch: 1 ", "    save_epoch: 2 ", A2, "a2_7 and not negative", False),
]


def _copy_sandbox(dst: Path) -> None:
    (dst / "tools").mkdir(parents=True)
    shutil.copytree(
        ROOT / "tools" / "sft", dst / "tools" / "sft",
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "data_qw1"),
    )
    shutil.copytree(ROOT / "recipes" / "police", dst / "recipes" / "police")
    (dst / "scripts" / "ops").mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "ops" / "judge_gemma_repro.py", dst / "scripts" / "ops")


def _run(sandbox: Path, test: str, k: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    extra = [str(ROOT / "packages" / "pmodel-train" / "src"), str(ROOT / "packages" / "pmodel-core" / "src")]
    env["PYTHONPATH"] = os.pathsep.join(extra + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    return subprocess.run(
        [PY, "-m", "pytest", test, "-k", k, "-q", "--no-header", "-p", "no:cacheprovider",
         "-o", "addopts=", "-x", "--tb=line"],
        cwd=sandbox, env=env, capture_output=True, text=True, timeout=900, check=False,
    )


def main(argv: list[str]) -> int:
    pick = argv[0] if argv else ""
    bad = 0
    with tempfile.TemporaryDirectory(prefix="sft-mut-") as td:
        tdp = Path(td)
        _copy_sandbox(tdp / "pristine")
        # 대조: 깨지지 않은 사본은 통과해야 함(시험이 사본 위치에서도 돈다는 증거)
        for test, k in {(m[4], m[5]) for m in MUTATIONS if pick in m[0]}:
            r = _run(tdp / "pristine", test, k)
            ok = r.returncode == 0
            print(f"[기준] {test.split('/')[-1]} -k '{k}' → {'통과' if ok else '실패(사본 환경 문제)'}")
            if not ok:
                print(r.stdout[-1500:], r.stderr[-800:])
                return 2
        for name, rel, old, new, test, k, every in MUTATIONS:
            if pick not in name:
                continue
            sb = tdp / name.split("(")[0]
            shutil.copytree(tdp / "pristine", sb)
            f = sb / rel
            src = f.read_text(encoding="utf-8")
            if old not in src:
                print(f"[건너뜀] {name}: 깨뜨릴 자리를 못 찾음 — 변이 표를 고쳐야 함")
                bad += 1
                continue
            f.write_text(src.replace(old, new) if every else src.replace(old, new, 1), encoding="utf-8")
            r = _run(sb, test, k)
            caught = r.returncode != 0
            first = next((x for x in r.stdout.splitlines() if "Error" in x or "FAILED" in x), "")
            print(f"[{'잡힘' if caught else '놓침'}] {name}  {first[:160]}")
            bad += 0 if caught else 1
    print(f"변이 {'전부 잡힘' if bad == 0 else str(bad) + ' 개 놓침/건너뜀'}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
