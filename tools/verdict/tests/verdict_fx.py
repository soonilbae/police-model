# SPDX-License-Identifier: Apache-2.0
"""verdict 시험 공용 재료 — 합성 점수 기록·보존 ID 목록 산출물·config 값(임시 저장소, 본 저장소 output 에는 닿지 않음).

2026 시험 문항 원문은 어디에도 없다 — 문항 id 와 합성 정오만 쓴다.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import yaml
import zstandard
from pmodel_verdict import CONTRACT_VERSION, TOOL, TOOL_VERSION
from pmodel_verdict import stats as S
from pmodel_verdict._vendor import manifest as M
from pmodel_verdict.judge import Spec
from pmodel_verdict.params import CONFIG_PATHS

TASKS = ("issue_polarity", "polqa", "statute_article")
CHECKPOINTS = (0.25, 0.5, 0.75, 1.0)
SUBJECTS = ("경찰학", "형법", "형사소송법", "헌법")


def spec(**over: Any) -> Spec:
    base = {
        "tasks": TASKS,
        "weight_mode": "equal",
        "worse_mode": "worsened",
        "stop_threshold_pp": 3.0,
        "trend_rule": "ci_slope_positive",
        "checkpoints": CHECKPOINTS,
        "n_boot": 400,
        "pilot_seeds": 2,
    }
    base.update(over)
    return Spec(**base)


def structure(
    n_per_task: int = 120, seed: int = 7, group_sizes: tuple[int, ...] = (1, 1, 1, 2, 3)
) -> dict[str, list[tuple[str, str]]]:
    """과제 → [(item_id, group_id)] — 묶음 크기는 group_sizes 에서 무작위, 과제 사이 묶음은 겹치지 않음."""
    rnd = random.Random(seed)
    out: dict[str, list[tuple[str, str]]] = {}
    for t in TASKS:
        items, gi, i = [], 0, 0
        while i < n_per_task:
            m = min(rnd.choice(group_sizes), n_per_task - i)
            for _ in range(m):
                items.append((f"{t}-{i:05d}", f"g-{t}-{gi:05d}"))
                i += 1
            gi += 1
        out[t] = items
    return out


def make_scores(
    struct: dict[str, list[tuple[str, str]]],
    *,
    effect: float | dict[str, float] = 0.0,
    p0: float = 0.5,
    seeds: tuple[int, ...] = (0, 1),
    seed: int = 1,
    with_flags: bool = False,
    group_sd: float = 0.0,
    time_split: bool = True,
) -> dict[str, list[dict[str, Any]]]:
    """합성 점수: B0 ~ Bernoulli(p0), B1 시드마다 Bernoulli(p0 + effect (+ 묶음 효과)). 곡선 지점마다 effect × 지점 비율."""
    rnd = random.Random(seed)
    eff = effect if isinstance(effect, dict) else dict.fromkeys(TASKS, effect)
    gate, curve, bpb = [], [], []
    gshift: dict[str, float] = {}
    for t in TASKS:
        for iid, gid in struct[t]:
            if gid not in gshift:
                gshift[gid] = rnd.gauss(0, group_sd) if group_sd else 0.0
            meta = {
                "item_id": iid,
                "task": t,
                "group_id": gid,
                "subject": SUBJECTS[hash_int(iid) % len(SUBJECTS)] if t == "polqa" else None,
                "stem_polarity": ("positive" if hash_int(iid) % 2 == 0 else "negative")
                if t == "polqa"
                else None,
            }
            if (
                time_split
            ):  # D2-0398 ① — 시점 분리 표시는 판정 몫 문항마다 필수(끄려면 time_split=False)
                meta["time_split"] = hash_int(iid) % 5 == 0
            if with_flags:
                meta["probe_positive"] = hash_int(iid) % 7 == 0
            y0 = int(rnd.random() < p0)
            gate.append({**meta, "correct": y0, "seed": 0, "model_role": "B0"})
            curve.append({**meta, "correct": y0, "seed": 0, "model_role": "B0"})
            b0 = rnd.gauss(1.0, 0.05)
            bpb.append(
                {
                    "item_id": iid,
                    "task": t,
                    "group_id": gid,
                    "seed": 0,
                    "model_role": "B0",
                    "bpb": b0,
                }
            )
            for s in seeds:
                p1 = min(1.0, max(0.0, p0 + eff[t] + gshift[gid]))
                gate.append(
                    {**meta, "correct": int(rnd.random() < p1), "seed": s, "model_role": "B1"}
                )
                bpb.append(
                    {
                        "item_id": iid,
                        "task": t,
                        "group_id": gid,
                        "seed": s,
                        "model_role": "B1",
                        "bpb": b0 - 10 * eff[t] + rnd.gauss(0, 0.02),
                    }
                )
                for x in CHECKPOINTS:
                    pj = min(1.0, max(0.0, p0 + eff[t] * x + gshift[gid]))
                    curve.append(
                        {
                            **meta,
                            "correct": int(rnd.random() < pj),
                            "seed": s,
                            "model_role": "B1",
                            "point": x,
                        }
                    )
    return {"gate": gate, "curve": curve, "bpb": bpb}


def hash_int(s: str) -> int:
    return int(S.derive_seed("fx", s, ""))  # 시험 재료의 결정적 배정(제품 규칙과 무관)


# ── 산출물 흉내(임시 출력 루트) ──


def write_artifact(
    out: Path,
    name: str,
    tool: str,
    typ: str,
    files: dict[str, bytes],
    parents: list[dict[str, str]] | None = None,
) -> Path:
    """spine 이 만든 것과 같은 manifest 규약으로 입력 산출물 하나를 임시 루트에 만든다(parents 는 params 의 art 참조로 정체성에 들어감)."""
    w = M.ArtifactWriter(out, tool=tool, name=name)
    for rel, data in files.items():
        p = w.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    body = {
        "tool": tool,
        "tool_version": "0.0.1",
        "role": "fx",
        "command": "fx",
        "contract_version": 1,
        "params": {
            "fx": name,
            "parent_refs": [
                {"ref": f"art://fx/{x['role']}", "content_id": x["content_id"]}
                for x in (parents or [])
            ],
        },
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    M.write_resolved_config(w.path, body=body)
    (w.path / M.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    key = M.derivation_key(
        parents=parents or [],
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.0.1",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest="sha256:" + "0" * 64,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": typ,
            "provenance_class": "derived",
            "parents": parents or [],
            "producer": {
                "tool": tool,
                "tool_version": "0.0.1",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict.fromkeys(M.RIGHT_ACTIONS, "allow"),
            "measures": M.MEASURES_NAME,
        }
    )


def ref_of(out: Path, art: Path) -> dict[str, str]:
    m = M.read_manifest(art)
    return {
        "ref": f"art://{m['producer']['tool']}/{m['name']}@approved",
        "content_id": m["content_id"],
        "path": "<output>/" + art.relative_to(out).as_posix(),
    }


def registry_artifact(
    out: Path,
    struct: dict[str, list[tuple[str, str]]],
    *,
    name: str = "ids-v01",
    version: str = "v0.1",
    purpose: str = "study",
    final: tuple[str, ...] = ("record:final-0", "record:final-1"),
) -> Path:
    """보존 ID 목록 v0.1 흉내 — 단위의 source = 과제 이름(잠정 규칙), reason = eval_use, 최종 보존은 final_reserve."""
    units = []
    for t, items in struct.items():
        for iid, gid in items:
            units.append(
                {
                    "unit_id": iid,
                    "kind": "record",
                    "source": t,
                    "doc_id": iid,
                    "item_key": None,
                    "group_id": gid,
                    "reason": "eval_use",
                    "train_policy": "exclude_doc",
                }
            )
    for i, uid in enumerate(final):
        units.append(
            {
                "unit_id": uid,
                "kind": "record",
                "source": "polqa_v1_heldout",
                "doc_id": uid,
                "item_key": None,
                "group_id": f"g-final-{i}",
                "reason": "final_reserve",
                "train_policy": "exclude_doc",
            }
        )
    units.sort(key=lambda u: u["unit_id"])
    reg = {
        "version": version,
        "purpose": purpose,
        "rules_version": 2,
        "seed": 0,
        "regroup_keys": ["doc_id"],
        "sources": sorted({u["source"] for u in units}),
        "inputs": [],
        "counts": {"eval_use": len(units) - len(final), "final_reserve": len(final)},
    }
    data = zstandard.ZstdCompressor(level=3).compress(jsonl(units))
    return write_artifact(
        out,
        name,
        "pbench",
        "id_registry",
        {
            "registry.json": (json.dumps(reg, sort_keys=True) + "\n").encode(),
            "units/shard_000000.jsonl.zst": data,
        },
    )


def scores_artifact(
    out: Path, scores: dict[str, list[dict[str, Any]]], parent: Path, *, name: str = "scores"
) -> Path:
    """문항 단위 점수 산출물 흉내 — 계보 = 보존 ID 목록(parent)."""
    pm = M.read_manifest(parent)
    return write_artifact(
        out,
        name,
        "eval",
        "eval_results",
        {
            "gate.jsonl": jsonl(scores["gate"]),
            "curve.jsonl": jsonl(scores["curve"]),
            "bpb.jsonl": jsonl(scores["bpb"]),
        },
        parents=[{"role": "holdout", "content_id": pm["content_id"]}],
    )


def config_values(root: Path | None = None) -> dict[str, Any]:
    """진짜 config(recipes/police)에서 파라미터 값을 읽는다 — CONFIG_PATHS 가 실제 config 키를 가리키는지도 함께 확인되는 셈."""
    root = root or Path(__file__).resolve().parents[3]
    cfg: dict[str, Any] = {}
    files = [
        root / "recipes/police/config.yaml",
        *sorted((root / "recipes/police/config").glob("*.yaml")),
    ]
    for f in files:
        cfg.update(yaml.safe_load(f.read_text(encoding="utf-8")) or {})
    out: dict[str, Any] = {}
    for name, path in CONFIG_PATHS.items():
        node: Any = cfg
        for part in path.split("."):
            node = node[part]
        out[name] = node
    return out


def jsonl(rows: list[dict[str, Any]]) -> bytes:
    return (
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n"
    ).encode("utf-8")


__all__ = ["CONTRACT_VERSION", "TOOL", "TOOL_VERSION", "TASKS", "CHECKPOINTS"]
