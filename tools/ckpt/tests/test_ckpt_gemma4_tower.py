# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""gemma4 어댑터 시험(봉인 예외 D2-0947 · Q2-250 (가)) — 시각·음성 타워가 붙은 가짜 작은 gemma4(fx_gemma4_tower.py)로 fetch → import 를 돌림.
실제 가중치·HF 캐시 스냅숏 없음, GPU 없음.

- 어댑터 값 ↔ 실제 google/gemma-4-31B-it(842da379…) 머리의 텐서 이름 꼴(구현자 읽기 확인 ㉠ 2026-12-03) 단위 시험 + 기존 세 구조 항목이 그대로인지(봉인 예외 조건)
- import 성공: 떼어 낸 텐서(타워·프로젝터)·몸통 매개변수 수 = torch 셈, 묶인 출력층, 텍스트 설정, ③-a 비트 같음·④·기준 손실
- 음성 대조: ① 텍스트 키 하나가 빠진 스냅숏 ② rename 없는 어댑터(키 겹침 0) ③ 타워를 떼지 않는 어댑터(남는 키) ④ 텍스트 몸통이 오류 없이 난수로 올라오는 대역(v1 D-0561)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as FX  # noqa: E402
import gate_fx as GX  # noqa: E402
from pmodel_ckpt import adapters, probes, stfile  # noqa: E402

REPO, REV = "pmodel-test/tiny-gemma4-tower", "f" * 40
REPO_HOLED, REV_HOLED = "pmodel-test/tiny-gemma4-tower-holed", "9" * 40
HOLE = "model.language_model.layers.2.mlp.down_proj.weight"
PRE = "import fx_gemma4_tower; fx_gemma4_tower.register()"
DROP_PREFIXES = (
    "model.vision_tower.",
    "model.embed_vision.",
    "model.audio_tower.",
    "model.embed_audio.",
)

# 실제 google/gemma-4-31B-it(842da379…) safetensors 머리의 이름 꼴 — 구현자가 머리만 읽어 확인(㉠ 2026-12-03, 이 시험은 실제 파일을 읽지 않음)
REAL_TEXT = (
    "model.language_model.layers.0.self_attn.q_proj.weight",
    "model.language_model.layers.0.self_attn.v_proj.weight",
    "model.language_model.layers.0.layer_scalar",
    "model.language_model.layers.59.mlp.down_proj.weight",
    "model.language_model.embed_tokens.weight",
    "model.language_model.norm.weight",
)
REAL_DROPPED = (
    "model.vision_tower.patch_embedder.input_proj.weight",
    "model.vision_tower.patch_embedder.position_embedding_table",
    "model.vision_tower.std_bias",
    "model.vision_tower.std_scale",
    "model.vision_tower.encoder.layers.0.self_attn.q_proj.linear.weight",
    "model.embed_vision.embedding_projection.weight",
    # 같은 구조의 음성 갈래(google/gemma-4-E4B 머리 ㉠)
    "model.audio_tower.layers.0.self_attn.q_proj.linear.weight",
    "model.embed_audio.embedding_projection.weight",
)


def test_adapter_gemma4_matches_real_tensor_name_layout():
    ad = adapters.get("gemma4")
    assert ad is not None and "gemma4" in adapters.names()
    assert ad.model_types == ("gemma4",) and ad.text_config_key == "text_config"
    assert (ad.text_class, ad.reference_class) == (
        "Gemma4ForCausalLM",
        "Gemma4ForConditionalGeneration",
    )
    for n in REAL_TEXT:
        assert not ad.is_dropped(n), n
        assert ad.renamed(n) == n.replace("model.language_model.", "model.")
    for n in REAL_DROPPED:
        assert ad.is_dropped(n), n
    part = stfile.partition({n: object() for n in (*REAL_TEXT, *REAL_DROPPED)}, ad)  # type: ignore[arg-type]
    assert sorted(part.dropped) == sorted(REAL_DROPPED)
    assert sorted(part.kept) == sorted(
        n.replace("model.language_model.", "model.") for n in REAL_TEXT
    )
    # 구조 표지가 겹치지 않음 — 등록 이름·model_type 으로만 고름(계열 이름 분기 없음)
    others = [a for k, a in adapters.ADAPTERS.items() if k != "gemma4"]
    assert all(not set(a.model_types) & set(ad.model_types) for a in others)


def test_existing_three_adapters_unchanged():
    """봉인 예외 조건 — 기존 세 구조의 어댑터 값이 이 회차 전과 글자까지 같음(산출 바이트 대조는 §14.9 의 사본 대조)."""
    got = {k: dataclass_tuple(adapters.ADAPTERS[k]) for k in ("qwen3", "qwen3_5", "gemma4_unified")}
    assert got == {
        "qwen3": ("qwen3", ("qwen3",), None, "Qwen3ForCausalLM", "Qwen3ForCausalLM", (), ()),
        "qwen3_5": (
            "qwen3_5",
            ("qwen3_5",),
            "text_config",
            "Qwen3_5ForCausalLM",
            "Qwen3_5ForConditionalGeneration",
            (("model.language_model.", "model."),),
            (r"model\.visual\.", r"mtp\."),
        ),
        "gemma4_unified": (
            "gemma4_unified",
            ("gemma4_unified",),
            "text_config",
            "Gemma4UnifiedForCausalLM",
            "Gemma4UnifiedForConditionalGeneration",
            (("model.language_model.", "model."),),
            (r"model\.vision_embedder\.", r"model\.embed_vision\.", r"model\.embed_audio\."),
        ),
    }
    assert adapters.names() == ["gemma4", "gemma4_unified", "qwen3", "qwen3_5"]


def dataclass_tuple(a: adapters.Adapter) -> tuple[Any, ...]:
    return (
        a.name,
        a.model_types,
        a.text_config_key,
        a.text_class,
        a.reference_class,
        a.rename,
        a.drop,
    )


def jr(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


@dataclass
class GT:
    base: Path
    out: Path
    cache: Path
    info: dict[str, Any]
    receipts: dict[str, Path] = field(default_factory=dict)
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)

    def fetch(self, key: str, repo: str, rev: str, mp: pytest.MonkeyPatch) -> None:
        # 기준점 용도·지시 모델(31B-it 의 등록부 꼴 — 문서 구분 기호는 eos 로 대신, D2-0407)
        entry = GX.model_entry(
            repo,
            rev,
            name=key,
            arch="gemma4",
            family="gemma",
            kind="instruct",
            tokenizer=None,
            use="baseline",
        )
        hub = GX.FakeHub(self.base / "fxt" / "remote", self.cache)
        rc, st = GX.run_fetch_inproc(
            mp, hub, entry, self.out, self.base / "runs" / f"fetch-{key}", name=f"rcpt-{key}"
        )
        assert rc == 0, st
        self.receipts[key], self.entries[key] = self.out / st["receipt"], entry

    def do_import(self, key: str, tag: str, *, arch: str | None = None):
        model = {**self.entries[key], **({"arch": arch} if arch else {})}
        params = {
            "model": model,
            "approved_receipt": GX.art_ref(self.out, self.receipts[key], f"rcpt-{key}"),
        }
        run = self.base / "runs" / f"import-{tag}"
        r = GX.run_ckpt(
            "import",
            params,
            self.out,
            run,
            self.cache,
            outputs={"tokenizer": f"tok-{tag}", "checkpoint": f"ck-{tag}"},
            pre=PRE,
        )
        return r, run


@pytest.fixture(scope="module")
def gt(tmp_path_factory: pytest.TempPathFactory):
    if not FX.TRAIN_PY.exists():
        pytest.skip("train-hf 인터프리터 없음")
    base = tmp_path_factory.mktemp("ckpt_gemma4_tower")
    env = {**os.environ, "PYTHONPATH": str(FX.ROOT / "tools" / "ckpt" / "src")}
    r = subprocess.run(
        [str(FX.TRAIN_PY), str(HERE / "fx_gemma4_tower.py"), str(base / "fxt")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    mp = pytest.MonkeyPatch()
    c = GT(base, base / "output", base / "cache", jr(base / "fxt" / "info.json"))
    c.out.mkdir()
    c.fetch("gt", REPO, REV, mp)
    c.fetch("gth", REPO_HOLED, REV_HOLED, mp)
    yield c
    mp.undo()


@pytest.fixture(scope="module")
def good(gt: GT):
    r, run = gt.do_import("gt", "good")
    assert r.returncode == 0, r.stderr[-3000:]
    st = FX.status(run)
    return gt.out / st["checkpoint"], run


def _fails(r: subprocess.CompletedProcess, run: Path, needle: str) -> dict[str, Any]:
    assert r.returncode == 2, (r.stdout[-500:], r.stderr[-1500:])
    st = FX.status(run)
    assert st["error_type"] == "model_roundtrip_failed" and needle in st["message"], st["message"]
    return st


@pytest.mark.slow
@pytest.mark.skipif(not FX.TRAIN_PY.exists(), reason="train-hf 인터프리터 없음")
class TestGemma4TowerImport:
    def test_fixture_has_towers_mixed_attention_tied_and_memorized(self, gt: GT):
        i = gt.info
        assert i["tie_ok"] is True and i["prefix"] == [258]
        assert set(i["layer_types"]) == {"sliding_attention", "full_attention"}
        assert i["max_seq_len"] > 16 and i["nll_ratio_memorized"] < 0.05
        assert i["v_proj_full_layer"] is False  # attention_k_eq_v — 실제 31B 와 같은 꼴
        assert all(n > 0 for n in i["prefix_counts"].values()), i["prefix_counts"]
        # v1 D-0561 의 함정이 이 구조에서도: 래퍼를 텍스트 클래스로 곧바로 열면 예외 없이 키가 전부 빠짐
        t = i["trap_text_class_on_wrapper"]
        assert t["raised"] is False and t["missing"] > 0 and t["unexpected"] > 0
        print("함정 재현[텍스트 클래스로 래퍼를 열기]:", t)

    def test_import_extracts_text_body_and_drops_towers(self, gt: GT, good):
        ck, _ = good
        meta = jr(ck / "checkpoint.json")
        tb = meta["text_body"]
        assert tb["adapter"] == "gemma4" and meta["arch"] == "gemma4"
        assert (tb["params_total"], tb["params_text"], tb["params_dropped"]) == (
            gt.info["total_params"],
            gt.info["text_params"],
            gt.info["total_params"] - gt.info["text_params"],
        )
        assert tb["renamed"] == [["model.language_model.", "model."]]
        got = stfile.snapshot_tensors(ck / "model")
        src = stfile.snapshot_tensors(gt.base / "fxt" / "remote" / REPO.replace("/", "--") / REV)
        dropped = [n for n in src if adapters.get("gemma4").is_dropped(n)]  # type: ignore[union-attr]
        assert len(dropped) == gt.info["dropped_tensors"] and len(src) == gt.info["saved_tensors"]
        assert all(n.startswith(DROP_PREFIXES) for n in dropped)
        assert {p for n in dropped for p in DROP_PREFIXES if n.startswith(p)} == set(DROP_PREFIXES)
        assert not any(n.startswith("lm_head") for n in (*src, *got))
        assert {
            n.replace("model.language_model.", "model.", 1) for n in src if n not in dropped
        } == set(got)
        print(
            f"떼어 낸 텐서 {len(dropped)}개 · 남긴 텐서 {len(got)}개 · 몸통 매개변수 {tb['params_text']}"
        )

    def test_import_text_config_and_roundtrip(self, good):
        ck, _ = good
        meta = jr(ck / "checkpoint.json")
        rt = meta["roundtrip"]
        assert rt["reload_exact"] is True and rt["max_ref_diff"] <= probes.TOL_REF
        assert rt["nll_ratio"] < probes.NLL_RATIO_MAX and probes.NLL_EXEMPT_KEY not in rt
        print("③-a 최대 차이:", rt["max_ref_diff"], "손실 비율:", rt["nll_ratio"])
        cfg = jr(ck / "model" / "config.json")
        assert cfg["model_type"] == "gemma4_text" and cfg["architectures"] == ["Gemma4ForCausalLM"]
        assert cfg["tie_word_embeddings"] is True and cfg["attention_k_eq_v"] is True
        assert cfg["layer_types"][-1] == "full_attention"
        assert "vision_config" not in cfg and "audio_config" not in cfg
        assert meta["bos"]["prefix_ids"] == [258]

    def test_negative_missing_one_text_key_rejected(self, gt: GT):
        """시각 가중치는 떼되 텍스트 키는 하나도 놓치지 않음 — 텍스트 텐서 하나가 빠진 스냅숏은 쓰기 전에 거부."""
        r, run = gt.do_import("gth", "holed")
        st = _fails(r, run, "빠진 키 1개")
        assert HOLE.replace("model.language_model.", "model.") in st["message"]
        print("음성 대조[텍스트 키 하나 빠짐]:", st["message"][:220])
        assert not (gt.out / "ckpt" / "ck-holed").exists()

    def test_negative_no_rename_zero_overlap_rejected(self, gt: GT):
        r, run = gt.do_import("gt", "norename", arch="gemma4-tower-norename")
        st = _fails(r, run, "빠진 키")
        print("음성 대조[rename 없음 — 키 겹침 0]:", st["message"][:200])
        assert not (gt.out / "ckpt" / "ck-norename").exists()

    def test_negative_towers_not_dropped_rejected(self, gt: GT):
        r, run = gt.do_import("gt", "nodrop", arch="gemma4-tower-nodrop")
        st = _fails(r, run, "남는 키")
        print("음성 대조[타워를 떼지 않음]:", st["message"][:200])
        assert not (gt.out / "ckpt" / "ck-nodrop").exists()

    def test_negative_silent_random_init_caught_by_forward_diff(self, gt: GT):
        r, run = gt.do_import("gt", "randinit", arch="gemma4-tower-randinit")
        st = _fails(r, run, "③-a 참조 대조")
        assert "빠진 키" not in st["message"].split("③-a")[0]
        print("음성 대조[텍스트 몸통이 오류 없이 난수]:", st["message"][:260])
        assert not (gt.out / "ckpt" / "ck-randinit").exists()
