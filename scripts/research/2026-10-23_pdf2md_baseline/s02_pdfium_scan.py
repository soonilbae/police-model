"""pdf2md 원천 기준선 2단계: pypdfium2(배포 엔진)로 쪽 지표 다시 재기 — 판정은 s03 이 census_rules 로.
실행: envs/extract-gpu/bin/python -I s02_pdfium_scan.py <sample.jsonl> <out.jsonl> [workers=32]
원형: work/pdf2md-fixture-scout/measure_pdfium.py(test-engineer). 원형과 다른 점:
  - 형식 XObject 안 객체의 상자를 부모 form 행렬로 쪽 좌표에 옮김(cov/ima/bigs/bur/vis 상자). 원형 그대로(옮기지 않음)는 cov_raw·ima_raw·bur_raw 로 같이 남김.
  - 보이지 않음 = 렌더 모드 3(inv3) + 7(inv7, 클립 전용) — pdf2md §3.2.2. inv = inv3 + inv7.
  - 글자 < 100 쪽만 경로 조각 수 seg(FPDFPath_CountSegments 합) — pdfium 에 없는 내용 스트림 바이트(cb) 대신(§3.2.2).
  - 2단 의심 col2(보이는 글자 객체가 가운데 세로선을 거의 넘지 않고 좌우에 고루) — 글자 ≥ 300 쪽만.
  - (2차) 글자 = 자르기 상자(CropBox) 안만(get_text_bounded) — get_text_range 는 상자 밖 인쇄 표식·잘린 글자까지 줌(c_all 로 남김).
    객체 상자는 자르기 상자 원점으로 옮김(get_size 는 자르기 상자 크기). bur_opq = 투명도 없는 큰 그림에 묻힌 글자 객체(워터마크 제외).
  - 열기 실패: 예외 문자열·FPDF_GetLastError 값(같은 워커가 앞 파일을 연 뒤라 믿을 수 없음 — s04 가 따로 잼).
격리: 워커 프로세스(fork 전 pdfium 초기화 안 함), 파일별 마감(60 s + 쪽당 2 s, 상한 900 s) 넘으면 kill, 워커 6 GiB, 80 파일마다 재기동.
"""
import sys, os, json, time, hashlib, importlib.util
import multiprocessing as mp
from multiprocessing.connection import wait

ROOT = "/DATA/police-model/corpus"
CENSUS = "/DATA/police-model/scripts/research/2026-10-23_pdf_census"
OPEN_S, PER_PAGE_S, CAP_S = 60.0, 2.0, 900.0


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(CENSUS, name + ".py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


s02 = load("s02_scan")
COLS = ["c", "ws"] + list(s02.RX) + ["oth", "ffr", "pur", "hcm", "lwn", "lws", "upc", "vow", "cid", "ejn", "ejl",
        "imk", "ima", "ima_raw", "cov", "cov_raw", "vis", "inv", "inv3", "inv7", "bur", "bur_raw", "pth", "seg", "nobj", "nform",
        "col2", "ufffe", "x02", "W", "H", "rot", "err", "c_all", "bur_opq", "big_transp"]


def text_metrics(t):
    nows = s02.WS.sub("", t)
    m = {"c": len(nows)}
    m["ws"] = len(t) - len(nows) - t.count("\n") - t.count("\r")
    for k, rx in s02.RX.items():
        m[k] = len(rx.findall(nows))
    m["oth"] = m["c"] - sum(m[k] for k in s02.RX)
    m["ffr"] = len(s02.FFR.findall(nows))
    lw = s02.LATW.findall(t)
    m["lwn"] = len(lw); m["lws"] = sum(1 for w in lw if w.lower() in s02.STOP)
    m["upc"] = sum(1 for ch in nows if "A" <= ch <= "Z"); m["vow"] = sum(1 for ch in nows if ch in "aeiouAEIOU")
    m["pur"] = len(s02.PUR.findall(nows))
    m["hcm"] = sum(1 for ch in nows if ch in s02.COMMON_HAN) if m["han"] else 0
    m["cid"] = t.count("(cid:")
    toks = [w for w in t.split() if s02.HG1.search(w)]
    m["ejn"], m["ejl"] = len(toks), sum(len(w) for w in toks)
    m["ufffe"] = t.count("￾") + t.count("￿"); m["x02"] = t.count("\x02")
    return m


def xform(box, mats):
    l, b, r, t = box
    pts = [(l, b), (l, t), (r, b), (r, t)]
    for (a, bb, c, d, e, f) in reversed(mats):
        pts = [(a * x + c * y + e, bb * x + d * y + f) for x, y in pts]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def page_metrics(pg, R):
    tp = pg.get_textpage()
    cl, cb_, cr, ct = pg.get_cropbox()
    t_all = tp.get_text_range()
    t = tp.get_text_bounded(cl, cb_, cr, ct)   # 2차: 자르기 상자 안 글자만(PyMuPDF 와 같음 — 인쇄 표식·잘려 나간 글자 제외)
    tp.close()
    m = text_metrics(t)
    m["c_all"] = len(s02.WS.sub("", t_all))
    W, H = pg.get_size(); area = W * H if W > 0 and H > 0 else 1.0
    shift = (cl, cb_)
    stack = []   # level 별 form 행렬
    imgs, imgs_raw, vis, vis_raw, bigs, bigs_raw, bigs_opq = [], [], [], [], [], [], []
    ntr = 0
    inv3 = inv7 = pth = imk = seg = nform = 0; ima = ima_raw = 0.0; nobj = 0
    for idx, ob in enumerate(pg.get_objects(max_depth=15)):
        nobj += 1
        lev = getattr(ob, "level", 0)
        del stack[lev:]
        typ = ob.type
        try:
            raw = tuple(ob.get_bounds())
        except Exception:
            raw = (0, 0, 0, 0)
        box = xform(raw, stack) if stack else raw
        box = (box[0] - shift[0], box[1] - shift[1], box[2] - shift[0], box[3] - shift[1])   # 쪽 크기(W,H)와 같은 원점
        if typ == R.FPDF_PAGEOBJ_FORM:
            nform += 1
            mt = ob.get_matrix()
            stack.append((mt.a, mt.b, mt.c, mt.d, mt.e, mt.f))
            continue
        if typ == R.FPDF_PAGEOBJ_IMAGE:
            imgs.append(box); imgs_raw.append(raw)
            try:
                imk += ob.get_metadata().bits_per_pixel == 1
            except Exception:
                pass
            for bx, acc in ((box, "x"), (raw, "r")):
                l, b, r, t_ = bx
                v = max(0.0, min(r, W) - max(l, 0)) * max(0.0, min(t_, H) - max(b, 0)) / area
                if acc == "x": ima += v
                else: ima_raw += v
            if (box[2] - box[0]) * (box[3] - box[1]) >= 0.5 * area:
                bigs.append((idx, box))
                try: tr = bool(R.FPDFPageObj_HasTransparency(ob.raw))
                except Exception: tr = False
                if not tr: bigs_opq.append((idx, box))
                else: ntr += 1
            if (raw[2] - raw[0]) * (raw[3] - raw[1]) >= 0.5 * area: bigs_raw.append((idx, raw))
        elif typ == R.FPDF_PAGEOBJ_TEXT:
            md = R.FPDFTextObj_GetTextRenderMode(ob.raw)
            if md == R.FPDF_TEXTRENDERMODE_INVISIBLE: inv3 += 1
            elif md == R.FPDF_TEXTRENDERMODE_CLIP: inv7 += 1
            else:
                vis.append((idx, box)); vis_raw.append((idx, raw))
        elif typ == R.FPDF_PAGEOBJ_PATH:
            pth += 1
            if m["c"] < 100:
                seg += max(0, R.FPDFPath_CountSegments(ob.raw))
    cov = max(s02.coverage(imgs, W, H), s02.coverage(imgs, H, W)) if imgs else 0
    cov_raw = max(s02.coverage(imgs_raw, W, H), s02.coverage(imgs_raw, H, W)) if imgs_raw else 0
    col2 = -1
    if m["c"] >= 300 and len(vis) >= 20:
        bx = [b for _, b in vis if b[2] > b[0]]
        if len(bx) >= 20:
            lo = min(b[0] for b in bx); hi = max(b[2] for b in bx); mid = (lo + hi) / 2; ext = hi - lo
            n = len(bx)
            left = sum(1 for b in bx if (b[0] + b[2]) / 2 < mid - 0.05 * ext)
            right = sum(1 for b in bx if (b[0] + b[2]) / 2 > mid + 0.05 * ext)
            cross = sum(1 for b in bx if b[0] < mid - 0.01 * ext and b[2] > mid + 0.01 * ext)
            col2 = int(left >= 0.3 * n and right >= 0.3 * n and cross <= 0.03 * n)
    m.update(imk=imk, ima=round(min(ima, 10.0) * 100), ima_raw=round(min(ima_raw, 10.0) * 100), cov=cov, cov_raw=cov_raw,
             vis=len(vis), inv=inv3 + inv7, inv3=inv3, inv7=inv7, pth=pth, seg=seg, nobj=nobj, nform=nform, col2=col2,
             bur=sum(1 for i, b in vis if s02.buried(i, b, bigs)), bur_opq=sum(1 for i, b in vis if s02.buried(i, b, bigs_opq)), big_transp=ntr, bur_raw=sum(1 for i, b in vis_raw if s02.buried(i, b, bigs_raw)),
             W=round(W), H=round(H), rot=pg.get_rotation(), err=0)
    return m


def scan_file(rec, conn):
    import pypdfium2 as pdfium, pypdfium2.raw as R
    p = os.path.join(ROOT, rec["path"])
    out = {"path": rec["path"], "source": rec["source"]}
    t0 = time.time()
    data = open(p, "rb").read()
    out["bytes"] = len(data); out["sha256"] = hashlib.sha256(data).hexdigest()
    try:
        doc = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        out.update(status="open_failed", pdfium_err=R.FPDF_GetLastError(), error=str(e)[:160], secs=round(time.time() - t0, 2))
        return out
    n = len(doc); out["pages"] = n
    try:
        out["security_rev"] = R.FPDF_GetSecurityHandlerRevision(doc.raw)
    except Exception:
        out["security_rev"] = None
    conn.send(("pages", n))
    cols = {k: [] for k in COLS}
    for i in range(n):
        try:
            pg = doc[i]
            m = page_metrics(pg, R)
            pg.close()
        except Exception as e:
            m = {k: 0 for k in COLS}; m["err"] = 1; m["col2"] = -1
            out.setdefault("page_err_msgs", []).append([i + 1, str(e)[:120]])
        for k in COLS:
            cols[k].append(m[k])
    doc.close()
    out["p"] = cols
    out["status"] = "ok" if n else "zero_pages"
    out["secs"] = round(time.time() - t0, 2)
    return out


def worker_main(conn):
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (6 << 30, 6 << 30))
    os.nice(5)
    while True:
        rec = conn.recv()
        if rec is None:
            return
        try:
            res = scan_file(rec, conn)
        except MemoryError:
            res = {"path": rec["path"], "source": rec["source"], "status": "memory_error"}
        except Exception as e:
            res = {"path": rec["path"], "source": rec["source"], "status": "worker_error", "error": str(e)[:200]}
        conn.send(("done", res))


def main(lst, outp, W):
    recs = [json.loads(l) for l in open(lst, encoding="utf-8")]
    done = set()
    if os.path.exists(outp):
        for l in open(outp, encoding="utf-8"):
            try: done.add(json.loads(l)["path"])
            except Exception: pass
    todo = [r for r in recs if r["path"] not in done]
    todo.sort(key=lambda r: -(r.get("census_pages") or 0))
    print("todo", len(todo), "workers", W, flush=True)
    ctx = mp.get_context("fork")
    slots = {}

    def spawn():
        a, b = ctx.Pipe()
        pr = ctx.Process(target=worker_main, args=(b,), daemon=True); pr.start(); b.close()
        slots[a] = {"proc": pr, "rec": None, "deadline": 0, "n": 0}
        return a

    def assign(a):
        if todo:
            r = todo.pop(0); s = slots[a]; s["rec"] = r; s["t0"] = time.time(); s["deadline"] = s["t0"] + OPEN_S
            a.send(r)

    f = open(outp, "a", encoding="utf-8")
    nout = 0; t_start = time.time()
    for _ in range(W):
        assign(spawn())
    while any(s["rec"] is not None for s in slots.values()):
        for a in wait([a for a, s in slots.items() if s["rec"] is not None], timeout=1.0):
            s = slots[a]
            try:
                kind, val = a.recv()
            except (EOFError, OSError):
                r = s["rec"]
                f.write(json.dumps({"path": r["path"], "source": r["source"], "status": "crash", "exitcode": s["proc"].exitcode}, ensure_ascii=False) + "\n")
                nout += 1; del slots[a]; a.close(); assign(spawn()); continue
            if kind == "pages":
                s["deadline"] = s["t0"] + min(CAP_S, OPEN_S + PER_PAGE_S * val)
            else:
                f.write(json.dumps(val, ensure_ascii=False) + "\n"); nout += 1
                s["rec"] = None; s["n"] += 1
                if s["n"] >= 80:
                    a.send(None); s["proc"].join(5); del slots[a]; a.close(); a = spawn()
                assign(a)
                if nout % 200 == 0:
                    f.flush(); print(nout, round(time.time() - t_start), "s", flush=True)
        now = time.time()
        for a, s in list(slots.items()):
            if s["rec"] is not None and now > s["deadline"]:
                r = s["rec"]; s["proc"].kill(); s["proc"].join(5)
                f.write(json.dumps({"path": r["path"], "source": r["source"], "status": "timeout", "secs": round(now - s["t0"], 1)}, ensure_ascii=False) + "\n")
                nout += 1; del slots[a]; a.close(); assign(spawn())
    for a in slots:
        try: a.send(None)
        except Exception: pass
    f.close()
    print("done", nout, round(time.time() - t_start), "s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 32)
