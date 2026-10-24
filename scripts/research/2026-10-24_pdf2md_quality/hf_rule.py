"""② 규칙 후보(순수 함수 — tool-builder 이식 후보, data-engineer 2026-10-24). 입력 = md_docs 레코드 하나(dict). 제품 코드 import 없음.

「본문에 남은 머리말·꼬리말(되풀이 띠 글)」 판정 — 블록 단위:
  norm(t) = 공백을 빼고 숫자 연속을 '#' 로(쪽 번호·연도가 바뀌어도 같은 띠로)
  후보 = 본문 블록(kind ∉ {table, figure}) 중 공백 뺀 글 길이 2~80, 블록 세로 중심이 띠(위 BAND 이내 또는 아래 1−BAND 이후)
  R1(엔진이 다른 쪽에서 띠로 분류): 같은 norm 글이 같은 문서의 쪽 부속 header·footer·page_number 로 ≥ R1_MIN 쪽에 있음
  R2(같은 자리 되풀이): 공백만 뺀 **정확히 같은 글**(숫자를 접지 않음)의 본문 블록이 ≥ R2_MIN 쪽에서 같은 자리(bbox 위·아래 끝이
      POS_TOL 안)에 있음 — 숫자를 접으면 「[전문개정 2010. 6. 8.]」(법령 본문)·「No-1」(사례 번호)이 걸려 접지 않음(v4 표본 실측)
  R2 는 엔진이 한 번도 띠로 보지 않은 머리말을 잡지만, 같은 자리 소제목(서식 문서의 「목적」 등)을 잡을 위험이 있어 띠 조건을 함께 건다.
돌려줌: [{page, start_char, end_char, kind, text, y, rule}] (판정만 — 옮기거나 지우지 않음)
"""
import collections, html, re

BAND = 0.12
R1_MIN = 2
R2_MIN = 3
POS_TOL = 0.015
_MARK = re.compile(r'<!-- page: \d+(?: label="(?:[^"\\]|\\.)*")? -->\n?')


def _plain(s):
    s = _MARK.sub("", s)
    s = re.sub(r"<!-- figure: \d+ -->", "", s)
    s = re.sub(r"</?(?:table|tr|td|th)(?:\s[^>]*)?>", " ", s)
    s = html.unescape(s)
    return re.sub(r"^#+ ", "", s, flags=re.M)


def norm(s):
    return re.sub(r"\d+", "#", "".join(s.split()))


def band_blocks(rec, band=BAND, r1_min=R1_MIN, r2_min=R2_MIN, pos_tol=POS_TOL):
    md = rec.get("md") or ""
    part_pages = collections.defaultdict(set)
    part_exact = collections.defaultdict(set)
    for p in rec.get("page_parts") or []:
        if p.get("role") in ("header", "footer", "page_number"):
            t = norm(p.get("text") or "")
            if t:
                part_pages[t].add(p["page"])
            if p.get("role") != "page_number":
                part_exact["".join((p.get("text") or "").split())].add(p["page"])
    cands = []
    for b in rec.get("blocks") or []:
        if b.get("kind") in ("table", "figure"):
            continue
        raw = md[b["start_char"]:b["end_char"]]
        t = norm(_plain(raw))
        if not (2 <= len("".join(_plain(raw).split())) <= 80):
            continue
        bb = b.get("source_bbox") or [0, 0, 0, 0]
        yc = (bb[1] + bb[3]) / 2
        cands.append((t, b, bb, yc, "".join(_plain(raw).split())))
    by_x = collections.defaultdict(list)
    for t, b, bb, yc, x in cands:
        by_x[x].append((b, bb))
    out = []
    for t, b, bb, yc, x in cands:
        if not (yc < band or yc > 1 - band):
            continue
        rule = None
        # 숫자만인 글(「02」)은 접으면 모든 쪽 번호와 같아지므로 정확한 글로 머리말·꼬리말(쪽 번호 제외)과 맞춤
        pool = part_exact.get(x, set()) if t.strip("#") == "" else part_pages.get(t, set())
        if len(pool - {b["page"]}) >= r1_min:
            rule = "R1_engine_band_elsewhere"
        else:
            same_pos = {b2["page"] for b2, bb2 in by_x[x]
                        if abs(bb2[1] - bb[1]) <= pos_tol and abs(bb2[3] - bb[3]) <= pos_tol}
            if len(same_pos) >= r2_min:
                rule = "R2_same_position_repeat"
        if rule:
            out.append({"page": b["page"], "start_char": b["start_char"], "end_char": b["end_char"], "kind": b["kind"],
                        "text": " ".join(_plain(md[b["start_char"]:b["end_char"]]).split())[:80], "y": round(yc, 3),
                        "rule": rule})
    return out
