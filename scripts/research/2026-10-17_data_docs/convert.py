"""AI Hub 데이터 설명서 16종 → corpus/aihub/data-doc/<키>/ (원본 사본 NFC 이름 + .md + 표 .json).
실행: python3 -I scripts/research/2026-10-17_data_docs/convert.py  (작업 디렉터리는 데이터 밖)
- 원천 /DATA/raw-data/data-doc 는 읽기만. 파일명이 NFD 라 NFC 로 맞춰 사본을 둔다. zip 은 같은 16개(sha256 대조)라 낱개만 쓴다. __MACOSX 제외.
- HWP: rhwp export-markdown(쪽별 .md → 하나로 이음, 쪽 경계는 HTML 주석) + export-tables(격자 JSON).
- PDF: work/venvs/scan 의 pymupdf 로 쪽별 텍스트(+find_tables) — 별도 프로세스(pdf2md.py)를 파일 인자로 부른다.
"""
import hashlib, json, os, shutil, subprocess, sys, unicodedata, tempfile
from pathlib import Path

ROOT = Path("/DATA/police-model")
SRC = Path("/DATA/raw-data/data-doc")
DST = ROOT / "corpus/aihub/data-doc"
WORK = ROOT / "work/research/2026-10-17_data_docs"
RHWP = ROOT / "work/tools/bin/rhwp"
PYSCAN = ROOT / "work/venvs/scan/bin/python"
HERE = Path(__file__).resolve().parent

# NFC 부분 문자열 → 데이터셋 키
MAP = [
    ("(02-03) 행정법", "aihub_admin"),
    ("(02-04) 형사법", "aihub_criminal"),
    ("001.민사법", "aihub_civil"),
    ("090-114_", "aihub_114"),
    ("091-115_", "aihub_115"),
    ("114. 초거대 언어 모델 신뢰성", "aihub_trustbench"),
    ("금융법률_기계독해", "aihub_mrc151"),
    ("행정 문서 대상 기계독", "aihub_mrc016"),
    ("한국어 성능이 개선된 초거대AI", "aihub_rlhf"),
    ("뉴스 기사 기계독해", "aihub_news_mrc"),
    ("대규모 구매도서", "aihub_books"),
    ("국회 회의록", "aihub_assembly"),
    ("공공 민원 상담", "aihub_public_complaint"),
    ("민간 민원 상담", "aihub_civil_complaint"),
    ("전문분야_기술과학 한국어 멀티세션", "aihub_tech_multisession"),
    ("일상대화 한국어 멀티세션", "_no_data"),
    # 2차(2026-10-17 오후 반입 — 사람이 「데이터설명서3.zip」 을 raw-data 에 풀어 둔 낱개)
    ("국가기록물 대상 초거대 AI", "aihub_national_archives"),
    ("요약문 및 레포트 생성", "aihub_summary_report"),
    ("지식검색대화", "aihub_knowledge_dialog"),
    ("지식검색 대화", "aihub_knowledge_dialog"),
    ("공감형대화", "aihub_empathy_dialog"),
    ("구축활용가이드라인-민사법", "aihub_civil"),
    ("구축활용가이드라인-초거대 언어모델 신뢰성", "aihub_trustbench"),
    ("데이터설명서-법률:규정 텍스트 분석 데이터 (고도화)", "aihub_115"),
    # 3차(2026-10-17 저녁): 019 설명서·구축 가이드라인
    ("법률규정 텍스트 분석 데이터", "aihub_019"),   # 091-115_ 판과 바이트가 같음 → sha 중복으로 건너뜀
]

EXTRA_COPIES = [("aihub_rlhf", "aihub_rag")]

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def key_of(nfc):
    ks = sorted({k for s, k in MAP if s in nfc})
    assert len(ks) == 1, (nfc, ks)
    return ks[0]

def cell_md(t):
    return (t or "").replace("|", "\\|").replace("\n", " <br> ").strip()

def render_table(t, title, out):
    R, C = t["rows"], t["cols"]
    grid = [["" for _ in range(C)] for _ in range(R)]
    nested = []
    for c in t["cells"]:
        if c["row"] < R and c["col"] < C:
            grid[c["row"]][c["col"]] = cell_md(c.get("text"))
        for k, n in enumerate(c.get("nested") or [], 1):
            nested.append((f"{title}-{len(nested)+1}", c["row"] + 1, c["col"] + 1, n))
    out.append(f"**{title}** ({R}×{C}; 병합 셀은 왼쪽 위 칸에만 글이 있음)\n")
    out.append("| " + " | ".join(grid[0]) + " |")
    out.append("|" + " --- |" * C)
    for row in grid[1:]:
        out.append("| " + " | ".join(row) + " |")
    out.append("")
    for name, r, c, n in nested:
        render_table(n, f"{name} (상위 {r}행 {c}열 안)", out)

def tables_md(tj, mdp, src_name):
    d = json.loads(tj.read_text(encoding="utf-8"))
    out = [f"# {src_name} — 표 구조 (rhwp export-tables 격자 JSON 에서 그림)", "",
           "> 표마다 한 번만 그림(export-markdown 은 쪽을 넘는 표를 쪽마다 되풀이해 쓰지 않음). 쪽 인용은 같은 이름의 .md(export-text, 쪽별) 를 볼 것.", ""]
    for i, t in enumerate(d.get("tables", []), 1):
        render_table(t, f"표 {i}", out)
    mdp.write_text(unicodedata.normalize("NFC", "\n".join(out)), encoding="utf-8")
    return len(d.get("tables", []))

def conv_hwp(src, outdir, stem):
    tmp = Path(tempfile.mkdtemp(dir=WORK))
    r = subprocess.run([str(RHWP), "export-text", str(src), "-o", str(tmp / "txt")], capture_output=True, text=True, cwd=str(WORK))
    pages = sorted((tmp / "txt").glob("*.txt"), key=lambda p: (len(p.name), p.name))
    parts = [f"# {src.name} — 본문 텍스트 (rhwp export-text, 쪽별)", "",
             "> 쪽 = rhwp 조판 쪽(1부터). 줄바꿈은 원문 화면의 줄 끝이라 낱말 중간에서 끊길 수 있음. 표 구조는 같은 이름의 .tables.md/.tables.json.", ""]
    for i, p in enumerate(pages, 1):
        parts.append(f"## 쪽 {i}\n\n" + unicodedata.normalize("NFC", p.read_text(encoding="utf-8")).rstrip() + "\n")
    (outdir / f"{stem}.md").write_text("\n".join(parts), encoding="utf-8")
    tj = outdir / f"{stem}.tables.json"
    r2 = subprocess.run([str(RHWP), "export-tables", str(src), "-o", str(tj)], capture_output=True, text=True, cwd=str(WORK))
    ntab = tables_md(tj, outdir / f"{stem}.tables.md", src.name) if tj.exists() else 0
    # 그림(표가 그림으로 들어간 경우 확인용): export-markdown 의 assets 만 가져온다
    r3 = subprocess.run([str(RHWP), "export-markdown", str(src), "-o", str(tmp / "md")], capture_output=True, text=True, cwd=str(WORK))
    imgs = []
    for a in (tmp / "md").glob("*_assets"):
        dst = outdir / f"{stem}_images"
        dst.mkdir(exist_ok=True)
        for f in sorted(a.iterdir()):
            shutil.copyfile(f, dst / f.name); imgs.append(f.name)
    shutil.rmtree(tmp)
    return {"pages": len(pages), "md_rc": r.returncode, "tables_rc": r2.returncode, "tables": ntab, "images": len(imgs),
            "stderr": (r.stderr[-200:] + r2.stderr[-200:]).strip()}

def conv_pdf(src, outdir, stem):
    r = subprocess.run(["uv", "run", "--no-project", "--with", "pypdfium2", "--with", "pymupdf", "python", "-I", str(HERE / "pdf2md.py"), str(src), str(outdir / f"{stem}.md"), str(outdir / f"{stem}.tables.json")],
                       capture_output=True, text=True, cwd=str(WORK))
    info = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
    return {"pages": info.get("pages"), "md_rc": r.returncode, "tables_rc": r.returncode, "stderr": r.stderr[-300:].strip()}

def main():
    DST.mkdir(parents=True, exist_ok=True)
    rows = []; seen = {}
    for name in sorted(os.listdir(SRC)):
        src = SRC / name
        if not src.is_file() or name.endswith(".zip"):
            continue
        nfc = unicodedata.normalize("NFC", name)
        h0 = sha(src)
        if h0 in seen:   # 같은 바이트의 다른 이름(115 두 판) — 한 번만 둔다
            print(json.dumps({"skip_duplicate": nfc, "same_as": seen[h0]}, ensure_ascii=False)); continue
        seen[h0] = nfc
        key = key_of(nfc)
        outdir = DST / key
        outdir.mkdir(parents=True, exist_ok=True)
        copy = outdir / nfc.replace(":", "_").replace("/", "_")
        shutil.copyfile(src, copy)
        h = sha(src); assert sha(copy) == h
        stem = Path(copy.name).stem
        info = conv_hwp(copy, outdir, stem) if nfc.lower().endswith(".hwp") else conv_pdf(copy, outdir, stem)
        md = outdir / f"{stem}.md"
        tj = outdir / f"{stem}.tables.json"
        info.update(key=key, src_name_nfc=nfc, copy=str(copy.relative_to(DST)), sha256=h, bytes=src.stat().st_size,
                    md_chars=len(md.read_text(encoding="utf-8")) if md.exists() else 0,
                    tables_bytes=tj.stat().st_size if tj.exists() else 0)
        rows.append(info)
        print(json.dumps(info, ensure_ascii=False))
    # 설명서 하나가 두 원천을 덮음(한국어말뭉치 = aihub_rag 디렉터리, RLHF = aihub_rlhf) — 키별로 찾을 수 있게 사본을 둔다
    for src_key, dst_key in EXTRA_COPIES:
        if (DST / dst_key).exists(): shutil.rmtree(DST / dst_key)
        shutil.copytree(DST / src_key, DST / dst_key)
    (WORK / "convert_log.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
