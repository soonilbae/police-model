# SPDX-License-Identifier: Apache-2.0
"""SC-01~12 (docs/tools/spine.md §5.18.7) 시험용 임시 저장소 — stub-c(오류 주입·승인 값·외삽 손잡이)와 기존 stub-b 로 만든다.

stub-a·stub-b·recipe-tiny 는 SC-00 골든 때문에 고치지 않으므로 이 도우미가 레시피·config 를 따로 쓴다.
레시피·config·tool.toml 은 dict/문자열 손질 함수(`recipe_edit`·`config_edit`·`toml_edit`)로 시험마다 바꾼다 —
스펙이 아직 받지 않는 새 키(`sample_from_config`·`sample_only`·`approval_param`)는 이 손질 함수로만 들어간다(기본 저장소는 지금 spine 이 읽는다).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from . import smoke

STUBS = smoke.STUBS
_IGN = shutil.ignore_patterns("__pycache__", "*.pyc")
PILOT_ROWS = [{"count": 3}, {"count": 4}]


def _copy_tool(root: Path, src: str, dst: str | None = None) -> Path:
    dst = dst or src
    d = root / "tools" / dst
    shutil.copytree(STUBS / src, d, ignore=_IGN)
    if dst != src:  # 이름만 바꾼 사본(stub-c → stub-m)
        a, b = src.replace("-", "_"), dst.replace("-", "_")
        (d / "src" / f"pmodel_{a}").rename(d / "src" / f"pmodel_{b}")
        for f in [d / "tool.toml", *(d / "src" / f"pmodel_{b}").glob("*.py")]:
            f.write_text(
                f.read_text(encoding="utf-8").replace(src, dst).replace(a, b), encoding="utf-8"
            )
    return d


def stub_runs(rid_list=("r1", "r2")) -> list[dict[str, Any]]:
    return [
        {
            "id": r,
            "enabled_by": "stub.enabled",
            "source_entry": "tiny",
            "params_from_config": {"score": "stub.score", "full_run_approval": "stub.approval"},
            "outputs": {"items": f"items-{r}"},
        }
        for r in rid_list
    ]


def make_sc_repo(
    tmp_path: Path,
    *,
    name: str = "sc",
    chain: str | None = None,  # None | "simple"(s → d) | "deep"(s → m → d)
    recipe_edit: Callable[[dict], None] | None = None,
    config_edit: Callable[[dict], None] | None = None,
    toml_edit: dict[str, Callable[[str], str]] | None = None,  # {도구: tool.toml 글 손질}
    extra_config: dict | None = None,
) -> Path:
    """임시 저장소: pmodel.toml · tools/stub-c(+stub-b·stub-m) · recipes/sc · corpus/tiny.  단계 `s`(stub-c make, run r1·r2)."""
    root = Path(tmp_path) / name
    root.mkdir(parents=True)
    (root / "pmodel.toml").write_text(
        'recipe = "sc"\noutput_dir = "output"\ncorpus_dir = "corpus"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    tools = ["stub-c"]
    _copy_tool(root, "stub-c")
    if chain:
        _copy_tool(root, "stub-b")
        tools.append("stub-b")
    if chain == "deep":
        d = _copy_tool(root, "stub-c", "stub-m")
        t = (d / "tool.toml").read_text(encoding="utf-8")
        t = (
            t.replace(
                "[[produces]]",
                '[[consumes]]\ntype = "smoke_items"\nrole = "suite"\nrequired = true\ncarries_rights = true\naction = "evaluate"\n\n[[produces]]',
                1,
            )
            .replace(
                "parents = []",
                'parents = [{ role = "suite", from = "suite", carries_rights = true }]',
                1,
            )
            .replace(
                "[parameters]\n",
                '[parameters]\nsuite = { type = "object", required = true, fields = { ref = "string", content_id = "string", path = "string" }, doc = "문항 산출물 참조" }\n',
                1,
            )
        )
        (d / "tool.toml").write_text(t, encoding="utf-8")
        pm = d / "src" / "pmodel_stub_m" / "params.py"
        pm.write_text(
            pm.read_text(encoding="utf-8").replace(
                "    full_run_approval:",
                '    suite: dict[str, Any] | None = Field(default=None, json_schema_extra={"doc": "문항 산출물 참조"})\n    full_run_approval:',
                1,
            ),
            encoding="utf-8",
        )
        tools.append("stub-m")
    for tool, fn in (toml_edit or {}).items():
        p = root / "tools" / tool / "tool.toml"
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")

    rd = root / "recipes" / "sc"
    rd.mkdir(parents=True)
    tiny = STUBS / "recipe-tiny"
    shutil.copy(tiny / "sources.toml", rd / "sources.toml")
    shutil.copy(smoke.SHIPPED_OUTDATED, rd / "outdated.toml")
    (rd / "gates.toml").write_text("schema_version = 1\n", encoding="utf-8")

    cfg = yaml.safe_load((tiny / "config.yaml").read_text(encoding="utf-8"))
    cfg["stub"] = {
        "enabled": True,
        "score": 0.8,
        "approval": None,
        "pilot": PILOT_ROWS,
        "pilot_n": 5,
    }
    cfg.pop("gates_tiny", None)
    cfg["compute"]["external_gpu"]["stages"] = ["s"]
    cfg.update(extra_config or {})
    if config_edit:
        config_edit(cfg)
    (rd / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    stages: dict[str, Any] = {"s": {"tool": "stub-c", "command": "make", "runs": stub_runs()}}
    if chain == "simple":
        stages["d"] = {
            "tool": "stub-b",
            "command": "evaluate",
            "runs": [
                {
                    "id": "x",
                    "enabled_by": "stub.enabled",
                    "consumes": {"suite": "art://stub-c/items-r1@gate_passed"},
                    "outputs": {"results": "results-x"},
                }
            ],
        }
    if chain == "deep":
        stages["m"] = {
            "tool": "stub-m",
            "command": "make",
            "runs": [
                {
                    "id": "y",
                    "enabled_by": "stub.enabled",
                    "source_entry": "tiny",
                    "consumes": {"suite": "art://stub-c/items-r1@gate_passed"},
                    "params_from_config": {"score": "stub.score"},
                    "outputs": {"items": "items-y"},
                }
            ],
        }
        stages["d"] = {
            "tool": "stub-b",
            "command": "evaluate",
            "runs": [
                {
                    "id": "x",
                    "enabled_by": "stub.enabled",
                    "consumes": {"suite": "art://stub-m/items-y@gate_passed"},
                    "outputs": {"results": "results-x"},
                }
            ],
        }
    rec = {
        "schema_version": 1,
        "name": "sc",
        "requires": {"pmodel-core": ">=0.1,<0.2"},
        "stages": stages,
    }
    if recipe_edit:
        recipe_edit(rec)
    (rd / "recipe.yaml").write_text(
        yaml.safe_dump(rec, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    for d in ("output", "work"):
        (root / d).mkdir()
    r = subprocess.run(
        [sys.executable, "-I", str(STUBS / "make_corpus.py"), str(root / "corpus")],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    return root


def with_approval(toml: str) -> str:
    """tool.toml 의 [run] 에 `approval_param = "full_run_approval"` 를 더한다(§5.18.5)."""
    assert "approval_param" not in toml
    return toml.replace(
        "[run]\nprotocol = 1\n", '[run]\nprotocol = 1\napproval_param = "full_run_approval"\n', 1
    )
