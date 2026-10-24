# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLR2004, T201, PLC0415 — 한글 문자열은 의도, 기대 수치는 계약 문서에서 센 값, print 는 알림
"""계약 문서 ↔ 기계 선언 대조(test-engineer, 계약 판 1). 제품 없이 돈다(도구 모양 시험만 구현 뒤 통과).

정본 갈래(hwp2md.md 머리): tool.toml·types.toml 이 기계 정본, docs/tools/hwp2md.md 는 문안. 어긋나면 둘 중 하나가 틀린 것 —
시험이 실패하면 고치지 않고 contract-designer 에게 보고한다.
"""

from __future__ import annotations

import re
import subprocess

import hwp2md_te_lib as L
import pytest

DOC = L.CONTRACT_MD.read_text(encoding="utf-8")
TOOL = L.tool_doc()


def _section(head: str) -> str:
    i = DOC.index(head)
    j = DOC.find("\n## ", i + len(head))
    return DOC[i : j if j != -1 else None]


def _first_col_names(sec: str) -> list[str]:
    """표 첫 칸의 `이름` 들(머리 줄·구분 줄 제외)."""
    out = []
    for line in sec.splitlines():
        m = re.match(r"^\| `([^`]+)`", line)
        if m:
            out.append(m.group(1))
    return out


def test_precheck_items_doc_equals_tool_toml():
    doc = _first_col_names(_section("## 7. 시작 전 검사"))
    assert doc == TOOL["precheck"]["items"], "hwp2md.md §7 표 ≠ tool.toml [precheck].items"
    assert len(doc) == 24


def test_precheck_error_names_declared():
    sec = _section("## 7. 시작 전 검사")
    used = set()
    for line in sec.splitlines():
        if line.startswith("| `"):
            used |= set(re.findall(r"`([a-z_]+)`", line.rsplit("|", 2)[-2]))
    missing = sorted(used - set(TOOL["errors"]))
    assert not missing, f"§7 의 실패 오류가 [errors] 에 없음: {missing}"


def test_postcheck_doc_equals_tool_toml_and_covers_types():
    post = TOOL["produces"][0]["postcheck"]
    spec = L.md_docs_spec()
    types_names = [*spec["checks"], *spec["requires"]]
    assert post[: len(types_names)] == types_names, (
        "postcheck 머리 = types.toml md_docs checks ∪ requires(순서 그대로)"
    )
    sec = _section("## 8. 사후 검사")
    listed = re.search(
        r"\*\*types\.toml `md_docs` 의 checks ∪ requires\*\*\(이름 그대로\): (.+)", sec
    ).group(1)
    assert re.findall(r"`([a-z0-9_.]+)`", listed) == types_names
    tool_own = [n for n in _first_col_names(sec) if n.startswith("hwp2md.")]
    common = re.findall(r"`(artifact\.[a-z_]+)`", sec)
    assert post == [*types_names, *tool_own, *common]
    assert (len(types_names), len(tool_own), len(common)) == (9, 10, 3)


def test_errors_doc_equals_tool_toml_with_exit_codes():
    sec = _section("## 10. 오류")
    rows = re.findall(r"^\| `([a-z_]+)` \| ([a-z]+) \| (\d) \|", sec, re.M)
    assert [r[0] for r in rows] == list(TOOL["errors"]), "§10 표 ≠ tool.toml [errors] 순서·이름"
    for name, cls, ex in rows:
        e = TOOL["errors"][name]
        assert (e["class"], e["exit"]) == (cls, int(ex)), name
        assert e["exit"] == (1 if cls in ("contract", "bug") else 2), (
            f"{name}: 갈래 {cls} 의 끝 코드"
        )
        assert e["recovery"].strip(), name
    assert len(rows) == 22


def test_measures_doc_equals_tool_toml():
    sec = _section("## 9. measures 와 손실 장부")
    names = []
    for line in sec.splitlines():
        if line.startswith("| `hwp2md."):
            names += re.findall(r"`(hwp2md\.[a-z_]+)`", line.split("|")[1])
    assert names == TOOL["measures"]["names"]
    assert len(names) == 27


def test_parameters_doc_equals_tool_toml():
    sec = _section("## 6. 파라미터")
    assert _first_col_names(sec) == list(TOOL["parameters"])


def test_md_docs_enums_hold_values_this_tool_writes():
    en = L.md_docs_spec()["enums"]
    assert {"rhwp-layout", "xlsx-sheet", "none"} <= set(en["page_basis"])
    assert {"conversion_error", "conversion_timeout", "encrypted", "near_empty"} <= set(
        en["exclude_reason"]
    )
    assert {
        "engine_warning",
        "parts_dropped",
        "partial_result",
        "pages_unmapped",
        "layout_line_breaks",
    } <= set(en["triage_flags"])
    assert set(en["exclude_reason"]) <= set(en["triage_flags"])
    assert {"header", "footer", "page_number", "footnote", "endnote"} <= set(en["part_role"])


def _config_convert() -> dict:
    import yaml

    return yaml.safe_load(L.CONFIG_YAML.read_text(encoding="utf-8"))["convert"]


def test_config_keys_for_parameters():
    c = _config_convert()
    assert c["hwp_engine"] in TOOL["parameters"]["engine"]["implemented"]
    assert c["hwp_input_select"] in TOOL["parameters"]["input_select"]["implemented"]
    assert isinstance(c["hwp_timeout_seconds"], int) and c["hwp_timeout_seconds"] >= 1
    assert isinstance(c["hwp_near_empty_chars"], int) and c["hwp_near_empty_chars"] >= 0
    assert "hwp_full_run_approval" in c and c["hwp_full_run_approval"] is None, (
        "승인 표시 기본 null(사람이 적음 — §0)"
    )
    assert "full_run_approval" in TOOL["tool"]["cache_ignore"]


def test_config_pilot_shape_and_sum():
    strata = _config_convert()["hwp_pilot"]["strata"]
    names = [s["name"] for s in strata]
    assert len(names) == len(set(names)), "층 이름 유일"
    for s in strata:
        assert isinstance(s["count"], int) and s["count"] >= 0
        assert s.get("order", "sha256") in ("sha256", "size_desc")
        assert s["where"], s["name"]
        for w in s["where"]:
            assert w["field"].startswith(("raw.", "text.", "text_rule.")), w
            assert w["values"] and all(isinstance(v, str) for v in w["values"]), w
    total = sum(s["count"] for s in strata)
    cfg = L.CONFIG_YAML.read_text(encoding="utf-8")
    head = cfg[
        cfg.index("hwp_pilot:") : cfg.index("strata:", cfg.index("hwp_pilot:"))
    ]  # 층 목록 머리 주석
    # 머리 주석이 파일럿 명령의 수를 숫자로 적으면 그 수 = 층 몫의 합이어야 함(「빨리」 줄의 files:5 는 층 없는 모드라 뺌)
    pilot_line = next(ln for ln in head.splitlines() if "실행:" in ln and "--sample files:" in ln)
    m = re.search(r"--sample files:(\d+)", pilot_line)
    assert m is None or int(m.group(1)) == total, (
        f"파일럿 명령 files:{m and m.group(1)} ≠ 층 몫의 합 {total}"
    )
    print(
        f"[알림] 층 몫의 합 = {total} (config 주석은 {'숫자' if m else '「아래 count 의 합」'}으로 적음)"
    )


def test_engine_constants_match_real_binary(rhwp):
    e = TOOL["engines"]["rhwp"]
    assert e["binary"] == "<work_dir>/tools/bin/rhwp"
    assert set(e["formats"]) == set(L.RHWP_FORMATS)
    if rhwp is None:
        pytest.skip("진짜 rhwp 없음")
    v = subprocess.run(
        [str(rhwp), "--version"], capture_output=True, text=True, timeout=20, check=False
    ).stdout.strip()
    assert v == f"rhwp {e['version']}"
    sha = L.hashlib.sha256(rhwp.read_bytes()).hexdigest()
    if sha != e["reference_sha256"]:
        print(
            f"[알림] 이 기계의 rhwp sha256 {sha[:12]} ≠ 기준 {e['reference_sha256'][:12]} — 계약상 알림만"
        )
    helptext = subprocess.run(
        [str(rhwp), "--help"], capture_output=True, text=True, timeout=20, check=False
    ).stdout
    known = set(re.findall(r"^  ([a-z][a-z0-9-]+)\s", helptext, re.M))
    missing = sorted(set(e["allowed_commands"]) - known)
    assert not missing, f"허용 명령이 rhwp {e['version']} 에 없음: {missing}"


def test_smoke_declaration():
    s = TOOL["smoke"]
    assert (L.TOOL / s["fixtures"]).is_file()
    assert s["max_seconds"] <= 600 and s["network"] is False
    assert "not slow" in s["command"]


def test_tool_shape_present():
    """구현 몫(§16) — 구현 전에는 실패가 정상(xfail 로 숨기지 않음)."""
    import tomllib

    for rel in (
        "pyproject.toml",
        "README.md",
        "src/pmodel_hwp2md/__init__.py",
        "src/pmodel_hwp2md/__main__.py",
    ):
        assert (L.TOOL / rel).is_file(), f"없음: tools/hwp2md/{rel}"
    py = tomllib.loads((L.TOOL / "pyproject.toml").read_text(encoding="utf-8"))
    assert py["project"]["version"] == TOOL["tool"]["version"]
    root = tomllib.loads((L.ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "tools/hwp2md" in root["tool"]["uv"]["workspace"]["members"]
