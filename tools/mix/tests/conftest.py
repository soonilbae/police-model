# SPDX-License-Identifier: Apache-2.0
"""mix 시험 fixture — 합성 상류 → prep clean 세 원천 + 시험용 training·blocklist·tokenizer_line 한 벌(세션)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

pytest.importorskip(
    "tokenizers",
    reason="tokenizers==0.23.2 가 이 환경에 없음(workspace lock 대기 — work/vslice/progress-A.md)",
)

import mix_fixture as X  # noqa: E402

PF = X.PF
SOURCES = ("law", "precedent", "admrul")


class World:
    def __init__(self, root: Path, **kw) -> None:
        snap = X.tokenizer_snapshot()
        if snap is None:
            pytest.skip(
                "Qwen3.5-9B 토크나이저 파일이 이 기계 HF 캐시에 없음(PMODEL_TEST_TOKENIZER_DIR 로 지정)"
            )
        mu = PF.load_upstream_module()
        self.root = root
        self.up = mu.build(root, **kw)
        self.out = Path(self.up.output_dir)
        srcs = [s for s in (*SOURCES, "synth_denied") if s in self.up.arts]
        self.texts = {s: (Path(self.up.arts[s]["text"]), self.up.arts[s]["text_cid"]) for s in srcs}
        self.reg, _ = PF.make_registry(self.out, self.texts)
        self.units = [u for u in PF.DEFAULT_UNITS if u["source"] in self.texts]
        self.clean = {}
        for s in srcs:
            if s == "synth_denied":
                continue  # 학습 금지 원천을 정제하지 않고 아래에서 혼합 경계용 합성 산출을 만든다.
            params = PF.clean_params(self.out, self.texts[s][0], self.reg, s)
            name = f"{s.replace('_', '-')}-clean"
            # 판 2 정제의 표본 → 승인 값 → 전체 순서를 합성 저장소에서도 지킨다.
            rc, sample, err = PF.run_prep(
                self.out,
                root / "runs" / f"prep-{s}-sample",
                {**params, "limit": 100000},
                name=name,
            )
            assert rc == 0, err
            params["full_run_approval"] = f"D2-0001@{Path(sample['clean']).name}"
            rc, st, err = PF.run_prep(
                self.out,
                root / "runs" / f"prep-{s}",
                params,
                name=name,
            )
            assert rc == 0, err
            self.clean[s] = self.out / st["clean"]
        if "synth_denied" in self.texts:
            self.clean["synth_denied"] = X.make_denied_clean(self.out, self.clean["law"])
        self.train = (
            X.make_training(self.out, self.clean["law"], self.reg) if "law" in self.clean else None
        )
        b = X.BLOCKED
        self.items = [
            ("bench:article_number:x", b["meta"]["qa"]["question"], b["meta"]["qa"]["answer"]),
            (
                "bench:holding_polarity:y",
                "다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n가상 쟁점",
                "적극",
            ),
        ]
        self.block = X.make_blocklist(self.out, self.reg, self.units, items=self.items)
        self.tok = X.make_tokenizer_line(self.out, snap)

    def params(self, corpus=SOURCES, derived=True, **over):
        p = {
            "corpus": [X.ref(self.out, self.clean[s], "c") for s in corpus],
            "derived": [X.ref(self.out, self.train, "d")]
            if derived and self.train is not None
            else [],
            "registry": X.ref(self.out, self.reg, "r"),
            "blocklist": X.ref(self.out, self.block, "b"),
            "tokenizer": X.ref(self.out, self.tok, "t"),
            "context_to_cpt": False,
        }
        if any(
            (X.mf.read_manifest(self.clean[s]) or {}).get("contract_version", 1) >= 2
            for s in corpus
        ):
            marks = PF.make_empty_marks(self.out, list(self.clean.values()))
            p["marks"] = X.ref(self.out, marks, "marks")
        p.update(over)
        return p

    def run(self, *, name="vslice-cpt", run="mix", env=None, precheck_only=False, **over):
        return X.run_mix(
            self.out,
            self.root / "runs" / run,
            self.params(**over),
            name=name,
            env=env,
            precheck_only=precheck_only,
        )


@pytest.fixture(scope="session")
def world(tmp_path_factory: pytest.TempPathFactory) -> World:
    w = World(tmp_path_factory.mktemp("mix_world"))
    w.result = w.run()
    return w


@pytest.fixture
def fresh(tmp_path: Path):
    def _make(**kw) -> World:
        return World(tmp_path / f"w{len(list(tmp_path.iterdir()))}", **kw)

    return _make
