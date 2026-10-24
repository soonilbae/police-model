"""parts/*.json → scan.json(요약 행 + 원자료). scan.md 는 사람이 읽는 판독문으로 따로 쓴다(수치는 이 파일과 맞춘다). 읽기 전용."""
import sys, glob; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
def P(k): return json.load(open(f'{OUT}/parts/{k}.json', encoding='utf-8'))
def main():
    parts = {os.path.basename(p)[:-5]: json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(f'{OUT}/parts/*.json'))}
    tok = parts['tokens']; dp = parts['delete_plan']
    s, k, e, n = parts['aihub_summary_report'], parts['aihub_knowledge_dialog'], parts['aihub_empathy_dialog'], parts['aihub_national_archives']
    w = parts['x_119_words']
    rows = [
        {'key': 'aihub_summary_report', 'records': s['label_files'], 'unit': '지문(원문 단락)+요약', 'declared': 183000,
         'chars_unique_passage': s['unique_passage_chars'], 'tokens_est': round(s['unique_passage_chars'] * tok['aihub_summary_report']['tok_per_char']),
         'summary_chars': s['summary_chars'], 'summary_tokens_est': round(s['summary_chars'] * tok['aihub_summary_report__summary']['tok_per_char']),
         'link': 'stem 165,071/165,071, 원천 = 라벨 − Annotation 100%', 'source_verdict': '삭제(이미 실행 2026-10-17T12:33:55)',
         'source_bytes': dp['aihub_summary_report']['total_bytes']},
        {'key': 'aihub_knowledge_dialog', 'records': k['sessions'], 'utterances': k['utterances'], 'declared': [18278, 376777],
         'chars': k['chars'], 'tokens_est': round(k['chars'] * tok['aihub_knowledge_dialog']['tok_per_char']), 'reference_chars': k['ref_chars'],
         'link': 'stem 16,449/16,449 + (id, utterance_id)', 'source_rel': k['src_rel'], 'source_verdict': '삭제 후보', 'source_bytes': dp['aihub_knowledge_dialog']['total_bytes']},
        {'key': 'aihub_empathy_dialog', 'records': e['sessions'], 'utterances': e['utterances'], 'declared': [31821, 472055],
         'chars': e['chars'], 'tokens_est': round(e['chars'] * tok['aihub_empathy_dialog']['tok_per_char']),
         'link': 'stem 28,638/28,638 + (id, utterance_id)', 'source_rel': e['src_rel'], 'source_verdict': '삭제(이미 실행 2026-10-17T12:33:55)', 'source_bytes': dp['aihub_empathy_dialog']['total_bytes']},
        {'key': 'aihub_national_archives', 'corpus_docs': n['corpus_docs'], 'corpus_chars': n['corpus_chars'], 'corpus_eojeol': w['eojeol'], 'declared_tokens': 304340415,
         'tokens_est': round(n['corpus_chars'] * tok['aihub_national_archives']['tok_per_char']), 'qa': n['qa_records'], 'harm': n['harm_records'],
         'harm_source_only': n['harm_source_only'], 'link': '말뭉치=원천만(라벨 없음); QA source_id→말뭉치 42,912/45,000; 유해 stem 9,504/10,164',
         'source_verdict': '유지(말뭉치 본문 정본·유해질의 초안/미라벨 660)', 'source_bytes': dp['aihub_national_archives']['total_bytes']},
    ]
    json.dump({'generated_by': 'scripts/research/2026-10-17_r3_corpora_scan/merge.py', 'summary_rows': rows, 'parts': parts},
              open(f'{OUT}/scan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(json.dumps(rows, ensure_ascii=False, indent=1))
if __name__ == '__main__': main()
