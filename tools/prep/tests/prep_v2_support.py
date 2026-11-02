# SPDX-License-Identifier: Apache-2.0
"""prep 판 2 시험 재료(PR-08~PR-12) — 음성 대조용 임시 사본·읽기 세 곳(R1·R2·R3)에 지연을 꽂는 실행기.

- 음성 대조 = `mutant_src` 가 `tools/prep/src` 를 임시 폴더에 복사해 한 곳을 일부러 깬 사본을 만들고(원본은 건드리지 않음),
  `run_prep_with(src=…)` 가 그 사본으로 도구를 돌린다. 깨뜨린 자리가 이미 없어졌으면 바로 실패해 알림.
- 지연 꽂기: 도구 소스를 고치지 않고 하위 프로세스 시작 코드(`_BOOT`)가 읽기 세 곳을 감싸 잠을 넣음(제품의 시험 손잡이가 아님).
  판 2 구조: R1 = `checks.text_family_problems`(precheck 의 입력 경계 재검사), R2 = `clean.plan_sample` 을 `run_clean` 이 `prepare` 로 부름,
  R3 = 같은 `plan_sample` 을 `post._post_clean` 이 `prepare` 로 부름 — prep.md §16 의 표(어디서 읽나)를 부른 쪽 함수 이름으로 가름.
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

#: PR-11(판 2): 판 1 골든(아래 두 값)은 판 2 에서 **달라지는 것이 정상**이다(prep.md §17.22 — 판 2 의 골든 content_id 를 새로 뜸).
#: 판 2 골든 값은 설정(config/clean.yaml 의 위생·대응표·표 규칙 …)이 params 에 들어가 설정이 바뀔 때마다 달라지므로 상수로 박지 않고,
#: 「다른 임시 루트 두 번이 같음」과 「판 1 골든과 다름」으로 지킨다.
V1_GOLDEN_CONTENT_ID_FULL = (
    "merkle:sha256:75176b82918d0cf55c35b4f66d541ff9335bd2577a8e08c256a88aec53f80b51"
)
V1_GOLDEN_CONTENT_ID_LIMIT1 = (
    "merkle:sha256:0ab0a831a6f9e6cc3fb8b5e502b20536031d9ccbc5be33367f2ce2ca443e36d8"
)


def mutant_src(tmp: Path, edits: dict[str, list[tuple[str, str]]], *, name: str = "mutant") -> Path:
    """`tools/prep/src` 를 tmp/<name>/tools/prep/src 로 복사하고 `edits = {pmodel_prep 안 파일: [(옛 글, 새 글)]}` 를 적용(원본은 건드리지 않음).
    옛 글은 정확히 한 번 있어야 함(구현이 바뀌어 깨뜨릴 자리가 사라지면 바로 실패해 알림). 도구가 저장소 뿌리를 소스 위치에서 셈하므로(parents[4])
    같은 모양으로 놓고 `recipes`·`corpus` 를 심볼릭 링크로 이음."""
    root = tmp / name
    dst = root / "tools/prep/src"
    shutil.copytree(PREP_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("recipes", "corpus"):
        (root / d).symlink_to(REPO / d)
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
from pmodel_prep import checks, clean
_tfp, _ps = checks.text_family_problems, clean.plan_sample
def text_family_problems(*a, **k):
    # R1 = precheck 의 입력 경계 재검사(샤드를 흘려 읽음)
    time.sleep(float(os.environ.get("TE_R1", "0")))
    return _tfp(*a, **k)
def plan_sample(*a, **k):
    # plan_sample <- prepare <- run_clean(R2: 실행의 표본 계획 읽기) | _post_clean(R3: postcheck 가 같은 계획을 다시 세움)
    who = sys._getframe(2).f_code.co_name
    time.sleep(float(os.environ.get({"run_clean": "TE_R2", "_post_clean": "TE_R3"}.get(who, "TE_NONE"), "0")))
    return _ps(*a, **k)
checks.text_family_problems, clean.plan_sample = text_family_problems, plan_sample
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
