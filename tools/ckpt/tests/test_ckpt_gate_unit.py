# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""ckpt 반입 관문 단위 시험(구현자 몫의 최소 시험 — docs/tools/ckpt.md §13.6 CK-13·16·17·18 의 torch 없는 부분). workspace 환경에서 돈다.

CK-16 장비 칸 · CK-17 라이선스 칸 · CK-18 계열 이름 분기 없음 · 어댑터 표·머리 읽기 셈·샤드 쓰기·선언 빈 항목·정체성(장비 값이 import 키에 들지 않음).
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import gate_fx as GX  # noqa: E402
from pmodel_ckpt import adapters, checks, gate, hubfetch, stfile  # noqa: E402
from pmodel_ckpt.params import CkptParams  # noqa: E402
from pmodel_ckpt.runtime import Fail  # noqa: E402

SRC = HERE.parent / "src" / "pmodel_ckpt"


# ── CK-16 ⑤ 장비 ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("params_text", "ok"),
    [
        (8_000_000_000, True),
        (9_000_000_000, True),
        (9_500_000_000, False),
    ],  # 시험용 장비 값: 2 × 80GB, 여유 0.10 → 용량 144 GB = 9.0e9 × 16
)
def test_ck16_equipment_cell(params_text, ok):
    c = gate.equipment_cell(params_text, 2, 80.0, 0.10, "none")
    assert c["ok"] is ok, c
    assert c["values"]["state_gb"] == pytest.approx(params_text * 16 / 1e9)
    assert c["values"]["capacity_gb"] == pytest.approx(144.0)
    assert c["values"]["margin_gb"] == pytest.approx(144.0 - params_text * 16 / 1e9)
    if not ok:
        assert "baseline.matrix" in c["reason"] and "compute.gpus" in c["reason"]


def test_ck16_headroom_missing_is_null_not_false():
    c = gate.equipment_cell(8_000_000_000, 2, 80.0, None, "none")
    assert c["ok"] is None and "train_memory_headroom_share" in c["reason"], c
    assert "capacity_gb" not in c["values"]  # 없음은 0 이 아님


def test_ck16_params_missing_is_null():
    assert gate.equipment_cell(None, 2, 80.0, 0.1, "none")["ok"] is None


# ── CK-17 ⑥ 라이선스 ───────────────────────────────────────────────────────────
ALLOWED = ["Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause"]


@pytest.mark.parametrize(
    ("declared", "card", "ok", "needle"),
    [
        ("Apache-2.0", "apache-2.0", True, ""),
        ("apache-2.0", "Apache-2.0", True, ""),  # 대소문자 무시
        ("LicenseRef-x", "other", False, "허용된 라이선스가 아닙니다"),
        ("MIT", "apache-2.0", False, "모델 카드(apache-2.0)가 다릅니다"),
        ("Apache-2.0 OR MIT", "apache-2.0", False, "라이선스 식"),
        ("MIT WITH Exception", None, False, "라이선스 식"),
        ("Apache-2.0", None, True, "카드에 라이선스 칸 없음"),
        ("Apache-2.0", "other", False, "허용 목록 밖"),
        ("Apache-2.0", "llama3", False, "허용 목록 밖"),
        (None, "mit", False, "비어 있습니다"),
    ],
)
def test_ck17_license_cell(declared, card, ok, needle):
    c = gate.license_cell(declared, card, ALLOWED)
    assert c["ok"] is ok and needle in c["reason"], c


def test_gate_pass_rule_three_valued():
    cells = lambda *oks: [{"ok": o} for o in oks]  # noqa: E731
    assert gate.gate_pass(cells(True, True)) is True
    assert gate.gate_pass(cells(True, None)) is None
    assert gate.gate_pass(cells(True, None, False)) is False  # false 가 null 을 이김
    assert gate.gate_pass(cells(False, True)) is False


def test_build_gate_carries_import_cells_and_recomputes_from_values():
    meta = {
        "declaration": {"arch": "qwen3", "license": "Apache-2.0"},
        "text_body": {"params_text": 1000},
        "roundtrip": {
            "max_ref_diff": 5e-4,
            "tol_ref": 1e-3,
            "reload_exact": True,
            "nll_ratio": 0.3,
        },
    }
    g = gate.build_gate(
        name="n",
        use="candidate",
        meta=meta,
        receipt={"card": {"license": "apache-2.0"}},
        gpus=1,
        gpu_memory_gb=1,
        headroom_share=0.1,
        saving="none",
        allowed_licenses=ALLOWED,
    )
    assert [c["cell"] for c in g["cells"]] == list(gate.GATE_CELLS) and g["pass"] is True
    meta["roundtrip"]["max_ref_diff"] = 0.5  # 기록 값에서 다시 판정 — 순전파 칸이 거짓
    g = gate.build_gate(
        name="n",
        use="candidate",
        meta=meta,
        receipt={"card": {"license": "apache-2.0"}},
        gpus=1,
        gpu_memory_gb=1,
        headroom_share=0.1,
        saving="none",
        allowed_licenses=ALLOWED,
    )
    assert (
        g["pass"] is False and next(c for c in g["cells"] if c["cell"] == "forward")["ok"] is False
    )


# ── 어댑터 표 · 머리 읽기 · 샤드 ──────────────────────────────────────────────
def test_adapter_table_first_entry_and_rename_drop():
    assert (
        "qwen3" in adapters.names() and adapters.get("nope") is None and adapters.get(None) is None
    )
    ad = adapters.Adapter(
        "x",
        ("m",),
        "text_config",
        "T",
        "R",
        rename=(("model.language_model.", "model."),),
        drop=(r"model\.visual\.", r"mtp\."),
    )
    assert (
        ad.renamed("model.language_model.layers.0.w") == "model.layers.0.w"
        and ad.renamed("lm_head.weight") == "lm_head.weight"
    )
    assert (
        ad.is_dropped("model.visual.blocks.0.w")
        and ad.is_dropped("mtp.0.w")
        and not ad.is_dropped("model.language_model.embed")
    )


def _ref(name: str, n: int = 4) -> stfile.TensorRef:
    return stfile.TensorRef(name, Path("/nonexistent"), "BF16", (n,), 0, n * 2)


def test_partition_keeps_and_drops_exactly():
    ad = adapters.Adapter(
        "x",
        ("m",),
        None,
        "T",
        "R",
        rename=(("model.language_model.", "model."),),
        drop=(r"model\.visual\.",),
    )
    t = {n: _ref(n) for n in ("model.language_model.a", "model.visual.b", "lm_head.weight")}
    p = stfile.partition(t, ad)
    assert sorted(p.kept) == ["lm_head.weight", "model.a"] and p.dropped == ["model.visual.b"]
    with pytest.raises(stfile.SnapshotError, match="겹침"):  # 이름 바꾸기 뒤 충돌
        stfile.partition({n: _ref(n) for n in ("model.language_model.a", "model.a")}, ad)


def test_ck13_header_counts_match_torch_counts_and_sharding(fxm, tmp_path):
    info = json.loads((fxm / "info.json").read_text())
    qwen = stfile.snapshot_tensors(fxm / "remote" / "pmodel-test--tiny-qwen" / GX.REV_QWEN)
    vl = stfile.snapshot_tensors(fxm / "remote" / "pmodel-test--tiny-vl" / GX.REV_VL)
    assert stfile.counts(qwen) == info["qwen_params"]  # 묶인 임베딩은 한 번
    assert stfile.counts(vl) == info["vl_total_params"]  # 묶이지 않은 출력층
    ad = adapters.Adapter(
        "x",
        ("tiny_vl",),
        "text_config",
        "T",
        "R",
        rename=(("model.language_model.", "model."),),
        drop=(r"model\.visual\.",),
    )
    part = stfile.partition(vl, ad)
    assert stfile.counts(part.kept) == info["vl_text_params"]
    # 샤드 쓰기 — 작은 상한으로 여럿, 같은 입력 → 같은 바이트, 다시 읽으면 같은 텐서
    a, b = tmp_path / "a", tmp_path / "b"
    wa = stfile.write_shards(part.kept, a, shard_bytes=60_000)
    wb = stfile.write_shards(part.kept, b, shard_bytes=60_000)
    assert wa["shards"] > 1 and wa["files"] == wb["files"]
    for f in [*wa["files"], stfile.INDEX_NAME]:
        assert (a / f).read_bytes() == (b / f).read_bytes()
    back = stfile.snapshot_tensors(a)
    assert sorted(back) == sorted(part.kept) and stfile.counts(back) == info["vl_text_params"]
    # 음성 대조: index 에 없는 shard 파일을 둔 대역 → 목록 불일치
    (a / "model-99999-of-99999.safetensors").write_bytes((a / wa["files"][0]).read_bytes())
    with pytest.raises(stfile.SnapshotError, match="목록"):
        stfile.snapshot_tensors(a)
    # 음성 대조: index 없이 여러 파일
    (a / stfile.INDEX_NAME).unlink()
    with pytest.raises(stfile.SnapshotError, match="index"):
        stfile.snapshot_tensors(a)


def test_header_reader_rejects_corrupt_files(tmp_path):
    f = tmp_path / "m.safetensors"
    f.write_bytes((10**9).to_bytes(8, "little") + b"{}")  # 머리 길이가 상한 밖
    with pytest.raises(stfile.SnapshotError, match="머리 길이"):
        stfile.read_header(f)
    head = json.dumps(
        {"w": {"dtype": "BF16", "shape": [4], "data_offsets": [0, 3]}}
    ).encode()  # 모양과 바이트 수가 안 맞음
    f.write_bytes(len(head).to_bytes(8, "little") + head + b"\0\0\0")
    with pytest.raises(stfile.SnapshotError, match="맞지 않음"):
        stfile.read_header(f)


# ── fetch 의 허용 꼴 · 영수증 도우미 ───────────────────────────────────────────
def test_fetch_allowed_forms_and_refusals():
    ok = [
        "model.safetensors",
        "model-00001-of-00002.safetensors",
        "model.safetensors.index.json",
        "config.json",
        "tokenizer.json",
        "LICENSE",
        "LICENSE.md",
        "NOTICE",
        "README.md",
        "chat_template.jinja",
    ]
    bad = [
        "pytorch_model.bin",
        "model.pt",
        "w.pth",
        "w.pkl",
        "modeling_x.py",
        "sub/model.safetensors",
        "onnx/model.onnx",
        "image.png",
    ]
    assert all(hubfetch.allowed(p) for p in ok) and not any(hubfetch.allowed(p) for p in bad)
    assert [hubfetch.refused(p) for p in ("a.bin", "b.py", "c.safetensors", "d.pth")] == [
        "pickle",
        "code",
        None,
        "pickle",
    ]
    hf = lambda *names: [hubfetch.HubFile(n, 1, None) for n in names]  # noqa: E731
    keep, skipped = hubfetch.plan_files(
        hf("model.safetensors", "pytorch_model.bin", "modeling_x.py", "config.json", "weird.dat")
    )
    assert [f.path for f in keep] == ["config.json", "model.safetensors"] and set(skipped) == {
        "pickle",
        "code",
    }
    with pytest.raises(Fail) as e:
        hubfetch.plan_files(hf("pytorch_model.bin", "config.json"))
    assert e.value.error_type == "weights_format_unsupported" and "pickle" in e.value.message
    with pytest.raises(Fail) as e2:
        hubfetch.plan_files(hf("config.json"))
    assert e2.value.error_type == "weights_format_unsupported"


def test_card_parse_and_revision_pin():
    card = hubfetch.parse_card(
        "---\nlicense: apache-2.0\nlicense_name: 'x y'\nbase_model:\n  - a/b\n  - c/d\ntags:\n- t\n---\n# 제목\nlicense: mit\n"
    )
    assert card == {"license": "apache-2.0", "license_name": "x y", "base_model": ["a/b", "c/d"]}
    assert hubfetch.parse_card("# 머리 없음\nlicense: mit") == {
        "license": None,
        "license_name": None,
        "base_model": None,
    }
    assert all(
        hubfetch.REVISION_RE.match(r) for r in ("a" * 40, "0123456789abcdef" * 2 + "01234567")
    )
    assert not any(
        hubfetch.REVISION_RE.match(r) for r in ("main", "A" * 40, "a" * 39, "a" * 41, "")
    )


# ── 선언 빈 항목(model.declared_for_use) ───────────────────────────────────────
def _entry(**over):
    e = GX.model_entry("o/r", "a" * 40, name="m")
    e.update(over)
    return e


def test_declared_for_use_lists_all_empties_at_once():
    p = CkptParams.model_validate(
        {
            "model": _entry(
                family=None,
                arch=None,
                chat_template=None,
                thinking=None,
                released=None,
                license=None,
                tokenizer=None,
            )
        }
    )
    empty = checks.declaration_problems(p.model, "candidate")
    assert [x.split("(")[0] for x in empty] == [
        "family",
        "arch",
        "chat_template",
        "thinking",
        "released",
        "license",
        "tokenizer.doc_sep_token",
    ]
    # 기준점 = chat_template·thinking·released 만(arch·license·family·문서 구분 토큰은 필수 아님 — kind = base 인 기준점도, D2-0407)
    base = checks.declaration_problems(p.model, "baseline")
    assert p.model.kind == "base"
    assert [x.split("(")[0] for x in base] == ["chat_template", "thinking", "released"]
    assert not checks.needs_doc_sep(p.model, "baseline")
    # 양성 대조 — 같은 kind = base 항목이 학습 후보·주 모델·용도 없음이면 문서 구분 토큰이 다시 필수
    for use in ("candidate", "primary", None):
        assert checks.needs_doc_sep(p.model, use), use
        assert "tokenizer.doc_sep_token" in [
            x.split("(")[0] for x in checks.declaration_problems(p.model, use)
        ]
    instruct = CkptParams.model_validate({"model": {**p.model.model_dump(), "kind": "instruct"}})
    # 공식 지시 모델 기준점은 문서 구분 토큰을 요구하지 않음(eos 로 대신 — audit doc_sep_from 에 기록)
    instruct_base = checks.declaration_problems(instruct.model, "baseline")
    assert [x.split("(")[0] for x in instruct_base] == ["chat_template", "thinking", "released"]
    assert [x.split("(")[0] for x in checks.declaration_problems(instruct.model, "primary")][
        -1
    ] == "tokenizer.doc_sep_token"  # 지시 모델이라도 학습 후보·주 모델이면 필수
    plan = checks.precheck(
        {"model": _entry(arch=None, license=None)}, Path("/nonexistent-out"), command="import"
    )
    f = next(x for x in plan.failures if x.error == "model_declaration_missing")
    assert "arch" in f.message and "license" in f.message and "base_model.models" in f.message


def test_k6_k7_family_and_doc_sep_are_declaration_not_silent_fallback():
    """K6·K7 음성 대조 — family·문서 구분 토큰이 비면 어댑터 이름·eos 로 채우지 않고 선언 누락으로 알림(fetch 도 같음)."""
    for cmd in ("import", "fetch"):
        for field, over in (
            ("family", {"family": None}),
            ("tokenizer.doc_sep_token", {"tokenizer": None}),
        ):
            plan = checks.precheck({"model": _entry(**over)}, Path("/nonexistent-out"), command=cmd)
            f = [x for x in plan.failures if x.error == "model_declaration_missing"]
            assert f and field in f[0].message, (cmd, field, [x.message for x in plan.failures])
        plan = checks.precheck(
            {"model": _entry(tokenizer=None, family=None)},
            Path("/nonexistent-out"),
            command=cmd,
        )
        msg = next(x for x in plan.failures if x.error == "model_declaration_missing").message
        assert "family" in msg and "tokenizer.doc_sep_token" in msg  # 한 번에 모두
    # 양성: 둘 다 적으면 이 검사에서 통과(다른 검사가 못 열어서 걸리는 것은 별개)
    ok = checks.precheck({"model": _entry()}, Path("/nonexistent-out"), command="fetch")
    assert not [x for x in ok.failures if x.error == "model_declaration_missing"]


def test_thinking_declaration_pairs_and_quoting_hint():
    ok = CkptParams.model_validate(
        {
            "model": _entry(
                thinking={
                    "default": "on",
                    "off_method": "template_kwarg",
                    "off_value": "enable_thinking",
                }
            )
        }
    )
    assert (
        checks.declaration_problems(ok.model, "candidate") == []
        and checks.declaration_shape_problems(ok.model) == []
    )
    no_val = CkptParams.model_validate(
        {
            "model": _entry(
                thinking={"default": "on", "off_method": "system_prompt", "off_value": None}
            )
        }
    )
    assert any("off_value" in x for x in checks.declaration_problems(no_val.model, "candidate"))
    yaml_bool = CkptParams.model_validate(
        {"model": _entry(thinking={"default": False, "off_method": "none", "off_value": None})}
    )  # 따옴표 없는 off → 거짓
    assert any("따옴표" in x for x in checks.declaration_shape_problems(yaml_bool.model))
    bad_date = CkptParams.model_validate({"model": _entry(released="2026-13-40")})
    assert any("YYYY-MM-DD" in x for x in checks.declaration_shape_problems(bad_date.model))
    none_pair = CkptParams.model_validate(
        {
            "model": _entry(
                thinking={"default": "none", "off_method": "template_kwarg", "off_value": "x"}
            )
        }
    )
    assert any("default 가 none" in x for x in checks.declaration_shape_problems(none_pair.model))


def test_precheck_rejects_unpinned_revision_and_unknown_keys(tmp_path):
    for rev in ("main", None, "abc"):
        plan = checks.precheck({"model": _entry(revision=rev)}, tmp_path / "o", command="fetch")
        assert any(
            f.item == "model.revision_pinned" and f.error == "param_invalid" for f in plan.failures
        ), (rev, plan.failures)
    raw = {"model": {**_entry(), "extra_key": 1}}
    assert (
        checks.precheck(raw, tmp_path / "o", command="fetch").failures[0].error == "param_invalid"
    )


# ── 정체성: 장비 값은 import 키에 들지 않고 gate 키에는 든다(CK-16 의 run_key 대조) ─────
def _p(**over):
    base = {"model": _entry(), "approved_receipt": {"ref": "art://ckpt/r@approved", "content_id": "merkle:sha256:" + "1" * 64, "path": "<output>/ckpt/r/111111111111"},
            "imported_checkpoint": {"ref": "art://ckpt/c@approved", "content_id": "merkle:sha256:" + "2" * 64, "path": "<output>/ckpt/c/222222222222"},
            "gpus": 2, "gpu_memory_gb": 80, "headroom_share": 0.10, "optimizer_memory_saving": "none", "allowed_licenses": ALLOWED}  # fmt: skip
    base.update(over)
    return CkptParams.model_validate(base)


def test_ck16_identity_equipment_changes_only_gate():
    a, b = _p(), _p(gpus=4, gpu_memory_gb=40, headroom_share=0.2, allowed_licenses=["MIT"])
    for role in ("checkpoint", "tokenizer", "receipt"):
        assert checks.params_for_identity(a, role) == checks.params_for_identity(b, role), role
    assert checks.params_for_identity(a, "gate") != checks.params_for_identity(b, "gate")
    # 이름·용도(후보 ↔ 기준점)가 바뀌어도 같은 반입 내용은 같은 정체성(수십 GB 복사를 다시 하지 않음)
    c = _p(model=_entry(name="other", use="baseline"))
    assert checks.params_for_identity(a, "checkpoint") == checks.params_for_identity(
        c, "checkpoint"
    )

    # 음성 대조: headroom 을 import 정체성에 넣은 대역 → 다르게 나와 잡힘
    def leaky(p: CkptParams) -> dict:
        return {**checks.params_for_identity(p, "checkpoint"), "headroom_share": p.headroom_share}

    assert leaky(a) != leaky(b)
    # 반입 정체성은 영수증 참조와 선언을 담음(선언이 바뀌면 다른 산출물)
    d = _p(model=_entry(license="MIT"))
    assert checks.params_for_identity(a, "checkpoint") != checks.params_for_identity(
        d, "checkpoint"
    )


# ── CK-18 도구 소스에 계열 이름 분기 없음 ──────────────────────────────────────
FAMILY = re.compile(
    r"qwen|gemma|llama|mistral|\bphi[-\d]|deepseek|exaone|olmo|kanana", re.IGNORECASE
)
_STR_METHODS = {"startswith", "endswith", "match", "search", "fullmatch", "find", "index", "count"}


def family_branches(source: str) -> list[int]:
    """계열 이름 문자열로 분기하는 줄(비교 연산·문자열 메서드 인자·딕셔너리 키 조회) — 어댑터 표의 등록 이름 정의는 분기가 아님."""

    def has_family(node: ast.AST) -> bool:
        return any(
            isinstance(n, ast.Constant) and isinstance(n.value, str) and FAMILY.search(n.value)
            for n in ast.walk(node)
        )

    def is_branch(node: ast.AST) -> bool:
        if isinstance(node, ast.Compare):
            return has_family(node)
        if isinstance(node, ast.Call):
            return (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in _STR_METHODS
                and any(has_family(a) for a in node.args)
            )
        return isinstance(node, ast.Subscript) and has_family(node.slice)

    hits = [n.lineno for n in ast.walk(ast.parse(source)) if is_branch(n)]
    return sorted(set(hits))


def test_ck18_no_family_branching_in_tool_source():
    bad = {}
    for py in sorted(SRC.rglob("*.py")):
        if "_vendor" in py.parts or py.name == "tokline.py":
            continue
        if hits := family_branches(py.read_text(encoding="utf-8")):
            bad[str(py.relative_to(SRC))] = hits
    assert not bad, f"계열 이름으로 분기하는 줄: {bad}"
    # 음성 대조: 분기를 하나 넣은 사본은 잡힌다(v1 tools/harness/model.py:160 꼴)
    for snippet in (
        'if model_type.startswith("gemma4"):\n    pass\n',
        'if arch == "qwen3":\n    pass\n',
        'x = TABLE["llama"]\n',
        'import re\nre.match("Qwen", n)\n',
    ):
        assert family_branches(snippet), snippet
    # 등록 이름을 표에 적는 것은 분기가 아님
    assert not family_branches('ADAPTERS = {"qwen3": 1}\nname = "qwen3"\n')


def test_precheck_arch_unsupported_lists_table_and_null_arch(tmp_path):
    plan = checks.precheck({"model": _entry(arch="nope")}, tmp_path / "o", command="import")
    f = next(x for x in plan.failures if x.error == "arch_not_supported")
    assert "`nope`" in f.message and "qwen3" in f.message
    base = checks.precheck(
        {"model": _entry(arch=None, use="baseline")}, tmp_path / "o", command="import"
    )
    g = next(x for x in base.failures if x.error == "arch_not_supported")
    assert "arch 를 적습니다" in g.message  # 기준점은 arch 가 선언 필수가 아니라 이 갈래가 알림


# ── 허브 접점(실제 접근 없이 응답 꼴·예외 분류만) ─────────────────────────────────
def test_hf_hub_adapter_reads_siblings_shape_and_classifies_errors(monkeypatch):
    import huggingface_hub
    from huggingface_hub import errors as hfe
    from huggingface_hub.hf_api import RepoSibling

    sibs = [
        RepoSibling(
            rfilename="model.safetensors",
            size=3,
            lfs={"sha256": "ab" * 32, "size": 3, "pointerSize": 120},
        ),
        RepoSibling(rfilename="config.json", size=3),
    ]

    class Info:
        siblings = sibs

    monkeypatch.setattr(huggingface_hub.HfApi, "model_info", lambda self, repo, **kw: Info())
    got = hubfetch.HfHub().list_files("a/b", "0" * 40)
    assert got == [
        hubfetch.HubFile("model.safetensors", 3, "ab" * 32),
        hubfetch.HubFile("config.json", 3, None),
    ]
    # 연결이 안 되거나 오프라인 env 면 network_unavailable(저장소 없음·권한 없음만 레시피 값 문제)
    assert (
        hubfetch.hub_error_to_fail(hfe.OfflineModeIsEnabled("off")).error_type
        == "network_unavailable"
    )
    assert hubfetch.hub_error_to_fail(ConnectionError("x")).error_type == "network_unavailable"


def test_adapter_qwen3_5_matches_real_snapshot_tensor_layout():
    """실제 Qwen3.5 스냅숏(㉠ 2026-11-06 이 기계 캐시에서 읽은 텐서 이름 꼴)의 나눔 — 텍스트 몸통만 남고 rename 으로 텍스트 클래스의 키가 됨."""
    ad = adapters.get("qwen3_5")
    assert ad is not None and ad.model_types == ("qwen3_5",) and ad.text_config_key == "text_config"
    names = {
        "model.language_model.embed_tokens.weight": "model.embed_tokens.weight",
        "model.language_model.layers.0.linear_attn.A_log": "model.layers.0.linear_attn.A_log",
        "model.language_model.norm.weight": "model.norm.weight",
        "lm_head.weight": "lm_head.weight",
    }
    for src, dst in names.items():
        assert not ad.is_dropped(src) and ad.renamed(src) == dst
    for dropped in (
        "model.visual.blocks.0.attn.qkv.weight",
        "mtp.fc.weight",
        "mtp.layers.0.mlp.up_proj.weight",
        "mtp.pre_fc_norm_hidden.weight",
    ):
        assert ad.is_dropped(dropped), dropped
    # 계열 이름이 아니라 등록 이름으로 고름 — 같은 표에 둘 다 있고 서로 다른 구조 표지를 받음
    assert adapters.get("qwen3").model_types != ad.model_types


# ── 봉인 예외 D2-0675 — 지시 모델·③-a 통과면 기준 손실 범위는 기록만 ─────────────
def _rt(ratio: float, diff: float | None = 0.0, *, exempt: bool = False) -> dict:
    from pmodel_ckpt import probes

    r = {
        "probes": probes.PROBES_VERSION,
        "tol_ref": probes.TOL_REF if diff is not None else None,
        "max_ref_diff": diff,
        "reload_exact": True,
        "nll_ratio": ratio,
    }
    if exempt:
        r[probes.NLL_EXEMPT_KEY] = probes.NLL_EXEMPT_REASON
    return r


def _gate(rt: dict, kind: str | None) -> dict:
    meta = {
        "declaration": {"arch": "gemma4_unified", "license": "Apache-2.0"},
        "text_body": {"params_text": 1000},
        "roundtrip": rt,
    }
    return gate.build_gate(
        name="n",
        use="candidate",
        meta=meta,
        receipt={"card": {"license": "apache-2.0"}},
        gpus=1,
        gpu_memory_gb=1,
        headroom_share=0.1,
        saving="none",
        allowed_licenses=ALLOWED,
        kind=kind,
    )


def test_d2_0675_nll_exempt_rule():
    from pmodel_ckpt import probes

    assert probes.nll_exempt("instruct", 0.0, probes.TOL_REF) is True
    assert probes.nll_exempt("instruct", probes.TOL_REF, probes.TOL_REF) is True
    assert probes.nll_exempt("instruct", 2 * probes.TOL_REF, probes.TOL_REF) is False  # ③-a 실패
    assert probes.nll_exempt("instruct", None, probes.TOL_REF) is False  # ③-a 안 함(스냅숏 없음)
    assert probes.nll_exempt("instruct", 0.0, None) is False
    assert probes.nll_exempt("base", 0.0, probes.TOL_REF) is False  # 기반 모델
    assert probes.nll_exempt("random_init", 0.0, probes.TOL_REF) is False
    assert probes.nll_exempt(None, 0.0, probes.TOL_REF) is False
    assert probes.nll_exempt("instruct", True, probes.TOL_REF) is False  # bool 은 수가 아님


def test_d2_0675_gate_roundtrip_cell():
    from pmodel_ckpt import probes

    def rt_cell(g: dict) -> dict:
        return next(c for c in g["cells"] if c["cell"] == "roundtrip")

    g = _gate(_rt(1.51, exempt=True), "instruct")
    c = rt_cell(g)
    assert c["ok"] is True and g["pass"] is True
    assert c["values"][probes.NLL_EXEMPT_KEY] == probes.NLL_EXEMPT_REASON
    assert c["values"]["nll_ratio"] == 1.51
    # 사유 칸이 있어도 기반 모델이면 실패 그대로
    assert rt_cell(_gate(_rt(1.51, exempt=True), "base"))["ok"] is False
    # 사유 칸이 없으면 지시 모델도 실패 그대로(반입이 판정에서 빼지 않은 기록)
    assert rt_cell(_gate(_rt(1.51), "instruct"))["ok"] is False
    # ③-a 실패 기록이면 사유 칸이 있어도 실패
    assert rt_cell(_gate(_rt(1.51, 0.5, exempt=True), "instruct"))["ok"] is False
    # 범위 안 기록은 사유 칸 없음 — 칸 값 꼴이 판 2 와 같음(바이트 불변)
    c = rt_cell(_gate(_rt(0.2), "instruct"))
    assert c["ok"] is True and set(c["values"]) == {"reload_exact", "nll_ratio", "nll_ratio_max"}
    assert _gate(_rt(0.2), "instruct") == _gate(_rt(0.2), None)


def test_d2_0675_meta_shape_optional_reason_key():
    from pmodel_ckpt import probes, verify

    assert verify.optional_key_problems({"roundtrip": _rt(0.2)}) == []
    assert verify.optional_key_problems({"roundtrip": _rt(1.51, exempt=True)}) == []
    bad = [
        _rt(0.2, exempt=True),  # 범위 안인데 사유 칸
        _rt(1.51, 0.5, exempt=True),  # ③-a 실패인데 사유 칸
        _rt(1.51, None, exempt=True),  # ③-a 를 안 함(무작위 초기화)
        {**_rt(1.51), probes.NLL_EXEMPT_KEY: "다른 글"},
        {**_rt(1.51), "other": 1},
    ]
    for r in bad:
        assert verify.optional_key_problems({"roundtrip": r}), r
