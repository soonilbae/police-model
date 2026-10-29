# SPDX-License-Identifier: Apache-2.0
"""prep 판 2 시험 재료(PR-08~PR-12) — 음성 대조용 임시 사본·읽기 세 곳(R1·R2·R3)에 지연을 꽂는 실행기.

- 음성 대조 = `mutant_src` 가 `tools/prep/src` 를 임시 폴더에 복사해 한 곳을 일부러 깬 사본을 만들고(원본은 건드리지 않음),
  `run_prep_with(src=…)` 가 그 사본으로 도구를 돌린다. 깨뜨린 자리가 이미 없어졌으면 바로 실패해 알림.
- 지연 꽂기: 도구 소스를 고치지 않고 하위 프로세스 시작 코드(`_BOOT`)가 읽기 세 곳을 감싸 잠을 넣음(제품의 시험 손잡이가 아님).
  R1 = `checks.precheck` 가 부르는 `iter_shards`, R2 = `cli.run_clean` 이 부르는 `checks.selected_inputs`,
  R3 = `checks.postcheck` 가 부르는 `selected_inputs` — prep.md §16 의 표(어디서 읽나)를 부른 쪽 함수 이름으로 가름.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import prep_fixture as F

REPO = F.REPO
PREP_SRC = F.PREP_SRC

#: PR-11 골든 — 판 1 구현(git HEAD 의 tools/prep/src)이 같은 합성 fixture 로 만든 law-clean 의 content_id.
#: 만든 법: HEAD 소스를 임시 폴더에 풀어(`git archive HEAD tools/prep/src`) PYTHONPATH 로 앞세우고 conftest.World 로 같은 호출을 두 번(다른 임시 루트) 돌려
#: 두 번 모두 같은 값이 나온 것을 적음. fixture(tests/vslice/make_upstream.py)나 정제 규칙이 바뀌어 값이 달라지면 이유를 적고 다시 만들 것.
GOLDEN_CONTENT_ID_FULL = (
    "merkle:sha256:75176b82918d0cf55c35b4f66d541ff9335bd2577a8e08c256a88aec53f80b51"
)
GOLDEN_CONTENT_ID_LIMIT1 = (
    "merkle:sha256:0ab0a831a6f9e6cc3fb8b5e502b20536031d9ccbc5be33367f2ce2ca443e36d8"
)


def mutant_src(tmp: Path, edits: dict[str, list[tuple[str, str]]], *, name: str = "mutant") -> Path:
    """`tools/prep/src` 를 tmp/<name>/src 로 복사하고 `edits = {pmodel_prep 안 파일: [(옛 글, 새 글)]}` 를 적용. 옛 글은 정확히 한 번 있어야 함."""
    dst = tmp / name / "src"
    shutil.copytree(PREP_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, pairs in edits.items():
        f = dst / "pmodel_prep" / rel
        text = f.read_text(encoding="utf-8")
        for old, new in pairs:
            assert text.count(old) == 1, (
                f"{rel}: 깨뜨릴 자리가 {text.count(old)}번 — 구현이 바뀜, 시험의 사본 편집을 고칠 것: {old!r}"
            )
            text = text.replace(old, new)
        f.write_text(text, encoding="utf-8")
    return dst


_BOOT = r"""
import os, runpy, sys, time
from pmodel_prep import checks
_iter, _sel = checks.iter_shards, checks.selected_inputs
def iter_shards(*a, **k):
    if sys._getframe(1).f_code.co_name == "precheck":
        time.sleep(float(os.environ.get("TE_R1", "0")))
    return _iter(*a, **k)
def selected_inputs(*a, **k):
    who = sys._getframe(1).f_code.co_name
    time.sleep(float(os.environ.get({"run_clean": "TE_R2", "postcheck": "TE_R3"}.get(who, "TE_NONE"), "0")))
    return _sel(*a, **k)
checks.iter_shards, checks.selected_inputs = iter_shards, selected_inputs
sys.argv = ["pmodel_prep", *sys.argv[1:]]
runpy.run_module("pmodel_prep", run_name="__main__", alter_sys=True)
"""


def run_prep_with(
    out: Path,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str,
    src: Path = PREP_SRC,
    r1: float = 0.0,
    r2: float = 0.0,
    r3: float = 0.0,
) -> tuple[int, dict[str, Any] | None, str]:
    """`F.run_prep` 와 같은 꼴 + 소스 자리(src)·읽기 세 곳의 지연(초)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {"clean": name},
                "stage": "clean",
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    e = {
        **os.environ,
        "PYTHONPATH": str(src),
        "TE_R1": str(r1),
        "TE_R2": str(r2),
        "TE_R3": str(r3),
    }
    argv = [
        sys.executable,
        "-c",
        _BOOT,
        "clean",
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=300, cwd=REPO)
    sp = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r.returncode, st, r.stderr


def set_measures(art: Path, measures: dict[str, Any]) -> None:
    """합성 상류 산출물의 measures.json 을 덮어씀(content_id 밖 — 상류 도구가 낸 measure 를 흉내)."""
    p = art / "measures.json"
    os.chmod(art, 0o755)
    if p.exists():
        os.chmod(p, 0o644)
    p.write_text(json.dumps(measures, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
