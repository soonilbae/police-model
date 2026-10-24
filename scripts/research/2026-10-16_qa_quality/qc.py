"""QA 품질 실측 공통 — 표집·근접 중복·요약·검토 묶음. 읽기 전용."""
import json, os, random, collections, statistics, hashlib
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import *

SEED = 20261016
OUT = '/DATA/police-model/work/research/2026-10-16_qa_quality'

def load_json(p):
    with open(p, 'rb') as f: b = f.read()
    if b[:3] == b'\xef\xbb\xbf': b = b[3:]
    return json.loads(b.decode('utf-8'))

def strat_sample(items, key, k=500, seed=SEED):
    """key(item) 로 층을 나눠 비례 배분(최소 1)으로 k 개. 전체가 k 이하면 전부."""
    items = list(items)
    if len(items) <= k: return items
    r = random.Random(seed)
    g = collections.defaultdict(list)
    for it in items: g[key(it)].append(it)
    n = len(items); out = []
    alloc = {kk: max(1, round(k * len(v) / n)) for kk, v in g.items()}
    # 합을 k 로 맞춤
    diff = k - sum(alloc.values())
    for kk in sorted(g, key=lambda x: -len(g[x])):
        if diff == 0: break
        step = 1 if diff > 0 else -1
        if alloc[kk] + step >= 1 and alloc[kk] + step <= len(g[kk]): alloc[kk] += step; diff -= step
    for kk, v in sorted(g.items(), key=lambda x: str(x[0])):
        out += r.sample(v, min(len(v), alloc[kk]))
    return out

def dist(v):
    v = sorted(x for x in v if x is not None)
    if not v: return {'n': 0}
    n = len(v)
    return {'n': n, 'mean': round(sum(v) / n, 3), 'p10': round(v[int(n * .1)], 3), 'median': round(v[n // 2], 3), 'p90': round(v[min(n - 1, int(n * .9))], 3), 'min': round(v[0], 3), 'max': round(v[-1], 3)}

def frac(c, n): return {'n': c, 'of': n, 'pct': round(100 * c / n, 1) if n else None}

def le(v, t): return sum(1 for x in v if x is not None and x <= t)
def ge(v, t): return sum(1 for x in v if x is not None and x >= t)

def exact_dups(texts):
    """정규화 질문 해시 기준: 중복 군 수와 여분 수."""
    c = collections.Counter(norm_q(t) for t in texts if t)
    extra = sum(v - 1 for v in c.values() if v > 1)
    groups = sum(1 for v in c.values() if v > 1)
    return {'records': len(texts), 'distinct_norm': len(c), 'dup_groups': groups, 'dup_extra': extra, 'dup_extra_pct': round(100 * extra / max(1, len(texts)), 2)}

def near_dups(all_texts, sample_idx, thr=0.8, df_cap=0.05):
    """표본 질문 각각이 원천 전체에서 자기 외에 문자 3-gram 자카드 ≥thr 인 짝을 갖나.
    후보는 어절 역색인(문서빈도 상위 df_cap 어절 제외)으로 공유 어절 ≥60% 인 것만."""
    toks = [set(eojeol(t)) for t in all_texts]
    inv = collections.defaultdict(list)
    for i, ts in enumerate(toks):
        for t in ts: inv[t].append(i)
    cap = max(50, int(len(all_texts) * df_cap))
    hits = 0; exact = 0; ex = []
    for si in sample_idx:
        ts = [t for t in toks[si] if len(inv[t]) <= cap]
        if not ts: continue
        cnt = collections.Counter()
        for t in ts: cnt.update(inv[t])
        need = max(1, int(0.6 * len(ts)))
        g = char_ngrams(all_texts[si]); found = False; nq = norm_q(all_texts[si])
        for j, c in cnt.items():
            if j == si or c < need: continue
            if norm_q(all_texts[j]) == nq: exact += 1; found = True; break
            if jaccard(g, char_ngrams(all_texts[j])) >= thr:
                found = True
                if len(ex) < 3: ex.append([all_texts[si][:120], all_texts[j][:120]])
                break
        hits += found
    n = len(sample_idx)
    return {'sample': n, 'with_near_or_exact_dup': hits, 'pct': round(100 * hits / max(1, n), 1), 'of_which_exact_norm': exact, 'examples': ex}

def write_part(name, obj):
    os.makedirs(os.path.join(OUT, 'parts'), exist_ok=True)
    with open(os.path.join(OUT, 'parts', name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))

def write_review(name, items):
    """눈으로 볼 20건 묶음(원문 그대로, 긴 문자열만 잘라 표시) — review/<name>.jsonl"""
    os.makedirs(os.path.join(OUT, 'review'), exist_ok=True)
    with open(os.path.join(OUT, 'review', name + '.jsonl'), 'w', encoding='utf-8') as f:
        for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')

def cut(s, n=700):
    if s is None: return None
    s = str(s)
    return s if len(s) <= n else s[:n] + f'…[+{len(s) - n}자]'

def pick_review(sample, flagged, k_rand=14, k_flag=6, seed=SEED):
    """검토 20건 = 표본에서 임의 14 + 규칙에 걸린 것 중 임의 6(중복 없이)."""
    r = random.Random(seed + 1)
    rs = r.sample(sample, min(k_rand, len(sample)))
    ids = {id(x) for x in rs}
    fl = [x for x in flagged if id(x) not in ids]
    fs = r.sample(fl, min(k_flag, len(fl)))
    if len(fs) < k_flag:
        rest = [x for x in sample if id(x) not in ids and id(x) not in {id(y) for y in fs}]
        rs += r.sample(rest, min(k_flag - len(fs), len(rest)))
    return [('random', x) for x in rs] + [('flagged', x) for x in fs]
