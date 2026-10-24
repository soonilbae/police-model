"""119 말뭉치 NFD 판정 보정 — 조합형 초성 단독(글머리 ᄋ 등) 과 실제 NFD(초성+중성 연쇄)를 가른다. 022·045·046 도 같은 기준으로. 읽기 전용."""
import sys, glob; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
REAL = re.compile('[ᄀ-ᄒ][ᅡ-ᅵ]'); LONE = re.compile('[ᄀ-ᄒ](?![ᅡ-ᅵ])')
R = ROOT['aihub_national_archives']
def main():
    out = {}; real_docs = 0; lone_docs = 0; lone_ch = collections.Counter(); ex = []
    for m in members(R):
        if m['kind'] != '원천' or not m['path'].endswith('.json'): continue
        c = load_json(f'{R}/{m["path"]}')['data'][0]['corpus']
        r = REAL.findall(c); l = LONE.findall(c)
        if r: real_docs += 1; ex.append((m['path'], c[max(0, c.find(r[0]) - 30): c.find(r[0]) + 30]))
        if l: lone_docs += 1; lone_ch.update(l)
    out['119_real_nfd_docs'] = real_docs; out['119_lone_choseong_docs'] = lone_docs; out['119_lone_chars'] = top(lone_ch, 8); out['119_real_examples'] = ex[:5]
    write_part('x_119_nfd', out); print(json.dumps(out, ensure_ascii=False, indent=1))
if __name__ == '__main__': main()
