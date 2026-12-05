# SPDX-License-Identifier: Apache-2.0
"""과목 관련성 등급 rel-1 판정기의 공용 사본 — chunk `select`(generation-common §G2.5 · respgen.md §35.35 ⑤).

판정이 혼합(mix blend-relevance)과 갈라지지 않게 mix `pmodel_mix/relmix.py` 의 `squash` · `field_value` · `Grader` 를 **소스 그대로** 둔다
(아래 「생성된 사본」 구역 — 손으로 고치지 않는다: `python -m pmodel_chunk toolspec --sync-copies`, 대조는 `toolspec --check` 와 단위 시험).
도구끼리 import 하지 않는다(설계 §2.3 규칙 1) — 원본은 개발 시점 대조·생성에만 읽는다. 모듈 전역 `_WS`(공백 정규식)는 사본 함수가 쓰는
값이라 원본의 정의 줄과 같은지도 함께 대조한다.

조각 레코드에서 쓸 때의 주의(설계 범위 안의 결정 — docs/tools/chunk.md 구현 절): 판정기는 원천이 적어 둔 칸(점 경로)만 본다. 조각 레코드는
split 이 정제 문서에서 `metadata` 의 칸 일부(render · doc_kind · doc_role · src · origin_*)만 옮기므로, 그 밖의 칸을 보는 규칙(지금 config
`cpt.relevance_pilot.relevance` 의 `admrul` 첫 규칙 `metadata.extractor.tool` → `admrul_attachment`)은 조각에서 맞지 않는다 — 그 조각은 다음
규칙·원천 기본 등급으로 간다(측정: 승인 조각 산출 admrul-hwp-md-chunks v3 348,850 조각은 `src` 가 비어 원천 기본 `unrelated`).
"""

from __future__ import annotations

import ast
import re
import unicodedata
from collections.abc import Mapping
from pathlib import Path
from typing import Any

REL_RULE = "rel-1"
_WS = re.compile(r"\s+")

# 원본 자리(저장소 뿌리 기준 — 개발 시점 대조·생성에만)
REPO_ROOT = Path(__file__).resolve().parents[4]
ORIGIN = "tools/mix/src/pmodel_mix/relmix.py"
COPIED = ("squash", "field_value", "Grader")
COPIED_GLOBALS = ("_WS",)
_BEGIN = "# ── 생성된 사본 시작(손으로 고치지 않는다 — toolspec --sync-copies · 원본 tools/mix/src/pmodel_mix/relmix.py) ──\n"
_END = "# ── 생성된 사본 끝 ──\n"

# ── 생성된 사본 시작(손으로 고치지 않는다 — toolspec --sync-copies · 원본 tools/mix/src/pmodel_mix/relmix.py) ──


def squash(s: str) -> str:
    """비교 글 — NFC 뒤 모든 공백(유니코드 공백 포함)을 지움(rel-1 칸 대조 · 사건번호 · 법원명)."""
    return _WS.sub("", unicodedata.normalize("NFC", s))


def field_value(rec: Mapping[str, Any], dotted: str) -> tuple[bool, Any]:
    """정제 문서의 점 경로 값 — (있음, 값). blendmix.field_value 와 같은 규칙(중간이 사전이 아니거나 칸이 없으면 (False, None))."""
    cur: Any = rec
    for k in dotted.split("."):
        if not isinstance(cur, Mapping) or k not in cur:
            return False, None
        cur = cur[k]
    return True, cur


class Grader:
    """rel-1 판정기(§46.2): 규칙을 위에서부터 보아 원천이 같고 `when` 의 모든 칸이 맞는 첫 규칙의 등급, 없으면 원천 기본 등급, 그것도 없으면 None
    (호출자가 source_unassigned). 칸 맞음 = 점 경로 값이 **글**이고 squash 한 글이 목록(squash)에 있음 — 칸이 없거나 글이 아니면 맞지 않음."""

    def __init__(self, rel: Any) -> None:
        r = rel.model_dump(mode="json") if hasattr(rel, "model_dump") else dict(rel)
        self.classes: dict[str, dict[str, Any]] = {k: dict(v) for k, v in r["classes"].items()}
        lists = {
            n: frozenset(squash(a + b) for a in lv["names"] for b in (lv.get("suffixes") or [""]))
            for n, lv in (r.get("lists") or {}).items()
        }
        self.rules: list[tuple[str, list[tuple[str, frozenset[str]]], str]] = []
        for x in r.get("rules") or []:
            conds = []
            for path, v in x["when"].items():
                vals = lists[v["list"]] if isinstance(v, Mapping) else frozenset(map(squash, v))
                conds.append((path, vals))
            self.rules.append((x["source"], conds, x["class"]))
        self.default: dict[str, str] = dict(r.get("source_default") or {})
        self.sources = set(self.default) | {s for s, _c, _k in self.rules}

    def grade(self, rec: Mapping[str, Any], src: str) -> tuple[str | None, bool]:
        """(등급, 원천 기본으로 정했나)."""
        for s, conds, cls in self.rules:
            if s != src:
                continue
            ok = True
            for path, vals in conds:
                has, v = field_value(rec, path)
                if not (has and isinstance(v, str) and squash(v) in vals):
                    ok = False
                    break
            if ok:
                return cls, False
        c = self.default.get(src)
        return c, c is not None

    def epochs(self) -> dict[str, int]:
        return {k: int(v["epochs"]) for k, v in self.classes.items()}

    def share_of(self, cls: str, run_share: float) -> float:
        s = self.classes[cls].get("sample_share")
        return float(run_share if s is None else s)


# ── 생성된 사본 끝 ──


# ───────────────────────────── 생성된 사본 — 대조·생성(개발 시점) ─────────────────────────────


def _segments(src: str) -> dict[str, str]:
    """최상위 함수·클래스의 소스 조각과 전역 대입 줄(COPIED_GLOBALS)."""
    t = ast.parse(src)
    out: dict[str, str] = {}
    for n in t.body:
        if isinstance(n, ast.FunctionDef | ast.ClassDef) and n.name in COPIED:
            out[n.name] = ast.get_source_segment(src, n) or ""
        elif (
            isinstance(n, ast.Assign)
            and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in COPIED_GLOBALS
        ):
            out[n.targets[0].id] = ast.get_source_segment(src, n) or ""
    return out


def copies_diff(root: Path = REPO_ROOT) -> list[str]:
    """사본이 원본과 같은가 — 원본이 없으면(저장소 밖 설치) 그 사실을 적음."""
    origin = root / ORIGIN
    if not origin.is_file():
        return [f"relgrade 사본 원본을 찾지 못함({ORIGIN}) — 저장소 뿌리에서 실행"]
    want = _segments(origin.read_text(encoding="utf-8"))
    got = _segments(Path(__file__).read_text(encoding="utf-8"))
    out: list[str] = []
    for name in (*COPIED, *COPIED_GLOBALS):
        if want.get(name) is None:
            out.append(f"relgrade.{name}: 원본 {ORIGIN} 에 없음")
        elif got.get(name) != want[name]:
            out.append(f"relgrade.{name} ≠ {ORIGIN} 의 {name} — `toolspec --sync-copies`")
    return out


def sync_copies(root: Path = REPO_ROOT) -> None:
    want = _segments((root / ORIGIN).read_text(encoding="utf-8"))
    me = Path(__file__)
    s = me.read_text(encoding="utf-8")
    a = s.index(_BEGIN) + len(_BEGIN)
    b = s.index(_END, a)
    block = "\n\n\n".join(want[n] for n in COPIED)
    me.write_text(s[:a] + "\n\n" + block + "\n\n\n" + s[b:], encoding="utf-8")
