"""pmodel index → digest, registry.db 지우고 다시 → digest 대조. dump 에 절대경로·호스트·만든 시각이 섞였나."""
import json, sys
from pathlib import Path
from pmodel_testing import smoke
from pmodel_core import index
root = Path(sys.argv[1]); db = root / "output" / index.DB
r1 = smoke.pmodel(root, "index", "--json"); d1 = r1.doc["result"]["digest"]; dump1 = index.dump(db)
db.unlink(); print("deleted", not db.exists())
r2 = smoke.pmodel(root, "index", "--json"); d2 = r2.doc["result"]["digest"]; dump2 = index.dump(db)
r3 = smoke.pmodel(root, "index", "--check", "--json")
print("rc", r1.rc, r2.rc, r3.rc, "digest1", d1, "digest2", d2, "same", d1 == d2, "dump_same", dump1 == dump2, "check_codes", r3.codes)
print("dump lines", len(dump1.splitlines()), "abs path in dump", str(root) in dump1, "host in dump", "ubuntu22" in dump1)
from collections import Counter
print(Counter(json.loads(l).get("table", "?") if l.startswith("{") else l.split("\t")[0] for l in dump1.splitlines()).most_common())
print(dump1.splitlines()[0][:300])
