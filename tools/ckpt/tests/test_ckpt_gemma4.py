# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""gemma4_unified 어댑터 시험(D2-0408 ③) — 가짜 작은 gemma4_unified(fx_gemma.py)로 import 사슬(fetch → import)을 돌림. 실제 가중치·HF 캐시 스냅숏 없음, GPU 없음.

- 어댑터 표의 값 ↔ 실제 체크포인트 텐서 이름 꼴(조율자 전달 ㉡ — 읽기 확인한 이름 목록) 단위 시험(가벼움)
- import 성공: 떼어 낸 텐서·몸통 매개변수 수 = torch 셈, 묶인 출력층, 텍스트 설정, BOS 접두, ③-a 비트 같음·④·기준 손실
- 음성 대조: ① 텍스트 몸통이 오류 없이 난수로 올라오는 대역(v1 D-0561) ② rename 없는 어댑터 ③ 가중치 전부 난수
"""

from __future__ import annotations

import json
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

REPO, REV = "pmodel-test/tiny-gemma4", "d" * 40
REPO_RND, REV_RND = "pmodel-test/tiny-gemma4-random", "e" * 40
PRE = "import fx_gemma; fx_gemma.register()"

# 실제 google/gemma-4-12B 체크포인트의 텐서 이름 꼴(조율자가 읽기만 해 전달한 값 — 이 시험은 실제 파일을 읽지 않음)
REAL_TEXT = (
    "model.language_model.layers.0.self_attn.q_proj.weight",
    "model.language_model.layers.47.mlp.down_proj.weight",
    "model.language_model.embed_tokens.weight",
    "model.language_model.norm.weight",
)
REAL_DROPPED = (
    "model.vision_embedder.patch_dense.weight",
    "model.vision_embedder.patch_ln1.weight",
    "model.vision_embedder.patch_ln2.weight",
    "model.vision_embedder.pos_norm.weight",
    "model.vision_embedder.pos_embedding",
    "model.embed_vision.embedding_projection.weight",
    "model.embed_audio.embedding_projection.weight",
)


def test_adapter_gemma4_unified_matches_real_tensor_name_layout():
    ad = adapters.get("gemma4_unified")
    assert ad is not None and "gemma4_unified" in adapters.names()
    assert ad.model_types == ("gemma4_unified",) and ad.text_config_key == "text_config"
    assert (ad.text_class, ad.reference_class) == (
        "Gemma4UnifiedForCausalLM",
        "Gemma4UnifiedForConditionalGeneration",
    )
    for n in REAL_TEXT:
        assert not ad.is_dropped(n) and ad.renamed(n) == n.replace(
            "model.language_model.", "model."
        )
    for n in REAL_DROPPED:
        assert ad.is_dropped(n), n
    # 텍스트 이름에 걸리지 않음(접두 경계) — 한 쪽이 다른 쪽을 삼키지 않음
    assert not any(ad.is_dropped(n) for n in REAL_TEXT)
    part = stfile.partition({n: object() for n in (*REAL_TEXT, *REAL_DROPPED)}, ad)  # type: ignore[arg-type]
    assert sorted(part.dropped) == sorted(REAL_DROPPED)
    assert sorted(part.kept) == sorted(
        n.replace("model.language_model.", "model.") for n in REAL_TEXT
    )
    # 계열 이름이 아니라 등록 이름·구조 표지로 고름
    assert adapters.get("qwen3_5").model_types != ad.model_types


def jr(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


@dataclass
class G4:
    base: Path
    out: Path
    cache: Path
    info: dict[str, Any]
    receipts: dict[str, Path] = field(default_factory=dict)
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)

    def fetch(self, key: str, repo: str, rev: str, mp: pytest.MonkeyPatch) -> None:
        # 기준점 용도(문서 구분 기호는 eos 로 대신 — D2-0407)로, 실제 등록부의 gemma-4-12b 항목과 같은 선언 꼴
        entry = GX.model_entry(
            repo,
            rev,
            name=key,
            arch="gemma4_unified",
            family="gemma",
            tokenizer=None,
            use="baseline",
        )
        hub = GX.FakeHub(self.base / "fxg" / "remote", self.cache)
        rc, st = GX.run_fetch_inproc(
            mp, hub, entry, self.out, self.base / "runs" / f"fetch-{key}", name=f"rcpt-{key}"
        )
        assert rc == 0, st
        self.receipts[key], self.entries[key] = self.out / st["receipt"], entry

    def do_import(self, key: str, tag: str, *, arch: str | None = None, **over: Any):
        model = {**self.entries[key], **({"arch": arch} if arch else {}), **over}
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

    def do_gate(self, key: str, tag: str, ck: Path, **over: Any):
        """import 산출 ck 를 받는 gate(시험용 장비 값 — config 값이 아님)."""
        params = {
            "model": {**self.entries[key], **over},
            "approved_receipt": GX.art_ref(self.out, self.receipts[key], f"rcpt-{key}"),
            "imported_checkpoint": GX.art_ref(self.out, ck, f"ck-{tag}"),
            "gpus": 2,
            "gpu_memory_gb": 80,
            "headroom_share": 0.10,
            "optimizer_memory_saving": "none",
            "allowed_licenses": ["Apache-2.0"],
        }
        run = self.base / "runs" / f"gate-{tag}"
        r = GX.run_ckpt(
            "gate", params, self.out, run, self.cache, outputs={"gate": f"gate-{tag}"}, pre=PRE
        )
        return r, run


@pytest.fixture(scope="module")
def g4(tmp_path_factory: pytest.TempPathFactory):
    if not FX.TRAIN_PY.exists():
        pytest.skip("train-hf 인터프리터 없음")
    base = tmp_path_factory.mktemp("ckpt_gemma4")
    import os

    env = {**os.environ, "PYTHONPATH": str(FX.ROOT / "tools" / "ckpt" / "src")}
    r = subprocess.run(
        [str(FX.TRAIN_PY), str(HERE / "fx_gemma.py"), str(base / "fxg")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    mp = pytest.MonkeyPatch()
    c = G4(base, base / "output", base / "cache", jr(base / "fxg" / "info.json"))
    c.out.mkdir()
    c.fetch("g4", REPO, REV, mp)
    c.fetch("g4rnd", REPO_RND, REV_RND, mp)
    yield c
    mp.undo()


@pytest.fixture(scope="module")
def good(g4: G4):
    r, run = g4.do_import("g4", "good")
    assert r.returncode == 0, r.stderr[-3000:]
    st = FX.status(run)
    return g4.out / st["checkpoint"], g4.out / st["tokenizer"], run


def _fails(r: subprocess.CompletedProcess, run: Path, needle: str) -> dict[str, Any]:
    assert r.returncode == 2, (r.stdout[-500:], r.stderr[-1500:])
    st = FX.status(run)
    assert st["error_type"] == "model_roundtrip_failed" and needle in st["message"], st["message"]
    return st


@pytest.mark.slow
@pytest.mark.skipif(not FX.TRAIN_PY.exists(), reason="train-hf 인터프리터 없음")
class TestGemma4Import:
    def test_fixture_is_mixed_attention_tied_and_memorized(self, g4: G4):
        i = g4.info
        assert i["tie_ok"] is True and i["prefix"] == [258]
        assert set(i["layer_types"]) == {"sliding_attention", "full_attention"}
        assert i["max_seq_len"] > 16, "확인 문장이 sliding 창(16)보다 길어야 sliding 이 실제로 갈림"
        assert i["nll_ratio_memorized"] < 0.05
        # v1 D-0561 의 함정이 이 transformers 판에서도 그대로: 래퍼를 텍스트 클래스로 곧바로 열면 예외 없이 키가 전부 빠짐
        t = i["trap_text_class_on_wrapper"]
        assert t["raised"] is False and t["missing"] > 0 and t["unexpected"] > 0
        print("함정 재현[텍스트 클래스로 래퍼를 열기]:", t)

    def test_import_extracts_text_body_exactly(self, g4: G4, good):
        ck, _, _ = good
        meta = jr(ck / "checkpoint.json")
        tb = meta["text_body"]
        assert tb["adapter"] == "gemma4_unified" and meta["arch"] == "gemma4_unified"
        assert (tb["params_total"], tb["params_text"], tb["params_dropped"]) == (
            g4.info["total_params"],
            g4.info["text_params"],
            g4.info["total_params"] - g4.info["text_params"],
        )
        assert tb["renamed"] == [["model.language_model.", "model."]]
        got = stfile.snapshot_tensors(ck / "model")
        src = stfile.snapshot_tensors(g4.base / "fxg" / "remote" / "pmodel-test--tiny-gemma4" / REV)
        dropped = [n for n in src if adapters.get("gemma4_unified").is_dropped(n)]  # type: ignore[union-attr]
        assert len(dropped) == g4.info["dropped_tensors"] and len(src) == g4.info["saved_tensors"]
        assert dropped and all(
            n.startswith(("model.vision_embedder.", "model.embed_vision.", "model.embed_audio."))
            for n in dropped
        )
        assert not any(n.startswith("lm_head") for n in src), (
            "묶인 출력층은 체크포인트에 없음(실제와 같은 꼴)"
        )
        assert not any(n.startswith("lm_head") for n in got)
        assert {
            n.replace("model.language_model.", "model.", 1) for n in src if n not in dropped
        } == set(got)
        assert len(got) + len(dropped) == len(src)
        print(
            f"떼어 낸 텐서 {len(dropped)}개 · 남긴 텐서 {len(got)}개 · 몸통 매개변수 {tb['params_text']}(전체 {tb['params_total']})"
        )

    def test_import_text_config_roundtrip_and_bos(self, good):
        ck, tok, _ = good
        meta = jr(ck / "checkpoint.json")
        rt = meta["roundtrip"]
        assert rt["reload_exact"] is True and rt["max_ref_diff"] <= probes.TOL_REF
        assert rt["nll_ratio"] < probes.NLL_RATIO_MAX
        assert (
            probes.NLL_EXEMPT_KEY not in rt
        )  # 범위 안이면 사유 칸 없음(D2-0675 — 판 2 바이트 그대로)
        print("③-a 최대 차이:", rt["max_ref_diff"], "손실 비율:", rt["nll_ratio"])
        cfg = jr(ck / "model" / "config.json")
        assert cfg["model_type"] == "gemma4_unified_text" and cfg["architectures"] == [
            "Gemma4UnifiedForCausalLM"
        ]
        assert cfg["final_logit_softcapping"] == 30.0 and cfg["tie_word_embeddings"] is True
        assert (
            cfg["layer_types"].count("full_attention") == 1
            and cfg["layer_types"][-1] == "full_attention"
        )
        # BOS: 빈 문자열의 특수 토큰 포함 인코딩이 접두로 한 번만 붙고, 토크나이저 설정과 어긋나지 않음
        assert meta["bos"] == {"prefix_ids": [258], "add_bos_token": True, "conflict": False}
        assert (ck / "tokenizer" / "tokenizer.json").is_file() and tok.is_dir()

    def test_import_is_deterministic(self, g4: G4, good):
        ck, _, _ = good
        r, run = g4.do_import("g4", "good")  # 같은 루트·같은 입력 → 재사용(같은 content_id)
        assert r.returncode == 0 and FX.status(run)["cached"] == {
            "tokenizer": True,
            "checkpoint": True,
        }
        assert (g4.out / FX.status(run)["checkpoint"]).samefile(ck)

    def test_negative_silent_random_init_text_body_caught_by_forward_diff(self, g4: G4):
        """v1 D-0561 — 텍스트 몸통이 적재 보고(빠진·남는 키 0)도 오류도 없이 난수로 올라오면 ③-a 참조 대조(래퍼의 순전파와 비교)가 잡는다."""
        r, run = g4.do_import("g4", "randinit", arch="gemma4-randinit")
        st = _fails(r, run, "③-a 참조 대조")
        assert "빠진 키" not in st["message"].split("③-a")[0], (
            "적재 보고로는 못 잡는 대역이어야 함(음성 대조의 전제)"
        )
        print("음성 대조[텍스트 몸통이 오류 없이 난수]:", st["message"][:260])
        assert not (g4.out / "ckpt" / "ck-randinit").exists()

    def test_negative_no_rename_caught_by_expected_keys(self, g4: G4):
        r, run = g4.do_import("g4", "norename", arch="gemma4-norename")
        st = _fails(r, run, "빠진 키")
        print("음성 대조[rename 없음]:", st["message"][:200])
        assert not (g4.out / "ckpt" / "ck-norename").exists()

    def test_negative_random_weights_caught_by_loss_ratio(self, g4: G4):
        r, run = g4.do_import("g4rnd", "rnd")
        st = _fails(r, run, "기준 손실 범위")
        print("음성 대조[가중치 전부 난수 — 키는 다 맞음]:", st["message"][:200])
        assert not (g4.out / "ckpt" / "ck-rnd").exists()

    # ── 봉인 예외 D2-0675: 지시 모델·③-a 원본 대조 통과면 기준 손실 범위는 기록만 ──
    # g4rnd = 가중치 전부 난수(키는 맞음) — 원본(래퍼)도 같은 난수라 ③-a 는 비트 같게 통과하고 손실 비율만 ≈ 1.0.
    # 지시 모델이 채팅 형식 밖 글에 높은 손실을 내는 경우(Gemma-4-12B-it 1.510)를 흉내 내는 대역.
    def test_d2_0675_instruct_ref_matched_high_loss_passes_and_records(self, g4: G4):
        over = {
            "kind": "instruct",
            "use": "candidate",
            "tokenizer": GX.model_entry("r", "v")["tokenizer"],
        }
        r, run = g4.do_import("g4rnd", "rnd-it", **over)
        assert r.returncode == 0, (
            r.stdout[-500:],
            r.stderr[-2000:],
        )  # import 안의 postcheck 도 통과
        st = FX.status(run)
        ck = g4.out / st["checkpoint"]
        rt = jr(ck / "checkpoint.json")["roundtrip"]
        assert rt["max_ref_diff"] is not None and rt["max_ref_diff"] <= probes.TOL_REF
        assert rt["nll_ratio"] >= probes.NLL_RATIO_MAX
        assert rt[probes.NLL_EXEMPT_KEY] == probes.NLL_EXEMPT_REASON
        assert jr(ck / "measures.json")["ckpt.nll_ratio"] == rt["nll_ratio"]  # 기록은 그대로
        print(
            "봉인 예외[지시 모델·③-a 통과·손실 비율",
            rt["nll_ratio"],
            "]:",
            rt[probes.NLL_EXEMPT_KEY],
        )
        # gate 의 왕복 칸도 같은 규칙(postcheck ckpt.gate_recompute 포함 — gate 안에서 돎)
        r, grun = g4.do_gate("g4rnd", "rnd-it", ck, **over)
        assert r.returncode == 0, (r.stdout[-500:], r.stderr[-2000:])
        g = jr(g4.out / FX.status(grun)["gate"] / "gate.json")
        cell = next(c for c in g["cells"] if c["cell"] == "roundtrip")
        assert (
            cell["ok"] is True and cell["values"][probes.NLL_EXEMPT_KEY] == probes.NLL_EXEMPT_REASON
        )
        # 같은 체크포인트라도 gate 의 등록부 kind 가 기반이면 왕복 칸 실패(사유 칸만으로 통과하지 않음)
        r, grun = g4.do_gate("g4rnd", "rnd-it-as-base", ck, **{**over, "kind": "base"})
        st = FX.status(grun)
        # 왕복 칸이 거짓이 되고, 재판정(ckpt.gate_recompute)이 「사유 칸이 있는데 kind 가 조건 밖」을 잡아 산출 없이 멈춤
        assert r.returncode != 0 and st["error_type"] == "postcheck_failed", st
        assert "nll_ratio_not_gated" in st["message"] and "'base'" in st["message"], st["message"]
        assert not (g4.out / "ckpt" / "gate-rnd-it-as-base").exists()

    def test_d2_0675_instruct_ref_mismatch_still_fails(self, g4: G4):
        """③-a 원본 대조가 실패한 지시 모델은 예외 없음 — 조용한 난수 몸통 대역(v1 D-0561)이 kind instruct 여도 실패."""
        r, run = g4.do_import("g4", "randinit-it", arch="gemma4-randinit", kind="instruct")
        st = _fails(r, run, "③-a 참조 대조")
        assert "기준 손실 범위" in st["message"], st["message"]  # 손실 관문도 판정에 그대로 쓰임
        assert not (g4.out / "ckpt" / "ck-randinit-it").exists()

    def test_d2_0675_base_high_loss_has_no_reason_key(self, g4: G4):
        """기반 모델 높은 손실은 실패 그대로(위 음성 대조) — 범위 안 산출(good)에는 사유 칸이 없음(판 2 바이트 그대로)."""
        r, run = g4.do_import("g4rnd", "rnd-base2", kind="base")
        _fails(r, run, "기준 손실 범위")
