"""Improved relevance lexicon (v2 screen). Korean short ambiguous terms use a left boundary."""
import re
HB = r"(?<![가-힣])"   # left boundary for Korean (no preceding hangul)

# (pattern, weight). Weight 3 = strong anchor, 2 = medium, 1 = weak.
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
LAW_ANCHORS = {"]{1,8}죄", "형사\\s*(책임", "검찰", "공소", "형법", "형사법", "피고인", "형벌", "양형", "구성\\s*요건", "사기죄", "\\bprosecut\\w*", "\\bsentencing\\b", "\\bdefendants?\\b", "검사("}
def _cls(p, w):
    if w < 3: return 'w'
    return 'l' if any(a in p for a in LAW_ANCHORS) else 'c'
POS = [(re.compile(p, re.I), w, _cls(p, w)) for p, w in POS_KO + POS_EN]

# negative context (title/keywords/abstract); weight = penalty
NEG_PATS = [
 (r"안테나|캘리브레이션|calibrat\w*|antenna", 3), (r"hot[- ]?spot (stress|temperature)|응력|피로\s*균열|용접|유한\s*요소|finite element|weld\w*|교량|bridge|구조물", 3),
 (r"교정\s*(치료|장치|술|수술|운동)|치아|치과|근시|난시|시력|orthodont\w*", 4), (r"환자|임상|수술|암\s*환자|patients?\b|clinical|surgery|tumou?r|cancer", 2),
 (r"호텔|관광|외식|고객|종업원|hotel|touris\w*|hospitality|restaurant", 3), (r"소설|작품|시인|문학|영화|드라마|서사|novel\b|poem|poetry|literary|film\b|fiction", 3),
 (r"어휘|문법|화용|음운|형태소|수사\s*-?\s*분류사|vocabulary|grammar|linguistic", 3), (r"고분|토기|유적|고고학|조선\s*후기|고려|삼국|중세|archaeolog\w*", 2),
 (r"주가|기업\s*가치|회계|이익\s*조정|stock|earnings management", 2), (r"(악성\s*코드|침입\s*탐지|암호\s*알고리즘|프로토콜|키\s*교환|authenticat\w*|encryption|intrusion detection)", 1),
 (r"작물|가축|사료|양식|어류|토양|crop|livestock", 3), (r"침수|홍수|강우|지진|태풍|flood|rainfall", 1),
]
NEG = [(re.compile(p, re.I), w) for p, w in NEG_PATS]

# KCI categories that need very strong signals (non-domain disciplines)
NEG_CATS = set("""문학 어학 언어학 통역번역 기타인문학 철학 불교 종교 신학 기독교신학 가톨릭신학 예술 음악 미술 디자인 연극 영화 무용 체육 수학 축산 농학 수산학 임학 물리학 화학 생물학 천문학 지구과학 해양학 대기과학
안과학 치의학 성형외과학 정형외과학 내과학 외과학 흉부외과학 이비인후과학 피부과학 비뇨기과학 산부인과학 소아과학 방사선과학 마취과학 재활의학 한의학 약학 수의학 해부학 생리학 병리학 핵의학 신경외과학 진단검사의학 응급의학
토목공학 건축공학 기계공학 전기공학 화학공학 재료공학 원자력공학 항공우주공학 조선공학 환경공학 섬유공학 금속공학 자원공학 고분자공학 식품과학 관광학 무역학 회계학 경제학 지리학 역사학 고고학
한국어와문학 영어와문학 일본어와문학 중국어와문학 독일어와문학 프랑스어와문학 스페인어와문학 러시아어와문학 기타국어국문학 국어국문학 의상디자인 조경학 가정관리학""".split())
LAW_CATS = {"법학"}
CORE_LIKE_CATS = {"행정학", "정책학", "사회복지학", "심리과학", "사회학", "기타사회과학", "사회과학일반", "학제간연구", "정치외교학", "여성학", "컴퓨터학", "안전공학", "군사학", "정신과학", "예방의학", "의학일반", "신문방송학", "교육학", "공학일반", "전자/정보통신공학", "경영학", "과학기술학", "생활과학", "간호학"}

def meta_score(title, kw, abstract):
    """weighted positive score + distinct strong anchors + negative penalty"""
    fields = [(title, 3.0), (kw, 2.0), (abstract, 1.0)]
    pos = 0.0; strong = set(); title_strong = 0; law = set(); title_law = 0
    for pat, w, cls in POS:
        for text, fw in fields:
            if not text: continue
            n = len(pat.findall(text))
            if n:
                pos += w * fw * min(n, 3)
                if cls == 'c':
                    strong.add(pat.pattern)
                    if fw == 3.0: title_strong += 1
                elif cls == 'l':
                    law.add(pat.pattern)
                    if fw == 3.0: title_law += 1
    hits = 0
    for pat, w, cls in POS:
        if cls == 'c' and abstract: hits += len(pat.findall(abstract))
    neg = 0.0
    for pat, w in NEG:
        for text, fw in fields:
            if text and pat.search(text): neg += w * fw
    return pos, len(strong), title_strong, neg, len(law), title_law, hits

def ft_count(text):
    """strong-anchor counts in a text (for first-page density)"""
    s = 0
    for pat, w, cls in POS:
        if w >= 2: s += len(pat.findall(text))
    return s
