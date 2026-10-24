# ruff: noqa: N812 — Q = qa 관례
"""형사법·행정법 LLM 어댑터(원천 키 aihub_criminal·aihub_admin) — docs/tools/ingest.md §3·§4.6 「회차 4b」.

두 원천은 배포 구조가 같다. 파일 1 = 레코드 1.
  라벨  `<HS|HJ>_<B|P|K|H>_<원문 id>_<QA|SUM>_<n>.json` — 문항 1(`{info, label}`), 하위 `<원문>_<qa|sum>`
  원천  `source/<TS|VS>_<종류>/<HS|HJ>_<글자>_<id>.csv` — 문장 행 → 문서 1(doc_role corpus), 하위 `source`
판정자는 파일 이름(배포 구조)과 원천 필드(CSV 의 ID 열 이름, 라벨 `info` 의 `*Id` 키) — 내용 휴리스틱 없음.

**순수 함수**(바이트·dict → DocOut·QA 기록). 파일은 호출자가 읽는다.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from typing import Any

from .. import qa as Q
from .common import DocCtx, DocOut, clean, has_body, head, join_blocks, norm_src, paragraphs

ADAPTERS = ("aihub_criminal", "aihub_admin")
PREFIX = {"aihub_criminal": "HS", "aihub_admin": "HJ"}
KINDS = ("law", "prec", "decision", "interp")
LETTER = {"B": "law", "P": "prec", "K": "decision", "H": "interp"}
KIND_BY_ID_COL = {"법령일련번호": "law", "판례일련번호": "prec", "결정례일련번호": "decision", "해석례일련번호": "interp"}
ID_COL = {v: k for k, v in KIND_BY_ID_COL.items()}
KIND_BY_DIR = {"법령": "law", "판결문": "prec", "결정례": "decision", "해석례": "interp"}
KIND_KO = {"law": "법령", "prec": "판례", "decision": "결정례", "interp": "해석례"}
SPLIT_BY_DIR = {"TS": "train", "VS": "val"}
SUBSETS = (*(f"{k}_{t}" for k in KINDS for t in ("qa", "sum")), "source")
CARDINALITY = ("DocuType", "lawClass", "smClass", "sentenceType", "fullText")
_LABEL = re.compile(r"^(HS|HJ)_([BPKH])_([0-9A-Za-z]+)_(QA|SUM)_([0-9]+)\.json$")
_CSV = re.compile(r"^(HS|HJ)_([BPKH])_([0-9A-Za-z]+)\.csv$")
_DIR = re.compile(r"^(TS|VS)_(.+)$")


def nfc(s: Any) -> str:
    return unicodedata.normalize("NFC", str(s if s is not None else "")).strip()


def parse_label_name(name: str, adapter: str) -> tuple[str, str, str, str] | None:
    """라벨 파일 이름 → (하위, 원문 종류, 원문 id, QA|SUM). 모양이 다르면 None."""
    m = _LABEL.match(name)
    if not m or m.group(1) != PREFIX[adapter]:
        return None
    kind = LETTER[m.group(2)]
    return f"{kind}_{m.group(4).lower()}", kind, m.group(3), m.group(4)


def parse_csv_path(name: str, parent: str, adapter: str) -> tuple[str, str, str] | None:
    """원천 CSV (이름, 디렉터리 이름) → (디렉터리 종류, 파일 이름 id, split). 모양이 다르면 None."""
    m, d = _CSV.match(name), _DIR.match(parent)
    if not m or not d or m.group(1) != PREFIX[adapter] or d.group(2) not in KIND_BY_DIR:
        return None
    return KIND_BY_DIR[d.group(2)], m.group(3), SPLIT_BY_DIR[d.group(1)]


def doc_id(source: str, kind: str, cid: str) -> str:
    return f"{source}:{kind}:{cid}"


def read_csv(data: bytes) -> tuple[str, list[str], list[list[str]]]:
    """CSV 바이트 → (종류, 머리, 행). 모양이 다르면 ValueError(raw parse_error 의 사유)."""
    text = data.decode("utf-8-sig")
    rows = [r for r in csv.reader(io.StringIO(text, newline="")) if r and any(x.strip() for x in r)]
    if not rows:
        raise ValueError("빈 CSV")
    cols = [h.strip() for h in rows[0]]
    kind = KIND_BY_ID_COL.get(cols[0]) if cols else None
    if kind is None or not {"구분", "문장번호", "내용"} <= set(cols):
        raise ValueError(f"열 머리가 네 꼴(ID 열·구분·문장번호·내용) 밖: {cols[:6]}")
    body = rows[1:]
    if any(len(r) != len(cols) for r in body):
        raise ValueError("열 수가 머리와 다른 행")
    ids = {r[0].strip() for r in body}
    if len(ids) != 1:
        raise ValueError(f"한 파일의 ID 가 하나가 아님({len(ids)})")
    for r in body:
        try:
            int(r[cols.index("문장번호")])
        except ValueError:
            raise ValueError(f"문장번호가 정수가 아님: {r[cols.index('문장번호')]!r}") from None
    return kind, cols, body


def check_csv(data: bytes, name: str, parent: str, adapter: str) -> str | None:
    """raw 단계 판정 — 문제 문장 또는 None."""
    pp = parse_csv_path(name, parent, adapter)
    if pp is None:
        return "파일 이름·디렉터리가 source/<TS|VS>_<법령|판결문|결정례|해석례>/<접두>_<글자>_<id>.csv 가 아니다"
    kind, cols, body = read_csv(data)
    if kind != pp[0]:
        return f"ID 열 종류 {kind} ≠ 디렉터리 종류 {pp[0]}"
    if body[0][0].strip() != pp[1]:
        return f"ID {body[0][0].strip()!r} ≠ 파일 이름 id {pp[1]!r}"
    return None


def render_doc(data: bytes, source: str) -> DocOut:
    """원천 CSV 하나 → 문서. 행은 문장번호 오름차순(같으면 원천 순서), 빈 내용 행은 건너뜀."""
    kind, cols, body = read_csv(data)
    ctx = DocCtx()
    gi, ni, ci = cols.index("구분"), cols.index("문장번호"), cols.index("내용")
    rows = sorted(enumerate(body), key=lambda x: (int(x[1][ni]), x[0]))
    cid = body[0][0].strip()
    blocks: list[str] = []
    sections: list[str] = []
    last = None
    for _, r in rows:
        sec = unicodedata.normalize("NFC", r[gi].strip())
        if sec and sec not in sections:
            sections.append(sec)
        para = paragraphs(clean(r[ci], ctx), ctx)
        if not para:
            continue
        if kind != "law" and sec != last:
            blocks.append(f"## {head(sec)}" if sec else "")
            last = sec
        blocks.append(para)
    body_text = join_blocks(blocks)
    src: dict[str, Any] = {ID_COL[kind]: cid}
    if "MST" in cols:
        src["MST"] = body[0][cols.index("MST")].strip()
    src["구분"] = sections
    d = DocOut(id=doc_id(source, kind, cid), doc_kind=f"lawqa_{kind}", text=join_blocks([f"# {KIND_KO[kind]} {cid}", body_text]),
               src=norm_src(src, ctx), ctx=ctx, is_main=True, body_text=body_text)
    if not has_body(body_text):
        d.exclude_reason = "empty_body"
        d.flags.append("empty_body")
    return d


def label_ok(doc: Any) -> str | None:
    """라벨 JSON 모양 — 문제 문장 또는 None."""
    if not (isinstance(doc, dict) and isinstance(doc.get("info"), dict) and isinstance(doc.get("label"), dict)):
        return "최상위가 {info, label} 객체가 아니다"
    if len(ref_keys(doc["info"])) != 1:
        return f"info 의 *Id 키가 하나가 아니다: {ref_keys(doc['info'])}"
    return None


def ref_keys(info: dict[str, Any]) -> list[str]:
    return sorted(k for k in info if isinstance(k, str) and k.endswith("Id"))


def qa_item(doc: dict[str, Any], *, name: str, adapter: str, source: str, origin_method: str, raw_file_id: str,
            raw_sha256: str, docs_known: set[str]) -> dict[str, Any]:
    """라벨 하나 → QA 기록 하나. docs_known = 이 실행에서 문서가 되는 원천 CSV 의 문서 id."""
    pl = parse_label_name(name, adapter)
    if pl is None:
        raise ValueError("라벨 파일 이름이 규칙 밖")
    subset, kind, _, typ = pl
    info, lab = doc["info"], doc["label"]
    key = ref_keys(info)[0]
    val = nfc(info[key])
    did = doc_id(source, kind, val)
    resolved = did in docs_known
    src = {k: v for k, v in info.items() if v is None or isinstance(v, (str, int, float, bool))}
    for k in ("originwordCnt", "labelwordCnt"):
        if k in lab:
            src[k] = lab[k]
    stem = unicodedata.normalize("NFC", name[: -len(".json")])
    rec = Q.skeleton(source=source, kind="free" if typ == "QA" else "summary", subset=subset, src_item_id=stem,
                     group_id=did, src=src, src_split="unknown", origin_method=origin_method, raw_file_id=raw_file_id,
                     raw_sha256=raw_sha256, context_mode="ref")
    rec["doc_ref"] = {"doc_id": did if resolved else None, "src_key": key, "src_value": val, "resolved": resolved}
    rec["prompt"]["question"] = Q.text_or_none(lab.get("input"))
    rec["prompt"]["instruction"] = Q.text_or_none(lab.get("instruction"))
    rec["answer"]["text"] = Q.text_or_none(lab.get("output"))
    flags: set[str] = set()
    if rec["prompt"]["question"] is None and rec["prompt"]["instruction"] is None:
        flags.add("prompt_missing")
    if rec["answer"]["text"] is None:
        flags.add("answer_missing")
    if not resolved:
        flags.add("doc_ref_unresolved")
        if rec["kind"] == "summary":
            flags.add("instruction_only")
    return Q.finish(rec, flags, [])
