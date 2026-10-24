"""009 발화 안 영어 낱말 끼어듦(「인도는 indeed 아름다운」 류 — LLM 번역체 흔적 후보) 계수. 화자별·세션 단위."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool
import p_009 as P

PAT = re.compile(r'(?<=[가-힣]) ([a-z]{3,}) (?=[가-힣])')
FILLERS = {'indeed', 'however', 'actually', 'also', 'especially', 'really', 'very', 'additionally', 'furthermore', 'moreover', 'definitely', 'certainly', 'absolutely', 'particularly', 'generally', 'typically', 'usually', 'often', 'still', 'even', 'just', 'quite', 'truly', 'surely', 'perhaps', 'probably', 'mainly', 'overall'}

def work(p):
    d = load_json(p); c = collections.Counter(); w = collections.Counter(); ex = []
    for s in d.get('sessionInfo', []):
        for u in s.get('dialog', []):
            t = u.get('utterance') or ''; sp = u.get('speaker')
            c[f'utt_{sp}'] += 1
            hits = [h for h in PAT.findall(t) if h in FILLERS]
            if hits:
                c[f'filler_{sp}'] += 1; w.update(hits)
                if len(ex) < 1: ex.append(t[:160])
        ss = (s.get('sessionSummary') or {}).get('dialogSummary') or ''
        if any(h in FILLERS for h in PAT.findall(ss)): c['filler_summary'] += 1
    return c, w, ex

def main():
    fs = sorted(f'{P.ROOT}/{f}' for f in os.listdir(P.ROOT) if f.endswith('.json'))
    with Pool(64) as pool: R = pool.map(work, fs, chunksize=64)
    C = collections.Counter(); W = collections.Counter(); EX = []; files_hit = 0
    for c, w, ex in R:
        C += c; W += w
        if any(k.startswith('filler') for k in c): files_hit += 1
        if ex and len(EX) < 8: EX += ex
    out = {'counts': dict(C), 'files_with_filler': files_hit, 'files': len(fs), 'words': top(W, 20), 'examples': EX}
    json.dump(out, open(f'{OUT}/parts/aihub_tech_multisession_llm.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
