# SPDX-License-Identifier: Apache-2.0
"""<root>/output 의 산출물마다 measures 를 한 JSON 으로(ingest 제외). 사용: python -I measures_dump.py <root> <out.json>"""
import json, sys
from pathlib import Path
root = Path(sys.argv[1]) / "output"
res = {}
for m in sorted(root.glob("*/*/*/manifest.json")):
    d = m.parent
    if d.parts[-3] == "ingest":
        continue
    man = json.loads(m.read_text(encoding="utf-8"))
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    res["/".join(d.parts[-3:-1])] = {"id": d.name, "content_id": man["content_id"], "type": man["type"],
        "is_sample": man.get("is_sample_artifact"), "rights": man.get("rights"),
        "parents": [(p.get("role"), p["content_id"][14:26]) for p in man.get("parents", [])],
        "files": len(man["files"]), "bytes": sum(f["size"] for f in man["files"]), "measures": meas}
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in res.items():
    print(k, v["id"], v["type"], "sample=", v["is_sample"], "files", v["files"], v["bytes"])
