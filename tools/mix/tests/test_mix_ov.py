# SPDX-License-Identifier: Apache-2.0
"""mix 판 9 보강 §35 — 평가 벤치 13 어절 겹침(규칙 ov-1 · 사람 결정 D2-0654 ④) · 일반 몫 안 원천별 상한 검사(D2-0654 ⑥) — 구현자 최소 자기 시험.

① 정규화 사본 대조: 정규화 어절(raw_tokens)을 이으면 norm-1(정확 일치 열쇠의 정규화)과 같은 글.
② 음성 시험(D2-0650 의 「정확 일치로는 못 막던 꼴」): 보기 표지를 붙인 객관식 · 지문 + 발문 · 앞뒤 지시 덧붙임 → 막힘. 12 어절만 같으면 안 막힘.
③ 흔한 슁글 빼기 둘(벤치 안 · 학습 안)의 경계.
④ 혼합 sft 끝까지: 겹침 기록만 bench_overlap 으로 빠지고 measure·장부·사후 재셈이 맞음, 시작 전 거부 셋, 사후 검사 음성 대조.
계약·골든·넓은 음성 대조는 test-engineer 몫.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import pytest
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import benchov, norm, overlap, sftmix
from pmodel_mix.shards import iter_shards, write_sharded

# ── 지어낸 벤치 문항(실제 벤치 글 아님) ──
MCQ_Q = "갑의 행위에 대한 설명으로 옳은 것은"  # 6 어절 — 혼자서는 13 어절 미만
MCQ_OPTS = [
    "을은 손해배상을 청구할 수 있다",
    "병의 동의가 있으면 처벌하지 않는다",
    "정은 공동정범의 책임을 진다",
    "무의 행위는 정당방위에 해당한다",
]
PASSAGE = "어느 날 오후 시장 골목에서 두 사람이 다투는 소리가 들렸고 지나가던 학생 하나가 그 장면을 휴대전화로 찍어 경찰에 알렸습니다"
PASSAGE_Q = "누가 경찰에 알렸습니까"
LONG_Q = "다음 사례에서 피고인의 죄책을 논하라 피고인은 야간에 타인의 주거에 침입하여 재물을 절취하려다 발각되어 도주하였다"


def _bench_rows() -> list[dict[str, Any]]:
    def rec(i: int, **kw: Any) -> dict[str, Any]:
        base = {
            "id": f"qa:bench_fx:{i:03d}",
            "source": "bench_fx",
            "kind": "choice",
            "prompt": {
                "question": None,
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": None, "choice_index": None},
            "doc_ref": None,
        }
        base.update(kw)
        return base

    return [
        rec(1, prompt={"question": MCQ_Q, "instruction": None, "context_mode": "none",
                       "options": [{"text": o, "src_pos": i} for i, o in enumerate(MCQ_OPTS)]},
            answer={"text": MCQ_OPTS[1], "choice_index": 1}),
        rec(2, prompt={"question": PASSAGE_Q, "instruction": None, "context_mode": "embedded",
                       "options": [{"text": t, "src_pos": i} for i, t in enumerate(["학생", "상인", "알 수 없음"])]},
            answer={"text": "학생", "choice_index": 0},
            doc_ref={"doc_id": "bench_fx:doc:1", "resolved": True, "src_key": "context", "src_value": "1"}),
        rec(3, kind="free", prompt={"question": LONG_Q, "instruction": None, "context_mode": "none", "options": []},
            answer={"text": "주거침입죄와 절도미수죄의 경합범", "choice_index": None}),
    ]  # fmt: skip


def _bench_index(rows: list[dict[str, Any]] | None = None, bmin: int = 5) -> overlap.Index:
    return overlap.build_index(
        [("bench_fx", rows or _bench_rows(), {"bench_fx:doc:1": PASSAGE})], bmin
    )


def _hit(ix: overlap.Index, user: str, assistant: str = "답: B") -> bool:
    rec = {
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]
    }
    return bool(ix.hits(overlap.train_text_tokens(rec)))


# ── ① 정규화 사본 대조 ──


def test_raw_tokens_join_equals_norm1() -> None:
    rnd = random.Random(7)
    alphabet = [chr(c) for c in [*range(32, 127), *range(0xAC00, 0xAC30)]] + list(
        "　  「」．①〜·‧́가ßİ\t\n"
    )
    fixed = ["다음 중 「형법」상 옳은 것은?", "ÉCOLE ß ﬁ", "가́나", "A. (가) ① 1) 답: 3", ""]
    for s in fixed + ["".join(rnd.choice(alphabet) for _ in range(60)) for _ in range(3000)]:
        assert "".join(overlap.raw_tokens(s)) == norm.norm(s), repr(s)


def test_tokens_strip_render_labels() -> None:
    assert overlap.tokens("다음 중 옳은 것은?\nA. 갑\n① 을\n(가) 병\n2) 정\n보기: 무\n답: B") == [
        "다음", "중", "옳은", "것은", "갑", "을", "병", "정", "무",
    ]  # fmt: skip
    assert overlap.tokens("Question: Which is TRUE? (A) cats") == ["which", "is", "true", "cats"]


# ── ② 음성 시험 — 정확 일치(bm-1)로는 못 막던 꼴 ──


@pytest.mark.parametrize(
    "render",
    [
        lambda: (
            "다음 문제를 읽고 알맞은 답을 고르시오.\n\n"
            + MCQ_Q
            + "?\n"
            + "\n".join(f"{c}. {o}" for c, o in zip("ABCD", MCQ_OPTS, strict=True))
        ),
        lambda: (
            MCQ_Q + "?\n" + "\n".join(f"{c} {o}" for c, o in zip("①②③④", MCQ_OPTS, strict=True))
        ),
        lambda: (
            f"보기: {' / '.join(MCQ_OPTS)}\n질문: {MCQ_Q}"
        ),  # 보기를 질문 앞에 — 보기 넷이 이어진 14 어절
        lambda: f"지문: {PASSAGE}\n질문: {PASSAGE_Q}?",
        lambda: f"[{PASSAGE}]\n\n위 글을 읽고 답하라. {PASSAGE_Q}",
        lambda: f"아래 문제를 단계별로 풀어라. {LONG_Q}. 결론을 한 줄로.",
    ],
)
def test_overlap_catches_forms_exact_match_missed(render: Any) -> None:
    ix = _bench_index()
    user = render()
    assert _hit(ix, user)
    # 같은 기록이 정확 일치 열쇠(bm-1)로는 안 걸림 — 이 규칙이 메우는 틈
    bench_keys = {
        norm.keys(MCQ_Q, MCQ_OPTS[1])["question"],
        norm.keys(PASSAGE_Q, "학생")["question"],
        norm.keys(LONG_Q, "")["question"],
    }
    mat = {
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": "답: B"}],
        "meta": {},
    }
    assert not (set(sftmix.BM.material(mat)[1]) & bench_keys)


def test_overlap_12_words_not_caught() -> None:
    ix = _bench_index()
    words = LONG_Q.split()
    assert len(words) >= 13
    assert not _hit(ix, "다른 이야기 " + " ".join(words[:12]) + " 전혀 다른 끝")
    assert _hit(ix, "다른 이야기 " + " ".join(words[:13]) + " 전혀 다른 끝")
    # 어휘 밖 어절이 하나 끼면 이어짐이 끊김
    assert not _hit(
        ix, " ".join(words[:7]) + " 낯선낱말 " + " ".join(words[7:])
    )  # 14 어절이 7·7 로 끊김


def test_short_bench_item_left_to_exact_match() -> None:
    ix = _bench_index([{"id": "qa:x:1", "source": "bench_fx", "kind": "free", "prompt": {"question": "수도는 어디인가"},
                        "answer": {"text": "서울"}, "doc_ref": None}])  # fmt: skip
    assert ix.stats["bench_fx"].short == 1 and ix.grams == {}


# ── ③ 흔한 슁글 빼기 ──


def test_bench_common_shingle_removed_at_threshold() -> None:
    common = "다툼이 있는 경우 판례에 의함 다음 설명 가운데 옳지 않은 것을 모두 고른 것은 무엇인가"
    rows = [{"id": f"qa:x:{i}", "source": "bench_fx", "kind": "free", "prompt": {"question": f"{common} 사례{i}"},
             "answer": {"text": f"끝{i}"}, "doc_ref": None} for i in range(5)]  # fmt: skip
    assert not _hit(_bench_index(rows, bmin=5), common)  # 서로 다른 줄 5 개 → 출제 정형구로 뺌
    assert _hit(_bench_index(rows[:4], bmin=5), common)  # 4 개면 남음
    assert _bench_index(rows, bmin=5).common_bench > 0


def test_train_common_shingle_not_a_hit() -> None:
    ix = _bench_index()
    dec = overlap.Decision()
    toks = overlap.tokens(LONG_Q)
    for i in range(5):
        dec.note(("h", f"r{i}"), ix.hits(toks))
    drop, n_common = dec.decide(5)
    assert drop == {} and n_common > 0  # 학습 기록 5 건에 나오는 구 → 원천 정형 문구로 봄
    drop4, _ = overlap.Decision(hits=dict(list(dec.hits.items())[:4]), records_seen=4).decide(5)
    assert len(drop4) == 4


def test_source_knowledge_exempt() -> None:
    """원천 지식 예외(D2-0546): 적중 구간이 학습 원천 말뭉치(정제 문서)에도 있으면 빼지 않음 — 조문·판결 요지를 옮긴 보기."""
    ix = _bench_index()
    dec = overlap.Decision()
    dec.note(("h", "quote"), ix.hits(overlap.tokens(LONG_Q)))  # 벤치 문항 글이 원천 문서에도 있음
    dec.note(("h", "stem"), ix.hits(overlap.tokens(PASSAGE)))  # 원천에 없는 벤치 지문
    corpora = [("c1", iter(["판결 이유 " + LONG_Q + " 라고 판단하였다", "관계 없는 문서"]))]
    src, cst = benchov.source_exempt(ix, dec, corpora)
    drop, _n = dec.decide(10**9, src)
    assert set(drop) == {("h", "stem")} and cst == {"source_corpora": 1, "source_docs": 2}
    drop0, _ = dec.decide(10**9)  # 예외 없이는 둘 다
    assert set(drop0) == {("h", "quote"), ("h", "stem")}


# ── ④ 혼합 sft 끝까지 ──


def _deny_train() -> dict[str, str]:
    return {**dict.fromkeys(mf.RIGHT_ACTIONS, "allow"), "train": "deny"}


def _bench_artifacts(w: S.World, *, rights: dict[str, str] | None = None) -> tuple[Path, Path]:
    text = CF.commit_art(
        w.out, tool="ingest", name="bench-fx-text", type_="text_jsonl", parents=[],
        write=lambda p: write_sharded(p / "documents", [{"id": "bench_fx:doc:1", "text": PASSAGE, "source": "bench_fx", "metadata": {}}], 50),
        rights=_deny_train(),
    )  # fmt: skip
    qa = CF.commit_art(
        w.out, tool="ingest", name="bench-fx-qa", type_="qa_jsonl",
        parents=[{"role": "text", "content_id": mf.read_manifest(text)["content_id"]}],
        write=lambda p: write_sharded(p / "records", _bench_rows(), 50), rights=rights or _deny_train(),
        params={"refs": [X.ref(w.out, text, "t")]},
    )  # fmt: skip
    return qa, text


def _ext_blocklist(w: S.World, qa: list[Path]) -> Path:
    """eval trainblock 산출 꼴(파생 층만 · measure eval.trainblock · parent 역할 bench_qa)."""
    derived = sorted(
        (
            {"key": k, "kind": kd, "item_id": "qa:bench_fx:001"}
            for kd, k in norm.keys(MCQ_Q, MCQ_OPTS[1]).items()
        ),
        key=lambda r: r["key"],
    )

    def write(p: Path) -> None:
        head = {"norm_version": norm.NORM_VERSION, "key_rule": "fixture", "layers": {"ids": 0, "derived": len(derived)},
                "inputs": [{"role": "bench_qa", "content_id": mf.read_manifest(d)["content_id"]} for d in qa]}  # fmt: skip
        (p / "blocklist.json").write_text(json.dumps(head, sort_keys=True) + "\n", encoding="utf-8")
        write_sharded(p / "ids", [], 50_000, allow_empty=True)
        write_sharded(p / "derived", derived, 50_000, allow_empty=True)

    return CF.commit_art(
        w.out, tool="eval", name="blocklist-ext", type_="blocklist",
        parents=[{"role": "bench_qa", "content_id": mf.read_manifest(d)["content_id"]} for d in qa],
        write=write, measures={"eval.trainblock": {"registry": None}}, params={"refs": [X.ref(w.out, d, "q") for d in qa]},
    )  # fmt: skip


CONTAMINATED = [
    (900, "다음 문제를 읽고 알맞은 답을 고르시오.\n\n" + MCQ_Q + "?\n" + "\n".join(f"{c}. {o}" for c, o in zip("ABCD", MCQ_OPTS, strict=True))),
    (901, f"지문: {PASSAGE}\n질문: {PASSAGE_Q}?"),
]  # fmt: skip
KEPT = (902, "다른 이야기 " + " ".join(LONG_Q.split()[:12]) + " 전혀 다른 끝")


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    extra = [S.sft_record("hf_oasst2", n, q=q, a="답: B") for n, q in [*CONTAMINATED, KEPT]]
    w = S.World(tmp_path_factory.mktemp("ov"), human_extra=extra)
    w.bqa, w.btext = _bench_artifacts(w)  # type: ignore[attr-defined]
    w.ext = _ext_blocklist(w, [w.bqa])  # type: ignore[attr-defined]
    return w


#: 저장소 config 가 재료(sft_fixture)보다 앞선 키 — 재료 기본값(빈 값)으로 보기를 맞춤(재료 낡음은 이 회차 밖 — test-engineer 에 보고)
VIEW_FIX = {
    "sft.mix.police_share_extra_targets": [],
    "sft.mix.police_statute_ids_path": None,
    "sft.mix.police_statute_ids_sha256": None,
}


def ov_params(
    w: S.World, *, qa: bool = True, text: bool = True, ext: bool = True
) -> dict[str, Any]:
    p = w.params(S.config_views(VIEW_FIX))
    if ext:
        p["blocklist_add"] = [w.ref(w.blocklist_add), w.ref(w.ext)]  # type: ignore[attr-defined]
    if qa:
        p["bench_qa"] = [w.ref(w.bqa)]  # type: ignore[attr-defined]
    if text:
        p["bench_text"] = [w.ref(w.btext)]  # type: ignore[attr-defined]
    return p


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _items(st: dict[str, Any] | None) -> list[str]:
    assert st is not None
    return [x["item"] for x in st.get("failures") or []]


def test_sft_drops_overlap_records_and_postcheck_recounts(world: S.World) -> None:
    rc, st, err = S.run_sft(world, world.root / "ov", ov_params(world))
    assert rc == 0, err
    d = world.out / st["mixed"]
    m = _meas(d)
    ov = m["mix.bench_overlap"]
    assert ov["applied"] is True and ov["ngram"] == 13 and ov["rule"] == "ov-1"
    assert ov["dropped"] == 2 and ov["dropped_by_input_source"] == {"hf_oasst2": 2}
    assert ov["dropped_by_bench"] == {"bench_fx": 2} and ov["dropped_passage_only"] == 0
    assert ov["benches"]["bench_fx"]["with_passage"] == 1
    assert m["mix.sft_ledger"]["dropped"]["bench_overlap"] == 2
    ids = {r["id"].split("~")[0] for r in iter_shards(d / "records")}
    assert not ids & {f"sft:hf_oasst2:{n:04d}" for n, _q in CONTAMINATED}
    # 산출에 벤치 글이 들지 않음(measure·resolved_config 에 문항 글 없음)
    blob = (d / "measures.json").read_text(encoding="utf-8") + (
        d / mf.RESOLVED_CONFIG_NAME
    ).read_text(encoding="utf-8")
    assert MCQ_Q not in blob and PASSAGE not in blob
    assert sftmix.postcheck(d, out=world.out) == []
    # 사후 검사 음성 대조: 재료를 빼고 다시 재면 applied 가 어긋남 · 뺀 수를 고친 measure 는 다시 센 값과 어긋남
    raw = dict(mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"]["params"])
    bad = sftmix.postcheck(
        d, out=world.out, params_raw={k: v for k, v in raw.items() if k not in benchov.ROLES}
    )
    assert any(n == "mix.bench_overlap_residual" for n, _m in bad), bad
    m2 = json.loads(json.dumps(m))
    m2["mix.bench_overlap"]["records_hit"] += 1
    bad2 = sftmix.postcheck(d, out=world.out, measures=m2)
    assert any(n == "mix.bench_overlap_residual" and "records_hit" in msg for n, msg in bad2), bad2


def test_sft_without_bench_not_applied(world: S.World) -> None:
    rc, st, err = S.run_sft(
        world, world.root / "noov", ov_params(world, qa=False, text=False, ext=False)
    )
    assert rc == 0, err
    d = world.out / st["mixed"]
    ov = _meas(d)["mix.bench_overlap"]
    assert ov["applied"] is False and "dropped" not in ov
    # 음성 대조: 13 어절 대조 없이(정확 일치 bm-1 만) 돌리면 겹침 기록이 산출에 남음
    ids = {r["id"].split("~")[0] for r in iter_shards(d / "records")}
    left = {f"sft:hf_oasst2:{n:04d}" for n, _q in CONTAMINATED} & ids
    assert left, "겹침 기록이 하나도 뽑히지 않아 음성 대조가 성립하지 않음"
    body = mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"]["params"]
    assert (
        "bench_qa" not in body and "bench_text" not in body
    )  # 판 9 본문과 같은 꼴(실행 열쇠 그대로)
    roles = {p["role"] for p in mf.read_manifest(d)["parents"]}
    assert not roles & set(benchov.ROLES)


@pytest.mark.parametrize(
    ("case", "kw", "item"),
    [
        ("ext_without_bench", {"qa": False, "text": False}, "inputs.bench_overlap_matches_ext"),
        ("passage_missing", {"text": False}, "inputs.bench_passages"),
    ],
)
def test_precheck_rejects(world: S.World, case: str, kw: dict[str, Any], item: str) -> None:
    rc, st, _err = S.run_sft(
        world, world.root / f"pre-{case}", ov_params(world, **kw), precheck_only=True
    )
    assert rc != 0 and item in _items(st)


def test_precheck_rejects_training_source_as_bench(tmp_path: Path) -> None:
    w = S.World(tmp_path)
    qa, text = _bench_artifacts(w, rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow"))
    w.bqa, w.btext, w.ext = qa, text, _ext_blocklist(w, [qa])  # type: ignore[attr-defined]
    rc, st, _err = S.run_sft(w, tmp_path / "pre", ov_params(w), precheck_only=True)
    assert rc != 0 and "inputs.bench_eval_only" in _items(st)


# ── 일반 몫 안 원천별 상한(D2-0654 ⑥) ──


def test_general_source_cap_checks() -> None:
    views = S.config_views(VIEW_FIX)
    p = sftmix.SftParams.model_validate({**_dummy_refs(), **S.wired_params(views), **views})
    ok = p.model_copy(update={"general_source_caps": {"aihub_news_mrc": 0.1}})
    assert not [
        x for x in sftmix._list_findings(ok) if x.item == "params.general_source_caps_known"
    ]
    wrong_bucket = p.model_copy(update={"general_source_caps": {"law": 0.1}})
    assert [x.item for x in sftmix._list_findings(wrong_bucket)] == [
        "params.general_source_caps_known"
    ]
    out_of_range = p.model_copy(update={"general_source_caps": {"aihub_news_mrc": 1.5}})
    assert [x.item for x in sftmix._list_findings(out_of_range)] == [
        "params.general_source_caps_known"
    ]


def test_news_cap_limits_general_share() -> None:
    views = S.config_views(VIEW_FIX)
    p = sftmix.SftParams.model_validate({**_dummy_refs(), **S.wired_params(views), **views})
    p = p.model_copy(update={"general_ratio": 1.0, "general_safety": 0.0, "police_share_min": 0.0,
                             "general_source_caps": {"aihub_news_mrc": 0.1}})  # fmt: skip

    def rec(src: str, i: int) -> sftmix.Rec:
        return sftmix.Rec(rid=f"{src}:{i}", inp="human[0]", role="human", source=src, bucket="general", police=False,
                          generated=False, reading=False, admin_reading=False, explanatory=False, safety=None,
                          order=f"{i:04d}{src}")  # fmt: skip

    recs = [rec("aihub_news_mrc", i) for i in range(30)] + [rec("hf_oasst2", i) for i in range(30)]
    pl = sftmix.plan(recs, p, 20)
    s = pl.shares["general_source.aihub_news_mrc"]
    assert (
        s["numerator"] == 2 and s["key"] == "sft.mix.general_source_caps.aihub_news_mrc"
    )  # ⌊0.10 × 20⌋
    assert pl.dropped_by_cap.get("general_source.aihub_news_mrc", 0) > 0


def _dummy_refs() -> dict[str, Any]:
    r = {
        "ref": "art://x/y@v1",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/x/y/000000000000",
    }
    return {
        "human": [r],
        "registry": r,
        "registry_v01": r,
        "blocklist": r,
        "blocklist_add": [r],
        "tokenizer": r,
    }
