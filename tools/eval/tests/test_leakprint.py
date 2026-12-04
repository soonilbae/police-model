# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 별칭(LS·LP·LF·PNR·PN)
"""eval leakprint(다섯 평가 몫 지문 목록 — docs/tools/eval.md §48·§50, 회차 EV-leak·EV-leak2) 구현자 자기 시험.

모든 재료는 합성(leak_support — 지어낸 글). 실제 평가 묶음 산출은 읽지 않는다(D2-0691·0692).
pbench 는 시험에서만 import 한다(사본이 출처와 같은 값을 내는지 대조 — 도구 코드는 pbench 를 import 하지 않음).
"""

from __future__ import annotations

import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
import zstandard

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools" / "eval" / "src"))
import leak_support as LS  # noqa: E402
from pmodel_eval import leakflow as LF  # noqa: E402
from pmodel_eval import leakprint as LP  # noqa: E402
from pmodel_eval import nearcopy  # noqa: E402

PB_SRC = REPO / "tools" / "pbench" / "src" / "pmodel_pbench"
EV_SRC = REPO / "tools" / "eval" / "src" / "pmodel_eval" / "nearcopy"


# ═══════════════ 공용 사본 = pbench 출처(소스 sha256 · 같은 값) ═══════════════


def _sources(path: Path, names: tuple[str, ...]) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    out: dict[str, str] = {}
    for n in ast.parse(text).body:
        if isinstance(n, ast.FunctionDef) and n.name in names:
            out[n.name] = "\n".join(lines[n.lineno - 1 : n.end_lineno])
        if (
            isinstance(n, ast.Assign)
            and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in names
        ):
            out[n.targets[0].id] = "\n".join(lines[n.lineno - 1 : n.end_lineno])
    return out


def _digest(src: dict[str, str]) -> str:
    return hashlib.sha256("\n\n".join(src[k] for k in sorted(src)).encode("utf-8")).hexdigest()


@pytest.mark.parametrize("mod", sorted(nearcopy.COPIED))
def test_copies_equal_pbench_source(mod):
    """사본 sha 대조 — 옮긴 상수 줄·함수 소스가 pbench 출처와 한 글자도 다르지 않음."""
    src, names = nearcopy.COPIED[mod]
    mine, theirs = _sources(EV_SRC / f"{mod}.py", names), _sources(PB_SRC / src, names)
    assert set(mine) == set(theirs) == set(names), (mod, set(names) - set(mine))
    assert _digest(mine) == _digest(theirs), f"{mod}: 사본이 pbench {src} 와 다름"


def test_neg_copy_change_is_caught():
    """음성 대조: 사본 한 글자를 바꾸면 sha 가 달라져 위 시험이 잡음."""
    src, names = nearcopy.COPIED["near"]
    mine = _sources(EV_SRC / "near.py", names)
    changed = dict(mine, compose=mine["compose"].replace("sorted(opts_norm)", "opts_norm"))
    assert changed["compose"] != mine["compose"]
    assert _digest(changed) != _digest(_sources(PB_SRC / src, names))


def _pbench():
    p = str(REPO / "tools" / "pbench" / "src")
    if p not in sys.path:
        sys.path.insert(0, p)
    import pmodel_pbench.near as PNR  # noqa: PLC0415
    import pmodel_pbench.norm as PN  # noqa: PLC0415

    return PNR, PN


def _nd():
    return LP.NearDup(LS.NEAR_DUP["short_min_words"], tuple(LS.NEAR_DUP["answer_token_vocab"]))


def test_open_row_equals_pbench_final_node():
    """열린 몫 줄 = pbench final 의 외부 문항 노드(build_node — 같은 원천의 틀 조각을 실제 글로 뗌)와 같은 길이·열쇠·밴드."""
    PNR, PN = _pbench()

    class ND:
        short_min_words = LS.NEAR_DUP["short_min_words"]
        answer_token_vocab = LS.NEAR_DUP["answer_token_vocab"]

    aff = {LS.SOURCE: (PN.norm(LS.HEAD), "")}
    affixes = LS.rules()["tmpl"]["affixes"]
    assert affixes == PNR.affix_hashes(aff)
    seen = {"stripped": 0, "short": 0}
    for it in LS.orig_items("t", 40):
        q, opts = it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]]
        node, how = PNR.build_node(
            0, PNR.Rec("ext", it["id"], LS.SOURCE, LS.SOURCE, q, opts), aff, ND(), True
        )
        row = LP.open_row("dev_299", it, affixes, _nd())
        assert row["len_norm"] == node.L
        assert row["exact_key"] == PNR.exact_key(node.text)
        assert row["bands"] == list(node.bands or [])
        seen["stripped"] += how == "stripped"
        seen["short"] += node.skip is not None
    assert seen["stripped"] > 0 and seen["short"] > 0, seen


def test_normalization_variants_same_fingerprint():
    """공백·문장부호·대소문자·보기 순서만 다른 문항 → 같은 지문(norm-1 · 정렬한 보기). 글자가 다르면 다른 지문(음성 대조)."""
    affixes = LS.rules()["tmpl"]["affixes"]
    a = LS.item("t", 1)
    b = json.loads(json.dumps(a))
    b["id"] = "other"
    b["prompt"]["question"] = (
        "  가상  사례 T-1에서, 갑의 가상 행위에 대한 설명으로   가장 적절한 것은 ? "
    )
    b["prompt"]["options"] = list(reversed(b["prompt"]["options"]))
    ra, rb = LP.open_row("dev_299", a, affixes, _nd()), LP.open_row("dev_299", b, affixes, _nd())
    assert (ra["exact_key"], ra["bands"], ra["len_norm"]) == (
        rb["exact_key"],
        rb["bands"],
        rb["len_norm"],
    )
    # 틀 머리가 붙은 것과 안 붙은 것도 같은 지문(색인의 틀 조각을 뗌)
    c = json.loads(json.dumps(a))
    c["prompt"]["question"] = LS.HEAD + c["prompt"]["question"]
    assert LP.open_row("dev_299", c, affixes, _nd())["exact_key"] == ra["exact_key"]
    # 음성 대조: 글자 하나가 다르면 다른 열쇠
    d = json.loads(json.dumps(a))
    d["prompt"]["question"] = d["prompt"]["question"].replace("갑", "을")
    assert LP.open_row("dev_299", d, affixes, _nd())["exact_key"] != ra["exact_key"]


# ═══════════════ 명령 끝에서 끝까지 ═══════════════


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("leak")
    out = tmp / "out"
    ni, tune, pool, qa = LS.inputs(out)
    p = LS.params(out, ni, [tune, pool], [qa])
    r, art, st = LS.run(tmp, out, p, "a")
    assert r.returncode == 0 and art is not None, (r.stderr, st)
    return tmp, out, p, art


def _rows(art: Path) -> list[dict]:
    out = []
    for f in sorted((art / "items").glob("shard_*.jsonl.zst")):
        data = zstandard.ZstdDecompressor().stream_reader(f.read_bytes()).read().decode("utf-8")
        out += [json.loads(x) for x in data.splitlines() if x]
    return out


def test_output_shape_and_counts(built):
    _tmp, _out, _p, art = built
    m = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    assert m["type"] == "eval_leak_fingerprints"
    head = json.loads((art / "list.json").read_text(encoding="utf-8"))
    assert head["rule"] == "leakprint-1b" and head["rules"] == LS.rules()
    assert head["near_dup"] == LS.NEAR_DUP, "near_dup = 색인 run 의 params.near_dup 그대로"
    assert {k: v["items"] for k, v in head["parts"].items()} == {
        "dev_299": 299,
        "frozen_dev_505": 505,
        "sealed_418": 418,
        "sealed_996": 996,
        "aux_1000": 1000,
    }
    rows = _rows(art)
    assert len(rows) == 3218 and all(set(r) == set(LP.ROW_FIELDS) for r in rows)
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    assert meas["eval.leakprint"]["list_parts"]["dev_299"] == {
        "items": 299,
        "expected": 299,
        "source_content_id": head["parts"]["dev_299"]["source_content_id"],
    }
    k = meas["eval.leakprint_keys"]["by_part"]
    assert k["dev_299"]["bands_empty"] == sum(1 for i in range(299) if i % 7 == 3)
    assert LF.postcheck(art, json.loads(json.dumps(_params_of(art))), _out) == []


def _params_of(art: Path) -> dict:
    return LF.M.read_resolved_config(art / "resolved_config.yaml")["body"]["params"]


def test_deterministic_same_bytes(built, tmp_path):
    """같은 입력 두 번(다른 출력 루트 — 캐시 없음) → 같은 content_id · 같은 바이트."""
    _tmp, out, p, art = built
    out2 = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out2)
    assert LS.params(out2, ni, [tune, pool], [qa]) == p, "합성 입력도 같은 content_id"
    r, art2, st = LS.run(tmp_path, out2, p, "b")
    assert r.returncode == 0 and art2 is not None, (r.stderr, st)
    m1 = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    m2 = json.loads((art2 / "manifest.json").read_text(encoding="utf-8"))
    assert m1["content_id"] == m2["content_id"]
    for rel in ("list.json", "items/shard_000000.jsonl.zst"):
        assert (art / rel).read_bytes() == (art2 / rel).read_bytes(), rel


def test_no_item_text_in_output(built):
    """산출 내용 파일(로그 밖) 바이트에 합성 문항 글·문항 id 가 없음 — 음성 대조로 한 글을 심으면 잡힘."""
    _tmp, _out, _p, art = built
    texts = {t for t in LS.fixture_texts() if len(t) >= 2} | {"가상"}
    ids = {it["id"] for tag, n in (("t", 299), ("p", 505)) for it in LS.open_items(tag, n)}

    def blob(d: Path) -> str:
        parts = []
        for f in sorted(d.rglob("*")):
            if f.is_dir() or f.relative_to(d).parts[0] == "logs":
                continue
            raw = f.read_bytes()
            if f.name.endswith(".zst"):
                raw = zstandard.ZstdDecompressor().stream_reader(raw).read()
            parts.append(raw.decode("utf-8"))
        return "\n".join(parts)

    b = blob(art)
    assert not [t for t in texts if t in b]
    assert not [i for i in ids if i in b]
    planted = b + json.dumps({"x": LS.item("t", 5)["prompt"]["question"]}, ensure_ascii=False)
    assert [t for t in texts if t in planted], "음성 대조: 심은 글을 찾아야 함"


def _fail_items(st: dict) -> list[tuple[str, str, str]]:
    return [(f["item"], f["error"], f["message"]) for f in st.get("failures") or []]


def test_open_part_missing_one_item_rejected(tmp_path):
    """열린 몫 하나에서 문항 하나를 뺌 → input_invalid(산출 없음). 음성 대조: 「> 0」 검사로는 통과해 버림."""
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out, tune_n=298)
    r, art, st = LS.run(tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "miss")
    assert r.returncode == 2 and art is None
    f = _fail_items(st)
    assert any(
        i == "inputs.leak_parts" and e == "input_invalid" and "몫 dev_299" in m for i, e, m in f
    ), f
    assert not any("fx_exam:" in m or "가상" in m for _i, _e, m in f), (
        "메시지에 문항 id·글이 없어야 함"
    )
    # 음성 대조: 「항목 수 > 0」 만 보는 검사는 이 입력을 통과시킴
    rows = [r for r in LS.open_items("t", 298)]
    assert len(rows) > 0
    in_refs = {"dev_299": [LP.open_ref(x["id"]) for x in rows]}
    out_rows = [{"part": "dev_299", "eval_ref": LP.open_ref(x["id"])} for x in rows]
    assert any("몫 dev_299" in m for m in LP.part_problems(in_refs, out_rows))


def test_sealed_part_drop_one_dup_one_rejected(tmp_path):
    """봉인 몫에서 하나 빼고 다른 하나를 중복(줄 수 418 그대로) → input_invalid. 음성 대조: 줄 수만 보는 검사면 통과."""
    out = tmp_path / "out"
    rows = LS.sealed_rows()
    held = [r for r in rows if r["suite"] == "final_heldout"]
    victim, twin = held[0], held[1]
    rows = [r for r in rows if r is not victim] + [dict(twin)]
    rows.sort(key=lambda r: (r["eval_ref"], r["suite"]))
    assert sum(1 for r in rows if r["suite"] == "final_heldout") == 418
    ni, tune, pool, qa = LS.inputs(out, rows=rows)
    r, art, st = LS.run(tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "dup")
    assert r.returncode == 2 and art is None
    f = _fail_items(st)
    hit = [m for i, e, m in f if i == "inputs.leak_parts" and "몫 sealed_418" in m]
    assert hit and "중복 2" in hit[0], f
    # 음성 대조: 줄 수만 보는 검사(= expected)는 통과
    assert sum(1 for r in rows if r["suite"] == "final_heldout") == LP.EXPECTED["sealed_418"]


def test_sealed_tier_dev_rejected(tmp_path):
    out = tmp_path / "out"
    ni = LS.near_index(out)
    qa = LS.qa_import(out, LS.base_records())
    ext = [LS.cid(qa)]
    tune = LS.dev_suite(
        out, "suite-tune-v0", LS.open_items("t", 299), tier="final_heldout", external=ext
    )
    pool = LS.dev_suite(out, "suite-tune-pool-v0", LS.open_items("p", 505), external=ext)
    r, art, st = LS.run(
        tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "sealed", precheck_only=True
    )
    assert r.returncode == 2 and art is None
    assert any(i == "inputs.dev_open" and e == "input_invalid" for i, e, _m in _fail_items(st))


def test_missing_dev_suite_rejected(tmp_path):
    out = tmp_path / "out"
    ni, tune, _pool, qa = LS.inputs(out)
    r, _art, st = LS.run(tmp_path, out, LS.params(out, ni, [tune], [qa]), "one", precheck_only=True)
    assert r.returncode == 2
    assert any(i == "leakprint.params_consistent" for i, _e, _m in _fail_items(st))


def test_rules_mismatch_rejected(tmp_path):
    """색인 규칙(밴드 수)이 사본 판과 다르면 시작 전 input_invalid."""
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out, rules_doc=LS.rules(bands=8))
    r, _art, st = LS.run(
        tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "rules", precheck_only=True
    )
    assert r.returncode == 2
    assert any(i == "inputs.near_rules_known" for i, _e, _m in _fail_items(st))


def test_limit_rejected(tmp_path):
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out)
    p = LS.params(out, ni, [tune, pool], [qa]) | {"limit": 10}
    r, _art, st = LS.run(tmp_path, out, p, "limit", precheck_only=True)
    assert r.returncode == 2
    assert any(i == "leakprint.params_consistent" for i, _e, _m in _fail_items(st))


# ═══════════════ 사후 검사 — 고친 사본에서 ═══════════════


def _tampered(built, tmp_path, fn) -> Path:
    _tmp, out, _p, art = built
    dst = tmp_path / "art"
    shutil.copytree(art, dst)
    fn(dst)
    return dst


def _rewrite_rows(d: Path, rows: list[dict]) -> None:
    f = d / "items" / "shard_000000.jsonl.zst"
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    f.write_bytes(zstandard.ZstdCompressor(level=3).compress(data.encode("utf-8")))


def test_text_field_rejected_by_leak_fields(built, tmp_path):
    """글 칸이 섞인 줄 → leak.fields 거부(음성 대조: 원본은 통과)."""
    assert not [p for p in LF.type_problems(built[3])[0] if p.startswith("leak.fields")]

    def add_text(d: Path) -> None:
        rows = _rows(d)
        rows[0]["question"] = "가상 글"
        _rewrite_rows(d, rows)

    probs = LF.type_problems(_tampered(built, tmp_path, add_text))[0]
    assert any(p.startswith("leak.fields") and "question" in p for p in probs), probs


def test_part_removed_fails_parts_complete(built, tmp_path):
    """몫 하나(목록 머리와 줄)를 빼면 leak.parts_complete 실패."""

    def drop(d: Path) -> None:
        head = json.loads((d / "list.json").read_text(encoding="utf-8"))
        del head["parts"]["aux_1000"]
        (d / "list.json").write_text(json.dumps(head), encoding="utf-8")
        _rewrite_rows(d, [r for r in _rows(d) if r["part"] != "aux_1000"])

    probs = LF.type_problems(_tampered(built, tmp_path, drop))[0]
    assert any(p.startswith("leak.parts_complete") for p in probs), probs


def test_rules_changed_fails_rules_same(built, tmp_path):
    _tmp, out, _p, art = built

    def bump(d: Path) -> None:
        head = json.loads((d / "list.json").read_text(encoding="utf-8"))
        head["rules"]["rows"] = 5
        (d / "list.json").write_text(json.dumps(head), encoding="utf-8")

    probs = LF.postcheck(_tampered(built, tmp_path, bump), _params_of(art), out)
    assert any(p.startswith("leak.rules_same") for p in probs), probs


def test_evaluate_identity_has_no_near_index():
    from pmodel_eval import checks as C  # noqa: PLC0415
    from pmodel_eval.params import EvalParams  # noqa: PLC0415

    assert "near_index" not in C.params_for_identity(EvalParams())
