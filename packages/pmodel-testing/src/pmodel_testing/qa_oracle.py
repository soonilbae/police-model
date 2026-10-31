# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — A = artifacts 관례(다른 시험과 같게)
"""qa_jsonl 독립 오라클 — types.toml `[types.qa_jsonl]` 의 checks ∪ requires 를 이름 그대로, 제품 코드(tools/*/src)와 따로 짰다.

닫힌 목록(enums)·kind 별 필수 값(kind_shape)·레코드 키 모양(record 문자열)은 **types.toml 에서 읽는다**(사본을 박지 않음) —
계약이 바뀌면 오라클이 함께 따라가고, 제품 사본(qa.py 의 KINDS·KIND_SHAPE)과 갈라지면 제품 쪽에서 드러난다.

반환은 `{검사 이름: [문제 문자열]}`. 문제 없는 검사도 키로 넣는다(빈 목록) — 「검사하지 않음」과 「통과」를 가른다.
검사 이름은 types.toml 그대로이고, 필드 규약 주석에서 옮긴 id 규칙만 `qa_record.id_rule`(types.toml 「필드 규약」 첫 줄)로 둔다.
"""

from __future__ import annotations

import re
import tomllib
import unicodedata
from pathlib import Path
from typing import Any

from pmodel_testing import artifacts as A

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_TOK = re.compile(r"…[^{}\[\],]*|[A-Za-z_][A-Za-z0-9_]*|[{}\[\],|]")

CHECKS = (
    "layout.records_shards",
    "jsonl.parse_utf8",
    "qa_record.required_fields",
    "qa_record.id_unique",
    "qa_record.order_by_id",
    "text.nfc",
    "qa.enums",
    "qa.kind_shape",
    "qa.positions_complete",
    "qa.doc_ref_shape",
    "qa.doc_ref_resolves",
    "qa.spans_match_doc",
    "qa.source_identity",
    "qa.embedded_context_role",
    "qa_record.id_rule",
)
# 계약 판 7(docs/tools/ingest.md §12.1)이 더하는 검사. types.toml 이 선언한 판에서만 돈다(checks_for).
CHECKS_V7 = ("qa.origin_review_shape",)


def is_v7(spec: dict[str, Any]) -> bool:
    """판 7 모양인가 — §12.1 의 kind `dialogue` 가 닫힌 목록에 있으면(record·enums·checks 는 한 커밋에 바뀜)."""
    return "dialogue" in spec["enums"].get("kind", [])


def checks_for(spec: dict[str, Any]) -> tuple[str, ...]:
    return CHECKS + tuple(c for c in CHECKS_V7 if c in spec["checks"] or c in spec["requires"])


# ── types.toml record 문자열 → 키 모양 ───────────────────────────────────────
def parse_record_shape(s: str) -> dict[str, Any]:
    """`{id, prompt{question, options[{text, src_pos}]}, doc_ref{…} | null, src{…원천 필드 그대로}}` 꼴 →
    {키: None(스칼라) | {"obj": {...}, "open": bool} | {"list": 항목 모양 또는 None}}, 그리고 nullable 표시 "|null" 키 집합.
    `…` 가 든 객체는 열린 객체(키를 정하지 않음)."""
    toks = _TOK.findall(s)
    pos = 0

    def obj() -> dict[str, Any]:
        nonlocal pos
        assert toks[pos] == "{", toks[pos : pos + 5]
        pos += 1
        out: dict[str, Any] = {"obj": {}, "open": False, "nullable": set()}
        while toks[pos] != "}":
            t = toks[pos]
            if t == ",":
                pos += 1
                continue
            if t.startswith("…"):
                out["open"] = True
                pos += 1
                continue
            name = t
            pos += 1
            val: Any = None
            if pos < len(toks) and toks[pos] == "{":
                val = obj()
            elif pos < len(toks) and toks[pos] == "[":
                pos += 1
                item = obj() if toks[pos] == "{" else None
                assert toks[pos] == "]", toks[pos : pos + 5]
                pos += 1
                val = {"list": item}
            if pos < len(toks) and toks[pos] == "|":
                pos += 1
                assert toks[pos] == "null", toks[pos : pos + 3]
                pos += 1
                out["nullable"].add(name)
            out["obj"][name] = val
        pos += 1
        return out

    return obj()


def load_spec(types_toml: Path) -> dict[str, Any]:
    with open(types_toml, "rb") as f:
        t = tomllib.load(f)["types"]
    qa = t["qa_jsonl"]
    return {
        "enums": qa["enums"],
        "kind_shape": qa["kind_shape"],
        "shape": parse_record_shape(qa["record"]),
        "checks": list(qa["checks"]),
        "requires": list(qa["requires"]),
        "doc_role": t["text_jsonl"]["enums"]["doc_role"],
    }


def _empty(v: Any) -> bool:
    """kind_shape 의 「값이 있음」 = null·빈 문자열·빈 목록이 아님(0·False 는 값)."""
    return v is None or v == "" or v == [] or (isinstance(v, str) and not v.strip())


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _all_strings(x: Any):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _all_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _all_strings(v)


def _shape_problems(o: Any, shape: dict[str, Any], where: str) -> list[str]:
    """record 문자열의 키가 모두 있는가(열린 객체는 객체이기만 하면 됨). nullable 키는 null 허용."""
    if not isinstance(o, dict):
        return [f"{where}: 객체가 아님"]
    p: list[str] = []
    for k, sub in shape["obj"].items():
        if k not in o:
            p.append(f"{where}.{k} 키 없음")
            continue
        v = o[k]
        if v is None and k in shape["nullable"]:
            continue
        if isinstance(sub, dict) and "obj" in sub:
            if sub["open"] and not sub["obj"]:
                if not isinstance(v, dict):
                    p.append(f"{where}.{k}: 객체가 아님")
                continue
            p += _shape_problems(v, sub, f"{where}.{k}")
        elif isinstance(sub, dict) and "list" in sub:
            if not isinstance(v, list):
                p.append(f"{where}.{k}: 목록이 아님")
                continue
            if sub["list"] is not None:
                for i, it in enumerate(v):
                    p += _shape_problems(it, sub["list"], f"{where}.{k}[{i}]")
    return p


# ── 판 7 부분 검사(docs/tools/ingest.md §12.1) ───────────────────────────────
ORIGIN_PARTS = ("question", "answer", "summary", "context", "reference")


def _v7_type_problems(o: dict[str, Any]) -> list[str]:
    """qa_record.required_fields 의 판 7 몫 — 새 키의 형. 키가 있는지는 record 문자열(_shape_problems)이 봄.
    refs 원소의 「doc_id·text 중 정확히 하나가 비지 않음」은 §12.1 표의 꼴 규칙이라 여기(형)로 둠."""
    p: list[str] = []
    m = o["metadata"]
    if not isinstance(o["review"], dict):
        p.append("review 가 객체가 아님")
    if not isinstance(m["origin_parts"], dict):
        p.append("metadata.origin_parts 가 객체가 아님")
    if not isinstance(m["third_party_excerpt"], list):
        p.append("metadata.third_party_excerpt 가 목록이 아님")
    dl = o["dialogue"]
    if dl is None:
        return p
    if not (isinstance(dl.get("conversation_id"), str) and dl["conversation_id"].strip()):
        p.append(f"dialogue.conversation_id 가 비지 않은 str 이 아님 {dl.get('conversation_id')!r}")
    for i, x in enumerate(dl["messages"]):
        w = f"dialogue.messages[{i}]"
        if not _is_int(x.get("pos")):
            p.append(f"{w}.pos 가 int 가 아님")
        if x.get("session") is not None and not _is_int(x.get("session")):
            p.append(f"{w}.session 이 int|null 이 아님")
        if not (_is_int(x.get("turn")) and x["turn"] >= 1):
            p.append(f"{w}.turn 이 1 이상 int 가 아님 {x.get('turn')!r}")
        for k in ("speaker", "role", "text"):
            if not isinstance(x.get(k), str):
                p.append(f"{w}.{k} 가 str 이 아님")
        if x.get("src_id") is not None and not isinstance(x.get("src_id"), str):
            p.append(f"{w}.src_id 가 str|null 이 아님")
        for j, rf in enumerate(x["refs"]):
            if not isinstance(rf.get("third_party"), bool):
                p.append(f"{w}.refs[{j}].third_party 가 bool 이 아님")
            if not isinstance(rf.get("src_field"), str):
                p.append(f"{w}.refs[{j}].src_field 가 str 이 아님")
            if (not _empty(rf.get("doc_id"))) == (not _empty(rf.get("text"))):
                p.append(f"{w}.refs[{j}]: doc_id·text 중 정확히 하나가 비지 않아야 함")
    return p


def _v7_enum_problems(o: dict[str, Any], en: dict[str, Any]) -> list[str]:
    """qa.enums 의 판 7 몫(§12.1 「qa.enums: 위 새 목록 … 포함」)."""
    p: list[str] = []
    m, rv = o["metadata"], o["review"]
    for x in (o["dialogue"] or {}).get("messages", []):
        if x.get("role") not in en.get("message_role", []):
            p.append(f"dialogue role={x.get('role')!r} 닫힌 목록 밖")
    if rv.get("level") not in en.get("review_level", []):
        p.append(f"review.level={rv.get('level')!r} 닫힌 목록 밖")
    if rv.get("by") not in en.get("review_by", []):
        p.append(f"review.by={rv.get('by')!r} 닫힌 목록 밖")
    for k, v in m["origin_parts"].items():
        if v is not None and v not in en["origin_method"]:
            p.append(f"origin_parts.{k}={v!r} 닫힌 목록 밖")
    for v in m["third_party_excerpt"]:
        if v not in en.get("origin_part", []):
            p.append(f"third_party_excerpt 값 {v!r} 닫힌 목록 밖")
    return p


def _origin_review_problems(o: dict[str, Any], en: dict[str, Any]) -> list[str]:
    """qa.origin_review_shape(§12.1) — 모양만. 채우기 규칙 대조는 생산자 postcheck(ingest.origin_parts_rule)의 몫."""
    p: list[str] = []
    m, rv = o["metadata"], o["review"]
    op = m["origin_parts"]
    if set(op) != set(ORIGIN_PARTS):
        p.append(f"origin_parts 키 {sorted(op)} ≠ 다섯 {list(ORIGIN_PARTS)}")
    for k, v in op.items():
        if v is not None and v not in en["origin_method"]:
            p.append(f"origin_parts.{k}={v!r} 닫힌 목록 밖")
    for v in m["third_party_excerpt"]:
        if v not in en.get("origin_part", ORIGIN_PARTS):
            p.append(f"third_party_excerpt {v!r} ⊄ origin_part")
        elif op.get(v) is None:
            p.append(f"third_party_excerpt {v!r} 인데 origin_parts.{v} = null")
    if rv.get("level") not in en.get("review_level", []):
        p.append(f"review.level={rv.get('level')!r} 닫힌 목록 밖")
    if rv.get("by") not in en.get("review_by", []):
        p.append(f"review.by={rv.get('by')!r} 닫힌 목록 밖")
    cov = rv.get("coverage")
    if not (isinstance(cov, list) and all(isinstance(x, str) for x in cov)):
        p.append(f"review.coverage 가 str 목록이 아님 {cov!r}")
    return p


def _label_exempt(o: dict[str, Any], docs: dict[str, dict[str, Any]] | None) -> bool:
    """D2-0113 ①(types.toml qa_jsonl 필드 규약): kind = label 이고 doc_ref.resolved 이며 그 문서가 같은 실행 text 산출물에
    있고 제외되지 않았으면 질문·지시가 없어도 됨. 판 16(D2-0277 ②): kind = summary 도 같음(요약 대상이 그 문서 — 과제 문장은 derive 가 지음).
    text parent 가 없으면(docs = None) 문서를 확인할 수 없어 예외 아님."""
    dr = o.get("doc_ref")
    if (
        o.get("kind") not in ("label", "summary")
        or not isinstance(dr, dict)
        or dr.get("resolved") is not True
        or docs is None
    ):
        return False
    d = docs.get(dr.get("doc_id"))
    if not isinstance(d, dict):
        return False
    return ((d.get("metadata") or {}).get("triage") or {}).get("exclude_reason") is None


# ── 레코드 검사(메모리) ─────────────────────────────────────────────────────
def check_qa_records(
    recs: list[dict[str, Any]],
    spec: dict[str, Any],
    *,
    docs: dict[str, dict[str, Any]] | None,
    qa_id_fields: list[dict[str, Any]] | None = None,
    source: str | None = None,
) -> dict[str, list[str]]:
    """recs = 샤드를 이어 읽은 순서의 QA 기록. docs = parent text 산출물의 {문서 id: 문서}(없으면 None — text parent 없음).
    qa_id_fields = 생산자가 받은 `[{subset, field, nullable}]`(None 이면 qa.source_identity 는 해당 없음)."""
    r: dict[str, list[str]] = {
        k: [] for k in checks_for(spec) if k not in ("layout.records_shards", "jsonl.parse_utf8")
    }
    en, ks = spec["enums"], spec["kind_shape"]
    v7 = is_v7(spec)
    seen: set[str] = set()
    ids: list[str] = []
    for n, o in enumerate(recs, 1):
        rid = o.get("id") if isinstance(o, dict) else None
        where = f"#{n} {rid}"
        sp = _shape_problems(o, spec["shape"], "")
        m = o.get("metadata") if isinstance(o, dict) else None
        m = m if isinstance(m, dict) else {}
        for k in ("id", "source", "group_id"):
            if not (isinstance(o.get(k), str) and o.get(k)):
                sp.append(f"{k} 가 비지 않은 문자열이 아님")
        if not (isinstance(m.get("src_item_id"), str) and m.get("src_item_id")):
            sp.append("metadata.src_item_id 가 비지 않은 문자열이 아님")
        if not (isinstance(m.get("raw_sha256"), str) and _HEX64.match(m["raw_sha256"])):
            sp.append("metadata.raw_sha256 이 소문자 hex 64자가 아님")
        if not isinstance(m.get("raw_file_id"), str):
            sp.append("metadata.raw_file_id 가 문자열이 아님")
        if not isinstance(m.get("src"), dict):
            sp.append("metadata.src 가 객체가 아님")
        if v7 and not sp:
            sp += _v7_type_problems(o)
        if sp:
            r["qa_record.required_fields"].append(f"{where}: {sp[:4]}")
            # 모양이 틀린 레코드는 아래 검사가 KeyError 로 엉뚱한 이름에 걸리지 않게 건너뜀. 아래 검사가 읽지 않는 키
            # (metadata.origin_model — 판 5 산출물엔 없음)만 빠졌으면 나머지 검사는 계속한다(다른 검사의 결함을 가리지 않게).
            if any(".metadata.origin_model" not in x for x in sp):
                if isinstance(rid, str):
                    ids.append(rid)
                continue
        p, a, t, dr = o["prompt"], o["answer"], o["triage"], o["doc_ref"]
        if not isinstance(a["unanswerable"], bool):
            r["qa_record.required_fields"].append(f"{where}: answer.unanswerable 이 bool 이 아님")
        for k in ("question", "instruction"):
            if p[k] is not None and not isinstance(p[k], str):
                r["qa_record.required_fields"].append(f"{where}: prompt.{k} 가 str|null 이 아님")
        if (
            t["exclude_reason"] is None
            and _empty(p["question"])
            and _empty(p["instruction"])
            and not (
                v7 and o["kind"] == "dialogue"
            )  # 판 7: 대화는 질문이 발화 안에 있음(§12.1 검사)
            and not (v7 and _label_exempt(o, docs))
        ):
            r["qa_record.required_fields"].append(
                f"{where}: exclude_reason 이 없는데 질문·지시가 모두 빔"
            )
        if (
            "origin_model" in spec["shape"]["obj"]["metadata"]["obj"]
        ):  # types.toml 이 그 키를 선언한 판부터(D2-0071 ④)
            om = m.get("origin_model")
            if m.get("origin_method") == "llm_permitted":
                if not (isinstance(om, str) and om.strip()):
                    r["qa_record.required_fields"].append(
                        f"{where}: origin_method=llm_permitted 인데 origin_model={om!r}"
                    )
            elif (
                v7 and m.get("origin_method") == "llm_prohibited"
            ):  # 판 7: 비지 않은 str 또는 null(§12.1·§12.8 ⑩)
                if om is not None and not (isinstance(om, str) and om.strip()):
                    r["qa_record.required_fields"].append(
                        f"{where}: origin_method=llm_prohibited 인데 origin_model={om!r}"
                    )
            elif om is not None:
                r["qa_record.required_fields"].append(
                    f"{where}: origin_method={m.get('origin_method')!r} 인데 origin_model={om!r}(null 이어야)"
                )
        # id 유일·순서
        if rid in seen:
            r["qa_record.id_unique"].append(f"{where}: id 중복")
        seen.add(rid)
        ids.append(rid)
        # NFC(키 포함 모든 문자열)
        bad_nfc = next(
            (s for s in _all_strings(o) if not unicodedata.is_normalized("NFC", s)), None
        )
        if bad_nfc is not None:
            r["text.nfc"].append(f"{where}: NFC 아닌 문자열 {bad_nfc[:30]!r}")
        # 닫힌 목록
        for fld, val, nullable in (
            ("kind", o["kind"], False),
            ("context_mode", p["context_mode"], False),
            ("polarity", a["polarity"], True),
            ("src_split", m["src_split"], False),
            ("origin_method", m["origin_method"], False),
            ("offset_method", m["offset_method"], True),
            ("exclude_reason", t["exclude_reason"], True),
        ):
            if val is None and nullable:
                continue
            if val not in en[fld]:
                r["qa.enums"].append(f"{where}: {fld}={val!r} 닫힌 목록 밖")
        for fl in t["flags"]:
            if fl not in en["triage_flags"]:
                r["qa.enums"].append(f"{where}: flag {fl!r} 닫힌 목록 밖")
        if t["exclude_reason"] is not None and t["exclude_reason"] not in t["flags"]:
            r["qa.enums"].append(f"{where}: exclude_reason {t['exclude_reason']!r} ⊄ flags")
        if t["dup_group"] is not None and not (
            isinstance(t["dup_group"], str) and t["dup_group"].startswith("sha256:")
        ):
            r["qa.enums"].append(f"{where}: dup_group 형식 {t['dup_group']!r}")
        dl = o.get("dialogue") if v7 else None
        msgs = dl["messages"] if isinstance(dl, dict) else []
        if v7:
            r["qa.enums"] += [f"{where}: {x}" for x in _v7_enum_problems(o, en)]
        # kind 별 모양
        kind = o["kind"]
        if v7:
            if kind == "dialogue" and dl is None:
                r["qa.kind_shape"].append(f"{where}: kind=dialogue 인데 dialogue = null")
            if kind != "dialogue" and dl is not None:
                r["qa.kind_shape"].append(f"{where}: kind={kind} 인데 dialogue 가 null 이 아님")
            if kind == "dialogue" and dl is not None and t["exclude_reason"] is None:
                roles = {x.get("role") for x in msgs}
                if not msgs:
                    r["qa.kind_shape"].append(f"{where}: kind=dialogue 인데 messages 가 비었음")
                if any(_empty(x.get("text")) for x in msgs):
                    r["qa.kind_shape"].append(f"{where}: kind=dialogue 인데 빈 발화 text")
                if not {"user", "assistant"} <= roles:
                    r["qa.kind_shape"].append(
                        f"{where}: kind=dialogue 인데 role user·assistant 가 각각 하나 이상이 아님 {sorted(map(str, roles))}"
                    )
        if t["exclude_reason"] is None and kind in ks and kind != "dialogue":
            for path in ks[kind]:
                box, key = path.split(".", 1)
                if _empty(o[box][key]):
                    r["qa.kind_shape"].append(f"{where}: kind={kind} 인데 {path} 가 비었음")
            if kind == "choice" and not _empty(a["choice_index"]):
                ci = a["choice_index"]
                if (
                    not (_is_int(ci) and 0 <= ci < len(p["options"]))
                    or a["text"] != p["options"][ci]["text"]
                ):
                    r["qa.kind_shape"].append(
                        f"{where}: choice_index={ci!r} 가 보기 범위 밖이거나 answer.text ≠ 그 보기"
                    )
            if kind == "graded" and (
                len(a["grades"]) != len(p["options"])
                or {g.get("src_pos") for g in a["grades"]}
                != {x.get("src_pos") for x in p["options"]}
            ):
                r["qa.kind_shape"].append(f"{where}: grades ↔ options 짝이 맞지 않음")
            if (
                kind == "preference"
                and a["ranking"]
                and min(x.get("rank", 0) for x in a["ranking"]) != 1
            ):
                r["qa.kind_shape"].append(f"{where}: ranking 의 rank 가 1 부터가 아님")
            if kind == "unanswerable" and (a["unanswerable"] is not True or a["spans"]):
                r["qa.kind_shape"].append(
                    f"{where}: unanswerable 인데 answer.unanswerable≠true 또는 spans 가 비지 않음"
                )
        # 원래 위치
        for key, lst in (("prompt.options", p["options"]), ("answer.ranking", a["ranking"])):
            poss = [x.get("src_pos") for x in lst]
            if not all(_is_int(x) for x in poss) or poss != list(range(len(lst))):
                r["qa.positions_complete"].append(
                    f"{where}: {key} src_pos {poss} ≠ 0..{len(lst) - 1} 오름차순"
                )
        if v7 and msgs:
            pos = [x.get("pos") for x in msgs]
            if not all(_is_int(x) for x in pos) or pos != list(range(len(msgs))):
                r["qa.positions_complete"].append(
                    f"{where}: dialogue.messages pos {pos} ≠ 0..{len(msgs) - 1} 오름차순"
                )
            for a_, b_ in zip(msgs, msgs[1:], strict=False):
                sa, sb = a_.get("session"), b_.get("session")
                ka = (
                    (sa, a_.get("turn")) if sa is not None and sb is not None else (a_.get("turn"),)
                )
                kb = (
                    (sb, b_.get("turn")) if sa is not None and sb is not None else (b_.get("turn"),)
                )
                if kb < ka:
                    r["qa.positions_complete"].append(
                        f"{where}: (session, turn) 가 pos 순서로 줄어듦 {ka} → {kb}"
                    )
                    break
        ref_doc_ids = [
            rf.get("doc_id")
            for x in msgs
            for rf in (x.get("refs") or [])
            if rf.get("doc_id") is not None
        ]
        # doc_ref 모양
        mode = p["context_mode"]
        if v7 and kind == "dialogue":
            if dr is not None:
                r["qa.doc_ref_shape"].append(f"{where}: kind=dialogue 인데 doc_ref 가 null 이 아님")
            want_mode = "embedded" if ref_doc_ids else "none"
            if mode != want_mode:
                r["qa.doc_ref_shape"].append(
                    f"{where}: kind=dialogue, refs[].doc_id {len(ref_doc_ids)}개 인데 context_mode={mode!r}(≠ {want_mode})"
                )
        elif mode == "none" or dr is None:
            if (mode == "none") != (dr is None):
                r["qa.doc_ref_shape"].append(
                    f"{where}: context_mode={mode!r} ↔ doc_ref {'null' if dr is None else '있음'}"
                )
        elif not isinstance(dr, dict) or set(dr) != {"doc_id", "src_key", "src_value", "resolved"}:
            r["qa.doc_ref_shape"].append(
                f"{where}: doc_ref 키 {sorted(dr) if isinstance(dr, dict) else dr!r}"
            )
        else:
            if not isinstance(dr["resolved"], bool):
                r["qa.doc_ref_shape"].append(f"{where}: resolved 가 bool 이 아님")
            if mode == "embedded" and dr["resolved"] is not True:
                r["qa.doc_ref_shape"].append(f"{where}: embedded 인데 resolved≠true")
            if (dr["resolved"] is True) != (dr["doc_id"] is not None):
                r["qa.doc_ref_shape"].append(
                    f"{where}: resolved={dr['resolved']!r} ↔ doc_id={dr['doc_id']!r}"
                )
            if _empty(dr["src_key"]) or _empty(dr["src_value"]):
                r["qa.doc_ref_shape"].append(f"{where}: src_key·src_value 가 빔")
        good_ref = (
            isinstance(dr, dict) and dr.get("resolved") is True and dr.get("doc_id") is not None
        )
        doc = None
        if good_ref:
            doc = (docs or {}).get(dr["doc_id"])
            if doc is None:
                r["qa.doc_ref_resolves"].append(
                    f"{where}: doc_id {dr['doc_id']!r} 가 parent text 에 없음"
                    + ("" if docs is not None else " (parent text 없음)")
                )
        for did in ref_doc_ids:  # 판 7: 발화 refs[].doc_id 도 같은 규칙(§12.1 검사)
            rdoc = (docs or {}).get(did)
            if rdoc is None:
                r["qa.doc_ref_resolves"].append(
                    f"{where}: refs doc_id {did!r} 가 parent text 에 없음"
                    + ("" if docs is not None else " (parent text 없음)")
                )
            elif (rdoc.get("metadata") or {}).get("doc_role") != "qa_context":
                r["qa.embedded_context_role"].append(
                    f"{where}: refs doc_id {did!r} 문서 doc_role={(rdoc.get('metadata') or {}).get('doc_role')!r}(qa_context 여야)"
                )
        # 스팬 대조
        text = doc.get("text") if isinstance(doc, dict) else None
        has_off = False
        for box, items in (
            ("answer.spans", a["spans"]),
            ("answer.plausible_spans", a["plausible_spans"]),
            ("evidence", o["evidence"]),
        ):
            for i, it in enumerate(items):
                s, e = it.get("start"), it.get("end")
                if box == "evidence" and s is None and e is None:
                    continue
                has_off = True
                if not (_is_int(s) and _is_int(e)):
                    r["qa.spans_match_doc"].append(
                        f"{where}: {box}[{i}] 오프셋이 정수가 아님 ({s!r}, {e!r})"
                    )
                elif text is None:
                    r["qa.spans_match_doc"].append(
                        f"{where}: {box}[{i}] 오프셋이 있는데 해결된 문서가 없음"
                    )
                elif not (0 <= s <= e <= len(text)):
                    r["qa.spans_match_doc"].append(
                        f"{where}: {box}[{i}] [{s}:{e}] 가 문서 길이 {len(text)} 밖"
                    )
                elif text[s:e] != it.get("text"):
                    r["qa.spans_match_doc"].append(
                        f"{where}: {box}[{i}] text[{s}:{e}]={text[s:e]!r} ≠ {it.get('text')!r}"
                    )
        if has_off != (m["offset_method"] is not None):
            r["qa.spans_match_doc"].append(
                f"{where}: 오프셋 {'있음' if has_off else '없음'} ↔ offset_method={m['offset_method']!r}"
            )
        # 원천 식별 필드(pbench 요구)
        if qa_id_fields is not None:
            for f in qa_id_fields:
                if f.get("subset") not in ("all", m["subset"]):
                    continue
                k = f["field"]
                if k not in m["src"]:
                    r["qa.source_identity"].append(
                        f"{where}: metadata.src.{k} 없음(subset={m['subset']})"
                    )
                elif m["src"][k] is None and not f.get("nullable", False):
                    r["qa.source_identity"].append(
                        f"{where}: metadata.src.{k} 가 null(nullable 아님)"
                    )
        # 지문 역할(mix 요구)
        if isinstance(doc, dict):
            role = (doc.get("metadata") or {}).get("doc_role")
            if mode == "embedded" and role != "qa_context":
                r["qa.embedded_context_role"].append(
                    f"{where}: embedded 인데 문서 doc_role={role!r}"
                )
            if mode == "ref" and role not in ("corpus", None):
                r["qa.embedded_context_role"].append(f"{where}: ref 인데 문서 doc_role={role!r}")
        if "qa.origin_review_shape" in r:
            r["qa.origin_review_shape"] += [f"{where}: {x}" for x in _origin_review_problems(o, en)]
        # id 규칙(types.toml 필드 규약)
        base = f"qa:{o['source']}:{m['src_item_id']}"
        if not (rid == base or re.fullmatch(re.escape(base) + r":(?:[2-9]|[1-9]\d+)", rid)):
            r["qa_record.id_rule"].append(f"{where}: id ≠ {base!r}(겹침 접미사 :N 포함)")
        if source is not None and o["source"] != source:
            r["qa_record.id_rule"].append(f"{where}: source {o['source']!r} ≠ 원천 키 {source!r}")
    if ids != sorted(ids):
        k = next(i for i in range(1, len(ids)) if ids[i - 1] > ids[i])
        r["qa_record.order_by_id"].append(
            f"순서가 id 코드포인트 오름차순이 아님(첫 어긋남 {ids[k - 1]!r} > {ids[k]!r})"
        )
    return r


def check_qa_jsonl(
    art: Path,
    types_toml: Path,
    *,
    text_art: Path | None,
    qa_id_fields: list[dict[str, Any]] | None = None,
    source: str | None = None,
) -> dict[str, list[str]]:
    """산출물 디렉터리 전체. text_art = manifest parents 의 role text 산출물(없으면 None)."""
    spec = load_spec(types_toml)
    layout: list[str] = []
    parse: list[str] = []
    shards = A.layout_shards(art, "records", layout, allow_empty=True)
    recs = [o for _, _, o in A.records_of(shards, parse)]
    docs = {d["id"]: d for d in A.read_documents(text_art)} if text_art is not None else None
    return {
        "layout.records_shards": layout,
        "jsonl.parse_utf8": parse,
        **check_qa_records(recs, spec, docs=docs, qa_id_fields=qa_id_fields, source=source),
    }
