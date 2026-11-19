# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(CT·DC·HD·R·HS)
"""기한 계산 `deadline`(규칙 `hs-calc-1`) 짓기 — 순수 함수(docs/tools/eval.md §21.3.2 ⑥, 구현 회차 H2).

규칙 부품은 trainset 의 기계 사본: 규칙표 `rule-calc-1`(`rules_calc.py`)·날짜 계산기 `datecalc-1`(`datecalc.py`)·공휴일 표 `holidays-1`(`holidays.py`) — 바이트 같음,
법령 문서 색인·조 글 대조(`calctasks.py` 사본). 규칙 채택 = trainset 과 같은 판정 파일·같은 관문 함수(`heldsrc_review.calc_gate` 사본).
새로 짓는 것은 평가 전용 틀 `tmpl-calc-eval-1`(아래 상수)과 평가 창의 기산일뿐 — 학습 창(2021-04-01~2023-10-31) 밖, 공휴일 표 끝 안.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import math
import string
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from . import calctasks as CT
from . import datecalc as DC
from . import heldsuite as HS
from . import holidays as HD
from . import rules_calc as R

TASK = "deadline"
EVAL_TEMPLATE_VERSION = "tmpl-calc-eval-1"
#: 평가 전용 틀 — 자리는 학습 틀(tmpl-calc-1)과 같은 뜻의 {역할 일반명(role_topic·role_subj), 사건 종류(case), 기산일(date)}와
#: 규칙 행의 기산점 글(event·event_adn)만. 사람 이름 없음. 자리 밖 고정 글이 학습 틀 다섯 어느 것과도 같지 않음(시작 전 template_problems).
EVAL_TEMPLATES: Mapping[str, str] = {
    "e1": "{case} 기록: {role_subj} {date}에 {event}.",
    "e2": "사실관계 — {date}, {role_topic} {event}.",
    "e3": "{role_subj} {event_adn} 날짜는 {date}이다. 이는 {case}에 관한 것이다.",
    "e4": "[{case}] {date}에 {role_subj} {event}.",
}
#: 기산일에 요일을 붙이는 틀
EVAL_WEEKDAY = frozenset({"e2", "e4"})
#: 물음 문장(계약 「<사건 종류>의 <기간 이름>이 끝나는 날은?」) — 기간 이름은 규칙 행
QUESTION = "{case}의 {period} 끝나는 날은?"
PLACES = frozenset({"date", "role_topic", "role_subj", "case", "event", "event_adn"})
MIN_TEMPLATES = 4
REASON = "base_window"


def _skeleton(t: str) -> tuple[tuple[str, str | None], ...]:
    return tuple((lit, name) for lit, name, _spec, _conv in string.Formatter().parse(t))


def template_problems(
    templates: Mapping[str, str] | None = None, train: Mapping[str, str] | None = None
) -> list[str]:
    """평가 전용 틀 상수 검사(시작 전) — 4 개 이상 · 자리 ⊆ PLACES · 자리 밖 고정 글(자리 순서 포함)이 학습 틀 어느 것과도 같지 않음 · 고정 글 이음이 학습 틀과 같지 않음."""
    ev = dict(EVAL_TEMPLATES if templates is None else templates)
    tr = dict(CT.TEMPLATES if train is None else train)
    out = []
    if len(ev) < MIN_TEMPLATES:
        out.append(f"평가 전용 틀이 {len(ev)}개 — {MIN_TEMPLATES}개 이상이어야 함")
    tsk = {k: _skeleton(t) for k, t in tr.items()}
    tlit = {k: "".join(lit for lit, _n in s) for k, s in tsk.items()}
    for k, t in sorted(ev.items()):
        sk = _skeleton(t)
        names = {n for _l, n in sk if n is not None}
        if not names <= PLACES:
            out.append(
                f"틀 {k} 의 자리 {sorted(names - PLACES)} 는 받지 않음(받는 자리 {sorted(PLACES)})"
            )
        if "date" not in names:
            out.append(f"틀 {k} 에 기산일 자리(date)가 없음")
        lit = "".join(x for x, _n in sk)
        same = [j for j, s in tsk.items() if s == sk or tlit[j] == lit]
        if same:
            out.append(f"틀 {k} 의 고정 글이 학습 틀 {same} 와 같음")
        if t in tr.values():
            out.append(f"틀 {k} 가 학습 틀과 글이 같음")
    return out


def window_problems(lo: _dt.date, hi: _dt.date) -> list[str]:
    """평가 창 — 학습 창(CT.START_MIN~START_MAX) 밖, 공휴일 표 안, from ≤ to."""
    out = []
    if lo > hi:
        out.append(f"base_window.from {lo} > to {hi}")
    if not (hi < CT.START_MIN or lo > CT.START_MAX):
        out.append(f"base_window {lo}~{hi} 이 학습 기산일 창 {CT.START_MIN}~{CT.START_MAX} 와 겹침")
    if not (HD.in_range(lo) and HD.in_range(hi)):
        out.append(
            f"base_window {lo}~{hi} 이 공휴일 표 {HD.HOLIDAYS_VERSION}({HD.FIRST}~{HD.LAST}) 밖"
        )
    return out


def days(lo: _dt.date, hi: _dt.date) -> list[_dt.date]:
    """기산일 후보 — 창 안의 평일(토·일요일·공휴일 표의 날 제외, 학습과 같은 현실성 규칙)."""
    n = (hi - lo).days + 1
    return [d for d in (lo + _dt.timedelta(days=i) for i in range(n)) if HD.closed_why(d) is None]


def order_key(seed: int, rule_id: str, tmpl: str, d: _dt.date) -> str:
    return hashlib.sha256(f"calc-eval:{seed}:{rule_id}:{tmpl}:{d.isoformat()}".encode()).hexdigest()


def prompt(rule: Mapping[str, Any], tmpl: str, d: _dt.date) -> str:
    role = str(rule["role"])
    sit = EVAL_TEMPLATES[tmpl].format(
        date=DC.kdate(d, weekday=tmpl in EVAL_WEEKDAY),
        role_topic=CT.josa(role, ("은", "는")),
        role_subj=CT.josa(role, ("이", "가")),
        case=rule["case"],
        event=rule["event"],
        event_adn=rule["event_adn"],
    )
    q = QUESTION.format(case=rule["case"], period=CT.josa(str(rule["period_name"]), ("이", "가")))
    return f"{sit}\n{q}"


def leaks(text: str, end: _dt.date) -> bool:
    """정답 날짜가 프롬프트에 그대로 — ISO 꼴 또는 「YYYY년 M월 D일」 꼴."""
    return end.isoformat() in text or DC.kdate(end, weekday=False) in text


def build_deadline(
    adopted: Sequence[str],
    r: HS.Rule,
    *,
    seed: int,
    per_rule: int,
    lo: _dt.date,
    hi: _dt.date,
    gate_info: Mapping[str, Any],
) -> HS.Built:
    """adopted = 관문이 채택한 규칙 id(판정 시트에 오른 규칙 가운데). 규칙마다 per_rule 개 — 모자라면 held_short."""
    lt = r.line_tasks()[TASK]
    v = HS.verifier_of(lt["verifier"]["ref"], lt["verifier"]["args"])
    tm = list(EVAL_TEMPLATES)
    quota = math.ceil(per_rule / len(tm))
    base = days(lo, hi)
    excluded: Counter[str] = Counter()
    lines: list[dict[str, Any]] = []
    eligible = 0
    by_tmpl: Counter[str] = Counter()
    extended = 0
    not_adopted = [str(x["rule_id"]) for x in R.RULES if str(x["rule_id"]) not in set(adopted)]
    if not_adopted:
        excluded["rule_not_adopted"] = len(not_adopted)  # 단위 = 규칙
    rules = [x for x in R.RULES if str(x["rule_id"]) in set(adopted)]
    if not rules:
        raise HS.Fail(
            "held_empty",
            "기한 계산: 채택된 규칙이 0 입니다 — trainset 규칙표 판정 파일(config trainset.rule_calc)과 판정 시트를 확인합니다",
            item="held.select",
        )
    for rule in rules:
        rid = str(rule["rule_id"])
        res: dict[_dt.date, DC.Result] = {}
        for d in base:
            try:
                x = DC.calc(rule, d)
            except ValueError:
                excluded["beyond_holiday_table"] += 1  # 단위 = (규칙, 기산일)
                continue
            res[d] = x
        ok = {t: [d for d in res if not leaks(prompt(rule, t, d), res[d].end)] for t in tm}
        leak_n = sum(len(res) - len(v_) for v_ in ok.values())
        if leak_n:
            excluded["answer_in_prompt"] += leak_n
        eligible += sum(len(v_) for v_ in ok.values())
        order = {
            t: sorted(ok[t], key=lambda d, t=t: order_key(seed, rid, t, d))[:quota] for t in tm
        }
        got: list[tuple[str, _dt.date]] = []
        for k in range(quota):
            for t in tm:
                if len(got) < per_rule and k < len(order[t]):
                    got.append((t, order[t][k]))
        if len(got) < per_rule:
            raise HS.Fail(
                "held_short",
                f"기한 계산 규칙 {rid}: 후보가 규모보다 적습니다({len(got)}/{per_rule}) — 평가 창·틀 수·per_rule 을 사람이 정합니다",
                item="held.select",
            )
        for t, d in got:
            x = res[d]
            text = prompt(rule, t, d)
            end = x.end.isoformat()
            by_tmpl[t] += 1
            extended += int(x.extended)
            lines.append(
                HS.line(
                    id_=f"deadline:{rid}:{t}:{d.isoformat()}",
                    task=TASK,
                    group_id=f"calc:{rid}",
                    stratum=rid,
                    reason=REASON,
                    text=text,
                    context=None,
                    expected=[end],
                    verifier=v,
                    answer_in_prompt=False,
                    exposure="in_cpt",
                    answer=end,
                    src={
                        "rule_id": rid,
                        "template": t,
                        "start": d.isoformat(),
                        "extended": bool(x.extended),
                        "period_name": str(rule["period_name"]),
                    },
                )
            )
    lines = HS.sort_lines(lines)
    ids = [str(ln["id"]) for ln in lines]
    return HS.Built(
        lines,
        ids,
        eligible,
        dict(sorted(Counter(str(ln["stratum"]) for ln in lines).items())),
        dict(sorted(excluded.items())),
        {
            "rules": len(rules),
            "rules_adopted": [str(x["rule_id"]) for x in rules],
            "rules_not_adopted": not_adopted,
            "per_rule": per_rule,
            "base_window": {"from": lo.isoformat(), "to": hi.isoformat()},
            "base_days": len(base),
            "by_template": dict(sorted(by_tmpl.items())),
            "extended": extended,
            "versions": {
                "rule": R.RULE_VERSION,
                "datecalc": DC.DATECALC_VERSION,
                "holidays": HD.HOLIDAYS_VERSION,
                "templates": EVAL_TEMPLATE_VERSION,
            },
            "gate": {k: gate_info.get(k) for k in ("status", "sheet", "reviewers", "rows")},
        },
    )


# ═══════════════════════════ 사후 검사 eval.calc_disjoint_from_train ═══════════════════════════


def train_rows(rows: Iterable[Mapping[str, Any]]) -> list[tuple[str, str, str]]:
    """학습 산출 기록 가운데 기한 계산 → (rule_id, 기산일, 질문 글). id = deadline_calc:<문서 id>:<조>:<rule_id>:<틀>:<기산일> — 뒤에서 가름."""
    out = []
    for r in rows:
        if r.get("task_name") != "deadline_calc":
            continue
        _head, rid, _t, d = str(r["id"]).rsplit(":", 3)
        user = next(
            (
                str(m.get("content") or "")
                for m in r.get("messages") or []
                if m.get("role") == "user"
            ),
            "",
        )
        q = user.split("\n\n" + CT.CONTEXT_HEAD, 1)[0]
        if q.endswith(CT.RL_TAIL):
            q = q[: -len(CT.RL_TAIL)]
        out.append((rid, d, q))
        qa = ((r.get("meta") or {}).get("qa") or {}).get("question")
        if isinstance(qa, str) and qa != q:
            out.append((rid, d, qa))
    return out


def disjoint(
    lines: Sequence[Mapping[str, Any]], train: Sequence[tuple[str, str, str]], lo: str, hi: str
) -> dict[str, Any]:
    """{train_pairs, prompt_equal, pair_overlap, train_start_in_window} — 뒤 셋이 모두 0 이어야 통과(train_pairs = 학습 (규칙, 기산일) 짝 수)."""
    texts = {q for _r, _d, q in train}
    pairs = {(r, d) for r, d, _q in train}
    ev_pairs = {(ln["src"]["rule_id"], ln["src"]["start"]) for ln in lines}
    return {
        "train_pairs": len(pairs),
        "prompt_equal": sum(1 for ln in lines if ln["prompt"]["text"] in texts),
        "pair_overlap": len(ev_pairs & pairs),
        "train_start_in_window": sum(1 for _r, d in pairs if lo <= d <= hi),
    }
