import hashlib,os,sys
d=sys.argv[1]; h=hashlib.md5(); n=0
for root,_,fs in os.walk(d):
    for f in fs:
        pass
items=[]
for root,_,fs in os.walk(d):
    for f in fs:
        p=os.path.join(root,f); items.append((f,hashlib.md5(open(p,'rb').read()).hexdigest()))
items.sort()
for f,m in items: h.update((f+m).encode())
print(len(items),h.hexdigest())
