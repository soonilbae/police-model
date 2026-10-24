"""pdf census 2단계: 파일마다 쪽별 텍스트층 원시 지표(판정은 s03 가 함 — 문턱은 여기 없음).
실행: <scan venv>/bin/python -I s02_scan.py <files_list.jsonl> <out.jsonl> [workers=48]
- 신뢰하지 않는 파일: 워커 프로세스 격리, 파일별 마감(열기 60s + 쪽당 2s, 상한 1800s) 넘으면 kill·재기동,
  워커 비정상 종료(segfault 등)는 crash 로 기록. 워커당 주소 공간 6 GiB 제한. 이어 돌리기(이미 쓴 path 는 건너뜀).
- 엔진: PyMuPDF(탐색용 — 배포 구현은 pypdfium2/pdfminer, D2-0024). 교차 확인은 s05.
쪽 배열(길이 = 쪽 수): c 공백 아닌 글자, ws 공백(줄바꿈 제외), 글자 부류(RX 키: hg 한글 음절 han 한자 lat 영문 dig 숫자
  apu ASCII 기호 l1a/l1b 라틴 확장 grk cyr jm 낱자모 gpu 일반 기호 ffd U+FFFD pua 사용자 정의 영역 c01 U+0001~3 ctl 그 밖 제어, kana lxa mth cmb), oth 나머지, ffr U+FFFD 연속 수, hcm 흔한 한자 수(common_han),
  cid '(cid:' 개수, imk 이미지 마스크 그리기 수, ima 그림 면적 합 %(겹침 중복, 상한 1000), cb 내용 스트림 바이트(글자<100 쪽만, 아니면 -1), cov 그림 덮음 %(24x24 격자), vis 보이는 글자상자 수,
  inv 보이지 않는 글자상자 수(렌더 모드 3 = ignore-text), bur 뒤에 그려진 큰 그림(≥50% 면적) 안에 중심이 든 보이는 글자상자 수, pur PUA 연속 수, lwn/lws 라틴 낱말 수/그중 기능어 수, upc/vow ASCII 대문자/모음 수, nul U+0000,
  pth 벡터 경로 수, ejn/ejl 한글 포함 어절 수/길이 합, err 쪽 오류(1).
"""
import sys, os, json, time, re, hashlib
import multiprocessing as mp
from multiprocessing.connection import wait

ROOT = "/DATA/police-model/corpus"
GRID = 24
RX = {
    "hg": re.compile(r"[\uAC00-\uD7A3]"),
    "han": re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]"),
    "lat": re.compile(r"[A-Za-z]"),
    "dig": re.compile(r"[0-9]"),
    "apu": re.compile(r"[!-/:-@\[-`{-~]"),
    "l1a": re.compile(r"[\u00C0-\u017F]"),          # 라틴-1 보충·확장 A(유럽어 정상 글자)
    "l1b": re.compile(r"[\u0180-\u02FF]"),          # 확장 B·IPA·간격 수식(정상 문서에 드묾 — 모지바케 표지)
    "grk": re.compile(r"[\u0370-\u03FF]"),
    "cyr": re.compile(r"[\u0400-\u052F]"),
    "jm": re.compile(r"[\u3131-\u318E\u1100-\u11FF\uA960-\uA97F\uD7B0-\uD7FF]"),
    "kana": re.compile(r"[\u3040-\u30FF\u31F0-\u31FF\uFF66-\uFF9F]"),
    "lxa": re.compile(r"[\u1E00-\u1EFF]"),          # 라틴 확장 추가(베트남어 등)
    "mth": re.compile(r"[\U0001D400-\U0001D7FF]"),  # 수학 영숫자(수식)
    "cmb": re.compile(r"[\u0300-\u036F]"),          # 결합 발음 기호
    "gpu": re.compile(r"[\u00A0-\u00BF\u00D7\u00F7\u2000-\u2BFF\u3000-\u303F\u3200-\u33FF\uFE30-\uFE4F\uFF00-\uFF65\uFFA0-\uFFEF]"),
    "ffd": re.compile(r"\uFFFD"),
    "pua": re.compile(r"[\uE000-\uF8FF\U000F0000-\U0010FFFF]"),
    "c01": re.compile(r"[\x01-\x03]"),              # 공백 글리프가 U+0001~0003 으로 나오는 경우(HWP·Calibri) — 공백 대체 후보
    "nul": re.compile(r"\x00"),                      # U+0000(UTF-16 해석 잔재·채움) — 지우면 되는 글자
    "ctl": re.compile(r"[\x04-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]"),
}
WS = re.compile(r"\s+")
FFR = re.compile(r"\uFFFD+")
LATW = re.compile(r"[A-Za-z]+")
STOP = frozenset("""the of and to in a is that for on with as by are be this was or from at an it which not were have has their its can we
these also but been they more other than such between into all our one may has had would there will about only who when
de la que el en y los del se las por un para con no una su al es lo como más pero sus le ya o este entre cuando sin sobre
do da em um é com não uma os no na mais as dos ao das tem seu sua ou ser muito há já está também pelo pela até isso
yang dan di dari ini itu dengan untuk dalam tidak pada adalah ke akan oleh atau juga sebagai karena ada
le les des du et est qui dans pour pas sur au par plus ce sont avec der die das und zu den von ist mit sich auf für nicht im dem ein eine als auch""".split())
PUR = re.compile(r"[\uE000-\uF8FF\U000F0000-\U0010FFFF]+")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_han import COMMON_HAN
HG1 = re.compile(r"[가-힣]")
OPEN_S, PER_PAGE_S, CAP_S = 60.0, 2.0, 1800.0
KEYS = ["c", "ws"] + list(RX) + ["oth", "ffr", "pur", "hcm", "lwn", "lws", "upc", "vow", "cid", "imk", "ima", "cov", "vis", "inv", "bur", "pth", "cb", "ejn", "ejl", "err"]


def coverage(rects, W, H):
    if W <= 0 or H <= 0 or not rects:
        return 0
    cells = set()
    for x0, y0, x1, y1 in rects:
        for i in range(GRID):
            cx = (i + 0.5) / GRID * W
            if not (x0 <= cx <= x1):
                continue
            for j in range(GRID):
                cy = (j + 0.5) / GRID * H
                if y0 <= cy <= y1:
                    cells.add((i, j))
        if len(cells) == GRID * GRID:
            break
    return round(100 * len(cells) / (GRID * GRID))


def buried(i, b, bigs):
    """보이는 글자상자 i 가 뒤에 그려진 큰 그림 안에 들어가 가려지는가(상자 중심 기준)"""
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return any(j > i and g[0] <= cx <= g[2] and g[1] <= cy <= g[3] for j, g in bigs)


def page_metrics(pg):
    t = pg.get_text("text")
    nows = WS.sub("", t)
    m = {"c": len(nows)}
    m["ws"] = len(t) - len(nows) - t.count("\n")
    for k, rx in RX.items():
        m[k] = len(rx.findall(nows))
    m["oth"] = m["c"] - sum(m[k] for k in RX)
    m["ffr"] = len(FFR.findall(nows))                  # U+FFFD 연속을 하나로 센 수(채움·괘선 글리프가 연속 FFFD 로 나오는 경우)
    lw = LATW.findall(t)
    m["lwn"] = len(lw)                                  # 라틴 낱말 수
    m["lws"] = sum(1 for w in lw if w.lower() in STOP)  # 그중 흔한 기능어(영·서·포·인니·불·독) — 글자 밀림 모지바케(UP VOEFS = TO UNDER) 판별
    m["upc"] = sum(1 for ch in nows if "A" <= ch <= "Z")    # ASCII 대문자 수
    m["vow"] = sum(1 for ch in nows if ch in "aeiouAEIOU")   # ASCII 모음 수
    m["pur"] = len(PUR.findall(nows))                  # PUA 연속을 하나로 센 수(점선·괘선 채움)
    m["hcm"] = sum(1 for ch in nows if ch in COMMON_HAN) if m["han"] else 0
    m["cid"] = t.count("(cid:")
    toks = [w for w in t.split() if HG1.search(w)]
    m["ejn"], m["ejl"] = len(toks), sum(len(w) for w in toks)
    r = pg.rect
    W, H = r.width, r.height
    bl = pg.get_bboxlog()
    imgs, vis, inv, pth, imk, ima = [], [], 0, 0, 0, 0.0
    bigs = []   # (그리기 순번, bbox) — 쪽 면적 50% 이상 그림
    area = W * H if W > 0 and H > 0 else 1.0
    for idx, (typ, b) in enumerate(bl):
        if "image" in typ or "imgmask" in typ or typ == "fill-shade":
            if "image" in typ or "imgmask" in typ:   # imgmask = 1비트 스텐실(글줄을 비트맵 띠로 찍은 PDF)
                imgs.append(b)
                imk += "imgmask" in typ
                ima += max(0.0, min(b[2], W) - max(b[0], 0)) * max(0.0, min(b[3], H) - max(b[1], 0)) / area
                if (b[2] - b[0]) * (b[3] - b[1]) >= 0.5 * area:
                    bigs.append((idx, b))
        elif typ == "ignore-text":
            inv += 1
        elif typ.endswith("-text"):
            vis.append((idx, b))
        elif typ.endswith("-path"):
            pth += 1
    cov = max(coverage(imgs, W, H), coverage(imgs, H, W)) if imgs else 0  # 회전 좌표계 차이 대비
    cb = -1
    if m["c"] < 100:  # 글자 적은 쪽만: 내용 스트림 바이트(윤곽선 글자 = 경로 수는 적어도 스트림이 큼)
        try:
            cb = len(pg.read_contents())
        except Exception:
            cb = -2
    m.update(imk=imk, ima=round(min(ima, 10.0) * 100), cov=cov, vis=len(vis), inv=inv, pth=pth, cb=cb, bur=sum(1 for i, b in vis if buried(i, b, bigs)), err=0)
    return m, (round(W), round(H), pg.rotation)


def scan_file(rec, conn):
    p = os.path.join(ROOT, rec["path"])
    out = {"path": rec["path"], "source": rec["source"], "size": rec["size"]}
    t0 = time.time()
    import pymupdf
    try:
        data = open(p, "rb").read()
    except Exception as e:
        out.update(status="read_error", error=str(e)[:200]); return out
    out["sha256"] = hashlib.sha256(data).hexdigest()
    out["magic"] = data[:1024].find(b"%PDF") >= 0
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as e:
        out.update(status="open_error", error=str(e)[:200]); return out
    try:
        out["encrypted"] = bool(doc.is_encrypted)
        if doc.needs_pass:
            out.update(status="needs_password"); return out
        n = doc.page_count
        out["pages"] = n
        md = doc.metadata or {}
        out["meta"] = {k: (md.get(k) or "")[:80] for k in ("format", "creator", "producer")}
        conn.send(("pages", n))
        cols = {k: [] for k in KEYS}
        sizes = {}
        nerr = 0
        for i in range(n):
            try:
                m, sz = page_metrics(doc.load_page(i))
                key = f"{sz[0]}x{sz[1]}r{sz[2]}"
                sizes[key] = sizes.get(key, 0) + 1
            except Exception:
                m = {k: 0 for k in KEYS}; m["err"] = 1; nerr += 1
            for k in KEYS:
                cols[k].append(m[k])
        doc.close()
        out["sizes"] = sizes
        out["page_errors"] = nerr
        out["p"] = cols
        out["status"] = "ok" if n > 0 else "zero_pages"
    except Exception as e:
        out.update(status="extract_error", error=str(e)[:200])
    out["secs"] = round(time.time() - t0, 2)
    return out


def worker_main(conn):
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (6 << 30, 6 << 30))
    os.nice(5)
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_warnings(reset=True)
    while True:
        rec = conn.recv()
        if rec is None:
            return
        try:
            res = scan_file(rec, conn)
        except MemoryError:
            res = {"path": rec["path"], "source": rec["source"], "size": rec["size"], "status": "memory_error"}
        except Exception as e:
            res = {"path": rec["path"], "source": rec["source"], "size": rec["size"], "status": "worker_error", "error": str(e)[:200]}
        pymupdf.TOOLS.store_shrink(100)
        conn.send(("done", res))


def main(lst, outp, W):
    recs = [json.loads(l) for l in open(lst)]
    done = set()
    if os.path.exists(outp):
        for l in open(outp):
            try:
                done.add(json.loads(l)["path"])
            except Exception:
                pass
    todo = [r for r in recs if r["path"] not in done]
    todo.sort(key=lambda r: -r["size"])  # 큰 것 먼저
    print("todo", len(todo), "workers", W, flush=True)
    ctx = mp.get_context("fork")
    slots = {}

    def spawn():
        a, b = ctx.Pipe()
        pr = ctx.Process(target=worker_main, args=(b,), daemon=True)
        pr.start(); b.close()
        slots[a] = {"proc": pr, "rec": None, "deadline": 0, "n": 0}
        return a

    def assign(a):
        if todo:
            r = todo.pop(0)
            s = slots[a]; s["rec"] = r; s["deadline"] = time.time() + OPEN_S; s["t0"] = time.time()
            a.send(r)
            return True
        return False

    f = open(outp, "a")
    nout = 0
    for _ in range(W):
        assign(spawn())
    t_start = time.time()
    while any(s["rec"] is not None for s in slots.values()):
        ready = wait([a for a, s in slots.items() if s["rec"] is not None], timeout=1.0)
        for a in ready:
            s = slots[a]
            try:
                kind, val = a.recv()
            except (EOFError, OSError):
                r = s["rec"]
                f.write(json.dumps({"path": r["path"], "source": r["source"], "size": r["size"], "status": "crash",
                                    "exitcode": s["proc"].exitcode}, ensure_ascii=False) + "\n")
                nout += 1
                del slots[a]; a.close()
                assign(spawn())
                continue
            if kind == "pages":
                s["deadline"] = s["t0"] + min(CAP_S, OPEN_S + PER_PAGE_S * val)
            else:
                f.write(json.dumps(val, ensure_ascii=False) + "\n"); nout += 1
                s["rec"] = None; s["n"] += 1
                if s["n"] >= 300:
                    a.send(None); s["proc"].join(5); del slots[a]; a.close()
                    a = spawn()
                if not assign(a):
                    pass
                if nout % 1000 == 0:
                    f.flush(); print(nout, round(time.time() - t_start), "s", flush=True)
        now = time.time()
        for a, s in list(slots.items()):
            if s["rec"] is not None and now > s["deadline"]:
                r = s["rec"]
                s["proc"].kill(); s["proc"].join(5)
                f.write(json.dumps({"path": r["path"], "source": r["source"], "size": r["size"], "status": "timeout",
                                    "secs": round(now - s["t0"], 1)}, ensure_ascii=False) + "\n")
                nout += 1
                del slots[a]; a.close()
                assign(spawn())
    for a, s in slots.items():
        try:
            a.send(None)
        except Exception:
            pass
    f.close()
    print("done", nout, round(time.time() - t_start), "s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 48)
