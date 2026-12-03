"""mix §46·47의 합성 입력과 산출을 공개 경계에서 대조한다."""

import copy
import json
import shutil
import subprocess
import tarfile
from collections import Counter

import blend_fixture as BF
import pytest
import rel_fixture as RF
from pmodel_mix import blendmix
from pmodel_mix.shards import read_jsonl_zst, write_jsonl_zst


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return RF.World(tmp_path_factory.mktemp("blend"))


def execute(world, tmp_path, params):
    rc, status, err = BF.run_blend(world, tmp_path, params)
    assert rc == 0, (status, err)
    return world.out / status["binidx"]


@pytest.fixture(scope="module")
def product(world, tmp_path_factory):
    relevance = copy.deepcopy(RF.RELEVANCE)
    relevance["rules"].insert(
        0,
        {
            "source": "precedent",
            "when": {"metadata.src.사건종류명": ["형 사"], "metadata.src.법원명": ["대법원"]},
            "class": "core_law",
        },
    )
    views = RF.rel_views(relevance=relevance, xdup=RF.XDUP)
    return execute(world, tmp_path_factory.mktemp("run"), RF.rel_params(world, views))


def test_join_and_first_matching_rule(product):
    rows = list(read_jsonl_zst(product / "docs.jsonl.zst"))
    kept = {r["doc_id"] for r in rows if r["source"] == "aihub_115"}
    assert kept == {f"aihub_115:{n:04d}" for n in (2, 3, 4, 5, 6)}
    counts = Counter((r["doc_id"], r["relevance_class"]) for r in rows)
    assert counts["precedent:0100", "core_law"] == 2
    assert counts["precedent:0107", "criminal"] == 2
    measures = json.loads((product / "measures.json").read_bytes())
    source = measures["mix.cross_dup"]["sources"]["aihub_115"]
    assert source["kept_mismatch"] == {"case_number": 1, "date": 1, "date_unread": 1}
    assert source["no_keeper"] == 1


@pytest.mark.parametrize("check", ["mix.relevance_recount", "mix.cross_dup_recount"])
def test_recount_from_original(world, product, tmp_path, check):
    assert blendmix.postcheck(product, out=world.out) == []
    altered = tmp_path / "복사본"
    shutil.copytree(product, altered)
    ledger = altered / "docs.jsonl.zst"
    rows = list(read_jsonl_zst(ledger))
    row = next(r for r in rows if r["doc_id"] == "aihub_115:0002")
    if check == "mix.relevance_recount":
        row["relevance_class"] = "indirect"
    else:
        row["doc_id"] = "aihub_115:0000"
    write_jsonl_zst(ledger, rows)
    assert check in dict(blendmix.postcheck(altered, out=world.out))


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"aqa": 0.25}, "param_invalid"),
        ({"closed_book": True, "aqa": 0.99}, "share_unmet"),
        ({"groups": {"번호": {"forms": ["없는꼴"], "max_share": 0.1}}}, "param_invalid"),
        ({"xdup": {"keeper": "누락", "sources": ["aihub_115"]}}, "input_invalid"),
    ],
)
def test_rejected_without_output(world, tmp_path, options, code):
    views = RF.rel_views(**options)
    manifests = set(world.out.rglob("manifest.json"))
    rc, status, _ = BF.run_blend(world, tmp_path, RF.rel_params(world, views))
    assert set(world.out.rglob("manifest.json")) == manifests
    assert rc != 0
    assert status["error_type"] == code
    if code == "share_unmet":
        diagnostic = next(f["message"] for f in status["failures"] if "aqa-1" in f["message"])
        assert all(word in diagnostic for word in ("실현", "토큰", "풀", "상한"))
    assert "binidx" not in status


@pytest.fixture(scope="module")
def qa_product(world, tmp_path_factory):
    views = RF.rel_views(closed_book=True, aqa=0.01, groups=RF.GROUPS)
    return execute(world, tmp_path_factory.mktemp("qa"), RF.rel_params(world, views))


def test_anneal_and_group_measures(qa_product):
    product = qa_product
    measures = json.loads((product / "measures.json").read_bytes())
    anneal = measures["mix.qa_anneal"]
    assert anneal["rule"] == "aqa-1"
    assert anneal["target"] == 0.01
    tolerance = RF.rel_views()["cfg_mix"]["share_tolerance"]["share_abs"]
    assert abs(anneal["realized"] - anneal["target"]) <= tolerance
    assert anneal["qa_tokens"] > 0
    assert anneal["realized"] == pytest.approx(anneal["qa_tokens"] / anneal["phase_tokens"])
    group = measures["mix.qa_form_groups"]["article_ref"]
    assert 0 <= group["realized_share"] <= group["max_share"] == 0.1
    rows = [r for r in read_jsonl_zst(product / "docs.jsonl.zst") if r["phase"] == "anneal"]
    assert anneal["qa_tokens"] == sum(r["qa_tokens"] for r in rows)
    assert anneal["phase_tokens"] == sum(r["tokens"] for r in rows)
    assert measures["mix.shares"]["qa_per_1k.anneal"]["kind"] == "replaced"
    totals, grouped = Counter(), Counter()
    for item in read_jsonl_zst(product / "qa_items.jsonl.zst"):
        totals[item["source"]] += item["count"]
        if item["form"] in {"article_number", "article_title"}:
            grouped[item["source"]] += item["count"]
    assert sum(grouped.values()) > 0
    assert all(10 * grouped[source] <= total for source, total in totals.items())


@pytest.mark.parametrize(
    ("change", "check"),
    [
        ("tokens", "mix.qa_anneal_share"),
        ("form", "mix.qa_form_group_caps"),
        ("count", "mix.qa_form_group_caps"),
    ],
)
def test_qa_ledger_tampering(world, qa_product, tmp_path, change, check):
    assert blendmix.postcheck(qa_product, out=world.out) == []
    altered = tmp_path / "복사본"
    shutil.copytree(qa_product, altered)
    if check == "mix.qa_anneal_share":
        ledger = altered / "docs.jsonl.zst"
        rows = list(read_jsonl_zst(ledger))
        for row in rows:
            if row["phase"] == "anneal":
                row["qa_tokens"] = row["tokens"]
    else:
        ledger = altered / "qa_items.jsonl.zst"
        rows = list(read_jsonl_zst(ledger))
        if change == "count":
            next(r for r in rows if r["form"] == "article_number")["count"] += 1000
        else:
            for row in rows:
                row["form"] = "article_number"
                row["cats"] = ["form.article_number", "group.article_ref"]
    write_jsonl_zst(ledger, rows)
    assert check in dict(blendmix.postcheck(altered, out=world.out))


@pytest.mark.parametrize("closed_book", [False, True])
def test_legacy_bytes(tmp_path, monkeypatch, closed_book):
    world = BF.World(tmp_path / "현재")
    old = copy.copy(world)
    old.out = tmp_path / "이전"
    shutil.copytree(world.out, old.out)
    archive = tmp_path / "기준.tar"
    subprocess.run(
        ["git", "archive", "-o", str(archive), "4aa3d37", "tools/mix/src", "tools/mix/tool.toml"],
        cwd=BF.X.REPO,
        check=True,
    )
    with tarfile.open(archive) as snapshot:
        snapshot.extractall(tmp_path, filter="data")
    params = world.params(BF.config_views({"cpt.closed_book_qa": closed_book}))
    with monkeypatch.context() as historical:
        historical.setattr(BF.X, "MIX_SRC", tmp_path / "tools/mix/src")
        expected = execute(old, tmp_path / "기준실행", params)
    actual = execute(world, tmp_path / "현재실행", params)
    for name in (
        "data/main.bin",
        "data/main.idx",
        "data/anneal.bin",
        "data/anneal.idx",
        "docs.jsonl.zst",
        "qa_items.jsonl.zst",
        "exposure.jsonl.zst",
        "blend.json",
        "resolved_config.yaml",
    ):
        assert (actual / name).read_bytes() == (expected / name).read_bytes(), name
    metrics = [json.loads((p / "measures.json").read_bytes()) for p in (expected, actual)]
    for m in metrics:
        for key in ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full"):
            m.pop(key, None)
    # 조율자 결정 Q-rel2-1 (a)(D2-0964 예정 · mix.md §48.3): 소유 접두에 cpt.relevance_pilot 을 더해 설정 읽기 보고 칸만 늚 —
    # mix.config_reads 는 빼고 「차이 = 새 소유 잎 수(read +48 · elsewhere +3, 실측 89→137 · 2→5)」를 단언
    before, after = (m.pop("mix.config_reads") for m in metrics)  # 조율자 결정 Q-rel2-1 (a)
    assert after == {**before, "read": before["read"] + 48, "elsewhere": before["elsewhere"] + 3}  # 조율자 결정 Q-rel2-1 (a)
    assert metrics[0] == metrics[1]
    for field in ("contract_version", "params_hash"):
        manifests = [json.loads((p / "manifest.json").read_bytes()) for p in (expected, actual)]
        assert manifests[0][field] == manifests[1][field]


@pytest.mark.parametrize("mode", ["unassigned", "conflict"])
def test_relevance_errors(world, tmp_path, mode):
    rel = copy.deepcopy(RF.RELEVANCE)
    if mode == "unassigned":
        del rel["source_default"]["law"]
    views = RF.rel_views(relevance=rel)
    params = RF.rel_params(world, views)
    if mode == "conflict":
        params["epochs_max"] = {"law": 2}
        params["cfg_cpt"]["epochs_max"] = {"law": 2}
    rc, status, _ = BF.run_blend(world, tmp_path, params)
    assert rc != 0
    assert status["error_type"] == (
        "source_unassigned" if mode == "unassigned" else "param_invalid"
    )


def test_recount_disabled_control(world, product, tmp_path, monkeypatch):
    ledger = tmp_path / "복사본"
    shutil.copytree(product, ledger)
    path = ledger / "docs.jsonl.zst"
    rows = list(read_jsonl_zst(path))
    rows[0]["relevance_class"] = (
        "indirect" if rows[0]["relevance_class"] != "indirect" else "criminal"
    )
    write_jsonl_zst(path, rows)
    postcheck = blendmix.postcheck

    def verify():
        assert "mix.relevance_recount" in dict(blendmix.postcheck(ledger, out=world.out))

    verify()
    monkeypatch.setattr(
        blendmix,
        "postcheck",
        lambda *a, **kw: [
            issue for issue in postcheck(*a, **kw) if issue[0] != "mix.relevance_recount"
        ],
    )
    with pytest.raises(AssertionError, match="mix.relevance_recount"):
        verify()


def test_unknown_class_recount(world, product, tmp_path):
    altered = tmp_path / "복사본"
    shutil.copytree(product, altered)
    path = altered / "docs.jsonl.zst"
    rows = list(read_jsonl_zst(path))
    rows[0]["relevance_class"] = "없는등급"
    write_jsonl_zst(path, rows)
    assert "mix.relevance_recount" in dict(blendmix.postcheck(altered, out=world.out))


def test_class_sampling_and_zero_epochs(world, tmp_path):
    rel = copy.deepcopy(RF.RELEVANCE)
    rel["lists"]["court"] = {"names": ["대 법"], "suffixes": ["원", "관"]}
    rel["rules"].insert(
        0,
        {
            "source": "precedent",
            "when": {"metadata.src.법원명": {"list": "court"}},
            "class": "core_law",
        },
    )
    rel["rules"].insert(
        0,
        {
            "source": "precedent",
            "when": {"metadata.src.사건종류명": ["민사"]},
            "class": "excluded",
        },
    )
    views = RF.rel_views(relevance=rel, doc_sample_share=0.2)
    product = execute(world, tmp_path, RF.rel_params(world, views))
    rows = list(read_jsonl_zst(product / "docs.jsonl.zst"))
    counts = Counter(
        r["doc_id"]
        for r in rows
        if r["source"] == "precedent" and r["relevance_class"] == "core_law"
    )
    assert counts == {f"precedent:{n:04d}": 2 for n in (100, 101, 102, 105)}
    assert not {"precedent:0103", "precedent:0104"}.intersection(r["doc_id"] for r in rows)


def test_relevance_with_shared_config(world, tmp_path):
    """일반 blend와 관련성 blend가 같은 설정 보기를 받는 배선을 재현한다."""
    views = RF.rel_views(relevance=RF.RELEVANCE)
    common = BF.config_views()["cfg_cpt"]
    for key in ("epochs_max", "epochs_group"):
        views["cfg_cpt"][key] = common[key]
    params = RF.rel_params(world, views)
    assert "epochs_max" not in params and "epochs_group" not in params
    execute(world, tmp_path, params)
