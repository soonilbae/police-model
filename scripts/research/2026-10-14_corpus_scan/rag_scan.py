import json,sys,os,collections,re,random
d=sys.argv[1]
random.seed(0)
KW={'police':['경찰','파출소','지구대','순찰','112','수사관','경찰서','치안'],
 'criminal':['형법','형사','범죄','피의자','피고인','검찰','검사','기소','구속','체포','수사','살인','절도','사기죄','폭행','마약','성범죄','처벌'],
 'legal':['법률','판결','대법원','법원','조항','제\\d+조','시행령','헌법','소송','판례'],
 'admin':['행정','민원','공무원','지방자치','조례','고시','공고','부처','위원회','행정안전부']}
pat={k:re.compile('|'.join(v)) for k,v in KW.items()}
keys=collections.Counter();ckeys=collections.Counter()
stat=collections.defaultdict(lambda:[0,0,0])  # docs, chars, contents
cat=collections.Counter();catc=collections.Counter();inst=collections.Counter();instc=collections.Counter();ccl=collections.Counter()
dom=collections.Counter();domc=collections.Counter();ndocs=0;tot=0
samples=collections.defaultdict(list);lens=[];nametag=0;empty=0
titles=collections.Counter()
for fn in sorted(os.listdir(d)):
    a=json.load(open(os.path.join(d,fn)))
    pre=fn[:4]
    for r in a:
        keys.update(r.keys())
        txt=''.join(c.get('text','') for c in r.get('contents',[]))
        for c in r.get('contents',[]): ckeys.update(c.keys())
        n=len(txt); tot+=n; ndocs+=1; lens.append(n)
        if n==0: empty+=1
        nametag+=txt.count('<NAME>')
        s=stat[pre]; s[0]+=1; s[1]+=n; s[2]+=len(r.get('contents',[]))
        dc=r.get('data_category',{}); k=(dc.get('main'),dc.get('middle'),dc.get('sub'))
        cat[k]+=1; catc[k]+=n
        inst[r.get('data_institution')]+=1; instc[r.get('data_institution')]+=n; ccl[r.get('data_ccl')]+=1
        titles[r.get('data_title')]+=1
        if random.random()<0.05:
            h=txt[:5000]
            for kk,p in pat.items():
                if len(p.findall(h))>=3: dom[kk]+=1; domc[kk]+=n
            dom['_sampled']+=1; domc['_sampled']+=n
        if len(samples[pre])<2 and random.random()<0.01: samples[pre].append((r.get('data_title'),r.get('data_institution'),k,txt[:200].replace('\n',' ')))
    del a
print('docs',ndocs,'chars',tot,'tok_est',tot/2,'empty',empty,'<NAME>',nametag)
lens.sort();print('len median',lens[len(lens)//2],'p90',lens[int(len(lens)*.9)],'max',lens[-1])
print('keys',keys);print('ckeys',ckeys)
for p,s in sorted(stat.items()): print(p,s)
print('== cat');[print(k,v,catc[k]) for k,v in cat.most_common(60)]
print('== inst');[print(k,v,instc[k]) for k,v in inst.most_common(40)]
print('ccl',ccl)
print('dup titles',sum(v-1 for v in titles.values() if v>1))
print('dom',dom,domc)
for p,v in samples.items(): print(p,v)
