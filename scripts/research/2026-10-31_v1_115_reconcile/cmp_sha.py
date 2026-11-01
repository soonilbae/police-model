import collections,re
v2=collections.defaultdict(set); rows=[]
for l in open('sha.tsv',encoding='utf-8'):
    c,s,n,z=l.rstrip('\n').split('\t')
    if c.startswith('v2'): v2[c].add(s)
    else: rows.append((c,s))
allv2=set().union(*v2.values())
cnt=collections.Counter(); hit=collections.Counter()
for c,s in rows:
    k=re.sub(r'_\d\d\..*','',c); k=re.sub(r'/(T|V)([SL])_?.*',lambda m:'/'+m.group(1)+m.group(2),k) if False else k
    k=re.sub(r'/([TV][SL])_.*',r'/\1',c)
    k=re.sub(r'/([TV][SL])_?\d?\..*$',r'/\1',k)
    # keep 판례/심결례 distinction
    m=re.search(r'/([TV][SL])_(\d)?\.?(판례|심결례)?',c)
    kk=c.split('/')[0]+'/'+c.split('/')[1]+'/'+(c.split('/')[2] if len(c.split('/'))>2 else '')
    kk=re.sub(r'_\d\d\..*$','',kk)
    cnt[kk]+=1
    for name,ss in v2.items():
        if s in ss: hit[(kk,name)]+=1
for k in sorted(cnt): print(k,cnt[k],{n:hit[(k,n)] for n in v2 if hit[(k,n)]})
print({k:len(v) for k,v in v2.items()})
