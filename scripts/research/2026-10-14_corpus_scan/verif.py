import json,sys,os,re,collections
d,kind=sys.argv[1:3]
C=collections.defaultdict(collections.Counter)
YNQ=re.compile(r'(나요|습니까|까요|인가요|는가요|할까요|됩니까|있나요|없나요)\?\s*$')
WH=re.compile(r'(무엇|어떤|어떻게|왜|언제|누구|얼마|몇|어디|무슨|어느)')
YES=re.compile(r'^[^.]{0,200}?(해당합니다|해당한다고|있습니다|됩니다|인정됩니다|가능합니다|위반한 것입니다|위반입니다|타당합니다|적법합니다|허용됩니다)')
NO=re.compile(r'^[^.]{0,200}?(해당하지 않|없습니다|되지 않|인정되지 않|불가능|위반하지 않|허용되지 않|아닙니다|볼 수 없)')
CTX=re.compile(r'(이 사건|본 사건|해당 사건|청구인|피고인|원고|피고|원심|피청구인|피해자|진정인|위 사건|이 판결)')
ART=re.compile(r'제\d+조(의\d+)?')
for f in os.listdir(d):
    j=json.load(open(os.path.join(d,f),encoding='utf-8'))
    if kind=='ms':
        m=re.match(r'민사법_(\S+?)_(질의응답|요약)_',f); key=m.group(1)+'/'+m.group(2); t=j['taskinfo']; q=t.get('input') or ''; a=t.get('output') or ''; sm=''
    else:
        m=re.match(r'H[SJ]_([BPKH])_\d+_(QA|SUM)_',f); key=m.group(1)+'/'+m.group(2); q=j['label'].get('input') or ''; a=j['label'].get('output') or ''; sm=j['info'].get('smClass','')
    if not q: continue
    c=C[key]; c['n']+=1
    yn= bool(YNQ.search(q)) and not WH.search(q)
    if yn:
        c['ynQ']+=1
        first=a.split('.')[0]
        y=bool(YES.search(first)); n=bool(NO.search(first))
        if y!=n: c['ynQ_polarity_clear']+=1
    if CTX.search(q): c['q_context_dependent']+=1
    if sm: 
        c['has_smClass']+=1
        arts=ART.findall(a); 
        if sm.split()[0] in a: c['ans_contains_smClass']+=1
    if re.match(r'^\s*\S*(법|령|규칙)\s*(「[^」]+」\s*)?제\d+조',a) or re.match(r'^\s*「[^」]+」\s*제\d+조',a): c['ans_starts_statute_cite']+=1
for k,c in sorted(C.items()):
    n=c['n']; print(k,{kk:(v,f'{v/n*100:.0f}%') for kk,v in c.items()})
