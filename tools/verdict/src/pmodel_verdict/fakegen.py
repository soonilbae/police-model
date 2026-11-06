# SPDX-License-Identifier: Apache-2.0
"""가짜 점수 생성 — 보존 ID 목록의 실제 묶음 구조 위에 **효과 0** 점수를 시드로 만든다(사전 등록 항목 12: 가짜 자료로 돌린 판정).

표준 라이브러리만 쓴다(`random.Random(정수 시드)` — 정수 시드는 파이썬 판에 걸쳐 같은 줄을 낸다). `prereg` 와 `recheck` 가 **같은 생성기**를 부른다 —
`recheck.py` 가 통계 모듈(stats·table)을 import 하지 않아도 같은 가짜 자료를 얻도록 이 파일은 통계 코드를 담지 않는다.
개발 평가(학습 곡선) 몫은 보존 목록에 없으므로 판정 몫과 같은 묶음 구조를 `dev:` 이름으로 한 벌 더 만든다(가정 — 사전 등록에 적힘).
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Mapping, Sequence
from typing import Any

FAKE_P = 0.5


def fake_seed(holdout_ids_content_id: str) -> int:
    return int.from_bytes(
        hashlib.sha256(f"dryrun|{holdout_ids_content_id}|scores".encode()).digest()[:8], "big"
    )


def fake_scores(
    gate_view: Mapping[str, Mapping[str, Sequence[str]]],
    *,
    seeds: int,
    checkpoints: Sequence[float],
    seed: int,
) -> dict[str, list[dict[str, Any]]]:
    """gate_view = {과제: {묶음 id: [문항 id]}}. 반환 {gate, curve, bpb} — 점수 기록 꼴(문항 글 없음)."""
    rnd = random.Random(seed)
    gate: list[dict[str, Any]] = []
    curve: list[dict[str, Any]] = []
    bpb: list[dict[str, Any]] = []
    for t in sorted(gate_view):
        n_item = 0
        for gid in sorted(gate_view[t]):
            for iid in gate_view[t][gid]:
                n_item += 1
                for prefix, rows, pts in (("", gate, None), ("dev:", curve, list(checkpoints))):
                    meta = {
                        "item_id": prefix + iid,
                        "task": t,
                        "group_id": prefix + gid,
                        "subject": None,
                        "stem_polarity": None,
                    }
                    if not prefix:
                        # 시점 분리 표시(D2-0398 ① — 모든 판정 몫 문항에 필요): 난수를 쓰지 않고 순서로 번갈아(과제마다 첫 문항은 true)
                        meta["time_split"] = n_item % 2 == 1
                    rows.append(
                        {
                            **meta,
                            "correct": int(rnd.random() < FAKE_P),
                            "seed": 0,
                            "model_role": "B0",
                        }
                    )
                    for s in range(seeds):
                        if pts is None:
                            rows.append(
                                {
                                    **meta,
                                    "correct": int(rnd.random() < FAKE_P),
                                    "seed": s,
                                    "model_role": "B1",
                                }
                            )
                        else:
                            for x in pts:
                                rows.append(
                                    {
                                        **meta,
                                        "correct": int(rnd.random() < FAKE_P),
                                        "seed": s,
                                        "model_role": "B1",
                                        "point": x,
                                    }
                                )
                b0 = 1.0 + 0.05 * rnd.gauss(0, 1)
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
                for s in range(seeds):
                    bpb.append(
                        {
                            "item_id": iid,
                            "task": t,
                            "group_id": gid,
                            "seed": s,
                            "model_role": "B1",
                            "bpb": b0 + 0.02 * rnd.gauss(0, 1),
                        }
                    )
    return {"gate": gate, "curve": curve, "bpb": bpb}
