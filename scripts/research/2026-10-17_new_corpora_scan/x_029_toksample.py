"""029 토큰 실측용 표본 키우기 — 원천 TSV 에서 무작위 4,000행의 text(3열)를 300묶음으로."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
import p_029 as P
tsvs = sorted(f'{P.ROOT}/source/{d}/{f}' for d in os.listdir(f'{P.ROOT}/source') for f in os.listdir(f'{P.ROOT}/source/{d}'))
rows = P.sample_rows(tsvs, 4000, SEED + 9)
txt = [l.split('\t')[2] for _, l in rows if len(l.split('\t')) == 6]
write_tok_input('aihub_books', [' '.join(txt[i:i + 13]) for i in range(0, len(txt), 13)])
print(len(txt))
