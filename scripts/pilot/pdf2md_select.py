# SPDX-License-Identifier: Apache-2.0
"""pdf2md 파일럿 선정 목록 만들기(docs/tools/pdf2md.md §5.4 — 결정적: 같은 입력이면 같은 바이트).

    python3 -I scripts/pilot/pdf2md_select.py [--repo .] [--corpus-dir <repo>/corpus] [--out recipes/police/pilots/pdf2md_pilot_2026-10.tsv]

재료(시험 표본을 고르는 데만 씀 — 변환 입력·판정 규칙 입력이 아님, R1):
  work/research/2026-10-23_pdf_census/census_files.jsonl(판정·글자 지표·범위 표지)
  work/research/2026-10-23_v1_pdf_conversion/s07_kci_layout_probe.jsonl(KCI 쪽 구조 탐침 — 2단 쪽)
규칙: 원천마다 층을 위에서부터 겹치지 않게 배정하고, 층마다 「NFC 상대경로 UTF-8 의 sha256」 오름차순 앞에서 몫만큼(같은 바이트 sha256 은
처음 고른 파일 하나만). 층에 몫만큼 없으면 모자란 수를 그 원천의 「보통」 층에서 채우고 머리 주석에 적는다. 몫의 합은 config
convert.pdf_pilot(kci·manual·textbook)과 같아야 한다(다르면 멈춤). 고른 파일은 corpus 에서 다시 읽어 sha256·크기를 확인한다(census 값과
다르면 멈춤). 출력 열: source path sha256 size stratum script(census script_mode — 파일럿 방식이 origin.lang 대신 씀). 끝에 목록 파일 sha256 을 알려 줌(config convert.pdf_pilot.selection.sha256 에 적을 값).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

# 보조 목록(§5.4.1) 조건 — expect.file_class(새 규칙으로도 남는 문서 = 되살아날 문서)
LEGACY_AUX_FILE_CLASSES = {"text", "mixed"}

# 층 정의(계약 §5.4 표) — (원천, 층 이름, 몫, 조건). 위에서부터 배정.
KCI_STRATA = ["two_column", "spacing_lost", "space_glyph", "garbled_edge", "pua_loss", "normal"]
QUOTA = {
    ("kci", "two_column"): 10,
    ("kci", "spacing_lost"): 10,
    ("kci", "space_glyph"): 3,
    ("kci", "garbled_edge"): 7,
    ("kci", "pua_loss"): 3,
    ("kci", "normal"): 17,
    ("police_manual", "garbled"): 4,
    ("police_manual", "scan_half"): 4,
    ("police_manual", "mixed"): 4,
    ("police_manual", "normal"): 8,
    ("police_textbook", "figure_heavy"): 1,
    ("police_investigation_textbook", "normal"): 1,
}
ORDER = {
    "kci": KCI_STRATA,
    "police_manual": ["garbled", "scan_half", "mixed", "normal"],
    "police_textbook": ["figure_heavy"],
    "police_investigation_textbook": ["normal"],
}
CONFIG_KEY = {
    "kci": ("kci",),
    "police_manual": ("manual",),
    "police_textbook": ("textbook",),
    "police_investigation_textbook": ("textbook",),
}
# 「띄어쓰기 소실」 층의 어절 길이 문턱 = config convert.spacing_word_len.detect(도구의 탐지 문턱과 같은 값 — 감사 PD52)
TEXTBOOK_FIGURE = "재난과경찰"  # 계약 §5.4: 경찰대학 교재 「재난과경찰」(그림 쪽 46% — census §6)


def path_key(p: str) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", p).encode("utf-8")).hexdigest()


def two_column_paths(probe: Path, corpus_prefix: str) -> set[str]:
    out = set()
    for line in probe.open(encoding="utf-8"):
        r = json.loads(line)
        pages = [p for p in r.get("pp", []) if p.get("chars", 0) > 0 and not p.get("no_text")]
        if pages and sum(1 for p in pages if p.get("two_col")) * 2 >= len(pages):
            p = r["path"]
            out.add(p[len(corpus_prefix) :] if p.startswith(corpus_prefix) else p)
    return out


def scan_half_mixed(r: dict) -> bool:
    """매뉴얼 「스캔 절반 이상」(계약 판 1.4 §5.4·§5.6 한 뜻, D2-0185 ⑥) = mixed 이고 빠진 쪽 > 2 이며 빠진 쪽 / 쪽 수 ≥ 0.5
    (census §6 의 배타 구간 — 「제외 쪽 ≤ 2」 구간이 먼저). 빠진 쪽 = census pages_excluded."""
    if r.get("verdict") != "mixed" or not r.get("pages"):
        return False
    ex = len(r.get("pages_excluded") or [])
    return ex > 2 and ex / r["pages"] >= 0.5


STRATUM_KO = {
    "two_column": "2단",
    "spacing_lost": "띄어쓰기 소실",
    "space_glyph": "공백 글리프",
    "garbled_edge": "깨짐 경계",
    "pua_loss": "기호 글꼴 손실",
    "normal": "보통",
    "garbled": "깨짐",
    "scan_half": "스캔 절반 이상",
    "mixed": "섞임",
    "figure_heavy": "그림 쪽 많음",
}
# 엔진까지 가지 않고 쪽 판정에서 빠지는 것을 보는 층(성공률 분모에서 따로 — §5.4)
TRIAGE_ONLY_STRATA = {("police_manual", "garbled"), ("police_manual", "scan_half")}


def population(rows: list[dict], two_col: set[str]) -> dict[tuple[str, str], int]:
    """층 모집단 수 — 원천마다 §5.4 층 조건을 위에서부터 겹치지 않게(몫 없이) 적용(층 가중 외삽의 분자, §5.5)."""
    out: dict[tuple[str, str], int] = {}
    for r in rows:
        if r["source"] not in ORDER:
            continue
        el = stratum_of(r, two_col)
        st = next((s for s in ORDER[r["source"]] if s in el), None)
        if st is not None:
            out[(r["source"], st)] = out.get((r["source"], st), 0) + 1
    return out


def stratum_of(r: dict, two_col: set[str]) -> list[str]:
    """그 파일이 들 수 있는 층들(위에서부터의 순서는 ORDER 가 정함)."""
    src, s = r["source"], []
    pc = r.get("page_counts") or {}
    if src == "kci":
        if not r.get("in_scope") or r.get("status") != "ok":
            return []
        if r["path"] in two_col:
            s.append("two_column")
        if (r.get("eojeol_mean") or 0) > SPACING_DETECT and (r.get("space_sub_u0001_3") or 0) == 0:
            s.append("spacing_lost")
        if (r.get("space_sub_u0001_3") or 0) > 0:
            s.append("space_glyph")
        jr = r.get("junk_ratio") or 0
        if (r.get("verdict") == "mixed" and pc.get("G", 0) >= 1) or 0.05 <= jr < 0.10:
            s.append("garbled_edge")
        if r.get("pages_pua_loss"):
            s.append("pua_loss")
        if r.get("verdict") == "text":
            s.append("normal")
    elif src == "police_manual":
        v = r.get("verdict")
        if v == "garbled":
            s.append("garbled")
        if scan_half_mixed(r):
            s.append("scan_half")
        if v == "mixed":
            s.append("mixed")
        if v == "text":
            s.append("normal")
    elif src == "police_textbook":
        if Path(r["path"]).stem == TEXTBOOK_FIGURE:
            s.append("figure_heavy")
    elif src == "police_investigation_textbook" and r.get("status") == "ok":
        s.append("normal")
    return s


def script_of(r: dict) -> str:
    """글자 판정 방식 열(계약 판 1.3 D2-0183 ㉒) = census 의 script_mode(ko·latin·other). 없으면 멈춤(값을 지어내지 않음)."""
    v = r.get("script_mode")
    if v not in ("ko", "latin", "other"):
        raise SystemExit(f"census script_mode 가 없음·모름: {r['path']} → {v!r}")
    return v


SPACING_DETECT: float = float("nan")  # main 이 config 에서 채움


def _config_text(repo: Path) -> str:
    """config.yaml 과 config/*.yaml 의 글을 이어 붙임(yaml 라이브러리 없이 절만 찾는 정규식용 — 절은 한 파일에만 있음)."""
    rd = repo / "recipes/police"
    return "\n".join(
        p.read_text(encoding="utf-8")
        for p in (rd / "config.yaml", *sorted((rd / "config").glob("*.yaml")))
    )


def config_spacing_detect(repo: Path) -> float:
    """config convert.spacing_word_len.detect(yaml 라이브러리 없이 그 절만 읽음 — -I 실행)."""
    text = _config_text(repo)
    m = re.search(r"^  spacing_word_len:.*\n(?:\s*#.*\n)*\s+detect:\s*([0-9.]+)", text, re.M)
    if not m:
        raise SystemExit("config convert.spacing_word_len.detect 를 찾지 못함")
    return float(m.group(1))


def config_counts(repo: Path) -> dict[str, int]:
    """config convert.pdf_pilot 의 kci·manual·textbook(yaml 라이브러리 없이 그 절만 읽음)."""
    text = _config_text(repo)
    m = re.search(r"^  pdf_pilot:\s*(?:#.*)?\n((?:    .*\n|\s*\n)+)", text, re.M)
    if not m:
        raise SystemExit("config convert.pdf_pilot 를 찾지 못함")
    out = {}
    for k in ("kci", "manual", "textbook"):
        mm = re.search(rf"^    {k}:\s*(\d+)", m.group(1), re.M)
        if not mm:
            raise SystemExit(f"config convert.pdf_pilot.{k} 없음")
        out[k] = int(mm.group(1))
    return out


def select(rows: list[dict], two_col: set[str]) -> tuple[list[dict], list[str]]:
    picked: list[dict] = []
    notes: list[str] = []
    seen_sha: set[str] = set()
    used: set[str] = set()
    for src, strata in ORDER.items():
        cand = sorted((r for r in rows if r["source"] == src), key=lambda r: path_key(r["path"]))
        elig = {r["path"]: stratum_of(r, two_col) for r in cand}
        short = 0
        for st in strata:
            want = QUOTA[(src, st)] + (short if st == "normal" else 0)
            got = 0
            for r in cand:
                if got >= want:
                    break
                if r["path"] in used or st not in elig[r["path"]] or r["sha256"] in seen_sha:
                    continue
                picked.append({**r, "stratum": st})
                used.add(r["path"])
                seen_sha.add(r["sha256"])
                got += 1
            if got < want:
                if st == "normal":
                    notes.append(f"{src} 보통 층에서도 {want - got}개 모자람")
                else:
                    notes.append(
                        f"{src} {st} 층 {QUOTA[(src, st)]} 중 {got} — 모자란 {want - got} 을 보통 층에서 채움"
                    )
                    short += want - got
    return picked, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="PDF 변환 파일럿 선정 목록을 만듭니다(결정적 — 같은 입력이면 같은 바이트)."
    )
    ap.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parents[2]),
        help="저장소 뿌리(기본: 이 스크립트가 있는 저장소)",
    )
    ap.add_argument(
        "--corpus-dir",
        default=None,
        help="원천 파일 뿌리(기본: <저장소>/corpus) — 고른 파일의 sha256·크기를 다시 확인",
    )
    ap.add_argument(
        "--census",
        default="work/research/2026-10-23_pdf_census/census_files.jsonl",
        help="전수 조사 결과(층을 고르는 데만 씀, 저장소 뿌리 기준)",
    )
    ap.add_argument(
        "--probe",
        default="work/research/2026-10-23_v1_pdf_conversion/s07_kci_layout_probe.jsonl",
        help="KCI 쪽 구조 탐침(2단 층, 저장소 뿌리 기준)",
    )
    ap.add_argument(
        "--out",
        default="recipes/police/pilots/pdf2md_pilot_2026-10.tsv",
        help="쓸 목록 자리(저장소 뿌리 기준)",
    )
    ap.add_argument(
        "--no-verify", action="store_true", help="corpus 파일 다시 읽기를 건너뜀(시험용 합성 입력)"
    )
    ap.add_argument(
        "--legacy-aux",
        action="store_true",
        help="보조 목록 생성: 옛 OCR 표지에 걸린 KCI 논문 10편 → recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv",
    )
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    global SPACING_DETECT
    SPACING_DETECT = config_spacing_detect(repo)
    corpus = Path(a.corpus_dir).resolve() if a.corpus_dir else repo / "corpus"
    census, probe = repo / a.census, repo / a.probe
    rows = [json.loads(line) for line in census.open(encoding="utf-8")]
    two_col = two_column_paths(probe, str(corpus) + "/")
    want = config_counts(repo)
    have = {"kci": 0, "manual": 0, "textbook": 0}
    for (src, _), n in QUOTA.items():
        have[CONFIG_KEY[src][0]] += n
    if have != want:
        raise SystemExit(
            f"층 몫의 합 {have} ≠ config convert.pdf_pilot {want} — 계약 §5.4 표와 config 를 맞춘 뒤 다시"
        )
    picked, notes = select(rows, two_col)
    if not a.no_verify:
        for r in picked:
            p = corpus / r["path"]
            data = p.read_bytes()
            if hashlib.sha256(data).hexdigest() != r["sha256"] or len(data) != r["size"]:
                raise SystemExit(
                    f"census 값과 원천 파일이 다름: {r['path']} — 원천이 바뀌었으면 고치지 말고 관리자에게"
                )
    lines = [
        "# pdf2md 파일럿 선정 목록(docs/tools/pdf2md.md §5.4) — scripts/pilot/pdf2md_select.py 가 만듦(손으로 고치지 않음)",
        f"# 재료 sha256: census_files.jsonl {hashlib.sha256(census.read_bytes()).hexdigest()}",
        f"#             s07_kci_layout_probe.jsonl {hashlib.sha256(probe.read_bytes()).hexdigest()}",
        "# 고르기: 원천마다 층을 위에서부터 겹치지 않게, 층마다 NFC 경로 sha256 오름차순 앞에서 몫만큼, 같은 바이트는 첫 파일만",
    ]
    lines += [f"# 모자람: {n}" for n in notes] or ["# 모자람: 없음"]
    lines.append("source\tpath\tsha256\tsize\tstratum\tscript")
    for r in picked:
        lines.append(
            f"{r['source']}\t{unicodedata.normalize('NFC', r['path'])}\t{r['sha256']}\t{r['size']}\t{r['stratum']}\t{script_of(r)}"
        )
    data = ("\n".join(lines) + "\n").encode("utf-8")
    out = repo / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    counts: dict[str, int] = {}
    for r in picked:
        counts[f"{r['source']}/{r['stratum']}"] = counts.get(f"{r['source']}/{r['stratum']}", 0) + 1
    result: dict[str, Any] = {
        "out": a.out,
        "sha256": hashlib.sha256(data).hexdigest(),
        "rows": len(picked),
        "strata": counts,
        "notes": notes,
    }

    # ── --legacy-aux: 정답지(pilot_truth.jsonl)에서 KCI 논문 10편 보조 목록(§5.4.1 5b, 계약 판 2) ────────
    if getattr(a, "legacy_aux", False):
        legacy_count = 10
        legacy_out = "recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv"
        truth_rel = "work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl"
        truth_path = repo / truth_rel
        if not truth_path.exists():
            sys.stdout.write(
                f"주의: --legacy-aux 실행 결과, 정답지가 없어 보조 목록을 만들지 않음: {truth_rel}\n"
            )
        else:
            # 정답지 행 읽기 — 고르는 규칙은 계약 §5.4.1 그대로:
            #   source = kci ∧ legacy.expect_flag_pdf2md = true ∧ expect.file_class ∈ {text, mixed} ∧ 본 목록에 없는 경로
            #   → NFC 경로 sha256 오름차순 → 같은 바이트(파일 sha256) 중복은 첫 파일만 → 앞 10편
            truth_rows = [json.loads(ln) for ln in truth_path.open(encoding="utf-8")]
            # 본 목록에 있는 경로 집합
            main_paths: set[str] = {unicodedata.normalize("NFC", r["path"]) for r in picked}
            # census 경로→행 인덱스(sha256·size 조회용)
            census_by_path: dict[str, dict] = {
                unicodedata.normalize("NFC", r["path"]): r for r in rows
            }
            candidates = []
            for t in truth_rows:
                if t.get("source") != "kci":
                    continue
                if not (t.get("legacy") or {}).get("expect_flag_pdf2md"):
                    continue
                if (t.get("expect") or {}).get("file_class") not in LEGACY_AUX_FILE_CLASSES:
                    continue
                nfc_path = unicodedata.normalize("NFC", t["path"])
                if nfc_path in main_paths:
                    continue
                cr = census_by_path.get(nfc_path)
                candidates.append((nfc_path, t, cr))
            # NFC 경로 sha256 오름차순 정렬 → 같은 바이트 중복은 첫 파일만 → 앞 10개
            candidates.sort(key=lambda x: hashlib.sha256(x[0].encode("utf-8")).hexdigest())
            uniq = []
            seen_bytes: set[str] = set()
            for c in candidates:
                key = c[2]["sha256"] if c[2] else "path:" + c[0]
                if key in seen_bytes:
                    continue
                seen_bytes.add(key)
                uniq.append(c)
            top = uniq[:legacy_count]
            if not top:
                sys.stdout.write(
                    "주의: --legacy-aux 실행 결과, 조건에 드는 KCI 행이 없어 보조 목록을 만들지 않음.\n"
                )
            else:
                leg_lines = [
                    "# pdf2md 보조 파일럿 목록 — 옛 OCR 표지에 걸린 KCI 논문(docs/tools/pdf2md.md §5.4.1 5b)",
                    "# scripts/pilot/pdf2md_select.py --legacy-aux 가 만듦(손으로 고치지 않음)",
                    f"# 재료 sha256: {truth_rel} {hashlib.sha256(truth_path.read_bytes()).hexdigest()}",
                    "# 고르기: source=kci ∧ legacy.expect_flag_pdf2md=true ∧ expect.file_class∈{text,mixed} ∧ 본 목록에 없는 경로 → NFC 경로 sha256 오름차순 → 같은 바이트는 첫 파일만 → 앞 10편",
                    f"# 조건에 드는 파일(같은 바이트 묶기 전 {len(candidates)}·묶은 뒤 {len(uniq)}) / 모자람: "
                    + (f"{legacy_count - len(top)}편" if len(top) < legacy_count else "없음"),
                    "source\tpath\tsha256\tsize\tstratum\tscript",
                ]
                for nfc_path, t, cr in top:
                    sha = cr["sha256"] if cr else ""
                    size = cr["size"] if cr else ""
                    script = t.get("script", "ko")
                    leg_lines.append(
                        f"kci\t{nfc_path}\t{sha}\t{size}\tkci_prior_ocr_revivable\t{script}"
                    )
                leg_data = ("\n".join(leg_lines) + "\n").encode("utf-8")
                leg_out = repo / legacy_out
                leg_out.parent.mkdir(parents=True, exist_ok=True)
                leg_out.write_bytes(leg_data)
                result["legacy_aux"] = {
                    "out": legacy_out,
                    "sha256": hashlib.sha256(leg_data).hexdigest(),
                    "rows": len(top),
                }

    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
