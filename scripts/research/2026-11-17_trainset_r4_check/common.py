import json, glob, os, sys
import zstandard
ROOT = "/tmp/ts5r4/root2/output/trainset"
REAL = "/DATA/police-model/output"
RUNS = {"sft": "aihub-019-trainset-sft/11c521095f9a", "rl": "aihub-019-trainset-rl/a373e23961cc",
        "pref": "aihub-019-trainset-pref/969affe4904d",
        "crim": "aihub-criminal-trainset-sft/e7f856e79063", "admin": "aihub-admin-trainset-sft/9003d4134dea",
        "sheet": "trainset-interp-polarity-sheet/fd099a755150"}
def iter_zst(path):
    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as f, dctx.stream_reader(f) as r:
        buf = b""
        while True:
            c = r.read(1 << 22)
            if not c: break
            buf += c
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                if ln: yield json.loads(ln)
        if buf.strip(): yield json.loads(buf)
def recs(run):
    for p in sorted(glob.glob(f"{ROOT}/{RUNS[run]}/records/*.jsonl.zst")):
        yield from iter_zst(p)
def meas(run):
    return json.load(open(f"{ROOT}/{RUNS[run]}/measures.json"))
