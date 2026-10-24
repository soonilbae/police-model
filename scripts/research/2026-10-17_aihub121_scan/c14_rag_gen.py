"""RaG QA 답의 생성 흔적(AI 자기지칭·지식 시점) 전수. 산출 parts/c14_rag_gen.json"""
import sys, os, json, re, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from concurrent.futures import ProcessPoolExecutor
RAG = f'{ROOT}/Other/RaG 데이터'
P = re.compile(r'저는 (?:AI|인공지능)|(?:AI|인공지능) ?(?:언어 ?)?모델(?:로서|이기 때문에|이므로)|(?:AI|인공지능)로서|OpenAI|ChatGPT|2021년 9월까지|제공된 (?:텍스트|문서|정보|내용)(?:에서|에는|에 따르면)|주어진 (?:텍스트|문서|글|내용)(?:에서|에는|에 따르면)|본문에서|원문에서')
def one(p):
    j = json.load(open(p, encoding='utf-8'))
    c = collections.Counter(); n = 0; ex = []
    for d in j:
        for ch in d.get('contents') or []:
            for qa in ch.get('QA') or []:
                n += 1
                a = qa.get('answer') or ''
                for m in P.finditer(a):
                    c[m.group(0)] += 1
                    if len(ex) < 3: ex.append((qa.get('question'), a[:200]))
                    break
    return n, dict(c), ex
if __name__ == '__main__':
    files = [f'{dp}/{f}' for dp, dn, fn in os.walk(RAG) for f in fn if f.endswith('.json')]
    with ProcessPoolExecutor(40) as ex:
        rs = list(ex.map(one, sorted(files)))
    c = collections.Counter(); n = 0; exs = []
    for k, cc, e in rs: n += k; c.update(cc); exs += e
    res = {'qa': n, 'hits': c.most_common(), 'hit_qa': sum(c.values()), 'examples': exs[:12]}
    dump('c14_rag_gen.json', res); print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])
