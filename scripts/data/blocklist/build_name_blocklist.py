# SPDX-License-Identifier: Apache-2.0
"""실존 인물 차단 목록 짓기(casegen BL — 사람 결정 D2-0555 ①·D2-0572, 계약 docs/tools/casegen.md §4.2·§9).

오프라인 전용 — 한 번 받은 원천 두 파일(sha256 고정, 아래 SOURCES)과 저장소의 가상 지명 표만 읽는다. 네트워크 없음.
받기는 fetch_name_blocklist_sources.sh 가 한 번 했고(2026-11-21), 다시 받으면 바이트가 달라질 수 있어 sha 가 맞지 않으면 멈춘다.

규칙(계약 §4.2 「지명표와 맞대 지명 제외·3 글자 이름만」):
  ① 이름은 NFC 로 바꾸고 앞뒤 공백을 뺀다. 위키데이터 이름표 끝의 「 (…)」 풀이 괄호는 뗀다.
  ② 한글 완성형 정확히 3 글자(`^[가-힣]{3}$`)만 남긴다 — 2 글자·4 글자 이상·한자·로마자 이름은 뺀다(셈은 남김).
  ③ 가상 지명 표(surrogate_regions.tsv)의 시·도·시·군·구 이름과 같으면 뺀다(시범의 「이천시」 오염 사고).
  ④ 두 출처 합집합에서 「일반 낱말인 이름 빼기 표」(name_blocklist_common_words.tsv — 두 에이전트 판정, D2-0610 질문 P (b))의 이름을 뺀다.
     표의 이름이 합집합에 없으면 멈춘다(표가 다른 판 목록을 보고 지어졌다는 뜻).
  ⑤ 코드포인트 순 정렬, 한 줄에 하나. 맨 앞 `#` 줄은 출처·규칙·셈(casegen 은 `#` 줄을 읽지 않음).

쓰기: python3 -I scripts/data/blocklist/build_name_blocklist.py <원천 폴더> <저장소 뿌리> [--out 경로]
  원천 폴더 = work/blocklist/raw (assembly/·wikidata/ 하위). 산출 = recipes/police/clean_tables/name_blocklist.txt + 옆의 .provenance.json.
두 번 돌려 바이트가 같아야 한다(결정적 — 시각·임의 값 없음).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

SOURCES = {
    "assembly": {
        "file": "assembly/assembly_members_history_OBL7NF0011935G18076.zip",
        "sha256": "a87222d4af9f30667be890fb41e37377b74d11eb78b5b4670e8b76fc0689a0ca",
        "title": "열린국회정보 「역대 국회의원 인적사항」(국회사무처, 데이터셋 OBL7NF0011935G18076) 전체 내려받기",
        "url": "https://open.assembly.go.kr/portal/data/service/selectServicePage.do/OBL7NF0011935G18076",
        "fetched": "2026-11-21",
        "license": "공공누리 제1유형(출처표시) — 출처: 국회사무처, 열린국회정보",
    },
    "wikidata": {
        "file": "wikidata/wikidata_korean_people.tsv",
        "sha256": None,  # 아래 PIN_WIKIDATA 로 채움(질의 결과는 받을 때마다 바뀔 수 있음 — 받은 파일 고정)
        "title": "위키데이터 SPARQL — 사람 ∧ 국적 대한민국·조선민주주의인민공화국 ∧ 한국어 위키백과 문서 있음, 한국어 이름표",
        "url": "https://query.wikidata.org/sparql (질의 scripts/data/blocklist/wikidata_korean_people.rq)",
        "fetched": "2026-11-21",
        "license": "CC0 1.0(위키데이터 구조화 데이터)",
    },
}
PIN_WIKIDATA = "8293e265bcf90bcdde20b41416c519f323176b2ee82c7990598c8962842b3ad9"
SOURCES["wikidata"]["sha256"] = PIN_WIKIDATA

REGIONS = "recipes/police/clean_tables/surrogate_regions.tsv"
NAMES = "recipes/police/clean_tables/surrogate_names.tsv"
EXCLUDE = "recipes/police/clean_tables/name_blocklist_common_words.tsv"
OUT = "recipes/police/clean_tables/name_blocklist.txt"
RULE = "name-blocklist-2"  # 2 = 일반 낱말인 이름 빼기 표 적용(D2-0610 질문 P (b))
HANGUL3 = re.compile(r"^[가-힣]{3}$")
TRAIL_PAREN = re.compile(r"\s*[(（][^()（）]*[)）]\s*$")
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "").strip()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def data_lines(text: str) -> list[str]:
    return [
        ln.rstrip("\r") for ln in text.split("\n") if ln.strip() and not ln.lstrip().startswith("#")
    ]


def assembly_names(p: Path) -> list[str]:
    """zip 안 xlsx 한 장의 「이름」 열(표준 라이브러리 XML 파서 — 정규식으로 XML 을 읽지 않음)."""
    z = zipfile.ZipFile(p)
    members = z.namelist()
    if len(members) != 1 or not members[0].endswith(".xlsx"):
        raise SystemExit(f"국회 zip 안 파일이 xlsx 하나가 아님: {members}")
    x = zipfile.ZipFile(io.BytesIO(z.read(members[0])))
    shared = [
        "".join(t.text or "" for t in si.iter(M + "t"))
        for si in ET.fromstring(x.read("xl/sharedStrings.xml")).findall(M + "si")
    ]
    rows: list[dict[str, str]] = []
    for r in ET.fromstring(x.read("xl/worksheets/sheet1.xml")).iter(M + "row"):
        row: dict[str, str] = {}
        for c in r.findall(M + "c"):
            col = re.match(r"[A-Z]+", c.get("r", "")).group(0)  # type: ignore[union-attr]
            v = c.find(M + "v")
            inl = c.find(M + "is")
            if c.get("t") == "s" and v is not None:
                row[col] = shared[int(v.text or "0")]
            elif inl is not None:
                row[col] = "".join(t.text or "" for t in inl.iter(M + "t"))
            else:
                row[col] = v.text if v is not None and v.text else ""
        rows.append(row)
    head = rows[0]
    col = next((k for k, v in head.items() if nfc(v) == "이름"), None)
    if col is None:
        raise SystemExit(f"국회 표에 「이름」 열이 없음: {head}")
    return [nfc(r.get(col, "")) for r in rows[1:]]


def wikidata_names(p: Path) -> list[tuple[str, str]]:
    """(QID, 한국어 이름표) — SPARQL TSV(첫 줄 머리 ?item ?label ?country)."""
    text = p.read_text(encoding="utf-8")
    rd = csv.reader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE)
    head = next(rd)
    if [h.strip() for h in head[:3]] != ["?item", "?label", "?country"]:
        raise SystemExit(f"위키데이터 TSV 머리가 다름: {head}")
    out = []
    for r in rd:
        if len(r) < 2:
            continue
        qid = r[0].strip().rsplit("/", 1)[-1].rstrip(">")
        lab = r[1].strip()
        m = re.fullmatch(r'"(.*)"@ko', lab)
        if m is None:
            continue
        out.append((qid, nfc(m.group(1).replace('\\"', '"'))))
    return out


def region_names(text: str) -> set[str]:
    out: set[str] = set()
    for ln in data_lines(text)[1:]:
        c = ln.split("\t")
        for x in c[:2]:
            if nfc(x):
                out.add(nfc(x))
    return out


def exclusion_names(text: str) -> list[str]:
    """빼기 표(TSV — `#` 머리 줄 + 열 머리 `이름\t…` + 한 줄에 이름 하나)의 이름 열. 같은 이름 두 번·3 글자 한글 아님은 멈춤."""
    rows = data_lines(text)
    if not rows or rows[0].split("\t")[0] != "이름":
        raise SystemExit("빼기 표 첫 줄(열 머리)이 「이름」으로 시작하지 않음")
    names = [nfc(r.split("\t")[0]) for r in rows[1:]]
    bad = sorted(n for n in names if not HANGUL3.match(n))
    dup = sorted(n for n, c in Counter(names).items() if c > 1)
    if bad or dup:
        raise SystemExit(f"빼기 표 이름 결함 — 한글 3 글자 아님 {bad[:5]} · 겹침 {dup[:5]}")
    return names


def apply_exclusions(names: set[str], excl: list[str]) -> tuple[list[str], list[str]]:
    """(남은 이름 — 코드포인트 순, 뺀 이름 — 코드포인트 순). 표의 이름이 `names` 에 없으면 멈춤."""
    stale = sorted(set(excl) - names)
    if stale:
        raise SystemExit(
            f"빼기 표의 이름 {len(stale)} 이 목록 합집합에 없음(표가 다른 판을 보고 지어짐): {stale[:5]}"
        )
    return sorted(names - set(excl)), sorted(excl)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", type=Path)
    ap.add_argument("repo", type=Path)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    files: dict[str, dict] = {}
    for k, s in SOURCES.items():
        p = a.raw / s["file"]
        got = sha256_file(p)
        if got != s["sha256"]:
            print(
                f"{k}: sha256 이 고정값과 다름({got} ≠ {s['sha256']}) — 원천이 바뀜, 멈춤",
                file=sys.stderr,
            )
            return 2
        files[k] = {**s, "bytes": p.stat().st_size}
    reg_text = (a.repo / REGIONS).read_text(encoding="utf-8")
    regions = region_names(reg_text)
    drop: Counter[str] = Counter()
    per: dict[str, set[str]] = {}
    # ① 국회
    raw_a = assembly_names(a.raw / SOURCES["assembly"]["file"])
    keep_a: set[str] = set()
    for n in raw_a:
        if not HANGUL3.match(n):
            drop["assembly:not_hangul3"] += 1
        elif n in regions:
            drop["assembly:region_name"] += 1
        else:
            keep_a.add(n)
    per["assembly"] = keep_a
    # ② 위키데이터
    raw_w = wikidata_names(a.raw / SOURCES["wikidata"]["file"])
    keep_w: set[str] = set()
    for _qid, lab in raw_w:
        n = TRAIL_PAREN.sub("", lab).strip()
        if not HANGUL3.match(n):
            drop["wikidata:not_hangul3"] += 1
        elif n in regions:
            drop["wikidata:region_name"] += 1
        else:
            keep_w.add(n)
    per["wikidata"] = keep_w
    excl_text = (a.repo / EXCLUDE).read_text(encoding="utf-8")
    names, removed = apply_exclusions(keep_a | keep_w, exclusion_names(excl_text))
    drop["common_word_excluded"] = len(removed)
    # 가상 이름 표와 겹침(보고용 — 목록에서 빼지 않음: 가상 이름 고르기가 차단 목록을 건넘)
    nt = data_lines((a.repo / NAMES).read_text(encoding="utf-8"))[1:]
    sur = [nfc(ln.split("\t")[1]) for ln in nt if ln.split("\t")[0] == "surname"]
    giv = [nfc(ln.split("\t")[1]) for ln in nt if ln.split("\t")[0] == "given"]
    combos = {s + g for s in sur for g in giv}
    nset = set(names)
    stats = {
        "rule": RULE,
        "names": len(names),
        "by_source": {
            "assembly": {"rows": len(raw_a), "distinct_kept": len(keep_a)},
            "wikidata": {"rows": len(raw_w), "distinct_kept": len(keep_w)},
            "both": len(keep_a & keep_w),
            "assembly_only": len(keep_a - keep_w),
            "wikidata_only": len(keep_w - keep_a),
        },
        "dropped": dict(sorted(drop.items())),
        "surrogate_overlap": {
            "surrogate_combos": len(combos),
            "combos_in_blocklist": len(combos & nset),
            "share": round(len(combos & nset) / len(combos), 4) if combos else None,
            "surnames": len(sur),
            "givens": len(giv),
        },
        "region_names_compared": len(regions),
        "union_before_exclusion": len(keep_a | keep_w),
        "common_word_excluded": {
            "names": len(removed),
            "assembly": len(set(removed) & keep_a),
            "wikidata": len(set(removed) & keep_w),
        },
    }
    head = [
        f"# 실존 인물 차단 목록 {RULE} — casegen·eval gensheet ④ 가 읽음(설정 synth.case_application.name_blocklist = {{path, sha256}}). 사람 결정 D2-0555 ①·D2-0572.",
        "# 이 파일은 scripts/data/blocklist/build_name_blocklist.py 가 지음 — 손으로 고치지 않음. 규칙: NFC · 한글 3 글자만 · 가상 지명 표(surrogate_regions.tsv) 이름 제외 · 두 출처 합집합 − 일반 낱말 빼기 표 · 코드포인트 순.",
        f"# 출처 1: {SOURCES['assembly']['title']} — {SOURCES['assembly']['license']} · 받은 날 {SOURCES['assembly']['fetched']} · sha256 {SOURCES['assembly']['sha256']}",
        f"# 출처 2: {SOURCES['wikidata']['title']} — {SOURCES['wikidata']['license']} · 받은 날 {SOURCES['wikidata']['fetched']} · sha256 {SOURCES['wikidata']['sha256']}",
        f"# 빼기 표: {EXCLUDE}(일반 낱말인 이름 — 두 에이전트 판정, D2-0610 질문 P (b)) {len(removed)} 이름 · sha256 {sha256_file(a.repo / EXCLUDE)}",
        f"# 이름 {len(names)} (국회 {len(keep_a)} · 위키데이터 {len(keep_w)} · 겹침 {len(keep_a & keep_w)} · 합집합 {len(keep_a | keep_w)} − 빼기 표 {len(removed)}) · 가상 지명 표 sha256 {sha256_file(a.repo / REGIONS)}",
    ]
    body = "\n".join(head + names) + "\n"
    out = a.repo / a.out
    out.write_text(body, encoding="utf-8")
    prov = {
        "rule": RULE,
        "output": a.out,
        "output_sha256": "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "sources": files,
        "regions_table": {"path": REGIONS, "sha256": sha256_file(a.repo / REGIONS)},
        "names_table": {"path": NAMES, "sha256": sha256_file(a.repo / NAMES)},
        "exclusion_table": {
            "path": EXCLUDE,
            "sha256": sha256_file(a.repo / EXCLUDE),
            "names": len(removed),
            "decision": "D2-0610 질문 P (b) — 두 에이전트 독립 판정, 둘 다 「일반 낱말」일 때만 뺌",
        },
        "stats": stats,
        "decisions": ["D2-0555 ①", "D2-0572", "D2-0610"],
    }
    Path(str(out) + ".provenance.json").write_text(
        json.dumps(prov, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps({"output_sha256": prov["output_sha256"], **stats}, ensure_ascii=False, indent=1)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
