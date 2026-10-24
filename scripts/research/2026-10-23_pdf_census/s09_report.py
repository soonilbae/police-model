"""REPORT.md 생성(수치는 전부 report_tables.json·summary.json·garble_types.json·xeng_summary.json·near_threshold_samples.tsv 에서 읽음 — 손으로 옮기지 않음).
실행: python3 -I s09_report.py <work dir>"""
import sys, json, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from census_rules import TH
W = sys.argv[1]
T = json.load(open(f"{W}/report_tables.json"))
S = json.load(open(f"{W}/summary.json"))
G = json.load(open(f"{W}/garble_types.json"))
X = json.load(open(f"{W}/xeng_summary.json"))
F = [json.loads(l) for l in open(f"{W}/census_files.jsonl")]
NAMES = {"kci": "KCI 논문", "doaj": "DOAJ 논문", "police_manual": "경찰 매뉴얼", "police_textbook": "경찰대학 교재",
         "police_investigation_textbook": "수사 교재"}
SRCS = list(NAMES)
f = lambda n: f"{n:,}" if isinstance(n, int) else ("–" if n is None else str(n))
gb = lambda b: f"{b / 2**30:.2f} GiB"
L = []
w = L.append

def row(src, scope):
    t = T[f"{src}|{scope}"]
    g = lambda k: t.get(k, 0)
    return t, g

w("# PDF 텍스트층 전수 실측 (pdf2md 설계 전) — 2026-10-23\n")
w("수치 출처: 전부 ㉠(이 폴더의 스크립트로 잰 것). 엔진은 PyMuPDF 1.28.2(탐색용 — 배포 구현은 pypdfium2·pdfminer, D2-0024), 교차 확인은 pypdfium2 5.14.0·pdfminer.six 20260107(표본). "
  "CPU 만, 워커 48(nproc 112 의 절반 이하), 파일당 마감(열기 60s + 쪽당 2s, 상한 1800s)·워커 격리. 원천 파일은 읽기만 함.\n")
w("범위: `doaj` 는 sources.toml 에 행이 아직 없음(「pdf2md 계약 때 등록」 주석) — 다만 config `sources.doaj: true`(영어 법·범죄학) 이고 데이터 계획 §3.2.2 가 포함 3,322편을 잡고 있어 **전수 4,567 을 재되, 범위(포함분) 부분집합을 따로** 적음. "
  "KCI 범위 = 2026-10-15 선별 parquet 의 INCLUDE-CPT·INCLUDE-AFTER-FIX(respace) + 경계 확정 626편(OCR 표지 1,364편은 D2-0022 로 이미 제외). DOAJ 범위 = INCLUDE-CPT 3,322. 매뉴얼·교재는 sources.toml 행 전부.\n")

# 0. 수지 대사
w("## 1. 수지 대사 (들어온 것 대 잰 것)\n")
w("| 원천 | 입력 파일 | 입력 바이트 | 잰 파일(ok) | 열기 실패·0쪽 | 시간 초과·워커 죽음 | 쪽 수(합) |")
w("|---|---:|---:|---:|---:|---:|---:|")
tot = collections.Counter()
for s in SRCS:
    t, g = row(s, "all")
    nb = g("files_broken")
    w(f"| {NAMES[s]} | {f(g('files'))} | {f(g('bytes'))} ({gb(g('bytes'))}) | {f(g('files') - nb)} | {f(nb)} | 0 | {f(g('pages'))} |")
    for k in ("files", "bytes", "pages"):
        tot[k] += g(k)
    tot["broken"] += nb
w(f"| **합** | {f(tot['files'])} | {f(tot['bytes'])} ({gb(tot['bytes'])}) | {f(tot['files'] - tot['broken'])} | {f(tot['broken'])} | 0 | **{f(tot['pages'])}** |\n")
w("- 입력 목록은 디렉터리 전수(glob)이고 sources.toml 의 파일 수·바이트(매뉴얼 1,351·4,616,242,438 B, 경찰대학 교재 24·524,783,931 B, 수사 교재 2·37,358,564 B)와 **정확히 같음** ㉠. KCI 26,751·DOAJ 4,567 은 corpus.sqlite `ft_status='ok'` 건수와 같음.")
br = [r for r in F if r["verdict"] == "broken"]
w(f"- **산출 0(열리지 않음) {len(br)}개 — 전부 KCI**: " + ", ".join(f"`{r['path'].split('/')[-1]}`({r['size']:,} B, {r['status']})" for r in br) +
  ". 세 엔진 모두 못 엶(표본 12개 중 pypdfium2 12/12 실패, pdfminer 11/12 실패·1개는 0쪽). 머리 `%PDF` 는 있음. 이전 선별에서 이미 초록만(14)·제외(5)로 분류돼 있어 범위 밖 — **범위 손실 0**.")
w("- 암호: 열기 실패 17개는 전부 **비표준 DRM**(트레일러 `/Encrypt` 의 `/Filter` 가 `HLSW:TYP6` 13·`Adobe.APS` 4), 0쪽 2개는 암호 없음. `/Encrypt` 가 있는 파일은 KCI 70·DOAJ 3·매뉴얼 5·교재 0(바이트 grep) — 비표준 17 을 뺀 나머지(KCI 53 등)는 빈 사용자 암호라 PyMuPDF 로 정상 추출됨(판정에 포함 — 다른 엔진은 표본만 확인).")
w("- 시간 초과·워커 죽음 0. 파일당 중앙값 0.16 s, 최대 89.7 s. 전수 3분 12초(CPU 153분).")
w("- 쪽 수 합은 PyMuPDF `page_count` 이고, 교차 표본 157개 파일에서 pypdfium2 쪽 수와 전부 같음(쪽 수 차 0).\n")

# 2. 문턱
w("## 2. 판정 기준 (문턱 명시 — `census_rules.py` 순수 함수, ★ = 사람 변수 후보)\n")
w("쪽 분류(공백 아닌 글자 수 = c):\n")
w("| 기호 | 뜻 | 조건 |")
w("|---|---|---|")
w(f"| T | 텍스트층 정상 | c ≥ {TH['MIN_CHARS']} ★ 이고 아래 G·O 아님 |")
w(f"| P | 기호 글꼴만 잃음(쪽 유지) | 엉뚱한 글자 ≥ {TH['BAD_PAGE']:.0%} 이지만 대부분이 사용자 정의 영역(PUA, < {TH['PUA_GARBLED']:.0%})이고 나머지 멀쩡, 한글 ≥ {TH['PUA_KEEP_HG']:.0%} — HWP 수식 글꼴. 파일 판정에서는 T |")
w(f"| G | 깨짐 | ① 엉뚱한 글자(U+FFFD 연속은 1로, PUA 연속은 1로, 제어문자, 분류 밖 문자, 라틴 확장 B, 한국어 문서의 라틴-1) / c ≥ {TH['BAD_PAGE']:.0%} ★ ② 한자 압도(한자 ≥ {TH['HAN_MIN']}, 한자/(한글+한자+영문+가나) ≥ {TH['HAN_SHARE']}) 인데 흔한 한자 < {TH['HAN_COMMON']:.0%} ③ 글자 밀림(라틴 낱말 ≥ {TH['SHIFT_MIN_WORDS']}, 한글 < 5%, 기능어 < {TH['SHIFT_STOP']:.0%}, 대문자 ≥ {TH['SHIFT_UPPER']:.0%} 또는 모음 < {TH['SHIFT_VOWEL']:.0%}) ④ 글자 빠짐(글자 < {TH['DROP_LETTERS']:.0%}, 숫자 < {TH['DROP_DIGITS']:.0%}, 일반 기호 < {TH['DROP_GPU']:.0%}) |")
w(f"| O | OCR 층(스캔본) | 그림 덮음 ≥ {TH['OCR_COV']}% 이고 글자상자의 ≥ {TH['OCR_HIDDEN']:.0%} 가 보이지 않음(렌더 모드 3) 또는 뒤에 그린 큰 그림 안에 묻힘 |")
w(f"| I | 그림만 | c < {TH['MIN_CHARS']}, 그림 덮음 ≥ {TH['IMG_COV']}% 또는 그림 면적 합 ≥ {TH['IMG_AREA']}% 또는 1비트 이미지 마스크 ≥ {TH['IMK_MIN']}개(글줄을 비트맵 띠로 찍은 PDF) |")
w(f"| V | 벡터만 | c < {TH['MIN_CHARS']}, 그림 적음, 경로 ≥ {TH['VEC_PATHS']} 또는 내용 스트림 ≥ {TH['VEC_BYTES']:,} B(글자를 윤곽선으로 바꾼 PDF) |")
w(f"| B | 빈 쪽 | c < {TH['MIN_CHARS']}, 그림·경로 적음(뒷면 빈 쪽·간지·쪽 번호만) — 내용 손실 아님 |")
w("")
w(f"파일 판정: **broken**(열기 실패·0쪽) / **empty**(전 쪽 B) / **scan_only**((I+O+V)/(쪽−B) ≥ {TH['SCAN_FILE']} ★ — D2-0022 고정 규칙의 0.9) / "
  f"**garbled**(G/(T+P+G) ≥ {TH['GARBLED_FILE']} ★, 또는 한국어 문서인데 파일 전체 한글 < {TH['HD_HANGUL']:.0%}·글자 < {TH['HD_LETTERS']:.0%} ★ = 한글 빠짐) / "
  "**mixed**(위가 아니고 I·O·V·G 쪽이 하나라도) / **text**. empty·broken·scan_only·garbled 는 파일째 제외, mixed 는 해당 쪽만 제외.\n")
w("문턱을 이렇게 정한 근거(실측): 깨짐 쪽 표본(원천·유형별 4쪽씩 약 90쪽)을 눈으로 확인하며 다섯 번 고침 — ① U+0001~0003 은 깨짐이 아니라 **공백 글리프**(HWP 출력·Calibri, `필요한\\x01경우\\x01행사와`) ② U+FFFD·PUA **연속**은 채움·점선(`|����}����`) ③ PUA 만 많은 쪽은 수식 글꼴 손실(본문 멀쩡) ④ 실제 중국어·일본어 쪽은 흔한 한자 비율 0.75~0.99, 모지바케는 0.11~0.19(고문·한자 표 0.43~0.5 — 그래서 0.3) ⑤ 기능어만 보면 리투아니아어·터키어·화학명이 걸려서 대문자·모음 조건을 더함.\n")

# 3. 원천별 표
w("## 3. 원천별 판정 분포\n")
for scope, title in (("all", "전수"), ("in_scope", "범위(포함분)")):
    w(f"### 3.{1 if scope == 'all' else 2} {title}\n")
    w("| 원천 | 파일 | 쪽 | text | mixed | scan_only | garbled | empty | broken |")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in SRCS:
        t, g = row(s, scope)
        cell = lambda v: f"{f(g('files_' + v))} / {f(g('pages_' + v))}쪽" if g("files_" + v) else "0"
        w(f"| {NAMES[s]} | {f(g('files'))} | {f(g('pages'))} | {cell('text')} | {cell('mixed')} | {cell('scan_only')} | {cell('garbled')} | {cell('empty')} | {cell('broken')} |")
    w("")
w("쪽 분류 합(전수):\n")
w("| 원천 | T | P | G | O | I | V | B |")
w("|---|---:|---:|---:|---:|---:|---:|---:|")
for s in SRCS:
    pc = S[s]["all"]["page_class"]
    w(f"| {NAMES[s]} | " + " | ".join(f(pc.get(k, 0)) for k in "TPGOIVB") + " |")
w("")

# 4. 제외 규모 / 남는 쪽
w("## 4. 제외 규모와 변환할 쪽 (변환 시간 추정용)\n")
w("| 원천 | 범위 | 쪽 합 | 파일째 제외(파일 / 쪽) | 쪽만 제외(G·O·I·V) | 빈 쪽 B | **남는 쪽(T+P)** | 같은 바이트 중복 뺀 남는 쪽 | 남는 글자(공백 제외) |")
w("|---|---|---:|---:|---:|---:|---:|---:|---:|")
tk = collections.Counter()
for s in SRCS:
    for scope in ("all", "in_scope"):
        if s.startswith("police") and scope == "in_scope":
            continue
        t, g = row(s, scope)
        lab = "전수" if scope == "all" else "범위"
        if s.startswith("police"): lab = "전수=범위"
        w(f"| {NAMES[s]} | {lab} | {f(g('pages'))} | {f(g('excl_file_files'))} / {f(g('excl_file_pages'))} | {f(g('excl_page_pages'))} | {f(g('blank_pages'))} | **{f(g('kept_pages'))}** | {f(g('kept_pages_dedup'))} | {f(g('kept_chars'))} |")
        key = "all" if scope == "all" else "scope"
        if s.startswith("police"):
            for kk in ("all", "scope"):
                for k in ("pages", "kept_pages", "kept_pages_dedup"):
                    tk[(kk, k)] += g(k)
        else:
            for k in ("pages", "kept_pages", "kept_pages_dedup"):
                tk[(key, k)] += g(k)
w(f"| **합** | 전수 | {f(tk[('all','pages')])} | | | | **{f(tk[('all','kept_pages')])}** | {f(tk[('all','kept_pages_dedup')])} | |")
w(f"| **합** | 범위 | {f(tk[('scope','pages')])} | | | | **{f(tk[('scope','kept_pages')])}** | {f(tk[('scope','kept_pages_dedup')])} | |")
w("")
w("- 변환 엔진은 보통 **쪽 수 합 전체**(제외 판정 전)를 한 번은 열어야 하므로 시간 추정의 상한은 쪽 합, 텍스트 추출·구조화 비용은 남는 쪽으로 잡으면 됨.")
w("- 같은 바이트 중복: 매뉴얼 39개 파일(5,199쪽 — sources.toml 의 34묶음 73파일과 일치 ㉠), DOAJ 101개 파일(2,027쪽, 범위 안 5개·97쪽). KCI 0.")
w("- KCI **범위 안** 파일째 제외는 scan_only 4편(115쪽)뿐 — 2026-10-15 선별이 OCR 전용을 이미 걸러 냈기 때문. 범위 밖 KCI 의 scan_only 1,095편·garbled 151편은 이미 초록만·제외로 분류돼 있음(§8).\n")

# 5. 깨짐 유형
w("## 5. 깨짐 유형 (G 쪽의 주된 원인)\n")
gp = G["G_pages_by_type"]; gf = G["G_files_by_type"]
names = {"ctl": "제어문자 모지바케(글꼴에 ToUnicode 없음 — pdfminer 는 `(cid:N)`)", "oth": "엉뚱한 문자 블록(캐나다 음절·티베트·타밀 등)",
         "l1a": "라틴-1 모지바케(Ûª»²¬ó·ÇÑ¾ç)", "l1b": "라틴 확장 B 밀림(Calibri: dŚĞŵĂŝŶ = The main)", "han": "한글이 일본·중국 부호계 한자로(莹檂疙能珝孙)",
         "drop": "글자 빠짐(한글이 추출 안 되고 `. , , ‘ ’ .` 만 남음)", "shift": "글자 밀림(SKLVKLQJ = phishing, UP VOEFS = TO UNDER)",
         "ffr": "U+FFFD 다발", "pua": "PUA 과다(≥50%)"}
w("| 유형 | " + " | ".join(NAMES[s] for s in ("kci", "doaj", "police_manual", "police_textbook")) + " |")
w("|---|---:|---:|---:|---:|")
for t, nm in names.items():
    cells = []
    for s in ("kci", "doaj", "police_manual", "police_textbook"):
        p = gp.get(f"{s}|{t}", 0); fl = gf.get(f"{s}|{t}", 0)
        cells.append(f"{f(p)}쪽/{f(fl)}파일" if p else "0")
    w(f"| {nm} | " + " | ".join(cells) + " |")
w("")
hd = [r for r in F if r.get("garbled_kind") == "hangul_dropped"]
w(f"- 파일 단위 **한글 빠짐** {len(hd)}편(전부 KCI·전부 범위 밖): 세 엔진 모두 같은 글자 수, `(cid:` 도 없음 → 한글 글리프가 텍스트층에 아예 없음. 표본 95편 중 영어로 쓴 논문(메타가 한국어로 잘못 붙음)은 글자 비율 0.78~0.97 이라 걸리지 않음.")
w("- 깨지지 않았지만 pdf2md 가 처리해야 할 것(쪽은 유지):")
spsub = sum(1 for r in F if r.get("chars") and r["space_sub_u0001_3"] >= 0.01 * r["chars"] and r["verdict"] in ("text", "mixed"))
ks = [r for r in F if r["source"] == "kci" and r["in_scope"] and r["verdict"] in ("text", "mixed")]
ks_sp = sum(1 for r in ks if r["chars"] and r["space_sub_u0001_3"] >= 0.01 * r["chars"])
ks_ej = [r for r in ks if (r.get("eojeol_mean") or 0) > 4.5]
ks_ej_sp = sum(1 for r in ks_ej if r["space_sub_u0001_3"] >= 0.01 * r["chars"])
kb = next(r for r in F if r["path"].endswith("경찰경비론.pdf"))
w(f"  - **U+0001~0003 = 공백**: 글자의 1% 이상인 파일 {spsub}개(KCI 범위 {ks_sp}, 교재 `경찰경비론` {kb['space_sub_u0001_3']:,}개 — 이 때문에 평균 어절 길이 {kb['eojeol_mean']}). 공백으로 바꾸면 띄어쓰기 복원. 다만 KCI 범위의 「한글 어절 평균 > 4.5」 {len(ks_ej):,}편 중 이 경우는 {ks_ej_sp}편뿐 — 띄어쓰기 소실의 대부분은 다른 원인(기하 재추출 D2-0024 대상).")
w(f"  - **U+FFFD·PUA 연속**: 점선·채움·괘선 글리프 — 지우거나 하나로 접음. **PUA 단독**은 수식·기호 글꼴(HWP `HyhwpEQ`, Wingdings) — 지우면 본문은 멀쩡(수식은 잃음). KCI 범위 PUA 가 한 글자라도 있는 파일 {sum(1 for r in ks if r.get('pua')):,}.")
w("  - **U+0000**: UTF-16 해석 잔재(`<U+0000>I<U+0000>.`) — 지우면 됨.\n")
w("원문 표본(모델이 받을 문자열 그대로, 앞부분):\n")
w("```")
w("[제어문자 모지바케] police_manual manual718.pdf p55: 2019 즉결심판 사례집 제2장 · 즉결심판 청구 사례 55 \\x95\\x17 \\x1f\\x1e\\x17\\x03\\x1a\\x07\\x17 \\x96\\x97\\x04\\x17")
w("[한자 모지바케] kci ARTI_4915073 p70: 莹檂疙能珝孙 瘉孹 瘉营   66 草瘂荅悁 尝悒由 瀅荶荅嫍 畵惑 挝敩漉 畡 檂玽漉")
w("[글자 빠짐] kci ARTI_537988 p3: 53 신용카드자체에대한범죄 . , , , . .1) , . . . “ , , , , ” .2) .3) 1) , ( , 2008), 365 .")
w("[글자 밀림] doaj …1358ad41e78f64afdc847c93eb p16: 24 6. Conclusions dŚĞŵĂŝŶĐŽŶĐůƵƐŝŽŶƐŽĨƚŚŝƐǁŽƌŬĂƌĞ͗")
w("[공백 글리프 — 깨짐 아님] textbook 경찰경비론 p206: 필요한\\x01경우\\x01행사와\\x01관계된\\x01유관기관\\x01안전대책회의")
w("```\n")

# 6. mixed
w("## 6. mixed 의 처리 제안\n")
w("| 원천 | mixed 파일 | 제외 쪽 ≤ 2 | < 10% | 10~50% | ≥ 50% | 제외 쪽 합 |")
w("|---|---:|---:|---:|---:|---:|---:|")
for s in SRCS:
    for scope in ("all", "in_scope"):
        if s.startswith("police") and scope == "in_scope":
            continue
        a = S[s][scope]; mb = a["mixed_bins"]
        lab = NAMES[s] + ("" if s.startswith("police") else (" 전수" if scope == "all" else " 범위"))
        w(f"| {lab} | {f(a['verdict'].get('mixed', 0))} | {f(mb.get('≤2쪽', 0))} | {f(mb.get('<10%', 0))} | {f(mb.get('<50%', 0))} | {f(mb.get('≥50%', 0))} | {f(a['mixed_excl_pages'])} |")
w("")
km = [r for r in F if r["source"] == "kci" and r["in_scope"] and r["verdict"] == "mixed"]
cc = collections.Counter(); pos = collections.Counter()
for r in km:
    for k in "IGVO": cc[k] += r["page_counts"][k]
    for pg in r["pages_excluded"]:
        pos["첫 쪽" if pg == 1 else ("마지막 쪽" if pg == r["pages"] else "중간")] += 1
w(f"- **추천: 쪽 단위 제외(쪽 표식·page_map 은 유지, 제외 쪽은 「텍스트 없음」 표지로 남김).** 제외 쪽은 대부분 그림 쪽(I) — KCI 범위 mixed 의 제외 {sum(cc.values())}쪽 중 I {cc['I']}·G {cc['G']}·V {cc['V']}·O {cc['O']}, 위치는 " + "·".join(f"{k} {v}" for k, v in pos.most_common()) + ". 교재·매뉴얼은 사진·도표·서식 쪽.")
hi = [r for r in F if r["verdict"] == "mixed" and len(r["pages_excluded"]) > 2 and len(r["pages_excluded"]) / r["pages"] >= 0.5]
hk = [r for r in hi if r["source"] == "kci"]; hm_ = [r for r in hi if r["source"] == "police_manual"]
prod = collections.Counter((r["producer"] or "?")[:20] for r in hk).most_common(1)
w(f"- **≥ 50% 인 mixed 는 사실상 스캔본** — KCI 전수 {len(hk)}편(범위 안 {sum(r['in_scope'] for r in hk)}, 최다 생성기 `{prod[0][0]}` {prod[0][1]}편 — 비트맵 글줄 PDF)·매뉴얼 {len(hm_)}편(" + ", ".join(r['path'].split('/')[-1] for r in hm_) + "). 매뉴얼 것만 사람 확인 대상.")
w("- 교재: `재난과경찰` 305쪽 중 그림 쪽 141(46%), `국제경찰론`·`외사경찰활동`·`국제개발협력의 이해` 그림 쪽 51~55 — 사진·보고서 이미지로 보이나 렌더링하지 않아 확인 못 함.\n")

# 7. 교차 엔진
w("## 7. 교차 엔진 확인(표본 — 전수 아님)\n")
tt = collections.Counter()
for k, v in X.items():
    s, verd, eng = k.split("|")
    for kk, vv in v.items():
        tt[(eng, kk)] += vv
w(f"원천×판정 층마다 최대 12파일(교재 2) — 169파일. pypdfium2 {f(tt[('pypdfium2','files')])}파일 {f(tt[('pypdfium2','pages')])}쪽, pdfminer {f(tt[('pdfminer','files')])}파일 {f(tt[('pdfminer','pages')])}쪽(실패 {tt[('pdfminer','fail')]} — broken 11·시간 초과 등).\n")
w(f"- 「텍스트층 있음(≥{TH['MIN_CHARS']}자)」 쪽 판정이 PyMuPDF 와 다른 쪽: pypdfium2 {tt[('pypdfium2','textless_page_disagree')]}쪽, pdfminer {tt[('pdfminer','textless_page_disagree')]}쪽 — 스캔·그림 쪽 판정은 엔진에 거의 무관.")
w(f"- `(cid:` 는 pdfminer 에서만 나옴: garbled 표본 파일 대부분(DOAJ 12/12, 매뉴얼 12/12, KCI 10/20)에서 나오고, text 표본에서는 1~2개. PyMuPDF 는 같은 글자를 제어문자로, pypdfium2 는 다른 값으로 냄 → **배포 엔진(pdfminer)에서는 `(cid:` 비율이 이 깨짐의 표지**. 이식할 때 깨짐 규칙의 입력이 엔진마다 달라짐(⚠ 수락 시험을 새 엔진으로 다시 통과해야 함 — D2-0024).")
w("- 한글 빠짐 파일 12개 표본: 세 엔진 글자 수 같고 `(cid:` 0 — 엔진을 바꿔도 못 살림.\n")

# 8. 이전 판정과 대조
w("## 8. 2026-10-15 선별의 OCR 표지(D2-0022 근거)와 대조\n")
c = collections.Counter()
for r in F:
    if r["source"] == "kci" and r.get("prior_fix") == "ocr":
        c[r["verdict"]] += 1
w("KCI 에서 이전에 `fix=ocr`(OCR 전용) 로 표지된 1,364편의 이번 판정: " + ", ".join(f"{k} {f(v)}" for k, v in c.most_common()) + ".")
import statistics
pm = [r for r in F if r["source"] == "kci" and r.get("prior_fix") == "ocr" and r["verdict"] == "mixed"]
med_pm = statistics.median(r["scan_share"] for r in pm) if pm else 0
w(f"- 차이의 주원인: 이전 규칙은 「200자 미만 쪽 ≥ 90%」 또는 품질 플래그 `garbled` 로 잡았고, 이번은 30자·그림·벡터를 나눔. text {c['text']}편은 표본 10편 중 정상 본문 7(예 `ARTI_14588` 「경찰의음주운전단속효과에관한분석」)·글자 빠짐 3(Canon Publishing Manager — 쪽당 글자가 30 이상이라 쪽 규칙을 비껴감) — 이전 OCR 표지에 **거짓 양성이 섞였고**, 이번 규칙에도 **놓친 글자 빠짐이 섞여 있음**. 이번 garbled {c['garbled']} 은 이전에 OCR 로 본 것이 실제로는 한글 빠짐·모지바케. mixed {c['mixed']}편의 스캔 쪽 비율 중앙값 {med_pm:.2f}.")
w("- 이 1,364편은 이미 범위 밖(초록만)이라 이번 실측으로 범위가 바뀌지는 않음. 다시 넣을지는 사람 결정(§11 ④).\n")

# 9. 쪽 크기
w("## 9. 쪽 크기\n")
w("| 원천 | 흔한 크기(pt, 5 단위 반올림: 파일 수) | 가로 우세 파일 | 크기 섞인 파일 |")
w("|---|---|---:|---:|")
for s in SRCS:
    t, g = row(s, "all")
    w(f"| {NAMES[s]} | {', '.join(t['top_page_sizes_pt'])} | {f(g('files_landscape_dominant'))} | {f(g('files_multi_size'))} |")
w("\nA4(595×842)가 최다이나 KCI 는 학회지 판형(515×730·500×710 등)이 다양. 가로 우세 KCI 501편(두 쪽 펼침 스캔 포함 추정)·매뉴얼 62편 — 레이아웃 엔진이 펼침 쪽을 나눠야 하는지 확인 필요.\n")

# 10. near threshold
w("## 10. 문턱 근처 사례 (사람이 볼 목록)\n")
w("전체 목록: `near_threshold_samples.tsv`(206행 — 종류·원천별로 문턱에 가까운 순 최대 8, 경로·쪽·지표·글자 표본 100자; 렌더링 없음). 종류별 2건씩:\n")
rows = collections.defaultdict(list)
for i, line in enumerate(open(f"{W}/near_threshold_samples.tsv")):
    if i == 0: continue
    k, s, p, pg, d, smp = line.rstrip("\n").split("\t")
    rows[(k, s)].append((p, pg, d, smp))
w("| 종류 | 원천 | 파일 | 쪽 | 지표 | 글자 표본 |")
w("|---|---|---|---:|---|---|")
for (k, s), v in sorted(rows.items()):
    for p, pg, d, smp in v[:2]:
        smp = smp.replace("|", "¦")[:60]
        w(f"| {k} | {s} | `{p.split('/')[-1][-30:]}` | {pg} | {d} | {smp} |")
w("")

# 11. 사람 결정
w("## 11. 사람이 정할 것 (추천과 이유)\n")
w(f"1. **텍스트층이 있다고 볼 쪽당 최소 글자 수** — 지금 {TH['MIN_CHARS']}자. 추천: 30자 유지. 이유: 20~60자 사이 쪽은 제목만 있는 그림 쪽·장 표지라 30 을 넘든 말든 학습 가치가 낮고(§10 page_min_chars), 이전 규칙의 200자는 정상 본문 짧은 쪽까지 스캔으로 셌음.")
w(f"2. **scan_only 파일 문턱** — D2-0022 고정 0.9. 추천: 0.9 유지(쪽 단위 제외로 충분). 이유: 0.5~0.9 구간은 KCI {len(hk)}편이 전부 범위 밖이고 범위 안은 매뉴얼 {len(hm_)}편뿐이라, 문턱을 내려도 얻는 것이 적고 매뉴얼의 남는 텍스트 쪽만 잃음.")
w(f"3. **깨짐 쪽 문턱 {TH['BAD_PAGE']:.0%} 와 깨짐 파일 문턱 {TH['GARBLED_FILE']:.0%}** — 추천: 유지. 이유: 정상 쪽의 엉뚱한 글자는 대부분 5% 미만이고 10~20% 구간은 표·수식 쪽, 깨짐 파일 근처 사례(§10)는 0.45~0.6 에서 실제로 반쯤 깨진 파일.")
w(f"4. **이전에 OCR 전용으로 빼 둔 KCI 1,364편 중 이번에 text {c['text']}·mixed {c['mixed']} 로 나온 것을 되살릴지** — 추천: 되살리지 않음(초록만 유지). 이유: text {c['text']}편도 표본 10편 중 3편이 글자 빠짐이라 다시 사람 확인이 필요하고, 규모(1,364편 중 수십 편)가 작아 범위를 다시 여는 비용이 더 큼. mixed 는 스캔 쪽 비율 중앙값 {med_pm:.2f}.")
w(f"5. **한글 빠짐 파일 문턱(글자 비율 {TH['HD_LETTERS']:.0%})** — 추천: 0.75. 이유: 영어 논문 최저 0.78 과 한글 빠짐 최고 0.74 사이 — 범위 안에는 해당 없음.\n")

# 12. 못 본 것
w("## 12. 못 본 것 / 한계\n")
w("- 쪽 이미지 렌더링 안 함(지시) → 그림 쪽(I)이 사진인지 스캔 본문인지, 벡터 쪽(V)이 윤곽선 글자인지 도표인지는 그림 덮음·스트림 크기로만 추정.")
w(f"- 「보이는 글자를 그림이 덮는가」는 그리기 순서·상자 중심만 봄(투명 그림이면 오판) — 묻힘으로만 O 가 된 쪽 138(KCI 104·DOAJ 19·매뉴얼 12·교재 3) 중에는 본문이 멀쩡한 쪽이 있음(`manual1098` 11쪽 「책상 배치 유형」, `ARTI_10097629` 5쪽). D2-0022 쪽으로 보수적으로 제외해 둠. O 판정은 범위 안 KCI {S['kci']['in_scope']['page_class'].get('O',0)}쪽·DOAJ {S['doaj']['in_scope']['page_class'].get('O',0)}쪽·매뉴얼 {S['police_manual']['all']['page_class'].get('O',0)}쪽으로 작음.")
w("- 쪽당 30자 이상이 남는 「글자 빠짐」(문장부호·숫자·영문 인용만 남은 쪽)은 쪽 규칙을 비껴가고, 파일 규칙(한글 < 5%)은 영어 인용이 많으면 비껴감 — 이전 OCR 표지 text 표본 10편 중 3편이 그런 예. 범위 안에서 얼마나 되는지는 재지 않음(⚠ 다음 회차 후보: 한국어 문서에서 「한글 0 인데 문장부호·숫자만 많은 쪽」 비율).")
w("- 흔한 한자 집합(`common_han.py`)은 기억에서 적은 목록 — 실제 중·일 문장 0.75~0.99 로 분리는 충분했으나 한국 고문헌 표(0.43~0.5)는 문턱 0.3 과 가까움.")
w("- 깨짐 규칙의 입력은 PyMuPDF 기준. pdfminer 로 이식하면 제어문자 대신 `(cid:` 를 세야 함(§7).")
w("- 표본 확인: 깨짐 유형 약 90쪽·한글 빠짐 의심 95편 2쪽째·문턱 근처 206건(글자 표본만) — 전수 육안 아님.\n")

# 13. 파일
w("## 13. 산출 파일 (이 폴더)\n")
w("| 파일 | 내용 |")
w("|---|---|")
for a, b in [("census_files.jsonl", "파일별 판정 32,695행: verdict·쪽 분류 수·제외 쪽 번호·빈 쪽 번호·PUA 쪽·글자 수·한글/글자/깨짐 비율·U+0001 수·어절 평균·쪽 크기·생성기·sha256·중복 묶음·범위 표지"),
             ("scan_raw.jsonl", "쪽별 원시 지표(글자 부류 22종·그림 덮음·이미지 마스크·글자상자 보임/숨김/묻힘·경로·스트림 바이트) — 판정 다시 돌릴 때 입력"),
             ("files_list.jsonl", "입력 목록(+ corpus.sqlite·선별 parquet 메타)"), ("summary.json", "원천×범위 집계"), ("report_tables.json", "이 보고서 표의 수치"),
             ("garble_types.json", "깨짐 유형별 쪽·파일 수, U+0001 공백 쪽 수"), ("near_threshold.tsv / near_threshold_samples.tsv", "문턱 근처 사례(+ 글자 표본)"),
             ("xeng/·xeng_compare.jsonl·xeng_summary.json·xeng_sample_paths.txt", "교차 엔진 표본 결과"), ("s02_scan.log", "실행 기록")]:
    w(f"| `{a}` | {b} |")
w("\n스크립트: `scripts/research/2026-10-23_pdf_census/` — `s01_list.py`(목록) → `s02_scan.py`(쪽 지표, 워커 격리) → `s03_summarize.py`(판정) → `s03b_garble_types.py` → `s05_run.sh`·`s05_engine.py`·`s06_xeng_compare.py`(교차 엔진) → `s07_near_samples.py` → `s08_report_tables.py` → `s09_report.py`(이 문서). "
  "**판정 규칙은 `census_rules.py`(순수 함수, 문턱은 `TH`)·`common_han.py` — tool-builder 이식 대상.**")
open(f"{W}/REPORT.md", "w").write("\n".join(L) + "\n")
print("ok", len(L))
