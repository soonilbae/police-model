import json, glob, os
import zstandard
ROOT = "/tmp/ts-real4/output/trainset"
REAL = "/DATA/police-model/output"
SRCS = ["law","precedent","aihub-115","aihub-criminal","aihub-admin","aihub-civil","aihub-mrc016","aihub-mrc151","aihub-news-mrc"]
def rundir(src, kind):
    ds = glob.glob(f"{ROOT}/{src}-trainset-{kind}/*/manifest.json")
    return os.path.dirname(ds[0]) if ds else None
def iter_jsonl_zst(path):
    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as f:
        with dctx.stream_reader(f) as r:
            buf = b""
            while True:
                chunk = r.read(1 << 22)
                if not chunk:
                    break
                buf += chunk
                *lines, buf = buf.split(b"\n")
                for ln in lines:
                    if ln:
                        yield json.loads(ln)
            if buf.strip():
                yield json.loads(buf)
def records(src, kind):
    d = rundir(src, kind)
    if not d: return
    for p in sorted(glob.glob(d + "/records/*.jsonl.zst")):
        yield from iter_jsonl_zst(p)
def measures(src, kind):
    d = rundir(src, kind)
    return json.load(open(d + "/measures.json")) if d else None
def manifest(src, kind):
    d = rundir(src, kind)
    return json.load(open(d + "/manifest.json")) if d else None
