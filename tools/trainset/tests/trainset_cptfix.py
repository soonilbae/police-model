# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(L·Q·NH·F·CF)
"""trainset cpt(계약 판 2 §19 — CPT 규칙 문답) 합성 fixture — 가상 법령 「가상보관법」(law:C1)과 판 1 의 가상 법령 둘, 조각 산출.

실데이터를 쓰지 않는다(지어낸 가상 조문). 꼴마다 걸리는 자리를 하나씩 둔다:
- 제2조(정의) — 「보관물」 정의가 둘(ambiguous) · 「보관자」 정의 하나(정·역방향)
- 제3조 — 경계어 수치 셋(30일·7일·14일 — 단위당 상한 2) · 「다만,」 단서(①)
- 제4조 — 「다음 각 호」 목록 셋
- 제5조 — 보존 조(v0 항목 단위) → 이 조의 모든 꼴이 빠짐(B1)
- 제6조·제11조·제12조 — 보존 조 제5조의 오답 보기(씨앗 0) → 이 조들의 비판정 꼴도 빠짐(B1′ — 소거 단서)
- 제7조 — 같은 문서 제4조를 준용(2-hop 제목 = 「처분의 사유」)
- 제8조(수수료) — 차단목록 제목 열쇠 (「수수료」, 제8조) → 꼴과 무관하게 이 조의 제목 있는 꼴 전부 빠짐(B3)
- 제9조 — 「9명 이내로」(경계어 바꿈 막힘 — 수치만 바꿈) · 보존 조 제5조를 준용(준용 꼴 둘 다 빠짐 — B1 ②)
조각: 가상보관법은 조 헤딩마다 자르고 제3조 첫 문장 가운데(「관할 관청」 앞)를 한 번 더 자름(근거가 조각 경계에 걸침 — TS-25),
판 1 의 법령 둘은 150 자마다 자름(목록이 조각을 넘는 자리 — list_open).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import trainset_qafix as Q
import trainset_testlib as L
from pmodel_trainset import _frame as F
from pmodel_trainset import cptforms as CF
from pmodel_trainset import nearhash as NH

C1_ARTS = [
    ("제1조", "목적", "이 법은 보관물의 관리에 필요한 사항을 정함을 목적으로 한다."),
    (
        "제2조",
        "정의",
        "이 법에서 사용하는 용어의 뜻은 다음과 같다.\n"
        '  - 1. "보관물"이란 관청이 맡아 두는 물건을 말한다.\n'
        '  - 2. "보관자"란 보관물을 맡은 공무원을 말한다.\n'
        '  - 3. "보관물"이란 관청이 압수한 물건을 말한다.',
    ),
    (
        "제3조",
        "신고의 기한",
        "- ① 신고인은 사유가 생긴 날부터 30일 이내에 관할 관청에 신고하여야 한다. "
        "다만, 천재지변이 있는 경우에는 그 사유가 끝난 날부터 7일 이내에 신고할 수 있다.\n"
        "- ② 관청은 신고를 받은 날부터 14일 이내에 결과를 알려야 한다.",
    ),
    (
        "제4조",
        "처분의 사유",
        "관청은 다음 각 호의 어느 하나에 해당하면 보관물을 처분할 수 있다.\n"
        "  - 1. 보관 기간이 끝난 경우\n"
        "  - 2. 보관물이 훼손된 경우\n"
        "  - 3. 소유자가 소유권을 포기한 경우",
    ),
    ("제5조", "보관의 기간", "보관자는 보관물을 6개월 이상 보관하여야 한다."),
    ("제6조", "반환의 절차", "보관물의 반환에 관하여는 제5조를 준용한다."),
    ("제7조", "열람의 절차", "기록의 열람에 관하여는 제4조를 준용한다."),
    ("제8조", "수수료", "열람을 청구하는 사람은 1,000원 이내의 수수료를 낸다."),
    (
        "제9조",
        "위원회의 구성",
        "위원회는 위원 9명 이내로 구성한다. 위원의 해촉에 관하여는 제5조를 준용한다.",
    ),
    ("제10조", "벌칙", "제4조를 위반한 사람은 1년 이하의 징역 또는 1천만원 이하의 벌금에 처한다."),
    ("제11조", "기록 보존", "관청은 기록을 3년 이상 보존하여야 한다."),
    ("제12조", "기록의 폐기", "관청은 보존 기간이 지난 기록을 30일 이내에 폐기하여야 한다."),
]
C1_ID = "law:C1"
C1_NAME = "가상보관법"
HELD_C1 = "제5조"
BLOCKED_TITLE = ("수수료", "제8조")
CHUNK_SIZE = 150
LAW_FORMS = list(CF.LAW_FORMS)
NEAR_DUP = {"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 3,
            "answer_token_vocab": ["O", "X", "예", "아니오"]}  # fmt: skip


def c1_doc() -> dict[str, Any]:
    d = L._doc(
        C1_ID, "law", "law_main", L.law_text(C1_ARTS), {"법령명_한글": C1_NAME, "법령키": "C1"}
    )  # noqa: SLF001
    return d


def units(extra_v01: bool) -> list[dict[str, Any]]:
    us = [*L._units(extra_v01),  # noqa: SLF001
          {"unit_id": f"item:{C1_ID}#{HELD_C1}", "kind": "item", "source": "law", "doc_id": C1_ID, "item_key": HELD_C1,
           "group_id": f"group:C1#{HELD_C1}", "reason": "item_sample", "train_policy": "exclude_item"}]  # fmt: skip
    return sorted(us, key=lambda u: u["unit_id"])


def registry(out: Path, name: str, version: str, extra_v01: bool) -> dict[str, str]:
    us = units(extra_v01)
    head = {"version": version, "purpose": "study", "rules_version": "fixture", "seed": 0, "regroup_keys": [],
            "sources": ["aihub_115", "law", "precedent"], "inputs": [], "counts": {"units": len(us)}}  # fmt: skip
    return L.write_artifact(
        out,
        tool="pbench",
        name=name,
        type_="id_registry",
        shards={"units": us},
        jsons={"registry.json": head},
    )


def chunks(
    out: Path, clean: dict[str, str], marks: dict[str, str], docs: list[dict[str, Any]], *, size: int = CHUNK_SIZE,
    name: str = "law-chunks",
) -> dict[str, str]:  # fmt: skip
    """조각 산출(source_chunks) — 문서 글을 size 자마다 자름(학습 뷰 = 글 그대로 — 표시 없음). 조상 = clean·marks."""
    rows = []
    for d in sorted(docs, key=lambda x: x["id"]):
        t = d["text"]
        for n, (s, e) in enumerate(cuts_of(d, size), 1):
            body = t[s:e]
            rows.append({
                "id": f"{d['id']}#kfixture0-{n:05d}", "source": d["source"], "text": body,
                "metadata": {"chunk": {"rule": "chunk-1", "rule_digest": "fixture0", "doc_id": d["id"], "n": n, "start": s,
                                       "end": e, "sha256": NH.sha(body), "chars": e - s, "boundary": "line", "short": False},
                             "source_doc_id": d["id"], "doc_kind": d["metadata"]["doc_kind"], "doc_role": "corpus"},
            })  # fmt: skip
    head = {"command": "split", "rule": "chunk-1", "rule_digest": "fixture0", "settings": {"max_chars": size},
            "view": {"marks_content_id": marks["content_id"]},
            "inputs": [{"role": "clean", "content_id": clean["content_id"]}, {"role": "marks", "content_id": marks["content_id"]}],
            "counts": {"chunks": len(rows)}}  # fmt: skip
    return L.write_artifact(
        out, tool="chunk", name=name, type_="source_chunks", shards={"documents": rows}, jsons={"chunks.json": head},
        params={"fixture": name, "clean": clean, "marks": marks},
        parents=[{"role": "clean", "content_id": clean["content_id"]}, {"role": "marks", "content_id": marks["content_id"]}],
    )  # fmt: skip


def cuts_of(d: dict[str, Any], size: int) -> list[tuple[int, int]]:
    t = d["text"]
    if d["id"] != C1_ID:
        return [(s, min(len(t), s + size)) for s in range(0, len(t), size)]
    at = sorted(
        {0, len(t), t.index("관할 관청")}
        | {i + 1 for i in range(len(t)) if t.startswith("\n## ", i)}
    )
    return list(zip(at, at[1:], strict=False))


def make_world(out: Path) -> dict[str, Any]:
    """cpt 파라미터와 재료 참조 — {"params": …, "docs": 법령 문서들, "other_clean": 다른 정제 판(조각 계보 음성 대조용)}."""
    reg = registry(out, "id-registry-study-v0", "v0", extra_v01=False)
    regf = registry(out, "id-registry-v01", "v0.1", extra_v01=True)
    docs = [*L.law_docs(), c1_doc()]
    cl = L.clean(out, "law", docs, reg)
    other = L.clean(out, "law-other", L.law_docs(), reg)
    mk = Q.qa_marks(out, [cl["content_id"], other["content_id"]], [])
    bl = L.blocklist(
        out, "blocklist-v01", ids=[],
        derived=[{"key": NH.key_title_answer(*BLOCKED_TITLE), "kind": "title_answer", "item_id": "x-title"}],
    )  # fmt: skip
    ch = chunks(out, cl, mk, docs)
    ch_other = chunks(out, other, mk, L.law_docs(), name="law-other-chunks")
    params = {"clean": cl, "chunks": ch, "marks": mk, "registry": reg, "registry_final": regf, "blocklist": bl,
              "near_index": L.near_index(out), "forms": LAW_FORMS, "near_dup": NEAR_DUP}  # fmt: skip
    return {"params": params, "docs": docs, "chunks_other": ch_other}


def records(out: Path, rel: str) -> list[dict[str, Any]]:
    return list(F.iter_shards(out / rel / "records"))
