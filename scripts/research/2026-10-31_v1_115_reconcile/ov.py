import collections
v1=[l.rstrip('\n').split('\t') for l in open('v1_docs.tsv',encoding='utf-8')]
v2=[l.rstrip('\n').split('\t') for l in open('v2_docs.tsv',encoding='utf-8')]
v2p=[r for r in v2 if r[1]=='p115_precedent']
print('v1 type', collections.Counter(r[3] for r in v1))
v2ids={r[3] for r in v2p}; v2cn={r[4] for r in v2p}
print('v2prec ids',len(v2ids),'cn',len(v2cn),'dup_group docs',sum(1 for r in v2 if r[5]!='None'))
c=collections.Counter(); ch=collections.Counter()
for r in v1:
    k=r[1].split('/')[0]
    inid = r[4] in v2ids if r[4] else None
    incn = r[5] in v2cn
    c[(k,'id_in_v2' if inid else ('noid' if inid is None else 'id_not_in_v2'),'cn_in_v2' if incn else 'cn_not')]+=1
    ch[(k,'id_in_v2' if inid else ('noid' if inid is None else 'id_not_in_v2'),'cn_in_v2' if incn else 'cn_not')]+=int(r[2])
for k in sorted(c): print(k,c[k],ch[k])
v1ids=collections.Counter(r[4] for r in v1 if r[4])
print('v1 distinct ids',len(v1ids),'dup ids docs',sum(v-1 for v in v1ids.values() if v>1))
v1cn=collections.Counter(r[5] for r in v1)
print('v1 distinct 사건번호',len(v1cn),'v2prec distinct',len(v2cn))
v1idset=set(v1ids)
print('v2 prec ids in v1', len(v2ids&v1idset),'of',len(v2ids))
# v2 dup docs
print('v2 dup docs',collections.Counter((r[1],r[5]!='None') for r in v2))
