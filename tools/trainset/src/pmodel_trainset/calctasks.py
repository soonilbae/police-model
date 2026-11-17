# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·DC·HD·R)
"""규칙 계산(기간·기한) 과제 T14 `deadline_calc` — 규칙표 `rule-calc-1` + 날짜 계산기 `datecalc-1` + 공휴일 표 `holidays-1` + 코드 틀 `tmpl-calc-1`
(docs/tools/trainset.md §5.8). 모델 생성 0(원칙 9).

- 후보 = 규칙 × 틀 × 기산일. 기산일은 창 [START_MIN, START_MAX] 의 날짜를 sha256(`calc:<seed>:<rule_id>:<틀 id>:<날짜>`) 순으로 줄 세워 앞에서 고름(계약 「sha256 순으로
  표 범위 안에서 결정적으로」 — k 대신 날짜를 열쇠로 써서 같은 틀·같은 날짜가 두 번 나오지 않음).
- 규칙마다 후보 수 = `per_rule_max`(config — 강화학습 소량 파일럿의 크기), 틀마다 ≤ ⌈per_rule_max / 틀 수⌉(계약 상수 — 틀을 돌아가며 채움).
- 지시학습: 틀 상황 + 물음 + 「참고 조문」(규칙 행의 인용 항 — `unit`) → 풀이 단계 + 「답: YYYY-MM-DD」. 강화학습: 같은 상황 + 물음(조문 없음 — TS-13) → `exact-1`(norm date).
- `source_doc_id` = 기간 조가 든 법령 문서, `unit_key` = 기간 조 열쇠(문서 안 「제N조」 — T9·T10 과 같은 꼴이라 §7 B1 조 단위 보존·B1′ 이 그대로 걸림).
  계산 근거 조(다른 법령 문서 포함)도 보존·차단 대조(`also_units` — 「보존 조에 기대는 규칙 행은 과제를 내지 않음」).
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import datecalc as DC
from . import doctasks as D
from . import holidays as HD
from . import rules_calc as R

TASK = "deadline_calc"
SOURCE = "law"
#: 기산일 창(계약 상수). 시작 = 행정기본법 시행(2021-03-23) 뒤 첫 달 — 행정 기간 계산 근거(제6조)가 그 날에 있었음. 즉시항고 7일(2019-12-31 시행)도 그 앞.
#: 끝 = 1 년 기간 + 휴일 연장이 공휴일 표 끝(2024-12-31) 안에 들게.
START_MIN = _dt.date(2021, 4, 1)
START_MAX = _dt.date(2023, 10, 31)
#: 상황 문장 틀(tmpl-calc-1). 자리: date(기산일) · role_topic(역할 + 은/는) · role_subj(역할 + 이/가) · case · event · event_adn · ask
TEMPLATES: Mapping[str, str] = {
    "c1": "{date}에 {role_topic} {event}. {ask}은 언제인가?",
    "c2": "{case}에서 {role_subj} {date}에 {event}. {ask}을 날짜로 답하시오.",
    "c3": "다음 상황에서 {ask}을 구하시오.\n상황: {role_topic} {date}에 {event}.",
    "c4": "{case}. {role_subj} {event_adn} 날은 {date}이다. {ask}은 며칠인가?",
    "c5": "{role_topic} {date}에 {event}. 관계 법령에 따를 때 {ask}은?",
}
#: 기산일에 요일을 붙이는 틀
WEEKDAY_TEMPLATES = frozenset({"c2", "c4"})
RL_TAIL = "\n\n마지막 줄에 「답: YYYY-MM-DD」 꼴로 날짜를 적으십시오."
CONTEXT_HEAD = "참고 조문:"
#: 시트 풀이 예시(규칙마다 3 — 계약 §5.9) — 연장 규칙은 말일 연장이 일어난 예 하나 이상, 불연장 규칙은 말일이 휴일인데 늘이지 않는 예 하나 이상
SHEET_EXAMPLES = 3
SHEET_TEMPLATE = "c1"
UNIT_KO = {"day": "일", "month": "개월", "year": "년"}


def josa(word: str, pair: tuple[str, str]) -> str:
    """받침 있으면 pair[0](은·이), 없으면 pair[1](는·가)."""
    ch = word[-1]
    if "가" <= ch <= "힣":
        return word + (pair[0] if (ord(ch) - 0xAC00) % 28 else pair[1])
    return word + pair[0]


def cite_label(law: str, art: str, para: int | None) -> str:
    return f"{law} {art}" + (f" 제{para}항" if para is not None else "")


def cites_of(rule: Mapping[str, Any], role: str) -> list[tuple[str, str, int | None]]:
    return [(law, art, para) for r, law, art, para in rule["cites"] if r == role]


def labels(rule: Mapping[str, Any], role: str) -> str:
    return "·".join(cite_label(*c) for c in cites_of(rule, role))


def windows() -> list[_dt.date]:
    """기산일 후보 — 창 안의 평일(토·일요일·공휴일 표의 날 제외). 판결 선고·처분 통지·고지가 휴일에 있는 상황 문장을 만들지 않음(현실성 — 설계 범위 안의 결정)."""
    n = (START_MAX - START_MIN).days + 1
    days = (START_MIN + _dt.timedelta(days=i) for i in range(n))
    return [d for d in days if HD.closed_why(d) is None]


def _key(seed: int, rule_id: str, tmpl: str, d: _dt.date) -> str:
    return hashlib.sha256(f"calc:{seed}:{rule_id}:{tmpl}:{d.isoformat()}".encode()).hexdigest()


def picks(rule: Mapping[str, Any], seed: int, per_rule_max: int) -> list[tuple[str, _dt.date]]:
    """(틀 id, 기산일) — 틀마다 ⌈상한 / 틀 수⌉ 이하, 틀을 돌아가며 채워 규칙당 상한까지."""
    tm = list(TEMPLATES)
    quota = math.ceil(per_rule_max / len(tm))
    days = windows()
    order = {
        t: sorted(days, key=lambda d, t=t: _key(seed, rule["rule_id"], t, d))[:quota] for t in tm
    }
    out: list[tuple[str, _dt.date]] = []
    for k in range(quota):
        for t in tm:
            if len(out) < per_rule_max and k < len(order[t]):
                out.append((t, order[t][k]))
    return out


def prompt(rule: Mapping[str, Any], tmpl: str, d: _dt.date) -> str:
    role = str(rule["role"])
    return TEMPLATES[tmpl].format(
        date=DC.kdate(d, weekday=tmpl in WEEKDAY_TEMPLATES),
        role_topic=josa(role, ("은", "는")),
        role_subj=josa(role, ("이", "가")),
        case=rule["case"],
        event=rule["event"],
        event_adn=rule["event_adn"],
        ask=rule["ask"],
    )


@dataclass
class LawDocs:
    """법령 이름 → (문서 id, 문서 글) — 입력 법령 정제 문서의 학습 뷰에서(문서 id 순 첫 것)."""

    by_name: dict[str, tuple[str, str]]
    #: 법령 정제 산출물 content_id(시트 근거의 원문 경로 — 판정자가 `output/prep/law-clean/<앞 12>/documents` 에서 같은 문서·조를 찾음)
    artifact: str = ""

    @classmethod
    def of_docs(cls, docs: Iterable[Mapping[str, Any]]) -> LawDocs:
        want = set(R.laws())
        got: dict[str, tuple[str, str]] = {}
        for d in sorted(docs, key=lambda x: str(x["id"])):
            if (d.get("metadata") or {}).get("doc_kind") != "law_main":
                continue
            name = D.law_name(d)
            if name in want and name not in got:
                got[name] = (str(d["id"]), str(d.get("text") or ""))
        return cls(got)

    def text(self, law: str, art: str) -> str | None:
        hit = self.by_name.get(law)
        return R.article_text(hit[1], art) if hit else None


def article_problems(ld: LawDocs) -> list[str]:
    """inputs.rule_articles_present — 규칙 행의 기간 조·계산 근거 조가 입력 법령 문서에 있고 조 글 sha256 이 규칙표 값과 같고, 인용 항이 그 조 글에 있음."""
    out: list[str] = []
    for (law, art), want in sorted(R.ARTICLE_SHA256.items()):
        t = ld.text(law, art)
        if t is None:
            out.append(f"{law} {art}: 입력 법령 문서에 없음")
        elif R.text_sha(t) != want:
            out.append(
                f"{law} {art}: 조 글 sha256 {R.text_sha(t)[:12]} ≠ 규칙표 {R.RULE_VERSION} 의 {want[:12]}(rule_article_changed — 법령 개정·정제 판 변경)"
            )
    for rule in R.RULES:
        for _role, law, art, para in rule["cites"]:
            t = ld.text(law, art)
            if t is not None and R.paragraph(t, para) is None:
                out.append(
                    f"{rule['rule_id']}: {cite_label(law, art, para)} 의 항을 조 글에서 못 찾음"
                )
    return out


def context(rule: Mapping[str, Any], ld: LawDocs) -> str:
    """지시학습 「참고 조문」 — 규칙 행의 인용 항(겹침 없이, 인용 순서)."""
    seen: list[tuple[str, str, int | None]] = []
    for _role, law, art, para in rule["cites"]:
        if (law, art, para) not in seen:
            seen.append((law, art, para))
    lines = [CONTEXT_HEAD]
    for law, art, para in seen:
        t = ld.text(law, art)
        body = R.paragraph(t, para) if t is not None else None
        body = " ".join(
            x.strip().lstrip("- ").strip() for x in (body or "").split("\n") if x.strip()
        )
        lines.append(f"- {cite_label(law, art, para)}: {body}")
    return "\n".join(lines)


def steps(rule: Mapping[str, Any], res: DC.Result) -> list[str]:
    """풀이 단계 글(번호 없이) — 계산 규정 사슬 → 기산점 → 초일 → 만료일 → 말일 처리 → 근거."""
    out: list[str] = []
    via = cites_of(rule, "via")
    if via:
        target = cites_of(rule, "first")[0][0]
        out.append(f"계산 규정: {labels(rule, 'via')}에 따라 {target}의 기간 계산 규정을 따른다.")
    out.append(
        f"기산점: {rule['start_kind']}은 {DC.kdate(res.start)}이다({labels(rule, 'start')})."
    )
    if rule["first_day"] == "excluded":
        out.append(
            f"초일 처리: 기간의 첫날은 산입하지 않으므로({labels(rule, 'first')}) {DC.kdate(res.count_from)}부터 센다."
        )
    else:
        out.append(
            f"초일 처리: 첫날을 1일로 산정하므로({labels(rule, 'first')}) {DC.kdate(res.count_from)}부터 센다."
        )
    n, unit = int(rule["value"]), str(rule["unit"])
    if unit == "day":
        out.append(f"만료일: 그날부터 {n}일째 되는 날은 {DC.kdate(res.raw_end)}이다.")
    else:
        out.append(
            f"만료일: {n}{UNIT_KO[unit]} 기간은 역에 따라 계산하므로({labels(rule, 'calendar')}) {DC.kdate(res.raw_end)}에 끝난다."
        )
    if rule["end_rule"] == "extend":
        if res.skipped:
            why = ", ".join(f"{DC.kdate(d)}은 {w}" for d, w in res.skipped)
            out.append(
                f"말일 처리: {why}이므로 기간은 그다음 날인 {DC.kdate(res.end)}에 끝난다({labels(rule, 'end')})."
            )
        else:
            out.append(
                f"말일 처리: {DC.kdate(res.raw_end)}은 토요일이나 공휴일이 아니므로 그날 기간이 끝난다({labels(rule, 'end')})."
            )
    elif res.closed_kept:
        out.append(
            f"말일 처리: {DC.kdate(res.raw_end)}은 {res.closed_kept}이지만 이 기간은 말일이 휴일이어도 늘이지 않는다({labels(rule, 'end')})."
        )
    else:
        out.append(f"말일 처리: {DC.kdate(res.raw_end)}에 기간이 끝난다({labels(rule, 'end')}).")
    arts = "·".join(f"{law} {art}" for law, art in R.rule_articles(rule))
    out.append(f"근거: {arts}.")
    return out


def solution(rule: Mapping[str, Any], res: DC.Result) -> str:
    body = "\n".join(f"{i}. {s}" for i, s in enumerate(steps(rule, res), 1))
    return f"{body}\n답: {res.end.isoformat()}"


def cands(ld: LawDocs, seed: int, per_rule_max: int) -> Iterable[D.Cand]:
    """규칙 계산 후보 — 법령 문서를 못 찾은 규칙은 그 규칙 후보 하나를 `article_unlocated` 로(장부가 닫히게 — 시작 전 검사가 먼저 막음)."""
    for rule in R.RULES:
        law, art, _para = R.period_cite(rule)
        hit = ld.by_name.get(law)
        rid = str(rule["rule_id"])
        also = tuple(
            (ld.by_name[lw][0], a)
            for lw, a in R.rule_articles(rule)
            if (lw, a) != (law, art) and lw in ld.by_name
        )
        ctx = context(rule, ld) if hit else ""
        for tmpl, d in picks(rule, seed, per_rule_max):
            c = D.Cand(
                TASK,
                hit[0] if hit else "",
                SOURCE,
                art,
                rid_suffix=f":{rid}:{tmpl}:{d.isoformat()}",
            )
            c.group_id = f"calc:{rid}"
            c.chans = ("sft", "rl")
            c.review_unit = rid
            c.also_units = also
            if hit is None or any(ld.text(lw, a) is None for lw, a in R.rule_articles(rule)):
                c.reason = "article_unlocated"
                yield c
                continue
            res = DC.calc(rule, d)
            q = prompt(rule, tmpl, d)
            c.question, c.answer = q, res.end.isoformat()
            c.sft_user = f"{q}\n\n{ctx}"
            c.sft_assistant = solution(rule, res)
            c.context_mode, c.context_chars = "unit", len(ctx)
            c.rl_user = q + RL_TAIL
            c.rl_context_mode = "none"
            c.rl_expected = res.end.isoformat()
            c.calc = {"rule_id": rid, "template": tmpl, "extended": res.extended}
            yield c


def stem(question: str) -> str:
    """같은 질문 줄기 — 날짜 글을 지운 프롬프트(measure 「같은 질문 줄기 최대 반복 수」)."""
    import re  # noqa: PLC0415

    return re.sub(r"\d{4}년 \d{1,2}월 \d{1,2}일(\([월화수목금토일]\))?", "<날짜>", question)


def measure(found: Sequence[D.Cand], kept_sft: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """trainset.rule_calc — 규칙 → {candidates, templates{틀: 후보 수}, extended(말일 연장이 일어난 후보 수), max_stem_repeat, sft(산출 수)} +
    판 {rule, datecalc, holidays, templates}. 후보 기준(관문 앞 — 검수 전에도 「통과하면 나올 수」를 보임)."""
    by: dict[str, dict[str, Any]] = {}
    # 레코드 id = deadline_calc:<문서 id>:<조>:<rule_id>:<틀>:<기산일> — 문서 id 에 「:」 가 있어 뒤에서 가름
    out_n = Counter(str(r["id"]).rsplit(":", 3)[1] for r in kept_sft if r["task_name"] == TASK)
    for c in found:
        if c.calc is None:
            continue
        rid = c.calc["rule_id"]
        x = by.setdefault(
            rid, {"candidates": 0, "templates": Counter(), "extended": 0, "stems": Counter()}
        )
        x["candidates"] += 1
        x["templates"][c.calc["template"]] += 1
        x["extended"] += int(bool(c.calc["extended"]))
        x["stems"][stem(c.question)] += 1
    rules = {
        rid: {
            "candidates": x["candidates"],
            "templates": dict(sorted(x["templates"].items())),
            "extended": x["extended"],
            "max_stem_repeat": max(x["stems"].values()) if x["stems"] else 0,
            "sft": int(out_n.get(rid, 0)),
        }
        for rid, x in sorted(by.items())
    }
    return {
        "versions": {
            "rule": R.RULE_VERSION,
            "datecalc": DC.DATECALC_VERSION,
            "holidays": HD.HOLIDAYS_VERSION,
            "templates": R.TEMPLATE_VERSION,
        },
        "rules": rules,
    }


# ───────────────────────────── 검수 시트(rule_table 틀) ─────────────────────────────


def examples(rule: Mapping[str, Any], seed: int) -> list[tuple[_dt.date, DC.Result]]:
    """시트 풀이 예시 3 — sha256(`sheet-calc:<seed>:<rule_id>:<날짜>`) 순. 연장 규칙은 연장이 일어난 첫 예, 불연장 규칙은 말일이 휴일인 첫 예를 먼저 넣고 나머지는 차례로."""
    days = sorted(
        windows(),
        key=lambda d: hashlib.sha256(
            f"sheet-calc:{seed}:{rule['rule_id']}:{d.isoformat()}".encode()
        ).hexdigest(),
    )
    res = [(d, DC.calc(rule, d)) for d in days[:200]]
    special = next(
        (x for x in res if (x[1].extended if rule["end_rule"] == "extend" else x[1].closed_kept)),
        None,
    )
    out = [special] if special is not None else []
    for x in res:
        if len(out) >= SHEET_EXAMPLES:
            break
        if x not in out:
            out.append(x)
    return out


def evidence(rule: Mapping[str, Any], ld: LawDocs) -> list[dict[str, Any]]:
    """규칙 행의 근거 — 조마다 {law, article, artifact(법령 정제 산출물 content_id), doc_id, sha256, paragraphs[], excerpts{항: 그 항 글}, text(조 글 전문)}.
    판정자가 법령 정제 문서 원문(artifact 의 documents 에서 doc_id 문서의 그 조)과 대조할 재료."""
    out = []
    for law, art in R.rule_articles(rule):
        t = ld.text(law, art) or ""
        paras = sorted(
            {
                para
                for _r, lw, a, para in rule["cites"]
                if (lw, a) == (law, art) and para is not None
            }
        )
        out.append(
            {
                "law": law,
                "article": art,
                "artifact": ld.artifact,
                "doc_id": ld.by_name.get(law, ("", ""))[0],
                "sha256": R.text_sha(t),
                "paragraphs": paras,
                "excerpts": {str(x): R.paragraph(t, x) for x in paras},
                "text": t,
            }
        )
    return out


def rule_claim(rule: Mapping[str, Any]) -> str:
    law, art, para = R.period_cite(rule)
    end = (
        "그다음 날로 늦춤(이어진 휴일은 모두 넘김)"
        if rule["end_rule"] == "extend"
        else "늦추지 않음"
    )
    first = "산입하지 않음" if rule["first_day"] == "excluded" else "1일로 산정(산입)"
    via = labels(rule, "via") or "없음"
    cal = labels(rule, "calendar") or "해당 없음(일 단위)"
    return "\n".join(
        [
            f"[규칙 {rule['rule_id']}] {cite_label(law, art, para)} — {rule['period_name']} {rule['value']}{UNIT_KO[rule['unit']]}",
            f"- 기산점: {rule['start_kind']}({labels(rule, 'start')})",
            f"- 계산 규정 사슬(준용): {via}",
            f"- 초일: {first}({labels(rule, 'first')})",
            f"- 월·연 기간의 역 계산: {cal}",
            f"- 말일이 토요일·공휴일이면: {end}({labels(rule, 'end')})",
            f"- 상황 문장에 쓰는 사건: {josa(str(rule['role']), ('이', '가'))} {rule['event']} → 물음: {rule['ask']}",
        ]
    )


def holiday_claim(y: int) -> str:
    rows = HD.year_rows(y)
    head = f"{y}년 관공서 공휴일(일요일은 따로 셈 — 이 목록에 없는 월~금요일은 공휴일이 아님) · 표 {HD.HOLIDAYS_VERSION}"
    return (
        head
        + "\n"
        + "\n".join(f"- {r['date']}({r['weekday']}) {r['name']} — {r['source']}" for r in rows)
    )


def holiday_digest(y: int) -> str:
    return R.text_sha(json.dumps(HD.year_rows(y), ensure_ascii=False, sort_keys=True))


def sheet_items(ld: LawDocs, seed: int, skip: set[str]) -> list[dict[str, Any]]:
    """시트 행 재료(번호 붙이기 전) — 공휴일 표 해마다 · 규칙 행 · 풀이 예시. skip = 보존·차단 단위에 기대어 시트에 넣지 않는 규칙."""
    items: list[dict[str, Any]] = []
    for y in range(HD.YEAR_MIN, HD.YEAR_MAX + 1):
        items.append(
            {
                "kind": "holidays",
                "rule_id": f"holidays-{y}",
                "claim": holiday_claim(y),
                "evidence": [],
                "expected": holiday_digest(y),
                "template": None,
            }
        )
    for rule in R.RULES:
        if rule["rule_id"] in skip:
            continue
        ev = evidence(rule, ld)
        items.append(
            {
                "kind": "rule",
                "rule_id": rule["rule_id"],
                "claim": rule_claim(rule),
                "evidence": ev,
                "expected": R.rule_digest(rule),
                "template": None,
            }
        )
        for d, res in examples(rule, seed):
            used = [{"date": dd.isoformat(), "why": w} for dd, w in res.skipped] + (
                [{"date": res.raw_end.isoformat(), "why": res.closed_kept}]
                if res.closed_kept
                else []
            )
            items.append(
                {
                    "kind": "example",
                    "rule_id": rule["rule_id"],
                    "claim": prompt(rule, SHEET_TEMPLATE, d)
                    + "\n\n풀이(판정 대상):\n"
                    + solution(rule, res),
                    "evidence": [{"closed_days": used}],
                    "expected": res.end.isoformat(),
                    "template": SHEET_TEMPLATE,
                    "start": d.isoformat(),
                }
            )
    return items


def expected_of(kind: str, rule_id: str, start: str | None) -> str | None:
    """지금 판(규칙표·계산기·공휴일 표)으로 다시 계산한 시트 행 열쇠 — 관문이 입력 시트와 대조(판을 올리지 않고 표를 바꾼 것을 잡음)."""
    if kind == "holidays":
        y = int(rule_id.split("-", 1)[1])
        return holiday_digest(y) if y in HD.TABLE else None
    rule = next((r for r in R.RULES if r["rule_id"] == rule_id), None)
    if rule is None:
        return None
    if kind == "rule":
        return R.rule_digest(rule)
    if kind == "example" and start:
        return DC.calc(rule, _dt.date.fromisoformat(start)).end.isoformat()
    return None
