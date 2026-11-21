"""경찰 출제 법령 목록 파일 짓기 (D2-0628 ①).
기준 = 소관 경찰청 ∪ 2022~2025 기출 3 문항 이상 언급 법령. 입력 work/police-statutes/police_statutes.tsv (count_police_statutes.py 산출).
출력 recipes/police/clean_tables/police_statute_ids.tsv — 주석 머리 + 열(법령ID·법령명·소관경찰청·기출문항수), 법령ID 오름차순. 같은 입력이면 바이트 같음.
사용: python3 -I make_police_statute_ids.py <출력 경로>
"""
import csv, hashlib, sys

SRC = '/DATA/police-model/work/police-statutes/police_statutes.tsv'
MIN_EXAM = 3

rows = []
with open(SRC, encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        pol = int(r['소관=경찰청'])
        ex = int(r['기출_언급_문항수'])
        if pol == 1 or ex >= MIN_EXAM:
            rows.append((r['법령ID'], r['법령명'], pol, ex))
rows.sort()
ids = [r[0] for r in rows]
assert len(ids) == len(set(ids)), 'duplicate law id'
n_pol = sum(1 for r in rows if r[2] == 1)
n_ex = sum(1 for r in rows if r[3] >= MIN_EXAM)
src_sha = hashlib.sha256(open(SRC, 'rb').read()).hexdigest()
head = [
    '# 경찰 출제 법령 목록 — 경찰 몫에 넣는 법령 조문 과제의 법령 기준(사람 결정 D2-0628 ①): 소관 경찰청 ∪ 2022~2025 기출 %d 문항 이상 언급. 손으로 고치지 않음.' % MIN_EXAM,
    '# 짓는 곳 scripts/research/2026-11-22_police-statutes/make_police_statute_ids.py ← work/police-statutes/police_statutes.tsv (sha256 %s; count_police_statutes.py 산출).' % src_sha,
    '# 법령 %d 건 = 소관 경찰청 %d ∪ 기출 %d 문항 이상 %d (겹침 %d). 법령ID = 법령 문서 id 앞 6자리(law-sft 레코드 source_doc_id 와 대조). 기출 문항수는 2026 봉인 제외.' % (len(rows), n_pol, MIN_EXAM, n_ex, n_pol + n_ex - len(rows)),
    '법령ID\t법령명\t소관경찰청\t기출문항수',
]
with open(sys.argv[1], 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(head) + '\n')
    for r in rows:
        f.write('%s\t%s\t%d\t%d\n' % r)
print(len(rows), n_pol, n_ex)
