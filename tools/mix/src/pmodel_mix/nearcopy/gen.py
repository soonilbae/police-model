# SPDX-License-Identifier: Apache-2.0
# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)
"""pbench `gen.py` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/gen.py 의 derived_keys, NearIdx, _strip_by_hash, gen_variants, near_human.
다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).
"""

from __future__ import annotations

from typing import Any

from . import final as FN
from . import near as NR
from . import norm as N


def derived_keys(it: dict[str, Any]) -> list[str]:
    q, a = it["prompt"]["question"], it["answer"]["text"]
    keys = [N.key_question(q), N.key_question_answer(q, a)]
    t = it.get("title")
    if isinstance(t, str) and t.strip():
        keys.append(N.key_title_answer(t, a))
    return keys


class NearIdx:
    """final 의 near_index(글 없음) — 완전 일치 열쇠 집합·밴드 열쇠 → 항목·틀 조각 해시. final_gen 이 봉인 묶음을 열지 않고 근접을 가름."""

    def __init__(self, rows: list[dict[str, Any]], rules: dict[str, Any] | None) -> None:
        self.exact = {r["exact_key"] for r in rows}
        self.by_band: dict[int, list[int]] = {}
        self.entries = rows
        for i, r in enumerate(rows):
            for b in r.get("bands") or []:
                self.by_band.setdefault(int(b), []).append(i)
        tm = (rules or {}).get("tmpl") if isinstance(rules, dict) else None
        self.affixes: list[tuple[dict[str, Any] | None, dict[str, Any] | None]] = []
        seen: set[str] = set()
        if isinstance(tm, dict):
            for a in (tm.get("affixes") or {}).values():
                key = f"{a.get('head')}|{a.get('tail')}"
                if key not in seen and (a.get("head") or a.get("tail")):
                    seen.add(key)
                    self.affixes.append((a.get("head"), a.get("tail")))
        self.has_bands = bool(self.by_band)


def _strip_by_hash(
    stem: str, aff: tuple[dict[str, Any] | None, dict[str, Any] | None]
) -> str | None:
    """색인에 적힌 틀 조각 해시(글자 수 + sha256)와 맞는 머리·꼬리를 떼서 돌려줌 — 맞는 것이 없거나 다 지워지면 None."""
    head, tail = aff
    s = stem
    cut = False
    if head and len(s) >= head["chars"] and NR.sha(s[: head["chars"]]) == head["sha256"]:
        s = s[head["chars"] :]
        cut = True
    if tail and len(s) >= tail["chars"] and NR.sha(s[len(s) - tail["chars"] :]) == tail["sha256"]:
        s = s[: len(s) - tail["chars"]]
        cut = True
    return s if cut and s else None


def gen_variants(it: dict[str, Any], idx: NearIdx) -> list[tuple[str, int, list[int] | None]]:
    """생성 문항의 대조 글 후보들 — 틀을 안 뗀 글과 색인의 틀 조각마다 뗀 글, 각각 보기 포함(mc)·질문만(q). (글, L, 밴드 열쇠)."""
    q = it["prompt"]["question"]
    opts = [N.norm(o["text"]) for o in it["prompt"]["options"]]
    stem0 = N.norm(q)
    stems = [stem0]
    for aff in idx.affixes:
        s2 = _strip_by_hash(stem0, aff)
        if s2 is not None and s2 not in stems:
            stems.append(s2)
    out: list[tuple[str, int, list[int] | None]] = []
    for st in stems:
        for o in (opts, []):
            text, L, _kind = NR.compose(st, o)
            out.append((text, L, NR.bands_of(text)))
    return out


def near_human(
    it: dict[str, Any], idx: NearIdx, human_keys: set[str], nd: Any | None = None
) -> bool:
    """사람 저작 봉인 문항과 한 성분이 되는가 — 대조 글 열쇠가 near_index 에 있음(S1: 틀을 안 뗀 글, S2: 같은 틀을 뗀 글도) · 밴드 열쇠가 GEN_MIN_BAND_HITS 개 이상 겹치고 길이 비가 GEN_LEN_RATIO 이상(짧은 글 규칙에 걸린 문항은 제외) ·
    열쇠가 blocklist_human 에 있음."""
    opts_raw = [o["text"] for o in it["prompt"]["options"]]
    q_raw = it["prompt"]["question"]
    if (
        FN.compare_key(q_raw, opts_raw, exam=True) in idx.exact
        or FN.compare_key(q_raw, opts_raw, exam=False) in idx.exact
    ):
        return True
    if any(k in human_keys for k in derived_keys(it)):
        return True
    if (
        nd is None
        or nd.missing()
        or not idx.has_bands
        or NR.skip_reason(q_raw, opts_raw, nd) is not None
    ):
        return False
    for text, L, bands in gen_variants(it, idx):
        if NR.exact_key(text) in idx.exact:
            return True
        hits: dict[int, int] = {}
        for b in bands or ():
            for e in idx.by_band.get(b, ()):
                hits[e] = hits.get(e, 0) + 1
        for e, n in hits.items():
            le = idx.entries[e]["len_norm"]
            if n >= NR.GEN_MIN_BAND_HITS and min(L, le) >= NR.GEN_LEN_RATIO * max(L, le, 1):
                return True
    return False
