# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset cpt 4지 새 꼴 자기 시험(최소) — 사람 결정 D2-0679 ①(계약 §19.15): 수치 4지 `value_choice` · 참조조문 4지 `cited_article_choice` ·
죄명 4지 `charge_choice`. 조 제목 → 조 번호 4지는 기존 `article_number`.

계약 수용 시험의 정식 판·골든은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음(음성 대조 포함) — 지어낸 글(실데이터 없음).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import trainset_cpt8fix as Y
import trainset_cptfix as X
import trainset_testlib as L
from pmodel_trainset import _frame as F
from pmodel_trainset import cpt as CP
from pmodel_trainset import cptdocs as CD
from pmodel_trainset import cptforms as CF
from pmodel_trainset import qatasks as QT

# ───────────────────────────── 수치 4지 ─────────────────────────────

V_ARTS = [
    ("제1조", "신고", "신고인은 사유가 생긴 날부터 30일 이내에 신고하여야 한다."),
    (
        "제2조",
        "통지",
        "관청은 신고를 받은 날부터 14일 이내에 결과를 알려야 한다. 다만, 연장하는 경우에는 7일 이내에 알린다.",
    ),
    ("제3조", "열람", "기록은 청구하면 10일 이내에 열람하게 하여야 한다."),
    ("제4조", "보존", "관청은 기록을 60일 이상 보존하여야 한다."),
    ("제5조", "이의", "이의는 처분을 안 날부터 90일 이내에 하여야 한다."),
    ("제6조", "위원", "위원회는 위원 9명 이내로 구성한다."),
]


def _vdoc() -> dict[str, Any]:
    return L._doc("law:V1", "law", "law_main", L.law_text(V_ARTS), {"법령명_한글": "가상기한법"})  # noqa: SLF001


def test_value_choice_options_from_same_law_same_unit():
    """오답 셋 = 같은 법령의 같은 단위 다른 값 · 정답과 같은 값 없음 · 같은 조 본문에 있는 값 없음(제2조 14일 ↔ 7일) · 보기 넷 서로 다름 · 정답 자리 = key."""
    cs = [c for c in CF.law_doc_cands(_vdoc(), {"value_choice"}, 0) if c.form == "value_choice"]
    ok = [c for c in cs if c.reason is None]
    assert ok, [(c.unit_key, c.reason) for c in cs]
    for c in ok:
        assert len(c.options) == 4 and len(set(c.options)) == 4
        assert c.options["ABCD".index(c.key)] == c.answer
        wrong = set(c.options) - {c.answer}
        assert all(w.endswith("일") for w in wrong)
        art = dict((k, b) for k, _t, b in V_ARTS)[c.unit_key]
        assert not any(w in art for w in wrong), (c.unit_key, wrong)
        assert c.near_opts == c.options
        assert CF.BLANK in c.question and c.answer not in c.question
    # 제2조 14일: 같은 조 7일은 오답에 못 옴
    (c14,) = [c for c in ok if c.answer == "14일"]
    assert "7일" not in c14.options
    # 명(제6조 9명)은 같은 단위 다른 값이 없음 → too_few_options(×2·÷2 같은 지어낸 값 없음)
    (c9,) = [c for c in cs if c.answer == "9명"]
    assert c9.reason == "too_few_options" and c9.options is None


def test_value_choice_negative_control_scope(monkeypatch):
    """음성 대조: 같은 조 본문 대조를 끄면(scope = 빈 글) 제2조 14일 보기에 같은 조 7일이 들어올 수 있음 — 대조가 실제로 일함."""
    orig = CF.value_wrongs
    monkeypatch.setattr(
        CF, "value_wrongs", lambda v, dv, seed, slot, scope: orig(v, dv, seed, slot, "")
    )
    got = set()
    for seed in range(12):
        for c in CF.law_doc_cands(_vdoc(), {"value_choice"}, seed):
            if c.form == "value_choice" and c.answer == "14일" and c.reason is None:
                got |= set(c.options)
    print("대조 끔 — 14일 보기에 든 값", sorted(got))
    assert "7일" in got


def test_choice_positions_balanced():
    """정답 자리 = sha256("pos:<seed>:<id>") 의 4 나머지 — 4,000 개에서 자리마다 25% ± 2.5%p."""
    n = 4000
    cnt = Counter(
        CF.choice_options("정답", ["가", "나", "다"], 0, f"cpt:x:d{i}::0-1")[1] for i in range(n)
    )
    assert set(cnt) == set("ABCD")
    assert all(abs(v / n - 0.25) < 0.025 for v in cnt.values()), cnt


def test_old_forms_unchanged_markers():
    """옛 꼴만 내면 규칙 판·틀 판·장부 이름이 옛 그대로(끝난 산출 바이트 같음 — [compat]) · 4지 새 꼴을 내면 cpt-rule-2·장부 사유 셋 더함."""
    assert CP.drop_names(CF.LAW_FORMS) == CP.DROP_NAMES
    assert set(CP.drop_names([*CF.LAW_FORMS, "value_choice"])) - set(CP.DROP_NAMES) == set(
        CF.CHOICE_DROPS
    )
    assert (
        CP.rule_version_of("value_cloze") == "cpt-rule-1"
        and CP.rule_version_of("value_choice") == "cpt-rule-2"
    )
    assert all(
        CF.CPT_FORMS_V1[f] == (True, False) for f in CF.CHOICE_FORMS
    )  # 보기 꼴 = 판정 과제 꼴 (가)
    assert "value_choice" not in CF.LAW_FORMS and "value_choice" in CF.SOURCE_FORMS["law"]
    assert not set(CF.CHOICE_FORMS) & set(
        CF.SOURCE_FORMS["aihub_115"]
    )  # 판결류는 수치 꼴을 내지 않음


# ───────────────────────────── 참조조문 4지 ─────────────────────────────


def test_cited_article_choice_near_articles_from_statute():
    """R1 「가상법 제4조」 — 보기 = 같은 법령(statute)의 다른 조로 한 자리만 바꾼 글 · 모두 statute 에 있는 조 · 서로 다름. R4(statute 에 없는 법령) → tf_no_target."""
    st = QT.StatuteIndex.of_docs(L.law_docs())
    docs = {d["id"]: d for d in Y.prec_docs()}
    cs = {c.doc_id: c for c in CD.prec_doc_cands(docs["prec:R1"], {"cited_article_choice"}, 0, st)}
    c = cs["prec:R1"]
    assert c.reason is None, c.reason
    assert c.answer == "가상법 제4조" and c.options["ABCD".index(c.key)] == c.answer
    keys = set(st.by_name["가상법"][0].arts)
    for o in c.options:
        assert o.startswith("가상법 제") and o.split(" ")[1] in keys
    assert len(set(c.options)) == 4
    (c4,) = CD.prec_doc_cands(docs["prec:R4"], {"cited_article_choice"}, 0, st)
    assert c4.reason == "tf_no_target"
    (c1n,) = CD.prec_doc_cands(docs["prec:R1"], {"cited_article_choice"}, 0, None)
    assert c1n.reason == "tf_no_target"  # statute 없으면 짓지 않음


def test_cited_article_choice_skips_article_shown_in_issue():
    """판시사항이 조를 말하면(「가상법 제4조의 취지」) 그 언급은 바꾸지 않음 — 다른 언급(제6조)을 바꿈. 바꿀 언급이 없으면 answer_in_prompt(실데이터 표본 사례)."""
    st = QT.StatuteIndex.of_docs(L.law_docs())
    d = Y._prec(
        "R9",
        "가상취지확인",
        "가상법 제4조의 취지와 열람 기간(적극)",
        "관청은 열람하게 하여야 한다.",
        "가상법 제4조, 제6조",
    )  # noqa: SLF001
    (c,) = CD.prec_doc_cands(d, {"cited_article_choice"}, 0, st)
    assert c.reason is None and all("가상법 제4조, " in o for o in c.options), c.options
    d2 = Y._prec(
        "R8",
        "가상취지확인",
        "가상법 제4조의 취지(적극)",
        "관청은 열람하게 하여야 한다.",
        "가상법 제4조",
    )  # noqa: SLF001
    (c2,) = CD.prec_doc_cands(d2, {"cited_article_choice"}, 0, st)
    assert c2.reason == "answer_in_prompt"


# ───────────────────────────── 죄명 4지 ─────────────────────────────

CHARGES = ["사기", "횡령", "배임", "절도", "강도", "업무상횡령"]


def _crim(k: int, name: str, summary: str) -> dict[str, Any]:
    t = f"# {name} [90도{k}]\n\n" + L.prec_text(
        f"{name}에 관한 쟁점 {k}의 판단 기준", summary, None
    )
    return L._doc(f"prec:K{k}", "precedent", "precedent", t, {"사건명": name, "사건종류명": "형사"})  # noqa: SLF001


def _crim_docs() -> list[dict[str, Any]]:
    out = []
    k = 0
    for name in CHARGES:
        for _ in range(CD.CHARGE_MIN_FREQ):
            k += 1
            out.append(_crim(k, name, f"이 사건은 {name}죄의 성립을 다룬다."))
    out.append(_crim(900, "사기·횡령", "다른 사람을 속여 재물을 받으면 사기죄가 성립한다."))
    out.append(
        _crim(901, "사기", "사기죄는 기망으로 재물을 받으면 성립하고 사기죄의 본질은 기망에 있다.")
    )
    out.append(
        _crim(902, "사기", "물건을 맡은 사람이 이를 써 버리면 사기죄가 아니라 횡령죄가 성립한다.")
    )
    out.append(_crim(903, "사기", "피고인의 행위는 사기죄가 성립하지 아니한다."))
    out.append(_crim(904, "사기", "피고인은 사기죄의 죄책을 면할 수 없다."))
    out.append(
        _crim(905, "도검", "도검을 가진 사람은 신고하여야 한다.")
    )  # 풀 밖(문서 글에 「도검죄」 없음)
    return out


def test_charge_pool_and_rules():
    docs = _crim_docs()
    pool = CD.ChargePool.of_docs(docs)
    assert set(pool.names) == set(CHARGES)  # 「도검」 은 빈도·「…죄」 꼴 둘 다 미달
    assert "횡령" in pool.cooc["사기"]  # 「사기·횡령」 함께 기소
    got = {
        c.doc_id: c
        for d in docs[-6:]
        for c in CD.prec_doc_cands(d, {"charge_choice"}, 0, None, pool)
    }
    c0 = got["prec:K900"]
    assert c0.reason is None and c0.answer == "사기"
    assert c0.options["ABCD".index(c0.key)] == "사기" and len(set(c0.options)) == 4
    assert pool.freq["사기"] > pool.freq["절도"] == CD.CHARGE_MIN_FREQ
    c1 = got["prec:K901"]  # 같은 죄명 두 번 — 둘 다 빈칸
    assert c1.reason is None and c1.question.count(CF.BLANK) == 2 and "사기" not in c1.question
    assert got["prec:K902"].reason == "multi_charge"
    assert got["prec:K903"].reason == "negated"
    assert got["prec:K904"].reason is None  # 「면할 수 없」 은 긍정
    # 부분 문자열 관계 죄명(횡령 ↔ 업무상횡령)은 서로의 오답이 되지 않음
    for d in docs:
        for c in CD.prec_doc_cands(d, {"charge_choice"}, 0, None, pool):
            if c.reason is None and c.answer in ("횡령", "업무상횡령"):
                assert not {"횡령", "업무상횡령"} <= set(c.options), c.options


def test_charge_negative_control_negation(monkeypatch):
    """음성 대조: 부정 표지 규칙을 끄면 「사기죄가 성립하지 아니한다」 가 문항이 됨."""
    monkeypatch.setattr(CD, "NEGATION", re.compile(r"(?!x)x"))
    docs = _crim_docs()
    pool = CD.ChargePool.of_docs(docs)
    (c,) = CD.prec_doc_cands(docs[-3], {"charge_choice"}, 0, None, pool)
    print("부정 규칙 끔 —", c.reason, c.question.replace("\n", " "))
    assert c.reason is None


# ───────────────────────────── 실행·사후 검사(종단) ─────────────────────────────


def _run(tmp: Path, which: str, forms: list[str]):
    out = tmp / "output"
    w = X.make_world(out) if which == "law" else Y.make_world(out, which)
    w["params"]["forms"] = forms
    rc, st, log = L.run("cpt", w["params"], out, tmp / f"run-{which}")
    assert rc == 0, log
    rows = list(F.iter_shards(out / st["cptqa"] / "records"))
    m = json.loads((out / st["cptqa"] / "measures.json").read_text())
    return rows, m


def test_e2e_precedent_choice(tmp_path):
    rows, m = _run(tmp_path, "precedent", [*Y.PREC_FORMS, "cited_article_choice", "charge_choice"])
    ch = [r for r in rows if r["qa"]["form"] == "cited_article_choice"]
    assert ch, Counter(r["qa"]["form"] for r in rows)
    for r in ch:
        assert r["flags"]["judged_task_like"] is True and r["meta"]["rule_version"] == "cpt-rule-2"
        assert r["qa"]["options"]["ABCD".index(r["qa"]["key"])] == r["qa"]["answer"]
    old = [r for r in rows if r["qa"]["form"] not in CF.CHOICE_FORMS]
    assert all(r["meta"]["rule_version"] == "cpt-rule-1" for r in old)
    cpt = m["trainset.cpt"]
    assert cpt["rule_version"] == "cpt-rule-2" and cpt["template"] == "cpt-tmpl-2"
    assert sum(cpt["choice_key_positions"]["cited_article_choice"].values()) == len(ch)
    assert set(CF.CHOICE_DROPS) <= set(m["trainset.ledger"]["dropped"])
    assert not F.ledger_closure_problems(m["trainset.ledger"])


def test_e2e_law_old_forms_have_no_choice_fields(tmp_path):
    """옛 꼴만 — measures 에 4지 칸·새 장부 사유 없음, 규칙 판 cpt-rule-1(끝난 산출과 같은 꼴)."""
    rows, m = _run(tmp_path, "law", list(CF.LAW_FORMS))
    assert {r["meta"]["rule_version"] for r in rows} == {"cpt-rule-1"}
    cpt = m["trainset.cpt"]
    assert "choice_key_positions" not in cpt and cpt["rule_version"] == "cpt-rule-1"
    assert not set(CF.CHOICE_DROPS) & set(m["trainset.ledger"]["dropped"])


@pytest.mark.parametrize("bad", ["value_choice"])
def test_judgment_sources_reject_choice(tmp_path, bad):
    """판결류(수치 꼴을 내지 않는 원천)에 수치 4지 → param_invalid(실행 거부)."""
    out = tmp_path / "output"
    w = Y.make_world(out, "judgment")
    w["params"]["forms"] = [*w["params"]["forms"], bad]
    rc, _st, log = L.run("cpt", w["params"], out, tmp_path / "run-j")
    assert rc != 0 and "param_invalid" in log, log[-2000:]


def test_charge_reversal_dropped():
    """「…죄를 인정한 원심판결을 파기한 사례」 — 판단을 뒤집는 문장은 negated(data-engineer 검증 약 5%)."""
    docs = _crim_docs()
    pool = CD.ChargePool.of_docs(docs)
    d = _crim(906, "사기", "증거 없이 사기죄를 인정한 원심판결을 파기한 사례.")
    (c,) = CD.prec_doc_cands(d, {"charge_choice"}, 0, None, pool)
    assert c.reason == "negated"


def test_cited_rank_balanced():
    """참조조문 4지 — 정답 번호 순위(보기 넷 가운데 작은 쪽부터)가 고름: 가운데 둘 비율이 우연(50%) 근처(처음 판 80.7% — data-engineer 검증)."""
    keys = [f"제{n}조" for n in range(1, 41)]
    ranks = Counter()
    for j in range(400):
        art = keys[20]
        pick = CD._rank_balanced(art, [k for k in keys if k != art], keys, 20, 0, f"s{j}")  # noqa: SLF001
        nums = sorted(CD._art_num(k) for k in [*pick, art])  # noqa: SLF001
        ranks[nums.index(CD._art_num(art))] += 1  # noqa: SLF001
    assert all(70 <= ranks[r] <= 130 for r in range(4)), ranks
    # 가장자리 조(제1조)는 작은 쪽이 없어 순위 0 으로 물러섬
    pick = CD._rank_balanced("제1조", keys[1:], keys, 0, 0, "edge")  # noqa: SLF001
    assert pick is not None and all(CD._art_num(k) > (1, 0) for k in pick)  # noqa: SLF001


def test_cited_bare_article_in_issue():
    assert CD._bare_article_in("제125조", "민법 125조의 표현대리 성립 여부")  # noqa: SLF001
    assert not CD._bare_article_in("제12조", "민법 125조의 표현대리")  # noqa: SLF001
    assert not CD._bare_article_in("제125조", "민법 125조의2 의 적용")  # noqa: SLF001
    assert CD._bare_article_in("제125조의2", "민법 125조의 2 의 적용")  # noqa: SLF001


def test_value_choice_split_number_and_zero_year():
    arts = [
        ("제1조", "벌금", "위반한 자는 1천500만원 이하의 벌금에 처한다."),
        ("제2조", "과태료", "위반한 자는 300만원 이하의 과태료를 부과한다."),
        ("제3조", "과태료2", "위반한 자는 200만원 이하의 과태료를 부과한다."),
        ("제4조", "과태료3", "위반한 자는 100만원 이하의 과태료를 부과한다."),
        ("제5조", "과태료4", "위반한 자는 50만원 이하의 과태료를 부과한다."),
    ]
    doc = L._doc("law:S1", "law", "law_main", L.law_text(arts), {"법령명_한글": "가상벌칙법"})  # noqa: SLF001
    cs = {
        c.unit_key: c
        for c in CF.law_doc_cands(doc, {"value_choice"}, 0)
        if c.form == "value_choice"
    }
    assert cs["제1조"].reason == "split_number" and cs["제1조"].answer == "500만원"
    assert cs["제2조"].reason is None  # 쪼개지지 않은 값은 그대로 4지
    v = CF.Val(0, 3, "07", "", "", "", "년", "이내", 3, 5)
    w = [CF.Val(0, 3, x, "", "", "", "년", "이내", 3, 5) for x in ("07", "1", "2", "3", "00")]
    assert not {"07년", "00년"} & set(
        CF.value_wrongs(CF.Val(0, 2, "5", "", "", "", "년", "이내", 2, 4), w, 0, "s", "")
    )
    assert v.text == "07년"
