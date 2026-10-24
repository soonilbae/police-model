# ruff: noqa: N812 — Q = qa 관례
"""019 법률·규정(판결서·약관) 텍스트 분석 어댑터(원천 키 aihub_019) — docs/tools/ingest.md §3·§4.6 「회차 4b」.

파일 1 = 레코드 1. 하위(닫힌 목록, 파일 단위):
  judgment  라벨 `<사건번호>.json`(`_가공.json` 이 아닌 것) — QA 기록 1(kind label), 원천 XML `source/<TS|VS>_1.판결문/*.xml` — 문서 1(corpus)
  terms     라벨 `*_가공.json`, 원천 XML `source/<TS|VS>_2.약관/*.xml` — 범위 밖(out_of_scope_subsets, 등록만)
판정자는 파일 이름·디렉터리(배포 구조). 라벨 ↔ XML 짝은 같은 파일 줄기.

**순수 함수**(바이트·dict → DocOut·QA 기록).
"""
from __future__ import annotations

import io
import re
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any

from .. import qa as Q
from .common import DocCtx, DocOut, clean, has_body, head, join_blocks, norm_src, paragraphs

ADAPTER = "p019"
SUBSETS = ("judgment", "terms")
SPLIT_BY_DIR = {"TS": "train", "VS": "val"}
_XML_DIR = re.compile(r"^(TS|VS)_([12])\.(판결문|약관)$")
CARDINALITY = ("disposalform", "caseField", "trailField", "detailField")
SRC_GROUPS = ("concerned", "org", "mentionedItems", "assrs", "facts", "dcss", "close")


def nfc(s: Any) -> str:
    return unicodedata.normalize("NFC", str(s if s is not None else "")).strip()


def stem_of(name: str) -> str:
    return unicodedata.normalize("NFC", name.rsplit(".", 1)[0])


def label_subset(name: str) -> str:
    return "terms" if unicodedata.normalize("NFC", name).endswith("_가공.json") else "judgment"


def xml_dir(parent: str) -> tuple[str, str] | None:
    """원천 XML 디렉터리 이름 → (하위, split). 규칙 밖이면 None."""
    m = _XML_DIR.match(unicodedata.normalize("NFC", parent))
    if not m:
        return None
    return ("judgment" if m.group(3) == "판결문" else "terms"), SPLIT_BY_DIR[m.group(1)]


def read_xml(data: bytes) -> dict[str, str]:
    """엄격 파서로만(표지 훼손 복구 없음 — §10.6 D16). 실패하면 예외(raw parse_error 의 사유)."""
    root = ET.parse(io.BytesIO(data)).getroot()
    f = root.find("file") if root.tag == "root" else None
    if f is None:
        raise ValueError("<root><file> 이 없다")
    return {k: (f.findtext(k) or "") for k in ("category", "name", "cn")}


def render_doc(data: bytes, stem: str, source: str) -> DocOut:
    x = read_xml(data)
    ctx = DocCtx()
    body = paragraphs(clean(x["cn"], ctx), ctx)
    src = {"category": x["category"].strip(), "name": x["name"].strip(), "file_stem": stem}
    d = DocOut(id=doc_id(source, stem), doc_kind="p019_judgment", text=join_blocks([f"# [{head(stem)}]", body]),
               src=norm_src(src, ctx), ctx=ctx, is_main=True, body_text=body)
    if not has_body(body):
        d.exclude_reason = "empty_body"
        d.flags.append("empty_body")
    return d


def doc_id(source: str, stem: str) -> str:
    return f"{source}:judgment:{stem}"


def label_ok(doc: Any, subset: str) -> str | None:
    if not isinstance(doc, dict):
        return "최상위가 객체가 아니다"
    if subset == "judgment" and not (isinstance(doc.get("info"), dict) and isinstance(doc.get("disposal"), dict)):
        return "판결 라벨에 info·disposal 객체가 없다"
    return None


def labels_of(doc: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    df = (doc.get("disposal") or {}).get("disposalform")
    if df is not None and str(df).strip():
        out.append({"field": "disposalform", "value": nfc(df)})
    for v in (doc.get("info") or {}).get("relateLaword") or []:
        if v is not None and str(v).strip():
            out.append({"field": "relateLaword", "value": Q.nfc(v)})
    return out


def qa_item(doc: dict[str, Any], *, stem: str, source: str, origin_method: str, raw_file_id: str, raw_sha256: str,
            pair: tuple[str, str, bool] | None) -> dict[str, Any]:
    """판결 라벨 하나 → QA 기록(kind label). pair = (짝 문서 id, 짝 XML 의 split, 그 문서가 exclude 표시인가) 또는 None."""
    info, disp = doc.get("info") or {}, doc.get("disposal") or {}
    src: dict[str, Any] = dict(info)
    src["disposalform"] = disp.get("disposalform")
    src["disposalcontent"] = disp.get("disposalcontent")
    for g in SRC_GROUPS:
        if g in doc:
            src[g] = doc[g]
    case_no = nfc(info.get("caseNo"))
    rec = Q.skeleton(source=source, kind="label", subset="judgment", src_item_id=stem, group_id=doc_id(source, stem),
                     src=src, src_split=pair[1] if pair else "unknown", origin_method=origin_method,
                     raw_file_id=raw_file_id, raw_sha256=raw_sha256, context_mode="ref")
    rec["doc_ref"] = {"doc_id": pair[0] if pair else None, "src_key": "caseNo", "src_value": case_no or stem,
                      "resolved": pair is not None}
    rec["answer"]["labels"] = labels_of(doc)
    excluded = {pair[0]} if pair and pair[2] else set()
    flags: set[str] = set() if Q.prompt_exempt(rec, excluded) else {"prompt_missing"}   # 원천에 질문·지시가 없음 — 제외 안 된 짝 문서가 입력(D2-0113 ①)
    if not rec["answer"]["labels"]:
        flags.add("answer_missing")
    if pair is None:
        flags.add("doc_ref_unresolved")
    elif rec["doc_ref"]["src_value"] != stem:   # 짝 문서의 식별 값(file_stem)과 QA 쪽 값(caseNo)이 다름
        flags.add("doc_ref_key_mismatch")
    return Q.finish(rec, flags, [])
