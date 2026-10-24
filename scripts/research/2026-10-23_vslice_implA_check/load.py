"""세로 한 줄 구현 A(pbench·derive) 산출물 읽기 — data-engineer 검증용(제품 코드 로직 안 씀)."""
import io, json, sys
from pathlib import Path
import zstandard

def shards(d):
    for p in sorted(Path(d).glob("shard_*.jsonl.zst")):
        with open(p, "rb") as f:
            r = zstandard.ZstdDecompressor().stream_reader(f)
            for line in io.TextIOWrapper(r, encoding="utf-8"):
                if line.strip():
                    yield json.loads(line)

def art(root, tool, name):
    base = Path(root) / tool / name
    ds = [p for p in base.iterdir() if p.is_dir()]
    assert len(ds) == 1, ds
    return ds[0]

def j(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))
