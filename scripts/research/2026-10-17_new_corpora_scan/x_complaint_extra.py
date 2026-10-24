"""민원 2종 보충 — 엄격 경찰 관련(경찰·치안·범죄·112·수사·형사) 카테고리/본문 비율, 'ㅇㅇ' 마스킹, _x000D_ 찌꺼기, 공무원 실명·직통번호 노출."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
import p_complaint as P

STRICT = re.compile(r'경찰|치안|범죄|112|수사|형사|파출소|지구대|교통사고|음주운전|보이스피싱|스토킹|폭행|절도')
TRAFFIC = re.compile(r'교통|운전|면허|주차|도로|버스|택시|철도|자동차')
OFFICIAL = re.compile(r'[가-힣]{2,4}\s?(?:주무관|사무관|서기관|담당자|팀장|과장)\s?[,(]?\s?\(?(?:0\d{1,2}|1[56]\d{2})[-)]\d{3,4}-?\d{0,4}|(?:주무관|담당자|담당)\s?[가-힣]{3}(?![가-힣])\s?[,(]?\s?\(?0\d{1,2}-\d{3,4}-\d{4}')

def main():
    out = {}
    for which in ('civil', 'public'):
        KEY, ROOT = P.CFG[which]
        rows = [r for r in members(ROOT) if r['kind'] == '원천']
        c = collections.Counter(); ex = collections.defaultdict(list)
        for r in rows:
            for rec in load_json(f'{ROOT}/{r["path"]}'):
                t = rec.get('consulting_content') or ''; cat = rec.get('consulting_category') or ''
                c['records'] += 1
                if STRICT.search(cat): c['strict_police_category'] += 1
                if STRICT.search(t): c['strict_police_in_content'] += 1
                if TRAFFIC.search(cat): c['traffic_category'] += 1
                if 'ㅇㅇ' in t or 'ㅇ ㅇ' in t: c['mask_ㅇㅇ'] += 1
                if '_x000D_' in t: c['x000D_records'] += 1; c['x000D_count'] += t.count('_x000D_')
                m = OFFICIAL.search(t)
                if m:
                    c['official_name_phone'] += 1
                    if len(ex['official']) < 4: ex['official'].append({'file': r['path'], 'hit': m.group(0)})
                m = STRICT.search(t)
                if m and len(ex['police']) < 6:
                    i = m.start(); ex['police'].append({'file': r['path'], 'cat': cat, 'ctx': t[max(0, i - 60): i + 80].replace('\n', ' ')})
        out[KEY] = {'counts': dict(c), 'examples': dict(ex)}
    json.dump(out, open(f'{OUT}/parts/complaint_extra.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
