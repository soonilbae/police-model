# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(CC·J)
"""차단 목록 「일반 낱말인 이름」 후보 뽑기 + 오탐 재기(casegen 계약 질문 P (b) — D2-0610, docs/tools/casegen.md §23).

판례 정제 산출(형사 판결의 범죄사실 절 — 이름이 가려진 글)에 실존 인물 차단 목록을 casegen 검사와 **같은 함수**
(`pmodel_casegen.casecheck.blocklist_names_in` — 어절 경계 + 조사 꼬리)로 대어, 걸리는 이름을 판결 수 순으로 적는다.
범죄사실 절에는 실명이 없으므로(가려짐) 여기서 걸리는 이름은 거의 모두 일반 낱말과 같은 이름이다 — 두 에이전트 판정 후보표.

오프라인 · 결정적(정렬 열쇠 = (판결 수 내림, 이름)). 네트워크 없음.

모집단(㉠ 이 스크립트가 셈):
  A = 형사 ∧ 범죄사실 절 있음 (data-engineer 독립 측정 31.7%·12.7% 와 같은 틀)
  B = 학습 몫 = A ∧ 보존 목록(id 등록부 units) 밖 ∧ 범죄사실 ≥ --min-facts 글자 ∧ 「별지 기재」 꼴 아님 (casegen 자리 고르기 §4.1 의 앞 조건)
후보 = B 의 범죄사실 절에서 걸린 이름 전부(판결 수 순 앞 --top) ∪ 법령 정제 본문(--law — 사람 이름이 거의 없는 글)에서 --law-min 문서 이상 걸린 이름.
  법령 본문 쪽은 기록 서류(진술·수사 보고)에 나올 일반 낱말을 범죄사실 절보다 넓게 잡으려고 더함(이름이 가려진 1,587 건만으로는 낱말 폭이 좁음).

쓰기(PYTHONPATH 에 tools/casegen/src 필요 — -I 를 쓰지 않음):
  python scripts/data/blocklist/common_word_candidates.py \
      --prec output/prep/precedent-clean/<id>/documents --registry output/pbench/id-registry-v01/<id>/units \
      --blocklist recipes/police/clean_tables/name_blocklist.txt --raw work/blocklist/raw \
      [--law output/prep/law-clean/<id>/documents --law-min 3] [--exclude recipes/police/clean_tables/name_blocklist_common_words.tsv] [--candidates 후보.tsv --top 200] [--json 수치.json]
"""

from __future__ import annotations

import argparse
import csv
import glob
import io
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import zstandard
from pmodel_casegen import casecheck as CC
from pmodel_casegen import judgment as J

TRAIL_PAREN = re.compile(r"\s*[(（]([^()（）]*)[)）]\s*$")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "").strip()


def iter_rows(d: Path):
    for p in sorted(glob.glob(str(d / "*.jsonl.zst"))):
        with open(p, "rb") as fh:
            r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")
            for ln in r:
                if ln.strip():
                    yield json.loads(ln)


def data_lines(path: Path) -> list[str]:
    return [
        ln.rstrip("\r")
        for ln in path.read_text(encoding="utf-8").split("\n")
        if ln.strip() and not ln.lstrip().startswith("#")
    ]


def read_exclude(path: Path | None) -> set[str]:
    if path is None:
        return set()
    rows = data_lines(path)
    return {nfc(r.split("\t")[0]) for r in rows[1:]}


def source_info(raw: Path | None) -> tuple[dict[str, int], dict[str, Counter[str]], set[str]]:
    """위키데이터 이름(괄호 뗀 3 글자)별 인물 수·풀이 괄호, 국회 이름 집합 — 판정자에게 보이는 참고(목록 짓기 규칙과 같음)."""
    wd_n: dict[str, set[str]] = defaultdict(set)
    wd_q: dict[str, Counter[str]] = defaultdict(Counter)
    asm: set[str] = set()
    if raw is None:
        return {}, {}, asm
    tsv = raw / "wikidata" / "wikidata_korean_people.tsv"
    rd = csv.reader(
        io.StringIO(tsv.read_text(encoding="utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE
    )
    next(rd)
    for r in rd:
        if len(r) < 2:
            continue
        m = re.fullmatch(r'"(.*)"@ko', r[1].strip())
        if m is None:
            continue
        lab = nfc(m.group(1).replace('\\"', '"'))
        q = TRAIL_PAREN.search(lab)
        n = TRAIL_PAREN.sub("", lab).strip()
        wd_n[n].add(r[0].strip())
        if q:
            wd_q[n][q.group(1).strip()] += 1
    # 국회 이름: 짓는 스크립트의 xlsx 읽기를 그대로 씀(경로로 불러옴 — 같은 폴더)
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location(
        "build_name_blocklist", Path(__file__).with_name("build_name_blocklist.py")
    )
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    asm = set(mod.assembly_names(raw / mod.SOURCES["assembly"]["file"]))
    return {k: len(v) for k, v in wd_n.items()}, dict(wd_q), asm


def contexts(text: str, name: str, k: int = 2, w: int = 14) -> list[str]:
    out = []
    for m in re.finditer(r"(?<![가-힣])" + re.escape(name), text):
        a, b = max(0, m.start() - w), min(len(text), m.end() + w)
        out.append(text[a:b].replace("\n", " ").replace("\t", " "))
        if len(out) >= k:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prec", type=Path, required=True)
    ap.add_argument("--registry", type=Path, required=True)
    ap.add_argument("--blocklist", type=Path, required=True)
    ap.add_argument("--raw", type=Path)
    ap.add_argument("--exclude", type=Path)
    ap.add_argument("--min-facts", type=int, default=250)
    ap.add_argument("--candidates", type=Path)
    ap.add_argument("--top", type=int, default=200)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--law", type=Path)
    ap.add_argument("--law-min", type=int, default=3)
    a = ap.parse_args()
    blk = frozenset(nfc(x) for x in data_lines(a.blocklist))
    excl = read_exclude(a.exclude)
    if excl - blk:
        print(f"빼기 표에 목록 밖 이름 {len(excl - blk)} — 목록이 이미 뺀 판이면 정상", flush=True)
    blk_after = blk - excl
    held = {str(u["doc_id"]) for u in iter_rows(a.registry)}
    pops = {"A": [], "B": []}
    for row in iter_rows(a.prec):
        if J.src_of(row).get("사건종류명") != "형사":
            continue
        v = J.JudgmentView.of(row)
        if v.facts is None:
            continue
        f = J.nfc(v.body(v.facts))
        item = (str(row["id"]), f)
        pops["A"].append(item)
        if item[0] not in held and len(f) >= a.min_facts and not J.by_reference(f):
            pops["B"].append(item)
    res: dict[str, dict] = {}
    names_b: Counter[str] = Counter()
    ctx: dict[str, list[str]] = {}
    for key, pop in pops.items():
        sub = bnd = aft = 0
        for _doc_id, f in sorted(pop):
            g = {f[i : i + 3] for i in range(len(f) - 2)}
            s_hit = bool(g & blk)
            hits = CC.blocklist_names_in(f, blk)
            sub += s_hit
            bnd += bool(hits)
            aft += bool(set(hits) - excl)
            if key == "B":
                for n in hits:
                    names_b[n] += 1
                    if n not in ctx:
                        ctx[n] = contexts(f, n)
        n = len(pop)
        res[key] = {
            "docs": n,
            "substring_hit_docs": sub,
            "substring_share": round(sub / n, 4) if n else None,
            "boundary_hit_docs": bnd,
            "boundary_share": round(bnd / n, 4) if n else None,
            "boundary_after_exclude_docs": aft if a.exclude else None,
            "boundary_after_exclude_share": round(aft / n, 4) if (n and a.exclude) else None,
        }
    names_law: Counter[str] = Counter()
    ctx_law: dict[str, list[str]] = {}
    if a.law:
        for row in iter_rows(a.law):
            t = J.nfc(str(row.get("text") or ""))
            for n in CC.blocklist_names_in(t, blk):
                names_law[n] += 1
                if n not in ctx_law:
                    ctx_law[n] = contexts(t, n)
    ranked = sorted(names_b.items(), key=lambda kv: (-kv[1], kv[0]))
    res["B_distinct_names"] = len(ranked)
    res["B_after_exclude_top"] = [[k, v] for k, v in ranked if k not in excl][:30]
    res["blocklist_names"] = len(blk)
    res["exclude_names"] = len(excl)
    res["blocklist_after_exclude"] = len(blk_after)
    res["note_substring"] = (
        "부분 문자열 = 목록 이름(3 글자)이 범죄사실 절의 어느 3-그램과 같음(빼기 표 적용 전 목록)"
    )
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if a.candidates:
        wd_n, wd_q, asm = source_info(a.raw)
        nb = len(pops["B"])
        cand = {n for n, _c in ranked[: a.top]} | {
            n for n, c in names_law.items() if c >= a.law_min
        }
        order = sorted(cand, key=lambda n: (-names_b.get(n, 0), -names_law.get(n, 0), n))
        lines = [
            "번호\t이름\t범죄사실_걸린_판결\t범죄사실_비율\t법령_걸린_문서\t국회의원_표\t위키데이터_인물수\t위키데이터_풀이괄호\t용례1\t용례2"
        ]
        for i, n in enumerate(order, 1):
            c = names_b.get(n, 0)
            q = "; ".join(
                f"{k}×{v}"
                for k, v in sorted(wd_q.get(n, Counter()).items(), key=lambda kv: (-kv[1], kv[0]))[
                    :4
                ]
            )
            ex = ((ctx.get(n) or []) + (ctx_law.get(n) or []) + ["", ""])[:2]
            lines.append(
                f"{i}\t{n}\t{c}\t{c / nb:.4f}\t{names_law.get(n, 0)}\t{'예' if n in asm else '아니오'}\t{wd_n.get(n, 0)}\t{q}\t{ex[0]}\t{ex[1]}"
            )
        res["candidates"] = {
            "total": len(order),
            "from_facts": sum(1 for n in order if names_b.get(n)),
            "from_law_only": sum(1 for n in order if not names_b.get(n)),
        }
        print(json.dumps(res["candidates"], ensure_ascii=False))
        a.candidates.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if a.json:
        a.json.write_text(
            json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
