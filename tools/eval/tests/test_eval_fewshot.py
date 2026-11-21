# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""eval few-shot 시험(docs/tools/eval.md §16, D2-0432 ⑤ · D2-0433 ②) — 구현자의 최소 시험(계약·골든·음성 대조 전수는 test-engineer 몫).

- 규칙 fs-1: 같은 입력 → 같은 프롬프트, 시드가 갈리면 예시·순서·정답 글자 열이 갈림, 정답 글자 열 균형, 묶음 대표 하나,
  질문 일치 후보 제외(+센 수), 모자라면 거부, 풀에 문항을 더해도 이미 뽑힌 묶음의 상대 순위 안 바뀜, 블록 꼴 = render 함수 그대로, BOS 는 맨 앞 한 번.
- precheck 4(params_consistent·pool_tier·pool_disjoint·pool_covers_tasks)와 오류 셋, 전수 조사(한 번에 모두 보고).
- 전 경로(가짜 엔진): 산출 꼴·재현·표본 실행·postcheck `eval.fewshot_recompute` 음성 대조(복사본을 일부러 망가뜨려 잡히는지).
- **닫힌 책 바이트 불변**: 아래 상수는 이 판 전 코드(HEAD 51740c1)로 같은 입력을 돌려 잰 것(㉠ 2026-11-11) — 닫힌 책의 results·bundle(derivation_key 만 뺌)·params_hash 가 같음.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

import fewshot_support as FSUP
import pytest
from pmodel_eval import checks, toolspec
from pmodel_eval import fewshot as FS
from pmodel_eval import scoring as SCO
from pmodel_eval._vendor import manifest as M  # noqa: N812
from pmodel_eval.params import EvalParams

FX = FSUP.FX
KF = FSUP.KF
TASKS = ["subj_a", "subj_b"]

# ── 재료 ─────────────────────────────────────────────────────────────────────


def mk(
    prefix: str,
    i: int,
    task: str,
    *,
    q: str | None = None,
    k: int = 4,
    c: int | None = None,
    group: str | None = None,
    id_: str | None = None,
) -> dict:
    opts = [f"{prefix}{i}-보기{j}" for j in range(k)]
    c = i % k if c is None else c
    return {
        "id": id_ or f"{task}:{prefix}{i:03d}:u1",
        "task": task,
        "item_origin": "human",
        "record_source": "human",
        "reviewed_by": None,
        "source": "fx",
        "source_doc_id": f"{prefix}{i}",
        "unit_key": "u1",
        "group_id": group or f"{prefix}g{task}{i}",
        "prompt": {
            "question": q or f"{task} {prefix}{i} 번 가상 질문은 무엇을 정하는가?",
            "options": [{"text": o, "key": str(j)} for j, o in enumerate(opts)],
        },
        "answer": {"choice_index": c, "text": opts[c]},
        "scoring": "choice",
        "exposure": {"question": "unknown", "source_text": "external"},
    }


SUITE = [mk("s", i, t) for t in TASKS for i in range(6)]
POOL = [mk("p", i, t) for t in TASKS for i in range(8)]


def sel(seed=0, k=5, pool=None, suite=None, tier="main", tasks=None):
    return FS.select(
        POOL if pool is None else pool,
        SUITE if suite is None else suite,
        TASKS if tasks is None else tasks,
        k=k,
        seed=seed,
        tier=tier,
        shots_content_id="merkle:sha256:" + "0" * 64,
    )


def enc(text: str) -> list[int]:
    return list(text.encode("utf-8"))


class Rec:
    def __init__(self):
        self.reqs = []

    def logprobs(self, reqs):
        self.reqs += [(list(p), list(c)) for p, c in reqs]
        return [(-1.0, len(c), False) for _p, c in reqs]


def ids(s: FS.Selection, task: str) -> list[str]:
    return [e["item_id"] for e in s.examples[task]]


# ── 규칙 fs-1 ────────────────────────────────────────────────────────────────


def test_same_input_same_prompt_and_seed_changes_everything():
    a, b = sel(0), sel(0)
    assert a.prefixes == b.prefixes and a.examples == b.examples
    others = [sel(s) for s in (1, 2, 3)]
    # 시드가 다르면 예시 집합·순서·글자 열이 갈림(세 시드 모두 같은 prefix 일 수 없음)
    assert all(o.prefixes != a.prefixes for o in others)
    sets = {tuple(sorted(ids(s, "subj_a"))) for s in (a, *others)}
    orders = {tuple(ids(s, "subj_a")) for s in (a, *others)}
    assert len(sets) >= 2 and len(orders) >= 3
    # 과제마다 prefix 하나 — 두 과제의 예시는 서로 자기 과제 것만
    assert all(i.startswith("subj_a:") for i in ids(a, "subj_a"))
    assert all(i.startswith("subj_b:") for i in ids(a, "subj_b"))


def test_answer_letter_column_is_balanced_and_rotation_preserves_key():
    for seed in range(4):
        s = sel(seed)
        for t in TASKS:
            letters = re.findall(r"\n답: ([A-D])\n\n", s.prefixes[t])
            assert letters == [
                SCO.LETTERS[(j + seed) % 4] for j in range(5)
            ]  # K = 4, k = 5: A·B·C·D·A(시드 0)
            # 보기 순환은 순서만 돌림 — 인쇄된 정답 글자의 보기 줄이 그 문항의 정답 문장이어야 함
            by_id = {it["id"]: it for it in POOL}
            blocks = s.prefixes[t].split("\n\n")[:-1]
            for blk, e in zip(blocks, s.examples[t], strict=True):
                letter = blk.rsplit("답: ", 1)[1]
                line = next(x for x in blk.split("\n") if x.startswith(f"{letter}. "))
                assert line == f"{letter}. " + by_id[e["item_id"]]["answer"]["text"]


def test_blocks_are_render_functions_and_separator():
    s = sel(2)
    by_id = {it["id"]: it for it in POOL}
    for t in TASKS:
        want = ""
        for j, e in enumerate(s.examples[t]):
            it = by_id[e["item_id"]]
            opts = [o["text"] for o in it["prompt"]["options"]]
            r = e["rotation"]
            letter = SCO.LETTERS[(it["answer"]["choice_index"] + r) % len(opts)]
            want += (
                SCO.render(it["prompt"]["question"], SCO.rotate(opts, r)) + " " + letter + "\n\n"
            )
            assert SCO.LETTERS[(j + 2) % 4] == letter  # (j + seed) mod K
        assert s.prefixes[t] == want and s.prefixes[t].endswith("\n\n")
    e = sel(0, tier="easy")  # easy = render-2 + 정답 문장, 보기 줄 없음
    for t in TASKS:
        blocks = e.prefixes[t].split("\n\n")[:-1]
        assert len(blocks) == 5 and all(re.match(r"^질문: .*\n답: \S+$", b) for b in blocks)
        assert not re.search(r"\n[A-D]\. ", e.prefixes[t])
        assert all(x["rotation"] == 0 for x in e.examples[t])


def test_group_representative_is_smallest_id_and_one_per_group():
    extra = mk(
        "p", 3, "subj_a", group="pgsubj_a3", id_="subj_a:p003:a0"
    )  # p003 과 같은 묶음, id 가 더 작음
    pool = [*POOL, extra]
    s = sel(0, k=8, pool=pool)
    got = ids(s, "subj_a")
    assert "subj_a:p003:a0" in got and "subj_a:p003:u1" not in got
    assert (
        len({e["group_id"] for e in s.examples["subj_a"]}) == len(got) == 8
    )  # 묶음 하나에 예시 하나


def test_question_match_is_excluded_and_counted():
    tq = SUITE[0]["prompt"]["question"]
    sneaky = unicodedata.normalize("NFD", tq).replace(
        " ", "　  "
    )  # 다른 글자꼴·공백 — 정규화하면 같은 질문
    pool = [dict(it) for it in POOL]
    pool[0] = mk("p", 0, "subj_a", q=sneaky)
    pool[8] = mk("p", 0, "subj_b", q=tq)  # 다른 과제의 같은 질문은 후보에서 안 뺌
    s = sel(0, k=7, pool=pool)
    assert "subj_a:p000:u1" not in ids(s, "subj_a") and s.excluded == 1
    assert "subj_b:p000:u1" in ids(sel(0, k=8, pool=pool, tasks=["subj_b"]), "subj_b")
    with pytest.raises(FS.PoolTooSmall) as ei:  # 질문 일치를 빼고 나면 7 묶음 — k = 8 은 모자람
        sel(0, k=8, pool=pool)
    assert ei.value.short == {"subj_a": (7, 8)} and "subj_a" in str(ei.value)


def test_pool_too_small_is_refused_not_relaxed():
    pool = [
        it for it in POOL if not (it["task"] == "subj_b" and int(it["id"].split(":p")[1][:3]) >= 4)
    ]
    with pytest.raises(FS.PoolTooSmall) as ei:
        sel(0, k=5, pool=pool)
    assert list(ei.value.short) == ["subj_b"]  # 다른 과제에서 채우거나 줄이지 않음
    assert sel(0, k=4, pool=pool).examples["subj_b"]  # 딱 k 개면 통과
    with pytest.raises(FS.PoolTooSmall):  # 과제가 풀에 아예 없음
        sel(0, k=1, pool=[it for it in POOL if it["task"] == "subj_a"])


def test_rank_is_stable_when_pool_grows():
    more = POOL + [mk("q", i, t) for t in TASKS for i in range(8)]  # 새 묶음 16개
    for seed in (0, 1, 2):
        for t in TASKS:
            old_rank = sorted(
                {it["group_id"] for it in POOL if it["task"] == t},
                key=lambda g, t=t, seed=seed: FS.rank_hash(seed, t, g),
            )
            a = {e["group_id"] for e in sel(seed, k=3, pool=POOL).examples[t]}
            b = {e["group_id"] for e in sel(seed, k=3, pool=more).examples[t]}
            keep = [g for g in old_rank if g in b]
            assert a == set(old_rank[:3])
            assert set(keep) == set(
                old_rank[: len(keep)]
            )  # 새 풀에서 뽑힌 옛 묶음은 옛 순위의 앞쪽 그대로


def test_limit_does_not_change_exclusion_or_prefix_of_evaluated_task():
    full = sel(0)
    only_a = FS.select(POOL, SUITE, ["subj_a"], k=5, seed=0, tier="main")
    assert only_a.prefixes["subj_a"] == full.prefixes["subj_a"] and set(only_a.prefixes) == {
        "subj_a"
    }


# ── 채점·프롬프트 ────────────────────────────────────────────────────────────


def test_score_prompt_is_prefix_plus_render_and_closed_is_unchanged():
    s = sel(1)
    items = [*SUITE[:2], *SUITE[6:8]]
    closed = SCO.score(items, "main", Rec(), enc, ci_seed=0)
    assert closed == SCO.score(
        items, "main", Rec(), enc, ci_seed=0, fewshot_prefix=None, condition=None
    )
    rows = SCO.score(
        items,
        "main",
        Rec(),
        enc,
        ci_seed=0,
        fewshot_prefix=s.prefixes,
        condition=FS.row_condition(1, 1),
    )
    for r, c in zip(rows, closed, strict=True):
        assert r["prompt"] == s.prefixes[r["task"]] + c["prompt"]
        assert r["prompt_hash"] != c["prompt_hash"] and r["condition"] == {
            "mode": "fewshot",
            "k": 1,
            "seed": 1,
            "form": "fs-1",
        }
        assert c["condition"] == {"mode": "closed"}
    rows_easy = SCO.score(
        items, "easy", Rec(), enc, ci_seed=0, fewshot_prefix=sel(1, tier="easy").prefixes
    )
    assert rows_easy[0]["prompt"].endswith("\n\n질문: " + items[0]["prompt"]["question"] + "\n답:")


def test_bos_prefix_once_at_very_front():
    s = sel(0)
    rec = Rec()
    SCO.score(SUITE[:1], "main", rec, enc, ci_seed=0, prefix=[999], fewshot_prefix=s.prefixes)
    for p, _c in rec.reqs:
        assert p[0] == 999 and p.count(999) == 1  # 예시 사이마다 붙지 않음
    assert len(rec.reqs[0][0]) == 1 + len(
        enc(
            s.prefixes["subj_a"]
            + SCO.render(
                SUITE[0]["prompt"]["question"], [o["text"] for o in SUITE[0]["prompt"]["options"]]
            )
        )
    )


def test_too_long_counts_example_block():
    s = sel(0)
    cl = SCO.too_long_ids(SUITE, "main", enc, 400)
    fs = SCO.too_long_ids(SUITE, "main", enc, 400, fewshot_prefix=s.prefixes)
    assert cl == set() and fs == {
        it["id"] for it in SUITE
    }  # 닫힌 책은 들어가지만 예시 덩어리를 더하면 넘음


# ── 선언·바이트 불변 ─────────────────────────────────────────────────────────


def test_toolspec_matches_after_few_shot_declarations():
    assert toolspec.compare() == [] and toolspec.copies_diff() == []
    params = toolspec.parameters_table()
    assert params["fewshot_k"]["nullable"] and params["fewshot_k"]["minimum"] == 1
    assert params["fewshot_seed"]["default"] == 0 and params["shots"]["nullable"]
    assert params["condition"]["implemented"] == ["closed", "fewshot"]
    import tomllib

    t = tomllib.loads((Path(toolspec.TOOL_TOML)).read_text(encoding="utf-8"))
    assert t["tool"]["contract_version"] == 1  # 판은 올리지 않음(§16.6)
    assert {"fewshot_pool_sealed", "fewshot_overlap", "fewshot_pool_too_small"} <= set(t["errors"])
    assert "eval.fewshot" in t["measures"]["names"]
    assert "eval.fewshot_recompute" in t["produces"][0]["postcheck"]
    roles = [c["role"] for c in t["consumes"]]
    assert (
        "shots" in roles
        and next(c for c in t["consumes"] if c["role"] == "shots")["required"] is False
    )


def test_params_body_drops_three_fields_when_closed():
    ref = {"ref": "r", "content_id": "merkle:sha256:" + "1" * 64, "path": "<output>/a/b/c"}
    base = {"suite": ref, "position": "balanced_cyclic", "bootstrap_n": 200}
    p = EvalParams.model_validate({**base, "model": ref})
    d = checks.params_for_identity(p)
    assert not ({"shots", "fewshot_k", "fewshot_seed"} & set(d)) and d["condition"] == "closed"
    q = EvalParams.model_validate({**base, "model": ref, "shots": ref, "fewshot_k": 5})
    d2 = checks.params_for_identity(q)
    assert (
        d2["condition"] == "fewshot"
        and d2["fewshot_k"] == 5
        and d2["fewshot_seed"] == 0
        and d2["shots"]
    )
    with pytest.raises(ValueError):
        EvalParams.model_validate({**base, "fewshot_k": 0})  # k ≥ 1
    with pytest.raises(ValueError):
        EvalParams.model_validate({**base, "fewshot_seed": -1})
    with pytest.raises(ValueError):
        EvalParams.model_validate({**base, "extra_key": 1})  # extra = forbid


# 이 판 전 코드(HEAD 51740c1)로 같은 입력(FX.default_items(6) · 가짜 체크포인트 · 가짜 엔진)을 돌려 잰 닫힌 책 지문
GOLD_CLOSED = {
    "main": {
        "results_sha": "a15cf77690c9be6a2795e622da125fe1b98e5cdbdad2e11c0c7f3ecc12bcf210",
        "bundle_sha": "40fa44ef0beff5bc9699edff63926b260bd1e7a444a258a291b9623e0de48d13",
        "params_hash": "sha256:1cbbe609a260bf3a5a4924da7c34e5362d0ee5ad953d7bda1dc49c8c248302b6",
    },
    "easy": {
        "results_sha": "23ab5506e9b7c041ca0bad0799169c600c69bf21434f7a21456c0faaaa43adfd",
        "bundle_sha": "1748666c33f6881e60e2bc829d845a62f589a6ffe6037d890536e46419676dfb",
        "params_hash": "sha256:530dcd2007b56af20163599d25ebe98c13fbfc6c4d41f33e51a773dda0cb838e",
    },
}
GOLD_PARAM_KEYS = [
    "bootstrap_n",
    "ci_seed",
    "condition",
    "engine",
    "limit",
    "model",
    "model_native",
    "position",
    "scoring",
    "suite",
]


@pytest.mark.parametrize("tier", ["main", "easy"])
def test_closed_book_bytes_unchanged_vs_before_this_version(tmp_path, tier):
    d = FSUP.closed_digest(tmp_path, tier)
    g = GOLD_CLOSED[tier]
    assert d["results_sha"] == g["results_sha"], "닫힌 책 results.jsonl 바이트가 바뀜"
    assert d["bundle_sha"] == g["bundle_sha"], "닫힌 책 bundle.json 이 바뀜(새 칸이 새어 나옴?)"
    assert d["params_hash"] == g["params_hash"], (
        "닫힌 책 params_hash 가 바뀜(세 칸이 본문에 들어옴?)"
    )
    assert d["params_keys"] == GOLD_PARAM_KEYS and d["parents_roles"] == ["suite", "model"]


def test_closed_run_has_null_fewshot_measure_and_no_condition(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out)
    init = FSUP.make_ckpt(out)
    r, art = FSUP.run_eval(tmp_path, out, FSUP.eval_params(out, suite, init), "c")
    assert r.returncode == 0, r.stderr + r.stdout
    meas = json.loads((art / "measures.json").read_text())
    assert "eval.fewshot" in meas and meas["eval.fewshot"] is None  # 0 이 아니라 null
    assert "condition" not in json.loads((art / "bundle.json").read_text())
    assert checks.postcheck(art) == []


# ── precheck(시작 전 전수 조사) ──────────────────────────────────────────────


@pytest.fixture
def fake_engine(monkeypatch):
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")


def world(
    tmp_path,
    *,
    suite_items=None,
    pool_items=None,
    suite_tier="main",
    pool_tier="main",
    max_pos=4096,
    meta_extra=None,
    pool_rights=None,
):
    out = tmp_path / "o"
    suite = FX.make_suite(
        out, tier=suite_tier, items=SUITE if suite_items is None else suite_items, name="suite"
    )
    pool = FX.make_suite(
        out,
        tier=pool_tier,
        items=POOL if pool_items is None else pool_items,
        name="pool",
        rights=pool_rights,
    )
    init = FSUP.make_ckpt(out, max_pos=max_pos, meta_extra=meta_extra)
    return out, suite, pool, init


def fails(plan) -> dict[str, str]:
    return {f.item: f.error for f in plan.failures}


def test_precheck_passes_and_picks_examples(tmp_path, fake_engine):
    out, suite, pool, init = world(tmp_path)
    plan = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
    assert plan.failures == [] and plan.fewshot is not None and plan.fewshot_on
    assert set(plan.fewshot.prefixes) == set(TASKS) and plan.fewshot.excluded == 0
    assert plan.tier == "main" and plan.shots_tier == "main"
    # limit 이어도 질문 일치 제외·과제 몫은 시험 묶음 전체로 같은 prefix
    lim = checks.precheck(
        {**FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), "limit": 2}, out
    )
    assert lim.failures == [] and lim.fewshot.prefixes == {
        "subj_a": plan.fewshot.prefixes["subj_a"]
    }


def test_precheck_params_consistent(tmp_path, fake_engine):
    out, suite, pool, init = world(tmp_path)
    p = FSUP.eval_params(out, suite, init)
    k_only = checks.precheck({**p, "fewshot_k": 5}, out)
    shots_only = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool), out)
    seed_closed = checks.precheck({**p, "fewshot_seed": 3}, out)
    cond_closed = checks.precheck({**p, "condition": "fewshot"}, out)
    for plan in (k_only, shots_only, seed_closed, cond_closed):
        assert fails(plan) == {"fewshot.params_consistent": "param_invalid"}
    assert "shots" in k_only.failures[0].message and "fewshot_k" in shots_only.failures[0].message
    assert (
        checks.precheck({**p, "condition": "rag"}, out).failures[0].error
        == "param_value_not_implemented"
    )


def test_precheck_pool_tier_sealed_is_refused(tmp_path, fake_engine):
    for tier in ("final_aux", "final_heldout"):
        out, suite, pool, init = world(tmp_path / tier, pool_tier=tier)
        plan = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
        assert fails(plan).get("fewshot.pool_tier") == "fewshot_pool_sealed", tier
        assert tier in plan.failures[0].message and len(plan.failures) == 1
    out, suite, pool, init = world(tmp_path / "ok", pool_tier="easy")  # easy 예시는 받음
    assert (
        checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out).failures
        == []
    )


def test_precheck_pool_disjoint_counts_only(tmp_path, fake_engine):
    # 같은 산출물을 시험·예시에 줌
    out, suite, pool, init = world(tmp_path / "same")
    same = checks.precheck(FSUP.eval_params(out, suite, init, shots=suite, fewshot_k=5), out)
    assert fails(same).get("fewshot.pool_disjoint") == "fewshot_overlap"
    # 문항 id 겹침(예시 풀에 시험 문항 둘을 복사) — 수만 알리고 글은 싣지 않음
    leak = [*POOL, SUITE[0], SUITE[7]]
    out, suite, pool, init = world(tmp_path / "ids", pool_items=leak)
    plan = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
    assert fails(plan).get("fewshot.pool_disjoint") == "fewshot_overlap"
    msg = plan.failures[0].message
    assert (
        "문항 id 2개" in msg
        and SUITE[0]["prompt"]["question"] not in msg
        and SUITE[0]["id"] not in msg
    )
    # 묶음(group_id)만 겹침
    g = mk("p", 50, "subj_a", group=SUITE[1]["group_id"])
    out, suite, pool, init = world(tmp_path / "grp", pool_items=[*POOL, g])
    plan = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
    assert (
        fails(plan).get("fewshot.pool_disjoint") == "fewshot_overlap"
        and "묶음(group_id) 1개" in plan.failures[0].message
    )


def test_precheck_pool_covers_tasks(tmp_path, fake_engine):
    thin = [
        it for it in POOL if not (it["task"] == "subj_b" and int(it["id"].split(":p")[1][:3]) >= 3)
    ]
    out, suite, pool, init = world(tmp_path, pool_items=thin)
    plan = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
    assert fails(plan) == {"fewshot.pool_covers_tasks": "fewshot_pool_too_small"}
    assert "subj_b" in plan.failures[0].message and "subj_a" not in plan.failures[0].message
    ok = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=3), out)
    assert ok.failures == []
    # limit 은 앞쪽 과제(subj_a)만 채점해도 전체 과제를 확인 — 표본 시험이 본 실행을 미리 보여 줌
    lim = checks.precheck(
        {**FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), "limit": 2}, out
    )
    assert fails(lim) == {"fewshot.pool_covers_tasks": "fewshot_pool_too_small"}


def test_precheck_reports_everything_at_once(tmp_path, fake_engine):
    """봉인 tier + 문항 겹침 + 권리 거부 — 첫 실패에서 멈추지 않고 한 번에 모두."""
    leak = [*POOL, SUITE[0]]
    out, suite, pool, init = world(
        tmp_path,
        pool_items=leak,
        pool_tier="final_aux",
        pool_rights={**FX.ALLOW, "evaluate": "deny"},
    )
    plan = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
    assert fails(plan) == {
        "fewshot.pool_tier": "fewshot_pool_sealed",
        "fewshot.pool_disjoint": "fewshot_overlap",
        "rights.evaluate_allowed": "rights_action_denied",
    }


def test_precheck_chat_template_checkpoint_not_implemented(tmp_path, fake_engine):
    out, suite, pool, init = world(
        tmp_path, meta_extra={"declaration": {"chat_template": "from_tokenizer"}}
    )
    p = FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5)
    assert fails(checks.precheck(p, out)) == {"params.implemented": "param_value_not_implemented"}
    closed = {k: v for k, v in p.items() if k not in ("shots", "fewshot_k")}
    # 닫힌 책은 render-3(채팅 틀 보기 우도 — eval.md §29 ②·§30)으로 잼 — 이 재료는 생각 모드 선언이 빠져 안전망이 거부(§14.1)
    assert fails(checks.precheck(closed, out)) == {
        "model.render_declared": "model_declaration_missing"
    }
    out, suite, pool, init = world(
        tmp_path / "none", meta_extra={"declaration": {"chat_template": "none"}}
    )
    assert (
        checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out).failures
        == []
    )


def test_precheck_length_judgement_uses_few_shot_prompt(tmp_path, fake_engine):
    out0, suite0, _p0, init0 = world(tmp_path / "w", max_pos=600)
    closed = checks.precheck(FSUP.eval_params(out0, suite0, init0), out0)
    assert closed.failures == [] and closed.dropped == []
    out, suite, pool, init = world(tmp_path / "w2", max_pos=600)
    fs = checks.precheck(FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5), out)
    assert fs.failures == [] and len(fs.dropped) == len(
        SUITE
    )  # 예시 덩어리를 더하면 모델 최대 길이를 넘어 모두 빠짐
    assert all(d["reason"] == "prompt_too_long" for d in fs.dropped)


def test_precheck_memory_estimate_uses_few_shot_prompt(tmp_path, monkeypatch):
    """GPU 없이 장치 확인 함수를 바꿔 끼워 추정이 예시 덩어리를 포함해 커지는지 본다(env.memory_estimate)."""
    from pmodel_eval.engines import hf

    monkeypatch.delenv("PMODEL_EVAL_ENGINE", raising=False)
    monkeypatch.setattr(checks, "engine_status", lambda dists: ({d: "x" for d in dists}, []))
    monkeypatch.setattr(hf, "gpu_status", lambda: (True, 1, "fake-gpu"))
    out, suite, pool, init = world(tmp_path, max_pos=4096)
    base = FSUP.eval_params(out, suite, init)
    shots = FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5)

    def longest(plan) -> int:
        n = next(x for x in plan.notes if "가장 긴 프롬프트" in x)
        return int(re.search(r"가장 긴 프롬프트 (\d+) 토큰", n).group(1))

    monkeypatch.setattr(hf, "device_memory_bytes", lambda: 10**12)
    lc, lf = longest(checks.precheck(base, out)), longest(checks.precheck(shots, out))
    assert lf > lc + 5 * 100  # 예시 5 개 몫만큼 더 김
    # 용량을 닫힌 책은 통과하고 few-shot 은 넘는 값으로 — 추정에 예시 덩어리가 들어갔다는 증거
    cap = int((140_000 * 2 + (lc + lf) / 2 * hf.BATCH_V1 * 258 * 4) / checks.MEMORY_SHARE)
    monkeypatch.setattr(hf, "device_memory_bytes", lambda: cap)
    assert "env.memory_estimate" not in fails(checks.precheck(base, out))
    assert (
        fails(checks.precheck(shots, out)).get("env.memory_estimate") == "gpu_memory_insufficient"
    )


# ── 전 경로(가짜 엔진) ───────────────────────────────────────────────────────


def run_fs(tmp, out, suite, pool, init, tag, **extra):
    params = FSUP.eval_params(
        out, suite, init, shots=pool, fewshot_k=extra.pop("fewshot_k", 5), **extra
    )
    return FSUP.run_eval(tmp, out, params, tag)


@pytest.fixture(scope="module")
def full(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fs_full")
    out = tmp / "o"
    suite = FX.make_suite(out, items=SUITE, name="suite")
    pool = FX.make_suite(out, items=POOL, name="pool")
    init = FSUP.make_ckpt(out, max_pos=4096)
    r, art = run_fs(tmp, out, suite, pool, init, "main", fewshot_seed=1)
    assert r.returncode == 0, r.stderr + r.stdout
    return {"tmp": tmp, "out": out, "suite": suite, "pool": pool, "init": init, "art": art}


def load(art: Path):
    rows = [json.loads(x) for x in (art / "results.jsonl").read_text().splitlines()]
    return (
        rows,
        json.loads((art / "bundle.json").read_text()),
        json.loads((art / "measures.json").read_text()),
    )


def test_full_path_shape(full):
    art = full["art"]
    rows, bundle, meas = load(art)
    s = sel(1)
    assert bundle["condition"] == FS.condition_doc(s) | {
        "shots_content_id": M.read_manifest(full["pool"])["content_id"]
    }
    assert bundle["harness_version"] == "eval-2" and bundle["render"] == {"id": "render-1"}
    assert len(rows) == len(SUITE) * 4 and {r["item_id"] for r in rows} == {
        it["id"] for it in SUITE
    }
    assert all(
        r["condition"] == {"mode": "fewshot", "k": 5, "seed": 1, "form": "fs-1"} for r in rows
    )
    assert all(r["prompt"].startswith(s.prefixes[r["task"]]) for r in rows)
    assert not (set(s.example_ids()) & {r["item_id"] for r in rows})  # 예시 ∩ 시험 = ∅
    f = meas["eval.fewshot"]
    assert f["k"] == 5 and f["seed"] == 1 and f["form"] == "fs-1"
    assert f["overlap"] == {"items": 0, "groups": 0, "questions_excluded": 0}
    assert set(f["tasks"]) == set(TASKS) and all(
        v["examples"] == 5 and v["example_tokens"] > 100 for v in f["tasks"].values()
    )
    man = json.loads((art / "manifest.json").read_text())
    assert [p["role"] for p in man["parents"]] == ["suite", "model", "shots"]
    cid = M.read_manifest(full["pool"])["content_id"]
    assert man["parents"][2]["content_id"] == cid
    body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    assert (
        body["condition"] == "fewshot"
        and body["fewshot_k"] == 5
        and body["fewshot_seed"] == 1
        and body["shots"]
    )
    assert checks.postcheck(art) == []  # 독립 postcheck(입력을 처음부터 다시 읽어 다시 고름)
    assert meas["eval.ledger"]["dropped"] == {"beyond_limit": 0, "prompt_too_long": 0}


def test_full_path_rights_go_down_through_shots(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out, items=SUITE, name="suite")
    pool = FX.make_suite(out, items=POOL, name="pool", rights={**FX.ALLOW, "distribute": "deny"})
    init = FSUP.make_ckpt(out, max_pos=4096)
    r, art = run_fs(tmp_path, out, suite, pool, init, "rt")
    assert r.returncode == 0, r.stderr + r.stdout
    assert json.loads((art / "manifest.json").read_text())["rights"]["distribute"] == "deny"


def test_full_path_deterministic_and_seed_changes_prompts(tmp_path):
    cids, prompts = [], {}
    for tag in ("a", "b"):
        tmp = tmp_path / tag
        out = tmp / "o"
        suite = FX.make_suite(out, items=SUITE, name="suite")
        pool = FX.make_suite(out, items=POOL, name="pool")
        init = FSUP.make_ckpt(out, max_pos=4096)
        r, art = run_fs(tmp, out, suite, pool, init, "s0")
        assert r.returncode == 0, r.stderr + r.stdout
        cids.append(json.loads((art / "manifest.json").read_text())["content_id"])
        prompts[tag] = (art / "results.jsonl").read_bytes()
        if tag == "a":
            r1, art1 = run_fs(tmp, out, suite, pool, init, "s1", fewshot_seed=1)
            assert r1.returncode == 0
            assert (art1 / "results.jsonl").read_bytes() != prompts["a"]
    assert cids[0] == cids[1] and prompts["a"] == prompts["b"]  # 같은 입력 → 같은 산출


def test_full_path_easy_and_sample(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out, tier="easy", items=SUITE, name="suite")
    pool = FX.make_suite(out, tier="main", items=POOL, name="pool")
    init = FSUP.make_ckpt(out, max_pos=4096)
    r, art = run_fs(tmp_path, out, suite, pool, init, "easy")
    assert r.returncode == 0, r.stderr + r.stdout
    rows, bundle, _m = load(art)
    s = sel(0, tier="easy")
    assert bundle["render"] == {"id": "render-2"} and all(
        e["rotation"] == 0 for es in bundle["condition"]["examples"].values() for e in es
    )
    assert all(
        r_["prompt"]
        == s.prefixes[r_["task"]]
        + SCO.render_easy(
            next(it for it in SUITE if it["id"] == r_["item_id"])["prompt"]["question"]
        )
        for r_ in rows
    )
    assert checks.postcheck(art) == []
    # 표본 실행(limit): 앞 N 문항만 채점해도 예시는 시험 묶음 전체 기준으로 같음
    r2, art2 = run_fs(tmp_path, out, suite, pool, init, "lim", limit=2)
    assert r2.returncode == 0, r2.stderr + r2.stdout
    rows2, bundle2, _ = load(art2)
    assert {r_["item_id"] for r_ in rows2} == {it["id"] for it in SUITE[:2]}
    assert set(bundle2["condition"]["examples"]) == {"subj_a"}
    assert bundle2["condition"]["examples"]["subj_a"] == bundle["condition"]["examples"]["subj_a"]


@pytest.mark.parametrize(
    ("kw", "err", "item"),
    [
        ({"pool_tier": "final_heldout"}, "fewshot_pool_sealed", "fewshot.pool_tier"),
        ({"pool_items": [*POOL, SUITE[3]]}, "fewshot_overlap", "fewshot.pool_disjoint"),
        ({"pool_items": POOL[:3]}, "fewshot_pool_too_small", "fewshot.pool_covers_tasks"),
    ],
)
def test_cli_new_errors_exit_2_and_no_manifest(tmp_path, kw, err, item):
    out, suite, pool, init = world(tmp_path, **kw)
    params = FSUP.eval_params(out, suite, init, shots=pool, fewshot_k=5)
    r, _ = FSUP.run_eval(tmp_path, out, params, "e")
    assert r.returncode == 2
    st = KF.status(tmp_path / "runs" / "e")
    assert (
        st["error_type"] == err
        and st["exit_code"] == 2
        and any(f["item"] == item for f in st["failures"])
    )
    assert all(f["recovery"] for f in st["failures"])
    assert not list(out.glob("eval/res-e/*/manifest.json"))  # 거부 — 산출물 없음
    # 시작 전 검사만 돌려도 같은 오류(precheck.json)
    rp = KF.run_tool(
        "eval",
        "evaluate",
        {
            "bundle_version": 1,
            "origin": {},
            "recipe": None,
            "outputs": {"results": "x"},
            "params": params,
        },
        out,
        tmp_path / "runs" / "pc",
        python=Path(sys.executable),
        env={"PMODEL_EVAL_ENGINE": "fake"},
        extra=["--precheck-only"],
    )
    assert rp.returncode == 2
    assert json.loads((tmp_path / "runs" / "pc" / "precheck.json").read_text())["error_type"] == err


def test_cli_param_invalid_when_only_one_of_k_and_shots(tmp_path):
    out, suite, pool, init = world(tmp_path)
    r, _ = FSUP.run_eval(tmp_path, out, {**FSUP.eval_params(out, suite, init), "fewshot_k": 5}, "k")
    assert r.returncode == 2 and KF.status(tmp_path / "runs" / "k")["error_type"] == "param_invalid"


# ── postcheck eval.fewshot_recompute 음성 대조 ───────────────────────────────


def tampered(full, tmp_path, edit):
    """완성 산출물을 복사해 한 곳을 고치고 postcheck(복사본)를 돌려 eval.* 문제만 돌려줌. edit(dir) 는 복사본을 바꿈."""
    dst = tmp_path / "copy"
    shutil.copytree(full["art"], dst)
    edit(dst)
    p = EvalParams.model_validate(
        M.read_resolved_config(dst / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    )
    probs = checks.postcheck(
        dst,
        params=p,
        suite_items=sorted(SUITE, key=lambda i: i["id"]),
        tier="main",
        root=full["out"],
    )
    return [x for x in probs if x.startswith("eval.")]


def rewrite_json(path: Path, fn):
    d = json.loads(path.read_text())
    fn(d)
    path.write_text(json.dumps(d, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


def rewrite_rows(path: Path, fn):
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    fn(rows)
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows))


def test_postcheck_baseline_passes_then_each_tamper_is_caught(full, tmp_path):
    assert tampered(full, tmp_path / "t0", lambda d: None) == []  # 되돌린 상태(원본 그대로)는 통과

    def drop_prefix(d):
        rewrite_rows(
            d / "results.jsonl",
            lambda rows: rows[0].update(
                prompt=rows[0]["prompt"][len(sel(1).prefixes[rows[0]["task"]]) :]
            ),
        )

    got = tampered(full, tmp_path / "t1", drop_prefix)
    print("음성 대조(prompt 에서 예시 덩어리 삭제):", got[0])
    assert any("eval.render_matches_tier" in x and "예시 덩어리" in x for x in got)

    def swap_examples(d):
        rewrite_json(d / "bundle.json", lambda b: b["condition"]["examples"]["subj_a"].reverse())

    got = tampered(full, tmp_path / "t2", swap_examples)
    print("음성 대조(예시 순서 뒤집음):", got[0])
    assert any("eval.fewshot_recompute" in x and "examples" in x for x in got)

    def no_condition(d):
        rewrite_json(d / "bundle.json", lambda b: b.pop("condition"))

    assert any("condition 칸이 없음" in x for x in tampered(full, tmp_path / "t3", no_condition))

    ex_id = sel(1).examples["subj_a"][0]["item_id"]

    def example_as_test(d):
        rewrite_rows(d / "results.jsonl", lambda rows: rows[0].update(item_id=ex_id))

    got = tampered(full, tmp_path / "t4", example_as_test)
    print("음성 대조(예시 문항이 시험으로 채점됨):", [x for x in got if "예시 문항" in x][0])
    assert any("예시 문항 1개가 시험으로 채점됨" in x for x in got)

    def bad_measure(d):
        rewrite_json(
            d / "measures.json", lambda m: m["eval.fewshot"]["overlap"].update(questions_excluded=3)
        )

    assert any("eval.fewshot.overlap" in x for x in tampered(full, tmp_path / "t5", bad_measure))

    def null_measure(d):
        rewrite_json(d / "measures.json", lambda m: m.update({"eval.fewshot": None}))

    assert any("few-shot 실행인데 null" in x for x in tampered(full, tmp_path / "t6", null_measure))

    def closed_rows(d):
        rewrite_rows(d / "results.jsonl", lambda rows: rows[1].update(condition={"mode": "closed"}))

    assert any("results 줄의 condition" in x for x in tampered(full, tmp_path / "t7", closed_rows))


def test_postcheck_seed_mismatch_is_caught_by_recompute(full, tmp_path):
    """산출물은 시드 1 로 만들었는데 params 가 시드 0 이라고 하면(또는 그 반대) 다시 고른 예시가 달라 잡힘."""
    p = EvalParams.model_validate(
        M.read_resolved_config(full["art"] / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    )
    wrong = p.model_copy(update={"fewshot_seed": 0})
    probs = checks.postcheck(
        full["art"],
        params=wrong,
        suite_items=sorted(SUITE, key=lambda i: i["id"]),
        tier="main",
        root=full["out"],
    )
    assert any("eval.fewshot_recompute" in x for x in probs) and any(
        "eval.render_matches_tier" in x for x in probs
    )


def test_postcheck_closed_artifact_with_condition_is_caught(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out, items=SUITE, name="suite")
    init = FSUP.make_ckpt(out, max_pos=4096)
    r, art = FSUP.run_eval(tmp_path, out, FSUP.eval_params(out, suite, init), "cl")
    assert r.returncode == 0
    dst = tmp_path / "copy"
    shutil.copytree(art, dst)
    rewrite_json(dst / "bundle.json", lambda b: b.update(condition={"mode": "fewshot"}))
    p = EvalParams.model_validate(
        M.read_resolved_config(dst / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    )
    probs = checks.postcheck(
        dst, params=p, suite_items=sorted(SUITE, key=lambda i: i["id"]), tier="main", root=out
    )
    assert any("닫힌 책인데 bundle.json 에 condition" in x for x in probs)
