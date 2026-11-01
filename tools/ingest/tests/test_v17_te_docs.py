# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""DOC1(ingest.md §22.8·§22.10) 정적+대조 시험(test-engineer) — 다섯 도구 문서의 「입력·출력 양식」 절.

각 절에 ① 산출물 디렉터리 그림 ② 산출물 종류마다 예시 레코드 한 줄 ③ 검사 명령 ④ 표본 꼴 표 위치가 있고,
예시 한 줄의 **키가 실제 산출물의 키와 같다**(ingest 는 이 시험이 합성 원천을 실제로 돌려 얻은 산출물, pdf2md·hwp2md·pbench 는 types.toml 의 선언 모양, spine 은 stub 도구를 실제로 돌린 run 디렉터리·manifest),
문서의 검사 명령이 그 도구의 실제 인자(`--help`)와 맞는다. 예시가 짧게 잘렸어도(`…`) 최상위 키는 읽는다.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib

import ingest_golden_lib as G
import pytest
import v16_data as D
import v16_lib as X
from pmodel_testing import smoke

ROOT = G.ROOT
DOCS = ROOT / "docs" / "tools"
TYPES = ROOT / "packages" / "pmodel-core" / "src" / "pmodel_core" / "spec" / "types.toml"

SECTIONS = {
    "ingest": (DOCS / "ingest.md", r"^## 23\. 입력·출력 양식"),
    "pdf2md": (DOCS / "pdf2md.md", r"^## 입력·출력 양식"),
    "hwp2md": (DOCS / "hwp2md.md", r"^## 입력·출력 양식"),
    "pbench": (DOCS / "pbench.md", r"^## 입력·출력 양식"),
    "spine": (DOCS / "spine.md", r"^#### 5\.20\.1 입력·출력 양식"),
}


def section(doc: str) -> str:
    path, pat = SECTIONS[doc]
    t = path.read_text(encoding="utf-8")
    m = re.search(pat, t, re.M)
    assert m, f"{path.name}: 「입력·출력 양식」 절이 없음"
    rest = t[m.end() :]
    nxt = re.search(r"^#{2,4} ", rest, re.M) if doc == "spine" else re.search(r"^## ", rest, re.M)
    return t[m.start() : m.end() + (nxt.start() if nxt else len(rest))]


def json_blocks(sec: str) -> list[str]:
    return re.findall(r"```json\n(.*?)\n```", sec, re.S)


def top_keys(js: str) -> list[str]:
    """JSON(잘려도 됨) 한 덩이의 최상위 키 — 문자열·깊이를 따라 읽음."""
    ks, depth, i, n = [], 0, 0, len(js)
    while i < n:
        c = js[i]
        if c == '"':
            j = i + 1
            while j < n and js[j] != '"':
                j += 2 if js[j] == "\\" else 1
            k = j + 1
            while k < n and js[k] in " \n":
                k += 1
            if depth == 1 and k < n and js[k] == ":":
                ks.append(js[i + 1 : j])
            i = j + 1
            continue
        depth += c in "{[" and 1 or 0
        depth -= c in "}]" and 1 or 0
        i += 1
    return ks


def obj_keys(obj: str) -> tuple[set[str], set[str]]:
    """`{a, b?{…}, c[…]}` 꼴 글의 최상위 키 (전체, `?` 없는 필수)."""
    body, depth, cur, names = obj.strip()[1:-1], 0, "", []
    for ch in body:
        depth += ch in "{[(" and 1 or 0
        depth -= ch in "}])" and 1 or 0
        if ch == "," and depth == 0:
            names.append(cur.strip())
            cur = ""
        else:
            cur += ch
    names.append(cur.strip())
    keys = [m.group(0) for n in names if (m := re.match(r"[A-Za-z_][A-Za-z0-9_]*\??", n))]
    return {k.rstrip("?") for k in keys}, {k for k in keys if not k.endswith("?")}


def record_keys(type_name: str) -> tuple[set[str], set[str]]:
    """types.toml 의 `record` 문자열에서 최상위 키 (전체, 필수)."""
    return obj_keys(tomllib.loads(TYPES.read_text(encoding="utf-8"))["types"][type_name]["record"])


def registry_header_keys() -> set[str]:
    """types.toml 주석의 `registry.json = {version, purpose, …}` 의 최상위 키."""
    txt = TYPES.read_text(encoding="utf-8")
    start = txt.index("registry.json = {") + len("registry.json = ")
    depth = 0
    for end in range(start, len(txt)):
        depth += txt[end] == "{"
        depth -= txt[end] == "}"
        if depth == 0:
            break
    return obj_keys(txt[start : end + 1])[0]


# ═══════════════════ 형식(다섯 문서) ═══════════════════
@pytest.mark.parametrize("doc", list(SECTIONS))
def test_doc1_each_tool_doc_has_the_four_parts(doc):
    sec = section(doc)
    pic = (
        r"```\n[^`]*attempt_001" if doc == "spine" else r"```\n[^`]*manifest\.json"
    )  # spine 은 run 디렉터리 그림(산출물 디렉터리는 ③ 글과 manifest 예시)
    assert re.search(pic, sec), f"{doc}: 디렉터리 그림 코드 블록이 없음"
    assert "manifest.json" in sec
    assert json_blocks(sec), f"{doc}: 예시 레코드(```json)가 없음"
    assert "pmodel show" in sec, f"{doc}: 검사 명령 `pmodel show` 가 없음"
    if doc != "spine":
        assert re.search(rf"python -m pmodel_{doc} postcheck", sec), (
            f"{doc}: 단독 재검사 명령(`python -m pmodel_{doc} postcheck`)이 없음"
        )
        assert "표본" in sec.split("검사 명령", 1)[-1], f"{doc}: 표본 꼴 표 위치(④)가 없음"


def test_doc1_spine_readme_has_the_form_section_too():
    t = (ROOT / "packages" / "pmodel-core" / "README.md").read_text(encoding="utf-8")
    m = re.search(r"^## 입력·출력 양식", t, re.M)
    assert m, "packages/pmodel-core/README.md 에 「입력·출력 양식」 절이 없음"
    body = t[m.end() : m.end() + 2500]
    for word in ("attempt_NNN", "status.json", "manifest.json", "pmodel status", "spine.md"):
        assert word in body, (
            f"README 양식 절에 {word} 가 없음(예시는 spine.md §5.20.1 에 한 벌 — 그 자리를 가리켜야 함)"
        )
    assert "5.20.1" in (DOCS / "spine.md").read_text(encoding="utf-8")


def test_doc1_sample_shape_pointers_point_at_existing_places():
    assert "표본으로 먼저 돌리기" in (ROOT / "tools" / "ingest" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "운영자가 돌리는 법" in (DOCS / "pdf2md.md").read_text(encoding="utf-8")
    assert (ROOT / "tools" / "pbench" / "README.md").is_file()


# ═══════════════════ 예시 키 ↔ 실제 키 ═══════════════════
@pytest.fixture(scope="module")
def ingest_real(tmp_path_factory):
    base = tmp_path_factory.mktemp("doc1")
    recipe = X.make_recipe(base / "recipe")
    corpus = X.put(base / "corpus", D.build_civil(recipe))
    return X.ok(X.run(recipe, "aihub_civil", corpus, sample="files:1"))


def _real_keys(rows: list[dict]) -> set[str]:
    out = set(rows[0])
    assert all(set(x) == out for x in rows), "한 산출물 안에서 줄마다 키가 다름"
    return out


def test_doc1_ingest_examples_have_exactly_the_keys_of_real_records(ingest_real):
    blocks = json_blocks(section("ingest"))
    assert len(blocks) == 3
    want = [
        _real_keys(X.raw_rows(ingest_real)),
        _real_keys(X.docs(ingest_real)),
        _real_keys(X.recs(ingest_real)),
    ]
    for name, b, w in zip(("raw_files 행", "text 문서", "qa 기록"), blocks, want, strict=True):
        got = set(top_keys(b))
        assert got == w, (
            f"{name}: 문서 예시 키와 실제 키가 다름 — 문서에만 {sorted(got - w)}, 실제에만 {sorted(w - got)}"
        )


def test_doc1_ingest_documented_postcheck_command_runs_on_the_real_artifact(ingest_real):
    assert "postcheck --artifact output/ingest/" in section("ingest")
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_ingest",
            "postcheck",
            "--artifact",
            str(ingest_real.arts["qa"]),
            "--raw",
            str(ingest_real.arts["raw"]),
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(G.TOOL / "src")},
        cwd=str(ingest_real.out),
    )
    assert p.returncode == 0, p.stdout[-600:] + p.stderr[-300:]


@pytest.mark.parametrize("doc", ["pdf2md", "hwp2md"])
def test_doc1_md_docs_example_keys_are_declared_keys_and_include_the_required_ones(doc):
    declared, required = record_keys("md_docs")
    got = set(top_keys(json_blocks(section(doc))[0]))
    assert got <= declared | {"blocks", "line_ends"}, (
        f"{doc}: types.toml md_docs 에 없는 키 {sorted(got - declared)}"
    )
    assert required <= got, f"{doc}: 예시가 필수 키를 빠뜨림 {sorted(required - got)}"


def test_doc1_pbench_examples_match_the_declared_registry_shape():
    declared, required = record_keys("id_registry")
    blocks = json_blocks(section("pbench"))
    assert set(top_keys(blocks[1])) == declared == required, (
        "units 한 줄의 키가 선언 record 와 다름"
    )
    header = registry_header_keys()
    assert set(top_keys(blocks[0])) <= header, (
        f"registry.json 예시 키가 선언 밖: {sorted(set(top_keys(blocks[0])) - header)}"
    )


@pytest.fixture(scope="module")
def spine_real(tmp_path_factory):
    root = smoke.make_repo(tmp_path_factory.mktemp("doc1s"))
    res = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert res.rc == 0, str(res)
    return root


def test_doc1_spine_examples_have_the_keys_of_real_run_files(spine_real):
    plan, status, manifest, ledger = json_blocks(section("spine"))
    ad = smoke.attempts(spine_real, "make", "easy")[-1]
    real_plan = smoke.read_json(ad / "plan.json")
    real_status = smoke.read_json(smoke.run_dir(spine_real, "make", "easy") / "status.json")
    real_manifest = smoke.manifest(smoke.only_artifact(spine_real, "stub-a", "items-easy"))
    assert set(top_keys(plan)) <= set(real_plan), (
        f"plan.json 예시에만 있는 키 {sorted(set(top_keys(plan)) - set(real_plan))}"
    )
    assert {"stage", "run_id", "tool", "command", "run_key", "components"} <= set(top_keys(plan))
    assert set(top_keys(status)) <= set(real_status) and {
        "state",
        "exit_code",
        "error_type",
    } <= set(top_keys(status)), sorted(set(top_keys(status)) - set(real_status))
    assert set(top_keys(manifest)) <= set(real_manifest) and {
        "content_id",
        "derivation_key",
        "files",
    } <= set(top_keys(manifest)), sorted(set(top_keys(manifest)) - set(real_manifest))
    assert {"id", "kind", "decision", "ts"} <= set(top_keys(ledger)), "장부 예시에 필수 키가 없음"


# ═══════════════════ 검사 명령 ↔ 실제 인자 ═══════════════════
@pytest.mark.parametrize("tool", ["ingest", "pdf2md", "hwp2md", "pbench"])
def test_doc1_documented_postcheck_flags_exist_in_the_tool_help(tool):
    sec = section(tool)
    line = next(ln for ln in sec.splitlines() if f"python -m pmodel_{tool} postcheck" in ln)
    flags = re.findall(r"(--[a-z][a-z-]*)", line.split("postcheck", 1)[1].split("#", 1)[0])
    p = subprocess.run(
        [sys.executable, "-m", f"pmodel_{tool}", "postcheck", "--help"],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "tools" / tool / "src")},
        cwd="/tmp",
    )
    assert p.returncode == 0, p.stderr[-300:]
    for f in flags:
        assert f in p.stdout, f"{tool}: 문서의 검사 명령 인자 {f} 가 `postcheck --help` 에 없음"
    if tool == "pbench":
        assert "artifact" in p.stdout


def test_doc1_pmodel_show_accepts_an_artifact_target(spine_real):
    res = smoke.pmodel(spine_real, "show", "stub-a/items-easy", "--json")
    assert res.rc == 0, str(res)


def test_doc1_negative_control_a_doc_example_with_a_wrong_key_would_be_caught(ingest_real):
    """음성 대조: 예시의 키 하나를 바꾸면 같은 대조가 실패한다."""
    b = json_blocks(section("ingest"))[2].replace('"group_id"', '"group_key"', 1)
    assert set(top_keys(b)) != _real_keys(X.recs(ingest_real))


def test_doc1_negative_control_declared_shape_comparison_catches_a_wrong_pbench_key():
    declared, _ = record_keys("id_registry")
    wrong = json_blocks(section("pbench"))[1].replace('"unit_id"', '"unit_idx"', 1)
    assert set(top_keys(wrong)) != declared
