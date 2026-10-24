"""017 뉴스 기사 기계독해 — 라벨 8파일·원천 8파일 전수. 원천 결함 파일은 메모리에서만 끝 쉼표를 걷어 읽는다(파일 불변)."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *

KEY = 'aihub_news_mrc'
ROOT = f'{CORPUS}/replay/뉴스_기사_기계독해_데이터'
TASKS = ['span_extraction', 'span_inference', 'text_entailment', 'unanswerable']

def load_lenient(p):
    """strict → (문자열 안 날 제어문자 허용) → (+ 배열 끝 쉼표 제거). 어느 단계에서 읽혔는지 돌려준다."""
    with open(p, 'rb') as f: b = f.read()
    if b[:3] == b'\xef\xbb\xbf': b = b[3:]
    s = b.decode('utf-8')
    try: return json.loads(s), 'strict'
    except json.JSONDecodeError: pass
    try: return json.loads(s, strict=False), 'control_char_allowed'
    except json.JSONDecodeError: pass
    s2 = re.sub(r',\s*(\]\s*\}\s*)$', r'\1', s)
    return json.loads(s2, strict=False), 'control_char_allowed+trailing_comma_removed'

def main():
    part = {'key': KEY, 'root': ROOT, 'tasks': {}}
    all_ctx = {}  # (split, task) -> {context_id: hash}
    ctx_text_split = collections.defaultdict(set)
    qtype = collections.Counter(); impossible = collections.Counter()
    src_cls = collections.Counter(); cls_code = collections.Counter(); pub = collections.Counter()
    sch_l = Schema(); sch_s = Schema()
    ans_ok = collections.Counter(); ans_text = collections.Counter()
    qa_total = 0; ctx_chars = 0; ctx_seen = set(); uniq_ctx_chars = 0
    res = Reservoir(5); tok = []
    q_per_ctx = Dist(); qtext_h = collections.Counter(); qa_split = collections.defaultdict(set)
    rnd = random.Random(SEED)
    for split, pl, ps in [('Training', 'TL', 'TS'), ('Validation', 'VL', 'VS')]:
        for t in TASKS:
            L, _ = load_lenient(f'{ROOT}/{pl}_{t}.json')
            S, mode = load_lenient(f'{ROOT}/source/{ps}_{t}/{ps}_{t}.json')
            sch_l.add(L['data'][0]); sch_s.add(S['data'][0])
            lctx = {}; ldoc = set(); nq = 0
            for d in L['data']:
                ldoc.add(d['doc_id'])
                src_cls[d.get('doc_source')] += 1; cls_code[(d.get('doc_class') or {}).get('code')] += 1
                pub[str(d.get('doc_published'))[:4]] += 1
                for p in d['paragraphs']:
                    c = p['context']; cid = str(p['context_id'])
                    lctx[cid] = c
                    h = hsha(c); ctx_text_split[h].add(split)
                    if h not in ctx_seen: ctx_seen.add(h); uniq_ctx_chars += len(c)
                    ctx_chars += len(c)
                    q_per_ctx.add(len(p['qas']))
                    for q in p['qas']:
                        nq += 1; qa_total += 1
                        qtype[(t, q.get('qa_type'))] += 1
                        impossible[(t, q.get('is_impossible'))] += 1
                        a = q.get('answers') or {}
                        txt = a.get('text'); st = a.get('answer_start')
                        if t == 'text_entailment': ans_text[str(txt)] += 1
                        if isinstance(st, int) and isinstance(txt, str) and txt:
                            ans_ok[(t, c[st:st + len(txt)] == txt)] += 1
                        else:
                            ans_ok[(t, 'no_span')] += 1
                        qtext_h[hsha(q['question'])] += 1; qa_split[hsha(q['question'] + c)].add(split)
                    res.add(lambda d=d, p=p: {'task': t, 'split': split, 'doc': trunc({k: v for k, v in d.items() if k != 'paragraphs'}), 'paragraph': trunc(p, 1500)})
            sctx = {}; sdoc = set()
            for d in S['data']:
                sdoc.add(d['doc_id'])
                for p in d['paragraphs']: sctx[str(p['context_id'])] = p['context']
            # 원천 ↔ 라벨 대조(전수 + 표본 200)
            common = set(lctx) & set(sctx)
            rel = collections.Counter(cmp_text(lctx[c], sctx[c]) for c in common)
            s200 = rnd.sample(sorted(sctx), min(200, len(sctx)))
            rel200 = collections.Counter(cmp_text(lctx[c], sctx[c]) if c in lctx else '라벨에 없음' for c in s200)
            only_src = sorted(set(sctx) - set(lctx))
            part['tasks'][f'{split}/{t}'] = {
                'label_docs': len(ldoc), 'label_contexts': len(lctx), 'label_qas': nq,
                'source_docs': len(sdoc), 'source_contexts': len(sctx), 'source_parse': mode,
                'paired_contexts': len(common), 'only_in_source': len(only_src), 'only_in_label': len(set(lctx) - set(sctx)),
                'only_in_source_example': [{'context_id': c, 'context': sctx[c][:300]} for c in only_src[:2]],
                'relation_all': dict(rel), 'relation_sample200': dict(rel200),
                'source_bytes': os.path.getsize(f'{ROOT}/source/{ps}_{t}/{ps}_{t}.json'),
            }
            for c in rnd.sample(sorted(lctx), min(40, len(lctx))): tok.append(lctx[c])
    # 같은 지문이 여러 과제·split 에
    part.update({
        'qa_total': qa_total, 'context_chars_total(과제별 중복 포함)': ctx_chars, 'unique_context_texts': len(ctx_seen),
        'unique_context_chars': uniq_ctx_chars,
        'context_text_in_both_splits': sum(1 for v in ctx_text_split.values() if len(v) > 1),
        'qa_type': {f'{a}/{b}': v for (a, b), v in sorted(qtype.items(), key=str)},
        'is_impossible': {f'{a}/{b}': v for (a, b), v in sorted(impossible.items(), key=str)},
        'answer_span_ok': {f'{a}/{b}': v for (a, b), v in sorted(ans_ok.items(), key=str)},
        'entailment_answer_text': top(ans_text, 10),
        'q_per_context': q_per_ctx.out(),
        'question_text_dup_extra': sum(v - 1 for v in qtext_h.values() if v > 1),
        'qa_pair_in_both_splits': sum(1 for v in qa_split.values() if len(v) > 1),
        'doc_source': top(src_cls, 25), 'doc_class_code': top(cls_code, 20), 'published_year': sorted(pub.items()),
        'schema_label': sch_l.out(), 'schema_source': sch_s.out(),
    })
    write_part(KEY, part); write_samples(KEY, res.items); write_tok_input(KEY, tok)
    print(json.dumps({k: v for k, v in part.items() if not k.startswith('schema')}, ensure_ascii=False, indent=1)[:9000])

if __name__ == '__main__':
    main()
