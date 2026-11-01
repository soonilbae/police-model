# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""scripts/ops/eval_overlap 독립 시험(test-engineer) — ingest.md §19.5·§22.5 의 OV1·OV2.

OV1: 최종 보존 후보(`polqa_v1_heldout`) 적중의 겹친 가장 긴 연속 글자가 **하한(config holdout.eval_overlap_min_chars, 45)** 미만이면 멈추지 않고 셈만(끝 코드 0), 이상이면 멈춤 표시(끝 코드 3).
OV2: 출력에 평가 문항 글·학습 글이 없고, 승인된 목록(registry units) 밖 문항·`--sources` 밖 원천은 읽지 않으며, 같은 입력은 일꾼 수와 상관없이 같은 바이트.
합성 입력은 난수 한글(지어낸 것) — 실제 평가·학습 글을 쓰지 않는다. 기대값은 이 파일이 손으로 정한 길이(44·45)다.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import zstandard

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ops" / "eval_overlap" / "overlap.py"
FINAL = "polqa_v1_heldout"


def _python() -> str:
    """겹침 스크립트는 프로젝트 venv(pmodel_core 로 설정을 읽음)로 돈다."""
    return sys.executable


class Gen:
    """겹치지 않는 난수 한글 조각 생성기(같은 조각이 두 번 나오지 않게 시드·번호로 가름)."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)

    def text(self, n: int) -> str:
        return "".join(chr(self.rng.randrange(0xAC00, 0xAC00 + 11000)) for _ in range(n))


def zwrite(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        zstandard.ZstdCompressor().compress(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        )
    )


def build(
    tmp: Path,
    items: list[tuple[str, str, str, bool]],
    docs: dict[str, list[tuple[str, str]]],
    floor: str | None = "45",
) -> dict[str, Path]:
    """items = [(문항 id, 원천, 줄기 글, 승인된 목록에 듦)], docs = {원천 키: [(문서 id, 글)]}."""
    out, reg = tmp / "output", tmp / "registry"
    reg.mkdir(parents=True)
    (reg / "registry.json").write_text(
        json.dumps({"purpose": "study", "inputs": [{"role": "qa", "content_id": "c1"}]}),
        encoding="utf-8",
    )
    zwrite(
        reg / "units" / "shard_000000.jsonl.zst", [{"doc_id": i} for i, _s, _t, inn in items if inn]
    )
    ev = out / "ingest" / "ev-qa" / "abc123456789"
    zwrite(
        ev / "records" / "shard_000000.jsonl.zst",
        [
            {"id": i, "source": s, "prompt": {"question": t, "instruction": None}}
            for i, s, t, _ in items
        ],
    )
    params = tmp / "params.json"
    params.write_text(
        json.dumps(
            {"params": {"qa": [{"content_id": "c1", "path": "<output>/ingest/ev-qa/abc123456789"}]}}
        ),
        encoding="utf-8",
    )
    for n, (src, rows) in enumerate(docs.items()):
        d = out / "ingest" / f"{src}-text" / f"def12345678{n}"
        zwrite(d / "documents" / "shard_000000.jsonl.zst", [{"id": i, "text": t} for i, t in rows])
        st = out / "_runs" / "register" / src
        st.mkdir(parents=True)
        (st / "status.json").write_text(
            json.dumps({"state": "completed", "text": f"ingest/{src}-text/def12345678{n}"}),
            encoding="utf-8",
        )
    recipe = tmp / "recipe"
    (recipe / "config").mkdir(parents=True)
    if floor is not None:
        (recipe / "config" / "holdout.yaml").write_text(
            f"holdout:\n  eval_overlap_min_chars: {floor}\n", encoding="utf-8"
        )
    return {"registry": reg, "params": params, "output": out, "recipe": recipe}


def run(
    tmp: Path,
    p: dict[str, Path],
    name: str,
    *extra: str,
    sources: str = "na_src",
    workers: str = "2",
):
    outd = tmp / name
    r = subprocess.run(
        [
            _python(),
            "-I",
            str(SCRIPT),
            "--registry",
            str(p["registry"]),
            "--params",
            str(p["params"]),
            "--output-root",
            str(p["output"]),
            "--out",
            str(outd),
            "--sources",
            sources,
            "--recipe",
            str(p["recipe"]),
            "--workers",
            workers,
            *extra,
        ],
        capture_output=True,
        text=True,
        cwd=str(tmp),
    )
    return r, outd


def report(outd: Path) -> dict:
    return json.loads((outd / "overlap_report.json").read_text(encoding="utf-8"))


def scenario(
    tmp: Path,
    lcs_list: list[int],
    seed: int = 11,
    floor: str | None = "45",
    extra_items=(),
    extra_docs=None,
):
    """최종 보존 후보 문항 하나당 줄기 하나(길이 = 겹침 길이 — 줄기 전체가 학습 글에 들어 있어 최장 공통 글자 = 줄기 길이), 줄기를 담은 학습 글 하나.
    (창 방식의 적중은 표집 창 1/8 의 절반 이상이 글에 있어야 하므로 줄기의 일부만 겹치는 구성은 적중 여부가 우연에 기대 — 줄기 전체를 겹침으로 둔다.)"""
    g = Gen(seed)
    stems = [g.text(lcs) for lcs in lcs_list]
    items = [(f"qa:ev:{n}", FINAL, st, True) for n, st in enumerate(stems)] + list(extra_items)
    docs = {
        "na_src": [(f"na:{n}", g.text(25) + st + g.text(25)) for n, st in enumerate(stems)]
        + [("na:noise", g.text(200))]
    }
    docs.update(extra_docs or {})
    return build(tmp, items, docs, floor), stems


@pytest.mark.parametrize(("lcs", "stops"), [(44, False), (45, True), (46, True)])
def test_ov1_floor_is_forty_five_characters_not_bytes(tmp_path, lcs, stops):
    p, _ = scenario(tmp_path, [lcs])
    r, outd = run(tmp_path, p, "o")
    rep = report(outd)
    assert rep["min_chars"] == 45 and rep["final_max_lcs"] == lcs and rep["final_hit_items"] == 1, (
        rep
    )
    assert rep["stop"] is stops and r.returncode == (3 if stops else 0), r.stdout + r.stderr
    assert (rep["final"][0]["class"] == "template") is (not stops)


def test_ov1_the_longest_overlap_among_several_final_items_decides(tmp_path):
    p, _ = scenario(tmp_path, [30, 44, 40])
    r, outd = run(tmp_path, p, "o_no")
    rep = report(outd)
    assert (
        r.returncode == 0
        and rep["final_hit_items"] == 3
        and rep["final_max_lcs"] == 44
        and rep["stop"] is False
    ), rep
    p2, _ = scenario(tmp_path / "again", [30, 45, 40])
    r2, outd2 = run(tmp_path / "again", p2, "o_yes")
    assert (
        r2.returncode == 3
        and report(outd2)["final_max_lcs"] == 45
        and report(outd2)["stop"] is True
    )


def test_ov1_floor_comes_from_config_and_local_config_and_flag_override_it(tmp_path):
    p, _ = scenario(tmp_path, [44], floor="40")
    r, outd = run(tmp_path, p, "o40")
    assert r.returncode == 3 and report(outd)["min_chars"] == 40, (
        "config/holdout.yaml 의 값 40 을 읽어야 함(44 ≥ 40 → 멈춤)"
    )
    (p["recipe"] / "config.local.yaml").write_text(
        "holdout:\n  eval_overlap_min_chars: 60\n", encoding="utf-8"
    )
    r, outd = run(tmp_path, p, "o60")
    assert r.returncode == 0 and report(outd)["min_chars"] == 60, (
        "config.local.yaml 이 config/ 의 값을 덮음"
    )
    r, outd = run(tmp_path, p, "ofl", "--min-chars", "20")
    assert (
        r.returncode == 3
        and report(outd)["min_chars"] == 20
        and report(outd)["min_chars_source"] == "--min-chars"
    )
    p2, _ = scenario(tmp_path / "nocfg", [44], floor=None)
    r, outd = run(tmp_path / "nocfg", p2, "ox")
    assert r.returncode == 2 and not (outd / "overlap_report.json").exists(), (
        "설정에 하한 키가 없으면 코드 기본값으로 가지 않고 끝 코드 2 로 거부"
    )
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    assert (
        1 <= len(lines) <= 3
        and "Traceback" not in r.stdout + r.stderr
        and "eval_overlap_min_chars" in r.stdout + r.stderr
    ), r.stdout + r.stderr


def test_ov1_hits_in_non_final_sources_never_stop_the_run(tmp_path):
    g = Gen(5)
    stem = g.text(60)
    items = [
        ("qa:other:1", "bench_other", stem, True),
        ("qa:ev:1", FINAL, g.text(60), True),
    ]  # 최종 후보 문항은 학습 글과 안 겹침
    docs = {
        "na_src": [("na:1", g.text(20) + stem + g.text(20)), ("na:2", g.text(100))]
    }  # 다른 평가 원천 문항이 통째(60자)로 들어 있음
    p = build(tmp_path, items, docs)
    r, outd = run(tmp_path, p, "o")
    rep = report(outd)
    assert r.returncode == 0 and rep["stop"] is False and rep["final_hit_items"] == 0, (
        "최종 보존 후보가 아닌 원천의 적중으로는 멈추지 않음"
    )
    assert rep["eval_items"] == 2


def test_ov1_short_stem_uses_exact_containment(tmp_path):
    """줄기가 짧으면(정규화 100바이트 미만 — 한글 30자 = 90바이트) 창 방식이 아니라 통째 포함으로 적중, 최장 공통 = 줄기 길이."""
    g = Gen(3)
    stem = g.text(30)
    p = build(
        tmp_path,
        [("qa:ev:1", FINAL, stem, True)],
        {"na_src": [("na:1", g.text(10) + stem + g.text(10)), ("na:2", g.text(80))]},
    )
    r, outd = run(tmp_path, p, "o")
    rep = report(outd)
    assert (
        r.returncode == 0
        and rep["final_hit_items"] == 1
        and rep["final_max_lcs"] == 30
        and rep["stop"] is False
    )


def test_ov2_items_outside_the_approved_list_and_sources_outside_the_flag_are_not_read(tmp_path):
    g = Gen(9)
    stem_in, stem_out, stem_far = g.text(44), g.text(60), g.text(70)
    items = [
        ("qa:ev:in", FINAL, stem_in, True),
        ("qa:ev:out", FINAL, stem_out, False),
        ("qa:ev:far", FINAL, stem_far, True),
    ]  # 둘째는 목록(units) 밖
    docs = {
        "na_src": [
            ("na:1", g.text(10) + stem_in + g.text(10)),
            ("na:2", g.text(10) + stem_out + g.text(10)),
        ],  # 목록 밖 문항이 통째로 든 글도 있음
        "other_src": [("ot:1", g.text(10) + stem_far + g.text(10))],
    }  # --sources 밖 원천에 통째
    p = build(tmp_path, items, docs)
    r, outd = run(tmp_path, p, "o")
    rep = report(outd)
    assert (
        r.returncode == 0
        and rep["eval_items"] == 2
        and rep["final_hit_items"] == 1
        and rep["final_max_lcs"] == 44
    ), rep
    r2, outd2 = run(tmp_path, p, "o2", sources="na_src,other_src")
    assert r2.returncode == 3 and report(outd2)["final_max_lcs"] == 70, (
        "--sources 에 넣으면 그 원천의 통째 적중이 잡혀 멈춤(대조군)"
    )


def test_ov2_output_contains_no_question_or_corpus_text_and_is_deterministic_across_worker_counts(
    tmp_path,
):
    p, stems = scenario(tmp_path, [45, 50])
    g = Gen(11)
    corpus_chunks = []
    for st in stems:
        g.text(len(st))
        pre, post = (
            g.text(25),
            g.text(25),
        )  # scenario 와 같은 시드·순서로 같은 학습 글 조각을 다시 만듦
        corpus_chunks += [pre[:10], post[:10]]
    del g
    r1, o1 = run(tmp_path, p, "a", workers="1")
    r2, o2 = run(tmp_path, p, "b", workers="3")
    r3, o3 = run(tmp_path, p, "c", workers="3")
    assert r1.returncode == r2.returncode == r3.returncode == 3
    for name in ("overlap_report.json", "hits.jsonl", "REPORT.md"):
        b1, b2, b3 = (o1 / name).read_bytes(), (o2 / name).read_bytes(), (o3 / name).read_bytes()
        assert b1 == b2 == b3, f"{name}: 같은 입력은 일꾼 수·되풀이와 상관없이 같은 바이트"
        for st in stems:
            for piece in (st[:8], st[20:28], st[40:48]):
                assert piece.encode("utf-8") not in b1, f"{name} 에 문항 글이 있음"
        for piece in corpus_chunks:
            assert piece.encode("utf-8") not in b1, f"{name} 에 학습 글이 있음"
    for st in stems:
        assert st[:8] not in r1.stdout + r1.stderr, "표준 출력에 문항 글이 있음"


def test_ov2_missing_registry_is_an_input_error_with_code_two(tmp_path):
    p, _ = scenario(tmp_path, [44])
    shutil.rmtree(p["registry"])
    r, _outd = run(tmp_path, p, "o")
    assert r.returncode == 2, r.stdout + r.stderr


def test_ov1_negative_control_a_floor_that_is_ignored_breaks_the_decision(tmp_path):
    """음성 대조: 하한을 상수 0 으로 바꾼 사본은 44자 겹침에도 멈춘다 — 위 시험의 판정이 하한을 보고 있음."""
    mut = tmp_path / "ops" / "overlap.py"
    mut.parent.mkdir()
    t = SCRIPT.read_text(encoding="utf-8")
    old = "def min_chars_from(recipe_dir: Path, override: int | None) -> int:\n"
    if old not in t:
        pytest.skip("overlap.py 의 하한 함수가 바뀜 — 변이를 새로 지어야 함")
    mut.write_text(t.replace(old, old + "    return 0\n", 1), encoding="utf-8")
    p, _ = scenario(tmp_path, [44])
    outd = tmp_path / "om"
    r = subprocess.run(
        [
            _python(),
            "-I",
            str(mut),
            "--registry",
            str(p["registry"]),
            "--params",
            str(p["params"]),
            "--output-root",
            str(p["output"]),
            "--out",
            str(outd),
            "--sources",
            "na_src",
            "--recipe",
            str(p["recipe"]),
            "--workers",
            "2",
        ],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
    )
    assert r.returncode == 3, (
        "하한을 0 으로 해도 44자 겹침이 안 멈춤 — 시험이 하한을 보고 있지 않음"
    )
