import json,sys,collections,statistics
d=sys.argv[1]
L=json.load(open(d+'/RMlabel.json'))['data_info']; D={r['data_id']:r for r in json.load(open(d+'/RMdata.json'))['data_info']}
pos=collections.Counter(); same=0; lenby=collections.defaultdict(list); dupans=0; first_long=0
for r in L:
    for i in range(1,6):
        a=r['answer%02d'%i]; pos[(i,a['ranking'])]+=1; lenby[a['ranking']].append(len(a['contents']))
    if all(r['answer%02d'%i]['contents']==D[r['data_id']]['answer%02d'%i]['contents'] for i in range(1,6)): same+=1
    cs=[r['answer%02d'%i]['contents'] for i in range(1,6)]
    if len(set(cs))<5: dupans+=1
print('pos-rank',sorted(pos.items())[:10]); print('identical contents to RMdata',same,len(L)); print('dup answers within item',dupans)
for k in sorted(lenby): print('rank',k,'mean len',statistics.mean(lenby[k]))
