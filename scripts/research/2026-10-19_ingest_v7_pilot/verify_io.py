"""zst jsonl 읽기 도우미."""
import io
import json

import zstandard


def jl(path):
    with open(path, "rb") as f:
        r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
        for ln in r:
            if ln.strip():
                yield json.loads(ln)
