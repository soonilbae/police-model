"""다르게 쓰기 표본의 법률 한정어(이상·이하·초과·미만·및·또는 등) 변화 집계. 사용: python -I quantifier.py <joined_pt_channels.jsonl>"""
import collections, json, re, sys
PAT = {"이상": r"이상(?!한|하게|이)", "이하": r"이하(?![의에]? ?같)", "초과": r"초과", "미만": r"미만", "넘": r"넘[게어는은]",
       "이내": r"이내", "및": r"\b및\b", "또는": r"또는|혹은", "내지": r"내지", "아니": r"아니[하한다]|않", "없": r"없[다는이고으]",
       "해야": r"하여야|해야", "할수": r"할 수 있"}
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
c = collections.Counter(); ex = collections.defaultdict(list)
for x in rows:
    s, o = x["src"], x["rec"]["text"]
    d = {k: len(re.findall(p, o)) - len(re.findall(p, s)) for k, p in PAT.items()}
    flags = []
    if d["이상"] < 0 and (d["넘"] > 0 or d["초과"] > 0): flags.append("이상→초과/넘")
    if d["이하"] < 0 and d["미만"] > 0: flags.append("이하→미만")
    if (d["초과"] < 0 or d["넘"] < 0) and d["이상"] > 0: flags.append("초과→이상")
    if d["미만"] < 0 and d["이하"] > 0: flags.append("미만→이하")
    if d["및"] != 0 and d["또는"] != 0 and d["및"] * d["또는"] < 0: flags.append("및↔또는")
    if d["해야"] < 0 and d["할수"] > 0: flags.append("의무→가능")
    if d["할수"] < 0 and d["해야"] > 0: flags.append("가능→의무")
    if abs(d["아니"] + d["없"]) >= 2: flags.append("부정 2개 이상 증감")
    for f in flags: c[f] += 1; ex[f].append(x["rec"]["chunk_id"])
    if flags: c["any"] += 1
print(len(rows), dict(c)); print(json.dumps({k: v[:6] for k, v in ex.items()}, ensure_ascii=False, indent=0))
