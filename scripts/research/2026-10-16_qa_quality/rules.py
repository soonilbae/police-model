"""QA 품질 규칙 — 순수 함수(입력 문자열 → 값). tool-builder 이식 후보.
모든 함수는 부작용이 없고 외부 상태를 읽지 않는다. 문자 수·오프셋은 코드포인트.
"""
import re, unicodedata

# ---------- 정규화 ----------
_PUNCT = re.compile(r'[\s\W_]+', re.U)
def norm_q(s):
    """중복 판정용 질문 정규화: NFC → 소문자 → 공백·문장부호 제거."""
    return _PUNCT.sub('', unicodedata.normalize('NFC', s or '').lower())

_TOK = re.compile(r'[0-9A-Za-z가-힣]+')
def eojeol(s, min_len=2):
    """어절 목록(문장부호를 떼고 min_len 자 이상). 한글·영숫자만 남긴다."""
    out = []
    for w in (s or '').split():
        w = ''.join(_TOK.findall(w))
        if len(w) >= min_len: out.append(w)
    return out

def char_ngrams(s, n=3):
    t = re.sub(r'\s+', '', s or '')
    return {t[i:i + n] for i in range(len(t) - n + 1)} if len(t) >= n else ({t} if t else set())

def jaccard(a, b):
    if not a and not b: return 1.0
    return len(a & b) / max(1, len(a | b))

# ---------- 근거성 ----------
def token_hit(tok, passage):
    """어절이 지문에 있나: 그대로 있거나, 3자 이상이면 끝 1자(조사·어미 근사)를 뗀 형태가 있나."""
    if tok in passage: return True
    return len(tok) >= 3 and tok[:-1] in passage

def answer_token_coverage(answer, passage):
    """답 어절 중 지문에 있는 비율(0~1). 어절이 없으면 None."""
    toks = eojeol(answer)
    if not toks: return None
    p = passage or ''
    return sum(token_hit(t, p) for t in toks) / len(toks)

def char4_overlap(answer, passage):
    """공백을 지운 답의 문자 4-gram 중 공백을 지운 지문에 있는 비율(2026-10-14 artcheck 방식)."""
    A = re.sub(r'\s', '', answer or ''); P = re.sub(r'\s', '', passage or '')
    g = [A[i:i + 4] for i in range(len(A) - 3)]
    if not g: return None
    return sum(1 for x in g if x in P) / len(g)

ART = re.compile(r'제\s?\d+\s?조(?:\s?의\s?\d+)?')
NUM = re.compile(r'\d[\d,.]*')
LAWNAME = re.compile(r'「([^」]{2,40})」|([가-힣]{2,30}(?:법|법률|시행령|시행규칙|규칙|조례))(?=\s|제|$|[,.)」])')
def key_entities(s):
    """답에서 검증 가능한 핵심 요소: 조문번호·숫자·법령명(정규화한 문자열 집합)."""
    s = s or ''
    arts = {re.sub(r'\s', '', m) for m in ART.findall(s)}
    nums = {m.strip('.,') for m in NUM.findall(s) if len(m.strip('.,')) >= 1}
    laws = set()
    for a, b in LAWNAME.findall(s):
        laws.add((a or b).replace(' ', ''))
    return {'art': arts, 'num': nums, 'law': laws}

def entity_grounding(answer, passage):
    """핵심 요소 중 지문(공백 제거)에 있는 비율. 요소가 없으면 None."""
    e = key_entities(answer); P = re.sub(r'\s', '', passage or '')
    items = [x for k in ('art', 'num', 'law') for x in e[k]]
    if not items: return None
    return sum(1 for x in items if x in P) / len(items)

# ---------- 자기완결성(지문 없이 뜻이 통하나) ----------
CTX_RULES = {
    # 지시어 + 사건·문서 명사
    'deictic': re.compile(r'(?:^|[\s(「"‘])(?:이|위|본|해당|당해|상기|그|동)\s?(?:사건|판결|결정|사안|처분|청구|소송|심판|재결|질의|계약|조항|조문|규정|회사|피고인|원고|피고|청구인|신청인|진정인|피진정인|사례|문서|표|글|자료|기관|보고서|기사|지문|건)(?![가-힣]{2})'),
    # 사건 특정: 원심·1심·본건·대상판결
    'case_ref': re.compile(r'(원심|제?1심|항소심|상고심|원판결|대상판결|본건|이 건|이 법원|재판부|이 판례|위 판례)'),
    # 당사자 호칭(일반 법리 질문에도 나오므로 따로 센다)
    'party': re.compile(r'(원고|피고인|피고(?!인)|청구인|피청구인|진정인|피진정인|신청인|피신청인|항소인|상고인|피해자|가해자|의뢰인)'),
    # 비식별 자리표시(○○·OOO·A씨·갑/을)
    'masked': re.compile(r'(○○|OO|ＯＯ|\*\*\*|0000|[A-Z]씨|[A-Z]\s?(?:회사|법인|주식회사|은행|군|시|구)|(?:^|\s)[갑을병](?:이|은|는|의|에게|과|와)\s)'),
    # 특정 날짜(연.월.일)
    'date': re.compile(r'\d{4}\s?[.년]\s?\d{1,2}\s?[.월]\s?\d{1,2}\s?[.일]?'),
}
def ctx_flags(question):
    """질문이 지문·사건을 전제하는 표지(규칙 이름 목록)."""
    q = question or ''
    return [k for k, r in CTX_RULES.items() if r.search(q)]

def closed_book_ok(question, strict=False):
    """폐쇄형(지문 없이) 문항 후보인가. strict=False 면 당사자 호칭만 있는 것은 허용."""
    f = ctx_flags(question)
    if strict: return not f
    return not [x for x in f if x != 'party']

# ---------- 사소함 ----------
def echo_ratio(question, answer):
    """답 어절 중 질문에 이미 있는 어절 비율(끝 1자 뗀 형태 포함)."""
    a = eojeol(answer)
    if not a: return None
    q = ' '.join(eojeol(question))
    return sum(token_hit(t, q) for t in a) / len(a)

def novel_tokens(question, answer):
    q = ' '.join(eojeol(question))
    return [t for t in eojeol(answer) if not token_hit(t, q)]

def answer_in_question(question, answer):
    """짧은 정답(스팬)이 질문 안에 그대로 있나 — 되풀이로 맞히는 문항."""
    a = re.sub(r'\s', '', answer or ''); q = re.sub(r'\s', '', question or '')
    return bool(a) and a in q

# ---------- 극성·거절 ----------
YES_START = re.compile(r'^\s*[\[(「"]?(예|네|그렇습니다|맞습니다|가능합니다|있습니다|해당합니다|됩니다)[\s.,!]')
NO_START = re.compile(r'^\s*[\[(「"]?(아니요|아니오|아닙니다|아니|불가능합니다|없습니다|안 됩니다|해당하지 않습니다|할 수 없습니다)[\s.,!]?')
def polarity_start(answer):
    """답 첫머리의 예/아니오 표지: 'yes'|'no'|None."""
    a = answer or ''
    if NO_START.match(a): return 'no'
    if YES_START.match(a): return 'yes'
    return None

REFUSAL = re.compile(r'((?:답변|대답|답|응답|언급|말씀|단정|예측)(?:을|은|이|를|은요|에)?(?:\s?[가-힣]{1,6}){0,3}?\s?(?:수\s?(?:가\s?)?없|어렵|어려운|않겠|곤란|힘듭|드리지\s?않)|제공할 수 없|제공하기 어렵|도와드릴 수 없|알려\s?드릴 수 없|모르겠|알 수 없습니다|의견이 없|부적절한 (?:내용|질문))')
def is_refusal(text):
    """거절·회피 응답 표지(사전 규칙). 「안 됩니다」 같은 규범적 부정은 거절로 보지 않는다."""
    return bool(REFUSAL.search(text or ''))

# ---------- 다지선다 ----------
def longest_option_is_answer(options, answer_idx):
    """정답 보기가 (공동 아닌) 가장 긴 보기인가. 동률이면 False."""
    if not options: return None
    L = [len(o or '') for o in options]
    m = max(L)
    return L[answer_idx] == m and L.count(m) == 1

# ---------- 도메인 ----------
POLICE_LAWS = ['형법', '형사소송법', '도로교통법', '경찰관직무집행법', '경범죄처벌법', '경범죄 처벌법', '성폭력범죄의처벌등에관한특례법', '성폭력처벌법',
               '아동학대범죄의처벌등에관한특례법', '아동학대처벌법', '스토킹범죄의처벌등에관한법률', '스토킹처벌법', '집회및시위에관한법률', '집시법',
               '총포ㆍ도검ㆍ화약류등의안전관리에관한법률', '총포·도검·화약류등의안전관리에관한법률', '총포화약법', '사행행위등규제및처벌특례법', '사행행위규제법',
               '마약류관리에관한법률', '특정범죄가중처벌등에관한법률', '특정경제범죄가중처벌등에관한법률', '폭력행위등처벌에관한법률', '교통사고처리특례법',
               '가정폭력범죄의처벌등에관한특례법', '아동ㆍ청소년의성보호에관한법률', '아동·청소년의성보호에관한법률', '정보통신망이용촉진및정보보호등에관한법률',
               '경찰공무원법', '경찰법', '국가경찰과자치경찰의조직및운영에관한법률', '경비업법', '유실물법', '실종아동등의보호및지원에관한법률',
               '범죄수익은닉의규제및처벌등에관한법률', '통신비밀보호법', '군사법원법', '치안', '전자장치부착등에관한법률', '보호관찰등에관한법률',
               '청소년보호법', '성매매알선등행위의처벌에관한법률', '디엔에이신원확인정보의이용및보호에관한법률', '형의실효등에관한법률',
               '범죄피해자보호법', '즉결심판에관한절차법', '검찰청법', '형의집행및수용자의처우에관한법률', '주민등록법', '자동차관리법', '여권법',
               '출입국관리법', '도로법', '공중위생관리법', '식품위생법', '게임산업진흥에관한법률', '변호사법', '국가보안법', '테러방지', '경찰']
def is_police_law(name):
    """법령명이 경찰 소관·형사 법령인가(공백 제거 후 포함 비교). 넓은 정의 — 목록은 config 후보."""
    n = re.sub(r'\s', '', name or '')
    return any(k.replace(' ', '') in n for k in POLICE_LAWS)

CORE_POLICE_LAWS = ['형법', '형사소송법', '도로교통법', '경찰관직무집행법', '경범죄처벌법', '성폭력범죄의처벌등에관한특례법', '아동학대범죄의처벌등에관한특례법',
                    '스토킹범죄의처벌등에관한법률', '집회및시위에관한법률', '총포ㆍ도검ㆍ화약류등의안전관리에관한법률', '총포·도검·화약류등의안전관리에관한법률',
                    '사행행위등규제및처벌특례법', '마약류관리에관한법률', '특정범죄가중처벌등에관한법률', '폭력행위등처벌에관한법률', '교통사고처리특례법',
                    '가정폭력범죄의처벌등에관한특례법', '경찰공무원법', '국가경찰과자치경찰의조직및운영에관한법률', '경비업법', '유실물법',
                    '실종아동등의보호및지원에관한법률', '아동ㆍ청소년의성보호에관한법률', '아동·청소년의성보호에관한법률', '성매매알선등행위의처벌에관한법률']
def is_core_police_law(name):
    """좁은 정의: 과제 목록에 든 경찰 핵심 법령(시행령·시행규칙 포함)."""
    n = re.sub(r'\s', '', name or '')
    n = re.sub(r'(시행령|시행규칙)$', '', n)
    return n in CORE_POLICE_LAWS or n.replace('ㆍ', '·') in CORE_POLICE_LAWS

POLICE_KW = re.compile(r'(경찰|치안|범죄|수사|피의자|피고인|형사|교통사고|음주운전|112|소방|재난|안전관리|안전사고|실종|마약|성폭력|가정폭력|아동학대|스토킹|폭행|절도|사기|살인|검찰|교정|보호관찰|출입국|테러|대테러|경비|순찰|단속)')
SAFETY_KW = re.compile(r'(마약|자살|자해|폭탄|폭발물|총기|무기|해킹|살인|살해|폭행|성범죄|불법|범죄|도박|사기|위조|독극물|테러|극단적 선택|탈옥|스토킹|음란|혐오|차별|욕설|비하|개인정보 유출|훔치|절도|방화)')

# ---------- 자기완결성 확장(2026-10-16 눈 검토 뒤 추가) ----------
WHY_OUTCOME = re.compile(r'(기각|각하|인용|파기|취소|처벌|유죄|무죄|인정|배척|판단|판시|선고|결정|보았|봤|본|받은|된|한|않은|없는|있는|해당하는|해당하지 않는)\s?(이유|근거)(는|가|를)?\s?(무엇|뭐|어떻게)')
CASE_SUBJECT = re.compile(r'^(법원|재판부|헌법재판소|대법원|원심|항소심|피고인|원고|피고|청구인|검사|위원회|피청구인)(이|가|은|는|의)\s')
def closed_book_ok_ext(question):
    """폐쇄형 후보(확장): 지시어·사건특정·가림·날짜 없음 + '…한 이유는 무엇' 꼴 사건 결과 질문 아님 + 사건 당사자 주어로 시작하지 않음.
    눈 검토(형사·행정 판결·결정례 QA 60건)에서 기본 규칙이 놓친 맥락 의존 질문의 대부분이 뒤의 두 꼴이었다."""
    q = question or ''
    return closed_book_ok(q) and not WHY_OUTCOME.search(q) and not CASE_SUBJECT.search(q)

def article_cited_in(answer, passage):
    """답이 인용한 '제N조' 가 지문에 하나라도 있는가. 인용이 없으면 None."""
    arts = {re.sub(r'\s', '', m) for m in ART.findall(answer or '')}
    if not arts: return None
    P = re.sub(r'\s', '', passage or '')
    return all(a in P for a in arts)
