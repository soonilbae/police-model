"""extract-gpu 가상환경에 깔린 배포판 전부의 라이선스 표기(메타데이터)를 모아 TSV 로 낸다.
  envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/license_survey.py > docs/licenses/extract-gpu/THIRD_PARTY.tsv
표기만 옮긴다(법률 판단 아님). 표기가 없거나 GPL 계열이면 flag 칸에 적는다.
"""
import importlib.metadata as md
import re
import sys

rows = []
for d in md.distributions():
    m = d.metadata
    expr = m.get("License-Expression") or ""
    lic = (m.get("License") or "").strip().splitlines()[0][:80] if m.get("License") else ""
    cls = "; ".join(c.split(" :: ")[-1] for c in (m.get_all("Classifier") or []) if c.startswith("License ::"))
    text = " ".join([expr, lic, cls])
    flag = ""
    if not text.strip():
        flag = "NO_LICENSE_METADATA"
    elif re.search(r"\bA?GPL|\bLGPL|General Public", text, re.I):
        flag = "COPYLEFT?"
    rows.append((m["Name"], d.version, expr, lic, cls, flag))
rows.sort(key=lambda r: r[0].lower())
w = sys.stdout
w.write("name\tversion\tlicense_expression\tlicense\tclassifiers\tflag\n")
for r in rows:
    w.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
