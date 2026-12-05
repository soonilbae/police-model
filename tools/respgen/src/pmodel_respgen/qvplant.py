# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0911, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭(P·K·FC·QS·QC), 결함 종류 갈래를 한 함수에서
"""판정자 민감도 — 심은 결함 `plant-1`(respgen.md §35.36 ⑥ — `plant_rule = plant-1` 을 준 qverify run 만 · 구현 회차 R-qv3).

- `QV_PLANT_V1`(계약 상수 — 35.16 D 층과 같은 표): 범위 확대(계획 scope 문구를 질문에서 지움) · 양태 바꿈(QV_MODALITY_SWAP_V1 의 다른 부류 어미로) ·
  값 바꿈(정답 구간의 수를 다른 수로) · CPT 출처 지움(출처 표지 구절 삭제 — 판 3 통과층 최대 결함 자리) · SFT·RL 근거 밖 정답(정답의 수를 근거에 없는 수로).
  바꿀 자리가 없는 기반은 건너뜀(결정적). 기반 = 후보 가운데 sha256("plant:<seed>:<id>") 순 · 종류마다 앞 `per_kind` 개.
- 사본 id = "plant:<종류>:<기반 id>" — 산출 records 에 넣지 않음(사후 검사 qv.plant_isolated) · 끝점에는 일반 문항과 같은 요청 글로 감(요청에 id 없음).
- 코드 행(ⓐ): qgen 의 해당 검사(qg.scope_kept · qg.modality_kept · qg.no_new_entities · qg.source_specific)를 후보 칸에서 다시 셈 —
  **같은 함수가 기반 후보에서 qgen 이 적은 결과를 그대로 내는 검사만** 사본에 씀(아니면 skip · 사유 replica_mismatch — 후보 칸만으로는 qgen 의 보기 칸을 다 복원하지 못하는 꼴).
"""

from __future__ import annotations

import copy
import hashlib
import re
from collections.abc import Mapping, Sequence
from types import SimpleNamespace
from typing import Any

from . import qgcheck as QC
from . import qgplan as P
from . import qgsource as QS
from ._qagen import qakit as K
from ._qagen._vendor.pmodel_gen import factcheck as FC

RULE = "plant-1"
#: 종류 → (판정자 축 · 코드 검사 · 쓰는 용도). 순서 = 보고 순서
QV_PLANT_V1: dict[str, dict[str, Any]] = {
    "scope_widen": {"axis": "scope_kept", "code": "qg.scope_kept", "modes": ("cpt", "sft", "rl")},
    "modality_swap": {
        "axis": "modality_kept",
        "code": "qg.modality_kept",
        "modes": ("cpt", "sft", "rl"),
    },
    "value_swap": {
        "axis": "answer_correct",
        "code": "qg.no_new_entities",
        "modes": ("cpt", "sft", "rl"),
    },
    "source_erase": {"axis": "closed_book_named", "code": "qg.source_specific", "modes": ("cpt",)},
    "out_of_source_answer": {
        "axis": "grounded",
        "code": "qg.no_new_entities",
        "modes": ("sft", "rl"),
    },
}
#: 양태 바꿈 어미 짝(앞 구절 → 다른 부류 구절 · 처음 나오는 구절 하나만 · 긴 것부터)
QV_MODALITY_SWAP_V1: tuple[tuple[str, str], ...] = (
    ("하여서는 아니 된다", "할 수 있다"),
    ("해서는 안 된다", "할 수 있다"),
    ("하여야 한다", "할 수 있다"),
    ("하여야 하는", "할 수 있는"),
    ("해야 한다", "할 수 있다"),
    ("할 수 없다", "할 수 있다"),
    ("할 수 있다", "하여야 한다"),
    ("할 수 있는", "하여야 하는"),
)
CODE_CHECKS = ("qg.scope_kept", "qg.modality_kept", "qg.no_new_entities", "qg.source_specific")
STATEMENT_FORMS = ("tf_fix", "ox_k")
OPT4 = ("mcq4_v", "mcq4_p", "mcq4_a")
_NUM = re.compile(r"\d+")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def kinds_for(mode: str) -> list[str]:
    return [k for k, v in QV_PLANT_V1.items() if mode in v["modes"]]


def plant_id(kind: str, base_id: str) -> str:
    return f"plant:{kind}:{base_id}"


def _tidy(s: str) -> str:
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\s+([,.?」)])", r"\1", s)
    s = re.sub(r"^[\s,]+", "", s)
    return s.strip()


def _answer_opt(rec: Mapping[str, Any]) -> int | None:
    for i, o in enumerate(rec.get("options") or []):
        if o.get("from") == "answer":
            return i
    return None


def _swap_num(text: str, source: str, avoid: Sequence[str], out_of_source: bool) -> str | None:
    m = _NUM.search(text or "")
    if m is None:
        return None
    n = int(m.group(0))
    for k in range(n + 1, n + 200):
        t = str(k)
        if t in avoid:
            continue
        if out_of_source and re.search(rf"(?<!\d){t}(?!\d)", source):
            continue
        return text[: m.start()] + t + text[m.end() :]
    return None


def material_of(rec: Mapping[str, Any], chunk_row: Mapping[str, Any]) -> QS.Material:
    """후보 칸에서 출처 재료(src-mark-1 — qgsource.material_of 가 자리에서 읽는 칸: 청크 · 정답 · 근거 문장 위치)."""
    a = rec.get("answer") or {}
    sent = a.get("sentence") or {}
    ans = (
        (int(a["start"]), int(a["end"]))
        if a.get("start") is not None and a.get("end") is not None
        else None
    )
    sl = SimpleNamespace(
        chunk=P.make_chunk(dict(chunk_row), None),
        answer=ans,
        sentence=(int(sent.get("start") or 0), int(sent.get("end") or 0)),
    )
    return QS.material_of(sl)  # type: ignore[arg-type]


def make_copy(
    kind: str,
    rec: Mapping[str, Any],
    *,
    fact: Mapping[str, Any] | None,
    chunk_row: Mapping[str, Any],
    source: str,
    mode: str,
) -> dict[str, Any] | None:
    """기반 후보 → 결함을 심은 사본 후보(같은 칸 꼴 — 렌더·검증 요청이 일반 후보와 같은 길) | None(바꿀 자리 없음)."""
    form = str(rec.get("form") or "")
    c = copy.deepcopy(dict(rec))
    q = str(c.get("question") or "")
    a = c.get("answer") or {}
    if kind == "scope_widen":
        sc = str(((fact or {}).get("scope") or {}).get("text") or "")
        if len(P.fold(sc)) < 2 or form == "ox_pair":
            return None
        loc = P.locate(q, sc)
        if loc is None:
            return None
        nq = _tidy(q[: loc[0]] + q[loc[1] :])
        if not nq or nq == q:
            return None
        c["question"] = nq
    elif kind == "modality_swap":
        targets: list[tuple[str, int | None]] = [("question", None)]
        if form in OPT4 and _answer_opt(c) is not None:
            targets.append(("option", _answer_opt(c)))
        done = False
        for where, oi in targets:
            t = q if where == "question" else str(c["options"][oi]["text"])
            for old, new in QV_MODALITY_SWAP_V1:
                if old in t:
                    nt = t.replace(old, new, 1)
                    if where == "question":
                        c["question"] = nt
                    else:
                        c["options"][oi] = {**c["options"][oi], "text": nt}
                        if a.get("text") is not None and str(a.get("text")) == t:
                            c["answer"] = {**a, "text": nt}
                    done = True
                    break
            if done:
                break
        if not done:
            return None
    elif kind in ("value_swap", "out_of_source_answer"):
        oos = kind == "out_of_source_answer"
        opts = [str(o.get("text") or "") for o in c.get("options") or []]
        if form in STATEMENT_FORMS:
            anchor = str(a.get("text") or "")
            if a.get("truth") is not True or not anchor or anchor not in q:
                return None
            na = _swap_num(anchor, source, [], oos)
            if na is None:
                return None
            c["question"] = q.replace(anchor, na, 1)
        elif form in OPT4:
            oi = _answer_opt(c)
            if oi is None:
                return None
            old = opts[oi]
            new = _swap_num(old, source, [x for i, x in enumerate(opts) if i != oi], oos)
            if new is None or new in opts:
                return None
            c["options"][oi] = {**c["options"][oi], "text": new}
            if a.get("text") is not None and str(a["text"]) == old:
                c["answer"] = {**a, "text": new}
        elif form in ("ox_a", "ox_pair"):
            return None
        else:
            old = str(a.get("text") or "")
            new = _swap_num(old, source, [], oos)
            if new is None:
                return None
            c["answer"] = {**a, "text": new}
    elif kind == "source_erase":
        if mode != "cpt":
            return None
        try:
            m = material_of(rec, chunk_row)
        except (KeyError, TypeError, ValueError):
            return None
        toks = [
            QS.mark_text(m),
            m.case_no,
            m.court,
            m.title,
            m.main_title,
            *m.names,
            *(m.authors or ()),
        ]
        if m.cite is not None:
            toks += [m.cite.case_no, m.cite.court]
        toks = sorted({str(t) for t in toks if t and len(str(t)) >= 2}, key=lambda t: (-len(t), t))
        nq = q
        for t in toks:
            nq = nq.replace(t, "")
        nq = _tidy(nq)
        if not nq or nq == _tidy(q):
            return None
        c["question"] = nq
    else:  # pragma: no cover
        raise ValueError(kind)
    pid = plant_id(kind, str(rec["id"]))
    c["id"] = pid
    c["tags"] = []
    c["plant"] = {"kind": kind, "base_id": str(rec["id"])}
    return c


def draw(
    cands: Sequence[Mapping[str, Any]],
    *,
    seed: int,
    per_kind: int,
    mode: str,
    facts: Mapping[str, Mapping[str, Any]],
    chunk_rows: Mapping[str, Mapping[str, Any]],
    sources: Mapping[str, str],
) -> list[dict[str, Any]]:
    """종류마다 sha256("plant:<seed>:<id>") 순으로 기반을 훑어 앞 per_kind 개의 사본(바꿀 자리 없는 기반은 건너뜀). → 사본 후보 목록(id 순)."""
    order = sorted(cands, key=lambda r: (sha(f"plant:{seed}:{r['id']}"), str(r["id"])))
    out: list[dict[str, Any]] = []
    for kind in kinds_for(mode):
        got = 0
        for r in order:
            if got >= per_kind:
                break
            ch = chunk_rows[str(r["unit"]["chunk_id"])]
            cp = make_copy(
                kind,
                r,
                fact=facts.get(str(r["fact_id"])),
                chunk_row=ch,
                source=sources[str(r["id"])],
                mode=mode,
            )
            if cp is not None:
                out.append(cp)
                got += 1
    return sorted(out, key=lambda r: r["id"])


# ───────────────────────────── 코드 행(ⓐ) — 후보 칸에서 qgen 검사 다시 셈 ─────────────────────────────


def _visible_parts(c: Mapping[str, Any], mode: str) -> tuple[list[str], list[str]]:
    """(주장하는 글 — 양태·범위 대조, 모델이 쓴 글 — 새 실체 대조)."""
    q = str(c.get("question") or "")
    sc = str(c.get("scene") or "")
    opts = [str(o.get("text") or "") for o in c.get("options") or []]
    oi = _answer_opt(c)
    correct = opts[oi] if oi is not None else ""
    if c.get("form") == "ox_pair":
        anchor = [
            str(o.get("text") or "") for o in c.get("options") or [] if o.get("from") == "anchor"
        ]
        asserted = [x for x in (sc, *anchor) if x]
    else:
        asserted = [x for x in (q, sc, correct) if x]
    written = [x for x in (q, sc, *([] if c.get("form") == "mcq4_v" else opts)) if x]
    return asserted, written


def _scope(c: Mapping[str, Any], fact: Mapping[str, Any] | None, mode: str) -> str:
    sc = str(((fact or {}).get("scope") or {}).get("text") or "")
    hay = [str(c.get("question") or "")] + ([str(c.get("scene") or "")] if mode != "cpt" else [])
    if c.get("form") == "ox_pair":
        hay += [str(o.get("text") or "") for o in c.get("options") or []]
    return "pass" if any(P.contains(h, sc) for h in hay if h) else "fail"


def _modality(c: Mapping[str, Any], mode: str) -> str:
    sent = str(((c.get("answer") or {}).get("sentence") or {}).get("text") or "")
    asserted, _w = _visible_parts(c, mode)
    probs = [
        p
        for x in asserted
        for p in K.statement_fact_problems(
            x, sent, enabled=("polarity", "boundary_pairs", "modality", "proviso")
        )
    ]
    return "fail" if probs else "pass"


def _entities(
    c: Mapping[str, Any], chunk_row: Mapping[str, Any], src_extra: str, rev: int, mode: str
) -> str:
    ch = P.make_chunk(dict(chunk_row), None)
    titles = ch.titles()
    src = ch.text + ("\n" + src_extra if src_extra else "")
    if rev >= 3:
        try:
            mk = QS.mark_text(material_of(c, chunk_row))
        except (KeyError, TypeError, ValueError):
            mk = ""
        src += "\n" + mk if mk else ""
    _a, written = _visible_parts(c, mode)
    out = "\n".join(written)
    ent = FC.check_no_new_entities(src, out, known_names=titles)
    sv = FC.value_counter(src)
    new_vals = [k for k in FC.value_counter(out) if k not in sv]
    ent_fail = ent.status == "fail"
    if rev >= 2 and ent_fail:
        ent_fail = QC.new_entities_v2(src, out, ch, titles, None)
    return "fail" if ent_fail or new_vals else "pass"


def _source(c: Mapping[str, Any], chunk_row: Mapping[str, Any]) -> str:
    m = material_of(c, chunk_row)
    main = " ".join(x for x in (str(c.get("question") or ""), str(c.get("scene") or "")) if x)
    return QS.source_specific(m, main)[0]


def code_checks(
    copy_: Mapping[str, Any],
    base: Mapping[str, Any],
    *,
    fact: Mapping[str, Any] | None,
    chunk_row: Mapping[str, Any],
    src_extra: str,
    rev: int,
    mode: str,
) -> dict[str, str]:
    """사본의 코드 검사 넷 {검사: pass | fail | skip}. 같은 셈이 기반 후보에서 qgen 기록값과 같을 때만 사본 값을 씀(아니면 skip)."""
    base_checks = base.get("checks") or {}
    fns = {
        "qg.scope_kept": lambda c: _scope(c, fact, mode),
        "qg.modality_kept": lambda c: _modality(c, mode),
        "qg.no_new_entities": lambda c: _entities(c, chunk_row, src_extra, rev, mode),
        "qg.source_specific": lambda c: _source(c, chunk_row),
    }
    out: dict[str, str] = {}
    for k in CODE_CHECKS:
        want = base_checks.get(k)
        if want not in ("pass", "fail") or (k == "qg.source_specific" and rev < 3):
            out[k] = "skip"
            continue
        try:
            if fns[k](base) != want:
                out[k] = "skip"
                continue
            out[k] = fns[k](copy_)
        except (KeyError, TypeError, ValueError, IndexError):
            out[k] = "skip"
    return out
