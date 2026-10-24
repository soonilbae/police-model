"""마스킹 태그·개인정보 흔적 집계(원본 레코드만, 원시 문자열). 산출 parts/c12_tags.json"""
import sys, json, re, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from concurrent.futures import ProcessPoolExecutor
TAG = re.compile(r'<[A-Z_]{2,12}>')
PHONE = re.compile(r'(?<!\d)01[016789]-?\d{3,4}-?\d{4}(?!\d)')
RRN = re.compile(r'(?<!\d)\d{6}-[1-4]\d{6}(?!\d)')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
def one(t):
    d, f, p = t
    j = json.load(open(p, encoding='utf-8'))
    aug = j['dataset_info']['augmentation_type']
    c = collections.Counter(); recs = collections.Counter(); inst = collections.Counter()
    for r in j['data_info']:
        s = r['contents']
        tags = TAG.findall(s)
        for x in tags: c[x] += 1
        if tags: recs['tag'] += 1; inst[r['data_institution']] += 1
        if PHONE.search(s): recs['phone'] += 1
        if RRN.search(s): recs['rrn'] += 1
        if EMAIL.search(s): recs['email'] += 1
        recs['n'] += 1
    return aug, dict(c), dict(recs), dict(inst)
if __name__ == '__main__':
    with ProcessPoolExecutor(56) as ex:
        rs = list(ex.map(one, corpus_files()))
    out = {}
    for aug in ['None', 'typeA', 'typeB']:
        c = collections.Counter(); recs = collections.Counter(); inst = collections.Counter()
        for a, cc, rr, ii in rs:
            if a == aug: c.update(cc); recs.update(rr); inst.update(ii)
        out[aug] = {'tags': c.most_common(15), 'records': dict(recs), 'tag_by_inst': inst.most_common(12)}
    dump('c12_tags.json', out); print(json.dumps(out, ensure_ascii=False, indent=1))
