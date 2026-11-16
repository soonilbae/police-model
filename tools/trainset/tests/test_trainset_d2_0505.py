# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset 사람 결정 D2-0505 ④⑤⑥ 자기 시험(최소) — T9 근접 완화 · 115 지문의 정답 구간 빼기 · MRC 중복 지문 다시 넣기.

합성 fixture 만(실데이터·2026 기출 본문 없음). 계약 수용 시험·골든은 test-engineer 몫.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import trainset_qafix as Q
import trainset_testlib as L
from pmodel_trainset import articles as A
from pmodel_trainset import boundary as BD
from pmodel_trainset import checks as C
from pmodel_trainset import doctasks as D
from pmodel_trainset import nearhash as NH
from pmodel_trainset import qatasks as QT

TOOL = Path(__file__).resolve().parents[1]


# ───────────────────────────── ⑤ 지문에서 정답 구간 빼기 ─────────────────────────────


def test_cut_answer_sections_units():
    doc = "# 제목\n\n## 판시사항\n\n쟁점 글.\n\n## 판결요지\n\n요지 글.\n\n둘째 문단.\n\n## 참조조문\n\n가상법 제2조\n\n## 이유\n\n이유 글.\n"
    out, n = QT.cut_answer_sections(doc)
    assert out == "# 제목\n\n## 판시사항\n\n쟁점 글.\n\n## 이유\n\n이유 글.\n"
    assert n == len(doc) - len(out)
    # 끝 구간 · 구간 없음 · 세 단계 헤딩은 구간이 아님 · 같은 이름이 글 속에 있어도 헤딩 줄이 아니면 그대로
    tail, _ = QT.cut_answer_sections("# 제목\n\n## 이유\n\n글.\n\n## 참조조문\n\n가상법 제2조")
    assert tail == "# 제목\n\n## 이유\n\n글."
    same, zero = QT.cut_answer_sections("# 제목\n\n## 이유\n\n글.")
    assert (same, zero) == ("# 제목\n\n## 이유\n\n글.", 0)
    deep, _ = QT.cut_answer_sections("## 이유\n\n### 참조조문\n\n하위 제목은 구간이 아니다.")
    assert "### 참조조문" in deep
    inline, zero2 = QT.cut_answer_sections("## 이유\n\n본문에 ## 판결요지 라고 적힌 글")
    assert zero2 == 0 and "## 판결요지" in inline
    # 이어진 두 구간
    both, _ = QT.cut_answer_sections("## 판결요지\n\n가\n## 참조조문\n\n나\n## 이유\n\n다")
    assert both == "## 이유\n\n다"


def test_cut_reason_law_subsection_units():
    """D2-0510 ② — 재결문 `## 이유` 안 「관계법령」 소절(번호 표지·한글 표지)과 `## 재결요지` 구간."""
    num = "## 이유\n\n1. 사건개요\n\n글.\n\n4. 관계법령\n\n가. 「가상법」 제5조\n\n나. 「가상법 시행령」 제2조\n\n5. 인정사실\n\n사실 글.\n"
    out, n = QT.cut_answer_sections(num)
    assert out == "## 이유\n\n1. 사건개요\n\n글.\n\n5. 인정사실\n\n사실 글.\n" and n == len(
        num
    ) - len(out)
    # 한글 표지 소절 — 다음 한글 표지(`나.`)에서 끝, 그 안의 번호 줄은 소절의 일부
    han = "## 이유\n\n4. 판단\n\n가. 관계법령\n\n가상법 제5조\n\n1) 가상법 제5조에 따르면\n\n나. 판 단\n\n판단 글.\n"
    assert QT.cut_answer_sections(han)[0] == "## 이유\n\n4. 판단\n\n나. 판 단\n\n판단 글.\n"
    # 전각 숫자 표지·붙여 쓴 표지·끝 소절
    assert QT.cut_answer_sections("## 이유\n\n４. 관계법령\n\n가상법 제5조\n")[0] == "## 이유\n"
    assert (
        QT.cut_answer_sections("## 이유\n\n가.관계법령\n\n가상법 제5조\n\n나.판단\n\n글\n")[0]
        == "## 이유\n\n나.판단\n\n글\n"
    )
    # 소절이 아닌 것: 표지 없는 줄 · 긴 줄(문장) · `## 이유` 밖 · 다른 구간 이름
    for keep in (
        "## 이유\n\n관계법령은 아래와 같다.\n\n가상법 제5조\n",
        "## 이유\n\n가. 청구인은 관계법령에 따라 처분이 위법하다고 주장하고 있으나 그 주장은 이유 없다.\n",
        "## 판례내용\n\n4. 관계법령\n\n가상법 제5조\n",
        "## 이유\n\n(가) 관계법령\n\n가상법 제5조\n",
    ):
        assert QT.cut_answer_sections(keep) == (keep, 0), keep
    # data-engineer 검증 보완 — 띄어 쓴 「관계 법령」 · 한글 표지 소절은 다음 번호 표지(`5. 결 론`)에서도 끝남 · 번호만 한 줄로 쪼개진 표지
    sp = "## 이유\n\n가. 관계 법령\n\n가상법 제5조\n\n5. 결 론\n\n결론 글.\n"
    assert QT.cut_answer_sections(sp)[0] == "## 이유\n\n5. 결 론\n\n결론 글.\n"
    split = "## 이유\n\n가. 관계법령\n\n가상법 제5조\n\n3\n\n. 인정사실\n\n사실 글.\n"
    assert QT.cut_answer_sections(split)[0] == "## 이유\n\n3\n\n. 인정사실\n\n사실 글.\n"
    # 재결요지 구간: 다음 `## ` 앞까지 — 재결문 머리
    head = "# 사건\n\n## 재결요지\n\n사 건 1\n\n청구인 갑\n\n## 주문\n\n기각\n"
    assert QT.cut_answer_sections(head)[0] == "# 사건\n\n## 주문\n\n기각\n"


@pytest.fixture(scope="module")
def qworld(tmp_path_factory):
    out = tmp_path_factory.mktemp("d0505") / "output"
    params = Q.make_qa_world(out)
    rc, st, log = L.run("build", params["aihub_115"], out, out.parent / "run-115")
    assert rc == 0, log
    return out, params, st


def test_issue_sft_passage_has_no_answer_sections_but_keeps_rest(qworld):
    out, _p, st = qworld
    rows = L.records(out, st["sft"])
    assert rows
    for r in rows:
        user = r["messages"][0]["content"]
        assert "## 참조조문" not in user and "## 판결요지" not in user
        assert "## 재결요지" not in user and "관계법령" not in user  # D2-0510 ②
        assert "5. 인정사실" in user and "처분이 있었던 사실" in user  # 소절 뒤는 남음
        assert "## 이유" in user and "## 주문" in user
        # 지문 글자 수 칸은 뺀 뒤의 글(meta.context.chars)
        assert r["meta"]["context"]["chars"] == len(user.split("\n\n질문: ")[0].split("\n\n", 1)[1])
    m = json.loads((out / st["sft"] / "measures.json").read_text())
    for t, ev in m["trainset.evidence_chars"].items():
        assert ev["sections_cut"]["n"] == sum(1 for r in rows if r["task_name"] == t)
        assert ev["sections_cut"]["chars"] > 0
    # 강화학습 프롬프트는 질문만 — 정답 참조조문 글이 없음
    for r in L.records(out, st["rl"]):
        assert "## " not in r["messages"][0]["content"]


def test_negative_sections_left_in_passage_is_caught(qworld, tmp_path):
    """음성 대조: 구간을 빼지 않는 판(cut_answer_sections 가 그대로 돌려줌)이 지은 산출을 사후 검사 trainset.sections_cut 이 잡음."""
    out, params, _st = qworld
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / "qatasks.py"
    body = f.read_text(encoding="utf-8")
    old = "    passage, c.cut_chars = cut_answer_sections(passage)\n"
    assert old in body
    f.write_text(body.replace(old, "    c.cut_chars = 0\n", 1), encoding="utf-8")
    rc, st, log = L.run("build", params["aihub_115"], out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("정답 구간 안 뺌 →", rc, st.get("error_type"), items)
    assert rc != 0 and "trainset.sections_cut" in items


# ───────────────────────────── ④ T9 근접 완화 ─────────────────────────────


def _near_world():
    text = L.law_text(L.LAW1_ARTS)
    arts = A.judge(text)
    elig = [a.key for a in arts if a.reason is None]
    a5 = next(a for a in arts if a.key == "제5조")
    q = D.ARTICLE_TMPL.format(law="가상법", title=a5.title)
    opts = [a5.key, *D.distractors("law:L1", a5.key, elig, BD.B1P_SEED)]
    rows = [{"exact_key": NH.compare_key(q, opts, exam=True), "len_norm": 1, "bands": []}]
    idx = NH.NearIndex.from_rows(rows, {})
    held = BD.HeldView(items={("law:L1", "제5조")})
    owners = BD.near_owners(idx, [("law:L1", "가상법", text)], [held])
    return q, opts, idx, held, owners


def _bd(idx, held, owners, *, ready=True, gen_keys=None):
    return BD.Boundary(
        held, held, BD.HeldView(), set(), None, gen_keys, idx, 3, [],
        near_owner=owners, owners_ready=ready,
    )  # fmt: skip


def test_near_relaxed_only_other_law_and_only_t9():
    q, opts, idx, held, owners = _near_world()
    bd = _bd(idx, held, owners)
    # 같은 법령 봉인 항목에 걸림 → 그대로 뺌
    assert bd.by_text(q, "제5조", None, opts, task="article_number", owner_doc="law:L1")[:2] == (
        "eval_similar",
        "exact",
    )
    # 다른 법령 → 근접이어도 뺌 안 함(셈은 kept 로)
    assert bd.by_text(q, "제5조", None, opts, task="article_number", owner_doc="law:L2") == (
        None,
        None,
        "other_law",
    )
    # 다른 과제는 다른 법령이어도 근접 그대로 뺌 · 과제 이름을 안 주면(기본) 그대로 뺌
    for kw in ({"task": "article_cloze", "owner_doc": "law:L2"}, {}):
        assert bd.by_text(q, "제5조", None, opts, **kw)[0] == "eval_similar"
    # 주인을 되짚을 재료가 없으면 완화하지 않음(통째로 풀리는 것을 막음)
    off = _bd(idx, held, owners, ready=False)
    assert (
        off.by_text(q, "제5조", None, opts, task="article_number", owner_doc="law:L2")[0]
        == "eval_similar"
    )
    # 조문 문항이 아닌 봉인 항목에 걸림 → not_law_item 으로 완화
    none = _bd(idx, held, {})
    assert none.by_text(q, "제5조", None, opts, task="article_number", owner_doc="law:L2") == (
        None,
        None,
        "not_law_item",
    )
    # 완화 뒤에도 B7(생성 갈래 차단목록 파생 층)은 그대로 적용
    gen = {NH.derived_keys(q, "제5조", None)[0]}
    g = _bd(idx, held, owners, gen_keys=gen)
    assert g.by_text(q, "제5조", None, opts, task="article_number", owner_doc="law:L2") == (
        "blocklist_gen",
        None,
        "other_law",
    )
    # 차단목록 파생 층은 완화와 무관하게 먼저
    assert _bd(idx, held, owners).near_relaxed("article_number", q, opts, "law:L1") is None


def test_near_relaxed_row_matches_build_rule():
    q, opts, idx, held, owners = _near_world()
    bd = _bd(idx, held, owners)
    lines = "\n".join(f"{D.LETTERS[i]}. {t}" for i, t in enumerate(opts))
    row = {
        "task_name": "article_number",
        "messages": [{"role": "user", "content": f"{q}\n{lines}\n답:"}],
        "meta": {"qa": {"question": q}, "source_doc_id": "law:L2"},
    }
    assert C.near_relaxed_row(row, bd) is True
    row["meta"]["source_doc_id"] = "law:L1"
    assert C.near_relaxed_row(row, bd) is False
    row["task_name"] = "article_cloze"
    row["meta"]["source_doc_id"] = "law:L2"
    assert C.near_relaxed_row(row, bd) is False


@pytest.fixture(scope="module")
def law_world(tmp_path_factory):
    """법령 세계 + 법령 L2 제5조(보존이 아님)의 T9 질문과 같은 글(질문만 꼴)을 봉인 근접 색인에 더한 판 — 주인을 되짚을 수 없는 항목(not_law_item)에 걸림."""
    out = tmp_path_factory.mktemp("d0505law") / "output"
    p = L.make_world(out)
    text2 = L.law_text(L.LAW2_ARTS)
    a = next(x for x in A.judge(text2) if x.key == "제5조")
    q = NH.norm(D.ARTICLE_TMPL.format(law="가상시설법", title=a.title))
    rows = [
        *L.near_entries(),
        {"bands": NH.bands_of(q), "eval_ref": "e-t9", "exact_key": NH.exact_key(q), "len_norm": len(q), "suite": "x"},
    ]  # fmt: skip
    head = {"counts": {"items": len(rows)}, "rules": {**NH.RULES, "tmpl": {"affixes": {}}}}
    ni = L.write_artifact(
        out, tool="pbench", name="near-index-v01", type_="overlap_index",
        shards={"items": rows}, jsons={"index.json": head},
    )  # fmt: skip
    params = dict(p["law"], near_index=ni)
    rc, st, log = L.run("build", params, out, out.parent / "run-law")
    assert rc == 0, log
    return out, params, st


def _t9(out, st, role):
    """법령 L2 제5조(교육의 실시)의 T9 레코드."""
    return [
        r
        for r in L.records(out, st[role])
        if r["task_name"] == "article_number"
        and r["meta"]["source_doc_id"] == "law:L2"
        and "교육의 실시" in r["meta"]["qa"]["question"]
    ]


def test_t9_other_law_near_hit_is_kept_and_measured(law_world):
    out, _p, st = law_world
    m = json.loads((out / st["sft"] / "measures.json").read_text())
    b = m["trainset.boundary"]
    assert b["near_kept"]["article_number"]["not_law_item"] >= 1
    assert b["by_task"]["article_number"]["eval_similar"] == 0
    assert (
        b["near_owner"]["article_number"]["not_law_item"] == 0
    )  # 뺀 근접만 나눠 셈 — 완화한 것은 near_kept
    assert _t9(out, st, "sft") and _t9(out, st, "rl")


def test_negative_relaxation_off_drops_the_candidate(law_world, tmp_path):
    """음성 대조: 완화 과제 목록을 비운 판은 같은 후보를 근접으로 뺌 — 산출이 달라지고(사후 검사는 일관돼 통과) near_kept 는 없음."""
    out, params, st = law_world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / "boundary.py"
    body = f.read_text(encoding="utf-8")
    old = 'NEAR_RELAXED_TASKS = frozenset({"article_number"})'
    assert old in body
    f.write_text(body.replace(old, "NEAR_RELAXED_TASKS = frozenset()", 1), encoding="utf-8")
    rc, st2, log = L.run("build", params, out, tmp_path / "neg", src=src)
    assert rc == 0, log
    assert not _t9(out, st2, "sft")
    m = json.loads((out / st2["sft"] / "measures.json").read_text())
    assert m["trainset.boundary"]["by_task"]["article_number"]["eval_similar"] >= 1
    print("완화 끔 →", m["trainset.boundary"]["by_task"]["article_number"]["eval_similar"], "건 뺌")


def test_negative_postcheck_still_flags_unrelaxed_near_rows(law_world, tmp_path):
    """음성 대조: 사후 검사가 완화 판정을 하지 않는 판(near_relaxed_row 가 늘 거짓)이면 완화로 남은 행을 근접으로 잡음 — 사후 검사가 일을 함."""
    out, params, _st = law_world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / "checks.py"
    body = f.read_text(encoding="utf-8")
    old = "if res.near and not near_relaxed_row(r, ctx.bd):"
    assert old in body
    f.write_text(body.replace(old, "if res.near:", 1), encoding="utf-8")
    rc, st, log = L.run("build", params, out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("사후 검사 완화 끔 →", rc, items)
    assert rc != 0 and "trainset.near_recheck" in items


# ───────────────────────────── D2-0510 ③ 같은 법령 의심 항목 ─────────────────────────────


def _suspect_world():
    """보존 L1 제5조의 질문만 꼴 밴드를 그대로 가진 봉인 항목(완전 일치 열쇠는 달라 주인을 못 되짚음 — 변형) — 같은 법령의 다른 조(제2조·제8조)가 근접으로 걸림."""
    text = L.law_text(L.LAW1_ARTS)
    arts = {a.key: a for a in A.judge(text)}
    q5 = NH.norm(D.ARTICLE_TMPL.format(law="가상법", title=arts["제5조"].title))
    rows = [{"exact_key": "sha256:variant", "len_norm": len(q5), "bands": NH.bands_of(q5)}]
    return text, arts, NH.NearIndex.from_rows(rows, {}), BD.HeldView(items={("law:L1", "제5조")})


def test_near_overlaps_units():
    text, _arts, idx, held = _suspect_world()
    law = [("law:L1", "가상법", text)]
    assert BD.near_owners(idx, law, [held]) == {}  # 주인 미복원
    assert BD.near_overlaps(idx, law, [held], [], BD.SUSPECT_BAND_OVERLAP) == {0: {"law:L1": 16}}
    assert BD.near_overlaps(idx, law, [held], [0], 1) == {}  # 주인을 복원한 항목은 셈 밖
    assert BD.near_overlaps(idx, law, [held], [], 17) == {}  # 임계 위
    assert BD.near_overlaps(idx, law, [BD.HeldView()], [], 1) == {}  # 보존 조가 없으면 없음


def test_suspect_same_law_class_and_relaxation():
    text, arts, idx, held = _suspect_world()
    sus = {0: frozenset({"law:L1"})}
    bd = BD.Boundary(
        held, held, BD.HeldView(), set(), None, None, idx, 3, [],
        near_owner={}, owners_ready=True, near_suspect=sus,
    )  # fmt: skip
    q = D.ARTICLE_TMPL.format(law="가상법", title=arts["제2조"].title)
    assert bd.near_owner_class(q, [], "law:L1") == "suspect_same_law"
    assert bd.near_owner_class(q, [], "law:L2") == "not_law_item"
    # 같은 법령 의심은 완화하지 않고 근접으로 뺌, 다른 법령은 그대로 완화
    assert bd.by_text(q, "제2조", None, [], task="article_number", owner_doc="law:L1")[:2] == (
        "eval_similar",
        "band",
    )
    assert bd.by_text(q, "제2조", None, [], task="article_number", owner_doc="law:L2") == (
        None,
        None,
        "not_law_item",
    )
    # 의심 표시가 없으면(임계 미달) 옛 규칙대로 완화
    plain = BD.Boundary(
        held, held, BD.HeldView(), set(), None, None, idx, 3, [], near_owner={}, owners_ready=True
    )  # fmt: skip
    assert plain.by_text(q, "제2조", None, [], task="article_number", owner_doc="law:L1") == (
        None,
        None,
        "not_law_item",
    )
    # 완전 일치 주인이 다른 법령이어도 같은 법령 의심 항목이 하나라도 걸리면 같은 법령 쪽
    two = BD.Boundary(
        held, held, BD.HeldView(), set(), None, None, idx, 3, [],
        near_owner={5: "law:L2"}, owners_ready=True, near_suspect=sus,
    )  # fmt: skip
    assert two.near_owner_class(q, [], "law:L1") == "suspect_same_law"


@pytest.fixture(scope="module")
def suspect_world(tmp_path_factory):
    """법령 세계 + 보존 L1 제5조 변형 봉인 항목 — L1 제2조·제8조 T9 후보가 근접으로 걸리나 주인은 되짚지 못함."""
    out = tmp_path_factory.mktemp("d0510law") / "output"
    p = L.make_world(out)
    _text, arts, _idx, _held = _suspect_world()
    q5 = NH.norm(D.ARTICLE_TMPL.format(law="가상법", title=arts["제5조"].title))
    rows = [
        *L.near_entries(),
        {"bands": NH.bands_of(q5), "eval_ref": "e-sus", "exact_key": "sha256:variant", "len_norm": len(q5), "suite": "x"},
    ]  # fmt: skip
    head = {"counts": {"items": len(rows)}, "rules": {**NH.RULES, "tmpl": {"affixes": {}}}}
    ni = L.write_artifact(
        out, tool="pbench", name="near-index-v01", type_="overlap_index",
        shards={"items": rows}, jsons={"index.json": head},
    )  # fmt: skip
    params = dict(p["law"], near_index=ni)
    rc, st, log = L.run("build", params, out, out.parent / "run-law-sus")
    assert rc == 0, log
    return out, params, st


def _t9_l1(out, st, role, art):
    return [
        r
        for r in L.records(out, st[role])
        if r["task_name"] == "article_number"
        and r["meta"]["source_doc_id"] == "law:L1"
        and r["meta"]["unit_key"] == art
    ]


def test_t9_suspect_same_law_is_dropped_and_measured(suspect_world):
    out, _p, st = suspect_world
    for art in ("제2조", "제8조"):
        assert not _t9_l1(out, st, "sft", art) and not _t9_l1(out, st, "rl", art)
    m = json.loads((out / st["sft"] / "measures.json").read_text())
    b = m["trainset.boundary"]
    assert b["near_owner"]["article_number"]["suspect_same_law"] >= 2
    assert b["near_owner"]["article_number"]["same_law"] == 0
    assert b["by_task"]["article_number"]["eval_similar"] >= 2


def test_negative_suspect_threshold_off_keeps_the_candidates(suspect_world, tmp_path):
    """음성 대조: 의심 임계를 막는 판(임계 99)은 같은 후보를 완화해 둠 — 산출에 들어오고 near_kept 로 셈."""
    out, params, _st = suspect_world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / "boundary.py"
    body = f.read_text(encoding="utf-8")
    old = f"SUSPECT_BAND_OVERLAP = {BD.SUSPECT_BAND_OVERLAP}\n"
    assert old in body
    f.write_text(body.replace(old, "SUSPECT_BAND_OVERLAP = 99\n", 1), encoding="utf-8")
    rc, st2, log = L.run("build", params, out, tmp_path / "neg", src=src)
    assert rc == 0, log
    assert _t9_l1(out, st2, "sft", "제2조") and _t9_l1(out, st2, "sft", "제8조")
    m = json.loads((out / st2["sft"] / "measures.json").read_text())
    assert m["trainset.boundary"]["near_kept"]["article_number"]["not_law_item"] >= 2


# ───────────────────────────── ⑥ MRC 중복 지문 다시 넣기 ─────────────────────────────


def _dup(rep: str, *, reserved: bool = False) -> dict:
    return {
        "kind": "exact",
        "cluster": "c",
        "rep_id": rep,
        "of_reserved": reserved,
        "jaccard": None,
    }


def _mark(did: str, cid: str, dup: dict | None, ev: str | None) -> dict:
    return {
        "id": did, "unit": "doc", "source": "aihub_mrc016", "input": cid, "dup": dup,
        "eval": ({"kind": ev, "spans": [], "eval_refs": ["e"]} if ev else None),
        "flags": [], "hygiene": None,
    }  # fmt: skip


def test_dup_only_passage_units():
    doc = {"_prep_events": {"duplicate": 1}}
    base = {"id": "d", "dup": _dup("r"), "eval": None, "flags": []}
    assert QT.dup_only_passage(doc, base) is True
    assert QT.dup_only_passage(doc, None) is False  # 표시를 못 읽으면 보수 쪽
    assert (
        QT.dup_only_passage(doc, {**base, "eval": {"kind": "item", "spans": [], "eval_refs": []}})
        is False
    )  # 중복 뒤에 가려진 평가 겹침
    assert QT.dup_only_passage(doc, {**base, "flags": ["hygiene_fail"]}) is False
    assert (
        QT.dup_only_passage(
            doc, {**base, "eval": {"kind": "passage", "spans": [], "eval_refs": []}}
        )
        is True
    )  # 지문 구간 지움은 뷰가 이미 처리(span_cut)
    assert QT.dup_only_passage({"_prep_events": {"reserved_duplicate": 1}}, base) is False
    assert QT.dup_only_passage({"_prep_events": {"duplicate": 1, "reserved_doc": 1}}, base) is False
    assert QT.dup_only_passage({"_prep_events": {"duplicate": 1, "empty_view": 1}}, base) is False
    assert QT.dup_only_passage({"_prep_events": {}}, base) is False


@pytest.fixture(scope="module")
def mrc_world(tmp_path_factory):
    """MRC 016 세계에 문서 표시 셋 — D03 중복만(다시 넣음) · D04 중복 + 평가 겹침(그대로 뺌) · D05 보존 문서의 중복(그대로 뺌)."""
    out = tmp_path_factory.mktemp("d0505mrc") / "output"
    params = Q.make_qa_world(out)
    p = params["aihub_mrc016"]
    cc, qc = p["clean"]["content_id"], p["qa"]["content_id"]
    entries = sorted(
        [
            _mark("aihub_mrc016:D03", cc, _dup("aihub_mrc016:D01"), None),
            _mark("aihub_mrc016:D04", cc, _dup("aihub_mrc016:D01"), "item"),
            _mark("aihub_mrc016:D05", cc, _dup("aihub_mrc016:D01", reserved=True), None),
        ],
        key=lambda e: e["id"],
    )
    head = {
        "rules": {"fixture": True},
        "inputs": [{"content_id": c} for c in (cc, qc)],
        "counts": {"marked_docs": len(entries), "marked_records": 0},
    }
    mk = L.write_artifact(
        out, tool="prep", name="clean-marks", type_="clean_marks",
        shards={"marks": entries}, jsons={"marks.json": head},
    )  # fmt: skip
    p = dict(p, marks=mk)
    rc, st, log = L.run("build", p, out, out.parent / "run-mrc")
    assert rc == 0, log
    return out, p, st


def _qa_ids(out, st, role):
    return {r["meta"]["qa_ref"]["qa_id"] for r in L.records(out, st[role])}


def test_mrc_dup_only_passage_is_readmitted_others_stay_out(mrc_world):
    out, _p, st = mrc_world
    m = json.loads((out / st["sft"] / "measures.json").read_text())
    b = m["trainset.boundary"]
    ids = _qa_ids(out, st, "sft")
    assert "qa:aihub_mrc016:S3" in ids  # D03: 중복 표시로만 빠진 지문 → 다시 들어옴
    assert "qa:aihub_mrc016:S4" not in ids  # D04: 중복 + 평가 겹침 → 뺌
    assert "qa:aihub_mrc016:S5" not in ids  # D05: 보존 문서의 중복 → 뺌
    assert b["passage_dup_kept"]["mrc_span"] == 1
    why = b["marked_why"]["mrc_span"]
    assert why.get("passage:duplicate") == 1 and why.get("passage:reserved_duplicate") == 1
    assert "qa:aihub_mrc016:S3" in _qa_ids(out, st, "rl")


def test_negative_postcheck_flags_readmitted_dup_passage(mrc_world, tmp_path):
    """음성 대조: 사후 검사가 중복 지문을 다시 쓴 것으로 봐 주지 않는 판이면 다시 넣은 행을 「학습 뷰에서 빠진 문서의 과제」로 잡음."""
    out, p, _st = mrc_world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / "checks.py"
    body = f.read_text(encoding="utf-8")
    old = '            and QT.dup_only_passage(x, ctx.marks.get(cid, "doc", str(x["id"])))\n'
    assert old in body
    f.write_text(body.replace(old, "            and False\n", 1), encoding="utf-8")
    rc, st, log = L.run("build", p, out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("중복 지문 판정 끔 →", rc, items)
    assert rc != 0 and "trainset.marks_recheck" in items


def test_negative_readmission_off_drops_it(mrc_world, tmp_path):
    """음성 대조: 다시 넣기를 끈 판(_mrc 가 dup_passage_ok 를 안 줌)은 같은 기록을 B5 로 뺌."""
    out, p, _st = mrc_world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / "qatasks.py"
    body = f.read_text(encoding="utf-8")
    old = "_base(r, task, w, dup_passage_ok=True)"
    assert old in body
    f.write_text(body.replace(old, "_base(r, task, w)", 1), encoding="utf-8")
    rc, st, log = L.run("build", p, out, tmp_path / "neg", src=src)
    assert rc == 0, log
    assert "qa:aihub_mrc016:S3" not in _qa_ids(out, st, "sft")
