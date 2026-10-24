"""3차 반입 4종 스캔 공통 — 읽기 전용. 6종 스캔 sc.py 의 도구를 쓰고 산출 위치만 바꾼다."""
import sys, os, json, csv, random, hashlib, unicodedata, re, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-16_qa_inventory')
from common import Schema, Dist, Reservoir, trunc, load_json, top, h8  # noqa
import importlib.util as _iu
_sp = _iu.spec_from_file_location('sc6', '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan/sc.py')
_m = _iu.module_from_spec(_sp); _sp.loader.exec_module(_m)
members, nfd_ratio, eojeol_len, hsha, ws, cmp_text, CORPUS = _m.members, _m.nfd_ratio, _m.eojeol_len, _m.hsha, _m.ws, _m.cmp_text, _m.CORPUS
SEED = 20261017
OUT = '/DATA/police-model/work/research/2026-10-17_r3_corpora_scan'
ROOT = {
    'aihub_summary_report': f'{CORPUS}/aihub/요약문_및_레포트_생성_데이터',
    'aihub_knowledge_dialog': f'{CORPUS}/aihub/지식검색_대화',
    'aihub_empathy_dialog': f'{CORPUS}/aihub/공감형_대화',
    'aihub_national_archives': f'{CORPUS}/replay/국가기록물_대상_초거대AI_학습을_위한_말뭉치_데이터',
}

def write_part(key, obj):
    with open(f'{OUT}/parts/{key}.json', 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)

def write_samples(key, items):
    with open(f'{OUT}/samples/{key}.jsonl', 'w', encoding='utf-8') as f:
        for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')

def write_tok_input(key, texts):
    with open(f'{OUT}/tok_input/{key}.txt', 'w', encoding='utf-8') as f:
        f.write('\x1e'.join(texts))

def nospace(s):
    return re.sub(r'\s+', '', s or '')

# 개인정보 규칙(전수 계수용) — 오탐 포함, 표본 눈 확인으로 판정
PII = {
    'phone': re.compile(r'(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)'),
    'tel': re.compile(r'(?<!\d)0(2|[3-6][1-5])[-)\s.]\d{3,4}[-\s.]\d{4}(?!\d)'),
    'rrn': re.compile(r'(?<!\d)\d{6}[-\s]?[1-4]\d{6}(?!\d)'),
    'email': re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+'),
    'card': re.compile(r'(?<!\d)\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}(?!\d)'),
}
MASK = re.compile(r'(○{1,}|◯{1,}|\*{2,}|OO|ㅇㅇ|△△|□□|××|XX|▲+|[가-힣]00(?![0-9])|<[A-Z_]+>)')

def pii_count(s, cnt):
    for k, rx in PII.items():
        n = len(rx.findall(s))
        if n: cnt[k] += n
