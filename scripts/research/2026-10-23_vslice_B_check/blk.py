"""독립 norm-1 으로 학습 과제 3건의 열쇠를 계산해 blocklist 파생 층과 대조."""
import json, sys, glob, hashlib, unicodedata, zstandard
ROOT=sys.argv[1]
def norm(s):
    s = unicodedata.normalize('NFC', s).casefold()
    return ''.join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith('P'))
h = lambda s: 'sha256:'+hashlib.sha256(s.encode()).hexdigest()
z = lambda p: [json.loads(l) for l in zstandard.ZstdDecompressor().stream_reader(open(p,'rb')).read().decode().splitlines() if l]
bl = {r['key']:r for r in z(glob.glob(ROOT+'/pbench/vslice-blocklist/*/derived/*.zst')[0])}
for r in z(glob.glob(ROOT+'/derive/law-train/*/records/*.zst')[0]):
    q, a = r['meta']['qa']['question'], r['meta']['qa']['answer']
    k1, k2 = h(norm(q)), h(norm(q)+'␞'+norm(a))
    print(r['id'], 'question 적중' if k1 in bl else '-', 'qa 적중' if k2 in bl else '-', bl.get(k1,{}).get('item_id'))
