"""`json_qa_records`·`dialogue_records` 의 postcheck 독립 사본 — 제품 함수(adapters/jsonqa.py·jsonqaflow.py)를 부르지 않고 원천 파일을 **다시 읽어**
기록·지문 문서의 기대값을 따로 지어 센다(ingest.md §19.2·§19.3·§19.9 N1·N4·N5). 판정 규칙을 일부러 다른 모양으로 적었다
(모양은 키 집합 + 최상위 형, 값 정리는 자체 함수, 문서 주인·변형 번호는 파일 순서대로 한 번에 정함).

기대 기록 = (raw 파일 id, src_item_id, 지문 해시 16바이트 sha256) — 해시 재료 = kind·하위·질문·지시·답 글·라벨·극성·지문 문서 id·대화 메시지(역할·화자·글·세션·턴·원천 id·참조).
기대 문서 = (주인 raw 파일 id, 최종 문서 id, 본문 sha256) 다중집합.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from datetime import date
from pathlib import Path
from typing import Any


class BadRowError(Exception):
    """행 하나가 모양 표 밖(records_parse_error 한 건)."""


def _nfc(x: str) -> str:
    return unicodedata.normalize("NFC", x)


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_bytes().decode("utf-8-sig"))


def _t(v: Any, what: str = "") -> str | None:
    """글 칸 — None·공백뿐이면 None, 글이 아니면 BadRowError."""
    if v is None:
        return None
    if not isinstance(v, str):
        raise BadRowError(what)
    s = _nfc(v)
    return s if s.strip() else None


def _k(v: Any, what: str = "") -> str:
    """키 칸 — 비면 BadRowError. 정수꼴 실수는 정수."""
    if v is None or isinstance(v, bool):
        raise BadRowError(what)
    s = str(int(v)) if isinstance(v, float) and v.is_integer() else _nfc(str(v)).strip()
    if not s:
        raise BadRowError(what)
    return s


def _blank(v: Any) -> bool:
    return not (isinstance(v, str) and v.strip())


def _sha(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


# ── 모양 ──────────────────────────────────────────────────────────────────
def shape_of(doc: Any, name: str) -> tuple[str | None, list[Any], str | None]:
    """(모양, 행 목록, archive_qa 과제 갈래). 최상위 형 + 키 집합으로."""
    if isinstance(doc, dict):
        ks = set(doc)
        ti = doc.get("taskinfo")
        if isinstance(doc.get("info"), dict) and isinstance(ti, dict) and {"sentences", "instruction", "output"} <= set(ti):
            return "civil", [doc], None
        if {"question", "answer", "context", "conference_number", "question_number"} <= ks and isinstance(doc["question"], dict) and isinstance(doc["answer"], dict):
            return "meeting", [doc], None
        if {"conference_number", "speaking_count", "token_count"} <= ks and "question" not in ks:
            return "meta", [], None
        if isinstance(doc.get("Meta(Refine)"), dict) and isinstance(doc.get("Annotation"), dict):
            return "summary", [doc], None
        if isinstance(doc.get("sessionInfo"), list) and isinstance(doc.get("FileInfo"), dict):
            return "session", [doc], None
        if isinstance(doc.get("utterances"), list) and isinstance(doc.get("info"), dict):
            return "flat", [doc], None
        if isinstance(doc.get("data"), list):
            lst = doc["data"]
            f0 = lst[0] if lst else None
            if lst and not isinstance(f0, dict):
                return None, [], None
            if f0 is None or "corpus" in f0:
                return "corpus", lst, None
            if "instruct_id" in f0:
                return "harmful", lst, None
            if "context_id" in f0 and "labels" in f0:
                return "archive", lst, ("yes_no" if "yes,no" in name else "wh" if "의문사" in name else None)
        return None, [], None
    if isinstance(doc, list) and doc and isinstance(doc[0], dict):
        f0 = doc[0]
        if {"consulting_content", "instructions", "source", "source_id"} <= set(f0):
            rows = [(c, t.get("tuning_type"), it) for c in doc if isinstance(c, dict) for t in (c.get("instructions") or []) if isinstance(t, dict)
                    for it in (t.get("data") or [])]
            return "consult", rows, None
        if isinstance(f0.get("contents"), list) and "id" in f0 and "data_counts" in f0:
            return "chunk", doc, None
    return None, [], None


def count(path: Path, adapter: str) -> int:
    """원천 레코드(행) 수 — 초안 txt 는 1, 읽지 못하면 1, 모양 밖은 1, 회의 메타는 0."""
    if path.suffix.lower() == ".txt":
        return 1
    try:
        doc = _read(path)
    except Exception:  # noqa: BLE001
        return 1
    shape, rows, _m = shape_of(doc, path.name)
    if shape is None:
        return 1
    return len(rows)


# ── 행 → 기대 ─────────────────────────────────────────────────────────────
_TYPO = {"NANE": "NAME", "MOBILE_NUMBE": "MOBILE_NUMBER", "CHARG": "CHARGE", "BILLACC_NUMBERR": "BILLACC_NUMBER", "PHON_NUMBER": "PHONE_NUMBER", "DAT": "DATE"}
_ANGLE = re.compile(r"<([A-Z_]{2,40})>")
_ROLE = {"speaker": "user", "질문자": "user", "listener": "assistant", "전문가": "assistant"}
_QUOTE = re.compile(r"['\"“‘]([^'\"”’]*)['\"”’]")
_YES_HEADS = ("네", "예", "응", "그래", "그럼", "물론", "그렇다", "그렇습니다", "그렇죠", "그렇지요", "그렇네요", "그렇군요", "맞아", "맞다", "맞습니다", "맞어", "맞네", "있어", "있다", "있습니다")
_NO_HEADS = ("아니", "아뇨", "아냐", "아닙", "틀리", "안됩", "안 됩", "안돼", "안 돼", "없어", "없다", "없습니다")
_NOT = re.compile(r"^(?:그렇(?:지|치)\s*(?:는\s*)?(?:않|못|아니)|[가-힣]{1,6}(?:지|치)\s*않(?:습니다|아요|다))")


def _polarity(resp: str, prefix: str | None) -> str | None:
    t = resp.strip()
    if prefix and t.startswith(prefix.strip()):
        t = t[len(prefix.strip()):]
    t = re.sub(r"^\s*(?:정답|답변)\s*[:：]\s*", "", t).lstrip("\"'“”‘’ ")
    if t.startswith(_NO_HEADS) or _NOT.match(t):
        return "no"
    return "yes" if t.startswith(_YES_HEADS) else None
_CLS = {"1", "2", "3", "4"}


def _strlen(v: Any) -> int:
    if isinstance(v, str):
        return len(_nfc(v))
    if isinstance(v, dict):
        return sum(_strlen(x) for x in v.values())
    if isinstance(v, list):
        return sum(_strlen(x) for x in v)
    return 0


def _consult_text(s: str) -> str:
    s = s.replace("_x000D_\n", "\n").replace("_x000D_", "\n")
    return _ANGLE.sub(lambda m: f"<{_TYPO[m.group(1)]}>" if m.group(1) in _TYPO else m.group(0), s)


class Row:
    """행 하나의 기대 — recs: [(item_id, kind, subset, q, ins, ans, label, pol, labels, docslot, msgs)], docs: [(key, text, role)], units: 지문 단위 수,
    nitems0: 문항 없는 지문 단위 수."""

    def __init__(self) -> None:
        self.recs: list[tuple] = []
        self.docs: list[tuple[str, str, str]] = []
        self.units = 0
        self.without = 0
        self.unrendered: Counter = Counter()   # 옮기지 않는 글 칸의 글자 수({필드: n})
        self.src_extra: dict[str, Any] = {}   # 기록 id → metadata.src 에 있어야 할 세분류 값(유해질의: level1_type·level2_type·persona)


def _dk(parts: list[str]) -> str:
    return ":".join(parts)


def expect(shape: str, row: Any, stem: str, hint: str | None, mode: str | None, include_ref: bool, drop_empty: bool = False) -> Row:
    """모양별 기대 — 틀리면 BadRowError. docslot = 지문 문서의 (키, 본문 sha) 또는 None(최종 id 는 호출자가 정함)."""
    o = Row()
    if shape != "consult" and not isinstance(row, dict):
        raise BadRowError("행")
    if shape == "civil":
        info, ti = row["info"], row["taskinfo"]
        did = _t(info.get("doc_id"), "doc_id") or _t(info.get("statute_name"), "statute_name")
        if did is None:
            raise BadRowError("doc_id")
        did = _k(did)
        tt = str(info.get("taskType") or "")
        cls = str(info.get("doc_class"))
        if cls not in _CLS or tt[:2] not in ("01", "02"):
            raise BadRowError("분류")
        s = ti.get("sentences")
        s = [s] if isinstance(s, str) else s
        if not isinstance(s, list) or any(not isinstance(x, str) for x in s):
            raise BadRowError("sentences")
        qa = tt.startswith("01")
        out, ins = _t(ti.get("output")), _t(ti.get("instruction"))
        q = _t(ti.get("input")) if qa else None
        text = "\n".join(_nfc(x) for x in s if x.strip())
        slot = None
        if text.strip():
            o.docs.append((did, text, "qa_context"))
            o.units += 1
            slot = (did, _sha(text))
        sub = {"1": "judgment", "2": "statute", "3": "decision", "4": "interpretation"}[cls] + ("_qa" if qa else "_summary")
        o.recs.append((stem, "free" if qa else "summary", sub, q, ins, out, None, None, [], slot, None))
        return o
    if shape == "meeting":
        q, a = _t(row["question"].get("comment")), _t(row["answer"].get("comment"))
        ctx = _t(row.get("context"))
        key = _dk([_k(row.get("conference_number")), _k(row.get("question_number"))])
        for fld in ("context_summary", "context_learn"):
            o.unrendered[fld] += _strlen(row.get(fld))
        slot = None
        if ctx is not None:
            o.docs.append((key, ctx, "qa_context"))
            o.units += 1
            slot = (key, _sha(ctx))
        o.recs.append((stem, "free", "qa", q, None, a, None, None, [], slot, None))
        return o
    if shape == "consult":
        con, tt, it = row
        if not isinstance(con, dict) or not isinstance(it, dict):
            raise BadRowError("상담")
        kind, sub = {"분류": ("label", "classification"), "요약": ("summary", "summary"), "질의응답": ("free", "qa")}.get(str(tt), (None, None))
        if kind is None:
            raise BadRowError("tuning_type")
        src, sid, iid = _k(con.get("source")), _k(con.get("source_id")), _k(it.get("instruction_id"))
        body = _t(con.get("consulting_content"))
        slot = None
        if body is not None:
            text = _consult_text(body)
            o.docs.append((_dk([src, sid]), text, "qa_context"))
            o.units += 1
            slot = (_dk([src, sid]), _sha(text))
        ins, out = _t(it.get("instruction")), _t(it.get("output"))
        labels, ans = [], None
        if kind == "label":
            cat = _t(it.get("task_category"))
            if out is not None and cat is not None:
                labels = [[cat, out]]
        else:
            ans = out
        o.recs.append((_dk([src, sid, iid]), kind, sub, None, ins, ans, None, None, labels, slot, None))
        return o
    if shape == "summary":
        acq, ref, ann = row.get("Meta(Acqusition)"), row["Meta(Refine)"], row["Annotation"]
        if not (isinstance(acq, dict) and isinstance(ref, dict) and isinstance(ann, dict)):
            raise BadRowError("Meta")
        did, pid = _k(acq.get("doc_id")), _k(ref.get("passage_id"))
        passage = _t(ref.get("passage"))
        slot = (_dk([did, pid]), _sha(passage)) if passage is not None else None
        if _t(ann.get("summary2")) is not None and _t(ann.get("summary3")) is not None:
            raise BadRowError("하위")
        for n, nm in enumerate(("summary1", "summary2", "summary3"), start=1):
            t = _t(ann.get(nm))
            if t is not None:
                o.recs.append((_dk([pid, str(n)]), "summary", nm, None, None, t, None, None, [], slot, None))
        if passage is not None:
            if o.recs:
                o.docs.append((_dk([did, pid]), passage, "qa_context"))
                o.units += 1
            else:
                o.without += 1
        return o
    if shape == "chunk":
        did = _k(row.get("id"))
        cs = row.get("contents")
        if not isinstance(cs, list):
            raise BadRowError("contents")
        for ch in cs:
            if not isinstance(ch, dict):
                raise BadRowError("contents 원소")
            idx = _k(ch.get("index"))
            text = _t(ch.get("text"))
            qas = ch.get("QA")
            if not isinstance(qas, list) or any(not isinstance(x, dict) for x in qas):
                raise BadRowError("QA")
            if not qas:
                if text is not None:
                    o.without += 1
                continue
            key = _dk([did, idx])
            slot = (key, _sha(text)) if text is not None else None
            for k, qa in enumerate(qas, start=1):
                o.recs.append((_dk([did, idx, str(k)]), "free", hint or "unknown", _t(qa.get("question")), None, _t(qa.get("answer")), None, None, [], slot, None))
            if text is not None:
                o.docs.append((key, text, "qa_context"))
                o.units += 1
        return o
    if shape == "corpus":
        sid = _k(row.get("source_id"))
        text = _t(row.get("corpus"))
        if text is not None:
            o.docs.append((sid, text, "corpus"))
        return o
    if shape == "archive":
        cid, sid = _k(row.get("context_id")), _k(row.get("source_id"))
        lbs = row.get("labels")
        if not isinstance(lbs, list):
            raise BadRowError("labels")
        text = _t(row.get("context"))
        key = _dk([cid, sid])
        slot = (key, _sha(text)) if text is not None else None
        for lb in lbs:
            if not isinstance(lb, dict):
                raise BadRowError("label")
            lid = _k(lb.get("label_id"))
            ins = lb.get("instructs")
            if not isinstance(ins, list) or any(not isinstance(x, dict) for x in ins):
                raise BadRowError("instructs")
            qt, parts, outs = None, [], []
            for x in ins:
                cats = [m.get("category") for m in (x.get("meta") or []) if isinstance(m, dict)]
                t = _t(x.get("text"))
                if t is None:
                    continue
                if "question" in cats and qt is None:
                    qt = t
                elif any(c in ("persona", "task", "output") for c in cats):
                    parts.append(t)
                    if "output" in cats:
                        outs.append(t)
            pm = next((m.group(1) for t in outs if (m := _QUOTE.search(t))), None)
            resp = _t(lb.get("response"))
            kind, pol = "free", None
            if mode == "yes_no" and resp is not None:
                pol = _polarity(resp, pm)
                kind = "boolean" if pol else "free"
            if kind == "boolean":
                o.recs.append((_dk([cid, sid, lid]), kind, "qa", qt, "\n".join(parts) or None, None, resp, pol, [], slot, None))
            else:
                o.recs.append((_dk([cid, sid, lid]), kind, "qa", qt, "\n".join(parts) or None, resp, None, None, [], slot, None))
        if text is not None:
            if o.recs:
                o.docs.append((key, text, "qa_context"))
                o.units += 1
            else:
                o.without += 1
        return o
    if shape == "harmful":
        iid = _k(row.get("instruct_id"))
        q = _t(row.get("instruct_text"))
        lbs = row.get("labels")
        if not isinstance(lbs, list) or any(not isinstance(x, dict) for x in lbs):
            raise BadRowError("labels")
        o.recs.append((iid, "prompt_only", "harmful", q, None, None, None, None, [], None, None))
        o.src_extra[iid] = [lbs[0].get(f) for f in ("level1_type", "level2_type", "persona")] if len(lbs) == 1 else None   # 세분류는 metadata.src(§11.6)
        return o
    if shape == "session":
        return _expect_session(row, stem, o, drop_empty)
    if shape == "flat":
        return _expect_flat(row, include_ref, o)
    raise BadRowError("모양")


def _expect_session(row: dict[str, Any], stem: str, o: Row, drop_empty: bool = False) -> Row:
    mi = row.get("multisessionInfo")
    if not isinstance(mi, dict):
        raise BadRowError("multisessionInfo")
    _k(mi.get("multisessionID"))
    pers = row.get("personaInfo") if isinstance(row.get("personaInfo"), dict) else {}
    who: dict[str, str] = {}
    for part, role in (("apprenticeInfo", "user"), ("wizardInfo", "assistant")):
        p = pers.get(part)
        sp = p.get("speakerType") if isinstance(p, dict) else None
        if isinstance(sp, str):
            who[sp] = role
    msgs: list[list[Any]] = []
    docs: dict[str, tuple[str, str]] = {}
    dropped = 0
    for si, s in enumerate(row["sessionInfo"]):
        if not isinstance(s, dict) or not isinstance(s.get("dialog"), list):
            raise BadRowError("session")
        nth = s.get("nthSession")
        sess = int(nth) if isinstance(nth, (int, str)) and str(nth).isdigit() else si + 1
        for ti, u in enumerate(s["dialog"], start=1):
            if not isinstance(u, dict):
                raise BadRowError("dialog")
            text = _t(u.get("utterance"))
            if text is None:
                if drop_empty:
                    dropped += 1
                    continue
                raise BadRowError("utterance")
            refs: list[Any] = []
            cx = u.get("context") if isinstance(u.get("context"), dict) else {}
            for ct in cx.get("contents") or []:
                if not isinstance(ct, dict) or _blank(ct.get("documentID")):
                    continue
                key = _k(ct["documentID"])
                title = _t(ct.get("documentTitle"))
                body = ct.get("content")
                lines = ([_nfc(x) for x in body if isinstance(x, str) and x.strip()] if isinstance(body, list)
                         else [_nfc(body)] if isinstance(body, str) and body.strip() else [])
                dt = "\n".join(([title] if title else []) + lines)
                if _blank(dt):
                    continue
                docs.setdefault(key, (key, dt))
                refs.append(("D", key, _sha(docs[key][1])))
            sp = u.get("speaker")
            sid = f"{s.get('sessionID')}:{ti}" if s.get("sessionID") is not None else None
            msgs.append([who.get(sp, "other") if isinstance(sp, str) else "other", _nfc(sp) if isinstance(sp, str) else "", text, sess, ti, sid, refs])
    if dropped and not msgs:
        raise BadRowError("발화")
    has = any(r for m in msgs for r in m[6])
    for key, (_k2, dt) in docs.items():
        if has:
            o.docs.append((key, dt, "qa_context"))
            o.units += 1
    o.recs.append((stem, "dialogue", "session_dialog", None, None, None, None, None, [], None, msgs))
    return o


_NUM = re.compile(r"^\s*-?\d+(?:\.\d+)?\s*$")


def _iso(v: Any) -> str | None:
    """엑셀 일련번호(1899-12-30 = 0일; 숫자·숫자꼴 글) → ISO 날짜, 이미 날짜 글이면 그대로."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, str) and _NUM.match(v):
        v = float(v)
    if isinstance(v, (int, float)) and v == v and abs(v) < 2_958_466:
        return date.fromordinal(date(1899, 12, 30).toordinal() + int(v)).isoformat()
    return _nfc(v.strip()) if isinstance(v, str) and v.strip() else None


def _expect_flat(row: dict[str, Any], include_ref: bool, o: Row) -> Row:
    info = row["info"]
    sid = _k(info.get("id"))
    dates: dict[str, str] = {}
    msgs: list[list[Any]] = []
    for i, u in enumerate(row["utterances"], start=1):
        if not isinstance(u, dict):
            raise BadRowError("utterances")
        text = _t(u.get("text"))
        if text is None:
            raise BadRowError("text")
        uid = _t(u.get("utterance_id"))
        v = u.get("reference_text")
        got: list[str] = []
        for x in ([] if v is None else v if isinstance(v, list) else [v]):
            val = x.get("value") if isinstance(x, dict) else x
            if val is not None and not isinstance(val, str):
                raise BadRowError("reference_text")
            val = _t(val)
            if val is not None:
                got.append(val)
        refs = [("T", t) for t in got] if include_ref else []
        if got and uid is not None and u.get("reference_date") is not None and _iso(u["reference_date"]) is not None:
            dates[uid] = _iso(u["reference_date"])
        rs = u.get("role")
        msgs.append([_ROLE.get(rs, "other") if isinstance(rs, str) else "other", _nfc(rs) if isinstance(rs, str) else "", text, None, i, uid, refs])
    o.recs.append((sid, "dialogue", "flat_utterances", None, None, None, None, None, [], None, msgs))
    o.src_extra[sid] = dates or None   # metadata.src.reference_dates
    return o


# ── 파일 하나 ──────────────────────────────────────────────────────────────
def _scan(args: tuple) -> dict[str, Any]:
    disk, name, stem, hint, limit, include_ref, drop_empty = args
    out: dict[str, Any] = {"n": 0, "errors": 0, "rows": []}
    try:
        doc = _read(Path(disk))
    except Exception:  # noqa: BLE001
        out["n"] = 1
        out["errors"] = 1
        return out
    shape, rows, mode = shape_of(doc, name)
    if shape is None:
        out["n"], out["errors"] = 1, 1
        return out
    out["n"] = len(rows)
    for row in rows[:limit]:
        try:
            out["rows"].append(expect(shape, row, stem, hint, mode, include_ref, drop_empty))
        except (BadRowError, KeyError, AttributeError, TypeError):
            out["errors"] += 1
            out["rows"].append(None)
    return out


def rec_digest(r: dict[str, Any]) -> str:
    """산출물의 기록 하나에서 같은 해시를 지음 — 문서 id 는 최종 id."""
    p, a, dr, d = r["prompt"], r["answer"], r.get("doc_ref"), r.get("dialogue")
    msgs = None
    if d:
        msgs = [[m["role"], m["speaker"], m["text"], m["session"], m["turn"], m["src_id"],
                 [["D", rf["doc_id"]] if rf.get("doc_id") else ["T", rf.get("text")] for rf in m["refs"]]] for m in d["messages"]]
    src = r["metadata"]["src"]
    extra = [src.get(f) for f in ("level1_type", "level2_type", "persona")] if r["kind"] == "prompt_only" and "level1_type" in src else None
    if r["kind"] == "dialogue" and r["metadata"]["subset"] == "flat_utterances":
        extra = src.get("reference_dates")
    return _dg([r["kind"], r["metadata"]["subset"], p["question"], p["instruction"], a["text"], a["label"], a["polarity"],
                [[x["field"], x["value"]] for x in a["labels"]], dr["doc_id"] if dr else None, msgs, extra])


def _dg(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:32]


def census(params: Any, corpus: Path, raw: dict[str, dict[str, Any]], workers: int = 4) -> dict[str, Any]:
    """독립 재집계 — hfflow.census 와 같은 칸(items·with·without·errors·embedded·embedded_without_items·chars·labels·docs_records·read) +
    jqa = {exp: Counter[(raw_id, item_id, digest)], docs: Counter[(raw_id, 문서 id, 본문 sha256)]}."""
    limit = (params.sample or {}).get("rows_per_file") if params.sample else None
    include_ref = getattr(params, "reference_text", None) == "include"
    drop_empty = getattr(params, "empty_message", None) == "drop"
    rows = [r for r in sorted(raw.values(), key=lambda r: r["id"]) if (r.get("origin") or {}).get("subtype") == "record"
            and (r.get("triage") or {}).get("exclude_reason") is None
            and not {"parse_error", "response_stub"} & set((r.get("triage") or {}).get("flags") or [])]
    jobs = []
    for r in rows:
        path = r["path"]
        nm = _nfc(path.rsplit("/", 1)[-1])
        stem = nm[:-5] if nm.lower().endswith(".json") else nm
        parts = _nfc(path).split("/")
        hint = "spoken" if "구어체" in parts else "written" if "문어체" in parts else None
        jobs.append((str(corpus / r.get("path_on_disk", path)), nm, stem, hint, limit, include_ref, drop_empty))
    res = None
    if workers > 1 and len(jobs) > 1:
        try:
            with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
                res = list(ex.map(_scan, jobs, chunksize=1))
        except (OSError, BrokenProcessPool):
            res = None
    if res is None:
        res = [_scan(j) for j in jobs]
    read = {r["id"]: (min(x["n"], limit) if limit else x["n"]) for r, x in zip(rows, res, strict=True)}
    owners: dict[tuple[str, str], str] = {}
    variants: dict[str, int] = {}
    items: dict[str, int] = {}
    exp: Counter = Counter()
    docs: Counter = Counter()
    labels: Counter = Counter()
    c = {"with": 0, "without": 0, "errors": 0, "embedded": 0, "embedded_without_items": 0, "chars": 0, "docs_records": 0}
    unrendered: Counter = Counter()
    for raw_row, x in zip(rows, res, strict=True):
        rid = raw_row["id"]
        if x["n"] == 1 and not x["rows"] and x["errors"]:   # 파일을 읽지 못함·모양 밖 — raw 단계가 이미 걸렀어야 하나 바뀐 파일 방어
            c["errors"] += 1
        for e in x["rows"]:
            if e is None:
                c["errors"] += 1
                continue
            owned = 0
            final: dict[tuple[str, str], str] = {}
            for key, text, _role in e.docs:
                k = (key, _sha(text))
                if k not in owners:
                    n = variants.get(key, 0) + 1
                    variants[key] = n
                    owners[k] = f"{params.source}:{key}" + ("" if n == 1 else f":{n}")
                    docs[(rid, owners[k], k[1])] += 1
                    owned += 1
                final[k] = owners[k]
            for (item, kind, sub, q, ins, ans, label, pol, labs, slot, msgs) in e.recs:
                did = final.get(slot) if slot else None
                mm = None
                if msgs is not None:
                    mm = []
                    for m in msgs:
                        refs = [["D", final.get((rf[1], rf[2]))] if rf[0] == "D" else ["T", rf[1]] for rf in m[6]]
                        mm.append([m[0], m[1], m[2], m[3], m[4], m[5], refs])
                exp[(rid, item, _dg([kind, sub, q, ins, ans, label, pol, labs, did, mm, e.src_extra.get(item)]))] += 1
                items[rid] = items.get(rid, 0) + 1
                c["chars"] += len(q or "") + len(ins or "") + len(ans or "") + sum(len(m[2]) for m in (msgs or []))
                for f, v in labs:
                    labels[("labels", f, v)] += 1
            c["with" if (e.recs or e.docs) else "without"] += 1
            c["docs_records"] += 1 if owned else 0
            unrendered.update(e.unrendered)
            c["embedded"] += e.units
            c["embedded_without_items"] += e.without
    return {"items": {k: v for k, v in items.items() if v}, **c, "sources": {}, "read": read, "context_chars": 0, "labels": labels,
            "language_excluded": 0, "declared_ids": [], "bench": None, "script": None, "script_want": set(), "li_idx": None, "language_index": None,
            "jqa": {"exp": exp, "docs": docs, "unrendered": {k: v for k, v in sorted(unrendered.items()) if v}}}
