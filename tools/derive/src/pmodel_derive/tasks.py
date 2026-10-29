# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·T)
"""규칙 파생 판 1 — 조문 번호 맞히기 `article_number`·판시사항 극성 `holding_polarity`(docs/tools/derive.md §3).

정답은 원천 구조(헤딩의 조 번호, 판시사항 끝의 원천 표지)가 정하고 오답 보기도 코드가 고른다(v1 교훈 — LLM 재서술·제목 휴리스틱 정답은 버림).
명령 `bench` = 보존 단위에서만 평가 후보, `train` = 보존 단위가 아닌 것에서만 학습 과제.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from . import _frame as F
from . import articles
from . import typechecks as T

RULE_VERSION = "derive-1"
ARTICLE_TMPL = "「{law}」에서 「{title}」을(를) 정한 조문은 무엇입니까?"
POLARITY_TMPL = "다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n{issue}"
POLARITY_OPTIONS = ("적극", "소극")
#: 과제별 제목 정책(판 2, D2-0230 — derive.md §14.1). required = 후보 `title`·학습 `meta.qa.title` 이 모든 줄에 있음, none = 키 없음.
#: 과제를 더하면 여기에 행이 있어야 한다(없으면 `policy_of` 가 거부 — 조용히 none 이 되지 않음).
TITLE_POLICY = {"article_number": "required", "holding_polarity": "none"}
LETTERS = "ABCDEFGHIJ"
HOLDING_SECTION = re.compile(r"(?:^|\n)## 판시사항\n(.*?)(?=\n## |\Z)", re.S)
#: 항목 표지 — `[k]` 또는 한글 음절 뒤가 아닌 자리의 「가.」~「하.」 열네 글자 열거(계약 §3.2, D2-0189 ⑨ —
#: `[가-하]` 범위는 그 사이 모든 음절을 잡아 「… 등.」 같은 자리를 자름)
MARKS = "가나다라마바사아자차카타파하"
SEGMENT = re.compile(rf"\[\d+\]|(?<![가-힣])[{MARKS}]\.")
LEADING_MARK = re.compile(rf"^(?:\[\d+\]|[{MARKS}]\.)\s*")
MARKER = re.compile(r"\((적극|소극)\)")
END_MARKER = re.compile(r"\((적극|소극)\)[.\s]*$")
MIN_ISSUE_CHARS = 10
#: 표본 단위(공통 §A7) — pbench units.SAMPLE_FIELDS 와 같은 표
SAMPLE_FIELDS = {
    "law_main": "법령키", "law_addenda": "법령키", "law_annex": "법령키", "precedent": "판례정보일련번호",
    "admrul_main": "행정규칙일련번호", "admrul_addenda": "행정규칙일련번호", "admrul_annex": "행정규칙일련번호",
}  # fmt: skip
DROP_NAMES = ("excluded_upstream", "no_title", "deleted", "duplicate_key", "duplicate_title", "generic_title",
              "too_few_articles", "no_marker", "multi_marker", "too_short", "answer_in_prompt", "held_out",
              "not_held_out", "unit_not_eligible", "distractor_of_held_out")  # fmt: skip


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def shuffle(item_id: str, texts: list[str], seed: int) -> list[str]:
    return sorted(texts, key=lambda t: sha(f"shuffle:{seed}:{item_id}:{t}"))


def segments(section: str) -> list[str]:
    """판시사항 구간 → 항목들(원천 순서, 표지를 단 조각 그대로 — 표지는 판정할 때 뗌)."""
    cuts = [0] + [m.start() for m in SEGMENT.finditer(section)] + [len(section)]
    out = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        seg = section[
            a:b
        ].strip()  # 표지를 단 조각 — 표지만 남은 조각(「[2] 가. …」의 「[2]」)도 항목 하나(k 를 셈)
        if seg:
            out.append(seg)
    return out


def judge_polarity(seg: str) -> tuple[str | None, str | None, str]:
    """(사유|None, 정답 표지|None, 쟁점 글). 판정 순서: 표지 둘 이상 → multi_marker, 표지를 뗀 글이 비면 too_short,
    끝이 표지가 아니면 no_marker, 쟁점 10자 미만 too_short, 쟁점에 적극·소극 → answer_in_prompt."""
    seg = LEADING_MARK.sub("", seg).strip()
    n = len(MARKER.findall(seg))
    m = END_MARKER.search(seg)
    if n > 1:
        return "multi_marker", None, seg
    if not seg:
        return "too_short", None, seg
    if m is None:
        return "no_marker", None, seg
    issue = seg[: m.start()].strip()
    if len(issue) < MIN_ISSUE_CHARS:
        return "too_short", None, issue
    if any(w in issue for w in POLARITY_OPTIONS):
        return "answer_in_prompt", m.group(1), issue
    return None, m.group(1), issue


@dataclass
class Registry:
    items: dict[tuple[str, str], dict[str, Any]]
    docs: dict[str, dict[str, Any]]
    any_doc: set[str]

    @classmethod
    def of(cls, units: list[dict[str, Any]]) -> Registry:
        return cls(
            {(u["doc_id"], u["item_key"]): u for u in units if u["kind"] == "item"},
            {u["doc_id"]: u for u in units if u["kind"] == "doc"},
            {u["doc_id"] for u in units},
        )


@dataclass
class Out:
    rows: list[dict[str, Any]] = field(default_factory=list)
    found: Counter[str] = field(default_factory=Counter)
    emitted: Counter[str] = field(default_factory=Counter)
    dropped: Counter[str] = field(default_factory=Counter)
    polarity: Counter[str] = field(default_factory=Counter)
    laws_used: set[str] = field(default_factory=set)
    laws_too_few: set[str] = field(default_factory=set)
    ran: set[str] = field(
        default_factory=set
    )  # 이 입력에서 돈 과제(그 doc_kind 문서가 하나라도 있었음)
    sample: dict[str, Any] | None = None
    #: 낸 줄의 과제 × {with_title, without_title}(판 2 — `derive.titles`)
    titles: Counter[tuple[str, str]] = field(default_factory=Counter)
    #: 표본을 고른 직후의 `time.monotonic()` — 입력이 표본이 아닐 때 외삽 고정 몫의 끝(D2-0231)
    selected_at: float | None = None
    selected_rss_mb: float | None = None


def policy_of(task: str) -> str:
    """과제의 제목 정책 — 표에 없는 과제는 만들 수 없음(KeyError 대신 뜻을 아는 오류)."""
    try:
        return TITLE_POLICY[task]
    except KeyError:
        raise ValueError(
            f"TITLE_POLICY 에 과제 {task!r} 의 행이 없음 — 과제를 더할 때 정책을 함께 정해야 함"
        ) from None


def _item(
    task: str,
    doc: dict[str, Any],
    unit_key: str,
    group_id: str,
    question: str,
    opts: list[tuple[str, int]],
    answer: str,
    title: str | None = None,
) -> dict[str, Any]:
    row = {
        "id": f"{task}:{doc['id']}:{unit_key}",
        "task": task,
        "item_origin": "derived",
        "record_source": "human",
        "source": doc["source"],
        "source_doc_id": doc["id"],
        "unit_key": unit_key,
        "group_id": group_id,
        "prompt": {"question": question, "options": [{"text": t, "key": k} for t, k in opts]},
        "answer": {"choice_index": [t for t, _ in opts].index(answer), "text": answer},
        "scoring": "choice",
    }
    if (
        title is not None
    ):  # 값이 있는 줄에만(null·빈 글을 쓰지 않음 — 줄 바이트는 키 정렬이라 순서 무관)
        row["title"] = title
    return row


def _record(
    task: str,
    doc: dict[str, Any],
    unit_key: str,
    question: str,
    texts: list[str],
    answer: str,
    seed: int,
    title: str | None = None,
) -> dict[str, Any]:
    rid = f"{task}:{doc['id']}:{unit_key}"
    order = shuffle(rid, texts, seed)
    lines = "\n".join(f"{LETTERS[i]}. {t}" for i, t in enumerate(order))
    letter = LETTERS[order.index(answer)]
    qa = {"question": question, "answer": answer}
    if title is not None:
        qa["title"] = title
    rec = {
        "id": rid,
        "task_name": task,
        "messages": [
            {"role": "user", "content": f"{question}\n{lines}\n답:"},
            {"role": "assistant", "content": f"{letter}. {answer}"},
        ],
        "meta": {
            "source": doc["source"],
            "source_doc_id": doc["id"],
            "unit_key": unit_key,
            "group_id": f"doc:{doc['id']}",
            "split": "train",
            "rule_version": RULE_VERSION,
            "qa": qa,
        },
    }
    return rec


def excluded(doc: dict[str, Any]) -> bool:
    return (doc.get("labels") or {}).get("exclude_reason") is not None


def distractors(doc_id: str, key: str, elig: list[str], seed: int) -> list[str]:
    """오답 셋 — 같은 문서의 다른 적격 조를 sha256("distract:<seed>:<doc_id>#<열쇠>#<후보>") 오름차순 앞 셋(§3.1)."""
    return sorted(
        (k for k in elig if k != key), key=lambda c: sha(f"distract:{seed}:{doc_id}#{key}#{c}")
    )[:3]


def article_docs(doc: dict[str, Any], command: str, reg: Registry, seed: int, o: Out) -> None:
    arts = articles.judge(doc["text"])
    law = ((doc.get("metadata") or {}).get("src") or {}).get("법령명_한글") or ""
    elig = [a.key for a in arts if a.reason is None]
    if arts and len(elig) < articles.MIN_ELIGIBLE_PER_DOC:
        o.laws_too_few.add(doc["id"])
    # 소거 단서 차단(§3.1, D2-0189 ⑧): 이 문서의 보존 항목마다 bench 와 같은 규칙으로 오답 셋을 다시 골라 그 조를 학습에서 뺌
    held_wrong: set[str] = set()
    if command == "train":
        for key in elig:
            if (doc["id"], key) in reg.items:
                held_wrong |= set(distractors(doc["id"], key, elig, seed))
    for a in arts:
        task = "article_number"
        o.found[task] += 1
        unit = reg.items.get((doc["id"], a.key))
        why: str | None
        if excluded(doc):
            why = "excluded_upstream"
        elif command == "bench" and unit is None:
            why = "not_held_out"
        elif command == "train" and (unit is not None or doc["id"] in reg.docs):
            why = "held_out"
        elif command == "train" and a.key in held_wrong:
            why = "distractor_of_held_out"
        elif a.reason is not None:
            why = "unit_not_eligible" if command == "bench" else a.reason
        else:
            q = ARTICLE_TMPL.format(law=law, title=a.title)
            why = "answer_in_prompt" if T.ws_norm(a.key) in T.ws_norm(q) else None
        if why is not None:
            o.dropped[why] += 1
            continue
        q = ARTICLE_TMPL.format(law=law, title=a.title)
        wrong = distractors(doc["id"], a.key, elig, seed)
        if command == "bench":
            rid = f"{task}:{doc['id']}:{a.key}"
            texts = [a.key, *wrong]
            order = shuffle(rid, texts, seed)
            o.rows.append(
                _item(
                    task,
                    doc,
                    a.key,
                    unit["group_id"],
                    q,
                    [(t, texts.index(t)) for t in order],
                    a.key,
                    title=a.title,
                )
            )  # type: ignore[index]
        else:
            o.rows.append(_record(task, doc, a.key, q, [a.key, *wrong], a.key, seed, title=a.title))
        o.emitted[task] += 1
        o.titles[(task, "with_title")] += 1
        o.laws_used.add(doc["id"])


def polarity_docs(doc: dict[str, Any], command: str, reg: Registry, seed: int, o: Out) -> None:
    secs = HOLDING_SECTION.findall(doc["text"])
    segs = [s for sec in secs for s in segments(sec)]
    for k, seg in enumerate(segs, 1):
        task = "holding_polarity"
        key = f"판시사항#{k}"
        o.found[task] += 1
        unit = reg.docs.get(doc["id"])
        why: str | None
        if excluded(doc):
            why = "excluded_upstream"
        elif command == "bench" and unit is None:
            why = "not_held_out"
        elif command == "train" and doc["id"] in reg.any_doc:
            why = "held_out"
        else:
            why, ans, issue = judge_polarity(seg)
        if why is not None:
            o.dropped[why] += 1
            continue
        q = POLARITY_TMPL.format(issue=issue)
        if command == "bench":
            o.rows.append(
                _item(
                    task,
                    doc,
                    key,
                    unit["group_id"],
                    q,
                    [(t, i) for i, t in enumerate(POLARITY_OPTIONS)],
                    ans,
                )
            )  # type: ignore[index, arg-type]
        else:
            o.rows.append(_record(task, doc, key, q, list(POLARITY_OPTIONS), str(ans), seed))
        o.emitted[task] += 1
        o.titles[(task, "without_title")] += 1
        o.polarity[str(ans)] += 1


def sample_docs(
    docs: list[dict[str, Any]], limit: int | None, input_is_sample: bool
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    if limit is None:
        return docs, None

    def ukey(d: dict[str, Any]) -> str:
        meta = d.get("metadata") or {}
        f = SAMPLE_FIELDS.get(str(meta.get("doc_kind")))
        v = (meta.get("src") or {}).get(f) if f else None
        return str(v) if v not in (None, "") else str(d["id"])

    keys = sorted({ukey(d) for d in docs})
    if input_is_sample:
        return docs, {"limit": limit, "units_in": len(keys), "units_taken": len(keys)}
    take = set(sorted(keys, key=lambda k: sha("sample:" + k))[:limit])
    return [d for d in docs if ukey(d) in take], {
        "limit": limit,
        "units_in": len(keys),
        "units_taken": len(take),
    }


def derive(
    docs: list[dict[str, Any]],
    units: list[dict[str, Any]],
    command: str,
    params: Any,
    *,
    input_is_sample: bool,
) -> Out:
    reg = Registry.of(units)
    o = Out()
    docs, o.sample = sample_docs(sorted(docs, key=lambda d: d["id"]), params.limit, input_is_sample)
    o.selected_at, o.selected_rss_mb = time.monotonic(), F.peak_rss_mb()
    for doc in docs:
        kind = (doc.get("metadata") or {}).get("doc_kind")
        if kind == "law_main" and "article_number" in params.tasks:
            o.ran.add("article_number")
            article_docs(doc, command, reg, params.seed, o)
        elif kind == "precedent" and "holding_polarity" in params.tasks:
            o.ran.add("holding_polarity")
            polarity_docs(doc, command, reg, params.seed, o)
    o.rows.sort(key=lambda r: r["id"])
    return o


def measures(o: Out, params: Any) -> dict[str, Any]:
    ledger = {
        "in": sum(o.found.values()),
        "out": len(o.rows),
        "dropped": {n: int(o.dropped.get(n, 0)) for n in DROP_NAMES},
    }
    ledger["by_input"] = {
        "clean": {"in": ledger["in"], "out": ledger["out"], "dropped": dict(ledger["dropped"])}
    }
    return {
        "derive.items": {
            t: {"candidates": int(o.found.get(t, 0)), "emitted": int(o.emitted.get(t, 0))}
            for t in params.tasks
            if t in o.ran
        },
        # 돌지 않은 과제는 null(재지 않음) — 0 은 「돌았는데 없음」(§6, D2-0189 ⑨)
        "derive.polarity": {k: int(o.polarity.get(k, 0)) for k in POLARITY_OPTIONS}
        if "holding_polarity" in o.ran
        else None,
        "derive.article": {
            "laws_used": len(o.laws_used),
            "laws_too_few": len(o.laws_too_few),
            "distractor_excluded": int(o.dropped.get("distractor_of_held_out", 0)),
        }
        if "article_number" in o.ran
        else None,
        "derive.ledger": ledger,
        # 이 입력에서 돈 과제만 키(돌지 않으면 키 없음 — 0 은 「돌았는데 없음」). 정책 표는 TITLE_POLICY
        "derive.titles": {
            t: {
                "policy": policy_of(t),
                "with_title": int(o.titles.get((t, "with_title"), 0)),
                "without_title": int(o.titles.get((t, "without_title"), 0)),
            }
            for t in params.tasks
            if t in o.ran
        },
    }


def read_docs(d: Any) -> list[dict[str, Any]]:
    return list(F.iter_shards(d / "documents"))
