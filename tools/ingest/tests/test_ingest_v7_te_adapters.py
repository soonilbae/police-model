# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 제품 모듈은 시험 안에서 늦게 import, print 는 음성 대조 증거, 한글 문장부호
"""회차 4b 새 어댑터 다섯 독립 시험(test-engineer) — 합성 원천(fixtures/v7_te/make_r4b_te.py, 기대값 EXPECT 는 계약 문안에서)을
저장소 레시피 그대로(`register --recipe` shim, sources.toml 원천 항목 → 파라미터)로 돌려 다시 잰다.

- 기대값: ingest.md 「회차 4b — 새 어댑터 5종」 표·§12·types.toml 필드 규약·D2-0113.
- 독립 오라클: pmodel_testing.qa_oracle·artifacts(선언 검사)·origin_rules(§12.1 채우기 규칙·§12.2 provenance·§12.5 장부).
- 제품 음성 대조: 일부러 깨뜨린 산출물 사본을 제품 postcheck 에 넣어 판 7 검사 이름으로 잡히는지.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import tomllib
from pathlib import Path

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import origin_rules as R
from pmodel_testing import qa_oracle as O

_FX = Path(__file__).parent / "fixtures" / "v7_te"


def _load(name: str):
    sp = importlib.util.spec_from_file_location(name, _FX / f"{name}.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


V7 = _load("v7lib")
MK = V7.r4b_module()
TYPES = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
SOURCES = ("aihub_criminal", "aihub_admin", "aihub_019", "aihub_trustbench", "aihub_news_mrc")
STEM = {
    "aihub_criminal": "aihub-criminal",
    "aihub_admin": "aihub-admin",
    "aihub_019": "aihub-019",
    "aihub_trustbench": "aihub-trustbench",
    "aihub_news_mrc": "aihub-news-mrc",
}  # recipe.yaml outputs
HAS_TEXT = {s: s != "aihub_trustbench" for s in SOURCES}  # tool.toml produces_text


@pytest.fixture(scope="module")
def r4b(tmp_path_factory):
    import ingest_v3_lib as V

    base = tmp_path_factory.mktemp("r4b_te")
    corpus = MK.build(base / "corpus")
    rec = V.copy_recipe(
        base / "recipe",
        sources_edit=V7.news_sha_edit,
        config_local=V7.use_only(dict.fromkeys(SOURCES, "true")),
    )
    out = base / "out"
    r = G.run_register(corpus, out, base / "work", recipe=rec)
    return {"base": base, "corpus": corpus, "out": out, "proc": r, "recipe": rec}


def _arts(r4b, s: str) -> dict[str, Path]:
    p = r4b["proc"]
    assert p.returncode == 0, f"종료코드 {p.returncode}\n{p.stdout[-3000:]}\n{p.stderr[-1500:]}"
    a = G.find_artifacts(r4b["out"])
    return {k: G.one(a, f"{STEM[s]}-{k}") for k in ("raw", "text", "qa") if f"{STEM[s]}-{k}" in a}


def _params(a: dict[str, Path]) -> dict:
    return V7.resolved(a["qa"])["params"]


def _recs(a) -> dict[str, dict]:
    return {r["id"]: r for r in A.read_records(a["qa"])}


def _docs(a) -> dict[str, dict]:
    return {d["id"]: d for d in A.read_documents(a["text"])} if "text" in a else {}


def _st(s: str) -> dict:
    with open(G.ROOT / "recipes/police/sources.toml", "rb") as f:
        return tomllib.load(f)[s]


# ═══════════════════ 1. 실행·산출물 모양 ═══════════════════
def test_r4b_all_five_run(r4b):
    _arts(r4b, SOURCES[0])
    names = set(G.find_artifacts(r4b["out"]))
    want = {
        f"{STEM[s]}-{k}"
        for s in SOURCES
        for k in (("raw", "text", "qa") if HAS_TEXT[s] else ("raw", "qa"))
    }
    assert names == want, f"빠짐 {sorted(want - names)}, 남음 {sorted(names - want)}"


@pytest.mark.parametrize("s", SOURCES)
def test_r4b_declared_oracle(r4b, s):
    """선언(types.toml)의 검사를 독립 오라클이 다시 잼 — qa·text·raw."""
    a = _arts(r4b, s)
    p = _params(a)
    probs = A.failures(
        O.check_qa_jsonl(
            a["qa"], TYPES, text_art=a.get("text"), qa_id_fields=p.get("qa_id_fields"), source=s
        )
    )
    if "text" in a:
        probs |= {
            f"text:{k}": v
            for k, v in A.failures(
                A.check_text_jsonl(a["text"], TYPES, with_extra=True, id_fields=p.get("id_fields"))
            ).items()
        }
    probs |= {
        f"raw:{k}": v
        for k, v in A.failures(
            A.check_raw_files(a["raw"], TYPES, corpus_dir=r4b["corpus"], source_key=s)
        ).items()
    }
    assert not probs, json.dumps({k: v[:3] for k, v in probs.items()}, ensure_ascii=False, indent=1)


@pytest.mark.parametrize("s", SOURCES)
def test_r4b_origin_rules_provenance_ledger(r4b, s):
    """§12.1 채우기 규칙·문서 출처, §12.2 provenance(산출물 단위 유도), §12.5 장부 보존식 — 독립 오라클."""
    a = _arts(r4b, s)
    p = _params(a)
    ks = O.load_spec(TYPES)["kind_shape"]
    recs, docs = list(_recs(a).values()), _docs(a)
    probs = R.origin_parts_rule_problems(recs, p, ks, docs) + R.doc_origin_problems(
        list(docs.values()), p
    )
    want = {
        "qa": R.derive_provenance(recs, default=p.get("origin_method"), qa=True),
        "raw": "human",
    }
    if "text" in a:
        want["text"] = R.derive_provenance(
            list(docs.values()), default=p.get("origin_method"), qa=False
        )
    for k, w in want.items():
        got = G.manifest(a[k])["provenance_class"]
        if got != w:
            probs.append(f"{k}: provenance_class {got} ≠ {w}")
        probs += [f"{k}: {x}" for x in R.ledger_problems(V7.measures(a[k]).get("ingest.ledger"))]
    assert not probs, probs[:8]


@pytest.mark.parametrize("s", SOURCES)
def test_r4b_params_follow_sources_toml(r4b, s):
    """§12.3: sources.toml 원천 항목의 review·third_party_excerpt·register_only_subsets·split_index·origin_method 가 그대로 파라미터로."""
    a = _arts(r4b, s)
    p, st = _params(a), _st(s)
    for k in ("review", "third_party_excerpt", "register_only_subsets", "origin_method"):
        if k in st:
            assert p.get(k) == st[k], (k, p.get(k), st[k])
    if "split_index" in st:
        assert {k: p["split_index"].get(k) for k in st["split_index"] if k != "sha256"} == {
            k: v for k, v in st["split_index"].items() if k != "sha256"
        }  # 적지 않은 키(subset_column)는 기본값 null


@pytest.mark.parametrize("s", SOURCES)
def test_r4b_product_postcheck_clean(r4b, s):
    a = _arts(r4b, s)
    probs = {k: V7.postcheck(k, a[k], r4b["corpus"], a) for k in a}
    assert not any(probs.values()), {k: v[:4] for k, v in probs.items() if v}


# ═══════════════════ 2. 어댑터 표(회차 4b)의 칸마다 — 기대값 ═══════════════════
def _check_doc(d: dict, e: dict) -> list[str]:
    m = d["metadata"]
    p = []
    if "doc_kind" in e and m.get("doc_kind") != e["doc_kind"]:
        p.append(f"doc_kind {m.get('doc_kind')} ≠ {e['doc_kind']}")
    if "text" in e and d["text"] != e["text"]:
        p.append(f"text {d['text']!r} ≠ {e['text']!r}")
    for k, v in (e.get("src") or {}).items():
        got = m.get("src", {}).get(k)
        if (got.strip() if isinstance(got, str) else got) != v:
            p.append(f"src.{k} {got!r} ≠ {v!r}")
    if "exclude" in e and (m.get("triage") or {}).get("exclude_reason") != e["exclude"]:
        p.append(f"exclude_reason {(m.get('triage') or {}).get('exclude_reason')} ≠ {e['exclude']}")
    for k in ("doc_role", "third_party_document"):
        if k in e and m.get(k) != e[k]:
            p.append(f"{k} {m.get(k)!r} ≠ {e[k]!r}")
    return p


def _check_rec(r: dict, e: dict, src_split: str | None = None) -> list[str]:
    p, m, t = [], r["metadata"], r["triage"]
    pairs = [
        ("kind", r["kind"]),
        ("subset", m["subset"]),
        ("question", r["prompt"]["question"]),
        ("instruction", r["prompt"]["instruction"]),
        ("answer", r["answer"]["text"]),
        ("labels", r["answer"]["labels"]),
        ("doc_ref", r["doc_ref"]),
        ("group_id", r["group_id"]),
        ("exclude", t["exclude_reason"]),
        ("options", r["prompt"]["options"]),
        ("grades", r["answer"]["grades"]),
        ("label", r["answer"]["label"]),
        ("polarity", r["answer"]["polarity"]),
        ("split", m["src_split"]),
    ]
    for k, got in pairs:
        if k in e and got != e[k]:
            p.append(f"{k} {got!r} ≠ {e[k]!r}")
    if src_split is not None and "split" not in e and m["src_split"] != src_split:
        p.append(f"src_split {m['src_split']} ≠ {src_split}")
    if "flags" in e and set(t["flags"]) != e["flags"]:
        p.append(f"flags {t['flags']} ≠ {sorted(e['flags'])}")
    if "flags_has" in e and not e["flags_has"] <= set(t["flags"]):
        p.append(f"flags {t['flags']} ∌ {sorted(e['flags_has'])}")
    if "doc_ref_doc" in e and (r["doc_ref"] or {}).get("doc_id") != e["doc_ref_doc"]:
        p.append(f"doc_ref.doc_id {(r['doc_ref'] or {}).get('doc_id')} ≠ {e['doc_ref_doc']}")
    return p


@pytest.mark.parametrize("s", ("aihub_criminal", "aihub_admin", "aihub_019", "aihub_trustbench"))
def test_r4b_expected_records_docs_raw(r4b, s):
    probs = _expected_problems(_arts(r4b, s), MK.EXPECT[s])
    assert not probs, probs


def _expected_problems(a: dict[str, Path], e: dict) -> list[str]:
    recs, docs = _recs(a), _docs(a)
    rows = {x["path"]: x for x in V7.raw_rows(a["raw"])}
    probs = []
    for did, de in e.get("docs", {}).items():
        probs += [
            f"{did}: {x}" for x in (_check_doc(docs[did], de) if did in docs else ["문서 없음"])
        ]
    probs += [f"{did}: 있으면 안 되는 문서" for did in e.get("absent_docs", []) if did in docs]
    for rid, re_ in e["records"].items():
        probs += [
            f"{rid}: {x}"
            for x in (
                _check_rec(recs[rid], re_, e.get("src_split")) if rid in recs else ["기록 없음"]
            )
        ]
        if rid in recs and recs[rid]["metadata"]["src_item_id"] != rid.split(":", 2)[2]:
            probs.append(
                f"{rid}: src_item_id {recs[rid]['metadata']['src_item_id']} — 파일 줄기여야"
            )
    probs += [f"{rid}: 있으면 안 되는 기록" for rid in e.get("absent_records", []) if rid in recs]
    for path, xe in e.get("raw", {}).items():
        x = rows.get(path)
        if x is None:
            probs.append(f"raw {path}: 행 없음")
            continue
        if x["triage"].get("exclude_reason") != xe["exclude"]:
            probs.append(
                f"raw {path}: exclude_reason {x['triage'].get('exclude_reason')} ≠ {xe['exclude']}"
            )
        if "flag" in xe and xe["flag"] not in x["triage"].get("flags", []):
            probs.append(f"raw {path}: flags {x['triage'].get('flags')} ∌ {xe['flag']}")
        if "split" in xe and x["origin"].get("split") != xe["split"]:
            probs.append(f"raw {path}: origin.split {x['origin'].get('split')} ≠ {xe['split']}")
    return probs


# 제품 소스 사본을 옛 동작·틀린 해석으로 되돌려 돌리면 위 기대값 시험이 잡는가(시험이 「안 될 때 잡힘」을 보임)
SRC_MUTATIONS = [
    (
        "label 예외 없음(D2-0113 ① 전 — 글자 그대로 prompt_missing)",
        "aihub_019",
        "pmodel_ingest/qa.py",
        None,
        "def prompt_exempt(rec, excluded_docs=()):\n    return rec['kind'] == 'dialogue'\n",
    ),
    (
        "후보를 키 이름이 아니라 원천 JSON 순서로(D2-0083 ⑥ 위반)",
        "aihub_trustbench",
        "pmodel_ingest/adapters/trustbench.py",
        (
            "texts = [Q.text_or_none(cand.get(s)) for s in SLOTS]",
            "texts = [Q.text_or_none(v) for v in cand.values()]",
        ),
        None,
    ),
    (
        "CSV 행을 문장번호가 아니라 원천 순서로",
        "aihub_criminal",
        "pmodel_ingest/adapters/lawqa.py",
        ("key=lambda x: (int(x[1][ni]), x[0])", "key=lambda x: x[0]"),
        None,
    ),
]


@pytest.mark.parametrize(
    ("name", "s", "rel", "repl", "append"), SRC_MUTATIONS, ids=[m[0] for m in SRC_MUTATIONS]
)
def test_r4b_expected_catches_product_mutation(r4b, tmp_path, name, s, rel, repl, append):
    import ingest_v3_lib as V

    _arts(r4b, s)
    if append is not None:
        src = V.mutated_src_append(tmp_path, rel, append)
    else:
        src = V.mutated_src(tmp_path, rel, *repl)
        if src is None:
            pytest.skip(f"대상 문자열이 제품 소스에서 사라짐({rel}) — 음성 대조를 다시 지어야 함")
    out = tmp_path / "out"
    r = G.run_register(
        r4b["corpus"], out, tmp_path / "work", recipe=r4b["recipe"], src=src, extra=("--source", s)
    )
    if r.returncode != 0:
        probs = [f"실행 실패 {r.returncode}"]
    else:
        a = G.find_artifacts(out)
        probs = _expected_problems(
            {k: G.one(a, f"{STEM[s]}-{k}") for k in ("raw", "text", "qa") if f"{STEM[s]}-{k}" in a},
            MK.EXPECT[s],
        )
    print(f"제품 소스 음성[{name}] →", probs[:2])
    assert probs, f"{name}: 옛 동작으로 되돌려도 기대값 시험이 잡지 못함"


@pytest.mark.parametrize("s", ("aihub_criminal", "aihub_admin"))
def test_lawqa_same_bytes_dup_group(r4b, s):
    """같은 바이트 라벨은 지우지 않고 dup_group 으로 묶음 — 묶인 둘만 같은 값, 나머지는 null."""
    recs = _recs(_arts(r4b, s))
    groups = {}
    for rid, e in MK.EXPECT[s]["records"].items():
        groups.setdefault(e["dup"], set()).add(recs[rid]["triage"]["dup_group"])
    assert groups[None] == {None} and len(groups["A"]) == 1 and None not in groups["A"], groups


def test_lawqa_metadata_src_and_identity(r4b):
    """metadata.src = info 의 스칼라 전부 + label.originwordCnt·labelwordCnt, 원문 열쇠(이름이 Id 로 끝나는 키)가 qa_id_fields 로."""
    recs = _recs(_arts(r4b, "aihub_criminal"))
    src = recs["qa:aihub_criminal:HS_B_900001_QA_1"]["metadata"]["src"]
    want = {
        "lawClass": "02",
        "DocuType": "01",
        "lawId": "900001",
        "title": "가상법",
        "fullText": "N",
        "smClass": "",
        "sentenceType": "서술형",
        "originwordCnt": "12",
        "labelwordCnt": "7",
    }
    assert {k: src.get(k) for k in want} == want, src


def test_p019_label_exemption_d2_0113(r4b):
    """D2-0113 ①: 짝 판결 문서가 있고 제외되지 않은 label 기록은 질문·지시가 없어도 exclude 아님, 짝 문서가 empty_body 면 prompt_missing.
    (짝 XML 이 파싱되지 않으면 문서가 없어 prompt_missing + doc_ref_unresolved — 위 기대값 표)"""
    recs = _recs(_arts(r4b, "aihub_019"))
    ok = recs["qa:aihub_019:가상2020노1"]
    assert ok["prompt"]["question"] is None and ok["triage"]["exclude_reason"] is None
    assert "prompt_missing" not in ok["triage"]["flags"]
    assert recs["qa:aihub_019:가상2020가단2"]["triage"]["exclude_reason"] == "prompt_missing"


def test_p019_metadata_src_keeps_source_shape(r4b):
    """metadata.src = info 전부 + disposalform·disposalcontent + concerned·org·mentionedItems·assrs·facts·dcss·close(원천 모양 그대로)."""
    r = _recs(_arts(r4b, "aihub_019"))["qa:aihub_019:가상2020노1"]["metadata"]["src"]
    lab = json.loads(MK.p019_files()[f"{MK.P019}/가상2020노1.json"])
    want = {
        **lab["info"],
        "disposalform": "10",
        "disposalcontent": ["가상 주문이다."],
        **{
            k: lab[k]
            for k in ("concerned", "org", "mentionedItems", "assrs", "facts", "dcss", "close")
        },
    }
    assert {k: r.get(k) for k in want} == want, sorted(set(want) - set(r))


def test_trustbench_review_and_origin(r4b):
    """§12.3 첫 값: review = sources.toml {full, crowd, coverage}, origin_parts 없음 → 채우기 규칙상 llm_assisted, tpe [], provenance llm_assisted."""
    a = _arts(r4b, "aihub_trustbench")
    st = _st("aihub_trustbench")
    recs = list(_recs(a).values())
    assert {json.dumps(r["review"], ensure_ascii=False, sort_keys=True) for r in recs} == {
        json.dumps(st["review"], ensure_ascii=False, sort_keys=True)
    }
    assert all(r["metadata"]["third_party_excerpt"] == [] for r in recs)
    ok = [r for r in recs if r["triage"]["exclude_reason"] is None]
    assert ok and all(
        r["metadata"]["origin_parts"]["question"]
        == r["metadata"]["origin_parts"]["answer"]
        == "llm_assisted"
        for r in ok
    )
    assert G.manifest(a["qa"])["provenance_class"] == "llm_assisted"


def test_trustbench_register_only_csv(r4b):
    """register_only_subsets = [source_csv]: 원천 CSV 는 raw 에만 register_only, 기록·장부·measure 가 그것을 셈(「없음」 아님)."""
    a = _arts(r4b, "aihub_trustbench")
    m = V7.measures(a["qa"])
    assert (
        m["ingest.records_register_only_excluded"] is not None
        and m["ingest.records_register_only_excluded"] > 0
    ), m
    assert (
        m["ingest.ledger"]["records_excluded"].get("register_only")
        == m["ingest.records_register_only_excluded"]
    )
    assert not any(r["metadata"]["subset"] == "source_csv" for r in _recs(a).values())


def test_news_expected_and_third_party(r4b):
    """017: kind 대응(span·boolean·unanswerable), 지문 문서 id 꼴 <source>:<doc_id>:<context_id 문자열>, qa_context·third_party_document,
    기록 third_party_excerpt = [context](지문이 있는 기록), origin_parts.context = 원천 origin_method(human), qa_type 은 metadata.src 에."""
    a, e = _arts(r4b, "aihub_news_mrc"), MK.EXPECT["aihub_news_mrc"]
    docs = _docs(a)
    probs = [
        f"{did}: {x}"
        for did, de in e["docs"].items()
        for x in (_check_doc(docs[did], de) if did in docs else ["문서 없음"])
    ]
    by_qid = {str(r["metadata"]["src"].get("question_id")): r for r in _recs(a).values()}
    for key, re_ in e["records"].items():
        r = by_qid.get(key[1:])
        if r is None:
            probs.append(f"{key}: 기록 없음")
            continue
        probs += [
            f"{key}: {x}"
            for x in _check_rec(
                r, {k: v for k, v in re_.items() if k in ("kind", "label", "polarity", "split")}
            )
        ]
        if [s["text"] for s in r["answer"]["spans"]] != re_.get(
            "spans_text", [s["text"] for s in r["answer"]["spans"]]
        ):
            probs.append(f"{key}: spans {r['answer']['spans']}")
        if (
            "plausible_text" in re_
            and [s["text"] for s in r["answer"]["plausible_spans"]] != re_["plausible_text"]
        ):
            probs.append(f"{key}: plausible {r['answer']['plausible_spans']}")
        if "evidence_text" in re_ and [x["text"] for x in r["evidence"]] != re_["evidence_text"]:
            probs.append(f"{key}: evidence {r['evidence']}")
        if (r["doc_ref"] or {}).get("doc_id") != re_["doc"]:
            probs.append(f"{key}: doc_ref {r['doc_ref']}")
        if r["metadata"]["src"].get("qa_type") != re_["qa_type"]:
            probs.append(f"{key}: qa_type {r['metadata']['src'].get('qa_type')}")
        if (
            r["metadata"]["third_party_excerpt"] != ["context"]
            or r["metadata"]["origin_parts"]["context"] != "human"
        ):
            probs.append(
                f"{key}: tpe {r['metadata']['third_party_excerpt']} context {r['metadata']['origin_parts']['context']}"
            )
    assert not probs, probs


def test_news_split_from_index_and_sidecar(r4b):
    """§12.6: src_split 은 split_index(members.tsv — VL_ 파일도 Training 으로 적음)에서, raw 본문 sidecars 에 members.tsv 의 sha256."""
    import hashlib

    a = _arts(r4b, "aihub_news_mrc")
    assert {r["metadata"]["src_split"] for r in _recs(a).values()} == {"train"}
    rel = f"{MK.NEWS}/_intake/members.tsv"
    sha = hashlib.sha256((r4b["corpus"] / rel).read_bytes()).hexdigest()
    side = V7.resolved(a["raw"])["source_inventory"]["sidecars"]
    assert any(
        x.get("sha256") == sha and x.get("path", "").endswith("_intake/members.tsv") for x in side
    ), side


# ═══════════════════ 3. 제품 음성 대조 — 판 7 postcheck 가 새 어댑터 산출물에서 잡는가 ═══════════════════
def _copy(a: dict[str, Path], tmp: Path) -> dict[str, Path]:
    return {k: Path(shutil.copytree(v, tmp / k)) for k, v in a.items()}


def _rewrite_records(qa: Path, fn) -> None:
    recs = A.read_records(qa)
    fn(recs)
    for f in (qa / "records").iterdir():
        f.unlink()
    G.write_zst_lines(qa / "records" / "shard_000000.jsonl.zst", recs)


def _rewrite_docs(text: Path, fn) -> None:
    docs = A.read_documents(text)
    fn(docs)
    for f in (text / "documents").iterdir():
        f.unlink()
    G.write_zst_lines(text / "documents" / "shard_000000.jsonl.zst", docs)


def _rewrite_manifest(art: Path, fn) -> None:
    p = art / "manifest.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    fn(m)
    p.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


def _first_ok(recs):
    return next(r for r in recs if r["triage"]["exclude_reason"] is None)


BREAKS = [
    # (이름, 원천, 고칠 산출물, 고치는 함수, 기대 검사)
    (
        "news: 기록 third_party_excerpt 비움",
        "aihub_news_mrc",
        "qa",
        lambda a: _rewrite_records(
            a["qa"], lambda rs: _first_ok(rs)["metadata"].update(third_party_excerpt=[])
        ),
        "ingest.origin_parts_rule",
    ),
    (
        "trustbench: review 를 원천 값과 다르게",
        "aihub_trustbench",
        "qa",
        lambda a: _rewrite_records(
            a["qa"],
            lambda rs: _first_ok(rs).update(
                review={"level": "none", "by": "unknown", "coverage": []}
            ),
        ),
        "ingest.origin_parts_rule",
    ),
    (
        "019: qa provenance 를 llm_assisted 로",
        "aihub_019",
        "qa",
        lambda a: _rewrite_manifest(a["qa"], lambda m: m.update(provenance_class="llm_assisted")),
        "ingest.provenance_derivation",
    ),
    (
        "형사: 문서 하나의 origin_method 를 llm_assisted 로(→ mixed 여야)",
        "aihub_criminal",
        "text",
        lambda a: _rewrite_docs(
            a["text"], lambda ds: ds[0]["metadata"].update(origin_method="llm_assisted")
        ),
        "ingest.provenance_derivation",
    ),
    (
        "trustbench: raw 장부 files_read −1",
        "aihub_trustbench",
        "raw",
        lambda a: V7.set_measure(
            a["raw"], "ingest.ledger", lambda led: {**led, "files_read": led["files_read"] - 1}
        ),
        "ingest.ledger_closure",
    ),
    (
        "019: qa 장부 records_emitted +1",
        "aihub_019",
        "qa",
        lambda a: V7.set_measure(
            a["qa"],
            "ingest.ledger",
            lambda led: {**led, "records_emitted": led["records_emitted"] + 1},
        ),
        "ingest.ledger_closure",
    ),
    (
        "news: text 문항 없는 지문 수 +1",
        "aihub_news_mrc",
        "text",
        lambda a: V7.set_measure(
            a["text"], "ingest.embedded_contexts_without_items", lambda v: v + 1
        ),
        "ingest.embedded_context_recheck",
    ),
]


@pytest.mark.parametrize(("name", "s", "kind", "brk", "want"), BREAKS, ids=[b[0] for b in BREAKS])
def test_r4b_product_negative(r4b, tmp_path, name, s, kind, brk, want):
    a = _copy(_arts(r4b, s), tmp_path)
    brk(a)
    probs = V7.postcheck(kind, a[kind], r4b["corpus"], a)
    hit = [p for p in probs if p.startswith(want + ":")]
    print(f"제품 음성[{name}] →", hit[:1] or probs[:3])
    assert hit, probs[:6]
