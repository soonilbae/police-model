# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0912, PLR0915 — 모듈 한 글자 별칭(F·M·I·I3), 묶음 셈을 한 함수에서
"""명령 `insp-tally`(respgen.md §35.36 ⑧ 3 — 구현 회차 R-qv3 · CPU · 결정적 · 읽기만).

판정 반입 `qgen_inspection`(판 3 — `qg-insp-3`) 여럿 → 같은 용도 · 같은 검증 규칙 판 · 같은 권한 표 판 · 같은 끝점 계열 · 같은 판정자 판(판정 모델 + 지시서 sha — 장부 D2-1290 ⑧)끼리 첫 판독 혼동행렬을
가중 합산(층 가중 셈은 샤드마다 모집단 추정이라 더할 수 있음) → `tally.json{groups{…: {by_check{…, authority_suggestion}, filter_quality, sensitivity, alarm}},
change_points}`. 제안(keep | promote | demote | insufficient)은 보고일 뿐 설정을 바꾸지 않음(D2-0048) — 권한 표 새 판은 사람·조율자가 §35.36 ②⑥ · ②′ 규칙(D2-1276 (나))으로.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import insp as I
from . import insp3 as I3
from . import qvaxes as AX
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import COMMAND_FIELDS, InspTallyParams, body_params

CMD = "insp-tally"
ROLE, TYPE = "insp_tally", "qgen_insp_tally"
RULE = "qg-insp-tally-1"
FILES = ("tally.json",)
POSTCHECKS = ("tally.shape", "tally.recheck", "respgen.no_absolute_paths")
MEASURES = (
    "respgen.inspect.tally",
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
    "respgen.sample",
    "respgen.extrapolated_full",
)
CACHE_IGNORE = ("log_level",)
SUGGESTIONS = ("keep", "promote", "demote", "insufficient")
#: 보고만 검증 축 가운데 탈락 사유 닫힌 목록(types qv_drop_reason)에 자리가 없는 것(qvaxes.PROMOTABLE_V3 밖 — 출처 특정·질문 결정성) — 승격 제안 대신 이 사유로
#: insufficient(감사 QF1 · 장부 D2-1290 ①: qverify 시작 전 검사 params.filter_table 이 그 축의 탈락 권한을 거부하므로 승격 제안은 실행 불가)
NO_DROP_REASON = "탈락 사유 닫힌 목록에 자리 없음 — 계약 보완 전"


def _fail(item: str, msg: str, err: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, err, msg)


def validate(raw: Mapping[str, Any]) -> tuple[InspTallyParams | None, list[F.Finding]]:
    other = sorted(set(raw) - COMMAND_FIELDS[CMD])
    if other:
        return None, [
            F.Finding(
                "params.command_fit",
                "param_invalid",
                f"명령 {CMD} 은 파라미터 {other} 를 받지 않습니다",
            )
        ]
    try:
        return InspTallyParams.model_validate(dict(raw)), []
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            )
        ]


def load(
    p: InspTallyParams, out: Path
) -> tuple[list[tuple[F.Input, dict[str, Any]]] | None, list[F.Finding]]:
    f: list[F.Finding] = []
    got: list[tuple[F.Input, dict[str, Any]]] = []
    seen: set[str] = set()
    for i, ref in enumerate(p.inspections):
        try:
            inp = F.load_input(
                out,
                f"inspections[{i}]",
                ref.model_dump(),
                expect_type="qgen_inspection",
                consumer_is_sample=False,
            )
        except F.Fail as e:
            f.extend(e.findings)
            continue
        if inp.content_id in seen:
            f.append(
                F.Finding(
                    "inputs.tally_unique",
                    "input_invalid",
                    f"같은 반입 {inp.content_id[:24]}… 이 두 번 있습니다",
                )
            )
        seen.add(inp.content_id)
        try:
            doc = F.read_json(inp.dir / "inspection.json")
        except (OSError, ValueError) as e:
            f.append(
                F.Finding(
                    "inputs.types",
                    "input_invalid",
                    f"반입 {inp.name} 의 inspection.json 을 읽지 못합니다: {e}",
                )
            )
            continue
        if doc.get("rule") != I3.RULE:
            f.append(F.Finding("inputs.tally_rule", "input_invalid",
                               f"반입 {inp.name} 의 규칙 {doc.get('rule')!r} — insp-tally 는 판 3(qg-insp-3) 반입만 묶습니다(판 1·2 반입에는 검사 단위 행렬·두 관점 칸이 없음)"))  # fmt: skip
            continue
        got.append((inp, doc))
    return (None if f else got), f


def precheck(raw: Mapping[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw)
    if p is None:
        return f
    _g, lf = load(p, Path(out))
    f += lf
    for why in F.revoked_problems(Path(out), [r.content_id for r in p.inspections]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def _fr(x: Any) -> Fraction:
    return Fraction(str(x)) if x is not None else Fraction(0)


def judge_of(doc: Mapping[str, Any]) -> tuple[str, str]:
    """판정자 판(장부 D2-1290 ⑧ — 감사 QF13) = (판정 모델, 판정자 지시서 sha256 앞 12). 반입이 지시서를 남기지 않았으면 「-」."""
    j = doc.get("judge") or {}
    inst = j.get("instructions") or {}
    return str(j.get("model") or "-"), str(inst.get("sha256") or "-")[:12]


def group_of(doc: Mapping[str, Any]) -> str:
    vp = doc.get("verify_pack") or {}
    ft = vp.get("filter_table") or {}
    jm, js = judge_of(doc)
    return f"{doc.get('mode')}|{vp.get('verify_rule') or '-'}|{ft.get('name') or '-'}|{doc.get('endpoint_model') or '-'}|{jm}|{js}"


def tally(
    docs: Sequence[tuple[str, Mapping[str, Any]]],
    *,
    sensitivity_min: float | None,
    targets: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """docs = [(content_id, inspection.json)] — 받은 차례 그대로(변경점은 그 차례로 셈)."""
    groups: dict[str, dict[str, Any]] = {}
    for cid, doc in docs:
        g = groups.setdefault(group_of(doc), {"inspections": [], "docs": []})
        g["inspections"].append(cid)
        g["docs"].append(doc)
    out_groups: dict[str, Any] = {}
    for gk in sorted(groups):
        ds = groups[gk]["docs"]
        mode = str(ds[0].get("mode"))
        # 자기 일치(축별 · 반복 판독 쌍 합산)
        sa: dict[str, list[int]] = {}
        for d in ds:
            for ax, v in (d.get("self_agreement") or {}).get("by_axis", {}).items():
                x = sa.setdefault(ax, [0, 0])
                x[0] += int(v.get("n") or 0)
                x[1] += int(v.get("agree") or 0)
        sa_share = {ax: (round(a / n, 6) if n else None) for ax, (n, a) in sorted(sa.items())}
        # 민감도(판정자 행 — 유효 분모 합산)
        eff = sum(
            int(
                ((d.get("sensitivity") or {}).get("rows") or {})
                .get("inspector", {})
                .get("effective")
                or 0
            )
            for d in ds
        )
        det = sum(
            int(
                ((d.get("sensitivity") or {}).get("rows") or {})
                .get("inspector", {})
                .get("detected")
                or 0
            )
            for d in ds
        )
        rate = round(det / eff, 6) if eff else None
        lb = I3.exact_lower(det, eff)
        # 사람 결정 D2-1283 ② — 같은 판정판 누적 단측 95% 정확 이항 하한 ≥ 기준 = 「기준 충족」 · 묶음별 관측 < 기준 = 경보 · 유효 분모 0 = 미정
        sens_ok = sensitivity_min is not None and lb is not None and lb >= sensitivity_min
        sens_grade = ("UNDECIDED" if not eff or sensitivity_min is None else "MEASURED" if sens_ok else
                      "LOW" if rate is not None and rate < sensitivity_min else "UNDECIDED")  # fmt: skip
        sens_alarm = [str(cid) for cid, d in zip(groups[gk]["inspections"], ds, strict=True)
                      if sensitivity_min is not None and (((d.get("sensitivity") or {}).get("rows") or {}).get("inspector") or {}).get("rate") is not None
                      and d["sensitivity"]["rows"]["inspector"]["rate"] < sensitivity_min]  # fmt: skip
        # 두 관점(층 가중 네 칸 합산)
        fq_w = [Fraction(0)] * 4
        fq_s = [0] * 4
        for d in ds:
            c = (d.get("filter_quality") or {}).get("counts") or {}
            for j, k in enumerate("abcd"):
                fq_w[j] += _fr((c.get("weighted") or {}).get(k))
                fq_s[j] += int((c.get("sample") or {}).get(k) or 0)
        fq = {
            "counts": {
                "weighted": {k: I3._r(fq_w[j]) for j, k in enumerate("abcd")},
                "sample": {k: fq_s[j] for j, k in enumerate("abcd")},
            },  # noqa: SLF001
            "weighted": I3._views(*fq_w),
            "sample": I3._views(*(Fraction(x) for x in fq_s)),
        }  # noqa: SLF001
        tg = I3._target(targets, mode)  # noqa: SLF001
        vv = fq["weighted"]["valid_view"]
        ra = I3.residual_alarm(vv, tg)
        alarm = (
            None
            if ra is None
            else (
                [
                    f"잔존 결함률 {ra['residual_defect']} > 경보선 {ra['residual_max']}(사람 결정 D2-1283 ①)"
                ]
                if ra["alarm"]
                else []
            )
        )
        # 검사 단위
        names = sorted({k for d in ds for k in (d.get("by_check") or {})})
        bc: dict[str, Any] = {}
        for chk in names:
            w = [Fraction(0)] * 4
            sm = [0] * 4
            ax = auth = None
            for d in ds:
                x = (d.get("by_check") or {}).get(chk)
                if not x:
                    continue
                ax, auth = x.get("axis"), auth or x.get("authority")
                for j, k in enumerate("abcd"):
                    w[j] += _fr(x["counts"]["weighted"].get(k))
                    sm[j] += int(x["counts"]["sample"].get(k) or 0)
            views = I3._views(*w)  # noqa: SLF001
            hits = sm[0] + sm[2]
            prec = views["defect_view"]["precision"]
            s_ax = sa_share.get(str(ax))
            change_ok = any(
                (
                    (((d.get("change") or {}).get("variants") or {}).get(chk) or {}).get("adopt")
                    or {}
                ).get("ok")
                is True
                for d in ds
            )
            why: list[str] = []
            if hits < I3.AUTH_MIN_HITS:
                why.append(f"적중 {hits} < {I3.AUTH_MIN_HITS}")
            if s_ax is None or s_ax < I.SELF_AGREE_MIN_V1:
                why.append(
                    f"축 {ax} 자기 일치 {s_ax} < {I.SELF_AGREE_MIN_V1}"
                    if s_ax is not None
                    else f"축 {ax} 자기 일치 미측정"
                )
            if not sens_ok:
                why.append(
                    f"심은 결함 누적 탐지율 {rate}(단측 95% 하한 {lb}) — 기준 {sensitivity_min} 미충족·미정"
                )
            no_reason = (
                auth == "report_only" and chk.startswith("qv.axis.") and chk not in AX.PROMOTABLE_V3
            )
            if why:
                sug = "insufficient"
                if no_reason:
                    why.append(NO_DROP_REASON)
            elif (
                no_reason
            ):  # 승격할 길이 없음 — 정밀도가 낮으면 그대로 두라는 뜻(keep), 높으면 「계약 보완 전」
                sug, why = (
                    ("insufficient", [NO_DROP_REASON])
                    if prec is not None and prec >= I3.CHANGE_MIN
                    else ("keep", [])
                )
            elif auth == "report_only":
                if prec is not None and prec >= I3.CHANGE_MIN and change_ok:
                    sug = "promote"
                elif prec is not None and prec >= I3.CHANGE_MIN:
                    sug, why = (
                        "insufficient",
                        [
                            "정밀도는 문턱 이상이나 짝 대조(기존판 반복·신규판 · 새 보류·새 통과 맹검 판독) 채택 조건을 갖춘 반입이 없음(D2-1276 (나))"
                        ],
                    )
                else:
                    sug = "keep"
            elif auth == "drop":
                sug = "demote" if prec is not None and prec < I3.CHANGE_MIN else "keep"
            else:
                sug = "keep"
            bc[chk] = {"axis": ax, "authority": auth, "counts": {"weighted": {k: I3._r(w[j]) for j, k in enumerate("abcd")}, "sample": {k: sm[j] for j, k in enumerate("abcd")}},  # noqa: SLF001
                       **views, "hits": hits, "self_agreement": s_ax, "change_adopted": change_ok, "authority_suggestion": sug, "why": why}  # fmt: skip
        j0 = ds[0].get("judge") or {}
        out_groups[gk] = {"mode": mode, "inspections": list(groups[gk]["inspections"]), "self_agreement": sa_share,
                          "judge": {"model": j0.get("model"), "instructions_sha256": (j0.get("instructions") or {}).get("sha256")},
                          "sensitivity": {"effective": eff, "detected": det, "rate": rate, "lower95": lb, "min": sensitivity_min, "grade": sens_grade, "alarm_inspections": sens_alarm},
                          "filter_quality": {**fq, "targets": tg, "residual_alarm": ra, "first_table": I3.first_table(fq["counts"])}, "alarm": alarm, "by_check": bc}  # fmt: skip
    cps = []
    prev = None
    for i, (cid, doc) in enumerate(docs):
        cur = {
            "verify_pack": doc.get("verify_pack"),
            "endpoint_model": doc.get("endpoint_model"),
            "mode": doc.get("mode"),
            "judge": list(judge_of(doc)),
        }
        if prev is not None and I.canon(cur) != I.canon(prev):
            cps.append(
                {
                    "index": i,
                    "content_id": cid,
                    "changed": sorted(k for k in cur if I.canon(cur[k]) != I.canon(prev[k])),
                }
            )
        prev = cur
    return {"rule": RULE, "inputs": [cid for cid, _d in docs], "groups": out_groups, "change_points": cps,
            "suggestion_rule": "keep | promote | demote | insufficient — 보고일 뿐 설정을 바꾸지 않음(D2-0048) · 승격 = 적중 ≥ 20 · 축 자기 일치 ≥ 0.80 · 탐지율 ≥ 하한 · 탐지 정밀도 ≥ 0.5 · 짝 대조 채택 · 강등 = 탈락 권한 검사의 정밀도 < 0.5 · 탈락 사유 닫힌 목록에 자리 없는 보고만 축(qvaxes.PROMOTABLE_V3 밖 qv.axis.*)은 승격 대신 insufficient(계약 보완 전)",
            "group_rule": "용도 | 검증 규칙 판 | 권한 표 판 | 끝점 모델 | 판정 모델 | 판정자 지시서 sha256 앞 12(없으면 -) — 끝점·판·판정자 판이 바뀐 반입은 다른 묶음(같은 계열 누적은 짝 보정 뒤 — §35.36 ⑦ 4)"}  # fmt: skip


def run_insp_tally(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = InspTallyParams.model_validate(raw)
    got, found = load(p, out)
    if got is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE: None, **(bundle.get("outputs") or {})}
    name = str(names.get(ROLE) or f"{got[0][0].name}-tally")
    body = F.resolved_body(role=ROLE, command=CMD, params=body_params(p), cache_ignore=CACHE_IGNORE)
    parents = [{"role": "inspections", "content_id": inp.content_id} for inp, _d in got]
    key = F.derivation_key(body, parents)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    tg = p.filter_targets.model_dump(mode="json") if p.filter_targets is not None else None
    doc = tally(
        [(inp.content_id, d) for inp, d in got], sensitivity_min=p.sensitivity_min, targets=tg
    )
    meas: dict[str, Any] = dict.fromkeys(list(MEASURES_MEANING.get("names", {})))
    meas["respgen.inspect.tally"] = {"rule": RULE, "inputs": len(got), "groups": {k: {"inspections": len(v["inspections"]), "alarm": v["alarm"],
                                     "suggestions": {s: sum(1 for x in v["by_check"].values() if x["authority_suggestion"] == s) for s in SUGGESTIONS}}
                                     for k, v in doc["groups"].items()}, "change_points": len(doc["change_points"])}  # fmt: skip
    meas.update(
        F.sample_measures(
            prefix="respgen", sample=None, inputs=[], by="반입", memory_rule="streaming", t0=t0
        )
    )
    oc = F.Outcome(
        role=ROLE, type_=TYPE, name=name, body=body, parents=parents, rights=F.rights_min([inp.manifest for inp, _d in got]),
        write=lambda d: F.write_json(d / "tally.json", doc), postcheck=lambda d: postcheck_dir(d, Path(out)), key=key,
    )  # fmt: skip
    final = F.commit(out, oc, measures=meas, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command=CMD,
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_insp_tally — tally.shape(계약 밖 파일 없음 · 칸 · 제안 닫힌 값) · tally.recheck(입력 반입을 다시 읽어 같은 셈)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    known = (
        *FILES,
        M.MANIFEST_NAME,
        M.RESOLVED_CONFIG_NAME,
        M.MEASURES_NAME,
        M.LOGS_DIR,
        M.RUN_CONTEXT_NAME,
    )
    extra = sorted(x.name for x in d.iterdir() if x.name not in known)
    if extra:
        f.append(_fail("tally.shape", f"계약 밖 파일 {extra}"))
    try:
        doc = F.read_json(d / "tally.json")
    except (OSError, ValueError) as e:
        return [_fail("tally.shape", f"tally.json 을 읽지 못합니다: {e}")] + F.common_postcheck(
            d, MEASURES
        )
    miss = [k for k in ("rule", "inputs", "groups", "change_points") if k not in doc]
    if miss:
        f.append(_fail("tally.shape", f"tally.json 에 없는 칸 {miss}"))
    bad = sorted(
        {
            x.get("authority_suggestion")
            for g in (doc.get("groups") or {}).values()
            for x in (g.get("by_check") or {}).values()
        }
        - set(SUGGESTIONS)
    )
    if bad:
        f.append(_fail("tally.shape", f"authority_suggestion 이 닫힌 값 {SUGGESTIONS} 밖: {bad}"))
    try:
        p = InspTallyParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
        got, lf = load(p, out)
        if got is None:
            f.append(
                _fail(
                    "tally.recheck",
                    "입력 반입을 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3]),
                )
            )
        else:
            tg = p.filter_targets.model_dump(mode="json") if p.filter_targets is not None else None
            again = tally(
                [(inp.content_id, dd) for inp, dd in got],
                sensitivity_min=p.sensitivity_min,
                targets=tg,
            )
            if I.canon(again) != I.canon(doc):
                f.append(
                    _fail("tally.recheck", "입력 반입으로 다시 셈한 tally.json 이 산출과 다릅니다")
                )
    except (OSError, ValueError, KeyError, M.ManifestError, ValidationError) as e:
        f.append(_fail("tally.recheck", f"다시 셈하지 못합니다: {e}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_fail("respgen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURES)
