# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812, PLC0415 — 사람이 화면에서 보는 개발 명령(파일로 쓰지 않음)
"""개발 명령 `pairs`·`adsample`·`removed`(docs/tools/prep.md §17.2·§17.15.1) — 사람이 정제 산출의 본문을 화면에서 보는 통로.

본문은 화면에만 낸다(파일로 쓰지 않음). 평가 쪽 글(기출)은 어느 명령도 보여 주지 않는다 — `pairs` 는 학습 쪽 문서 둘만, `adsample`·`removed` 는 정제 산출(학습 쪽 글)만.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import textwrap
from collections import Counter
from pathlib import Path
from typing import Any

from . import artifacts as A
from . import srules as SR
from ._vendor import manifest as M
from .outread import iter_out
from .shards import read_jsonl_zst
from .tables import TableError, TableSet, check_one, read_list


def main(a: argparse.Namespace) -> int:
    d = Path(a.path).resolve()
    if a.command == "pairs":
        return pairs(d, a.n)
    if a.command == "adsample":
        return adsample(d, a.n)
    return removed(d, a.cls, a.top)


def _out_root(d: Path) -> Path:
    return d.parents[2]


def _find_doc_text(out: Path, cids: list[str], doc_id: str) -> str | None:
    for cid in cids:
        dd = A.find_dir(out, cid)
        if dd is None:
            continue
        for rec, _attrs in iter_out(dd):
            if rec["id"] == doc_id:
                return str(rec["text"])
    return None


def pairs(d: Path, n: int) -> int:
    """근접 중복으로 묶인 두 문서를 나란히(표본 쌍 로그 앞에서 n 쌍)."""
    log = d / M.LOGS_DIR / "near_dup_sample_pairs.jsonl"
    if not log.is_file():
        print(
            "표본 쌍 로그가 없습니다 — `pmodel run clean_cross --run all --limit <N>` 표본 실행 산출 경로를 줍니다"
        )
        return 2
    head = json.loads((d / "marks.json").read_text(encoding="utf-8"))
    cids = [x["content_id"] for x in head["inputs"] if x["role"] == "clean"]
    out = _out_root(d)
    for i, line in enumerate(log.read_text(encoding="utf-8").splitlines()[:n], 1):
        pr = json.loads(line)
        ta = _find_doc_text(out, cids, pr["a"]) or "(입력 산출을 찾지 못함)"
        tb = _find_doc_text(out, cids, pr["b"]) or "(입력 산출을 찾지 못함)"
        print(
            f"── 쌍 {i}  Jaccard {pr['jaccard']}  {pr['a_source']}:{pr['a']}  ↔  {pr['b_source']}:{pr['b']}"
        )
        la = textwrap.wrap(ta[:700].replace("\n", " "), 44) or [""]
        lb = textwrap.wrap(tb[:700].replace("\n", " "), 44) or [""]
        for k in range(max(len(la), len(lb))):
            print(f"  {la[k] if k < len(la) else '':<46}|  {lb[k] if k < len(lb) else ''}")
    return 0


def _ad_tables(d: Path) -> tuple[tuple[str, ...], dict[str, Any]]:
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    prm = body["params"]
    ref = (prm.get("tables") or {}).get("ad_keywords") or {}
    root = Path(__file__).resolve().parents[4]

    class _R:
        path, sha256 = ref.get("path"), ref.get("sha256")

    try:
        pth = check_one("ad_keywords", _R, root)
        kws = tuple(x for _n, x in read_list(pth))
    except TableError:
        kws = ()
    return kws, prm


def adsample(d: Path, n: int) -> int:
    """광고성 적중 구간(0·1~4·5~9·10+)별 표본 문서 — 결정적으로 고름."""
    kws, prm = _ad_tables(d)
    if not kws:
        print("광고 키워드 표를 읽지 못했습니다(대응표 해시 확인)")
        return 2
    strata: dict[str, list[tuple[str, int, str]]] = {"0": [], "1-4": [], "5-9": [], "10+": []}
    for rec, _attrs in iter_out(d):
        hits, _c = SR.ad_counts(rec["text"], kws)
        k = "0" if hits == 0 else "1-4" if hits < 5 else "5-9" if hits < 10 else "10+"
        strata[k].append(
            (
                hashlib.sha256(rec["id"].encode()).hexdigest(),
                hits,
                rec["id"] + "\t" + rec["text"][:300].replace("\n", " "),
            )
        )
    per = max(1, n // 4)
    print(f"광고성 표본(문턱 {prm.get('ad_marking', {}).get('status')}) — 구간별 {per} 건")
    for k, rows in strata.items():
        print(f"== 적중 {k}: 문서 {len(rows)} 개 중 {min(per, len(rows))} 건")
        for _h, hits, txt in sorted(rows)[:per]:
            did, _t, body = txt.partition("\t")
            print(f"  [{hits}] {did}\n      {body}")
    return 0


def removed(d: Path, cls: str | None, top: int) -> int:
    """지운 양을 문서·칸별로 모아 보기 — 칸별 합계와 가장 많이 지운 문서, 지운 글자 코드와 자리 앞뒤 20자."""
    f = d / M.LOGS_DIR / "removed_by_doc.jsonl.zst"
    if not f.is_file():
        print("logs/removed_by_doc.jsonl.zst 가 없습니다 — 정제 산출 경로를 줍니다")
        return 2
    totals: Counter[str] = Counter()
    per: dict[str, list[tuple[int, str, dict[str, Any]]]] = {}
    for r in read_jsonl_zst(f):
        for k, v in r["removed"].items():
            totals[k] += v
            per.setdefault(k, []).append((v, r["id"], r.get("codes", {}).get(k, {})))
    print("지운 양(칸별 합계)")
    for k, v in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0])):
        if cls is None or k == cls:
            print(f"  {k}: {v}")
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    out = _out_root(d)
    prm = body["params"]
    ref = prm.get("text") or prm.get("md")
    for k in sorted(per, key=lambda x: -totals[x]):
        if cls is not None and k != cls:
            continue
        print(f"== {k} — 가장 많이 지운 문서 {top} 개")
        for v, did, codes in sorted(per[k], key=lambda t: (-t[0], t[1]))[:top]:
            print(f"  {did}  {v}")
            for code, c in sorted(codes.items(), key=lambda kv: (-kv[1], kv[0]))[:3]:
                ctx = _context(out, ref, did, code)
                print(f"      {code} × {c}   {ctx}")
    return 0


def _context(out: Path, ref: dict[str, Any] | None, doc_id: str, code: str) -> str:
    """입력 문서에서 그 코드의 첫 자리 앞뒤 20자(정제 산출은 학습 쪽 글이라 화면에 내도 됨)."""
    if not ref or not code.startswith("U+"):
        return ""
    dd = A.find_dir(out, ref["content_id"])
    if dd is None:
        return ""
    ch = chr(int(code[2:], 16))
    for rec in read_jsonl_dir(dd / "documents"):
        if rec["id"] == doc_id:
            t = rec.get("text") or rec.get("md") or ""
            i = t.find(ch)
            return repr(t[max(0, i - 20) : i + 21]) if i >= 0 else ""
    return ""


def read_jsonl_dir(d: Path) -> Any:
    from .shards import iter_shards

    yield from iter_shards(d)


def unused(*_a: Any) -> None:  # pragma: no cover
    _ = TableSet
