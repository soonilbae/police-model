# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""mix 수용 시험 MX-01~06(docs/tools/mix.md §9) — test-engineer. 합성 상류 + 하네스 tests/vslice/vslice_lib.py.

토크나이저는 ckpt 산출(tokenizer_line)을 쓰므로 ckpt(train-hf 인터프리터)가 먼저 있어야 함.
"""

from __future__ import annotations

import importlib.util
import json
import sys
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
    return V.Chain(mu.build(tmp_path_factory.mktemp("mx_up")), fixture_registry=True)


def _docs_list(b: Path) -> list[dict]:
    return mu.read_jsonl_zst(b / "docs.jsonl.zst")


def _exclude_doc_ids(ch) -> set[str]:
    return {
        u["doc_id"]
        for u in V.registry_units(ch.ids()).values()
        if u["train_policy"] == "exclude_doc"
    }


def test_mx_01_document_filters(ch, tmp_path) -> None:
    """MX-01: exclude_doc 문서·제외 라벨 문서·qa_context 문서가 빠지고, exclude_item 단위가 있는 법령 본문은 들어감."""
    b = ch.mix()
    ids = {d["doc_id"] for d in _docs_list(b)}
    assert not (ids & _exclude_doc_ids(ch)), sorted(ids & _exclude_doc_ids(ch))
    for x in (
        "law:9900032025030199003:annex:서식:000100F",
        "prec:990006",
        "admrul:99000000003:annex:별표:000100",
        "admrul:99000000007",
    ):
        assert x not in ids, x
    assert "law:9900012025010199001" in ids and "law:9900042025040199004" in ids, (
        "항목 보존 법령 본문은 CPT 에 남아야 함(D2-0125)"
    )
    want_corpus = {
        r["id"]
        for s in ("law", "precedent", "admrul")
        for r in V.rows(ch.clean(s), "documents")
        if not r["labels"]["exclude_reason"] and r["metadata"].get("doc_role", "corpus") == "corpus"
    } - _exclude_doc_ids(ch)
    assert want_corpus <= ids
    m = V.measures(b)
    assert m["mix.exclusions"]["exclude_doc"] == len(_exclude_doc_ids(ch)), m["mix.exclusions"]
    d = m["mix.ledger"]["dropped"]
    assert d["excluded_upstream"] == 3 and d["doc_role"] == 1 and d["exclude_doc"] == 3, d

    # 음성 대조: exclude_doc 문서를 손으로 넣은 binidx → mix postcheck binidx.exclusions_applied
    def smuggle(p: Path) -> None:
        rows = mu.read_jsonl_zst(p / "docs.jsonl.zst")
        rows[0]["doc_id"] = "prec:990001"
        mu.write_jsonl_zst(p / "docs.jsonl.zst", rows)

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(b, smuggle, name="cpt-tiny-binidx-smuggle", out=ch.out)
    r = V.run_postcheck("mix", bad, out=ch.out)
    print("음성 대조(exclude_doc 문서 넣음):", r.rc, r.says("binidx.exclusions_applied"))
    assert r.rc != 0 and r.says("binidx.exclusions_applied"), r.brief()


def _inject_eval_item(ch, name: str) -> Path:
    """평가 문항(suite_main 첫 문항)과 같은 질문+정답의 학습 레코드를 손으로 넣은 law-train 사본."""
    it = V.suite_items(ch.holdout().need("suite_main"))[0]
    q, a = it["prompt"]["question"], it["answer"]["text"]

    def inject(p: Path) -> None:
        recs = V.rows(p, "records")
        rid = "article_number:law:9900022025020199002:제99조"
        recs.append(
            {
                "id": rid,
                "task_name": "article_number",
                "messages": [
                    {"role": "user", "content": f"{q}\nA. {a}\n답:"},
                    {"role": "assistant", "content": f"A. {a}"},
                ],
                "meta": {
                    "source": "law",
                    "source_doc_id": "law:9900022025020199002",
                    "unit_key": "제99조",
                    "group_id": "doc:law:9900022025020199002",
                    "split": "train",
                    "rule_version": "derive-1",
                    "qa": {"question": q, "answer": a},
                },
            }
        )
        V.write_rows(p, "records", sorted(recs, key=lambda r: r["id"]))

    return V.recommit(ch.train("law"), inject, name=name)


def test_mx_02_blocklist_drop(ch, tmp_path) -> None:
    """MX-02: 평가 문항과 같은 질문+정답의 학습 레코드 → 빠지고 blocklist_dropped = 1·dropped.blocklist = 1·residual = 0."""
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    inj = _inject_eval_item(ch, "law-train-injected")
    p = ch.mix_params(derived=[V.art(inj), V.art(ch.train("precedent"))])
    r = V.run_tool("mix", "cpt", p, out=ch.out, outputs={"binidx": "cpt-tiny-binidx-inj"})
    b = r.need("binidx")
    m = V.measures(b)
    assert m["mix.blocklist_dropped"] == 1 and m["mix.blocklist_residual"] == 0, (
        m["mix.blocklist_dropped"],
        m["mix.blocklist_residual"],
    )
    assert m["mix.ledger"]["dropped"]["blocklist"] == 1
    assert "article_number:law:9900022025020199002:제99조" not in {
        d["doc_id"] for d in _docs_list(b)
    }

    # 음성 대조: blocklist 파생 층을 비운 사본 → 그 레코드가 들어감(VL-04 가 잡는 꼴)
    def empty(p2: Path) -> None:
        V.write_rows(p2, "derived", [])
        bj = V.read_json(p2 / "blocklist.json")
        bj["layers"]["derived"] = 0
        (p2 / "blocklist.json").write_text(
            json.dumps(bj, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    bl0 = V.recommit(ch.holdout().need("blocklist"), empty, name="blocklist-empty", out=ch.out)
    r2 = V.run_tool(
        "mix",
        "cpt",
        {**p, "blocklist": V.art(bl0)},
        out=ch.out,
        outputs={"binidx": "cpt-tiny-binidx-inj-nobl"},
        run_id="nobl",
    )
    leaked = "article_number:law:9900022025020199002:제99조" in {
        d["doc_id"] for d in _docs_list(r2.need("binidx"))
    }
    print("음성 대조(빈 차단목록): 평가 문항 레코드가 들어감 =", leaked)
    assert leaked


def _expected_cpt_source_texts(ch) -> dict[str, str]:
    """계약의 제외 좌표를 문자별로 합집합 계산한다(제품 train 뷰 호출 안 함)."""
    texts: dict[str, str] = {}
    changed = 0
    for source in ("law", "precedent", "admrul"):
        clean = ch.clean(source)
        params = V.mf.read_resolved_config(clean / V.manifest(clean)["resolved_config"])["body"][
            "params"
        ]
        modern_table = (params.get("table_rules") or {}).get("cpt_by_outcome") is not None
        drop = {
            "table_digit_low",
            "table_cpt_excluded",
            "figure_excluded",
            "overlap_page",
            "spacing_fail_page",
        }
        if not modern_table:
            drop |= {"form_table", "table_excluded"}
        sides: dict[str, dict] = {}
        for directory in sorted((clean / "attributes").iterdir()):
            if directory.is_dir():
                for row in V.rows(clean, "attributes/" + directory.name):
                    entry = sides.setdefault(row["id"], {})
                    for key, values in row.get("attributes", {}).items():
                        entry.setdefault(key, []).extend(values)
        for rec in V.rows(clean, "documents"):
            text = rec["text"]
            removed: set[int] = set()
            attrs = dict(rec.get("attributes") or {})
            for key, values in sides.get(rec["id"], {}).items():
                attrs.setdefault(key, []).extend(values)
            for key, values in attrs.items():
                if key.removeprefix("pmodel__prep__") in drop:
                    for value in values:
                        start, end = value[:2]
                        assert 0 <= start <= end <= len(text)
                        removed.update(range(start, end))
            expected = "".join(char for index, char in enumerate(text) if index not in removed)
            changed += expected != text
            texts[rec["id"]] = expected
    assert changed > 0, "합성 fixture는 원문과 CPT 제외 뷰 차이를 실제로 검증해야 함"
    return texts


def test_mx_03_bin_idx_eos_retokenize(ch, tmp_path) -> None:
    """MX-03: 모든 문서가 문서 구분 토큰(doc_sep_id)으로 끝남, idx 가 Megatron _IndexWriter 골든 바이트와 같음, idx 머리·포인터·길이 합 = blend tokens, 다시 토큰화한 표본이 bin 과 같음."""
    b = ch.mix()
    blend = V.read_json(b / "blend.json")
    audit = V.read_json(ch.tokenizer() / "tokenizer-audit.json")
    assert (
        blend["format"] == "megatron-mmidx-1"
        and blend["dtype"] == "int32"
        and blend["doc_sep_id"] == audit["doc_sep_id"]
    )
    assert (
        blend["tokenizer_line"]
        == V.manifest(ch.tokenizer())["tokenizer_line"]
        == V.manifest(b)["tokenizer_line"]
    )
    docs = _docs_list(b)
    texts = _expected_cpt_source_texts(ch)
    texts |= {
        r["id"]: V.plain_render(r)
        for s in ("law", "precedent")
        for r in V.rows(ch.train(s), "records")
    }
    want_names = ["law-clean", "precedent-clean", "admrul-clean", "law-train", "precedent-train"]
    assert [d["name"] for d in blend["datasets"]] == want_names
    for ds in blend["datasets"]:
        ix = V.mmidx(b / "data" / f"{ds['name']}.idx")
        assert ix.get("version") == 1 and ix["dtype_code"] == 4 and ix["trailing"] == 0, ix.get(
            "error", ix.get("dtype_code")
        )
        assert sum(ix["sizes"]) == ds["tokens"] and ix["n"] == ds["docs"]
        assert ix["pointers"] == [4 * sum(ix["sizes"][:i]) for i in range(ix["n"])]
        assert (b / "data" / f"{ds['name']}.bin").stat().st_size == 4 * sum(ix["sizes"])
        toks = V.bin_docs(b, ds["name"])
        assert all(t and t[-1] == audit["doc_sep_id"] for t in toks), ds[
            "name"
        ]  # 문서 끝 = 문서 구분 토큰(D2-0189 ⑩)
        golden = V.golden_idx(ix["sizes"], blend["dtype"])
        assert (b / "data" / f"{ds['name']}.idx").read_bytes() == golden, (
            ds["name"],
            "Megatron _IndexWriter 골든 꼴과 바이트 다름(D2-0189 ⑯)",
        )
        rows = [d for d in docs if d["dataset"] == ds["name"]]
        assert [d["index"] for d in rows] == list(range(len(rows))) and [
            d["tokens"] for d in rows
        ] == [len(t) for t in toks]
        sample = rows[:3] + rows[-2:]
        enc = V.hf_encode(
            ch.tokenizer() / "tokenizer" / "tokenizer.json", [texts[d["doc_id"]] for d in sample]
        )
        for d, e in zip(sample, enc, strict=True):
            assert toks[d["index"]] == [*e, audit["doc_sep_id"]], (ds["name"], d["doc_id"])
    assert sum(ds["tokens"] for ds in blend["datasets"]) == V.measures(b)["mix.tokens_total"]
    assert abs(sum(ds["weight"] for ds in blend["datasets"]) - 1) < 1e-9

    # 음성 대조: bin 한 바이트를 바꾼 산출물 → binidx.index_consistent 또는 mix.retokenize
    def flip(p: Path) -> None:
        f = p / "data" / "law-clean.bin"
        x = bytearray(f.read_bytes())
        x[0] ^= 0x01
        f.write_bytes(bytes(x))

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(b, flip, name="cpt-tiny-binidx-flip", out=ch.out)
    r = V.run_postcheck("mix", bad, out=ch.out)
    print(
        "음성 대조(bin 한 바이트):",
        r.rc,
        r.says("mix.retokenize"),
        r.says("binidx.index_consistent"),
    )
    assert r.rc != 0 and (r.says("mix.retokenize") or r.says("binidx.index_consistent")), r.brief()


def test_mx_04_train_denied_corpus(ch) -> None:
    """MX-04(VL-06): rights.train = deny 인 corpus → rights_action_denied, 끝 코드 2, manifest 없음."""
    # prep2 correctly refuses to produce train-denied corpus. Construct an
    # explicitly synthetic denied clean fixture to exercise mix's own boundary.
    import mix_fixture as X

    law = ch.clean("law")
    denied = X.make_denied_clean(ch.out, law)
    marks = X.PF.make_empty_marks(ch.out, [law, ch.clean("precedent"), ch.clean("admrul"), denied])
    p = ch.mix_params(corpus=[V.art(law), V.art(denied)], marks=V.art(marks))
    r = V.run_tool("mix", "cpt", p, out=ch.out, outputs={"binidx": "cpt-tiny-binidx-deny"})
    assert (
        r.rc == 2
        and "rights_action_denied" in r.failure_errors()
        and "rights.train_allowed" in r.failure_items()
    ), r.brief()
    assert not V.name_dirs(ch.out, "mix", "cpt-tiny-binidx-deny")


def test_mx_05_deterministic(ch, tmp_path) -> None:
    """MX-05: 같은 입력 두 번(다른 출력 루트) → content_id 같음, num_workers 무관."""
    c2 = V.Chain(mu.build(tmp_path / "twin"), fixture_registry=True)
    r = V.run_tool(
        "mix",
        "cpt",
        c2.mix_params(num_workers=3),
        out=c2.out,
        outputs={"binidx": V.NAMES["binidx"]},
    )
    assert V.manifest(r.need("binidx"))["content_id"] == V.manifest(ch.mix())["content_id"]


def test_mx_06_tokenizer_probe_mismatch(ch, tmp_path) -> None:
    """MX-06: probe 사본을 변조한 토크나이저 산출물 → edges_tokenizer_mismatch(실행 전, 끝 코드 2)."""
    import hashlib

    def tamper(p: Path) -> None:
        a = V.read_json(p / "tokenizer-audit.json")
        a["probes"][0]["ids_sha256"] = hashlib.sha256(b"tampered").hexdigest()
        (p / "tokenizer-audit.json").write_text(
            json.dumps(a, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(ch.tokenizer(), tamper, name="tiny-tokenizer-tampered", out=ch.out)
    r = V.run_tool(
        "mix",
        "cpt",
        ch.mix_params(tokenizer=V.art(bad)),
        out=ch.out,
        outputs={"binidx": "cpt-tiny-binidx-tok"},
    )
    errs = {f.get("error") for f in (r.status or {}).get("failures") or []} | {r.error_type}
    assert r.rc == 2 and "edges_tokenizer_mismatch" in errs, r.brief()


def test_mx_common(ch) -> None:
    """공통: postcheck 단독 재검사, 장부(문서) 보존식, 절대경로 없음, parents 여섯 역할(marks 제어 입력 포함), rights = carries parent 최솟값."""
    from pmodel_core import rights

    b = ch.mix()
    assert V.run_postcheck("mix", b, out=ch.out).rc == 0
    assert V.ledger_problems(V.measures(b), "mix") == []
    assert V.no_abs_paths(b) == []
    pr = V.parents_by_role(b)
    assert (
        set(pr) == {"corpus", "derived", "registry", "blocklist", "tokenizer", "marks"}
        and len(pr["corpus"]) == 3
        and len(pr["derived"]) == 2
        and len(pr["marks"]) == 1
    )
    carry = [V.manifest(ch.clean(s))["rights"] for s in ("law", "precedent", "admrul")] + [
        V.manifest(ch.train(s))["rights"] for s in ("law", "precedent")
    ]
    assert V.manifest(b)["rights"] == rights.meet(carry)
