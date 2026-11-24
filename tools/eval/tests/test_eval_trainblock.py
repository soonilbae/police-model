# SPDX-License-Identifier: Apache-2.0
"""외부 벤치 차단 목록 명령 trainblock(eval.md §21.2.3 · §34 · 규칙 tb-1) — 구현자 최소 자기 시험(계약·골든·음성 대조의 정식 시험 EV-30~35 는 test-engineer 몫)
+ 감시 묶음 명령 watchsuite 의 호환 골든(§34.5 — 이 회차가 [compat] commands 에 더한 근거).

합성 재료만(tb_support — 지어낸 글, 실제 벤치·기출 글 없음), CPU 만.
음성 대조: 학습 원천 반입 · 질문 두 칸이 빈 비제외 기록 · 보존 목록이 갈린 묶음 · 파생 층 한 줄을 지운 사본 · 차단 목록 없이 돌린 혼합.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tb_support as T  # noqa: E402
from pmodel_eval import blocknorm, checks, tbflow  # noqa: E402
from pmodel_eval import forms as F  # noqa: E402, N812
from pmodel_eval import trainblock as TB  # noqa: E402, N812

REPO = HERE.parents[2]
FX = T.FX

#: 감시 묶음 셋의 (content_id, 내용 지문) — trainblock 을 더하기 **전** 코드(bc61187)에서 tb_support.watch_chain 으로 잼.
#: 깨지면 tool.toml 호환 선언 commands 에서 watchsuite 를 빼고 감시 묶음 단계가 낡는 것을 조율자에게 보고한다.
GOLD_WATCH = {
    "redux": (
        "merkle:sha256:9f86adb755ab55374a40430854509ca2ad9d1e8e725f25670c3beb01e6f8f283",
        "e03b4a26b3c6e4ea2a42bfff5ddcb1025416ec4320862f8003fe2976c774a712",
    ),
    "pro": (
        "merkle:sha256:1373f94fa491b4333d0688adc6d38c88731424c8053e6e3ae359afcc407fe036",
        "95504e38d886dd52d374ec8a3fe6f1753a2dcdefb0e0615926a58a83eaba8be5",
    ),
    "mmlu": (
        "merkle:sha256:939576453072e45f72a1d889c90935eba4fb35756a1447666d0c0f6d3da2fc44",
        "5b1ae2147206d415e3394e987b96c639e12b8da03e6c80b6f14ced6ebd0bbab0",
    ),
}


#: 차단 목록(trainblock)의 (content_id, 내용 지문 + measure eval.trainblock) — 배치 불변 정책 회차(eval.md §39) **전** 코드(f6f3e93)에서
#: tb_support.tb_chain 으로 잼(같은 tb_support 를 기준 트리에 복사). 깨지면 tool.toml 호환 선언 commands 에서 trainblock 을 빼고 eval_trainblock 이 낡는 것을 조율자에게 보고한다.
GOLD_TB = (
    "merkle:sha256:426b6f3b0f7e34f1394f7bb8210c8e40cee0beb60ad00eb525abc3d998c7b082",
    "1f144c63019dd42cf45821c042cd9b976e7cbe1e92ac61f1100ce142b859f1ba",
)


def _module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _mix_src_first() -> None:
    """mix 모듈은 이 워크트리 사본으로(설치본이 다른 트리를 가리킬 수 있음)."""
    src = str(REPO / "tools" / "mix" / "src")
    if sys.path[0] != src:
        sys.path.insert(0, src)
    for k in [k for k in sys.modules if k == "pmodel_mix" or k.startswith("pmodel_mix.")]:
        del sys.modules[k]


def run_tb(tmp: Path, out: Path, p: dict, tag: str, **kw):
    return T.run_tool(tmp, out, "trainblock", "blocklist", p, tag, **kw)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tb")
    out = tmp / "out"
    benches, suites = T.inputs(out)
    r, art, st = run_tb(tmp, out, T.tb_params(out, benches, suites), "main")
    assert r.returncode == 0, r.stderr + r.stdout
    return tmp, out, benches, suites, art


# ─────────────── 정규화 사본 ───────────────

EDGE = [
    "가나다",
    "  가 나\t다 \n",
    "ＡＢＣ 전각",
    "abc",
    "é",
    "é",
    "가.나,다!「인용」『겹』",
    "1,000 원?",
    "全角　空白",
    "ß Straße",
    "",
]


def test_norm_copy_identical_to_pbench_and_mix():
    """blocknorm = pbench norm.py 바이트 사본, 열쇠는 mix norm.keys 와 같음(EV-33 의 eval 몫)."""
    assert (HERE.parent / "src/pmodel_eval/blocknorm.py").read_bytes() == (
        REPO / "tools/pbench/src/pmodel_pbench/norm.py"
    ).read_bytes()
    mixnorm = _module(REPO / "tools/mix/src/pmodel_mix/norm.py", "_mix_norm_copy")
    assert mixnorm.NORM_VERSION == blocknorm.NORM_VERSION
    for q in EDGE:
        for a in EDGE:
            k = mixnorm.keys(q, a)
            assert k["question"] == blocknorm.key_question(q)
            assert k["question_answer"] == blocknorm.key_question_answer(q, a)


# ─────────────── 끝까지 ───────────────


def test_keys_by_hand(built):
    _tmp, out, _b, _s, art = built
    rows = F.read_sharded(art, "derived")[0]
    head = json.loads((art / "blocklist.json").read_text(encoding="utf-8"))
    assert head["norm_version"] == "norm-1" and head["layers"] == {"ids": 0, "derived": len(rows)}
    assert not (art / "ids").exists()
    m = json.loads((art / "measures.json").read_text(encoding="utf-8"))["eval.trainblock"]
    # 손 셈: fxa 질문 1(a3=a4 — a1·a2 는 흔한 줄기) · 질문+정답 3 / fxb 질문 2(b1=b3) / fxc 1·1 / 묶음 1·1 → 10
    assert len(rows) == m["derived_total"] == 10
    a, b, c = (m["by_source"][s] for s in ("bench_fxa", "bench_fxb", "bench_fxc"))
    assert a["keys"] == {"question": 1, "question_answer": 3} and a["generic_question_keys"] == 1
    assert b["keys"] == {"question": 2, "question_answer": 0} and b["no_answer"] == 3
    assert b["question_from"] == {"question": 0, "instruction": 3, "dialogue": 0}
    assert b["no_question"] == 0 and b["no_question_excluded"] == 1 and b["records"] == 4
    assert c["keys"] == {"question": 1, "question_answer": 1}
    assert m["by_suite"]["fx_task"]["items"] == 1 and m["by_suite"]["fx_task"]["keys"] == {
        "question": 1,
        "question_answer": 1,
    }
    assert m["key_collisions"] == 3 and m["registry"] is None
    # 흔한 줄기의 질문 열쇠는 없고, a4(공백·물음표만 다름)는 a3 과 같은 열쇠 — item_id 는 작은 쪽
    stem = "가상 줄기: 다음 중 옳은 것은?"
    keys = {r["key"]: r for r in rows}
    assert blocknorm.key_question(stem) not in keys
    k3 = blocknorm.key_question("가상 질문 셋은 무엇인가?")
    assert keys[k3]["item_id"] == "qa:bench_fxa:a3"
    assert (
        keys[blocknorm.key_question_answer(stem, "가상 보기 하나")]["item_id"] == "qa:bench_fxa:a1"
    )
    man = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    assert man["type"] == "blocklist" and man["rights"]["train"] == "allow"
    assert {p["role"] for p in man["parents"]} == {"bench_qa", "suites"}
    assert checks.postcheck(art) == []


def test_mix_reads_it(built):
    """받는 쪽 mix 의 차단 목록 경계 검사(blocklist_problems — 파생 층만·norm 판)가 이 산출을 그대로 받음."""
    _mix_src_first()
    from pmodel_mix import norm as MN  # noqa: PLC0415
    from pmodel_mix import typechecks as MT  # noqa: PLC0415

    assert str(REPO) in MT.__file__
    _tmp, _out, _b, _s, art = built
    probs, head, rows = MT.blocklist_problems(art, MN.KNOWN_NORMS)
    assert probs == [] and head["layers"]["ids"] == 0 and len(rows) == 10


def test_deterministic_two_roots(tmp_path):
    ids = []
    for tag in ("a", "b"):
        out = tmp_path / tag / "out"
        benches, suites = T.inputs(out)
        r, art, _st = run_tb(tmp_path / tag, out, T.tb_params(out, benches, suites), "x")
        assert r.returncode == 0, r.stderr
        ids.append(json.loads((art / "manifest.json").read_text())["content_id"])
    assert ids[0] == ids[1]


def test_rerun_after_crash_leftover(tmp_path):
    """중간 상태 없음(한 번에 원자적 commit — 실데이터 11종 약 40초): 죽은 실행이 남긴 임시 폴더가 있어도 다시 돌리면 같은 content_id."""
    from pmodel_eval._vendor import manifest as M  # noqa: PLC0415

    ids = []
    for tag, crash in (("clean", False), ("crash", True)):
        out = tmp_path / tag / "out"
        benches, suites = T.inputs(out)
        if crash:  # 죽은 실행의 흔적 — 쓰다 만 임시 산출 폴더
            junk = out / f"{M.TMP_DIR_PREFIX}dead"
            (junk / "derived").mkdir(parents=True)
            (junk / "blocklist.json").write_text("{")
        r, art, _st = run_tb(tmp_path / tag, out, T.tb_params(out, benches, suites), "x")
        assert r.returncode == 0, r.stderr
        ids.append(json.loads((art / "manifest.json").read_text())["content_id"])
    assert ids[0] == ids[1]


def test_sample_limit(built):
    tmp, out, benches, suites, _art = built
    r, art, st = run_tb(tmp, out, T.tb_params(out, benches, suites, limit=1), "lim")
    assert r.returncode == 0, r.stderr
    m = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    assert m["eval.sample"] == {"limit": 1, "units_in": 10, "units_taken": 4}
    assert {k: v["records"] for k, v in m["eval.trainblock"]["by_source"].items()} == {
        "bench_fxa": 1,
        "bench_fxb": 1,
        "bench_fxc": 1,
    }


# ─────────────── 음성 대조 ───────────────


def test_rejects_train_source(tmp_path):
    out = tmp_path / "out"
    benches, _s = T.inputs(out, rights_a={**T.EVAL_ONLY, "train": "allow"})
    r, art, st = run_tb(tmp_path, out, T.tb_params(out, benches), "bad")
    assert r.returncode == 2 and art is None
    items = [f["item"] for f in st["failures"]]
    assert "inputs.bench_eval_only" in items and st["error_type"] == "input_invalid"
    assert not (out / "eval" / "blocklist-x").exists() and not list(
        (out / "eval").glob("blocklist*")
    )


def test_rejects_source_with_empty_question(tmp_path):
    out = tmp_path / "out"
    recs = T.bench_b() + [T.prompt_only("bench_fxb", "b5", None)]  # 제외 표시 없이 두 칸이 빔
    b = T.QS.qa(out, "bench-fxb-qa", recs, rights=T.EVAL_ONLY)
    c = T.QS.qa(out, "bench-fxc-qa", T.bench_c(), rights=T.EVAL_ONLY)
    r, art, st = run_tb(tmp_path, out, T.tb_params(out, [b, c]), "empty")
    assert r.returncode == 2 and art is None
    assert st["error_type"] == "trainblock_source_empty"
    assert "bench_fxb" in st["failures"][0]["message"]


def test_rejects_split_registry_and_same_source_twice(tmp_path):
    out = tmp_path / "out"
    benches, _s = T.inputs(out)
    s1 = T.held(out, "fx_one", T.suite_lines(), registry="merkle:sha256:" + "1" * 64)
    s2 = T.held(out, "fx_two", T.suite_lines(), registry="merkle:sha256:" + "2" * 64)
    r, _art, st = run_tb(tmp_path, out, T.tb_params(out, benches, [s1, s2]), "reg")
    assert r.returncode == 2 and "inputs.suites_one_registry" in [f["item"] for f in st["failures"]]
    dup = T.QS.qa(out, "bench-fxa-qa-copy", T.bench_a()[:2], rights=T.EVAL_ONLY)
    r2, _a2, st2 = run_tb(tmp_path, out, T.tb_params(out, [*benches, dup]), "dup")
    assert r2.returncode == 2 and "inputs.one_source_each" in [f["item"] for f in st2["failures"]]
    r3, _a3, st3 = run_tb(tmp_path, out, {"bench_qa": []}, "none")
    assert r3.returncode == 2 and st3["failures"][0]["item"] == "trainblock.params_consistent"


def test_registry_recorded(tmp_path):
    out = tmp_path / "out"
    benches, _s = T.inputs(out)
    reg = "merkle:sha256:" + "3" * 64
    s1 = T.held(out, "fx_one", T.suite_lines(), registry=reg)
    s2 = T.held(
        out, "fx_two", T.suite_lines(), registry=None
    )  # 보존 목록을 받지 않은 묶음(기한 계산 꼴)
    r, art, _st = run_tb(tmp_path, out, T.tb_params(out, benches, [s1, s2]), "reg1")
    assert r.returncode == 0, r.stderr
    assert json.loads((art / "measures.json").read_text())["eval.trainblock"]["registry"] == reg


def test_postcheck_negative_controls(built, tmp_path):
    _tmp, out, _b, _s, art = built
    cp = tmp_path / "copy"
    shutil.copytree(art, cp)
    (cp / "manifest.json").unlink()
    rows = F.read_sharded(cp, "derived")[0]
    shutil.rmtree(cp / "derived")
    F.write_sharded(cp / "derived", rows[1:], tbflow.ROWS_PER_SHARD)
    head = json.loads((cp / "blocklist.json").read_text())
    head["layers"]["derived"] = len(rows) - 1
    (cp / "blocklist.json").write_text(json.dumps(head))
    from pmodel_eval._vendor import manifest as M  # noqa: PLC0415

    params = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    probs = tbflow.postcheck(cp, params, out)
    assert any(p.startswith("eval.trainblock_covers:") for p in probs), probs
    # 문항 글을 산출에 심은 사본 → eval.no_eval_text
    cp2 = tmp_path / "copy2"
    shutil.copytree(art, cp2)
    (cp2 / "manifest.json").unlink()
    meas = json.loads((cp2 / "measures.json").read_text())
    meas["eval.trainblock"]["leak"] = "가상 질문 셋은 무엇인가?"
    (cp2 / "measures.json").write_text(json.dumps(meas, ensure_ascii=False))
    probs2 = tbflow.postcheck(cp2, params, out)
    assert any(p.startswith("eval.no_eval_text:") for p in probs2), probs2


def test_pure_rules_unit():
    """흔한 질문 규칙·정답 없는 꼴·대화 꼴 첫 사용자 발화·빈 정규화 글."""
    recs = [
        {
            "id": "x1",
            "kind": "choice",
            "prompt": {"question": "Q?", "options": [{"text": "A"}]},
            "answer": {"text": "A", "choice_index": 0},
        },
        {
            "id": "x2",
            "kind": "choice",
            "prompt": {"question": "Q!", "options": [{"text": "B"}]},
            "answer": {"text": "B", "choice_index": 0},
        },
        {
            "id": "x3",
            "kind": "prompt_only",
            "prompt": {"question": None, "instruction": "지시"},
            "answer": {"text": None},
        },
        {
            "id": "x4",
            "kind": "prompt_only",
            "prompt": {"question": None, "instruction": "지시"},
            "answer": {"text": None},
        },
        {
            "id": "x5",
            "kind": "dialogue",
            "prompt": {"question": None, "instruction": None},
            "answer": {"text": None},
            "dialogue": {
                "messages": [
                    {"role": "system", "text": "s"},
                    {"role": "user", "text": "첫 발화"},
                    {"role": "user", "text": "둘째"},
                ]
            },
        },
        {
            "id": "x6",
            "kind": "free",
            "prompt": {"question": " ?! ", "instruction": None},
            "answer": {"text": "z"},
        },
    ]
    rows, st = TB.source_rows(recs)
    kinds = sorted((k, i) for _key, k, i in rows)
    assert ("question", "x1") not in kinds and ("question_answer", "x1") in kinds
    assert ("question", "x3") in kinds and ("question", "x4") in kinds
    assert ("question", "x5") in kinds and st.question_from["dialogue"] == 1
    assert st.no_question == 1 and st.generic_question_keys == 1
    want = TB.recount([("s", recs)], [])
    got, _c = TB.merge([rows])
    assert {r["key"]: (r["kind"], r["item_id"]) for r in got} == want
    assert TB.quartiles([]) is None and TB.quartiles([5, 1, 3, 2]) == [1, 2, 3, 5]


def test_suites_key_outside_evaluate_identity(tmp_path):
    """새 칸 suites 는 trainblock 전용 — evaluate 정체성에 들지 않고(바이트 불변), evaluate 시작 전 검사는 거부."""
    ref = {
        "ref": "art://x/y@v1",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/x/y/0",
    }
    p = checks.EvalParams.model_validate({"suites": [ref], "bench_qa": ref})
    assert "suites" not in checks.params_for_identity(
        p
    ) and "bench_qa" not in checks.params_for_identity(p)
    assert (
        p.bench_qa is not None and len(p.bench_qa) == 1
    )  # 참조 하나 → 한 원소 목록(qcsheet 옛 꼴)
    plan = checks.precheck(
        {"suite": ref, "position": "balanced_cyclic", "bootstrap_n": 1000, "suites": [ref]},
        tmp_path,
    )
    assert any("suites" in f.message for f in plan.failures)


# ─────────────── 받는 쪽 혼합이 실제로 막는가(수용) ───────────────


def test_mix_sft_blocks_bench_question(tmp_path):
    """벤치 문항 하나를 학습 기록(사용자 발화)에 넣은 합성 혼합 — 이 산출을 blocklist_add 로 주면 그 기록이 「add」로 빠지고, 빼면 남는다."""
    pytest.importorskip("tokenizers")
    _mix_src_first()
    mt = REPO / "tools" / "mix" / "tests"
    for p in (str(mt), str(REPO / "tools" / "prep" / "tests")):
        if p not in sys.path:
            sys.path.insert(1, p)
    import sft_fixture as SF  # noqa: PLC0415

    q, a = (
        "가상 질문 셋은 무엇인가?",
        "가상 답",
    )  # bench_fxa a3 와 같은 글(질문 열쇠·질문+정답 열쇠 모두 걸림)
    w = SF.World(tmp_path / "w", human_extra=[SF.sft_record("law", 91, q=q, a=a)])
    benches, _s = T.inputs(w.out)
    r, art, _st = run_tb(tmp_path, w.out, T.tb_params(w.out, benches), "mixacc")
    assert r.returncode == 0, r.stderr
    # mix 시험 재료의 설정 보기는 경찰 출제 법령 가상 몫(판 9) 키 셋을 아직 모름 — 받은 값(빈 값)에 맞춘 보기로(이 시험의 관심은 차단만)
    views = SF.config_views(
        {
            "sft.mix.police_share_extra_targets": [],
            "sft.mix.police_statute_ids_path": None,
            "sft.mix.police_statute_ids_sha256": None,
        }
    )
    rc, st, err = SF.run_sft(
        w,
        tmp_path / "with",
        w.params(views, blocklist_add=[w.ref(w.blocklist_add), w.ref(art)]),
        name="sft-with",
    )
    assert rc == 0, (st, err[-2000:])
    m_with = json.loads((w.out / st["mixed"] / "measures.json").read_text())
    rc2, st2, err2 = SF.run_sft(w, tmp_path / "without", w.params(views), name="sft-without")
    assert rc2 == 0, (st2, err2[-2000:])
    m_without = json.loads((w.out / st2["mixed"] / "measures.json").read_text())
    assert (
        m_with["mix.blocklist_dropped_by_source"]["add"]
        == m_without["mix.blocklist_dropped_by_source"]["add"] + 1
    )
    ids_with = {x["id"] for x in F.read_sharded(w.out / st["mixed"], "records")[0]}
    assert "sft:law:0091" not in ids_with


# ─────────────── 감시 묶음 호환 골든 ───────────────


def test_watchsuite_bytes_unchanged_since_before_trainblock(tmp_path):
    got = T.watch_chain(tmp_path)
    assert got == GOLD_WATCH, json.dumps(got, ensure_ascii=False, indent=1)


def test_trainblock_bytes_unchanged_since_before_batch_invariant(tmp_path):
    assert T.tb_chain(tmp_path) == GOLD_TB
