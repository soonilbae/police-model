# SPDX-License-Identifier: Apache-2.0
"""prep 시험 fixture — 합성 상류 한 벌(세션) + 그 위 시험용 id_registry."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import prep_fixture as F  # noqa: E402


class World:
    def __init__(self, root: Path, **kw) -> None:
        mu = F.load_upstream_module()
        self.up = mu.build(root, **kw)
        self.out = Path(self.up.output_dir)
        self.root = root
        srcs = [s for s in ("law", "precedent", "admrul", "synth_denied") if s in self.up.arts]
        self.texts = {s: (Path(self.up.arts[s]["text"]), self.up.arts[s]["text_cid"]) for s in srcs}
        self.reg, self.reg_cid = F.make_registry(self.out, self.texts)

    def params(self, source: str, **over):
        return F.clean_params(self.out, self.texts[source][0], self.reg, source, **over)

    def run(
        self,
        source: str,
        *,
        name: str | None = None,
        run: str | None = None,
        env=None,
        precheck_only=False,
        approve: bool = True,
        **over,
    ):
        """정제 한 번. 판 2 는 전체 실행이 같은 파라미터의 표본 승인(`full_run_approval`)을 요구하므로(prep.md §17.2),
        limit 없이 부르면 먼저 전부 담는 표본(limit=100000)을 돌려 그 id12 로 승인 값을 채운 뒤 전체를 돌린다
        (표본은 env 를 받지 않음 — 죽기 손잡이는 전체 실행에만). approve=False 면 승인 없이 곧장(승인 거부 시험용)."""
        nm = name or f"{source.replace('_', '-')}-clean"
        rd = self.root / "runs" / (run or source)
        if over.get("limit") is None and not precheck_only and approve:
            sp = {**self.params(source, **over), "limit": 100000}
            rc, st, err = F.run_prep(self.out, rd.with_name(rd.name + "-sample"), sp, name=nm)
            if rc != 0 or st is None:
                return rc, st, err
            over = {**over, "full_run_approval": f"D2-0001@{(self.out / st['clean']).name}"}
        return F.run_prep(
            self.out, rd, self.params(source, **over), name=nm, env=env, precheck_only=precheck_only
        )


@pytest.fixture(scope="session")
def world(tmp_path_factory: pytest.TempPathFactory) -> World:
    """세 원천을 한 번씩 정제해 둔 세션 한 벌(읽기만)."""
    w = World(tmp_path_factory.mktemp("prep_world"))
    w.results = {s: w.run(s) for s in ("law", "precedent", "admrul")}
    return w


@pytest.fixture
def fresh(tmp_path: Path):
    def _make(**kw) -> World:
        return World(tmp_path / f"w{len(list(tmp_path.iterdir()))}", **kw)

    return _make
