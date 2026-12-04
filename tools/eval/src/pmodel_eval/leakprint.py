# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 한두 글자 별칭(NR·N·G·FN) · 길이 L
"""규칙 `leakprint-1` — 다섯 평가 몫 지문 목록(docs/tools/eval.md §48.2).

① 열린 몫(개발 299 · 동결 개발 505): 묶음 문항마다 pbench `final` 이 near_index 를 지을 때와 같은 대조 글
   (정규화 줄기 — 색인 `rules.tmpl.affixes[<문항 원천>]` 의 틀 조각 해시와 맞는 머리·꼬리를 뗌 — + 정렬한 정규화 보기)과 같은 규칙
   (`norm-1` · 글자 5-그램 · MinHash 밴드 16 × 4 · 짧은 글 규칙은 near_index 를 지은 run 의 `near_dup` 값)으로 `{eval_ref, len_norm, exact_key, bands}`.
   함수는 pbench 공용 사본(`nearcopy/` — 사본 sha 대조 시험). 문항 글은 메모리에서만 쓰고 어디에도 싣지 않는다.
② 봉인 몫(418 · 996 · 1,000): near_index 줄을 몫 이름만 붙여 그대로 옮김(다시 짓지 않음 — 봉인 묶음을 열지 않음).
③ 전수 집계(시작 전·종료 둘 다): 몫마다 ⓐ eval_ref 집합 일치 ⓑ 몫 안 유일 ⓒ 수 = expected(상수). 대조 재료는 식별자 해시뿐.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .nearcopy import final as FN
from .nearcopy import gen as G
from .nearcopy import near as NR
from .nearcopy import norm as N

RULE = "leakprint-1"


@dataclass(frozen=True)
class Part:
    name: str
    side: str  # open(열린 개발 묶음 — 이 도구가 지문을 지음) | sealed(near_index 줄을 옮김)
    source: str  # open = 묶음 산출 이름(manifest name) · sealed = near_index 줄의 suite 값
    expected: int


#: 계약 상수 — 몫 이름과 기대 수의 정본(eval.md §48.1 표 · rl.md §3.1 이 가리킴). 바꾸면 새 규칙 판.
LEAK_PARTS_V1: tuple[Part, ...] = (
    Part("dev_299", "open", "suite-tune-v0", 299),
    Part("frozen_dev_505", "open", "suite-tune-pool-v0", 505),
    Part("sealed_418", "sealed", "final_heldout", 418),
    Part("sealed_996", "sealed", "final_aux", 996),
    Part("aux_1000", "sealed", "scored", 1000),
)
PART_NAMES = tuple(p.name for p in LEAK_PARTS_V1)
OPEN_PARTS = {p.source: p for p in LEAK_PARTS_V1 if p.side == "open"}
SEALED_PARTS = {p.source: p for p in LEAK_PARTS_V1 if p.side == "sealed"}
EXPECTED = {p.name: p.expected for p in LEAK_PARTS_V1}

#: 줄 키(정확히 이 다섯 — 글·보기·정답 칸 없음: leak.fields)
ROW_FIELDS = ("part", "eval_ref", "len_norm", "exact_key", "bands")
LIST_KEYS = ("rule", "rules", "parts")
PART_KEYS = ("suite", "source_content_id", "items", "expected")
#: near_index 줄 키(pbench overlap_index record)
INDEX_ROW_FIELDS = ("eval_ref", "suite", "len_norm", "exact_key", "bands")
_REF = re.compile(r"^[0-9a-f]{12}$")
_KEY = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass(frozen=True)
class NearDup:
    """짧은 글 규칙 값 — near_index 를 지은 pbench final run 의 resolved params `near_dup`(사람 값 config holdout.near_dup) 그대로."""

    short_min_words: int
    answer_token_vocab: tuple[str, ...]


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def eval_ref(item_id: str) -> str:
    """열린 몫 — sha256(문항 id) 앞 12자(eval.md §48.2 ①)."""
    return sha(item_id)[:12]


def canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def rules_version(rules: Mapping[str, Any]) -> str:
    """measure 의 rules_version — near_index rules 의 정규 JSON sha256(판을 글 없이 가리킴)."""
    return "sha256:" + sha(canonical(rules))


# ═══════════════════════════ 규칙 판 확인 ═══════════════════════════


def rules_problems(rules: Any) -> list[str]:
    """near_index index.json 의 rules 가 이 도구의 사본이 구현한 판인가 — 아니면 지은 지문이 색인과 다른 규칙이 됨(input_invalid)."""
    if not isinstance(rules, Mapping):
        return [f"rules 가 표가 아님({type(rules).__name__})"]
    out = []
    if rules.get("norm") != N.NORM_VERSION:
        out.append(f"norm {rules.get('norm')!r} ≠ {N.NORM_VERSION}")
    if rules.get("shingle") != {"unit": "char", "n": NR.SHINGLE_N}:
        out.append(f"shingle {rules.get('shingle')!r} ≠ 글자 {NR.SHINGLE_N}-그램")
    if rules.get("bands") != NR.BANDS or rules.get("rows") != NR.ROWS:
        out.append(f"밴드 {rules.get('bands')!r} × {rules.get('rows')!r} ≠ {NR.BANDS} × {NR.ROWS}")
    tm = rules.get("tmpl")
    if not isinstance(tm, Mapping) or tm.get("rule") != NR.TMPL_RULE:
        out.append(
            f"tmpl 규칙 {(tm or {}).get('rule') if isinstance(tm, Mapping) else tm!r} ≠ {NR.TMPL_RULE}"
        )
    elif not isinstance(tm.get("affixes"), Mapping):
        out.append("tmpl.affixes 가 표가 아님")
    else:
        for g, a in tm["affixes"].items():
            for side in ("head", "tail"):
                x = a.get(side) if isinstance(a, Mapping) else "?"
                if x is not None and not (
                    isinstance(x, Mapping)
                    and isinstance(x.get("chars"), int)
                    and x["chars"] > 0
                    and isinstance(x.get("sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", x["sha256"])
                ):
                    out.append(f"tmpl.affixes.{g}.{side} 꼴이 {{chars, sha256}} 가 아님")
    return out


def near_dup_of(params: Any) -> tuple[NearDup | None, str | None]:
    """near_index resolved params 의 near_dup → NearDup(없거나 꼴이 틀리면 (None, 사유))."""
    nd = params.get("near_dup") if isinstance(params, Mapping) else None
    if not isinstance(nd, Mapping):
        return None, "near_index 를 지은 run 의 near_dup 값이 없음(resolved_config params.near_dup)"
    w, v = nd.get("short_min_words"), nd.get("answer_token_vocab")
    if not (isinstance(w, int) and w >= 1) or not (
        isinstance(v, list) and all(isinstance(x, str) for x in v)
    ):
        return None, "near_dup.short_min_words(정수 ≥ 1)·answer_token_vocab(글 목록) 꼴이 아님"
    return NearDup(w, tuple(v)), None


# ═══════════════════════════ 줄 짓기 ═══════════════════════════


def open_row(
    part: str, it: Mapping[str, Any], affixes: Mapping[str, Any], nd: NearDup
) -> dict[str, Any]:
    """열린 묶음 문항 하나 → 지문 줄. pbench final 의 외부 문항 노드(near.build_node — 묶음 키 = 원천)와 같은 순서:
    정규화 줄기 → 그 원천의 틀 조각을 해시로 맞춰 뗌(다 지워지면 떼지 않음) → 정렬한 보기와 이음 → 짧은 글이면 밴드 없음.
    질문·지시가 모두 비면 final 의 S1 꼴(compare_key · 밴드 없음)."""
    ref = eval_ref(str(it["id"]))
    m = NR.material(dict(it))
    if m is None:
        p = it.get("prompt") or {}
        q0 = str(p.get("question") or "")
        opts0 = [str(o.get("text") or "") for o in p.get("options") or [] if isinstance(o, Mapping)]
        return {
            "part": part,
            "eval_ref": ref,
            "len_norm": len(N.norm(q0)),
            "exact_key": FN.compare_key(q0, opts0, exam=True),
            "bands": [],
        }
    q, opts = m
    stem = NR.stem_norm(q)
    aff = affixes.get(str(it.get("source")))
    if isinstance(aff, Mapping):
        s2 = G._strip_by_hash(stem, (aff.get("head"), aff.get("tail")))  # noqa: SLF001 — 공용 사본
        if s2 is not None:
            stem = s2
    text, L, _kind = NR.compose(stem, [N.norm(o) for o in opts])
    reason = NR.skip_reason(q, opts, nd)
    bands = None if reason else NR.bands_of(text)
    return {
        "part": part,
        "eval_ref": ref,
        "len_norm": L,
        "exact_key": NR.exact_key(text),
        "bands": list(bands or []),
    }


def sealed_row(part: str, r: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "part": part,
        "eval_ref": r["eval_ref"],
        "len_norm": r["len_norm"],
        "exact_key": r["exact_key"],
        "bands": list(r["bands"]),
    }


def row_key(r: Mapping[str, Any]) -> tuple[str, str]:
    return (str(r.get("part")), str(r.get("eval_ref")))


@dataclass
class OpenInput:
    part: Part
    name: str
    content_id: str
    items: list[dict[str, Any]]


@dataclass
class Built:
    rows: list[dict[str, Any]]
    list_json: dict[str, Any]
    by_part_in: dict[str, list[str]]  # 몫 → 입력 쪽 eval_ref(중복 그대로)


def input_refs(
    opens: Sequence[OpenInput], index_rows: Iterable[Mapping[str, Any]]
) -> dict[str, list[str]]:
    """몫 → 입력 쪽 eval_ref 목록(열린 몫 = 문항 id 의 sha256 앞 12자 · 봉인 몫 = near_index 그 suite 줄의 eval_ref). 중복을 지우지 않음."""
    out: dict[str, list[str]] = {p.name: [] for p in LEAK_PARTS_V1}
    for o in opens:
        out[o.part.name] += [eval_ref(str(it.get("id"))) for it in o.items]
    for r in index_rows:
        p = SEALED_PARTS.get(str(r.get("suite")))
        if p is not None:
            out[p.name].append(str(r.get("eval_ref")))
    return out


def build(
    opens: Sequence[OpenInput],
    index_rows: Sequence[Mapping[str, Any]],
    rules: Mapping[str, Any],
    nd: NearDup,
    near_index_content_id: str,
) -> Built:
    affixes = (rules.get("tmpl") or {}).get("affixes") or {}
    rows: list[dict[str, Any]] = []
    for o in opens:
        rows += [open_row(o.part.name, it, affixes, nd) for it in o.items]
    for r in index_rows:
        p = SEALED_PARTS.get(str(r.get("suite")))
        if p is not None:
            rows.append(sealed_row(p.name, r))
    rows.sort(key=row_key)
    counts = Counter(str(r["part"]) for r in rows)
    parts: dict[str, Any] = {}
    by_open = {o.part.name: o for o in opens}
    for p in LEAK_PARTS_V1:
        o = by_open.get(p.name)
        parts[p.name] = {
            "suite": o.name if o is not None else p.source,
            "source_content_id": o.content_id if o is not None else near_index_content_id,
            "items": counts.get(p.name, 0),
            "expected": p.expected,
        }
    return Built(
        rows,
        {"rule": RULE, "rules": json.loads(json.dumps(rules)), "parts": parts},
        input_refs(opens, index_rows),
    )


# ═══════════════════════════ 전수 집계 ③ ═══════════════════════════


def part_problems(
    in_refs: Mapping[str, Sequence[str]], out_rows: Iterable[Mapping[str, Any]]
) -> list[str]:
    """몫마다 ⓐ 입력·출력 eval_ref 집합 일치 ⓑ 입력·출력 모두 몫 안 유일 ⓒ 수 = expected. 메시지에 문항 글·id 없이 수만."""
    out_refs: dict[str, list[str]] = {p.name: [] for p in LEAK_PARTS_V1}
    stray = 0
    for r in out_rows:
        if r.get("part") in out_refs:
            out_refs[str(r["part"])].append(str(r.get("eval_ref")))
        else:
            stray += 1
    probs = []
    for p in LEAK_PARTS_V1:
        a_in, a_out = list(in_refs.get(p.name, [])), out_refs[p.name]
        s_in, s_out = set(a_in), set(a_out)
        missing, extra = len(s_in - s_out), len(s_out - s_in)
        dup = (len(a_in) - len(s_in)) + (len(a_out) - len(s_out))
        if missing or extra or dup or len(a_in) != p.expected or len(a_out) != p.expected:
            probs.append(
                f"몫 {p.name}: 입력 {len(a_in)}·출력 {len(a_out)}·빠짐 {missing}·남음 {extra}·중복 {dup}·기대 {p.expected}"
                " — 일부 문항이 빠진 목록은 내지 않습니다"
            )
    if stray:
        probs.append(f"모르는 몫 이름의 줄 {stray}개(아는 몫: {', '.join(PART_NAMES)})")
    return probs


# ═══════════════════════════ 산출 꼴 검사(타입 checks) ═══════════════════════════


def row_problems(rows: Sequence[Any]) -> list[str]:
    """leak.fields — 줄 키가 정확히 다섯(글 칸이 있으면 거부)·값 꼴."""
    bad = 0
    extra_keys: set[str] = set()
    for r in rows:
        if not isinstance(r, Mapping) or tuple(sorted(r)) != tuple(sorted(ROW_FIELDS)):
            bad += 1
            if isinstance(r, Mapping):
                extra_keys |= set(r) - set(ROW_FIELDS)
            continue
        b = r["bands"]
        if (
            r["part"] not in PART_NAMES
            or not isinstance(r["eval_ref"], str)
            or not _REF.match(r["eval_ref"])
            or type(r["len_norm"]) is not int
            or r["len_norm"] < 0
            or not isinstance(r["exact_key"], str)
            or not _KEY.match(r["exact_key"])
            or not isinstance(b, list)
            or len(b) not in (0, NR.BANDS)
            or any(type(x) is not int or x < 0 for x in b)
        ):
            bad += 1
    if not bad:
        return []
    more = f" — 선언 밖 칸 {sorted(extra_keys)[:5]}" if extra_keys else ""
    return [f"leak.fields: 줄 {bad}개가 {{{', '.join(ROW_FIELDS)}}} 꼴이 아님{more}"]


def list_problems(head: Any) -> list[str]:
    """leak.fields(list.json 꼴) — {rule, rules, parts{<몫>: {suite, source_content_id, items, expected}}}."""
    if not isinstance(head, Mapping) or tuple(sorted(head)) != tuple(sorted(LIST_KEYS)):
        keys = sorted(head) if isinstance(head, Mapping) else type(head).__name__
        return [f"leak.fields: list.json 키가 {list(LIST_KEYS)} 가 아님({keys})"]
    out = []
    if head["rule"] != RULE:
        out.append(f"leak.fields: list.json rule {head['rule']!r} ≠ {RULE}")
    parts = head["parts"]
    if not isinstance(parts, Mapping):
        return [*out, "leak.fields: list.json parts 가 표가 아님"]
    for k, v in parts.items():
        if not isinstance(v, Mapping) or tuple(sorted(v)) != tuple(sorted(PART_KEYS)):
            out.append(f"leak.fields: parts.{k} 키가 {list(PART_KEYS)} 가 아님")
    return out


def complete_problems(head: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """leak.parts_complete — 다섯 몫 모두 · items = expected(상수) · list.json 과 줄 셈 같음 · 몫 안 eval_ref 유일."""
    parts = head.get("parts") if isinstance(head, Mapping) else None
    if not isinstance(parts, Mapping):
        return ["leak.parts_complete: list.json parts 가 없음"]
    out = []
    if set(parts) != set(PART_NAMES):
        out.append(f"leak.parts_complete: 몫 {sorted(parts)} ≠ 다섯 몫 {sorted(PART_NAMES)}")
    n = Counter(str(r.get("part")) for r in rows)
    refs: dict[str, list[str]] = {}
    for r in rows:
        refs.setdefault(str(r.get("part")), []).append(str(r.get("eval_ref")))
    for p in LEAK_PARTS_V1:
        v = parts.get(p.name)
        if not isinstance(v, Mapping):
            continue
        if v.get("expected") != p.expected or v.get("items") != p.expected:
            out.append(
                f"leak.parts_complete: 몫 {p.name} items {v.get('items')!r}·expected {v.get('expected')!r} ≠ 기대 {p.expected}"
            )
        if n.get(p.name, 0) != v.get("items"):
            out.append(
                f"leak.parts_complete: 몫 {p.name} 줄 {n.get(p.name, 0)} ≠ list.json items {v.get('items')!r}"
            )
        rs = refs.get(p.name, [])
        if len(set(rs)) != len(rs):
            out.append(
                f"leak.parts_complete: 몫 {p.name} 안 eval_ref 중복 {len(rs) - len(set(rs))}"
            )
    return out


def order_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """entry.order_by_key — (part, eval_ref) 코드포인트 오름차순·중복 없음."""
    keys = [row_key(r) for r in rows]
    if any(a >= b for a, b in zip(keys, keys[1:], strict=False)):
        return ["entry.order_by_key: 줄이 (part, eval_ref) 오름차순·중복 없음이 아님"]
    return []


# ═══════════════════════════ measure ═══════════════════════════


def measure(b: Built, near_index_content_id: str) -> dict[str, Any]:
    """eval.leakprint — 수와 식별자만(eval.md §48.2)."""
    return {
        "rule": RULE,
        "list_parts": {
            k: {
                "items": v["items"],
                "expected": v["expected"],
                "source_content_id": v["source_content_id"],
            }
            for k, v in b.list_json["parts"].items()
        },
        "near_index_content_id": near_index_content_id,
        "rules_version": rules_version(b.list_json["rules"]),
    }


def keys_measure(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """eval.leakprint_keys — 몫별 서로 다른 완전 일치 열쇠 수 · 열쇠를 다른 문항과 나눠 가진 문항 수 · 밴드 없는 문항 수(짧은 글 — 완전 일치로만 대조됨) ·
    두 몫 이상에 나오는 열쇠 수. 수만(목록 없음)."""
    by: dict[str, Counter[str]] = {p.name: Counter() for p in LEAK_PARTS_V1}
    nob: Counter[str] = Counter()
    for r in rows:
        p = str(r.get("part"))
        if p in by:
            by[p][str(r.get("exact_key"))] += 1
            if not r.get("bands"):
                nob[p] += 1
    parts_of: dict[str, set[str]] = {}
    for p, c in by.items():
        for k in c:
            parts_of.setdefault(k, set()).add(p)
    return {
        "by_part": {
            p: {
                "exact_keys_distinct": len(c),
                "exact_key_shared_items": sum(n for n in c.values() if n > 1),
                "bands_empty": nob.get(p, 0),
            }
            for p, c in by.items()
        },
        "cross_part_exact_shared": sum(1 for s in parts_of.values() if len(s) > 1),
    }
