import sys, json, gzip, hashlib, os
from pathlib import Path
import pyarrow as pa, pyarrow.parquet as pq
root = Path(sys.argv[1]); root.mkdir(parents=True)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write_ds(name, files, extra_unlisted):
    d = root / name; d.mkdir()
    for rel, content in files.items():
        p = d / rel; p.parent.mkdir(parents=True, exist_ok=True)
        if callable(content): content(p)
        else: p.write_bytes(content)
    for rel, content in extra_unlisted.items():
        p = d / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(content)
    lines = [f"{sha(d/rel)}  {rel}" for rel in sorted(files)]
    (d / "checksums.sha256").write_text("\n".join(lines) + "\n")
    (d / "_download_status.json").write_text(json.dumps({"name": name, "status": "complete", "started": "2026-10-18T00:00:00", "finished": "2026-10-18T00:01:00", "ok_files": len(files)}))
def pqw(rows):
    return lambda p: pq.write_table(pa.Table.from_pylist(rows), p)
chat = lambda i, model: {"messages": [{"role": "user", "content": f"질문 {i}"}, {"role": "assistant", "content": f"답 {i}" + (" 저는 Qwen입니다." if i == 0 else "")}], "source": model}
write_ds("toy", {
    "README.md": b"# toy card\n",
    "LICENSE": b"MIT toy\n",
    "subA/train-00000-of-00001.parquet": pqw([chat(i, "subA-Qwen3-32B") for i in range(7)]),
    "subB/test-00000-of-00001.parquet": pqw([chat(i, "subB-Qwen3-32B") for i in range(3)]),
    "subB/extra_train.jsonl": "\n".join(json.dumps({"instruction": f"q{i}", "response": f"a{i}"}, ensure_ascii=False) for i in range(6)).encode() + b"\n",
    "subB/qa_valid.json": json.dumps([{"question": f"q{i}", "response": "저는 Qwen입니다." if i == 0 else f"a{i}", "label": i, "meta": {"k": i}} for i in range(4)], ensure_ascii=False).encode(),
    "subC/flat_train.jsonl": "\n".join(json.dumps({"text": t, "role": r}, ensure_ascii=False) for t, r in (("질문", "prompter"), ("I'm Qwen.", "assistant"), ("답", "assistant"))).encode() + b"\n",
    "legacy.jsonl.gz": gzip.compress(b'{"a":1}\n{"a":2}\n'),
    "header.png": b"\x89PNG fake",
    ".gitattributes": b"* text\n",
}, {".cache/huggingface/download/x.lock": b"", ".cache/huggingface/download/x.metadata": b"m"})
write_ds("toy_gz", {"README.md": b"# gz card\n", "data/all.jsonl.gz": gzip.compress(b'{"x":1}\n{"x":2}\n{"x":3}\n')}, {})
write_ds("toy_bad", {"README.md": b"# bad\n", "sub/claude_distill-00000-of-00001.parquet": pqw([chat(i, "gpt-4o") for i in range(3)])}, {})
(root / "manifest.json").write_text(json.dumps({"created": "synthetic", "datasets": [
    {"name": "toy", "repo": "synth/toy", "kind": "hf", "revision": "0" * 40, "license_tag": "mit", "notes": {"generator": "Qwen3-32B", "downloaded_subsets": {"subB/extra": {"generator": "사람", "note": "가짜"}}}, "extras": []},
    {"name": "toy_gz", "repo": "synth/toy_gz", "kind": "hf", "revision": "1" * 40, "license_tag": "mit", "notes": {}, "extras": []},
    {"name": "toy_bad", "repo": "synth/toy_bad", "kind": "hf", "revision": "2" * 40, "license_tag": "mit", "notes": {}, "extras": []}]}, ensure_ascii=False))
print("ok")
