import json,sys,os
C=sys.argv[1]
for f in sorted(os.listdir(C)):
    o=json.load(open(os.path.join(C,f),encoding='utf-8-sig'))
    print('=====',f,type(o).__name__, list(o.keys()) if isinstance(o,dict) else len(o))
    d=o['data'] if isinstance(o,dict) and 'data' in o else o
    print(' data len',len(d))
    s=json.dumps(d[0],ensure_ascii=False)
    print(s[:1800])
    if f.startswith('VL'): continue
