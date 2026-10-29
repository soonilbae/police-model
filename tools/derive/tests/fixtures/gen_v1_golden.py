# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 생성 스크립트의 진행 출력
"""derive 판 1(계약 판 1 — title 필드 없음) 산출 줄의 골든 digest 를 만든다 (DV-13 의 기대 출력 생성 스크립트).

판 1 구현은 git 의 한 판(기본 `HEAD` — 판 2 가 아직 커밋되지 않았을 때만 판 1 이다)에서 꺼내 임시 디렉터리에서 돌린다.
합성 상류(tests/vslice/make_upstream.py)·pbench ids·prep clean 은 지금 작업 트리 것을 쓴다(derive 만 판 1).
결과 `derive_v1_golden.json` = {"derive_contract_version": 1, "source_rev": <git 판>, "bench": {law, precedent}, "train": {...}}
각 값은 {줄 id: sha256(json.dumps(줄, sort_keys=True, ensure_ascii=False))}. 줄에 `title`·`meta.qa.title` 이 있으면 중단.

사용: `uv run --offline --frozen python -I tools/derive/tests/fixtures/gen_v1_golden.py [--rev <git 판>]`
판 2 가 커밋된 뒤에는 `--rev` 에 판 1 을 담은 커밋(`git log -- tools/derive/tool.toml` 로 contract_version = 1 인 마지막 것)을 준다.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
OUT = HERE / "derive_v1_golden.json"


def _load_vslice():
    spec = importlib.util.spec_from_file_location(
        "vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py"
    )
    mod = sys.modules["vslice_lib"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def digest(row: dict) -> str:
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", default="HEAD")
    a = ap.parse_args()
    vs = _load_vslice()
    sha = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", a.rev], capture_output=True, text=True, check=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        tar = subprocess.run(
            ["git", "-C", str(REPO), "archive", sha, "tools/derive"],
            capture_output=True,
            check=True,
        ).stdout
        (tmp / "v1.tar").write_bytes(tar)
        with tarfile.open(tmp / "v1.tar") as t:
            t.extractall(tmp / "v1", filter="data")
        toml = (tmp / "v1/tools/derive/tool.toml").read_text(encoding="utf-8")
        if "contract_version = 1" not in toml:
            print(
                f"{sha[:10]} 의 derive 는 판 1 이 아니다 — --rev 를 판 1 커밋으로", file=sys.stderr
            )
            return 2
        env = {
            "PYTHONPATH": f"{tmp / 'v1/tools/derive/src'}:{vs.NETBLOCK}",
        }
        ch = vs.Chain(vs.mu.build(tmp / "up"))
        golden: dict = {"derive_contract_version": 1, "source_rev": sha, "bench": {}, "train": {}}
        for src in ("law", "precedent"):
            for command, role, sub, key in (
                ("bench", "candidates", "items", "bench"),
                ("train", "training", "records", "train"),
            ):
                name = f"{src}-bench-v1" if command == "bench" else f"{src}-train-v1"
                r = vs.run_tool(
                    "derive",
                    command,
                    ch.derive_params(src),
                    out=ch.out,
                    outputs={role: name},
                    env=env,
                    run_id=f"v1_{command}_{src}",
                )
                rows = vs.rows(r.need(role), sub)
                for x in rows:
                    holder = x if command == "bench" else x["meta"]["qa"]
                    if "title" in holder:
                        print(f"판 1 줄에 title 이 있다: {x['id']}", file=sys.stderr)
                        return 2
                golden[key][src] = {x["id"]: digest(x) for x in rows}
                print(f"{command} {src}: {len(rows)} 줄")
    OUT.write_text(
        json.dumps(golden, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8"
    )
    print("썼다:", OUT.relative_to(REPO))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
