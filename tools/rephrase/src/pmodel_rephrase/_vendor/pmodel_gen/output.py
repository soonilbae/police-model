# vendored from: packages/pmodel-gen/src/pmodel_gen/output.py
# sha256: 67d8b3481ee4d9aecdb4d152da7e5cdd5fb69592477195b7099b0b71ec80f389
# SPDX-License-Identifier: Apache-2.0
"""산출 확정 틀 — 쓰기 → resolved_config → measures → postcheck → run_context → manifest(§E2.2 `output`)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

#: 도구의 실행 틀(`_frame`)·manifest 사본 — 엔진은 둘을 import 하지 않고 도구가 `bind` 로 넣는다(§E2.4).
F: Any = None
M: Any = None


def bind(*, frame: Any, manifest: Any) -> None:
    global F, M  # noqa: PLW0603
    F, M = frame, manifest


def commit_outcomes(
    out: Path,
    specs: Sequence[Mapping[str, Any]],
    *,
    ledger_tool: str,
    tool_version: str,
    contract_version: int,
    engine: Mapping[str, Any],
    argv: list[str],
    bundle: Mapping[str, Any],
    command: str,
    ignored: Mapping[str, Any],
    meaning: Mapping[str, Any],
) -> dict[str, Path]:
    """같은 실행의 산출물 여럿을 한꺼번에 — 모두 쓰고 → 형제 경로를 아는 postcheck 전부 → 통과해야 manifest. spec = {role, type, name, body, parents, rights, write, postcheck(d, siblings), key, measures, provenance}.

    F._frame.commit 과 같은 순서(쓰기 → resolved_config → measures → postcheck → run_context → manifest)이되 provenance·engine·seed 를 갖고 여럿을 함께 확정."""
    writers: dict[str, Any] = {}
    for s in specs:
        w = M.ArtifactWriter(out, tool=ledger_tool, name=s["name"])
        s["write"](w.path)
        M.write_resolved_config(w.path, body=s["body"])
        F.write_json(w.path / M.MEASURES_NAME, dict(s["measures"]))
        writers[s["role"]] = w
    siblings = {r: w.path for r, w in writers.items()}
    found = []
    for s in specs:
        found += s["postcheck"](writers[s["role"]].path, siblings)
    if found:
        raise F.Fail(
            "postcheck_failed",
            "; ".join(f"{x.item}: {x.message}" for x in found[:8]),
            findings=found,
        )
    done: dict[str, Path] = {}
    for s in specs:
        w = writers[s["role"]]
        recipe = bundle.get("recipe")
        recipe = (
            recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
        )
        origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
        M.write_run_context(
            w.path,
            argv=argv,
            recipe=recipe,
            origin=origin,
            paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
            re_run=f"pmodel tool {ledger_tool} {command} -c {M.RESOLVED_CONFIG_NAME}",
            params_ignored=dict(ignored) or None,
        )
        F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(meaning))
        final = w.commit(
            {
                "contract_version": contract_version,
                "resumed_from": None,
                "derivation_key": s["key"],
                "name": s["name"],
                "type": s["type"],
                "provenance_class": s.get("provenance", "synthetic"),
                "parents": s["parents"],
                "producer": {
                    "tool": ledger_tool,
                    "tool_version": tool_version,
                    "engine": engine["name"],
                    "engine_versions": dict(engine["versions"]),
                    "image_digest": None,
                    "git_sha": None,
                },
                "params_hash": M.params_hash(s["body"]["params"]),
                "resolved_config": M.RESOLVED_CONFIG_NAME,
                "tokenizer_line": None,
                "chat_line": None,
                "rights": s["rights"],
                "measures": M.MEASURES_NAME,
            }
        )
        done[s["role"]] = final
    return done
