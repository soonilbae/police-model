# vendored from: packages/pmodel-gen/src/pmodel_gen/selection.py
# sha256: 82bad14f045ce1a4aad3b961c12c2a87122a5a584c289be25b5eed62d2b37dee
# SPDX-License-Identifier: Apache-2.0
"""생성 범위 고르기(엔진 gc-11 — 사람 결정 D2-0498 ②③) — 해시 몫·원천별 부분 몫·경찰 소관 거름·원천 필드 거름을 세 생성 도구가 같은 규칙으로.

**해시 몫(`part`)** — 조각 id(또는 문서 id)의 sha256 으로 정한 몫 번호 `bucket(salt, key, of)` 가 `take` 안인 조각만 이 run 의 범위다.
시범 = 몫 일부(예 20 중 [0] = 5%), 전체 = 몫 없음(null). 몫 번호는 시드·입력 산출과 무관하게 조각 id 로만 정해지므로 **시범 run 의 자리는 전체 run 의
같은 자리와 같은 요청 바이트**가 된다(단위 열쇠·호출 시드에 run 쪽 파라미터가 들지 않음 — keys.py). 전체 run 이 시범 단위 장부를 `reuse` 로 읽으면 시범 몫은
캐시로 그대로 다시 나온다(보낸 호출 0). 그러려면 도구는 **run 전체에 걸친 결정(설명형 몫 상한·이웃 조각 색인·보존 조항 대응 따위)을 몫으로 거르기 전의
입력 전부로** 지어야 한다 — 몫은 「전체 run 의 결과를 몫 안 조각으로 줄인 것」이어야 하기 때문.

**원천별 부분 몫(`subsets`)** — 층 이름 → 해시 몫. 그 층 조각만 몫으로 줄인다(예: 논문 다르게쓰기 10% = 조각 id, 형사 판례 문서 절반 = 문서 id).
층마다 소금이 달라(`gen.subset:<층>`) 시범 몫과 독립이다(같은 소금이면 시범 5% 가 논문 10% 의 안이나 밖에 통째로 몰림).

**경찰 소관 거름(`police_ministries`)** — sftgen `ministries_of` 의 규칙 그대로(계약 docs/tools/sftgen.md §5.3 · GE107): 법령 층은 원천 필드
`metadata.src.소관부처`, 행정규칙 층은 `metadata.src.소관부처명`(쉼표로 나눈 값 하나라도 목록 안이면 남김). 그 밖 층은 거르지 않는다. 필드가 비면 뺀다
(한글 파일 행정규칙 — 원천 필드가 없어 소관을 알 수 없음, 제목으로 추측하지 않음).

**원천 필드 거름(`src_filters`)** — 층 이름 → {원천 필드: 허용 값 목록}(예 판례: {사건종류명: [형사]}). 그 층 조각은 필드 값(쉼표로 나눈 값 하나라도)이
목록 안이어야 남는다. 필드가 없거나 비면 뺀다.

해시 몫으로 빠진 조각은 **단위 장부에 줄을 남기지 않는다**(표본 실행 `limit` 과 같은 뜻 — 시범 장부가 전체 장부의 부분집합이 되게). 소관·원천 필드로 빠진
조각은 도구가 생성 전 제외(`skipped(ministry)`·`skipped(src_field)`)로 장부에 적는다 — 그 판정은 몫과 무관해 시범·전체에서 같다.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

#: 해시 몫 소금 — 바꾸면 모든 시범 몫이 바뀐다(판 올림 사안)
PART_SALT = "gen.part"
SUBSET_SALT = "gen.subset"
#: 소관 거름을 하는 층(원천 필드 이름) — sftgen 계약 §5.3
MINISTRY_FIELDS: Mapping[str, str] = {"law": "소관부처", "admrule": "소관부처명"}
#: 생성 전 제외 이유(도구 장부의 `skipped(<이유>)`)
SKIP_MINISTRY = "ministry"
SKIP_SRC_FIELD = "src_field"


class HashPart(BaseModel):
    """해시 몫 — 키(조각 id 또는 문서 id)의 sha256 앞 8바이트를 `of` 로 나눈 나머지가 `take` 안인 것만."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    of: int = Field(ge=2, le=10000)
    take: list[int] = Field(min_length=1)
    by: Literal["chunk", "doc"] = "chunk"

    @model_validator(mode="after")
    def _take_in_range(self) -> Self:
        bad = [t for t in self.take if not 0 <= t < self.of]
        if bad:
            raise ValueError(f"take 의 몫 번호 {bad} 가 0..{self.of - 1} 밖")
        if len(set(self.take)) != len(self.take):
            raise ValueError(f"take 에 같은 몫 번호가 두 번: {self.take}")
        return self

    @property
    def share(self) -> float:
        return len(self.take) / self.of


def bucket(salt: str, key: str, of: int) -> int:
    """몫 번호 — 시드·입력 산출과 무관(조각 id·문서 id 만)."""
    h = hashlib.sha256(f"{salt}:{key}".encode()).digest()
    return int.from_bytes(h[:8], "big") % of


def part_key(row: Mapping[str, Any], by: str) -> str:
    if by == "doc":
        return str(((row.get("metadata") or {}).get("chunk") or {}).get("doc_id"))
    return str(row["id"])


def in_part(part: HashPart | None, row: Mapping[str, Any], salt: str = PART_SALT) -> bool:
    if part is None:
        return True
    return bucket(salt, part_key(row, part.by), part.of) in set(part.take)


def _split_values(v: Any) -> list[str]:
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


def ministries_of(row: Mapping[str, Any], stratum: str | None) -> list[str] | None:
    """소관 거름 재료 — 법령 `metadata.src.소관부처` · 행정규칙 `metadata.src.소관부처명`(쉼표로 나눈 값). 그 밖 층은 None(거르지 않음)."""
    fld = MINISTRY_FIELDS.get(stratum or "")
    if fld is None:
        return None
    src = (row.get("metadata") or {}).get("src") or {}
    return [x.strip() for x in str(src.get(fld) or "").split(",") if x.strip()]


def ministry_out(
    row: Mapping[str, Any], stratum: str | None, allowed: Sequence[str] | None
) -> bool:
    """소관 거름에 걸리나(참 = 뺌). `allowed` 가 None 이면 거르지 않음."""
    if allowed is None:
        return False
    mins = ministries_of(row, stratum)
    return mins is not None and not (set(mins) & set(allowed))


def src_field_out(
    row: Mapping[str, Any],
    stratum: str | None,
    filters: Mapping[str, Mapping[str, Sequence[str]]] | None,
) -> bool:
    """원천 필드 거름에 걸리나(참 = 뺌) — 그 층에 거름이 있으면 필드마다 값 하나라도 허용 목록 안이어야 남음."""
    rules = (filters or {}).get(stratum or "")
    if not rules:
        return False
    src = (row.get("metadata") or {}).get("src") or {}
    for fld, allowed in rules.items():
        if not set(_split_values(src.get(fld))) & set(allowed):
            return True
    return False


def gate_reason(p: Any, row: Mapping[str, Any], stratum: str | None) -> str | None:
    """생성 전 제외 이유(소관 → 원천 필드 순) — 없으면 None. `p` 는 `GenParamsBase` 를 이은 파라미터."""
    if ministry_out(row, stratum, getattr(p, "police_ministries", None)):
        return SKIP_MINISTRY
    if src_field_out(row, stratum, getattr(p, "src_filters", None)):
        return SKIP_SRC_FIELD
    return None


@dataclass
class Selection:
    """해시 몫 고르기 결과 계수 — measure `<도구>.selection` 재료."""

    n_input: int = 0
    kept: int = 0
    out_of_part: int = 0
    out_of_subset: Counter[str] = field(default_factory=Counter)
    part: dict[str, Any] | None = None
    subsets: dict[str, Any] | None = None
    #: 범위 안 조각 가운데 소관·원천 필드 거름으로 생성 전에 뺀 수(도구가 채움 — 이유 → 수)
    gated: Counter[str] = field(default_factory=Counter)

    def measure(self) -> dict[str, Any]:
        return {
            "input_chunks": self.n_input,
            "in_scope_chunks": self.kept,
            "out_of_part": self.out_of_part,
            "out_of_subset": dict(sorted(self.out_of_subset.items())),
            "part": self.part,
            "subsets": self.subsets,
            "gated": dict(sorted(self.gated.items())),
        }


def take_rows[T_](
    p: Any,
    rows: Iterable[T_],
    stratum_of: Callable[[T_], str | None],
    row_of: Callable[[T_], Mapping[str, Any]] = lambda r: r,  # type: ignore[assignment,return-value]
) -> tuple[list[T_], Selection]:
    """해시 몫(`p.part`)·원천별 부분 몫(`p.subsets`)으로 이 run 의 범위 조각만 — 순서 그대로. 빠진 조각은 장부에 남기지 않음(모듈 머리 글)."""
    part: HashPart | None = getattr(p, "part", None)
    subsets: Mapping[str, HashPart] = getattr(p, "subsets", None) or {}
    sel = Selection(
        part=None if part is None else part.model_dump(mode="json"),
        subsets=None
        if not subsets
        else {k: v.model_dump(mode="json") for k, v in sorted(subsets.items())},
    )
    out: list[T_] = []
    for it in rows:
        sel.n_input += 1
        row = row_of(it)
        if not in_part(part, row):
            sel.out_of_part += 1
            continue
        st = stratum_of(it)
        sub = subsets.get(st or "")
        if sub is not None and not in_part(sub, row, f"{SUBSET_SALT}:{st}"):
            sel.out_of_subset[st or ""] += 1
            continue
        out.append(it)
    sel.kept = len(out)
    return out, sel
