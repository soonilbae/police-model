# SPDX-License-Identifier: Apache-2.0
"""문항 꼴 표지 규칙 `cf-1`(사례 꼴)·`tm-1`(과제표) — docs/tools/eval.md §18.3.

규칙의 바이트 정본은 `rules/forms_rules.json`(이 도구 안 파일)이고 그 sha256 이 표지 산출 머리에 들어간다. 이 모듈은 그 파일을 읽어
(원천, 하위 과제, 질문·보기 글) → (case_form, basis, signals, src_type) 을 정한다. 순수 함수 — 입력만 같으면 누가 돌려도 같은 표지.
재료는 `prompt.question` 과 `prompt.options[].text` 를 줄바꿈으로 이은 글뿐이다(정답·해설·근거 칸은 보지 않는다).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RULES_PATH = Path(__file__).resolve().parent / "rules" / "forms_rules.json"
CASE_FORMS = ("case", "other", "unmarked")
BASES = ("rule", "task", "none")
RULE = "cf-1"
TASK_MAP = "tm-1"
METHODS = ("cf-1", "task_case", "task_other", "unmarked")


class UnmappedSource(Exception):  # noqa: N818 — 계약 오류 이름(forms_source_unmapped)과 짝
    """원천 또는 그 원천의 하위 과제가 과제표(tm-1)에 없음 — 오류 이름 forms_source_unmapped."""


@dataclass(frozen=True)
class Mark:
    case_form: str  # case | other | unmarked
    basis: str  # rule | task | none
    signals: tuple[str, ...]
    src_type: str | None


class Rules:
    def __init__(self, path: Path = RULES_PATH) -> None:
        raw = path.read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        doc = json.loads(raw.decode("utf-8"))
        self.rule: str = doc["rule"]
        self.task_map: str = doc["task_map"]
        self.signals: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
            (s["name"], re.compile(s["pattern"])) for s in doc["signals"]
        )
        self.src_types: tuple[str, ...] = tuple(doc["src_types"])
        self.sources: dict[str, dict[str, Any]] = doc["sources"]

    def method_for(self, source: str, subset: str | None) -> str:
        spec = self.sources.get(source)
        if spec is None:
            raise UnmappedSource(f"원천 `{source}` 가 과제표 {self.task_map} 에 없음")
        sub = subset or ""
        for e in spec["subsets"]:
            if sub.startswith(e["prefix"]):
                return str(e["method"])
        raise UnmappedSource(
            f"원천 `{source}` 의 하위 과제 `{sub}` 가 과제표 {self.task_map} 에 없음"
        )

    def has_src_type(self, source: str) -> bool:
        return bool(self.sources.get(source, {}).get("src_type"))

    def signals_in(self, material: str) -> tuple[str, ...]:
        return tuple(name for name, rx in self.signals if rx.search(material))

    def mark(
        self, source: str, subset: str | None, material: str, type2: str | None = None
    ) -> Mark:
        """한 문항의 표지. type2 = 기출 원천 칸 `metadata.src.type2`(기출 원천이 아니면 무시)."""
        method = self.method_for(source, subset)
        src_type = None
        if self.has_src_type(source):
            src_type = type2 if type2 in self.src_types else None
        if method == "cf-1":
            sig = self.signals_in(material)
            return Mark("case" if sig else "other", "rule", sig, src_type)
        if method == "task_case":
            return Mark("case", "task", (), src_type)
        if method == "task_other":
            return Mark("other", "task", (), src_type)
        return Mark("unmarked", "none", (), src_type)  # unmarked


_RULES: Rules | None = None


def rules() -> Rules:
    global _RULES  # noqa: PLW0603 — 읽기 전용 캐시(같은 파일이면 같은 값)
    if _RULES is None:
        _RULES = Rules()
    return _RULES


def material_of(question: str | None, options: list[str]) -> str:
    return "\n".join([question or "", *options])
