import sys,struct,re
d=open(sys.argv[1],'rb').read()
names=[]
for m in re.finditer(b'PK\x03\x04',d):
    o=m.start()
    try:
        ver,flag,meth,t,dt,crc,cs,us,nl,el=struct.unpack('<HHHHHIIIHH',d[o+4:o+30])
        n=d[o+30:o+30+nl]
        names.append(n.decode('utf-8' if flag&0x800 else 'cp949','replace'))
    except Exception: pass
print(len(names), names[:3], names[-3:])
print('central dir present:', b'PK\x01\x02' in d, 'EOCD:', b'PK\x05\x06' in d[-70000:])
