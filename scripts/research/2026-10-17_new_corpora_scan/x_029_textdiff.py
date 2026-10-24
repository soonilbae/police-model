"""029 text(정제) 와 original_text(원문) 차이 — 무엇이 지워졌나(표본 20,000행). 정제가 낱말을 붙였나(가운뎃점·괄호 제거 후 공백 없음)."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
import difflib, unicodedata
import p_029 as P

def main():
    tsvs = sorted(f'{P.ROOT}/source/{d}/{f}' for d in os.listdir(f'{P.ROOT}/source') for f in os.listdir(f'{P.ROOT}/source/{d}'))
    rows = P.sample_rows(tsvs, 20000, SEED + 11)
    c = collections.Counter(); rem = collections.Counter(); ins = collections.Counter(); glue = 0; ex = []
    for _, l in rows:
        cols = l.split('\t')
        if len(cols) != 6: continue
        o, t = cols[1], cols[2]; c['rows'] += 1
        if o == t: continue
        c['diff'] += 1
        sm = difflib.SequenceMatcher(None, o, t, autojunk=False)
        g = False
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op in ('delete', 'replace'):
                for ch in o[i1:i2]: rem[unicodedata.category(ch) + ':' + ch if not ch.isalnum() else ('한글' if '가' <= ch <= '힣' else ('영문' if ch.isascii() and ch.isalpha() else ('숫자' if ch.isdigit() else ('한자' if '一' <= ch <= '鿿' else '기타문자'))))] += 1
                # 지워진 자리 양옆이 둘 다 한글이고 text 에서 공백 없이 붙었나
                if i1 > 0 and i2 < len(o) and '가' <= o[i1 - 1] <= '힣' and '가' <= o[i2] <= '힣' and not o[i1:i2].isspace() and ' ' not in o[i1:i2] and (op == 'delete'):
                    g = True
            if op in ('insert', 'replace'):
                for ch in t[j1:j2]: ins[ch if not ch.isalnum() else ('한글' if '가' <= ch <= '힣' else '기타')] += 1
        if g:
            glue += 1
            if len(ex) < 8: ex.append({'original_text': o[:150], 'text': t[:150]})
    out = {'rows': c['rows'], 'diff_rows': c['diff'], 'glued_rows(한글-기호-한글 → 한글한글)': glue,
           'removed_chars_top': top(rem, 30), 'inserted_chars_top': top(ins, 15), 'glue_examples': ex}
    json.dump(out, open(f'{OUT}/parts/aihub_books_textdiff.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
