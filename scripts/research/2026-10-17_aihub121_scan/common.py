"""121 전체판 스캔 공통(읽기 전용)."""
import os, json, re, unicodedata, hashlib
ROOT = '/DATA/police-model/corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터'
OUT = '/DATA/police-model/work/research/2026-10-17_aihub121_scan'
PARTS = f'{OUT}/parts'
SAMPLES = f'{OUT}/samples'
TOK = '/home/knpu/.cache/huggingface/hub/models--Qwen--Qwen3.5-9B/snapshots/c202236235762e1c871ad0ccb60c8ee5ba337b9a/tokenizer.json'

def corpus_dirs():
    return sorted(d for d in os.listdir(ROOT) if re.match(r'^[TV]S_01_', d))

def corpus_files():
    out = []
    for d in corpus_dirs():
        for f in sorted(os.listdir(f'{ROOT}/{d}')):
            out.append((d, f, f'{ROOT}/{d}/{f}'))
    return out

def norm(s):
    s = unicodedata.normalize('NFC', s or '')
    return re.sub(r'\s+', ' ', s).strip()

def nhash(s):
    return hashlib.blake2b(norm(s).encode('utf-8'), digest_size=8).hexdigest()

def dump(name, obj):
    os.makedirs(PARTS, exist_ok=True)
    with open(f'{PARTS}/{name}', 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
