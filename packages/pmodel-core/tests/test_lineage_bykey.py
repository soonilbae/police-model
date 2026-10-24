# SPDX-License-Identifier: Apache-2.0
"""선택 산출물(R1)·선택 parent(R2)·source_entry 새 키(R3, docs/tools/spine.md §4)와 캐시 키 포인터(설계 §6.3·§7 `_index/by-key`).

선언은 분야 중립 합성 tool.toml 로 시험한다(도구 이름 demo, 어댑터 a1·a2·a3, 역할 base·doc·pair).
"""

from __future__ import annotations

import ast
import importlib
import inspect
import json
import shutil
import sys
from pathlib import Path

import pytest
from pmodel_core import config as C
from pmodel_core import keyindex as K
from pmodel_core import manifest as M
from pmodel_core import spec as S
from pmodel_core.errors import ConfigError

ROOT = Path(__file__).resolve().parents[3]

TOOL = """
[tool]
name = "demo"
[adapters]
known = ["a1", "a2", "a3"]
with_doc = ["a1", "a2"]
with_pair = ["a2", "a3"]
[parameters]
adapter = { type = "string", enum = ["a1", "a2", "a3"] }

[[produces]]
type = "raw_files"
role = "base"
parents = []

[[produces]]
type = "text_jsonl"
role = "doc"
optional = true
when = { adapter_in = "with_doc" }
parents = [{ role = "base", from = "base", carries_rights = true }]

[[produces]]
type = "qa_jsonl"
role = "pair"
optional = true
when = { adapter_in = "with_pair" }
parents = [
  { role = "base", from = "base", carries_rights = true },
  { role = "doc", from = "doc", carries_rights = true, optional = true },
]
"""
CID_B = "merkle:sha256:" + "b" * 64
CID_D = "merkle:sha256:" + "d" * 64


def _tool(tmp_path: Path, text: str = TOOL) -> S.ToolDecl:
    p = tmp_path / "tool.toml"
    p.write_text(text, encoding="utf-8")
    return S.load_tool(p, S.default_registry())


# ── R1 선택 산출물 ───────────────────────────────────────────────────────────


def test_optional_produce_roles_by_adapter(tmp_path):
    d = _tool(tmp_path)
    assert d.problems == () and d.unregistered == {}
    assert d.roles_for({"adapter": "a1"}) == ["base", "doc"]
    assert d.roles_for({"adapter": "a2"}) == ["base", "doc", "pair"]
    assert d.roles_for({"adapter": "a3"}) == ["base", "pair"]


def test_unregistered_adapter_or_missing_param_raises(tmp_path):
    d = _tool(tmp_path)
    with pytest.raises(
        ValueError, match=r"어느 목록에도 없다 — 등록된 이름만 쓴다\(등록된 이름: a1, a2, a3\)"
    ):
        d.roles_for({"adapter": "zz"})
    with pytest.raises(
        ValueError,
        match="파라미터 'adapter' 가 없다.* — sources.toml 의 그 원천 항목에 adapter 를 적는다",
    ):
        d.roles_for({})


def test_check_produced_missing_listed_role_fails(tmp_path):
    d = _tool(tmp_path)
    assert d.check_produced({"adapter": "a2"}, ["base", "doc", "pair"]) == []
    probs = d.check_produced({"adapter": "a2"}, ["base", "doc"])
    assert len(probs) == 1 and "'pair'" in probs[0] and "with_pair" in probs[0], probs
    probs = d.check_produced({"adapter": "a1"}, ["base", "doc", "pair"])
    assert len(probs) == 1 and "생기지 않아야 할 역할 'pair'" in probs[0], probs
    # 다음 행동(ux m10): 사용자가 값을 고칠 일이 아니라 도구 결함 — status.json 과 함께 도구 관리자에게
    probs += d.check_produced({"adapter": "a2"}, ["base", "doc"])
    assert all(p.endswith(S.TOOL_DEFECT) and "status.json" in S.TOOL_DEFECT for p in probs), probs


W = 'optional = true\nwhen = { adapter_in = "with_doc" }'


@pytest.mark.parametrize(
    ("replacement", "needle"),
    [
        ("optional = true", "optional = true 인데 when 이 없다"),
        ('when = { adapter_in = "with_doc" }', "when 이 있는데 optional = true 가 아니다"),
        ('optional = true\nwhen = { adapter_in = "with_doc", also = 1 }', "when 은"),
        ('optional = true\nwhen = { adapter_in = "with_dc" }', "'with_doc' 인가?"),
    ],
)
def test_optional_when_shape_problems(tmp_path, replacement, needle):
    assert W in TOOL
    d = _tool(tmp_path, TOOL.replace(W, replacement, 1))
    assert any(needle in p for p in d.problems), d.problems


def test_required_parent_from_conditional_role_is_problem(tmp_path):
    """pair(a2·a3) 가 doc(a1·a2) 를 필수 parent 로 두면 a3 에서 parent 가 없다 — 로드 때 잡는다."""
    d = _tool(
        tmp_path,
        TOOL.replace("carries_rights = true, optional = true }", "carries_rights = true }"),
    )
    assert any("필수 parent" in p and "['a3']" in p for p in d.problems), d.problems


def test_optional_parent_from_always_role_is_problem(tmp_path):
    d = _tool(
        tmp_path,
        TOOL.replace(
            '{ role = "base", from = "base", carries_rights = true },\n',
            '{ role = "base", from = "base", carries_rights = true, optional = true },\n',
        ),
    )
    assert any("언제나 생긴다" in p for p in d.problems), d.problems


def test_parent_from_unknown_role_and_typo_key(tmp_path):
    d = _tool(
        tmp_path,
        TOOL.replace(
            '{ role = "doc", from = "doc",', '{ role = "doc", from = "dco", optinal = true,'
        ),
    )
    joined = "\n".join(d.problems)
    assert (
        "from 이 [[produces]]·[[consumes]] 의 역할이 아니다" in joined
        and "'optional' 인가?" in joined
    ), joined
    with pytest.raises(ConfigError, match="도구 선언 문제"):
        S.load_tool(tmp_path / "tool.toml", strict=True)


def test_unregistered_names_reported_apart_from_problems(tmp_path):
    d = _tool(
        tmp_path,
        TOOL.replace('with_pair = ["a2", "a3"]', 'with_pair = ["a2", "a3", "a4"]').replace(
            'known = ["a1", "a2", "a3"]', 'known = ["a1", "a2", "a3", "a4"]'
        ),
    )
    assert d.problems == () and d.unregistered == {"with_pair": ("a4",)}


def test_run_outputs_must_equal_produced_roles(tmp_path):
    d = _tool(tmp_path)
    w = dict(recipe="recipes/x/recipe.yaml", stage="build", run_id="r1")
    assert (
        C.check_run_outputs(d, {"adapter": "a3"}, {"base": "x-base", "pair": "x-pair"}, **w) == []
    )
    miss = C.check_run_outputs(d, {"adapter": "a2"}, {"base": "x-base", "doc": "x-doc"}, **w)
    assert len(miss) == 1 and "outputs 에 역할 'pair' 가 없다" in miss[0], miss
    assert (
        miss[0].startswith("recipes/x/recipe.yaml stages.build 의 run r1: ")
        and "`pair: <산출물 이름>`" in miss[0]
    ), miss
    hinted = C.check_run_outputs(
        d, {"adapter": "a2", "source": "src_one"}, {"base": "x-base", "doc": "x-doc"}, **w
    )
    assert "`pair: src-one-pair`" in hinted[0] and "원천 키의 `_`→`-`" in hinted[0], hinted
    extra = C.check_run_outputs(
        d, {"adapter": "a1"}, {"base": "x-base", "doc": "x-doc", "pair": "x-pair"}, **w
    )
    assert len(extra) == 1 and "생기지 않는다" in extra[0], extra
    alien = C.check_run_outputs(
        d, {"adapter": "a3"}, {"base": "x-base", "pair": "x-pair", "other": "x-o"}, **w
    )
    assert len(alien) == 1 and "[[produces]] 역할이 아니다" in alien[0], alien
    bad = C.check_run_outputs(d, {"adapter": "a3"}, {"base": "x_base", "pair": "x-pair"}, **w)
    assert len(bad) == 1 and "outputs.base" in bad[0], bad


def test_run_outputs_location_has_no_default():
    """어느 파일·단계·run 인지 빠뜨리면 TypeError — 「run ?」 문구가 다시 생기지 않게(ux m10)."""
    sig = inspect.signature(C.check_run_outputs)
    for k in ("recipe", "stage", "run_id"):
        assert sig.parameters[k].default is inspect.Parameter.empty, k


# ── R2 선택 parent ─────────────────────────────────────────────────────────


def test_parents_for_optional_parent_present_or_absent(tmp_path):
    d = _tool(tmp_path)
    both = d.parents_for("pair", {"base": CID_B, "doc": CID_D})
    assert both == [{"role": "base", "content_id": CID_B}, {"role": "doc", "content_id": CID_D}]
    assert d.parents_for("pair", {"base": CID_B}) == [{"role": "base", "content_id": CID_B}]
    with pytest.raises(ValueError, match="필수 parent 가 없다: base"):
        d.parents_for("pair", {"doc": CID_D})


# ── R3 source_entry 의 새 키 ─────────────────────────────────────────────────

SOURCES = """
schema_version = 1
actions = ["download", "store", "train", "evaluate", "rag_index", "serve_output", "distribute", "serve_passage", "cross_border_process", "release_weights"]
[plain]
adapter = "a1"
location = ["d1/*.json"]
store = "allow"
train = "poc_only"
pending_human_decision = false
basis = ["D2-0000"]
id_fields = [{ doc_kind = "k", field = "f", nullable = false }]
[paired]
adapter = "a2"
location = ["d2/*.json"]
store = "allow"
pending_human_decision = true
basis = "D2-0000"
origin_method = "unknown"
qa_id_fields = [{ subset = "all", field = "id", nullable = false }]
out_of_scope_subsets = ["s9"]
"""


def _sources(tmp_path: Path, text: str = SOURCES) -> C.SourceRegistry:
    p = tmp_path / "sources.toml"
    p.write_text(text, encoding="utf-8")
    return C.load_sources(p)


def test_source_entry_new_keys_passed_through_when_present(tmp_path):
    reg = _sources(tmp_path)
    assert reg.problems == ()
    p, origin = C.source_entry_params(reg, "paired")
    assert p["origin_method"] == "unknown"
    assert p["qa_id_fields"] == [{"subset": "all", "field": "id", "nullable": False}]
    assert p["out_of_scope_subsets"] == ["s9"]
    assert set(origin) == set(p) and set(origin.values()) == {"recipe"}
    q, _ = C.source_entry_params(reg, "plain")
    assert not {"origin_method", "qa_id_fields", "out_of_scope_subsets"} & set(q)
    assert q == {
        "source": "plain",
        "adapter": "a1",
        "inputs": ["d1/*.json"],
        "id_fields": [{"doc_kind": "k", "field": "f", "nullable": False}],
        "rights": {"store": "allow", "train": "poc_only"},
    }
    p["qa_id_fields"].append("x")  # 돌려준 값을 고쳐도 레지스트리는 그대로
    assert C.source_entry_params(reg, "paired")[0]["qa_id_fields"] == [
        {"subset": "all", "field": "id", "nullable": False}
    ]
    assert C.source_review(reg, "paired") == {
        "source": "paired",
        "pending_human_decision": True,
        "basis": "D2-0000",
    }


def test_source_entry_unknown_key_and_bad_values_caught_at_load(tmp_path):
    reg = _sources(
        tmp_path,
        SOURCES.replace("qa_id_fields =", "qa_id_field =")
        .replace('train = "poc_only"', 'train = "yes"')
        .replace("pending_human_decision = false\n", ""),
    )
    joined = "\n".join(reg.problems)
    assert "'qa_id_field'" in joined and "'qa_id_fields' 의 오타인가?" in joined, joined
    assert "train = 'yes'" in joined and "pending_human_decision" in joined, joined
    assert "권리를 사람이 확정했으면 false, 아니면 true, 근거는 basis" in joined, (
        joined
    )  # 다음 행동(ux m10)
    with pytest.raises(ConfigError, match="원천 레지스트리 문제"):
        C.load_sources(tmp_path / "sources.toml", strict=True)
    with pytest.raises(ConfigError, match="적히지 않은 원천"):
        reg.entry("nope")


LLM_ENTRY = """
[gen]
adapter = "a3"
location = ["d3/*.json"]
store = "allow"
pending_human_decision = true
basis = "D2-0000"
origin_method = "llm_permitted"
origin_model = "m-1"
"""


def test_source_entry_origin_model_passed_through_only_when_present(tmp_path):
    # 계약 판 6(D2-0072 ①): 원천 항목 origin_model → 같은 이름의 도구 파라미터, 없으면 키 자체를 넣지 않는다.
    reg = _sources(tmp_path, SOURCES + LLM_ENTRY)
    assert reg.problems == (), reg.problems
    p, origin = C.source_entry_params(reg, "gen")
    assert (
        p["origin_method"] == "llm_permitted"
        and p["origin_model"] == "m-1"
        and origin["origin_model"] == "recipe"
    )
    assert (
        "origin_model" not in C.source_entry_params(reg, "paired")[0]
    )  # origin_method = unknown, origin_model 없음
    assert "origin_model" not in C.source_entry_params(reg, "plain")[0]


def test_source_entry_origin_model_typo_and_pairing_caught_at_load(tmp_path):
    joined = "\n".join(
        _sources(tmp_path, SOURCES + LLM_ENTRY.replace("origin_model =", "origin_modle =")).problems
    )
    assert "'origin_modle'" in joined and "'origin_model' 의 오타인가?" in joined, (
        joined
    )  # 모르는 키는 여전히 거부
    assert "origin_method = llm_permitted 인데 origin_model 이 없다" in joined, joined
    joined = "\n".join(
        _sources(tmp_path, SOURCES + LLM_ENTRY.replace('"llm_permitted"', '"human"')).problems
    )
    assert (
        "origin_model 은 origin_method = llm_permitted(필수)·llm_prohibited(선택) 일 때만 적는다(지금 origin_method: human)"
        in joined
    ), joined
    # origin_method 가 없으면 「없음」 — 파이썬 None·따옴표를 사람에게 보이지 않는다(ux 재점검 2026-10-16)
    joined = "\n".join(
        _sources(
            tmp_path, SOURCES + LLM_ENTRY.replace('origin_method = "llm_permitted"\n', "")
        ).problems
    )
    assert (
        "(지금 origin_method: 없음) — 그 원천 항목에서 origin_model 을 지우거나 origin_method 를 확인한다"
        in joined
    ), joined
    assert "None" not in joined and "'llm_permitted'" not in joined, joined
    joined = "\n".join(_sources(tmp_path, SOURCES + LLM_ENTRY.replace('"m-1"', '""')).problems)
    assert "origin_model 은 비어 있지 않은 문자열" in joined, joined


# ── 저장소에 실린 선언이 로드 때 깨끗한가 ─────────────────────────────────────


@pytest.mark.parametrize(
    "path", sorted(ROOT.glob("tools/*/tool.toml")), ids=lambda p: p.parent.name
)
def test_shipped_tool_declaration_loads_clean(path):
    d = S.load_tool(path, S.load_types(strict=True), strict=True)
    assert d.produces


@pytest.mark.parametrize(
    "path", sorted(ROOT.glob("recipes/*/sources.toml")), ids=lambda p: p.parent.name
)
def test_shipped_sources_load_clean(path):
    reg = C.load_sources(path, strict=True)
    for key in reg.entries:
        C.source_entry_params(reg, key)
        C.source_review(reg, key)


# ── 캐시 키 포인터 _index/by-key ──────────────────────────────────────────────

K1 = "sha256:" + "1" * 64
K2 = "sha256:" + "2" * 64


def _commit(out: Path, name: str, text: str, key: str) -> Path:
    w = M.ArtifactWriter(out, tool="demo", name=name)
    (w.path / "data.txt").write_text(text, encoding="utf-8")
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": "text_jsonl",
            "provenance_class": "derived",
            "parents": [],
            "producer": {
                "tool": "demo",
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash({}),
            "resolved_config": None,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": {},
            "measures": None,
        }
    )


def _scan_only(out: Path, name: str, key: str) -> Path | None:
    """포인터 없이 manifest 만 훑는 조회(고치기 전 도구 쪽 동작)."""
    for child in sorted((out / "demo" / name).iterdir()):
        m = M.read_manifest(child) if child.is_dir() else None
        if m and m.get("derivation_key") == key:
            return child
    return None


def test_bykey_second_key_hits_same_content(tmp_path):
    """도구 코드가 바뀐 실행(K2)이 같은 내용을 내면 commit 은 K1 의 자리를 돌려준다. 포인터가 K2 → 그 자리를 잇는다."""
    out = tmp_path / "out"
    a = _commit(out, "demo-a", "same", K1)
    K.record(out, K1, a)
    b = _commit(out, "demo-a", "same", K2)
    assert b == a and M.read_manifest(b)["derivation_key"] == K1
    assert (
        _scan_only(out, "demo-a", K2) is None
    )  # 포인터가 없으면 매번 다시 만든다(회차 2 ux 막힘 b)
    K.record(out, K2, b)
    hit, how = K.lookup(out, K2, tool="demo", name="demo-a")
    assert hit == a and how == K.FOUND_INDEX == "키 색인(output/_index)에서 찾음"
    doc = json.loads(K.pointer_path(out, K2).read_text(encoding="utf-8"))
    assert doc == {
        "content_id": M.read_manifest(a)["content_id"],
        "derivation_key": K2,
        "path": a.relative_to(out).as_posix(),
    }
    assert not Path(doc["path"]).is_absolute()


def test_bykey_dangling_pointer_ignored(tmp_path):
    out = tmp_path / "out"
    a = _commit(out, "demo-a", "x", K1)
    K.record(out, K2, a)
    shutil.rmtree(a)  # 은퇴
    hit, why = K.lookup(out, K2, tool="demo", name="demo-a")
    assert hit is None and why == K.MISS_RETIRED == "색인이 가리키던 산출물이 은퇴됨 — 새로 만듦"


@pytest.mark.parametrize("bad", ["broken", "other_key", "other_name", "other_cid"])
def test_bykey_mismatched_pointer_ignored(tmp_path, bad):
    out = tmp_path / "out"
    a = _commit(out, "demo-a", "x", K1)
    _commit(
        out, "demo-b", "x", K1
    )  # 같은 내용을 다른 이름으로 — 포인터는 demo-a 를 가리키므로 demo-b 조회는 적중이 아니다
    p = K.record(out, K2, a)
    doc = json.loads(p.read_text(encoding="utf-8"))
    if bad == "broken":
        p.write_text("{not json", encoding="utf-8")
    elif bad == "other_key":
        doc["derivation_key"] = K1
        p.write_text(json.dumps(doc), encoding="utf-8")
    elif bad == "other_cid":
        doc["content_id"] = "merkle:sha256:" + doc["content_id"][14:26] + "f" * 52
        p.write_text(json.dumps(doc), encoding="utf-8")
    name = "demo-b" if bad == "other_name" else "demo-a"
    hit, why = K.check_pointer(out, K2, tool="demo", name=name)
    assert hit is None and why, why


def test_bykey_index_deleted_regenerates_from_manifest(tmp_path):
    out = tmp_path / "out"
    a = _commit(out, "demo-a", "x", K1)
    K.record(out, K1, a)
    K.record(out, K2, a)
    shutil.rmtree(out / K.INDEX_DIR)
    hit, how = K.lookup(out, K1, tool="demo", name="demo-a")
    assert hit == a and how == K.FOUND_SCAN == "산출물 목록을 훑어 찾음 — 색인을 다시 적음(정상)"
    assert K.check_pointer(out, K1, tool="demo", name="demo-a")[0] == a  # 다시 적혔다
    assert K.lookup(out, K2, tool="demo", name="demo-a") == (
        None,
        K.MISS_NONE,
    )  # 포인터로만 있던 키는 한 번 다시 만든다


def test_bykey_record_rejects_incomplete_or_outside(tmp_path):
    out = tmp_path / "out"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    with pytest.raises(M.ManifestError, match="manifest 없음"):
        K.record(out, K1, w.path)
    a = _commit(tmp_path / "elsewhere", "demo-a", "x", K1)
    with pytest.raises(M.ManifestError, match="output_dir 밖"):
        K.record(out, K1, a)
    with pytest.raises(M.ManifestError, match="derivation_key 형식"):
        K.pointer_path(out, "md5:abc")


def test_keyindex_is_vendorable_next_to_manifest(tmp_path):
    """stdlib + 같은 패키지 manifest 상대 import 뿐 — 도구 _vendor/ 에 나란히 복사하면 그대로 돈다."""
    src = Path(K.__file__)
    std = set(sys.stdlib_module_names) | {"__future__"}
    for node in ast.walk(ast.parse(src.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            assert all(a.name.split(".")[0] in std for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert (node.level == 1 and node.module == "manifest") or (
                node.level == 0 and node.module.split(".")[0] in std
            ), ast.dump(node)
    vend = tmp_path / "vpkg" / "_vendor"
    vend.mkdir(parents=True)
    (tmp_path / "vpkg" / "__init__.py").write_text("")
    (vend / "__init__.py").write_text("")
    shutil.copy(M.__file__, vend / "manifest.py")
    shutil.copy(src, vend / "keyindex.py")
    sys.path.insert(0, str(tmp_path))
    try:
        vk = importlib.import_module("vpkg._vendor.keyindex")
        vm = importlib.import_module("vpkg._vendor.manifest")
        out = tmp_path / "out"
        w = vm.ArtifactWriter(out, tool="demo", name="demo-a")
        (w.path / "d.txt").write_text("v", encoding="utf-8")
        a = w.commit(
            {
                "contract_version": 1,
                "resumed_from": None,
                "derivation_key": K1,
                "name": "demo-a",
                "type": "t",
                "provenance_class": "derived",
                "parents": [],
                "producer": {
                    "tool": "demo",
                    "tool_version": "0.1.0",
                    "engine": None,
                    "engine_versions": None,
                    "image_digest": None,
                    "git_sha": None,
                },
                "params_hash": vm.params_hash({}),
                "resolved_config": None,
                "tokenizer_line": None,
                "chat_line": None,
                "rights": {},
                "measures": None,
            }
        )
        vk.record(out, K2, a)
        assert vk.lookup(out, K2, tool="demo", name="demo-a") == (a, vk.FOUND_INDEX)
    finally:
        sys.path.remove(str(tmp_path))
        for m in [m for m in sys.modules if m.startswith("vpkg")]:
            del sys.modules[m]
