"""pdf census 판정 규칙 — 순수 함수(tool-builder 이식 대상: pdf2md 의 쪽 텍스트층 판정).
입력: s02_scan.py 의 쪽 지표 한 쪽(dict), 한 파일의 쪽 분류 목록. 문턱은 TH 에 모음(★ = config 후보·사람 변수).

쪽 분류
  E  쪽 오류(추출 예외)
  T  텍스트층 정상
  G  깨짐: 글자는 있으나 엉뚱한 글자(U+FFFD·사용자 정의 영역·제어문자·이상 문자·라틴 확장 B, 한국어 원천은 라틴 확장 A 도) 비율 ≥ BAD_PAGE,
     또는 한자가 압도하는데 흔한 한자가 드묾(한글이 일본·중국 부호계로 찍힌 모지바케 — 실제 중국어·일본어 쪽은 흔한 한자 비율이 높아 걸리지 않음)
     또는 글자 밀림(라틴 낱말 ≥ SHIFT_MIN_WORDS, 한글 거의 없음, 기능어 < SHIFT_STOP, 대문자 ≥ SHIFT_UPPER 또는 모음 < SHIFT_VOWEL — 부호값 밀린 모지바케)
     또는 글자 빠짐(글자 < DROP_LETTERS 이고 숫자·일반 기호도 적음 — 문장부호만 남은 쪽)
     U+FFFD 는 연속을 하나로 셈. U+0000 은 깨짐으로 세지 않음(UTF-16 잔재 — 지우면 됨)(채움·괘선 글리프가 FFFD 연속으로 나오는 PDF 가 있음)
     ※ U+0001~0003 은 깨짐으로 세지 않음: 공백 글리프가 이 값으로 나오는 PDF(HWP 출력·Calibri)가 흔함 — 공백으로 바꾸면 복원됨
  P  기호 글꼴 손실: 엉뚱한 글자의 대부분이 사용자 정의 영역(PUA)이고(< PUA_GARBLED) 나머지는 멀쩡 — 수식·기호만 잃음. 쪽 유지(PUA 제거) — 파일 판정에서는 T 로 셈
  O  OCR 층: 큰 그림이 쪽을 덮고(cov ≥ OCR_COV) 글자상자 대부분이 보이지 않거나(렌더 모드 3) 그림 밑에 묻힘 — 스캔본
  I  그림만: 글자 < MIN_CHARS, 그림 덮음 ≥ IMG_COV 또는 그림 면적 합 ≥ IMG_AREA 또는 이미지 마스크 ≥ IMK_MIN — 스캔 쪽·비트맵 글줄 쪽·그림 쪽
  V  벡터만: 글자 < MIN_CHARS, 그림 적음, 벡터 경로 ≥ VEC_PATHS 또는 내용 스트림 ≥ VEC_BYTES — 윤곽선(곡선)으로 바뀐 글자·도표
  B  빈 쪽: 글자 < MIN_CHARS, 그림·경로 적음(간지·빈 면·쪽 번호만)
파일 판정
  broken     열기 실패·암호·0쪽·시간 초과·워커 죽음·전 쪽 오류
  empty      전 쪽 B
  scan_only  (I+O+V) / (쪽 수 − B) ≥ SCAN_FILE(★ D2-0022 고정 0.9) — OCR 없이는 못 읽음 → 파일 제외
  garbled    G / (T+G) ≥ GARBLED_FILE — 텍스트층은 있으나 대부분 깨짐 → 파일 제외
             또는 한글 빠짐(hangul_dropped — 한국어 문서인데 한글 < HD_HANGUL, 글자 < HD_LETTERS)
  mixed      위가 아니고 I·O·V·G·E 쪽이 하나라도 있음(B 는 세지 않음) → 그 쪽만 제외
  text       전 쪽 T(또는 B)
"""
TH = dict(
    MIN_CHARS=30,      # ★ 쪽에 텍스트층이 '있다'고 볼 공백 아닌 글자 수
    IMG_COV=30,        # 그림 덮음 %(글자 없는 쪽을 그림 쪽으로 볼 문턱)
    IMG_AREA=15,       # 그림 면적 합 %(작은 그림 여러 장 = 낱말·글줄을 그림으로 붙인 쪽). KCI 내려받기 도장 1.4%·DBpia 도장 9.6% 보다 큼
    IMK_MIN=10,        # 이미지 마스크(1비트 글줄 띠) 그리기 수 — 넘으면 글자를 비트맵으로 찍은 쪽
    VEC_PATHS=300,     # 벡터 경로 수
    VEC_BYTES=200_000, # 내용 스트림 바이트(경로 수는 적어도 윤곽선 글자는 스트림이 큼)
    OCR_COV=80,        # OCR 층: 그림 덮음 %
    OCR_HIDDEN=0.8,    # OCR 층: 보이지 않는(또는 묻힌) 글자상자 비율
    BAD_PAGE=0.10,     # ★ 깨짐 쪽: 엉뚱한 글자 / 글자
    SHIFT_MIN_WORDS=80, # 글자 밀림 판정: 라틴 낱말 수 하한
    SHIFT_STOP=0.05,   #   기능어 비율 상한(정상 영어 0.3~0.45)
    SHIFT_UPPER=0.6,   #   대문자 비율 하한(밀린 글자는 대문자로 나오는 일이 많음) — 또는
    SHIFT_VOWEL=0.20,  #   모음 비율 상한(자연어 0.35~0.45, 참고문헌·세르비아어 쪽 0.26 까지 내려감)
    DROP_LETTERS=0.2,  # 글자 빠짐: 글자 비율 상한
    DROP_DIGITS=0.3,   #   숫자 비율 상한(넘으면 숫자 표)
    DROP_GPU=0.3,      #   일반 기호 비율 상한(넘으면 목차 점선·기호 쪽)
    HAN_MIN=50,        # 한자 모지바케: 한자 수 하한
    HAN_SHARE=0.5,     #   한자 / (한글+한자+영문+가나) 하한
    HAN_COMMON=0.3,    #   흔한 한자 비율 상한(실제 중·일 문장 0.75~0.99, 고문·한자 표 0.43~0.5, 모지바케 0.1~0.2 — common_han.py)
    PUA_GARBLED=0.5,   # PUA 가 이 비율 이상이면 P 가 아니라 G
    PUA_KEEP_HG=0.2,   # 한국어 쪽을 P 로 살리려면 한글 비율이 이 이상
    HD_MIN_CHARS=1000, # 한글 빠짐 파일: 글자 수 하한
    HD_HANGUL=0.05,    # 한글 빠짐 파일: 한글 비율 상한
    HD_LETTERS=0.75,   # ★ 한글 빠짐 파일: 글자 비율 상한(영어 논문 0.78~0.97, 한글 빠짐 0.05~0.74 — 경계 겹침 있음)
    SCAN_FILE=0.9,     # ★ 파일 scan_only 문턱(D2-0022 고정 규칙)
    GARBLED_FILE=0.5,  # ★ 파일 garbled 문턱
)
KOREAN_SOURCES = {"kci", "police_manual", "police_textbook", "police_investigation_textbook"}
KCI_LATIN_LANG = {"영어", "독일어", "스페인어"}
KCI_OTHER_LANG = {"중국어", "일본어", "아랍어"}


def script_mode(source, language=None):
    """ko = 한국어 문서(라틴 확장 A·이상 문자·한자 압도를 깨짐으로), latin = 영어 등, other = 중·일·아랍어(무효 글자만)"""
    if source == "kci" and language in KCI_LATIN_LANG:
        return "latin"
    if source == "kci" and language in KCI_OTHER_LANG:
        return "other"
    return "ko" if source in KOREAN_SOURCES else "latin"


def junk_count(m, mode):
    j = m["ffr"] + m.get("pur", m["pua"]) + m["ctl"]   # U+FFFD 는 연속을 하나로(채움 글리프 연속은 깨짐이 아님)
    if mode in ("ko", "latin"):
        j += m["oth"] + m["l1b"]
    if mode == "ko" or (mode == "latin" and m["c"] and m["l1a"] / m["c"] >= 0.3):
        j += m["l1a"]   # 라틴 문서도 À~ſ 가 30% 넘으면 라틴-1 모지바케(Ûª»²¬ó…)
    return j


def letters(m):
    return m["hg"] + m["han"] + m["lat"] + m["kana"] + m["cyr"] + m["grk"] + m["l1a"] + m["lxa"]


def shifted(m, th=TH):
    """글자 밀림 모지바케: 라틴 낱말이 많고, 한글이 거의 없고, 기능어가 거의 없고, 대문자가 과반이거나 모음이 드묾.
    (리투아니아어·터키어·세르비아어·화학명·약어 목록은 기능어가 적어도 소문자·모음 비율이 정상이라 걸리지 않음)"""
    if m.get("lwn", 0) < th["SHIFT_MIN_WORDS"] or not m["lat"] or m["lat"] / m["c"] < 0.5 or m["hg"] / m["c"] >= 0.05:
        return False
    if m["lws"] / m["lwn"] >= th["SHIFT_STOP"]:
        return False
    return m["upc"] / m["lat"] >= th["SHIFT_UPPER"] or m["vow"] / m["lat"] < th["SHIFT_VOWEL"]


def page_class(m, mode="ko", th=TH):
    if m.get("err"):
        return "E"
    c = m["c"]
    if c >= th["MIN_CHARS"]:
        boxes = m["vis"] + m["inv"]
        if m["cov"] >= th["OCR_COV"] and boxes and (m["inv"] + m["bur"]) / boxes >= th["OCR_HIDDEN"]:
            return "O"
        j = junk_count(m, mode)
        if j / c >= th["BAD_PAGE"]:
            # 사용자 정의 영역(PUA)만 많고 나머지는 멀쩡 = 수식·기호 글꼴만 잃은 쪽(HWP 수식 글꼴 등) → P(쪽 유지, PUA 제거)
            pu = m.get("pur", m["pua"])
            rest = j - pu
            if pu / c < th["PUA_GARBLED"] and rest / c < th["BAD_PAGE"] and (mode != "ko" or m["hg"] / c >= th["PUA_KEEP_HG"]):
                return "P"
            return "G"
        # 글자 밀림: 라틴 낱말이 많은데 기능어(the·of·de·dan…)가 거의 없음 — 부호값이 밀린 모지바케(SKLVKLQJ = phishing)
        if shifted(m, th):
            return "G"
        # 글자 빠짐: 글자가 거의 없고 문장부호만 남음(한글 글리프가 추출되지 않는 글꼴 — ". , , ‘ ’ ." 꼴). 숫자 표·목차 점선 쪽은 제외
        if (mode != "other" and letters(m) / c < th["DROP_LETTERS"] and m["dig"] / c < th["DROP_DIGITS"]
                and m["gpu"] / c < th["DROP_GPU"]):
            return "G"
        if (m["han"] >= th["HAN_MIN"] and m["han"] / (m["hg"] + m["han"] + m["lat"] + m["kana"]) >= th["HAN_SHARE"]
                and m["hcm"] / m["han"] < th["HAN_COMMON"]):
            return "G"
        return "T"
    if m["cov"] >= th["IMG_COV"] or m.get("imk", 0) >= th["IMK_MIN"] or m.get("ima", 0) >= th["IMG_AREA"]:
        return "I"
    if m["pth"] >= th["VEC_PATHS"] or m.get("cb", -1) >= th["VEC_BYTES"]:
        return "V"
    return "B"


def file_text_stats(rows, mode):
    C = sum(m["c"] for m in rows)
    return dict(mode=mode, chars=C, hangul=sum(m["hg"] for m in rows) / C if C else 0.0,
                letters=sum(letters(m) for m in rows) / C if C else 0.0)


def hangul_dropped(st, th=TH):
    """한국어 문서인데 파일 전체에서 한글이 거의 없고 글자보다 숫자·문장부호가 두드러짐 = 한글 글리프가 텍스트층에서 빠짐(세 엔진 모두 같음 — (cid: 도 없음)).
    영어로 쓴 논문(언어 메타가 한국어로 잘못 붙은 것)은 글자 비율이 높아(≥0.78) 걸리지 않음."""
    return (st["mode"] == "ko" and st["chars"] >= th["HD_MIN_CHARS"] and st["hangul"] < th["HD_HANGUL"]
            and st["letters"] < th["HD_LETTERS"])


def file_verdict(classes, th=TH, text_stats=None):
    n = len(classes)
    if n == 0:
        return "broken"
    k = {x: classes.count(x) for x in "ETPGOIVB"}
    k["T"] += k["P"]
    if k["E"] == n:
        return "broken"
    nb = n - k["B"]
    if nb == 0:
        return "empty"
    if (k["I"] + k["O"] + k["V"]) / nb >= th["SCAN_FILE"]:
        return "scan_only"
    if k["T"] + k["G"] and k["G"] / (k["T"] + k["G"]) >= th["GARBLED_FILE"]:
        return "garbled"
    if text_stats is not None and hangul_dropped(text_stats, th):
        return "garbled"
    if k["I"] + k["O"] + k["V"] + k["G"] + k["E"]:
        return "mixed"
    return "text"


def page_rows(p):
    """s02 의 열 배열 → 쪽 dict 목록"""
    keys = list(p.keys())
    return [{k: p[k][i] for k in keys} for i in range(len(p["c"]))]
