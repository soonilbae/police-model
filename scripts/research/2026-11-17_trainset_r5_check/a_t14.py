import sys, re, datetime as dt
from collections import Counter, defaultdict
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *

hs = holiday_set()
print("공휴일 표", len(hs), "내 기억", len(MINE), "표-기억", sorted(hs - MINE), "기억-표", sorted(MINE - hs))
sft = zjson(OUT + "/law-trainset-sft/554f061ae019/records/shard_000000.jsonl.zst")
rl = zjson(OUT + "/law-trainset-rl/80b240efb007/records/shard_000000.jsonl.zst")
print("SFT", len(sft), "RL", len(rl))
KD = re.compile(r"(\d{4})년 (\d{1,2})월 (\d{1,2})일")
WD = "월화수목금토일"
bad = Counter()
ext = defaultdict(lambda: [0, 0])
ex_by = {}
win = (dt.date(2021, 4, 1), dt.date(2023, 10, 31))
laws = law_docs()
print("법령 이름 중복 문서:", {k: len(v) for k, v in laws.items() if len(v) > 1 and k in ("민법", "형사소송법", "도로교통법", "행정소송법")})
art_cache = {}
prompts = Counter()
per_tpl = Counter()
for r in sft:
    rid, tmpl, sds = r["id"].rsplit(":", 3)[1:]
    sd = dt.date.fromisoformat(sds)
    per_tpl[(rid, tmpl)] += 1
    u = r["messages"][0]["content"]
    a = r["messages"][1]["content"]
    sit = u.split("\n\n참고 조문:")[0]
    prompts[sit] += 1
    m = KD.search(u)
    d0 = dt.date(*map(int, m.groups()))
    if d0 != sd:
        bad["상황날짜≠id날짜"] += 1
    if closed(d0, hs):
        bad["기산일 휴일"] += 1
    if not (win[0] <= d0 <= win[1]):
        bad["창 밖"] += 1
    mm = re.search(r"\((월|화|수|목|금|토|일)\)", sit)
    if mm and mm.group(1) != WD[d0.weekday()]:
        bad["요일 표기 틀림"] += 1
    end, e = ind_calc(rid, d0, hs)
    ans = re.search(r"\n답: (\d{4}-\d{2}-\d{2})$", a).group(1)
    if ans != end.isoformat():
        bad["SFT 답 불일치"] += 1
        ex_by.setdefault("bad", []).append((r["id"], ans, end.isoformat()))
    if r["meta"]["qa"]["answer"] != ans:
        bad["qa.answer≠답"] += 1
    ext[rid][0] += 1
    ext[rid][1] += int(e > 0)
    if e > 0 and f"{end.year}년 {end.month}월 {end.day}일" not in a.split("\n")[-3]:
        bad["연장 풀이 끝날 미표기"] += 1
    if closed(end, hs):
        bad["만료일이 휴일"] += 1
    # 풀이 속 모든 날짜 요일 표기 검사
    for y, mo, dd in KD.findall(a):
        pass
    for mt in re.finditer(r"(\d{4})년 (\d{1,2})월 (\d{1,2})일\((.)\)", a):
        dd = dt.date(int(mt.group(1)), int(mt.group(2)), int(mt.group(3)))
        if WD[dd.weekday()] != mt.group(4):
            bad["풀이 요일 틀림"] += 1
    ctx = u.split("\n\n참고 조문:\n")[1]
    for ln in ctx.split("\n"):
        mt = re.match(r"- (.+?) (제\d+조(?:의\d+)?)(?: 제(\d+)항)?: (.*)$", ln)
        if not mt:
            bad["참고 줄 꼴"] += 1
            continue
        law, art, para, body = mt.groups()
        docs = laws.get(law)
        if not docs:
            bad["참고 법령 문서 없음:" + law] += 1
            continue
        if law not in art_cache:
            art_cache[law] = articles(docs[0]["text"])
        t = art_cache[law].get(art)
        if t is None:
            bad["참고 조 없음"] += 1
            continue
        norm = lambda s: re.sub(r"\s+", "", re.sub(r"^\s*- ", "", s))
        tl = t.split("\n")
        if para:
            mark = "①②③④⑤⑥⑦⑧⑨⑩"[int(para) - 1]
            buf = []
            on = False
            for x in tl:
                h = x.lstrip("- ").lstrip()
                if h.startswith(mark):
                    on = True
                    buf = [x]
                    continue
                if on:
                    if h and h[:1] in "①②③④⑤⑥⑦⑧⑨⑩⑪⑫":
                        break
                    buf.append(x) if not re.match(r"^제\s*\d+\s*[편장절관]", x.strip()) else None
            want = "".join(norm(x) for x in buf if x.strip())
        else:
            want = "".join(norm(x) for x in tl if x.strip() and not re.match(r"^제\s*\d+\s*[편장절관]", x.strip()))
        if norm(body) != want:
            bad["참고 조문≠원문"] += 1
            ex_by.setdefault("ctx", []).append((r["id"], law, art, para))
print("SFT 불일치 요약:", dict(bad))
print("규칙별 (후보, 연장):", {k: tuple(v) for k, v in ext.items()})
print("같은 상황문 중복 쌍:", sum(1 for v in prompts.values() if v > 1), "최대 반복", max(prompts.values()))
print("규칙·틀당 최대", max(per_tpl.values()), "규칙·틀 조합", len(per_tpl))
badr = Counter()
rlp = Counter()
sftmap = {r["id"]: r for r in sft}
for r in rl:
    u = r["messages"][0]["content"]
    rlp[u] += 1
    if "참고 조문" in u or "민법" in u or "형사소송법" in u or "제157조" in u:
        badr["조문 글 흔적"] += 1
    if re.search(r"제\d+조", u):
        badr["제N조 언급"] += 1
    if r["meta"]["context"]["mode"] != "none" or r["meta"]["context"]["chars"] != 0:
        badr["context≠none"] += 1
    s = sftmap.get(r["id"])
    if not s:
        badr["SFT에 없음"] += 1
    else:
        if r["meta"]["reward"]["expected"] != s["meta"]["qa"]["answer"]:
            badr["RL 정답≠SFT 답"] += 1
        if s["messages"][0]["content"].split("\n\n참고")[0] != u.split("\n\n마지막 줄")[0]:
            badr["SFT·RL 상황문 다름"] += 1
    rid, _t, sds = r["id"].rsplit(":", 3)[1:]
    if r["meta"]["reward"]["expected"] != ind_calc(rid, dt.date.fromisoformat(sds), hs)[0].isoformat():
        badr["RL expected 불일치"] += 1
    if r["meta"]["reward"]["verifier_ref"] != "exact-1" or r["meta"]["reward"]["args"] != {"norm": "date"}:
        badr["verifier"] += 1
    if r["meta"]["task"]["chance"] != 0.0:
        badr["chance"] += 1
print("RL 불일치 요약:", dict(badr), "RL 같은 프롬프트 쌍", sum(1 for v in rlp.values() if v > 1))
print("sft ids == rl ids:", set(sftmap) == {r["id"] for r in rl})
wd = Counter(WD[dt.date.fromisoformat(r["id"].rsplit(":", 3)[3]).weekday()] for r in sft)
print("기산일 요일 분포", dict(wd))
print("id 중복", len(sft) - len({r["id"] for r in sft}))
print("답 범위", min(r["meta"]["qa"]["answer"] for r in sft), max(r["meta"]["qa"]["answer"] for r in sft))
print("불일치 예", ex_by.get("bad", [])[:5], ex_by.get("ctx", [])[:5])
