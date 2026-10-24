# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — zstandard 늦은 import, print 는 음성 대조 출력 증거, 한글 문장부호
"""qa_jsonl 계약 시험(types.toml [types.qa_jsonl]) — 독립 오라클 pmodel_testing.qa_oracle 의 양성·음성 대조.

fixture 는 손으로 지은 가상 기록이다(제품 코드·제품 fixture 와 무관 — 구현자 가정을 들이지 않음). 각 음성 대조는 계약 한 줄을
일부러 어긴 사본이고, **정확히 그 검사 하나**에서만 잡혀야 한다(다른 검사에도 걸리면 오라클이 검사 경계를 흐리고 있는 것).
"""

from __future__ import annotations

import copy
import io
import json
from collections.abc import Callable
from pathlib import Path

import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import qa_oracle as O
from pmodel_testing import repo

ROOT = repo.find_root(Path(__file__))
TYPES = ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
SPEC = O.load_spec(TYPES)
SRC = "fake_src"
SHA = "a" * 64

# 지문 문서(qa_context) — 한글 3바이트 글자로 코드포인트 ≠ 바이트를 보이게
CTX_TEXT = "# 가상 문단\n\n가상 구청은 다음 달 가상 행사를 연다. 장소는 가상 회관이다."
CORPUS_TEXT = "# 가상 판결 [99가1]\n\n## 판례내용\n\n가상 피고인은 시험 차량을 몰았다."
DOCS = {
    "fake_src:D1:C1": {
        "id": "fake_src:D1:C1",
        "text": CTX_TEXT,
        "source": SRC,
        "metadata": {
            "doc_role": "qa_context",
            "render": {"dialect": "md-v1", "renderer": "x", "version": "1"},
        },
    },
    "fake_src:prec:1": {
        "id": "fake_src:prec:1",
        "text": CORPUS_TEXT,
        "source": SRC,
        "metadata": {
            "doc_role": "corpus",
            "render": {"dialect": "md-v1", "renderer": "x", "version": "1"},
        },
    },
    "fake_src:prec:2": {
        "id": "fake_src:prec:2",
        "text": "# 역할 필드 없는 옛 문서",
        "source": SRC,
        "metadata": {"render": {"dialect": "md-v1", "renderer": "x", "version": "1"}},
    },
}
QA_ID_FIELDS = [
    {"subset": "all", "field": "question_id", "nullable": False},
    {"subset": "ref_qa", "field": "caseNo", "nullable": False},
    {"subset": "ref_qa", "field": "rule", "nullable": True},
]


def _span(text: str, frag: str) -> dict:
    s = text.index(frag)
    return {"start": s, "end": s + len(frag), "text": frag}


def _rec(
    sid: str,
    kind: str,
    *,
    subset: str = "ctx_qa",
    mode: str = "embedded",
    doc: str | None = "fake_src:D1:C1",
    resolved: bool = True,
    **over,
) -> dict:
    r = {
        "id": f"qa:{SRC}:{sid}",
        "source": SRC,
        "kind": kind,
        "prompt": {
            "question": f"가상 질문 {sid}?",
            "instruction": None,
            "options": [],
            "context_mode": mode,
        },
        "answer": {
            "text": None,
            "label": None,
            "polarity": None,
            "choice_index": None,
            "spans": [],
            "plausible_spans": [],
            "labels": [],
            "triples": [],
            "ranking": [],
            "grades": [],
            "unanswerable": False,
        },
        "evidence": [],
        "doc_ref": None
        if mode == "none"
        else {
            "doc_id": doc if resolved else None,
            "src_key": "doc_id",
            "src_value": "D1",
            "resolved": resolved,
        },
        "group_id": f"{SRC}:g{sid}",
        "metadata": {
            "subset": subset,
            "src": {"question_id": sid, "caseNo": "99가1", "rule": None},
            "src_split": "train",
            "src_item_id": sid,
            "origin_method": "unknown",
            "origin_model": None,
            "raw_file_id": "raw:a.json",
            "raw_sha256": SHA,
            "offset_method": None,
        },
        "triage": {"flags": [], "exclude_reason": None, "dup_group": None},
    }
    for path, v in over.items():
        box, _, key = path.partition("__")
        if key:
            r[box][key] = v
        else:
            r[box] = v
    return r


def good_records() -> list[dict]:
    recs = [
        # span — 코드포인트 오프셋(한글), 위치 대응
        _rec(
            "A1",
            "span",
            answer__text="가상 행사",
            answer__spans=[_span(CTX_TEXT, "가상 행사")],
            metadata__offset_method="mapped",
        ),
        # choice — 정답이 첫 보기(choice_index 0 은 「값 있음」), 보기는 원천 순서
        _rec(
            "A2",
            "choice",
            answer__text="사과",
            answer__choice_index=0,
            prompt__options=[{"text": t, "src_pos": i} for i, t in enumerate(["사과", "배", "감"])],
        ),
        # boolean — ref, 짝 문서 corpus, 근거 하나는 찾고 하나는 못 찾음(null 오프셋 + flag)
        _rec(
            "A3",
            "boolean",
            subset="ref_qa",
            mode="ref",
            doc="fake_src:prec:1",
            answer__label="긍정",
            answer__polarity="yes",
            metadata__offset_method="searched",
            evidence=[
                {**_span(CORPUS_TEXT, "시험 차량을 몰았다"), "src_field": "summ_contxt"},
                {
                    "text": "짝 문서에 없는 발췌",
                    "start": None,
                    "end": None,
                    "src_field": "summ_pass",
                },
            ],
            triage={"flags": ["evidence_unlocated"], "exclude_reason": None, "dup_group": None},
        ),
        # boolean — ref 미해결(doc_id null), 답 빔 → 제외(제외된 기록은 kind_shape 면제)
        _rec(
            "A4",
            "boolean",
            subset="ref_qa",
            mode="ref",
            resolved=False,
            triage={
                "flags": ["answer_missing", "doc_ref_unresolved"],
                "exclude_reason": "answer_missing",
                "dup_group": None,
            },
        ),
        # unanswerable — spans 빈 목록, 그럴듯한 오답 스팬
        _rec(
            "A5",
            "unanswerable",
            answer__unanswerable=True,
            answer__plausible_spans=[_span(CTX_TEXT, "가상 회관")],
            metadata__offset_method="mapped",
        ),
        # free — 지문 없음
        # free — 지문 없음, 생성 모델 약관을 사람이 확인한 LLM 생성(origin_model 필수, D2-0071 ④)
        _rec(
            "A6",
            "free",
            mode="none",
            answer__text="가상 답입니다.",
            metadata__src_split="none",
            metadata__origin_method="llm_permitted",
            metadata__origin_model="가상모델-1",
        ),
        # 원천 순서로 둘째 겹침 → :2 접미사, ref 문서가 doc_role 필드 없음(= corpus)
        _rec(
            "A6",
            "boolean",
            subset="ref_qa",
            mode="ref",
            doc="fake_src:prec:2",
            answer__label="불명",
            answer__polarity="unknown",
            id=f"qa:{SRC}:A6:2",
        ),
    ]
    if O.is_v7(SPEC):
        # 계약 판 7(docs/tools/ingest.md §12.1): 새 키 넷은 언제나 있음 — dialogue = null(kind ≠ dialogue), review 는 원천 값
        # (없으면 none·unknown·[]), origin_parts 는 §12.1 채우기 규칙(기본값 = 원천 origin_method), third_party_excerpt = [].
        from pmodel_testing import origin_rules as R

        for r in recs:
            r["dialogue"] = None
            r["review"] = dict(R.REVIEW_DEFAULT, coverage=[])
            r["metadata"]["origin_parts"] = R.expected_origin_parts(
                r, {"origin_method": r["metadata"]["origin_method"]}, SPEC["kind_shape"]
            )
            r["metadata"]["third_party_excerpt"] = []
    return sorted(recs, key=lambda r: r["id"])


def _get(recs: list[dict], rid: str) -> dict:
    return next(r for r in recs if r["id"] == f"qa:{SRC}:{rid}")


def run(recs: list[dict], docs: dict | None = DOCS) -> dict[str, list[str]]:
    return O.check_qa_records(recs, SPEC, docs=docs, qa_id_fields=QA_ID_FIELDS, source=SRC)


# ── 양성 ────────────────────────────────────────────────────────────────
def test_oracle_covers_declared_checks():
    """오라클이 types.toml qa_jsonl 의 checks ∪ requires 를 빠짐없이(그리고 그것만 + 필드 규약 id_rule) 이름으로 가진다."""
    declared = set(SPEC["checks"]) | set(SPEC["requires"])
    # 판 7 검사(qa.origin_review_shape)는 types.toml 이 선언한 판에서만 오라클에 든다(ingest.md §12.1, O.checks_for)
    got = set(O.checks_for(SPEC))
    assert got == declared | {"qa_record.id_rule"}, sorted(got ^ (declared | {"qa_record.id_rule"}))


def test_good_fixture_passes_all():
    rep = run(good_records())
    assert set(rep) == set(O.checks_for(SPEC)) - {"layout.records_shards", "jsonl.parse_utf8"}
    assert not A.failures(rep), A.failures(rep)


def test_record_shape_read_from_types():
    """키 모양을 types.toml record 문자열에서 읽는다 — prompt·answer 의 키가 계약 문장과 같다."""
    sh = SPEC["shape"]["obj"]
    assert list(sh["prompt"]["obj"]) == ["question", "instruction", "options", "context_mode"]
    assert list(sh["answer"]["obj"]) == [
        "text",
        "label",
        "polarity",
        "choice_index",
        "spans",
        "plausible_spans",
        "labels",
        "triples",
        "ranking",
        "grades",
        "unanswerable",
    ]
    assert "doc_ref" in SPEC["shape"]["nullable"] and sh["metadata"]["obj"]["src"]["open"]


# ── 음성 대조: 하나씩 깨뜨려 정확히 그 검사 하나에서 ─────────────────────────────
def _m(fn: Callable[[list[dict]], None]) -> Callable[[list[dict]], None]:
    return fn


def _set(rid: str, path: str, v) -> Callable[[list[dict]], None]:
    def f(recs: list[dict]) -> None:
        r = _get(recs, rid)
        parts = path.split(".")
        for p in parts[:-1]:
            r = r[p] if not p.isdigit() else r[int(p)]
        last = parts[-1]
        if v is _DEL:
            del r[last]
        elif last.isdigit():
            r[int(last)] = v
        else:
            r[last] = v

    return f


_DEL = object()


def _many(*fs: Callable[[list[dict]], None]) -> Callable[[list[dict]], None]:
    def f(recs: list[dict]) -> None:
        for g in fs:
            g(recs)

    return f


def _dup(recs: list[dict]) -> None:
    i = next(k for k, r in enumerate(recs) if r["id"] == f"qa:{SRC}:A2")
    recs.insert(i + 1, copy.deepcopy(recs[i]))


def _swap(recs: list[dict]) -> None:
    recs[0], recs[1] = recs[1], recs[0]


MUTATIONS: list[tuple[str, Callable[[list[dict]], None], str]] = [
    ("answer.grades 키 없음", _set("A6", "answer.grades", _DEL), "qa_record.required_fields"),
    ("prompt.options 키 없음", _set("A1", "prompt.options", _DEL), "qa_record.required_fields"),
    ("raw_sha256 대문자", _set("A1", "metadata.raw_sha256", "A" * 64), "qa_record.required_fields"),
    ("group_id 빈 문자열", _set("A1", "group_id", ""), "qa_record.required_fields"),
    ("src_item_id 정수", _set("A2", "metadata.src_item_id", 2), "qa_record.required_fields"),
    (
        "answer.unanswerable 이 문자열",
        _set("A2", "answer.unanswerable", "false"),
        "qa_record.required_fields",
    ),
    (
        "제외 없는데 질문·지시 모두 빔",
        _set("A6", "prompt.question", None),
        "qa_record.required_fields",
    ),
    (
        "llm_permitted 인데 origin_model null",
        _set("A6", "metadata.origin_model", None),
        "qa_record.required_fields",
    ),
    (
        "llm_permitted 인데 origin_model 빈 문자열",
        _set("A6", "metadata.origin_model", " "),
        "qa_record.required_fields",
    ),
    (
        "unknown 인데 origin_model 있음",
        _set("A1", "metadata.origin_model", "가상모델-1"),
        "qa_record.required_fields",
    ),
    (
        "metadata.origin_model 키 없음",
        _set("A2", "metadata.origin_model", _DEL),
        "qa_record.required_fields",
    ),
    ("id 중복", _dup, "qa_record.id_unique"),
    ("순서 뒤바뀜", _swap, "qa_record.order_by_id"),
    ("metadata.src 값 NFD", _set("A1", "metadata.src.caseNo", "99각1"), "text.nfc"),
    ("질문 NFD", _set("A1", "prompt.question", "가상?"), "text.nfc"),
    ("kind 닫힌 목록 밖", _set("A6", "kind", "essay"), "qa.enums"),
    ("polarity 닫힌 목록 밖", _set("A3", "answer.polarity", "maybe"), "qa.enums"),
    ("src_split 닫힌 목록 밖", _set("A1", "metadata.src_split", "dev"), "qa.enums"),
    ("origin_method 닫힌 목록 밖", _set("A1", "metadata.origin_method", "crowd"), "qa.enums"),
    ("flag 닫힌 목록 밖", _set("A1", "triage.flags", ["weird"]), "qa.enums"),
    ("exclude_reason ⊄ flags", _set("A4", "triage.flags", ["doc_ref_unresolved"]), "qa.enums"),
    (
        "span 인데 spans 빔",
        _many(_set("A1", "answer.spans", []), _set("A1", "metadata.offset_method", None)),
        "qa.kind_shape",
    ),
    ("boolean 인데 polarity null", _set("A3", "answer.polarity", None), "qa.kind_shape"),
    ("boolean 인데 label 빈 문자열", _set("A3", "answer.label", ""), "qa.kind_shape"),
    ("free 인데 answer.text 공백뿐", _set("A6", "answer.text", "  "), "qa.kind_shape"),
    ("choice_index 범위 밖", _set("A2", "answer.choice_index", 3), "qa.kind_shape"),
    ("choice 답 ≠ 그 보기", _set("A2", "answer.choice_index", 1), "qa.kind_shape"),
    ("choice_index null", _set("A2", "answer.choice_index", None), "qa.kind_shape"),
    ("unanswerable 인데 flag false", _set("A5", "answer.unanswerable", False), "qa.kind_shape"),
    (
        "options src_pos 순서 바뀜",
        _set(
            "A2",
            "prompt.options",
            [
                {"text": "사과", "src_pos": 1},
                {"text": "배", "src_pos": 0},
                {"text": "감", "src_pos": 2},
            ],
        ),
        "qa.positions_complete",
    ),
    ("options src_pos 중복", _set("A2", "prompt.options.2.src_pos", 1), "qa.positions_complete"),
    (
        "options src_pos 1부터",
        _many(*[_set("A2", f"prompt.options.{i}.src_pos", i + 1) for i in range(3)]),
        "qa.positions_complete",
    ),
    (
        "options src_pos bool",
        _set("A2", "prompt.options.0.src_pos", False),
        "qa.positions_complete",
    ),
    (
        "none 인데 doc_ref 있음",
        _set(
            "A6", "doc_ref", {"doc_id": None, "src_key": "x", "src_value": "y", "resolved": False}
        ),
        "qa.doc_ref_shape",
    ),
    ("ref 인데 doc_ref null", _set("A4", "doc_ref", None), "qa.doc_ref_shape"),
    (
        "embedded 인데 미해결",
        _many(_set("A2", "doc_ref.resolved", False), _set("A2", "doc_ref.doc_id", None)),
        "qa.doc_ref_shape",
    ),
    ("resolved 인데 doc_id null", _set("A2", "doc_ref.doc_id", None), "qa.doc_ref_shape"),
    ("미해결인데 doc_id 있음", _set("A4", "doc_ref.doc_id", "fake_src:prec:1"), "qa.doc_ref_shape"),
    ("src_value 빔", _set("A4", "doc_ref.src_value", ""), "qa.doc_ref_shape"),
    ("doc_ref 키 하나 더", _set("A4", "doc_ref.extra", 1), "qa.doc_ref_shape"),
    (
        "doc_id 가 parent text 에 없음",
        _set("A2", "doc_ref.doc_id", "fake_src:D9:C9"),
        "qa.doc_ref_resolves",
    ),
    (
        "스팬 한 글자 밀림",
        _many(
            _set("A1", "answer.spans.0.start", _span(CTX_TEXT, "가상 행사")["start"] + 1),
            _set("A1", "answer.spans.0.end", _span(CTX_TEXT, "가상 행사")["end"] + 1),
        ),
        "qa.spans_match_doc",
    ),
    (
        "스팬 바이트 오프셋",
        _many(
            _set(
                "A1", "answer.spans.0.start", len(CTX_TEXT[: CTX_TEXT.index("가상 행사")].encode())
            ),
            _set(
                "A1",
                "answer.spans.0.end",
                len(CTX_TEXT[: CTX_TEXT.index("가상 행사")].encode()) + 5,
            ),
        ),
        "qa.spans_match_doc",
    ),
    (
        "스팬 문서 끝 밖",
        _set("A5", "answer.plausible_spans.0.end", len(CTX_TEXT) + 3),
        "qa.spans_match_doc",
    ),
    ("근거 오프셋 틀림", _set("A3", "evidence.0.start", 0), "qa.spans_match_doc"),
    ("근거 start 만 null", _set("A3", "evidence.0.start", None), "qa.spans_match_doc"),
    (
        "오프셋 있는데 offset_method null",
        _set("A1", "metadata.offset_method", None),
        "qa.spans_match_doc",
    ),
    (
        "오프셋 없는데 offset_method 있음",
        _set("A2", "metadata.offset_method", "mapped"),
        "qa.spans_match_doc",
    ),
    (
        "식별 필드 없음(all)",
        _set("A2", "metadata.src", {"caseNo": "x", "rule": None}),
        "qa.source_identity",
    ),
    (
        "식별 필드 null(nullable 아님)",
        _set("A3", "metadata.src.caseNo", None),
        "qa.source_identity",
    ),
    (
        "ref 가 qa_context 를 가리킴",
        _many(_set("A6:2", "doc_ref.doc_id", "fake_src:D1:C1")),
        "qa.embedded_context_role",
    ),
    ("src_item_id ≠ id", _set("A2", "metadata.src_item_id", "Z9"), "qa_record.id_rule"),
    ("겹침 접미사 :1", _set("A6:2", "id", f"qa:{SRC}:A6:1"), "qa_record.id_rule"),
    (
        "source ≠ 원천 키",
        _many(_set("A6:2", "source", "other"), _set("A6:2", "id", "qa:other:A6:2")),
        "qa_record.id_rule",
    ),
]


@pytest.mark.parametrize(("name", "mutate", "want"), MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_negative_control_caught_by_exactly_that_check(name, mutate, want):
    recs = good_records()
    mutate(recs)
    rep = A.failures(run(recs))
    print(f"음성 대조[{name}] →", {k: v[:1] for k, v in rep.items()})
    assert want in rep, f"{name}: {want} 가 잡지 못함 — 잡힌 것 {sorted(rep)}"
    assert set(rep) == {want}, (
        f"{name}: {want} 말고도 걸림 {sorted(set(rep) - {want})} — 검사 경계가 흐림"
    )


def test_negative_embedded_doc_not_qa_context():
    """지문 문서 역할을 corpus 로 바꾸면 그것을 가리키는 embedded 기록이 모두 qa.embedded_context_role 에서 걸린다."""
    docs = copy.deepcopy(DOCS)
    docs["fake_src:D1:C1"]["metadata"]["doc_role"] = "corpus"
    rep = A.failures(run(good_records(), docs))
    print("음성 대조[지문 문서 corpus] →", rep)
    assert set(rep) == {"qa.embedded_context_role"} and len(rep["qa.embedded_context_role"]) == 3


def test_negative_no_text_parent():
    """parent text 가 없는데 resolved = true 인 기록 → doc_ref_resolves(그리고 그 기록의 오프셋 → spans_match_doc)."""
    rep = A.failures(run(good_records(), None))
    assert "qa.doc_ref_resolves" in rep and "qa.spans_match_doc" in rep


def test_zero_is_a_value_and_missing_is_not_zero():
    """「없음」과 0 을 가른다: choice_index 0·unanswerable False(제외된 기록)는 값, null 은 결측."""
    recs = good_records()
    assert _get(recs, "A2")["answer"]["choice_index"] == 0 and not A.failures(run(recs))
    _get(recs, "A2")["answer"]["choice_index"] = None
    assert set(A.failures(run(recs))) == {"qa.kind_shape"}


# ── 산출물 디렉터리(샤드 규약·줄 파싱) ─────────────────────────────────────────
def _write_shard(path: Path, rows: list, raw_lines: list[bytes] | None = None) -> None:
    import zstandard

    path.parent.mkdir(parents=True, exist_ok=True)
    body = b"".join((json.dumps(r, ensure_ascii=False).encode() + b"\n") for r in rows) + b"".join(
        raw_lines or []
    )
    buf = io.BytesIO()
    with zstandard.ZstdCompressor(level=3).stream_writer(buf, closefd=False) as w:
        w.write(body)
    path.write_bytes(buf.getvalue())


def _text_art(d: Path) -> Path:
    _write_shard(
        d / "documents" / "shard_000000.jsonl.zst", sorted(DOCS.values(), key=lambda x: x["id"])
    )
    return d


def test_artifact_good_and_empty(tmp_path):
    text = _text_art(tmp_path / "text")
    qa = tmp_path / "qa"
    recs = good_records()
    _write_shard(qa / "records" / "shard_000000.jsonl.zst", recs[:4])
    _write_shard(qa / "records" / "shard_000001.jsonl.zst", recs[4:])
    rep = O.check_qa_jsonl(qa, TYPES, text_art=text, qa_id_fields=QA_ID_FIELDS, source=SRC)
    assert not A.failures(rep), A.failures(rep)
    empty = tmp_path / "empty"
    empty.mkdir()
    rep = O.check_qa_jsonl(empty, TYPES, text_art=None, qa_id_fields=QA_ID_FIELDS, source=SRC)
    assert not A.failures(rep), (
        "레코드 0 개 = 샤드 0 개는 규약 안(types.toml layout.records_shards)"
    )


@pytest.mark.parametrize(
    "case",
    [
        "샤드 번호 건너뜀",
        "이름 규약 밖 파일",
        "깨진 JSON 줄",
        "객체 아닌 줄",
        "manifest 에 적힌 샤드 없음",
    ],
)
def test_artifact_negative(tmp_path, case):
    text = _text_art(tmp_path / "text")
    qa = tmp_path / "qa"
    recs = good_records()
    if case == "샤드 번호 건너뜀":
        _write_shard(qa / "records" / "shard_000001.jsonl.zst", recs)
        want = "layout.records_shards"
    elif case == "이름 규약 밖 파일":
        _write_shard(qa / "records" / "shard_000000.jsonl.zst", recs)
        (qa / "records" / "README.txt").write_text("x", encoding="utf-8")
        want = "layout.records_shards"
    elif case == "깨진 JSON 줄":
        _write_shard(qa / "records" / "shard_000000.jsonl.zst", recs, [b'{"id": \n'])
        want = "jsonl.parse_utf8"
    elif case == "객체 아닌 줄":
        _write_shard(qa / "records" / "shard_000000.jsonl.zst", [*recs, [1, 2]])
        want = "jsonl.parse_utf8"
    else:  # 레코드 0 개 = 샤드 0 개 허용이 샤드 결손을 가리지 않음 — manifest 가 적은 샤드는 있어야 함
        qa.mkdir()
        (qa / "manifest.json").write_text(
            json.dumps({"files": [{"path": "records/shard_000000.jsonl.zst"}]}), encoding="utf-8"
        )
        want = "layout.records_shards"
    rep = A.failures(
        O.check_qa_jsonl(qa, TYPES, text_art=text, qa_id_fields=QA_ID_FIELDS, source=SRC)
    )
    print(f"음성 대조[{case}] →", rep)
    assert set(rep) == {want}, rep


# ── text_jsonl metadata.doc_role_enum ────────────────────────────────────────
@pytest.mark.parametrize(
    ("role", "ok"),
    [
        ("corpus", True),
        ("qa_context", True),
        ("__absent__", True),
        ("cpt", False),
        (None, False),
        ("Corpus", False),
    ],
)
def test_text_doc_role_enum(tmp_path, role, ok):
    d = {
        "id": "x:1",
        "text": "# 가상",
        "source": SRC,
        "metadata": {"render": {"dialect": "md-v1", "renderer": "r", "version": "1"}},
    }
    if role != "__absent__":
        d["metadata"]["doc_role"] = role
    _write_shard(tmp_path / "documents" / "shard_000000.jsonl.zst", [d])
    rep = A.failures(A.check_text_jsonl(tmp_path, TYPES))
    if ok:
        assert not rep, rep
    else:
        print(f"음성 대조[doc_role={role!r}] →", rep)
        assert set(rep) == {"metadata.doc_role_enum"}, rep


def test_text_zero_documents_layout(tmp_path):
    """문서 0 개 = documents/ 없음 → layout 통과(types.toml text_jsonl layout.documents_shards 주석)."""
    assert not A.failures(A.check_text_jsonl(tmp_path, TYPES))
