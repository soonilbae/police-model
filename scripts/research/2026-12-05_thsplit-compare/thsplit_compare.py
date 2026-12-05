# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N806, N812, N818, E741, C901, PLR0912, PLR0913, PLR0915, E501, S311 — 명령 줄 진단 도구(출력·긴 표·한 함수 흐름)
"""생각 켬 판정 판 2(srt-2) 켬/끔 재비교 — 진단 전용(운영 경로 아님 · 산출을 만들지 않음 · 결과는 work/ 에).

계약: docs/tools/respgen.md §34.13 ⑦(지표 M1~M7 · 판정 규칙 R1~R4) + 설계 리뷰 work/codex/plan-review/20261205T074132Z/REPORT.md 조건 셋
(① 결함에 주장별 원문 대조·rationale_decisive 포함, 근거 확인 불가는 팔별로 따로 ② R2 주 분모 = 전체 답 줄 기록 · R1 팔별 건수·분모 · R4 공동 적용 짝
승·무·패와 불확실성 ③ 두 산출의 입력·교사·프롬프트 판·생성 설정 대조 표 + 팔별 미전송·잘림·1차 정답 수를 같은 답 줄 기록 분모로).
팔: 켬 = respgen_selfrw_gemma run pick5_think31b_split 표본(srt-2) · 끔 = 이미 있는 pick5_full31b 표본(재실행 없음).

쓰는 법(저장소 뿌리에서 — 도구 코드를 불러 쓰므로 uv 환경):
  uv run --offline python scripts/research/2026-12-05_thsplit-compare/thsplit_compare.py table \\
      --on  output/respgen/sft-pick5-think31b-split-gemma-4-31b-it/<id> --on-report  output/respgen/sft-pick5-think31b-split-report-gemma-4-31b-it/<id> \\
      --off output/respgen/sft-pick5-full31b-gemma-4-31b-it/f8a7f0dce434 --off-report output/respgen/sft-pick5-full31b-report-gemma-4-31b-it/176c28a34ecc \\
      --out work/thsplit/table.json
  … sheet --on … --off … --seed 0 --per-session 6 --out-dir work/thsplit/sheet     # inspector 맹검 시트(M5 단독 · M6 짝 — 세션별 지시서 + 숨긴 열쇠)
  … tally --sheet-dir work/thsplit/sheet --judgements work/thsplit/judged/*.json --table work/thsplit/table.json --out work/thsplit/verdict.json
끝 코드: 0 = 끝냄 · 2 = 비교 중단(두 팔의 id·답 줄/자유 글 구분이 다름 — 계약 ⑦ 「어긋나면 비교 중단」) · 3 = 입력을 못 읽음.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pmodel_respgen import _frame as F
from pmodel_respgen import insp2 as I2
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrules as SR
from pmodel_respgen import selfrun as RUN
from pmodel_respgen._vendor import manifest as M
from pmodel_respgen.params import SelfrwParams

ROUTES_ANS = ("teacher_correct", "rewritten_with_answer")
ROUTES = (*ROUTES_ANS, "facts_rewrite")
#: 1차(srj-1 accept_rejection) 사유의 갈래 — 답 대조 앞에서 떨어짐 / 답이 틀림 / 답은 맞았으나 뒤 검사에서 떨어짐
PASS1_BEFORE = ("think_leak", "too_long")
PASS1_WRONG = ("empty", "no_answer_line", "answer_mismatch")
PASS1_AFTER = ("cites_hidden_context", "lang", "seq_over")
#: 결함 축(§34.13 ⑦ M5 ⓐ~ⓔ) + 리뷰 074132Z ① 풀이 결정성(rationale_decisive — insp2 축 뜻 그대로) · 주장별 원문 대조(claims)
DEFECT_AXES = {
    "fact_error": "ⓐ 사실 오류 — 정답·원 응답·질문·근거 원문과 모순되는 진술",
    "unsupported_assertion": "ⓑ 근거 없는 단정 — 질문·원 응답·근거 원문으로 뒷받침되지 않는 조문 번호·판례·수치",
    "rationale_answer_mismatch": "ⓒ 풀이와 답 줄 불일치 — 풀이가 가리키는 답과 마지막 답 줄이 다름",
    "prompt_trace": "ⓓ 정답 제시·프롬프트 흔적 — 「주어진 정답」「참고 풀이」「[정답]」처럼 숨은 프롬프트를 가리키는 말",
    "english_or_marker": "ⓔ 영어 문장·생각 표지 — 영어 문장(고유 이름·약어 밖) · <think>·thought·채널 표지",
    "rationale_decisive": "(답 줄 기록만 — 서술형은 n_a) " + I2.AXIS_TEXT_V2["rationale_decisive"],
}
CLAIM_VERDICTS = ("supported", "contradicted", "unverifiable")
LABELS = ("pass", "fail", "n_a", "undecided")


# ═════════════════════════════ 읽기 ═════════════════════════════


def _out_root(d: Path) -> Path:
    """output/<도구>/<이름>/<id> → output."""
    return d.resolve().parents[2]


def _rows(d: Path) -> dict[str, dict[str, Any]]:
    return {str(r["id"]): r for r in F.iter_shards(d / "records")}


def _outcomes(rep: Path) -> dict[str, dict[str, Any]]:
    return {
        str(x["id"]): x
        for _n, ln in F.read_lines(rep / "outcomes.jsonl.zst")
        for x in (json.loads(ln),)
    }


class Arm:
    def __init__(self, name: str, d: Path, rep: Path) -> None:
        self.name, self.d, self.rep = name, Path(d), Path(rep)
        self.man = M.read_manifest(self.d)
        self.params = M.read_resolved_config(self.d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        self.meas = F.read_json(self.d / M.MEASURES_NAME)
        self.consts = F.read_json(self.d / M.LOGS_DIR / "contract_constants.json")
        self.disp = F.read_json(self.d / M.LOGS_DIR / "disposition.json")
        self.recs = _rows(self.d)
        self.out = _outcomes(self.rep)
        rp = M.read_manifest(self.rep)
        if not any(x.get("content_id") == self.man["content_id"] for x in rp.get("parents") or []):
            raise SystemExit(
                f"{name}: 보고 {self.rep} 의 부모가 기록 산출 {self.man['content_id']} 가 아님"
            )
        self.rule = str(
            self.params.get("think_rule")
            or ("srt-1" if self.params.get("teacher_thinking") else "off")
        )
        led = self.d / M.LOGS_DIR / RUN.THINK_LEDGER
        self.ledger = (
            {str(x["id"]): x for _n, ln in F.read_lines(led) for x in (json.loads(ln),)}
            if led.is_file()
            else None
        )

    def kind(self, rid: str) -> str | None:
        return self.out[rid].get("kind")

    def applied(self) -> list[str]:
        return sorted(i for i, o in self.out.items() if o.get("applied") is True)


def _inputs(a: Arm) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    _inp, rows, params = SC._srw_input(a.d, _out_root(a.d))  # noqa: SLF001 — 같은 저장소 도구의 입력 다시 읽기(사후 검사와 같은 표본)
    return rows, params


# ═════════════════════════════ table(M1~M4 · M7 · 조건 ②③) ═════════════════════════════


def _share(n: int, d: int) -> float | None:
    return round(n / d, 6) if d else None


def _pass1_counts(
    a: Arm, ans_ids: Sequence[str], inputs: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """팔별 1차(정답 없이 푼 차) 분류 — 분모 = 답 줄 기록 전부(같은 id 집합 · 리뷰 ③).
    srt-2(생성 장부 있음) = 장부를 같은 판정 함수로 다시 판정해 차례로 가름(정확) · 그 밖 = measure fill.pass1 사유 집계로 가름(사유가 답 대조 앞/뒤 어디인지는 srj-1 순서)."""
    D = len(ans_ids)
    if a.ledger is not None and a.rule == "srt-2":
        p = a.params
        c = Counter()
        for rid in ans_ids:
            x = (a.ledger.get(rid) or {}).get("p1")
            if not isinstance(x, Mapping):
                c["no_row"] += 1
                continue
            v = RUN.srt_judge(
                inputs[rid],
                "answer_line",
                x,
                1,
                max_new=int(p["max_new"]),
                seq_len=int(p["seq_len"]),
                facts_keep_min=1.0,
                rule="srt-2",
            )
            st = v.stage
            if v.reason is None:
                c["correct"] += 1
                c["accepted"] += 1
            elif st == 0:
                c["not_sent"] += 1
            elif st == 1:
                c["cut"] += 1
            elif st in (2, 3, 4):
                c["before_answer"] += 1
            elif st == 5 and v.reason in PASS1_WRONG:
                c["wrong"] += 1
            else:
                c["correct"] += 1  # 차례 5 의 뒤 검사(V2·lang) 또는 차례 6~9 — 답은 맞음
        method = "srt-2 생성 장부 재판정(정확)"
    else:
        f1 = ((a.meas.get("respgen.selfrw.fill") or {}).get("pass1")) or {}
        fl = f1.get("failed") or {}
        c = Counter(
            accepted=int(f1.get("accepted") or 0),
            not_sent=int(fl.get("prompt_too_long") or 0),
            cut=int(fl.get("too_long") or 0),
            before_answer=int(fl.get("think_leak") or 0),
            wrong=sum(int(fl.get(r) or 0) for r in PASS1_WRONG),
        )
        c["correct"] = c["accepted"] + sum(int(fl.get(r) or 0) for r in PASS1_AFTER)
        method = (
            "measure fill.pass1 사유 집계(srj-1 순서 — 생각 켬 srt-1 은 too_long·think_leak 이 답 대조 앞·뒤에 섞여 근사)"
            if a.rule == "srt-1"
            else "measure fill.pass1 사유 집계(srj-1 순서)"
        )
        if int(f1.get("targets") or 0) != D:
            method += f" · 주의: pass1.targets {f1.get('targets')} ≠ 답 줄 기록 {D}"
    keys = ("not_sent", "cut", "before_answer", "wrong", "correct", "accepted")
    return {
        "denominator": D,
        "method": method,
        **{k: {"n": int(c.get(k, 0)), "share": _share(int(c.get(k, 0)), D)} for k in keys},
    }


def _rsn(a: Arm) -> dict[str, Any]:
    """M3 — 풀이 몫(답 줄 앞 풀이 ≥ 32 학생 토큰 · rsn-1). 주 분모 = 산출의 답 줄 기록 전부(원 응답 유지 포함 — 리뷰 ②) · 보조 = 적용 기록만 · 경로별."""
    r = (a.meas.get("respgen.selfrw.rationale") or {}).get("answer_line") or {}
    br = r.get("by_route") or {}

    def cell(x: Mapping[str, Any]) -> dict[str, Any]:
        n = int(x.get("n") or 0)
        s = (x.get("share_ge") or {}).get("32")
        return {
            "n": n,
            "ge32": round(s * n) if s is not None else None,
            "share": s,
            "tokens": x.get("tokens"),
        }

    routes = {k: cell(br.get(k) or {}) for k in (*ROUTES_ANS, "kept_original")}
    app_n = sum(routes[k]["n"] for k in ROUTES_ANS)
    app_ge = sum(routes[k]["ge32"] or 0 for k in ROUTES_ANS)
    return {
        "primary_all_answer_line": cell(r),
        "applied_only": {"n": app_n, "ge32": app_ge, "share": _share(app_ge, app_n)},
        "by_route": routes,
    }


def _settings(a: Arm) -> dict[str, Any]:
    p = a.params
    keys = (
        "mode",
        "max_new",
        "think_max_new",
        "teacher_thinking",
        "think_rule",
        "engine_max_model_len",
        "batch",
        "seed",
        "samples",
        "sample_temperature",
        "facts_keep_min",
        "on_fail",
        "seq_len",
        "limit",
        "rewriter",
    )
    parents = {x["role"]: x["content_id"] for x in a.man.get("parents") or []}
    consts = {
        k: v
        for k, v in a.consts.items()
        if k
        in (
            "rule",
            "pass1_rule",
            "pass2_rule",
            "pass1_prompt",
            "prompt",
            "hidden_cite",
            "cite",
            "facts",
            "verify_version",
        )
    }
    return {
        "inputs": parents,
        "teacher": (p.get("model") or {}).get("content_id"),
        "rewriter_entry": (p.get("rewriter_entry") or {}).get("repo"),
        "prompts_rules": consts,
        "srt": (a.consts.get("srt") or {}).get("rule"),
        "generation": {k: p.get(k) for k in keys},
        "engine": {
            k: (a.meas.get("respgen.engine") or {}).get(k)
            for k in ("name", "version", "batch_invariant", "max_new_tokens", "num_engines")
        },
    }


def table(on: Arm, off: Arm) -> dict[str, Any]:
    ids_on, ids_off = sorted(on.out), sorted(off.out)
    if ids_on != ids_off:
        raise _Stop(
            f"두 팔의 id 집합이 다름(켬 {len(ids_on)} · 끔 {len(ids_off)} · 차이 {sorted(set(ids_on) ^ set(ids_off))[:5]}) — 비교 중단"
        )
    bad_kind = [i for i in ids_on if on.kind(i) != off.kind(i)]
    if bad_kind:
        raise _Stop(f"답 줄/자유 글 구분이 다른 id {bad_kind[:5]} — 비교 중단")
    # 생각 켬·판정 판·출력 예산 밖의 차이(처분 모드·입력 혼합·교사·학생·검증기·근거·표본 씨앗·표본 수)는 「같은 짝」이 아니므로 중단(설정 대조 표 ③ 의 전제)
    must = [
        ("mode", on.params.get("mode"), off.params.get("mode")),
        ("seed", on.params.get("seed"), off.params.get("seed")),
        ("limit", on.params.get("limit"), off.params.get("limit")),
    ]
    pin, pof = ({x["role"]: x["content_id"] for x in a.man.get("parents") or []} for a in (on, off))
    must += [(f"parents.{r}", pin.get(r), pof.get(r)) for r in sorted(set(pin) | set(pof))]
    bad = [(k, x, y) for k, x, y in must if x != y]
    if bad:
        raise _Stop(
            f"켬·끔 산출이 생성 방식 밖에서 다름 {bad[:4]} — 비교 중단(끔 = pick5_full31b 표본을 주었는지 확인)"
        )
    rows_on, _p = _inputs(on)
    inputs = {str(r["id"]): r for r in rows_on}
    ans = [i for i in ids_on if on.kind(i) == "answer_line"]
    res: dict[str, Any] = {"ids": len(ids_on), "answer_line": len(ans), "free": sum(1 for i in ids_on if on.kind(i) == "free"),
                           "other": sum(1 for i in ids_on if on.kind(i) not in ("answer_line", "free"))}  # fmt: skip
    st_on, st_off = _settings(on), _settings(off)
    diff = {}
    for grp in ("inputs", "prompts_rules", "generation", "engine"):
        for k in sorted(set(st_on[grp]) | set(st_off[grp])):
            if st_on[grp].get(k) != st_off[grp].get(k):
                diff[f"{grp}.{k}"] = {"on": st_on[grp].get(k), "off": st_off[grp].get(k)}
    for k in ("teacher", "rewriter_entry"):
        if st_on[k] != st_off[k]:
            diff[k] = {"on": st_on[k], "off": st_off[k]}
    res["settings"] = {"on": st_on, "off": st_off, "differs": diff,
                       "note": "같은 id·같은 답 줄/자유 글 구분 확인됨. 생각 켬은 출력 예산(think_max_new 4,096 — 생각 칸 포함)·프롬프트 허용 길이(문맥 − 출력 예산)·잘림 조건이 끔과 다르다 — "
                               "남는 예산 차이는 「생각 켬」 하나가 아니라 「생성 방식 전체(생각 켬 + 그에 딸린 출력 예산)」의 효과로 해석한다(리뷰 074132Z ③)."}  # fmt: skip
    arms: dict[str, Any] = {}
    for a in (on, off):
        oc = a.out
        app = a.applied()
        kept = Counter(str(o.get("reason")) for o in oc.values() if o.get("applied") is False)
        route = Counter(str(o.get("route")) for o in oc.values() if o.get("applied") is True)
        lt = a.meas.get("respgen.selfrw.len_tokens") or {}
        fl = (a.meas.get("respgen.selfrw.fill") or {}).get("len_tokens") or {}
        wall = a.meas.get("respgen.wall_seconds")
        eng = int((a.meas.get("respgen.engine") or {}).get("num_engines") or 1)
        ext = a.meas.get("respgen.extrapolated_full") or {}
        arms[a.name] = {
            "rule": a.rule,
            "M1_applied": {"n": len(app), "of": len(oc), "share": _share(len(app), len(oc)), "by_route": {r: route.get(r, 0) for r in ROUTES},
                           "kept_reasons": dict(sorted(kept.items()))},
            "M2_pass1": _pass1_counts(a, ans, inputs),
            "M3_rationale": _rsn(a),
            "M4_length": {"new_all": {k: lt.get("new", {}).get(k) for k in ("p50", "p90")},
                          "by_route": {r: {k: (fl.get(r) or {}).get(k) for k in ("p50", "p90")} for r in ROUTES}},
            "M7_cost": {"wall_seconds": wall, "gpus": eng, "gpu_hours": round(float(wall) * eng / 3600, 4) if wall is not None else None,
                        "unit": "경과 초 × 사용 GPU 수 ÷ 3,600(GPU-시간 — 표본)",
                        "full_wall_seconds": ext.get("wall_seconds"), "full_gpu_hours": round(float(ext["wall_seconds"]) * eng / 3600, 2) if ext.get("wall_seconds") is not None else None},
            "pass2": {"answer_line": ((a.meas.get("respgen.selfrw.fill") or {}).get("pass2") or {}).get("answer_line"),
                      "free": ((a.meas.get("respgen.selfrw.fill") or {}).get("pass2") or {}).get("free")},
            "think": a.meas.get("respgen.selfrw.think"),
        }  # fmt: skip
    res["arms"] = arms
    a1, a0 = arms["on"], arms["off"]
    m3_on, m3_off = (
        a1["M3_rationale"]["primary_all_answer_line"]["share"],
        a0["M3_rationale"]["primary_all_answer_line"]["share"],
    )
    res["rules_from_table"] = {
        "R2": {"on": m3_on, "off": m3_off, "floor": 0.50, "denominator": "산출의 답 줄 기록 전부(원 응답 유지 포함 — 주)",
               "pass": (m3_on is not None and m3_off is not None and m3_on >= 0.50 and m3_on > m3_off),
               "applied_only": {"on": a1["M3_rationale"]["applied_only"]["share"], "off": a0["M3_rationale"]["applied_only"]["share"]}},
        "R3": {"on": a1["M1_applied"]["n"], "off": a0["M1_applied"]["n"], "ratio_min": 0.9,
               "pass": a1["M1_applied"]["n"] >= a0["M1_applied"]["n"] * 0.9},
        "M2_on_gt_off": a1["M2_pass1"]["correct"]["n"] > a0["M2_pass1"]["correct"]["n"],
    }  # fmt: skip
    return res


class _Stop(Exception):
    pass


def table_md(t: Mapping[str, Any]) -> str:
    a1, a0 = t["arms"]["on"], t["arms"]["off"]
    L = [
        f"# 켬(srt-2)/끔 재비교 표 — 같은 {t['ids']} id(답 줄 {t['answer_line']} · 자유 글 {t['free']} · 그 밖 {t['other']})",
        "",
        "## 조건 ③ — 두 산출의 설정 차이(같은 것은 싣지 않음)",
        "",
        "| 칸 | 켬 | 끔 |",
        "|---|---|---|",
    ]
    for k, v in t["settings"]["differs"].items():
        L.append(f"| {k} | {v['on']} | {v['off']} |")
    L += [
        "",
        t["settings"]["note"],
        "",
        "## 1차(정답 없이 푼 차) — 분모 = 답 줄 기록 전부",
        "",
        "| 갈래 | 켬 | 끔 |",
        "|---|---|---|",
    ]
    for k, lab in (
        ("not_sent", "미전송(프롬프트 초과)"),
        ("cut", "잘림(출력 예산)"),
        ("before_answer", "답 대조 전 탈락(생각 칸 둘·표지·A 상한)"),
        ("wrong", "오답·답 줄 없음·빈 응답"),
        ("correct", "1차 정답(M2)"),
        ("accepted", "1차 채택"),
    ):
        L.append(
            f"| {lab} | {a1['M2_pass1'][k]['n']} ({a1['M2_pass1'][k]['share']}) | {a0['M2_pass1'][k]['n']} ({a0['M2_pass1'][k]['share']}) |"
        )
    L += [
        "",
        f"셈 방법 — 켬: {a1['M2_pass1']['method']} · 끔: {a0['M2_pass1']['method']}",
        "",
        "## M1·M3·M4·M7",
        "",
        "| 지표 | 켬 | 끔 |",
        "|---|---|---|",
    ]
    L.append(
        f"| M1 적용 수 | {a1['M1_applied']['n']}/{a1['M1_applied']['of']} | {a0['M1_applied']['n']}/{a0['M1_applied']['of']} |"
    )
    for r in ROUTES:
        L.append(
            f"| M1 경로 {r} | {a1['M1_applied']['by_route'][r]} | {a0['M1_applied']['by_route'][r]} |"
        )
    p1, p0 = a1["M3_rationale"], a0["M3_rationale"]
    L.append(
        f"| M3 풀이 몫(주 — 답 줄 기록 전부) | {p1['primary_all_answer_line']['ge32']}/{p1['primary_all_answer_line']['n']} = {p1['primary_all_answer_line']['share']} | "
        f"{p0['primary_all_answer_line']['ge32']}/{p0['primary_all_answer_line']['n']} = {p0['primary_all_answer_line']['share']} |"
    )
    L.append(
        f"| M3 풀이 몫(보조 — 적용 기록만) | {p1['applied_only']['ge32']}/{p1['applied_only']['n']} = {p1['applied_only']['share']} | "
        f"{p0['applied_only']['ge32']}/{p0['applied_only']['n']} = {p0['applied_only']['share']} |"
    )
    for r in ROUTES_ANS:
        L.append(
            f"| M3 경로 {r} | {p1['by_route'][r]['ge32']}/{p1['by_route'][r]['n']} | {p0['by_route'][r]['ge32']}/{p0['by_route'][r]['n']} |"
        )
    for r in ROUTES:
        L.append(
            f"| M4 새 응답 토큰 {r} p50·p90 | {a1['M4_length']['by_route'][r]['p50']}·{a1['M4_length']['by_route'][r]['p90']} | "
            f"{a0['M4_length']['by_route'][r]['p50']}·{a0['M4_length']['by_route'][r]['p90']} |"
        )
    L.append(f"| M7 표본 GPU-시간 | {a1['M7_cost']['gpu_hours']} | {a0['M7_cost']['gpu_hours']} |")
    L.append(
        f"| M7 전체 어림 GPU-시간 | {a1['M7_cost']['full_gpu_hours']} | {a0['M7_cost']['full_gpu_hours']} |"
    )
    L += [
        "",
        f"M7 단위 = {a1['M7_cost']['unit']}",
        "",
        "## 표에서 정해지는 판정",
        "",
        f"- R2(풀이 — 주 분모): 켬 {t['rules_from_table']['R2']['on']} · 끔 {t['rules_from_table']['R2']['off']} · 하한 0.50 → {'통과' if t['rules_from_table']['R2']['pass'] else '미달'}",
        f"- R3(수율): 켬 {t['rules_from_table']['R3']['on']} ≥ 끔 {t['rules_from_table']['R3']['off']} × 0.9 → {'통과' if t['rules_from_table']['R3']['pass'] else '미달'}",
        f"- M2 켬 > 끔: {t['rules_from_table']['M2_on_gt_off']}",
        "",
        "R1(결함)·R4(짝 선호)는 inspector 판정 뒤 tally 가 냄.",
    ]
    return "\n".join(L) + "\n"


# ═════════════════════════════ sheet(M5 · M6 — inspector 맹검) ═════════════════════════════


def _hid(seed: int, *parts: str) -> str:
    return hashlib.sha256(":".join((f"thsplit:{seed}", *parts)).encode()).hexdigest()


def _evidence(a: Arm, ids: set[str]) -> dict[str, str]:
    """판정자에게 보일 근거 원문 — 2차 프롬프트의 [근거] 와 같은 글(span → turn → lookup → none · 도구 함수 그대로). 자유 글은 없음."""
    p = SelfrwParams.model_validate(a.params)
    L, found = RUN.load("selfrw", p, _out_root(a.d))
    if L is None:
        raise SystemExit(
            "켬 산출의 입력을 다시 읽지 못함: " + "; ".join(x.message for x in found[:3])
        )
    rows = [r for r in RUN.srw_selected(L) if str(r["id"]) in ids]
    out: dict[str, str] = {}
    texts_need: dict[str, set[str]] = {}
    from pmodel_respgen import inputs as IN  # noqa: PLC0415
    from pmodel_respgen import rewrite as R  # noqa: PLC0415

    for r in rows:
        if (
            SR.split_kind(r) == "answer_line"
            and R.spec_of(r) is not None
            and R.evidence_kind(r) == "lookup"
        ):
            doc, uk = R.lookup_key(r)
            texts_need.setdefault(doc, set()).add(uk)
    texts = IN.article_texts(L, texts_need) if texts_need else {}  # type: ignore[arg-type]
    for r in rows:
        if SR.split_kind(r) != "answer_line":
            continue
        kind = R.evidence_kind(r)
        ev = SR.evidence_for(r, texts.get(R.lookup_key(r)) if kind == "lookup" else None)
        out[str(r["id"])] = {
            "turn": "(근거 = 질문 글 안의 지문)",
            "none": "(근거 원문 없음 — 질문·정답만으로 판정)",
        }.get(kind, ev)
    return out


INSTR = """# 응답 결함 판정 — 맹검 세션 {session}(진단 — respgen §34.13 ⑦ M5 · 리뷰 074132Z ①)

당신은 경찰 실무·법령 전문가입니다. 아래 항목마다 **새 응답**을 판정합니다. 응답을 누가·어떤 방식으로 만들었는지는 알 수 없고 추측하지 않습니다.
항목마다 질문(사용자 글) · 정답 · 원 응답(참고 — 이미 있던 응답) · 근거 원문(있을 때) · 새 응답이 있습니다.

## 축(새 응답만 판정 — label: pass | fail | n_a | undecided, fail 이면 새 응답 안 인용 quote 와 이유 reason)
{axes}

## 주장별 원문 대조(claims)
새 응답의 풀이에서 **사실 주장**(조문 번호·요건·기한·주체·판례 요지·수치)을 하나씩 뽑아(quote = 새 응답 안 글 그대로) 근거 원문·질문·정답과 대조합니다:
supported(근거 원문·질문·정답이 뒷받침) | contradicted(그것과 모순) | unverifiable(보인 글만으로 확인할 수 없음 — 결함으로 세지 않고 따로 셈).
주장이 없으면 빈 목록.

## 답(이 꼴의 JSON 하나만 — 다른 글 없이)
{{"items": [{{"hid": "<항목 hid>", "axes": {{"<축>": {{"label": "...", "quote": "...", "reason": "..."}}, ...}}, "claims": [{{"quote": "...", "verdict": "..."}}]}}]}}

{body}
"""

PAIR_INSTR = """# 두 응답 비교 — 맹검 세션 {session}(진단 — respgen §34.13 ⑦ M6)

항목마다 질문 · 정답 · 근거 원문(있을 때)과 두 응답(왼쪽 · 오른쪽 — 순서는 무작위)이 있습니다. **정답을 더 잘 뒷받침하고 결함(사실 오류·근거 없는 단정·
풀이와 답 불일치·숨은 프롬프트 흔적·영어 문장)이 적은 쪽**을 고릅니다. 비슷하면 same. 길이 자체는 기준이 아닙니다.

## 답(이 꼴의 JSON 하나만)
{{"pairs": [{{"pid": "<짝 pid>", "prefer": "left | right | same", "reason": "..."}}]}}

{body}
"""


def _item_md(h: str, it: Mapping[str, Any]) -> str:
    return (f"### 항목 {h}\n\n**질문**\n\n{it['question']}\n\n**정답**: {it['gold']}\n\n**근거 원문**\n\n{it['evidence']}\n\n"
            f"**원 응답(참고)**\n\n{it['original']}\n\n**새 응답(판정 대상)**\n\n{it['new']}\n")  # fmt: skip


def sheet(on: Arm, off: Arm, seed: int, per: int, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows_on, _p = _inputs(on)
    inputs = {str(r["id"]): r for r in rows_on}
    app = {a.name: set(a.applied()) for a in (on, off)}
    evid = _evidence(on, app["on"] | app["off"])
    items: list[tuple[str, dict[str, Any]]] = []
    key: dict[str, Any] = {"seed": seed, "items": {}, "pairs": {}}
    for a in (on, off):
        for rid in sorted(app[a.name]):
            rec, src = a.recs[rid], inputs[rid]
            user, orig = SR.turns(src) or ("", "")
            kind = a.kind(rid)
            gold = (
                SR.answer_ref(orig).line
                if kind == "answer_line"
                else "(서술형 — 원 응답의 사실을 지켜야 함)"
            )
            it = {"question": unicodedata.normalize("NFC", user), "gold": gold, "original": orig, "evidence": evid.get(rid, "(근거 원문 없음 — 서술형)"),
                  "new": rec["messages"][-1]["content"], "kind": kind}  # fmt: skip
            h = _hid(seed, a.name, rid)
            items.append((h, it))
            key["items"][h] = {
                "arm": a.name,
                "id": rid,
                "route": a.out[rid].get("route"),
                "kind": kind,
            }
    items.sort(key=lambda x: x[0])
    hidx = {h: f"h{i + 1:04d}" for i, (h, _it) in enumerate(items)}
    key["items"] = {hidx[h]: v for h, v in key["items"].items()}
    axes_md = "\n".join(f"- `{k}` — {v}" for k, v in DEFECT_AXES.items())
    sess = []
    for s in range(0, len(items), per):
        part = items[s : s + per]
        name = f"m5_s{s // per + 1:03d}"
        body = "\n".join(_item_md(hidx[h], it) for h, it in part)
        (out_dir / f"{name}.md").write_text(
            INSTR.format(session=name, axes=axes_md, body=body), encoding="utf-8"
        )
        sess.append({"session": name, "hids": [hidx[h] for h, _ in part]})
    # M6 — 두 팔 모두 적용된 id 의 짝(좌우 무작위 · 고정 seed)
    both = sorted(app["on"] & app["off"], key=lambda i: _hid(seed, "pair", i))
    rng = random.Random(seed)
    pairs = []
    for j, rid in enumerate(both):
        left_on = rng.random() < 0.5
        pid = f"p{j + 1:04d}"
        src = inputs[rid]
        user, orig = SR.turns(src) or ("", "")
        l, r = (on, off) if left_on else (off, on)
        key["pairs"][pid] = {"id": rid, "left": l.name, "right": r.name}
        pairs.append((pid, {"question": user, "gold": SR.answer_ref(orig).line if on.kind(rid) == "answer_line" else "(서술형)",
                            "evidence": evid.get(rid, "(근거 원문 없음 — 서술형)"),
                            "left": l.recs[rid]["messages"][-1]["content"], "right": r.recs[rid]["messages"][-1]["content"]}))  # fmt: skip
    for s in range(0, len(pairs), per):
        part = pairs[s : s + per]
        name = f"m6_s{s // per + 1:03d}"
        body = "\n".join(f"### 짝 {pid}\n\n**질문**\n\n{x['question']}\n\n**정답**: {x['gold']}\n\n**근거 원문**\n\n{x['evidence']}\n\n"
                         f"**왼쪽**\n\n{x['left']}\n\n**오른쪽**\n\n{x['right']}\n" for pid, x in part)  # fmt: skip
        (out_dir / f"{name}.md").write_text(
            PAIR_INSTR.format(session=name, body=body), encoding="utf-8"
        )
        sess.append({"session": name, "pids": [pid for pid, _ in part]})
    key["sessions"] = sess
    key["axes"] = list(DEFECT_AXES)
    (out_dir / "key.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "items": len(items),
        "pairs": len(pairs),
        "sessions": len(sess),
        "by_arm": {k: len(v) for k, v in app.items()},
    }


# ═════════════════════════════ tally(R1 · R4 — 판정 뒤) ═════════════════════════════


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def cp_interval(k: int, n: int, a: float = 0.05) -> tuple[float | None, float | None]:
    """Clopper–Pearson 정확 구간(이분 탐색 — 표준 라이브러리만)."""
    if n == 0:
        return None, None

    def solve(f: Any) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid):
                lo = mid
            else:
                hi = mid
        return round((lo + hi) / 2, 6)

    low = 0.0 if k == 0 else solve(lambda p: 1 - _binom_cdf(k - 1, n, p) < a / 2)
    high = 1.0 if k == n else solve(lambda p: _binom_cdf(k, n, p) > a / 2)
    return low, high


def tally(
    sheet_dir: Path,
    judged: Iterable[Path],
    table_json: Path | None,
    *,
    defect_margin: float,
    min_pairs: int,
) -> dict[str, Any]:
    key = json.loads((sheet_dir / "key.json").read_text(encoding="utf-8"))
    got_items: dict[str, Any] = {}
    got_pairs: dict[str, Any] = {}
    for p in judged:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        for x in doc.get("items") or []:
            got_items[str(x.get("hid"))] = x
        for x in doc.get("pairs") or []:
            got_pairs[str(x.get("pid"))] = x
    arms: dict[str, Any] = {}
    for arm in ("on", "off"):
        hs = [h for h, v in key["items"].items() if v["arm"] == arm]
        c: Counter[str] = Counter()
        by_route: dict[str, Counter[str]] = {}
        for h in hs:
            v = key["items"][h]
            br = by_route.setdefault(str(v["route"]), Counter())
            br["n"] += 1
            x = got_items.get(h)
            if x is None:
                c["missing"] += 1
                br["missing"] += 1
                continue
            ax = x.get("axes") or {}
            labs = {k: str((ax.get(k) or {}).get("label")) for k in DEFECT_AXES}
            bad_shape = any(
                labs[k] not in LABELS
                for k in DEFECT_AXES
                if not (k == "rationale_decisive" and v["kind"] != "answer_line")
            )
            cl = [str(y.get("verdict")) for y in x.get("claims") or []]
            if bad_shape or any(y not in CLAIM_VERDICTS for y in cl):
                c["form_missing"] += 1
                br["form_missing"] += 1
                continue
            c["judged"] += 1
            br["judged"] += 1
            fails = [k for k in DEFECT_AXES if labs[k] == "fail"]
            contra = sum(1 for y in cl if y == "contradicted")
            defect = bool(fails) or contra > 0
            c["defect"] += int(defect)
            br["defect"] += int(defect)
            for k in fails:
                c[f"axis:{k}"] += 1
            c["claims"] += len(cl)
            c["claims_contradicted"] += contra
            c["claims_unverifiable"] += sum(1 for y in cl if y == "unverifiable")
            c["items_with_unverifiable"] += int(any(y == "unverifiable" for y in cl))
            br["items_with_unverifiable"] += int(any(y == "unverifiable" for y in cl))
            c["undecided_axes"] += sum(1 for k in DEFECT_AXES if labs[k] == "undecided")
        n = c["judged"]
        arms[arm] = {"items": len(hs), "judged": n, "missing": c["missing"], "form_missing": c["form_missing"], "defect": c["defect"],
                     "defect_rate": _share(c["defect"], n), "defect_ci95": cp_interval(c["defect"], n),
                     "axes_fail": {k: c[f"axis:{k}"] for k in DEFECT_AXES},
                     "claims": {"n": c["claims"], "contradicted": c["claims_contradicted"], "unverifiable": c["claims_unverifiable"],
                                "items_with_unverifiable": c["items_with_unverifiable"]},
                     "undecided_axes": c["undecided_axes"],
                     "by_route": {r: dict(v) | {"defect_rate": _share(v["defect"], v["judged"])} for r, v in sorted(by_route.items())}}  # fmt: skip
    on, off = arms["on"], arms["off"]
    r1_pass = (on["defect_rate"] is not None and off["defect_rate"] is not None and on["defect_rate"] <= off["defect_rate"] + defect_margin
               and on["axes_fail"]["prompt_trace"] == 0 and on["axes_fail"]["english_or_marker"] == 0)  # fmt: skip
    w = Counter()
    for pid, v in key["pairs"].items():
        x = got_pairs.get(pid)
        pref = str((x or {}).get("prefer"))
        if pref not in ("left", "right", "same"):
            w["missing"] += 1
            continue
        if pref == "same":
            w["tie"] += 1
        elif (pref == "left") == (v["left"] == "on"):
            w["win"] += 1
        else:
            w["loss"] += 1
    decided = w["win"] + w["loss"]
    sign_p = None
    if decided:
        k = min(w["win"], w["loss"])
        sign_p = round(min(1.0, 2 * _binom_cdf(k, decided, 0.5)), 6)
    r4 = {"pairs": len(key["pairs"]), "win": w["win"], "tie": w["tie"], "loss": w["loss"], "missing": w["missing"],
          "win_share_of_decided": _share(w["win"], decided), "win_share_ci95": cp_interval(w["win"], decided), "sign_test_p": sign_p,
          "min_pairs": min_pairs, "hold": decided < min_pairs, "pass": w["win"] > w["loss"] and decided >= min_pairs}  # fmt: skip
    res: dict[str, Any] = {"R1": {"on": on, "off": off, "margin": defect_margin, "pass": r1_pass,
                                  "note": "결함 = 축 ⓐ~ⓔ·rationale_decisive 가운데 fail 하나 이상 또는 주장 contradicted 하나 이상. unverifiable 주장은 결함 아님 — 팔별로 따로 셈"},
                           "R4": r4}  # fmt: skip
    if table_json is not None:
        t = json.loads(Path(table_json).read_text(encoding="utf-8"))
        rt = t["rules_from_table"]
        r2, r3 = bool(rt["R2"]["pass"]), bool(rt["R3"]["pass"])
        res["R2"], res["R3"] = rt["R2"], rt["R3"]
        if r4["hold"]:
            out = "보류 — 공동 적용 짝이 기준 수보다 적음(R4 판정 불가)"
        elif r1_pass and r2 and r3 and r4["pass"]:
            out = "켬 채택 조건 충족(R1~R4 모두)"
        elif r1_pass and r3 and r4["pass"] and not r2 and rt["M2_on_gt_off"]:
            out = "R2 만 미달·M2 켬 > 끔 — §34.13 ⑤ (나) 후보로 사람에게 올림"
        else:
            out = "끔 유지"
        res["outcome"] = out
    return res


# ═════════════════════════════ 명령 줄 ═════════════════════════════


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="thsplit_compare", description="srt-2 켬/끔 재비교(진단 전용)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("table", "sheet"):
        s = sub.add_parser(name)
        s.add_argument("--on", required=True, type=Path)
        s.add_argument("--on-report", required=True, type=Path)
        s.add_argument("--off", required=True, type=Path)
        s.add_argument("--off-report", required=True, type=Path)
        if name == "table":
            s.add_argument("--out", required=True, type=Path)
        else:
            s.add_argument("--seed", type=int, default=0)
            s.add_argument("--per-session", type=int, default=6)
            s.add_argument("--out-dir", required=True, type=Path)
    t = sub.add_parser("tally")
    t.add_argument("--sheet-dir", required=True, type=Path)
    t.add_argument("--judgements", nargs="+", required=True, type=Path)
    t.add_argument("--table", type=Path)
    t.add_argument(
        "--defect-margin",
        type=float,
        default=0.02,
        help="R1 결함률 차 허용(추천값 2%%p — 사람 확인 대상)",
    )
    t.add_argument(
        "--min-pairs",
        type=int,
        default=30,
        help="R4 판정에 필요한 승·패 짝 수(이보다 적으면 보류 — 추천값, 계약 미정)",
    )
    t.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(list(argv))
    try:
        if a.cmd == "tally":
            res = tally(
                a.sheet_dir,
                a.judgements,
                a.table,
                defect_margin=a.defect_margin,
                min_pairs=a.min_pairs,
            )
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(
                json.dumps(
                    {k: res[k] for k in ("outcome",) if k in res}
                    | {"R1": res["R1"]["pass"], "R4": res["R4"]["pass"]},
                    ensure_ascii=False,
                )
            )
            return 0
        on, off = Arm("on", a.on, a.on_report), Arm("off", a.off, a.off_report)
        if a.cmd == "table":
            res = table(on, off)
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            a.out.with_suffix(".md").write_text(table_md(res), encoding="utf-8")
            print(a.out.with_suffix(".md").read_text(encoding="utf-8"))
            return 0
        print(json.dumps(sheet(on, off, a.seed, a.per_session, a.out_dir), ensure_ascii=False))
        return 0
    except _Stop as e:
        print(f"비교 중단: {e}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, M.ManifestError) as e:
        print(f"입력을 읽지 못함: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
