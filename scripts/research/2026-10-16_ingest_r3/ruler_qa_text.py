"""독립 자(제품 코드를 import 하지 않음): 원천 한글·한자 수 ≤ 산출 본문의 한글·한자 수(문서마다).

- 115 SbL: 원천 = 본문 필드(판례: 판시사항·판결요지·참조조문·참조판례·판례내용 / 재결례: 재결요지·주문·청구취지·이유)의
  줄 중 독립 【…】 표제 줄을 뺀 줄, 산출 = text 의 헤딩(`#`) 아닌 줄.
- 016: 원천 = context 전부(HTML 태그는 ASCII), 산출 = 제목 줄(`# `)을 뺀 text.
사용: python3 -I ruler_qa_text.py <corpus> <aihub-115-text 디렉터리> <aihub-mrc016-text 디렉터리> <결과 json>
"""
import io, json, os, re, sys, unicodedata, collections
import zstandard

HAN = re.compile(r"[가-힣一-鿿豈-﫿㐀-䶿]")
HEAD = re.compile(r"^\s*【[^】\n]{1,40}】\s*$")


def n(s):
    return len(HAN.findall(unicodedata.normalize("NFC", s or "")))


def docs(d):
    for f in sorted(os.listdir(os.path.join(d, "documents"))):
        with open(os.path.join(d, "documents", f), "rb") as fh:
            for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                if ln.strip():
                    yield json.loads(ln)


def out_count(text):
    return sum(n(ln) for ln in text.split("\n") if not re.match(r"^#{1,6}(?: |$)", ln))  # ATX 헤딩만 뺌(「#사례1」 같은 본문 줄은 셈)


corpus, t115, t016, outp = sys.argv[1:5]
res = {}
# 115
loss = []
D = os.path.join(corpus, "lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터")
out = {d["metadata"]["raw_file_id"]: d for d in docs(t115)}
tot_s = tot_o = 0
for rid, d in out.items():
    src = json.load(open(os.path.join(corpus, rid[4:]), encoding="utf-8"))
    fields = ("판시사항", "판결요지", "참조조문", "참조판례", "판례내용") if "판례일련번호" in src else ("재결요지", "주문", "청구취지", "이유")
    s = sum(n(ln) for f in fields for ln in str(src.get(f) or "").replace("\r", "").split("\n") if not HEAD.match(ln))
    o = out_count(d["text"])
    tot_s += s; tot_o += o
    if o < s:
        loss.append((d["id"], s, o))
res["p115"] = {"docs": len(out), "source_han": tot_s, "output_han": tot_o, "loss_docs": len(loss), "loss_examples": loss[:10]}
# 016
D = os.path.join(corpus, "policecorpus/행정_문서_대상_기계독해_데이터")
src = {}
for f in sorted(os.listdir(D)):
    for e in json.load(open(os.path.join(D, f), encoding="utf-8"))["data"]:
        for p in e.get("paragraphs") or []:
            src.setdefault((str(e.get("doc_id")), str(p.get("context_id"))), p.get("context"))
loss = []; tot_s = tot_o = 0; cnt = 0
for d in docs(t016):
    m = d["metadata"]["src"]
    s = n(src[(str(m["doc_id"]), str(m["context_id"]))])
    o = out_count(d["text"])
    cnt += 1; tot_s += s; tot_o += o
    if o < s:
        loss.append((d["id"], s, o))
res["mrc016"] = {"docs": cnt, "source_han": tot_s, "output_han": tot_o, "loss_docs": len(loss), "loss_examples": loss[:10]}
json.dump(res, open(outp, "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:1500])
