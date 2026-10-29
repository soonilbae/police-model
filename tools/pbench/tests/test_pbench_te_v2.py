# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""pbench 판 2 수용 시험 PB-16~21·PB-23·PB-24 + blocklist_covers 식(docs/tools/pbench.md §4.3.1·§7·§10·§13, D2-0230·D2-0231) — test-engineer.

기대값은 계약 문안에서 따로 계산한다(열쇠 = `sha256("title_answer" + "␞" + norm(title) + "␞" + norm(answer))`, 외삽 = 공통 §A3 판 2 식).
음성 대조는 임시 사본·별도 출력 루트(fork)에서만 — 원본 구현·출력은 건드리지 않는다.
PB-22 는 계약상 파일럿(실제 원천, CI 밖 — data-engineer 몫)이라 여기서 쓰지 않는다.
PB-19 의 판 1 바이트는 fixtures/pbench_v1_blocklist_golden.json(생성: fixtures/gen_v1_golden.py — 판 1 구현을 git 에서 꺼내 돌린 digest).
"""

from __future__ import annotations

import copy
import hashlib
import importlib
import importlib.util
import json
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
FIX = Path(__file__).resolve().parent / "fixtures"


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
NAMES = {k: V.NAMES[k] for k in ("suite_easy", "suite_main", "blocklist")}
SEP = "␞"
V1_KEY_RULE = "sha256(norm(question)) | sha256(norm(question) + '␞' + norm(answer.text))"


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("pb2_up")))


@pytest.fixture(scope="module")
def sample_ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("pb2_sample")), limit=2)


# ───────────────────────────── 보조 ─────────────────────────────


def _tk(title: str, answer: str) -> str:
    """계약 식의 title_answer 열쇠(독립 계산)."""
    s = "title_answer" + SEP + V.norm1(title) + SEP + V.norm1(answer)
    return "sha256:" + hashlib.sha256(s.encode()).hexdigest()


def _fork(ch: V.Chain, tmp_path: Path, name: str) -> V.Chain:
    return ch.fork(tmp_path / name)


def _patched_pbench(tmp_path: Path, edits: dict[str, list[tuple[str, str]]]) -> dict[str, str]:
    """tools/pbench 를 임시 위치(<tmp>/tools/pbench — _frame.ROOT 가 parents[4])에 복사해 문자열을 고친 사본의 env."""
    dst = tmp_path / "patched" / "tools" / "pbench"
    shutil.copytree(
        REPO / "tools" / "pbench",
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


def _holdout(fk: V.Chain, cands: list[Path], run_id: str, **kw) -> V.Run:
    r = V.run_tool(
        "pbench",
        "holdout",
        fk.holdout_params(candidates=[V.art(c) for c in cands], **kw),
        out=fk.out,
        outputs=NAMES,
        run_id=run_id,
    )
    assert r.rc == 0, r.brief()
    return r


def _strip_title(rows: list[dict]) -> None:
    for r in rows:
        r.pop("title", None)


def _recommit_items(fk: V.Chain, d: Path, name: str, fn) -> Path:
    def mutate(p: Path) -> None:
        rows = V.rows(p, "items")
        fn(rows)
        rows.sort(key=lambda x: x["id"])
        V.write_rows(p, "items", rows)

    return V.recommit(d, mutate, out=fk.out, name=name)


def _suite_all(r: V.Run) -> list[dict]:
    return [it for t in ("suite_easy", "suite_main") for it in V.suite_items(r.need(t))]


def _expected_derived(items: list[dict]) -> tuple[set[str], int, int]:
    """문항들에서 계약대로 지은 파생 층 열쇠 집합, 열쇠 총수, 제목 있는 문항 수(독립 계산)."""
    keys: list[str] = []
    n_titled = 0
    for it in items:
        q, a = it["prompt"]["question"], it["answer"]["text"]
        keys += list(V.block_keys(q, a))
        if isinstance(it.get("title"), str) and it["title"].strip():
            keys.append(_tk(it["title"], a))
            n_titled += 1
    return set(keys), len(keys), n_titled


@pytest.fixture(scope="module")
def sib(ch, tmp_path_factory):
    """평행 법령: 법령 문항 하나를 복사해 법령 이름만 바꾼 후보(제목·정답 같음) + 판례 후보 → holdout. (fork 사슬, 실행)"""
    root = tmp_path_factory.mktemp("pb2_sib")
    fk = ch.fork(root / "fk")
    law = ch.bench("law")
    orig = _items(law)[0]
    law_name = V.docs_of(ch.up, "law")[0]["metadata"]["src"]["법령명_한글"]
    assert law_name in orig["prompt"]["question"]

    def add_sibling(rows):
        s = copy.deepcopy(rows[0])
        s["id"] = rows[0]["id"] + "x"
        s["prompt"]["question"] = s["prompt"]["question"].replace(law_name, "가상치안질서시행령")
        assert s["prompt"]["question"] != rows[0]["prompt"]["question"]
        rows.append(s)

    cand = _recommit_items(fk, law, "law-bench-sibling", add_sibling)
    prec = ch.bench("precedent")
    r = _holdout(fk, [cand, prec], "sib")
    return {"fk": fk, "run": r, "cands": [cand, prec], "root": root}


def _items(d: Path) -> list[dict]:
    return V.rows(d, "items")


# ───────────────────────────── PB-16·17·18 열쇠 ─────────────────────────────


def test_pb_16_title_answer_parallel_law(sib) -> None:
    """PB-16: 법령 이름만 다른 두 문항(같은 제목·같은 정답) → question·question_answer 열쇠는 문항마다 다르지만(질문 문자열이 다름)
    title_answer 열쇠는 같아 파생 층에 한 줄, key_collisions += 1. 열쇠는 계약 식과 같음."""
    r, cands = sib["run"], sib["cands"]
    items = [i for i in _suite_all(r) if i["task"] == "article_number"]
    a, b = (
        i for i in items if i["id"] in (_items(cands[0])[0]["id"], _items(cands[0])[0]["id"] + "x")
    )
    assert a["title"] == b["title"] and a["answer"]["text"] == b["answer"]["text"]
    assert a["prompt"]["question"] != b["prompt"]["question"]
    assert V.block_keys(a["prompt"]["question"], a["answer"]["text"]) != V.block_keys(
        b["prompt"]["question"], b["answer"]["text"]
    )
    bl = r.need("blocklist")
    der = V.rows(bl, "derived")
    key = _tk(a["title"], a["answer"]["text"])
    hits = [x for x in der if x["key"] == key]
    assert len(hits) == 1 and hits[0]["kind"] == "title_answer"
    assert hits[0]["item_id"] == min(a["id"], b["id"])  # 같은 열쇠는 가장 작은 item_id
    all_keys, n_keys, _n_titled = _expected_derived(_suite_all(r))
    assert {x["key"] for x in der} == all_keys
    assert V.measures(bl)["pbench.blocklist"]["key_collisions"] == n_keys - len(all_keys) == 1


def _derived_layer(items: list[dict]):
    from pmodel_pbench import holdout

    return holdout.derived_layer(items)


def _it(i: str, task: str, q: str, a: str, **kw) -> dict:
    return {"id": i, "task": task, "prompt": {"question": q}, "answer": {"text": a}, **kw}


def test_pb_17_title_answer_discriminates() -> None:
    """PB-17: title 이 다르면(정답 같음) 다른 열쇠, 정답이 다르면(제목 같음) 다른 열쇠, 같은 문항의 title_answer ≠ question_answer —
    질문 글이 제목과 같은 문항으로 갈래 표지가 있어야만 두 kind 의 열쇠가 갈리는 경우를 만든다."""
    t1, t2 = "수사의 개시", "수사의 종결"
    items = [
        _it("a", "x", "경찰수사규칙 질문 A", "제18조", title=t1),
        _it("b", "x", "경찰수사규칙 질문 B", "제18조", title=t2),
        _it("c", "x", "경찰수사규칙 질문 C", "제19조", title=t1),
        # 질문 글 = 제목(정규화 뒤 같음), 정답 같음 — 갈래 표지가 없으면 question_answer 열쇠와 같아짐
        _it("d", "x", "수사의 중지", "제20조", title="수사의 중지"),
    ]
    rows, collisions, _wo = _derived_layer(items)
    got = {(r["kind"], r["key"]) for r in rows}
    want = set()
    for it in items:
        q, a = it["prompt"]["question"], it["answer"]["text"]
        kq, kqa = V.block_keys(q, a)
        want |= {("question", kq), ("question_answer", kqa), ("title_answer", _tk(it["title"], a))}
    assert got == want
    ta = {r["key"] for r in rows if r["kind"] == "title_answer"}
    assert len(ta) == 4 and _tk(t1, "제18조") != _tk(t2, "제18조") != _tk(t1, "제19조")
    t3 = "수사의 중지"
    no_prefix = (
        "sha256:" + hashlib.sha256((V.norm1(t3) + SEP + V.norm1("제20조")).encode()).hexdigest()
    )
    assert no_prefix == V.block_keys(t3, "제20조")[1]  # 표지가 없었다면 이 열쇠로 겹쳤을 것
    assert no_prefix not in ta and collisions == 0


def test_pb_18_missing_title_no_row_and_counted(ch) -> None:
    """PB-18: title 이 없거나 null·빈 글·공백뿐이면 title_answer 줄이 없고 without_title 에 과제별로 셈(빈 글을 해시한 열쇠가 생기지 않음).
    사슬: 판례 후보(제목 키 없음)의 without_title = 제안 문항 수."""
    items = [
        _it("n1", "t", "질문 1", "예", title=None),
        _it("n2", "t", "질문 2", "예", title=""),
        _it("n3", "u", "질문 3", "예", title="   "),
        _it("n4", "u", "질문 4", "예"),
        _it("ok", "u", "질문 5", "예", title="제목"),
    ]
    rows, _c, without = _derived_layer(items)
    assert sum(r["kind"] == "title_answer" for r in rows) == 1
    assert without == {"t": 2, "u": 2}
    forbidden = (
        "sha256:"
        + hashlib.sha256(("title_answer" + SEP + SEP + V.norm1("예")).encode()).hexdigest()
    )
    assert forbidden not in {r["key"] for r in rows}
    # 사슬(진짜 CLI): 극성 문항은 제목이 없음 → title_answer 0, 과제별 셈
    h = ch.holdout()
    suite = _suite_all(h)
    no_title = [i for i in suite if not i.get("title")]
    assert no_title and all(i["task"] == "holding_polarity" for i in no_title)
    meas = V.measures(h.need("blocklist"))["pbench.blocklist"]
    assert meas["without_title"] == {"holding_polarity": len(no_title)}
    assert meas["by_kind"]["title_answer"] == sum(1 for i in suite if i.get("title"))


# ───────────────────────────── PB-19 판 1 과 같은 바이트 ─────────────────────────────


def test_pb_19_v1_blocklist_bytes_same_without_title(ch, tmp_path) -> None:
    """PB-19(추가만): title 이 없는 후보 → 차단목록 내용(blocklist.json·ids/·derived/)이 판 1 구현 산출과 같음(norm-1, key_rule 그대로).
    title 이 있는 후보 → 기존 두 kind 의 줄·ids 층·key_rule 앞부분은 그대로이고 title_answer 줄만 더해짐."""
    gold = json.loads((FIX / "pbench_v1_blocklist_golden.json").read_text(encoding="utf-8"))
    assert gold["pbench_contract_version"] == 1
    gen = _load("pbench_gen_v1_golden", FIX / "gen_v1_golden.py")
    fk = _fork(ch, tmp_path, "pb19")
    cands = [
        _recommit_items(fk, ch.bench("law"), "law-bench-notitle", lambda rows: _strip_title(rows)),
        _recommit_items(
            fk, ch.bench("precedent"), "precedent-bench-notitle", lambda rows: _strip_title(rows)
        ),
    ]
    r = _holdout(fk, cands, "pb19")
    got = gen.summarize(V, r.need("blocklist"))
    assert got == {k: gold[k] for k in got}, {
        k: (got[k], gold[k]) for k in got if got[k] != gold[k]
    }
    assert got["blocklist_json"]["key_rule"] == V1_KEY_RULE
    assert got["blocklist_json"]["norm_version"] == "norm-1"
    # 제목이 있는 진짜 사슬: 추가만
    bl = ch.holdout().need("blocklist")
    der = V.rows(bl, "derived")
    base = [x for x in der if x["kind"] != "title_answer"]
    assert gen.rows_digest(base) == gold["derived_digest"]
    assert gen.rows_digest(V.rows(bl, "ids")) == gold["ids_digest"]
    kr = V.read_json(bl / "blocklist.json")["key_rule"]
    assert kr.startswith(V1_KEY_RULE) and kr.endswith(
        "sha256('title_answer␞' + norm(title) + '␞' + norm(answer.text))"
    )
    assert len(der) - len(base) == V.measures(bl)["pbench.blocklist"]["by_kind"]["title_answer"] > 0


# ───────────────────────────── PB-20·21 외삽 ─────────────────────────────

EF_KEYS = {
    "basis",
    "wall_seconds",
    "peak_rss_mb",
    "memory_rule",
    "base_rss_mb",
    "fixed_seconds",
    "fixed_rss_mb",
}


def _extrap_problems(m: dict) -> list[str]:
    """공통 §A3 판 2 + pbench §10 — 꼴, wall = max(표본, fixed + (표본 − fixed) × ratio), holds_units 메모리, 어느 값도 표본보다 작지 않음."""
    ef, w, peak = m["pbench.extrapolated_full"], m["pbench.wall_seconds"], m["pbench.peak_rss_mb"]
    if ef is None:
        return ["extrapolated_full 이 null"]
    if set(ef) != EF_KEYS or set(ef["basis"]) != {"by", "ratio", "inherited"}:
        return [f"꼴이 다름 {sorted(ef)}"]
    f, r, fr = ef["fixed_seconds"], ef["basis"]["ratio"], ef["fixed_rss_mb"]
    out = []
    want = max(w, f + (w - f) * r)
    if abs(ef["wall_seconds"] - want) > 0.0015:
        out.append(f"wall {ef['wall_seconds']} ≠ fixed {f} + ({w} − {f}) × {r} = {want:.3f}")
    if ef["wall_seconds"] < w:
        out.append("wall 이 표본 시간보다 작음")
    if not 0 <= f <= w + 0.0015:
        out.append(f"fixed_seconds {f} 가 [0, {w}] 밖")
    wantm = max(peak, fr + (peak - fr) * r)
    # 값마다 소수 첫째 자리 반올림이라 (peak − fixed) × ratio 의 오차는 0.1 × (ratio + 2) 까지
    if ef["memory_rule"] != "holds_units" or abs(ef["peak_rss_mb"] - wantm) > 0.1 * (r + 2):
        out.append(f"메모리 {ef['memory_rule']} {ef['peak_rss_mb']} ≠ {wantm:.1f}")
    if ef["peak_rss_mb"] < peak - 0.06:
        out.append("peak 가 표본 peak 보다 작음")
    return out


def test_pb_20_fixed_share_ids_and_holdout(ch, sample_ch, tmp_path) -> None:
    """PB-20(종단): ids(스스로 고른 표본)·holdout(이어받은 표본)의 외삽이 판 2 식을 따르고 어느 값도 표본보다 작지 않음.
    음성 대조: 판 1 셈(표본 시간 × ratio)으로 바꾼 measures 는 식 검사가 잡는다."""
    fk = _fork(ch, tmp_path, "pb20")
    r = V.run_tool(
        "pbench",
        "ids",
        fk.ids_params(limit=1),
        out=fk.out,
        outputs={"id_registry": "id-registry-lim"},
        run_id="pb20_ids",
    )
    assert r.rc == 0, r.brief()
    m = V.measures(r.need("id_registry"))
    assert _extrap_problems(m) == []
    h = sample_ch.holdout()
    for role in ("suite_easy", "suite_main", "blocklist"):
        mh = V.measures(h.need(role))
        assert _extrap_problems(mh) == [], role
        assert mh["pbench.extrapolated_full"]["basis"]["inherited"] is True
    ef = m["pbench.extrapolated_full"]
    naive = {
        **m,
        "pbench.extrapolated_full": {
            **ef,
            "wall_seconds": round(m["pbench.wall_seconds"] * ef["basis"]["ratio"], 3),
        },
    }
    probs = _extrap_problems(naive)
    print("음성 대조(판 1 셈):", probs)
    assert probs or ef["fixed_seconds"] == 0


def test_pb_20_negative_big_fixed_share_ids(ch, tmp_path) -> None:
    """PB-20 음성 대조(시험 분기): 입력 읽기에 sleep 1.5 초를 넣은 사본 — 스스로 고르는 ids 는 읽기가 고정 몫(fixed_seconds ≥ 1.4),
    외삽은 fixed + (표본 − fixed) × ratio 이고 판 1 셈(표본 × ratio)보다 fixed × (ratio − 1) 만큼 작음."""
    fk = _fork(ch, tmp_path, "sleep")
    env = _patched_pbench(
        tmp_path,
        {
            "pmodel_pbench/units.py": [
                (
                    "def read_inputs(inputs: list[F.Input]) -> tuple[list[list[Doc]], list[str]]:\n",
                    "def read_inputs(inputs: list[F.Input]) -> tuple[list[list[Doc]], list[str]]:\n    import time\n\n    time.sleep(1.5)\n",
                )
            ]
        },
    )
    r = V.run_tool(
        "pbench",
        "ids",
        fk.ids_params(limit=1),
        out=fk.out,
        outputs={"id_registry": "id-registry-sleep"},
        env=env,
        run_id="pb20_sleep",
    )
    assert r.rc == 0, r.brief()
    m = V.measures(r.need("id_registry"))
    ef, w = m["pbench.extrapolated_full"], m["pbench.wall_seconds"]
    ratio, f = ef["basis"]["ratio"], ef["fixed_seconds"]
    assert f >= 1.4 and w >= f and _extrap_problems(m) == []
    naive = w * ratio
    print(
        f"음성 대조(sleep 1.5): 고정 {f} · 표본 {w} · ratio {ratio:.2f} · 식 {ef['wall_seconds']} · 판 1 셈 {naive:.2f}"
    )
    assert naive - ef["wall_seconds"] >= f * (ratio - 1) - 0.01 and naive - ef["wall_seconds"] > 1.0
    assert _extrap_problems(
        {**m, "pbench.extrapolated_full": {**ef, "wall_seconds": round(naive, 3)}}
    )


def test_pb_21_units_by_and_non_unit_kind(ch, tmp_path) -> None:
    """PB-21: ratio 의 분자에 단위가 아닌 종류(행정규칙)가 들지 않음 — 행정규칙을 더하거나 빼도 units_in·ratio 가 같고,
    행정규칙만 든 입력은 units_in = 0(외삽 없음). basis.by = 「단위」, inherited = false."""
    fk = _fork(ch, tmp_path, "pb21")

    def ids(srcs: tuple[str, ...], tag: str) -> dict:
        p = fk.ids_params(limit=1)
        p["text"] = [fk.text(s) for s in srcs]
        r = V.run_tool(
            "pbench",
            "ids",
            p,
            out=fk.out,
            outputs={"id_registry": f"id-registry-{tag}"},
            run_id=f"pb21_{tag}",
        )
        assert r.rc == 0, r.brief()
        return V.measures(r.need("id_registry"))

    a = ids(("law", "precedent"), "a")
    b = ids(("law", "precedent", "admrul"), "b")
    for m in (a, b):
        assert m["pbench.extrapolated_full"]["basis"]["by"] == "단위"
        assert m["pbench.extrapolated_full"]["basis"]["inherited"] is False
    assert a["pbench.sample"]["units_in"] == b["pbench.sample"]["units_in"]
    assert (
        a["pbench.extrapolated_full"]["basis"]["ratio"]
        == b["pbench.extrapolated_full"]["basis"]["ratio"]
    )
    adm = ids(("admrul",), "c")
    print("행정규칙만:", adm["pbench.sample"])
    assert adm["pbench.sample"]["units_in"] == 0 and adm["pbench.extrapolated_full"] is None


# ───────────────────────────── PB-23 닫힌 목록 사본 ─────────────────────────────


@pytest.mark.parametrize("pkg", ["pmodel_pbench", "pmodel_derive"])
def test_pb_23_derived_kinds_copy_matches_types(pkg) -> None:
    """PB-23: pbench·derive 공유 typechecks 의 DERIVED_KINDS 가 types.toml blocklist.enums.derived_kind 와 같은 값·같은 순서이고,
    계약이 정한 세 이름(question·question_answer·title_answer)을 다 가짐."""
    doc = tomllib.loads(
        (REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )["types"]
    want = tuple(doc["blocklist"]["enums"]["derived_kind"])
    mod = importlib.import_module(f"{pkg}.typechecks")
    assert tuple(mod.DERIVED_KINDS) == want, (pkg, mod.DERIVED_KINDS, want)
    assert want == ("question", "question_answer", "title_answer")
    # pmodel_core 의 선언 사전이 읽는 값도 같음
    from pmodel_core import spec

    assert tuple(spec.default_registry().enum("derived_kind")) == want


# ───────────────────────────── PB-24 이어받는 holdout 의 by ─────────────────────────────


def test_pb_24_holdout_by_inherited_and_own(ch, sample_ch, tmp_path) -> None:
    """PB-24: 표본 입력을 이어받는 holdout 의 basis.by·ratio = 상류(후보·registry) 가운데 최대 비율을 낸 입력의 것(같으면 앞) — 판 1 의
    「후보 묶음」이 아님. 스스로 고른 비율(입력이 표본이 아닌 limit)이면 「후보 묶음」, inherited = false."""
    c = sample_ch
    ups = [
        V.measures(c.bench("law"))["derive.extrapolated_full"]["basis"],
        V.measures(c.bench("precedent"))["derive.extrapolated_full"]["basis"],
        V.measures(c.ids())["pbench.extrapolated_full"]["basis"],
    ]
    best = ups[0]
    for u in ups[1:]:
        if u["ratio"] > best["ratio"]:
            best = u
    assert best["by"] != "후보 묶음"
    h = c.holdout()
    for role in ("suite_easy", "suite_main", "blocklist"):
        b = V.measures(h.need(role))["pbench.extrapolated_full"]["basis"]
        assert b == {"by": best["by"], "ratio": best["ratio"], "inherited": True}, (role, b, ups)
    fk = _fork(ch, tmp_path, "pb24")
    r = V.run_tool(
        "pbench",
        "holdout",
        fk.holdout_params(limit=1),
        out=fk.out,
        outputs=NAMES,
        run_id="pb24_own",
    )
    assert r.rc == 0, r.brief()
    for role in ("suite_easy", "suite_main", "blocklist"):
        m = V.measures(r.need(role))
        b = m["pbench.extrapolated_full"]["basis"]
        s = m["pbench.sample"]
        assert b == {
            "by": "후보 묶음",
            "ratio": s["units_in"] / s["units_taken"],
            "inherited": False,
        }
        assert _extrap_problems(m) == [], role


# ───────────────────────────── blocklist_covers 식(파생 층 = 문항 × 2 + 제목 있는 문항 − 겹침) ─────────────────────────────


def _postcheck_failed(fk: V.Chain, d: Path) -> set[str]:
    import re

    r = V.run_postcheck("pbench", d, out=fk.out)
    names = set(re.findall(r"^FAIL ([\w.]+):", r.log, flags=re.M))
    assert (r.rc == 0) == (not names), r.brief()
    return names


def test_pb_blocklist_covers_formula(sib) -> None:
    """파생 층 줄 수 = 문항 수 × 2 + 제목 있는 문항 수 − 겹친 열쇠(평행 법령 겹침 1 건 포함) — 독립 계산과 같고 사후 검사가 통과.
    음성 대조: title_answer 줄을 하나 지우거나·질문 줄을 하나 지우거나·가짜 줄을 더한 사본(헤더 수는 맞춤)은 pbench.blocklist_covers 로 잡힌다."""
    fk, r = sib["fk"], sib["run"]
    bl = r.need("blocklist")
    items = _suite_all(r)
    keys, n_keys, n_titled = _expected_derived(items)
    n = len(items)
    coll = n_keys - len(keys)
    assert coll == 1 and n_titled == n - 4  # 판례 극성 4 문항은 제목 없음
    meas = V.measures(bl)["pbench.blocklist"]
    assert meas["derived"] == len(V.rows(bl, "derived")) == 2 * n + n_titled - coll
    assert _postcheck_failed(fk, bl) == set()

    def fix_header(p: Path, rows: list[dict]) -> None:
        j = V.read_json(p / "blocklist.json")
        j["layers"]["derived"] = len(rows)
        (p / "blocklist.json").write_text(
            json.dumps(j, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    def drop(kind: str):
        def f(p: Path) -> None:
            rows = V.rows(p, "derived")
            victim = next(x for x in rows if x["kind"] == kind)
            rows.remove(victim)
            V.write_rows(p, "derived", rows)
            fix_header(p, rows)

        return f

    def add_bogus(p: Path) -> None:
        rows = V.rows(p, "derived")
        rows.append(
            {
                "key": "sha256:" + hashlib.sha256(b"bogus").hexdigest(),
                "kind": "title_answer",
                "item_id": rows[0]["item_id"],
            }
        )
        rows.sort(key=lambda x: x["key"])
        V.write_rows(p, "derived", rows)
        fix_header(p, rows)

    caught = 0
    for label, fn in (
        ("title_answer 줄 하나 지움", drop("title_answer")),
        ("question 줄 하나 지움", drop("question")),
        ("가짜 title_answer 줄 더함", add_bogus),
    ):
        bad = V.recommit(bl, fn, out=fk.out, name=f"blocklist-neg-{caught}")
        names = _postcheck_failed(fk, bad)
        print(f"음성 대조[{label}]: {sorted(names)}")
        assert "pbench.blocklist_covers" in names, (label, names)
        caught += 1
    print("blocklist_covers 음성 대조 잡힌 수:", caught, "/ 3")
