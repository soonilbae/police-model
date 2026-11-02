# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""음성 대조(slow, 계약 §10 「음성 대조」 열): 제품 사본(가짜 저장소 안)의 한 자리를 일부러 깨뜨리고, env PDF2MD_TE_SRC 로 그 사본을
가리킨 하위 pytest 를 띄워 **대상 시험이 실패하는지** 본다. 깨뜨릴 글이 사본에 없으면(제품이 바뀜) 대조 자체가 실패한다 — 조용히
무력화되지 않게. 실패 출력의 요약 줄을 print 로 남긴다(보고 증거).

하위 pytest 는 루트 addopts(-m 'not slow …')를 물려받으므로 -m 을 명시한다(시험 속도 나누기 교훈).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

import pdf2md_te_lib as L
import pytest

pytestmark = pytest.mark.slow

T = "tools/pdf2md/tests/"
CONV = T + "test_pdf2md_convert_te.py"
SLOW = T + "test_pdf2md_slow_te.py"

#: 덧붙임 변이(2026-11-02 — merge.py 의 줄 글자가 바뀌어 앵커가 사라지던 문제): 제품 파일 끝에 함수를 덧붙여 같은 이름을 다시 정의한다.
#: 파이썬 모듈 전역은 호출 때 찾으므로 덧붙인 정의가 쓰인다. 앵커는 함수 이름(`_compose`·`merge_page`)뿐 — 본문 줄이 바뀌어도 대조가 살아 있다.
LINEENDS_APPEND = """

_compose_real = _compose


def _compose(out, lines, owners, chars, *, keep_engine_none=False):  # 음성 대조: 줄끝 자리마다 엔진 공백을 끼움
    r = _compose_real(out, lines, owners, chars, keep_engine_none=keep_engine_none)
    t = r.text
    for e in sorted(r.line_ends, reverse=True):
        if e < len(t) and not t[e].isspace():
            t = t[:e] + " " + t[e:]
    r.text = t
    return r
"""

SPACE_AFTER_LOST_APPEND = """

_merge_page_real = merge_page


def merge_page(*a, **k):  # 음성 대조: 병합이 쓰는 normalize_layer 만 줄끝 공백(space_after)을 잃게 함(사후 검사가 쓰는 원본은 그대로)
    global normalize_layer
    real = normalize_layer

    def lossy(layer):
        v = real(layer)
        for c in v.chars:
            c.space_after = False
        return v

    normalize_layer = lossy
    try:
        return _merge_page_real(*a, **k)
    finally:
        normalize_layer = real
"""


def apply_edit(src, rel, old, new):
    """old 가 None 이면 덧붙임 변이(파일 끝에 코드를 붙임), 아니면 한 곳 바꿈(L.mutate)."""
    if old is None:
        p = src / "pmodel_pdf2md" / rel
        p.write_text(p.read_text(encoding="utf-8") + new, encoding="utf-8")
    else:
        L.mutate(src, rel, old, new)


# (이름, 바꿀 파일, 옛 글(None = 덧붙임), 새 글, 대상 시험 노드 id[, 덧붙일 바꿈 [(파일, 옛 글, 새 글)]])
CONTROLS = [
    (
        "S-2col: 블록을 (y, x) 로 다시 정렬",
        "merge.py",
        "    blocks: list[EngineBlock] = list(epage.blocks) if epage is not None else []",
        "    blocks: list[EngineBlock] = sorted(epage.blocks, key=lambda b: (round(b.bbox[1], 2), b.bbox[0])) if epage is not None else []",
        [CONV + "::test_page_bodies_in_reading_order[two_column]"],
    ),
    (
        "S-invisible: 보이지 않는 글자를 남김",
        "merge.py",
        "        if not layer.visible[i]:\n            if not c.isspace():",
        "        if False:\n            if not c.isspace():",
        [
            CONV + "::test_invisible_copy_removed",
            CONV + "::test_text_layer_only_against_truth[invisible_text]",
        ],
    ),
    (
        "S-spaceglyph: 공백 글리프(U+0001~3) 정규화를 끔(텍스트층·엔진 글 양쪽 — 같은 표를 씀)",
        "triage.py",
        "map(chr, (0x01, 0x02, 0x03, 0xFFFE, 0xFFFF))",
        "map(chr, (0xFFFE, 0xFFFF))",
        [CONV + "::test_space_glyph_becomes_space"],
    ),
    (
        "S-strip: 텍스트층에 없는 엔진 글자를 남김",
        "merge.py",
        "        if not got or len(got) != need[k]:\n            stripped += 1\n            continue",
        "        if not got or len(got) != need[k]:\n            stripped += 1\n            if out:\n                out.append(c)\n                lines.append(lines[-1])\n                owners.append(owners[-1])\n            continue",
        [CONV + "::test_strip_model_chars", CONV + "::test_text_layer_only_against_truth[strip]"],
    ),
    (
        "S-lineends: 엔진이 끼운 줄끝 공백을 남김",
        "merge.py",
        None,  # 덧붙임 변이: 줄 글자를 앵커로 삼지 않고 `_compose` 를 감싸 줄끝 자리마다 공백을 끼워 돌려줌(코드가 바뀌어도 앵커가 사라지지 않음)
        LINEENDS_APPEND,
        [CONV + "::test_line_ends_recorded_and_engine_spaces_removed"],
    ),
    (
        "S-parts: 쪽 부속을 본문에 끼움",
        "merge.py",
        '        if t in PART_ROLE or t in FORMULA_TYPES or t in ("image", "chart"):',
        '        if t in FORMULA_TYPES or t in ("image", "chart"):',
        [CONV + "::test_parts_and_labels"],
    ),
    (
        "S-spacing: 재추출이 공백 아닌 글자를 바꿈(「공백만 다름」 검사가 막아 재추출이 안 됨)",
        "merge.py",
        '        out.append(c.ch)\n    return "".join(out), ends',
        '        out.append(c.ch if k % 7 else c.ch + c.ch)\n    return "".join(out), ends',
        [CONV + "::test_spacing_respaced_only_lost_pages"],
    ),
    (
        "S-cid: 깨짐 쪽 판정을 끔",
        "triage.py",
        '        if j / c >= th["BAD_PAGE"]:',
        "        if False:",
        [CONV + "::test_file_level_outcome[cid_broken]"],
    ),
    (
        "S-ocrlayer: O 쪽을 T 로",
        "triage.py",
        '            return "O"',
        '            return "T"',
        [CONV + "::test_ocr_layer_measure", CONV + "::test_file_level_outcome[ocr_layer]"],
    ),
    (
        "S-scan: 그림 쪽을 빼지 않음",
        "model.py",
        '    "I": "scan_image",\n    "O": "ocr_layer",',
        '    "O": "ocr_layer",',
        [CONV + "::test_scan_pages_markers"],
    ),
    (
        "S-scanonly: 파일째 빠진(ocr_only) 파일도 엔진에 넘김",
        "run.py",
        '    if tri.exclude_reason == "ocr_only":\n        rec["quality"]["content_sha256"] = content_sha256("")\n        return Prep(row, rec, side)',
        "    if False:\n        return Prep(row, rec, side)",
        [CONV + "::test_engine_not_called_for_excluded_files"],
        [
            (
                "run.py",
                "        kept=list(tri.kept),",
                "        kept=list(tri.kept) or sorted(tri.page_classes),",
            )
        ],
    ),
    (
        "S-encrypt: 암호(오류 4) 갈래를 뺌",
        "textlayer.py",
        '        if code in (getattr(R, "FPDF_ERR_SECURITY", 5), getattr(R, "FPDF_ERR_PASSWORD", 4)):',
        '        if code in (getattr(R, "FPDF_ERR_SECURITY", 5),):',
        [CONV + "::test_file_level_outcome[encrypted_userpw]"],
    ),
    (
        "S-zeropages: 열기 전 오류 코드 초기화를 뺌(앞 파일 오류 잔류)",
        "textlayer.py",
        "    _reset_last_error()\n    try:\n        doc = _open(path)",
        "    try:\n        doc = _open(path)",
        [T + "test_pdf2md_open_order_te.py::test_failure_codes_independent_of_order"],
    ),
    (
        "S-parts label: 같은 차이 쪽 수 하한을 4로",
        "labels.py",
        "MIN_AGREE_PAGES = 3",
        "MIN_AGREE_PAGES = 4",
        [CONV + "::test_parts_and_labels"],
    ),
    (
        "장부: 파일째 빠진 쪽 사유를 scan_image 로 셈(합은 맞음 — 제품 보존식은 통과)",
        "ledger.py",
        '            pexcl[e["reason"]] += 1',
        '            pexcl["scan_image" if e["reason"] == "ocr_only_file" else e["reason"]] += 1',
        [CONV + "::test_ledger_closure"],
    ),
    (
        "S-sample: 표본을 경로 sha256 순이 아니라 id 순으로",
        "checks.py",
        "        chosen = sorted(rows, key=path_key)[:n]",
        '        chosen = sorted(rows, key=lambda r: r["id"])[:n]',
        [T + "test_pdf2md_cli_te.py::test_sample_files_picks_sha256_path_order"],
    ),
    (
        "S-pilot-mode: 파일럿에 표본 요구를 뺌",
        "checks.py",
        "    if params.sample is None:\n        s.problems.append(",
        "    if False:\n        s.problems.append(",
        [SLOW + "::test_pilot_mode_requires_sample"],
    ),
    (
        "S-version: 설치 판 대조를 끔",
        "envcheck.py",
        '    if ev["mineru"] != params.engine_version:',
        "    if False:",
        [
            T + "test_pdf2md_envcheck_te.py::test_version_mismatch_detected",
            SLOW + "::test_engine_version_mismatch_stops_before_running",
        ],
    ),
    (
        "PD42: 전체 실행에서 엔진 판을 사용자 설정 층이 덮어도 통과시킴",
        "checks.py",
        '    if origin is not None and origin.get("engine_version") not in (',
        '    if False and origin is not None and origin.get("engine_version") not in (',
        [
            T
            + "test_pdf2md_audit3_te.py::test_pd42_full_run_with_config_local_engine_version_rejected"
        ],
    ),
    (
        "S-version 잠금: 설치 판 ↔ 엔진 lock 대조를 끔(설정 판 대조와 별개)",
        "envcheck.py",
        '    if lock.get("mineru") != ev["mineru"]:',
        "    if False:",
        [T + "test_pdf2md_envcheck_te.py::test_lock_mismatch_detected"],
    ),
    (
        "S-cache: 엔진 캐시 키에 병합 규칙(merge.py 해시)을 넣음",
        "engine/cache.py",
        '        "engine_request_version": ENGINE_REQUEST_VERSION,\n    }',
        '        "engine_request_version": ENGINE_REQUEST_VERSION,\n        "rules": __import__("hashlib").sha256((__import__("pathlib").Path(__file__).resolve().parents[1] / "merge.py").read_bytes()).hexdigest(),\n    }',
        [SLOW + "::test_engine_cache_survives_merge_rule_change"],
    ),
    (
        "S-determinism: 레코드에 시각을 씀",
        "run.py",
        "    verdict = pb.precheck_bytes(path)\n",
        '    rec["quality"]["t"] = __import__("time").time_ns()\n    verdict = pb.precheck_bytes(path)\n',
        [SLOW + "::test_determinism_two_runs_same_bytes"],
    ),
    (
        "S-portable: 레코드에 절대경로를 씀",
        "run.py",
        "    verdict = pb.precheck_bytes(path)\n",
        '    rec["quality"]["where"] = str(path)\n    verdict = pb.precheck_bytes(path)\n',
        [SLOW + "::test_portable_two_repos_same_content_id"],
    ),
    (
        "S-engine-fault: 재시도(시도 2)를 뺌",
        "engine/__init__.py",
        "                    for i in range(0, len(pages), RETRY_RANGE):",
        "                    for i in range(0, 0):",
        [SLOW + "::test_fault_crash_once_then_retry_ok"],
    ),
    (
        "판 1.3 image_footnote: 그림 주를 쪽 각주로",
        "model.py",
        '    "image_footnote": "caption",',
        '    "image_footnote": "footnote",',
        [CONV + "::test_image_footnote_maps_to_caption"],
    ),
    (
        "판 1.3 extract_failed: 추출 예외 파일의 사유를 다른 이름으로(open_failed)",
        "run.py",
        "    if tri.failure_code:",
        "    if False:",
        [CONV + "::test_extract_failed_all_pages"],
        [
            (
                "run.py",
                '_fail_record(rec, "extract_failed", f"텍스트층 읽기 예외',
                '_fail_record(rec, "open_failed", f"텍스트층 읽기 예외',
            )
        ],
    ),
    (
        "판 1.3 label: 로마 숫자 후보를 소문자만",
        "labels.py",
        "re.IGNORECASE",
        "0",
        [CONV + "::test_roman_and_conflict_labels_rule"],
    ),
    (
        "판 1.4 승인: 등급 비교를 끔",
        "checks.py",
        '    if sp.get("tier") != params.tier:',
        "    if False:",
        [T + "test_pdf2md_approval_te.py::test_approval_other_tier_rejected"],
    ),
    (
        "판 1.4 승인: 엔진 정체(판) 비교를 끔",
        "checks.py",
        '    if dict(prod.get("engine_versions") or {}) != dict(facts.get("engine_versions") or {}):',
        "    if False:",
        [T + "test_pdf2md_approval_te.py::test_approval_other_engine_identity_rejected"],
    ),
    (
        "판 1.4 승인: 원천 비교를 끔",
        "checks.py",
        "    if _artifact_source(sp, ctx.output_dir) != now_src:",
        "    if False:",
        [T + "test_pdf2md_approval_te.py::test_approval_other_source_rejected"],
    ),
    (
        "S1 승인: 여러 항목 중 첫 항목만 보는 사본",
        "checks.py",
        "    if any(not x for x in per_item):\n",
        "    if per_item and not per_item[0]:\n",
        [T + "test_pdf2md_approval_te.py::test_approval_multi_item_passes_if_any_item_matches"],
    ),
    (
        "S1 승인: 항목이 하나도 안 맞아도 통과시키는 사본",
        "checks.py",
        "    if any(not x for x in per_item):\n",
        "    if True:\n",
        [
            T
            + "test_pdf2md_approval_te.py::test_approval_multi_item_all_wrong_rejected_and_each_item_reported"
        ],
    ),
    (
        "판 1.4 승인: 표본 산출물인지 보지 않음",
        "checks.py",
        '    if sp.get("sample") is None and sp.get("limit") is None:',
        "    if False:",
        [T + "test_pdf2md_approval_te.py::test_approval_pointing_to_non_sample_artifact_rejected"],
    ),
    (
        "판 1.4 승인: 승인 값을 산출물 정체에 넣음(cache_ignore 에서 뺌)",
        "params.py",
        '    "full_run_approval",\n    "sample_cap",',
        '    "sample_cap",',
        [
            T
            + "test_pdf2md_approval_te.py::test_full_run_with_matching_pilot_passes_and_approval_not_in_identity"
        ],
    ),
    (
        "PD41 표 칸 엔티티: 되돌림을 끔",
        "render.py",
        '            t = _TAG.sub(" ", seg)\n            for a, b in reversed(CELL_ENTITIES):',
        '            t = _TAG.sub(" ", seg)\n            for a, b in ():',
        [T + "test_pdf2md_audit3_te.py::test_pd41_table_cell_entities_not_isolated"],
    ),
    (
        "PD43 html 없는 표: 그 자리 글자를 버림(쪽 부속 unplaced 로 안 넘김)",
        "merge.py",
        '        out.parts.append({"page": view.page, "role": "unplaced", "text": layer_text(unplaced)})',
        "        pass",
        [T + "test_pdf2md_audit3_te.py::test_pd43_table_block_without_html_chars_accounted"],
        [("merge.py", '        st["chars_unplaced"] += len(unplaced)', "        pass")],
    ),
    (
        "판 1.6 S-approval-cap: 표본 상한을 끔",
        "checks.py",
        "        if params.sample_cap is not None and (sample_files or 0) <= params.sample_cap:",
        "        if True:",
        [T + "test_pdf2md_approval_te.py::test_approval_cap_exceeded_rejected"],
    ),
    (
        "판 1.6 S-legacy-flag: 옛 규칙을 새 규칙이 남긴 파일에만",
        "triage.py",
        '    if cfg.revive_prior_ocr_only is not None and verdict != "broken":',
        '    if cfg.revive_prior_ocr_only is not None and verdict in ("text", "mixed", "empty"):',
        [T + "test_pdf2md_triage_te.py::test_legacy_flag_also_on_files_new_rule_excludes"],
    ),
    (
        "판 2 prior_ocr_only: 되살림(true) 모드에서 옛 규칙 표지를 계산하지 않음(false 모드에서만)",
        "triage.py",
        '    if cfg.revive_prior_ocr_only is not None and verdict != "broken":',
        '    if cfg.revive_prior_ocr_only is False and verdict != "broken":',
        [T + "test_pdf2md_triage_te.py::test_legacy_rule_only_when_revive_false"],
    ),
    (
        "사전 파일럿 회귀(판 1.7 D2-0196): 다음 줄 머리 공백을 버림(같은 줄 공백만 접음 — v3 결함 PD55, 낱말이 붙음)",
        "merge.py",
        "                if clusters:\n                    clusters[-1][4] = True  # space_after",
        "                if clusters and clusters[-1][3] == int(layer.lines[i]):\n                    clusters[-1][4] = True  # space_after",
        [CONV + "::test_line_end_spaces_regression_leading_space_lines"],
    ),
    (
        "판 1.7 표 칸 줄끝: 칸 안 줄끝 기록을 뺌",
        "render.py",
        "            ends += [n + len(head) + pos[o] for o in c.line_ends]",
        "            ends += []",
        [SLOW + "::test_e2e_table_cell_line_break_recorded"],
    ),
]


def _summary(out: str) -> list[str]:
    keep = [
        ln
        for ln in out.splitlines()
        if re.match(r"^(FAILED|ERROR) ", ln) or re.match(r"^E\s{2,}\S", ln)
    ]
    return keep[:6]


@pytest.mark.parametrize(
    "ctl", CONTROLS, ids=[c[0].split(":")[0] + f"-{i}" for i, c in enumerate(CONTROLS)]
)
def test_negative_control(tmp_path, ctl):
    name, rel, old, new, targets, *more = ctl
    src = L.copy_src(tmp_path)
    for r_, o_, n_ in [(rel, old, new), *(more[0] if more else [])]:
        apply_edit(src, r_, o_, n_)
    env = {**os.environ, "PDF2MD_TE_SRC": str(src), "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-x",
            "-m",
            "not gpu and not network",
            *targets,
        ],
        cwd=str(L.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    print(f"[음성 대조 {name}] 끝 코드 {r.returncode}")
    for ln in _summary(r.stdout):
        print("   ", ln[:300])
    assert r.returncode == 1, (
        f"깨뜨린 사본에서도 대상 시험이 통과(또는 수집 실패 {r.returncode}) — 시험이 이 결함을 못 잡음:\n{r.stdout[-3000:]}"
    )


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        (
            "S-pilot-select: 층 안을 경로 sha256 이 아니라 경로 글자 순으로",
            'key=lambda r: path_key(r["path"]))',
            'key=lambda r: r["path"])',
        ),
        ("S-pilot-select: 같은 바이트 중복을 거르지 않음", ' or r["sha256"] in seen_sha:', ":"),
        (
            "판 1.4 매뉴얼 스캔 절반 이상: 「빠진 쪽 > 2」 조건을 뺌",
            'return ex > 2 and ex / r["pages"] >= 0.5',
            'return ex / r["pages"] >= 0.5',
        ),
    ],
)
def test_negative_control_pilot_select(tmp_path, name, old, new):
    p = tmp_path / "pdf2md_select.py"
    s = (L.ROOT / "scripts/pilot/pdf2md_select.py").read_text(encoding="utf-8")
    assert s.count(old) == 1, f"대상 글이 없음/여럿: {old!r}"
    p.write_text(s.replace(old, new), encoding="utf-8")
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-m",
            "not gpu and not network",
            T + "test_pdf2md_pilot_select_te.py",
        ],
        cwd=str(L.ROOT),
        env={**os.environ, "PDF2MD_TE_SELECT": str(p)},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    print(f"[음성 대조 {name}] 끝 코드 {r.returncode}")
    for ln in _summary(r.stdout):
        print("   ", ln[:300])
    assert r.returncode == 1, r.stdout[-2000:]


def test_negative_control_report_page_flags(tmp_path):
    """보고 스크립트가 쪽 표시를 page_map flags 가 아닌 곳(quality 의 옛 목록)에서 세는 사본 → 「언제나 0」 → 회귀 시험이 잡음."""
    p = tmp_path / "pilot_report.py"
    s = (L.ROOT / "tools/pdf2md/src/pmodel_pdf2md/pilot_report.py").read_text(encoding="utf-8")
    old = 'return Counter(f for it in rec.get("page_map") or [] for f in it.get("flags") or [])'
    assert s.count(old) == 1, "대상 글이 없음 — 보고 스크립트가 바뀌면 대조를 새 줄에 맞출 것"
    p.write_text(
        s.replace(
            old, 'return Counter(f for f in (rec.get("quality") or {}).get("page_flags") or [])'
        ),
        encoding="utf-8",
    )
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-m",
            "not gpu and not network",
            T + "test_pdf2md_report_te.py::test_report_counts_page_flags_and_determinism",
        ],
        cwd=str(L.ROOT),
        env={**os.environ, "PDF2MD_TE_REPORT": str(p)},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    print(f"[음성 대조 보고 쪽 표시] 끝 코드 {r.returncode}")
    for ln in _summary(r.stdout):
        print("   ", ln[:300])
    assert r.returncode == 1, r.stdout[-2000:]


def test_negative_control_spine_pilot_stage(tmp_path):
    """파일럿 단계에서 선정 목록 배선(pilot_selection 줄)을 뺀 레시피 사본 → 도구가 입력 방식 위반(param_not_applicable)으로 멈춤 → spine 종단 시험이 잡음."""
    p = tmp_path / "recipe.yaml"
    s = (L.ROOT / "recipes/police/recipe.yaml").read_text(encoding="utf-8")
    old = "          pilot_selection: convert.pdf_pilot.selection\n"
    assert old in s, "대상 글이 없음 — 레시피가 바뀌면 대조를 새 줄에 맞출 것"
    p.write_text(s.replace(old, ""), encoding="utf-8")
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-m",
            "not gpu and not network",
            T + "test_pdf2md_spine_te.py",
        ],
        cwd=str(L.ROOT),
        env={**os.environ, "PDF2MD_TE_RECIPE": str(p)},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    print(f"[음성 대조 spine 파일럿 단계] 끝 코드 {r.returncode}")
    for ln in _summary(r.stdout):
        print("   ", ln[:300])
    assert r.returncode == 1, r.stdout[-2000:]


def test_negative_control_shared_space_function_check_independent(tmp_path):
    """판 1.7(D2-0196): 줄끝 공백 검사는 **원시 텍스트층으로 독립 판정**(병합 함수를 쓰지 않음). 병합이 공백을 기록하는 자리(space_after)를 깨뜨린
    사본으로 줄머리 공백 fixture 를 돌리면 병합 출력에서 경계 공백이 사라지고, 독립 검사가 그것을 찾아야 함(검사가 같은 함수를 쓰면 같이 깨져 못 찾음).
    ★ 2026-11-02 갱신: D2-0242 이후 한 문서의 줄끝 문제가 문턱 미만이면 실행을 멈추지 않고 `logs/line_end_reports.json` 의 보고로만 남는다 —
    그래서 「산출물을 내지 않음」이 아니라 「보고(또는 심각 실패)에 독립 검사가 찾은 줄끝 공백 불일치가 있다」를 본다. 대조군(깨지 않은 사본)은 보고 0.
    변이는 줄 글자 앵커 대신 덧붙임 방식(merge_page 를 감싸 병합 쪽 normalize_layer 만 space_after 를 잃게 함 — 사후 검사가 쓰는 원본은 그대로)."""
    import json

    def run_with(tag, mutate):
        base = tmp_path / tag
        base.mkdir()
        src = L.copy_src(base)
        if mutate:
            apply_edit(src, "merge.py", None, SPACE_AFTER_LOST_APPEND)
        corpus, out, ref, ents = L.make_input(base, ["line_spaces"])
        run = L.run_convert(
            base, L.base_params(raw=ref, sample={"files": 1}), corpus=corpus, out=out, src=src
        )
        items = {f.get("item") for f in (run.status or {}).get("failures") or []}
        reports = 0
        if run.art is not None:
            f = run.art / "logs/line_end_reports.json"
            reports = json.loads(f.read_text(encoding="utf-8"))["reports"] if f.is_file() else 0
        return run, items, reports

    ok_run, _, ok_reports = run_with("plain", False)
    assert ok_run.rc == 0 and ok_reports == 0, f"깨지 않은 사본이 줄끝 공백 보고를 냄: {ok_reports}"
    run, items, reports = run_with("lossy", True)
    print(
        f"[음성 대조 공용 함수] 끝 코드 {run.rc} · 실패 항목 {sorted(i for i in items if i)} · 줄끝 보고 {reports}"
    )
    found = reports >= 3 or "pdf2md.line_end_spaces" in items
    assert found, (
        f"공백을 잃은 병합 출력을 독립 검사가 못 찾음(검사가 병합 함수에 기댐?) — 보고 {reports}, 항목 {items}:\n{run}"
    )
