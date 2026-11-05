# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""derive 판 2 수용 시험 DV-09~DV-14(docs/tools/derive.md §11·§14, 결정 D2-0230·D2-0231) — test-engineer.

기대값은 계약 문안에서 따로 계산한다(조문 제목 = 원천 헤딩 괄호 안, 열쇠 = 계약의 sha256 식, 외삽 = 공통 §A3 판 2 식).
구현을 읽어 가정을 옮기지 않음. 음성 대조는 전부 임시 사본·별도 출력 루트(fork)에서만 — 원본 구현·출력은 건드리지 않는다.

DV-12 의 mix 쪽(「같은 법령으로 지은 train 기록이 mix 판 2 에서 title_answer 열쇠에 걸려 빠짐」, MX-07)은 이번 시험의 범위 밖 —
mix 계약 시험(MX-07~14)은 다른 test-engineer 몫이라 derive → pbench holdout 한 쌍까지만 본다.
DV-13 의 판 1 줄은 fixtures/derive_v1_golden.json(생성: fixtures/gen_v1_golden.py — 판 1 구현을 git 에서 꺼내 돌린 digest).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
GOLDEN = Path(__file__).resolve().parent / "fixtures" / "derive_v1_golden.json"


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
mu = V.mu
pytestmark = pytest.mark.slow
TITLE_POLICY_ITEM = "derive.title_policy"
NAMES = {k: V.NAMES[k] for k in ("suite_easy", "suite_main", "blocklist")}


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("dv2_up")))  # pbench ids 부터 진짜 사슬


@pytest.fixture(scope="module")
def sample_ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("dv2_sample")), limit=2)  # 모든 단계가 표본


# ───────────────────────────── 보조 ─────────────────────────────


def _title_of(ch, doc_id: str, key: str) -> str:
    """원천 문서의 헤딩 괄호 안 제목(계약 §3.1 — 독립 계산)."""
    doc = next(d for d in V.docs_of(ch.up, "law") if d["id"] == doc_id)
    return next(a["title"] for a in V.articles(doc["text"]) if a["key"] == key)


def _items(d: Path) -> list[dict]:
    return V.rows(d, "items")


def _records(d: Path) -> list[dict]:
    return V.rows(d, "records")


def _fork(ch: V.Chain, tmp_path: Path, name: str) -> V.Chain:
    return ch.fork(tmp_path / name)


def _patched_derive(tmp_path: Path, edits: dict[str, list[tuple[str, str]]]) -> dict[str, str]:
    """tools/derive 를 임시 위치(<tmp>/tools/derive — _frame.ROOT 가 parents[4])에 복사해 문자열을 고친 사본의 env.

    edits = {src 아래 상대 경로: [(옛 글, 새 글)]}. 옛 글이 없으면 시험이 낡은 것이라 실패시킨다."""
    root = tmp_path / "patched"
    dst = root / "tools" / "derive"
    shutil.copytree(
        REPO / "tools" / "derive",
        dst,
        ignore=shutil.ignore_patterns("__pycache__", "tests", ".pytest_cache"),
    )
    for rel, pairs in edits.items():
        f = dst / "src" / rel
        text = f.read_text(encoding="utf-8")
        for old, new in pairs:
            assert old in text, f"{rel} 에 고칠 글이 없음(시험이 낡음): {old!r}"
            text = text.replace(old, new)
        f.write_text(text, encoding="utf-8")
    return {"PYTHONPATH": f"{dst / 'src'}:{V.NETBLOCK}"}


def _tamper(ch: V.Chain, d: Path, name: str, *, sub: str, rows_fn=None, measures_fn=None) -> Path:
    """산출물 사본의 줄·measures 를 고쳐 spine 쓰기 규약으로 다시 확정한 것(내용만 틀림)."""

    def mutate(p: Path) -> None:
        if rows_fn is not None:
            rows = V.rows(p, sub)
            rows_fn(rows)
            V.write_rows(p, sub, rows)
        if measures_fn is not None:
            m = V.read_json(p / "measures.json")
            measures_fn(m)
            (p / "measures.json").write_text(
                json.dumps(m, ensure_ascii=False, sort_keys=True), encoding="utf-8"
            )

    return V.recommit(d, mutate, out=ch.out, name=name)


def _postcheck_failed(ch: V.Chain, d: Path) -> set[str]:
    """개발 명령 postcheck 의 `FAIL <검사 이름>:` 줄들의 이름 집합(rc 0 이면 비어 있어야 함)."""
    r = V.run_postcheck("derive", d, out=ch.out)
    names = set(re.findall(r"^FAIL ([\w.]+):", r.log, flags=re.M))
    assert (r.rc == 0) == (not names), r.brief()
    return names


# ───────────────────────────── DV-09 제목 필드·측정 ─────────────────────────────


def test_dv_09_title_field_and_measure(ch) -> None:
    """DV-09: 조문 번호 후보·학습 기록마다 title 이 있고 원천 헤딩의 조문 제목과 글자까지 같음(질문에 끼운 것과도 같음),
    판시사항 극성은 후보·기록 모두 키 없음, derive.titles 가 과제별 policy·with_title·without_title 을 맞게 셈."""
    law_items = [i for i in _items(ch.bench("law")) if i["task"] == "article_number"]
    law_recs = _records(ch.train("law"))
    assert law_items and law_recs
    for it in law_items:
        want = _title_of(ch, it["source_doc_id"], it["unit_key"])
        assert it["title"] == want, (it["id"], it["title"], want)
        assert f"「{want}」" in it["prompt"]["question"]
        assert "「{" not in it["title"] and not any(  # 법령 이름은 들지 않음
            d["metadata"]["src"]["법령명_한글"] in it["title"] for d in V.docs_of(ch.up, "law")
        )
    for r in law_recs:
        want = _title_of(ch, r["meta"]["source_doc_id"], r["meta"]["unit_key"])
        qa = r["meta"]["qa"]
        assert set(qa) == {"question", "answer", "title"} and qa["title"] == want, r["id"]
        assert f"「{want}」" in qa["question"]
    prec_items, prec_recs = _items(ch.bench("precedent")), _records(ch.train("precedent"))
    assert prec_items and prec_recs
    assert all("title" not in i for i in prec_items)
    assert all(set(r["meta"]["qa"]) == {"question", "answer"} for r in prec_recs)
    for d, n in (
        (ch.bench("law"), len(law_items)),
        (ch.train("law"), len(law_recs)),
    ):
        got = V.measures(d)["derive.titles"]
        assert got == {
            "article_number": {"policy": "required", "with_title": n, "without_title": 0}
        }
    for d, n in (
        (ch.bench("precedent"), len(prec_items)),
        (ch.train("precedent"), len(prec_recs)),
    ):
        got = V.measures(d)["derive.titles"]
        assert got == {"holding_polarity": {"policy": "none", "with_title": 0, "without_title": n}}


def test_dv_09_negative_title_survives_template_change(ch, tmp_path) -> None:
    """DV-09 음성 대조: 질문 틀 문구를 바꾼 사본(시험 분기) — 정상 구현의 title 은 그대로 맞고 with_title 도 그대로,
    질문에서 정규식으로 떼어 채우는 구현이라면 틀이 바뀌는 순간 title 이 틀려진다(옛 틀 정규식은 0 건 일치)."""
    fk = _fork(ch, tmp_path, "tmpl")
    env = _patched_derive(
        tmp_path,
        {
            "pmodel_derive/tasks.py": [
                (
                    'ARTICLE_TMPL = "「{law}」에서 「{title}」을(를) 정한 조문은 무엇입니까?"',
                    'ARTICLE_TMPL = "{law} 의 조문 중 〔{title}〕 에 해당하는 번호는?"',
                )
            ]
        },
    )
    r = V.run_tool(
        "derive",
        "bench",
        fk.derive_params("law"),
        out=fk.out,
        outputs={"candidates": "law-bench-tmpl2"},
        env=env,
    )
    assert r.rc == 0, r.brief()
    items = _items(r.need("candidates"))
    old = re.compile(r"「[^」]*」에서 「(.+?)」을\(를\) 정한 조문은 무엇입니까\?")
    assert items and all(old.search(i["prompt"]["question"]) is None for i in items)
    for it in items:
        assert it["title"] == _title_of(ch, it["source_doc_id"], it["unit_key"])
        assert f"〔{it['title']}〕" in it["prompt"]["question"]
    got = V.measures(r.need("candidates"))["derive.titles"]["article_number"]
    print("음성 대조(틀 바꿈): 옛 틀 정규식 일치 0 건 · title 은 그대로 맞음 · 측정", got)
    assert got == {"policy": "required", "with_title": len(items), "without_title": 0}


# ───────────────────────────── DV-10 정책 검사 ─────────────────────────────


def test_dv_10_title_policy_postcheck(ch, tmp_path) -> None:
    """DV-10: derive.title_policy — 정상 산출은 통과, required 과제 한 줄에서 title 을 지우거나 비우거나 질문에 없는 글로 바꾸면 실패,
    none 과제에 title(null 포함)을 넣으면 실패, derive.titles 가 산출 줄 수와 다르면 실패. 각 음성 대조는 title_policy 가 직접 잡아야 함."""
    fk = _fork(ch, tmp_path, "policy")
    law_b, law_t = ch.bench("law"), ch.train("law")
    pre_b, pre_t = ch.bench("precedent"), ch.train("precedent")
    for d in (law_b, law_t, pre_b, pre_t):
        assert TITLE_POLICY_ITEM not in _postcheck_failed(fk, d)
        assert _postcheck_failed(fk, d) == set()

    def drop_title(rows):
        rows[0].pop("title")

    def blank_title(rows):
        rows[0]["title"] = ""

    def foreign_title(rows):
        rows[0]["title"] = "질문에 없는 제목"

    def pol_null(rows):
        rows[0]["title"] = None

    def pol_add(rows):
        rows[0]["title"] = "적극"

    def rec_drop(rows):
        rows[0]["meta"]["qa"].pop("title")

    def rec_null(rows):
        rows[0]["meta"]["qa"]["title"] = None

    def rec_pol_add(rows):
        rows[0]["meta"]["qa"]["title"] = "쟁점"

    def meas_count_off(m):
        m["derive.titles"]["article_number"]["with_title"] += 1

    def meas_policy_flip(m):
        m["derive.titles"]["article_number"]["policy"] = "none"

    cases = [
        ("조문 후보 title 지움", law_b, "items", drop_title, None),
        ("조문 후보 title 빈 글", law_b, "items", blank_title, None),
        ("조문 후보 title 이 질문에 없음", law_b, "items", foreign_title, None),
        ("극성 후보 title: null", pre_b, "items", pol_null, None),
        ("극성 후보 title 있음", pre_b, "items", pol_add, None),
        ("조문 기록 meta.qa.title 지움", law_t, "records", rec_drop, None),
        ("조문 기록 meta.qa.title null", law_t, "records", rec_null, None),
        ("극성 기록 meta.qa.title 있음", pre_t, "records", rec_pol_add, None),
        ("measure with_title 이 줄 수와 다름", law_b, "items", None, meas_count_off),
        ("measure policy 가 표와 다름", law_b, "items", None, meas_policy_flip),
    ]
    caught = 0
    for i, (label, d, sub, rows_fn, meas_fn) in enumerate(cases):
        bad = _tamper(fk, d, f"policy-neg-{i}", sub=sub, rows_fn=rows_fn, measures_fn=meas_fn)
        names = _postcheck_failed(fk, bad)
        print(f"음성 대조[{label}]: 실패한 검사 {sorted(names)}")
        assert TITLE_POLICY_ITEM in names, (
            f"{label}: derive.title_policy 가 못 잡음 — {sorted(names)}"
        )
        caught += 1
    print("DV-10 음성 대조 잡힌 수:", caught, "/", len(cases))


def test_dv_10_task_without_policy_row_is_refused(ch, tmp_path) -> None:
    """DV-10(§14.1): 정책 표에 행이 없는 과제는 만들 수 없음 — 조용히 none 이 되지 않고 시작 전에 param_value_not_implemented 로 거부.
    음성 대조(시험 분기): 표에서 극성 행을 뺀 사본으로 기본 과제를 돌림."""
    fk = _fork(ch, tmp_path, "norow")
    env = _patched_derive(
        tmp_path,
        {
            "pmodel_derive/tasks.py": [
                (
                    'TITLE_POLICY = {"article_number": "required", "holding_polarity": "none"}',
                    'TITLE_POLICY = {"article_number": "required"}',
                )
            ]
        },
    )
    r = V.run_tool(
        "derive",
        "bench",
        fk.derive_params("precedent"),
        out=fk.out,
        outputs={"candidates": "prec-bench-norow"},
        env=env,
        run_id="dv10_norow",
    )
    print("음성 대조(정책 표에 행 없음):", r.rc, sorted(r.failure_errors()), r.failure_items())
    assert r.rc == 2 and "param_value_not_implemented" in r.failure_errors(), r.brief()
    assert r.art_dir("candidates") is None


# ───────────────────────────── DV-11 형 검사 ─────────────────────────────


def _nfd(s: str) -> str:
    out = unicodedata.normalize("NFD", s)
    assert out != s
    return out


def test_dv_11_title_type_check(ch, tmp_path) -> None:
    """DV-11: 공유 typechecks 가 title 이 있으면 비지 않은 NFC 문자열일 것을 요구 — 빈 글·null·정수 → required_fields, NFD → text.nfc.
    후보(item.required_fields)와 학습 기록 meta.qa.title(record.required_fields) 모두."""
    from pmodel_derive import typechecks as T

    fk = _fork(ch, tmp_path, "typ")
    law_b, law_t = ch.bench("law"), ch.train("law")
    assert T.check("bench_candidates", law_b, out=fk.out) == {}
    assert T.check("training_jsonl", law_t, out=fk.out) == {}

    def bench_set(v):
        def f(rows):
            rows[0]["title"] = v

        return f

    def rec_set(v):
        def f(rows):
            rows[0]["meta"]["qa"]["title"] = v

        return f

    title0 = _items(law_b)[0]["title"]
    bad_values = [
        ("빈 글", "", "required_fields"),
        ("null", None, "required_fields"),
        ("정수", 7, "required_fields"),
        ("NFD", _nfd(title0), "text.nfc"),
    ]
    caught = 0
    for n, (label, v, want) in enumerate(bad_values):
        for typ, d, sub, setter, prefix in (
            ("bench_candidates", law_b, "items", bench_set, "item"),
            ("training_jsonl", law_t, "records", rec_set, "record"),
        ):
            bad = _tamper(fk, d, f"typ-{prefix}-{n}", sub=sub, rows_fn=setter(v))
            got = T.check(typ, bad, out=fk.out)
            key = want if want == "text.nfc" else f"{prefix}.{want}"
            print(f"음성 대조[{typ} · {label}]: {sorted(got)}")
            assert key in got, f"{typ} {label}: {key} 로 안 잡힘 — {got}"
            caught += 1
    print("DV-11 음성 대조 잡힌 수:", caught, "/", len(bad_values) * 2)


# ───────────────────────────── DV-12 차단 연결(derive → pbench holdout) ─────────────────────────────


def _title_keys(cand_dirs: list[Path]) -> set[str]:
    """후보 줄에서 계약 식(pbench.md §4.3.1)으로 독립 계산한 title_answer 열쇠 집합."""
    keys = set()
    for d in cand_dirs:
        for it in _items(d):
            t = it.get("title")
            if isinstance(t, str) and t:
                s = "title_answer␞" + V.norm1(t) + "␞" + V.norm1(it["answer"]["text"])
                keys.add("sha256:" + hashlib.sha256(s.encode()).hexdigest())
    return keys


def _chain_problems(cands: list[Path], bl: Path) -> list[str]:
    """차단목록 bl 이 후보 cands 의 derive.titles.article_number.with_title 만큼 title_answer 줄을 갖는가(조용한 0 방지)."""
    out: list[str] = []
    with_title = sum(
        (V.measures(c)["derive.titles"].get("article_number") or {}).get("with_title", 0)
        for c in cands
    )
    der = V.rows(bl, "derived")
    lines = [r for r in der if r["kind"] == "title_answer"]
    meas = V.measures(bl)["pbench.blocklist"]
    if len(lines) != with_title:
        out.append(
            f"title_answer 줄 {len(lines)} ≠ derive.titles.article_number.with_title {with_title}"
        )
    if meas["by_kind"]["title_answer"] != len(lines):
        out.append(f"by_kind.title_answer {meas['by_kind']['title_answer']} ≠ 줄 {len(lines)}")
    if {r["key"] for r in lines} != _title_keys(cands) and with_title:
        out.append("title_answer 열쇠 집합이 계약 식 독립 계산과 다름")
    return out


def test_dv_12_derive_to_holdout_blocklist(ch) -> None:
    """DV-12(한 쌍): derive 판 2 bench 후보 → pbench holdout → pbench.blocklist 의 title_answer 줄 수 = 후보의 derive.titles.article_number.with_title,
    열쇠는 계약 식과 같고, 제목 없는 극성 문항은 without_title 로 셈(= derive.titles.holding_polarity.without_title)."""
    cands = [ch.bench("law"), ch.bench("precedent")]
    h = ch.holdout()
    bl = h.need("blocklist")
    assert _chain_problems(cands, bl) == []
    with_title = V.measures(cands[0])["derive.titles"]["article_number"]["with_title"]
    assert with_title > 0
    meas = V.measures(bl)["pbench.blocklist"]
    assert meas["without_title"] == {
        "holding_polarity": V.measures(cands[1])["derive.titles"]["holding_polarity"][
            "without_title"
        ]
    }
    titled = [
        it
        for t in ("suite_easy", "suite_main")
        for it in V.suite_items(h.need(t))
        if it.get("title")
    ]
    assert len(titled) == with_title
    kr = V.read_json(bl / "blocklist.json")["key_rule"]
    assert "title_answer" in kr and V.read_json(bl / "blocklist.json")["norm_version"] == "norm-1"


def test_dv_12_negative_title_not_carried(ch, tmp_path) -> None:
    """DV-12 음성 대조: derive 가 title 을 싣지 않는 대역(후보 산출물 사본에서 title 만 뺌 — measures 는 with_title 그대로) →
    holdout 은 받아 주지만 title_answer 줄이 0 이 되어 「줄 수 ≠ with_title」로 사슬 검사가 잡는다(조용한 0 방지)."""
    fk = _fork(ch, tmp_path, "chain")

    def strip(rows):
        for r in rows:
            r.pop("title", None)

    law = _tamper(fk, ch.bench("law"), "law-bench-notitle", sub="items", rows_fn=strip)
    prec = ch.bench("precedent")
    params = fk.holdout_params(candidates=[V.art(law), V.art(prec)])
    r = V.run_tool("pbench", "holdout", params, out=fk.out, outputs=NAMES, run_id="dv12_notitle")
    bl = r.need("blocklist")
    probs = _chain_problems([law, prec], bl)
    print("음성 대조(title 을 싣지 않는 derive):", probs)
    assert any("title_answer 줄 0" in p for p in probs), probs
    assert V.read_json(bl / "blocklist.json")["key_rule"].count("title_answer") == 0


# ───────────────────────────── DV-13 판 1 과의 관계 ─────────────────────────────


def _digest(row: dict) -> str:
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _strip_title(row: dict, *, record: bool) -> dict:
    out = json.loads(json.dumps(row))
    if record:
        out["meta"]["qa"].pop("title", None)
    else:
        out.pop("title", None)
    return out


def _v1_diff(golden: dict, rows: list[dict], *, record: bool, strip: bool = True) -> list[str]:
    got = {
        r["id"]: _digest(_strip_title(r, record=record) if strip else r)  # noqa: PLR2004
        for r in rows
    }
    bad = [
        f"id 집합 다름: 제품만 {sorted(set(got) - set(golden))[:3]} · 판 1 만 {sorted(set(golden) - set(got))[:3]}"
    ]
    bad = bad if set(got) != set(golden) else []
    bad += [f"{i}: 줄 다름" for i in sorted(set(got) & set(golden)) if got[i] != golden[i]]
    return bad


@pytest.fixture(scope="module")
def golden() -> dict:
    g = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert g["derive_contract_version"] == 1
    return g


def test_dv_13_same_as_v1_without_title(ch, golden) -> None:
    """DV-13: 판 2 후보에서 title 키를 뺀 줄 = 판 1 줄, 판 2 기록에서 meta.qa.title 을 뺀 줄 = 판 1 줄(문항·보기 순서·id 불변).
    판 1 줄은 판 1 구현(git)에서 만든 골든 digest(fixtures/gen_v1_golden.py — 합성 상류가 바뀌면 다시 생성)."""
    for src in ("law", "precedent"):
        assert _v1_diff(golden["bench"][src], _items(ch.bench(src)), record=False) == []
        assert _v1_diff(golden["train"][src], _records(ch.train(src)), record=True) == []


def test_dv_13_negative_controls(ch, golden) -> None:
    """DV-13 음성 대조: ① title 을 빼지 않고 비교하면 조문 줄이 갈라짐(비교가 title 에 민감) ② seed 를 바꿔(섞기 규칙을 건드린 대역)
    다시 지은 줄은 판 1 과 갈라짐(비교가 보기 순서에 민감) ③ 줄 하나의 보기를 바꿔도 잡힘."""
    law = _items(ch.bench("law"))
    unstripped = _v1_diff(golden["bench"]["law"], law, record=False, strip=False)
    print("음성 대조①(title 안 뺌): 갈라진 줄", len(unstripped))
    assert len(unstripped) == len(law)
    r = V.run_tool(
        "derive",
        "bench",
        ch.derive_params("law", seed=1),
        out=ch.out,
        outputs={"candidates": "law-bench-dv13-seed1"},
        run_id="dv13_seed1",
    )
    other = _items(r.need("candidates"))
    diff = _v1_diff(golden["bench"]["law"], other, record=False)
    print("음성 대조②(seed 1 — 섞기 달라짐): 갈라진 줄", len(diff))
    assert diff
    mutated = json.loads(json.dumps(law))
    mutated[0]["prompt"]["options"].reverse()
    assert _v1_diff(golden["bench"]["law"], mutated, record=False)


# ───────────────────────────── DV-14 외삽 고정 몫 ─────────────────────────────

EF_KEYS = {
    "basis",
    "wall_seconds",
    "peak_rss_mb",
    "memory_rule",
    "base_rss_mb",
    "fixed_seconds",
    "fixed_rss_mb",
}
V1_EF_KEYS = {"basis", "wall_seconds", "peak_rss_mb", "memory_rule", "base_rss_mb"}


def _extrap_problems(m: dict, *, expected_rule: str = "holds_units") -> list[str]:
    """공통 §A3 판 2 — 꼴, wall = max(표본, fixed + (표본 − fixed) × ratio), 어느 값도 표본보다 작지 않음, streaming 은 표본 peak."""
    ef, w = m["derive.extrapolated_full"], m["derive.wall_seconds"]
    if ef is None:
        return ["extrapolated_full 이 null"]
    out = []
    if set(ef) != EF_KEYS or set(ef["basis"]) != {"by", "ratio", "inherited"}:
        return [f"꼴이 다름 {sorted(ef)} / {sorted(ef['basis'])}"]
    f, r = ef["fixed_seconds"], ef["basis"]["ratio"]
    want = max(w, f + (w - f) * r)
    if abs(ef["wall_seconds"] - want) > 0.0015:
        out.append(f"wall {ef['wall_seconds']} ≠ fixed {f} + ({w} − {f}) × {r} = {want:.3f}")
    if ef["wall_seconds"] < w:
        out.append(f"wall {ef['wall_seconds']} 이 표본 시간 {w} 보다 작음")
    if not 0 <= f <= w + 0.0015:
        out.append(f"fixed_seconds {f} 가 [0, 표본 시간 {w}] 밖")
    if ef["memory_rule"] != expected_rule or ef["peak_rss_mb"] < m["derive.peak_rss_mb"] - 0.06:
        out.append(f"메모리 규칙/값 이상: {ef['memory_rule']} {ef['peak_rss_mb']}")
    if ef["memory_rule"] == "streaming" and abs(ef["peak_rss_mb"] - m["derive.peak_rss_mb"]) > 0.06:
        out.append("streaming 메모리는 표본 peak와 같아야 함")
    if ef["fixed_rss_mb"] <= 0:
        out.append("fixed_rss_mb 가 양수가 아님")
    return out


def test_dv_14_formula_unit() -> None:
    """DV-14(식): 시계·메모리를 주입한 단위 시험 — 고정 100초·표본 101초·비율 1000 → 1,100초(판 1 셈은 101,000), 어떤 고정 몫·비율에서도
    표본 값보다 작지 않고, 고정 몫을 안 넘기면 판 1 셈(표본 시간 × ratio, 판 1 키)이며 fixed 키가 생기지 않음."""
    from pmodel_derive import _frame as F

    sample = {"units_in": 1000, "units_taken": 1}

    def call(**kw):
        return F.sample_measures(
            prefix="derive",
            sample=sample,
            inputs=[],
            by="단위",
            memory_rule=kw.pop("memory_rule", "streaming"),
            t0=0.0,
            **kw,
        )

    ef = call(fixed_seconds=100, fixed_rss_mb=500, now=101, rss_mb=501)["derive.extrapolated_full"]
    assert ef["wall_seconds"] == 1100 and ef["fixed_seconds"] == 100 and ef["fixed_rss_mb"] == 500
    assert ef["peak_rss_mb"] == 501  # streaming — 메모리는 표본 peak 그대로, fixed_rss_mb 는 기록만
    assert ef["basis"] == {"by": "단위", "ratio": 1000.0, "inherited": False}
    assert set(ef) == EF_KEYS
    hold = call(fixed_seconds=100, fixed_rss_mb=500, now=101, rss_mb=501, memory_rule="holds_units")
    assert hold["derive.extrapolated_full"]["peak_rss_mb"] == 1500
    for fixed in (0.0, 0.2, 1.0, 3.0):  # 마지막은 표본 시간과 같음(고정 몫이 전부)
        for ratio in (1, 2.5, 1000):
            out = F.sample_measures(
                prefix="derive",
                sample={"units_in": ratio, "units_taken": 1},
                inputs=[],
                by="단위",
                memory_rule="streaming",
                t0=0.0,
                fixed_seconds=fixed,
                fixed_rss_mb=10,
                now=3.0,
                rss_mb=20,
            )
            e = out["derive.extrapolated_full"]
            assert abs(e["wall_seconds"] - (fixed + (3.0 - fixed) * ratio)) < 1e-6, (fixed, ratio)
            assert e["wall_seconds"] >= out["derive.wall_seconds"] and e["peak_rss_mb"] >= 20
    # 판 1 호출(고정 몫 인자 없음): 표본 시간 × ratio, 판 1 키
    old = call(now=101, rss_mb=501)["derive.extrapolated_full"]
    assert old["wall_seconds"] == 101_000 and set(old) == V1_EF_KEYS
    # 음성 대조: 판 1 셈이면 식 검사가 잡는다(고정 몫을 비율에 곱하는 대역)
    naive = {"derive.extrapolated_full": {**ef, "wall_seconds": 101 * 1000.0}}
    naive["derive.wall_seconds"] = 101.0
    naive["derive.peak_rss_mb"] = 501.0
    assert (
        _extrap_problems(naive, expected_rule="streaming")
        and _extrap_problems({**naive, "derive.extrapolated_full": ef}, expected_rule="streaming")
        == []
    )
    assert _extrap_problems(
        {**naive, "derive.extrapolated_full": ef}
    )  # 기본 derive 계약은 holds_units
    print("음성 대조(판 1 셈 101,000):", _extrap_problems(naive, expected_rule="streaming"))


def test_dv_14_v1_call_unchanged_holds_units() -> None:
    """DV-14: 고정 몫을 안 넘기면 holds_units 도 판 1 셈(base + (peak − base) × ratio) — 공유 사본이라 pbench 호출도 같은 값."""
    from pmodel_derive import _frame as F

    old_base = F.BASE_RSS_MB
    F.BASE_RSS_MB = 500.0
    try:
        out = F.sample_measures(
            prefix="derive",
            sample={"units_in": 10, "units_taken": 2},
            inputs=[],
            by="단위",
            memory_rule="holds_units",
            t0=0.0,
            now=4.0,
            rss_mb=600.0,
        )["derive.extrapolated_full"]
    finally:
        F.BASE_RSS_MB = old_base
    assert out["wall_seconds"] == 20.0 and out["peak_rss_mb"] == 1000.0  # 500 + 100 × 5
    assert set(out) == V1_EF_KEYS


def test_dv_14_upstream_by_is_max_ratio_first_on_tie(tmp_path, monkeypatch) -> None:
    """DV-14(by 고르기): 표본 입력이 여럿이면 basis.by·ratio 는 최대 비율을 낸 입력의 것, 같으면 앞 입력 — 첫 입력·마지막 입력을
    그냥 고르는 구현과 표본이 아닌 입력의 비율을 세는 구현을 가른다(입력 순서를 뒤집어도 확인)."""
    from pmodel_derive import _frame as F

    def inp(name: str, tool: str, ratio: float, by: str) -> F.Input:
        d = tmp_path / name
        d.mkdir()
        (d / "measures.json").write_text(
            json.dumps({f"{tool}.extrapolated_full": {"basis": {"by": by, "ratio": ratio}}}),
            encoding="utf-8",
        )
        return F.Input(name, f"art://{tool}/{name}@v1", name, d, {"producer": {"tool": tool}})

    a = inp("a", "prep", 2.0, "문서")
    b = inp("b", "pbench", 5.0, "단위")
    c = inp("c", "pbench", 5.0, "후보 묶음")
    big = inp("big", "prep", 99.0, "토큰")  # 표본이 아닌 입력 — 세지 않음
    monkeypatch.setattr(F.M, "is_sample_artifact", lambda man, d: Path(d).name != "big")
    assert F.upstream_basis([a, b, c, big]) == (5.0, "단위")
    assert F.upstream_basis([c, b, a, big]) == (5.0, "후보 묶음")
    assert F.upstream_basis([big]) is None and F.upstream_ratio([a, b, c]) == 5.0
    kw = {
        "prefix": "derive",
        "sample": {"units_in": 4, "units_taken": 2},
        "inputs": [a, b, c, big],
        "memory_rule": "streaming",
        "t0": 0.0,
        "now": 2.0,
        "rss_mb": 10.0,
        "fixed_seconds": 1.0,
        "fixed_rss_mb": 5.0,
    }
    on = F.sample_measures(by="자기 단위", by_from_upstream=True, **kw)["derive.extrapolated_full"]
    off = F.sample_measures(by="자기 단위", **kw)["derive.extrapolated_full"]
    assert on["basis"] == {"by": "단위", "ratio": 5.0, "inherited": True}
    assert on["wall_seconds"] == 1.0 + (2.0 - 1.0) * 5.0
    assert off["basis"]["by"] == "자기 단위"  # 선택 인자 — 꺼져 있으면 이름을 이어받지 않음


@pytest.mark.parametrize("src", ["law", "precedent"])
def test_dv_14_inherited_sample_chain(sample_ch, src) -> None:
    """DV-14: 입력이 표본(이어받음) — derive 의 basis.by·ratio 는 상류 입력(clean·registry) 가운데 최대 비율을 낸 것의 by·ratio(같으면 앞),
    inherited = true, 식·꼴이 맞음(bench·train 모두)."""
    c = sample_ch
    ups = [
        V.measures(c.clean(src))["prep.extrapolated_full"]["basis"],
        V.measures(c.ids())["pbench.extrapolated_full"]["basis"],
    ]
    best = ups[0] if ups[0]["ratio"] >= ups[1]["ratio"] else ups[1]
    for d in (c.bench(src), c.train(src)):
        m = V.measures(d)
        assert _extrap_problems(m) == [], d
        b = m["derive.extrapolated_full"]["basis"]
        assert b == {"by": best["by"], "ratio": best["ratio"], "inherited": True}, (b, ups)
        assert m["derive.extrapolated_full"]["fixed_seconds"] < m["derive.wall_seconds"] + 1e-9


def test_dv_14_own_sample_by_unit(ch) -> None:
    """DV-14: 입력이 표본이 아니고 스스로 고르면(limit) basis.by = 「단위」(판 1 의 「후보 항목」 아님), inherited = false,
    ratio = units_in ÷ units_taken, 고정 몫 키가 있고 식이 맞음."""
    r = V.run_tool(
        "derive",
        "bench",
        ch.derive_params("law", limit=1),
        out=ch.out,
        outputs={"candidates": "law-bench-own-sample"},
        run_id="dv14_own",
    )
    assert r.rc == 0, r.brief()
    d = r.need("candidates")
    m = V.measures(d)
    s = m["derive.sample"]
    assert s["units_in"] > s["units_taken"] == 1
    assert m["derive.extrapolated_full"]["basis"] == {
        "by": "단위",
        "ratio": s["units_in"] / s["units_taken"],
        "inherited": False,
    }
    assert _extrap_problems(m) == []


def test_dv_14_negative_big_fixed_share(ch, tmp_path) -> None:
    """DV-14 음성 대조(시험 분기): 입력 읽기에 sleep 1.5 초를 넣은 사본 — 입력이 표본이 아니면 읽기는 고정 몫이라 fixed_seconds ≥ 1.4,
    외삽 시간은 fixed + (표본 − fixed) × ratio 이고 고정 몫을 비율에 곱한 판 1 셈(표본 × ratio)보다 fixed × (ratio − 1) 만큼 작음.
    판 1 셈으로 바꾼 measures 는 식 검사가 잡는다."""
    fk = _fork(ch, tmp_path, "sleep")
    env = _patched_derive(
        tmp_path,
        {
            "pmodel_derive/checks.py": [
                (
                    "def input_docs(p: DeriveParams, out: Path, clean: F.Input, command: str) -> list[dict[str, Any]]:\n",
                    "def input_docs(p: DeriveParams, out: Path, clean: F.Input, command: str) -> list[dict[str, Any]]:\n    import time\n\n    time.sleep(1.5)\n",
                )
            ]
        },
    )
    r = V.run_tool(
        "derive",
        "bench",
        fk.derive_params("law", limit=1),
        out=fk.out,
        outputs={"candidates": "law-bench-sleep"},
        env=env,
        run_id="dv14_sleep",
    )
    assert r.rc == 0, r.brief()
    m = V.measures(r.need("candidates"))
    ef, w = m["derive.extrapolated_full"], m["derive.wall_seconds"]
    ratio, f = ef["basis"]["ratio"], ef["fixed_seconds"]
    assert f >= 1.4 and w >= f, (f, w)
    assert _extrap_problems(m) == []
    naive = w * ratio
    print(
        f"음성 대조(sleep 1.5): 고정 {f} · 표본 {w} · ratio {ratio:.2f} · 식 {ef['wall_seconds']} · 판 1 셈 {naive:.2f}"
    )
    assert naive - ef["wall_seconds"] >= f * (ratio - 1) - 0.01 and naive - ef["wall_seconds"] > 1.0
    bad = {**m, "derive.extrapolated_full": {**ef, "wall_seconds": round(naive, 3)}}
    assert _extrap_problems(bad)
