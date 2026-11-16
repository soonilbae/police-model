"""4. T2/T2' 법령 문답 독립 대조(원천 QA 와 id 로 조인) + 경찰 몫 표지(5)."""
import sys, os, re, glob, json, collections, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *
QA = {"aihub-criminal": "6e1e8df4a628", "aihub-admin": "926dc93a912f"}
LAWC = "5d7fc3014a2d"
ws = lambda s: "".join(str(s).split())
HEAD = re.compile(r"^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)[ \t]*(?:\((.+)\))?[ \t]*$")

# 법령 문서
laws = {}
for p in sorted(glob.glob(f"{REAL}/prep/law-clean/{LAWC}/documents/*.zst")):
    for d in iter_jsonl_zst(p):
        md = d.get("metadata") or {}
        if md.get("doc_kind") != "law_main": continue
        name = (md.get("src") or {}).get("법령명_한글") or ""
        arts = {}
        cur = None
        for ln in d["text"].split("\n"):
            m = HEAD.match(ln)
            if m:
                k = f"제{int(m.group(2))}조" + (f"의{int(m.group(3))}" if m.group(3) else "")
                cur = k; arts.setdefault(k, [m.group(4), []])
            elif ln.startswith("## "):
                cur = None
            elif cur:
                arts[cur][1].append(ln)
        laws[d["id"]] = (name, arts)
byname = collections.defaultdict(list)
for did, (n, a) in laws.items(): byname[ws(n)].append(did)
print("법령 문서", len(laws))

def art_key_of(s):
    m = re.fullmatch(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", str(s or "").strip())
    return None if not m else f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")

POL = ("경찰청",)
for src in ["aihub-criminal", "aihub-admin"]:
    qa = {}
    for p in sorted(glob.glob(f"{REAL}/ingest/{src}-qa/{QA[src]}/records/*.zst")):
        for r in iter_jsonl_zst(p):
            if r["metadata"]["subset"] != "law_qa": continue
            s = r["metadata"]["src"]
            mins = {x.strip() for x in str(s.get("ministry") or "").split(",") if x.strip()}
            qa[r["id"]] = dict(title=s.get("title"), key=art_key_of(s.get("smClass")), police=bool(mins & set(POL)),
                               full=(str(s.get("ministry") or "").strip() in POL), ans=(r["answer"]["text"] or ""), q=r["prompt"]["question"],
                               marker=r["triage"]["exclude_reason"])
    npol = sum(v["police"] for v in qa.values()); nfull = sum(v["full"] for v in qa.values())
    print(f"== {src}: law_qa {len(qa)} 경찰청 포함(쉼표 나눔) {npol} 값 전체 일치 {nfull}")
    c = collections.Counter(); ex = collections.defaultdict(list)
    seen = {"sft": set(), "mcq": set(), "rl": set()}
    for kind in ["sft", "rl"]:
        for r in records(src, kind):
            if r["task_name"] not in ("criminal_statute_qa", "admin_statute_qa"): continue
            ch = "rl" if kind == "rl" else ("mcq" if r["id"].endswith(":mcq") else "sft")
            qid = r["id"].split(":", 1)[1]
            qid = qid[:-4] if qid.endswith(":mcq") else qid
            seen[ch].add(qid)
            v = qa.get(qid)
            c[ch + ":n"] += 1
            if v is None: c[ch + ":no_qa"] += 1; continue
            tags = r["meta"]["task"]["share_tags"]
            if src == "aihub-admin":
                has = "admin_statute_qa_police" in tags
                if has != v["police"]: c[ch + ":police_tag_mismatch"] += 1
                if has: c[ch + ":police_tag"] += 1
            else:
                if "criminal_statute_qa" not in tags: c[ch + ":crim_tag_missing"] += 1
            u = r["messages"][0]["content"]
            if ch == "sft":
                m = re.search(r"\[근거 조문\] 「(.+?)」 (제\d+조(?:의\d+)?)(?:\((.*?)\))?\n(.*?)\n\n질문: ", u, re.S)
                if not m: c["sft:no_unit_header"] += 1; continue
                law, key, title, body = m.groups()
                if ws(law) != ws(v["title"]): c["sft:law_ne_src_title"] += 1; ex["lawne"].append((qid, law, v["title"]))
                if key != v["key"]: c["sft:key_ne_src"] += 1; ex["keyne"].append((qid, key, v["key"]))
                # 법령 문서에 이 조가 있고 본문이 같은가
                dids = byname.get(ws(law), [])
                ok = False
                for did in dids:
                    a = laws[did][1].get(key)
                    if a and ws(body) == ws("".join(a[1])).replace("-", "", 0) or (a and ws(body)[:50] == ws("".join(a[1]))[:50]):
                        ok = True; break
                if not ok:
                    c["sft:body_ne_lawdoc_prefix"] += 1
                    if len(ex["body"]) < 3: ex["body"].append((qid, law, key, body[:100]))
                # 답이 인용한 조
                cited = set(re.findall(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", r["messages"][1]["content"]))
                ck = {f"제{a}조" + (f"의{b}" if b else "") for a, b in cited}
                if ck:
                    c["sft:ans_cites_some"] += 1
                    if key in ck: c["sft:ans_cites_key"] += 1
                    else:
                        c["sft:ans_cites_only_other"] += 1
                        if len(ex["othercite"]) < 4: ex["othercite"].append((qid, key, sorted(ck)[:4], r["messages"][1]["content"][:120]))
                # 질문에 답 조가 드는가
                if re.search(re.escape(key) + (r"" if "의" in key else r"(?!의\d)"), ws(v["q"])): c["sft:q_has_key"] += 1
            elif ch == "mcq":
                m = re.search(r"「(.+?)」의 조문은 무엇입니까\?\n(.*?)\nA\. (.*?)\nB\. (.*?)\nC\. (.*?)\nD\. (.*?)\n답:$", u, re.S)
                if not m: c["mcq:no_parse"] += 1; continue
                law, q = m.group(1), m.group(2)
                opts = list(m.groups()[2:])
                a = r["messages"][1]["content"]
                letter, ans = a.split(". ", 1)
                if opts["ABCD".index(letter)] != ans: c["mcq:letter_ne"] += 1
                if ans != v["key"]: c["mcq:ans_ne_src_key"] += 1
                if ws(law) != ws(v["title"]): c["mcq:law_ne_src"] += 1
                if len(set(opts)) != 4: c["mcq:dup_opts"] += 1
                dids = byname.get(ws(law), [])
                if not any(all(o in laws[d][1] for o in opts) for d in dids): c["mcq:opt_not_in_same_law"] += 1
                if re.search(re.escape(ans) + (r"" if "의" in ans else r"(?!의\d)"), ws(q)): c["mcq:stem_has_answer"] += 1
                c["mcq:pos:" + letter] += 1
                c["mcq:optkind_de_" + ("1" if any("의" in o for o in opts) else "0")] += 1
            else:
                exp = r["meta"]["reward"]["expected"]
                if ws(exp) != ws(f"{v['title']} {v['key']}"): c["rl:expected_ne_src"] += 1; ex["rlne"].append((qid, exp, v["title"], v["key"]))
                uq = u.split("질문:", 1)[1].rsplit("\n\n마지막", 1)[0].strip()
                if uq != v["q"].strip(): c["rl:q_ne_src"] += 1
                if "[근거 조문]" in u or re.search(r"제\d+조\(.+\)\n", u): c["rl:unit_text_in_prompt"] += 1
                if r["meta"]["context"]["mode"] != "none": c["rl:ctx_not_none"] += 1
                if r["meta"]["task"]["chance"] != 0.0: c["rl:chance_nonzero"] += 1
    print(json.dumps(c, ensure_ascii=False, sort_keys=True))
    for k, v in ex.items(): print(" ", k, v[:3])
    # 경찰 몫: QA 중 police 가 sft 에 몇 개
    if src == "aihub-admin":
        pol_ids = {k for k, v in qa.items() if v["police"]}
        print("경찰 QA", len(pol_ids), "sft 에 든 것", len(pol_ids & seen["sft"]), "mcq", len(pol_ids & seen["mcq"]), "rl", len(pol_ids & seen["rl"]))
    else:
        print("형사 QA", len(qa), "sft", len(seen["sft"]), "mcq", len(seen["mcq"]), "rl", len(seen["rl"]))
