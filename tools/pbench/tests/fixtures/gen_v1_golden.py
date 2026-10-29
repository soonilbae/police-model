# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 생성 스크립트의 진행 출력
"""pbench 판 1 차단목록의 골든 digest 를 만든다 (PB-19 의 기대 출력 생성 스크립트).

판 1 구현은 git 의 한 판(기본 `HEAD` — 판 2 가 아직 커밋되지 않았을 때만 판 1 이다)에서 꺼내 임시 디렉터리에서 돌린다.
입력 = 합성 상류의 pbench ids → prep clean → derive bench(작업 트리 — 판 2) 후보에서 `title` 키를 뺀 사본(= 판 1 derive 의 후보 꼴).
그 후보로 판 1 pbench `holdout` 을 돌려 차단목록의 내용 파일(`blocklist.json`·`ids/`·`derived/`)을 digest 로 적는다.
결과 `pbench_v1_blocklist_golden.json` = {"pbench_contract_version": 1, "source_rev", "blocklist_json"(inputs 의 content_id 뺀 것),
"inputs_roles", "ids_digest", "derived_digest", "ids_n", "derived_n"}. 줄 digest = sha256(정렬된 줄 JSON 들을 개행으로 이은 글).

사용: `uv run --offline --frozen python -I tools/pbench/tests/fixtures/gen_v1_golden.py [--rev <git 판>]`
판 2 가 커밋된 뒤에는 `--rev` 에 판 1 을 담은 커밋(`git log -- tools/pbench/tool.toml` 로 contract_version = 1 인 마지막 것)을 준다.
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
OUT = HERE / "pbench_v1_blocklist_golden.json"


def _load_vslice():
    spec = importlib.util.spec_from_file_location(
        "vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py"
    )
    mod = sys.modules["vslice_lib"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows_digest(rows: list[dict]) -> str:
    body = "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows)
    return hashlib.sha256(body.encode()).hexdigest()


def summarize(vs, bl: Path) -> dict:
    j = vs.read_json(bl / "blocklist.json")
    roles = [i["role"] for i in j.pop("inputs")]
    ids, der = vs.rows(bl, "ids"), vs.rows(bl, "derived")
    return {
        "blocklist_json": j,
        "inputs_roles": roles,
        "ids_digest": rows_digest(ids),
        "derived_digest": rows_digest(der),
        "ids_n": len(ids),
        "derived_n": len(der),
    }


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
            ["git", "-C", str(REPO), "archive", sha, "tools/pbench"],
            capture_output=True,
            check=True,
        ).stdout
        (tmp / "v1.tar").write_bytes(tar)
        with tarfile.open(tmp / "v1.tar") as t:
            t.extractall(tmp / "v1", filter="data")
        toml = (tmp / "v1/tools/pbench/tool.toml").read_text(encoding="utf-8")
        if "contract_version = 1" not in toml:
            print(
                f"{sha[:10]} 의 pbench 는 판 1 이 아니다 — --rev 를 판 1 커밋으로", file=sys.stderr
            )
            return 2
        env = {"PYTHONPATH": f"{tmp / 'v1/tools/pbench/src'}:{vs.NETBLOCK}"}
        ch = vs.Chain(vs.mu.build(tmp / "up"))

        def strip(p: Path) -> None:
            rows = vs.rows(p, "items")
            for r in rows:
                r.pop("title", None)
            vs.write_rows(p, "items", rows)

        cands = [
            vs.recommit(ch.bench("law"), strip, out=ch.out, name="law-bench-notitle"),
            vs.recommit(ch.bench("precedent"), strip, out=ch.out, name="precedent-bench-notitle"),
        ]
        r = vs.run_tool(
            "pbench",
            "holdout",
            ch.holdout_params(candidates=[vs.art(c) for c in cands]),
            out=ch.out,
            outputs={k: vs.NAMES[k] for k in ("suite_easy", "suite_main", "blocklist")},
            env=env,
            run_id="v1_holdout",
        )
        bl = r.need("blocklist")
        gold = {"pbench_contract_version": 1, "source_rev": sha, **summarize(vs, bl)}
        print("판 1 차단목록:", gold["ids_n"], "ids ·", gold["derived_n"], "derived")
    OUT.write_text(json.dumps(gold, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
    print("썼다:", OUT.relative_to(REPO))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
