# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·GK·J·M·PL·RV·SC·SK·V)
"""`sheet --frame first_look` — 첫 보기 시트(docs/tools/casegen.md §3 sheet 틀 「채택·탈락 전부와 탈락 이유」 · §12 파일럿 순서 「사람이 첫 보기 시트를 읽음」). 구현 회차 CG2.

입력: `records`(generate 산출 case_sft_jsonl 하나) · `ledger`(같은 run 의 단위 장부 generation_units) · `prec`·`statute`(그 run 과 같은 판례·법령 정제).
행(사람에게 보이는 칸 `rows`):
- `accepted` — 채택 문항(레코드 하나 — 기록·질문·응답은 레코드 글 그대로)
- `dropped` — 판정은 통과했으나 run 끝에 내린 문항(`cg.dedup`·`cg.length_balance`·`cg.record_ratio`)
- `rejected_c1`·`rejected_c2` — 사건째 탈락(결정 검사 · 판정). 글 = 장부 마지막 시도의 호출 기록 응답(구조 출력)에서 다시 읽음
행마다 판결 범죄사실·법령의 적용 원문(원천 대조 — 시범 조사 §7 A1)·기록·질문·응답·바꾼 사실·탈락 이유. 생성 실패(gen_failed — 글 없음)·건너뜀 자리는 행 없이 measure 로 셈.
자리(뼈대·문장 번호)는 generate 의 파라미터(records 의 resolved_config)로 장부에 있는 판결만 다시 지어 장부의 배정 지문(assignment_sha256)과 맞춘다 — 다르면 입력 결함.
열쇠(`key` — 시트 화면에 내지 않음) = 단위 상태·마지막 시도 C1·판정(C2) 결과·뼈대 정답·모델 정답.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import cgchk as SC
from . import cgview as V
from . import judgment as J
from . import packdata as _PK  # noqa: F401 — 엔진 사본에 frame·manifest 를 묶음(gencheck 의 F.* 가 이것을 씀 — 단독 postcheck 경로)
from . import plan as PL
from . import skeleton as SK
from ._vendor import manifest as M
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen.gencli import HeldUnits
from .params import CasegenParams

FRAME = "first_look"
ROW_KEYS = (
    "row_id",
    "kind",
    "case_id",
    "form",
    "reasons",
    "facts",
    "application",
    "record",
    "question",
    "response",
    "changes",
)
KEY_KEYS = (
    "row_id",
    "case_id",
    "kind",
    "status",
    "stage",
    "attempt",
    "unit_key",
    "c1",
    "c1_failed",
    "judge",
    "gold",
    "answer",
    "record_id",
    "assignment_sha256",
)
KINDS = ("accepted", "dropped", "rejected_c1", "rejected_c2")
#: 행 종류 → sheet.json counts 칸(audit_sheet 닫힌 칸 — run 끝에 내린 문항은 결정 검사 몫)
COUNT_OF = {
    "accepted": "accepted",
    "dropped": "rejected_c1",
    "rejected_c1": "rejected_c1",
    "rejected_c2": "rejected_c2",
}
#: run 끝 훅이 내린 이유 → 사람이 읽는 말
DROP_WHY = {
    "cg.dedup": "같은 run 안에 같은 질문(또는 숫자·이름을 가린 같은 틀)이 앞에 있어 내림",
    "cg.length_balance": "정답이 가장 긴 보기인 문항 몫을 상한 안으로 맞추려 내림",
    "cg.record_ratio": "다른 문항이 내려가 사건의 기록 근거 비율(3 중 2)이 깨져 내림",
}
#: 단계 → (호출 칸, 구조 출력 글 칸) — 묶음 pack.yaml flow.generate.steps 의 text_field
STEP_CELL = {"render": ("gen.render", "record"), "questions": ("gen.questions", "questions")}


@dataclass
class FLInputs:
    rec: F.Input
    ledger: F.Input
    prec: F.Input
    statute: F.Input
    registry: F.Input
    gp: CasegenParams  #: 그 generate run 의 파라미터(records 의 resolved_config)


def _fail(item: str, msg: str, error: str = "input_invalid") -> F.Fail:
    return F.Fail(error, msg, item)


def units_names(records_name: str) -> set[str]:
    """records 이름에서 나올 수 있는 형제 장부 이름 — 「-units」를 끝에 붙인 꼴과 모델 접미(`.` 뒤) 앞에 붙인 꼴 둘 다.
    레시피 each_model 은 두 산출 이름 끝에 `.<모델>` 을 붙이므로 `casegen-first-look.<모델>` 의 장부는 `casegen-first-look-units.<모델>`."""
    n = str(records_name)
    return {n + "-units"} | {n[:i] + "-units" + n[i:] for i, ch in enumerate(n) if ch == "."}


def sibling_mismatch(rec_m: Mapping[str, Any], led_m: Mapping[str, Any]) -> list[str]:
    """같은 generate run 의 형제 산출인지 manifest 로 판정 — 어긋난 것 목록(빈 목록 = 형제).
    같은 run 의 두 산출은 파라미터 해시·생산자(도구 판·엔진 판 전부)가 같고, 장부 이름은 records 이름의 형제 꼴이다.
    (run 마다 다른 증거 — 장부 generated piece_ids = 레코드 id — 는 build 가 따로 본다.)"""
    bad: list[str] = []
    if not rec_m.get("params_hash") or rec_m.get("params_hash") != led_m.get("params_hash"):
        bad.append("ledger 의 params_hash 가 records 와 다름")
    if rec_m.get("producer") != led_m.get("producer"):
        bad.append("ledger 의 producer(도구·엔진 판)가 records 와 다름")
    if str(led_m.get("name")) not in units_names(str(rec_m.get("name"))):
        bad.append(
            f"ledger 이름 {led_m.get('name')!r} 이 records 이름 {rec_m.get('name')!r} 의 형제 장부 꼴"
            "(끝 또는 모델 접미 앞에 「-units」)이 아님"
        )
    return bad


def load(out: Path, p: CasegenParams) -> FLInputs:
    """입력 넷 + generate 파라미터 + 보존 목록(records 의 parent). 어긋나면 F.Fail(시작 전 검사와 실행이 같은 함수)."""
    if not p.records or len(p.records) != 1:
        raise _fail(
            "params.schema",
            "sheet first_look 은 records(generate 산출 case_sft_jsonl) 하나를 받습니다",
            "param_invalid",
        )
    miss = [k for k in ("ledger", "prec") if getattr(p, k) is None]
    if miss:
        raise _fail(
            "params.schema",
            f"sheet first_look 에 필요한 키가 없습니다: {', '.join(miss)}",
            "param_invalid",
        )
    s = p.limit is not None
    assert p.ledger is not None and p.prec is not None and p.statute is not None
    rec = F.load_input(
        out,
        "records[0]",
        p.records[0].model_dump(),
        expect_type="case_sft_jsonl",
        consumer_is_sample=s,
    )
    led = F.load_input(
        out, "ledger", p.ledger.model_dump(), expect_type="generation_units", consumer_is_sample=s
    )
    prec = F.load_input(
        out, "prec", p.prec.model_dump(), expect_type="clean_text_jsonl", consumer_is_sample=s
    )
    st = F.load_input(
        out,
        "statute",
        p.statute.model_dump(),
        expect_type="clean_text_jsonl",
        consumer_is_sample=s,
    )
    try:
        gp = CasegenParams.model_validate(rec.params())
    except ValidationError as e:
        raise _fail("inputs.same_run", f"records 의 generate 파라미터를 읽지 못합니다 — {e}") from e
    rp = {x["role"]: x["content_id"] for x in rec.manifest.get("parents") or []}
    lp = {x["role"]: x["content_id"] for x in led.manifest.get("parents") or []}
    bad = [
        f"{role}({inp.content_id[-12:]} ≠ records 의 {str(rp.get(role))[-12:]})"
        for role, inp in (("prec", prec), ("statute", st))
        if rp.get(role) != inp.content_id
    ]
    if lp.get("prec") != rp.get("prec"):
        bad.append("ledger 의 prec parent 가 records 와 다름")
    bad += sibling_mismatch(rec.manifest, led.manifest)
    if bad:
        raise _fail(
            "inputs.same_run",
            "첫 보기 입력이 한 generate run 의 것이 아닙니다 — " + "; ".join(bad),
        )
    reg_dir = F.find_artifact(out, str(rp.get("registry"))) if rp.get("registry") else None
    if reg_dir is None:
        raise _fail(
            "inputs.manifest",
            "records 의 parent 보존 목록(registry)을 출력 루트에서 찾지 못합니다",
            "input_missing",
        )
    reg = F.Input(
        "registry", "parent", str(rp["registry"]), reg_dir, M.read_manifest(reg_dir) or {}
    )
    return FLInputs(rec, led, prec, st, reg, gp)


def last_text(
    ln: Mapping[str, Any], calls: Mapping[str, Mapping[str, Any]], step: str
) -> str | None:
    """장부 줄의 그 단계 마지막 시도 → 호출 기록 응답의 구조 출력 글 칸(JSON 글 — 엔진 gc-13 text_json 과 같은 꼴). 없으면 None."""
    cell, field = STEP_CELL[step]
    att = [a for a in ln.get("attempts") or [] if a.get("step") == step and a.get("call_keys")]
    if not att:
        return None
    for k in reversed(att[-1]["call_keys"]):
        c = calls.get(k)
        if c is None or c.get("cell") != cell:
            continue
        try:
            content = c["response"]["raw"]["choices"][0]["message"].get("content") or ""
            obj = json.loads(content)
        except (KeyError, IndexError, TypeError, ValueError):
            return None
        if isinstance(obj, dict) and obj.get(field) is not None:
            return J.nfc(json.dumps(obj[field], ensure_ascii=False))
        return None
    return None


def changes_text(
    sk: SK.Skeleton, facts_changed: Sequence[Any] | None, additions: Sequence[Any] | None
) -> str:
    """바꾼 사실 — 도구 몫(가상 이름·지명·날짜 이동)과 모델 몫(facts_changed·additions)."""
    lines = ["[도구가 정함] " + ", ".join(f"{r} → {n}" for r, n in sk.cast)]
    if sk.region[0]:
        lines.append(f"[도구가 정함] 장소 → {' '.join(x for x in sk.region if x)}")
    if sk.year_shift:
        lines.append(f"[도구가 정함] 모든 날짜 {sk.year_shift:+d}년(간격 그대로)")
    for x in facts_changed or ():
        if not isinstance(x, Mapping) or x.get("kind") in ("name", "place", "org", "date_shift"):
            continue
        lines.append(
            f"[모델이 바꿈] {x.get('kind')}: {x.get('what')} — {x.get('from')} → {x.get('to')}"
            f"(결론 영향 {'있음' if x.get('affects_conclusion') else '없음'}; {x.get('why')})"
        )
    for a in additions or ():
        lines.append(f"[모델이 더함] {a}")
    if facts_changed is None:
        lines.append("(모델의 바꾼 사실 목록을 읽지 못함)")
    return "\n".join(lines)


def _no_signature(text: str) -> str:
    """판사 서명 줄(관여자 실명)을 뺀 원문 — 모델에게 주는 원천 문장과 같은 규칙(cgtypes.judgment_sents)."""
    return "\n".join(ln for ln in text.split("\n") if not J.is_signature(ln))


def _q_display(q: Any) -> str:
    return "\n".join([q.question, *(f"{SC.CIRCLED[k]} {o}" for k, o in enumerate(q.options[:4]))])


def _q_response(q: Any) -> str:
    return (q.rationale.strip() + "\n" + SC.answer_line(q)).strip()


def _judge(c2: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not c2:
        return None
    return {
        "outcome": c2.get("outcome"),
        "checklist": list(c2.get("checklist") or []),
        "reasons": list(c2.get("reasons") or []),
    }


def _c1_reasons(ln: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    for a in ln.get("attempts") or []:
        for x in a.get("c1_failed") or []:
            out.append(
                f"시도 {a.get('attempt')}({a.get('step')}): {x.get('check')} — {x.get('detail', '')}".rstrip(
                    " —"
                )
            )
        if a.get("transport"):
            out.append(f"시도 {a.get('attempt')}: 전송 실패 {a['transport']}")
    return out or [str(r) for r in ln.get("reasons") or []]


def _c2_reasons(c2: Mapping[str, Any] | None) -> list[str]:
    if not c2:
        return []
    bad = [str(it.get("item")) for it in c2.get("checklist") or [] if it.get("ok") is False]
    out = [f"판정 탈락 이유: {', '.join(map(str, c2.get('reasons') or [])) or c2.get('outcome')}"]
    if bad:
        out.append(f"어긋난 점검 항목: {', '.join(bad)}")
    return out


def build(
    fl: FLInputs, root: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """시트 행·열쇠·셈. 결정적(자리 id 순 → 문항 번호 순)."""
    uj, lines = GK.read_units_dir(fl.ledger.dir)
    calls = GK.read_calls(fl.ledger.dir)
    recs = list(F.iter_shards(fl.rec.dir / "records"))
    by_case: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        by_case[str(r["meta"]["source_doc_id"])].append(r)
    gen_ids = sorted(x for ln in lines if ln["status"] == "generated" for x in ln["piece_ids"])
    if gen_ids != sorted(r["id"] for r in recs):
        raise _fail(
            "inputs.same_run",
            "records 의 레코드 id 가 장부 generated 자리의 piece_ids 와 다릅니다(같은 run 의 산출이 아님)",
        )
    want = {str(ln["unit_id"]): ln for ln in lines if ln["status"] != "skipped"}
    held = HeldUnits.from_lines(F.iter_shards(fl.registry.dir / "units"))
    inp = PL.load_inputs(F.iter_shards(fl.statute.dir / "documents"), held, fl.gp, root)
    ctx = SimpleNamespace(params=fl.gp)
    units: dict[str, Any] = {}
    views: dict[str, J.JudgmentView] = {}
    for row in F.iter_shards(fl.prec.dir / "documents"):
        did = str(row["id"])
        if did not in want:
            continue
        sel = SK.select(
            row,
            held=inp.held_docs,
            laws=inp.laws,
            statute=inp.statute,
            adoption=inp.adoption,
            min_facts_chars=fl.gp.min_facts_chars,
        )
        units[did] = (
            PL.skeleton_of(ctx, row, sel.skeleton, inp) if sel.skeleton is not None else None
        )
        views[did] = J.JudgmentView.of(row)
    bad = [
        uid
        for uid, ln in want.items()
        if units.get(uid) is None
        or PL.sha(units[uid].assignment or "") != ln.get("assignment_sha256")
    ]
    if bad:
        raise _fail(
            "inputs.ledger_plan",
            f"장부 자리 {len(bad)} 개({', '.join(sorted(bad)[:3])})를 generate 파라미터로 다시 지은 배정 지문이 장부와 다릅니다 — 입력·설정 파일(가상 표·차단 목록·죄명 표 판정 파일)이 그 run 과 같은지 확인합니다",
        )
    rows: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []
    info: dict[str, Any] = {
        "cases": len(want),
        "gen_failed": 0,
        "skipped": sum(1 for ln in lines if ln["status"] == "skipped"),
        "model": (uj.get("model") or {}).get("name"),
    }

    def add(row: dict[str, Any], key: dict[str, Any]) -> None:
        rows.append(row)
        keys.append(key)

    for uid in sorted(want):
        ln, u, view = want[uid], units[uid], views[uid]
        if ln["status"] == "gen_failed":
            info["gen_failed"] += 1
            continue
        sk = u.sk
        facts = _no_signature(view.body(view.facts)) if view.facts is not None else ""
        app = _no_signature(view.body(view.application)) if view.application is not None else ""
        rtext, qtext = last_text(ln, calls, "render"), last_text(ln, calls, "questions")
        rend = V.parse_render(rtext)
        docs = () if rend.error else rend.documents
        raw_qs, _err = V.parse_questions(qtext) if qtext is not None else ([], None)
        idx = V.sents_index(u, docs)
        att = (ln.get("attempts") or [{}])[-1]
        base_key = {
            "case_id": uid,
            "status": ln["status"],
            "stage": ln.get("stage"),
            "attempt": att.get("attempt"),
            "unit_key": att.get("unit_key"),
            "c1": dict(att.get("c1") or {}),
            "c1_failed": list(att.get("c1_failed") or []),
            "judge": _judge(ln.get("c2")),
            "assignment_sha256": ln.get("assignment_sha256"),
        }
        common = {"case_id": uid, "facts": facts, "application": app}
        dropped = {i: d for d in ln.get("dropped") or [] for i in d.get("ids") or []}
        q_rows: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
        for r in by_case.get(uid, []):
            c = r["meta"]["case"]
            user = str(r["messages"][0]["content"])
            n = int(r["id"].rsplit("#", 1)[1].split("-", 1)[0])
            q_rows.append(
                (
                    n,
                    {
                        "row_id": r["id"],
                        "kind": "accepted",
                        **common,
                        "form": c["form"],
                        "reasons": [],
                        "record": user.split("<기록>\n", 1)[-1].split("\n</기록>", 1)[0],
                        "question": user.split("</기록>", 1)[-1].strip(),
                        "response": str(r["messages"][1]["content"]),
                        "changes": changes_text(sk, c["facts_changed"], c["additions"]),
                    },
                    {
                        "row_id": r["id"],
                        "kind": "accepted",
                        **base_key,
                        "gold": c["gold"],
                        "answer": c["answer"],
                        "record_id": r["id"],
                    },
                )
            )
        for rid, d in dropped.items():
            n = int(rid.rsplit("#", 1)[1].split("-", 1)[0])
            raw = raw_qs[n - 1] if 0 < n <= len(raw_qs) else {}
            q, _bad = V.to_question(n, raw, idx)
            why = DROP_WHY.get(str(d.get("reason")), str(d.get("reason")))
            if d.get("reason") == "cg.record_ratio":
                why += f"(기록 근거 {d.get('with_record')} / 남은 {d.get('n')})"
            q_rows.append(
                (
                    n,
                    {
                        "row_id": rid,
                        "kind": "dropped",
                        **common,
                        "form": q.form or None,
                        "reasons": [f"{d.get('reason')}: {why}"],
                        "record": V.render_record(docs),
                        "question": _q_display(q),
                        "response": _q_response(q),
                        "changes": changes_text(sk, rend.facts_changed, rend.additions),
                    },
                    {
                        "row_id": rid,
                        "kind": "dropped",
                        **base_key,
                        "gold": u.gold.get(q.form),
                        "answer": q.answer,
                        "record_id": None,
                    },
                )
            )
        for _n, row, key in sorted(q_rows, key=lambda x: x[0]):
            add(row, key)
        if ln["status"] == "check_failed" and not dropped:
            kind = "rejected_c2" if ln.get("stage") == "c2" else "rejected_c1"
            qs = [V.to_question(i, raw, idx)[0] for i, raw in enumerate(raw_qs, 1)]
            reasons = _c2_reasons(ln.get("c2")) if kind == "rejected_c2" else _c1_reasons(ln)
            if rend.error and rtext is not None:
                reasons.append(f"(서류 글을 읽지 못함 — {rend.error})")
            add(
                {
                    "row_id": f"{uid}#case",
                    "kind": kind,
                    **common,
                    "form": None,
                    "reasons": reasons,
                    "record": V.render_record(docs),
                    "question": "\n\n".join(
                        f"Q{i} [{q.form}] " + _q_display(q) for i, q in enumerate(qs, 1)
                    ),
                    "response": "\n\n".join(f"Q{i} " + _q_response(q) for i, q in enumerate(qs, 1)),
                    "changes": changes_text(sk, rend.facts_changed, rend.additions),
                },
                {
                    "row_id": f"{uid}#case",
                    "kind": kind,
                    **base_key,
                    "gold": dict(u.gold),
                    "answer": None,
                    "record_id": None,
                },
            )
    info["by_kind"] = {k: sum(1 for r in rows if r["kind"] == k) for k in KINDS}
    return rows, keys, info


def counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    out = {"accepted": 0, "rejected_c1": 0, "rejected_c2": 0, "corrupted": 0}
    for r in rows:
        out[COUNT_OF[str(r["kind"])]] += 1
    return out


__all__ = ["FLInputs", "FRAME", "KEY_KEYS", "ROW_KEYS", "build", "counts", "last_text", "load"]
