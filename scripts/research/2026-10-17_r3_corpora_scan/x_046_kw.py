"""046 피해자 응대 관련 세션 비율 — 엄격 키워드(상황 문장 기준 + 대화 전체 기준), 정밀도는 표본 눈 확인. 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
R = ROOT['aihub_empathy_dialog']
KW = {
    '성폭력·성추행·스토킹': r'성폭력|성추행|성희롱|성폭행|강간|몰카|몰래\s?카메라|불법\s?촬영|스토킹|스토커|데이트\s?폭력|나를\s?만졌|몸을\s?만지',
    '괴롭힘·학교폭력·갑질': r'괴롭힘|괴롭혀|괴롭히|따돌림|따돌리|왕따|학교\s?폭력|학폭|갑질|폭언|막말',
    '폭행·협박': r'폭행|폭력|협박|구타|때렸|때리|맞고\s?왔|멱살',
    '자살·자해': r'자살|자해|죽고\s?싶|극단적\s?(인\s?)?선택|목숨을\s?끊|생을\s?마감|살기\s?싫|죽어\s?버리',
    '가정폭력·아동학대': r'가정\s?폭력|아동\s?학대|학대',
    '사기·금융범죄': r'사기를\s?당|사기\s?당|사기꾼|보이스\s?피싱|피싱|스미싱|전세\s?사기|먹튀',
    '절도·강도': r'도난|도둑|절도|강도|소매치기|훔쳐|훔친',
    '교통사고·뺑소니': r'교통사고|뺑소니|접촉\s?사고|음주\s?운전',
    '경찰·신고': r'경찰|112|파출소|지구대|고소|신고(를|했|하)',
}
KW = {k: re.compile(v) for k, v in KW.items()}
def main():
    rows = [r for r in members(R) if r['kind'] == '라벨']
    sit = collections.Counter(); dia = collections.Counter(); ex = collections.defaultdict(list); n = 0
    anys = 0; anyd = 0; by_emo = collections.defaultdict(collections.Counter); by_rel = collections.defaultdict(collections.Counter)
    rnd = random.Random(SEED); pool = collections.defaultdict(list)
    for r in rows:
        L = load_json(f'{R}/{r["path"]}'); info = L['info']; n += 1
        s = info.get('situation') or ''; t = ' '.join(u.get('text') or '' for u in L['utterances'])
        hs = [k for k, rx in KW.items() if rx.search(s)]; hd = [k for k, rx in KW.items() if rx.search(t) or rx.search(s)]
        for k in hs: sit[k] += 1; by_emo[k][info['speaker_emotion']] += 1; by_rel[k][info['relation']] += 1
        for k in hd:
            dia[k] += 1
            m = KW[k].search(t) or KW[k].search(s)
            pool[k].append((r['path'], s, (t[max(0, m.start() - 50): m.end() + 50])))
        anys += bool(hs); anyd += bool(hd)
    out = {'sessions': n, 'situation_hits': dict(sit), 'situation_any': anys, 'dialog_hits': dict(dia), 'dialog_any': anyd,
           'situation_by_emotion': {k: top(v) for k, v in by_emo.items()}, 'situation_by_relation': {k: top(v) for k, v in by_rel.items()},
           'dialog_samples': {k: rnd.sample(v, min(5, len(v))) for k, v in pool.items()}}
    write_part('x_046_kw', out); print(json.dumps(out, ensure_ascii=False, indent=1)[:12000])
if __name__ == '__main__': main()
