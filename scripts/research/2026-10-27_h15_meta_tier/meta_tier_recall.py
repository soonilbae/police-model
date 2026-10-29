"""H15 설계 근거 — 학술 원천(KCI·DOAJ)의 변환 범위를 메타데이터만으로 정할 때 잃는 몫을 잰다.

2026-10-15 선별(scripts/research/2026-10-15_doc_screen/s4_relevance.py)의 등급 규칙 tier() 는
본문 밀도(ft_dens)와 첫 쪽 글(초록이 100자 미만일 때)을 씀. ingest 는 PDF 를 열지 않으므로(D2-0174 ①)
그 둘 없이 같은 규칙을 돌린 등급(메타 등급)과 기록된 등급을 원문 있는 논문(ft_status = ok)에서 견준다.
제품 코드가 아니다 — 이 수치는 사람에게 올릴 안건(Q2)의 근거이고 파이프라인 입력이 아니다(R1).
실행: python3 -I scripts/research/2026-10-27_h15_meta_tier/meta_tier_recall.py  (pandas·pyarrow 필요, 읽기만)
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/DATA/police-model')
SCREEN = ROOT / 'scripts/research/2026-10-15_doc_screen'
W = ROOT / 'work/research/2026-10-15_doc_screen/kci'
OUT = ROOT / 'work/research/2026-10-27_h15_meta_tier'
sys.path.insert(0, str(SCREEN))
import lexicon as L  # noqa: E402
import s4_relevance as S  # noqa: E402

TARGET_C_DOMAINS = {'사이버범죄·디지털수사'}  # config screening.academic.c_tier_include_domains 의 지금 값(D2-0219)


def in_scope(tier, dom):
    return tier in ('A', 'B') or (tier == 'C' and dom in TARGET_C_DOMAINS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m = pd.read_parquet(W / 'meta.parquet')
    dec = pd.read_parquet(W / 'kci_decisions.parquet')[['id', 'tier', 'tier_reason', 'primary_domain', 'decision']]
    tx = json.load(open(W / 'taxonomy.json'))
    m = m[m.ft_status == 'ok'].merge(dec, on='id', how='inner')
    rows = []
    for r in m.to_dict('records'):
        title = (r['title'] or '') + ' ' + (r['title_en'] or '')
        ab = (r['abstract'] or '') + ' ' + (r['abstract_en'] or '')
        pos, ns, ts, neg, nl, tl, hits = L.meta_score(title, r['keywords'] or '', ab)
        crim = len(S.CRIM_LAW.findall(title + ' ' + (r['keywords'] or '') + ' ' + ab))
        x = dict(r, pos=pos, nstrong=ns, tstrong=ts, neg=neg, nlaw=nl, tlaw=tl, hits=hits, crim_law=crim, ft_dens=np.nan)
        t_meta, why = S.tier(x)
        try:
            dm = json.loads(r['domains'] or '{}')
        except ValueError:
            dm = {}
        dom_meta = tx['labels'].get(max(dm, key=dm.get), '') if dm else '(none)'
        rows.append(dict(id=r['id'], source=r['source'], tier=r['tier'], tier_meta=t_meta, why_meta=why,
                         dom=r['primary_domain'], dom_meta=dom_meta, short_abstract=len(ab.strip()) < 100,
                         target=in_scope(r['tier'], r['primary_domain']),
                         target_meta=in_scope(t_meta, dom_meta)))
    d = pd.DataFrame(rows)
    rep = {}
    for src, g in d.groupby('source'):
        tgt = g[g.target]
        lost = tgt[~tgt.target_meta]
        extra = g[~g.target & g.target_meta]
        rep[src] = dict(
            pdf_records=len(g), target=len(tgt), target_meta=int(g.target_meta.sum()),
            lost=len(lost), recall=round(1 - len(lost) / max(len(tgt), 1), 4), extra=len(extra),
            lost_by_reason=Counter(f"{a}->{b}" for a, b in zip(lost.tier, lost.tier_meta)).most_common(),
            lost_short_abstract=int(lost.short_abstract.sum()),
            domain_changed=int((g.dom != g.dom_meta).sum()),
            tier_cross=pd.crosstab(g.tier, g.tier_meta).to_dict())
    (OUT / 'meta_tier_recall.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str))
    d.to_parquet(OUT / 'meta_tier_rows.parquet', index=False)
    print(json.dumps({k: {kk: v[kk] for kk in ('pdf_records', 'target', 'target_meta', 'lost', 'recall', 'extra', 'lost_short_abstract', 'domain_changed')} for k, v in rep.items()}, ensure_ascii=False, indent=1))
    for k, v in rep.items():
        print(k, 'lost', v['lost_by_reason'])


if __name__ == '__main__':
    main()
