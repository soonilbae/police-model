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
        **over,
    ):
        return F.run_prep(
            self.out,
            self.root / "runs" / (run or source),
            self.params(source, **over),
            name=name or f"{source.replace('_', '-')}-clean",
            env=env,
            precheck_only=precheck_only,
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
