# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력 증거, 한글 문장부호
"""ingest 재생성 회차(계약 판 6 + manifest 규칙 판 6) 독립 시험 ① — 계보·캐시 보고·단독 postcheck·measure (test-engineer).

계약 정본: docs/tools/ingest.md §2.2(같은 실행의 parents 는 정체성에)·§2.6·§11.7.1, docs/tools/spine.md 「규칙 판 6」.

- 계보: resolved_config 본문 parents_in_run(raw {}, text {raw}, qa {raw, text}) = manifest.parents(양방향). 같은 내용·다른 parent
  → 다른 content_id·자리·포인터(판 5 의 결함 — 같은 content_id 에 정착해 manifest.parents 가 옛 parent 를 가리킴 — 의 재현 경로).
  제품 음성: parents_in_run 을 {} 로 바꾼 사본은 commit 거부(「계보: … 정체성에 없다」). 판 5 산출물은 「규칙 판 5 로 만든 … (현재 판 7)」(판 7 에서 6 → 7).
- 완료 줄·status.json cached: 처음(모두 false·MISS_NONE) → 재실행(모두 true·FOUND_INDEX) → `_index` 삭제(FOUND_SCAN) → 은퇴 이동(MISS_RETIRED, 섞임).
- 단독 postcheck 「검사에 쓴 parent」 = manifest.parents 의 그 판(같은 이름 아래 판이 둘일 때). 제품 음성: 첫 판을 고르는 사본.
- measure: embedded_contexts_without_items(원천 JSON 에서 따로 센 값과 같음, text 쪽만, raw·qa 는 null), qa_offsets_by_method(손 도출 값·기록에서 다시 센 값).
"""

from __future__ import annotations

import json
import os
import shutil
from collections import Counter
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import ingest_v3_lib as V
import pytest
from pmodel_core import keyindex as KI
from pmodel_testing import artifacts as A

MK = L.te_module()
ADAPTERS = ("p115", "mrc016")
KINDS = ("raw", "text", "qa")
PIR_ROLES = {"raw": set(), "text": {"raw"}, "qa": {"raw", "text"}}
MEASURE_EWI = "ingest.embedded_contexts_without_items"


def _ok(r, what=""):
    assert r.returncode == 0, (
        f"{what} 종료코드 {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-1500:]}"
    )


def _parents(d: Path) -> dict[str, str]:
    return {p["role"]: p["content_id"] for p in G.manifest(d)["parents"]}


def _pir(d: Path) -> dict[str, str]:
    return V.read_resolved(d)[1]["parents_in_run"]


def _shards(d: Path) -> dict[str, str]:
    """manifest files[] 중 본문 샤드(resolved_config.yaml 제외) → sha256 — 「같은 내용」의 기준."""
    return {
        f["path"]: f["sha256"]
        for f in G.manifest(d)["files"]
        if f["path"] != "resolved_config.yaml"
    }


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("regen6")
    corpus = MK.build(base / "corpus", "main")
    procs = {a: L.run_qa(a, corpus, base / "out") for a in ADAPTERS}
    return {"base": base, "corpus": corpus, "out": base / "out", "procs": procs}


def _arts(runs, a):
    _ok(runs["procs"][a], a)
    return L.arts(runs["out"], a)


# ═══════════════════════ 1. 계보 = 정체성(규칙 판 6) ═══════════════════════
def lineage_problems(arts: dict[str, Path]) -> list[str]:
    """같은 실행의 산출물 묶음에서 parents_in_run ↔ manifest.parents ↔ 실제 같은 실행 산출물의 content_id 를 대조."""
    probs = []
    cid = {k: G.manifest(d)["content_id"] for k, d in arts.items()}
    for k, d in arts.items():
        pir, par = _pir(d), _parents(d)
        if set(pir) != PIR_ROLES[k]:
            probs.append(f"{k}: parents_in_run 역할 {sorted(pir)} ≠ {sorted(PIR_ROLES[k])}")
        probs += [
            f"{k}: parents_in_run {r} 가 manifest.parents 에 없음/다름"
            for r in pir
            if par.get(r) != pir[r]
        ]
        probs += [
            f"{k}: manifest.parents {r} 가 parents_in_run 에 없음/다름"
            for r in par
            if pir.get(r) != par[r]
        ]
        probs += [
            f"{k}: parent {r} 가 같은 실행의 {r} 가 아님" for r in pir if pir[r] != cid.get(r)
        ]
    return probs


@pytest.mark.parametrize("a", ADAPTERS)
def test_parents_in_run_equals_manifest_parents(runs, a):
    ar = _arts(runs, a)
    assert set(ar) == set(KINDS)
    probs = lineage_problems(ar)
    assert not probs, probs


def test_lineage_checker_catches_mismatch(runs, tmp_path):
    """검사 함수 대조군: qa 의 manifest.parents 에서 text 를 뺀 사본(manifest 만 고침) → 잡혀야 함."""
    ar = dict(_arts(runs, "mrc016"))
    qa = tmp_path / "qa"
    shutil.copytree(ar["qa"], qa)
    m = G.manifest(qa)
    m["parents"] = [p for p in m["parents"] if p["role"] != "text"]
    (qa / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    ar["qa"] = qa
    probs = lineage_problems(ar)
    print("계보 검사 대조군 →", probs)
    assert any("manifest.parents" in p or "parents_in_run text" in p for p in probs)


def build_two_versions(base: Path, mutate: list[tuple[str, str, str]] = ()) -> dict:
    """같은 출력 루트에 판이 둘: A = 제품 소스(사본)로, B = 레코드 없는 원천 파일을 하나 더하고 소스 digest 를 바꾼 사본으로
    (원천 바이트는 캐시 키에 없어 소스 digest 로 재생성을 일으킴). raw 는 행이 늘어 내용이 다른 새 판, text 는 문서 바이트가
    같고 parent 만 다름 — 판 5 라면 A 의 자리(같은 content_id)에 정착해 manifest.parents 가 옛 raw 를 가리켰을 경우.
    mutate = 두 실행 모두의 소스 사본에 적용할 (상대경로, 옛 문자열, 새 문자열) — 음성 대조용."""
    corpus = MK.build(base / "corpus", "main")
    out = base / "out"

    def src_copy(root: Path, comment: bool) -> Path:
        src = L.copy_src(root)
        for rel, old, new in mutate:
            f = src / rel
            t = f.read_text(encoding="utf-8")
            assert old in t, f"음성 대조 대상 문자열이 {rel} 에서 사라짐"
            f.write_text(t.replace(old, new, 1), encoding="utf-8")
        if comment:
            reg = src / "pmodel_ingest" / "register.py"
            reg.write_text(
                reg.read_text(encoding="utf-8") + "\n# te: 소스 digest 만 바꾸는 주석\n",
                encoding="utf-8",
            )
        return src

    _ok(L.run_qa("mrc016", corpus, out, src=src_copy(base / "RA", False)), "A")
    va = dict(L.arts(out, "mrc016"))
    (corpus / MK.M016_DIR / "VL_tableqa.json").write_text(
        json.dumps({"Dataset": {"name": "가상"}, "data": []}), encoding="utf-8"
    )
    rb = L.run_qa("mrc016", corpus, out, src=src_copy(base / "RB", True))
    _ok(rb, "B")
    allv = G.find_artifacts(out)
    vb = {k: next((d for d in allv[f"aihub-mrc016-{k}"] if d != va[k]), None) for k in KINDS}
    return {"base": base, "corpus": corpus, "out": out, "A": va, "B": vb, "proc_b": rb}


@pytest.fixture(scope="module")
def two_versions(tmp_path_factory):
    return build_two_versions(tmp_path_factory.mktemp("regen6_two"))


def two_versions_problems(tv: dict) -> list[str]:
    va, vb, out = tv["A"], tv["B"], tv["out"]
    cid_a = {k: G.manifest(va[k])["content_id"] for k in KINDS}
    # 준비 확인(시나리오 성립): B 의 raw 는 내용이 다르다
    raw_b = next(d for d in G.find_artifacts(out)["aihub-mrc016-raw"] if d != va["raw"])
    assert G.manifest(raw_b)["content_id"] != cid_a["raw"], (
        "(준비) 원천 파일을 더했는데 raw 내용이 같음"
    )
    missing = [k for k in ("text", "qa") if vb[k] is None]
    if missing:
        qa_b = vb["qa"] or va["qa"]
        return [
            f"B 의 {missing} 가 새 자리에 생기지 않음(A 의 자리에 정착) — 그 자리의 text manifest.parents.raw = "
            f"{_parents(va['text']).get('raw', '')[:23]}…, B 의 raw = {G.manifest(raw_b)['content_id'][:23]}…, "
            f"B qa 의 parents = { {r: c[:23] for r, c in _parents(qa_b).items()} }"
        ]
    cid_b = {k: G.manifest(vb[k])["content_id"] for k in KINDS}
    probs = []
    if _shards(va["text"]) != _shards(vb["text"]):
        probs.append("(준비) text 문서 바이트가 달라짐 — 「같은 내용·다른 parent」가 성립하지 않음")
    if cid_a["text"] == cid_b["text"]:
        probs.append("같은 문서·다른 parent 인데 text content_id 가 같음")
    want = {
        "A": ({"raw": cid_a["raw"]}, {"raw": cid_a["raw"], "text": cid_a["text"]}),
        "B": ({"raw": cid_b["raw"]}, {"raw": cid_b["raw"], "text": cid_b["text"]}),
    }
    for v, arts in (("A", va), ("B", vb)):
        if _parents(arts["text"]) != want[v][0] or _parents(arts["qa"]) != want[v][1]:
            probs.append(f"{v}: manifest.parents 가 자기 실행의 parent 가 아님")
        probs += [f"{v}: {p}" for p in lineage_problems(arts)]
    for k in KINDS:  # 포인터: B 의 키 → B 의 자리
        key = G.manifest(vb[k])["derivation_key"]
        ptr = json.loads(
            (out / "_index" / "by-key" / key.split(":")[-1]).read_text(encoding="utf-8")
        )
        if ptr["path"] != str(vb[k].relative_to(out)) or ptr["content_id"] != cid_b[k]:
            probs.append(f"{k}: B 키 포인터가 B 자리가 아님 {ptr}")
    if L.status(out, "mrc016")["cached"] != dict.fromkeys(KINDS, False):
        probs.append(
            f"B 실행의 cached {L.status(out, 'mrc016')['cached']} — 키가 모두 새것이라 모두 false 여야"
        )
    return probs


def test_same_content_different_parent_new_identity(two_versions):
    probs = two_versions_problems(two_versions)
    assert not probs, probs


def test_negative_rules5_behaviour_settles_on_old_parent(tmp_path):
    """제품 음성(판 5 동작 재현): parents_in_run 을 {} 로 적고 계보 검사(vendored lineage_problems)를 끈 사본 →
    B 의 text 가 A 의 자리에 정착해 parents 가 옛 raw 를 가리킴 — 위 시험이 그것을 잡아야 함."""
    tv = build_two_versions(
        tmp_path,
        mutate=[
            (
                "pmodel_ingest/register.py",
                '"parents_in_run": parents_in_run(parents),',
                '"parents_in_run": {},',
            ),
            (
                "pmodel_ingest/_vendor/manifest.py",
                "def lineage_problems(parents: Any, body: Mapping[str, Any]) -> list[str]:\n",
                "def lineage_problems(parents: Any, body: Mapping[str, Any]) -> list[str]:\n    return []\n",
            ),
        ],
    )
    probs = two_versions_problems(tv)
    print("제품 음성[판 5 동작] →", probs)
    assert probs


def test_negative_parents_in_run_empty_refused(tmp_path):
    """제품 음성: resolved_config 본문 parents_in_run 을 {} 로 적는 사본 → text commit 이 「계보」로 거부, text·qa manifest 없음."""
    src = V.mutated_src(
        tmp_path,
        "pmodel_ingest/register.py",
        '"parents_in_run": parents_in_run(parents),',
        '"parents_in_run": {},',
    )
    if src is None:
        pytest.skip("대상 문자열이 register.py 에서 사라짐 — 음성 대조를 다시 지어야 함")
    corpus = MK.build(tmp_path / "corpus", "main")
    out = tmp_path / "out"
    r = L.run_qa("mrc016", corpus, out, src=src)
    st = L.status(out, "mrc016")
    blob = r.stdout + r.stderr + json.dumps(st, ensure_ascii=False)
    print(
        "제품 음성[parents_in_run = {}] → 종료코드",
        r.returncode,
        "/",
        st.get("error_type"),
        "/",
        next((ln for ln in blob.splitlines() if "계보" in ln), "")[:220],
    )
    assert r.returncode != 0
    assert "계보" in blob and "정체성에 없다" in blob
    names = set(G.find_artifacts(out))
    assert "aihub-mrc016-text" not in names and "aihub-mrc016-qa" not in names, names


def _retired_rules5() -> Path | None:
    base = G.ROOT / "output" / "_retired" / "ingest"
    cands = []
    for rc in base.glob("*/*/resolved_config.yaml"):
        try:
            head = rc.read_text(encoding="utf-8").splitlines()[0]
        except (OSError, UnicodeDecodeError, IndexError):
            continue
        if "(manifest rules 5)" in head:
            d = rc.parent
            cands.append((sum(f.stat().st_size for f in d.rglob("*") if f.is_file()), str(d)))
    return Path(min(cands)[1]) if cands else None


def test_rules5_retired_artifact_rejected(tmp_path):
    """판 5 산출물(output/_retired 의 실제 것, 사본으로 읽기만) → 단독 postcheck·spine validate_manifest 모두
    「규칙 판 5 로 만든 … (현재 판 7)」(판 7 에서 6 → 7). output/ 은 git 제외라 없는 기계에서는 skip."""
    src = _retired_rules5()
    if src is None:
        pytest.skip("output/_retired/ingest 에 규칙 판 5 산출물이 없는 기계")
    dst = tmp_path / "ingest" / src.parent.name / src.name
    shutil.copytree(src, dst)
    (tmp_path / "corpus").mkdir()
    r = G.run_cli(
        ["postcheck", "--artifact", str(dst), "--corpus-dir", str(tmp_path / "corpus")],
        cwd=tmp_path,
    )
    out = r.stdout + r.stderr
    print(
        f"판 5 산출물 {src.relative_to(G.ROOT)} → 종료코드 {r.returncode}:",
        next((ln.strip() for ln in out.splitlines() if "규칙 판" in ln), "")[:160],
    )
    # 판 7(ingest.md §12.9 manifest.py 행 「MANIFEST_RULES_VERSION = 7」, spine.md R4): 현재 규칙 판 6 → 7
    assert r.returncode == 1 and "규칙 판 5 로 만든" in out and "(현재 판 7)" in out
    from pmodel_core import manifest as M

    probs = M.validate_manifest(G.manifest(dst), dst)
    assert any("규칙 판 5 로 만든" in p and "(현재 판 7)" in p for p in probs), probs


# ═══════════════════════ 2. 완료 줄·status.json cached ═══════════════════════
def completion(stdout: str, src: str) -> tuple[str, dict[str, tuple[str, str]]]:
    """(머리 — `완료 <원천>: ` 뒤 괄호 시간 앞, {역할: (자리, 이유)})."""
    lines = stdout.splitlines()
    i = next(n for n, ln in enumerate(lines) if ln.startswith(f"완료 {src}: "))
    head = lines[i][len(f"완료 {src}: ") :].rsplit(" (", 1)[0]
    roles = {}
    for ln in lines[i + 1 :]:
        if not ln.startswith("   ") or " = " not in ln:
            break
        k, rest = ln.strip().split(" = ", 1)
        where, why = rest.split(" — ", 1)
        roles[k] = (where, why)
    return head, roles


def cache_report_problems(
    r, out: Path, *, cached: dict[str, bool], why: dict[str, str]
) -> list[str]:
    src = MK.params("p115")["params"]["source"]
    st = L.status(out, "p115")
    head, roles = completion(r.stdout, src)
    n, reused = len(cached), sum(cached.values())
    want_head = (
        f"재사용 {reused}/{n}(새로 만든 것 없음)"
        if reused == n
        else f"새로 만듦 {n}/{n}(재사용 없음)"
        if reused == 0
        else f"재사용 {reused}/{n} · 새로 만듦 {n - reused}/{n}"
    )
    probs = [] if head == want_head else [f"머리 {head!r} ≠ {want_head!r}"]
    if st.get("cached") != cached:
        probs.append(f"status.json cached {st.get('cached')!r} ≠ {cached!r}")
    if set(roles) != set(cached):
        probs.append(f"완료 줄 역할 {sorted(roles)} ≠ {sorted(cached)}")
    for k, (where, reason) in roles.items():
        want = ("재사용: " if cached.get(k) else "") + why[k]
        if reason != want:
            probs.append(f"{k} 이유 {reason!r} ≠ {want!r}")
        if st.get(k) != where:
            probs.append(f"{k} 자리: 완료 줄 {where} ≠ status.json {st.get(k)}")
    return probs


def _cycle(tmp_path: Path, src: Path | None = None) -> list[tuple[str, list[str]]]:
    corpus = MK.build(tmp_path / "corpus", "main")
    out = tmp_path / "out"
    res = []

    def step(name, cached, why):
        r = L.run_qa("p115", corpus, out, src=src)
        _ok(r, name)
        res.append((name, cache_report_problems(r, out, cached=cached, why=why)))

    step("처음", dict.fromkeys(KINDS, False), dict.fromkeys(KINDS, KI.MISS_NONE))
    step("재실행", dict.fromkeys(KINDS, True), dict.fromkeys(KINDS, KI.FOUND_INDEX))
    shutil.rmtree(out / "_index")
    step("_index 삭제 뒤", dict.fromkeys(KINDS, True), dict.fromkeys(KINDS, KI.FOUND_SCAN))
    qa = L.arts(out, "p115")["qa"]
    dst = out / "_retired" / "ingest" / qa.parent.name / qa.name
    dst.parent.mkdir(parents=True)
    shutil.move(str(qa), dst)
    step(
        "qa 은퇴 이동 뒤",
        {"raw": True, "text": True, "qa": False},
        {"raw": KI.FOUND_INDEX, "text": KI.FOUND_INDEX, "qa": KI.MISS_RETIRED},
    )
    return res


def test_completion_line_and_cached_cycle(tmp_path):
    res = _cycle(tmp_path)
    bad = {n: p for n, p in res if p}
    assert not bad, json.dumps(bad, ensure_ascii=False, indent=1)


def test_negative_cached_empty_on_first_run(tmp_path):
    """제품 음성: 옛 동작(cached 에 재사용한 역할만 적음 — 처음 실행이면 {}) 사본 → 첫 단계에서 잡혀야 함."""
    src = V.mutated_src(
        tmp_path,
        "pmodel_ingest/cli.py",
        "cached = {k: bool(res.cached.get(k, False)) for k in roles}",
        "cached = {k: True for k in roles if res.cached.get(k)}",
    )
    if src is None:
        pytest.skip("대상 문자열이 cli.py 에서 사라짐 — 음성 대조를 다시 지어야 함")
    res = _cycle(tmp_path / "w", src=src)
    print("제품 음성[cached 빈 객체] →", [(n, p[:2]) for n, p in res if p])
    assert res[0][1], "처음 실행의 cached = {} 를 잡지 못함"


# ═══════════════════════ 3. 단독 postcheck 「검사에 쓴 parent」 ═══════════════════════
def used_parent_line(r) -> dict[str, str] | str:
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith("검사에 쓴 parent: ")]
    assert len(lines) == 1, f"「검사에 쓴 parent」 줄이 {len(lines)}개\n{r.stdout[-1200:]}"
    body = lines[0][len("검사에 쓴 parent: ") :]
    if " = " not in body:
        return body
    return dict(part.split(" = ", 1) for part in body.split("  "))


def parent_line_problems(two_versions, src: Path | None = None) -> list[str]:
    va, vb, corpus = two_versions["A"], two_versions["B"], two_versions["corpus"]
    probs = []
    for ver, arts in (("A", va), ("B", vb)):
        for k in ("text", "qa"):
            args = ["postcheck", "--artifact", str(arts[k]), "--corpus-dir", str(corpus)]
            site = (
                two_versions["base"] / "_offline_site"
            )  # run_cli 가 cwd 아래 만드는 소켓 차단 sitecustomize
            env = {"PYTHONPATH": os.pathsep.join([str(site), str(src)])} if src else None
            r = G.run_cli(args, cwd=two_versions["base"], env_extra=env)
            got = used_parent_line(r)
            want = {role: str(arts[role]) for role in PIR_ROLES[k]}
            if not isinstance(got, dict) or {x: str(Path(y).resolve()) for x, y in got.items()} != {
                x: str(Path(y).resolve()) for x, y in want.items()
            }:
                probs.append(f"{ver}.{k}: 검사에 쓴 parent {got} ≠ manifest.parents 의 판 {want}")
    return probs


def test_postcheck_names_parent_version(two_versions):
    """같은 이름 아래 raw·text 판이 둘 — 각 판의 단독 postcheck 가 자기 manifest.parents 의 판을 적는다. raw 는 「없음(…)」."""
    probs = parent_line_problems(two_versions)
    assert not probs, probs
    r = G.run_cli(
        [
            "postcheck",
            "--artifact",
            str(two_versions["B"]["raw"]),
            "--corpus-dir",
            str(two_versions["corpus"]),
        ],
        cwd=two_versions["base"],
    )
    assert used_parent_line(r) == "없음(raw_files 는 parent 가 없고 원천과 대조)", r.stdout[-600:]


def test_negative_postcheck_picks_first_version(two_versions, tmp_path):
    """제품 음성: parent 를 content_id 로 찾고도 같은 이름 아래 「첫 판」을 돌려주는 사본 → 어느 한 판에서 어긋남이 보여야 함."""
    src = V.mutated_src(
        tmp_path,
        "pmodel_ingest/checks.py",
        '        if m and m.get("content_id") == cid:\n            return p\n',
        '        if m and m.get("content_id") == cid:\n'
        '            return sorted(q for q in p.parent.iterdir() if (q / "manifest.json").is_file())[0]\n',
    )
    if src is None:
        pytest.skip("대상 문자열이 checks._find_parent 에서 사라짐 — 음성 대조를 다시 지어야 함")
    probs = parent_line_problems(two_versions, src=src)
    print("제품 음성[첫 판 고르기] →", probs)
    assert probs, "엉뚱한 판과 대조해도 「검사에 쓴 parent」 줄로 드러나지 않음"


# ═══════════════════════ 4. measure ═══════════════════════
def embedded_without_items_from_source(corpus: Path, adapter: str) -> int:
    """원천 JSON 을 직접 읽어 「문항이 하나도 없는 지문 단위」(016 = 문단, 출현 단위)를 센다. p115 는 QA 레코드 안 지문이 없어 0."""
    if adapter != "mrc016":
        return 0
    n = 0
    for f in sorted((corpus / MK.M016_DIR).glob("*.json")):
        for rec in json.loads(f.read_text(encoding="utf-8"))["data"]:
            n += sum(1 for p in rec["paragraphs"] if not p.get("qas"))
    return n


def measure_side_problems(arts: dict[str, Path], corpus: Path, adapter: str) -> list[str]:
    probs = []
    want = embedded_without_items_from_source(corpus, adapter)
    for k, d in arts.items():
        m = G.measures(d)
        if MEASURE_EWI not in m:
            probs.append(f"{k}: {MEASURE_EWI} 키 없음(null 과 다름)")
            continue
        v = m[MEASURE_EWI]
        if k == "text":
            if not (isinstance(v, int) and not isinstance(v, bool)) or v != want:
                probs.append(f"text: {MEASURE_EWI} = {v!r}, 원천에서 센 값 {want}")
        elif v is not None:
            probs.append(f"{k}: {MEASURE_EWI} = {v!r} — text 쪽 measure 라 null 이어야")
    return probs


@pytest.mark.parametrize("a", ADAPTERS)
def test_embedded_contexts_without_items_sides(runs, a):
    ar = _arts(runs, a)
    assert (
        embedded_without_items_from_source(runs["corpus"], "mrc016")
        == MK.EXPECT["mrc016"]["embedded_without_items"]
        == 2
    )
    probs = measure_side_problems(ar, runs["corpus"], a)
    assert not probs, probs


def test_negative_embedded_contexts_not_counted(tmp_path):
    """제품 음성: 문항 없는 문단을 세지 않는 사본 → text measure 0 ≠ 원천 2 로 잡힘. 제품 postcheck 가 이 값을 다시 세는지도 기록."""
    src = V.mutated_src(
        tmp_path,
        "pmodel_ingest/qaflow.py",
        'st["embedded_without_items"] += 1',
        'st["embedded_without_items"] += 0',
    )
    if src is None:
        pytest.skip("대상 문자열이 qaflow.py 에서 사라짐 — 음성 대조를 다시 지어야 함")
    corpus = MK.build(tmp_path / "corpus", "main")
    r = L.run_qa("mrc016", corpus, tmp_path / "out", src=src)
    print(
        f"제품 음성[지문 단위 안 셈] → 제품 실행 종료코드 {r.returncode}(0 이면 제품 postcheck 는 이 measure 를 다시 세지 않음)"
    )
    if r.returncode != 0:
        return  # 제품이 스스로 잡음 — 그것도 통과
    probs = measure_side_problems(L.arts(tmp_path / "out", "mrc016"), corpus, "mrc016")
    print("   독립 검사 →", probs)
    assert probs


def offsets_by_method_from_records(qa: Path) -> Counter:
    """기록에서 다시 센 「옮긴 방법별 오프셋 수」 — 오프셋이 있는 스팬(답·그럴듯한 오답) + 찾은 근거, 방법 = 기록의 offset_method."""
    c: Counter = Counter()
    for r in A.read_records(qa):
        n = sum(
            1
            for s in r["answer"]["spans"] + r["answer"]["plausible_spans"]
            if s.get("start") is not None
        )
        n += sum(1 for e in r["evidence"] if e.get("start") is not None)
        if n:
            c[r["metadata"]["offset_method"]] += n
    return c


OFFSETS_BY_METHOD = {  # 손 도출(make_synthetic_qa_te 주석): 016 searched = Q104·Q203 의 답, 나머지 스팬 11 + 근거 Q701 = mapped
    "mrc016": {"mapped": 12, "searched": 2},
    "p115": {
        "mapped": 0,
        "searched": 9,
    },  # 115 근거는 원천 오프셋이 없어 모두 다시 찾음(§4.5 ③), 찾은 근거 9
}


@pytest.mark.parametrize("a", ADAPTERS)
def test_qa_offsets_by_method_values(runs, a):
    """개명된 measure 의 값을 합만이 아니라 칸마다: 손 도출 값 = 제품 measure = 기록에서 다시 센 값. 두 칸 모두 키가 있음(0 도 적음)."""
    mq = G.measures(_arts(runs, a)["qa"])
    got = mq.get("ingest.qa_offsets_by_method")
    assert "ingest.qa_span_by_method" not in mq, "옛 이름이 남음"
    assert got == OFFSETS_BY_METHOD[a], got
    rec = offsets_by_method_from_records(_arts(runs, a)["qa"])
    assert {k: rec.get(k, 0) for k in got} == got, rec
