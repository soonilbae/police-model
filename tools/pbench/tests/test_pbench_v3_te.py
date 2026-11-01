# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""pbench 계약 판 3(pbench.md §16, D2-0264·D2-0272) 독립 시험(test-engineer) — PB-30 입력 갈래 · PB-31 평가 전용 · PB-32 묶음 · PB-33 최종 보존 · PB-34 제외 기록도 단위 · PB-35 사본 넷 + 경계 검사 확장.

입력 = ingest 계약 판 13(bench_items)이 만든 진짜 qa 산출물(합성 문항 — 실제 문항 글 없음). 기대값은 §16.2·§16.3 문안에서 이 파일이 따로 계산한다.
(PB-36 실데이터는 시험이 아니라 work/ingest-ga/te/real_checks.py)
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(
    0, str(REPO / "tools/ingest/tests")
)  # 합성 문항 도우미(v13_lib)·ingest 하네스를 빌려 쓴다 — 모듈 이름이 겹치지 않는다
import ingest_qa_te_lib as L  # noqa: E402
import pbench_testlib as P  # noqa: E402
import v13_lib as W  # noqa: E402
from pmodel_pbench import _frame as F  # noqa: E402

TYPES = REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
ALL_KEYS = ["doc_id", "case_key", "context_hash", "question_near_dup"]


def nfc(s):
    return unicodedata.normalize("NFC", s)


def squash(s):
    return "".join(ch for ch in nfc(s) if not ch.isspace())


def qkey(question, options):
    body = squash(question) + "\x1e" + "\x1f".join(sorted(squash(o) for o in options))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def lrow(q, opts=("가", "나"), label="A", **kw):
    row = {"question": q, "label": label}
    for i, o in enumerate(opts):
        row["ABCDE"[i]] = o
    row.update(kw)
    return row


class World:
    """한 출력 루트에 여러 원천의 ingest qa 산출물을 쌓고 pbench ids 를 돌린다."""

    def __init__(self, tmp: Path):
        self.root = Path(tempfile.mkdtemp(prefix="pbw_", dir=tmp))
        self.out = self.root / "output"
        self.n = 0

    def ingest(self, key, files, over=None, sample=None):
        c = W.corpus_with(files)
        over = dict(over or {})
        over.setdefault("inputs", sorted({"x/*." + n.rsplit(".", 1)[1] for n in files}))
        over.setdefault("qa_id_fields", [])
        if sample is not None:
            over["sample"] = sample
        pr = L._exec(
            key,
            c,
            self.out,
            params=W.params(key, **over),
            extra=(),
            src=L.src_base(),
            timeout=300,
            name=f"p{self.n}.json",
        )
        self.n += 1
        assert pr.returncode == 0, f"ingest {key}: {pr.stdout[-900:]}"
        return pr

    def qa(self, *keys):
        return [P.ref(self.out, "ingest", f"{k.replace('_', '-')}-qa") for k in keys]

    def ids(self, qa_keys=(), *, text=None, **kw):
        params = {"regroup_keys": ALL_KEYS, "final_heldout_sources": [], **kw}
        if qa_keys:
            params["qa"] = self.qa(*qa_keys)
        if text is not None:
            params["text"] = text
        self.n += 1
        rc, st, txt = P.run(
            "pbench",
            "ids",
            params,
            self.out,
            self.root / f"run{self.n}",
            outputs={"id_registry": "id-registry-eval-v0"},
        )
        return rc, st, txt

    def registry(self):
        d = max(
            (self.out / "pbench" / "id-registry-eval-v0").glob("*/manifest.json"),
            key=lambda p: p.stat().st_mtime_ns,
        ).parent  # 가장 나중에 만든 것
        return (
            d,
            json.loads((d / "registry.json").read_text(encoding="utf-8")),
            {u["unit_id"]: u for u in F.iter_shards(d / "units")},
        )

    def measures(self):
        d = self.registry()[0]
        return json.loads((d / "measures.json").read_text(encoding="utf-8"))


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def err_names(st) -> set:
    if not st:
        return set()
    if st.get("error_type") == "precheck":
        return {f.get("error") for f in st.get("failures", [])}
    return {st.get("error_type")}


KBL_ROWS = [
    lrow("공통 질문 하나?", ("가", "나")),
    lrow("공통 질문 둘?", ("다", "라"), label="B"),
    lrow("공통 질문 하나?", ("가", "나")),
]  # 1·3 은 같은 묶음(r1)
KCL_ROWS = [
    lrow("공통 질문 둘?", (" 라", "다 "), label="A"),
    lrow("KCL 만의 질문?", ("가", "나")),
]  # 1 은 KBL 2번과 원천 사이 일치(보기 순서·공백만 다름)


@pytest.fixture
def two(world):
    world.ingest("bench_kbl", {"a.json": ("json", KBL_ROWS)})
    world.ingest("bench_kcl", {"m.json": ("json", KCL_ROWS)})
    return world


# ═══════════════════ PB-30 — 입력 갈래 ═══════════════════
def test_pb30_qa_only_input_makes_record_units_and_a_study_purpose(two):
    rc, st, txt = two.ids(("bench_kbl", "bench_kcl"), final_heldout_sources=["bench_kcl"])
    assert rc == 0, txt[-1500:]
    d, reg, units = two.registry()
    assert reg["purpose"] == "study" and reg["sources"] == ["bench_kbl", "bench_kcl"]
    assert [i["role"] for i in reg["inputs"]] == ["qa", "qa"]
    want_inputs = {
        json.loads((P_d / "manifest.json").read_text(encoding="utf-8"))["content_id"]
        for P_d in [
            sorted((two.out / "ingest" / n).glob("*/manifest.json"))[-1].parent
            for n in ("bench-kbl-qa", "bench-kcl-qa")
        ]
    }
    assert {i["content_id"] for i in reg["inputs"]} == want_inputs, (
        "inputs 가 qa 산출물의 content_id 를 고정"
    )
    ids = [f"qa:bench_kbl:a.json:{i}" for i in (1, 2, 3)] + [
        f"qa:bench_kcl:m.json:{i}" for i in (1, 2)
    ]
    assert set(units) == {f"record:{i}" for i in ids}, sorted(units)
    for i in ids:
        u = units[f"record:{i}"]
        assert (u["kind"], u["doc_id"], u["item_key"], u["train_policy"]) == (
            "record",
            i,
            None,
            "exclude_item",
        ), u
        assert u["source"] == i.split(":")[1]
    assert reg["counts"]["eval_source"] + reg["counts"]["final_reserve"] == 5


def test_pb30_text_is_optional_and_neither_input_is_refused(two):
    rc, st, txt = two.ids((), text=None)
    assert rc != 0 and err_names(st) & {"input_invalid", "input_missing", "param_invalid"}, (
        rc,
        err_names(st),
    )


def test_pb30_text_only_input_is_unchanged_from_version_2(tmp_path, fresh):
    """text 만 입력인 run(배선 판)의 단위 샤드 바이트가 판 2(기준 커밋)와 같다 — qa 입력을 더한 판이 옛 입력을 건드리지 않음."""
    base = tmp_path / "base"
    base.mkdir()
    p = subprocess.run(
        f"git -C {REPO} archive 35fe357 tools/pbench/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/pbench/src/pmodel_pbench").is_dir():
        pytest.skip("기준 커밋의 pbench 소스를 꺼내지 못함")
    outs = {}
    for tag, pp in (("old", str(base / "tools/pbench/src")), ("new", None)):
        out = tmp_path / f"o_{tag}" / "output"
        shutil.copytree(fresh, out)
        params = P.ids_params(out)
        pf = tmp_path / f"{tag}.json"
        pf.write_text(
            json.dumps(
                {
                    "bundle_version": 1,
                    "params": params,
                    "outputs": {"id_registry": "id-registry-v0"},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        env = {**os.environ}
        if pp:
            env["PYTHONPATH"] = pp + os.pathsep + env.get("PYTHONPATH", "")
        run_dir = tmp_path / f"r_{tag}"
        run_dir.mkdir()
        r = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_pbench",
                "ids",
                "--params",
                str(pf),
                "--out",
                str(out),
                "--run-dir",
                str(run_dir),
            ],
            capture_output=True,
            text=True,
            cwd=REPO,
            env=env,
        )
        assert r.returncode == 0, (tag, r.stdout[-700:] + r.stderr[-500:])
        d = sorted((out / "pbench" / "id-registry-v0").glob("*/manifest.json"))[-1].parent
        outs[tag] = {
            str(f.relative_to(d)): f.read_bytes()
            for f in sorted((d / "units").rglob("*"))
            if f.is_file()
        }
        reg = json.loads((d / "registry.json").read_text(encoding="utf-8"))
        assert reg["purpose"] == "wiring"
    assert outs["old"] == outs["new"], "text 만 입력인 배선 판의 단위 샤드 바이트가 바뀜"


# ═══════════════════ PB-31 — 평가 전용만 ═══════════════════
@pytest.mark.parametrize(
    ("rights", "why"),
    [
        ({"train": "allow"}, "train = allow"),
        ({"train": "poc_only"}, "train = poc_only(deny 만 평가 전용)"),
        ({"evaluate": "deny"}, "evaluate = deny"),
    ],
    ids=["train_allow", "train_poc", "evaluate_deny"],
)
def test_pb31_non_eval_only_qa_input_is_input_invalid(world, rights, why):
    base = W.params("bench_kbl")["params"]["rights"]
    world.ingest("bench_kbl", {"a.json": ("json", KBL_ROWS)}, over={"rights": {**base, **rights}})
    rc, st, txt = world.ids(("bench_kbl",))
    print(why, "→", rc, err_names(st))
    assert rc != 0 and "input_invalid" in err_names(st), (why, txt[-600:])
    assert not list((world.out / "pbench").glob("id-registry-eval-v0/*/manifest.json")), (
        "거부했는데 산출물이 생김"
    )


def test_pb31_eval_only_rights_pass(two):
    rc, st, txt = two.ids(("bench_kbl", "bench_kcl"))
    assert rc == 0, txt[-800:]


# ═══════════════════ PB-32 — 묶음 ═══════════════════
def test_pb32_cross_source_same_question_is_one_component_and_same_source_template_stays_apart(
    world,
):
    # 같은 원천 안: 줄기·보기 같고 지문만 다른 두 문항(템플릿) — group_id 가 달라 따로. 원천 사이: 보기 순서·공백만 다른 같은 문항 → 한 성분.
    # (한 파일 안의 행은 열 집합이 같아야 하므로 지문 열 query 를 모든 행에 둔다 — 빈 값은 지문 없음)
    kbl = [
        lrow("템플릿 질문?", ("가", "나"), query="지문 하나"),
        lrow("템플릿 질문?", ("가", "나"), query="지문 둘"),
        lrow("원천 사이 질문?", ("갑", "을"), query=""),
        lrow("중복 질문?", ("가", "나"), query=""),
        lrow("중복 질문?", ("가", "나"), query=""),
    ]
    kcl = [lrow("원천  사이 질문?", ("을 ", " 갑"))]
    world.ingest("bench_kbl", {"a.json": ("json", kbl)})
    world.ingest("bench_kcl", {"m.json": ("json", kcl)})
    rc, st, txt = world.ids(("bench_kbl", "bench_kcl"))
    assert rc == 0, txt[-800:]
    _d, _reg, units = world.registry()
    gid = {k.split("record:qa:")[1]: u["group_id"] for k, u in units.items()}
    assert gid["bench_kbl:a.json:1"] != gid["bench_kbl:a.json:2"], (
        "같은 원천 템플릿 문항(지문만 다름)은 따로"
    )
    assert gid["bench_kbl:a.json:3"] == gid["bench_kcl:m.json:1"], (
        "원천 사이 정규화 질문+보기 일치는 한 성분"
    )
    assert gid["bench_kbl:a.json:4"] == gid["bench_kbl:a.json:5"], (
        "같은 원천 같은 group_id(r1)는 한 성분"
    )
    # 성분 id = group:<성분 안 기록 id 최솟값> (기록 id 코드포인트 순)
    members = {"bench_kbl:a.json:3", "bench_kcl:m.json:1"}
    assert gid["bench_kbl:a.json:3"] == "group:qa:" + min(members), gid["bench_kbl:a.json:3"]
    m = world.measures()["pbench.qa_units"]
    assert (
        m["cross_source_edges"] == 1
        and m["multi_source_components"] == 1
        and m["largest_component"] == 2
    ), m
    assert m["by_source"] == {
        "bench_kbl": {"records": 5, "excluded": 0},
        "bench_kcl": {"records": 1, "excluded": 0},
    }, m["by_source"]
    assert m["keys_not_applied"] == ["case_key", "context_hash"], m["keys_not_applied"]


def test_pb32_question_key_oracle_is_independent_of_option_order_and_whitespace():
    assert qkey("가 나?", ("x", "y")) == qkey("가나?", ("y ", " x"))
    assert qkey("가 나?", ("x", "y")) != qkey("가 나?", ("x", "z"))


def test_pb32_same_stem_different_options_across_sources_do_not_merge(world):
    world.ingest("bench_kbl", {"a.json": ("json", [lrow("다음 중 옳은 것은?", ("가", "나"))])})
    world.ingest("bench_kcl", {"m.json": ("json", [lrow("다음 중 옳은 것은?", ("가", "다"))])})
    assert world.ids(("bench_kbl", "bench_kcl"))[0] == 0
    _d, _r, units = world.registry()
    assert len({u["group_id"] for u in units.values()}) == 2
    assert world.measures()["pbench.qa_units"]["cross_source_edges"] == 0


def test_pb32_instruction_without_options_uses_the_instruction_as_the_question_key(world):
    rows = [
        {"key": 1, "prompt": "지시 문장 하나", "instruction_id_list": ["a:b"], "kwargs": [{"n": 1}]}
    ]
    qif = [{"subset": "all", "field": "key", "nullable": False}]
    world.ingest("bench_koifeval", {"if.parquet": ("parquet", rows)}, over={"qa_id_fields": qif})
    world.ingest(
        "bench_kosimpleqa",
        {"s.json": ("json", [{"category": "문화", "content": "지시  문장 하나", "answer": "답"}])},
    )
    assert world.ids(("bench_koifeval", "bench_kosimpleqa"))[0] == 0
    _d, _r, units = world.registry()
    assert len({u["group_id"] for u in units.values()}) == 1, (
        "지시/질문이 정규화 일치하고 보기가 모두 없으면 원천 사이 일치"
    )


def test_pb32_regroup_keys_requested_but_not_applicable_are_reported(two):
    assert two.ids(("bench_kbl", "bench_kcl"), regroup_keys=["doc_id", "question_near_dup"])[0] == 0
    assert two.measures()["pbench.qa_units"]["keys_not_applied"] == []
    assert two.ids(("bench_kbl", "bench_kcl"), regroup_keys=["case_key", "context_hash"])[0] == 0
    assert two.measures()["pbench.qa_units"]["keys_not_applied"] == ["case_key", "context_hash"]
    _d, _r, units = two.registry()
    assert len({u["group_id"] for u in units.values()}) == len(units), (
        "문항 열쇠를 안 쓰면 아무것도 묶이지 않음"
    )


# ═══════════════════ PB-33 — 최종 보존 후보 ═══════════════════
def test_pb33_final_heldout_source_records_are_final_reserve(two):
    rc, st, txt = two.ids(("bench_kbl", "bench_kcl"), final_heldout_sources=["bench_kcl"])
    assert rc == 0, txt[-600:]
    _d, reg, units = two.registry()
    for k, u in units.items():
        assert u["reason"] == ("final_reserve" if u["source"] == "bench_kcl" else "eval_source"), (
            k,
            u["reason"],
        )
    assert reg["counts"] == {"eval_source": 3, "final_reserve": 2}, reg["counts"]


def test_pb33_final_source_missing_from_qa_inputs_is_refused(two):
    rc, st, txt = two.ids(("bench_kbl",), final_heldout_sources=["bench_kcl"])
    print("입력에 없는 최종 후보 →", rc, err_names(st))
    assert rc != 0 and err_names(st) & {"input_missing", "input_invalid"}, txt[-600:]


# ═══════════════════ PB-34 — 제외 기록도 단위 ═══════════════════
def test_pb34_excluded_records_are_units_too(world):
    rows = [
        lrow("정상 문항?", ("가", "나")),
        lrow("정답 없음 문항?", ("가", "나"), label="정답없음"),
    ]
    world.ingest("bench_kbl", {"a.json": ("json", rows)})
    assert world.ids(("bench_kbl",))[0] == 0
    _d, reg, units = world.registry()
    assert set(units) == {"record:qa:bench_kbl:a.json:1", "record:qa:bench_kbl:a.json:2"}
    assert world.measures()["pbench.qa_units"]["by_source"] == {
        "bench_kbl": {"records": 2, "excluded": 1}
    }


# ═══════════════════ 표본·재현성·하류 ═══════════════════
def test_ids_is_deterministic_and_sample_input_is_refused_downstream(tmp_path):
    a, b = World(tmp_path), World(tmp_path)
    for w in (a, b):
        w.ingest("bench_kbl", {"a.json": ("json", KBL_ROWS)})
        w.ingest("bench_kcl", {"m.json": ("json", KCL_ROWS)})
        assert w.ids(("bench_kbl", "bench_kcl"))[0] == 0
    assert a.registry()[2] == b.registry()[2], "같은 입력의 두 번 실행이 다른 단위를 냄"
    s = World(tmp_path)
    s.ingest(
        "bench_kbl", {"a.json": ("json", KBL_ROWS * 3)}, sample={"files": 1, "rows_per_file": 2}
    )
    s.ingest("bench_kcl", {"m.json": ("json", KCL_ROWS)})
    rc, st, txt = s.ids(("bench_kbl", "bench_kcl"))
    print("표본 입력 →", rc, err_names(st))
    assert rc != 0 and "input_is_sample" in err_names(st), txt[-500:]


def test_ids_limit_takes_hash_ordered_records_per_input(world):
    rows = [lrow(f"고유 문항 {i}?", (f"보기{i}a", f"보기{i}b")) for i in range(8)]
    world.ingest("bench_kbl", {"a.json": ("json", rows)})
    world.ingest(
        "bench_kcl",
        {
            "m.json": (
                "json",
                [lrow(f"고유 문항 {i}?", (f"다른{i}a", f"다른{i}b")) for i in range(6)],
            )
        },
    )
    rc, st, txt = world.ids(("bench_kbl", "bench_kcl"), limit=3)
    assert rc == 0, txt[-600:]
    _d, _r, units = world.registry()
    have = {u["doc_id"] for u in units.values()}
    for src, n in (("bench_kbl", 8), ("bench_kcl", 6)):
        mine = [f"qa:{src}:{'a' if src == 'bench_kbl' else 'm'}.json:{i}" for i in range(1, n + 1)]
        want = set(
            sorted(mine, key=lambda i: hashlib.sha256(("sample:" + i).encode()).hexdigest())[:3]
        )
        assert want <= have, f"{src}: 해시 순 앞 3 이 단위에 없음 {sorted(want - have)}"
    assert len(have) <= 14 and len(have) >= 6


# ═══════════════════ PB-35 — 사본 넷·경계 검사 확장 ═══════════════════
PKGS = {
    "pbench": "pmodel_pbench",
    "derive": "pmodel_derive",
    "prep": "pmodel_prep",
    "mix": "pmodel_mix",
}


@pytest.mark.parametrize("tool", list(PKGS))
def test_pb35_unit_kind_and_reason_copies_match_types_toml(tool):
    doc = tomllib.loads(TYPES.read_text(encoding="utf-8"))["types"]["id_registry"]["enums"]
    mod = importlib.import_module(f"{PKGS[tool]}.typechecks")
    assert tuple(mod.UNIT_KINDS) == tuple(doc["kind"]), (tool, mod.UNIT_KINDS, doc["kind"])
    assert tuple(mod.UNIT_REASONS) == tuple(doc["reason"]), (tool, mod.UNIT_REASONS, doc["reason"])
    assert "record" in doc["kind"] and {"eval_source", "final_reserve"} <= set(doc["reason"])


@pytest.mark.parametrize("name", ["typechecks.py", "_frame.py", "articles.py"])
def test_pb35_pbench_and_derive_shared_modules_are_byte_identical(name):
    a = (REPO / "tools/pbench/src/pmodel_pbench" / name).read_bytes()
    b = (REPO / "tools/derive/src/pmodel_derive" / name).read_bytes()
    assert a == b, f"{name} 의 pbench·derive 사본이 다름(공유 경계 검사)"


def test_pb35_prep_and_mix_check_qa_free_copies_carry_the_same_unit_enums():
    for tool in ("prep", "mix"):
        mod = importlib.import_module(f"{PKGS[tool]}.typechecks")
        pb = importlib.import_module("pmodel_pbench.typechecks")
        assert tuple(mod.UNIT_KINDS) == tuple(pb.UNIT_KINDS) and tuple(mod.UNIT_REASONS) == tuple(
            pb.UNIT_REASONS
        )


def test_pb35_boundary_recheck_resolves_context_documents_from_the_qa_parents_text(world):
    """판 13 기록의 지문 문서(doc_ref)는 qa 산출물의 manifest parents 중 role text 산출물에 있다 — pbench 는 text 를 consumes 로 안 받아도 경계 재검사가 그 문서로 풂."""
    rows = [
        lrow("지문 문항 하나?", ("가", "나"), query="지문 글 하나"),
        lrow("지문 문항 둘?", ("가", "나"), cause="원인", effect="결과"),
    ]
    world.ingest("bench_kbl", {"a.json": ("json", rows)})
    rc, st, txt = world.ids(("bench_kbl",))
    assert rc == 0, f"지문 있는 평가 기록이 경계 재검사에서 거부됨: {txt[-900:]}"
    assert set(world.registry()[2]) == {
        "record:qa:bench_kbl:a.json:1",
        "record:qa:bench_kbl:a.json:2",
    }
    # 산출(registry)에 문항·지문 글이 없다
    d = world.registry()[0]
    blob = "".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in d.rglob("*")
        if p.is_file() and p.suffix in (".json", ".yaml")
    )
    assert "지문 글 하나" not in blob and "지문 문항 하나" not in blob


def test_pb35_boundary_recheck_uses_qa_id_fields_per_subset(world):
    """KoSimpleQA 꼴: 하위 하나에만 ID 열(upd)이 있는 원천 — subset = all 만 보던 검사는 이를 거부했다."""
    orig = [{"category": "문화", "content": "단답 하나?", "answer": "답"}]
    upd = [
        {
            "id": 3,
            "category": "문화",
            "content": "단답 둘?",
            "answer": "답 둘",
            "answer_type": "이름",
        }
    ]
    qif = [{"subset": "upd", "field": "id", "nullable": False}]
    world.ingest(
        "bench_kosimpleqa",
        {"orig.json": ("json", orig), "upd.json": ("json", upd)},
        over={"qa_id_fields": qif},
    )
    rc, st, txt = world.ids(("bench_kosimpleqa",))
    assert rc == 0, f"하위별 ID 원천이 경계 재검사에서 거부됨: {txt[-900:]}"
    assert set(world.registry()[2]) == {
        "record:qa:bench_kosimpleqa:orig.json:1",
        "record:qa:bench_kosimpleqa:upd.json:3",
    }


def _payload(d: Path) -> dict[str, str]:
    """산출물의 내용 파일(registry.json·units 샤드)만의 {상대경로: sha256} — manifest·resolved_config·logs(입력 참조 글자·시간이 드는 곳)는 뺀다."""
    keep = [d / "registry.json", *sorted((d / "units").glob("*"))]
    return {
        str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in keep
        if p.is_file()
    }


def test_ev1_input_reference_text_changes_the_params_hash_but_not_the_payload(two):
    """EV1(spine.md §5.21 #8): 같은 입력 산출물을 가리키되 참조 글자만 `@v1` 대 `@approved`(별칭)로 달리 준 두 실행 — params 해시(산출물 정체의 입력)는 다르고 내용(registry.json·units)은 바이트가 같다.
    content_id 가 같게 수렴하는지는 고정하지 않는다(참조 글자가 정체에 들어가므로 수렴하지 않는 것이 확인됨 — 여기서는 페이로드 같음까지만)."""
    qa = two.qa("bench_kbl", "bench_kcl")
    base = {"regroup_keys": ALL_KEYS, "final_heldout_sources": ["bench_kcl"]}
    dirs = []
    for label, refs in (
        ("v", qa),
        ("approved", [{**q, "ref": q["ref"].rsplit("@", 1)[0] + "@approved"} for q in qa]),
    ):
        rc, _st, txt = P.run(
            "pbench",
            "ids",
            {**base, "qa": refs},
            two.out,
            two.root / f"ev1_{label}",
            outputs={"id_registry": "id-registry-eval-v0"},
        )
        assert rc == 0, txt[-1200:]
        dirs.append(two.registry()[0])
    a, b = dirs
    ma, mb = (json.loads((x / "manifest.json").read_text(encoding="utf-8")) for x in (a, b))
    assert ma["params_hash"] != mb["params_hash"], (
        "참조 글자만 달랐는데 params 해시가 같음 — 시험이 참조 글자를 못 바꿨거나 해시에 안 듦"
    )
    assert _payload(a) == _payload(b), "참조 글자만 다른데 내용 바이트가 다름"
