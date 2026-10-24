"""119 말뭉치 어절 수(공백 분리) — 설명서 「말뭉치 304,340,415 토큰」의 단위 확인용. 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
from concurrent.futures import ProcessPoolExecutor
R = ROOT['aihub_national_archives']
def one(p):
    c = load_json(p)['data'][0]['corpus']; return len(c.split()), len(c)
def main():
    fs = [f'{R}/{m["path"]}' for m in members(R) if m['kind'] == '원천' and m['path'].endswith('.json')]
    with ProcessPoolExecutor(48) as ex: r = list(ex.map(one, fs, chunksize=50))
    out = {'docs': len(r), 'eojeol': sum(a for a, b in r), 'chars': sum(b for a, b in r)}
    write_part('x_119_words', out); print(out)
if __name__ == '__main__': main()
