"""blend 산출 읽기 — bin/idx 를 문서로 되살림(읽기만). 사용: .venv/bin/python -I"""
import json, struct, io, zstandard, numpy as np
from tokenizers import Tokenizer
ROOT='/DATA/police-model/output/mix/blend-main-qwen3-4b/2dd8eddc82e8'
TOK='/DATA/police-model/output/ckpt/model-tokenizer.qwen3-4b-base/23566be1e0d4/tokenizer/tokenizer.json'
def zl(f):
    d=zstandard.ZstdDecompressor().stream_reader(open(f,'rb'))
    return [json.loads(l) for l in io.TextIOWrapper(d,encoding='utf8')]
def idx(ds):
    b=open(f'{ROOT}/data/{ds}.idx','rb').read()
    assert b[:9]==b'MMIDIDX\x00\x00'
    ver,=struct.unpack('<Q',b[9:17]); dt,=struct.unpack('<B',b[17:18])
    n,=struct.unpack('<Q',b[18:26]); nd,=struct.unpack('<Q',b[26:34])
    off=34
    lens=np.frombuffer(b,dtype='<i4',count=n,offset=off); off+=4*n
    ptr=np.frombuffer(b,dtype='<i8',count=n,offset=off)
    return dt,lens,ptr
def load(ds):
    dt,lens,ptr=idx(ds)
    mm=np.memmap(f'{ROOT}/data/{ds}.bin',dtype='<i4',mode='r')
    return mm,lens,ptr
