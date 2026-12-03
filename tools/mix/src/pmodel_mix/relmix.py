# SPDX-License-Identifier: Apache-2.0
"""blend 판 14(mix.md §46) 규칙 둘의 순수 함수 — 과목 관련성 등급 `rel-1` · 원천 간 같은 판결 하나 `xdup-1`(선고일 정규화 `date-norm-1`).

판정자는 원천이 적어 둔 칸만 본다(제목·본문 휴리스틱 없음). blendmix 가 문서를 흘려 읽으며 부르고, 사후 검사가 산출·입력에서 다시 부른다
(같은 함수 — 계획과 사후 검사의 판정이 갈라지지 않게).

설계 범위 안의 결정(구현 절 mix.md §47 에 적음):
- 일련번호 칸 값이 정수(불 아님)면 그 십진 글로 읽음 — ㉠ 2026-12-03 실데이터: 판례 원천 `판례정보일련번호`·115 `판례일련번호` 는 정수, 행정법·형사법
  원천 `판례일련번호` 는 숫자 글. 글이면 앞뒤 공백을 지운 뒤 ASCII 숫자만일 때만 값. 앞자리 0 은 그대로(글 같음 비교).
- 선고일 칸 값이 정수면 십진 글로 읽어 `date-norm-1` 에 넣음(판례 원천 `선고일자` 는 8자리 정수 ㉠). null·빈 글은 「칸 없음」(확인 생략).
- 사건번호·법원명은 글일 때만 값(NFC 뒤 모든 공백 지움). 아니면 「칸 없음」.
"""

from __future__ import annotations

import datetime
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping
from typing import Any

REL_RULE = "rel-1"
XDUP_RULE = "xdup-1"
DATE_RULE = "date-norm-1"
CASE_RULE = "case-set-1"  # 판 14 §46.10 ④(Q-rel-5 답): 병합 사건번호를 펼친 집합 포함으로 사건번호 확인을 넓힘
AQA_RULE = "aqa-1"
TIERS = ("direct", "indirect", "unrelated")
#: xdup-1 계약 상수(§46.3) — 잇기 칸(지울 쪽 · 남길 쪽)과 확인 칸
DEL_SERIAL = "판례일련번호"
KEEP_SERIAL = "판례정보일련번호"
CASE_NO = "사건번호"
DECIDED = "선고일자"
COURT = "법원명"
#: 남길 쪽 문서를 뺀 거름 이름(측정 keeper_excluded 의 열쇠 — 문서 장부 사유와 같은 이름)
KEEPER_FILTERS = ("excluded_upstream", "doc_role", "exclude_doc", "exclude_doc_v01", "kci_gate")
MISMATCH = ("case_number", "date", "date_unread")
#: 확인 셈 넷(§46.10 ③ Q-rel-2 답 — 서로 배타, 합 = 확인 통과 수): 사건번호·선고일 둘 다 대조 · 사건번호만 · 선고일만 · 둘 다 생략(번호만)
CONFIRMED = ("both", "case_number_only", "date_only", "serial_only")
CROSS_DUP = "cross_dup"  # 문서·문항 장부 사유(xdup-1 로 뺀 지울 쪽 문서 · 그 문서의 문답)

_WS = re.compile(r"\s+")
_D8 = re.compile(r"^([0-9]{4})([0-9]{2})([0-9]{2})$")
_DSEP = re.compile(r"^([0-9]{4})[-./]\s*([0-9]{1,2})[-./]\s*([0-9]{1,2})$")
_DKO = re.compile(r"^([0-9]{4})\s*년\s*([0-9]{1,2})\s*월\s*([0-9]{1,2})\s*일$")
_DIGITS = re.compile(r"^[0-9]+$")
#: case-set-1 — 괄호 (…) 안 글(「(병합)」·「(반소)」 등) · 조각 나눔 「,」「·」 · 온전한 사건번호 `숫자 2~4 + 한글 1~5 + 숫자`
_PAREN = re.compile(r"\([^()]*\)")
_CASE_SPLIT = re.compile(r"[,·]")
_CASE_FULL = re.compile(r"^([0-9]{2,4}[가-힣]{1,5})([0-9]+)$")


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


# ───────────────────────────── rel-1 ─────────────────────────────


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


def raw_epochs(raw: Mapping[str, Any]) -> dict[str, int]:
    """본문 params 의 등장 수 표 — relevance 가 있으면 등급 epochs, 아니면 epochs_max(사후 검사용)."""
    rel = raw.get("relevance")
    if isinstance(rel, Mapping):
        return {k: int(v["epochs"]) for k, v in (rel.get("classes") or {}).items()}
    return dict(raw.get("epochs_max") or {})


def relevance_measure(
    grader: Grader,
    rows: list[tuple[str, str, int, int, bool]],
) -> dict[str, Any]:
    """measure mix.relevance(§46.2) — rows = 산출 원문 등장마다 (등급, 원천, 원문 토큰, 등장 번호, 원천 기본으로 정했나).
    tokens = 원문 등장 토큰(문답·경계 밖), unique_tokens = 첫 등장의 원문 토큰, docs = 산출에 든 문서 수(등장 0 을 셈),
    tiers.share 분모 = 원문 등장 토큰 합(등급이 있는 도메인 문서). by_source·default_hits 도 산출 문서 수."""
    cl: dict[str, Counter] = {k: Counter() for k in grader.classes}
    by_src: dict[str, Counter] = {}
    dflt: Counter[str] = Counter()
    for cls, src, t, occ, is_default in rows:
        c = cl.setdefault(cls, Counter())
        c["tokens"] += t
        if occ == 0:
            c["docs"] += 1
            c["unique_tokens"] += t
            by_src.setdefault(src, Counter())[cls] += 1
            if is_default:
                dflt[src] += 1
    total = sum(c["tokens"] for c in cl.values())
    tiers = {t: 0 for t in TIERS}
    for k, c in cl.items():
        tiers[grader.classes[k]["tier"]] += c["tokens"]
    return {
        "rule": REL_RULE,
        "classes": {
            k: {
                "tier": grader.classes[k]["tier"],
                "epochs": int(grader.classes[k]["epochs"]),
                "sample_share": grader.classes[k].get("sample_share"),
                "docs": int(c["docs"]),
                "unique_tokens": int(c["unique_tokens"]),
                "tokens": int(c["tokens"]),
            }
            for k, c in sorted(cl.items())
        },
        "tiers": {
            t: {"tokens": n, "share": (n / total) if total else None} for t, n in tiers.items()
        },
        "by_source": {s: dict(sorted(c.items())) for s, c in sorted(by_src.items())},
        "default_hits": dict(sorted(dflt.items())),
    }


# ───────────────────────────── date-norm-1 · xdup-1 ─────────────────────────────


def _text_of(v: Any) -> str | None:
    """정수(불 아님)는 십진 글, 글은 그대로, 그 밖(null 등)은 None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        return v
    return None


def date_norm(v: Any) -> tuple[int, int, int] | None:
    """date-norm-1(§46.3): 앞뒤 공백과 끝의 「.」을 지운 뒤 ⓐ `YYYYMMDD` ⓑ `YYYY` 구분 `M` 구분 `D`(구분 = - . / 하나와 그 뒤 공백 0개 이상,
    월·일 한두 자리) ⓒ `YYYY년 M월 D일`(공백 자유) 가운데 하나에 온전히 맞고 실제 달력 날짜일 때만 (연, 월, 일). 그 밖은 None(읽지 못함)."""
    s = _text_of(v)
    if s is None:
        return None
    s = s.strip()
    if s.endswith("."):
        s = s[:-1].rstrip()
    for rx in (_D8, _DSEP, _DKO):
        m = rx.match(s)
        if m:
            y, mo, d = (int(g) for g in m.groups())
            try:
                datetime.date(y, mo, d)
            except ValueError:
                return None
            return (y, mo, d)
    return None


def serial_of(v: Any) -> str | None:
    """일련번호 — 정수는 십진 글, 글은 앞뒤 공백을 지운 뒤 ASCII 숫자만일 때만. 그 밖은 None(잇지 않음)."""
    s = _text_of(v)
    if s is None:
        return None
    s = s.strip()
    return s if _DIGITS.match(s) else None


def case_set(v: Any) -> frozenset[str]:
    """case-set-1(§46.3 확인 ①): 사건번호 글 → 펼친 사건번호 집합. NFC 뒤 모든 공백과 괄호 `(…)` 안 글을 지우고 `,`·`·` 로 나눈 조각마다
    ⓐ `숫자 2~4 + 한글 1~5 + 숫자` 에 온전히 맞으면 사건번호 하나(앞 두 부분 = 앞머리) ⓑ 숫자만이면 직전 앞머리 + 그 숫자 ⓒ 빈 조각은 건너뜀
    ⓓ 그 밖(앞머리 없는 숫자 포함)이 하나라도 있으면 빈 집합. 글이 아니면 빈 집합.
    예 「2009다10638,10645」 → {2009다10638, 2009다10645} · 「2002고단111, 2002고단719(병합)」 → {2002고단111, 2002고단719}."""
    if not isinstance(v, str):
        return frozenset()
    s = _PAREN.sub("", squash(v))
    out: set[str] = set()
    head: str | None = None
    for piece in _CASE_SPLIT.split(s):
        if piece == "":
            continue
        m = _CASE_FULL.match(piece)
        if m:
            head = m.group(1)
            out.add(piece)
        elif head is not None and _DIGITS.match(piece):
            out.add(head + piece)
        else:
            return frozenset()
    return frozenset(out)


def case_same(a_raw: Any, a_sq: str, b_raw: Any, b_sq: str) -> tuple[bool, bool]:
    """사건번호 확인(§46.3 ①) — (같음, case-set-1 포함으로만 같음). 공백 지운 글이 같으면 (참, 거짓), 아니면 두 집합이 모두 비지 않고
    한쪽이 다른 쪽에 포함될 때 (참, 참)."""
    if a_sq == b_sq:
        return True, False
    sa, sb = case_set(a_raw), case_set(b_raw)
    if sa and sb and (sa <= sb or sb <= sa):
        return True, True
    return False, False


def _present(v: Any) -> bool:
    """확인 칸이 「있음」 — null·빈 글(공백만)은 없음."""
    s = _text_of(v)
    return s is not None and s.strip() != ""


def _sq_or_none(v: Any) -> str | None:
    return squash(v) if isinstance(v, str) and v.strip() else None


class KeeperInfo:
    __slots__ = ("case", "case_raw", "court", "date", "date_present", "doc", "why")

    def __init__(self, doc: str, src: Mapping[str, Any], why: str | None) -> None:
        self.doc = doc
        self.why = why
        self.case_raw = src.get(CASE_NO)
        self.case = _sq_or_none(self.case_raw)
        self.date_present = _present(src.get(DECIDED))
        self.date = date_norm(src.get(DECIDED)) if self.date_present else None
        self.court = _sq_or_none(src.get(COURT))


def confirm(del_src: Mapping[str, Any], k: KeeperInfo) -> tuple[str, str | None, bool, bool]:
    """잇긴 쌍의 확인(§46.3) — (결과, 사유, 법원 다름, case-set-1 포함으로 같다고 봄). 두 쪽에 칸이 모두 있는 확인만 함.
    결과 ∈ CONFIRMED(§46.10 ③ — 배타: both = 사건번호·선고일 둘 다 대조해 같음 · case_number_only = 사건번호만 대조 · date_only = 선고일만 대조 ·
    serial_only = 둘 다 생략) 또는 mismatch(사유 ∈ MISMATCH — 사건번호 먼저 봄). 사건번호 같음 = 공백 지운 글 같음 또는 case-set-1 포함.
    법원명은 보고만(두 쪽 다 있고 다름)."""
    case_ok = date_ok = via_set = False
    dc = _sq_or_none(del_src.get(CASE_NO))
    if dc is not None and k.case is not None:
        same, via_set = case_same(del_src.get(CASE_NO), dc, k.case_raw, k.case)
        if not same:
            return "mismatch", "case_number", False, False
        case_ok = True
    if _present(del_src.get(DECIDED)) and k.date_present:
        dd = date_norm(del_src.get(DECIDED))
        if dd is None or k.date is None:
            return "mismatch", "date_unread", False, False
        if dd != k.date:
            return "mismatch", "date", False, False
        date_ok = True
    dcourt = _sq_or_none(del_src.get(COURT))
    court_diff = dcourt is not None and k.court is not None and dcourt != k.court
    res = (
        "both"
        if case_ok and date_ok
        else "case_number_only"
        if case_ok
        else "date_only"
        if date_ok
        else "serial_only"
    )
    return res, None, court_diff, via_set


def _src_stats() -> dict[str, Any]:
    return {
        "docs_with_link": 0,
        "linked": 0,
        "confirmed": dict.fromkeys(CONFIRMED, 0),
        "case_set_inclusion": 0,
        "dropped": {"docs": 0, "unique_tokens": 0},
        "kept_mismatch": dict.fromkeys(MISMATCH, 0),
        "keeper_excluded": dict.fromkeys(KEEPER_FILTERS, 0),
        "no_keeper": 0,
        "court_differs": 0,
    }


class XDup:
    """xdup-1 처리기 — 남길 쪽 문서(거름 결과 포함)를 일련번호로 색인하고, 지울 쪽 문서마다 잇기 + 확인으로 뺄지 정함.
    남길 쪽 색인은 입력 순서로 처음 본 문서(같은 번호가 둘이면 앞의 것 — 판례 원천은 번호마다 하나 ㉠). 지울 쪽 문서를 하나라도 본 뒤에
    남길 쪽 문서가 오면 순서가 틀린 것(호출자가 남길 쪽 입력을 먼저 읽음) — late_keeper 를 셈."""

    def __init__(self, keeper: str, sources: list[str]) -> None:
        self.keeper = keeper
        self.sources = list(sources)
        self.index: dict[str, KeeperInfo] = {}
        self.stats: dict[str, dict[str, Any]] = {s: _src_stats() for s in self.sources}
        self.dropped: set[str] = set()
        self.seen_deletion = False
        self.late_keeper = 0
        self.keeper_dup_serials = 0

    def keeper_doc(self, did: str, md: Mapping[str, Any], why: str | None) -> None:
        if self.seen_deletion:
            self.late_keeper += 1
        src = md.get("src") or {}
        s = serial_of(src.get(KEEP_SERIAL)) if isinstance(src, Mapping) else None
        if s is None:
            return
        if s in self.index:
            self.keeper_dup_serials += 1
            return
        self.index[s] = KeeperInfo(did, src, why)

    def decide(self, did: str, source: str, md: Mapping[str, Any]) -> bool:
        """지울 쪽 문서(자기 거름을 지난 것) 하나 — 참이면 학습에서 뺌."""
        self.seen_deletion = True
        st = self.stats[source]
        src = md.get("src") or {}
        if not isinstance(src, Mapping):
            return False
        s = serial_of(src.get(DEL_SERIAL))
        if s is None:
            return False
        st["docs_with_link"] += 1
        k = self.index.get(s)
        if k is None:
            st["no_keeper"] += 1
            return False
        st["linked"] += 1
        res, why, court_diff, via_set = confirm(src, k)
        if res == "mismatch":
            st["kept_mismatch"][why] += 1
            return False
        st["confirmed"][res] += 1
        st["case_set_inclusion"] += int(via_set)
        st["dropped"]["docs"] += 1
        st["court_differs"] += int(court_diff)
        if k.why is not None:
            st["keeper_excluded"][k.why] = st["keeper_excluded"].get(k.why, 0) + 1
        self.dropped.add(did)
        return True

    def add_tokens(self, source: str, n: int) -> None:
        self.stats[source]["dropped"]["unique_tokens"] += n

    def measure(self) -> dict[str, Any]:
        return {
            "rule": XDUP_RULE,
            "keeper": self.keeper,
            "date_rule": DATE_RULE,
            "case_rule": CASE_RULE,
            "sources": {s: self.stats[s] for s in sorted(self.stats)},
        }


def raw_confirmed(
    keeper_docs: list[tuple[str, Mapping[str, Any]]],
    del_docs: list[tuple[str, str, Mapping[str, Any]]],
) -> tuple[set[str], set[str]]:
    """사후 검사용 다시 셈(거름을 모르는 원본 칸만): (확인을 지난 지울 쪽 문서 id, 잇기는 됐으나 확인에 걸린 지울 쪽 문서 id).
    keeper_docs = [(id, metadata)], del_docs = [(id, 원천, metadata)]."""
    xd = XDup("", [])
    for did, md in keeper_docs:
        xd.keeper_doc(did, md, None)
    conf: set[str] = set()
    mism: set[str] = set()
    for did, _src, md in del_docs:
        src = md.get("src") or {}
        if not isinstance(src, Mapping):
            continue
        s = serial_of(src.get(DEL_SERIAL))
        k = xd.index.get(s) if s is not None else None
        if k is None:
            continue
        res, _why, _c, _v = confirm(src, k)
        (mism if res == "mismatch" else conf).add(did)
    return conf, mism
