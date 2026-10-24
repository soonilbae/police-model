"""회차 2 검증 스크립트 공용(제품 코드 import 없음). 다른 스크립트가 sys.path 에 이 디렉터리를 넣고 import 한다.
산출물 지정: --ids "law-raw=<id>,law-text=<id>,precedent-raw=<id>,precedent-text=<id>,admrul-raw=<id>,admrul-text=<id>"
  <id> 는 output/ingest/<이름>/<id>/ 의 디렉터리 이름(12자 접두) 또는 그 앞부분. 정확히 하나로 풀려야 한다(아니면 중단).
"""
import os, io, json, glob, re, html, unicodedata
import zstandard

NAMES = ("law-raw", "law-text", "precedent-raw", "precedent-text", "admrul-raw", "admrul-text")
SOURCES = ("law", "precedent", "admrul")
ANG = re.compile(r"<[^<>\n]{0,3000}>")  # 꼬리표·태그(긴 날짜 꼬리표 포함). 원천·산출 양쪽에서 지운다
HANGUL = re.compile(r"[가-힣]")
HANJA = re.compile(r"[㐀-䶿一-鿿豈-﫿\U00020000-\U0002FFFF]")
BOX = re.compile(r"[─-╿]")
SRC_PAT = {"law": "lawcorpus/data/raw/*.json", "precedent": "lawcorpus/hf_joonhok/data/train-*.parquet", "admrul": "lawcorpus/admrul/raw/*.json"}
KEY_FIELD = {"law": "법령키", "precedent": "판례정보일련번호", "admrul": "행정규칙일련번호"}


def parse_ids(s):
    d = dict(x.strip().split("=", 1) for x in s.split(",") if x.strip())
    miss = [n for n in NAMES if n not in d]
    if miss:
        raise SystemExit(f"--ids 에 빠진 이름: {miss}")
    return d


def art_dir(ing, name, ident):
    c = [p for p in glob.glob(os.path.join(ing, name, ident + "*")) if os.path.isfile(os.path.join(p, "manifest.json"))]
    if len(c) != 1:
        raise SystemExit(f"{name}={ident}: 산출물 디렉터리가 하나로 풀리지 않음 {c}")
    return c[0]


def zst_lines(path):
    with open(path, "rb") as f:
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
            yield json.loads(ln)


def shards(art, sub):
    return sorted(glob.glob(os.path.join(art, sub, "*.jsonl.zst")))


def rows(art, sub):
    for p in shards(art, sub):
        yield from zst_lines(p)


def load(p):
    return json.load(open(p, encoding="utf-8"))


def measures(art):
    return {k.split(".", 1)[1]: v for k, v in load(os.path.join(art, "measures.json")).items()}


def doc_key(src, d):
    v = d["metadata"]["src"].get(KEY_FIELD[src])
    return str(v) if v is not None else None


# ---------- 원천 렌더 대상 문자열(회차 1 src_recon.py 와 같은 선택) ----------
SKIP_KEYS = {"조문참고자료", "조문제목"}
TEXT_KEYS_EXTRA = {"별표제목"}


def leaves_text(o, key=None, acc=None):
    if acc is None: acc = []
    if isinstance(o, dict):
        for k, v in o.items(): leaves_text(v, k, acc)
    elif isinstance(o, list):
        for v in o: leaves_text(v, key, acc)
    elif isinstance(o, str):
        if key and key not in SKIP_KEYS and (key.endswith("내용") or key in TEXT_KEYS_EXTRA): acc.append(o)
    return acc


def law_record(p):
    j = json.load(open(p, encoding="utf-8"))["법령"]
    parts = [j["기본정보"].get("법령명_한글", "")] if isinstance(j.get("기본정보"), dict) else []
    for top in ("조문", "부칙", "별표"):
        if j.get(top): parts += leaves_text(j[top])
    return str(j["법령키"]), parts, "Y"


def adm_record(p):
    j = json.load(open(p, encoding="utf-8"))["AdmRulService"]; info = j.get("행정규칙기본정보", {})
    parts = [info.get("행정규칙명", "")]
    for top in ("조문내용", "조문", "부칙", "별표"):
        v = j.get(top)
        if v is None: continue
        if top == "조문내용": parts += [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str)]
        else: parts += leaves_text(v)
    return str(info.get("행정규칙일련번호")), parts, str(info.get("현행여부") or "").strip()


PREC_COLS = ["판례정보일련번호", "사건명", "사건번호", "판시사항", "판결요지", "참조조문", "참조판례", "전문"]
HDR = re.compile(r"^\s*【([^】]*)】\s*$")


def prec_drop_empty_headings(jeon):
    """계약(ingest.md §4.3): 값 없는 【 】 표제는 싣지 않는다 → 원천 쪽에서도 같은 줄을 뺀다(이름이 빈 【 】 는 본문 글자라 남김)."""
    lines = jeon.split("\n"); keep = []
    for i, l in enumerate(lines):
        m = HDR.match(l)
        if m and m.group(1).strip():
            nxt = next((x for x in lines[i + 1:] if x.strip()), None)
            if nxt is None or (HDR.match(nxt) and HDR.match(nxt).group(1).strip()):
                continue
        keep.append(l)
    return "\n".join(keep)


def prec_records(corpus):
    import pyarrow.parquet as pq
    for f in sorted(glob.glob(os.path.join(corpus, SRC_PAT["precedent"]))):
        for r in pq.read_table(f, columns=PREC_COLS).to_pylist():
            parts = [r[c] for c in PREC_COLS[1:-1] if r[c]]
            if r["전문"]: parts.append(prec_drop_empty_headings(r["전문"]))
            yield str(r["판례정보일련번호"]), parts, "Y"


# 줄을 건너는 개정 꼬리표(원천에 있음; 산출은 metadata 로 옮겨 본문에 없음) — 회차 1 거짓 결손 원인. 원천·산출 양쪽에서 지운다
_KW = r"(?:전문개정|본조신설|타법개정|제목개정|일부개정|개정|신설|삭제|종전)"
# 내용을 날짜·구두점·꼬리표 낱말로만 제한(일반 글자 허용 시 닫히지 않은 꼬리표가 본문을 삼켜 거짓 결손 — 2026-10-15 실측 2100000279584)
AMEND_ML = re.compile(r"<\s*" + _KW + r"(?:[\s\d.,'‘’]|" + _KW + r"){0,3000}>")


def norm_src(s):
    s = AMEND_ML.sub(" ", s); s = ANG.sub(" ", s); s = html.unescape(s); s = unicodedata.normalize("NFC", s); return ANG.sub(" ", s)


def norm_out(s):
    return ANG.sub(" ", AMEND_ML.sub(" ", s))
