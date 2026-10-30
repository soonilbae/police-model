# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001 — 보고서 출력, 한글
"""ingest 판 9 시험의 제품 음성 대조(test-engineer) — 제품 소스 사본에 결함 하나를 심고 v9 시험이 **빨개지는지** 본다.

사용: `uv run --offline python tools/ingest/tests/fixtures/v9_te/mutation_check.py [번호…]`
  각 변이마다 소스 트리를 `<tmp>/tools/ingest/src` 로 복사해(소스 digest 상대경로가 저장소와 같게) 문자열 하나를 바꾸고, env PMODEL_TE_SRC_BASE 로
  그 사본을 가리킨 채 대상 시험을 돌린다. 기대: 대상 시험 중 적어도 하나가 실패(= 시험이 결함을 잡음). 저장소 소스는 건드리지 않는다.
  바꿀 문자열이 소스에서 사라졌으면 SKIP 으로 보고(구현이 바뀐 것 — 변이를 새 문자열로 고친다).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SRC = ROOT / "tools/ingest/src"
T = "tools/ingest/tests/"

# (이름, 파일(src/pmodel_ingest 기준), 옛 문자열, 새 문자열, 돌릴 시험(-k 식), 파일)
MUTANTS = [
    (
        "NaN 을 null 로 바꾸지 않음",
        "adapters/hfdata.py",
        "return None if (math.isnan(x) or math.isinf(x)) else x",
        "return x",
        "nan or strict or src_has_all",
        [T + "test_v9_replay.py", T + "test_v9_pairs.py", T + "test_v9_safety.py"],
    ),
    (
        "겹침 접미사가 둘째가 아니라 셋째부터",
        "hfflow.py",
        "if n >= 2:",
        "if n >= 3:",
        "suffix or doc_ids",
        [T + "test_v9_replay.py"],
    ),
    (
        "rows_per_file 무시(전부 읽음)",
        "hfflow.py",
        'return (params.sample or {}).get("rows_per_file") if params.sample else None',
        "return None",
        "rows_per_file or sample",
        [
            T + "test_v9_replay.py",
            T + "test_v9_pairs.py",
            T + "test_v9_safety.py",
            T + "test_v9_dialogue.py",
        ],
    ),
    (
        "묶음 키의 개행을 공백으로",
        "adapters/hfdata.py",
        '+ "\\n" +',
        '+ " " +',
        "group",
        [T + "test_v9_pairs.py", T + "test_v9_safety.py"],
    ),
    (
        "oasst2 경로를 뒤집지 않음(루트가 뒤로)",
        "adapters/hfdata.py",
        "path.reverse()",
        "pass",
        "oa_",
        [T + "test_v9_dialogue.py"],
    ),
    (
        "raw 문서 본문을 strip",
        "adapters/hfdata.py",
        "text=nfc(text), src=src",
        "text=nfc(text).strip(), src=src",
        "whitespace",
        [T + "test_v9_replay.py"],
    ),
    (
        "Nemotron 증강 응답의 레코드 단위 출처를 끔",
        "adapters/hfdata.py",
        'if adapter == "nemotron_safety" and src.get(OVERRIDE_FIELD) == OVERRIDE_VALUE:',
        "if False:",
        "origin",
        [T + "test_v9_safety.py"],
    ),
    (
        "precheck: 원천 ID 없는 어댑터의 qa_id_fields 를 허용",
        "checks.py",
        "if is_qa and ad in QA_ID_ABSENT and params.qa_id_fields:",
        "if False:",
        "qa_id_fields",
        [T + "test_v9_negative.py"],
    ),
    (
        "대응표 밖 role 을 other 가 아니라 user 로",
        "adapters/hfdata.py",
        'role_map.get(sp, "other")',
        'role_map.get(sp, "user")',
        "role_measures or dialogue_records",
        [T + "test_v9_dialogue.py"],
    ),
    (
        "postcheck: 표본 보존식 ⑤ 를 끔",
        "checks.py",
        'if (meas.get("ingest.records_read") or 0) + (smp["records_unread"] or 0) != smp["records_in_sampled_files"]:',
        "if False:",
        "closure_break",
        [T + "test_v9_negative.py"],
    ),
    # ── 판 10(ingest.md §15) — 제품 결함 심기 ──
    (
        "[v10] 언어 거름 끔(lang_ok 가 늘 참)",
        "adapters/hfdata.py",
        "return isinstance(value, str) and bool(value) and value in allowed",
        "return True",
        "t11 or t12 or t13",
        [T + "test_v10_language.py"],
    ),
    (
        "[v10] 언어 값 null 을 목록 안으로 침",
        "adapters/hfdata.py",
        "return isinstance(value, str) and bool(value) and value in allowed",
        "return (value is None) or (isinstance(value, str) and value in allowed)",
        "t11 or t12",
        [T + "test_v10_language.py"],
    ),
    (
        "[v10] oasst2 를 잎 발화 언어만 보고 판정(경로 전부가 아님)",
        "adapters/hfdata.py",
        "not all(lang_ok(m.get(OASST_LANGUAGE_COLUMN), languages) for m in path)",
        "not lang_ok(path[0].get(OASST_LANGUAGE_COLUMN), languages)",
        "t12",
        [T + "test_v10_language.py"],
    ),
    (
        "[v10] languages_allowed 적용 불가 어댑터 검사를 끔",
        "checks.py",
        "if params.languages_allowed is not None and ad not in LANGUAGE_ADAPTERS:",
        "if False:",
        "t13",
        [T + "test_v10_language.py"],
    ),
    (
        "[v10] postcheck 의 oasst2 경로 대조에서 발화 내용(src_id·role·text) 비교를 끔",
        "hfflow.py",
        'return hashlib.sha256(json.dumps(seq, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]',
        'return ""',
        "t17",
        [T + "test_v10_language.py", T + "test_v9_negative.py"],
    ),
    (
        "[v10] graded 묶음 키에서 응답(후보 본문)을 뺌",
        "qa.py",
        'if rec["kind"] == "graded":',
        "if False:",
        "t14",
        [T + "test_v10_ledger_group.py"],
    ),
    (
        "[v10] text 장부 records_emitted 를 옛 셈(레코드 전부)으로",
        "register.py",
        'emitted=sum(int(r.get("with_output", 0)) for r in receipts), units={"documents"',
        'emitted=None, units={"documents"',
        "t15",
        [T + "test_v10_ledger_group.py"],
    ),
    (
        "[v10] 외삽: raw 에도 레코드 비를 곱함(옛 식)",
        "ledger.py",
        '    if stage != "raw":\n        q, basis = row_ratio(sample)',
        '    if True:\n        q, basis = row_ratio(sample)',
        "t16",
        [T + "test_v10_ledger_group.py"],
    ),
    (
        "[v10] 열 확인: square 를 첫·끝 파일만",
        "checks.py",
        "for rel, p in seq:   # 판 10",
        "for rel, p in ({seq[0][0]: seq[0], seq[-1][0]: seq[-1]}.values()):   # 판 10",
        "t18 and square",
        [T + "test_v10_checks_screen.py"],
    ),
    (
        "[v10] 열 확인: nemotron 을 첫·끝 파일만",
        "checks.py",
        "    # nemotron_safety — 모든 파일 첫 줄 키(판 10 §15.5 ⑤)\n    for rel, p in files:",
        "    # nemotron_safety — 모든 파일 첫 줄 키(판 10 §15.5 ⑤)\n    for rel, p in (files[:1] + files[-1:]):",
        "t18 and nemotron",
        [T + "test_v10_checks_screen.py"],
    ),
    (
        "[v10] 끝 화면: 행 단위 표본에도 파일 문장을 냄",
        "cli.py",
        'lines.append(SCREEN_RUN["sample_rows"].format(',
        'lines.append(SCREEN_RUN["sample_files"].format(',
        "t19",
        [T + "test_v10_checks_screen.py"],
    ),
    (
        "[v10] 끝 화면: 등록만 문장을 안 냄",
        "cli.py",
        'lines.append(SCREEN_RUN["register_only"])',
        "pass",
        "t19",
        [T + "test_v10_checks_screen.py"],
    ),
    (
        "[v10] 생산자만 Aya 언어 거름을 끔(postcheck 는 그대로) — qa_item_closure 가 잡아야",
        "hfflow.py",
        'if langs is not None and shape == H.LANGUAGE_SHAPE and not H.lang_ok(row.get(H.LANGUAGE_COLUMN), langs):\n                            st["language_excluded"]',
        'if False and langs is not None and shape == H.LANGUAGE_SHAPE and not H.lang_ok(row.get(H.LANGUAGE_COLUMN), langs):\n                            st["language_excluded"]',
        "t11_clean or t11_filtered",
        [T + "test_v10_language.py"],
    ),
    (
        "[v10] 끝 화면 꼴을 정규형이 아니라 친 글자 그대로",
        "cli.py",
        "    s = sample or {}\n",
        "    if typed:\n        return typed\n    s = sample or {}\n",
        "t19",
        [T + "test_v10_checks_screen.py"],
    ),
    # ── 판 11(ingest.md §16) — 제품 결함 심기 ──
    (
        "[v11] 잠금 끔(표본 없는 실행을 승인 없이 통과)",
        "checks.py",
        "    if ad in LOCKED_ADAPTERS and (params.sample is None or full_like):\n        stem0",
        "    if False and ad in LOCKED_ADAPTERS and (params.sample is None or full_like):\n        stem0",
        "t20 or t21",
        [T + "test_v11_lock.py"],
    ),
    (
        "[v11] 잠금 범위가 replay 를 빼먹음",
        "params.py",
        'LOCKED_ADAPTERS = ("replay", "oasst2",',
        'LOCKED_ADAPTERS = ("oasst2",',
        "t20",
        [T + "test_v11_lock.py"],
    ),
    (
        "[v11] 승인 대조 느슨: 표본 산출물인지 안 봄(전체 실행 산출물 id 도 통과)",
        "checks.py",
        '    if sp.get("sample") is None:\n        diffs.append("표본 실행 산출물이 아님',
        '    if False:\n        diffs.append("표본 실행 산출물이 아님',
        "full_run_artifact",
        [T + "test_v11_lock.py"],
    ),
    # (제외한 변이: 「승인 대조에서 원천이 같은지 안 봄」은 동치 — source 는 params 에도 있어 파라미터 비교(ⓒ)와 키 재계산(ⓓ)이 같은 일을 가림)
    (
        "[v11] 승인 대조 느슨: 표본과 파라미터가 같은지(languages_allowed 등) 안 봄",
        "checks.py",
        "        if sp.get(k) != now.get(k):",
        "        if False:",
        "wrong_approvals",
        [T + "test_v11_lock.py"],
    ),
    (
        "[v11] 승인 대조 느슨: 도구 소스·계약 판이 같은지(derivation_key 재계산) 안 봄",
        "checks.py",
        '        if key != m.get("derivation_key"):',
        "        if False:",
        "another_tool_source",
        [T + "test_v11_lock.py"],
    ),
    (
        "[v11] 승인 값 꼴 검사를 끔(아무 글자나 받음)",
        "params.py",
        "^D2-[0-9]{4}@[0-9a-f]{12}$",
        ".*",
        "malformed",
        [T + "test_v11_lock.py"],
    ),
    (
        "[v11] 언어 물려받기: 여러 언어 중 하나라도 안이면 냄(모두 안이어야 하는데)",
        "adapters/hfdata.py",
        "return bool(langs) and all(isinstance(x, str) and bool(x) and x in allowed for x in langs)",
        "return bool(langs) and any(isinstance(x, str) and bool(x) and x in allowed for x in langs)",
        "t27",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 언어 물려받기: 일치 없음을 냄으로 침",
        "adapters/hfdata.py",
        "return bool(langs) and all(",
        "return (not langs) or all(",
        "t27",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 언어 물려받기: 색인 글을 NFC 로 맞추지 않음",
        "adapters/hfdata.py",
        "return hashlib.sha256(nfc(text).encode(\"utf-8\")).digest()",
        "return hashlib.sha256(text.encode(\"utf-8\")).digest()",
        "t27",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 언어 물려받기: 앞뒤 공백을 자르고 비교",
        "adapters/hfdata.py",
        "return hashlib.sha256(nfc(text).encode(\"utf-8\")).digest()",
        "return hashlib.sha256(nfc(text).strip().encode(\"utf-8\")).digest()",
        "t27",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 언어 물려받기: 첫 사용자 발화가 아니라 마지막 사용자 발화로 찾음",
        "adapters/hfdata.py",
        "    for r, c in turns or []:\n        if r == \"user\":",
        "    for r, c in reversed(turns or []):\n        if r == \"user\":",
        "t27",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 언어 색인 sha256 대조를 끔",
        "source_set.py",
        "        if got != want:",
        "        if False:",
        "t28",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 생산자만 언어 물려받기 판정을 끔(postcheck 는 그대로) — qa_item_closure 가 잡아야",
        "hfflow.py",
        "                        if langs is not None and not H.inherit_ok(got, langs):",
        "                        if False and langs is not None and not H.inherit_ok(got, langs):",
        "t27",
        [T + "test_v11_language_index.py"],
    ),
    (
        "[v11] 외삽: 고정 몫에도 배율을 곱함",
        "ledger.py",
        '"wall_seconds": round(fixed + (float(wall) - fixed) * mult, 1)',
        '"wall_seconds": round(float(wall) * mult, 1)',
        "t24",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 외삽: 행 길이 보정을 끄고 레코드 비로",
        "ledger.py",
        "    if rb is not None and rr is not None:",
        "    if False:",
        "t25 or t24",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 행 바이트: 일부만 읽은 행 그룹을 안분하지 않고 통째로",
        "adapters/hfdata.py",
        "read += rg.total_byte_size * (take / rg.num_rows if rg.num_rows else 1.0)",
        "read += rg.total_byte_size",
        "t25",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 상태 파일: 후검사 시간에 배율을 곱하지 않음",
        "cli.py",
        '(pc or 0.0) * float(ex.get("multiplier") or 1.0)',
        "(pc or 0.0)",
        "t26",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 상태 파일: 고정 몫(기동·사전 점검)을 뺌",
        "cli.py",
        '"wall_seconds": round(fixed + ex_wall, 1)',
        '"wall_seconds": round(ex_wall, 1)',
        "t26",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] postcheck: 행 바이트 자(row_bytes_*)를 원천에서 다시 재어 대조하는 일을 끔",
        "checks.py",
        "    elif rb is not None and tuple(got_rb) != rb:",
        "    elif False:",
        "t25",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 외삽: 반올림한 단계 시간(measure 값)에 배율을 곱함 — qa",
        "register.py",
        'raw_meas.get("ingest.sample"), wall_qa, stage="qa"',
        'raw_meas.get("ingest.sample"), meas["ingest.wall_seconds"], stage="qa"',
        "unrounded",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 외삽: 반올림한 단계 시간에 배율을 곱함 — raw",
        "register.py",
        'facts["sample"], wall_raw, stage="raw"',
        'facts["sample"], wall, stage="raw"',
        "unrounded",
        [T + "test_v11_extrapolation.py"],
    ),
    (
        "[v11] 외삽: 반올림한 단계 시간에 배율을 곱함 — text",
        "register.py",
        'raw_meas.get("ingest.sample"), wall_text, stage="text"',
        'raw_meas.get("ingest.sample"), meas["ingest.wall_seconds"], stage="text"',
        "unrounded",
        [T + "test_v11_extrapolation.py"],
    ),
    # ── 판 12(ingest.md §17) — 제품 결함 심기 ──
    (
        '[v12] 묶음 실패 즉시 중단을 끔(순차: 실패해도 다음 묶음을 계속 돌림)',
        'register.py',
        '                failure = (name, job, e)\n                break\n',
        '                failure = failure or (name, job, e)\n                continue\n',
        't31_unit_second_chunk or t31_unit_rerun',
        [T + 'test_v12_chunks.py'],
    ),
    (
        '[v12] 묶음 실패 즉시 중단을 끔(병렬: 실패 뒤에도 새 묶음을 내보냄)',
        'register.py',
        'while failure is None and len(pending) < env.workers:',
        'while len(pending) < env.workers:',
        't31_unit_parallel',
        [T + 'test_v12_chunks.py'],
    ),
    (
        '[v12] 오류 분류: 읽기 예외를 internal_error 로',
        'chunkerr.py',
        '        return "input_read_failed"',
        '        return "internal_error"',
        't31_unit_input_read or t32_corrupted or t32_oasst2',
        [T + 'test_v12_chunks.py'],
    ),
    (
        '[v12] 오류 분류: 공간 없음을 output_not_writable 로',
        'chunkerr.py',
        'return "disk_full" if exc.errno in _NO_SPACE else "output_not_writable"',
        'return "output_not_writable"',
        't31_unit_error_names',
        [T + 'test_v12_chunks.py'],
    ),
    (
        '[v12] raw 방언 문서도 첫 `# ` 줄을 뺀 옛 중복 키',
        'register.py',
        '(first.startswith("# ") and dialect != "raw")',
        '(first.startswith("# "))',
        't33',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] md-v1 문서도 첫 줄을 안 뺌',
        'register.py',
        '(first.startswith("# ") and dialect != "raw")',
        '(first.startswith("# ") and dialect == "raw")',
        't33',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] 깨진 행 이중 셈 되살림(census 가 깨진 행을 빈 본문으로도 셈)',
        'hfflow.py',
        '                    bad += 1   # 계약 판 12',
        '                    bad += 1; blank += 1   # 계약 판 12',
        't34',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] oasst2 깨진 행을 조용히 버림',
        'hfflow.py',
        '                err(pos, r.reason)\n            else:\n                rows.append(r)',
        '                pass\n            else:\n                rows.append(r)',
        't34_oasst2',
        [T + 'test_v12_records.py'],
    ),
    (
        "[v12] id 앞 칸 ':' 검사를 끔",
        'adapters/hfdata.py',
        '        if ":" in v:\n            raise IdAmbiguous',
        '        if False:\n            raise IdAmbiguous',
        't35_two_column',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] 겹침 접미사 충돌 검사를 끔',
        'qaflow.py',
        '            if new in originals:',
        '            if False:',
        't35',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] fraction:1 같은 실질 전체 표본을 표본으로 봄',
        'checks.py',
        'and corpus.is_dir() and _sample_is_full(params, corpus)',
        'and corpus.is_dir() and False',
        't36_dolly or t36_aya',
        [T + 'test_v12_lock.py'],
    ),
    (
        '[v12] 행 상한이 있으면 늘 실질 전체로 봄',
        'checks.py',
        'if rows >= biggest else ""',
        'if rows >= 0 else ""',
        't36_partial',
        [T + 'test_v12_lock.py'],
    ),
    (
        '[v12] 승인 근거 ⓐ 강화를 끔(실질 전체 표본도 근거)',
        'checks.py',
        '    if smp and smp.get("files_sampled") == smp.get("files_located")',
        '    if False and smp and smp.get("files_sampled") == smp.get("files_located")',
        't36_effectively',
        [T + 'test_v12_lock.py'],
    ),
    (
        '[v12] 승인에서 단계 완성 확인 ⓔ 를 끔',
        'checks.py',
        '    if undone:   # ⓔ',
        '    if False:   # ⓔ',
        't36_approval or t36_qa_only',
        [T + 'test_v12_lock.py'],
    ),
    (
        '[v12] 비문자열 본문을 str() 로 받아들임(⑧ 끔)',
        'adapters/hfdata.py',
        '        if v is not None and not isinstance(v, str):\n            raise RowError',
        '        if False:\n            raise RowError',
        't37_non_string',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] SQuARe score 의 NaN 을 null 로 안 바꿈',
        'adapters/hfdata.py',
        '"score": clean(acc)}',
        '"score": acc}',
        't37_square',
        [T + 'test_v12_records.py'],
    ),
    (
        '[v12] 표식: 빈 프롬프트를 prompt_redacted 로 안 침',
        'adapters/hfdata.py',
        ' or rec["prompt"]["question"] is None:\n            fl.add("prompt_redacted")',
        ':\n            fl.add("prompt_redacted")',
        't38',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 표식: 글자 REDACTED 를 판정자로 씀',
        'adapters/hfdata.py',
        'if src.get("reconstruction_id_if_redacted") is not None or',
        'if rec["prompt"]["question"] == "REDACTED" or src.get("reconstruction_id_if_redacted") is not None or',
        't38',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 표식: 응답 없는 기록에도 response_label_by_model',
        'adapters/hfdata.py',
        'if rs == LABEL_MODEL and rec["kind"] == "graded":',
        'if rs == LABEL_MODEL:',
        't38',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 표식: label_source_unknown 을 안 붙임',
        'adapters/hfdata.py',
        '            fl.add("label_source_unknown")',
        '            pass',
        't38',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 표식: think_truncated 를 안 붙임',
        'adapters/hfdata.py',
        'if adapter in THINK_TRUNCATED_ADAPTERS and any(',
        'if False and any(',
        't39',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 표식: last_turn_deleted 가 경로 중간 삭제에도 걸림',
        'adapters/hfdata.py',
        'if (src.get("path_deleted") or [None])[-1] is True:',
        'if any(src.get("path_deleted") or []):',
        't39_oasst2',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 표식: 정규식을 마지막 메시지에만',
        'adapters/hfdata.py',
        'if any(SELF_INTRO.search(m["text"]) for m in rec["dialogue"]["messages"] if m["role"] == "assistant"):',
        'if SELF_INTRO.search(rec["dialogue"]["messages"][-1]["text"]):',
        't39_oasst2',
        [T + 'test_v12_flags.py'],
    ),
    (
        '[v12] 글자 기준 0.5 → 0',
        'adapters/hfdata.py',
        'SCRIPT_RATIO_MIN = 0.5',
        'SCRIPT_RATIO_MIN = 0.0',
        't40',
        [T + 'test_v12_script.py'],
    ),
    (
        '[v12] 글자 기준 경계(정확히 0.5)를 등록만으로',
        'adapters/hfdata.py',
        'allowed >= SCRIPT_RATIO_MIN * letters',
        'allowed > SCRIPT_RATIO_MIN * letters',
        't40',
        [T + 'test_v12_script.py'],
    ),
    (
        '[v12] 글자 없음을 냄으로',
        'adapters/hfdata.py',
        '    if letters == 0:\n        return "no_letters"',
        '    if letters == 0:\n        return "emit"',
        't40',
        [T + 'test_v12_script.py'],
    ),
    (
        "[v12] 문서 id 겹침 접미사 충돌 검사를 끔(replay)",
        "hfflow.py",
        "        if top.get(head, 0) >= num >= 2:",
        "        if False:",
        "t35_suffix",
        [T + "test_v12_records.py"],
    ),
    (
        "[v11] 끝 화면: 언어 거름 줄을 안 냄",
        "cli.py",
        'lines.append(SCREEN_RUN["language_register_only"].format(n=n))',
        "pass",
        "t29",
        [T + "test_v11_screen.py"],
    ),
    (
        "[v11] 끝 화면: 예상 줄 시간을 반올림 없이(소수)",
        "cli.py",
        'wall=round(ex["wall_seconds"])',
        'wall=ex["wall_seconds"]',
        "t29",
        [T + "test_v11_screen.py"],
    ),
    (
        "[v11] 끝 화면: 전체 실행에도 예상 줄을 냄",
        "cli.py",
        "    if params.sample and isinstance(ex, dict)",
        "    if isinstance(ex, dict)",
        "t29",
        [T + "test_v11_screen.py"],
    ),
]


def run(i: int) -> tuple[str, str]:
    name, rel, old, new, k, files = MUTANTS[i]
    tmp = Path(tempfile.mkdtemp(prefix="v9mut_"))
    try:
        dst = tmp / "tools/ingest/src"
        shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
        f = dst / "pmodel_ingest" / rel
        text = f.read_text(encoding="utf-8")
        if old not in text:
            return "SKIP", f"[{i}] {name}: 바꿀 문자열이 {rel} 에 없음"
        f.write_text(text.replace(old, new, 1), encoding="utf-8")
        env = {**os.environ, "PMODEL_TE_SRC_BASE": str(dst)}
        cmd = ["uv", "run", "--offline", "pytest", "-q", "-x", "-k", k, *files]
        p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
        tail = [
            ln
            for ln in p.stdout.splitlines()
            if ln.startswith(("FAILED", "ERROR")) or " passed" in ln or " failed" in ln
        ]
        return ("CAUGHT" if p.returncode != 0 else "MISSED"), f"[{i}] {name}\n    " + "\n    ".join(
            tail[-3:]
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    which = [int(a) for a in sys.argv[1:]] or list(range(len(MUTANTS)))
    bad = 0
    for i in which:
        verdict, msg = run(i)
        print(verdict, msg, flush=True)
        bad += verdict == "MISSED"
    sys.exit(1 if bad else 0)
