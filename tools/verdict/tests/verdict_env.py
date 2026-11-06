# SPDX-License-Identifier: Apache-2.0
"""verdict 종단 시험 실행기 — 임시 출력 루트 + 보존 ID 목록 + 명령 실행기(진짜 CLI 진입점을 프로세스 안에서).

모듈 이름이 도구마다 달라야 함께 돌 때 겹치지 않으므로 conftest 가 아니라 이 파일에 둔다(`from conftest import …` 는 다른 도구의 conftest 를 집을 수 있음).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import verdict_fx as FX
from pmodel_verdict import cli


class Env:
    """임시 출력 루트 + 보존 ID 목록 + 명령 실행기(진짜 CLI 진입점을 프로세스 안에서)."""

    def __init__(self, tmp: Path, n_per_task: int = 60, n_boot: int = 200) -> None:
        self.root = tmp
        self.out = tmp / "output"
        self.out.mkdir(parents=True)
        self.struct = FX.structure(n_per_task)
        self.reg = FX.registry_artifact(self.out, self.struct)
        self.base: dict[str, Any] = FX.config_values()
        self.base["bootstrap_n"] = n_boot
        # 기출 판정 몫 개수 대조(D2-0398 V1) — 시험 재료의 기출 과제는 n_per_task 문항이므로 정해진 분할 수를 그에 맞춤(config 값이 아님)
        self.base["polqa_split"] = {"tune": 0, "gate": n_per_task, "reserve": 2}
        self.n_runs = 0

    def run(
        self, cmd: str, params: dict[str, Any], *, precheck_only: bool = False
    ) -> tuple[int, dict[str, Any]]:
        self.n_runs += 1
        d = self.root / "runs" / f"{self.n_runs:03d}-{cmd}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "params.json").write_text(
            json.dumps({"bundle_version": 1, "params": params, "outputs": {}}), encoding="utf-8"
        )
        args = [
            cmd,
            "--params",
            str(d / "params.json"),
            "--out",
            str(self.out),
            "--run-dir",
            str(d),
        ]
        if precheck_only:
            args.append("--precheck-only")
        rc = cli.main(args)
        st = d / "status.json" if (d / "status.json").is_file() else d / "precheck.json"
        return rc, (json.loads(st.read_text(encoding="utf-8")) if st.is_file() else {})

    def art(self, status: dict[str, Any], role: str) -> Path:
        return self.out / status[role]

    def oc(self, **over: Any) -> tuple[int, dict[str, Any]]:
        return self.run("oc", {**self.base, "holdout_ids": FX.ref_of(self.out, self.reg), **over})

    def prereg(self, oc_dir: Path, **over: Any) -> tuple[int, dict[str, Any]]:
        return self.run(
            "prereg",
            {
                **self.base,
                "holdout_ids": FX.ref_of(self.out, self.reg),
                "oc": FX.ref_of(self.out, oc_dir),
                **over,
            },
        )

    def judge(self, prereg_dir: Path, scores_dir: Path, **over: Any) -> tuple[int, dict[str, Any]]:
        return self.run(
            "judge",
            {
                **self.base,
                "prereg": FX.ref_of(self.out, prereg_dir),
                "scores": FX.ref_of(self.out, scores_dir),
                **over,
            },
        )

    def chain(self, effect: float = 0.1, seed: int = 1, **score_kw: Any) -> dict[str, Path]:
        rc, st = self.oc()
        assert rc == 0, st
        oc_dir = self.art(st, "oc_table")
        rc, st = self.prereg(oc_dir)
        assert rc == 0, st
        pr_dir = self.art(st, "preregistration")
        scores = FX.make_scores(self.struct, effect=effect, seed=seed, **score_kw)
        sd = FX.scores_artifact(self.out, scores, self.reg)
        return {"oc": oc_dir, "prereg": pr_dir, "scores": sd}
