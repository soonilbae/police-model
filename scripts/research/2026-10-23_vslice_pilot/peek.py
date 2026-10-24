# SPDX-License-Identifier: Apache-2.0
"""산출물 디렉터리의 jsonl(.zst) 첫 N 줄을 원문 그대로. 사용: python -I peek.py <dir> [N]"""
import io, json, sys
from pathlib import Path
import zstandard
d = Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
for p in sorted(d.rglob("*.jsonl*")):
    if p.suffix == ".zst":
        with p.open("rb") as f:
            lines = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8").read().splitlines()
    else:
        lines = p.read_text(encoding="utf-8").splitlines()
    print(f"── {p.relative_to(d)} ({len(lines)}행 중 {min(n,len(lines))}행) ──")
    for l in lines[:n]:
        print(l[:3000])
