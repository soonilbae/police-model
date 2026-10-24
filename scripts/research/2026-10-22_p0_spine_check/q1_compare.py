import hashlib, json, pathlib, sys
pre = pathlib.Path(sys.argv[1]).read_text().split("\n")
root = pathlib.Path("/DATA/police-model")
ok = 0
for line in filter(None, pre):
    p, dk, cid = line.split()
    m = json.loads((root/p).read_bytes())
    sha = "sha256:" + hashlib.sha256((root/p).read_bytes()).hexdigest()
    same = (m.get("derivation_key") == dk, m.get("content_id") == cid)
    ok += all(same)
    if not all(same): print("DIFF", p, m.get("derivation_key"), m.get("content_id"), sha)
print("same", ok, "of", len(list(filter(None, pre))))
cur = sorted(str(x.relative_to(root)) for x in (root/"output/ingest").glob("*/*/manifest.json"))
pre_p = sorted(l.split()[0] for l in pre if l)
print("set equal", cur == pre_p, len(cur))
