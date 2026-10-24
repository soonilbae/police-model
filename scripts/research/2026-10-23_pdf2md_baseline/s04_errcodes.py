"""pdf2md 원천 기준선 4단계: 열기 실패·암호·0쪽·잘린 파일에서 pdfium 오류 코드가 믿을 만한가.
실행: envs/extract-gpu/bin/python -I s04_errcodes.py
대상: s00 바이트 확인으로 고른 실파일 — /Encrypt 처리기 비표준(DRM)·표준 암호·끝 %%EOF 없음(잘림) 전부 + 정상 3편(대조).
방식: ① 파일마다 새 프로세스(오류 코드 깨끗) ② 한 프로세스에서 순서 A(정상→문제 파일 차례) ③ 순서 B(거꾸로, 사이사이 DRM 끼움)
  — 같은 파일의 (예외 문구, FPDF_GetLastError, 쪽 수)가 순서에 따라 바뀌는지.
"""
import json, os, sys, subprocess
ROOT = "/DATA/police-model/corpus"
OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline"
PY = sys.executable
ONE = r'''
import sys, json, pypdfium2 as pdfium, pypdfium2.raw as R
res = []
for p in sys.argv[1:]:
    d = open(p, "rb").read()
    o = {"p": p}
    try:
        doc = pdfium.PdfDocument(d)
        o.update(opened=True, pages=len(doc), err_after_open=R.FPDF_GetLastError())
        try:
            o["sec_rev"] = R.FPDF_GetSecurityHandlerRevision(doc.raw)
            o["perm"] = R.FPDF_GetDocPermissions(doc.raw)
        except Exception: pass
        if len(doc):
            tp = doc[0].get_textpage(); o["p1_chars"] = len(tp.get_text_range().strip()); tp.close()
        doc.close()
    except pdfium.PdfiumError as e:
        o.update(opened=False, err=R.FPDF_GetLastError(), msg=str(e)[:120])
    res.append(o)
print(json.dumps(res, ensure_ascii=False))
'''

def run(paths):
    r = subprocess.run([PY, "-I", "-c", ONE] + paths, capture_output=True, text=True, timeout=600, cwd="/tmp")
    if r.returncode:
        return [{"p": p, "crash": r.returncode, "stderr": r.stderr[-300:]} for p in paths]
    return json.loads(r.stdout)

B = [json.loads(l) for l in open(os.path.join(OUT, "bytes.jsonl"), encoding="utf-8")]
drm = [b["path"] for b in B if b["encrypt"] and b["encrypt_filter"] and b["encrypt_filter"] != ["Standard"]]
std = [b["path"] for b in B if b["encrypt"] and b["encrypt_filter"] == ["Standard"]]
trunc = [b["path"] for b in B if not b["eof_tail"]]
unk = [b["path"] for b in B if b["encrypt"] and not b["encrypt_filter"]]
normal = sorted(b["path"] for b in B if not b["encrypt"] and b["eof_tail"] and b["size"] > 100000)[:3]
groups = {"drm": drm, "standard": std, "truncated": trunc, "encrypt_filter_unknown": unk, "normal": normal}
allp = [os.path.join(ROOT, p) for g in groups.values() for p in g]
kind = {os.path.join(ROOT, p): g for g, ps in groups.items() for p in ps}
fresh = {}
for p in allp:
    fresh[p] = run([p])[0]
A = run([os.path.join(ROOT, normal[0])] + allp)
inter = []
for i, p in enumerate(reversed(allp)):
    inter.append(p)
    if i % 2 == 0: inter.append(os.path.join(ROOT, drm[0]))
    else: inter.append(os.path.join(ROOT, normal[1]))
Bres = run(inter)
seenA = {o["p"]: o for o in A}
seenB = {}
for o in Bres:
    seenB.setdefault(o["p"], []).append(o)
rows = []
for p in allp:
    f = fresh[p]; a = seenA.get(p); bl = seenB.get(p, [])
    sig = lambda o: (o.get("opened"), o.get("pages"), o.get("err"), o.get("msg"))
    rows.append({"path": os.path.relpath(p, ROOT), "group": kind[p], "fresh": f, "orderA": a, "orderB": bl,
                 "stable": all(sig(o) == sig(f) for o in [a] + bl if o)})
json.dump({"groups": {g: len(v) for g, v in groups.items()}, "rows": rows}, open(os.path.join(OUT, "errcodes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
import collections
c = collections.Counter((r["group"], r["fresh"].get("opened"), r["fresh"].get("pages"), r["fresh"].get("err"), r["fresh"].get("msg"), r["stable"]) for r in rows)
for k, v in sorted(c.items(), key=str): print(v, k)
