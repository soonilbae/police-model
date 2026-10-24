"""Step11: verify that gap-based re-extraction restores word spacing for 'nospace' docs (sample)."""
import sys, json, re, random
from multiprocessing import Pool
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
HG=re.compile(r"[가-힣]+")
def toklen(t):
    toks=HG.findall(t); return sum(map(len,toks))/max(len(toks),1)
def gap_text(pg):
    raw=pg.get_text('rawdict'); out=[]
    for b in raw['blocks']:
        for l in b.get('lines',[]):
            prev=None; s=''
            for sp in l['spans']:
                for ch in sp['chars']:
                    x0=ch['bbox'][0]
                    if prev is not None and x0-prev>0.15*sp['size'] and ch['c']!=' ': s+=' '
                    s+=ch['c']; prev=ch['bbox'][2]
            out.append(s)
    return '\n'.join(out)
def run(p):
    try:
        doc=pymupdf.open(p); i=min(3,doc.page_count-1); pg=doc[i]
        a=pg.get_text(); b=gap_text(pg); return p, round(toklen(a),2), round(toklen(b),2), b[:160].replace('\n',' ')
    except Exception as e: return p,None,None,str(e)
if __name__=='__main__':
    paths=[l.strip() for l in open(sys.argv[1])]
    with Pool(32) as pool: res=pool.map(run,paths)
    ok=[r for r in res if r[1] is not None]
    before=[r[1] for r in ok]; after=[r[2] for r in ok]
    print('n',len(ok),'median toklen before',sorted(before)[len(before)//2],'after',sorted(after)[len(after)//2],'after<=4.5:',sum(a<=4.5 for a in after))
    for r in ok[:6]: print(r[1],r[2],r[3])
