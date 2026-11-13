# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, SIM300 — 모듈 한 글자 별칭(N·Q) · 길이 L(계약 문안의 기호 — 상수로 오인된 Yoda 조건 포함)
"""질문 근접 중복 — 길이 적응형 판정·틀 문구 제거(`tmpl-1`)·짧은 글 규칙·MinHash 후보(docs/tools/pbench.md §20.3 ③·§18.1·§18.11 ①).

`final`(묶음 간선·근접 색인·KMMLU ↔ 기출)과 `overlap`(실측 표)이 **같은 이 파일의 함수**를 부른다(PB-107). 문항 글은 어느 산출에도 싣지 않는 입력 안에서만 쓴다.

대조 글(재료 = 원천이 적어 둔 줄기·보기 필드 — 제목·본문 휴리스틱 금지):
    보기가 있는 기록(kind `mc` — 기출·KMMLU·학습 쪽 객관식 QA) = 정규화한 줄기 + Q_SEP + 정렬한 정규화 보기를 OPT_SEP 로 이음
    그 밖(kind `q` — 채점형 후보·보기 없는 QA) = 정규화한 질문(지시)
길이 L = 줄기·보기 정규화 글자 수의 합(구분 글자 제외). 판정은 같은 kind 끼리만.

판정(두 글 중 짧은 쪽 L): L ≤ exact_max → 정규화 글 완전 일치 / L ≥ jaccard_from → 글자 5-그램 Jaccard ≥ jaccard / 사이 → 문턱이 1.0 에서 jaccard 로 선형.
후보 쌍은 MinHash·LSH(한 번 훑기 — `mhash.py` = prep dedup 사본), 판정은 **정확 Jaccard**(밴드 적중만으로 잇지 않음).
"""

from __future__ import annotations

import hashlib
import re
import zlib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from . import mhash as MH
from . import norm as N
from . import qaunits as Q

OVERLAP_RULES_VERSION = "ovl-1"
TMPL_RULE = "tmpl-1"  # 틀 문구 제거 규칙 판 — 규칙 상수
TMPL_MIN_SHARE = 0.01  # 한 원천 문항의 이 몫 이상
TMPL_MIN_COUNT = 20  # 그리고 이 수 이상에 되풀이되는 가장 긴 머리·꼬리 조각
SHINGLE_N = 5  # 글자 5-그램(prep 의 문서 단위 20 이 아님 — §18.11)
BANDS = 16
ROWS = 4
SLOTS = BANDS * ROWS
HIT_FLOOR = (
    0.5  # 이 아래 Jaccard 는 근접 후보로 적지 않음(경계값 jaccard 가 이보다 낮으면 그 값까지)
)
GEN_MIN_BAND_HITS = 3  # final_gen — 색인(글 없음)과 밴드 열쇠가 이만큼 겹치면 근접으로 봄(정확 Jaccard 를 낼 글이 없어 밴드 적중 수로 갈음)
GEN_LEN_RATIO = 0.5  # …그리고 두 글 길이 비(짧은 ÷ 긴)가 이 이상
GRID_ID = "ovl-grid-1"
GRID_EXACT = tuple(range(0, 61, 10))  # 완전 일치 끝 글자 수
GRID_FROM = tuple(range(30, 121, 10))  # 0.8 시작 글자 수
GRID_JACCARD = 0.8
LEN_BINS = (
    (0, 19, "0-19"),
    (20, 39, "20-39"),
    (40, 59, "40-59"),
    (60, 99, "60-99"),
    (100, 199, "100-199"),
    (200, None, "200+"),
)
SIM_BANDS = ("exact", "0.95-1", "0.9-0.95", "0.8-0.9", "0.6-0.8", "0.5-0.6")
_DIGITS = re.compile(r"\d")
EPS = 1e-12
SKIP_REASONS = ("no_text", "too_few_words", "answer_token_only")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ═════════════════════════ 재료 · 대조 글 ═════════════════════════
def material(rec: dict[str, Any], *, with_options: bool = True) -> tuple[str, list[str]] | None:
    """(질문 또는 지시 원문, 보기 원문들). 질문·지시가 모두 비면 None(= 글 없음)."""
    p = rec.get("prompt") or {}
    q = p.get("question")
    if not (isinstance(q, str) and q.strip()):
        q = p.get("instruction")
    if not (isinstance(q, str) and q.strip()):
        return None
    opts: list[str] = []
    if with_options:
        opts = [str(o.get("text") or "") for o in p.get("options") or [] if isinstance(o, dict)]
    return q, opts


def skip_reason(raw_q: str, raw_opts: list[str], nd: Any | None) -> str | None:
    """짧은 글 규칙(§18.11 3-2 — **정규화 전** 글로): `no_text`(어절 0)·`too_few_words`(어절 < short_min_words)·`answer_token_only`(어절이 전부 답 토큰 어휘 — v1 처럼 숫자를 뺀 뒤 대조).
    nd 가 없으면(overlap) `no_text` 만 가름."""
    words = " ".join([raw_q, *raw_opts]).split()
    if not words:
        return "no_text"
    if nd is None:
        return None
    if len(words) < nd.short_min_words:
        return "too_few_words"
    vocab = set(nd.answer_token_vocab)
    if vocab and all(_DIGITS.sub("", w) in vocab for w in words):
        return "answer_token_only"
    return None


def stem_norm(raw_q: str) -> str:
    return N.norm(raw_q)


def compose(stem: str, opts_norm: list[str]) -> tuple[str, int, str]:
    """(대조 글, 길이 L, kind). 보기가 있으면 정렬해 잇는다."""
    if opts_norm:
        text = stem + Q.Q_SEP + Q.OPT_SEP.join(sorted(opts_norm))
        return text, len(stem) + sum(len(o) for o in opts_norm), "mc"
    return stem, len(stem), "q"


# ═════════════════════════ 틀 문구 제거 tmpl-1 ═════════════════════════
def _lcp(a: str, b: str) -> int:
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def longest_shared_prefix(stems: list[str], t: int) -> str:
    """정렬한 글에서 t 개 연속 창의 첫·끝 글이 공유하는 머리 = t 개 이상에 되풀이되는 가장 긴 머리 조각."""
    if len(stems) < t or t < 1:
        return ""
    s = sorted(stems)
    best = 0
    where = 0
    for i in range(len(s) - t + 1):
        k = _lcp(s[i], s[i + t - 1])
        if k > best:
            best, where = k, i
    return s[where][:best]


def template_threshold(n: int) -> int:
    """되풀이 하한 = max(20, ⌈n ÷ 100⌉) — 정수 셈(부동소수 ⌈0.01·n⌉ 은 100 의 배수 근처에서 한 칸 어긋날 수 있음)."""
    return max(TMPL_MIN_COUNT, (n + 99) // 100)


def fit_affixes(stems_by_group: dict[str, list[str]]) -> dict[str, tuple[str, str]]:
    """원천(묶음 키)마다 (머리 조각, 꼬리 조각) — 그 원천 문항의 1% 이상·20문항 이상에 되풀이되는 가장 긴 것. 없으면 빈 글."""
    out: dict[str, tuple[str, str]] = {}
    for g, stems in stems_by_group.items():
        s = [x for x in stems if x]
        t = template_threshold(len(s))
        head = longest_shared_prefix(s, t)
        tail = longest_shared_prefix([x[::-1] for x in s], t)[::-1]
        out[g] = (head, tail)
    return out


def strip_stem(stem: str, aff: tuple[str, str]) -> tuple[str, bool, bool]:
    """(뗀 줄기, 뗐나, 다 지워져서 못 뗐나). 머리·꼬리를 떼고 남는 것이 없으면 떼지 않는다(그 문항은 원문 그대로)."""
    head, tail = aff
    s = stem
    cut = False
    if head and s.startswith(head):
        s = s[len(head) :]
        cut = True
    if tail and s.endswith(tail):
        s = s[: len(s) - len(tail)]
        cut = True
    if not s:
        return stem, False, bool(stem) and cut
    return s, cut, False


def affix_report(
    aff: dict[str, tuple[str, str]], stats: dict[str, Counter[str]], counts: dict[str, int]
) -> dict[str, Any]:
    """조각 글은 싣지 않는다 — 글자 수·뗀 문항 수만."""
    rep: dict[str, Any] = {}
    for g in sorted(aff):
        h, t = aff[g]
        st = stats.get(g, Counter())
        lens = [len(x) for x in (h, t) if x]
        rep[g] = {
            "n": len(lens),
            "chars_max": max(lens) if lens else 0,
            "head_chars": len(h),
            "tail_chars": len(t),
            "items": counts.get(g, 0),
            "items_stripped": int(st.get("stripped", 0)),
            "items_emptied_kept": int(st.get("emptied", 0)),
            "min_count": template_threshold(counts.get(g, 0)),
        }
    return rep


def affix_hashes(aff: dict[str, tuple[str, str]]) -> dict[str, dict[str, Any]]:
    """색인(index.json)에 싣는 틀 조각의 **해시** — 글이 아니라 (글자 수, sha256). 소비자가 같은 조각을 자기 글에서 떼는 데 씀."""
    out: dict[str, dict[str, Any]] = {}
    for g in sorted(aff):
        h, t = aff[g]
        out[g] = {
            "head": {"chars": len(h), "sha256": sha(h)} if h else None,
            "tail": {"chars": len(t), "sha256": sha(t)} if t else None,
        }
    return out


# ═════════════════════════ 조각 · 서명 ═════════════════════════
def shingle_hashes(text: str) -> set[int]:
    """MinHash 입력 — 글자 5-그램 crc32(결정적). 5자 미만이면 글 전체 하나."""
    n = SHINGLE_N
    if len(text) < n:
        return {zlib.crc32(text.encode("utf-8"))} if text else set()
    crc = zlib.crc32
    return {crc(text[i : i + n].encode("utf-8")) for i in range(len(text) - n + 1)}


def shingle_set(text: str) -> frozenset[str]:
    """정확 Jaccard 용 — 글자 5-그램 글의 집합."""
    n = SHINGLE_N
    if len(text) < n:
        return frozenset((text,)) if text else frozenset()
    return frozenset({text[i : i + n] for i in range(len(text) - n + 1)})


def bands_of(text: str) -> list[int] | None:
    sig = MH.oph_signature(shingle_hashes(text), SLOTS)
    return None if sig is None else MH.band_keys(sig, BANDS, ROWS)


def exact_key(text: str) -> str:
    return "sha256:" + sha(text)


# ═════════════════════════ 판정 ═════════════════════════
def accepts(L: int, jac: float, equal: bool, e: int, f: int, j: float) -> bool:
    """길이 적응 판정. L = 두 글 중 짧은 쪽 길이."""
    if L <= e:
        return equal
    if L >= f:
        return jac >= j - EPS
    t = 1.0 - (1.0 - j) * (L - e) / (f - e)
    return jac >= t - EPS


def len_bin(L: int) -> str:
    for lo, hi, name in LEN_BINS:
        if L >= lo and (hi is None or L <= hi):
            return name
    return LEN_BINS[-1][2]


def sim_band(jac: float, equal: bool) -> str:
    if equal:
        return "exact"
    if jac >= 0.95:
        return "0.95-1"
    if jac >= 0.9:
        return "0.9-0.95"
    if jac >= 0.8:
        return "0.8-0.9"
    if jac >= 0.6:
        return "0.6-0.8"
    return "0.5-0.6"


# ═════════════════════════ 노드 · 색인 · 훑기 ═════════════════════════
@dataclass(slots=True)
class Rec:
    """훑을 기록 하나의 재료 — side: ext(평가 외부 문항)·cand(채점형 후보)·dom(학습 쪽 도메인 QA)."""

    side: str
    rid: str
    source: str
    group: str  # 틀 문구를 구하는 묶음 키(원천 이름, 후보는 `cand:<과제>`)
    q: str
    opts: list[str]


@dataclass(slots=True)
class Node:
    idx: int
    side: str
    rid: str
    source: str
    group: str
    kind: str
    text: str
    L: int
    sh: frozenset[str]
    bands: list[int] | None
    skip: str | None


def build_node(
    idx: int, r: Rec, aff: dict[str, tuple[str, str]], nd: Any | None, tmpl: bool
) -> tuple[Node, str]:
    """Rec → Node, 틀 제거 결과("stripped"·"emptied"·"")."""
    stem = stem_norm(r.q)
    how = ""
    if tmpl:
        stem2, cut, emptied = strip_stem(stem, aff.get(r.group, ("", "")))
        how = "stripped" if cut else ("emptied" if emptied else "")
        stem = stem2
    text, L, kind = compose(stem, [N.norm(o) for o in r.opts])
    reason = skip_reason(r.q, r.opts, nd)
    sh = frozenset() if reason else shingle_set(text)
    bands = None if reason else bands_of(text)
    return Node(idx, r.side, r.rid, r.source, r.group, kind, text, L, sh, bands, reason), how


class Index:
    """평가 쪽 노드의 완전 일치·밴드 색인."""

    def __init__(self) -> None:
        self.nodes: list[Node] = []
        self.exact: dict[str, list[int]] = defaultdict(list)
        self.band: dict[int, list[int]] = defaultdict(list)

    def add(self, n: Node) -> None:
        self.nodes.append(n)
        if n.skip or not n.text:
            return
        self.exact[n.text].append(n.idx)
        for b in n.bands or ():
            self.band[b].append(n.idx)

    def candidates(self, text: str, bands: list[int] | None) -> set[int]:
        got: set[int] = set(self.exact.get(text, ()))
        for b in bands or ():
            got.update(self.band.get(b, ()))
        return got


@dataclass
class Scan:
    nodes: list[Node]
    ee: list[tuple[int, int, int, float, bool]]  # (a, b, 짧은 쪽 L, Jaccard, 완전 일치)
    ed: list[
        tuple[int, str, str, int, float, bool]
    ]  # (평가 노드, 학습 쪽 기록 id, 원천, L, Jaccard, 완전 일치)
    affixes: dict[str, tuple[str, str]]
    affix_stats: dict[str, Counter[str]]
    group_counts: dict[str, int]
    skipped: dict[str, Counter[str]]  # 묶음 키 → 사유 → 수
    n_dom: int


def scan(
    recs: list[Rec],
    dom: Callable[[], Iterable[dict[str, Any]]] | None,
    *,
    tmpl: bool,
    nd: Any | None,
    floor: float = HIT_FLOOR,
) -> Scan:
    """평가 쪽(ext·cand) 기록끼리, 그리고 평가 쪽 ↔ 학습 쪽 도메인 QA 의 근접 후보 쌍을 정확 Jaccard 와 함께 모은다.
    tmpl = 틀 문구를 떼는가(overlap 은 두 경우 모두 돌림, final 은 true). dom = 도메인 입력을 새로 흘려 읽는 함수(틀 구하기와 훑기 두 번 읽음)."""
    floor = min(floor, nd.jaccard) if nd is not None else floor
    aff: dict[str, tuple[str, str]] = {}
    counts: Counter[str] = Counter()
    stems: dict[str, list[str]] = defaultdict(list)
    for r in recs:
        counts[r.group] += 1
        stems[r.group].append(stem_norm(r.q))
    if dom is not None:
        for d in dom():
            m = material(d)
            if m is None:
                continue
            g = str(d.get("source"))
            counts[g] += 1
            stems[g].append(stem_norm(m[0]))
    if tmpl:
        aff = fit_affixes(stems)
    del stems
    stats: dict[str, Counter[str]] = defaultdict(Counter)
    skipped: dict[str, Counter[str]] = defaultdict(Counter)
    ix = Index()
    for r in recs:
        node, how = build_node(len(ix.nodes), r, aff, nd, tmpl)
        if how:
            stats[r.group][how] += 1
        if node.skip:
            skipped[r.group][node.skip] += 1
        ix.add(node)
    ee: list[tuple[int, int, int, float, bool]] = []
    nodes = ix.nodes
    for a in nodes:
        if a.skip or not a.text:
            continue
        for j in sorted(ix.candidates(a.text, a.bands)):
            if j <= a.idx:
                continue
            b = nodes[j]
            if b.kind != a.kind:
                continue
            equal = a.text == b.text
            jac = 1.0 if equal else MH.jaccard(a.sh, b.sh)
            if equal or jac >= floor - EPS:
                ee.append((a.idx, j, min(a.L, b.L), jac, equal))
    ed: list[tuple[int, str, str, int, float, bool]] = []
    n_dom = 0
    if dom is not None:
        for d in dom():
            n_dom += 1
            m = material(d)
            g = str(d.get("source"))
            if m is None:
                skipped[g]["no_text"] += 1
                continue
            raw_q, raw_o = m
            reason = skip_reason(raw_q, raw_o, nd)
            if reason:
                skipped[g][reason] += 1
                continue
            stem = stem_norm(raw_q)
            if tmpl:
                stem, cut, emptied = strip_stem(stem, aff.get(g, ("", "")))
                stats[g]["stripped" if cut else ("emptied" if emptied else "none")] += 1
            text, L, kind = compose(stem, [N.norm(o) for o in raw_o])
            if not text:
                continue
            cands = ix.candidates(text, bands_of(text))
            if not cands:
                continue
            sh = shingle_set(text)
            for j in sorted(cands):
                b = nodes[j]
                if b.kind != kind:
                    continue
                equal = text == b.text
                jac = 1.0 if equal else MH.jaccard(sh, b.sh)
                if equal or jac >= floor - EPS:
                    ed.append((j, str(d["id"]), g, min(L, b.L), jac, equal))
    return Scan(nodes, ee, ed, aff, dict(stats), dict(counts), dict(skipped), n_dom)


# ═════════════════════════ 경계값 적용 · 성분 측정 ═════════════════════════
def accepted(
    s: Scan, e: int, f: int, j: float
) -> tuple[list[tuple[int, int]], list[tuple[int, str, str]]]:
    """경계값 (e, f, j) 로 받아들인 간선 — (평가-평가 (a, b) 목록, 평가-학습 (평가 노드, 기록 id, 원천) 목록). 둘 다 정렬·중복 없음."""
    ee = sorted(
        {(a, b) for a, b, L, jac, eq in s.ee if accepts(L, jac, eq, e, f, j)},
    )
    ed = sorted(
        {(a, rid, src) for a, rid, src, L, jac, eq in s.ed if accepts(L, jac, eq, e, f, j)},
    )
    return ee, ed


def _label(side: str, source: str, group: str) -> str:
    return f"dom:{source}" if side == "dom" else (group if side == "cand" else source)


def node_label(n: Node) -> str:
    return _label(n.side, n.source, n.group)


def pair_tables(s: Scan) -> dict[str, dict[str, dict[str, int]]]:
    """원천 쌍 → 길이 구간(짧은 쪽 L) → 유사도 띠 → 쌍 수."""
    tab: dict[str, dict[str, dict[str, int]]] = {}
    nodes = s.nodes

    def put(label: str, L: int, jac: float, eq: bool) -> None:
        lb = tab.setdefault(label, {}).setdefault(len_bin(L), {})
        k = sim_band(jac, eq)
        lb[k] = lb.get(k, 0) + 1

    for a, b, L, jac, eq in s.ee:
        x, y = sorted((node_label(nodes[a]), node_label(nodes[b])))
        put(f"{x}↔{y}", L, jac, eq)
    for a, _rid, src, L, jac, eq in s.ed:
        x, y = sorted((node_label(nodes[a]), f"dom:{src}"))
        put(f"{x}↔{y}", L, jac, eq)
    return {
        k: {b: dict(sorted(v.items())) for b, v in sorted(t.items())}
        for k, t in sorted(tab.items())
    }


def cell_metrics(
    s: Scan,
    ee: list[tuple[int, int]],
    ed: list[tuple[int, str, str]],
    *,
    node_name: Callable[[Node], str],
    dom_name: Callable[[str], str],
    base_comp: Callable[[str], str],
    task_of: dict[int, str],
    no_merge: set[str] | frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """한 경계값 칸 — 합쳐지는 평가 문항 수·평가 문항이 든 성분 수·한 과제에서 가장 큰 성분의 몫·원천 쌍별 받아들인 간선 수.
    기반 그래프의 성분(base_comp — v0 묶음·평가 목록 묶음·r2·같은 지문)을 한 점으로 줄인 뒤 받아들인 근접 간선을 이어서 잰다(`final` 의 그래프와 같은 연결 성분).
    task_of = 문항으로 칠 평가 노드 → 과제(적격 아닌 노드는 빠짐).
    no_merge = 그래프 노드 이름(`node_name`·`dom_name` 의 반환) 가운데 합치지 않는 것 — 항목 단위만으로 된 v0 묶음(`final.item_only_nodes`):
    항목 단위는 자기 하나가 묶음이라 근접 간선이 닿아도 잇지 않는다(간선은 `by_pair` 에는 셈 — 받아들인 간선이므로)."""
    p: dict[str, str] = {}

    def find(x: str) -> str:
        p.setdefault(x, x)
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            lo, hi = sorted((ra, rb))
            p[hi] = lo

    nodes = s.nodes
    by_pair: Counter[str] = Counter()
    doms: set[str] = set()
    for a, b in ee:
        na, nb = node_name(nodes[a]), node_name(nodes[b])
        if na not in no_merge and nb not in no_merge:
            union(base_comp(na), base_comp(nb))
        x, y = sorted((node_label(nodes[a]), node_label(nodes[b])))
        by_pair[f"{x}↔{y}"] += 1
    for a, rid, src in ed:
        na, nd_ = node_name(nodes[a]), dom_name(rid)
        if na not in no_merge and nd_ not in no_merge:
            union(base_comp(na), base_comp(nd_))
            doms.add(rid)
        x, y = sorted((node_label(nodes[a]), f"dom:{src}"))
        by_pair[f"{x}↔{y}"] += 1
    root_members: dict[str, set[str]] = defaultdict(set)
    for x in list(p):
        root_members[find(x)].add(x)
    merged = 0
    comps: set[str] = set()
    per_task: dict[str, Counter[str]] = defaultdict(Counter)
    for i, t in task_of.items():
        b = base_comp(node_name(nodes[i]))
        r = find(b)
        comps.add(r)
        per_task[t][r] += 1
        if len(root_members.get(r, ())) > 1:
            merged += 1
    best: dict[str, Any] = {"share": None, "task": None, "n": None}
    for t in sorted(per_task):
        c = per_task[t]
        tot = sum(c.values())
        n = max(c.values())
        sh = round(n / tot, 6)
        if best["share"] is None or sh > best["share"]:
            best = {"share": sh, "task": t, "n": n}
    return {
        "merged_items": merged,
        "components": len(comps),
        "max_component_share": best["share"],
        "max_component_task": best["task"],
        "max_component_n": best["n"],
        "domain_records": len(doms),
        "by_pair": dict(sorted(by_pair.items())),
    }


def grid_cells() -> Iterator[tuple[int, int]]:
    for e in GRID_EXACT:
        for f in GRID_FROM:
            if f > e:
                yield e, f


def cell_key(e: int, f: int) -> str:
    return f"{e}/{f}"
