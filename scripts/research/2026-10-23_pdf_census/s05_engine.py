"""교차 확인: 다른 엔진으로 쪽별 공백 아닌 글자 수·(cid: 수·U+FFFD 수를 잰다(한 파일, 한 엔진).
실행: <venv python> -I s05_engine.py <pypdfium2|pdfminer> <abs pdf path>   (바깥에서 timeout 으로 감쌈)
출력: json 한 줄 {"engine","path","c":[...],"cid":[...],"fffd":[...]} — pdfminer 는 ToUnicode 없는 글자를 '(cid:N)' 으로 냄.
"""
import sys, json, re, resource
resource.setrlimit(resource.RLIMIT_AS, (6 << 30, 6 << 30))
WS = re.compile(r"\s+")
eng, path = sys.argv[1], sys.argv[2]
C, CID, FF = [], [], []
def add(t):
    C.append(len(WS.sub("", t))); CID.append(t.count("(cid:")); FF.append(t.count("�"))
if eng == "pypdfium2":
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(path)
    for i in range(len(pdf)):
        pg = pdf[i]; tp = pg.get_textpage(); add(tp.get_text_range()); tp.close(); pg.close()
elif eng == "pdfminer":
    import logging; logging.disable(logging.CRITICAL)
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer
    for lp in extract_pages(path):
        add("".join(e.get_text() for e in lp if isinstance(e, LTTextContainer)))
print(json.dumps({"engine": eng, "path": path, "c": C, "cid": CID, "fffd": FF}))
