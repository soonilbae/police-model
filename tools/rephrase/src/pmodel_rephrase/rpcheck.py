# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FC·SCK)
"""다르게쓰기 C1 정리 층 — 판 2.13(D2-0469 ⑤, docs/research/2026-11-14_rephrase-rule-consolidation.md). 다르게쓰기 전용(qagen 과 공유하지 않음).

공용 `factcheck.py`(qagen 에 바이트 같은 사본)의 검사 함수는 **그대로 부르고**, 합치기·기록만 처리는 이 모듈이 한다.
  ① 검사 5쌍 통합(장부 c1 표에서 줄 하나로): boundary_pairs → rp.numbers · proviso → rp.conditions · truncation·joined_words → rp.fluency · qualifiers → rp.hedges
     (합치기 전 갈래는 코드 안의 「부분」 이름으로만 남음 — config `fact_checks` 의 옛 이름은 합친 검사의 별칭, `params.canonical_fact_checks`).
  ② 약한 하위 규칙은 **기록만**(탈락시키지 않고 판정 요약의 「참고(기록만)」 에만): 새 사람 이름(E3)·기대 어체와 다름(fluency c)·한정어 W2~W7(급·대상이 된·오직·최소한·병렬 항목·편집 표지)·개정 이력 표지·항 번호(G7).
  ③ 삭제: 조건 인근·부근(C6)·구조 요약의 소제목 낱말(Q2)·글 끝 끝맺지 못함·이어지다 만 문단(U2·U3, sentcheck.py).
계산(값·세기·표 줄·길이 등)은 factcheck.py 의 함수를 그대로 쓰므로 qagen 이 쓰는 함수의 동작은 바뀌지 않는다."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from . import sentcheck as SCK
from ._vendor.pmodel_gen import factcheck as FC

RPCHECK_VERSION = "rc-1"
CheckResult = FC.CheckResult

#: 합친 뒤 c1 표의 검사 id(factcheck.CHECK_IDS 순서에서 합쳐 사라지는 다섯을 뺌 — 15개)
PARENTS = (
    "rp.numbers",
    "rp.modality",
    "rp.polarity",
    "rp.no_new_entities",
    "rp.law_verbatim",
    "rp.length_ratio",
    "rp.fluency",
    "rp.conditions",
    "rp.table_rows",
    "rp.format_artifacts",
    "rp.hedges",
    "rp.legal_terms",
    "rp.structure_added",
    "rp.broken_chars",
    "rp.structured_keep",
)
#: 합치기 전 부분 이름 → 합친 검사 id (옛 장부의 id 를 읽을 때도 씀)
MERGED_INTO = {
    "rp.boundary_pairs": "rp.numbers",
    "rp.proviso": "rp.conditions",
    "rp.truncation": "rp.fluency",
    "rp.joined_words": "rp.fluency",
    "rp.qualifiers": "rp.hedges",
}
#: 합친 검사의 쉬운 말 이름(판정 요약·되돌림 피드백 줄머리) — 나머지는 factcheck.CHECK_LABEL
LABEL = {
    "rp.numbers": "숫자·수치+경계어",
    "rp.fluency": "한국어 자연스러움(끊김·붙여 쓰기 포함)",
    "rp.conditions": "조건·요건·단서",
    "rp.hedges": "정도어·완곡·한정어",
}
#: 부분 하나의 줄머리(되돌림 피드백 한 줄마다)
PART_LABEL = {
    "rp.boundary_pairs": "수치+경계어",
    "rp.proviso": "단서",
    "rp.truncation": "끊긴 문장",
    "rp.joined_words": "붙여 쓴 비문",
    "rp.qualifiers": "한정어·권장어",
}
#: 판 2.13 — 기대 어체를 따르는지(fluency c)는 탈락시키지 않고 기록만
SOFT_PREFIX = "기록만(탈락시키지 않는 갈래)"
#: 조건 갈래 — 인근·부근(near)은 모든 표본·파일럿에서 0 발동이라 지움(판 2.13)
CONDITION_FAMILIES = tuple(f for f in FC.CONDITION_FAMILIES if f[0] != "near")


def labels() -> dict[str, str]:
    """검사 id → 쉬운 이름(판정 요약용) — 합친 검사의 이름이 우선."""
    return {**FC.CHECK_LABEL, **LABEL}


@dataclass
class Part:
    """합치기 전 갈래 하나의 결과. soft = 탈락시키지 않고 기록만 하는 이유 글."""

    parent: str
    name: str
    res: CheckResult
    soft: list[str] = field(default_factory=list)


# ───────────────────────────── 새로 계산하는 부분(공용 함수의 조각을 조립) ─────────────────────────────


def condition_counts(text: str) -> dict[str, int]:
    t = FC.norm_ws(text)
    return {k: len(FC._COND_RX[k].findall(t)) for k, *_ in CONDITION_FAMILIES}


def condition_diffs(src: str, out: str, *, repeat_cap: int = 1) -> dict[str, tuple[int, int]]:
    a, b = condition_counts(src), condition_counts(out)
    bad: dict[str, tuple[int, int]] = {}
    for k, _p, mode, tol in CONDITION_FAMILIES:
        allowed = a[k] // tol if tol else 0
        if b[k] < a[k] - allowed or (mode == "both" and b[k] > a[k] * repeat_cap):
            bad[k] = (a[k], b[k])
    return bad


def check_conditions(src: str, out: str, *, repeat_cap: int = 1) -> CheckResult:
    a, b = condition_counts(src), condition_counts(out)
    if not any(a.values()) and not any(b.values()):
        return CheckResult("rp.conditions", "skip", "조건 구절 없음")
    bad = condition_diffs(src, out, repeat_cap=repeat_cap)
    if bad:
        return CheckResult(
            "rp.conditions",
            "fail",
            " · ".join(f"{FC.CONDITION_LABEL[k]} 원문 {x}→출력 {y}" for k, (x, y) in bad.items()),
        )
    return CheckResult("rp.conditions", "pass")


def check_entities(src: str, out: str, known_names: Iterable[str]) -> Part:
    """새 조문·새 법령 이름은 탈락, 새 사람 이름(E3)은 기록만."""
    art, law, per = FC._new_entities(src, out, known_names)
    soft = [f"새 사람 이름 {per}"] if per else []
    if art or law:
        res = CheckResult("rp.no_new_entities", "fail", f"새 조문 {art} · 새 법령 이름 {law}")
    else:
        res = CheckResult("rp.no_new_entities", "pass")
    return Part("rp.no_new_entities", "rp.no_new_entities", res, soft)


def check_fluency_core(src: str, out: str, speech_level: str | None) -> Part:
    """a 새 외국 문자 · b 어체 혼용 · d 원문에 없는 문장 반복은 탈락, c 기대 어체와 다름은 기록만(판 2.13)."""
    sig = FC.fluency_signals(src, out, speech_level=speech_level)
    why: list[str] = []
    soft: list[str] = []
    fs = FC.foreign_script(src, out)
    if fs:
        why.append(f"a 외국 문자: {fs}")
    if sig["mixed_level"]:
        why.append(f"b 어체 혼용: 한다체 {sig['handa']} · 합니다체 {sig['hamnida']}")
    if sig["wrong_level"]:
        want = "한다체" if speech_level == "handa" else "합니다체"
        soft.append(
            f"c 기대 어체({want})와 다수가 다름: 한다체 {sig['handa']} · 합니다체 {sig['hamnida']}"
        )
    rep = FC.repeated_sentences(src, out)
    if rep:
        why.append(f"d 반복 문장 {len(rep)}개: {rep[0][:30]!r}")
    if why:
        res = CheckResult("rp.fluency", "fail", " · ".join(why))
    elif sig["classified"] < 2:
        res = CheckResult("rp.fluency", "skip", "분류된 문장이 2 개 미만 — 판단하기엔 짧음")
    else:
        res = CheckResult("rp.fluency", "pass")
    return Part("rp.fluency", "rp.fluency", res, soft)


def check_legal_terms(src: str, out: str, *, legal: bool) -> Part:
    """개정 이력 표지·항 번호 소실(G7)은 기록만, 나머지는 factcheck 그대로."""
    old = FC.check_legal_terms(src, out, legal=legal)
    if not old.failed:
        return Part("rp.legal_terms", "rp.legal_terms", old)
    prob = FC.legal_term_problems(src, out, legal=legal)
    soft = [f"개정 이력 표지·항 번호: {w}" for w in prob["keep"]]
    if not any(v for k, v in prob.items() if k != "keep"):
        return Part("rp.legal_terms", "rp.legal_terms", CheckResult("rp.legal_terms", "pass"), soft)
    parts = [f"{n} 원문 {x}→출력 {y}" for n, x, y in prob["amend"] + prob["terms"]]
    if prob["defined"]:
        parts.append(f"정의·표지된 용어가 출력에 없음 {prob['defined'][:3]}")
    parts += [f"전문 용어 「{n}」 원문 {x}→출력 {y}" for n, x, y in prob["tech"]]
    parts += prob["swap"][:3] + prob["pairs"][:3]
    if prob["proviso"]:
        parts.append(f"「다만」 단서 {prob['proviso'][0]}개가 인용 안에 없음")
    return Part(
        "rp.legal_terms",
        "rp.legal_terms",
        CheckResult("rp.legal_terms", "fail", " · ".join(parts)),
        soft,
    )


def structured_findings(src: str, out: str) -> list[str]:
    """구조 요약 문장 보존(Q1)·단계 표지(Q3)·이력 표지·항 번호(Q4). 소제목 낱말(Q2)은 판 2.13 에서 지움."""
    why: list[str] = []
    r = FC.keep_ratio(src, out)
    if r is not None and r < FC.STRUCTURED_KEEP_MIN:
        why.append(
            f"원문 글자 흐름이 {r:.0%} 만 남음(기준 {FC.STRUCTURED_KEEP_MIN:.0%}) — 문장을 다시 쓴 것으로 봄"
        )
    why += FC.broken_stage_markers(src, out)
    why += FC.mark_problems(src, out)
    return why


def check_structured_keep(src: str, out: str) -> CheckResult:
    why = structured_findings(src, out)
    if why:
        return CheckResult("rp.structured_keep", "fail", " · ".join(why[:4]))
    return CheckResult("rp.structured_keep", "pass")


# ───────────────────────────── 부분 계산 → 합치기 ─────────────────────────────


def run_parts(
    src: str,
    out: str,
    *,
    legal: bool,
    style: str | None,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    known_names: Iterable[str] = (),
    speech_level: str | None = None,
) -> list[Part]:
    """factcheck.run_checks 와 같은 입력으로 부분 결과 전부(합치기 전). 켜고 끔은 `merge` 가 함."""
    rep = legal or style == "structured_summary"
    p: list[Part] = [
        Part("rp.numbers", "rp.numbers", FC.check_numbers(src, out, allow_repeat=rep)),
        Part(
            "rp.numbers",
            "rp.boundary_pairs",
            FC.check_boundary_pairs(src, out, tuple(boundary_terms)),
        ),
        Part("rp.modality", "rp.modality", FC.check_modality(src, out)),
        Part("rp.polarity", "rp.polarity", FC.check_polarity(src, out)),
        Part("rp.conditions", "rp.proviso", FC.check_proviso(src, out)),
        check_entities(src, out, known_names),
        Part(
            "rp.law_verbatim",
            "rp.law_verbatim",
            FC.check_law_verbatim(src, out)
            if legal
            else CheckResult("rp.law_verbatim", "skip", "법령 quoted_explain 아님"),
        ),
        Part("rp.length_ratio", "rp.length_ratio", FC.check_length_ratio(src, out, style)),
        check_fluency_core(src, out, speech_level),
        Part("rp.fluency", "rp.truncation", SCK.check_truncation(src, out)),
        Part("rp.fluency", "rp.joined_words", SCK.check_joined_words(src, out)),
        Part(
            "rp.conditions",
            "rp.conditions",
            check_conditions(src, out, repeat_cap=2 if legal else 1),
        ),
        Part("rp.table_rows", "rp.table_rows", FC.check_table_rows(src, out)),
        Part("rp.format_artifacts", "rp.format_artifacts", FC.check_format_artifacts(src, out)),
        Part("rp.hedges", "rp.hedges", FC.check_hedges(src, out)),
    ]
    hard, soft, has = SCK.qualifier_parts(src, out, style)
    q = (
        CheckResult("rp.qualifiers", "fail", " · ".join(hard))
        if hard
        else CheckResult(
            "rp.qualifiers",
            "pass" if has else "skip",
            "" if has else "한정어·권장어·병렬 항목 없음",
        )
    )
    p.append(Part("rp.hedges", "rp.qualifiers", q, soft))
    p.append(check_legal_terms(src, out, legal=legal))
    p.append(
        Part(
            "rp.structure_added",
            "rp.structure_added",
            CheckResult("rp.structure_added", "skip", "구조 요약 문체는 제목·글머리표를 새로 만듦")
            if style in FC.STRUCTURE_EXEMPT_STYLES
            else FC.check_structure_added(src, out),
        )
    )
    p.append(Part("rp.broken_chars", "rp.broken_chars", FC.check_broken_chars(src, out)))
    p.append(
        Part(
            "rp.structured_keep",
            "rp.structured_keep",
            check_structured_keep(src, out)
            if style == "structured_summary"
            else CheckResult("rp.structured_keep", "skip", "구조 요약 문체만"),
        )
    )
    return p


def merge(
    parts: Sequence[Part], on: Iterable[str], *, boundary_on: bool = True
) -> list[CheckResult]:
    """부분들을 검사 id 별로 합친다 — 하나라도 탈락이면 탈락(이유는 이어 붙임), 켜지 않은 검사·부분은 기록만(skip + 「기록만(config 에서 끔)」),
    탈락시키지 않는 갈래의 이유(soft)는 「기록만(탈락시키지 않는 갈래)」 로 붙음. 켜진 부분 중 하나라도 pass 면 pass, 전부 skip 이면 skip."""
    on_set = set(on)
    by: dict[str, list[Part]] = {}
    for x in parts:
        by.setdefault(x.parent, []).append(x)
    out: list[CheckResult] = []
    for pid in PARENTS:
        ps = by.get(pid, [])
        enabled = pid in on_set
        hard: list[str] = []
        off_fail: list[str] = []
        soft: list[str] = []
        statuses: list[str] = []
        for x in ps:
            off = (not enabled) or (x.name == "rp.boundary_pairs" and not boundary_on)
            if off:
                if x.res.failed:
                    off_fail.append(x.res.detail)
                statuses.append("skip")
            else:
                statuses.append(x.res.status)
                if x.res.failed:
                    hard.append(x.res.detail)
            soft += x.soft
        if hard:
            out.append(CheckResult(pid, "fail", " · ".join(hard)))
            continue
        status = "pass" if "pass" in statuses else "skip"
        notes: list[str] = []
        if off_fail:
            notes.append("기록만(config 에서 끔): " + " · ".join(off_fail))
        if soft:
            notes.append(f"{SOFT_PREFIX}: " + " · ".join(soft))
        if notes:
            # 한 줄 detail — 맨 앞이 「기록만」 이어야 c1_of 가 판정 요약의 참고로 올림
            out.append(CheckResult(pid, status, " / ".join(notes)))
        else:
            out.append(CheckResult(pid, status, "config 에서 끔" if not enabled else ""))
    return out


def run(
    src: str,
    out: str,
    *,
    legal: bool,
    style: str | None,
    on: Iterable[str],
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    boundary_on: bool = True,
    known_names: Iterable[str] = (),
    speech_level: str | None = None,
) -> list[CheckResult]:
    """C1 결정적 사실 보존 검사 전체(합친 뒤 15개). 반환 순서 = PARENTS."""
    return merge(
        run_parts(
            src,
            out,
            legal=legal,
            style=style,
            boundary_terms=boundary_terms,
            known_names=known_names,
            speech_level=speech_level,
        ),
        on,
        boundary_on=boundary_on,
    )


# ───────────────────────────── 되돌림 설명 ─────────────────────────────

_MAX_ITEMS = 8
_MAX_CHARS = 1500
_LINE_MAX = FC.LINE_MAX


def _explain_part(
    name: str,
    src: str,
    out: str,
    *,
    style: str | None,
    boundary_terms: Iterable[str],
    known_names: Iterable[str],
    speech_level: str | None,
) -> list[str]:
    """부분 하나의 쉬운 말 줄 — 탈락시키지 않는 갈래의 줄은 뺌(factcheck.explain_failure 줄에서 걸러냄)."""
    if name in (SCK.CHECK_TRUNC, SCK.CHECK_JOIN, SCK.CHECK_QUAL):
        return SCK.explain(name, src, out, style)
    if name == "rp.structured_keep":
        return [
            f"초안: {w} — 구조 요약은 원문 문장을 그대로 두고 소제목 아래로 묶거나 순서만 바꿉니다(문장을 다시 쓰지 않고, 개정 이력 표지·항 번호·단계 표지는 지우지 않습니다)"
            for w in structured_findings(src, out)[:4]
        ]
    lines = FC.explain_failure(
        name,
        src,
        out,
        style=style,
        boundary_terms=boundary_terms,
        known_names=known_names,
        speech_level=speech_level,
    )
    if name == "rp.fluency":
        return [x for x in lines if not x.startswith("기대 어체는")]
    if name == "rp.conditions":
        near = FC.CONDITION_LABEL["near"]
        return [x for x in lines if near not in x]
    if name == "rp.no_new_entities":
        return [x for x in lines if "원문에 없는 사람 이름" not in x]
    if name == "rp.legal_terms":
        return [x for x in lines if not x.endswith("풀이·인용에 그대로 남기십시오")]
    return lines


def explain_failures(
    failed: Iterable[Mapping[str, object]],
    src: str,
    out: str,
    *,
    legal: bool,
    style: str | None,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    boundary_on: bool = True,
    known_names: Iterable[str] = (),
    speech_level: str | None = None,
) -> list[str]:
    """탈락한 (합친) 검사들을 위치·고칠 방향이 있는 줄 목록으로(≤ 8줄·≤ 1,500자, 검사·부분마다 번갈아). 합친 검사는 탈락한 부분마다 줄머리를 따로 붙임."""
    ids = [str(f["check"]) for f in failed]
    boundary_terms = tuple(boundary_terms)
    known_names = tuple(known_names)
    parts = run_parts(
        src,
        out,
        legal=legal,
        style=style,
        boundary_terms=boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
        known_names=known_names,
        speech_level=speech_level,
    )
    per: list[list[str]] = []
    for pid in ids:
        if (
            pid not in PARENTS
        ):  # 합친 검사가 아닌 id(평가 보존 문장 등 — 합치기 전 옛 id 도 여기로) — factcheck 설명 그대로
            lines = FC.explain_failure(
                pid,
                src,
                out,
                style=style,
                boundary_terms=boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
                known_names=known_names,
                speech_level=speech_level,
            ) or [str(next((f.get("detail") for f in failed if f["check"] == pid), ""))]
            per.append(
                [f"[{FC.CHECK_LABEL.get(pid, pid)}] {FC._cut(t, _LINE_MAX)}" for t in lines if t]
            )
            continue
        for x in parts:
            if x.parent != pid or not x.res.failed:
                continue
            if x.name == "rp.boundary_pairs" and not boundary_on:
                continue
            lab = PART_LABEL.get(x.name) or FC.CHECK_LABEL.get(x.name, x.name)
            lines = _explain_part(
                x.name,
                src,
                out,
                style=style,
                boundary_terms=boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
                known_names=known_names,
                speech_level=speech_level,
            ) or [x.res.detail]
            per.append([f"[{lab}] {FC._cut(t, _LINE_MAX)}" for t in lines if t])
    total = sum(len(x) for x in per)
    picked: list[str] = []
    i = 0
    while len(picked) < _MAX_ITEMS and any(i < len(x) for x in per):
        for lines in per:
            if i < len(lines) and len(picked) < _MAX_ITEMS:
                picked.append(lines[i])
        i += 1
    shown: list[str] = []
    used = 0
    for ln in picked:
        if used + len(ln) > _MAX_CHARS and shown:
            break
        shown.append(ln)
        used += len(ln) + 1
    if total > len(shown):
        shown.append(f"(그 밖에 같은 종류의 문제가 {total - len(shown)}건 더 있습니다)")
    return shown


def checks_digest_part() -> str:
    """검사기 판 지문에 더할 글(단위 장부 머리 checker_version) — 정리 층 판·합치기 표·sentcheck 지문."""
    raw = "|".join(
        [
            RPCHECK_VERSION,
            SCK.SENTCHECK_VERSION,
            str(PARENTS),
            str(sorted(MERGED_INTO.items())),
            str(CONDITION_FAMILIES),
            SCK.checks_digest_part(),
        ]
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:12]
