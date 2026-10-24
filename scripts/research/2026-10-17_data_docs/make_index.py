"""corpus/aihub/data-doc/INDEX.md — 설명서 ↔ 데이터셋 키 ↔ sha256 대응표. 인자: <data-doc 디렉터리>"""
import hashlib, json, sys, pathlib
root = pathlib.Path(sys.argv[1])
LOG = [r for r in json.load(open("/DATA/police-model/work/research/2026-10-17_data_docs/convert_log.json", encoding="utf-8")) if "key" in r]
bycopy = {pathlib.Path(r["copy"]).name: r for r in LOG}
NOTE = {
    "aihub_admin": "행정법 LLM(HJ_*)", "aihub_criminal": "형사법 LLM(HS_*)",
    "aihub_civil": "민사법 LLM — 설명서가 메타표·분포표·예시 그림뿐(구축 방법 절 없음). 그림 2개는 WMF",
    "aihub_114": "114 법률 지식기반 관계(세법 트리플)", "aihub_115": "115 상황별 판례(쟁점 QA·질의회신 QA)",
    "aihub_trustbench": "신뢰성 벤치 — 앞 절반(2~6쪽)은 샘플 공개용(21건), 뒤 절반(7~11쪽)이 전체 공개용(83,000건)",
    "aihub_mrc151": "151 금융·법률 기계독해 — 2쪽 국문 데이터셋명이 「뉴스기사 기계독해」로 잘못 적힘(설명서 오기)",
    "aihub_mrc016": "016 행정문서 기계독해(PDF)", "aihub_rlhf": "「한국어 성능이 개선된 초거대AI 언어모델」 — 한국어말뭉치(=aihub_rag 디렉터리)와 RLHF 를 한 설명서가 덮음",
    "aihub_rag": "aihub_rlhf 와 같은 설명서의 사본(한국어말뭉치 부분). 청크당 QA 4개는 설명서에 언급 없음",
    "aihub_news_mrc": "새 원천 — 뉴스기사 기계독해(PDF)", "aihub_books": "새 원천 — 대규모 구매도서 말뭉치(PDF, 분포표는 그림)",
    "aihub_assembly": "새 원천 — 국회 회의록 기반 지식 검색", "aihub_public_complaint": "새 원천 — 공공 민원 상담 LLM",
    "aihub_civil_complaint": "새 원천 — 민간 민원 상담 LLM", "aihub_tech_multisession": "새 원천 — 전문분야(기술과학) 멀티세션",
    "_no_data": "일상대화 한국어 멀티세션 — corpus 에 데이터 없음(설명서만)",
    "aihub_national_archives": "2차 새 원천(119) — 국가기록물 대상 말뭉치",
    "aihub_summary_report": "2차 새 원천(022) — 요약문 및 레포트 생성(PDF)",
    "aihub_knowledge_dialog": "2차 새 원천(045) — 지식검색 대화",
    "aihub_empathy_dialog": "2차 새 원천(046) — 공감형 대화",
    "aihub_019": "3차 — 019 법률·규정(판결서·약관) 텍스트 분석. 설명서 + 데이터구축가이드라인(PDF)",
}
rows = []
for d in sorted(p for p in root.iterdir() if p.is_dir()):
    k = d.name
    for orig in sorted(f for f in d.iterdir() if f.suffix.lower() in (".hwp", ".pdf")):
        src = bycopy[orig.name]
        h = hashlib.sha256(orig.read_bytes()).hexdigest()
        stem = orig.stem
        files = [orig.name, f"{stem}.md", f"{stem}.tables.json"] + ([f"{stem}.tables.md"] if (d / f"{stem}.tables.md").exists() else [])
        imgs = sorted((d / f"{stem}_images").glob("*")) if (d / f"{stem}_images").exists() else []
        kind = "구축활용가이드" if ("구축활용가이드" in orig.name or "구축가이드라인" in orig.name) else "데이터설명서"
        rows.append((k, src["src_name_nfc"], orig.suffix[1:].upper() + " · " + kind, orig.stat().st_size, h, src["pages"], files, len(imgs), NOTE.get(k, "")))
out = ["# AI Hub 데이터 설명서 — 대응표 (2026-10-17 고정)", "",
       "> 원본: `/DATA/raw-data/data-doc/`(사람이 2026-10-16~17 반입, 읽기 전용). 낱개 16개(HWP 13·PDF 3)와 `데이터설명서.zip` 의 16개 멤버는 sha256 이 전부 같아 낱개만 씀. `__MACOSX/` 찌꺼기 제외.",
       "> 원본 파일명은 NFD(맥 압축) — 사본은 NFC 이름으로 두고 `:` 는 `_` 로 바꿈. 내용은 바이트 그대로(sha256 = 원본).",
       "> 변환: HWP → `rhwp export-text`(쪽별 본문, `.md`) + `rhwp export-tables`(격자 JSON `.tables.json`, 그것을 그린 `.tables.md`) + 그림(`_images/`, BMP 는 PNG 로). PDF → pymupdf 쪽별 텍스트·표.",
       ">  `rhwp export-markdown` 은 쪽을 넘는 표를 쪽마다 통째로 되풀이해 써서(이 설명서들은 거의 전부가 큰 표 하나) 쓰지 않음. 셀 글의 export-text 포함률은 표 셀 줄 기준 99.9% 이상(누락 4줄 — `work/research/2026-10-17_data_docs/cover.tsv`).",
       "> 재현: `scripts/research/2026-10-17_data_docs/run_all.sh`. 내용 정리: `docs/data/data-docs-2026-10-17.md`.",
       "> 019(법률·규정 텍스트 분석) 설명서는 1·2차 반입분에 없었고 3차(같은 날 저녁)에 설명서 HWP·구축 가이드라인 PDF 가 들어옴.",
       "> 2차(같은 날 오후): 사람이 `데이터설명서3.zip` 을 raw-data 에 풀어 둔 낱개 11개 반입(zip 자체는 raw-data 에 없음 — 1차의 `데이터설명서.zip` 도 사라짐). 그중 `데이터설명서-법률:규정 텍스트 분석 데이터 (고도화)-…hwp` 는 1차 `091-115_…hwp` 와 **바이트가 같아(sha256 4bf0567d…)** 한 번만 둠. 구축활용가이드(가이드라인)는 설명서와 같은 키 디렉터리에.",
       "> PDF 본문은 pypdfium2(1·2차 모두 다시 뽑음), PDF 표는 pymupdf find_tables.", "",
       "| 데이터셋 키 | 설명서(원래 이름, NFC) | 형식 · 종류 | 바이트 | sha256 | 쪽 | 그림 | 비고 |", "|---|---|---|---|---|---|---|---|"]
for k, name, fmt, b, h, pages, files, nimg, note in rows:
    out.append(f"| `{k}` | {name} | {fmt} | {b:,} | `{h}` | {pages} | {nimg} | {note} |")
out += ["", "디렉터리마다: 원본 사본 · `<이름>.md`(본문, 쪽별 `## 쪽 N`) · `<이름>.tables.json`(+ HWP 는 `.tables.md`) · `<이름>_images/`(있으면).", ""]
(root / "INDEX.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out[-25:]))
