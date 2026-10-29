"""② 옮긴 블록 목록(독립) — 판 2 산출물과 같은 엔진 판(4.0.12)·같은 입력의 동결 v4 사전 파일럿 산출물을 견줘,
판 2 에서 쪽 부속으로 새로 들어간 글(= 띠 안 본문 블록 바로잡기가 옮긴 블록)을 찾고 원래 본문에서 무슨 종류(kind)·어느 높이였는지 적는다.
제품 코드 import 없음.  실행: python3 -I moved_blocks.py <새 산출물> <옛 산출물> <out.tsv>
"""
import collections, glob, html, json, re, sys

import zstandard

_MARK = re.compile(r'<!-- page: \d+(?: label="(?:[^"\\]|\\.)*")? -->\n?')


def zread(d):
    out = []
    for sh in sorted(glob.glob(d + "/documents/*.jsonl.zst")):
        raw = zstandard.ZstdDecompressor().stream_reader(open(sh, "rb")).read()
        out += [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    return {r["source_id"]: r for r in out}


def plain(s):
    s = _MARK.sub("", s)
    s = re.sub(r"<!-- figure: \d+ -->", "", s)
    s = re.sub(r"</?(?:table|tr|td|th)(?:\s[^>]*)?>", " ", s)
    s = html.unescape(s)
    return re.sub(r"^#+ ", "", s, flags=re.M)


def sq(s):
    return "".join(s.split())


def main(new_d, old_d, out):
    new, old = zread(new_d), zread(old_d)
    rows = []
    for sid, r in new.items():
        o = old.get(sid)
        if not o or not r.get("md") or not o.get("md"):
            continue
        old_parts = collections.Counter((p["page"], sq(p["text"])) for p in o.get("page_parts") or [])
        old_body = {}
        for b in o.get("blocks") or []:
            old_body.setdefault((b["page"], sq(plain(o["md"][b["start_char"]:b["end_char"]]))), b)
        used = collections.Counter()
        for p in r.get("page_parts") or []:
            k = (p["page"], sq(p["text"]))
            used[k] += 1
            if used[k] <= old_parts.get(k, 0):
                continue
            b = old_body.get(k)
            bb = (b or {}).get("source_bbox") or [0, 0, 0, 0]
            rows.append({"path": sid[4:], "page": p["page"], "new_role": p["role"], "old_kind": (b or {}).get("kind", "(구 본문에 없음)"),
                         "y_center": round((bb[1] + bb[3]) / 2, 3) if b else "", "text": " ".join(p["text"].split())[:90]})
    with open(out, "w", encoding="utf-8") as fh:
        cols = ["path", "page", "new_role", "old_kind", "y_center", "text"]
        fh.write("\t".join(cols) + "\n")
        for x in rows:
            fh.write("\t".join(str(x[c]) for c in cols) + "\n")
    print(len(rows), collections.Counter(x["old_kind"] for x in rows), collections.Counter(x["new_role"] for x in rows))


if __name__ == "__main__":
    main(*sys.argv[1:4])
