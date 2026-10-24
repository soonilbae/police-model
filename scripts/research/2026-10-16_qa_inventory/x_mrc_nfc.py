"""MRC: NFC 정규화가 answer_start 오프셋을 밀어내는 문항 수. 사용: x_mrc_nfc.py <dataset_dir> <tag> <outdir>"""
import sys, os, unicodedata, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json
ddir, tag, outdir = sys.argv[1:4]
c = collections.Counter()
for fn in sorted(os.listdir(ddir)):
    if not fn.endswith('.json'): continue
    for doc in load_json(os.path.join(ddir, fn))['data']:
        for p in doc['paragraphs']:
            ctx = p['context']; tb = ''.join((t.get('table') or '') for t in (p.get('tbs') or []))
            full = ctx + tb
            nfc_ok = unicodedata.is_normalized('NFC', full)
            c['contexts'] += 1
            if not nfc_ok: c['contexts_not_nfc'] += 1
            for q in p['qas']:
                a = q.get('answer') or q.get('answers') or {}
                st = a.get('answer_start'); at = a.get('text') or ''
                c['qas'] += 1
                if not unicodedata.is_normalized('NFC', q.get('question') or ''): c['question_not_nfc'] += 1
                if not unicodedata.is_normalized('NFC', at): c['answer_not_nfc'] += 1
                if not isinstance(st, int): continue
                c['span_qas'] += 1
                if nfc_ok: continue
                pre = unicodedata.normalize('NFC', full[:st])
                if len(pre) != st: c['span_offset_shifted_by_nfc'] += 1
print(tag, dict(c))
json.dump(dict(c), open(os.path.join(outdir, 'parts', f'mrcnfc_{tag}.json'), 'w'), indent=1)
