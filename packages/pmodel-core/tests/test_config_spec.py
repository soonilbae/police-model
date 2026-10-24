# SPDX-License-Identifier: Apache-2.0
"""pmodel.toml 로더·오프라인 env·타입 사전 로더·판 규약 단위 테스트."""

from __future__ import annotations

import pytest
from pmodel_core import config as C
from pmodel_core import package_info as P
from pmodel_core import spec as S
from pmodel_core.errors import ConfigError

# ── pmodel.toml ───────────────────────────────────────────────────────────


def test_paths_relative_to_config_file_not_cwd(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "sub" / "deep").mkdir(parents=True)
    (root / "pmodel.toml").write_text('output_dir = "out"\nwork_dir = "/abs/w"\n', encoding="utf-8")
    monkeypatch.chdir(root / "sub" / "deep")
    s = C.load_settings(env={})
    assert s.config_file == root / "pmodel.toml"
    assert s.output_dir == root / "out"
    assert str(s.work_dir) == "/abs/w"
    assert s.corpus_dir == root / "corpus" and "기본값" in s.origins["corpus_dir"]


def test_env_overrides_and_origin(tmp_path):
    (tmp_path / "pmodel.toml").write_text('output_dir = "out"\n', encoding="utf-8")
    s = C.load_settings(tmp_path, env={"PMODEL_OUTPUT": str(tmp_path / "sandbox")})
    assert s.output_dir == tmp_path / "sandbox"
    assert s.origins["output_dir"] == "env PMODEL_OUTPUT"
    rows = {r["key"]: r for r in C.describe(s)}
    assert rows["output_dir"]["origin"] == "env PMODEL_OUTPUT"


def test_unknown_key_rejected(tmp_path):
    (tmp_path / "pmodel.toml").write_text('outptu_dir = "x"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="모르는 키 outptu_dir"):
        C.load_settings(tmp_path, env={})


def test_no_config_no_env_stops(tmp_path):
    with pytest.raises(ConfigError, match="경로를 정할 수 없다"):
        C.load_settings(tmp_path, env={})


def test_env_only_without_config(tmp_path):
    env = {
        k: str(tmp_path / v[1])
        for k, v in {
            "PMODEL_CORPUS": (0, "c"),
            "PMODEL_OUTPUT": (0, "o"),
            "PMODEL_WORK": (0, "w"),
        }.items()
    }
    s = C.load_settings(tmp_path, env=env)
    assert s.config_file is None and s.work_dir == tmp_path / "w"


def test_pmodel_config_env_points_to_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="PMODEL_CONFIG"):
        C.load_settings(tmp_path, env={"PMODEL_CONFIG": str(tmp_path / "nope.toml")})


def test_offline_env_forced_over_outer_values():
    env = C.offline_env({"HF_HUB_OFFLINE": "0", "WANDB_MODE": "online", "KEEP": "1"})
    assert env["HF_HUB_OFFLINE"] == "1" and env["WANDB_MODE"] == "offline"
    assert env["KEEP"] == "1"
    for k, v in C.OFFLINE_ENV.items():
        assert env[k] == v


def test_offline_env_does_not_mutate_input():
    base = {"A": "1"}
    C.offline_env(base)
    assert base == {"A": "1"}


# ── types.toml ────────────────────────────────────────────────────────────


def test_missing_or_empty_types_file_is_not_an_import_error(tmp_path):
    reg = S.load_types(tmp_path / "none.toml")
    assert reg.names() == [] and not reg.exists and reg.problems
    (tmp_path / "empty.toml").write_text("", encoding="utf-8")
    reg = S.load_types(tmp_path / "empty.toml")
    assert reg.names() == [] and reg.problems == ()
    S.default_registry()  # 패키지 자리에 파일이 없어도 죽지 않는다
    with pytest.raises(ConfigError):
        S.load_types(tmp_path / "none.toml", strict=True)


TYPES = """
[types.text_jsonl]
checks = ["schema", "ids_unique"]
requires = ["files_sha256"]

[types.clean_text_jsonl]
is_a = "text_jsonl"
checks = ["offsets_in_range", "schema"]
requires = ["page_spans"]
description = "보존만 하는 값"

[types.training_jsonl]
checks = ["messages"]

[types.training_jsonl.plain]
convert_to = "text_jsonl"
"""


def test_types_lookup_inheritance_and_subtypes(tmp_path):
    p = tmp_path / "types.toml"
    p.write_text(TYPES, encoding="utf-8")
    reg = S.load_types(p, strict=True)
    assert reg.names() == [
        "clean_text_jsonl",
        "text_jsonl",
        "training_jsonl",
        "training_jsonl.plain",
    ]
    assert reg.is_a("clean_text_jsonl", "text_jsonl") and not reg.is_a(
        "text_jsonl", "clean_text_jsonl"
    )
    assert reg.checks("clean_text_jsonl") == ["schema", "ids_unique", "offsets_in_range"]
    assert reg.requires("clean_text_jsonl") == ["files_sha256", "page_spans"]
    assert reg.boundary_checks("clean_text_jsonl") == [
        "schema",
        "ids_unique",
        "offsets_in_range",
        "files_sha256",
        "page_spans",
    ]
    assert reg.get("training_jsonl.plain").convert_to == "text_jsonl"
    assert reg.get("clean_text_jsonl").extra == {"description": "보존만 하는 값"}
    with pytest.raises(KeyError, match="가까운 이름"):
        reg.get("text_jsonll")


@pytest.mark.parametrize(
    "body,needle",
    [
        ('[types.a]\nis_a = "nope"\n', "사전에 없는 타입"),
        ('[types.a]\nis_a = "b"\n[types.b]\nis_a = "a"\n', "is_a 순환"),
        ('[types.a]\nchecks = "x"\n', "문자열 목록"),
        ('[types.a]\nrequire = ["x"]\n', "오타인가"),
        ("[types.a\n", "TOML 문법"),
    ],
)
def test_types_problems_caught_at_load(tmp_path, body, needle):
    p = tmp_path / "types.toml"
    p.write_text(body, encoding="utf-8")
    reg = S.load_types(p)
    assert any(needle in x for x in reg.problems), reg.problems
    with pytest.raises(ConfigError, match=needle):
        S.load_types(p, strict=True)


# ── 판 규약 ───────────────────────────────────────────────────────────────


def test_version_from_env_sha(monkeypatch):
    P.git_sha.cache_clear()
    monkeypatch.setenv("PMODEL_GIT_SHA", "abc123")
    assert P.full_version() == f"{P.__version__}+abc123"
    assert tuple(int(x) for x in P.__version__.split(".")) == (P.MAJOR, P.MINOR, P.PATCH)
    P.git_sha.cache_clear()
