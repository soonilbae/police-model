"""Corpus arbiter: a deterministic post-filter learned from the institution's OWN correctly-spaced text.
For each space the model predicts between eojeols a|b: merge when 'ab' is attested as one eojeol
far more often than 'a b' in the clean corpus. For each predicted eojeol w (unseen as a whole),
split at the position whose 'x y' bigram is strongly attested. Plus fixed rules (crime suffix 죄).
Porting target: prep (spacing.arbiter), counts file is a recipe artifact built by prep from clean docs."""
import re, pickle, collections, os
HGW=re.compile(r'^[가-힣]+$')
class Arbiter:
    def __init__(self, uni, bi, min_join=3, ratio=3.0):
        self.uni=uni; self.bi=bi; self.min_join=min_join; self.ratio=ratio
    @classmethod
    def train(cls, path, max_lines=None):
        uni=collections.Counter(); bi=collections.Counter()
        for i,l in enumerate(open(path)):
            if max_lines and i>=max_lines: break
            toks=l.split()
            uni.update(toks)
            bi.update(zip(toks,toks[1:]))
        uni={k:v for k,v in uni.items() if v>=2}; bi={k:v for k,v in bi.items() if v>=2}
        return cls(uni,bi)
    def save(self,p): pickle.dump((self.uni,self.bi),open(p,'wb'))
    @classmethod
    def load(cls,p,**kw):
        u,b=pickle.load(open(p,'rb')); return cls(u,b,**kw)
    def line(self, line):
        toks=line.split(' ')
        if len(toks)<2: return self.split_pass(toks, line)
        out=[toks[0]]
        for t in toks[1:]:
            a=out[-1]
            if a and t and HG_END(a) and HG_START(t):
                j=self.uni.get(a+t,0); s=self.bi.get((a,t),0)
                if j>=self.min_join and j>self.ratio*s:
                    out[-1]=a+t; continue
            out.append(t)
        return self.split_pass(out, None)
    def split_pass(self, toks, orig):
        res=[]
        for w in toks:
            if len(w)>=4 and self.uni.get(w,0)<self.min_join and HGW.match(w):
                best=None
                for i in range(1,len(w)):
                    x,y=w[:i],w[i:]
                    s=self.bi.get((x,y),0)
                    if s>=self.min_join and s>self.ratio*self.uni.get(w,0) and (best is None or s>best[0]): best=(s,i)
                if best: res.extend([w[:best[1]],w[best[1]:]]); continue
            res.append(w)
        return ' '.join(res)
    def __call__(self, text):
        t='\n'.join(self.line(l) for l in text.split('\n'))
        return CRIME_FIX.sub(r'\1죄', t)
def HG_END(a): return '가'<=a[-1]<='힣'
def HG_START(t): return '가'<=t[0]<='힣'
CRIME_FIX=re.compile(r'([가-힣]{2}) 죄(?=$|[\s\.,·)\]」’”]|[은는이가을를의와과도에로만])', re.M)
if __name__=='__main__':
    OUT='/DATA/police-model/work/research/2026-10-15_spacing'
    a=Arbiter.train(f'{OUT}/soy_train.txt'); a.save(f'{OUT}/arbiter_counts.pkl'); print(len(a.uni),len(a.bi))
    print(a('성폭력 범죄의 처벌과 디지털 성범죄 및 주거 침입 죄 그리고 상해 죄는\n하여야한다 경찰 법'))
