"""admrul screening rules — single deterministic module (to be ported into `ingest triage` and `prep`).

No I/O, no randomness, no model calls. Every function is a pure function of its inputs so the ported tool
can reproduce results bit-for-bit. Stage tags:
  [triage] = usable before conversion (metadata, filenames, hashes, extractor status)
  [prep]   = needs extracted text / page texts
"""
import re
import hashlib

RULES_VERSION = 'admrul-screen-2026-10-15.v6'

# ---------------------------------------------------------------- relevance tiers [triage]
# A: police / prosecution / investigation / criminal-justice core
A_AGENCY = frozenset({'경찰청', '경찰병원', '해양경찰청', '해양경찰교육원', '해양경찰정비창', '중앙해양특수구조단', '공소청', '중대범죄수사청',
                      '고위공직자범죄수사처', '국립과학수사연구원', '국가정보원'})
A_AGENCY_SUBSTR = ('해양경찰',)          # 지방해양경찰청, ○○해양경찰서
# B: adjacent public-safety / oversight agencies (minus generic internal admin, see ADMIN_RE)
B_AGENCY = frozenset({'소방청', '중앙119구조본부', '국립소방연구원', '중앙소방학교', '국립재난안전연구원', '국가재난안전교육원', '중앙민방위방재교육원',
                      '개인정보보호위원회', '금융정보분석원', '국민권익위원회', '국가인권위원회', '헌법재판소', '법제처', '중앙해양안전심판원',
                      '항공철도사고조사위원회', '항공철도사고조사위원회사무국', '10.29이태원참사진상규명과재발방지를위한특별조사위원회',
                      '10·29이태원참사진상규명과재발방지를위한특별조사위원회', '10.29이태원참사피해구제추모지원단', '4.16세월호참사특별조사위원회',
                      '세월호 선체조사위원회', '사행산업통합감독위원회', '방송미디어통신심의위원회', '방송통신심의위원회'})
# strong domain keywords in rule NAME (any agency) -> B
NAME_KW = ['경찰', '수사', '범죄', '형사', '피의자', '피고인', '구속', '영장', '압수', '체포', '마약', '향정', '교정', '수용자', '보호관찰',
           '소년원', '출입국', '밀수', '단속', '테러', '성폭력', '성매매', '성범죄', '가정폭력', '아동학대', '스토킹', '학교폭력', '실종', '피해자',
           '포렌식', '감식', '과학수사', '사이버', '해킹', '보이스피싱', '전기통신금융사기', '자금세탁', '불법촬영', '도로교통', '교통사고',
           '운전면허', '음주운전', '수배', '사법경찰', '방첩', '치안', '총포', '도검', '화약류', '도박', '재난', '민방위', '비상대비', '소방',
           '인명구조', '구조대', '구급', '화재', '위기관리', '개인정보', '정보보호', '청소년유해', '청원경찰', '경비업', '감찰', '불법',
           '디지털 증거', '뺑소니', '영상정보처리기기']
NAME_KW_RE = re.compile('|'.join(map(re.escape, NAME_KW)).replace('화재', '(?<!문)화재').replace('수사', '(?<![운징])수사')
                        .replace('교정', '(?<![측정·ㆍ])교정(?![·ㆍ]?\\s*측정|기관)'))
# per-agency boilerplate rules that hit a keyword but are generic HR/admin templates
GENERIC_HR_RE = re.compile(r'(성폭력|스토킹|폭력)\S*\s*예방|성희롱|적극행정|개인정보\s*보호\s*(지침|규정|세부지침|훈령)|직장\s*내\s*괴롭힘|통계작성|영상정보처리기기')
# generic internal admin (demotes B-agency / 법무부-general / keyword hits to C; NOT applied to A police agencies)
ADMIN_RE = re.compile(r'물품|계약|회계|예산|청사|복무|수당|여비|공무직|직제|정원|당직|보수|복지|기록물|기록관|정보공개|홍보|표창|포상금?\s*지급|'
                      r'연구윤리|협상에\s*의한|제안서|행동강령|이해충돌|관인|차량|주차|휴양|도서|자체평가|성과|규제심사|법령\s*사무|국외|출장|'
                      r'교육훈련|채용|승진|인사|전보|노사|청원심의|공적심사|정보화|전산|홈페이지|자문위원회\s*운영|적극행정|업무협약|사업평가|소송사무|민원사무|'
                      r'실험실|연구실|위원회\s*운영\s*규정$|운영위원회|심의회\s*운영|직무대리|위임전결|사무분장|휘장|후원명칭|규정문서|과태료\s*징수|'
                      r'특별승급|연구개발사업|협의회\s*운영|상소심의|입안|수수료')
TECH_RE = re.compile(r'기술기준|성능인증|제품검사|형식승인|시험방법|검정기준|성능시험|KS\s|규격|NFPC|NFTC|성능기준|수수료')
BODY_KW = ['경찰', '수사', '범죄', '형사', '피의자', '피고인', '구속', '영장', '압수', '체포', '마약', '교정시설', '수용자', '보호관찰',
           '출입국', '밀수', '단속', '테러', '가정폭력', '아동학대', '실종', '포렌식', '사이버', '자금세탁', '교통사고', '수배', '사법경찰', '치안']
BODY_KW_RE = re.compile('|'.join(map(re.escape, BODY_KW)).replace('화재', '(?<!문)화재'))
BODY_KW_MIN_CHARS, BODY_KW_MIN_HITS, BODY_KW_MIN_DENSITY = 500, 15, 3.0   # hits per 1000 chars
MOJ_A_RE = re.compile(r'교정|수용|보호관찰|소년|범죄|형사|수사|검사|검찰|출입국|사증|체류|외국인|난민|보호시설|치료감호|가석방|전자감독|위치추적|'
                      r'피해자|사법경찰|수배|영장|마약|감호|출국|입국|귀화|국적|전자장치|갱생|분류|교도|구치|사면|형집행|벌금|몰수|재외동포|사건관계인')
COURT_A_RE = re.compile(r'형사|공판|구속|영장|보석|약식|즉결|소년|가정보호|아동보호|피해아동|피해자|성폭력|가정폭력|치료감호|전자장치|국선|공소|'
                        r'피고인|피의자|압수|몰수|벌금|형의|재심|디엔에이|선거범죄|증인|보호명령|스토킹|형집행|사형|감호')
COURT_KINDS = ('재판예규', '등기예규', '가족관계등록예규', '행정예규')


def is_police_agency(agency):
    return agency in A_AGENCY or any(s in agency for s in A_AGENCY_SUBSTR)


def tier_meta(agency, kind, name):
    """[triage] metadata-only tier. Returns (tier, reason). tier in A/B/C/X."""
    agency = agency or ''; kind = kind or ''; name = name or ''
    if is_police_agency(agency):
        return 'A', 'agency:police/prosecution/investigation'
    if agency == '법무부':
        if MOJ_A_RE.search(name):
            return 'A', 'moj:criminal/correction/immigration'
        return 'C', 'moj:civil/commercial/internal'
    if agency == '대법원' or (agency == '' and kind in COURT_KINDS):
        if kind == '재판예규':
            if '(재형' in name or COURT_A_RE.search(name):
                return 'A', 'court:criminal 예규'
            return 'C', 'court:재판예규(civil/general)'
        if kind == '행정예규' and NAME_KW_RE.search(name) and not GENERIC_HR_RE.search(name):
            return 'B', 'court:행정예규+kw'
        return 'C', f'court:{kind}'
    if agency in B_AGENCY:
        if ADMIN_RE.search(name) or GENERIC_HR_RE.search(name):
            return 'C', 'b-agency:internal-admin'
        if TECH_RE.search(name):
            return 'C', 'b-agency:technical-standard'
        return 'B', 'agency:public-safety/oversight'
    m = NAME_KW_RE.search(name)
    if m and not GENERIC_HR_RE.search(name):
        if TECH_RE.search(name):
            return 'C', f'name-kw:{m.group(0)}+technical'
        return 'B', f'name-kw:{m.group(0)}'
    if kind == '고시':
        return 'X', 'non-domain 고시 (technical/notice)'
    return 'C', 'non-domain 훈령/예규 etc.'


def tier_final(meta_tier, meta_reason, body_text, name=''):
    """[prep] body-keyword promotion of metadata C/X -> B (not for generic HR/admin templates)."""
    if (meta_tier in ('C', 'X') and not meta_reason.startswith(('b-agency', 'moj:internal', 'court:'))
            and not GENERIC_HR_RE.search(name or '') and not ADMIN_RE.search(name or '') and not TECH_RE.search(name or '')):
        n = len(body_text)
        hits = len(BODY_KW_RE.findall(body_text))
        if n > BODY_KW_MIN_CHARS and hits >= BODY_KW_MIN_HITS and hits * 1000 / n >= BODY_KW_MIN_DENSITY:
            return 'B', f'body-kw:{hits}'
    return meta_tier, meta_reason


# ---------------------------------------------------------------- rule-body quality [triage: API fields]
ART_RE = re.compile(r'^제\d+조')
ART_DEL_RE = re.compile(r'^제\d+조(의\d+)?\s*(\([^)]*\))?\s*삭제')
BOX_RE = re.compile(r'[─-╿]')
HTML_RE = re.compile(r'<(table|tr|td|span|p|div)\b|style=|&#\d+;|&quot;', re.I)
REPEALED_RE = re.compile(r'폐지\s*예규|폐지\)|\(폐지')


def rule_quality(name, articles, addenda_text):
    arts = [a for a in articles if isinstance(a, str)]
    jo = '\n'.join(arts)
    n_art = sum(1 for a in arts if ART_RE.match(a))
    n_del = sum(1 for a in arts if ART_DEL_RE.match(a))
    return dict(n_art=n_art, n_art_deleted=n_del, del_ratio=(n_del / n_art) if n_art else 0.0,
                jo_empty=len(jo) == 0, html_in_jo=bool(HTML_RE.search(jo)),
                repealed_name=bool(REPEALED_RE.search(name or '')),
                body_hash=hashlib.sha1(re.sub(r'\s', '', jo + addenda_text).encode()).hexdigest())


def rule_decision(tier, q, chars_jo, chars_bu, body_main_chars, cpt_file_chars, dup_rule):
    """Final rule decision. q = rule_quality(...)."""
    if q['repealed_name']:
        return 'EXCLUDE', 'repealed (폐지) in name'
    if dup_rule:
        return 'EXCLUDE', 'duplicate rule text'
    if tier in ('A', 'B'):
        if q['jo_empty']:
            if body_main_chars > 0:
                return 'INCLUDE-CPT', 'empty 조문; body from canonical attachment'
            if cpt_file_chars > 0:
                return 'INCLUDE-CPT', 'empty 조문; annex/attachment only'
            return 'EXCLUDE', 'empty 조문; no usable attachment'
        if q['n_art'] > 0 and q['del_ratio'] >= 0.8:
            return 'EXCLUDE', 'mostly deleted articles (삭제)'
        if chars_jo + chars_bu < 100:
            return 'EXCLUDE', 'too short (<100 chars)'
        return 'INCLUDE-CPT', f'tier {tier} rule body'
    if tier == 'C':
        return 'EXCLUDE', 'tier C: non-domain (optional 공문체 pool)'
    return 'EXCLUDE', 'tier X: non-domain 고시/technical'


def c_style_pool(tier, q, chars_jo, dup_rule):
    return tier == 'C' and not q['jo_empty'] and not dup_rule and not q['repealed_name'] and chars_jo >= 500 and q['del_ratio'] < 0.5


# ---------------------------------------------------------------- attachment type by name [triage]
NORM_RE = re.compile(r'[\s\W_]+')
SIN_RE = re.compile(r'신[\s.·ㆍ]*구|대비표|대조표')
REASON_RE = re.compile(r'제[\s,¸·ㆍ]*개정\s*이유|개정\s*이유|제정\s*이유|이유서|주요\s*내용|규제영향|심사결과|심의결과|검토의견|사후심사')
FULL_RE = re.compile(r'전문|본문|원문|全文')
AMEND_RE = re.compile(r'개정문|개정안|제정안|일부\s*개정|전부\s*개정|폐지안|심사안|법령안|관보|훈령안|고시안|예규안|공포문|발령문')
MEMO_RE = re.compile(r'붙임|공고문|보도자료|알림|안내문|공문|협조|회신|통보')
FORM_NAME_RE = re.compile(r'별지|서식|양식|신청서|신고서|대장|증명서|확인서|통지서|명령서|조서')
TABLE_NAME_RE = re.compile(r'별표|부표|별첨|부속서|부록|별도|별책|기준표|첨부')
TEXTUAL_EXT = ('hwp', 'hwpx', 'pdf')


def norm_stem(filename):
    return NORM_RE.sub('', re.sub(r'\.[A-Za-z0-9]+$', '', filename or ''))


def attachment_type_by_name(kind, label, filename, parent_filename, rule_name):
    """[triage] ctype from kind/label/filename. One of: sin_gu, form, annex_table, annex_other, reason, body, amend_doc, memo, other_attach."""
    label = label or ''; filename = filename or ''; parent_filename = parent_filename or ''
    s = ' '.join(x for x in (label, filename, parent_filename) if x)
    if SIN_RE.search(s):
        return 'sin_gu'
    if kind != 'attach':
        lab = label.split(' ')[0]
        if lab in ('별지', '서식', '양식'):
            return 'form'
        if lab == '별표':
            return 'annex_table'
        return 'annex_other'
    if REASON_RE.search(filename):
        return 'reason'
    if re.search(r'\[\s*별지|별지\s*(제)?\s*\d|서식', filename):
        return 'form'
    if re.search(r'\[\s*별표|별표\s*(제)?\s*\d', filename):
        return 'annex_table'
    if FULL_RE.search(filename):
        return 'body'
    stem = norm_stem(filename)
    rn = NORM_RE.sub('', rule_name or '')
    if rn and (rn in stem or (len(stem) >= 6 and stem in rn)):
        return 'amend_doc' if AMEND_RE.search(filename) else 'body'
    if AMEND_RE.search(filename):
        return 'amend_doc'
    if MEMO_RE.search(filename):
        return 'memo'
    if FORM_NAME_RE.search(filename):
        return 'form'
    if TABLE_NAME_RE.search(filename):
        return 'annex_other'
    return 'other_attach'


def twin_key(kind, rule_key, label, filename):
    """[triage] HWP/HWPX/PDF twins: annex by (rule, 별표 label); attachment by (rule, normalized filename stem)."""
    if kind in ('annex', 'annex_pdf'):
        return f'{rule_key}|L|{label}'
    stem = norm_stem(filename)
    if re.search(r'\(\d\)$', (filename or '').rsplit('.', 1)[0]):
        stem = re.sub(r'\d+$', '', stem)
    return f'{rule_key}|S|{stem}'


def fmt_rank(ext):
    return 0 if ext in ('hwp', 'hwpx') else (1 if ext == 'pdf' else 9)


def select_canonical(members):
    """[triage] members: list of dicts {idx, ext, usable, chars}. Returns (idx or None, note).
    HWP/HWPX preferred; PDF only if no usable HWP or HWP text < 30% of best PDF text."""
    pdf_ok = [m for m in members if fmt_rank(m['ext']) == 1 and m['usable']]
    pdfmax = max((m['chars'] for m in pdf_ok), default=0)
    hwp_ok = [m for m in members if fmt_rank(m['ext']) == 0 and m['usable']]
    good = [m for m in hwp_ok if m['chars'] >= 0.3 * pdfmax]
    if good:
        best = max(good, key=lambda m: (m['chars'], -m['idx']))
        return best['idx'], ('hwp/hwpx preferred over pdf' if pdfmax else 'hwp/hwpx only')
    if pdf_ok:
        best = max(pdf_ok, key=lambda m: (m['chars'], -m['idx']))
        return best['idx'], ('pdf: hwp unusable/too short' if any(fmt_rank(m['ext']) == 0 for m in members) else 'pdf only (no hwp)')
    if hwp_ok:
        best = max(hwp_ok, key=lambda m: (m['chars'], -m['idx']))
        return best['idx'], 'hwp (short)'
    return None, 'no usable member'


# ---------------------------------------------------------------- text / page stats [prep]
HANGUL_RE = re.compile(r'[가-힣]')
WS_RE = re.compile(r'\s+')
FORM_TOK = ['성명', '주소', '생년월일', '서명', '(인)', '작성방법', '접수번호', '처리기간', '신청인', '전화번호', '귀하', '접수일', '수수료',
            '년 월 일', '(서명 또는 인)', '기재', '첨부서류', '담당자', '연락처', '소속', '직급']
SENT_END_RE = re.compile(r'(다|함|음|것)\s*[.。]')
TOC_HEAD_RE = re.compile(r'^\s*(목\s*차|차\s*례|contents)\s*$', re.I | re.M)
TOC_LINE_RE = re.compile(r'(·{3,}|…+|\.{4,}|-{4,})\s*\d+\s*$|\s\d{1,3}\s*$')
SIN_PAGE_RE = re.compile(r'신\s*[·ㆍ.]?\s*구\s*조\s*문\s*대\s*비\s*표|현\s*행\s*\n?.{0,40}개\s*정\s*안')
DELETED_STUB_RE = re.compile(r'^\s*■?\s*\[?\s*(별표|별지|서식)\s*(제?\s*[\d의\-\s]*호?\s*(서식|양식)?)?\s*\]?\s*(삭제|<삭제)')


def norm_hash(text):
    t = NORM_RE.sub('', text or '')
    return hashlib.sha1(t.encode()).hexdigest() if t else None


def text_stats(text):
    ns = WS_RE.sub('', text or '')
    n = len(ns)
    lines = [x for x in (text or '').split('\n') if x.strip()]
    short = sum(1 for x in lines if len(x.strip()) <= 12)
    return dict(chars=n, hangul_ratio=(len(HANGUL_RE.findall(ns)) / n) if n else 0.0,
                box_ratio=(len(BOX_RE.findall(ns)) / n) if n else 0.0, n_lines=len(lines),
                short_line_ratio=(short / len(lines)) if lines else 0.0,
                form_tokens=sum(1 for t in FORM_TOK if t in (text or '')),
                sent_ends=len(SENT_END_RE.findall(text or '')))


def page_role(text, page_no, n_pages, has_images=None):
    """[prep] per-page role: blank | scanned | sin_gu | toc | cover | form | deleted_stub | body.
    has_images: True/False for PDF pages, None for HWP (layout pages, no image info)."""
    s = text_stats(text)
    c = s['chars']
    if c < 30 and s['sent_ends'] == 0:
        if has_images:
            return 'scanned'
        return 'deleted_stub' if DELETED_STUB_RE.search(text or '') else 'blank'
    if DELETED_STUB_RE.search(text or '') and c < 80:
        return 'deleted_stub'
    if SIN_PAGE_RE.search(text or ''):
        return 'sin_gu'
    lines = [x for x in text.split('\n') if x.strip()]
    if page_no <= 2 and TOC_HEAD_RE.search(text) and lines and sum(1 for x in lines if TOC_LINE_RE.search(x)) / len(lines) > 0.3:
        return 'toc'
    if page_no == 0 and n_pages >= 3 and c < 150 and '제1조' not in text:
        return 'cover'
    if s['form_tokens'] >= 3 and s['short_line_ratio'] > 0.45 and s['sent_ends'] <= 2:
        return 'form'
    return 'body'


PAGE_DROP_FOR_CPT = frozenset({'blank', 'scanned', 'sin_gu', 'toc', 'cover', 'form', 'deleted_stub'})


OCR_ONLY_PAGE_SHARE = 0.9        # D2-0022: >=90% of pages without usable text layer (chars<30 on a page with images)
GARBLED_BAD_RATIO = 0.25         # share of chars outside Hangul/ASCII/CJK/common punctuation (PUA, CID junk ...)
GARBLED_FFFD = 20                # U+FFFD count
HANGUL_LOSS = (0.05, 0.10)       # hangul_ratio < 0.05 AND bad_ratio > 0.10 -> hangul lost in text layer


def doc_quality_flags(ext, ok, chars, pages, n_pages_scanned, pdf_bad_ratio, fffd, hangul_ratio, box_ratio):
    """[triage] document-level quality from extractor stats. scanned == ocr_only (D2-0022): whole file only via OCR -> EXCLUDE 100%.
    Files with only some scanned pages stay usable; those pages are dropped by page_role == 'scanned'."""
    pb = pdf_bad_ratio or 0
    garbled = ok and chars >= 200 and (pb > GARBLED_BAD_RATIO or (fffd or 0) > GARBLED_FFFD
                                       or (hangul_ratio < HANGUL_LOSS[0] and pb > HANGUL_LOSS[1]) or (hangul_ratio < 0.05 and box_ratio > 0.3))
    scanned = ext == 'pdf' and ok and bool(pages) and (n_pages_scanned or 0) >= OCR_ONLY_PAGE_SHARE * pages
    ocr_only = ext == 'pdf' and ok and (scanned or garbled)
    empty = ok and chars < 30
    low_hangul = ok and chars >= 200 and hangul_ratio < 0.15
    return dict(scanned=bool(scanned), garbled=bool(garbled), ocr_only=bool(ocr_only), empty=bool(empty), low_hangul=bool(low_hangul))


# ---------------------------------------------------------------- file decision [prep]
def refine_type(ctype, rule_jo_empty, chars, form_page_share):
    """[prep] content-based refinement of the name-based type."""
    if ctype in ('annex_other', 'other_attach', 'memo') and form_page_share >= 0.6:
        ctype = 'form'
    if ctype == 'body' and rule_jo_empty:
        ctype = 'body_main'
    elif ctype in ('other_attach', 'amend_doc') and rule_jo_empty and chars >= 300:
        ctype = 'body_main'
    return ctype


def file_decision(r):
    """r: dict with tier, ctype, textual, ok, canonical, has_twin, twin_note, ext, scanned, garbled, empty, dup_of, dup_kind,
    chars, cpt_chars (chars after dropping non-body pages), form_page_share, chars_reason, deleted_stub, ocr_only."""
    t = r['tier']; ct = r['ctype']
    if not r['textual']:
        return 'EXCLUDE', f"unsupported format ({r['ext']})"
    if not r['ok']:
        return 'EXCLUDE', 'extraction failed'
    if r['ocr_only']:
        return 'EXCLUDE', 'ocr_only'          # D2-0022: never OCR; twin HWP (if any) stays canonical
    if not r['canonical']:
        if r['has_twin'] and r['twin_note'] and r['twin_note'] != 'no usable member':
            return 'EXCLUDE', 'non-canonical twin (' + ('pdf twin of hwp' if r['ext'] == 'pdf' else 'duplicate format') + ')'
        if r['scanned']:
            return 'EXCLUDE', 'scanned PDF, no twin (OCR needed)'
        if r['garbled']:
            return 'EXCLUDE', 'garbled text layer'
        if r['empty']:
            return 'EXCLUDE', 'empty text / deleted stub' if r['deleted_stub'] else 'empty text'
        return 'EXCLUDE', 'not usable'
    if r['deleted_stub']:
        return 'EXCLUDE', 'deleted annex stub (삭제)'
    if r['dup_of']:
        return 'EXCLUDE', f"duplicate ({r['dup_kind']})"
    if ct in ('sin_gu', 'amend_doc'):
        return 'EXCLUDE', 'redundant amendment doc (신구대비/개정문)'
    if t not in ('A', 'B'):
        if ct == 'body_main' and t == 'C':
            return 'EXCLUDE', 'tier C body (optional style pool)'
        return 'EXCLUDE', f'tier {t}: non-domain'
    if ct == 'body':
        return 'EXCLUDE', 'redundant with API 조문'
    if ct == 'body_main':
        return 'INCLUDE-CPT', 'body of empty-조문 rule'
    if ct == 'reason':
        return ('EXCLUDE', 'redundant with 제개정이유 field') if r['chars_reason'] > 0 else ('INCLUDE-CPT', '제개정이유서 (no API reason)')
    if ct == 'form':
        return 'INCLUDE-REFERENCE', 'blank form (서식) of domain rule'
    if ct in ('annex_table', 'annex_other'):
        if r['cpt_chars'] < 100:
            return ('INCLUDE-REFERENCE', 'form-like annex') if r['form_page_share'] >= 0.5 else ('EXCLUDE', 'annex too short')
        return 'INCLUDE-CPT', 'substantive annex (별표 등)'
    if ct in ('other_attach', 'memo'):
        if r['cpt_chars'] >= 2000:
            return 'INCLUDE-CPT', 'substantive attachment'
        return 'INCLUDE-REFERENCE', 'misc attachment of domain rule'
    return 'EXCLUDE', 'other'
