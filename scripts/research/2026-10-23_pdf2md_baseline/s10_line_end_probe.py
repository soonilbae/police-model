"""postcheck pdf2md.line_end_spaces 실패 자리를 독립 텍스트층(pdfium 글자 단위 — 제품 코드 안 씀)에서 확인.
실행: envs/extract-gpu/bin/python -I s10_line_end_probe.py → 표준 출력 + work/…/line_end_probe.json
입력: work/…/line_end_failures.json(status.sample.json 에서 뽑은 {path, page, prev}) — 「앞 글자」 prev 로 끝나는 자리를 쪽 글에서 찾고,
  그 뒤 글자가 ① 텍스트층에 실제 있는 공백(만든 글자 아님) ② pdfium 이 만든 공백(낱말 간격) ③ pdfium 이 만든 줄바꿈(줄끝) ④ 공백 글리프(U+0001~3·\\x07·대응 없음 0) 중 무엇인지.
"""
import json, os, sys
import pypdfium2 as pdfium, pypdfium2.raw as R
ROOT = "/DATA/police-model/corpus"; OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline"
fails = [f for f in json.load(open(os.path.join(OUT, "line_end_failures.json"), encoding="utf-8")) if "page" in f]
extra = [{"run": "kci(조율자 예)", "path": "policecorpus/data/pdf/kci/4c/oai_kci.go.kr_ARTI_4510750.pdf", "page": 1, "prev": "서"}]
res = []
for f in fails + extra:
    doc = pdfium.PdfDocument(os.path.join(ROOT, f["path"])); pg = doc[f["page"] - 1]; tp = pg.get_textpage()
    n = tp.count_chars(); chars = []
    for i in range(n):
        u = R.FPDFText_GetUnicode(tp.raw, i); g = R.FPDFText_IsGenerated(tp.raw, i) == 1
        chars.append((chr(u) if u else "\x00", g))
    s = "".join(c for c, _ in chars)
    # 「앞 글자」 는 공백을 뺀 마지막 다섯 글자 — 공백 아닌 글자열에서 찾고 원래 자리로 되돌림
    SPC = "\x00\x01\x02\x03\x07\ufffe"
    idx = [i for i, (c, _) in enumerate(chars) if not c.isspace() and c not in SPC]
    ns = "".join(chars[i][0] for i in idx)
    prev = "".join(c for c in f["prev"] if not c.isspace())
    hits = []
    start = 0
    while True:
        q = ns.find(prev, start)
        if q < 0: break
        k = idx[q]; j = idx[q + len(prev) - 1] + 1
        tail = chars[j:j + 4]
        kind = []
        for c, g in tail:
            if c in "\r\n": kind.append("만든줄바꿈" if g else "원문줄바꿈")
            elif c == " ": kind.append("만든공백" if g else "원문공백")
            elif c in "\x00\x01\x02\x03\x07￾": kind.append(f"공백글리프{hex(ord(c))}")
            else: kind.append(f"글자{c!r}")
        hits.append({"at": k, "context": s[max(0, k - 25):j + 12], "after": kind})
        start = q + 1
        if len(hits) >= 4: break
    f2 = dict(f); f2["hits"] = hits; res.append(f2)
    print(f"{f['run']:>14} {os.path.basename(f['path'])[:32]} 쪽{f['page']} 앞「{f['prev']}」 →", [(h["after"][:3], h["context"]) for h in hits[:2]] or "못 찾음")
json.dump(res, open(os.path.join(OUT, "line_end_probe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
