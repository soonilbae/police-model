# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(E·F·R·X) · 한글 문장부호
"""기출꼴 문항 검수 — 시트 틀 `exam_item` 의 행·열쇠·빈 양식과 판정 파일 관문(docs/tools/trainset.md §22.9 ②, 사람 결정 D2-0694).

시트(`sheet --frame exam_item`): 관문 앞 문항(exam.build 의 pre_gate)에서 **변형 꼴마다** 그 꼴의 거짓 보기를 쓰는 문항을
sha256("exsheet:<seed>:<꼴>:<문항 id>") 순으로 `review_sample_n` 개(모자라면 전부) — 행 id = "<꼴>:<문항 id>"(한 문항이 두 꼴 표본에 들 수 있음 — 행이 다름).
rows(판정자에게 먼저 보이는 칸) = 발문·보기 넷만(정답·참거짓·응답 없음 — 독립 풀이). key = 정답·참거짓·응답·원문 구간·변형 기록·규칙 판.
빈 양식 = form/judgments.jsonl(에이전트 판정 줄 꼴의 빈 줄 — 판정자마다 행마다 한 줄) · form/judgments.tsv(사람 칸 — 선택, 막지 않음. 꼴마다 앞 20 행 human_first = 1).

판정 파일(config `trainset.exam_gate.filled_*` → 파라미터 review_filled_*): 줄마다 닫힌 키
`{"row_id", "solved", "verdict", "defects", "basis", "judge", "model", "judged_at", "prompt_sha256"}` —
solved ∈ A·B·C·D·모름(정답을 보기 전 독립 풀이), verdict ∈ 통과·결함, defects = 「가~사」 가운데 쉼표로 이은 글(결함이면 비지 않음 — §22.9 ② · §22.32.1 ①).
★ EX2(§22.32.1 · 사람 결정 D2-0723 · D2-0737): 선택 키 defect_class(코드로 유도한 종류와 같아야 함) · 근거(basis)는 결함 행만 필수(조율자 처분) ·
결함 종류 둘 — 정답 결함(가·나·다·라·사)·쉬움 결함(마·바), 행마다 판정자 가운데 하나라도 그 종류 코드를 적으면(합집합). 독립 풀이 불일치는 결함이 아님(measure 만).
꼴 채택 = 그 꼴 행 수 ≥ review_sample_n ∧ Wilson95(정답) ≤ answer ∧ Wilson95(쉬움) ≤ easy — 정답 결함은 시트 전체 행으로(answer_unit = sheet), 쉬움 결함은 꼴마다(easy_unit = shape).
보류 꼴(이번 판 대상 밖 — D2-0737 ②)은 채택도 탈락도 아님(그 꼴 거짓을 쓰는 문항은 review_pending).
판정자는 둘 이상(EX_REVIEWERS_V1) · 판정 모델이 서로 다름(「서로 다른 모델」).
★ EX5(§22.32.11 ⑤ — 장부 D2-0791 · 사람 질문 ⑥ 대비): 판정자 결합 방식 combine ∈ COMBINES — union(기본 · 지금 규칙 — 하나라도) ·
majority(판정자 절반 넘게 — 「셋 중 둘」, 판정자 ≥ 3 · 모자라면 review_mismatch) · all(판정자 모두 — 「둘 다」). 기본 union 이면 info·셈 바이트가 옛것과 같음
(결합 방식 칸은 union 이 아닐 때만 적음).
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import _frame as F
from . import exam as E
from . import examrules as X

FRAME = "exam_item"
EX_REVIEWERS_V1 = 2
HUMAN_FIRST = 20
ROW_KEYS = (
    "row_id",
    "question",
    "options",
)  # 변형 꼴·정답은 key 에만(판정자가 독립 풀이 전에 거짓 자리 단서를 보지 않게)
KEY_KEYS = (
    "row_id",
    "item_id",
    "kind",
    "source",
    "stem_kind",
    "key",
    "truths",
    "response",
    "origins",
    "edits",
    "rules",
)
AGENT_KEYS = (
    "row_id",
    "solved",
    "verdict",
    "defects",
    "basis",
    "judge",
    "model",
    "judged_at",
    "prompt_sha256",
)
#: ★ EX2(§22.32.1 ②): 선택 키 — 있으면 코드로 유도한 종류와 같아야 함
AGENT_OPTIONAL = ("defect_class",)
SOLVED = ("A", "B", "C", "D", "모름")
VERDICTS = ("통과", "결함")
#: ★ EX2(§22.32.1 ①): 규칙판도 일곱 코드(EX_DEFECT_CLASS_V1 — 가~라·사 = 정답 결함, 마·바 = 쉬움 결함)
DEFECTS = tuple(X.EX_DEFECT_CLASS_V1)
#: 관문 기준 열쇠(§22.32.1 ⑥ — 옛 스칼라 x 는 둘 다 x) · 셈 단위(사람 결정 D2-0737 ① — sheet = 시트 전체 행, shape = 꼴마다)
LIMIT_KEYS = ("answer", "easy")
UNITS = ("sheet", "shape")
#: ★ EX5 판정자 결합 방식(§22.32.11 ⑤) — 기본 union(합집합 · §22.32.1 ③) · majority 에 필요한 판정자 수
COMBINES = ("union", "majority", "all")
COMBINE_DEFAULT = "union"
MAJORITY_REVIEWERS = 3
HUMAN_COLUMNS = ("row_id", "human_first", "solved", "verdict", "defects", "reviewer")
ITEM = "inputs.review_matches"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def sample(
    pre_gate: Sequence[E.Item], kinds: Sequence[str], n: int, seed: int
) -> list[tuple[str, E.Item]]:
    """변형 꼴마다 표본(꼴 차례 = EX_EDITS_V1) — (꼴, 문항)."""
    out: list[tuple[str, E.Item]] = []
    for k in kinds:
        xs = [it for it in pre_gate if k in it.kinds]
        xs.sort(key=lambda it: X.sha(f"exsheet:{seed}:{k}:{it.id}"))
        out += [(k, it) for it in xs[:n]]
    return out


def rows_of(
    picks: Sequence[tuple[str, E.Item]], seed: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows, keys = [], []
    for k, it in picks:
        rid = "row:" + X.sha(f"exrow:{seed}:{k}:{it.id}")[:20]
        rows.append(
            {
                "row_id": rid,
                "question": E.stem_text(it, seed),
                "options": [o.text for o in it.options],
            }
        )
        keys.append(
            {
                "row_id": rid,
                "item_id": it.id,
                "kind": k,
                "source": it.source,
                "stem_kind": it.stem_kind,
                "key": X.LETTERS[it.key],
                "truths": [o.truth for o in it.options],
                "response": E.render_assistant(it),
                "origins": [
                    {
                        "doc_id": o.sent.origin.doc_id,
                        "unit_key": o.sent.origin.unit_key,
                        "start": o.sent.origin.start,
                        "end": o.sent.origin.end,
                        "text": o.sent.text,
                    }
                    for o in it.options
                ],
                "edits": [o.edit.as_json() if o.edit is not None else None for o in it.options],
                "rules": dict(X.RULES),
            }
        )
    return rows, keys


def agent_template(row_ids: Sequence[str]) -> str:
    """빈 판정 줄(판정자 한 사람 몫) — 값은 빈 글. 판정자마다 이 줄들을 채워 한 파일에 모음."""
    return "".join(
        json.dumps(dict.fromkeys(AGENT_KEYS, "") | {"row_id": r}, ensure_ascii=False) + "\n"
        for r in row_ids
    )


def human_template(rows: Sequence[Mapping[str, Any]], keys: Sequence[Mapping[str, Any]]) -> str:
    """사람 양식 — 꼴(key 에만 있음)마다 앞 HUMAN_FIRST 행을 사람용 앞머리로."""
    kind_of = {str(k["row_id"]): str(k["kind"]) for k in keys}
    seen: Counter[str] = Counter()
    lines = ["\t".join(HUMAN_COLUMNS)]
    for r in rows:
        kd = kind_of.get(str(r["row_id"]), "")
        seen[kd] += 1
        r = {**r, "kind": kd}
        lines.append(f"{r['row_id']}\t{int(seen[r['kind']] <= HUMAN_FIRST)}\t\t\t\t")
    return "\n".join(lines) + "\n"


def codes_of(defects: str) -> list[str]:
    return [x.strip() for x in defects.split(",") if x.strip()]


def parse(text: str, defects: Sequence[str] = DEFECTS) -> tuple[list[dict[str, str]], list[str]]:
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    for i, ln in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError as e:
            probs.append(f"{i}행: JSON 이 아님 — {e}")
            continue
        if not isinstance(o, dict) or not (
            set(AGENT_KEYS) <= set(o) <= set(AGENT_KEYS) | set(AGENT_OPTIONAL)
        ):
            probs.append(f"{i}행: 키가 {list(AGENT_KEYS)}(+ 선택 {list(AGENT_OPTIONAL)}) 와 다름")
            continue
        if not all(isinstance(o[k], str) for k in o):
            probs.append(f"{i}행: 값이 모두 글이어야 함")
            continue
        if o["solved"] not in SOLVED:
            probs.append(f"{i}행: solved {o['solved']!r} — {list(SOLVED)} 가운데 하나")
        if o["verdict"] not in VERDICTS:
            probs.append(f"{i}행: verdict {o['verdict']!r} — {list(VERDICTS)} 가운데 하나")
        ds = codes_of(o["defects"])
        if any(x not in defects for x in ds) or (o["verdict"] == "결함" and not ds):
            probs.append(
                f"{i}행: defects {o['defects']!r} — 결함이면 {list(defects)} 가운데 쉼표로 이은 글"
            )
        elif "defect_class" in o:
            # ★ EX2(§22.32.1 ②): 종류의 정본은 코드 — defect_class 는 코드로 유도한 종류와 같아야 함
            want = X.defect_class_of(ds)
            if o["defect_class"] not in X.DEFECT_CLASS_VALUES or o["defect_class"] != want:
                probs.append(
                    f"{i}행: defect_class {o['defect_class']!r} ≠ 코드 {o['defects']!r} 로 유도한 {want!r} — 코드를 고치거나 defect_class 를 지웁니다"
                )
        # ★ EX2(조율자 처분 — EJ1 계약 질문 4): 근거(basis)는 결함 행만 필수 · 통과 행은 빈칸 허용
        need = ("judge", "model") if o["verdict"] == "통과" else ("basis", "judge", "model")
        for k in need:
            if not o[k].strip():
                probs.append(f"{i}행: {k} 가 비었음")
        try:
            if _dt.datetime.fromisoformat(o["judged_at"]).tzinfo is None:
                probs.append(f"{i}행: judged_at 에 시간대가 없음")
        except ValueError:
            probs.append(f"{i}행: judged_at {o['judged_at']!r} 이 ISO 8601 시각이 아님")
        if not _HEX64.match(o["prompt_sha256"]):
            probs.append(f"{i}행: prompt_sha256 이 64자 소문자 16진이 아님")
        rows.append(o)
    if not rows and not probs:
        probs.append("판정 줄이 없음")
    return rows, probs


def read_sheet(d: Path) -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    return (
        F.read_json(d / "sheet.json"),
        list(F.iter_shards(d / "rows")),
        list(F.iter_shards(d / "key")),
    )


def gate(
    path: str | None,
    want_sha: str | None,
    sheet: F.Input | None,
    source: str | None,
    kinds: Sequence[str],
    sample_n: int,
    max_upper: float | Mapping[str, float] | Any,
    *,
    cwd: Path | None = None,
    frame: str = FRAME,
    rules: Mapping[str, str] | None = None,
    defects: Sequence[str] = DEFECTS,
    key_check: Any = None,
    config_keys: str = "trainset.exam_gate.filled_path·filled_sha256",
    sheet_role: str = "exam_review",
    answer_unit: str = "sheet",
    easy_unit: str = "shape",
    deferred: Sequence[str] = (),
    combine: str = COMBINE_DEFAULT,
) -> tuple[E.Review, list[F.Finding], dict[str, Any]]:
    """판정 파일 → (관문 상태, 시작 전 거부, 시트 행 열쇠 {row_id: key 줄}). 파일이 없으면 pending(거부 아님).
    ★ EG1: 생성 몫 시트(exam_gen_item)는 frame·rules·defects(가~사)·key_check(묶음 판 대조)를 바꿔 같은 함수로.
    ★ EX2(§22.32.1 · D2-0737): max_upper = 스칼라 | {answer, easy} · 정답 결함 셈 단위 answer_unit · 쉬움 결함 easy_unit · 보류 꼴 deferred.
    ★ EX5(§22.32.11 ⑤): 판정자 결합 방식 combine(COMBINES — 기본 union)."""
    if combine not in COMBINES:
        raise ValueError(f"결합 방식 {combine!r} — {list(COMBINES)} 가운데 하나")
    rules = dict(X.RULES) if rules is None else dict(rules)
    lim = limits_of(max_upper)
    info: dict[str, Any] = {
        "sheet": sheet.content_id.split(":")[-1][:12] if sheet is not None else None,
        "rules": dict(rules),
        "sample_n": sample_n,
        "max_upper": dict(lim),
        "answer_unit": answer_unit,
        "easy_unit": easy_unit,
        "deferred": sorted(k for k in kinds if k in deferred),
        "reviewers_required": EX_REVIEWERS_V1,
        "class_table": X.CLASS_TABLE,
        "by_kind": None,
    }
    if combine != COMBINE_DEFAULT:
        info["combine"] = combine
        if combine == "majority":
            info["reviewers_required"] = MAJORITY_REVIEWERS

    def bad(msg: str) -> tuple[E.Review, list[F.Finding], dict[str, Any]]:
        return E.Review("pending", info=info), [F.Finding(ITEM, "review_mismatch", msg)], {}

    if path is None and want_sha is None:
        info["why"] = f"판정 파일이 아직 없음(config {config_keys} 이 null)"
        return E.Review("pending", info=info), [], {}
    if path is None or want_sha is None:
        return bad(
            "판정 파일 경로(review_filled_path)와 sha256(review_filled_sha256)은 함께 적어야 합니다"
        )
    if sheet is None:
        return bad(
            f"판정 파일({path})을 적었는데 입력 검수 시트({sheet_role})가 없습니다 — 판정한 시트를 레시피 run 의 consumes.{sheet_role} 에 둡니다"
        )
    fp = Path(path)
    fp = fp if fp.is_absolute() else (cwd or Path.cwd()) / fp
    try:
        raw = fp.read_bytes()
    except OSError as e:
        return bad(f"판정 파일({path})을 읽지 못합니다 — {e}")
    got = hashlib.sha256(raw).hexdigest()
    if got != want_sha.split(":", 1)[-1]:
        return bad(
            f"판정 파일({path})의 sha256 {got[:12]} ≠ config {want_sha.split(':', 1)[-1][:12]} — 파일이 맞다면 config 의 sha 를 고칩니다"
        )
    try:
        head, srows, keys = read_sheet(sheet.dir)
    except (OSError, ValueError) as e:
        return bad(f"입력 시트({info['sheet']})를 읽지 못합니다 — {e}")
    if not isinstance(head, Mapping) or head.get("frame") != frame:
        return bad(f"입력 시트({info['sheet']})의 틀이 {frame} 가 아닙니다")
    vers = sorted({json.dumps(k.get("rules"), sort_keys=True) for k in keys})
    if vers != [json.dumps(rules, sort_keys=True)]:
        return bad(
            f"입력 시트({info['sheet']})를 지은 규칙 판 {vers} ≠ 이 도구의 {rules} — 지금 판으로 시트를 다시 뽑아 판정을 다시 받습니다"
        )
    if key_check is not None:
        why = key_check(keys)
        if why:
            return bad(f"입력 시트({info['sheet']}): {why}")
    srcs = {str(k.get("source")) for k in keys}
    if keys and srcs != {str(source)}:
        return bad(f"입력 시트({info['sheet']})의 원천 {sorted(srcs)} ≠ 이 run 의 원천 {source}")
    want = [str(r["row_id"]) for r in srows]
    if not want:
        return bad(f"입력 시트({info['sheet']})에 행이 없습니다")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return bad(f"판정 파일이 UTF-8 이 아닙니다 — {e}")
    rows, probs = parse(text, defects)
    if probs:
        return bad(f"판정 파일 꼴: {'; '.join(probs[:3])}")
    by_judge: dict[str, list[str]] = defaultdict(list)
    models: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        by_judge[r["judge"]].append(r["row_id"])
        models[r["judge"]].add(r["model"])
    for name, ids in sorted(by_judge.items()):
        dup = sorted(k for k, n in Counter(ids).items() if n > 1)
        if dup or set(ids) != set(want):
            miss, extra = sorted(set(want) - set(ids)), sorted(set(ids) - set(want))
            return bad(
                f"판정자 {name} 의 행 집합이 시트와 다릅니다(빠진 행 {len(miss)} · 시트에 없는 행 {len(extra)} · 겹친 행 {len(dup)}) — {(miss + extra + dup)[:3]}"
            )
    if len(by_judge) < EX_REVIEWERS_V1:
        return bad(f"판정자 {len(by_judge)}명 < {EX_REVIEWERS_V1}명(두 에이전트 — §22.9 ②)")
    if combine == "majority" and len(by_judge) < MAJORITY_REVIEWERS:
        return bad(
            f"결합 방식 majority(셋 중 둘)는 판정자 ≥ {MAJORITY_REVIEWERS}명이 필요한데 판정 파일의 판정자는 {len(by_judge)}명"
            f"({', '.join(sorted(by_judge))}) — 셋째 판정자(앞 판정자들과 다른 모델)가 시트 전 행을 판정해 같은 파일에 더하거나 결합 방식을 union 으로 둡니다(§22.32.11 ⑤)"
        )
    ms = [frozenset(v) for v in models.values()]
    if len(set(ms)) < len(ms):
        return bad("판정자들의 판정 모델이 서로 다르지 않습니다(「서로 다른 모델」 — §22.9 ②)")
    keyof = {str(k["row_id"]): k for k in keys}
    adopted, failed, more = tally(
        rows,
        keyof,
        kinds,
        sample_n,
        lim,
        answer_unit=answer_unit,
        easy_unit=easy_unit,
        deferred=deferred,
        combine=combine,
    )
    info.update(more)
    info["judges"] = {
        j: {"lines": len(v), "model": sorted(models[j])} for j, v in sorted(by_judge.items())
    }
    return E.Review("decided", frozenset(adopted), frozenset(failed), info), [], keyof


def limits_of(max_upper: float | Mapping[str, float] | Any) -> dict[str, float]:
    """관문 기준 → {answer, easy}(§22.32.1 ⑥) — 스칼라 x 는 둘 다 x(언제나 같거나 엄함). 짝은 pydantic 모델(ExamUpper)이든 사전이든."""
    if isinstance(max_upper, int | float):
        return {k: float(max_upper) for k in LIMIT_KEYS}
    get = max_upper.get if isinstance(max_upper, Mapping) else lambda k: getattr(max_upper, k)
    return {k: float(get(k)) for k in LIMIT_KEYS}


def combined(marks: int, judges: int, combine: str = COMBINE_DEFAULT) -> bool:
    """★ EX5(§22.32.11 ⑤) — 한 행에서 그 종류 코드를 적은 판정자 수 marks / 그 행 판정자 수 judges → 결함인가.
    union = 하나라도(§22.32.1 ③) · majority = 절반 넘게(셋이면 둘 — 「셋 중 둘」) · all = 모두(「둘 다」)."""
    if combine == "union":
        return marks >= 1
    if combine == "majority":
        return 2 * marks > judges
    if combine == "all":
        return judges >= 1 and marks == judges
    raise ValueError(f"결합 방식 {combine!r} — {list(COMBINES)} 가운데 하나")


def row_classes(
    rows: Sequence[Mapping[str, str]], combine: str = COMBINE_DEFAULT
) -> tuple[dict[str, bool], dict[str, bool]]:
    """판정 줄 → (행 → 정답 결함, 행 → 쉬움 결함) — 기본 union: 판정자 가운데 하나라도 그 종류 코드를 적으면(합집합 — 엄한 쪽, §22.32.1 ③).
    ★ EX5: combine(majority · all)이면 그 종류 코드를 적은 판정자 수를 그 행 판정자 수와 견줌(combined).
    독립 풀이 불일치만으로는 결함이 아님(④ — measure solve_mismatch 로만)."""
    judges: dict[str, set[str]] = defaultdict(set)
    a_by: dict[str, set[str]] = defaultdict(set)
    e_by: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        rid = r["row_id"]
        cls = {X.EX_DEFECT_CLASS_V1.get(c) for c in codes_of(r["defects"])}
        judges[rid].add(r["judge"])
        if X.CLASS_ANSWER in cls:
            a_by[rid].add(r["judge"])
        if X.CLASS_EASY in cls:
            e_by[rid].add(r["judge"])
    ans = {rid: combined(len(a_by[rid]), len(js), combine) for rid, js in judges.items()}
    easy = {rid: combined(len(e_by[rid]), len(js), combine) for rid, js in judges.items()}
    return ans, easy


def solve_mismatch(
    rows: Sequence[Mapping[str, str]], keyof: Mapping[str, Mapping[str, Any]]
) -> dict[str, int]:
    """판정자마다 독립 풀이 ≠ 정답 행 수(「모름」 포함) + same_wrong(두 판정자 이상이 같은 오답 글자를 고른 행 — 결함으로 세지 않음, §22.32.1 ④)."""
    out: Counter[str] = Counter()
    wrong: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        key = str(keyof[r["row_id"]]["key"])
        if r["solved"] != key:
            out[r["judge"]] += 1
            if r["solved"] in X.LETTERS:
                wrong[r["row_id"]].append(r["solved"])
    judges = sorted({r["judge"] for r in rows})
    res = {j: int(out.get(j, 0)) for j in judges}
    res["same_wrong"] = sum(
        1 for v in wrong.values() if len(v) >= 2 and max(Counter(v).values()) >= 2
    )
    return res


#: ★ EX5 결합 방식의 사람용 이름(회복 글 — union 은 옛 글 그대로라 적지 않음)
COMBINE_LABEL = {"majority": "판정자 절반 넘게(셋 중 둘)", "all": "판정자 모두"}


def failed_message(
    kind: str,
    e: Mapping[str, Any],
    lim: Mapping[str, float],
    sample_n: int,
    combine: str = COMBINE_DEFAULT,
) -> str:
    """review_failed 회복 글(§22.32.1 ⑧). ★ EX5: union 이 아니면 결함을 센 방식을 앞에 적음."""
    na = e["answer_rows"]
    how = f"결함 = {COMBINE_LABEL[combine]}가 적은 것 · " if combine in COMBINE_LABEL else ""
    return (
        f"변형 꼴 {kind} 이 검수 기준을 넘지 못해 그 꼴의 거짓 보기를 쓰는 문항을 뺐습니다 — {how}"
        f"정답 결함 {e['answer_count']}/{na}(95% 상한 {e['upper_answer']:.4f}, 기준 ≤ {lim['answer']}) · "
        f"쉬움 결함 {e['easy_count']}/{e['easy_rows']}(상한 {e['upper_easy']:.4f}, 기준 ≤ {lim['easy']}) · "
        f"표본 {e['rows']}/{sample_n}(사람 결정 D2-0694 · D2-0723). 쉬움 결함이면 규칙 판을 고쳐(§22.32.2) 새 시트로 다시 판정합니다"
    )


def tally(
    rows: Sequence[Mapping[str, str]],
    keyof: Mapping[str, Mapping[str, Any]],
    kinds: Sequence[str],
    sample_n: int,
    lim: Mapping[str, float],
    *,
    answer_unit: str = "sheet",
    easy_unit: str = "shape",
    deferred: Sequence[str] = (),
    combine: str = COMBINE_DEFAULT,
) -> tuple[set[str], set[str], dict[str, Any]]:
    """종류별 결함 셈 → (채택 꼴, 탈락 꼴, info 칸). 채택 = 행 수 ≥ sample_n ∧ W(정답) ≤ answer ∧ W(쉬움) ≤ easy(§22.32.1 ⑤).
    셈 단위(사람 결정 D2-0737 ①): sheet = 시트 전체 행(꼴을 합침 — 한 문항이 두 꼴 행이면 두 행) · shape = 그 꼴 행.
    보류 꼴(D2-0737 ② — 이번 판 대상 밖)은 채택도 탈락도 아님(그 꼴 거짓을 쓰는 문항 = review_pending) — 셈은 그대로 적음.
    ★ EX5: 판정자 결합 방식 combine(row_classes) — union 이 아니면 info 에 combine 칸을 더함(union 은 옛 바이트 그대로)."""
    ans, easy = row_classes(rows, combine)
    every = list(keyof)
    sheet = {
        "rows": len(every),
        "answer": sum(ans.get(r, False) for r in every),
        "easy": sum(easy.get(r, False) for r in every),
    }
    sheet["upper_answer"] = round(X.wilson_upper(sheet["answer"], sheet["rows"]), 6)
    sheet["upper_easy"] = round(X.wilson_upper(sheet["easy"], sheet["rows"]), 6)
    by_kind: dict[str, dict[str, Any]] = {}
    adopted, failed = set(), set()
    for kind in kinds:
        rids = [rid for rid, k in keyof.items() if k["kind"] == kind]
        n = len(rids)
        a, e = sum(ans.get(r, False) for r in rids), sum(easy.get(r, False) for r in rids)
        ua = sheet["upper_answer"] if answer_unit == "sheet" else round(X.wilson_upper(a, n), 6)
        ue = sheet["upper_easy"] if easy_unit == "sheet" else round(X.wilson_upper(e, n), 6)
        fo = [
            name
            for name, bad in (
                ("rows", n < sample_n),
                ("answer", ua > lim["answer"]),
                ("easy", ue > lim["easy"]),
            )
            if bad
        ]
        ent: dict[str, Any] = {
            "rows": n,
            "answer": a,
            "easy": e,
            "upper_answer": ua,
            "upper_easy": ue,
            "adopted": not fo and kind not in deferred,
            "failed_on": fo,
            "deferred": kind in deferred,
        }
        if kind in deferred:
            pass
        elif fo:
            failed.add(kind)
            ent["why"] = failed_message(
                kind,
                {
                    **ent,
                    "answer_count": sheet["answer"] if answer_unit == "sheet" else a,
                    "answer_rows": sheet["rows"] if answer_unit == "sheet" else n,
                    "easy_count": sheet["easy"] if easy_unit == "sheet" else e,
                    "easy_rows": sheet["rows"] if easy_unit == "sheet" else n,
                },
                lim,
                sample_n,
                combine,
            )
        else:
            adopted.add(kind)
        by_kind[kind] = ent
    info = {
        "max_upper": dict(lim),
        "answer_unit": answer_unit,
        "easy_unit": easy_unit,
        "deferred": sorted(k for k in kinds if k in deferred),
        "class_table": X.CLASS_TABLE,
        "sheet_total": sheet,
        "by_kind": by_kind,
        "solve_mismatch": solve_mismatch(rows, keyof),
    }
    if combine != COMBINE_DEFAULT:
        info["combine"] = combine
    return adopted, failed, info


# ───────────────────────────── 시트 산출 검사 ─────────────────────────────


def sheet_fields(d: Path, key_keys: Sequence[str] = KEY_KEYS) -> list[str]:
    """sheet.fields(exam_item 틀 · ★ EG1 exam_gen_item 틀은 key_keys 만 다름) — sheet.json 키·counts 합 = 행 수 · rows 와 key 의 row_id 같은 순서 · rows 칸에 정답·참거짓이 없음 · 빈 양식 둘."""
    out: list[str] = []
    try:
        head, rows, keys = read_sheet(d)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [f"시트 파일을 읽지 못함 — {e}"]
    if not isinstance(head, Mapping) or sorted(head) != sorted(
        ("stage", "seed", "frame", "model", "counts")
    ):
        return ["sheet.json 키가 다름"]
    counts = head.get("counts") or {}
    if sum(int(v) for v in counts.values()) != len(rows):
        out.append(f"counts 합 ≠ 행 수 {len(rows)}")
    if any(not isinstance(r, Mapping) or sorted(r) != sorted(ROW_KEYS) for r in rows):
        out.append(
            f"rows 의 키가 {list(ROW_KEYS)} 와 다른 줄(정답·참거짓이 시트 화면에 새면 안 됨)"
        )
    if any(not isinstance(k, Mapping) or sorted(k) != sorted(key_keys) for k in keys):
        out.append(f"key 의 키가 {list(key_keys)} 와 다른 줄")
    rid = [str(r.get("row_id")) for r in rows]
    if len(set(rid)) != len(rid):
        out.append("rows 의 row_id 가 겹침")
    if [str(k.get("row_id")) for k in keys] != rid:
        out.append("rows 와 key 의 row_id 가 같은 순서·같은 집합이 아님")
    try:
        ftext = (d / "form" / "judgments.jsonl").read_text(encoding="utf-8")
        htext = (d / "form" / "judgments.tsv").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [*out, f"양식을 읽지 못함 — {e}"]
    if ftext != agent_template(rid):
        out.append("form/judgments.jsonl 이 rows 차례의 빈 판정 줄과 다름")
    if htext != human_template(rows, keys):
        out.append("form/judgments.tsv 가 rows 차례의 빈 사람 양식과 다름")
    extra = sorted(
        p.name for p in (d / "form").iterdir() if p.name not in ("judgments.jsonl", "judgments.tsv")
    )
    if extra:
        out.append(f"form/ 에 선언 밖 파일 {extra[:3]}")
    return out
