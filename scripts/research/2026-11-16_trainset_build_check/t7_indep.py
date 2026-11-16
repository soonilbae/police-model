import zstandard, json, glob, re
from collections import Counter

d = zstandard.ZstdDecompressor()
C = Counter()
CUT = re.compile(r'\[\d+\]|(?<![가-힣])[가나다라마바사아자차카타파하]\.')
for f in sorted(glob.glob('/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents/*.zst')):
    with open(f, 'rb') as fh:
        buf = d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r = json.loads(line)
        t = r['text']
        for m in re.finditer(r'(?:^|\n)## 판시사항\n(.*?)(?=\n## |\Z)', t, re.S):
            sec = m.group(1)
            C['sections'] += 1
            pos = [0] + [x.start() for x in CUT.finditer(sec)] + [len(sec)]
            for a, b in zip(pos, pos[1:]):
                seg = sec[a:b].strip()
                if not seg:
                    continue
                C['items'] += 1
                seg2 = re.sub(r'^(?:\[\d+\]|[가-힣]\.)\s*', '', seg).strip()
                n = len(re.findall(r'\((?:적극|소극)\)', seg2))
                if n > 1:
                    C['multi'] += 1
                elif n == 0:
                    C['nomark'] += 1
                else:
                    m2 = re.search(r'\((적극|소극)\)[.\s]*$', seg2)
                    if not m2:
                        C['mark_not_at_end'] += 1
                    else:
                        C['marked_' + m2.group(1)] += 1
print(dict(C))
