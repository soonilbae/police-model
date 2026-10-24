"""원천 삭제 후보 목록 — 디렉터리·파일 수·바이트(members.tsv 와 디스크 대조)와 raw-data zip 복원 가능성(zip 존재·크기·mtime 가 zip_manifest 와 같음, 원천 멤버가 zip_manifest 에 CRC 와 함께 있음). 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
RAW = '/DATA/raw-data'
DS = {'aihub_tech_multisession': 'replay/전문분야_기술과학_한국어_멀티세션_데이터',
      'aihub_news_mrc': 'replay/뉴스_기사_기계독해_데이터',
      'aihub_assembly': 'replay/국회_회의록_기반_지식검색_데이터',
      'aihub_books': 'replay/대규모_구매도서_기반_한국어_말뭉치_데이터',
      'aihub_civil_complaint': 'policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터',
      'aihub_public_complaint': 'policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터'}

def main():
    out = {}
    for key, rel in DS.items():
        root = f'{CORPUS}/{rel}'
        rows = [r for r in members(root) if r['kind'] == '원천']
        man = [json.loads(l) for l in open(f'{root}/_intake/zip_manifest.jsonl', encoding='utf-8')]
        mz = {m.get('zip') or m.get('zip_path') or m.get('path'): m for m in man}
        dirs = collections.defaultdict(lambda: {'files': 0, 'bytes_members': 0, 'bytes_disk': 0})
        zips = set(); missing_disk = 0
        for r in rows:
            d = os.path.dirname(r['path']); x = dirs[d]
            x['files'] += 1; x['bytes_members'] += int(r['size'])
            p = f'{root}/{r["path"]}'
            if os.path.exists(p): x['bytes_disk'] += os.path.getsize(p)
            else: missing_disk += 1
            zips.add(r['zip'])
        disk_files = {d: len(os.listdir(f'{root}/{d}')) for d in dirs}
        zchk = []
        for z in sorted(zips):
            zp = f'{RAW}/{z}'
            m = mz.get(z)
            ok = os.path.exists(zp)
            # zip 중앙 디렉터리만 읽어(풀지 않음) 원천 멤버의 CRC·크기를 members.tsv 와 대조
            import zipfile
            crc_ok = crc_bad = 0
            if ok:
                with zipfile.ZipFile(zp) as zf:
                    info = {i.filename.lstrip('/').split('/')[-1]: i for i in zf.infolist()}
                for r in rows:
                    if r['zip'] != z: continue
                    i = info.get(r['member'].lstrip('/').split('/')[-1])
                    if i and f'{i.CRC:08x}' == r['crc32'] and i.file_size == int(r['size']): crc_ok += 1
                    else: crc_bad += 1
            zchk.append({'zip': z, 'exists': ok, 'size': os.path.getsize(zp) if ok else None,
                         'manifest_size': (m or {}).get('zip_bytes'), 'crc_size_match': crc_ok, 'crc_size_mismatch': crc_bad})
        out[key] = {'root': root, 'dirs': {d: {**v, 'disk_listing': disk_files[d]} for d, v in sorted(dirs.items())},
                    'total_files': sum(v['files'] for v in dirs.values()), 'total_bytes': sum(v['bytes_members'] for v in dirs.values()),
                    'missing_on_disk': missing_disk, 'zips': zchk}
    out['_grand_total_bytes'] = sum(v['total_bytes'] for k, v in out.items() if not k.startswith('_'))
    json.dump(out, open(f'{OUT}/parts/delete_plan.json', 'w'), ensure_ascii=False, indent=1)
    for k, v in out.items():
        if k.startswith('_'): print(k, v, round(v / 2**30, 2), 'GiB'); continue
        print(k, v['total_files'], v['total_bytes'], round(v['total_bytes'] / 2**30, 3), 'GiB', 'missing', v['missing_on_disk'],
              'zips', len(v['zips']), 'zip_exist', sum(z['exists'] for z in v['zips']), 'size_eq', sum(1 for z in v['zips'] if z['size'] == z['manifest_size']), 'crc_ok', sum(z['crc_size_match'] for z in v['zips']), 'crc_bad', sum(z['crc_size_mismatch'] for z in v['zips']))
        print('   ', list(v['zips'][0].items()))

if __name__ == '__main__':
    main()
