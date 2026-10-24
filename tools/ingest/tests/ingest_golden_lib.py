# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""ingest 시험 공용 함수 — 골든 기대값 대조·CLI 실행·산출물 찾기.

제품 코드를 import 하지 않는다(CLI 는 subprocess 로, 산출물은 파일로 읽는다). 어댑터 층 시험만 제품 함수를 부른다.
"""

from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

from pmodel_testing import dialect

TESTS = Path(__file__).resolve().parent
FIXTURES = TESTS / "fixtures"
TOOL = TESTS.parent
ROOT = TOOL.parent.parent
BOX_CHARS = set("┏┓┗┛┣┫┳┻╋━┃┠┨┯┷┼─│┌┐└┘├┤┬┴═║╔╗╚╝╠╣╦╩╬")
SOURCES = ("law", "precedent", "admrul")
# 원천별 식별 필드(문서 ↔ 원천 레코드 대응) — types.toml metadata.source_identity
KEY_FIELDS = {
    "law": ("법령ID", "법령키"),
    "precedent": ("판례정보일련번호",),
    "admrul": ("행정규칙일련번호",),
}


def load_expected(name: str) -> list[dict]:
    """실제 원천 발췌의 기대값(git 제외, D2-0059 ③). 없는 기계에서는 빈 목록 → 그 매개변수 시험은 생기지 않음."""
    if not (FIXTURES / "expected" / f"{name}.jsonl.gz").is_file():
        return []
    with gzip.open(FIXTURES / "expected" / f"{name}.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def is_history(exp: dict) -> bool:
    """행정규칙 연혁 판(원천 필드 현행여부 = N) 레코드의 기대값인가 — 계약 판 3 에서 register_only 면 문서가 없다."""
    return exp.get("source") == "admrul" and (exp.get("src_equals") or {}).get("현행여부") == "N"


def norm_heading(h: str) -> str:
    return re.sub(r"\s+", "", h)


# ── 문서 모양(모든 문서 공통) ────────────────────────────────────────────────────────


def generic_problems(doc: dict, *, source: str) -> list[str]:
    """설계·types.toml 에서 바로 나오는 규칙. 문서 하나에 대해 문제 문자열 목록."""
    p: list[str] = []
    did, text, meta = doc.get("id"), doc.get("text"), doc.get("metadata") or {}
    if not (isinstance(did, str) and did):
        p.append("id 가 비지 않은 문자열이 아님")
    if not (isinstance(text, str) and text):
        return [*p, "text 가 비었거나 문자열이 아님(text.nonempty: 최소한 제목 헤딩)"]
    if unicodedata.normalize("NFC", text) != text:
        p.append("text 가 NFC 가 아님")
    if json.dumps(meta, ensure_ascii=False) != unicodedata.normalize(
        "NFC", json.dumps(meta, ensure_ascii=False)
    ):
        p.append("metadata 문자열이 NFC 가 아님")
    if text != text.strip():
        p.append(
            f"앞뒤 공백·빈 줄(끝 {text[-6:]!r} / 앞 {text[:6]!r}) — EOS 앞에 공백을 남기지 않음"
        )
    if not text.startswith("# "):
        p.append(f"첫 줄이 `# ` 헤딩이 아님: {text.split(chr(10), 1)[0][:60]!r}")
    vs = dialect.check_md_v1(text)
    for v in vs:
        cat = (
            "방언 v1 위반(types (a)~(d))"
            if v.kind in dialect.STRICT_KINDS
            else "허용 외 표기(fixture 원천에는 없음 → 렌더러가 만든 것)"
            if v.kind in dialect.MEASURED_KINDS
            else "공백 규칙"
            if v.kind in dialect.WHITESPACE_KINDS
            else "무력화 누락(setext·수평선)"
            if v.kind in dialect.ESCAPE_KINDS
            else "기타"
        )
        p.append(f"{cat}: {v}")
    p += whitespace_problems(text)
    for cb in dialect.code_blocks(text):
        if any(not ln.strip() for ln in cb.split("\n")):
            p.append(f"코드 블록 안 빈 줄(계약 v2 §4.1 fallback 은 빈 줄만 지움): {cb[:60]!r}")
    if "\u00a0" in text or "\u00a0" in json.dumps(meta, ensure_ascii=False):
        p.append("U+00A0 이 남음(계약 v2 §4.1 정규화 4: 줄 바꿈 없는 공백 → 공백)")
    rend = meta.get("render")
    if (rend is not None or "metadata" in doc) and not (
        isinstance(rend, dict)
        and rend.get("dialect") == "md-v1"
        and rend.get("renderer") == f"ingest.{source}"
        and isinstance(rend.get("version"), str)
    ):
        p.append(f"metadata.render ≠ {{md-v1, ingest.{source}, 판}}: {rend!r}")
    blocks = meta.get("blocks")
    if isinstance(blocks, list):
        for b in blocks:
            s, e = b.get("start"), b.get("end")
            if not (isinstance(s, int) and isinstance(e, int) and 0 <= s <= e <= len(text)):
                p.append(f"blocks span 범위 밖(코드포인트): {b}")
            elif s > 0 and text[s - 1] != "\n":
                p.append(
                    f"blocks start={s} 가 줄 머리가 아님 — offset 단위가 코드포인트가 아닐 수 있음: {text[max(0, s - 10) : s + 10]!r}"
                )
    return p


def whitespace_problems(text: str) -> list[str]:
    """ingest.md §4.1 공백 규칙(ingest.whitespace_rule)을 계약 문장에서 그대로 옮긴 독립 판정(계약 판 4):
    「코드 울타리」 = 줄머리 공백 0~3 칸, 또는 목록 항목 안의 블록이면 **그 항목**(바로 앞 목록 항목)의 이어 쓰기 들여쓰기(2d+2)
    + 0~3 칸 뒤의 ```·~~~ 줄. ② 울타리 밖 끝 공백 줄 없음 ③ 울타리 밖 줄머리 공백은 목록 들여쓰기(두 칸 배수 + `- `)나
    그 항목의 이어 쓰기 줄(항목 깊이 + 두 칸 — 항목 안 블록 뒤의 빈 줄 다음 이어 쓰기·GFM 표 줄 포함)뿐. ①(strip)은 generic_problems."""
    p: list[str] = []
    fence = None
    fence_pre = 0
    item_indent: int | None = None  # 바로 앞 목록 항목의 들여쓰기(이어 쓰기 줄 판정)
    for n, ln in enumerate(text.split("\n"), 1):
        m = re.match(r"^( *)(`{3,}|~{3,})(.*)$", ln)
        if fence is not None:
            if (
                m
                and len(m.group(1)) - fence_pre in range(4)
                and m.group(2)[0] == fence[0]
                and len(m.group(2)) >= len(fence)
                and not m.group(3).strip()
            ):
                fence = None
            continue
        if m:
            lead = len(m.group(1))
            if lead <= 3:
                fence, fence_pre, item_indent = m.group(2), 0, None
                continue
            if item_indent is not None and lead - (item_indent + 2) in range(4):
                fence, fence_pre = m.group(2), item_indent + 2
                continue
        if not ln.strip():
            continue
        if ln != ln.rstrip(" \t"):
            p.append(f"공백 규칙 ②: L{n} 끝 공백 {ln[-8:]!r}")
        lead = len(ln) - len(ln.lstrip(" \t"))
        li = re.match(r"^((?:  )*)- ", ln)
        if li:
            item_indent = len(li.group(1))
            continue
        if lead and not (
            item_indent is not None and lead == item_indent + 2 and "\t" not in ln[:lead]
        ):
            p.append(f"공백 규칙 ③: L{n} 목록 밖 줄머리 공백 {lead}칸 {ln[:30]!r}")
        if not lead:
            item_indent = None
    return p


# ── 골든 기대값 대조 ─────────────────────────────────────────────────────────────


def _excluded(doc: dict) -> str | None:
    if "exclude_reason" in doc:
        return doc["exclude_reason"]
    tri = (doc.get("metadata") or {}).get("triage") or {}
    return tri.get("exclude_reason")


def _in_order(text: str, frags: list[str]) -> list[str]:
    p, pos = [], 0
    for f in frags:
        i = text.find(f, pos)
        if i < 0:
            p.append(
                f"순서상 {f[:50]!r} 가 앞 조각 뒤에 없음" if f in text else f"조각 없음 {f[:60]!r}"
            )
        else:
            pos = i + len(f)
    return p


def _section_of(text: str, frag: str) -> str | None:
    i = text.find(frag)
    if i < 0:
        return None
    body = dialect.outside_code(text[:i])
    hs = [ln for ln in body.split("\n") if re.match(r"^ {0,3}#{1,6}(\s|$)", ln)]
    return norm_heading(hs[-1]) if hs else ""


def _rows_norm(t: list[list[str]]) -> list[list[str]]:
    """GFM 표 행 정규형: 칸 앞뒤 공백만 지우고 칸 안 연속 공백은 하나로 — 칸 안에 끼어든 공백(셀 안 줄 잇기 사고)은 잡힌다."""
    return [[re.sub(r"\s+", " ", c).strip() for c in r] for r in t if any(c.strip() for c in r)]


def _rows_nospace(t: list[list[str]]) -> list[list[str]]:
    """괘선 코드 블록 대조용 — 열 맞춤 공백이 섞여 있어 공백을 모두 뺀다."""
    return [[re.sub(r"\s+", "", c) for c in r] for r in t if any(c.strip() for c in r)]


def expectation_problems(docs: list[dict], exp: dict, *, with_metadata: bool = True) -> list[str]:
    """한 원천 레코드에서 나온 문서들(main + 부속) 과 기대값 하나를 대조한다."""
    if not docs:
        return [f"기대 레코드 {exp['key']} 의 문서가 없다"]
    p: list[str] = []
    live = [d for d in docs if not _excluded(d)]
    want_ex = exp.get("exclude_reason")
    if want_ex is None:
        if not live:
            p.append(f"제외되면 안 되는 레코드가 모두 제외됨: {[_excluded(d) for d in docs]}")
    else:
        bad = [(d.get("id"), _excluded(d)) for d in docs if _excluded(d) != want_ex]
        if bad:
            p.append(f"exclude_reason 기대 {want_ex!r}, 실제 {bad}")
    for did, reason in exp.get("exclude_by_id", {}).items():
        d = next((x for x in docs if x.get("id") == did), None)
        if d is None:
            p.append(f"{did}: 문서 없음")
        elif _excluded(d) != reason:
            p.append(f"{did}: exclude_reason 기대 {reason!r}, 실제 {_excluded(d)!r}")
    for did, chk in exp.get("annex_checks", {}).items():
        d = next((x for x in docs if x.get("id") == did), None)
        t = "" if d is None else (d.get("text") or "")
        for f in chk.get("contains", []):
            if f not in t:
                p.append(f"{did}: 조각 없음 {f!r}")
        for f in chk.get("not_contains", []):
            if f in t:
                p.append(f"{did}: 없어야 할 {f!r} 가 있음")
        hs = [norm_heading(h) for h in dialect.headings(t)]
        for h in chk.get("headings_norm", []):
            if h not in hs:
                p.append(f"{did}: 헤딩 {h!r} 없음(실제 {hs})")
    pool = (
        live if want_ex is None else docs
    )  # 본문 조각은 제외되지 않은 문서에 있어야 함(제외 문서의 글자는 하류에서 사라짐)
    texts = [d.get("text") or "" for d in pool]
    all_texts = [d.get("text") or "" for d in docs]
    metas = [json.dumps(d.get("metadata") or {}, ensure_ascii=False) for d in docs]
    firsts = [t.split("\n", 1)[0] for t in all_texts]

    if "h1" in exp and exp["h1"] not in firsts:
        p.append(f"제목 줄 기대 {exp['h1']!r}, 실제 {firsts}")
    for frag in exp.get("h1_contains", []):
        if not any(frag in f for f in firsts):
            p.append(f"제목 줄에 {frag!r} 없음: {firsts}")
    for frag in exp.get("h1_not_contains", []):
        if any(frag in f for f in firsts):
            p.append(f"제목 줄에 {frag!r} 가 있음: {firsts}")

    hn = exp.get("headings_norm")
    if hn:
        ok = False
        for t in texts:
            hs = [norm_heading(h) for h in dialect.headings(t)]
            it = iter(hs)
            if all(any(x == h for x in it) for h in hn):
                ok = True
                break
        if not ok:
            got = [[norm_heading(h) for h in dialect.headings(t)][:20] for t in texts]
            p.append(f"헤딩 부분열 {hn} 이 한 문서 안에 순서대로 없음. 실제: {got}")

    # 조각: 각 조각은 어느 (살아 있는) 문서에 있어야 하고, 같은 문서 안에서는 기대 순서를 지킴
    frags = exp.get("contains", [])
    for f in frags:
        if not any(f in t for t in texts):
            where = "제외된 문서에만 있음" if any(f in t for t in all_texts) else "없음"
            p.append(f"본문 조각 {where}: {f[:70]!r}")
    for t in texts:
        mine = [f for f in frags if f in t]
        p += _in_order(t, mine)
    for f in exp.get("not_contains", []):
        hit = [d.get("id") for d in docs if f in (d.get("text") or "")]
        if hit:
            p.append(f"본문에 없어야 할 {f!r} 가 있음: {hit}")
    for f in exp.get("no_leading_ws", []):
        for t in all_texts:
            for ln in t.split("\n"):
                if f in ln and ln[:1] in (" ", "\t"):
                    p.append(f"줄 앞 공백이 남음(들여쓰기 코드 위험): {ln[:50]!r}")
    if with_metadata:
        for f in exp.get("metadata_contains", []):
            if not any(f in m for m in metas):
                p.append(f"metadata 에 {f!r} 없음")
        for f in exp.get("contains_anywhere", []):
            if not any(f in t for t in all_texts) and not any(f in m for m in metas):
                p.append(f"본문·metadata 어디에도 {f!r} 없음(조용한 유실)")
        for f in exp.get("not_contains_anywhere", []):
            if any(f in t for t in all_texts) or any(f in m for m in metas):
                p.append(f"본문·metadata 에 {f!r} 가 남음")
    else:
        for f in exp.get("not_contains_anywhere", []):
            if any(f in t for t in all_texts):
                p.append(f"본문에 {f!r} 가 남음")

    for parent, child in exp.get("list_deeper", []):
        ok = False
        for t in texts:
            a, b = dialect.list_indent(t, parent), dialect.list_indent(t, child)
            if a is not None and b is not None and b > a:
                ok = True
        if not ok:
            got = [
                (dialect.list_indent(t, parent), dialect.list_indent(t, child))
                for t in texts
                if parent in t or child in t
            ]
            p.append(
                f"목록 깊이: {child[:25]!r} 가 {parent[:25]!r} 보다 깊은 목록 항목이 아님(들여쓰기 {got})"
            )
    for f in exp.get("list_item", []):
        if not any(dialect.list_indent(t, f) is not None for t in texts if f in t):
            p.append(f"목록 항목이 아님: {f[:40]!r}")
    for f in exp.get("not_list_item", []):
        if any(dialect.list_indent(t, f) is not None for t in texts if f in t):
            p.append(f"목록 항목이면 안 됨: {f[:40]!r}")
    for f, h in exp.get("section_of", {}).items():
        got = [_section_of(t, f) for t in texts if f in t]
        if h not in got:
            p.append(f"{f[:30]!r} 의 바로 앞 헤딩 기대 {h!r}, 실제 {got}")
    for want in exp.get("tables", []):
        wn = _rows_norm(want)
        found = [_rows_norm(tb) for t in texts for tb in dialect.gfm_tables(t)]
        if wn not in found:
            p.append(f"GFM 표 {wn[:3]}… 가 없음. 실제 표: {[f[:3] for f in found]}")
    for want in exp.get("table_or_code", []):
        wn = _rows_nospace(want)
        found = [_rows_nospace(tb) for t in texts for tb in dialect.gfm_tables(t)]
        for t in texts:
            for cb in dialect.code_blocks(t):
                rows = [
                    re.split(r"[│┃|]", ln.strip().strip("│┃|"))
                    for ln in cb.split("\n")
                    if ln.count("│") + ln.count("┃") >= 2
                ]
                found.append(_rows_nospace(rows))
        if wn not in found:
            p.append(
                f"표 {wn[:3]}… 가 GFM 표로도 괘선 코드 블록으로도 행 순서대로 없음. 실제: {[f[:3] for f in found]}"
            )
    # id 규칙(ingest.md §3) — 그 레코드에서 나와야 할 문서 id 전부
    if "ids" in exp:
        got = sorted(str(d.get("id")) for d in docs)
        if got != sorted(exp["ids"]):
            p.append(f"문서 id 기대 {sorted(exp['ids'])}, 실제 {got}")
    for did, kind in exp.get("doc_kinds", {}).items():
        d = next((x for x in docs if x.get("id") == did), None)
        k = None if d is None else (d.get("doc_kind") or (d.get("metadata") or {}).get("doc_kind"))
        if d is not None and k != kind:
            p.append(f"{did}: doc_kind 기대 {kind!r}, 실제 {k!r}")
    for f in exp.get("not_heading_contains", []):
        hit = [x for t in all_texts for x in dialect.headings(t) if f in x]
        if hit:
            p.append(f"헤딩에 {f!r} 가 있음(장·절 머리는 문단): {hit[:3]}")
    if with_metadata:
        pairs = {
            (a.get("anchor"), a.get("tag"))
            for d in docs
            for a in ((d.get("metadata") or {}).get("amend_tags") or [])
            if isinstance(a, dict)
        }
        for anchor, tag in exp.get("amend_tag_pairs", []):
            if (anchor, tag) not in pairs:
                near = sorted(x for x in pairs if x[1] == tag)[:4]
                p.append(
                    f"metadata.amend_tags 에 {{anchor: {anchor!r}, tag: {tag!r}}} 없음(같은 tag 의 짝: {near})"
                )
    for h in exp.get("no_heading_norm", []):
        if any(h == norm_heading(x) for t in all_texts for x in dialect.headings(t)):
            p.append(f"있으면 안 되는 헤딩 {h!r}")
    if exp.get("src_equals"):
        main_id = exp["ids"][0] if exp.get("ids") else None
        main = next((x for x in docs if x.get("id") == main_id), docs[0])
        src = (main.get("metadata") or {}).get("src") or main.get("src") or {}
        for k, v in exp["src_equals"].items():
            if k not in src:
                p.append(f"metadata.src.{k} 없음({main.get('id')})")
            elif (v is None) != (src[k] is None) or (v is not None and str(src[k]) != str(v)):
                p.append(f"metadata.src.{k} 기대 {v!r}, 실제 {src[k]!r}")
    if with_metadata:

        def _kind(d):
            return (d.get("metadata") or {}).get("doc_kind") or d.get("doc_kind")

        # metadata.nfc = {changed: bool, class: cjk_compat_ideograph | other | null}(ingest.md §2.2, 배타 분류)
        for kind, changed in exp.get("nfc_by_kind", {}).items():
            for d in docs:
                if _kind(d) == kind:
                    nfc = (d.get("metadata") or {}).get("nfc")
                    if not isinstance(nfc, dict) or nfc.get("changed") is not changed:
                        p.append(
                            f"{d.get('id')}: metadata.nfc.changed 기대 {changed}, 실제 {nfc!r}"
                        )
                    elif not changed and nfc.get("class") is not None:
                        p.append(
                            f"{d.get('id')}: 바뀌지 않았는데 metadata.nfc.class = {nfc.get('class')!r}"
                        )
        for kind, cls in exp.get("nfc_class", {}).items():
            for d in docs:
                if _kind(d) == kind:
                    nfc = (d.get("metadata") or {}).get("nfc") or {}
                    if nfc.get("class") != cls:
                        p.append(
                            f"{d.get('id')}: metadata.nfc.class 기대 {cls!r}, 실제 {nfc.get('class')!r}"
                        )
        for kind, flags in exp.get("triage_flags_include", {}).items():
            for d in docs:
                if _kind(d) == kind:
                    fl = ((d.get("metadata") or {}).get("triage") or {}).get("flags") or []
                    miss = [f for f in flags if f not in fl]
                    if miss:
                        p.append(f"{d.get('id')}: triage.flags 에 {miss} 없음(실제 {fl})")
    if exp.get("no_box_outside_code"):
        for d in pool:
            out = dialect.outside_code(d.get("text") or "")
            hit = sorted({c for c in out if c in BOX_CHARS})
            if hit:
                p.append(f"코드 블록 밖에 괘선 문자 {hit} ({d.get('id')})")
    return p


def doc_key(doc: dict, source: str) -> tuple | None:
    src = (doc.get("metadata") or {}).get("src") or doc.get("src") or {}
    vals = tuple(src.get(k) for k in KEY_FIELDS[source])
    return None if any(v is None for v in vals) else tuple(str(v) for v in vals)


def exp_key(exp: dict) -> tuple:
    return tuple(str(exp["key"][k]) for k in KEY_FIELDS[exp["source"]])


def group_docs(docs: list[dict], source: str) -> dict[tuple, list[dict]]:
    g: dict[tuple, list[dict]] = {}
    for d in docs:
        k = doc_key(d, source)
        g.setdefault(k, []).append(d)
    return g


# ── CLI 실행 ────────────────────────────────────────────────────────────────────

_OFFLINE_SITE = """
import socket as _s
_Real = _s.socket
class _Blocked(_Real):
    def __init__(self, family=-1, type=-1, proto=-1, fileno=None):
        fam = family if family != -1 else _s.AF_INET
        if fileno is None and fam != getattr(_s, "AF_UNIX", object()):
            raise OSError("네트워크 차단(시험 T-24): ingest 는 network = false")
        super().__init__(family, type, proto, fileno)
def _no_conn(*a, **k):
    raise OSError("네트워크 차단(시험 T-24): create_connection")
_s.socket = _Blocked
_s.create_connection = _no_conn
"""


def _stamp_ok() -> tuple[bool, str]:
    import importlib.util

    if not (FIXTURES / "make_fixtures.py").is_file():
        return (
            False,
            "make_fixtures.py 없음(실제 원천 발췌 생성기는 git 제외 — 원천이 있는 기계에만)",
        )
    spec = importlib.util.spec_from_file_location("_mkfx", FIXTURES / "make_fixtures.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    st = FIXTURES / ".corpus_stamp.json"
    if (
        not st.is_file()
        or not (FIXTURES / "corpus" / "lawcorpus").is_dir()
        or not (FIXTURES / "expected").is_dir()
    ):
        return False, "fixture corpus 또는 stamp 없음"
    stamp = json.loads(st.read_text(encoding="utf-8"))
    if stamp.get("script_sha256") != mk.script_sha256():
        return False, "make_fixtures.py 가 바뀜(낡은 fixture)"
    if stamp.get("tree_sha256") != mk.tree_sha256(
        FIXTURES / "corpus", FIXTURES / "corpus_synth", FIXTURES / "expected"
    ):
        return False, "fixture corpus 내용이 stamp 와 다름(누가 고쳤거나 덜 만들어짐)"
    return True, ""


def ensure_fixture_corpus() -> Path | None:
    """fixture corpus 가 없거나 **낡았으면**(생성 스크립트 해시·트리 해시가 stamp 와 다름) 세션 시작 시 한 번 다시 만든다.
    세션 도중에는 소스 트리 fixture 를 고치지 않는다(결정성 시험은 임시 디렉터리에서, 감사 A9)."""
    ok, why = _stamp_ok()
    if not ok:
        src = Path(os.environ.get("PMODEL_SOURCE_CORPUS", ROOT / "corpus"))
        if not (FIXTURES / "make_fixtures.py").is_file() or not (src / "lawcorpus").is_dir():
            return None  # 실제 원천 발췌 층을 만들 수 없는 기계(CI 등) — 그 시험은 건너뛰고 합성 층만 돈다
        r = subprocess.run(
            [sys.executable, "-I", str(FIXTURES / "make_fixtures.py"), "--corpus", str(src)],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"fixture 생성 실패({why}, 원천 {src}):\n{r.stdout}\n{r.stderr}")
        ok, why = _stamp_ok()
        if not ok:
            raise RuntimeError(f"fixture 를 다시 만들었는데도 stamp 불일치: {why}")
    return FIXTURES / "corpus"


def tree_digest_of(root: Path) -> str:
    """root 아래 모든 파일(경로 바이트 + 내용)의 해시 — 시험이 소스 트리를 건드렸는지 보는 데 씀."""
    import hashlib

    h = hashlib.sha256()
    for f in sorted(root.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            h.update(f.relative_to(root).as_posix().encode("utf-8", "surrogateescape") + b"\0")
            h.update(hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def overlay_corpus(dst: Path, *layers: Path, drop: tuple[str, ...] = ()) -> Path:
    """layers 를 차례로 복사해 겹친 corpus 를 만든다. drop 은 지울 상대 경로(glob)."""
    for lay in layers:
        shutil.copytree(lay, dst, dirs_exist_ok=True)
    for pat in drop:
        for f in dst.glob(pat):
            if f.is_dir():
                shutil.rmtree(f)
            else:
                f.unlink()
    return dst


def run_register(
    corpus: Path,
    out: Path,
    work: Path,
    *,
    extra: tuple[str, ...] = (),
    timeout: int = 300,
    offline: bool = True,
    recipe: Path | None = None,
    src: Path | None = None,
    args: list[str] | None = None,
) -> subprocess.CompletedProcess:
    """`python -m pmodel_ingest register --recipe recipes/police --out <out>` 를 소켓 차단 상태로 부른다.

    recipe = 다른 레시피 디렉터리(복사해 고친 것), src = 제품 소스 대신 쓸 사본(음성 대조용 — 소스 트리는 건드리지 않음),
    args = `register` 뒤 인자 전체를 직접 줌(재실행 명령 시험 — 이때 --recipe·--out 을 붙이지 않음)."""
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    run_dir = work / "_run"
    run_dir.mkdir(exist_ok=True)
    cfg = run_dir / "pmodel.toml"
    cfg.write_text(
        f'corpus_dir = "{corpus}"\noutput_dir = "{out}"\nwork_dir = "{work}"\n', encoding="utf-8"
    )
    pp = [str(src or TOOL / "src")]
    if offline:
        site = run_dir / "offline_site"
        site.mkdir(exist_ok=True)
        (site / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
        pp.insert(0, str(site))
    env = {
        **os.environ,
        "PMODEL_CONFIG": str(cfg),
        "PMODEL_CORPUS": str(corpus),
        "PMODEL_OUTPUT": str(out),
        "PMODEL_WORK": str(work),
        "PYTHONPATH": os.pathsep.join(pp),
        "HF_HUB_OFFLINE": "1",
        "UV_OFFLINE": "1",
    }
    if args is None:
        args = ["--recipe", str(recipe or ROOT / "recipes/police"), "--out", str(out)]
        if (
            recipe is None
        ):  # 계약 판 5: 저장소 레시피에 QA run(aihub_115·aihub_mrc016)이 켜짐 — 세 원천 fixture 는 그 셋만
            args += ["--source", "law", "--source", "precedent", "--source", "admrul"]
    cmd = [sys.executable, "-m", "pmodel_ingest", "register", *args, *extra]
    return subprocess.run(
        cmd, cwd=run_dir, env=env, capture_output=True, text=True, timeout=timeout
    )


def find_artifacts(out: Path) -> dict[str, list[Path]]:
    """{산출물 이름: [완성 디렉터리]} — manifest 가 있는 것만(없는 디렉터리는 존재하지 않는 것)."""
    res: dict[str, list[Path]] = {}
    base = out / "ingest"
    if not base.is_dir():
        return res
    for m in sorted(base.glob("*/*/manifest.json")):
        res.setdefault(m.parent.parent.name, []).append(m.parent)
    return res


def one(arts: dict[str, list[Path]], name: str) -> Path:
    lst = arts.get(name, [])
    assert len(lst) == 1, (
        f"산출물 {name!r} 완성본이 정확히 하나가 아님: {lst} (있는 것: {sorted(arts)})"
    )
    return lst[0]


def manifest(art: Path) -> dict:
    return json.loads((art / "manifest.json").read_text(encoding="utf-8"))


def measures(art: Path) -> dict:
    m = manifest(art)
    name = m.get("measures") or "measures.json"
    return json.loads((art / name).read_text(encoding="utf-8"))


def report_failed(report: Any) -> bool:
    """제품 postcheck 반환값에서 「실패」를 읽는다(모양이 정해지지 않아 흔한 모양을 다 받는다)."""
    for attr in ("ok", "passed", "success"):
        if hasattr(report, attr):
            return not bool(getattr(report, attr))
    if isinstance(report, dict):
        for k in ("ok", "passed", "success"):
            if k in report:
                return not bool(report[k])
        for k in ("failures", "failed", "problems", "errors"):
            if k in report:
                return bool(report[k])
    for attr in ("failures", "failed", "problems", "errors"):
        if hasattr(report, attr):
            return bool(getattr(report, attr))
    if isinstance(report, (list, tuple)):
        return bool(report)
    raise TypeError(
        f"postcheck 반환값 모양을 읽을 수 없음: {type(report).__name__} {report!r:.200}"
    )


# ── 원천 항목 → 파라미터(spine 의 source_entry 해석을 시험용으로 재현, recipe.yaml 머리 주석) ──────────────

ACTIONS = ("download", "store", "train", "evaluate", "rag_index", "serve_output", "distribute")
AMEND_TAGS_RECOMMENDED = (
    "metadata"  # config.yaml convert.amend_tags 추천값(Q2-010) — yaml 파서 없이 고정
)


def sources_toml() -> dict:
    import tomllib

    with open(ROOT / "recipes/police/sources.toml", "rb") as f:
        return tomllib.load(f)


def params_for(source: str) -> dict:
    st = sources_toml()[source]
    p: dict[str, Any] = {
        "source": source,
        "adapter": st["adapter"],
        "inputs": list(st["location"]),
        "rights": {a: st.get(a, "deny") for a in ACTIONS},
    }
    for k in ("attachments", "join", "id_fields"):
        if k in st:
            p[k] = st[k]
    if st["adapter"] in ("law", "admrul"):
        p["amend_tags"] = AMEND_TAGS_RECOMMENDED
    return p


def write_zst_lines(path: Path, rows: list[dict]) -> None:
    import zstandard

    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
    path.write_bytes(zstandard.ZstdCompressor(level=3).compress(data))


def read_zst_rows(path: Path) -> list[dict]:
    import zstandard

    with open(path, "rb") as f:
        data = zstandard.ZstdDecompressor().stream_reader(f).read()
    return [json.loads(x) for x in data.decode("utf-8").splitlines() if x.strip()]


def product_postcheck(
    kind: str, art: Path, *, source: str, corpus: Path, raw_dir: Path | None = None
) -> tuple[str, list[str]]:
    """제품 postcheck 를 부른다. 선언(tool.toml `postcheck = pmodel_ingest.checks:postcheck`, 설계 §2.4 `postcheck(out_dir)`)
    대로 부를 수 있으면 그것을, 아니면 지금 구현의 함수(postcheck_text·postcheck_raw)를 부른다. (어느 길을 썼나, 문제 목록)."""
    import importlib

    checks = importlib.import_module("pmodel_ingest.checks")
    if hasattr(checks, "postcheck"):
        try:
            rep = checks.postcheck(art, corpus=corpus, raw_dir=raw_dir)
            if isinstance(rep, (list, tuple)):
                return "declared", [str(x) for x in rep]
            return "declared", ([] if not report_failed(rep) else [str(rep)])
        except TypeError:
            pass
    params_mod = importlib.import_module("pmodel_ingest.params")
    params = params_mod.RegisterParams(**params_for(source))
    if kind == "text":
        return "internal", list(
            checks.postcheck_text(
                art, params=params, corpus=corpus, raw_dir=raw_dir, expected_params_hash=None
            )
        )
    return "internal", list(
        checks.postcheck_raw(art, params=params, corpus=corpus, expected_params_hash=None)
    )


def run_cli(
    args: list[str],
    *,
    cwd: Path,
    env_extra: dict | None = None,
    clean_env: bool = False,
    timeout: int = 300,
) -> subprocess.CompletedProcess:
    """`python -m pmodel_ingest <args>` 를 그대로 부른다(경로 환경변수를 넣지 않음 — 오류 경로 시험용). 소켓 차단."""
    site = cwd / "_offline_site"
    site.mkdir(parents=True, exist_ok=True)
    (site / "sitecustomize.py").write_text(_OFFLINE_SITE, encoding="utf-8")
    env = dict(os.environ)
    if clean_env:
        for k in ("PMODEL_CONFIG", "PMODEL_CORPUS", "PMODEL_OUTPUT", "PMODEL_WORK"):
            env.pop(k, None)
    env["PYTHONPATH"] = os.pathsep.join([str(site), str(TOOL / "src")])
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, "-m", "pmodel_ingest", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def status_json(out: Path, source: str) -> dict | None:
    p = out / "_runs" / "register" / source / "status.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def declared_errors() -> set[str]:
    import tomllib

    with open(TOOL / "tool.toml", "rb") as f:
        return set(tomllib.load(f)["errors"])
