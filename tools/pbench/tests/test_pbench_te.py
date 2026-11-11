# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품 모듈은 시험 안에서 늦게 import, print 는 음성 대조 출력 증거
"""pbench 수용 시험 PB-01~15(docs/tools/pbench.md §13) — test-engineer. 합성 상류 tests/vslice/make_upstream.py.

도구는 protocol 1 명령 줄로 띄운다(tests/vslice/vslice_lib.py). 기대값은 계약 문안을 따로 계산한 것(vslice_lib.expected_registry).
제품이 없으면 「제품 없음」으로 실패(구현 전 빨강이 정상).
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import inspect
import json
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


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


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("pb_up")))


def _find_attr(pkg: str, name: str):
    """제품 패키지 안 어느 모듈에 있든 그 이름의 객체(계약이 이름을 정함 — 자리는 구현 몫)."""
    import pkgutil

    root = importlib.import_module(pkg)
    for m in [root] + [
        importlib.import_module(f"{pkg}.{x.name}")
        for x in pkgutil.iter_modules(root.__path__)
        if not x.name.startswith("_") and x.name not in ("cli", "__main__")
    ]:
        obj = getattr(m, name, None)
        if obj is not None and not inspect.ismodule(obj):
            return obj
    pytest.fail(f"{pkg} 에 {name} 이 없음(계약 이름 — pbench.md §3·§4.3)", pytrace=False)


def _add_src(tool: str) -> None:
    p = str(REPO / "tools" / tool / "src")
    if p not in sys.path:
        sys.path.insert(0, p)


# ───────────────────────────── ids ─────────────────────────────


def test_pb_01_time_split_and_group_closure(ch) -> None:
    """PB-01: 기준일 이후 판례 2 → time_split 2, 그 원심(같은 법원) → group_closure, 같은 번호 다른 법원은 묶이지 않음."""
    reg = V.registry_units(ch.ids())
    docs = {k: v for k, v in reg.items() if v["kind"] == "doc"}
    by_reason = {u["doc_id"]: u["reason"] for u in docs.values()}
    assert by_reason == {
        "prec:990001": "time_split",
        "prec:990012": "time_split",
        "prec:990002": "group_closure",
    }, by_reason
    assert reg["doc:prec:990001"]["group_id"] == reg["doc:prec:990002"]["group_id"]
    assert "doc:prec:990003" not in reg, "같은 사건번호·다른 법원(부산고등법원) 판례가 묶임"
    # 음성 대조(시험 분기): 법원 대조를 끈 계산은 prec:990003 을 묶음 — fixture 가 그 차이를 가름
    off = V.expected_registry(ch.up, court_check=False)
    print("음성 대조(법원 대조 끔):", sorted(set(off) - set(reg)))
    assert "doc:prec:990003" in off


def test_pb_02_items_per_statute_and_police(ch, tmp_path) -> None:
    """PB-02: 법령마다 per_statute 항목, 경찰 소관(소관부처에 경찰청) 법령은 police_statute_max 항목 — 고른 조까지 계약 규칙 그대로."""
    reg = V.registry_units(ch.ids())
    got = {k for k, v in reg.items() if v["kind"] == "item"}
    want = {k for k, v in V.expected_registry(ch.up).items() if v["kind"] == "item"}
    assert got == want, (
        f"항목 표집이 계약 규칙(sha256 holdout:<seed>:<법령키>#<열쇠> 앞 k)과 다름\n제품만 {sorted(got - want)}\n기대만 {sorted(want - got)}"
    )
    per_law = {}
    for k in got:
        per_law[k.split("#")[0]] = per_law.get(k.split("#")[0], 0) + 1
    assert (
        per_law["item:law:9900012025010199001"] == 5
        and per_law["item:law:9900022025020199002"] == 1
    )
    m = V.measures(ch.ids())["pbench.police_stratum"]
    assert m["items"] == 10 and m["statutes"] in (2, 3), (
        m
    )  # statutes 가 항목 0 인 경찰 소관 법령(synth_denied)을 세는지는 계약이 정하지 않음
    # 음성 대조: 소관부처를 「해양경찰청」으로 바꾼 fixture → 그 법령은 per_statute(1)만
    up2 = mu.build(tmp_path / "up2")
    law = up2.arts["law"]["text"]

    def to_coast(p: Path) -> None:
        recs = V.rows(p, "documents")
        for r in recs:
            if r["id"].startswith("law:9900012025010199001"):
                r["metadata"]["src"]["소관부처"] = "해양경찰청"
        V.write_rows(p, "documents", recs)

    law2 = V.recommit(law, to_coast, name="law-text-coast")  # up2 = 이미 별도 루트
    c2 = V.Chain(up2)
    p = c2.ids_params(
        text=[V.art(law2)] + [c2.text(s) for s in ("precedent", "admrul", "synth_denied")]
    )
    r = V.run_tool(
        "pbench", "ids", p, out=up2.output_dir, outputs={"id_registry": "id-registry-coast"}
    )
    reg2 = V.registry_units(r.need("id_registry"))
    n = sum(1 for k in reg2 if k.startswith("item:law:9900012025010199001#"))
    print("음성 대조(해양경찰청):", n)
    assert n == 1


def test_pb_03_items_do_not_spread_to_documents(ch) -> None:
    """PB-03: 보존 항목이 있는 법령의 본문·부칙·별표, 별표 사본(같은 dup_group)을 가진 두 법령 — 모두 exclude_doc 아님."""
    reg = V.registry_units(ch.ids())
    law_docs = [
        u
        for u in reg.values()
        if u["doc_id"].startswith("law:") and u["train_policy"] == "exclude_doc"
    ]
    assert law_docs == [], law_docs
    assert all(
        u["kind"] == "item" and u["train_policy"] == "exclude_item"
        for u in reg.values()
        if u["doc_id"].startswith("law:")
    )
    gids = [u["group_id"] for u in reg.values() if u["kind"] == "item"]
    assert len(gids) == len(set(gids)), (
        "항목 단위가 서로 같은 묶음으로 엮임(자기 하나가 묶음이어야)"
    )


def test_pb_04_deterministic_and_seed(ch, tmp_path) -> None:
    """PB-04: 같은 입력 두 번(다른 출력 루트) → registry·suite·blocklist content_id 같음, seed 를 바꾸면 항목 표집이 달라짐."""
    c2 = V.Chain(mu.build(tmp_path / "up_twin"))
    for role in ("suite_easy", "suite_main", "blocklist"):
        assert (
            V.manifest(ch.holdout().need(role))["content_id"]
            == V.manifest(c2.holdout().need(role))["content_id"]
        ), role
    assert V.manifest(ch.ids())["content_id"] == V.manifest(c2.ids())["content_id"]
    r = V.run_tool(
        "pbench",
        "ids",
        ch.ids_params(seed=1),
        out=ch.out,
        outputs={"id_registry": "id-registry-seed1"},
    )
    a = {k for k in V.registry_units(ch.ids()) if k.startswith("item:")}
    b = {k for k in V.registry_units(r.need("id_registry")) if k.startswith("item:")}
    want = {k for k, v in V.expected_registry(ch.up, seed=1).items() if v["kind"] == "item"}
    assert a != b and b == want


# ───────────────────────────── holdout ─────────────────────────────


def _tier_groups(ch) -> dict[str, set[str]]:
    h = ch.holdout()
    return {
        t: {i["group_id"] for i in V.suite_items(h.need(f"suite_{t}"))} for t in ("easy", "main")
    }


def test_pb_05_tier_split(ch, tmp_path) -> None:
    """PB-05: 같은 group_id 의 문항은 같은 tier, easy ∩ main = ∅, tier 는 sha256(tier:<seed>:<group_id>) 첫 바이트 규칙."""
    import hashlib

    g = _tier_groups(ch)
    assert not (g["easy"] & g["main"]), g["easy"] & g["main"]
    for t, gs in g.items():
        for gid in gs:
            want = (
                "easy"
                if hashlib.sha256(f"tier:0:{gid}".encode()).digest()[0] < 256 * 0.5
                else "main"
            )
            assert want == t, (gid, t)
    assert sum(len(V.suite_items(ch.holdout().need(f"suite_{t}"))) for t in ("easy", "main")) >= 1
    # 음성 대조: easy 문항 하나를 main 에도 넣은 suite → pbench.tier_split_recheck
    easy = V.suite_items(ch.holdout().need("suite_easy"))
    main_dir = ch.holdout().need("suite_main")
    if not easy:
        pytest.fail(
            "easy 묶음이 비어 음성 대조를 만들 수 없음 — fixture 로 easy 문항이 생겨야 함(easy_share 0.5)",
            pytrace=False,
        )

    def straddle(p: Path) -> None:
        items = sorted(V.suite_items(p) + [easy[0]], key=lambda x: x["id"])
        V.write_rows(p, "items", items)
        sj = V.read_json(p / "suite.json")
        t = sj["tasks"].setdefault(easy[0]["task"], {"n": 0, "position_counts": []})
        t["n"] += 1
        (p / "suite.json").write_text(
            json.dumps(sj, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(main_dir, straddle, name="suite-main-straddle", out=ch.out)
    r = V.run_postcheck("pbench", bad, out=ch.out)
    print("음성 대조(묶음이 두 tier 에):", r.rc, r.says("pbench.tier_split_recheck"))
    assert r.rc != 0 and r.says("pbench.tier_split_recheck"), r.brief()


def test_pb_06_position_balance(ch, tmp_path) -> None:
    """PB-06: tier·과제마다 정답 자리별 수 차 ≤ 1, 보기 key(섞기 전 자리) 보존."""
    h = ch.holdout()
    cands = {i["id"]: i for s in ("law", "precedent") for i in V.rows(ch.bench(s), "items")}
    for t in ("easy", "main"):
        by_task: dict[str, list[int]] = {}
        for it in V.suite_items(h.need(f"suite_{t}")):
            k = len(it["prompt"]["options"])
            by_task.setdefault(it["task"], [0] * k)[it["answer"]["choice_index"]] += 1
            c = cands[it["id"]]
            assert sorted(o["key"] for o in it["prompt"]["options"]) == sorted(
                o["key"] for o in c["prompt"]["options"]
            )
            assert it["answer"]["text"] == c["answer"]["text"]
            right = [o for o in it["prompt"]["options"] if o["text"] == c["answer"]["text"]]
            assert (
                right[0]["key"]
                == [o for o in c["prompt"]["options"] if o["text"] == c["answer"]["text"]][0]["key"]
            )
        for task, cnt in by_task.items():
            assert max(cnt) - min(cnt) <= 1, (t, task, cnt)
    # 음성 대조: 정답을 모두 첫 자리(A)로 옮긴 suite → pbench.position_balance
    main_dir = h.need("suite_main")

    def all_a(p: Path) -> None:
        items = V.suite_items(p)
        for it in items:
            opts = it["prompt"]["options"]
            i = it["answer"]["choice_index"]
            it["prompt"]["options"] = [opts[i]] + [o for j, o in enumerate(opts) if j != i]
            it["answer"]["choice_index"] = 0
        V.write_rows(p, "items", items)

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(main_dir, all_a, name="suite-main-all-a", out=ch.out)
    r = V.run_postcheck("pbench", bad, out=ch.out)
    print("음성 대조(정답 모두 A):", r.rc, r.says("pbench.position_balance"))
    assert r.rc != 0 and r.says("pbench.position_balance"), r.brief()


def _no_new_artifact(out: Path, before: set) -> list:
    return [p for p in (out / "pbench").rglob("manifest.json") if p not in before]


def test_pb_07_sealed_tiers_not_implemented(ch) -> None:
    """PB-07: tiers = [final_aux] → param_value_not_implemented, 끝 코드 2, manifest 없음."""
    p = ch.holdout_params(tiers=["final_aux"])
    before = set((ch.out / "pbench").rglob("manifest.json"))
    names = {"suite_easy": "suite-easy-g", "suite_main": "suite-main-g", "blocklist": "blocklist-g"}
    r = V.run_tool("pbench", "holdout", p, out=ch.out, outputs=names, run_id="pb07")
    assert r.rc == 2 and "param_value_not_implemented" in r.failure_errors(), r.brief()
    assert not [x for x in _no_new_artifact(ch.out, before) if x.parts[-3] in names.values()]


def test_pb_08_evaluate_denied_candidates(ch, tmp_path) -> None:
    """PB-08: evaluate = deny 인 후보 → rights_action_denied(끝 코드 2), spine 권리 검사도 실행 전 거부, allow 면 통과."""
    from pmodel_core import rights

    law = ch.bench("law")
    m = V.manifest(law)
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    denied = V.recommit(
        law,
        lambda p: None,
        name="law-bench-candidates-deny",
        fields={"rights": {**m["rights"], "evaluate": "deny"}},
        out=ch.out,
    )
    names = {"suite_easy": "suite-easy-d", "suite_main": "suite-main-d", "blocklist": "blocklist-d"}
    p = ch.holdout_params(candidates=[V.art(denied), V.art(ch.bench("precedent"))])
    r = V.run_tool("pbench", "holdout", p, out=ch.out, outputs=names, run_id="pb08")
    assert r.rc == 2 and "rights_action_denied" in r.failure_errors(), r.brief()
    assert all(r.art_dir(x) is None for x in names)
    assert rights.purpose_problems(
        V.manifest(denied)["rights"], action="evaluate", purpose="poc", where="te"
    )
    assert not rights.purpose_problems(m["rights"], action="evaluate", purpose="poc", where="te")
    ch.holdout()  # allow(원래 후보)로는 통과 — 같은 입력의 다른 결과로 원인 확인


def test_pb_09_article_eligible_same_in_pbench_and_derive(ch) -> None:
    """PB-09: article_eligible 의 pbench 구현과 derive 구현이 fixture 전 조문에서 같은 답(그리고 계약 문안과 같음)."""
    V.require("pbench", "derive")
    _add_src("pbench")
    _add_src("derive")
    fp, fd = (
        _find_attr("pmodel_pbench", "article_eligible"),
        _find_attr("pmodel_derive", "article_eligible"),
    )
    diffs = []
    for s in ("law", "synth_denied"):
        for d in V.docs_of(ch.up, s):
            if d["metadata"]["doc_kind"] != "law_main":
                continue
            mine = set(V.eligible_articles(d["text"]))
            for a in V.articles(d["text"]):
                args = (d, a["key"])
                try:
                    x, y = bool(fp(*args)), bool(fd(*args))
                except (TypeError, KeyError, AttributeError):
                    x, y = bool(fp(d["text"], a["key"])), bool(fd(d["text"], a["key"]))
                if not (x == y == (a["key"] in mine)):
                    diffs.append((d["id"], a["key"], x, y, a["key"] in mine))
    assert diffs == [], diffs[:10]
    # 음성 대조(시험 분기): 범용 제목 목록에서 「과태료」를 뺀 판정은 경찰 법령에서 다른 답(제7조가 적격) — fixture 가 차이를 가름
    l1 = V.docs_of(ch.up, "law")[0]["text"]
    alt = V.eligible_articles(l1, [t for t in V.GENERIC_TITLES_V1 if t != "과태료"])
    print("음성 대조(범용 제목 목록 바꿈):", sorted(set(alt) - set(V.eligible_articles(l1))))
    assert "제7조" in alt and "제7조" not in V.eligible_articles(l1)


def test_pb_10_norm1_same_in_pbench_and_mix() -> None:
    """PB-10: norm-1 정규화의 pbench 사본과 mix 사본이 같은 열쇠(공백·전각 문장부호·NFD 입력 포함)."""
    import unicodedata

    V.require("pbench", "mix")
    _add_src("pbench")
    _add_src("mix")
    names = ("norm1", "norm", "norm_1")

    def pick(pkg):
        for n in names:
            try:
                return _find_attr(pkg, n)
            except pytest.fail.Exception:
                continue
        pytest.fail(f"{pkg} 에 norm-1 함수(norm1·norm) 없음", pytrace=False)

    fp, fm = pick("pmodel_pbench"), pick("pmodel_mix")
    probes = [
        "「가상치안질서법」에서  「현장 확인」을(를) 정한 조문은?",
        "ＡＢＣ abc，。！？",
        unicodedata.normalize("NFD", "한글 판시사항"),
        "다음 판시사항의\t쟁점\n(적극)",
        "Ⅰ. 로마 숫자 · 가운뎃점 — 대시",
        "😀 이모지 ‘따옴표’",
    ]
    bad = [(s, fp(s), fm(s), V.norm1(s)) for s in probes if not (fp(s) == fm(s) == V.norm1(s))]
    assert bad == [], bad
    # 음성 대조(시험 분기): casefold 를 뺀 사본은 다른 열쇠
    assert V.norm1("ABC") != "".join(
        c for c in unicodedata.normalize("NFC", "ABC") if not c.isspace()
    )


def test_pb_11_sample_floor(tmp_path) -> None:
    """PB-11: --limit 1 표본에서도 시점 분리·항목 표집·경찰 소관 갈래가 각각 ≥ 1, floor_added 에 셈."""
    import hashlib

    c = V.Chain(mu.build(tmp_path / "up"), limit=1)
    reg = V.registry_units(c.ids())
    reasons = {u["reason"] for u in reg.values()}
    assert {"time_split", "item_sample", "group_closure"} <= reasons, (
        reasons
    )  # 묶음 닫기 갈래도 바닥(D2-0189 ⑦)
    m = V.measures(c.ids())
    assert m["pbench.police_stratum"]["statutes"] >= 1, m["pbench.police_stratum"]
    assert (m["pbench.sample"] or {}).get("floor_added", 0) >= 1, m["pbench.sample"]
    # 음성 대조(시험 분기): 바닥 규칙 없이 「단위 해시 순 앞 1」만이면 판례 표본에 시점 분리 판례가 없음
    keys = sorted(
        (str(d["metadata"]["src"]["판례정보일련번호"]) for d in V.docs_of(c.up, "precedent")),
        key=lambda k: hashlib.sha256(f"sample:{k}".encode()).hexdigest(),
    )
    print("음성 대조(바닥 규칙 끔): 판례 표본 =", keys[:1])
    assert keys[0] not in ("990001", "990012"), (
        "fixture 가 바닥 규칙을 가르지 못함 — 표본 첫 단위가 이미 시점 분리"
    )


def test_pb_12_registry_version_mismatch(ch) -> None:
    """PB-12: 다른 registry 로 만든 후보 → holdout inputs.registry_version 거부."""
    assert not ch.out.resolve().is_relative_to((REPO / "output").resolve())
    r2 = V.run_tool(
        "pbench",
        "ids",
        ch.ids_params(seed=7),
        out=ch.out,
        outputs={"id_registry": "id-registry-seed7"},
    )
    # 실제 wiring 선택은 보존하고 prep2 소비 경계만 명시적인 study fixture로 잇는다.
    reg2 = V.art(V.make_consumer_study_fixture(r2.need("id_registry"), out=ch.out))
    clean_params = ch.clean_params("law", registry=reg2)
    sample = V.run_tool(
        "prep",
        "clean",
        {**clean_params, "limit": 100000},
        out=ch.out,
        outputs={"clean": "law-clean-r7"},
    ).need("clean")
    cl = V.run_tool(
        "prep",
        "clean",
        {**clean_params, "full_run_approval": f"D2-0001@{sample.name}"},
        out=ch.out,
        outputs={"clean": "law-clean-r7"},
    ).need("clean")
    params = ch.derive_params("law", clean=V.art(cl), registry=reg2)
    import prep_fixture as pf

    params["marks"] = V.art(pf.make_empty_marks(ch.out, [cl]))
    db = V.run_tool(
        "derive",
        "bench",
        params,
        out=ch.out,
        outputs={"candidates": "law-bench-candidates-r7"},
    )
    p = ch.holdout_params(candidates=[V.art(db.need("candidates")), V.art(ch.bench("precedent"))])
    r = V.run_tool(
        "pbench",
        "holdout",
        p,
        out=ch.out,
        run_id="pb12",
        outputs={
            "suite_easy": "suite-easy-r7",
            "suite_main": "suite-main-r7",
            "blocklist": "blocklist-r7",
        },
    )
    assert (
        r.rc == 2
        and "input_invalid" in r.failure_errors()
        and "inputs.registry_version" in r.failure_items()
    ), r.brief()


def test_pb_13_unit_rules_match_sources_toml() -> None:
    """PB-13: 단위 규칙 표(UNIT_RULES)의 doc_kind → 필드가 recipes/police/sources.toml 의 그 원천 id_fields 이름."""
    V.require("pbench")
    _add_src("pbench")
    rules = _find_attr("pmodel_pbench", "UNIT_RULES")
    with open(REPO / "recipes" / "police" / "sources.toml", "rb") as f:
        src = tomllib.load(f)

    def problems(table) -> list[str]:
        fields = {
            (f["doc_kind"], f["field"]) for s in ("law", "precedent") for f in src[s]["id_fields"]
        }
        out = []
        for kind, fld in dict(table).items():
            fld = fld.split(".")[-1] if isinstance(fld, str) else fld
            if (kind, fld) not in fields:
                out.append(f"{kind} → {fld} 가 sources.toml id_fields 에 없음")
        want = {"law_main", "law_addenda", "law_annex", "precedent"}
        if set(dict(table)) != want:
            out.append(f"doc_kind 집합 {sorted(dict(table))} ≠ {sorted(want)}")
        return out

    assert problems(rules) == []
    bad = {**dict(rules), "precedent": "metadata.src.판례일련번호"}
    print("음성 대조(필드 이름 바꿈):", problems(bad))
    assert problems(bad)


def test_pb_14_dangi_date(ch) -> None:
    """PB-14: 단기 연호 판례(42901015) → 서기 1957 로 바뀌어 시점 분리 아님, dangi_converted = 1, undated = 2."""
    reg = V.registry_units(ch.ids())
    assert "doc:prec:990011" not in reg
    m = V.measures(ch.ids())
    assert (
        m["pbench.dangi_converted"] == 1
        and m["pbench.undated"] == 2
        and m["pbench.date_out_of_range"] == 0
    ), {
        k: m.get(k)
        for k in ("pbench.dangi_converted", "pbench.undated", "pbench.date_out_of_range")
    }
    assert "doc:prec:990011" in V.expected_registry(ch.up, dangi=False), (
        "음성 대조: 바꾸기를 끈 계산은 옛 판례를 잡아야 함"
    )


def test_pb_15_exposure_marks(ch) -> None:
    """PB-15: 노출 표지 — 조문 문항 in_training, 극성 문항 held_out, question = blocked."""
    h = ch.holdout()
    seen = set()
    for t in ("easy", "main"):
        for it in V.suite_items(h.need(f"suite_{t}")):
            want = {"article_number": "in_training", "holding_polarity": "held_out"}[it["task"]]
            assert it["exposure"] == {"question": "blocked", "source_text": want}, it["id"]
            seen.add(it["task"])
    assert seen == {"article_number", "holding_polarity"}, seen


# ───────────────────────────── 산출물 공통(계약 §7·§8) ─────────────────────────────


def test_pb_registry_header_ledger_paths(ch) -> None:
    """registry.json 꼴(v0·wiring·sources 에 단위 0 원천 포함·counts), 장부 보존식, 절대경로 없음."""
    d = ch.ids()
    rj = V.read_json(d / "registry.json")
    assert rj["version"] == "v0" and rj["purpose"] == "wiring" and rj["rules_version"] == 1
    assert set(rj["sources"]) == {"law", "precedent", "admrul", "synth_denied"}, rj["sources"]
    assert rj["counts"] == {"time_split": 2, "group_closure": 1, "item_sample": 11}, rj["counts"]
    assert set(rj["regroup_keys"]) == {"doc_id", "case_key", "context_hash"}
    assert V.ledger_problems(V.measures(d), "pbench") == []
    assert V.no_abs_paths(d) == []
    m = V.manifest(d)
    assert all(v == "allow" for v in m["rights"].values()), m["rights"]
    assert {p["role"] for p in m["parents"]} == {"text"} and len(m["parents"]) == 4


def test_pb_blocklist_covers(ch) -> None:
    """blocklist: id 층 = registry 단위 수, 파생 층 = 두 묶음 문항 × 2 열쇠 + 제목 있는 문항의 title_answer − 겹침, 열쇠 = norm-1 sha256(독립 계산)."""
    h = ch.holdout()
    bl = h.need("blocklist")
    ids = V.rows(bl, "ids")
    assert {x["unit_id"] for x in ids} == set(V.registry_units(ch.ids()))
    want = set()
    for t in ("easy", "main"):
        for it in V.suite_items(h.need(f"suite_{t}")):
            want |= set(V.block_keys(it["prompt"]["question"], it["answer"]["text"]))
            # 판 2 — 제목 + 정답 열쇠(독립 계산, 계약 §4.3.1 — 질문 문자열은 쓰지 않음)
            if it.get("title"):
                tk = "title_answer␞" + V.norm1(it["title"]) + "␞" + V.norm1(it["answer"]["text"])
                want.add("sha256:" + hashlib.sha256(tk.encode()).hexdigest())
    got = {x["key"] for x in V.rows(bl, "derived")}
    assert got == want, f"제품만 {len(got - want)} · 기대만 {len(want - got)}"
    assert V.read_json(bl / "blocklist.json")["norm_version"] == "norm-1"
