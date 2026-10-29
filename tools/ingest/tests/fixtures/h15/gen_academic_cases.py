# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001, E501 — 생성기 출력·한글 문장
"""개발 시험 기대 출력 생성기 — 메타데이터 등급 규칙(academic_rules)이 원 스크립트와 같은지(H15, docs/tools/ingest.md §13.4 ⑤).

결정적 의사난수(seed 고정)로 메타데이터 행 N 개를 짓는다 — 원 낱말 목록의 강한·약한·법 닻 낱말, 부정 문맥, 분야·법학 학술지 이름,
분류(부정 분류·법학·그 밖), core 학술지, 영어 낱말, 빈 값을 섞어 tier() 의 갈래를 넓게 밟게 한다. 행마다 원 스크립트
(h15_orig_rules — lexicon.meta_score·s4_relevance.tier, 본문 없음)로 (등급, 사유, meta_score, 주 분야)를 계산해
academic_rules_cases.json 에 적는다. 시험은 ① 원 스크립트가 지금도 같은 값을 내는지 ② 제품이 같은 값을 내는지 본다.

실행: uv run --offline python tools/ingest/tests/fixtures/h15/gen_academic_cases.py
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[1]
OUT = HERE / "academic_rules_cases.json"
SEED = 20261027
N = 1500
sys.path.insert(0, str(TESTS))

import h15_orig_rules as O  # noqa: E402

STRONG_KO = [
    "경찰",
    "치안",
    "범죄학",
    "형사 정책",
    "사이버범죄",
    "보이스피싱",
    "피의자",
    "교도소",
    "보호관찰",
    "재범",
    "성폭력",
    "가정폭력",
    "스토킹",
    "아동학대",
    "마약",
    "검찰",
    "범죄 예방",
    "셉테드",
    "프로파일링",
    "성매매",
    "112 신고",
]
LAW_KO = ["형법", "공소", "피고인", "양형", "사기죄", "구성요건", "형사책임", "살인죄", "형벌"]
WEAK_KO = [
    "처벌",
    "피해자",
    "가해자",
    "범죄",
    "112",
    "수사",
    "테러",
    "해킹",
    "랜섬웨어",
    "딥페이크",
    "부검",
    "체포",
    "절도",
    "사회 안전",
    "교정",
    "고소",
]
FORENSIC = [
    "법의학",
    "부검 소견",
    "잠재 지문",
    "과학수사",
    "거짓말 탐지",
    "forensic",
    "autopsy",
    "fingerprint",
]
EN = [
    "police",
    "crime",
    "criminal justice",
    "offenders",
    "victims",
    "prosecution",
    "forensic",
    "justice",
    "evidence",
    "courts",
    "security",
    "violence",
    "terrorism",
    "fraud",
    "sentencing",
    "probation",
    "cybercrime",
]
NEG = [
    "환자",
    "임상",
    "호텔 관광",
    "소설 작품",
    "치아 교정 치료",
    "응력 용접",
    "주가 회계",
    "작물 토양",
    "침수 홍수",
    "어휘 문법",
    "고분 토기",
    "안테나 calibration",
    "patients clinical",
    "hotel tourism",
]
FILLER = [
    "연구",
    "분석",
    "실태",
    "제도 개선",
    "에 관한 고찰",
    "비교",
    "정책",
    "영향 요인",
    "모형",
    "사례",
    "the study of",
    "analysis",
]
JOURNALS = [
    "한국경찰학회보",
    "형사정책연구",
    "교정연구",
    "한국공안행정학회보",
    "법학논총",
    "법과 사회",
    "Journal of Law and Policy",
    "Criminal Justice Review",
    "한국행정학보",
    "대한치과학회지",
    "관광학연구",
    "정보보호학회논문지",
    "사회과학연구",
    "한국문학연구",
]
CATEGORIES = [
    "",
    "법학",
    "행정학",
    "사회학",
    "심리과학",
    "문학",
    "치의학",
    "관광학",
    "고고학",
    "컴퓨터학",
    "경제학",
    "교육학",
]
DOMAIN_KEYS = list(O.taxonomy_labels())


def phrase(rng: random.Random, k: int, sparse: bool = False) -> str:
    pools = (
        [WEAK_KO, FILLER, FILLER, FILLER, NEG, LAW_KO]
        if sparse
        else [STRONG_KO, LAW_KO, WEAK_KO, FORENSIC, EN, NEG, FILLER, FILLER]
    )
    words = []
    for _ in range(k):
        pool = rng.choice(pools)
        words.append(rng.choice(pool))
    return " ".join(words)


def make_row(rng: random.Random, i: int) -> dict:
    # 절반은 성긴 행(약한 닻·법 닻·채움말 1~2개) — C·약한 갈래(weak_signal·law_marginal·core_journal_weak_signal 등)를 밟게
    sp = rng.random() < 0.5
    title = phrase(rng, rng.randint(1, 2) if sp else rng.randint(1, 4), sp)
    title_en = phrase(rng, rng.randint(0, 2), sp) if rng.random() < 0.4 else ""
    ab_len = rng.choice([0, 0, 2, 4] if sp else [0, 3, 6, 10])
    abstract = phrase(rng, ab_len, sp) if ab_len else ""
    abstract_en = phrase(rng, rng.randint(1, 4), sp) if rng.random() < 0.25 else ""
    kw_pool = (
        (WEAK_KO + FILLER + LAW_KO) if sp else (STRONG_KO + LAW_KO + WEAK_KO + EN + NEG + FILLER)
    )
    kw = [rng.choice(kw_pool) for _ in range(rng.randint(0, 2 if sp else 4))]
    meta = {
        "title_en": title_en,
        "abstract": abstract,
        "abstract_en": abstract_en,
        "category": rng.choice(CATEGORIES),
    }
    # keywords 는 목록(대부분) 또는 문자열(원천에 섞여 있을 수 있는 꼴)·없음
    r = rng.random()
    if r < 0.8:
        meta["keywords"] = kw
    elif r < 0.9:
        meta["keywords"] = " ; ".join(kw)
    nd = rng.choice([0, 0, 1, 2, 3])
    keys = rng.sample(DOMAIN_KEYS, nd)
    domains = {k: float(rng.choice([1, 2, 3, 3, 5])) for k in keys}  # 같은 점수 → JSON 순서 앞
    return {
        "case": i,
        "title": title if rng.random() > 0.02 else None,
        "journal": rng.choice(JOURNALS) if rng.random() > 0.05 else None,
        "journal_tier": rng.choice(["", "", "", "core", "general", None]),
        "meta": json.dumps(meta, ensure_ascii=False),
        "domains": json.dumps(domains, ensure_ascii=False) if rng.random() > 0.05 else None,
    }


def compute(row: dict) -> dict:
    f = O.fields_from_record(
        row["title"], row["journal"], row["journal_tier"], row["meta"], row["domains"]
    )
    t, why = O.tier(f)
    return {
        "tier": t,
        "reason": why,
        "meta_score": list(O.meta_score(f)),
        "primary_domain": O.primary_domain(row["domains"]),
    }


def main() -> int:
    rng = random.Random(SEED)
    cases = []
    for i in range(N):
        row = make_row(rng, i)
        cases.append({**row, "expect": compute(row)})
    tiers = Counter(c["expect"]["tier"] for c in cases)
    reasons = Counter(c["expect"]["reason"] for c in cases)
    doc = {
        "seed": SEED,
        "n": N,
        "originals": [p.relative_to(O.ROOT).as_posix() for p in O.ORIGINALS],
        "tier_counts": dict(sorted(tiers.items())),
        "reason_counts": dict(sorted(reasons.items())),
        "cases": cases,
    }
    head = json.dumps(
        {k: v for k, v in doc.items() if k != "cases"}, ensure_ascii=False, sort_keys=True
    )[:-1]
    body = ",\n".join(json.dumps(c, ensure_ascii=False, sort_keys=True) for c in cases)
    OUT.write_text(
        f'{head}, "cases": [\n{body}\n]}}\n', encoding="utf-8"
    )  # 한 줄에 한 행(검토·diff 용)
    print(f"썼음 {OUT}: 등급 {dict(tiers)}, 사유 {len(reasons)}가지")
    print(dict(reasons))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
