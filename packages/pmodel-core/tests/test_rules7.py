# SPDX-License-Identifier: Apache-2.0
"""규칙 판 7 — 생산자 계약 판 7 이 spine 에 요구한 것(docs/tools/spine.md §4 R4~R9, 문안 정본 docs/tools/ingest.md §12).

R4 권리 행위 10개·규칙 판 7, R5 원천 항목 새 키(run 이 쓸 때만), R6 enabled_by 의 실행 값 둘, R7 표본 산출물 차단,
R8 본문 선택 키 source_inventory, R9 provenance 등급·provenance_rule. 선언은 분야 중립 합성 입력(도구 demo, 어댑터 a1·a2).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pmodel_core import config as C
from pmodel_core import manifest as M
from pmodel_core import spec as S
from pmodel_core.errors import ConfigError

ACTIONS10 = [
    "download",
    "store",
    "train",
    "evaluate",
    "rag_index",
    "serve_output",
    "distribute",
    "serve_passage",
    "cross_border_process",
    "release_weights",
]
HEX = "a" * 64


def _body(**over) -> dict:
    b = {
        "tool": "demo",
        "tool_version": "0.1.0",
        "role": "out",
        "command": "build",
        "contract_version": 1,
        "parents_in_run": {},
        "params": {"x": 1},
        "params_hash_excludes": [],
    }
    b.update(over)
    return b


def _fields(body: dict | None, **over) -> dict:
    f = {
        "contract_version": 1,
        "resumed_from": None,
        "derivation_key": "sha256:" + "1" * 64,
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
        "params_hash": M.params_hash(body["params"] if body else {}),
        "resolved_config": M.RESOLVED_CONFIG_NAME if body else None,
        "tokenizer_line": None,
        "chat_line": None,
        "rights": {},
        "measures": None,
    }
    f.update(over)
    return f


def _commit(out: Path, body: dict | None, data: str = "내용\n", **over) -> Path:
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    (w.path / "data.txt").write_text(data, encoding="utf-8")
    if body is not None:
        M.write_resolved_config(w.path, body=body)
    return w.commit(_fields(body, **over))


# ── R4 권리 행위 10개 · 규칙 판 7 ───────────────────────────────────────────────


def test_r4_ten_actions_in_order():
    assert list(M.RIGHT_ACTIONS) == ACTIONS10
    assert M.MANIFEST_RULES_VERSION == 7


@pytest.mark.parametrize("action", ACTIONS10[-3:])
def test_r4_new_actions_accepted_in_manifest(tmp_path, action):
    d = _commit(tmp_path / "o", _body(), rights={action: "deny"})
    assert M.validate_manifest(M.read_manifest(d), d) == []


def test_r4_sources_actions_must_be_ten(tmp_path):
    p = tmp_path / "sources.toml"
    p.write_text(
        'schema_version = 1\nactions = ["download", "store", "train", "evaluate", "rag_index", '
        '"serve_output", "distribute"]\n',
        encoding="utf-8",
    )
    probs = C.load_sources(p).problems
    assert len(probs) == 1 and "행위 10개" in probs[0], probs
    p.write_text(
        f"schema_version = 1\nactions = {ACTIONS10!r}\n".replace("'", '"'), encoding="utf-8"
    )
    assert C.load_sources(p).problems == ()


def test_r4_rules6_artifact_reported_separately(tmp_path, monkeypatch):
    """판 6 산출물은 「규칙 판 6 으로 만든」으로 따로 보고 — 다시 만들거나 은퇴."""
    monkeypatch.setattr(M, "MANIFEST_RULES_VERSION", 6)
    d = _commit(tmp_path / "o", _body())
    monkeypatch.setattr(M, "MANIFEST_RULES_VERSION", 7)
    probs = M.validate_manifest(M.read_manifest(d), d)
    assert any(
        "규칙 판 6 으로 만든 resolved_config" in p and "다시 만들거나 은퇴" in p for p in probs
    ), probs
    assert not any("rights" in p for p in probs), probs  # 옛 행위 7개 키도 판정 거리 아님


# ── R9 provenance 등급 · provenance_rule ───────────────────────────────────────


def test_r9_provenance_classes_nine():
    assert M.PROVENANCE_CLASSES == (
        "human",
        "derived",
        "synthetic",
        "llm_permitted",
        "llm_assisted",
        "llm_prohibited",
        "unknown",
        "machine_noise",
        "mixed",
    )


@pytest.mark.parametrize("cls", ["mixed", "llm_prohibited", "machine_noise"])
def test_r9_new_classes_accepted(tmp_path, cls):
    d = _commit(tmp_path / "o", _body(), provenance_class=cls)
    assert M.read_manifest(d)["provenance_class"] == cls


def test_r9_unknown_class_rejected(tmp_path):
    with pytest.raises(M.ManifestError, match="provenance_class"):
        _commit(tmp_path / "o", _body(), provenance_class="mostly_human")


TOOL = """
[tool]
name = "demo"
[adapters]
known = ["a1", "a2"]
with_rec = ["a2"]
[parameters]
adapter = { type = "string", enum = ["a1", "a2"] }
source = { type = "string" }
{extra_param}
[[produces]]
type = "text_jsonl"
role = "doc"
{rule}
parents = []

[[produces]]
type = "qa_jsonl"
role = "rec"
optional = true
when = { adapter_in = "with_rec" }
parents = [{ role = "doc", from = "doc", carries_rights = true }]
"""


def _tool(tmp_path: Path, rule: str = "", extra_param: str = "") -> S.ToolDecl:
    p = tmp_path / "tool.toml"
    p.write_text(
        TOOL.replace("{rule}", rule).replace("{extra_param}", extra_param), encoding="utf-8"
    )
    return S.load_tool(p, S.load_types(strict=True))


def test_r9_provenance_rule_default_static_and_record_origin(tmp_path):
    d = _tool(tmp_path)
    assert d.problems == () and [p.provenance_rule for p in d.produces] == ["static", "static"]
    d = _tool(tmp_path, rule='provenance_rule = "record_origin"')
    assert d.problems == () and d.produce("doc").provenance_rule == "record_origin"


def test_r9_provenance_rule_unknown_rejected(tmp_path):
    d = _tool(tmp_path, rule='provenance_rule = "per_record"')
    assert len(d.problems) == 1 and "provenance_rule = 'per_record'" in d.problems[0], d.problems
    with pytest.raises(ConfigError, match="provenance_rule"):
        S.load_tool(tmp_path / "tool.toml", strict=True)


# ── R8 source_inventory ────────────────────────────────────────────────────────

INV = {
    "digest": "sha256:" + HEX,
    "files": 3,
    "bytes": 120,
    "sidecars": [{"path": "d/_intake/members.tsv", "sha256": HEX}],
}


def test_r8_source_inventory_accepted_and_in_key():
    assert M.check_resolved_body(_body(source_inventory=INV)) == []
    a = M.resolved_config_sha256(body=_body(source_inventory=INV))
    b = M.resolved_config_sha256(body=_body(source_inventory=dict(INV, files=4)))
    assert (
        a != b != M.resolved_config_sha256(body=_body())
    )  # 원천 목록이 바뀌면 캐시 키(본문 digest)가 바뀐다


@pytest.mark.parametrize(
    "bad, want",
    [
        ({k: v for k, v in INV.items() if k != "bytes"}, "넷이어야 한다"),
        (dict(INV, extra=1), "넷이어야 한다"),
        (dict(INV, digest=HEX), "digest: sha256:<64 hex>"),
        (dict(INV, files=-1), "files: 0 이상 정수"),
        (dict(INV, bytes=True), "bytes: 0 이상 정수"),
        (dict(INV, sidecars={"p": HEX}), "sidecars: 목록"),
        (dict(INV, sidecars=[{"path": "x", "sha256": "sha256:" + HEX}]), "sidecars[0]"),
        (
            dict(INV, sidecars=[{"path": "x", "sha256": HEX}, {"path": "x", "sha256": HEX}]),
            "같은 path 가 두 번",
        ),
    ],
)
def test_r8_source_inventory_shape_rejected(bad, want):
    probs = M.check_resolved_body(_body(source_inventory=bad))
    assert any(want in p for p in probs), probs
    with pytest.raises(M.ManifestError, match="source_inventory"):
        M.render_resolved_config(body=_body(source_inventory=bad))


# ── R7 표본 산출물 ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "params, want",
    [
        ({"x": 1}, False),
        ({"x": 1, "sample": None}, False),
        ({"sample": {"files": 1}}, True),
        ({"limit": 10}, True),
        ({"sample": {"fraction": 0.1}, "limit": None}, True),
    ],
)
def test_r7_is_sample_artifact(tmp_path, params, want):
    d = _commit(tmp_path / "o", _body(params=params))
    m = M.read_manifest(d)
    assert M.is_sample_artifact(m, d) is want
    assert (C.promotion_problems(d) != []) is want
    prob = M.sample_input_problem(m, d, consumer_is_sample=False)
    assert (prob is not None) is want
    assert M.sample_input_problem(m, d, consumer_is_sample=True) is None  # 표본 실행끼리는 허용


def test_r7_no_resolved_config_is_not_sample(tmp_path):
    d = _commit(tmp_path / "o", None)
    assert M.is_sample_artifact(M.read_manifest(d), d) is False and C.promotion_problems(d) == []


def test_r7_unreadable_resolved_config_is_not_silently_full(tmp_path):
    """판정할 수 없으면 「표본 아님」으로 치지 않는다 — 승격을 막고 이유를 적는다."""
    d = _commit(tmp_path / "o", _body(params={"sample": {"files": 1}}))
    (d / M.RESOLVED_CONFIG_NAME).chmod(0o644)
    (d / M.RESOLVED_CONFIG_NAME).write_text("깨짐\n", encoding="utf-8")
    with pytest.raises(M.ManifestError):
        M.is_sample_artifact(M.read_manifest(d), d)
    probs = C.promotion_problems(d)
    assert len(probs) == 1 and "판정하지 못했다 — 받지 않는다" in probs[0], probs
    assert C.promotion_problems(tmp_path / "nowhere")[0].startswith("manifest 가 없다")


def test_r7_input_is_sample_error_contract(tmp_path):
    assert (M.INPUT_IS_SAMPLE, M.INPUT_IS_SAMPLE_CLASS, M.INPUT_IS_SAMPLE_EXIT) == (
        "input_is_sample",
        "input",
        2,
    )
    msg = M.input_is_sample_message("src-raw")
    assert msg.startswith(
        "입력 `src-raw` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다."
    )
    assert "이 명령에도 같은 `--sample` 을 붙입니다" in msg
    d = _commit(tmp_path / "o", _body(params={"sample": {"files": 1}}))
    assert M.sample_input_problem(
        M.read_manifest(d), d, consumer_is_sample=False
    ) == M.input_is_sample_message("demo-a")
    assert "승격 사건을 받지 않는다" in C.promotion_problems(d)[0]


def test_r7_extrapolation_alerts():
    sm = {
        "demo.extrapolated_full": {
            "basis": "bytes_linear",
            "wall_seconds": 100.0,
            "peak_rss_mb": 50,
        }
    }
    assert (
        C.extrapolation_alerts(
            "demo", sm, {"demo.wall_seconds": 200.0, "demo.peak_rss_mb": 100}, factor=2.0
        )
        == []
    )
    out = C.extrapolation_alerts(
        "demo", sm, {"demo.wall_seconds": 201.0, "demo.peak_rss_mb": 100}, factor=2.0
    )
    assert (
        len(out) == 1
        and out[0].startswith("알림: 전체 실행의 wall_seconds = 201.0")
        and "2배" in out[0]
    ), out
    out = C.extrapolation_alerts("demo", sm, {"demo.wall_seconds": 10}, factor=2.0)
    assert out == ["대조하지 못함: peak_rss_mb — 외삽값 50, 전체 실행 demo.peak_rss_mb = None"], out
    assert C.extrapolation_alerts("demo", {}, {}, factor=2.0)[0].startswith(
        "대조하지 못함: 표본 실행 measures 에 demo.extrapolated_full"
    )
    assert C.extrapolation_alerts("other", sm, {"other.wall_seconds": 1}, factor=2.0)[0].startswith(
        "대조하지 못함"
    )  # 이름 규약 = 도구 이름


# ── R5 원천 항목 새 키(run 이 쓸 때만) ─────────────────────────────────────────

SOURCES = f"""
schema_version = 1
actions = {ACTIONS10!r}
[qa_gen]
adapter = "a2"
location = ["ds/q/data/*.json"]
store = "allow"
pending_human_decision = false
basis = "D2-0000"
origin_method = "llm_assisted"
qa_id_fields = [{{ subset = "all", field = "item.id", nullable = false }}]
[doc_gen]
adapter = "a1"
location = ["ds/d/*.json"]
store = "allow"
pending_human_decision = false
basis = "D2-0000"
origin_method = "llm_assisted"
id_fields = [{{ doc_kind = "k", field = "id", nullable = false }}]
""".replace("'", '"')

REVIEW = 'review = { level = "full", by = "crowd", coverage = ["작업자 선택", "최종 검수"] }\n'
WHERE = dict(recipe="recipes/x/recipe.yaml", stage="register", run_id="r1")


def _reg(tmp_path: Path, extra: str = "", into: str = "qa_gen") -> C.SourceRegistry:
    text = SOURCES.replace(f"[{into}]\n", f"[{into}]\n{extra}", 1)
    p = tmp_path / "sources.toml"
    p.write_text(text, encoding="utf-8")
    return C.load_sources(p)


def _check(tmp_path: Path, extra: str = "", key: str = "qa_gen") -> list[str]:
    reg = _reg(tmp_path, extra, into=key)
    assert reg.problems == (), reg.problems  # 로드 때는 막지 않는다(run 이 쓸 때만)
    params, _ = C.source_entry_params(reg, key)
    return C.check_run_source(_tool(tmp_path), reg, key, params, **WHERE)


def test_r5_passthrough_new_keys(tmp_path):
    extra = (
        REVIEW
        + 'origin_parts = { question = "llm_assisted", context = "human" }\nthird_party_excerpt = ["context"]\n'
        'register_only_subsets = ["s1"]\n'
        f'split_index = {{ path = "ds/q/_intake/members.tsv", sha256 = "{HEX}", key_column = "path", '
        'split_column = "split", split_map = { train = "train", valid = "val" } }\n'
    )
    assert _check(tmp_path, extra) == []
    p, origin = C.source_entry_params(_reg(tmp_path, extra), "qa_gen")
    for k in (
        "review",
        "origin_parts",
        "third_party_excerpt",
        "register_only_subsets",
        "split_index",
    ):
        assert k in p and origin[k] == "recipe", k
    assert p["review"]["coverage"] == ["작업자 선택", "최종 검수"]


def test_r5_review_required_only_for_record_runs_with_model_origin(tmp_path):
    probs = _check(tmp_path)
    assert (
        len(probs) == 1 and "origin_method = llm_assisted 인 원천인데 review 가 없다" in probs[0]
    ), probs
    assert probs[0].startswith("recipes/x/recipe.yaml stages.register 의 run r1: "), probs
    assert (
        'level = "none", by = "unknown", coverage = []' in probs[0]
    )  # 다음 행동(검토 공정이 없을 때의 값)
    assert _check(tmp_path, key="doc_gen") == []  # 문서만 내는 run 은 review 를 싣지 않는다


def test_r5_review_shape(tmp_path):
    probs = _check(tmp_path, 'review = { level = "most", by = "crowd", coverage = [1] }\n')
    joined = "\n".join(probs)
    assert (
        "review.level = 'most' ∉ {none, sampled, full}" in joined
        and "review.coverage 는 문자열 목록" in joined
    ), joined
    assert any(
        "세 키의 표" in p for p in _check(tmp_path, 'review = { level = "full", by = "crowd" }\n')
    )


def test_r5_origin_values_from_types(tmp_path):
    joined = "\n".join(
        _check(
            tmp_path,
            REVIEW + 'origin_parts = { question = "gpt", footnote = "human" }\n'
            'third_party_excerpt = ["context", "page"]\n',
        )
    )
    assert (
        "origin_parts.question = 'gpt' ∉" in joined and "origin_parts 의 키 'footnote' ∉" in joined
    ), joined
    assert "third_party_excerpt 의 ['page'] ∉" in joined, joined
    reg = _reg(tmp_path, "", "doc_gen")
    probs = C.check_run_source(
        _tool(tmp_path),
        reg,
        "doc_gen",
        C.source_entry_params(reg, "doc_gen")[0],
        **WHERE,
        types=S.TypeRegistry(types={}, source="빈 사전", exists=False),
    )
    assert any("닫힌 목록 'origin_method' 가 없다" in p for p in probs), (
        probs
    )  # 사전에 없으면 조용히 통과시키지 않는다


def test_r5_register_only_overlap(tmp_path):
    probs = _check(
        tmp_path, REVIEW + 'register_only_subsets = ["s1", "s2"]\nout_of_scope_subsets = ["s2"]\n'
    )
    assert (
        len(probs) == 1
        and "하위 ['s2'] 가 register_only_subsets 와 out_of_scope_subsets 둘에" in probs[0]
    ), probs


@pytest.mark.parametrize(
    "path, ok",
    [
        ("ds/q/_intake/members.tsv", True),
        ("ds/_intake/members.tsv", True),
        ("ds/q/data/_intake/members.tsv", True),
        ("other/_intake/members.tsv", False),
        ("ds/q/members.tsv", False),
        ("/abs/ds/q/_intake/members.tsv", False),
        ("ds/q/../q/_intake/members.tsv", False),
        ("_intake/members.tsv", False),
    ],
)
def test_r5_split_index_path(tmp_path, path, ok):
    si = (
        f'split_index = {{ path = "{path}", sha256 = "{HEX}", key_column = "path", split_column = "split", '
        'subset_column = "member", split_map = { train = "train" } }\n'
    )
    probs = _check(tmp_path, REVIEW + si)
    assert (probs == []) is ok, probs


def test_r5_split_index_shape(tmp_path):
    joined = "\n".join(
        _check(
            tmp_path,
            REVIEW + 'split_index = { path = "ds/q/_intake/members.tsv", sha256 = "ABC", '
            'key_column = "", split_column = "split", split_map = {} }\n',
        )
    )
    assert (
        "sha256 은 소문자 64 hex" in joined
        and "key_column 는 비어 있지 않은" in joined
        and "split_map 은" in joined
    ), joined
    assert "의 표여야 한다" in "\n".join(
        _check(tmp_path, REVIEW + 'split_index = { path = "x" }\n')
    )


# ── R5 meta_index 꼴 검사(§13.4 ①·§13.10 표·spine.md §4 R5) — 로드 시점 ────

HEX64 = "e00d81f116daed715b62ed520aa0f0dc05ce21411dcafb5d8d309464a6f179d3"
_MI_OK = f'meta_index = {{ path = "policecorpus/data/corpus.sqlite", sha256 = "{HEX64}", source = "kci" }}\n'


def test_r5_meta_index_accepted(tmp_path):
    """올바른 meta_index 는 로드 때 통과하고 source_entry_params 로 옮겨진다."""
    reg = _reg(tmp_path, _MI_OK, into="doc_gen")
    assert reg.problems == ()
    p, origin = C.source_entry_params(reg, "doc_gen")
    assert "meta_index" in p, p
    assert origin["meta_index"] == "recipe"
    mi = p["meta_index"]
    assert mi["path"] == "policecorpus/data/corpus.sqlite"
    assert mi["sha256"] == HEX64
    assert mi["source"] == "kci"


def test_r5_meta_index_shape_rejected(tmp_path):
    """꼴이 틀리면 로드 때 problems 에 올라간다(run 을 쓰지 않아도)."""
    # 키가 모자람
    p = tmp_path / "s_bad.toml"
    p.write_text(
        (tmp_path / "s_bad.toml").parent.parent.__str__(),  # unused, 아래에서 직접 씀
    )
    p = tmp_path / "s_bad.toml"

    def _load(extra: str) -> C.SourceRegistry:
        src = _reg(tmp_path, extra, into="doc_gen")
        return src

    # 키가 모자람(path 빠짐)
    r1 = _load(f'meta_index = {{ sha256 = "{HEX64}", source = "kci" }}\n')
    assert any("세 키의 표" in x for x in r1.problems), r1.problems

    # 여분 키 있음
    r2 = _load(
        f'meta_index = {{ path = "a/b.sqlite", sha256 = "{HEX64}", source = "kci", extra = 1 }}\n'
    )
    assert any("세 키의 표" in x for x in r2.problems), r2.problems

    # sha256 이 짧음
    r3 = _load('meta_index = { path = "a/b.sqlite", sha256 = "ABC", source = "kci" }\n')
    assert any("meta_index.sha256" in x for x in r3.problems), r3.problems

    # sha256 이 대문자 포함
    r4 = _load(
        'meta_index = { path = "a/b.sqlite", '
        'sha256 = "E00D81F116DAED715B62ED520AA0F0DC05CE21411DCAFB5D8D309464A6F179D3", '
        'source = "kci" }\n'
    )
    assert any("meta_index.sha256" in x for x in r4.problems), r4.problems

    # path 가 빈 문자열
    r5 = _load(f'meta_index = {{ path = "", sha256 = "{HEX64}", source = "kci" }}\n')
    assert any("meta_index.path" in x for x in r5.problems), r5.problems

    # source 가 빈 문자열
    r6 = _load(f'meta_index = {{ path = "a/b.sqlite", sha256 = "{HEX64}", source = "" }}\n')
    assert any("meta_index.source" in x for x in r6.problems), r6.problems


@pytest.mark.parametrize(
    "path, ok",
    [
        # ── 통과 케이스 ──
        ("policecorpus/data/corpus.sqlite", True),
        ("sub/dir/index.db", True),
        # ── 거부 케이스(음성 대조) — 절대경로 ──
        ("/abs/corpus/data.sqlite", False),
        ("/corpus.sqlite", False),
        # ── 거부 케이스(음성 대조) — '..' 성분 ──
        ("corpus/../other/data.sqlite", False),
        ("../parent/data.sqlite", False),
        ("a/b/../../c/data.sqlite", False),
    ],
)
def test_r5_meta_index_path_relative(tmp_path, path, ok):
    """meta_index.path 가 절대경로·'..' 성분이면 로드 때 거부, 상대경로는 통과."""
    reg = _reg(
        tmp_path,
        f'meta_index = {{ path = "{path}", sha256 = "{HEX64}", source = "kci" }}\n',
        into="doc_gen",
    )
    if ok:
        assert reg.problems == (), reg.problems
    else:
        assert any("meta_index.path" in x for x in reg.problems), reg.problems
        bad_reason = "절대경로" if path.startswith("/") else ".."
        assert any(bad_reason in x for x in reg.problems), reg.problems


def test_r5_meta_index_does_not_affect_other_entries(tmp_path):
    """meta_index 가 있는 항목의 검사가 없는 다른 항목에 영향을 주지 않는다."""
    # doc_gen 에 meta_index 를 더해도 qa_gen 의 problems 가 늘지 않는다
    reg_without = _reg(tmp_path, "", into="doc_gen")
    reg_with = _reg(tmp_path, _MI_OK, into="doc_gen")
    assert reg_without.problems == reg_with.problems == ()
    # qa_gen 항목의 source_entry_params 에 meta_index 가 없다
    p_qa, _ = C.source_entry_params(reg_with, "qa_gen")
    assert "meta_index" not in p_qa


@pytest.mark.parametrize(
    "field, ok",
    [
        ("item.id", True),
        ("id", True),
        ("data[].id", False),
        ("a.b.c", False),
        (".id", False),
        ("id.", False),
    ],
)
def test_r5_id_field_names(tmp_path, field, ok, monkeypatch):
    monkeypatch.setattr(
        sys.modules[__name__], "SOURCES", SOURCES.replace('field = "item.id"', f'field = "{field}"')
    )
    probs = _check(tmp_path, REVIEW)
    assert (probs == []) is ok, probs
    if not ok:
        assert len(probs) == 1 and "qa_id_fields[0].field" in probs[0], probs


def test_r5_checks_not_at_load(tmp_path):
    """run 이 쓰지 않는 원천 행의 판 7 키 공백(review 없음 등)은 로드에서 막지 않는다 — 그 어댑터 회차에 채운다."""
    p = tmp_path / "sources.toml"
    p.write_text(SOURCES.replace('field = "item.id"', 'field = "data[].id"'), encoding="utf-8")
    assert C.load_sources(p).problems == ()


# ── R3 보강: origin_model 공백·llm_prohibited 짝(로드 때) ─────────────────────


def test_r3_origin_model_blank_and_prohibited_pairing(tmp_path):
    joined = "\n".join(_reg(tmp_path, 'origin_model = "  "\n', "doc_gen").problems)
    assert "origin_model 은 비어 있지 않은 문자열(생성 모델 이름 — 앞뒤 공백을 뗀 뒤)" in joined, (
        joined
    )
    reg = SOURCES.replace(
        'origin_method = "llm_assisted"\nid_fields', 'origin_method = "llm_prohibited"\nid_fields'
    )
    p = tmp_path / "s2.toml"
    p.write_text(reg, encoding="utf-8")
    assert C.load_sources(p).problems == ()  # llm_prohibited: origin_model 선택 — 없어도 됨
    p.write_text(
        reg.replace(
            'origin_method = "llm_prohibited"\n',
            'origin_method = "llm_prohibited"\norigin_model = "m-2"\n',
        ),
        encoding="utf-8",
    )
    assert C.load_sources(p).problems == ()  # 있어도 됨
    p.write_text(
        reg.replace(
            'origin_method = "llm_prohibited"\n',
            'origin_method = "llm_assisted"\norigin_model = "m-2"\n',
        ),
        encoding="utf-8",
    )
    assert any(
        "llm_permitted(필수)·llm_prohibited(선택) 일 때만" in x for x in C.load_sources(p).problems
    )


# ── R6 enabled_by 의 실행 값 둘 ────────────────────────────────────────────────


def _en(tmp_path: Path, value, given=(), forced=False, param=True) -> C.RunEnable:
    d = _tool(tmp_path, extra_param='register_only = { type = "bool" }' if param else "")
    return C.run_enable(d, value, given, enabled_by="sources.use.x", forced=forced, **WHERE)


def test_r6_true_runs_without_injection(tmp_path):
    r = _en(tmp_path, True)
    assert r.run and r.inject == {} and r.problems == ()


def test_r6_register_only_injects_param(tmp_path):
    r = _en(tmp_path, "register_only")
    assert r.run and r.inject == {"register_only": True} and r.problems == () and "등록만" in r.note
    r = _en(tmp_path, "register_only", forced=True)  # 직접 지정도 등록만을 넘지 않음
    assert r.inject == {"register_only": True}


@pytest.mark.parametrize("value", [False, None, "partial", "cpt_subsample", "sample", "true", 1])
def test_r6_other_values_skip(tmp_path, value):
    r = _en(tmp_path, value)
    assert not r.run and r.inject == {} and r.note.startswith("건너뜀: sources.use.x = ")
    r = _en(tmp_path, value, forced=True)
    assert not r.run and r.inject == {} and r.note.startswith("건너뜀: ")
    assert "None" not in _en(tmp_path, None).note  # 없음은 「없음」으로


def test_r6_register_only_needs_tool_param(tmp_path):
    r = _en(tmp_path, "register_only", param=False)
    assert (
        not r.run
        and len(r.problems) == 1
        and "[parameters] 에 'register_only' 가 없다" in r.problems[0]
    ), r.problems


def test_r6_recipe_must_not_give_register_only(tmp_path):
    for value in (True, "register_only"):
        r = _en(tmp_path, value, given=["register_only", "inputs"])
        assert not r.run and any("spine 이 넣는다 — 레시피에서 지우고" in p for p in r.problems), (
            r.problems
        )


def test_tool_parameters_recorded(tmp_path):
    assert _tool(tmp_path).parameters == ("adapter", "source")


# ── types.toml 판 7 ────────────────────────────────────────────────────────────


def test_types_v7_enums_and_checks():
    r = S.load_types(strict=True)
    assert r.enum("origin_method") == (
        "human",
        "llm_permitted",
        "llm_assisted",
        "llm_prohibited",
        "unknown",
        "machine_noise",
    )
    assert r.enum("review_level") == ("none", "sampled", "full") and r.enum("review_by") == (
        "expert",
        "crowd",
        "unknown",
    )
    assert r.enum("message_role") == ("user", "assistant", "system", "other")
    assert r.enum("origin_part") == ("question", "answer", "summary", "context", "reference")
    qa = r.get("qa_jsonl").extra
    assert "dialogue" in qa["enums"]["kind"] and qa["kind_shape"]["dialogue"] == [
        "dialogue.messages"
    ]
    for key in (
        "dialogue{conversation_id, messages[{pos, session, turn, speaker, role, text, src_id, refs[{doc_id, text, "
        "src_field, third_party}]}]} | null",
        "review{level, by, coverage[]}",
        "origin_parts{question, answer, summary, context, reference}",
        "third_party_excerpt[]",
    ):
        assert key in qa["record"], key
    assert "qa.origin_review_shape" in r.checks("qa_jsonl")
    assert "metadata.origin_if_present" in r.checks("text_jsonl")
    assert "metadata.origin_if_present" in r.checks("clean_text_jsonl")  # is_a 상속
    raw = r.get("raw_files").extra["enums"]
    assert "register_only" in raw["exclude_reason"] and "register_only" in raw["triage_flags"]
    assert "origin_method?" in r.get("text_jsonl").extra["record"]


def test_types_enum_lookup_refuses_conflict(tmp_path):
    p = tmp_path / "types.toml"
    p.write_text(
        '[types.a]\nsummary = "a"\n[types.a.enums]\nv = ["x"]\n[types.b]\nsummary = "b"\n[types.b.enums]\nv = ["y"]\n',
        encoding="utf-8",
    )
    r = S.load_types(p)
    with pytest.raises(KeyError, match="타입마다 다르다"):
        r.enum("v")
    with pytest.raises(KeyError, match="없다"):
        r.enum("nope")
