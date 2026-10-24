"""QA 인벤토리 공통 도구 — 읽기 전용. 데이터 경로는 인자로만 받는다."""
import json, os, random, re, statistics, collections, hashlib

SEED = 20261016
TRUNC = 2500  # 표본에 넣을 때 문자열 하나의 최대 길이(넘으면 잘라서 표시)

def tname(o):
    if o is None: return 'null'
    if isinstance(o, bool): return 'bool'
    if isinstance(o, int): return 'int'
    if isinstance(o, float): return 'float'
    if isinstance(o, str): return 'str'
    if isinstance(o, list): return 'list'
    if isinstance(o, dict): return 'dict'
    return type(o).__name__

class Schema:
    """경로별 형 분포. 목록은 앞 50원소만 본다(경로 [])."""
    def __init__(self):
        self.c = collections.defaultdict(collections.Counter)
        self.n = 0
    def add(self, o, path='$'):
        if path == '$': self.n += 1
        self._walk(o, path, 0)
    def _walk(self, o, path, d):
        self.c[path][tname(o)] += 1
        if d > 8: return
        if isinstance(o, dict):
            for k, v in o.items(): self._walk(v, f'{path}.{k}', d + 1)
        elif isinstance(o, list):
            for x in o[:50]: self._walk(x, f'{path}[]', d + 1)
    def out(self):
        return {'records': self.n, 'paths': {p: dict(c) for p, c in sorted(self.c.items())}}

class Dist:
    def __init__(self): self.v = []
    def add(self, x):
        if x is not None: self.v.append(x)
    def out(self):
        v = sorted(self.v)
        if not v: return {'n': 0}
        n = len(v)
        return {'n': n, 'min': v[0], 'p10': v[int(n * .1)], 'median': v[n // 2], 'p90': v[min(n - 1, int(n * .9))],
                'max': v[-1], 'mean': round(sum(v) / n, 1), 'sum': sum(v)}

class Reservoir:
    def __init__(self, k=5, seed=SEED):
        self.k, self.items, self.seen, self.r = k, [], 0, random.Random(seed)
    def add(self, item_fn):
        """item_fn: 뽑힐 때만 부르는 함수(표본 생성 비용 절약)."""
        self.seen += 1
        if len(self.items) < self.k: self.items.append(item_fn())
        else:
            j = self.r.randrange(self.seen)
            if j < self.k: self.items[j] = item_fn()

def trunc(o, lim=TRUNC):
    """표본용: 긴 문자열·긴 목록을 잘라 크기만 줄인다(내용은 원문 그대로, 잘린 곳에 표시)."""
    if isinstance(o, str):
        return o if len(o) <= lim else o[:lim] + f'…[이하 {len(o) - lim}자 생략, 원래 {len(o)}자]'
    if isinstance(o, list):
        if len(o) > 40:
            return [trunc(x, lim) for x in o[:40]] + [f'…[이하 {len(o) - 40}원소 생략, 원래 {len(o)}원소]']
        return [trunc(x, lim) for x in o]
    if isinstance(o, dict):
        return {k: trunc(v, lim) for k, v in o.items()}
    return o

def load_json(p):
    with open(p, 'rb') as f: b = f.read()
    if b[:3] == b'\xef\xbb\xbf': b = b[3:]
    return json.loads(b.decode('utf-8'))

def top(counter, n=30):
    return [[k, v] for k, v in counter.most_common(n)]

# 맥락 의존(지시어) 질문 — 규칙 계수. corpus-review 의 35~47% 와 정의가 다르다(하한 근사).
DEICTIC = re.compile(r'(이|본|해당|위|당해|그|동|상기)\s?(사건|판결|결정|사안|건|처분|청구|소송|심판|재결|질의|계약|조항|규정|회사|피고인|원고|피고|청구인|신청인|진정인|피진정인|경우에|사례)')

def h8(s): return hashlib.sha1(s.encode('utf-8')).hexdigest()[:16]

def write_part(outdir, key, obj, samples):
    os.makedirs(os.path.join(outdir, 'parts'), exist_ok=True)
    with open(os.path.join(outdir, 'parts', key + '.json'), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)
    os.makedirs(os.path.join(outdir, 'samples'), exist_ok=True)
    for sk, items in samples.items():
        with open(os.path.join(outdir, 'samples', sk + '.jsonl'), 'w', encoding='utf-8') as f:
            for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')

# 2026-10-14 verif.py 의 넓은 정의(당사자 호칭 포함) — 비교용으로 그대로 옮김
CTX_BROAD = re.compile(r'(이 사건|본 사건|해당 사건|청구인|피고인|원고|피고|원심|피청구인|피해자|진정인|위 사건|이 판결)')
