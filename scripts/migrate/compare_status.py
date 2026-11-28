# SPDX-License-Identifier: Apache-2.0
"""옛 서버 기준 상태(S0)와 새 서버 상태(S1) 대조 — 경로 글자만 바꿔 놓고 단계·run 상태·사유가 같은지.
쓰는 법: python3 compare_status.py S0.json S1.json <옛 저장소 뿌리> <새 저장소 뿌리>
끝 코드: 0 = 같음, 1 = 다름(다른 단계 목록 출력)."""
import json
import sys


def norm(path, old, new):
    return open(path, encoding="utf-8").read().replace(new, "<ROOT>").replace(old, "<ROOT>")


def runs(doc):
    out = {}
    def walk(o, stage=None):
        if isinstance(o, dict):
            st = o.get("stage") or o.get("name") or stage
            if "run_id" in o:
                out[(st, o["run_id"])] = (o.get("state"), o.get("reason"))
            for v in o.values():
                walk(v, st)
        elif isinstance(o, list):
            for v in o:
                walk(v, stage)
    walk(doc)
    return out


s0, s1, old, new = sys.argv[1:5]
a = runs(json.loads(norm(s0, old, new)))
b = runs(json.loads(norm(s1, old, new)))
diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
print(f"run {len(a)} 대 {len(b)} · 다른 run {len(diff)}")
for k in diff[:50]:
    print(" ", k, a.get(k), "→", b.get(k))
sys.exit(1 if diff else 0)
