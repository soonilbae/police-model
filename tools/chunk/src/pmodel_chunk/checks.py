# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·V·C)
"""chunk 시작 전 검사(precheck)·사후 검사(postcheck) — docs/design/generation-common.md §G2.4, 공통 §A5."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import chunking as K
from . import core as C
from . import dochead as DH
from . import prepview as V
from . import relgrade as RG
from ._vendor import manifest as M
from .mdsyntax import dialect_problems
from .meaning import MEASURES_MEANING
from .params import OUTDATED, ChunkParams

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
OUT_TYPE = "source_chunks"
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
_ID = re.compile(r"^(.+)#k([0-9a-f]{8})-(\d{5})$")
CHUNK_KEYS = {
    "rule",
    "rule_digest",
    "doc_id",
    "n",
    "start",
    "end",
    "sha256",
    "chars",
    "boundary",
    "short",
}
DIALECTS = ("md-v1", "raw")
DOC_ROLES = ("corpus", "qa_context")
ORIGIN_METHODS = (
    "human",
    "llm_permitted",
    "llm_prohibited",
    "rule",
    "template",
    "human_annotated",
    "unknown",
)


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


def validate(raw: dict[str, Any], command: str) -> tuple[ChunkParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    try:
        p = ChunkParams.model_validate(raw)
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            *f,
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            ),
        ]
    # 다른 명령의 키를 주면 거부(조용히 버리면 실행 열쇠·뜻이 갈라짐) — select 키는 split·sample 이, sample 전용 키는 select 가 받지 않음
    foreign = [k for k in FOREIGN.get(command, ()) if getattr(p, k) is not None]
    if foreign:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령은 이 키를 받지 않습니다: {', '.join(foreign)}",
            )
        )
        return None, f
    if command == "select":
        bad = select_param_problems(p)
        if bad:
            f += [F.Finding("params.schema", "param_invalid", x) for x in bad]
            return None, f
        return p, f
    need = (
        ["clean"]
        if command == "split"
        else ["chunks", "strata", "police_ministries", "chunks_per_stratum", "confirm_share"]
    )
    miss = [k for k in need if getattr(p, k) is None]
    if miss:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령에 필요한 키가 없습니다: {', '.join(miss)}",
            )
        )
        return None, f
    if p.max_chars < p.min_chars:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"max_chars({p.max_chars}) < min_chars({p.min_chars})",
            )
        )
        return None, f
    return p, f


#: 명령마다 받지 않는 키(주면 param_invalid — §G2.5). split 은 판 1 그대로(옛 키는 USED 가 정체성에서 뺌) — 새 select 키만 거부
SELECT_ONLY = ("relevance", "classes", "per_stratum", "shard_size", "shard_index", "exclude_sets")
FOREIGN: dict[str, tuple[str, ...]] = {
    "split": SELECT_ONLY,
    "sample": SELECT_ONLY,
    "select": ("clean", "marks", "police_ministries", "chunks_per_stratum", "confirm_share", "exclude_chunks"),
}  # fmt: skip
#: 꼴 ⓑ(샤드)와 함께 주면 param_invalid 인 거름 파라미터(§G2.5)
SHARD_FORBIDS = (
    "relevance",
    "classes",
    "per_stratum",
    "exclude_sets",
    "exclude_doc_kinds",
    "doc_head",
)


def is_shard(p: ChunkParams) -> bool:
    return p.shard_size is not None or p.shard_index is not None


def select_param_problems(p: ChunkParams) -> list[str]:
    """select 의 꼴 판정 — ⓐ 고르기(strata·relevance·classes 필수) · ⓑ 샤드(shard_size·shard_index 둘 다 · 거름 파라미터 없음)."""
    if p.chunks is None:
        return ["select 명령에 필요한 키가 없습니다: chunks"]
    if is_shard(p):
        if p.shard_size is None or p.shard_index is None:
            return ["select 샤드(꼴 ⓑ)는 shard_size 와 shard_index 를 둘 다 받습니다"]
        both = [k for k in SHARD_FORBIDS if getattr(p, k) is not None]
        if both:
            return [
                f"select 샤드(꼴 ⓑ)는 거름 파라미터를 함께 받지 않습니다(목록 값 그대로 — 다시 판정하지 않음): {', '.join(both)}"
            ]
        if len(p.chunks) != 1:
            return [
                f"select 샤드(꼴 ⓑ)의 입력은 select 목록 산출 하나입니다(받은 수 {len(p.chunks)})"
            ]
        return []
    miss = [k for k in ("strata", "relevance", "classes") if getattr(p, k) is None]
    if miss:
        return [f"select 명령(꼴 ⓐ 고르기)에 필요한 키가 없습니다: {', '.join(miss)}"]
    assert p.strata is not None and p.relevance is not None and p.classes is not None
    out = []
    names = set(p.relevance.classes)
    unknown = sorted({c for v in p.classes.values() for c in v} - names)
    if unknown:
        out.append(f"classes 의 등급 이름이 relevance.classes 에 없습니다: {unknown}")
    # 설계 범위 안의 결정: 층 이름 오타가 그 층을 조용히 0 으로 만들지 않게 — classes 의 층은 strata 의 층이어야 함
    # (strata 에 있고 classes 에 없는 층은 받음 — 그 층의 조각은 not_in_class: 파동 목록이 공용 층 표를 그대로 받는 꼴)
    stray = sorted(set(p.classes) - set(p.strata))
    if stray:
        out.append(f"classes 의 층 이름이 strata 에 없습니다: {stray}")
    return out


# ───────────────────────────── 입력 읽기 ─────────────────────────────


def load_split_inputs(p: ChunkParams, out: Path) -> tuple[F.Input, F.Input | None]:
    s = p.limit is not None
    assert p.clean is not None
    clean = F.load_input(
        out, "clean", p.clean.model_dump(), expect_type="clean_text_jsonl", consumer_is_sample=s
    )
    marks = None
    if p.marks is not None:
        marks = F.load_input(
            out, "marks", p.marks.model_dump(), expect_type="clean_marks", consumer_is_sample=s
        )
    return clean, marks


def load_sample_inputs(p: ChunkParams, out: Path) -> list[F.Input]:
    s = p.limit is not None
    assert p.chunks is not None
    return [
        F.load_input(
            out, f"chunks[{i}]", r.model_dump(), expect_type="source_chunks", consumer_is_sample=s
        )
        for i, r in enumerate(p.chunks)
    ]


def load_exclude_sets(p: ChunkParams, out: Path) -> list[F.Input]:
    """select 의 제어 입력 exclude_sets(§G2.5 — 선택 · 여럿 · 권리를 옮기지 않음 · 부모 아님). 없으면 []."""
    return [
        F.load_input(
            out,
            f"exclude_sets[{i}]",
            r.model_dump(),
            expect_type="source_chunks",
            consumer_is_sample=p.limit is not None,
        )
        for i, r in enumerate(p.exclude_sets or [])
    ]


def exclude_set_ids(p: ChunkParams, inps: list[F.Input]) -> frozenset[str] | None:
    """제외 조각 id 합집합 — 조각 id 만 읽음. 주지 않은 run 은 None."""
    if p.exclude_sets is None:
        return None
    ids: set[str] = set()
    for inp in inps:
        ids |= {str(r["id"]) for r in F.iter_shards(inp.dir / "documents")}
    return frozenset(ids)


def grader_of(p: ChunkParams) -> RG.Grader:
    assert p.relevance is not None
    return RG.Grader(p.relevance.model_dump(mode="json"))


def select_rows(p: ChunkParams, inputs: list[F.Input]) -> list[dict[str, Any]]:
    """select 입력 조각 전부(id 순 — 표본 실행 limit 앞)."""
    rows: list[dict[str, Any]] = []
    for inp in inputs:
        rows += list(F.iter_shards(inp.dir / "documents"))
    rows.sort(key=lambda r: r["id"])
    return rows


def run_select(
    p: ChunkParams, rows_in: list[dict[str, Any]], excl: list[F.Input]
) -> tuple[C.SelectResult, dict[str, Any] | None]:
    """select 계산(실행과 사후 검사가 같은 함수) — (결과, doc_head measure | None). rows_in 은 limit 앞의 입력 전부."""
    if is_shard(p):
        rows = rows_in[: p.limit] if p.limit is not None else rows_in
        assert p.shard_size is not None and p.shard_index is not None
        return C.shard_chunks(rows, seed=p.seed, size=p.shard_size, index=p.shard_index), None
    firsts = DH.first_chunks(rows_in) if p.doc_head else None
    rows = rows_in[: p.limit] if p.limit is not None else rows_in
    assert p.strata is not None and p.classes is not None
    res = C.select_chunks(
        rows,
        strata=p.strata,
        grade=grader_of(p).grade,
        classes=p.classes,
        per_stratum=p.per_stratum,
        seed=p.seed,
        exclude_ids=exclude_set_ids(p, excl),
        exclude_doc_kinds=exclude_kinds_of(p),
    )
    dh = None
    if firsts is not None:
        res.rows, dh = DH.attach(res.rows, firsts)
    return res, dh


def shard_input_problems(inp: F.Input, rows: list[dict[str, Any]]) -> list[str]:
    """꼴 ⓑ 입력 = select 목록 산출(chunks.json command select · 샤드 아님) · 조각 전부 select 칸(shard null)."""
    meta = chunks_meta(inp)
    if meta.get("command") != "select":
        return [
            f"입력 {inp.role}({inp.ref}) 은 select 목록 산출이 아닙니다(chunks.json command = {meta.get('command')!r})"
        ]
    if (meta.get("select") or {}).get("shard") is not None:
        return [
            f"입력 {inp.role}({inp.ref}) 은 이미 샤드입니다 — 샤드는 목록(꼴 ⓐ) 산출에서 냅니다"
        ]
    bad = [
        str(r["id"])
        for r in rows
        if not isinstance((r["metadata"].get("chunk") or {}).get("select"), dict)
        or r["metadata"]["chunk"]["select"].get("shard") is not None
    ]
    if bad:
        return [
            f"입력 {inp.role}({inp.ref}) 의 조각 {len(bad)}개에 select 칸이 없거나 이미 샤드 칸이 있습니다(예 {bad[:3]})"
        ]
    return []


def load_exclude_input(p: ChunkParams, out: Path) -> F.Input | None:
    """sample 의 제어 입력 exclude_chunks(§G2.3 ⑥ ⓐ — 선택 · 권리를 옮기지 않음 · 부모 아님). 없으면 None."""
    if p.exclude_chunks is None:
        return None
    return F.load_input(
        out,
        "exclude_chunks",
        p.exclude_chunks.model_dump(),
        expect_type="source_chunks",
        consumer_is_sample=p.limit is not None,
    )


def exclude_ids_of(inp: F.Input | None) -> frozenset[str] | None:
    """제외 조각 id 집합 — 조각 id 만 읽음(글을 산출로 흘리지 않음)."""
    if inp is None:
        return None
    return frozenset(str(r["id"]) for r in F.iter_shards(inp.dir / "documents"))


def exclude_kinds_of(p: ChunkParams) -> frozenset[str] | None:
    return frozenset(p.exclude_doc_kinds) if p.exclude_doc_kinds is not None else None


def split_docs_of(
    p: ChunkParams, out: Path, clean: F.Input, marks: F.Input | None
) -> Iterator[dict[str, Any]]:
    """학습 쪽 보기 문서(정제 판 2 는 marks 로 자른 글, 판 1 은 그대로)."""
    mk = V.Marks.read(marks.dir) if marks is not None else None
    V.require_marks(clean.manifest, mk, clean.content_id)
    if mk is None:
        yield from F.iter_shards(clean.dir / "documents")
    else:
        yield from V.documents(clean.dir, clean.content_id, mk, train=True)


def chunks_meta(inp: F.Input) -> dict[str, Any]:
    p = inp.dir / "chunks.json"
    return F.read_json(p) if p.is_file() else {}


# ───────────────────────────── precheck ─────────────────────────────


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw, command)
    if p is None:
        return f
    out = Path(out)
    inputs: list[F.Input] = []
    ex: F.Input | None = None
    exs: list[F.Input] = []
    try:
        if command == "split":
            clean, marks = load_split_inputs(p, out)
            inputs = [clean, *([marks] if marks else [])]
        else:
            inputs = load_sample_inputs(p, out)
            if command == "sample":
                ex = load_exclude_input(p, out)
            else:
                exs = load_exclude_sets(p, out)
    except F.Fail as e:
        return f + e.findings
    if command == "split":
        try:
            clean, marks = load_split_inputs(p, out)
            it = split_docs_of(p, out, clean, marks)
            next(
                it, None
            )  # 첫 문서까지 읽어 marks·샤드가 해석되는지(경계 재검사 — 전수는 정제 쪽 몫)
        except ValueError as e:
            item = "inputs.marks_required" if "marks." in str(e) else "inputs.boundary_recheck"
            f.append(F.Finding(item, "input_invalid", str(e)))
        except (OSError, KeyError, TypeError) as e:
            f.append(
                F.Finding("inputs.boundary_recheck", "input_invalid", f"{type(e).__name__}: {e}")
            )
    elif command == "select" and is_shard(p):
        # 꼴 ⓑ — 입력 목록 전수(조각마다 select 칸 · shard null) · 샤드 번호가 샤드 수 안
        rows = select_rows(p, inputs)
        for why in shard_input_problems(inputs[0], rows):
            f.append(F.Finding("inputs.boundary_recheck", "input_invalid", why))
        n = len(rows) if p.limit is None else min(p.limit, len(rows))
        assert p.shard_size is not None and p.shard_index is not None
        of = C.shard_of(n, p.shard_size)
        if p.shard_index >= of:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    f"shard_out_of_range: shard_index {p.shard_index} ≥ 샤드 수 {of}(목록 {n} 조각 ÷ shard_size {p.shard_size} 올림)",
                )
            )
    else:
        digests: dict[str, str] = {}
        for inp in inputs:
            meta = chunks_meta(inp)
            if meta.get("command") != "split":
                f.append(
                    F.Finding(
                        "inputs.boundary_recheck",
                        "input_invalid",
                        f"입력 {inp.role}({inp.ref}) 은 split 이 낸 조각이 아닙니다(chunks.json command = {meta.get('command')!r})",
                    )
                )
                continue
            digests[inp.ref] = str(meta.get("rule_digest"))
        if len(set(digests.values())) > 1:
            f.append(
                F.Finding(
                    "inputs.same_rule_digest",
                    "input_invalid",
                    f"입력 조각 산출물들의 규칙 지문이 서로 다릅니다: {dict(sorted(digests.items()))}",
                )
            )
    ctrl = [ex.content_id] if command == "sample" and ex is not None else []
    ctrl += [x.content_id for x in exs]
    for why in F.revoked_problems(out, [i.content_id for i in inputs] + ctrl):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in inputs:
        if inp.role.startswith("marks"):
            continue
        why = F.rights_action_problem(inp, "train")
        if why:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ───────────────────────────── postcheck ─────────────────────────────


def _doc_rows(d: Path) -> Iterator[tuple[str, int, dict[str, Any]]]:
    for p in F.shard_paths(d / "documents"):
        for i, line in F.read_lines(p):
            yield p.name, i, json.loads(line)


def text_checks(d: Path, tolerate: frozenset[str] | set[str] = frozenset()) -> list[F.Finding]:
    """is_a text_jsonl 의 postcheck(layout.documents_shards … dialect.md_v1_syntax). tolerate = 입력(학습 쪽 보기)이 이미 방언 위반이라 조각이 물려받은 조각 id —
    이 도구가 새로 만든 위반만 실패로 치고, 물려받은 것은 measure chunk.counts.dialect_flagged 로 셈(데이터 결함이 파이프라인을 세우지 않게)."""
    f: list[F.Finding] = []
    docs = d / "documents"
    names = sorted(x.name for x in docs.iterdir()) if docs.is_dir() else []
    idx = []
    for n in names:
        m = _SHARD.match(n)
        if not m:
            f.append(
                _f(
                    "layout.documents_shards",
                    f"documents/{n}: shard_NNNNNN.jsonl.zst 꼴이 아닙니다",
                )
            )
        else:
            idx.append(int(m.group(1)))
    if idx != list(range(len(idx))):
        f.append(_f("layout.documents_shards", f"샤드 번호가 0 부터 연속이 아닙니다: {idx[:10]}"))
    prev: str | None = None
    seen: set[str] = set()
    dialect_bad = 0
    for sh in F.shard_paths(docs):
        try:
            lines = list(F.read_lines(sh))
        except Exception as e:  # noqa: BLE001
            f.append(
                _f("jsonl.parse_utf8", f"documents/{sh.name}: 읽지 못함 — {type(e).__name__}: {e}")
            )
            continue
        for i, line in lines:
            where = f"documents/{sh.name}:{i}"
            try:
                r = json.loads(line)
            except ValueError as e:
                f.append(_f("jsonl.parse_utf8", f"{where}: {e}"))
                continue
            rid, text, src, meta = r.get("id"), r.get("text"), r.get("source"), r.get("metadata")
            if not (
                isinstance(rid, str)
                and rid
                and isinstance(text, str)
                and isinstance(src, str)
                and src
                and isinstance(meta, dict)
            ):
                f.append(
                    _f("record.required_fields", f"{where}: id·text·source·metadata 꼴이 아닙니다")
                )
                continue
            if rid in seen:
                f.append(_f("record.id_unique", f"{where}: id {rid!r} 가 중복입니다"))
            seen.add(rid)
            if prev is not None and not prev < rid:
                f.append(_f("record.order_by_id", f"{where}: 순서 어긋남 {prev!r} 다음 {rid!r}"))
            prev = rid
            if not _all_nfc(r):
                f.append(_f("text.nfc", f"{where}: NFC 가 아닌 글이 있습니다"))
            if not text.strip():
                f.append(_f("text.nonempty", f"{where}: text 가 비었습니다"))
            rd = meta.get("render")
            if not (
                isinstance(rd, dict)
                and rd.get("dialect") in DIALECTS
                and isinstance(rd.get("renderer"), str)
                and isinstance(rd.get("version"), str)
            ):
                f.append(_f("metadata.render", f"{where}: metadata.render 꼴이 아닙니다: {rd!r}"))
            role = meta.get("doc_role")
            if role is not None and role not in DOC_ROLES:
                f.append(_f("metadata.doc_role_enum", f"{where}: doc_role {role!r}"))
            om, omodel = meta.get("origin_method"), meta.get("origin_model")
            if om is not None and om not in ORIGIN_METHODS:
                f.append(_f("metadata.origin_if_present", f"{where}: origin_method {om!r}"))
            if om is None and omodel is not None:
                f.append(
                    _f("metadata.origin_if_present", f"{where}: origin_method 없이 origin_model")
                )
            if (rd or {}).get("dialect") == "md-v1" and dialect_bad < 5 and rid not in tolerate:
                probs = dialect_problems(text)
                if probs:
                    dialect_bad += 1
                    f.append(_f("dialect.md_v1_syntax", f"{where}: {probs[0]}"))
    return f


def _all_nfc(node: Any) -> bool:
    if isinstance(node, str):
        return unicodedata.is_normalized("NFC", node)
    if isinstance(node, dict):
        return all(_all_nfc(k) and _all_nfc(v) for k, v in node.items())
    if isinstance(node, list):
        return all(_all_nfc(x) for x in node)
    return True


def chunk_fields(
    rows: list[dict[str, Any]], meta: dict[str, Any], doc_head: bool | None = False
) -> list[F.Finding]:
    """doc_head(§35.32 ② — sample·select 꼴 ⓐ + 파라미터 doc_head 를 준 run): md 렌더 조각에만 metadata.doc_head{rule, title, authors, basis} ·
    그 밖 run·조각은 칸 없음. doc_head = None(select 꼴 ⓑ 샤드) 은 있고 없음을 보지 않고 꼴만 봄(목록 조각 바이트 그대로 — chunk.lineage 가 대조).
    select(§G2.5): metadata.chunk.select 는 chunks.json command = select 일 때만 · pilot 과 함께 있으면 실패 · 꼴 {rule, stratum, class, shard}."""
    f: list[F.Finding] = []
    is_sample = meta.get("command") == "sample"
    is_select = meta.get("command") == "select"
    head_shard = (meta.get("select") or {}).get("shard") if is_select else None
    digest = meta.get("rule_digest")
    for r in rows:
        m = r["metadata"]
        c = m.get("chunk")
        if not isinstance(c, dict):
            f.append(_f("chunk.fields", f"{r['id']}: metadata.chunk 가 없습니다"))
            continue
        extra = set(c) - CHUNK_KEYS - {"pilot", "select"}
        miss = CHUNK_KEYS - set(c)
        if extra or miss:
            f.append(
                _f(
                    "chunk.fields",
                    f"{r['id']}: chunk 키 어긋남 — 없음 {sorted(miss)} 더 있음 {sorted(extra)}",
                )
            )
            continue
        mm = _ID.match(r["id"])
        if not mm or (mm.group(1), mm.group(2), int(mm.group(3))) != (
            c["doc_id"],
            c["rule_digest"],
            c["n"],
        ):
            f.append(_f("chunk.fields", f"{r['id']}: id 가 doc_id·rule_digest·n 과 맞지 않습니다"))
        if c["boundary"] not in K.BOUNDARIES:
            f.append(_f("chunk.fields", f"{r['id']}: boundary {c['boundary']!r}"))
        if m.get("source_doc_id") != c["doc_id"]:
            f.append(_f("chunk.fields", f"{r['id']}: source_doc_id ≠ chunk.doc_id"))
        if c["sha256"] != C.sha256_text(r["text"]) or c["chars"] != len(r["text"]):
            f.append(_f("chunk.fields", f"{r['id']}: sha256·chars 가 글과 맞지 않습니다"))
        if digest and c["rule_digest"] != digest:
            f.append(_f("chunk.fields", f"{r['id']}: rule_digest 가 chunks.json 과 다릅니다"))
        pilot = c.get("pilot")
        if is_sample != (pilot is not None):
            f.append(_f("chunk.fields", f"{r['id']}: pilot 은 sample 산출에만 있어야 합니다"))
        elif pilot is not None and not (
            isinstance(pilot, dict)
            and set(pilot) == {"stratum", "split"}
            and pilot["split"] in ("opt", "confirm")
        ):
            f.append(_f("chunk.fields", f"{r['id']}: pilot 꼴 {pilot!r}"))
        sel = c.get("select")
        if is_select != (sel is not None):
            f.append(
                _f(
                    "chunk.fields",
                    f"{r['id']}: select 는 select 산출에만 있어야 합니다(pilot 과 배타)",
                )
            )
        elif sel is not None:
            why = select_field_problem(sel, head_shard)
            if why:
                f.append(_f("chunk.fields", f"{r['id']}: select 꼴 — {why}: {sel!r}"))
        dh = m.get("doc_head")
        want = (is_sample or is_select) and doc_head and DH.is_md(r)
        if doc_head is None:
            want = dh is not None
        if want != (dh is not None):
            f.append(
                _f(
                    "chunk.fields",
                    f"{r['id']}: doc_head 는 sample + doc_head 파라미터를 준 run 의 md 렌더 조각에만 있어야 합니다",
                )
            )
        elif dh is not None and not (
            isinstance(dh, dict)
            and set(dh) == {"rule", "title", "authors", "basis"}
            and dh["rule"] == DH.RULE
            and dh["basis"] in ("first_heading", "none")
            and (dh["title"] is None) == (dh["basis"] == "none")
            and isinstance(dh["authors"], list)
        ):
            f.append(_f("chunk.fields", f"{r['id']}: doc_head 꼴 {dh!r}"))
    return f


def select_field_problem(sel: Any, head_shard: Any) -> str | None:
    """metadata.chunk.select 꼴(§G2.5) — {rule = chunk-select-1, stratum, class, shard: null | {rule = shard-1, index, size, of}} ·
    shard 는 chunks.json select.shard{index, size, of} 와 같음(목록 run 은 둘 다 없음)."""
    if not (isinstance(sel, dict) and set(sel) == {"rule", "stratum", "class", "shard"}):
        return "키가 {rule, stratum, class, shard} 가 아님"
    if sel["rule"] != C.SELECT_RULE:
        return f"rule ≠ {C.SELECT_RULE}"
    if not (isinstance(sel["stratum"], str) and sel["stratum"]):
        return "stratum 이 빈 글"
    if not (isinstance(sel["class"], str) and sel["class"]):
        return "class 가 빈 글"
    sh = sel["shard"]
    if sh is None:
        return None if head_shard is None else "chunks.json 은 샤드인데 조각 shard 가 null"
    if not (
        isinstance(sh, dict)
        and set(sh) == {"rule", "index", "size", "of"}
        and sh["rule"] == C.SHARD_RULE
        and all(
            isinstance(sh[k], int) and not isinstance(sh[k], bool) for k in ("index", "size", "of")
        )
        and sh["size"] >= 1
        and 0 <= sh["index"] < sh["of"]
    ):
        return "shard 꼴 {rule = shard-1, index, size, of}(0 ≤ index < of) 이 아님"
    if not isinstance(head_shard, dict) or {
        k: head_shard.get(k) for k in ("index", "size", "of")
    } != {k: sh[k] for k in ("index", "size", "of")}:
        return "shard 가 chunks.json select.shard 와 다름"
    return None


def split_checks(d: Path, rows: list[dict[str, Any]], p: ChunkParams, out: Path) -> list[F.Finding]:
    """chunk.lineage · chunk.cover · chunk.recompute (split) — 입력에서 처음부터 다시 읽어 대조."""
    f: list[F.Finding] = []
    clean, marks = load_split_inputs(p, out)
    docs = list(split_docs_of(p, out, clean, marks))
    if p.limit is not None:
        docs = docs[: p.limit]
    view = {r["id"]: r for r in docs}
    got: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        got.setdefault(r["metadata"]["chunk"]["doc_id"], []).append(r)
    for doc_id, rs in got.items():
        rs.sort(key=lambda r: r["metadata"]["chunk"]["n"])
        src = view.get(doc_id)
        if src is None:
            f.append(_f("chunk.lineage", f"{doc_id}: 입력 정제 문서에 없는 문서의 조각입니다"))
            continue
        if (src.get("labels") or {}).get("exclude_reason"):
            f.append(_f("chunk.lineage", f"{doc_id}: 제외 라벨이 있는 문서인데 조각이 있습니다"))
        if [r["metadata"]["chunk"]["n"] for r in rs] != list(range(1, len(rs) + 1)):
            f.append(_f("chunk.lineage", f"{doc_id}: n 이 1 부터 빈칸 없이 이어지지 않습니다"))
        text = unicodedata.normalize("NFC", src["text"])
        pos = 0
        for r in rs:
            c = r["metadata"]["chunk"]
            if c["start"] != pos or text[c["start"] : c["end"]] != r["text"]:
                f.append(
                    _f(
                        "chunk.cover",
                        f"{r['id']}: 조각이 문서 글의 연속 구간이 아닙니다(빈틈·겹침·글 다름)",
                    )
                )
                break
            pos = c["end"]
        else:
            if pos != len(text):
                f.append(
                    _f(
                        "chunk.cover",
                        f"{doc_id}: 조각들이 문서 끝({len(text)})까지 덮지 못합니다({pos})",
                    )
                )
    again = C.split_docs(docs, min_chars=p.min_chars, max_chars=p.max_chars)
    if again.rows != rows:
        f.append(
            _f(
                "chunk.recompute",
                "입력에서 다시 자른 조각이 산출과 다릅니다(규칙·글·구간·경계 중 하나)",
            )
        )
    return f


def sample_checks(rows: list[dict[str, Any]], p: ChunkParams, out: Path) -> list[F.Finding]:
    inputs = load_sample_inputs(p, out)
    allrows: list[dict[str, Any]] = []
    for inp in inputs:
        allrows += list(F.iter_shards(inp.dir / "documents"))
    allrows.sort(key=lambda r: r["id"])
    firsts = DH.first_chunks(allrows) if p.doc_head else None
    if p.limit is not None:
        allrows = allrows[: p.limit]
    assert p.strata is not None and p.police_ministries is not None
    assert p.chunks_per_stratum is not None and p.confirm_share is not None
    again = C.sample_chunks(
        allrows,
        strata=p.strata,
        police_ministries=p.police_ministries,
        chunks_per_stratum=p.chunks_per_stratum,
        confirm_share=p.confirm_share,
        seed=p.seed,
        exclude_ids=exclude_ids_of(load_exclude_input(p, out)),
        exclude_doc_kinds=exclude_kinds_of(p),
    )
    f: list[F.Finding] = []
    if firsts is not None:
        again.rows = DH.attach(again.rows, firsts)[0]
    if [r["id"] for r in again.rows] != [r["id"] for r in rows]:
        f.append(
            _f(
                "chunk.sample_recompute",
                "입력에서 다시 뽑은 조각 id 집합이 산출과 다릅니다(시드·층·자격)",
            )
        )
    elif again.rows != rows:
        f.append(
            _f(
                "chunk.sample_recompute",
                "같은 id 인데 레코드(opt/confirm 나눔·층 표지·바이트)가 다릅니다",
            )
        )
    return f


def select_checks(
    rows: list[dict[str, Any]], p: ChunkParams, out: Path, ms: dict[str, Any]
) -> list[F.Finding]:
    """select 사후 검사 — chunk.lineage(산출 조각 = 입력 조각 바이트 + select·doc_head 칸) · chunk.select_recompute(입력에서 다시 골라
    같은 id 집합·같은 stratum·class·shard·바이트) · measure chunk.select 가 산출 줄에서 다시 센 값과 같음."""
    f: list[F.Finding] = []
    inputs = load_sample_inputs(p, out)
    allrows = select_rows(p, inputs)
    by_id = {r["id"]: r for r in allrows}
    shard = is_shard(p)
    for r in rows:
        src = by_id.get(r["id"])
        if src is None:
            f.append(_f("chunk.lineage", f"{r['id']}: 입력 조각에 없는 조각입니다"))
            continue
        meta = dict(r["metadata"])
        chunk = dict(meta["chunk"])
        if shard:  # 목록 조각 바이트 그대로 + select.shard 만
            sel = dict(chunk.get("select") or {})
            sel["shard"] = None
            chunk["select"] = sel
        else:
            chunk.pop("select", None)
            if p.doc_head:
                meta.pop("doc_head", None)
        meta["chunk"] = chunk
        if {**r, "metadata": meta} != src:
            f.append(
                _f(
                    "chunk.lineage",
                    f"{r['id']}: 입력 조각과 바이트가 다릅니다(select{'.shard' if shard else '·doc_head'} 칸 밖)",
                )
            )
        if len(f) >= 5:
            break
    again, _dh = run_select(p, allrows, load_exclude_sets(p, out))
    if [r["id"] for r in again.rows] != [r["id"] for r in rows]:
        f.append(
            _f(
                "chunk.select_recompute",
                "입력에서 다시 고른 조각 id 집합이 산출과 다릅니다(층·등급·제외·뽑기·샤드)",
            )
        )
    elif again.rows != rows:
        f.append(
            _f(
                "chunk.select_recompute",
                "같은 id 인데 레코드(stratum·class·shard·doc_head·바이트)가 다릅니다",
            )
        )
    got = ms.get("chunk.select") or {}
    want = select_measure(again, _dh)
    for k in ("per_stratum", "total", "shard", "excluded", "by_source"):
        if got.get(k) != want.get(k):
            f.append(
                _f("chunk.select_recompute", f"measure chunk.select.{k} 가 다시 센 값과 다릅니다")
            )
    if ms.get("chunk.ledger") != again.ledger:
        f.append(_f("chunk.ledger_closure", "손실 장부가 입력에서 다시 센 값과 다릅니다"))
    return f


def select_measure(res: C.SelectResult, dh: dict[str, Any] | None) -> dict[str, Any]:
    """measure chunk.select(§G2.5) — 실행과 사후 검사가 같은 함수."""
    m: dict[str, Any] = {
        "rule": C.SELECT_RULE,
        "per_stratum": res.per_stratum,
        "total": res.total,
        "excluded": res.excluded,
        "by_source": res.by_source,
    }
    if res.shard is not None:
        m["shard"] = res.shard
    if dh is not None:
        m["doc_head"] = dh
    return m


def flagged_ids(d: Path, out: Path, command: str, p: ChunkParams) -> set[str]:
    """입력 쪽에서 이미 md-v1 방언 위반인 조각 id — split: 학습 쪽 보기 글이 위반인 문서의 조각 · sample: 입력 조각 글이 위반인 조각."""
    rows = list(F.iter_shards(d / "documents"))
    if command == "split":
        clean, marks = load_split_inputs(p, out)
        docs = list(split_docs_of(p, out, clean, marks))
        if p.limit is not None:
            docs = docs[: p.limit]
        bad = {r["id"] for r in docs if dialect_problems(unicodedata.normalize("NFC", r["text"]))}
        return {r["id"] for r in rows if r["metadata"]["chunk"]["doc_id"] in bad}
    bad_ids: set[str] = set()
    for inp in load_sample_inputs(p, out):
        bad_ids |= {
            r["id"] for r in F.iter_shards(inp.dir / "documents") if dialect_problems(r["text"])
        }
    return bad_ids


def post(d: Path, out: Path, command: str, p: ChunkParams) -> list[F.Finding]:
    f = text_checks(d, flagged_ids(d, out, command, p))
    meta = F.read_json(d / "chunks.json") if (d / "chunks.json").is_file() else {}
    if not meta:
        f.append(_f("chunk.fields", "chunks.json 이 없습니다"))
    if meta.get("command") != command:
        f.append(_f("chunk.fields", f"chunks.json command {meta.get('command')!r} ≠ {command!r}"))
    rows = list(F.iter_shards(d / "documents"))
    if command == "select":
        f += chunk_fields(rows, meta, None if is_shard(p) else bool(p.doc_head))
    else:
        f += chunk_fields(rows, meta, bool(p.doc_head) and command == "sample")
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    if not f:  # 구조가 서야 다시 셈이 뜻이 있음
        if command == "split":
            f += split_checks(d, rows, p, out)
        elif command == "sample":
            f += sample_checks(rows, p, out)
        else:
            f += select_checks(rows, p, out, ms)
    for x in F.ledger_closure_problems(ms.get("chunk.ledger")):
        f.append(_f("chunk.ledger_closure", x))
    if ms.get("chunk.ledger", {}).get("out") != (
        len({r["metadata"]["chunk"]["doc_id"] for r in rows}) if command == "split" else len(rows)
    ):
        f.append(_f("chunk.ledger_closure", "장부 out 이 산출 줄에서 센 값과 다릅니다"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("chunk.no_absolute_paths", x))
    nflag = sum(1 for r in rows if dialect_problems(r["text"]))
    if ms.get("chunk.counts", {}).get("dialect_flagged") != nflag:
        f.append(
            _f(
                "chunk.fields",
                "measure chunk.counts.dialect_flagged 가 산출 줄에서 다시 센 값과 다릅니다",
            )
        )
    c = Counter(r["metadata"]["chunk"]["boundary"] for r in rows)
    if ms.get("chunk.counts", {}).get("by_boundary") not in (
        None,
        {b: c.get(b, 0) for b in K.BOUNDARIES},
    ):
        f.append(_f("chunk.fields", "measure chunk.counts.by_boundary 가 산출 줄과 다릅니다"))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사."""
    d = Path(artifact_dir).resolve()
    m = M.read_manifest(d)
    if m is None:
        return [
            F.Finding(
                "artifact.files_listed", "artifact_check_failed", f"manifest 가 없습니다: {d}"
            )
        ]
    out = Path(out) if out is not None else d.parents[2]
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    p = ChunkParams.model_validate(body["params"])
    return post(d, out, str(body["command"]), p)
