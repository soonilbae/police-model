"""새 6종 스캔 공통 — 읽기 전용. 2026-10-16 QA 인벤토리 common.py 를 재사용한다."""
import sys, os, json, csv, random, hashlib, unicodedata, re, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-16_qa_inventory')
from common import Schema, Dist, Reservoir, trunc, load_json, top, h8, SEED  # noqa

CORPUS = '/DATA/police-model/corpus'
OUT = '/DATA/police-model/work/research/2026-10-17_new_corpora_scan'
TPC = 0.58  # Qwen3.5 한국어 산문 토큰/자(training-volume §1). 데이터셋별 실측은 x_tok.py

def members(root):
    with open(os.path.join(root, '_intake/members.tsv'), encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))

def write_part(key, obj):
    with open(f'{OUT}/parts/{key}.json', 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)

def write_samples(key, items):
    with open(f'{OUT}/samples/{key}.jsonl', 'w', encoding='utf-8') as f:
        for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')

def write_tok_input(key, texts):
    """토큰 실측용 본문 표본(문서 사이 구분 \x1e)."""
    with open(f'{OUT}/tok_input/{key}.txt', 'w', encoding='utf-8') as f:
        f.write('\x1e'.join(texts))

def nfd_ratio(s):
    """한글 음절 대비 조합형 자모(U+1100–11FF) 비율 — NFD 탐지."""
    syl = sum(1 for c in s if '가' <= c <= '힣')
    jamo = sum(1 for c in s if 'ᄀ' <= c <= 'ᇿ')
    return jamo / (syl + jamo) if syl + jamo else 0.0

def eojeol_len(s):
    w = s.split()
    return sum(len(x) for x in w) / len(w) if w else 0.0

def hsha(s):
    return hashlib.sha1(s.encode('utf-8')).hexdigest()[:16]

def ws(s):
    """공백 정규화(대조용)."""
    return re.sub(r'\s+', ' ', s or '').strip()

def cmp_text(a, b):
    """라벨 본문 a 와 원천 본문 b 의 관계: 동일/공백차/포함/부분/없음."""
    if a == b: return '동일'
    if ws(a) == ws(b): return '공백차만'
    A, B = ws(a), ws(b)
    if not A or not B: return '없음(빈 쪽)'
    if B in A: return '라벨⊇원천'
    if A in B: return '원천⊇라벨'
    # 문장 단위 겹침
    sa = set(x for x in re.split(r'(?<=[.?!])\s+|\n', A) if len(x) > 8)
    sb = set(x for x in re.split(r'(?<=[.?!])\s+|\n', B) if len(x) > 8)
    if sb and len(sa & sb) / len(sb) >= 0.5: return '부분(문장 50%↑)'
    if sb and sa & sb: return '부분(문장 일부)'
    return '없음'
