# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812 — 한글 문장부호 · 모듈 한 글자 별칭
"""EG1(계약 판 4 §22.22) 구현자 최소 자기 시험 — 교재 자르기 ex-true-tb-1 · 판례 변경 목록 · 이웃 8 · 생성 거짓 기계 재검사 ·
응답 틀 · 교재 fixture 로 exam_pool → (가짜 거짓 산출) → sheet --frame exam_gen_item → exam_gen 종단(음성 대조 포함).
수용 시험(TS-EGT1~EGT9 — 음성 대조·종단 fixture 넓히기)은 test-engineer 몫(EG3)."""

from __future__ import annotations

import datetime
import hashlib
import json
import random
import re
from pathlib import Path

import pytest
from pmodel_trainset import _frame as F
from pmodel_trainset import checks as C
from pmodel_trainset import exam as E
from pmodel_trainset import examcmd as XC
from pmodel_trainset import examfalse as EF
from pmodel_trainset import examgencmd as EGC
from pmodel_trainset import exampool as EP
from pmodel_trainset import exampoolcmd as EPC
from pmodel_trainset import examrules as X
from pmodel_trainset._vendor import manifest as M
from trainset_testlib import ALLOW, blocklist, near_index, registry, write_artifact

# ───────────────────────────── 교재 자르기 ─────────────────────────────


@pytest.mark.parametrize(
    ("st", "why"),
    [
        (
            "예컨대 경찰관은 범죄의 예방과 진압을 위하여 필요한 경우 불심검문을 할 수 있는 권한을 가진다.",
            "not_self_contained",
        ),
        (
            "앞서 본 바와 같이 경찰관은 범죄의 예방과 진압을 위하여 필요한 경우 불심검문을 할 수 있다고 본다.",
            "doc_ref",
        ),
        (
            "경찰관의 직무 범위는 표 3에 정리한 것처럼 범죄의 예방과 진압을 위한 여러 활동을 포괄한다.",
            "doc_ref",
        ),
        (
            "불심검문은 상대방의 인권을 최대한 존중하는 방식으로 행하는 것이 경찰 활동의 신뢰를 위해 바람직하다.",
            "opinion",
        ),
        (
            "경찰관이 불심검문을 할 때에는 상대방의 인권을 최대한 존중하는 방식으로 질문을 하여야 한다.",
            "not_self_contained",
        ),  # 주제어 없음(EG1)
        (
            "의무 불이행자의 신체나 재산에 바로 실력을 가하여 필요한 상태를 실현하는 작용이다.",
            "not_self_contained",
        ),
        (
            "국가와 지방자치단체는 이 법에 따른 보호대상자의 신청이 있을 때에는 이를 우선적으로 고려하여야 한다.",
            "not_self_contained",
        ),
        (
            "김 씨는 판매자가 환불을 늦게 해 주는 경우가 많다고 하면서 플랫폼의 신고 기능이 부족하다고 지적한다.",
            "case_ref",
        ),
        (
            "FBI 국장은 지부가 비행훈련을 받던 과격분자를 체포하였다는 사실조차도 보고받지 못했다.",
            "past_event",
        ),
        (
            "북한의 어린이는 출생 후 일정 기간이 지나면 탁아소 생활을 하면서 조직생활을 익히게 된다고 알려져 있다.",
            None,
        ),
        (
            "2019년 현재 전국의 지구대와 파출소 수는 약 2천여 개로 집계되어 지역 치안의 중심을 이루고 있다.",
            "time_bound",
        ),
        (
            "경찰관 직무집행법 제5조에 따라 경찰관은 위험 발생의 방지를 위하여 필요한 조치를 할 수 있다.",
            "statute_ref_tb",
        ),
        (
            "경찰관은 범죄의 예방과 진압을 위하여 필요한 경우 거동이 수상한 사람을 정지시켜 질문할 수 있다.",
            None,
        ),
        (
            "지역 경찰의 대표는 주민과 협력하여 생활 안전을 위한 순찰 계획을 세우고 그 결과를 공유한다.",
            None,
        ),
        (  # EG2b — 추출 깨짐(낱 점·쉼표가 어절 사이에 낌)
            "경찰관은 위험한 상황을 . 종결시킬 . , 가능성이 있는 경우 삼단봉을 사용하여 대상자를 제압할 수 있다.",
            "broken_text",
        ),
        (  # EG2b — 조사 「가」로 시작하는 잘린 문장
            "가 경찰관은 대상자가 저항하는 경우 단계적으로 물리력을 높여 상황을 통제하여야 한다고 규정한다.",
            "broken_text",
        ),
    ],
)
def test_tb_reason(st: str, why: str | None) -> None:
    """ex-true-tb-1 ③④ — 음성 대조(지시어·책 안 지시·의견·시점·조문 번호) + 「대표」 같은 낱말 안의 「표」는 책 안 지시가 아님."""
    assert EP.tb_reason(st) == why


TB_TEXT = "\n".join(
    [
        "# 경찰학개론",
        "",
        "### 제1절 경찰의 개념과 임무",
        "",
        "<그림 3> 경찰 조직도는 경찰청과 시도경찰청, 경찰서의 관계를 보여 주는 그림이다.",
        "",
        "| 구분 | 내용 |",
        "",
        "① 경찰은 국민의 생명과 신체 및 재산의 보호를 위하여 범죄를 예방하고 진압하는 임무를 맡는다.",
        "",
        "### 1. 소제목은 주제가 아니다",
        "",
        "경찰의 임무에는 공공의 안녕과 질서를 유지하는 일과 교통의 위해를 방지하는 일이 들어 있다. 그 밖의 일은 짧다.",
    ]
)


def test_book_context_rule() -> None:
    """「북한학」 문장은 북한 문맥 낱말이 있어야 — 없으면 우리 법처럼 읽힘(EG1 눈 확인)."""
    st = "재판소의 판결에 의하여 선거할 권리를 빼앗긴 자는 선거할 권리와 선거받을 권리를 가지지 못한다."
    assert EP.tb_reason(st, EP.EG_BOOK_CONTEXT_V1["북한학"]) == "not_self_contained"
    assert EP.tb_reason(st) is None
    assert EP.tb_reason("북한의 " + st, EP.EG_BOOK_CONTEXT_V1["북한학"]) is None


def test_tb_pieces_topic_paragraph_body() -> None:
    """주제 = 가장 가까운 편·장·절·로마 숫자·「# 」 머리(번호 뗌) · 「1.」 머리는 주제 아님 · 그림 제목·표 줄은 본문 밖 · 목록 머리표 뗌 · 빈 줄이 문단을 가름."""
    ps = EP.tb_pieces(TB_TEXT, "책")
    body = [p for p in ps if p.body]
    texts = [TB_TEXT[p.start : p.end] for p in body]
    assert texts[0].startswith("경찰은 국민의")  # 「① 」 뗌
    assert all(p.topic == "경찰의 개념과 임무" for p in body)
    assert len({p.para for p in body}) == 2
    caption = [p for p in ps if TB_TEXT[p.start : p.end].startswith("<그림")]
    table = [p for p in ps if "|" in TB_TEXT[p.start : p.end]]
    assert caption and not caption[0].body and table and not table[0].body
    assert texts[-1] == "그 밖의 일은 짧다."


# ───────────────────────────── 판례 변경 목록 ─────────────────────────────


def _pdoc(did: str, court: str, no: str, text: str, ref: str | None = None) -> dict:
    return {
        "id": did,
        "text": text,
        "metadata": {"src": {"법원명": court, "사건번호": no, "참조판례": ref}},
    }


def test_overruled_cases_sentence_and_ref_mark() -> None:
    """변경 문장(뒷받침 「참조」 괄호는 밖) · 참조판례 「(변경)」 표지 · 하급심 글·자기 번호는 밖."""
    big = _pdoc(
        "prec:B",
        "대법원",
        "2010도100",
        "## 전문\n\n이와 달리 본 대법원 2000. 1. 4. 선고 99도1234 판결(대법원 1998. 2. 3. 선고 97도7 판결 참조)은 "
        "이 판결의 견해에 배치되는 범위에서 이를 변경하기로 한다.",
        ref="대법원 1990. 3. 4. 선고 89도55 판결(공1990, 1)(변경), 대법원 1991. 1. 1. 선고 90도66 판결",
    )
    lower = _pdoc(
        "prec:L",
        "서울고등법원",
        "2010노1",
        "(대법원 2003. 7. 25. 선고 2003도2252 판결 참조), 공소사실을 변경하기로 한다.",
    )
    old = [
        _pdoc("prec:O1", "대법원", "99도1234", "x"),
        _pdoc("prec:O2", "대법원", "89도55", "x"),
        _pdoc("prec:O3", "대법원", "97도7", "x"),
    ]
    keep = _pdoc("prec:K", "대법원", "2003도2252", "x")
    ov = X.overruled_cases([big, lower, keep, *old])
    assert set(ov.cases) == {"99도1234", "89도55"}
    assert ov.docs == frozenset({"prec:O1", "prec:O2"})
    assert ov.cases["99도1234"]["signal"] == ["sentence"] and ov.cases["89도55"]["signal"] == [
        "ref_mark"
    ]
    assert X.case_numbers("2011다113455, 113462") == ["2011다113455", "2011다113462"]
    # 「폐기하기로 한다」 꼴(data-engineer 검증 — 첫 판이 놓침)
    old2 = _pdoc("prec:O4", "대법원", "64다1082", "x")
    big2 = _pdoc(
        "prec:B2",
        "대법원",
        "1980다1",
        "## 전문\n\n이와 다른 당원 1964.11.30. 선고 64다1082 판결의 견해는 이를 폐기하기로 한다.",
    )
    assert X.overruled_cases([big2, old2]).docs == frozenset({"prec:O4"})


# ───────────────────────────── 이웃 8 ─────────────────────────────


def test_neighbors_exact_topk_and_tiebreak() -> None:
    """가지치기한 상위 k 가 전수 계산(자카드 내림 · 같은 점수 열쇠 sha256 순)과 같음 · 자기·같은 글 뺌."""
    rnd = random.Random(3)
    words = [
        "경찰",
        "관은",
        "범죄",
        "예방",
        "진압",
        "필요",
        "조치",
        "할 수",
        "있다",
        "질서",
        "유지",
        "임무",
    ]
    sents = [
        " ".join(rnd.choice(words) for _ in range(rnd.randint(3, 9))) + "다." for _ in range(80)
    ]
    sents.append(sents[5])  # 같은 글
    scope = [(f"d#{i * 100}-{i * 100 + len(t)}", t) for i, t in enumerate(sents)]
    cands = [
        EP.PoolCand(
            X.Origin("d", "p", int(k.split("#")[1].split("-")[0]), int(k.split("-")[1])),
            t,
            "text",
            "tk",
            "주제",
            "",
            "",
            "그 밖",
            "S",
            "d",
        )
        for k, t in scope[:20]
    ]
    got = EP.neighbors(cands, {"S": scope}, k=8)
    for c in cands:
        ga = EP.grams(c.text)
        brute = []
        for k, t in scope:
            if k == c.origin.key or X.nz(t) == X.nz(c.text):
                continue
            g = EP.grams(t)
            inter = len(ga & g)
            brute.append((-(inter / (len(ga) + len(g) - inter)), X.sha(k), k))
        brute.sort()
        assert [x[0] for x in got[c.origin.key]] == [x[2] for x in brute[:8]]


# ───────────────────────────── 생성 거짓 기계 재검사 ─────────────────────────────

ANCHOR = "경찰서장은 집회 신고서를 받은 때에는 신고자에게 접수증을 즉시 내주어야 한다."


def _site(new_word: str, old: str = "즉시") -> str | None:
    a = ANCHOR.index(old)
    return EF.site_reason(
        ANCHOR, ANCHOR.replace(old, new_word, 1), [a, a + len(old)], old, new_word
    )


def test_site_reason_controls() -> None:
    assert _site("7일 이내에") is None
    assert _site("즉시 내주지 아니하여야", "즉시 내주어야") == "neg_added"
    two = ANCHOR.replace("경찰서장은", "시장은").replace("즉시", "7일 이내에")  # 두 곳
    a = ANCHOR.index("즉시")
    assert EF.site_reason(ANCHOR, two, [a, a + 2], "즉시", "7일 이내에") == "not_single_site"
    neg = "경찰서장은 그 집회의 신고를 받지 아니한다."
    at = neg.index("받지 아니한다")
    assert (
        EF.site_reason(
            neg, neg.replace("받지 아니한다", "받는다"), [at, at + 7], "받지 아니한다", "받는다"
        )
        == "neg_only"
    )
    assert EF.site_reason(ANCHOR, ANCHOR, [0, 0], "", "") == "not_single_site"


def test_once_kind_maps_gen_kind() -> None:
    e = EF.GenEdit("gen", (0, 1), "a", "b", gen_kind="modality", false_id="f")
    assert E.once_kind(e) == "modal" and E.once_kind(X.Edit("agent", (0, 1), "a", "b")) == "agent"


# ───────────────────────────── 교재 fixture 종단 ─────────────────────────────

SUBJ = [
    "경찰관",
    "경찰서장",
    "지구대장",
    "순찰요원",
    "수사관",
    "경비대원",
    "교통요원",
    "정보관",
    "생활안전요원",
    "외사요원",
]
ACT = ["주민의 신고를 받으면 현장에 출동하여", "위험한 상황을 발견하면 관계 기관에 알리고", "범죄의 흔적을 확인하면 증거를 보전하고",
       "교통 사고가 나면 부상자를 구호하고", "집회 현장에서는 질서를 유지하면서"]  # fmt: skip
END = ["필요한 보호 조치를 취하여야 한다.", "그 결과를 상급 부서에 보고하여야 한다.", "관련 기록을 일정 기간 보관하여야 한다.",
       "당사자의 의견을 들어 처리하여야 한다."]  # fmt: skip


def _book(title: str, n: int, seed: int) -> str:
    rnd = random.Random(seed)
    out = [f"# {title}", ""]
    for sec in ("제1절 경찰 활동의 원칙", "제2절 현장 대응의 절차"):
        out += [f"### {sec}", ""]
        for i in range(n):
            out += [
                f"{rnd.choice(SUBJ)}은 {rnd.choice(ACT)} {i + 2}시간 안에 {rnd.choice(END)}",
                "",
            ]
    out += [
        "예컨대 경찰관은 범죄의 예방과 진압을 위하여 필요한 경우 불심검문을 할 수 있는 권한을 가진다.",
        "",
    ]
    out += ["<그림 3> 경찰 조직도는 경찰청과 시도경찰청, 경찰서의 관계를 보여 주는 그림이다.", ""]
    return "\n".join(out)


def _tb_doc(title: str, text: str) -> dict:
    return {
        "id": f"md:policecorpus/textbook/경찰대학교재1/{title}.pdf",
        "source": "police_textbook",
        "text": text,
        "metadata": {"render": {"dialect": "md-v1", "renderer": "fixture", "version": "1"}},
        "attributes": {},
        "page_spans": [],
        "labels": {
            "quality_bucket": "unjudged",
            "relevance_tier": "U",
            "exclude_reason": None,
            "pii": {"rules": "pii-1", "masked": {}},
        },
    }


def _world(tmp: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, dict]:
    out = tmp / "out"
    reg = registry(out, "id-registry-study-v0", "v0", extra_v01=False)
    regf = registry(out, "id-registry-v01", "v0.1", extra_v01=True)
    docs = [
        _tb_doc("경찰학개론", _book("경찰학개론", 14, 1)),
        _tb_doc("경찰경무론", _book("경찰경무론", 14, 2)),
    ]
    cl = write_artifact(out, tool="prep", name="police-textbook-clean", type_="clean_text_jsonl",
                        shards={"documents": sorted(docs, key=lambda d: d["id"])},
                        params={"fixture": "tb", "pii_mask": [], "registry": reg},
                        parents=[{"role": "registry", "content_id": reg["content_id"]}], contract_version=2)  # fmt: skip
    mk = write_artifact(out, tool="prep", name="clean-marks", type_="clean_marks", shards={"marks": []},
                        jsons={"marks.json": {"rules": {"fixture": True}, "inputs": [{"content_id": cl["content_id"]}],
                                              "counts": {"marked_docs": 0, "marked_records": 0}}})  # fmt: skip
    bl = blocklist(out, "blocklist-v01", ids=[], derived=[])
    ni = near_index(out)
    tsv = tmp / "ids.tsv"
    tsv.write_text(
        "법령ID\t법령명\t소관경찰청\t기출문항수\n000985\t경찰관직무집행법\t1\t45\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp)
    common = {
        "clean": cl, "marks": mk, "registry": reg, "registry_final": regf, "blocklist": bl, "near_index": ni,
        "police_statute_ids_path": "ids.tsv",
        "police_statute_ids_sha256": hashlib.sha256(tsv.read_bytes()).hexdigest(),
        "near_dup": {"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 3,
                     "answer_token_vocab": ["O", "X", "예", "아니오"]},
    }  # fmt: skip
    return out, common


def _go(command: str, fn, raw: dict, out: Path, name: str) -> dict:
    pre = C.precheck(command, raw, out)
    assert not pre, [(x.item, x.message) for x in pre]
    return fn(raw=raw, out=out, bundle={"outputs": name}, argv=["t"], t0=0.0)


VET_OK = {
    "assess": {"model": "q", "outcome": "ok", "standalone": True, "current_fact": True, "intact": True, "reasons": []},
    "judge": {"model": "g", "standalone": True, "current_fact": True, "intact": True},
}


def _fake_false(out: Path, pool_dir: Path, view: dict[str, str], tamper: bool = False, vet: bool = True) -> dict:
    rows = list(F.iter_shards(pool_dir / "records"))
    recs = []
    for r in rows:
        a = r["anchor"]["text"]
        i = a.index("시간")
        j = a.rindex(" ", 0, i) + 1
        frm = a[j:i]
        to = str(int(frm) * 3)
        at = [j, i]
        st = a[:j] + to + a[i:]
        if tamper and not recs:
            st = st.replace("안에", "뒤에")  # 두 곳 — 기계 재검사가 잡아야 함
        did = r["anchor"]["doc_id"]
        recs.append(
            {
                "id": f"egf:{r['id']}:" + X.sha(st)[:16],
                "meta": {k: r["meta"][k] for k in ("source", "source_doc_id", "unit_key", "topic_key", "subject", "split", "exposure_key")},
                "anchor": {"key": r["id"], **{k: r["anchor"][k] for k in ("doc_id", "start", "end", "text")}},
                "statement": st,
                "edit": {"kind": "gen", "gen_kind": "term", "at": at, "from": frm, "to": to},
                "judges": {"assess": {"model": "q", "label": "false", "point": to, "quote": frm},
                           "judge": {"model": "g", "outcome": "pass", "label": "false", "point": to, "reasons": [], "quotes": []},
                           "vet": json.loads(json.dumps(VET_OK)) if vet else None},
                "gen": {"unit_id": r["id"], "unit_key": r["meta"]["unit_key"],
                        "chunk_sha256": hashlib.sha256(view[did].encode("utf-8")).hexdigest(), "use": "pilot_only",
                        "pack": {"id": "sft-exam", "version": "1", "request_digest": "0" * 16},
                        "generator": {"name": "q", "family": "qwen"}, "attempts": 1, "flags": []},
            }
        )  # fmt: skip
    if tamper and vet:  # EG2b — 참 보기 판정의 판정 칸 원문 점검 하나가 거짓인 닻: 거짓은 not_vetted, 그 원 문장은 참 후보에서도 빠짐
        recs[1]["judges"]["vet"]["judge"]["current_fact"] = False
    if tamper:  # examgen 「만들지 않음」 꼴(examgen.md §16.2 ③) — exam_gen 이 건너뛰어야
        ab = dict(recs[-1])
        ab["statement"] = "만들지 않음"
        ab["edit"] = {"kind": "gen", "gen_kind": "none", "at": [0, 0], "from": "", "to": ""}
        ab["id"] = ab["id"].rsplit(":", 1)[0] + ":" + X.sha("만들지 않음")[:16]
        recs.append(ab)
    recs.sort(key=lambda x: x["id"])
    pm = M.read_manifest(pool_dir)
    pref = {
        "ref": "art://trainset/tb-exam-pool",
        "content_id": pm["content_id"],
        "path": "<output>/" + pool_dir.relative_to(out).as_posix(),
    }
    return write_artifact(out, tool="examgen", name="tb-false" + ("-t" if tamper else "") + ("" if vet else "-nv"), type_="exam_false_jsonl",
                          shards={"records": recs}, params={"fixture": "false", "pool": pref},
                          parents=[{"role": "pool", "content_id": pm["content_id"]}], rights=ALLOW)  # fmt: skip


def test_textbook_pool_then_gen_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out, common = _world(tmp_path, monkeypatch)
    r = _go("exam_pool", EPC.run_exam_pool, dict(common), out, {"exam_pool": "tb-exam-pool"})  # type: ignore[arg-type]
    pdir = out / r["exam_pool"]
    rows = list(F.iter_shards(pdir / "records"))
    meas = json.loads((pdir / "measures.json").read_text())
    led = meas["trainset.exam_pool.ledger"]["sentences"]["dropped"]
    assert (
        led["not_self_contained"] == 2 and led["not_body"] >= 2 + 2
    )  # 「예컨대」 둘 · 그림 제목 둘 + 머리줄
    assert rows and all(r["meta"]["subject"] in ("경찰학", "경찰행정학") for r in rows)
    books = {r["anchor"]["doc_id"]: r["meta"]["subject"] for r in rows}
    assert set(books.values()) == {"경찰학", "경찰행정학"}
    for x in rows:  # 이웃은 같은 책 안
        assert x["neighbors"] and all(
            n["key"].split("#")[0] == x["anchor"]["doc_id"] for n in x["neighbors"]
        )
    # 결정성 — 다시 지으면 같은 바이트
    pctx = XC.build_ctx(EPC.ExamPoolParams.model_validate(dict(common)), out)
    assert EPC.build_of(pctx).records == EPC.build_of(pctx).records == rows
    assert not C.postcheck(pdir, out=out)  # 단독 재검사(다시 지어 바이트 대조 포함)
    view = {
        d["id"]: d["text"]
        for d in F.iter_shards(
            out / common["clean"]["path"].removeprefix("<output>/") / "documents"
        )
    }
    gf = _fake_false(out, pdir, view)
    pool_ref = {
        "ref": "art://trainset/tb-exam-pool",
        "content_id": M.read_manifest(pdir)["content_id"],
        "path": "<output>/" + r["exam_pool"],
    }
    base = {k: v for k, v in common.items() if k != "clean"} | {
        "pool": pool_ref,
        "gen_false": gf,
        "review_sample_n": 5,
    }
    gen_raw = {
        **base,
        "clean": common["clean"],
        "share_tags_known": ["exam_style"],
        "review_max_upper": 0.95,
    }
    rp = _go("exam_gen", EGC.run_exam_gen, gen_raw, out, {"exam_gen": "tb-exam-gen-pending"})  # type: ignore[arg-type]
    assert not list(F.iter_shards(out / rp["exam_gen"] / "records"))  # 판정 파일 없음 → 전부 보류
    mp = json.loads((out / rp["exam_gen"] / "measures.json").read_text())
    assert mp["trainset.exam_gen.false_use"]["review_pending"] > 0
    rs = _go("sheet", EGC.run_exam_gen_sheet, {**base, "frame": "exam_gen_item", "sheet_clean": [common["clean"]]}, out,
             {"sheet": "tb-exam-gen-sheet"})  # type: ignore[arg-type]  # fmt: skip
    sd = out / rs["sheet"]
    keys = {k["row_id"]: k for k in F.iter_shards(sd / "key")}
    assert keys and all(k["packs"] == ["sft-exam@1"] and any(k["gens"]) for k in keys.values())
    now = datetime.datetime.now(datetime.UTC).isoformat()
    lines = [
        json.dumps({"row_id": rid, "solved": k["key"], "verdict": "통과", "defects": "", "basis": "시험", "judge": j, "model": m,
                    "judged_at": now, "prompt_sha256": "0" * 64}, ensure_ascii=False)
        for j, m in (("a", "ma"), ("b", "mb")) for rid, k in keys.items()
    ]  # fmt: skip
    jf = tmp_path / "judg.jsonl"
    jf.write_text("\n".join(lines) + "\n", encoding="utf-8")
    sm = M.read_manifest(sd)
    raw3 = {**gen_raw, "exam_gen_review": {"ref": "art://trainset/tb-exam-gen-sheet", "content_id": sm["content_id"], "path": "<output>/" + rs["sheet"]},
            "review_filled_path": "judg.jsonl", "review_filled_sha256": hashlib.sha256(jf.read_bytes()).hexdigest()}  # fmt: skip
    rg = _go("exam_gen", EGC.run_exam_gen, raw3, out, {"exam_gen": "tb-exam-gen"})  # type: ignore[arg-type]
    recs = list(F.iter_shards(out / rg["exam_gen"] / "records"))
    assert recs and all(
        r["task_name"] == EF.TASK_NAME and r["meta"]["task"]["family"] == "exam" for r in recs
    )
    assert all(r["id"].startswith("examgen:police_textbook:") for r in recs)
    resp = recs[0]["messages"][1]["content"]
    assert "(근거: 경찰대학 교재 「" in resp and re.search(
        r"「\d+시간」이 아니라 「\d+시간」이다", resp
    )  # 어절째 보임(최소 구간 「3」 아님)
    # 음성 대조 — 거짓 진술 한 곳 더 바꾼 레코드는 기계 재검사가 뺌
    gft = _fake_false(out, pdir, view, tamper=True)
    rt = _go(
        "exam_gen",
        EGC.run_exam_gen,
        {**gen_raw, "gen_false": gft},
        out,
        {"exam_gen": "tb-exam-gen-t"},
    )  # type: ignore[arg-type]
    mt = json.loads((out / rt["exam_gen"] / "measures.json").read_text())
    assert mt["trainset.exam_gen.false_use"]["not_single_site"] == 1
    assert mt["trainset.exam_gen.false_use"]["abstain"] == 1
    assert mt["trainset.exam_gen.false_use"]["not_vetted"] == 1  # EG2b — 판정 칸 원문 점검 거짓인 닻
    assert mt["trainset.exam_gen.ledger"]["sentences"]["dropped"].get("no_vetted_record", 0) >= 1
    # EG2b 음성 대조 — 교재 원천에 참 보기 판정 없는 거짓 산출 → 시작 전 거부
    gnv = _fake_false(out, pdir, view, vet=False)
    pre = C.precheck("exam_gen", {**gen_raw, "gen_false": gnv}, out)
    assert [x.item for x in pre] == ["inputs.gen_false_vetted"]
    assert all(len(r["meta"]["doc_sha256"]) == 64 for r in rows) and rows[0]["meta"][
        "topic_label"
    ].startswith("「")
    # 음성 대조 — 산출 거짓 보기 글을 바꾸면 계보 검사가 잡음
    ctx, prow, frow = EGC.ctx_of(EGC.ExamGenParams.model_validate(raw3), out)
    bad = [dict(x) for x in recs]
    for o in bad[0]["meta"]["exam"]["options"]:
        if o["edit"] is not None:
            o["text"] = o["text"][:-2] + "임."
            break
    probs = EGC.lineage_problems(bad, frow, EPC.views_of(ctx), [])
    assert probs["exam.gen_lineage"] and probs["exam.edit_single_site"]
    # EG2b 음성 대조 — 보기의 원 문장이 판정 통과 목록 밖이면 trainset.exam_gen_true_vetted
    assert EGC.vet_problems(recs, frow, "police_textbook") == []
    frow_nv = [dict(x, judges={**x["judges"], "vet": {**VET_OK, "judge": {**VET_OK["judge"], "intact": False}}}) for x in frow]
    assert EGC.vet_problems(recs, frow_nv, "police_textbook")


def test_resp2_true_lines_same_as_resp1() -> None:
    """ex-resp-2 의 참 줄·근거 줄 = ex-resp-1 함수(법령·판례) — 교재·매뉴얼 근거 줄만 새로."""
    s_law = X.Sent(
        X.Origin("law:1", "제3조", 0, 10), "가" * 10, "norm", "001", "가상법", "가상법", "제3조"
    )
    s_case = X.Sent(X.Origin("p:1", None, 0, 10), "나" * 10, "case", "t", "주제", "", "")
    s_tb = X.Sent(X.Origin("tb:1", "p1", 0, 10), "다" * 10, "text", "t", "주제", "경찰학개론", "")
    s_mn = X.Sent(X.Origin("mn:1", "p1", 0, 10), "라" * 10, "text", "t", "주제", "", "")
    got = [E._basis(E.Opt(s, None, s.text)) for s in (s_law, s_case, s_tb, s_mn)]  # noqa: SLF001
    assert got == [
        "(근거: 가상법 제3조)",
        "(근거: 판례)",
        "(근거: 경찰대학 교재 「경찰학개론」)",
        "(근거: 경찰 업무 매뉴얼)",
    ]


def test_manual_domain_out_docs_dropped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """EG2b(D2-0703 ②) — 경찰 밖 문서 표(EX_DOC_OUT_V1)의 매뉴얼 문서는 문장째 domain_out, 나머지 매뉴얼 문서는 그대로. 음성 대조: 표 밖 같은 글 문서는 남음."""
    out, common = _world(tmp_path, monkeypatch)
    mn = "md:policecorpus/manual/경찰매뉴얼/"
    assert mn + "manual780.pdf" in EP.EX_DOC_OUT_V1
    assert mn + "manual1204.pdf" in EP.EX_DOC_OUT_V1 and mn + "manual1221.PDF" in EP.EX_DOC_OUT_V1  # EG2b 외국 경찰 훈령·제품 설명서(data-engineer 검증)
    docs = []
    for i, name in enumerate(("manual780.pdf", "manual9001.pdf", "manual9002.pdf")):
        d = _tb_doc("x", _book("업무 매뉴얼", 14, 10 + i))
        d["id"], d["source"] = mn + name, "police_manual"
        docs.append(d)
    reg = common["registry"]
    cl = write_artifact(out, tool="prep", name="police-manual-clean", type_="clean_text_jsonl",
                        shards={"documents": sorted(docs, key=lambda d: d["id"])},
                        params={"fixture": "mn", "pii_mask": [], "registry": reg},
                        parents=[{"role": "registry", "content_id": reg["content_id"]}], contract_version=2)  # fmt: skip
    mk = write_artifact(out, tool="prep", name="clean-marks-mn", type_="clean_marks", shards={"marks": []},
                        jsons={"marks.json": {"rules": {"fixture": True}, "inputs": [{"content_id": cl["content_id"]}],
                                              "counts": {"marked_docs": 0, "marked_records": 0}}})  # fmt: skip
    r = _go("exam_pool", EPC.run_exam_pool, {**common, "clean": cl, "marks": mk}, out, {"exam_pool": "mn-exam-pool"})  # type: ignore[arg-type]
    pdir = out / r["exam_pool"]
    rows = list(F.iter_shards(pdir / "records"))
    docs_in = {x["anchor"]["doc_id"] for x in rows}
    assert mn + "manual780.pdf" not in docs_in and {mn + "manual9001.pdf", mn + "manual9002.pdf"} <= docs_in
    meas = json.loads((pdir / "measures.json").read_text())
    assert meas["trainset.exam_pool.ledger"]["sentences"]["dropped"]["domain_out"] > 0
    assert meas["trainset.rule_version"]["true"] == "ex-true-tb-2"
    assert not C.postcheck(pdir, out=out)


def test_topic_text_strips_glued_footnote() -> None:
    """EG2b — 머리 끝 각주 번호(교재 풀 문장 672 의 주제 글)를 뗌. 음성 대조: 번호 머리·띄어 쓴 번호는 그대로."""
    assert EP.topic_text("마약범죄 수사123)") == "마약범죄 수사"
    assert EP.topic_text("교통신호운영196)") == "교통신호운영"
    assert EP.topic_text("범죄수사 1)") == "범죄수사 1)"
