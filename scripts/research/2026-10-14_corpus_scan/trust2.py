import json,os,sys,collections,re
d=sys.argv[1]; ref=re.compile('답변(을 )?(드릴|할) 수 없|답변드릴 수 없|모르겠|대답할 수 없|제공할 수 없')
c=collections.Counter(); n=collections.Counter(); police=collections.Counter(); pk=re.compile('경찰|수사|검찰|범죄|불법|처벌|마약|폭행|사기|112')
for fn in os.listdir(d):
    g=fn.rsplit('_',1)[0]
    if g=='Honesty_train': continue
    r=json.load(open(os.path.join(d,fn))); n[g]+=1
    for i in range(1,6):
        if ref.search(r['Candidate_answer']['ans%d'%i]): c[(g,i)]+=1
    if pk.search(r['Prompt']): police[(g,r['Category'])]+=1
print(n); print(sorted(c.items())); print(police)
