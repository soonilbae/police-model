# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""ckpt 반입 관문 사슬 시험(fetch → import → gate) — 구현자 몫의 최소 시험, 계약 수용 시험 CK-10~19(docs/tools/ckpt.md §13.6)의 실행 부분.

로컬 가짜 허브(실제 네트워크 접근 없음)로 fetch 를 같은 프로세스에서, import 는 train-hf 인터프리터 하위 프로세스(소켓 연결 막음)로, gate 는 같은 프로세스에서 돌린다.
fixture 가중치는 난수가 아니라 확인 문장을 외우게 학습한 작은 모델(정상 적재면 기준 손실 비율이 낮음) — 난수 적재를 흉내 낸 대역으로 음성 대조.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as FX  # noqa: E402
import gate_fx as GX  # noqa: E402
from pmodel_ckpt import checks, cli, hubfetch, probes  # noqa: E402

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not FX.TRAIN_PY.exists(), reason="train-hf 인터프리터 없음"),
]
ALLOWED = ["Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause"]


@dataclass
class Chain:
    base: Path
    out: Path
    cache: Path
    fxm: Path
    mp: pytest.MonkeyPatch
    receipts: dict[str, Path] = field(default_factory=dict)
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)
    cks: dict[str, Path] = field(default_factory=dict)
    toks: dict[str, Path] = field(default_factory=dict)
    seq: int = 0

    def hub(self, **kw: Any) -> GX.FakeHub:
        return GX.FakeHub(self.fxm / "remote", self.cache, **kw)

    def fetch(self, key: str, repo: str, rev: str, **over: Any) -> tuple[int, dict[str, Any]]:
        arch = over.pop("arch", "tinyvl" if "vl" in repo else "qwen3")
        entry = GX.model_entry(repo, rev, name=key, arch=arch, **over)
        rc, st = GX.run_fetch_inproc(
            self.mp,
            self.hub(),
            entry,
            self.out,
            self.base / "runs" / f"fetch-{key}",
            name=f"rcpt-{key}",
        )
        if rc == 0:
            self.receipts[key], self.entries[key] = self.out / st["receipt"], entry
        return rc, st

    def params(self, key: str, **over: Any) -> dict[str, Any]:
        e = {**self.entries[key], **over}
        return {
            "model": e,
            "approved_receipt": GX.art_ref(self.out, self.receipts[key], f"rcpt-{key}"),
        }

    def do_import(
        self,
        key: str,
        tag: str,
        *,
        vl: bool,
        extra: list[str] | None = None,
        model: dict[str, Any] | None = None,
    ):
        params = self.params(key, **(model or {}))
        run = self.base / "runs" / f"import-{tag}"
        r = GX.run_ckpt(
            "import",
            params,
            self.out,
            run,
            self.cache,
            outputs={"tokenizer": f"tok-{tag}", "checkpoint": f"ck-{tag}"},
            vl=vl,
            extra=extra,
        )
        return r, run

    def gate(self, key: str, tag: str, **kw: Any) -> tuple[int, dict[str, Any], Path | None]:
        p = {
            "gpus": 2, "gpu_memory_gb": 80, "headroom_share": 0.10, "optimizer_memory_saving": "none", "allowed_licenses": ALLOWED,
        }  # fmt: skip
        model_over = kw.pop("model", {})
        p.update(kw)
        params = {
            **self.params(key, **model_over),
            "imported_checkpoint": GX.art_ref(self.out, self.cks[key], f"ck-{key}"),
            **p,
        }
        self.seq += 1
        run = self.base / "runs" / f"gate-{tag}-{self.seq}"
        run.mkdir(parents=True, exist_ok=True)
        pfile = run.parent / f"{run.name}.params.json"
        pfile.write_text(
            json.dumps(
                {
                    "bundle_version": 1,
                    "params": params,
                    "origin": {},
                    "recipe": None,
                    "outputs": {"gate": f"gate-{tag}"},
                }
            ),
            encoding="utf-8",
        )
        rc = cli.main(
            ["gate", "--params", str(pfile), "--out", str(self.out), "--run-dir", str(run)]
        )
        st = FX.status(run) if (run / "status.json").exists() else {}
        return rc, st, (self.out / st["gate"] if st.get("gate") else None)


@pytest.fixture(scope="module")
def chain(fxm: Path, tmp_path_factory: pytest.TempPathFactory):
    base = tmp_path_factory.mktemp("ckpt_chain")
    mp = pytest.MonkeyPatch()
    c = Chain(base, base / "output", base / "cache", fxm, mp)
    c.out.mkdir()
    for key, repo, rev in (("qwen", GX.REPO_QWEN, GX.REV_QWEN), ("vl", GX.REPO_VL, GX.REV_VL)):
        rc, st = c.fetch(key, repo, rev)
        assert rc == 0, st
        r, run = c.do_import(key, key, vl=(key == "vl"))
        assert r.returncode == 0, r.stderr[-3000:]
        st2 = FX.status(run)
        c.cks[key], c.toks[key] = c.out / st2["checkpoint"], c.out / st2["tokenizer"]
    yield c
    mp.undo()


def jr(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


# ═══════════════════════════ fetch (CK-15) ═══════════════════════════
def test_fetch_receipt_contents_and_independent_postcheck(chain: Chain):
    d = chain.receipts["qwen"]
    rc = jr(d / "receipt.json")
    assert [f["path"] for f in rc["files"]] == [
        "LICENSE",
        "README.md",
        "config.json",
        "generation_config.json",
        "model.safetensors",
        "tokenizer.json",
        "tokenizer_config.json",
    ]
    snap = hubfetch.snapshot_dir(GX.REPO_QWEN, GX.REV_QWEN)
    for f in rc["files"]:  # 영수증 sha256 = 캐시 파일을 처음부터 다시 센 값
        assert (
            hubfetch.sha256_file(snap / f["path"]) == f["sha256"]
            and (snap / f["path"]).stat().st_size == f["size"]
        )
    assert (
        rc["files"][4]["lfs_sha256"] == rc["files"][4]["sha256"]
        and rc["files"][0]["lfs_sha256"] is None
    )
    assert rc["card"] == {
        "license": "apache-2.0",
        "license_name": None,
        "base_model": "pmodel-test/some-base",
    }
    assert rc["config"] == {
        "model_type": "qwen3",
        "architectures": ["Qwen3ForCausalLM"],
        "custom_code": False,
        "text_config_present": False,
    }
    assert (
        rc["dtype_bytes_total"] == (snap / "model.safetensors").stat().st_size
        and rc["license_files"][0]["path"] == "LICENSE"
    )
    assert (
        (d / "card" / "README.md").is_file()
        and (d / "card" / "config.json").is_file()
        and (d / "card" / "LICENSE").is_file()
    )
    assert not list(d.rglob("*.safetensors")), "가중치는 산출물에 복사하지 않음(HF 캐시에만)"
    m = jr(d / "manifest.json")
    assert (
        m["type"] == "model_receipt"
        and m["rights"]["evaluate"] == m["rights"]["store"] == "allow"
        and m["rights"]["train"] == "deny"
    )
    assert checks.postcheck(d) == []
    meas = jr(d / "measures.json")
    assert (
        meas["ckpt.fetch_files"] == 7
        and meas["ckpt.fetch_downloaded_bytes"] == meas["ckpt.fetch_bytes"] > 0
    )


def test_fetch_same_revision_reused_without_download(chain: Chain):
    hub = chain.hub()
    entry = chain.entries["qwen"]
    rc, st = GX.run_fetch_inproc(
        chain.mp, hub, entry, chain.out, chain.base / "runs" / "fetch-again", name="rcpt-qwen"
    )
    assert rc == 0 and st["cached"] == {"receipt": True} and hub.downloads == []


def test_fetch_refuses_pickle_and_code_but_keeps_safetensors(chain: Chain, tmp_path: Path):
    cache2 = tmp_path / "cache"
    hub = GX.FakeHub(
        chain.fxm / "remote",
        cache2,
        extra={
            "pytorch_model.bin": b"pickle!",
            "modeling_tiny.py": b"print(1)\n",
            "extra.pt": b"x",
        },
    )
    entry = GX.model_entry(GX.REPO_QWEN, GX.REV_QWEN, name="q")
    rc, st = GX.run_fetch_inproc(
        chain.mp, hub, entry, tmp_path / "out", tmp_path / "runs" / "f", name="rcpt-q"
    )
    assert rc == 0, st
    got = sorted(
        p.name
        for p in (cache2 / "models--pmodel-test--tiny-qwen" / "snapshots" / GX.REV_QWEN).iterdir()
    )
    assert (
        "pytorch_model.bin" not in got
        and "modeling_tiny.py" not in got
        and "extra.pt" not in got
        and "model.safetensors" in got
    )
    assert not set(hub.downloads) & {"pytorch_model.bin", "modeling_tiny.py", "extra.pt"}


def test_fetch_pickle_only_repo_is_weights_format_unsupported(chain: Chain, tmp_path: Path):
    hub = GX.FakeHub(
        chain.fxm / "remote",
        tmp_path / "cache",
        extra={"pytorch_model.bin": b"pickle!"},
        hide=("model.safetensors",),
    )
    entry = GX.model_entry(GX.REPO_QWEN, GX.REV_QWEN, name="q")
    rc, st = GX.run_fetch_inproc(
        chain.mp, hub, entry, tmp_path / "out", tmp_path / "runs" / "f", name="rcpt-q"
    )
    assert (
        rc == 2 and st["error_type"] == "weights_format_unsupported" and "pickle" in st["message"]
    )
    assert hub.downloads == [] and not list((tmp_path / "out").glob("ckpt/*/*/manifest.json"))


def test_fetch_corrupt_download_and_unpinned_revision_and_disk(
    chain: Chain, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    hub = GX.FakeHub(chain.fxm / "remote", tmp_path / "cache", corrupt=("model.safetensors",))
    rc, st = GX.run_fetch_inproc(
        chain.mp,
        hub,
        GX.model_entry(GX.REPO_QWEN, GX.REV_QWEN, name="q"),
        tmp_path / "out",
        tmp_path / "runs" / "c",
        name="rcpt-q",
    )
    assert rc == 1 and st["error_type"] == "download_corrupt"
    hub2 = GX.FakeHub(chain.fxm / "remote", tmp_path / "cache2")
    for rev in ("main", None):
        rc, st = GX.run_fetch_inproc(
            chain.mp,
            hub2,
            GX.model_entry(GX.REPO_QWEN, rev, name="q"),
            tmp_path / "out2",
            tmp_path / "runs" / f"u{rev}",
            name="rcpt-q",
        )
        assert (
            rc == 2
            and st["error_type"] == "param_invalid"
            and "40자리" in st["message"]
            and hub2.downloads == []
        )
    monkeypatch.setattr(hubfetch, "free_bytes", lambda _p: 10)
    rc, st = GX.run_fetch_inproc(
        chain.mp,
        hub2,
        GX.model_entry(GX.REPO_QWEN, GX.REV_QWEN, name="q"),
        tmp_path / "out3",
        tmp_path / "runs" / "d",
        name="rcpt-q",
    )
    assert rc == 2 and st["error_type"] == "insufficient_disk" and hub2.downloads == [], (
        "디스크가 모자라면 받은 것 없이 멈춤"
    )


def test_fetch_resumes_after_interruption(chain: Chain, tmp_path: Path):
    """일부러 끊었다가 재개 — 이미 받은 파일은 다시 받지 않고 sha256 만 다시 셈(v1 16.6 GPU-h 사고의 교훈)."""
    cache2, out = tmp_path / "cache", tmp_path / "out"
    entry = GX.model_entry(GX.REPO_QWEN, GX.REV_QWEN, name="q")
    broken = GX.FakeHub(chain.fxm / "remote", cache2, fail_after=2)
    rc, st = GX.run_fetch_inproc(
        chain.mp, broken, entry, out, tmp_path / "runs" / "a", name="rcpt-q"
    )
    assert rc == 1 and st["error_type"] == "network_unavailable" and len(broken.downloads) == 2
    assert not list(out.glob("ckpt/*/*/manifest.json")), "끊긴 실행은 manifest 를 쓰지 않음"
    ok = GX.FakeHub(chain.fxm / "remote", cache2)
    rc, st = GX.run_fetch_inproc(chain.mp, ok, entry, out, tmp_path / "runs" / "b", name="rcpt-q")
    assert rc == 0 and len(ok.downloads) == 5 and not set(ok.downloads) & set(broken.downloads)
    assert jr(out / st["receipt"] / "receipt.json") == jr(
        chain.receipts["qwen"] / "receipt.json"
    ), "재개해도 같은 영수증"


def _remote_variant(chain: Chain, tmp_path: Path, rev: str, edit: Any) -> Path:
    """tiny-qwen 의 로컬 가짜 원격을 복사해 한 파일을 고친 새 revision 을 둔다."""
    remote = tmp_path / "remote"
    src = chain.fxm / "remote" / "pmodel-test--tiny-qwen" / GX.REV_QWEN
    dst = remote / "pmodel-test--tiny-qwen" / rev
    shutil.copytree(src, dst)
    edit(dst)
    return remote


def test_fetch_custom_code_marked_and_import_refuses(chain: Chain, tmp_path: Path):
    def add_auto_map(d: Path) -> None:
        cfg = jr(d / "config.json")
        cfg["auto_map"] = {"AutoModelForCausalLM": "modeling_tiny.TinyForCausalLM"}
        (d / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    rev = "d" * 40
    remote = _remote_variant(chain, tmp_path, rev, add_auto_map)
    hub = GX.FakeHub(remote, chain.cache)
    entry = GX.model_entry(GX.REPO_QWEN, rev, name="custom")
    rc, st = GX.run_fetch_inproc(
        chain.mp, hub, entry, chain.out, chain.base / "runs" / "fetch-custom", name="rcpt-custom"
    )
    assert (
        rc == 0 and jr(chain.out / st["receipt"] / "receipt.json")["config"]["custom_code"] is True
    )
    chain.receipts["custom"], chain.entries["custom"] = chain.out / st["receipt"], entry
    r, run = chain.do_import("custom", "custom", vl=False, extra=["--precheck-only"])
    assert r.returncode == 2 and jr(run / "precheck.json")["error_type"] == "arch_not_supported", (
        r.stderr[-1500:]
    )
    assert "저장소 안 코드" in r.stderr


# ═══════════════════════════ import (CK-10·11·12) ═══════════════════════════
def test_import_text_only_qwen_checkpoint(chain: Chain, fxm: Path):
    ck, tok = chain.cks["qwen"], chain.toks["qwen"]
    meta = jr(ck / "checkpoint.json")
    info = jr(fxm / "info.json")
    assert (
        meta["init"] == {"mode": "pretrained", "repo": GX.REPO_QWEN, "revision": GX.REV_QWEN}
        and meta["arch"] == "qwen3"
    )
    assert (
        meta["params"]
        == info["qwen_params"]
        == meta["text_body"]["params_text"]
        == meta["text_body"]["params_total"]
        and meta["text_body"]["params_dropped"] == 0
    )
    assert (
        meta["declaration"]["license"] == "Apache-2.0"
        and meta["declaration"]["thinking"]["default"] == "none"
    )
    assert meta["source"]["receipt"] == jr(chain.receipts["qwen"] / "manifest.json")["content_id"]
    rt = meta["roundtrip"]
    assert (
        rt["reload_exact"] is True
        and rt["max_ref_diff"] <= probes.TOL_REF
        and rt["nll_ratio"] < probes.NLL_RATIO_MAX
        and rt["probes"] == probes.PROBES_VERSION
    )
    assert meta["bos"] == {"prefix_ids": [], "add_bos_token": False, "conflict": False}
    m = jr(ck / "manifest.json")
    assert (
        m["tokenizer_line"] == jr(tok / "manifest.json")["tokenizer_line"] == meta["tokenizer_line"]
    )
    assert {p["role"] for p in m["parents"]} == {"tokenizer", "receipt"} and [
        p["role"] for p in jr(tok / "manifest.json")["parents"]
    ] == ["receipt"]
    assert (
        m["rights"]["evaluate"] == "allow" and m["rights"]["train"] == "deny"
    )  # 등록부 actions 가 없으면 evaluate·store 만 allow
    meas = jr(ck / "measures.json")
    assert (
        meas["ckpt.load_missing_keys"] == 0
        and meas["ckpt.load_unexpected_keys"] == 0
        and meas["ckpt.reload_exact"] is True
    )
    assert (tok / "tokenizer" / "LICENSE").is_file() and jr(tok / "tokenizer-audit.json")[
        "doc_sep_from"
    ] == "param"  # 학습 후보는 등록부가 적은 문서 구분 토큰(K7 — eos 로 대신하지 않음)


def test_k7_baseline_instruct_may_fall_back_to_eos_but_candidate_may_not(chain: Chain):
    """K7: 문서 구분 토큰은 학습 후보·kind=base 에서 필수(위 시험 + declared_for_use). 공식 지시 모델 기준점만 eos 로 대신하고 audit 에 출처를 적는다.
    음성 대조 — 같은 항목을 후보 용도로 바꾸면 eos 로 조용히 대신하지 않고 선언 누락으로 거부."""
    over = {"kind": "instruct", "tokenizer": None, "chat_template": "none"}
    r, run = chain.do_import("qwen", "eosfb", vl=False, model={**over, "use": "baseline"})
    assert r.returncode == 0, r.stderr[-1500:]
    tok = chain.out / FX.status(run)["tokenizer"]
    audit = jr(tok / "tokenizer-audit.json")
    assert audit["doc_sep_from"] == "eos_token" and audit["doc_sep_id"] == audit["eos_id"]
    r, pj = _precheck(chain, "qwen", "eosfb-cand", model={**over, "use": "candidate"})
    assert r.returncode == 2 and pj["error_type"] == "model_declaration_missing"
    assert "tokenizer.doc_sep_token" in r.stderr
    print("음성 대조[후보 용도에 문서 구분 토큰 없음]:", r.stderr[-300:])


def test_d2_0407_baseline_kind_base_needs_neither_doc_sep_nor_family(chain: Chain):
    """D2-0407 — 기준점은 kind = base 여도 문서 구분 토큰·family 를 요구하지 않는다(eos 로 대신, audit 에 출처, checkpoint.json model_family = null).
    음성 대조 — 같은 항목을 학습 후보 용도로 바꾸면 둘 다 선언 누락으로 거부."""
    over = {"kind": "base", "tokenizer": None, "family": None, "chat_template": "none"}
    r, run = chain.do_import("qwen", "basebase", vl=False, model={**over, "use": "baseline"})
    assert r.returncode == 0, r.stderr[-1500:]
    st = FX.status(run)
    audit = jr(chain.out / st["tokenizer"] / "tokenizer-audit.json")
    assert audit["doc_sep_from"] == "eos_token" and audit["doc_sep_id"] == audit["eos_id"]
    assert jr(chain.out / st["checkpoint"] / "checkpoint.json")["model_family"] is None
    r, pj = _precheck(chain, "qwen", "basebase-cand", model={**over, "use": "candidate"})
    assert r.returncode == 2 and pj["error_type"] == "model_declaration_missing"
    assert "tokenizer.doc_sep_token" in r.stderr and "family" in r.stderr
    print("음성 대조[후보 용도 — 문서 구분 토큰·family 없음]:", r.stderr[-300:])


def test_import_vl_extracts_text_body_exactly(chain: Chain, fxm: Path):
    """CK-11: 가짜 이미지-텍스트 — 남김 ⊎ 떼어 냄 정확, 적재 보고 0·0, ③-a ≤ TOL, ④ 비트 같음, 손실 비율 < 0.8, 매개변수 셈 = torch 셈."""
    from pmodel_ckpt import stfile

    ck = chain.cks["vl"]
    meta, info = jr(ck / "checkpoint.json"), jr(fxm / "info.json")
    tb = meta["text_body"]
    assert (tb["params_total"], tb["params_text"], tb["params_dropped"]) == (
        info["vl_total_params"],
        info["vl_text_params"],
        info["vl_total_params"] - info["vl_text_params"],
    )
    assert (
        tb["adapter"] == "tinyvl"
        and tb["dropped_patterns"] == [r"model\.visual\."]
        and tb["renamed"] == [["model.language_model.", "model."]]
    )
    got = stfile.snapshot_tensors(ck / "model")
    assert got and not any(n.startswith(("model.visual.", "model.language_model.")) for n in got), (
        sorted(got)[:5]
    )
    src = stfile.snapshot_tensors(fxm / "remote" / "pmodel-test--tiny-vl" / GX.REV_VL)
    assert {
        n.replace("model.language_model.", "model.", 1)
        for n in src
        if not n.startswith("model.visual.")
    } == set(got)

    def raw(t: Any) -> bytes:
        with open(t.file, "rb") as f:
            f.seek(t.start)
            return f.read(t.nbytes)

    for n, t in got.items():  # 바이트가 변환 없이 그대로
        s = src[n.replace("model.", "model.language_model.", 1) if n.startswith("model.") else n]
        assert t.dtype == s.dtype and t.shape == s.shape and raw(t) == raw(s), n
    rt = meta["roundtrip"]
    assert (
        rt["reload_exact"] is True
        and rt["max_ref_diff"] <= probes.TOL_REF
        and rt["nll_ratio"] < probes.NLL_RATIO_MAX
    )
    print("③-a 최대 차이:", rt["max_ref_diff"], "손실 비율:", rt["nll_ratio"])
    cfg = jr(ck / "model" / "config.json")
    assert (
        cfg["model_type"] == "qwen3"
        and cfg["architectures"] == ["TinyVLTextOnly"]
        and cfg["tie_word_embeddings"] is False
    )  # architectures = 어댑터의 text_class


def test_import_is_deterministic_across_roots(chain: Chain, tmp_path: Path):
    """결정적 도구 — 같은 영수증 내용·같은 캐시 → 다른 출력 루트에서 두 산출물 content_id 가 같다."""
    out2 = tmp_path / "output"
    out2.mkdir()
    hub = chain.hub()
    rc, st = GX.run_fetch_inproc(
        chain.mp, hub, chain.entries["qwen"], out2, tmp_path / "runs" / "f", name="rcpt-qwen"
    )
    assert (
        rc == 0
        and jr(out2 / st["receipt"] / "manifest.json")["content_id"]
        == jr(chain.receipts["qwen"] / "manifest.json")["content_id"]
    )
    params = {
        "model": chain.entries["qwen"],
        "approved_receipt": GX.art_ref(out2, out2 / st["receipt"], "rcpt-qwen"),
    }
    r = GX.run_ckpt(
        "import",
        params,
        out2,
        tmp_path / "runs" / "i",
        chain.cache,
        outputs={"tokenizer": "tok-qwen", "checkpoint": "ck-qwen"},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    st2 = FX.status(tmp_path / "runs" / "i")
    for role, dst in (("checkpoint", chain.cks["qwen"]), ("tokenizer", chain.toks["qwen"])):
        assert (
            jr(out2 / st2[role] / "manifest.json")["content_id"]
            == jr(dst / "manifest.json")["content_id"]
        ), role


def test_import_same_root_second_run_reuses(chain: Chain):
    r, run = chain.do_import("qwen", "qwen", vl=False)
    assert r.returncode == 0 and FX.status(run)["cached"] == {"tokenizer": True, "checkpoint": True}


def _fails_with(
    r: subprocess.CompletedProcess, run: Path, error: str, needle: str
) -> dict[str, Any]:
    assert r.returncode == 2, (r.stdout[-500:], r.stderr[-1500:])
    st = FX.status(run)
    assert st["error_type"] == error and needle in st["message"], st["message"]
    return st


def test_ck11_negative_no_rename_adapter_is_caught_by_missing_keys(chain: Chain):
    """rename 을 뺀 어댑터 대역 → 적재 보고의 빠진 키 ≠ 0 이 먼저 model_roundtrip_failed(쓰기 전에)."""
    r, run = chain.do_import("vl", "norename", vl=True, model={"arch": "tinyvl-norename"})
    st = _fails_with(r, run, "model_roundtrip_failed", "빠진 키")
    print("음성 대조[rename 없음]:", st["message"][:200])
    assert (
        not (chain.out / "ckpt" / "ck-norename").exists()
        and not (chain.out / "ckpt" / "tok-norename").exists()
    ), "실패하면 어떤 산출물도 commit 하지 않음"


def test_ck11_negative_random_weights_caught_by_loss_ratio(chain: Chain):
    """같은 구조·키인데 가중치가 난수(키는 다 맞음 — 오류 없이 난수 적재의 흉내) → 기준 손실 비율 ≥ 0.8 로 잡힘(v1 L1 의 두 번째 길)."""
    rc, st = chain.fetch("rnd", GX.REPO_RND, GX.REV_RND)
    assert rc == 0, st
    r, run = chain.do_import("rnd", "rnd", vl=True)
    st = _fails_with(r, run, "model_roundtrip_failed", "기준 손실 범위")
    print("음성 대조[난수 가중치]:", st["message"][:200])
    assert not (chain.out / "ckpt" / "ck-rnd").exists()


def test_ck12_negative_leaky_reference_caught_by_forward_diff(chain: Chain):
    """떼어 낸 층을 순전파에 쓰는 대역 구조 → ③-a 차이가 커서 실패."""
    r, run = chain.do_import("vl", "leaky", vl=True, model={"arch": "tinyvl-leaky"})
    st = _fails_with(r, run, "model_roundtrip_failed", "③-a 참조 대조")
    print("음성 대조[떼어 낸 층이 순전파에 쓰임]:", st["message"][:200])


def _precheck(
    chain: Chain,
    key: str,
    tag: str,
    *,
    cache: Path | None = None,
    vl: bool = False,
    model: dict[str, Any] | None = None,
):
    params = chain.params(key, **(model or {}))
    run = chain.base / "runs" / f"pre-{tag}"
    r = GX.run_ckpt(
        "import",
        params,
        chain.out,
        run,
        cache or chain.cache,
        outputs={"tokenizer": f"tok-{tag}", "checkpoint": f"ck-{tag}"},
        vl=vl,
        extra=["--precheck-only"],
    )
    pj = jr(run / "precheck.json") if (run / "precheck.json").exists() else None
    return r, pj


def test_ck10_import_reads_exact_revision_only_and_detects_changed_file(
    chain: Chain, tmp_path: Path
):
    r, pj = _precheck(chain, "qwen", "ok")
    assert r.returncode == 0 and pj is None, r.stderr[-800:]
    # 지정 revision 은 없고 다른 revision 만 있는 캐시 → model_files_missing(가장 최근 스냅숏으로 대체하지 않음 — v1 L6)
    other = tmp_path / "cache-other"
    snaps = other / "models--pmodel-test--tiny-qwen" / "snapshots"
    snaps.mkdir(parents=True)
    shutil.copytree(
        chain.cache / "models--pmodel-test--tiny-qwen" / "snapshots" / GX.REV_QWEN,
        snaps / ("e" * 40),
    )
    r, pj = _precheck(chain, "qwen", "otherrev", cache=other)
    assert (
        r.returncode == 2
        and pj["error_type"] == "model_files_missing"
        and "대체하지 않" in r.stderr
    )
    # 영수증과 sha256 이 다른 파일 하나(크기는 같음) → model_files_changed
    chg = tmp_path / "cache-changed"
    shutil.copytree(chain.cache, chg)
    w = chg / "models--pmodel-test--tiny-qwen" / "snapshots" / GX.REV_QWEN / "model.safetensors"
    data = bytearray(w.read_bytes())
    data[-1] ^= 0xFF
    w.write_bytes(bytes(data))
    r, pj = _precheck(chain, "qwen", "changed", cache=chg)
    assert (
        r.returncode == 2
        and pj["error_type"] == "model_files_changed"
        and "model.safetensors" in r.stderr
    )
    # 파일이 빠진 경우도 같은 오류
    gone = tmp_path / "cache-gone"
    shutil.copytree(chain.cache, gone)
    (gone / "models--pmodel-test--tiny-qwen" / "snapshots" / GX.REV_QWEN / "LICENSE").unlink()
    r, pj = _precheck(chain, "qwen", "gone", cache=gone)
    assert r.returncode == 2 and pj["error_type"] == "model_files_changed"


def test_import_precheck_declaration_arch_and_receipt_mismatch(chain: Chain):
    r, pj = _precheck(
        chain, "qwen", "decl", model={"arch": None, "license": None, "released": None}
    )
    assert pj["error_type"] == "model_declaration_missing" and all(
        x in r.stderr for x in ("arch", "license", "released")
    ), "빈 항목을 한 번에 모두"
    r, pj = _precheck(
        chain, "vl", "mismatch", vl=True, model={"arch": "qwen3"}
    )  # 이미지-텍스트 스냅숏을 텍스트 전용 어댑터로
    assert (
        pj["error_type"] == "arch_declaration_mismatch"
        and "tiny_vl" in r.stderr
        and "qwen3" in r.stderr
    )
    r, pj = _precheck(chain, "qwen", "unk", model={"arch": "nope"})
    assert pj["error_type"] == "arch_not_supported" and "`nope`" in r.stderr
    r, pj = _precheck(
        chain, "qwen", "rev", model={"revision": "f" * 40}
    )  # 영수증의 revision 과 등록부가 다름
    assert pj["error_type"] == "param_invalid" and "영수증" in r.stderr
    r, pj = _precheck(
        chain, "qwen", "tmpl", model={"chat_template": "from_tokenizer"}
    )  # 틀이 있는 토크나이저 → 통과
    assert r.returncode == 0, r.stderr[-800:]


def test_import_precheck_chat_template_missing(chain: Chain, tmp_path: Path):
    def strip_template(d: Path) -> None:
        cfg = jr(d / "tokenizer_config.json")
        cfg.pop("chat_template")
        (d / "tokenizer_config.json").write_text(json.dumps(cfg), encoding="utf-8")

    rev = "f" * 40
    remote = _remote_variant(chain, tmp_path, rev, strip_template)
    rc, st = GX.run_fetch_inproc(
        chain.mp,
        GX.FakeHub(remote, chain.cache),
        GX.model_entry(GX.REPO_QWEN, rev, name="notmpl"),
        chain.out,
        chain.base / "runs" / "fetch-notmpl",
        name="rcpt-notmpl",
    )
    assert rc == 0, st
    chain.receipts["notmpl"], chain.entries["notmpl"] = (
        chain.out / st["receipt"],
        GX.model_entry(GX.REPO_QWEN, rev, name="notmpl"),
    )
    r, pj = _precheck(chain, "notmpl", "nt", model={"chat_template": "from_tokenizer"})
    assert pj["error_type"] == "chat_template_missing" and "none 으로 고칩니다" in r.stderr
    r, pj = _precheck(chain, "notmpl", "nt2", model={"chat_template": "none"})
    assert r.returncode == 0, r.stderr[-800:]


def test_netblock_is_effective_and_import_made_no_network_access(chain: Chain):
    """음성 대조: 막는 장치가 실제로 막는지, 그리고 import·gate 하위 프로세스가 그 아래서 끝까지 돌았는지(= 접근 0)."""
    code = "import socket\ntry:\n    socket.create_connection(('127.0.0.1', 9), 1)\nexcept OSError as e:\n    print('blocked', e)\n"
    p = subprocess.run(
        [sys.executable, "-c", code],
        env={"PYTHONPATH": str(GX.NETBLOCK_DIR), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert "blocked 시험: 네트워크 접근이 막혀" in p.stdout, p.stdout + p.stderr
    assert chain.cks["qwen"].is_dir() and chain.cks["vl"].is_dir()


# ═══════════════════════════ gate (CK-16·17) ═══════════════════════════
def test_gate_pass_and_cells_and_measures(chain: Chain):
    rc, st, g = chain.gate("qwen", "ok")
    assert rc == 0 and g is not None and st["pass"] is True, st
    doc = jr(g / "gate.json")
    assert [c["cell"] for c in doc["cells"]] == [
        "declaration",
        "import",
        "forward",
        "roundtrip",
        "equipment",
        "license",
    ] and all(c["ok"] is True for c in doc["cells"])
    eq = doc["cells"][4]["values"]
    assert eq["params_text"] == jr(chain.cks["qwen"] / "checkpoint.json")["params"] and eq[
        "capacity_gb"
    ] == pytest.approx(144.0)
    meas = jr(g / "measures.json")
    assert (
        meas["ckpt.gate_pass"] is True
        and meas["ckpt.license_allowed"] is True
        and meas["ckpt.license_card_matches"] is True
    )
    assert meas["ckpt.train_capacity_gb"] == pytest.approx(144.0) and meas[
        "ckpt.train_state_gb"
    ] == pytest.approx(eq["state_gb"])
    m = jr(g / "manifest.json")
    assert m["type"] == "model_gate" and {p["role"] for p in m["parents"]} == {
        "checkpoint",
        "receipt",
    }
    assert checks.postcheck(g, out=chain.out) == []


def test_gate_null_when_headroom_missing_and_false_when_equipment_too_small(chain: Chain):
    rc, st, g = chain.gate("vl", "nohead", headroom_share=None)
    assert rc == 0 and st["pass"] is None, "판단 불가(null) — 실패(false)와 다름"
    doc = jr(g / "gate.json")
    assert (
        doc["cells"][4]["ok"] is None
        and "train_memory_headroom_share" in doc["cells"][4]["reason"]
        and doc["pass"] is None
    )
    meas = jr(g / "measures.json")
    assert meas["ckpt.gate_pass"] is None and meas["ckpt.train_capacity_gb"] is None, (
        "없음은 0 이 아님"
    )
    rc, st, g = chain.gate("vl", "small", gpu_memory_gb=0.0001)
    assert rc == 0 and st["pass"] is False
    doc = jr(g / "gate.json")
    assert doc["cells"][4]["ok"] is False and "baseline.matrix" in doc["cells"][4]["reason"]


def test_gate_license_cells_end_to_end(chain: Chain):
    rc, st, g = chain.gate("qwen", "lic-notallowed", allowed_licenses=["MIT"])
    assert rc == 0 and st["pass"] is False and jr(g / "gate.json")["cells"][5]["ok"] is False
    assert jr(g / "measures.json")["ckpt.license_allowed"] is False
    rc, st, g = chain.gate(
        "qwen", "lic-changed", model={"license": "MIT"}
    )  # 등록부 선언이 반입 뒤에 바뀜
    assert (
        rc == 2
        and st["error_type"] == "param_invalid"
        and "model_import 부터 다시" in st["message"]
    )
    rc, st, g = chain.gate("qwen", "lic-baseline", model={"use": "baseline"})
    assert rc == 2 and st["error_type"] == "param_value_not_implemented"
    rc, st, g = chain.gate("qwen", "lic-saving", optimizer_memory_saving="8bit")
    assert rc == 2 and st["error_type"] == "param_value_not_implemented"


def test_gate_equipment_change_runs_gate_only_and_same_gate_is_reused(chain: Chain):
    rc, st1, g1 = chain.gate("qwen", "reuse")
    rc, st2, g2 = chain.gate("qwen", "reuse")
    assert rc == 0 and st2["cached"] == {"gate": True} and g1 == g2
    import_cids = {k: jr(v / "manifest.json")["content_id"] for k, v in chain.cks.items()}
    rc, st3, g3 = chain.gate("qwen", "reuse2", gpus=4)
    assert (
        rc == 0
        and st3["cached"] == {"gate": False}
        and {k: jr(v / "manifest.json")["content_id"] for k, v in chain.cks.items()} == import_cids
    )
    # 장비 값만 바뀌면 import 정체성은 같고 gate 정체성만 다름(단위 시험이 키까지 본다)
    assert jr(g3 / "gate.json")["cells"][4]["values"]["gpus"] == 4


# ═══════════════════════════ CK-19 postcheck 독립성 ═══════════════════════════
def _copy_into_new_root(chain: Chain, tmp_path: Path, *arts: Path) -> tuple[Path, list[Path]]:
    """산출물 사본을 같은 상대 위치로 새 루트에 둔다(입력 참조 `<output>/…` 가 새 루트에서 풀리게)."""
    root = tmp_path / "output"
    out = []
    for a in arts:
        dst = root / a.relative_to(chain.out)
        shutil.copytree(a, dst)
        out.append(dst)
    return root, out


def _postcheck_sub(art: Path, cache: Path, *, vl: bool) -> str:
    e = {
        "PYTHONPATH": f"{FX.ROOT / 'tools' / 'ckpt' / 'src'}:{GX.TESTS_DIR}", "HF_HUB_CACHE": str(cache), "HF_HUB_OFFLINE": "1", "PATH": "/usr/bin:/bin",
    }  # fmt: skip
    code = (
        "import fx_vl; fx_vl.register(); " if vl else ""
    ) + "from pmodel_ckpt.cli import main; raise SystemExit(main())"
    p = subprocess.run(
        [str(FX.TRAIN_PY), "-c", code, "postcheck", str(art)],
        env=e,
        capture_output=True,
        text=True,
        check=False,
    )
    return p.stdout + p.stderr


def test_ck19_postcheck_recomputes_forward_independently(chain: Chain, tmp_path: Path):
    root, (ck, rcp) = _copy_into_new_root(chain, tmp_path, chain.cks["vl"], chain.receipts["vl"])
    ok = _postcheck_sub(ck, chain.cache, vl=True)
    assert "postcheck 통과" in ok, (
        ok
    )  # 실행이 적은 값이 아니라 산출물·스냅숏을 다시 올려 셈한 결과로도 통과
    cj = ck / "checkpoint.json"
    meta = jr(cj)
    for what, edit, needle in (
        (
            "nll_ratio 를 틀리게",
            lambda m: m["roundtrip"].__setitem__("nll_ratio", 0.1),
            "ckpt.forward_recomputes",
        ),
        (
            "max_ref_diff 를 틀리게",
            lambda m: m["roundtrip"].__setitem__("max_ref_diff", 0.0005),
            "ckpt.forward_recomputes",
        ),
        (
            "BOS 접두를 두 번 붙인 것으로",
            lambda m: m["bos"].__setitem__("prefix_ids", [7, 7]),
            "기록된 BOS 접두",
        ),
        (
            "몸통 매개변수 수를 틀리게",
            lambda m: (
                m["text_body"].__setitem__("params_text", 1),
                m["text_body"].__setitem__("params_dropped", m["text_body"]["params_total"] - 1),
            ),
            "ckpt.params_recount",
        ),
    ):
        bad = json.loads(json.dumps(meta))
        edit(bad)
        cj.write_text(json.dumps(bad), encoding="utf-8")
        got = _postcheck_sub(ck, chain.cache, vl=True)
        print(f"음성 대조[{what}] →", [ln for ln in got.splitlines() if needle in ln][:1])
        assert needle in got and "postcheck 실패" in got, (what, got[-800:])
    cj.write_text(json.dumps(meta), encoding="utf-8")
    w = next((ck / "model").glob("*.safetensors"))  # 가중치 한 바이트 — 바이트 대조가 잡음
    data = bytearray(w.read_bytes())
    data[-3] ^= 0x55
    w.write_bytes(bytes(data))
    got = _postcheck_sub(ck, chain.cache, vl=True)
    assert "ckpt.weights_bytes_equal" in got and rcp.is_dir() and root.is_dir(), got[-800:]


def test_ck19_gate_postcheck_recomputes_equipment(chain: Chain, tmp_path: Path):
    rc, st, g = chain.gate("qwen", "tamper")
    assert rc == 0
    root, (gc, _ck, _rc) = _copy_into_new_root(
        chain, tmp_path, g, chain.cks["qwen"], chain.receipts["qwen"]
    )
    assert [p for p in checks.postcheck(gc, out=root) if "ckpt.gate_recompute" in p] == []
    gj = gc / "gate.json"
    doc = jr(gj)
    doc["cells"][4]["values"]["state_gb"] = 0.0  # 실행이 적은 값을 일부러 틀리게
    gj.write_text(json.dumps(doc), encoding="utf-8")
    got = checks.postcheck(gc, out=root)
    print("음성 대조[state_gb 를 틀리게] →", [p for p in got if "ckpt.gate_recompute" in p][:1])
    assert any("ckpt.gate_recompute" in p and "state_gb" in p for p in got)
    doc["cells"][4]["values"]["state_gb"] = jr(g / "gate.json")["cells"][4]["values"]["state_gb"]
    doc["cells"][4]["ok"] = False  # 식으로 다시 풀면 true — 판정이 값과 어긋남
    doc["cells"][4]["reason"] = "x"
    gj.write_text(json.dumps(doc), encoding="utf-8")
    assert any(
        "ckpt.gate_recompute" in p and "장비 칸 ok" in p for p in checks.postcheck(gc, out=root)
    )
    doc["pass"] = True  # 칸에서 나오는 pass 와 다름
    gj.write_text(json.dumps(doc), encoding="utf-8")
    assert any("gate.pass_consistent" in p for p in checks.postcheck(gc, out=root))


def test_receipt_postcheck_catches_changed_cache_and_pickle_entry(chain: Chain, tmp_path: Path):
    root, (rcp,) = _copy_into_new_root(chain, tmp_path, chain.receipts["qwen"])
    assert [p for p in checks.postcheck(rcp, out=root) if p.startswith("ckpt.receipt")] == []
    rj = rcp / "receipt.json"
    doc = jr(rj)
    doc["files"].append(
        {"path": "pytorch_model.bin", "size": 1, "sha256": "0" * 64, "lfs_sha256": None}
    )
    rj.write_text(json.dumps(doc), encoding="utf-8")
    got = checks.postcheck(rcp, out=root)
    assert any("ckpt.receipt_no_pickle_no_code" in p for p in got)
    doc["files"].pop()
    doc["files"][4]["sha256"] = "1" * 64  # 영수증이 캐시와 다른 sha256 을 적음
    rj.write_text(json.dumps(doc), encoding="utf-8")
    assert any("ckpt.receipt_files_recount" in p for p in checks.postcheck(rcp, out=root))


# ═══════════════════════════ CK-14 BOS ═══════════════════════════
def test_ck14_bos_prefix_once_and_first_token_excluded(tmp_path: Path):
    e = {
        "PYTHONPATH": f"{FX.ROOT / 'tools' / 'ckpt' / 'src'}:{GX.TESTS_DIR}",
        "PATH": "/usr/bin:/bin",
        "HF_HUB_OFFLINE": "1",
    }
    p = subprocess.run(
        [str(FX.TRAIN_PY), str(GX.TESTS_DIR / "fx_bos_check.py"), str(tmp_path / "bos")],
        env=e,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    assert p.returncode == 0, p.stderr[-1500:]
    out = json.loads(p.stdout.strip().splitlines()[-1])
    assert out["plain_prefix"] == [] and out["bos_prefix"] == [258]
    assert (
        out["plain_scored"] == out["plain_expected"] and out["bos_scored"] == out["bos_expected"]
    ), "접두와 첫 토큰을 뺀 본문 둘째 토큰부터 점수"
    assert (
        out["bos_doubled_differs"] is True and out["plain_doubled_differs"] is None
    )  # 접두를 두 번 붙이면 값이 달라짐 → 기록한 접두 id 와 대조해야 함
    # 설정과 접두가 어긋나면 conflict 알림(v1 L2)

    def cf(ids: list[int], add: Any) -> bool:
        return cli._bos_record(ids, {"tokenizer_config.json": _tc(tmp_path, add)})["conflict"]

    assert (
        cf([258], False) is True
        and cf([], True) is True
        and cf([258], True) is False
        and cf([], False) is False
        and cf([258], None) is False
    )


def _tc(tmp: Path, add: Any) -> Path:
    p = tmp / f"tc-{add}.json"
    p.write_text(json.dumps({} if add is None else {"add_bos_token": add}), encoding="utf-8")
    return p


# ═══════════════════════════ 일부러 죽였다가 재개 ═══════════════════════════
def test_import_killed_midway_leaves_no_artifact_and_rerun_matches(chain: Chain):
    """일부러 죽였다가 재개(v1 16.6 GPU-h 사고) — 반입 도중 SIGKILL → manifest 없음(읽는 쪽에는 없는 것), 다시 돌리면 끝까지 가고 같은 내용."""
    run = chain.base / "runs" / "import-killed"
    proc = GX.run_ckpt(
        "import",
        chain.params("vl"),
        chain.out,
        run,
        chain.cache,
        outputs={"tokenizer": "tok-killed", "checkpoint": "ck-killed"},
        vl=True,
        popen=True,
    )
    killed = False
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline and proc.poll() is None:
        if list(
            chain.out.glob("_tmp-*/model/model.safetensors")
        ):  # 가중치를 쓴 직후(③④ 앞) — 임시 디렉터리에만 있음
            proc.kill()
            killed = True
            break
        time.sleep(0.01)
    proc.wait()
    if not killed:
        pytest.skip("너무 빨리 끝나 죽이지 못함(시각 의존)")
    assert not list(chain.out.glob("ckpt/ck-killed/*/manifest.json")), (
        "죽은 실행은 manifest 를 남기지 않음"
    )
    r, run2 = chain.do_import("vl", "killed", vl=True)
    assert r.returncode == 0, r.stderr[-2000:]
    st = FX.status(run2)
    assert (
        jr(chain.out / st["checkpoint"] / "manifest.json")["content_id"]
        == jr(chain.cks["vl"] / "manifest.json")["content_id"]
    ), "재개한 결과 = 처음부터 돈 결과"


def test_import_precheck_memory_shortage_is_insufficient_memory(chain: Chain):
    """env.memory — 모델 fp32 크기 × 2 보다 쓸 수 있는 메모리가 적으면 시작 전에 insufficient_memory(음성 대조: 넉넉하면 통과)."""
    code = (
        "import json, sys\nfrom pathlib import Path\nfrom pmodel_ckpt import checks, verify\n"
        "p = json.load(open(sys.argv[1]))['params']\n"
        "res = {}\n"
        "for tag, avail in (('small', 1000), ('big', 10**12)):\n"
        "    verify.mem_available_bytes = lambda a=avail: a\n"
        "    plan = checks.precheck(p, Path(sys.argv[2]), command='import')\n"
        "    res[tag] = [f.error for f in plan.failures]\n"
        "print(json.dumps(res))\n"
    )
    pfile = chain.base / "runs" / "mem.params.json"
    pfile.write_text(json.dumps({"params": chain.params("qwen")}), encoding="utf-8")
    e = {
        "PYTHONPATH": str(FX.ROOT / "tools" / "ckpt" / "src"),
        "HF_HUB_CACHE": str(chain.cache),
        "HF_HUB_OFFLINE": "1",
        "PATH": "/usr/bin:/bin",
    }
    p = subprocess.run(
        [str(FX.TRAIN_PY), "-c", code, str(pfile), str(chain.out)],
        env=e,
        capture_output=True,
        text=True,
        check=False,
    )
    assert p.returncode == 0, p.stderr[-1500:]
    res = json.loads(p.stdout.strip().splitlines()[-1])
    assert res["small"] == ["insufficient_memory"] and res["big"] == [], res
