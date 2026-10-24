"""Rule-level table: relevance tier + body quality metrics (uses admrul_rules). Read-only on corpus."""
import sys, json, re, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-15_doc_screen')
import pandas as pd
import admrul_rules as AR
BASE = '/DATA/police-model/corpus/lawcorpus/admrul'
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
nows = lambda s: len(re.sub(r'\s', '', s))
rows = []
for l in open(f'{BASE}/admrules.jsonl'):
    d = json.loads(l)
    name = d.get('행정규칙명') or ''
    arts = [s for s in (d.get('조문') or []) if isinstance(s, str)]
    jo = '\n'.join(arts)
    bu = '\n'.join((b.get('text') or '') if isinstance(b, dict) else str(b) for b in (d.get('부칙') or []))
    reason = d.get('제개정이유') or ''
    if not isinstance(reason, str): reason = json.dumps(reason, ensure_ascii=False)
    annex = d.get('별표') or []
    at = ''.join((x.get('text') or '') for x in annex)
    ak = collections.Counter(x.get('별표구분') for x in annex)
    mt, mr = AR.tier_meta(d.get('소관부처명'), d.get('행정규칙종류'), name)
    tier, why = AR.tier_final(mt, mr, jo, name)
    q = AR.rule_quality(name, arts, bu)
    rows.append(dict(
        rule_key=f"{d['행정규칙ID']}_{d['행정규칙일련번호']}", 행정규칙ID=d['행정규칙ID'], 일련번호=d['행정규칙일련번호'], 행정규칙명=name,
        종류=d.get('행정규칙종류'), 소관부처명=d.get('소관부처명'), 상위부처명=d.get('상위부처명'), 담당부서=d.get('담당부서기관명'),
        발령일자=d.get('발령일자'), 시행일자=d.get('시행일자'), 조문형식여부=d.get('조문형식여부'),
        tier_meta=mt, tier_meta_reason=mr, tier=tier, tier_reason=why, **q,
        n_jo=len(arts), chars_jo=len(jo), chars_bu=len(bu), chars_reason=len(reason),
        nows_jo=nows(jo), nows_bu=nows(bu), nows_reason=nows(reason),
        n_annex=len(annex), n_annex_byeolpyo=ak.get('별표', 0), n_annex_byeolji=ak.get('별지', 0),
        chars_annex_api=len(at), box_ratio_annex_api=(len(AR.BOX_RE.findall(at)) / len(at)) if at else 0.0,
        n_attach=len(d.get('첨부파일') or [])))
df = pd.DataFrame(rows)
df.to_parquet(f'{OUT}/rules_base.parquet', index=False)
print(df.tier.value_counts().to_dict(), (df.tier != df.tier_meta).sum(), 'promoted by body')
