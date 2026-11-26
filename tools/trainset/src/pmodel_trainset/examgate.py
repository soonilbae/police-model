# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(E·F·R·X) · 한글 문장부호
"""기출꼴 문항 검수 — 시트 틀 `exam_item` 의 행·열쇠·빈 양식과 판정 파일 관문(docs/tools/trainset.md §22.9 ②, 사람 결정 D2-0694).

시트(`sheet --frame exam_item`): 관문 앞 문항(exam.build 의 pre_gate)에서 **변형 꼴마다** 그 꼴의 거짓 보기를 쓰는 문항을
sha256("exsheet:<seed>:<꼴>:<문항 id>") 순으로 `review_sample_n` 개(모자라면 전부) — 행 id = "<꼴>:<문항 id>"(한 문항이 두 꼴 표본에 들 수 있음 — 행이 다름).
rows(판정자에게 먼저 보이는 칸) = 발문·보기 넷만(정답·참거짓·응답 없음 — 독립 풀이). key = 정답·참거짓·응답·원문 구간·변형 기록·규칙 판.
빈 양식 = form/judgments.jsonl(에이전트 판정 줄 꼴의 빈 줄 — 판정자마다 행마다 한 줄) · form/judgments.tsv(사람 칸 — 선택, 막지 않음. 꼴마다 앞 20 행 human_first = 1).

판정 파일(config `trainset.exam_gate.filled_*` → 파라미터 review_filled_*): 줄마다 닫힌 키
`{"row_id", "solved", "verdict", "defects", "basis", "judge", "model", "judged_at", "prompt_sha256"}` —
solved ∈ A·B·C·D·모름(정답을 보기 전 독립 풀이), verdict ∈ 통과·결함, defects = 「가,나,다,라」 가운데 쉼표로 이은 글(결함이면 비지 않음 — §22.9 ② (가)~(라)).
행 결함 = 판정자 가운데 하나라도 「결함」 또는 독립 풀이 ≠ 정답(엄한 쪽). 꼴 채택 = 그 꼴 행 수 ≥ review_sample_n · 결함률 Wilson 95% 상한 ≤ review_max_upper.
판정자는 둘 이상(EX_REVIEWERS_V1) · 판정 모델이 서로 다름(「서로 다른 모델」).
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
SOLVED = ("A", "B", "C", "D", "모름")
VERDICTS = ("통과", "결함")
DEFECTS = ("가", "나", "다", "라")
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
        if not isinstance(o, dict) or sorted(o) != sorted(AGENT_KEYS):
            probs.append(f"{i}행: 키가 {list(AGENT_KEYS)} 와 다름")
            continue
        if not all(isinstance(o[k], str) for k in AGENT_KEYS):
            probs.append(f"{i}행: 값이 모두 글이어야 함")
            continue
        if o["solved"] not in SOLVED:
            probs.append(f"{i}행: solved {o['solved']!r} — {list(SOLVED)} 가운데 하나")
        if o["verdict"] not in VERDICTS:
            probs.append(f"{i}행: verdict {o['verdict']!r} — {list(VERDICTS)} 가운데 하나")
        ds = [x.strip() for x in o["defects"].split(",") if x.strip()]
        if any(x not in defects for x in ds) or (o["verdict"] == "결함" and not ds):
            probs.append(
                f"{i}행: defects {o['defects']!r} — 결함이면 {list(defects)} 가운데 쉼표로 이은 글"
            )
        for k in ("basis", "judge", "model"):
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
    max_upper: float,
    *,
    cwd: Path | None = None,
    frame: str = FRAME,
    rules: Mapping[str, str] | None = None,
    defects: Sequence[str] = DEFECTS,
    key_check: Any = None,
    config_keys: str = "trainset.exam_gate.filled_path·filled_sha256",
    sheet_role: str = "exam_review",
) -> tuple[E.Review, list[F.Finding], dict[str, Any]]:
    """판정 파일 → (관문 상태, 시작 전 거부, 시트 행 열쇠 {row_id: key 줄}). 파일이 없으면 pending(거부 아님).
    ★ EG1: 생성 몫 시트(exam_gen_item)는 frame·rules·defects(가~사)·key_check(묶음 판 대조)를 바꿔 같은 함수로."""
    rules = dict(X.RULES) if rules is None else dict(rules)
    info: dict[str, Any] = {
        "sheet": sheet.content_id.split(":")[-1][:12] if sheet is not None else None,
        "rules": dict(rules),
        "sample_n": sample_n,
        "max_upper": max_upper,
        "reviewers_required": EX_REVIEWERS_V1,
        "by_kind": None,
    }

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
    ms = [frozenset(v) for v in models.values()]
    if len(set(ms)) < len(ms):
        return bad("판정자들의 판정 모델이 서로 다르지 않습니다(「서로 다른 모델」 — §22.9 ②)")
    keyof = {str(k["row_id"]): k for k in keys}
    defect: dict[str, bool] = {}
    for r in rows:
        k = keyof[r["row_id"]]
        bad_row = r["verdict"] == "결함" or r["solved"] != k["key"]
        defect[r["row_id"]] = defect.get(r["row_id"], False) or bad_row
    by_kind: dict[str, dict[str, Any]] = {}
    adopted, failed = set(), set()
    for kind in kinds:
        rids = [rid for rid, k in keyof.items() if k["kind"] == kind]
        n, d = len(rids), sum(defect[r] for r in rids)
        up = X.wilson_upper(d, n)
        ok = n >= sample_n and up <= max_upper
        by_kind[kind] = {"rows": n, "defects": d, "upper_95": round(up, 6), "adopted": ok}
        (adopted if ok else failed).add(kind)
    info["by_kind"] = by_kind
    info["judges"] = {
        j: {"lines": len(v), "model": sorted(models[j])} for j, v in sorted(by_judge.items())
    }
    return E.Review("decided", frozenset(adopted), frozenset(failed), info), [], keyof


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
