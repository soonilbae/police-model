"""045 원천 삭제 전 확인 — 라벨 reference_date 엑셀 일련번호가 원천 날짜로 정확히 환산되는가, search_query/URL 차이의 정체. 읽기 전용."""
import sys, datetime; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
import importlib.util as iu
sp = iu.spec_from_file_location('pd', '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan/p_dialog.py')
sys.argv = [sys.argv[0], 'knowledge']; pd = iu.module_from_spec(sp); sp.loader.exec_module(pd); R = pd.R
def main():
    c = collections.Counter(); qex = []; uex = []; bad = []
    for row in [r for r in members(R) if r['kind'] == '라벨']:
        L = load_json(f'{R}/{row["path"]}'); lu = {str(u['utterance_id']).split('.')[-1]: u for u in L['utterances']}
        d = row['path'].split('/')[0]; s = f'{R}/{"source/TS_" if row["split"] == "Training" else "source/VS_"}{d[3:]}/{os.path.basename(row["path"])[:-5]}.tsv'
        _, rows, _ = pd.tsv_rows(s)
        for r in rows:
            u = lu.get(r['utterance_id'])
            if not u: continue
            ld = str(u.get('reference_date') or ''); rd = (r.get('reference_date') or '').replace('/', '-')
            if re.fullmatch(r'\d{5}(\.0)?', ld):
                conv = (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(ld)))).isoformat()
                c['엑셀 일련번호 → 환산 = 원천' if conv == rd else '엑셀 일련번호 → 환산 ≠ 원천'] += 1
                if conv != rd and len(bad) < 5: bad.append((ld, conv, rd))
            if (r.get('search_query') or '') != (u.get('search_query') or ''):
                c['search_query 다름'] += 1
                if len(qex) < 6: qex.append((r.get('search_query'), u.get('search_query')))
            if (r.get('search_URL') or '') != (u.get('search_URL') or ''):
                if len(uex) < 4: uex.append((r.get('search_URL'), u.get('search_URL')))
    out = {'counts': dict(c), 'bad': bad, 'query_examples': qex, 'url_examples': uex}
    write_part('x_045_meta', out); print(json.dumps(out, ensure_ascii=False, indent=1))
if __name__ == '__main__': main()
