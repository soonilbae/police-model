# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·U)
"""`ids` 의 도메인 QA 입력(`qa_domain`) — 연구용 보존 목록 v0(docs/tools/pbench.md §17, 계약 판 4).

text 쪽 규칙(시점 분리·항목 표집·묶음 닫기)은 `units.build` 가 판 2 그대로 돌고(그 단위가 그대로 들어감 — pbench.contains_prior 가 확인),
이 모듈이 그 위에 더한다:

- `duty_precedent` — 참조조문이 config 직무 조문을 인용한 판례(해시 순 앞 `duty_precedent_max`), 정책 `exclude_item`
- `case_reserve`·`doc_reserve` — 원천별 목표 문항 수에 닿을 때까지 사건·문서 단위로(해시 순, 같은 사건·문서의 문항은 모두 같은 쪽)
- `eval_use` — 쓰임이 평가 전용인 원천의 기록 전부
- `follows_doc` — 이미 보존된 문서를 가리키는 QA 기록(doc_ref·사건 열쇠)이 그 문서의 묶음에 함께
- 묶음 = 판 2 의 문서 간선 + QA ↔ 문서 간선 셋(doc_ref.doc_id·사건 열쇠·지문 본문 해시 dup_group) + 같은 원천 안 같은 group_id.
  question_near_dup(MinHash)은 P3 v0.1(본문 의존 — D2-0294)이라 적용하지 않고 `keys_not_applied` 에 적는다.

원천 공식 split(`metadata.src_split`)은 읽지 않는다(D2-0061 ②). 출력·measure 에는 기록 id·해시·셈만 싣는다(문항 글 없음).
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import _frame as F
from . import units as U

REASON_DUTY = "duty_precedent"
REASON_CASE = "case_reserve"
REASON_DOC = "doc_reserve"
REASON_EVAL_USE = "eval_use"
REASON_FOLLOWS = "follows_doc"
PRIMARY_REASONS = (REASON_CASE, REASON_DOC)  # 1차 몫이 연 단위의 사유(measure counted_primary)
NEW_REASONS = (REASON_DUTY, REASON_CASE, REASON_DOC, REASON_EVAL_USE, REASON_FOLLOWS)
RULES_VERSION = 2
PURPOSE = "study"
#: 사건 단위 QA 의 사건 열쇠 필드(어댑터가 적은 metadata.src) — 칸마다 첫 비지 않은 값. 사건번호 칸이 하나도 없으면 precedId(단위만 — 판례 원문과 잇지 않음).
#: 형사법 원천은 courtName·caseNum 이라 둘 다 읽음(pbench.md §17.11 ④)
COURT_FIELDS = ("courtNm", "courtName")
CASE_NO_FIELDS = ("caseNo", "caseNum")
UNIT_ONLY_FIELD = "precedId"
#: 셈 조건 키 꼴 — 「subset」(= metadata.subset) 또는 「src.<필드>」(= metadata.src.<필드>)
SRC_PREFIX = "src."
#: 기록에 적용하는 묶음 키 — 나머지 요청 키는 keys_not_applied
QA_DOMAIN_KEYS = ("doc_id", "case_key", "context_hash")
#: measure qa_doc_edges 의 칸 — QA 기록을 문서·다른 기록에 잇는 간선의 열쇠
QA_EDGE_KEYS = ("doc_ref", "case_key", "dup_group", "group_id")
#: 같은 원천 안 같은 group_id 는 키와 상관없이 잇는다(types.toml qa_jsonl: 같은 묶음은 같은 쪽)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


_PAREN_CHARS = str.maketrans("", "", "()")
_COURT_ABBR = (("행법", "행정법원"), ("가법", "가정법원"))


def link_court(s: str | None) -> str:
    """이음용 법원 정규화(pbench.md §17.12 ②-1) — `units.norm_court`(NFC·공백 지움·고법·지법 풀기)에 약칭 행법·가법 풀기, 괄호 문자 지움,
    끝의 「재판부」 지움을 더함(원외재판부 표기 「부산고등법원(창원)」·「…창원」·「…창원재판부」가 하나로). 빈 값이면 빈 문자열 = 열쇠 없음.
    단위 열쇠(1차 몫의 해시 순 재료)에는 쓰지 않는다 — `units.link`(판 2 문서 ↔ 문서)도 이 함수를 쓰지 않는다."""
    c = U.norm_court(s)
    for a, b in _COURT_ABBR:
        c = c.replace(a, b)
    return re.sub(r"재판부$", "", c.translate(_PAREN_CHARS))


@dataclass(slots=True)
class DRec:
    id: str
    source: str
    input_idx: int
    group_id: str
    doc_id: str | None  # doc_ref.doc_id(resolved 일 때)
    unit_key: str  # 사건·문서·기록 단위 열쇠(원천 안에서 같은 단위 = 같은 쪽)
    unit_kind: str  # case | doc | rec
    case_court: str  # 이음 열쇠의 법원 = link_court(원천 법원) — 단위 열쇠 재료가 아님(unit_key 는 units.norm_court 그대로)
    # 이음 열쇠의 정규화 사건번호들(병합 사건이면 여럿) — 열쇠 = (case_court, 번호) 마다 하나
    case_nos: tuple[str, ...]
    # parent 지문 문서의 dup_group(resolved doc_ref·제외 표시 없는 문서 — context_hash 를 쓸 때만 채움)
    dup: str | None
    excluded: bool
    vals: dict[str, str | None] = field(
        default_factory=dict
    )  # 셈 조건 키 → 기록의 값(문자열이 아니면·없으면 None)


def _first(src: dict[str, Any], fields: tuple[str, ...]) -> str | None:
    for f in fields:
        v = src.get(f)
        if isinstance(v, str) and v.strip():
            return v
    return None


def _case_of(src: dict[str, Any]) -> tuple[str, str, bool] | None:
    """(법원, 사건번호 원문, 판례 원문과 이을 수 있나). 사건번호 칸(caseNo | caseNum)이 없으면 precedId(단위만)."""
    court = U.norm_court(_first(src, COURT_FIELDS))
    no = _first(src, CASE_NO_FIELDS)
    if no is not None:
        return court, U.norm_case(no), True
    pid = _first(src, (UNIT_ONLY_FIELD,))
    if pid is not None:
        return court, U.norm_case(pid), False
    return None


def count_value(rec: dict[str, Any], key: str) -> str | None:
    """셈 조건 키의 기록 값 — 「subset」 → metadata.subset, 「src.<필드>」 → metadata.src.<필드>. 문자열이 아니거나 없으면 None(맞지 않음)."""
    meta = rec.get("metadata") or {}
    v = (
        meta.get("subset")
        if key == "subset"
        else (meta.get("src") or {}).get(key[len(SRC_PREFIX) :])
    )
    return v if isinstance(v, str) else None


def count_keys_of(params: Any) -> tuple[str, ...]:
    """qa_reserve 의 count_where·count_except 가 쓰는 키 전부(정렬 — 기록 요약에 이 칸들만 담음)."""
    keys: set[str] = set()
    for v in (getattr(params, "qa_reserve", None) or {}).values():
        keys |= set(getattr(v, "count_where", None) or {}) | set(
            getattr(v, "count_except", None) or {}
        )
    return tuple(sorted(keys))


def summarize(rec: dict[str, Any], input_idx: int, count_keys: tuple[str, ...] = ()) -> DRec:
    meta = rec.get("metadata") or {}
    src = meta.get("src") or {}
    dr = rec.get("doc_ref") if isinstance(rec.get("doc_ref"), dict) else None
    doc_id = dr.get("doc_id") if dr and dr.get("resolved") else None
    case = _case_of(src)
    court, nos, kind, key = "", (), "rec", f"rec:{rec['id']}"
    lcourt = ""
    if case is not None:
        court, raw, linkable = case
        nos = tuple(U.CASE_NO.findall(raw)) if linkable else ()
        kind, key = "case", f"{court}|{raw}"
        lcourt = link_court(_first(src, COURT_FIELDS))
        if not lcourt:
            nos = ()  # 법원 없이 번호만으로는 잇지 않음(§17.12 ②-3)
    elif dr is not None and (dr.get("src_value") or doc_id):
        kind, key = "doc", str(dr.get("src_value") or doc_id)
    return DRec(
        str(rec["id"]),
        str(rec["source"]),
        input_idx,
        str(rec.get("group_id") or ""),
        doc_id,
        key,
        kind,
        lcourt,
        nos,
        None,
        bool((rec.get("triage") or {}).get("exclude_reason")),
        {k: count_value(rec, k) for k in count_keys},
    )


def read_inputs(
    inputs: list[F.Input],
    out: Path,
    dup_wanted: set[str] | None,
    count_keys: tuple[str, ...] = (),
) -> list[list[DRec]]:
    """입력마다 기록 요약 목록. dup_wanted 가 None 이 아니면(= context_hash 를 씀) parent 지문 문서를 훑어 resolved doc_ref 기록의 dup 에
    그 문서의 dup_group 을 **거름 없이** 채움(text 입력의 해시와 겹치는지와 무관 — 문항 ↔ 문항 지문 간선, pbench.md §17.12 ③).
    제외 표시(triage.exclude_reason)가 있는 지문 문서는 채우지 않음(§17.11 ③-5). 값 집합 자체는 쓰지 않음 — 문항 ↔ text 문서 간선은
    build 가 text 쪽 색인에 있을 때만 만든다. count_keys = 셈 조건 키."""
    per: list[list[DRec]] = []
    for i, inp in enumerate(inputs):
        recs = [summarize(r, i, count_keys) for r in F.iter_shards(inp.dir / "records")]
        if dup_wanted is not None and any(r.doc_id for r in recs):
            need = {r.doc_id for r in recs if r.doc_id}
            dup_of: dict[str, str] = {}
            for p in inp.manifest.get("parents") or []:
                if p.get("role") != "text":
                    continue
                d = F.find_artifact(out, p["content_id"])
                if d is None:
                    continue
                for doc in F.iter_shards(d / "documents"):
                    if doc["id"] in need:
                        tri = (doc.get("metadata") or {}).get("triage") or {}
                        g = tri.get("dup_group")
                        if g and not tri.get("exclude_reason"):
                            dup_of[doc["id"]] = g
            for r in recs:
                if r.doc_id in dup_of:
                    r.dup = dup_of[r.doc_id]
        per.append(recs)
    return per


# ───────────────────────────── 직무 판례 ─────────────────────────────


_BRACKET_NO = re.compile(r"[\[［]\s*\d+\s*[\]］]")
_PAREN = re.compile(r"\([^()]*\)")
_SKIP_SUB = (
    re.compile(r"^제\s*\d+\s*[항호목]"),
    re.compile(r"^[가-힣]\s*목"),
)  # 앞 조의 하위(항·호·목) 조각
_BARE_ART = re.compile(r"^제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
_NAMED_ART = re.compile(r"^(.*?)\s*제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
_SPLIT = re.compile(r"[/,\n;]|\s·\s")
_SAME_LAW = ("같은법", "동법", "같은법률")


def _law_name(n: str) -> str:
    """법령 이름 — 공백을 지우고 앞머리 「가.」「나.」… 표시와 「구」를 지움."""
    n = re.sub(r"\s+", "", n)
    n = re.sub(r"^(?:[가-힣]\.)+", "", n)
    return re.sub(r"^(구|舊)", "", n)


def _art_no(m: re.Match[str], i: int) -> str:
    return m.group(i) + ("의" + m.group(i + 1) if m.group(i + 1) else "")


@lru_cache(maxsize=65536)
def parse_refs(ref: str | None) -> frozenset[tuple[str, str | None]]:
    """원천 참조조문 표기 → {(법령 이름, 조 | None)} — docs/tools/pbench.md §17.11 ② 규칙 1~3(조 = 「200의3」 꼴, None = 그 법 전 조문 인용)."""
    if not ref:
        return frozenset()
    s = re.sub(r"\[현행[^\]]*\]", "", ref)  # 1: 꼬리표
    for _ in range(4):  # 1: 괄호(4겹까지)
        s = _PAREN.sub("", s)
    s = _BRACKET_NO.sub("/", s)  # 1: [n] 은 구분자
    out: set[tuple[str, str | None]] = set()
    cur: str | None = None
    for part in _SPLIT.split(s):  # 2
        p = part.strip()
        if not p or any(r.match(p) for r in _SKIP_SUB):  # 3: 하위 조각은 건너뜀
            continue
        m = _BARE_ART.match(p)
        if m:  # 3: 앞 조각의 법령 이름의 조
            if cur:
                out.add((cur, _art_no(m, 1)))
            continue
        m = _NAMED_ART.match(p)
        if m:
            if re.sub(r"\s", "", m.group(1)) not in _SAME_LAW:
                cur = _law_name(m.group(1))
            if cur:
                out.add((cur, _art_no(m, 2)))
        else:  # 3: 조가 없는 조각 = 그 법령 이름 자체(전 조문 인용)
            if re.sub(r"\s", "", p) in _SAME_LAW[:2]:
                continue
            cur = _law_name(p)
            out.add((cur, None))
    return frozenset(out)


@lru_cache(maxsize=64)
def _items(articles: tuple[str, ...]) -> frozenset[tuple[str, str | None]]:
    """config 항목 → {(이름, 조 | None)} — 항목도 참조조문과 같은 읽는 법(공백만 지우면 같은 꼴)."""
    out: set[tuple[str, str | None]] = set()
    for a in articles:
        out |= parse_refs(a)
    return frozenset(out)


def cites(ref_text: str | None, articles: list[str] | tuple[str, ...]) -> bool:
    """참조조문이 config 항목의 어느 하나를 인용하는가 — §17.11 ② 규칙 4: 「<이름>」 → 그 이름의 어떤 인용이든,
    「<이름> 제N조[의M]」 → (이름, N[의M]) 이 같은 인용(항·호는 보지 않음). 이름은 공백을 지운 문자열이 같아야 함."""
    cited = parse_refs(ref_text)
    if not cited:
        return False
    names = {n for n, _ in cited}
    return any(
        (a in names) if art is None else ((a, art) in cited) for a, art in _items(tuple(articles))
    )


def duty_pick(docs: list[U.Doc], held_ids: set[str], params: Any) -> list[U.Doc]:
    """직무 판례 후보(이미 시점 분리·묶음 닫기로 보존된 판례는 뺌)를 sha256("duty:<seed>:<판례일련번호>") 순으로 앞 duty_precedent_max 개."""
    if not params.duty_precedent_articles or not params.duty_precedent_max:
        return []
    cand = [
        d
        for d in docs
        if d.kind == "precedent"
        and d.id not in held_ids
        and d.unit_value
        and cites(d.duty_ref, list(params.duty_precedent_articles))
    ]
    cand.sort(key=lambda d: (sha(f"duty:{params.seed}:{d.unit_value}"), d.unit_value or ""))
    return cand[: params.duty_precedent_max]


# ───────────────────────────── 보존 고르기 ─────────────────────────────


def count_rule(params: Any, source: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """원천의 셈 조건 (count_where, count_except) — 없으면 둘 다 빈 것(모든 기록이 셈 대상)."""
    v = (getattr(params, "qa_reserve", None) or {}).get(source)
    return (getattr(v, "count_where", None) or {}, getattr(v, "count_except", None) or {})


def is_counted(r: DRec, rule: tuple[dict[str, list[str]], dict[str, list[str]]]) -> bool:
    """셈 대상 기록 = 제외 표시 없음 ∧ count_where 의 키마다 기록 값이 목록에 있음 ∧ count_except 의 어느 키에도 맞지 않음.
    기록에 그 키가 없으면(값 None) 「맞지 않음」(pbench.md §17.11 ①)."""
    where, exc = rule
    return (
        not r.excluded
        and all(r.vals.get(k) in vs for k, vs in where.items())
        and not any(r.vals.get(k) in vs for k, vs in exc.items())
    )


def reserve(per: list[list[DRec]], params: Any) -> dict[str, str]:
    """기록 id → 사유(case_reserve | doc_reserve | eval_use). 원천마다: eval_use 원천은 전부, 목표가 있으면 단위를 해시 순으로 훑어
    **셈(그 단위의 셈 대상 기록 수)이 1 이상인 단위만** 열고 셈 합이 목표에 닿으면 멈춤. 연 단위의 기록은 셈 대상이 아니어도 모두 같은 사유·같은 쪽."""
    seed = params.seed
    eval_use = set(params.eval_use_sources)
    targets = {s: v.target_items for s, v in (params.qa_reserve or {}).items()}
    by_src: dict[str, dict[str, list[DRec]]] = defaultdict(lambda: defaultdict(list))
    picked: dict[str, str] = {}
    for recs in per:
        for r in recs:
            if r.source in eval_use:
                picked[r.id] = REASON_EVAL_USE
            elif targets.get(r.source, 0) > 0:
                by_src[r.source][f"{r.unit_kind}\x1f{r.unit_key}"].append(r)
    for src, units in by_src.items():
        target, got = targets[src], 0
        rule = count_rule(params, src)

        def order(k: str, units: dict[str, list[DRec]] = units, src: str = src) -> tuple[str, str]:
            kind, key = k.split("\x1f", 1)
            return sha(f"{'case' if kind == 'case' else 'doc'}:{seed}:{src}:{key}"), k

        for k in sorted(units, key=order):
            if got >= target:
                break
            members = units[k]
            n = sum(is_counted(r, rule) for r in members)
            if n == 0:  # 셈 대상이 없는 단위는 열지 않음(묶음 닫기로만 보존 쪽에 갈 수 있음)
                continue
            reason = REASON_CASE if k.startswith("case\x1f") else REASON_DOC
            for r in members:
                picked[r.id] = reason
            got += n
    return picked


def sample_take(per: list[list[DRec]], limit: int) -> set[str]:
    """공통 §A3 — 입력마다 sha256("sample:"+단위 열쇠) 앞 N 단위의 기록 전부(같은 사건·문서는 함께)."""
    taken: set[str] = set()
    for recs in per:
        keys = sorted({(r.source, r.unit_key) for r in recs}, key=lambda k: sha("sample:" + k[1]))
        keep = set(keys[:limit])
        taken |= {r.id for r in recs if (r.source, r.unit_key) in keep}
    return taken


# ───────────────────────────── 만들기 ─────────────────────────────


def build(
    per_input: list[list[U.Doc]],
    sources: list[str],
    params: Any,
    dom: list[list[DRec]],
) -> U.Result:
    """text 쪽은 판 2 그대로(units.build), 그 위에 직무 판례·도메인 QA 단위·묶음 닫기(§17.3)."""
    res = U.build(per_input, sources, params, None)
    docs = res.docs
    dtaken: set[str] | None = None
    sample = res.sample
    if params.limit is not None:
        dtaken = sample_take(dom, params.limit)
        sample = dict(sample or {})
        sample["units_in"] = sample.get("units_in", 0) + sum(len(x) for x in dom)
        sample["units_taken"] = sample.get("units_taken", 0) + len(dtaken)
    mine = [[r for r in recs if dtaken is None or r.id in dtaken] for recs in dom]
    recs_all = [r for recs in mine for r in recs]

    old = res.units
    old_doc_units = {u["doc_id"]: u for u in old if u["kind"] == "doc"}
    held_ids = set(old_doc_units)
    duty = duty_pick(docs, held_ids, params)
    picked = reserve(mine, params)

    # 묶음: 판 2 문서 간선(그대로) + QA ↔ 문서 간선 + 같은 원천 안 같은 group_id
    regroup = tuple(k for k in U.USED_REGROUP_KEYS if k in params.regroup_keys)
    uf, _links = U.link(docs, regroup)
    n_docs = len(docs)
    uf.p.extend(range(n_docs, n_docs + len(recs_all)))
    doc_idx = {d.id: i for i, d in enumerate(docs)}
    by_case: dict[tuple[str, str], list[int]] = defaultdict(list)
    by_hash: dict[str, list[int]] = defaultdict(list)
    for i, d in enumerate(docs):
        if d.kind == "precedent":
            for n in d.case_nos:
                by_case[(link_court(d.court), n)].append(i)
        if (
            d.dup_group and not d.excluded
        ):  # 제외 표시가 있는 문서는 지문 해시 간선을 만들지 않음(§17.11 ③-5)
            by_hash[d.dup_group].append(i)
    by_g: dict[tuple[int, str, str], int] = {}
    by_doc: dict[tuple[int, str], int] = {}
    points_at: dict[int, set[int]] = defaultdict(set)  # 기록 노드 → 가리키는 문서 노드
    # 기록 ↔ 기록 간선(§17.12 ①·③) — 이음 열쇠(법원, 번호)·지문 해시 → 그 열쇠의 첫 기록 노드
    by_rec_case: dict[tuple[str, str], int] = {}
    by_rec_hash: dict[str, int] = {}
    case_srcs: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    hash_units: dict[str, set[tuple[str, str, str]]] = defaultdict(set)
    edges = dict.fromkeys(
        QA_EDGE_KEYS, 0
    )  # 간선 열쇠별 수(measure qa_doc_edges) — 기록 ↔ 문서·기록 ↔ 기록 이음 하나씩
    for j, r in enumerate(recs_all):
        node = n_docs + j
        if r.group_id:
            k = (r.input_idx, r.source, r.group_id)
            if k in by_g:
                uf.union(by_g[k], node)
                edges["group_id"] += 1
            else:
                by_g[k] = node
        if "doc_id" in params.regroup_keys and r.doc_id:
            if r.doc_id in doc_idx:
                points_at[node].add(doc_idx[r.doc_id])
                edges["doc_ref"] += 1
            k2 = (r.input_idx, r.doc_id)
            if k2 in by_doc:
                uf.union(by_doc[k2], node)
                edges["doc_ref"] += 1
            else:
                by_doc[k2] = node
        if "case_key" in params.regroup_keys and r.case_court:
            for n in r.case_nos:
                points_at[node].update(by_case.get((r.case_court, n), ()))
            edges["case_key"] += len(
                {j for n in r.case_nos for j in by_case.get((r.case_court, n), ())}
            )
        if "context_hash" in params.regroup_keys and r.dup:
            points_at[node].update(by_hash.get(r.dup, ()))
            edges["dup_group"] += len(set(by_hash.get(r.dup, ())))
        # 기록 ↔ 기록 간선(§17.12) — 원천이 같든 다르든·단위가 다르든. 제외 표시 기록의 사건 열쇠도 잇는다(원천 필드라 거짓 양성 길이 없음)
        if "case_key" in params.regroup_keys and r.case_court:
            for n in r.case_nos:
                ck = (r.case_court, n)
                if ck in by_rec_case:
                    uf.union(by_rec_case[ck], node)
                else:
                    by_rec_case[ck] = node
                case_srcs[ck][r.source].add(f"{r.unit_kind}\x1f{r.unit_key}")
        if "context_hash" in params.regroup_keys and r.dup:
            if r.dup in by_rec_hash:
                uf.union(by_rec_hash[r.dup], node)
            else:
                by_rec_hash[r.dup] = node
            hash_units[r.dup].add((r.source, r.unit_kind, r.unit_key))
    for node, targets in points_at.items():
        for t in targets:
            uf.union(t, node)

    comps: dict[int, list[int]] = defaultdict(list)
    for i in range(n_docs + len(recs_all)):
        comps[uf.find(i)].append(i)

    def key_of(i: int) -> str:
        if i < n_docs:
            return docs[i].unit_value or docs[i].id
        return recs_all[i - n_docs].id

    doc_reason: dict[int, str] = {}  # 문서 노드 → 사유(선택된 것)
    for u in old:
        if u["kind"] == "doc":
            doc_reason[doc_idx[u["doc_id"]]] = u["reason"]
    for d in duty:
        doc_reason[doc_idx[d.id]] = REASON_DUTY
    rec_selected = {n_docs + j: picked[r.id] for j, r in enumerate(recs_all) if r.id in picked}
    selected_nodes = set(doc_reason) | set(rec_selected)

    new_units: list[dict[str, Any]] = []
    old_exclude_doc = {
        d_id for d_id, u in old_doc_units.items() if u["train_policy"] == "exclude_doc"
    }
    regroup_of: dict[str, str] = {}  # 옛 단위 unit_id → 새 group_id
    for members in comps.values():
        if not selected_nodes.intersection(members):
            continue
        gid = "group:" + min(key_of(i) for i in members)
        pol = (
            "exclude_doc"
            if any(i < n_docs and docs[i].id in old_exclude_doc for i in members)
            else "exclude_item"
        )
        held_docs = {i for i in members if i < n_docs and i in doc_reason}
        for i in members:
            if i < n_docs:
                d = docs[i]
                if d.id in old_doc_units:
                    regroup_of[old_doc_units[d.id]["unit_id"]] = gid
                    continue
                new_units.append(
                    _unit(
                        f"doc:{d.id}",
                        "doc",
                        d.source,
                        d.id,
                        None,
                        gid,
                        doc_reason.get(i, "group_closure"),
                        pol,
                    )
                )
            else:
                r = recs_all[i - n_docs]
                if i in rec_selected:
                    reason = rec_selected[i]
                elif points_at.get(i, set()) & held_docs:
                    reason = REASON_FOLLOWS
                else:
                    reason = "group_closure"
                new_units.append(
                    _unit(f"record:{r.id}", "record", r.source, r.id, None, gid, reason, pol)
                )
    final: list[dict[str, Any]] = []
    for u in old:
        if u["unit_id"] in regroup_of:
            u = {**u, "group_id": regroup_of[u["unit_id"]]}
        final.append(u)
    final += new_units
    final.sort(key=lambda u: u["unit_id"])
    # 요청하지 않은 열쇠의 칸은 null — 재지 않은 것은 0 이 아니다(tool.toml [measures] 규칙)
    has_case = "case_key" in params.regroup_keys
    has_hash = "context_hash" in params.regroup_keys
    link_stats: dict[str, int | None] = {
        "cross_source_case_edges": sum(len(v) - 1 for v in case_srcs.values())
        if has_case
        else None,
        "same_source_case_edges": (
            sum(len(us) - 1 for v in case_srcs.values() for us in v.values()) if has_case else None
        ),
        "passage_record_edges": sum(len(v) - 1 for v in hash_units.values()) if has_hash else None,
    }
    return _finish(
        res, final, sources, params, per_input, docs, mine, dom, sample, picked, edges, link_stats
    )


def _unit(
    uid: str,
    kind: str,
    source: str,
    doc_id: str,
    item_key: str | None,
    gid: str,
    reason: str,
    policy: str,
) -> dict[str, Any]:
    return {
        "unit_id": uid,
        "kind": kind,
        "source": source,
        "doc_id": doc_id,
        "item_key": item_key,
        "group_id": gid,
        "reason": reason,
        "train_policy": policy,
    }


def _finish(
    res: U.Result,
    units: list[dict[str, Any]],
    sources: list[str],
    params: Any,
    per_input: list[list[U.Doc]],
    docs: list[U.Doc],
    mine: list[list[DRec]],
    dom: list[list[DRec]],
    sample: dict[str, Any] | None,
    picked: dict[str, str],
    edges: dict[str, int],
    link_stats: dict[str, int | None] | None = None,
) -> U.Result:
    counts = {r: 0 for r in ("time_split", "item_sample", "group_closure", *NEW_REASONS)}
    for u in units:
        counts[u["reason"]] += 1
    groups: dict[str, list[str]] = defaultdict(list)
    for u in units:
        groups[u["group_id"]].append(u["unit_id"])
    hist = dict.fromkeys(U.SIZE_BINS, 0)
    for us in groups.values():
        hist[U._bin(len(us))] += 1
    by_source = dict.fromkeys(sorted(set(sources)), 0)
    by_policy = {"exclude_doc": 0, "exclude_item": 0}
    by_kind = {"doc": 0, "item": 0, "record": 0}
    for u in units:
        by_source[u["source"]] = by_source.get(u["source"], 0) + 1
        by_policy[u["train_policy"]] += 1
        by_kind[u["kind"]] += 1
    in_units = {u["doc_id"] for u in units if u["kind"] != "record"}
    rec_units = Counter(u["doc_id"] for u in units if u["kind"] == "record")
    by_input: dict[str, dict[str, Any]] = {}
    for i in range(len(per_input)):
        m = [d for d in docs if d.input_idx == i]
        out = sum(d.id in in_units for d in m)
        nak = sum(d.kind not in U.UNIT_RULES and d.id not in in_units for d in m)
        by_input[f"text[{i}]"] = {
            "in": len(m),
            "out": out,
            "dropped": {"not_a_unit_kind": nak, "not_selected": len(m) - out - nak},
        }
    for i, recs in enumerate(mine):
        out = sum(r.id in rec_units for r in recs)
        by_input[f"qa_domain[{i}]"] = {
            "in": len(recs),
            "out": out,
            "dropped": {"not_a_unit_kind": 0, "not_selected": len(recs) - out},
        }
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {
            k: sum(v["dropped"][k] for v in by_input.values())
            for k in ("not_a_unit_kind", "not_selected")
        },
        "by_input": by_input,
    }
    uid_map = {u["unit_id"]: u for u in units}
    by_src_rec: dict[str, dict[str, Any]] = {}
    unit_keys: dict[str, set[str]] = defaultdict(set)
    for recs in mine:
        for r in recs:
            d = by_src_rec.setdefault(
                r.source,
                {
                    "records": 0,
                    "excluded": 0,
                    "counted_records": 0,
                    "counted_primary": 0,
                    "counted_reserved": 0,
                    "reserved_records": 0,
                    "reserved_units": 0,
                    "by_reason": {},
                },
            )
            counted = is_counted(r, count_rule(params, r.source))
            d["records"] += 1
            d["excluded"] += r.excluded
            d["counted_records"] += counted
            u = uid_map.get(f"record:{r.id}")
            if u is not None:
                d["reserved_records"] += 1
                d["counted_reserved"] += counted
                d["counted_primary"] += counted and u["reason"] in PRIMARY_REASONS
                d["by_reason"][u["reason"]] = d["by_reason"].get(u["reason"], 0) + 1
                unit_keys[r.source].add(f"{r.unit_kind}:{r.unit_key}")
    for s_, ks in unit_keys.items():
        by_src_rec[s_]["reserved_units"] = len(ks)
    keys_not_applied = [k for k in params.regroup_keys if k not in QA_DOMAIN_KEYS]
    qa_units = {
        "by_source": dict(sorted(by_src_rec.items())),
        "cross_source_edges": None,  # 판 3 의 「원천 사이 질문+보기 일치」 — 도메인 입력 run 에서는 재지 않음(null)
        **(link_stats or {}),
        "multi_source_components": sum(
            len({uid_map[uid]["source"] for uid in us}) > 1 for us in groups.values()
        ),
        "largest_component": max((len(v) for v in groups.values()), default=0),
        "keys_not_applied": keys_not_applied,
        "qa_doc_edges": dict(edges),
    }
    measures = dict(res.measures)
    measures["pbench.units"] = {
        "by_kind": by_kind,
        "by_reason": dict(counts),
        "by_source": by_source,
        "by_policy": by_policy,
    }
    measures["pbench.qa_units"] = qa_units
    measures["pbench.groups"] = {
        **res.measures["pbench.groups"],
        "components": len(groups),
        "multi_unit": sum(len(v) > 1 for v in groups.values()),
        "size_hist": hist,
    }
    return U.Result(
        units,
        counts,
        measures,
        ledger,
        sample,
        dict(groups),
        fixed_at=res.fixed_at,
        fixed_rss_mb=res.fixed_rss_mb,
        docs=res.docs,
    )


def link_split_problems(
    per: list[list[DRec]], record_unit_ids: set[str], regroup_keys: Any
) -> list[str]:
    """pbench.record_links_one_side(§17.12 ⑦) — 이음 열쇠(case_key 를 쓸 때 (법원, 사건번호), context_hash 를 쓸 때 지문 해시)가 같은
    도메인 기록은 모두 보존 단위(`record:<id>`)가 있거나 모두 없어야 함. 반환 = 갈라진 열쇠 종류별 「수 · 원천 쌍」 줄(문항 글·사건번호 원문·해시 값은 싣지 않음).
    per = 입력에서 읽은 기록(표본이면 고른 기록만)."""
    case_k: dict[tuple[str, str], list[DRec]] = defaultdict(list)
    hash_k: dict[str, list[DRec]] = defaultdict(list)
    for recs in per:
        for r in recs:
            if "case_key" in regroup_keys and r.case_court:
                for n in r.case_nos:
                    case_k[(r.case_court, n)].append(r)
            if "context_hash" in regroup_keys and r.dup:
                hash_k[r.dup].append(r)
    out: list[str] = []
    for label, groups in (
        ("사건 열쇠", list(case_k.values())),
        ("지문 해시", list(hash_k.values())),
    ):
        pairs: Counter[str] = Counter()
        n_bad = 0
        for rs in groups:
            if len({f"record:{r.id}" in record_unit_ids for r in rs}) > 1:
                n_bad += 1
                pairs["↔".join(sorted({r.source for r in rs}))] += 1
        if n_bad:
            out.append(
                f"{label} {n_bad} 개가 한쪽만 보존됨(원천 쌍별 {dict(sorted(pairs.items()))})"
            )
    return out


def prior_check(
    prior_units: list[dict[str, Any]], units: list[dict[str, Any]]
) -> tuple[list[str], int]:
    """pbench.contains_prior — 옛 판의 단위마다 새 판에 같은 unit_id·reason·train_policy 가 있음. 반환 = (어긋난 줄들, 합쳐진 옛 묶음 수 = 새 묶음에 둘 이상의 옛 묶음이 든 수의 합 − 새 묶음 수)."""
    new = {u["unit_id"]: u for u in units}
    bad: list[str] = []
    for u in prior_units:
        n = new.get(u["unit_id"])
        if n is None:
            bad.append(f"{u['unit_id']}: 새 판에 없음")
        elif n["reason"] != u["reason"] or n["train_policy"] != u["train_policy"]:
            bad.append(
                f"{u['unit_id']}: reason/train_policy {u['reason']}/{u['train_policy']} → {n['reason']}/{n['train_policy']}"
            )
    new_of_old: dict[str, set[str]] = defaultdict(set)
    for u in prior_units:
        n = new.get(u["unit_id"])
        if n is not None:
            new_of_old[n["group_id"]].add(u["group_id"])
    merged = sum(len(v) - 1 for v in new_of_old.values() if len(v) > 1)
    return bad, merged
