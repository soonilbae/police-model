import json,os,sys,re,collections
d=sys.argv[1]; dt=collections.Counter(); pol=collections.Counter(); seen=set(); mask=collections.Counter(); sumtrunc=0
for f in os.listdir(d):
    j=json.load(open(os.path.join(d,f)))
    info=j['info']; t=j['taskinfo']; s=t.get('sentences'); src=''.join(s) if isinstance(s,list) else (s or '')
    did=info.get('doc_id') or info.get('statute_name')
    typ=f.split('_')[1]
    if did in seen: continue
    seen.add(did)
    if typ=='심결례': dt[info.get('document_type')]+=1
    if '경찰' in src: pol[typ+'_경찰']+=1
    if re.search(r'수사|피의자|형사',src): pol[typ+'_수사/형사']+=1
    pol[typ+'_total']+=1
    if typ=='판결문':
        if re.search(r'\b[A-Z]\b',src): mask['letterAZ']+=1
        if '○' in src: mask['circle']+=1
        if re.search(r'\d{6}-\d{7}',src): mask['RRN_like']+=1
        if re.search(r'01\d-\d{3,4}-\d{4}',src): mask['phone_like']+=1
print(dt); print(pol); print(mask)
