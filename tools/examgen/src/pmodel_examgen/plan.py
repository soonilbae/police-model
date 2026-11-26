# SPDX-License-Identifier: Apache-2.0
"""닻 고르기(`eg.units` — 엔진 `prepare` 훅, docs/tools/examgen.md §3) — 풀 레코드 → 단위. 결정적(시각·난수·파일·네트워크 없음).

- 풀의 원천이 네 원천(법령·판례·교재·매뉴얼) 밖이면 단위가 아니라 시작 전 거부(precheck `inputs.pool_source`) — 여기서는 `source_not_allowed` 로 건너뜀(이중 방어).
- 보존 목록(문서째 · 조항 단위 — 엔진 `HeldUnits`)의 문장은 `held_out` 로 건너뜀(풀이 이미 뺐지만 생성 공통 보증을 같은 셈으로 다시 — 계약 §3).
- 과목 몫(`anchor_quota`): 과목 층마다 `sha256("eganc:<seed>:<문장 열쇠>")` 순 앞 n(표에 없는 과목 0, null = 전부). 표본(`limit`): 고른 닻을 같은 순으로 앞 N. 참 보기 판정(true_vet) 켬이면 두 차례 모두 앞에 `sha256("egtop:<seed>:<주제 열쇠>")` 를 둬 주제째 고름(eg-anchor-2 — 계약 §17.4 ⑹).
  고르지 않은 닻은 장부에 줄을 남기지 않는다(엔진 생성 범위 고르기와 같은 규칙). 건너뛴 닻은 줄을 남긴다.
- ★ EG2c(조율자 처분 D2-0708 ①②) — 과목 목표(`subject_targets`)·「그 밖」 상한(`subject_other_max`)·조마다 상한(`article_share_max`). 셋 모두 null 이면
  위 고르기 그대로(같은 코드 길 — 산출 바이트 같음). 하나라도 주면 `choose` 가 고른다(아래 docstring). 과목 목표와 `anchor_quota` 는 함께 못 줌(precheck).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .params import SOURCES_ALLOWED

#: 닻 고르기 판(장부·measure 에 남음 — 고르는 법을 바꾸면 올림)
ANCHOR_RULE = "eg-anchor-2"  # 판 2(EG2b): true_vet 켬이면 주제째 고름 — 참 보기 후보가 채택 닻에 묶여(계약 §17.4 ⑵) 표본이 주제마다 흩어지면 문항(주제 안 서로 다른 단위 넷)을 못 지음


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass
class ExamUnit:
    """단위 = 풀의 문장 하나(닻). `text` = 원문 문장(판정 칸 인용 재대조 원천), `sha256` = 단위 열쇠의 입력 글 지문(원문 문장 sha256)."""

    id: str
    sha256: str
    text: str
    rec: Mapping[str, Any] = field(default_factory=dict)
    skip_reason: str | None = None
    assignment: str | None = None
    stratum: str = ""

    @property
    def source(self) -> str:
        return str((self.rec.get("meta") or {}).get("source") or "")

    @property
    def subject(self) -> str:
        return str((self.rec.get("meta") or {}).get("subject") or "")

    @property
    def doc_id(self) -> str:
        return str((self.rec.get("anchor") or {}).get("doc_id") or "")

    @property
    def neighbors(self) -> list[Mapping[str, Any]]:
        return list(self.rec.get("neighbors") or [])


@dataclass
class Plan:
    units: list[ExamUnit]
    n_input: int
    skipped: dict[str, int]
    by_subject: dict[str, dict[str, int]]  # 과목 → {pool, held_out, chosen}
    ids: set[str]
    #: ★ EG2c 과목 목표·조 상한을 준 실행만 — 없으면 None(measure 칸을 쓰지 않음 — 옛 산출 바이트 그대로)
    targets: dict[str, Any] | None = None


def anchor_order(seed: int, key: str) -> str:
    return sha(f"eganc:{seed}:{key}")


def unit_order(seed: int, u: ExamUnit, topical: bool) -> tuple[str, ...]:
    """닻 차례 — 기본 sha256(eganc:seed:열쇠). topical(true_vet 켬)이면 앞에 sha256(egtop:seed:주제 열쇠)를 둬 주제째 이어지게."""
    k = (anchor_order(seed, u.id), u.id)
    if not topical:
        return k
    tk = str((u.rec.get("meta") or {}).get("topic_key") or "")
    return (sha(f"egtop:{seed}:{tk}"), *k)


@dataclass(frozen=True)
class HeldIndex:
    """보존 목록의 한 번 지은 색인 — 문서째 보존 문서 id · 문서 id → 항목 열쇠 집합.

    엔진 `HeldUnits.whole_docs`·`items` 는 부를 때마다 줄 전부를 다시 훑는 속성이라(보존 줄 수십만), 닻마다 부르면 풀 크기 × 보존 줄 수가 된다
    (EG2b ㉠: 법령 풀 12,318 에 `--limit 300` 이 닻 고르기에서만 닻 160 개에 41 초 — 다 고르려면 약 53 분). 여기서 한 번만 짓는다."""

    whole_docs: frozenset[str]
    items: Mapping[str, frozenset[str]]
    docs_only: bool = False


def held_index(held: Any) -> HeldIndex:
    """엔진 `HeldUnits`·문서 id 집합·이미 지은 색인 → `HeldIndex`(멱등)."""
    if isinstance(held, HeldIndex):
        return held
    if hasattr(held, "whole_docs"):
        return HeldIndex(frozenset(held.whole_docs), dict(held.items))
    return HeldIndex(frozenset(str(x) for x in (held or ())), {}, docs_only=True)


def is_held(rec: Mapping[str, Any], held: Any) -> bool:
    """닻이 보존 목록에 있나 — 문서째 보존(문서 id) · 조항 단위(문서 id + 풀의 unit_key). `held` = 엔진 HeldUnits·문서 id 집합·`HeldIndex`.
    여러 번 부르는 곳은 `held_index` 로 한 번 지어 넘긴다(엔진 속성은 부를 때마다 다시 셈)."""
    hx = held_index(held)
    doc = str((rec.get("anchor") or {}).get("doc_id") or "")
    if doc in hx.whole_docs:
        return True
    if hx.docs_only:
        return False
    uk = (rec.get("meta") or {}).get("unit_key")
    return uk is not None and str(uk) in hx.items.get(doc, frozenset())


def plan_units(ctx: Any, rows: Iterable[Mapping[str, Any]], held: Any) -> Plan:
    """`eg.units` — 풀 레코드 → 단위(id 순). `ctx.params` 에서 seed·anchor_quota·limit 를 읽음."""
    p = ctx.params
    rows = list(rows)
    held = held_index(held)
    skipped: Counter[str] = Counter()
    by_subject: dict[str, dict[str, int]] = {}
    units: list[ExamUnit] = []
    cands: list[ExamUnit] = []
    for r in rows:
        meta = r.get("meta") or {}
        anc = r.get("anchor") or {}
        text = str(anc.get("text") or "")
        u = ExamUnit(
            id=str(r["id"]),
            sha256=sha(text),
            text=text,
            rec=r,
            stratum=str(meta.get("source") or ""),
        )
        subj = str(meta.get("subject") or "")
        bs = by_subject.setdefault(subj, {"pool": 0, "held_out": 0, "chosen": 0})
        bs["pool"] += 1
        if u.source not in SOURCES_ALLOWED:
            u.skip_reason = "source_not_allowed"
        elif is_held(r, held):
            u.skip_reason = "held_out"
            bs["held_out"] += 1
        if u.skip_reason is not None:
            skipped[u.skip_reason] += 1
            units.append(u)
        else:
            cands.append(u)
    quota = p.anchor_quota
    topical = bool(getattr(p, "true_vet", False))
    targets_info: dict[str, Any] | None = None
    if any(getattr(p, k, None) is not None for k in TARGET_PARAMS):
        chosen, targets_info = choose(p, cands, topical)
        for u in chosen:
            by_subject[u.subject]["chosen"] += 1
        units += chosen
        units.sort(key=lambda x: x.id)
        return Plan(
            units,
            len(rows),
            dict(sorted(skipped.items())),
            dict(sorted(by_subject.items())),
            {u.id for u in units},
            targets_info,
        )
    chosen: list[ExamUnit] = []
    by_subj: dict[str, list[ExamUnit]] = {}
    for u in cands:
        by_subj.setdefault(u.subject, []).append(u)
    for subj, us in sorted(by_subj.items()):
        us.sort(key=lambda x: unit_order(p.seed, x, topical))
        n = len(us) if quota is None else int(quota.get(subj, 0))
        chosen += us[:n]
    chosen.sort(key=lambda x: unit_order(p.seed, x, topical))
    if p.limit is not None:
        chosen = chosen[: p.limit]
    for u in chosen:
        by_subject[u.subject]["chosen"] += 1
    units += chosen
    units.sort(key=lambda x: x.id)
    return Plan(
        units,
        len(rows),
        dict(sorted(skipped.items())),
        dict(sorted(by_subject.items())),
        {u.id for u in units},
    )


#: ★ EG2c 닻 고르기의 과목 목표·조 상한 파라미터(셋 모두 null 이면 옛 고르기 그대로)
TARGET_PARAMS = ("subject_targets", "subject_other_max", "article_share_max")
#: 판례 문장 주제가 조 단위인 꼴(EX1e ex-item-4 — 「법령ID:제N조」·「…제N조의M」)
ARTICLE_TOPIC = re.compile(r"^\d{6}:제\d+조(?:의\d+)?$")
#: 과목 목표의 「그 밖」 이름(과목 표 EG_SUBJECTS_V1 의 마지막 — 목표 비중이 아니라 상한 subject_other_max 로만 다룸)
OTHER = "그 밖"


def article_key(u: ExamUnit) -> str | None:
    """같은 「조」 열쇠 — 법령 문장 = 법령 ID(topic_key) + 조(unit_key), 판례 문장 = 문장 주제 조(topic_key 「법령ID:제N조」 — EX1e ex-item-4).
    교재·매뉴얼(text)과 조를 못 읽는 판례(EX1e 전 풀의 장 단위 주제 「001692:제1편제2장」)는 None(조 상한 밖)."""
    meta = u.rec.get("meta") or {}
    fam, tk = meta.get("family"), str(meta.get("topic_key") or "")
    if fam == "norm":
        uk = str(meta.get("unit_key") or "")
        return f"{tk}:{uk}" if tk and uk else None
    if fam == "case" and ARTICLE_TOPIC.match(tk):
        return tk
    return None


def _largest_remainder(total: int, weights: Mapping[str, float]) -> dict[str, int]:
    """total 을 비중대로 나눔(최대 나머지 — 합이 정확히 total, 동률은 과목 이름 차례)."""
    w = {k: v for k, v in weights.items() if v > 0}
    sw = sum(w.values())
    if total <= 0 or sw <= 0:
        return dict.fromkeys(weights, 0)
    raw = {k: total * v / sw for k, v in w.items()}
    out = {k: math.floor(x + 1e-9) for k, x in raw.items()}
    rest = total - sum(out.values())
    for k in sorted(w, key=lambda k: (-(raw[k] - out[k]), k))[: max(rest, 0)]:
        out[k] += 1
    return {k: out.get(k, 0) for k in weights}


def _walk(us: list[ExamUnit], n: int, cap: int | None, used: Counter[str]) -> list[ExamUnit]:
    """차례대로 앞 n — 조 상한 cap 에 닿은 조의 닻은 건너뜀(used = 조마다 이미 고른 수, 과목 사이 공유)."""
    out: list[ExamUnit] = []
    for u in us:
        if len(out) >= n:
            break
        ak = article_key(u) if cap is not None else None
        if ak is not None and used[ak] >= cap:  # type: ignore[operator]
            continue
        if ak is not None:
            used[ak] += 1
        out.append(u)
    return out


def _capped_avail(us: list[ExamUnit], cap: int | None) -> int:
    """조 상한 아래 고를 수 있는 닻 수(조 없는 닻은 그대로)."""
    if cap is None:
        return len(us)
    per: Counter[str] = Counter()
    n = 0
    for u in us:
        ak = article_key(u)
        if ak is None:
            n += 1
        else:
            per[ak] += 1
    return n + sum(min(c, cap) for c in per.values())


def choose(p: Any, cands: list[ExamUnit], topical: bool) -> tuple[list[ExamUnit], dict[str, Any]]:
    """★ EG2c 닻 고르기 — 과목 목표 · 「그 밖」 상한 · 조마다 상한(결정적 — 차례는 옛 고르기와 같은 sha256 순).

    목표 크기 tgt = limit(없으면 고를 수 있는 닻 전부 — 조 상한 아래).
    ① 과목 목표(`subject_targets` — 과목 → 비중, 합이 1 이 아니어도 됨): 이 풀에 닻이 있는 과목만으로 비중을 다시 나눠(「원천 안」 — 풀에 없는 과목 몫은
       다른 원천이 채움) 과목 몫 = tgt × (1 − 「그 밖」 상한) 을 최대 나머지로. 몫이 풀보다 크면 있는 만큼만(모자람은 measure `short` — 다른 과목으로 돌리지 않음).
       목표에 없는(또는 비중 0) 과목은 0. 「그 밖」은 비중으로 받지 않음(상한으로만).
    ② 「그 밖」(`subject_other_max` — 고른 닻 전체 가운데 비중 상한): 그 밖 ≤ ⌊tgt × r⌋ 이고 ≤ ⌊고른 과목 닻 × r/(1−r)⌋(고른 전체의 r 이하). null 이면 상한 없음 —
       과목 목표가 있으면 tgt 에서 과목 닻을 뺀 나머지, 없으면 그 밖도 다른 과목처럼 전부.
       과목 목표 없이 이것만 주면: 그 밖 밖의 과목은 전부(anchor_quota 가 있으면 그 몫) + 그 밖은 위 상한.
    ③ 조마다 상한(`article_share_max` — 고른 닻 전체 가운데 한 조의 비중 상한): 한 조 ≤ max(1, ⌊고른 전체 × a⌋). 고른 전체가 상한에 따라 줄면 상한도 다시 셈(고정점 —
       줄기만 하므로 끝남). 조 열쇠는 `article_key`(교재·매뉴얼은 밖).
    limit 는 과목 목표가 있으면 tgt 로만 쓰고(몫 합 ≤ tgt), 없으면 옛 고르기처럼 고른 닻을 차례대로 앞 limit.
    """
    targets: Mapping[str, float] | None = getattr(p, "subject_targets", None)
    r: float | None = getattr(p, "subject_other_max", None)
    a: float | None = getattr(p, "article_share_max", None)
    quota: Mapping[str, int] | None = getattr(p, "anchor_quota", None)
    limit: int | None = getattr(p, "limit", None)
    by_subj: dict[str, list[ExamUnit]] = {}
    for u in cands:
        by_subj.setdefault(u.subject, []).append(u)
    for us in by_subj.values():
        us.sort(key=lambda x: unit_order(p.seed, x, topical))

    def pick(cap: int | None) -> tuple[list[ExamUnit], dict[str, dict[str, Any]], int]:
        used: Counter[str] = Counter()
        avail = {s: _capped_avail(us, cap) for s, us in by_subj.items()}
        tgt = limit if limit is not None else sum(avail.values())
        rows: dict[str, dict[str, Any]] = {}
        got: list[ExamUnit] = []
        if targets is not None:
            named = {s: float(targets.get(s, 0) or 0) for s in by_subj if s != OTHER}
            present = {s: w for s, w in named.items() if w > 0 and avail.get(s, 0) > 0}
            reserve = 0 if r is None or not avail.get(OTHER) else math.floor(tgt * r + 1e-9)
            want = _largest_remainder(tgt - reserve, present)
            n_named = 0
            for s in sorted(by_subj):
                if s == OTHER:
                    continue
                w = want.get(s, 0)
                take = _walk(by_subj[s], w, cap, used)
                got += take
                n_named += len(take)
                rows[s] = {
                    "weight": named.get(s, 0.0),
                    "want": w,
                    "available": avail[s],
                    "chosen": len(take),
                    "short": max(w - len(take), 0),
                }
            if OTHER in by_subj:
                if r is None:
                    w = max(tgt - n_named, 0)
                else:
                    w = math.floor(tgt * r + 1e-9)
                    if r < 1:
                        w = min(w, math.floor(n_named * r / (1 - r) + 1e-9))
                take = _walk(by_subj[OTHER], w, cap, used)
                got += take
                rows[OTHER] = {
                    "weight": None,
                    "want": w,
                    "available": avail[OTHER],
                    "chosen": len(take),
                    "short": max(w - len(take), 0),
                }
            got.sort(key=lambda x: unit_order(p.seed, x, topical))
            return got, rows, tgt
        n_named = 0
        for s in sorted(by_subj):
            if s == OTHER:
                continue
            w = avail[s] if quota is None else int(quota.get(s, 0))
            take = _walk(by_subj[s], w, cap, used)
            got += take
            n_named += len(take)
        if OTHER in by_subj:
            w = avail[OTHER] if quota is None else int(quota.get(OTHER, 0))
            if r is not None:
                lim_o = math.floor(n_named * r / (1 - r) + 1e-9) if r < 1 else w
                w = min(w, lim_o)
            got += _walk(by_subj[OTHER], w, cap, used)
        got.sort(key=lambda x: unit_order(p.seed, x, topical))
        if limit is not None:
            got = got[:limit]
        for s, us in sorted(by_subj.items()):
            ids = {id(u) for u in us}
            rows[s] = {
                "weight": None,
                "want": None,
                "available": avail[s],
                "chosen": sum(1 for u in got if id(u) in ids),
                "short": None,
            }
        return got, rows, tgt

    cap: int | None = None
    total = limit if limit is not None else len(cands)
    rounds = 0
    while True:
        rounds += 1
        cap = None if a is None else max(1, math.floor(total * a + 1e-9))
        got, rows, tgt = pick(cap)
        nxt = None if a is None else max(1, math.floor(len(got) * a + 1e-9))
        if a is None or nxt == cap or rounds >= 64:
            break
        total = len(got)
    per = Counter(k for u in got if (k := article_key(u)) is not None)
    top = per.most_common(5)
    info: dict[str, Any] = {
        "target_total": tgt,
        "chosen": len(got),
        "subject_other_max": r,
        "by_subject": dict(sorted(rows.items())),
        # 목표 비중이 있는데 이 풀에 닻이 하나도 없는 과목(몫 0 이 아니라 「이 원천에 없음」 — 다른 원천이 채우거나 아무도 못 채움)
        "not_in_pool": None
        if targets is None
        else sorted(s for s, w in targets.items() if w and s not in by_subj),
        "article": None
        if a is None
        else {
            "share_max": a,
            "cap": cap,
            "rounds": rounds,
            "articles": len(per),
            "max_share": round(top[0][1] / len(got), 4) if top and got else None,
            "top": [[k, n] for k, n in top],
            "no_article": sum(1 for u in got if article_key(u) is None),
        },
    }
    return got, info


__all__ = [
    "ANCHOR_RULE",
    "ExamUnit",
    "HeldIndex",
    "Plan",
    "OTHER",
    "TARGET_PARAMS",
    "anchor_order",
    "article_key",
    "choose",
    "held_index",
    "unit_order",
    "is_held",
    "plan_units",
]
