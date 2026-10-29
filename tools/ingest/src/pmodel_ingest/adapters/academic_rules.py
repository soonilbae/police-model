"""학술 논문 메타데이터 관련성 규칙 — meta_score·tier·primary_domain·DOMAIN_LABELS.

2026-10-15 선별 스크립트(scripts/research/2026-10-15_doc_screen/lexicon.py·s4_relevance.py)에서
메타데이터만으로 동작하도록 이식한 것. 원 스크립트와의 일치는 개발 시험이 확인한다.

변경 사항:
- ft_dens (본문 치안 용어 밀도): PDF 를 열지 않으므로(D2-0174 ①) None 으로 고정
- first_txt (초록 100자 미만일 때 첫 쪽 글): 동일 이유로 빈 문자열
- category 필드: records.meta JSON 의 category 키

규칙 이름 rules_v3 = 이 이식의 이름(§13.2 예약 자리 이름 그대로).
"""
from __future__ import annotations

import json
import re
from typing import Any

# ── 분야 레이블(corpus/policecorpus/config/taxonomy.yaml 의 label 14개 순서 그대로) ──────
#: DOMAIN_LABELS — 개발 시험이 taxonomy.yaml 과 같은지 확인한다.
DOMAIN_LABELS: list[str] = [
    "경찰·경찰행정",
    "치안·공공안전",
    "수사·형사절차",
    "범죄예방",
    "자치경찰",
    "사이버범죄·디지털수사",
    "법과학·과학수사",
    "범죄심리·프로파일링",
    "범죄학·범죄원인",
    "형사사법·교정",
    "피해자·폭력범죄",
    "마약·조직·경제범죄",
    "대테러·경호경비·국가안보",
    "교통안전·교통경찰",
]
_DOMAIN_LABEL_SET: frozenset[str] = frozenset(DOMAIN_LABELS)

#: taxonomy.yaml domains.<키>.label — 영문 키 → 한국어 레이블(H15 §13.4, corpus/policecorpus/config/taxonomy.yaml)
DOMAIN_KEY_TO_LABEL: dict[str, str] = {
    "policing": "경찰·경찰행정",
    "public_safety": "치안·공공안전",
    "investigation": "수사·형사절차",
    "crime_prevention": "범죄예방",
    "autonomous_police": "자치경찰",
    "cybercrime": "사이버범죄·디지털수사",
    "forensic_science": "법과학·과학수사",
    "criminal_psychology": "범죄심리·프로파일링",
    "criminology": "범죄학·범죄원인",
    "criminal_justice": "형사사법·교정",
    "victim_violence": "피해자·폭력범죄",
    "organized_drug_economic": "마약·조직·경제범죄",
    "security_terror": "대테러·경호경비·국가안보",
    "traffic_safety": "교통안전·교통경찰",
}

# ── lexicon.py 에서 가져온 상수·함수 ─────────────────────────────────────────────
HB = r"(?<![가-힣])"   # 한국어 왼쪽 경계(앞에 한글 없음)

# (패턴, 가중치). 3 = 강한 닻, 2 = 중간, 1 = 약함.
POS_KO = [
    (r"경찰", 3), (r"치안", 3), (r"범죄학", 3), (r"형사\s*사법", 3), (r"형사\s*정책", 3), (r"수사\s*기관", 3),
    (r"범죄\s*수사", 3), (r"과학\s*수사", 3), (r"법과학", 3), (r"법의학", 3), (r"디지털\s*포렌식", 3), (r"사이버\s*범죄", 3),
    (r"보이스\s*피싱", 3), (r"전기통신금융사기", 3), (r"피의자", 3), (r"압수\s*[·ㆍ]?\s*수색", 3), (r"교도소", 3), (r"교정\s*시설", 3),
    (r"교정\s*행정", 3), (r"교정학", 3), (r"수형자", 3), (r"보호\s*관찰", 3), (r"재범", 3), (r"성폭력", 3), (r"성범죄", 3),
    (r"가정\s*폭력", 3), (r"스토킹", 3), (r"데이트\s*폭력", 3), (r"교제\s*폭력", 3), (r"아동\s*학대", 3), (r"학대\s*피해", 3), (r"사이버\s*(불링|폭력|비행|괴롭힘)", 3), (r"거짓말\s*탐지", 3), (r"[가-힣]{1,8}죄(?![가-힣])", 3), (r"형사\s*(책임|처벌|절차|재판|보상|소송|사건|제재|미성년)", 3), (r"범죄\s*피해", 3),
    (r"피해자학", 3), (r"테러리즘", 3), (r"대테러", 3), (r"테러\s*방지", 3), (r"민간\s*경비", 3), (r"경비업", 3), (HB + r"경호", 3),
    (r"마약", 3), (r"자금\s*세탁", 3), (r"조직\s*범죄", 3), (r"음주\s*운전", 3), (r"교통\s*단속", 3), (r"검찰", 3), (HB + r"검사(?![가-힣]{0,1}(결과|방법|항목|장비|기|법|소|실|자료|도구|지))", 2),
    (r"공소", 3), (r"형사\s*소송", 3), (HB + r"형법", 3), (r"형사법", 3), (r"피고인", 3), (r"소년\s*범", 3), (r"비행\s*청소년", 3),
    (r"청소년\s*비행", 3), (r"범죄\s*예방", 3), (r"셉테드", 3), (r"CPTED", 3), (r"112\s*신고", 3), (r"수사권", 3), (r"프로파일링", 3),
    (r"진술\s*분석", 3), (r"사이코패", 3), (r"불법\s*촬영", 3), (r"인신\s*매매", 3), (r"불법\s*도박", 3), (r"범죄자", 3), (r"범죄율", 3),
    (r"강력\s*범죄", 3), (HB + r"살인", 2), (r"폭력\s*범죄", 3), (HB + r"절도", 2), (r"사기죄", 3), (HB + r"형벌", 3), (HB + r"양형", 3),
    (r"영장\s*주의", 3), (r"증거\s*능력", 3), (r"구속\s*영장", 3), (HB + r"체포", 2), (r"학교\s*폭력", 3), (HB + r"범죄", 3), (r"범죄", 1),
    (HB + r"수사", 2), (HB + r"교정(?!\s*(치료|장치|술|수술|운동|시력|렌즈|계수|값|량|된|하|적\s*정출|용))", 1), (HB + r"테러", 2),
    (r"처벌", 1), (r"위법\s*수집\s*증거", 3), (r"구성\s*요건", 2), (r"고소|고발", 1), (r"112", 1), (r"국가\s*수사\s*본부", 3),
    (r"해양\s*경찰", 3), (r"자치\s*경찰", 3), (r"촉법\s*소년", 3), (r"소년\s*법", 3), (r"디지털\s*증거", 3), (r"혈흔|잠재\s*지문|족적\s*감정", 3),
    (r"부검", 2), (r"국가\s*정보원|국정원", 2), (r"산업\s*보안|산업\s*스파이|기술\s*유출", 2), (r"딥페이크", 2), (r"스미싱", 3), (HB + r"피싱", 2), (r"방범", 3), (r"범죄\s*위험", 3), (HB + r"해킹", 1), (r"재소자", 3), (r"수용자", 2), (r"사형", 2), (r"랜섬웨어", 2), (r"전세\s*사기", 3),
    (r"성매매", 3), (r"성착취", 3), (r"그루밍", 2), (r"피해자", 1), (r"가해자", 1), (r"재난\s*안전|사회\s*안전|공공\s*안전|생활\s*안전", 1),
]
POS_EN = [
    (r"\bpolice\b|\bpolicing\b|\bpolicem[ae]n\b|\blaw enforcement\b", 3), (r"\bcriminolog\w*", 3), (r"\bcriminal justice\b", 3),
    (r"\bcrimes?\b", 2), (r"\bcriminal\w*", 2), (r"\boffend(er|ers|ing)\b", 3), (r"\bdelinquen\w*", 3), (r"\brecidiv\w*", 3),
    (r"\bprisons?\b|\bprisoners?\b|\bincarcerat\w*|\bjails?\b", 3), (r"\bprobation\b|\bparole\b", 3), (r"\bcorrectional\b", 3),
    (r"\bsentencing\b", 3), (r"\bvictimi[sz]\w*", 3), (r"\bforensic\w*", 3), (r"\bhomicides?\b|\bmurders?\b", 3),
    (r"\bdomestic violence\b|\bintimate partner violence\b|\bsexual (assault|abuse|violence)\b|\brape\b|\bstalking\b", 3),
    (r"\bterroris\w*|\bcounter-?terror\w*|\bextremis\w*|\bradicali[sz]\w*", 3), (r"\bcyber-?crime\w*", 3), (r"\bfraud\w*", 3), (r"\bvictims?\b", 2), (r"\bprivate security\b|\bsecurity guards?\b|\bsecurity (industry|officers?|services?)\b", 3), (r"\bransomware\b|\bphishing\b|\bsmishing\b|\bdeepfake\w*", 2), (r"\bjustice\b", 1), (r"\bevidence\b", 1),
    (r"\bmoney laundering\b|\bdrug trafficking\b|\bhuman trafficking\b|\borgani[sz]ed crime\b|\bcorruption\b", 3),
    (r"\bprosecut\w*", 3), (r"\bdefendants?\b", 2), (r"\bsuspects?\b", 2), (r"\binvestigat(ive|or|ors)\b", 1), (r"\bdetectives?\b", 2),
    (r"\binterrogat\w*", 2), (r"\bjuvenile justice\b|\byouth justice\b", 3), (r"\bgangs?\b", 2), (r"\bfirearms?\b|\bgun violence\b", 3),
    (r"\bdrunk driving\b|\bdrink[- ]driving\b|\btraffic enforcement\b", 3), (r"\bcrime scene\b|\bautopsy\b|\bpost-?mortem\b|\bDNA profil\w*", 3),
    (r"\beyewitness\w*|\bpolygraph\b|\bpsychopath\w*", 3), (r"\bdeception detection\b|\blie detection\b|\bconcealed information test\b|\bcyber-?bullying\b|\bbullying\b|\bgender-based violence\b|\bpoaching\b|\bwildlife crime\b|\bmedico-?legal\b|\bstrangulation\b", 3), (r"\bcourts?\b|\bjudicial\b", 1), (r"\bsecurity\b", 1), (r"\bviolence\b", 1),
    (r"\bdrugs? (use|abuse|policy|offen\w*)\b|\bnarcotic\w*", 2), (r"\bsex offen\w*|\bchild (sexual )?abuse\b|\bchild maltreatment\b", 3),
    (r"\bpunish\w*", 1), (r"\bsurveillance\b", 1), (r"\bpublic safety\b|\bfear of crime\b", 3), (r"\bcrime prevention\b|\bCPTED\b", 3),
]

LAW_ANCHORS = {
    "]{1,8}죄", "형사\\s*(책임", "검찰", "공소", "형법", "형사법", "피고인", "형벌", "양형",
    "구성\\s*요건", "사기죄", "\\bprosecut\\w*", "\\bsentencing\\b", "\\bdefendants?\\b", "검사(",
}


def _cls(p: str, w: int) -> str:
    if w < 3:
        return "w"
    return "l" if any(a in p for a in LAW_ANCHORS) else "c"


POS = [(re.compile(p, re.I), w, _cls(p, w)) for p, w in POS_KO + POS_EN]

NEG_PATS = [
    (r"안테나|캘리브레이션|calibrat\w*|antenna", 3), (r"hot[- ]?spot (stress|temperature)|응력|피로\s*균열|용접|유한\s*요소|finite element|weld\w*|교량|bridge|구조물", 3),
    (r"교정\s*(치료|장치|술|수술|운동)|치아|치과|근시|난시|시력|orthodont\w*", 4), (r"환자|임상|수술|암\s*환자|patients?\b|clinical|surgery|tumou?r|cancer", 2),
    (r"호텔|관광|외식|고객|종업원|hotel|touris\w*|hospitality|restaurant", 3), (r"소설|작품|시인|문학|영화|드라마|서사|novel\b|poem|poetry|literary|film\b|fiction", 3),
    (r"어휘|문법|화용|음운|형태소|수사\s*-?\s*분류사|vocabulary|grammar|linguistic", 3), (r"고분|토기|유적|고고학|조선\s*후기|고려|삼국|중세|archaeolog\w*", 2),
    (r"주가|기업\s*가치|회계|이익\s*조정|stock|earnings management", 2), (r"(악성\s*코드|침입\s*탐지|암호\s*알고리즘|프로토콜|키\s*교환|authenticat\w*|encryption|intrusion detection)", 1),
    (r"작물|가축|사료|양식|어류|토양|crop|livestock", 3), (r"침수|홍수|강우|지진|태풍|flood|rainfall", 1),
]
NEG = [(re.compile(p, re.I), w) for p, w in NEG_PATS]

NEG_CATS: frozenset[str] = frozenset("""문학 어학 언어학 통역번역 기타인문학 철학 불교 종교 신학 기독교신학 가톨릭신학 예술 음악 미술 디자인 연극 영화 무용 체육 수학 축산 농학 수산학 임학 물리학 화학 생물학 천문학 지구과학 해양학 대기과학
안과학 치의학 성형외과학 정형외과학 내과학 외과학 흉부외과학 이비인후과학 피부과학 비뇨기과학 산부인과학 소아과학 방사선과학 마취과학 재활의학 한의학 약학 수의학 해부학 생리학 병리학 핵의학 신경외과학 진단검사의학 응급의학
토목공학 건축공학 기계공학 전기공학 화학공학 재료공학 원자력공학 항공우주공학 조선공학 환경공학 섬유공학 금속공학 자원공학 고분자공학 식품과학 관광학 무역학 회계학 경제학 지리학 역사학 고고학
한국어와문학 영어와문학 일본어와문학 중국어와문학 독일어와문학 프랑스어와문학 스페인어와문학 러시아어와문학 기타국어국문학 국어국문학 의상디자인 조경학 가정관리학""".split())
LAW_CATS: frozenset[str] = frozenset({"법학"})
CORE_LIKE_CATS: frozenset[str] = frozenset({
    "행정학", "정책학", "사회복지학", "심리과학", "사회학", "기타사회과학", "사회과학일반", "학제간연구",
    "정치외교학", "여성학", "컴퓨터학", "안전공학", "군사학", "정신과학", "예방의학", "의학일반",
    "신문방송학", "교육학", "공학일반", "전자/정보통신공학", "경영학", "과학기술학", "생활과학", "간호학",
})

# s4_relevance.py 에서 가져온 패턴
LAW_J = re.compile(r"법학|법률|법과|법조|법제|형사|저스티스|Justice|Law|法", re.I)
CRIM_LAW = re.compile(
    r"형법|형사|형벌|처벌|범죄|공소|검사|검찰|피고인|피의자|수사|증거|양형|벌금|징역|구속|체포|경찰|교정|보호관찰|criminal|penal|prosecut|police",
    re.I,
)
DOM_J = re.compile(
    r"경찰|범죄|교정|치안|형사|피해자|테러|경호|경비|시큐리티|법과학|법의학|포렌식|과학수사|공안|보호관찰|소년보호|중독범죄|부패|산업보안|crim|forensic|justice|polic|terror|victim|offend|penal|prison|correction|violence|судебн|криминал",
    re.I,
)


# ── 공개 함수 ─────────────────────────────────────────────────────────────────

def meta_score(title: str, kw: str, abstract: str) -> tuple[float, int, int, float, int, int, int]:
    """가중 양성 점수 + 구별되는 강한 닻 + 음성 패널티 (lexicon.py meta_score 와 동일)."""
    fields = [(title, 3.0), (kw, 2.0), (abstract, 1.0)]
    pos = 0.0
    strong: set[str] = set()
    title_strong = 0
    law: set[str] = set()
    title_law = 0
    for pat, w, cls in POS:
        for text, fw in fields:
            if not text:
                continue
            n = len(pat.findall(text))
            if n:
                pos += w * fw * min(n, 3)
                if cls == "c":
                    strong.add(pat.pattern)
                    if fw == 3.0:
                        title_strong += 1
                elif cls == "l":
                    law.add(pat.pattern)
                    if fw == 3.0:
                        title_law += 1
    hits = 0
    for pat, w, cls in POS:
        if cls == "c" and abstract:
            hits += len(pat.findall(abstract))
    neg = 0.0
    for pat, w in NEG:
        for text, fw in fields:
            if text and pat.search(text):
                neg += w * fw
    return pos, len(strong), title_strong, neg, len(law), title_law, hits


def primary_domain(domains_json: str | None) -> str | None:
    """domains JSON `{분야 키: 점수}` → 최고 점수 분야 한국어 레이블. 빈 문자열·None·비어 있으면 None.

    분야 키는 영문(taxonomy.yaml domains 키 — policing·cybercrime 등) 또는 이미 한국어 레이블일 수 있다.
    DOMAIN_KEY_TO_LABEL 로 먼저 변환하고, 매핑 없으면 그대로 레이블 집합에서 찾는다.
    """
    if not domains_json:
        return None
    try:
        dm: dict[str, Any] = json.loads(domains_json)
    except (ValueError, TypeError):
        return None
    if not dm:
        return None
    # 원본 h15_orig_rules.primary_domain 과 같은 동점 처리: max(dm, key=dm.get) — 동점 시 JSON 순서 첫 번째 키 선택
    best_key = max(dm, key=lambda k: dm[k])  # type: ignore[arg-type]
    # taxonomy.yaml label 변환: 영문 키 → 한국어 레이블, 이미 한국어면 그대로
    raw = str(best_key)
    label = DOMAIN_KEY_TO_LABEL.get(raw, raw)
    return label if label in _DOMAIN_LABEL_SET else None


def tier(r: dict[str, Any]) -> tuple[str, str]:
    """등급 결정 — ft_dens = None(PDF 를 열지 않음), first_txt 없음으로 메타데이터만 사용.

    r 에 필요한 키: title, title_en, journal, journal_tier, domains, meta(JSON 문자열),
    pos, nstrong, tstrong, neg, nlaw, tlaw, hits, crim_law, category.
    반환: (등급 A|B|C|X, 이유 문자열).
    """
    import math

    cat = r.get("category") or ""
    catneg = cat in NEG_CATS
    core = r.get("journal_tier") == "core"
    domj = bool(DOM_J.search(r.get("journal") or ""))
    lawish = (cat in LAW_CATS) or bool(LAW_J.search(r.get("journal") or ""))
    fd = None   # ft_dens — PDF 를 열지 않음(D2-0174 ①)
    pos, ns, ts, neg, nl, tl = (
        float(r.get("pos", 0)), int(r.get("nstrong", 0)), int(r.get("tstrong", 0)),
        float(r.get("neg", 0)), int(r.get("nlaw", 0)), int(r.get("tlaw", 0)),
    )
    title_text = (r.get("title") or "") + " " + (r.get("title_en") or "")
    forensic_title = bool(re.search(
        r"법의학|부검|법과학|법치의학|과학수사|혈흔|잠재\s*지문|지문\s*(감식|현출|인식|호환)|개인\s*식별|신원\s*(확인|불상)|루미놀|거짓말\s*탐지|forensic|post-?mortem|autopsy|crime scene|medico-?legal|deception detection|fingerprint",
        title_text, re.I,
    ))
    if core:
        if pos < 3 and (fd is None or fd < 3):
            return "B", "core_journal_weak_signal"
        return "A", "core_journal"
    strongA = (
        (ts >= 1 and ns >= 2 and pos >= 15)
        or (pos >= 30 and ns >= 3)
        or (ts >= 1 and fd is not None and fd >= 20)
        or (fd is not None and fd >= 30 and ns >= 2)
    )
    if forensic_title and ns >= 1:
        strongA = True
    if catneg and not forensic_title:
        if neg < 6 and (strongA or (ts >= 1 and fd is not None and fd >= 15)):
            return "B", "neg_category_strong_signal"
        if ts >= 1 and neg < 6:
            return "C", "neg_category_some_signal"
        if (tl >= 1 or ts >= 1) and neg < 6:
            return "C", "neg_category_some_signal"
        return "X", "neg_category"
    if neg >= 6 and ns == 0 and tl == 0 and not strongA:
        return "X", "negative_context"
    negcap = neg >= 6 and ts == 0 and not strongA
    if strongA:
        if neg >= 9:
            return "B", "strong_signal_mixed_negative"
        if fd is not None and fd < 3:
            return "B", "meta_strong_ft_weak"
        return "A", "strong_signal"
    if negcap:
        return ("B", "negative_context_but_anchor") if (ns >= 2 or r.get("hits", 0) >= 3) else ("C", "negative_context_weak_anchor")
    if domj and (ns >= 1 or pos >= 9 or tl >= 1):
        return "B", "domain_journal"
    if r.get("hits", 0) >= 3 and ns >= 1:
        return "B", "abstract_anchor_density"
    if tl >= 1 or (nl >= 2 and lawish):
        return "B", "criminal_law"
    if lawish:
        if ts >= 1 or ns >= 2 or (fd is not None and fd >= 10):
            return "B", "law_police_signal"
        if r.get("crim_law", 0) >= 6 and (ns >= 1 or nl >= 1):
            return "B", "law_criminal_weak"
        if r.get("crim_law", 0) >= 3:
            return "C", "law_marginal"
        return "X", "law_noncriminal"
    if (pos >= 12 and ns >= 2) or (fd is not None and fd >= 10 and ns >= 1) or (ts >= 1 and pos >= 9) or (domj and (ns >= 1 or pos >= 9)):
        if neg >= 9:
            return "C", "mixed_negative"
        return "B", "moderate_signal" if not domj else "domain_journal"
    if pos >= 6 or ns >= 1 or nl >= 1:
        return "C", "weak_signal"
    return "X", "no_signal"


def score_row(r: dict[str, Any]) -> dict[str, Any]:
    """records 행 하나 → 점수 dict (meta_score 결과 + crim_law). kci_meta.finish 에서 사용."""
    meta_str = r.get("meta") or "{}"
    try:
        meta: dict[str, Any] = json.loads(meta_str)
    except (ValueError, TypeError):
        meta = {}
    title = (r.get("title") or "") + " " + (meta.get("title_en") or "")
    kw_raw = meta.get("keywords")
    if isinstance(kw_raw, list):
        kw = " ; ".join(str(k) for k in kw_raw)
    else:
        kw = str(kw_raw) if kw_raw else ""
    ab = (meta.get("abstract") or "") + " " + (meta.get("abstract_en") or "")
    # first_txt: 없음(D2-0174 ①). 초록이 짧아도 첫 쪽 글을 쓰지 않음.
    pos, ns, ts, neg, nl, tl, hits = meta_score(title, kw, ab)
    crim_law = len(CRIM_LAW.findall(title + " " + kw + " " + ab))
    return {
        "pos": pos, "nstrong": ns, "tstrong": ts, "neg": neg,
        "nlaw": nl, "tlaw": tl, "hits": hits, "crim_law": crim_law,
        "title_en": meta.get("title_en") or "",
        "abstract": meta.get("abstract") or "",
        "category": meta.get("category") or "",
    }
