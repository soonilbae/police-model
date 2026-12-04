# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""P1 마무리 묶음(ingest.md §22.1·§22.10, spine.md §5.20) 계약 시험 — CF1·CF2·CF3·CF5·RP2·JB1·AL1 (test-engineer).

spine 자기 시험(packages/pmodel-core/tests/test_p1_close.py)은 가짜 입력·monkeypatch 단위이고, 이 파일은 **저장소 레시피 사본**과 **합성 저장소(stub 도구) 위에서 CLI 를 끝까지**
돌려 계약 문안으로만 기대값을 정한다(제품 함수의 반환값을 기대값으로 쓰지 않음). 각 시험은 짝 음성 대조(소스 사본에 결함을 심거나 입력을 깨뜨리면 같은 판정이 거짓이 됨)를 둔다.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml
from pmodel_core import config, resolver
from pmodel_core import recipe as R
from pmodel_testing import smoke

ROOT = Path(__file__).resolve().parents[3]
REAL = ROOT / "recipes" / "police"
CORE_SRC = ROOT / "packages" / "pmodel-core" / "src"
TOML = 'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "out"\nwork_dir = "work"\n'


# ═══════════════════ 저장소 사본 도우미 ═══════════════════
@pytest.fixture(scope="module")
def shared_tools(tmp_path_factory) -> Path:
    """도구 소스를 한 번만 복사(같은 순간의 바이트 — 소스 지문이 모든 사본에서 같다)."""
    d = tmp_path_factory.mktemp("p1_tools") / "tools"
    shutil.copytree(
        ROOT / "tools", d, ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc")
    )
    return d


def make_real(base: Path, name: str, shared: Path) -> Path:
    root = base / name
    shutil.copytree(
        REAL, root / "recipes" / "police", ignore=shutil.ignore_patterns("config.local.yaml")
    )
    shutil.copytree(shared, root / "tools")
    (root / "pmodel.toml").write_text(TOML, encoding="utf-8")
    return root


def bundle(root: Path):
    return R.load_bundle(config.load_settings(root))


def cli(root: Path, *args: str, env_extra: dict | None = None, timeout: float = 240):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    env.update(env_extra or {})
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    doc = None
    if "--json" in args:
        try:
            doc = json.loads(p.stdout)
        except ValueError:
            doc = None
    return p, doc


def codes(doc) -> list[str]:
    return [x.get("code") for x in (doc or {}).get("problems") or []]


def snapshot(root: Path) -> dict[str, tuple[int, float]]:
    return {
        str(p.relative_to(root)): (p.stat().st_size, p.stat().st_mtime)
        for p in sorted(root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


# ═══════════════════ CF1 — 나누기 전후 모든 run 의 계획이 바이트 같음 ═══════════════════
# ★ 이 시험이 지키는 것(주석 2026-11-02): 「설정을 한 파일에서 여러 파일로 나눈 일」 자체가 어떤 run 의 계획(params·run_key·base_key·건너뜀·막힘 이유)도 바꾸지 않았다는 것.
#   비교 틀 = 나누기 직전 커밋(BASE_COMMIT)의 단일 config.yaml 을 옛 쪽으로, 지금 나눈 config/*.yaml 을 새 쪽으로, **같은 순간의 레시피·sources·gates·도구 소스**로 두 번 계획을 세워 견줌.
#   나누기 뒤에 계약이 더한 키·사람 결정으로 바뀐 값·지운 키는 선언 집합(아래 NEW_KEYS_SINCE_BASE·CHANGED_VALUES_SINCE_BASE·REMOVED_KEYS_SINCE_BASE)으로 고정하고, 옛 쪽에도 새 쪽과 같은 값으로 더해
#   「나누기만의 효과」를 가림(안 그러면 레시피가 새 키를 읽는 run 이 옛 쪽에서 recipe_invalid(키 없음)로, 새 쪽에서 ref_unresolved(입력 미승인)로 갈려 보임 — 키가 없어서일 뿐 나누기와 무관).
#   선언 밖 키가 더해지거나·사라지거나·값이 바뀌면 실패하므로, 선언 집합은 「계약이 허락한 변화」의 목록이자 이 시험의 눈금이다. 읽는 run 이 없어야 하는 키(UNREAD_NEW_KEYS)는 따로 감시.
CLEAN_V2_KEYS = {
    f"clean.{k}"
    for k in (
        "hygiene",
        "tables",
        "page_roles_mark",
        "near_empty_page_chars",
        "table_rules",
        "near_dup",
        "dedup_priority",
        "eval_overlap",
        "ad_marking",
        "formula_delimiters",
        "think_spans",
        "shard_docs",
        "max_rss_mb",
        "gate_fail_drop_min_docs",  # D2-0376
        "gate_fail_drop_min_docs_by_run",  # D2-0378
        "subset_keep_rate_by_run",  # D2-0380
        "source_rules",
        "full_run_approval",
        "qa_policy",  # H21 계약: 사용 불가 QA만 제외하고 경미 위생은 표시
        "figure_policy",  # H21 계약: 그림과 이름표의 학습 제외 표시
        "page_join",  # H22 prep.md §19.2: 검증한 낱말 사전과 쪽 이음 문턱
        "source_enabled",  # H22 prep.md §19.3: 등록을 유지하는 원천별 정제 스위치
        "sample_risk",  # H23-R2: 무작위 표본 외 위험 모양 문서 최대20개 추가
        "cross_workers",  # prep.md §21: cross 일꾼 수(자원 — cache_ignore, clean_cross run 이 num_workers 로 읽음)
        "cross_max_rss_mb",  # prep.md §21: cross 메모리 상한(부모 + 일꾼 합 — clean_cross run 이 max_rss_mb 로 읽음)
    )
}  # 정제 판 2(prep.md §17), H21 정책, H22 사전·원천 스위치(§19)가 허용한 최상위 키. 표 아래 잎은 한 키로 접는다. 선언을 설정에서 자동 수집하지 않아 계약 밖 키 추가를 계속 검출한다.
NEW_KEYS_SINCE_BASE = (
    ({"qa.gen"} if yaml.safe_load((REAL / "config/qgen.yaml").read_text()) is not None else set())
    | {
        "base_model.models.gemma-4-31b-it",  # 〔2026-12-03 D2-0950〕 교사 비교·기준점용 31B 등록(D2-0947)
        "compute.jobs_memory_floor_gb",
        "holdout.eval_overlap_min_chars",
        "convert.pdf_pilot.whitepaper",
        "convert.pdf_pilot.directive",
        "convert.pdf_pilot.journal",
        "convert.pdf_full_run_approval_by_source.police_whitepaper",
        "convert.pdf_full_run_approval_by_source.police_offense_directive",
        "convert.pdf_full_run_approval_by_source.police_journal",
        "holdout.qa_reserve",
        "holdout.duty_precedent_articles",
        "holdout.duty_precedent_max",
        "holdout.study_sample_limit",
        "holdout.study_full_run_approval",
        "qa.trustbench_exception.sources",
        "clean.open_groups",
        "convert.pdf_digits.min_digits",
        "convert.digits_full_run_approval_by_source",  # H20 A8: 실행 정체 밖의 원천별 승인 자리
        "mix.title_answer_alert_share",  # 제목 열쇠 알림 구현, 산출물 정체 밖
        "mix.excluded_sources",  # H22 prep.md §19.3: 이전 정제·파생 산출의 한국어 웹 유입 차단
        "base_model.models.cross-family-1",  # D2-0383 ②: 옛 other-family-le9b 자리의 중립 이름 + 등록부 선언 항목(arch·chat_template·thinking·released·license) — 어느 run 도 안 읽음
        "base_model.training_licenses",  # D2-0388: 학습 후보 허용 라이선스(ckpt.md §13.4 ⑥) — 어느 run 도 안 읽음(ckpt gate 구현 회차)
        "base_model.fetch_enabled",  # ckpt.md §13.2: 모델 내려받기 단계 승인 스위치 — 어느 run 도 안 읽음(ckpt fetch 구현 회차)
        "compute.train_memory_headroom_share",  # ckpt.md §13.4 ⑤: 장비 칸의 활성값 여유 몫(사람 값, null) — 어느 run 도 안 읽음
        "stop_rule.trend_rule",  # verdict.md §4: 「추세가 양이 아님」의 정의(사람 값, null) — 2026-11-06 레시피 연결로 prereg_oc·prereg run 이 params_from_config 로 읽음(READ_NEW_KEYS)
        "base_model.models.qwen3-8b-base",  # D2-0408 ②: 1차 실모델 시험 등록부 선언 칸(arch·chat_template·thinking·released·license·tokenizer.doc_sep_token) — 모델 받기·반입 run 이 읽음
        "base_model.models.qwen3.5-9b-base",  # D2-0408 ②: 위와 같음
        "base_model.models.gemma-4-12b",  # D2-0408 ②: 기준점 등록부 선언 칸(구분 토큰 없음 — D2-0407) · D2-0716 ①(GP-w): tokenizer.doc_sep_token "<eos>" 더함(주 모델 — 학습 후보 용도 필수, 이 덩이 선언 안이라 줄 없음)
        "mix.compare_doc_sample_share",  # D2-0432 ②: 후보 비교 학습 자료 문서 표집 몫 — compare_mix run 이 doc_sample_share 로 읽음(READ_NEW_KEYS)
        "mix.compare_doc_sample_seed",  # D2-0432 ②: 같은 표집 seed — compare_mix run 이 doc_sample_seed 로 읽음(READ_NEW_KEYS)
        "holdout.dev_suites.polqa_v1",  # D2-0434: 기출 개발용 묶음 — holdout_dev run tune 이 external_dev 로 읽음(READ_NEW_KEYS)
        "holdout.dev_suites.bench_kmmlu_redux",  # D2-0434: 일반 능력 개발 묶음 — holdout_dev run general 이 external_dev 로 읽음(READ_NEW_KEYS)
        "bench.fewshot.sensitivity_seeds.seed_a",  # D2-0434 ①: 시드 민감도 — baseline_tune_fs_s1
        "bench.fewshot.sensitivity_seeds.seed_b",  # baseline_tune_fs_s2
        "bench.fewshot.seed",  # D2-0434 ①: 예시 고르기 시드 — baseline_*_fs run 이 fewshot_seed 로 읽음(READ_NEW_KEYS)
        "holdout.near_dup",  # D2-0448·0452: 질문 근접 중복 경계(사람 값 Q2-164, 배포 값 null — 값이 하나라도 null 이면 두 run 모두 시작 전 거부(param_value_missing)) — holdout_v01·holdout_v01_gen run 이 near_dup 으로 읽음(READ_NEW_KEYS)
        "holdout.giant_component_max_share",  # D2-0448·0452: 거대 성분 경보 몫(사람 값 Q2-097, 배포 값 null) — holdout_v01 run 이 giant_component_max_share 로 읽음(READ_NEW_KEYS)
        "holdout.scored_tasks_tier",  # D2-0449 ②·0452: 채점형 2과제 묶음의 tier(main) — holdout_v01 run 이 scored_tier 로 읽음(READ_NEW_KEYS)
        "holdout.final_aux_gate_ids_sha256",  # D2-0440 ①·0452: 보류 gate 목록 sha256 고정 기록 — holdout_v01 run 이 gate_ids_sha256 으로 읽음(READ_NEW_KEYS)
        "holdout.final_full_run_approval",  # D2-0452: 봉인 묶음 0.1판 전체 실행 승인(배포 값 null, 승인 자리 — 실행 열쇠 밖) — holdout_v01 run 이 full_run_approval 로 읽음(READ_NEW_KEYS)
        "holdout.final_gen_full_run_approval",  # D2-0452: 생성 갈래 전체 실행 승인(배포 값 null) — holdout_v01_gen run 이 full_run_approval 로 읽음(READ_NEW_KEYS)
        "synth.generation",  # D2-0441~0443: 생성 도구 공통(chunk_pilot·rephrase_pilot 이 읽음 — 잎 전부 한 키)
        "chunk",  # D2-0438 ②: 조각 상한(chunk run 의 max_chars)
        "rephrase",  # 다르게쓰기 파일럿(rephrase_pilot 의 variants·styles·audiences·law_variant_kinds)
        "qagen",  # CPT 용 QA 생성(qagen_pilot 이 읽음)
        "sftgen",  # 지시학습용 근거 인용 문답 생성(sftgen_first_look 이 읽음 — config/sftgen.yaml, 계약 docs/tools/sftgen.md §12.1)
        "base_model.models.qwen3-5-122b-a10b",  # D2-0441: 생성 모델 등록부(each_model use generator)
        "base_model.models.solar-open-100b",  # D2-0441: 위와 같음
        "base_model.models.gpt-oss-120b",  # D2-0453: 218번 서버가 Solar 대신 서빙 — 생성·교차 판정 모델
        "baseline.smoke_models",  # D2-0416: 실모델 평가 연결 확인 모델 목록(레시피 model_smoke_*)
        # 2026-11-16 데이터 구성 갱신(D2-0489·D2-0500·D2-0501 — contract-designer 가 선언을 맞춤, 시험 정본 관리는 test-engineer 몫): 다섯 키 모두 어느 run 도 안 읽음
        "sft.general_safety_sources",  # D2-0501 ①: 지시학습 안전 원천 목록(mix 다음 판이 읽을 자리)
        "sft.mix.generated_share_max",  # D2-0501 ①: 도메인 몫 안 생성분(sftgen) 상한(mix 다음 판)
        "rl.report_abstention_rate",  # D2-0501 ①: 강화학습 전후 기권률 보고(rl·eval 계약 회차)
        "eval.main_table_first_row",  # D2-0501 ①: 주 결과 표 첫 줄 = 사람 저작만(verdict 재정의 회차)
        "eval.item_forms",  # D2-0500·D2-0501 ②(Q2-173): 사례 적용 표지 확인 시트·통과 기준(eval 구현 회차 F1 — 잎 전부 한 키)
        # 2026-11-17 열린 결정 일괄(사람 결정 D2-0522·D2-0523 — contract-designer 가 선언을 맞춤, 시험 정본 관리는 test-engineer 몫): 아래 열하나 모두 어느 run 도 안 읽음(mix 판 7 구현 회차 M1·M2 가 읽음 — mix.md §19 표 A·C, 새 두 키는 A23·C9a)
        "cpt.epochs_group",  # D2-0522 Q2-175 ②: 원천 → 반복 그룹 표
        "cpt.qa_answer_render",  # D2-0522 Q2-175 ⑤: CPT 문답 답 꼴 span_sentence
        "cpt.qa_type_caps",  # D2-0213 값을 키로(D2-0522 Q2-175 ① 「모델 생성 ≤30% 유지」) — 잎 전부 한 키
        "cpt.precedent_low_relevance_max_share",  # D2-0523 Q2-008: 저관련 판례 합 ≤ 판례 그룹 10%(잠정)
        "mix.share_tolerance",  # D2-0522 Q2-177: 실현 몫 허용 오차 — 잎 전부 한 키
        "mix.sft_total_records",  # D2-0522 Q2-176 ①: null = 최대를 계산해 보고하고 거부 · 〔2026-11-30 D2-0859 — D2-0826 ① 절차 ⓑ〕 값 190542(sft_main null 보고의 「반복 없이」 최대; 새 키라 CHANGED 가 아니라 여기)
        "mix.sft_max_repeats",  # D2-0522 Q2-176 ②: 2 · 〔2026-11-30 D2-0862 사람 결정(질문 ⓡ)〕 2 → 1(반복 없는 최대 그대로 — 새 키라 여기)
        "replay.channel_sources",  # D2-0522 Q2-175 ⑥: 되새김 원천 → 채널 표 — 잎 전부 한 키
        "sft.mix.safety_refuse_share",  # D2-0522 Q2-176 ④: 거절:무해 1:1(D2-0068 ④)을 키로
        "sft.mix.admin_doc_reading_max",  # D2-0523 Q2-077 ②: 도메인 독해 안 행정문서 ≤0.15
        "synth.qa_share_unit",  # D2-0523 Q2-158 (가): 꼴 몫 상한의 셈 단위 items
        "trainset",  # trainset 구현 회차 6 배선(2026-11-18 — 계약 docs/tools/trainset.md §10): 학습 과제 변환 설정 덩이(config/trainset.yaml — 잎 전부 한 키). trainset_build_<원천>·trainset_sheet_* run 이 읽음(READ_NEW_KEYS)
        "mix.seed",  # D2-0525 후속(mix 판 7 §19.1 A21b): 혼합 순서의 결정적 seed(설계 범위 값) — 어느 run 도 안 읽음(배선 회차 전)
        "rl.mix.max_tasks_per_exposure_key",  # D2-0532 ①(mix 판 7 §19.1 D4): 노출 열쇠당 강화학습 과제 상한 30 — mix rl 이 읽음, 레시피 rl run 은 아직 없음(어느 run 도 안 읽음)
        "sft.mix.domain_sources",  # D2-0522 Q2-176 ⑥·D2-0525 ③: 도메인 닫힌 목록 — 값 null(trainset 실산출 뒤 정함) — 어느 run 도 안 읽음
        "sft.mix.general_source_caps",  # D2-0525 ④(Q2-179): Magpie-Ko ≤ 일반 몫 0.5 · D2-0654 ⑥(Q2-238, 배선 TB-w 2026-11-23): 017 aihub_news_mrc ≤ 0.10 — 잎 전부 한 키(새 잎은 이 키로 접힘). 읽는 run: sft_main·sft_instruct_start(산출 없음)
        # 2026-11-20 사전학습 계획(사람 결정 D2-0562·D2-0563 — contract-designer 가 선언을 맞춤, 시험 정본 관리는 test-engineer 몫): 둘 다 어느 run 도 안 읽음(cpt 판 3 구현 회차)
        "cpt.training",  # D2-0563 ②~⑥: 본 크기 학습 값(일정·길이·마스킹·메모리·체크포인트·망각 경보·출발 전 점검) — 잎 전부 한 키, docs/tools/cpt.md §15
        "compute.gpu_peak_bf16_tflops",  # cpt 판 3 출발 전 점검의 MFU(장비 값 — D2-0429 한 곳), docs/tools/cpt.md §15.9 ⑥
        "cpt.epochs_max.admrul_attachment",  # D2-0563 ①(mix 판 8 M4 — mix.md §27.4·§27.8 ③): 행정규칙 첨부 반복 1회 — mix blend 가 읽음, 레시피 blend run 은 아직 없음(어느 run 도 안 읽음). 짝 그룹 원소 cpt.epochs_group.admrul_attachment 는 위 cpt.epochs_group 한 키에 접힘
        "stop_rule.prereg_enabled",  # 단계 3 레시피 연결(D2-0395): 사전 등록 두 단계(prereg_oc·prereg)의 켜짐 스위치(배포 값 false) — enabled_by 로 읽힘(건너뜀 이유 문구에 값이 들어가므로 옛 사본에도 같은 값)
        # 2026-11-20 외부 평가 벤치 반입(사람 결정 D2-0572 — ingest 판 19 §25, 단계 intake_bench): 켜기 넷(enabled_by)·내려받기 명세·원천 칸 거름(params_from_config — 잎 전부 한 키)
        "sources.use.bench_haerae",
        "sources.use.bench_hrm8k",
        "sources.use.bench_mmlu_pro",
        "sources.use.bench_kite",
        "sources.fetch",
        "sources.record_filters",
        # 2026-11-21 v1 최종 결과 반영(사람 결정 D2-0579 — contract-designer 가 선언을 맞춤, 시험 정본 관리는 test-engineer 몫): 모두 어느 run 도 안 읽음
        #   (공식 지시 모델 항목은 each_model 기준점 run qwen3-8b-instruct 가 읽지만 그 run 은 등록 전 「모델 미정」으로 막혀 있었음 — 끝난 산출 없음; 짝 표는 등록부 밖 새 키라 qwen3-8b-base run 들의 열쇠 불변)
        "base_model.models.qwen3-8b-instruct.arch",  # D2-0579 [1]: 공식 Qwen3-8B 지시 모델 판 고정 등록(평가·반입 선언 항목)
        "base_model.models.qwen3-8b-instruct.chat_template",
        "base_model.models.qwen3-8b-instruct.thinking",
        "base_model.models.qwen3-8b-instruct.released",
        "base_model.models.qwen3-8b-instruct.license",
        "base_model.models.qwen3-8b-instruct.tokenizer",
        "base_model.deploy_start",  # D2-0579 [1]·D2-0580: 배포 후보 갈래 출발 모델 자리(사람 값 Q2-214 — null)
        "base_model.instruct_pairs",  # D2-0579 [1]: 기반 → 공식 지시 짝 표(등록부 칸 instruct_pair 대신 — 기존 run 열쇠를 바꾸지 않게)
        "eval.validity",  # D2-0579 [3]: 학습 전 평가 하네스 관문(eval.md §27)
        "sft.response_form",  # D2-0579 [2]: 짧은 근거 + 답 줄 · 재작성 모델 · 정답 일치분만
        "sft.instruct_start",  # D2-0579 [1]: 배포 후보 갈래의 가벼운 지시학습(분량·학습률 탐침·바퀴)
        "sft.alarm",  # D2-0579 [5]: 지시학습 멈춤 기준·기반 출발 짧은 파일럿
        "sft.merge_gate",  # D2-0579 [7]: 병합 갈래 관문
        "rl.report_thinking",  # D2-0579 [6]: 강화학습 보고 주 채점 생각 끔(D2-0565 ③ 갱신)
        "experiments.arms.instruct_light_sft_rl",  # D2-0579 [1]: 배포 후보 갈래 C
        "experiments.arms.cpt_then_sft_replay0",  # D2-0579 성공 기준: 되새김 0 갈래(파일럿 비교)
        "experiments.success_criterion",  # D2-0579 성공 기준(사람 값 Q2-211 — null)
        "experiments.selection",  # D2-0579 선택 규칙 sel-1 의 망각 허용 폭(사람 값 Q2-213 — null)
        # 2026-11-21 D2-0584 반영(contract-designer — 시험 정본 관리는 test-engineer 몫): 둘 다 어느 run 도 안 읽음(새 도구 명령·측정 단계가 생길 때 읽음)
        "base_model.model_choice",  # D2-0584 ⑧: 두 갈래 모델 고르는 법(지시 모델 후보 생성 채점 → 개발 기출 최고) — primary·deploy_start 는 측정 뒤 사람이 적음
        "cpt.chatvec",  # D2-0584 ①: 학습 없는 병합 진단 시험 값(계수 0.5·1.0 · 이른 지점 0.5B) — cpt 새 명령 chatvec(C-mg)이 읽음
        "cpt.closed_book_qa",  # D2-0671 ①·D2-0672(2026-11-24): 사전학습 문답은 모든 원천에서 닫힌 책 — mix MX-cb·cpt C-cb 가 읽음, 그 전에는 어느 run 도 안 읽음(mix 소유 접두 밖)
        # 2026-11-21 D2-0587·D2-0588·D2-0590·D2-0592 반영(contract-designer — 시험 정본 관리는 test-engineer 몫): 모두 어느 run 도 안 읽음(cpt C-lora · sft S0 · 파일럿 배선 회차)
        "base_model.models.qwen3-14b-base",  # D2-0593: 이번 주기 후보 Qwen3-14B 기본 — 새 등록부 항목(반입 때 고정 · each_model 목록에 없어 run 없음) — 잎 전부 한 키
        "cpt.lora_arm",  # D2-0587 ③·D2-0590: 시범 2×2 의 LoRA 사전학습 값(사전 파일럿 R16-4 출발 — r 256·alpha 512·정점 1e-4, 걸음 크기 Q2-218) — 잎 전부 한 키
        "sft.lora_arm",  # D2-0590: 시범 2×2 의 LoRA 지시학습 값(R16-4 — 학습률 2e-5·2바퀴) — 잎 전부 한 키
        "experiments.arms.lora_cpt_lora_sft_replay0",  # D2-0590·D2-0592 (2)
        "experiments.arms.lora_cpt_full_sft_replay0",  # D2-0590·D2-0592 (3)
        "experiments.arms.full_cpt_lora_sft_replay0",  # D2-0590·D2-0592 (4)
        "experiments.arm_changes.cpt_then_sft_replay0",  # D2-0579·D2-0590 (1): 바꾸는 요인 — 잎 전부 한 키
        "experiments.arm_changes.lora_cpt_lora_sft_replay0",  # D2-0590: 새 요인 cpt_method·sft_method — 잎 전부 한 키
        "experiments.arm_changes.lora_cpt_full_sft_replay0",
        "experiments.arm_changes.full_cpt_lora_sft_replay0",
        # 2026-11-21 D2-0597·D2-0598 반영(contract-designer — 시험 정본 관리는 test-engineer 몫): Qwen3 4B·14B 판 고정 등록 — 등록부 선언 칸(평가·반입·학습 후보 용도).
        #   기준점·반입 run(qwen3-4b-base·qwen3-4b-instruct·qwen3-14b-instruct)이 읽지만 등록 전 「모델 미정」으로 막혀 있었음 — 끝난 산출 없음 ㉠ status 2026-11-21. 갈래 이름 하나는 어느 run 도 안 읽음
        "base_model.models.qwen3-4b-base.arch",  # D2-0597: 고정 판 config.json·README·틀에서 읽은 선언 칸
        "base_model.models.qwen3-4b-base.chat_template",
        "base_model.models.qwen3-4b-base.thinking",
        "base_model.models.qwen3-4b-base.released",
        "base_model.models.qwen3-4b-base.license",
        "base_model.models.qwen3-4b-base.tokenizer",
        "base_model.models.qwen3-4b-instruct.arch",  # D2-0597: 고정 판 config.json·README·틀에서 읽은 선언 칸
        "base_model.models.qwen3-4b-instruct.chat_template",
        "base_model.models.qwen3-4b-instruct.thinking",
        "base_model.models.qwen3-4b-instruct.released",
        "base_model.models.qwen3-4b-instruct.license",
        "base_model.models.qwen3-4b-instruct.tokenizer",
        "base_model.models.qwen3-14b-instruct.arch",  # D2-0597: 고정 판 config.json·README·틀에서 읽은 선언 칸
        "base_model.models.qwen3-14b-instruct.chat_template",
        "base_model.models.qwen3-14b-instruct.thinking",
        "base_model.models.qwen3-14b-instruct.released",
        "base_model.models.qwen3-14b-instruct.license",
        "base_model.models.qwen3-14b-instruct.tokenizer",
        "base_model.models.gemma-4-12b-it.arch",  # 사람 요청 2026-11-23(측정 전용 — base_model.model_choice.measure_only 는 base_model.model_choice 로 접힘): 고정 판 config.json·README·틀에서 읽은 선언 칸 — 반입·측정 run 이 읽음(전에 run 없음 또는 「모델 미정」 막힘)
        "base_model.models.gemma-4-12b-it.chat_template",
        "base_model.models.gemma-4-12b-it.thinking",
        "base_model.models.gemma-4-12b-it.released",
        "base_model.models.gemma-4-12b-it.license",
        "base_model.models.qwen3.5-9b.arch",  # 사람 요청 2026-11-23(측정 전용 — base_model.model_choice.measure_only 는 base_model.model_choice 로 접힘): 고정 판 config.json·README·틀에서 읽은 선언 칸 — 반입·측정 run 이 읽음(전에 run 없음 또는 「모델 미정」 막힘)
        "base_model.models.qwen3.5-9b.chat_template",
        "base_model.models.qwen3.5-9b.thinking",
        "base_model.models.qwen3.5-9b.released",
        "base_model.models.qwen3.5-9b.license",
        "experiments.arms.cpt_then_sft_rl",  # 감사 TC6 · D2-0588 ①: B1 + 강화학습 갈래 이름(배포 후보 고르기의 B1 쪽)
        # 2026-11-21 casegen 배선 회차 CG3(contract-designer — 시험 정본 관리는 test-engineer 몫): casegen_offense_sheet·casegen_first_look·casegen_first_look_sheet 가 읽음(새 단계 — 끝난 산출 없음)
        "casegen",  # casegen.md §9·§20: min_facts_chars·questions_per_case·forms·offense_table_review·first_look_units·sheet_frames — 잎 전부 한 키
        "synth.case_application",  # D2-0554 ③·D2-0555 ①: name_blocklist(BL 회차 전 null)·copy_max_chars 30·record_evidence_min 「3 중 2」 — casegen_first_look 이 읽음(eval GV4 도 같은 잎)
        "synth.generated_mcq",  # D2-0555 ①: longest_option_max 0.30 — casegen_first_look 이 읽음(eval GV4 도 같은 잎)
        # 2026-11-26 배선 회차 EG-w(contract-designer — examgen.md §9·§10 · trainset.md §22.22.5): 거짓 보기 생성 설정 덩이(config/examgen.yaml — 잎 전부 한 키).
        #   examgen_<원천> 넷이 true_vet·anchor_quota 를 읽음(READ_NEW_KEYS) · pilot_anchors·subject_targets 는 읽는 run 없음(UNREAD_NEW_KEYS)
        "examgen",
        # 2026-11-22 mix 판 9 구현 회차 MX-rw(mix.md §31.4·§31.10 — 처분 [config_reads] 와 한 커밋): C 갈래 혼합 S_C 의 두 값 — mix sft-instruct-start 가 읽음,
        #   그 명령을 부르는 레시피 단계는 아직 없음(배선 회차 — 조율자)이라 어느 run 도 안 읽음
        "sft.mix.instruct_start_police_share_min",  # D2-0603 ②·D2-0608: 0.80(전체 기준)
        "sft.mix.instruct_start_general_ratio",  # 0.10 확정(D2-0625 — config 주석과 같음; 옛 주석 「Q2-230 사람 확인 대기」는 낡음, 감사 SM6)
        # 2026-11-22 배선 회차 A0-w(contract-designer — eval.md §32 · D2-0638): 새 단계 watch_suite·a0_gen_*·a0_validity·forgetting_probe 가 읽음(새 단계 — 끝난 산출 없음)
        "eval.final_qc.seed",  # §32 ① (마): 품질 확인·probe·watchsuite 공통 씨앗 "fqc-v01"(final_qc 의 나머지 잎은 주석 — QCW)
        "eval.generation",  # §32 ① (마): 생성 채점 실행 값(scoring·engine·thinking "off") — 잎 전부 한 키
        # 2026-11-24 배치 불변 정책 배선(contract-designer — eval.md §39): 측정 전용 생성 채점 a0m_gen_* 여섯이 읽음(끝난 산출 없음 — 실패한 표본 시도뿐)
        "eval.measure_only.batch_invariant",  # best_effort(측정 전용만 — a0_*·ev_* 는 기본 required)
        # 2026-11-22 배선 회차 R2·MX-w(contract-designer — respgen.md §17 · docs/design/qwen3-4b-current-server.md §9): 새 단계 respgen_<원천>·sft_main·sft_instruct_start 가 읽음(새 단계 — 끝난 산출 없음)
        "sft.respgen",  # respgen.md §14 주석 → 실키: batch 256·seed 0·sample_per_source 1000·include_general_mrc true — 잎 전부 한 키
        "sft.mix.police_share_extra_targets",  # 덧붙임 목록 [law_statute_qa_police](D2-0628 ① · mix.md §33.4 ② — casegen 은 D2-0634 로 뺌)
        "sft.mix.police_statute_ids_path",  # 경찰 출제 법령 목록 파일(D2-0628 ① — mix MX-ps)
        "sft.mix.police_statute_ids_sha256",  # 위 파일 sha256(고정)
        # 2026-11-22 배선 회차 S5(contract-designer — sft.md §35 · docs/design/qwen3-4b-current-server.md §11): 새 단계 sft_pre_*·sft_short_*·sft_c_*·sft_b1_* 가 읽음(새 단계 — 끝난 산출 없음).
        #   sft.instruct_start·sft.alarm 아래의 새 잎(records_per_step·seed·lr_points · eval_points_share·pilot_share 자리 옮김 · acknowledged_pilot)은 덩이 선언 안이라 줄을 더하지 않음
        "sft.training",  # sft.md §20 주석 → 실키: lr 2e-5·records_per_step 16·schedule·seq_len 8192·short_share 0.10·resume_every_steps 500·memory(D2-0597 Q2-226·227) — 잎 전부 한 키
        # 2026-11-25 섞기 거름 넷 sq-1 배선(contract-designer — mix.md §39.5 · 원재료 감사 D2-0692 추천값): sft_main·sft_instruct_start 가 읽음(끝난 산출 없음)
        "sft.mix.excluded_tasks",  # {precedent: [reference_articles], aihub_019: [reference_articles]} — 잎 전부 한 키
        "sft.mix.drop_foreign_script",  # true
        "sft.mix.drop_span_answer_not_in_rationale",  # true(오탐에 가까운 몫 약 3분의 1 — 조율자 처분 켬, mix.md §39.6 ①)
        "sft.mix.addenda_question_sources",  # [police_manual]
        # 2026-11-27 Gemma-4-12B LoRA 탐색 배선(contract-designer — D2-0710 ① · docs/design/qwen3-4b-current-server.md §14): 새 단계 *_gemma* 가 읽음(끝난 산출 없음)
        "cpt.gemma_lora",  # seq_start_bos doc_prefix(잠정 — 점검 ⑧ 뒤 조율자 확정) · 〔V1-fail-design〕 lr_peak null · lr_probe{lr1,lr2,lr3} · decay_floor hundredth — 잎 전부 한 키
        "experiments.gemma_lora",  # it_start false(지시 출발 사전학습과 하류의 스위치 — BOS 회차 뒤 사람, Q2-241) — 잎 전부 한 키
        "sft.gemma_lora",  # instruct_lineage_lr null(지시→CPT→SFT 학습률 — 사람이 C 사슬 평가 뒤) · records_share 1.0(V1-fail-design — 조율자 판단 ⓑ) — 잎 전부 한 키
        # 2026-11-28 주 모델 Gemma-4-12B 배선 GP-w(contract-designer — D2-0716 ① · docs/design/qwen3-4b-current-server.md §15): 새 단계 *_gemma(full) 가 읽음(끝난 산출 없음)
        "cpt.gemma_full",  # lr_peak null(Gemma 정점 학습률 — 탐침 뒤 사람) — 잎 전부 한 키
        "experiments.gemma_repro",  # success{exam_rel_gain_min 0.10 · general_rel_drop_max 0.10}(D2-0728 ② — 첫 실험 성공 기준, 상대) — 읽는 run 없음 — 잎 전부 한 키
        "sft.gemma_full",  # instruct_lineage_lr null(지시→CPT(full)→SFT 학습률 — 사람이 G1 평가 뒤) — 잎 전부 한 키
        # 2026-12-03 T3 어댑터 비병합 배선(contract-designer — eval.md §42 · D2-0927 N2): 새 단계 ev_sft_alpha_it_gemma 의 α run 이 읽음(끝난 산출 없음)
        "eval.adapter_scales",  # {a075 0.75, a050 0.5} — 잎 전부 한 키
        # 2026-12-03 N3 응답 분포 축 배선 N3-w(contract-designer — respgen.md §22·§24 · mix.md §42·§44 · 사람 결정 D2-0933): 새 단계 respgen_selfrw_gemma·respgen_selfgen_gemma·mix_sft_overlay_it5 가 읽음(끝난 산출 없음)
        "sft.selfrw",  # max_new 1024·facts_keep_min 1.0·on_fail keep_original·replay_share 0.10·replay_share_rewrite_only 0.0·replay_weights·replay_take·sample 200·sample_selfgen 50 — 잎 전부 한 키
        # 2026-12-03 사전학습 자료 구성 시범 배선 CPR-w(contract-designer — mix.md §46 · cpt.md §15.48 · 사람 결정 D2-0948): 새 단계 blend_pilot_relevance·cpt_*_relevance_gemma 가 읽음(끝난 산출 없음)
        "cpt.relevance_pilot",  # blend_ready false·doc_sample_share 0.08·relevance(등급·목록·규칙·원천 기본)·cross_source_judgments·anneal_qa_share 0.25·qa_form_group_caps·lr_peak null(Q2-252)·decay_floor hundredth — 잎 전부 한 키
    }
    | CLEAN_V2_KEYS
)  # 나누기 이후 계약이 더한 키(선언 집합 — 여기 없는 키가 더해지면 실패): 앞 둘은 ingest.md §22.5·spine.md §5.20 ④(어느 run 도 안 읽음), 다음 여섯은 경찰 문서 PDF 3 run 의 표본 수·승인 자리, 그 다음 다섯은 pbench 판 4 연구용 보존 목록(run study 가 읽음 — pbench.md §17.11 ⑦; qa_reserve 는 원천별 표라 그 아래 잎 전부가 한 키), 그 뒤 하나는 신뢰성 벤치 배선(ingest 설정 `qa.trustbench_exception` 안의 대상 원천 목록 — run study 가 eval_use_sources 로 읽음, pbench.md §17.12 ⑪), 끝 둘은 정제 판 2 배선: `clean.open_groups`(원천 묶음 스위치 — 정제·가로지름 run 의 enabled_by, prep.md §17.20·§17.28 ⑩; 값은 실행 열쇠 밖, 읽히긴 함)와 `convert.pdf_digits.min_digits`(변환 쪽 숫자 명령의 문턱 — 레시피 convert_digits 여섯 run 의 params_from_config, §17.28 ⑦; 읽는 run 이 있으므로 UNREAD 에 넣지 않음)
CHANGED_VALUES_SINCE_BASE = {
    "sources.use.doaj",
    "base_model.models.qwen3-8b-base.revision",  # D2-0408 ②: 1차 실모델 시험 — 받을 판 고정
    "base_model.models.qwen3.5-9b-base.revision",  # D2-0408 ②: 위와 같음
    "synth.rephrase.min_chars",  # D2-0454: 조각·생성 하한 500 → 800(사람 결정 2026-11-13)
    "sft.mix.police_share_min",  # D2-0487 ⑦: 0.25 → 0.40 · D2-0603 ②: 0.40 → 0.60 — 읽는 run = sft_main(배선 MX-w 2026-11-22 — 새 단계)
    "sft.general_ratio",  # D2-0826 ④(SFT-contract 2026-11-29 — 첫 Gemma 실험 한정 잠정 완화): 0.3 → 0.10 — 읽는 run = sft_main(산출 없음 — 낡음 없음) · 일반·안전 변환 뒤 복귀(mix.md §41)
    "sft.general_safety",  # D2-0826 ④: 0.03 → 0.0(안전 몫 0 허용 — 첫 실험 한정) — 읽는 run = sft_main·sft_instruct_start(산출 없음)
    "compute.gpus",  # D2-0715 ③: 2 → 8(새 서버 A100 80GB ×8 — 857788c 에서 선언 줄이 빠져 있던 것을 GP-w 가 더함) — 읽는 run = model_gate(전체 학습 가능 판정)·학습 run 의 gpus·num_gpus
    "base_model.replication",  # D2-0716 ① 뒤(설계 범위 — 값은 사람 재질문): [] → [qwen3-4b-base](옛 주 모델 = Qwen 4B 비교·재현 줄) — 읽는 run = forgetting_probe base(each_model — 끝난 qwen3-4b-base run 열쇠 그대로)
    "base_model.primary",  # D2-0635·D2-0636: null → qwen3-4b-base(Qwen3-4B 가 첫 전 과정 모델 — 이 서버) — 읽는 run = forgetting_probe base(A0-w)·respgen_<원천>(R2) — 모두 새 단계 · D2-0716 ①: → gemma-4-12b(주 모델 Gemma — 이제 읽는 run 없음: forgetting_probe base 는 replication 을 읽음, respgen 은 짝 표 qwen3-4b-base 칸을 이름으로)
    "experiments.primary_size_arms",  # D2-0635·D2-0636(시범 = 2×2 네 갈래): [sft_only, cpt_then_sft, learning_curve] → 2×2 넷 + sft_only + learning_curve — 어느 run 도 안 읽음
    "synth.rephrase_replace_repeat_share.core",  # D2-0511 ①: 0.5 → 0.0(대량 1단계에서 다르게쓰기 뺌)
    "base_model.models.gemma-4-12b.revision",  # D2-0408 ②: 위와 같음
    "base_model.models.gemma-4-12b.repo",  # D2-0408 ②: 확인 전 null → v1 에서 CPT 가 확인된 바탕 모델 저장소(google/gemma-4-12B)
    "compute.network_stages",  # D2-0441 ②: 생성 파일럿 둘(rephrase_pilot·qagen_pilot) — 원격 끝점만
    "base_model.candidates",  # D2-0383 ②: 목록 안 이름 other-family-le9b → cross-family-1(어느 run 도 안 읽음) · D2-0716 ①: gemma-4-12b 더함(each_model — fetch_models·model_import·model_gate 의 gemma-4-12b run: 반입 둘은 용도가 후보로 바뀌어 낡음, 관문은 새 run)
    "sft.mix.police_share_targets",  # D2-0487 ⑦: 경찰 몫 이름 넷 더함(sftgen_law·sftgen_admrule·sftgen_manual·sftgen_textbook — sftgen_first_look 이 share_tags_known 으로 읽음)
    "sft.general_sources",  # D2-0501 ①: pending → 일반 지시 원천 일곱(sources.toml 행 이름) — 어느 run 도 안 읽음(test-engineer 몫 표시: contract-designer 가 2026-11-16 맞춤)
    "rl.control_arms",  # D2-0489 [6]·D2-0501 ①: 거절 표집 재지시학습 갈래 rejection_sampling_sft 더함 — 어느 run 도 안 읽음
    "holdout.external_benchmarks",  # D2-0489 [3]·D2-0501 ①: HRM8K·MMLU-Pro 더함(반입 전) — 어느 run 도 안 읽음
    "sft.mix.long_response_max_tokens",  # D2-0522 Q2-176 ③: pending → none(「상한 없음」을 사람이 고름 — 숫자 값은 Q2-088, P6 뒤) — 어느 run 도 안 읽음
    "cpt.replay_ratio",  # D2-0603 ①: 0.25 → 0.0(본 CPT 기본 되새김 0 — 도메인 최대) — 읽는 run = blend_main·blend_pilot(배선 MX-w 2026-11-22 — 새 단계)
    "cpt.lr_peak_candidates",  # D2-0563 ③: 학습률 탐침 점 [1e-5, 2e-5, 5e-5] → [2e-5, 5e-5, 1e-4] — 어느 run 도 안 읽음(탐침 배선 회차)
    "base_model.models.qwen3-8b-instruct.repo",  # D2-0579 [1]: null → Qwen/Qwen3-8B(공식 지시 모델 — 이 기계 HF 캐시 판)
    "base_model.models.qwen3-8b-instruct.revision",  # D2-0579 [1]: null → b968826d…(판 고정)
    "base_model.models.qwen3-4b-base.revision",  # D2-0597: null → 906bfd4b…(사람이 내려받은 HF 캐시 판 고정)
    "base_model.models.qwen3-4b-instruct.repo",  # D2-0597·D2-0598: null → Qwen/Qwen3-4B(4B 짝 지시 — 2507 판 아님)
    "base_model.models.qwen3-4b-instruct.revision",  # D2-0597: null → 1cfa9a72…
    "base_model.models.qwen3-14b-instruct.repo",  # D2-0597: null → Qwen/Qwen3-14B
    "base_model.models.qwen3-14b-instruct.revision",  # D2-0597: null → 40c06982…
    "base_model.models.gemma-4-12b-it.repo",  # 사람 요청 2026-11-23(측정 전용): null → google/gemma-4-12B-it(이 기계 HF 캐시 판)
    "base_model.models.gemma-4-12b-it.revision",  # 같은 요청: null → 43c9d014…
    "base_model.models.qwen3.5-9b.revision",  # 사람 요청 2026-11-23(측정 전용): null → c2022362…
    "project.vertical_slice",  # D2-0459 ④: 옛 세로 한 줄(v0 배선 사슬) 은퇴 — true → false(holdout_ids v0 를 끔; 나머지 은퇴 단계는 흐름 uses 에서 뺌)
}  # 옛 기준 이후 사람 결정으로 값이 바뀐 키(선언 집합 — 여기 없는 키의 값이 바뀌면 실패): sources.use.doaj true→false(「DOAJ 제외」). 나누기만의 효과를 보려고 옛 사본에도 지금 값을 같게 둔다
REMOVED_KEYS_SINCE_BASE = {
    "clean.page_roles_drop",
    "clean.keep_law_footnotes",
    "clean.dedup",
    "clean.mask_tag_density_max",
    "base_model.models.other-family-le9b",  # D2-0383 ②: cross-family-1 로 이름 바꿈(어느 run 도 안 읽음)
    "cpt.long_doc_ratio",  # D2-0522 Q2-175 ④: 뜻이 정해진 적 없는 「긴 문서 비율」을 지움(어느 run 도 안 읽음 — 긴 문서 몫은 혼합 보고로만)
    # mix 판 7 §19.1 표 F(D2-0525 후속) — 대체·흡수된 옛 키 넷, 어느 도구·run 도 안 읽음(㉠ 2026-11-18 grep)
    "cpt.instruction_mix_ratio",  # D2-0212 의 instruction_mix_per_1k_source_tokens 로 대체
    "synth.rephrase_replace_repeat_share.with_generated",  # D2-0210 ④ 로 B1 에 흡수
    "synth.rephrase_k_default",  # 옛 「사실당 재서술 수」 — D2-0210 ④ 뒤 양은 rephrase_replace_repeat_share
    "synth.rephrase_k_candidates",  # 위와 같음
}  # 기준 이후 설정에서 **지워도 되는** 판 1 키 넷(prep.md §17.12 끝줄 — 판 2 는 읽지 않음, 지우는 일은 이 시험 기준선과 같은 커밋). 지금 clean.yaml 에 남아 있어도·지워져도 통과하고, 여기 없는 키가 사라지면 실패. 이 넷을 어느 run 도 읽지 않는지도 같이 봄
BASE_COMMIT = "88d6767"  # 설정을 나누기 전 마지막 커밋(옛 단일 config.yaml 의 정본 — HEAD 는 나눈 판이라 기준이 못 됨)
UNREAD_NEW_KEYS = {
    "compute.jobs_memory_floor_gb",  # 읽는 쪽은 spine runner(병렬 수 계산) — 레시피 run 은 안 읽음
    "examgen.pilot_anchors",  # EG-w: 시범 명령 줄 --limit 값의 정본(시범·전체가 같은 run — 설정으로 고정하면 전체도 잘림)
}
# 2026-11-06 단계 3 레시피 연결로 레시피 run 이 읽게 된 새 키 — (params_from_config 또는 enabled_by) 로 실제 읽힌다는 것을 아래 시험이 같이 확인(읽는 줄이 사라지면 실패)
READ_NEW_KEYS = {
    "sources.use.bench_haerae",  # intake_bench run bench_haerae 의 enabled_by(D2-0572 — ingest 판 19 §25)
    "sources.use.bench_hrm8k",  # intake_bench run bench_hrm8k 의 enabled_by
    "sources.use.bench_mmlu_pro",  # intake_bench run bench_mmlu_pro 의 enabled_by
    "sources.use.bench_kite",  # intake_bench run bench_kite 의 enabled_by
    "sources.fetch.bench_haerae",  # intake_bench run 의 fetch(선언 집합은 sources.fetch 한 키로 접힘)
    "sources.fetch.bench_hrm8k",
    "sources.fetch.bench_mmlu_pro",
    "sources.fetch.bench_kite",
    "sources.record_filters.bench_hrm8k",  # intake_bench run bench_hrm8k 의 record_filters
    "base_model.training_licenses",  # model_gate run 의 allowed_licenses
    "compute.train_memory_headroom_share",  # model_gate run 의 headroom_share
    "stop_rule.trend_rule",  # prereg_oc·prereg run 의 trend_rule
    "base_model.fetch_enabled",  # fetch_models run 의 enabled_by
    "stop_rule.prereg_enabled",  # prereg_oc·prereg run 의 enabled_by
    "mix.compare_doc_sample_share",  # compare_mix run 의 doc_sample_share
    "mix.compare_doc_sample_seed",  # compare_mix run 의 doc_sample_seed
    "holdout.dev_suites.polqa_v1",  # holdout_dev run tune 의 external_dev
    "holdout.dev_suites.bench_kmmlu_redux",  # holdout_dev run general 의 external_dev
    "bench.fewshot.seed",  # baseline_*_fs run 의 fewshot_seed
    "holdout.near_dup",  # holdout_v01·holdout_v01_gen run 의 near_dup
    "holdout.giant_component_max_share",  # holdout_v01 run 의 giant_component_max_share
    "holdout.scored_tasks_tier",  # holdout_v01 run 의 scored_tier
    "holdout.final_aux_gate_ids_sha256",  # holdout_v01 run 의 gate_ids_sha256
    "holdout.final_full_run_approval",  # holdout_v01 run 의 full_run_approval
    "holdout.final_gen_full_run_approval",  # holdout_v01_gen run 의 full_run_approval
    "bench.fewshot.sensitivity_seeds.seed_a",
    "bench.fewshot.sensitivity_seeds.seed_b",
    "synth.generation.seed",  # chunk_pilot·rephrase_pilot 의 seed(synth.generation 의 대표 잎)
    "chunk.max_chars",  # chunk run 의 max_chars
    "rephrase.styles",  # rephrase_pilot 의 styles(rephrase 의 대표 잎)
    "rephrase.fact_checks",  # rephrase_pilot 의 fact_checks(2026-11-12 — 극성 기록만)
    "rephrase.diversity_mode",  # rephrase_pilot 의 diversity_mode(2026-11-14 D2-0469 — 다양성 기록만)
    "rephrase.n_candidates",  # rephrase_pilot 의 n_candidates(2026-11-13 D2-0466 — 후보 3개 고르기)
    "rephrase.speech_levels",  # rephrase_pilot 의 speech_levels(2026-11-12 — 어체 한다체 통일)
    "rephrase.styles_by_stratum",  # rephrase_pilot 의 styles_by_stratum(2026-11-12 — 매뉴얼·논문 문체 제한)
    "qagen.forms",  # qagen_pilot 의 forms(qagen 의 대표 잎)
    "qagen.forms_per_span",  # qagen_pilot 의 forms_per_span(D2-0465 — 같은 사실 여러 꼴)
    "qagen.exclude_addenda",  # qagen_pilot 등의 exclude_addenda(D2-0496 — 부칙 조각 제외)
    "sftgen.forms",  # sftgen_first_look 의 forms(sftgen 의 대표 잎 — D2-0487 ①②)
    "sftgen.min_chars",  # sftgen_first_look 의 min_chars(D2-0488 ③)
    "sftgen.exclude_addenda",  # sftgen_first_look 의 exclude_addenda(D2-0493 ② — 부칙 조각 제외)
    "sftgen.first_look_units",  # sftgen_first_look 의 limit(첫 보기 20 자리)
    # 판정 방식 비교(단계 3) 배선(2026-11-15 회차 2 — 엔진 설계 §E9.10 (라), GE88): synth.generation 아래 새 잎(선언 집합은 synth.generation 한 키로 접힘)이 실제로 읽힘
    "synth.generation.dev_bundle.rephrase",  # rephrase_dev_audit 의 rounds
    "synth.generation.dev_bundle.qagen",  # qagen_dev_audit 의 rounds
    "synth.generation.dev_bundle.dir",  # 두 dev_audit 의 audit_dir(작업 폴더 기준 상대 — Q-E19)
    "synth.generation.dev_bundle.pins",  # 두 dev_audit 의 audit_pins(GE63)
    "synth.generation.judge_compare.arms.current",  # *_rejudge_current 의 judge_arm
    "synth.generation.judge_compare.arms.single",  # *_rejudge_single 의 judge_arm
    "synth.generation.judge_compare.arms.aligned",  # rephrase_rejudge_aligned 의 judge_arm
    "synth.generation.judge_compare.acceptance_drop_max_pp",  # *_judge_compare 의 채택 기준(대표 잎)
    "synth.generation.judge_compare.quality_cost_cap",  # *_judge_compare — 사람 결정 D2-0483
    "synth.generation.quality_target",  # *_judge_compare 의 quality_target
    "synth.generation.gen_cell_compare.harness",  # *_gen_single_call 의 harness(GE84)
    "synth.generation.gen_cell_compare.enabled",  # *_gen_single_call 의 enabled_by(배포 값 false)
    # 대량 생성 1단계 배선(2026-11-16 D2-0498·D2-0499 — 엔진 gc-11): *_bulk_pilot_<원천>·*_bulk_core_<원천> 이 읽음
    "synth.generation.bulk.scope_value",  # 대량 단계의 scope(all)
    "synth.generation.bulk.pilot_part.rephrase",  # rephrase_bulk_pilot_* 의 part(시범 몫)
    "synth.generation.bulk.pilot_part.sftgen",  # sftgen_bulk_pilot_* 의 part
    "synth.generation.bulk.concurrency",  # 대량 단계의 concurrency
    "rephrase.exclude_addenda",  # rephrase_bulk_* 의 exclude_addenda(D2-0498 ② — 부칙 조각 제외)
    "rephrase.held_granularity",  # rephrase_bulk_* 의 held_granularity(D2-0498 ② — 조항 단위 보존)
    "sftgen.bulk_enabled",  # sftgen_bulk_* 의 enabled_by(배포 값 false)
    # sftgen 추가 생성 배선(2026-11-22 D2-0628 ② — 계약 docs/tools/sftgen.md §26): sftgen.extra 덩이(선언 집합은 sftgen 한 키로 접힘)의 잎이 실제로 읽힘
    "sftgen.extra.enabled",  # sftgen_extra_pilot_* 의 enabled_by
    "sftgen.extra.core_enabled",  # sftgen_extra_<원천> 의 enabled_by(배포 값 false)
    "sftgen.extra.max_items_per_chunk",  # sftgen_extra_* 의 max_items_per_chunk
    "sftgen.extra.pilot_part.manual",  # sftgen_extra_pilot_manual 의 part(원천마다 같은 꼴)
    "sftgen.extra.law_ext.src_filters",  # sftgen_extra_*_law_ext 의 src_filters(법령ID = 경찰 출제 법령 목록)
    "sftgen.extra.law_ext.police_ministries",  # sftgen_extra_*_law_ext 의 police_ministries(소관 경찰청 밖)
    # trainset 구현 회차 6 배선(2026-11-18 — 계약 docs/tools/trainset.md §9·§10): trainset 덩이의 대표 잎이 실제로 읽힘
    "trainset.tasks.law",  # trainset_build_law 의 tasks(원천마다 같은 꼴)
    "trainset.law_qa_context",  # trainset_build_* 의 law_qa_context
    "trainset.polarity_balance",  # trainset_build_* 의 polarity_balance
    "trainset.interp_polarity_gate",  # trainset_build_*·trainset_sheet_interp_polarity 의 interp_polarity_gate(덩이 통째)
    "trainset.rule_calc",  # trainset_build_* 의 rule_calc(덩이 통째)
    "trainset.sheet_frames.rule_table",  # trainset_sheet_rule_table 의 frame
    "trainset.sheet_frames.interp_polarity",  # trainset_sheet_interp_polarity 의 frame
    # trainset 판 2 회차 9 배선(2026-11-19 — 계약 docs/tools/trainset.md §19.9): CPT 규칙 문답 꼴 목록(trainset 덩이 안의 새 잎 — 선언 집합은 trainset 한 키로 접힘)
    "trainset.cpt.forms.law",  # trainset_cpt_law 의 forms(원천마다 같은 꼴)
    # 4지 새 꼴 배선(2026-11-24 — D2-0679 ① · trainset.md §19.15): 새 run 의 꼴 목록(trainset 덩이 안의 새 잎)
    "trainset.cpt.choice_forms.law",  # trainset_cpt_law_choice 의 forms(원천마다 같은 꼴)
    # 배선 회차 A0-w(2026-11-22 — eval.md §32): eval 새 잎·관문 덩이가 실제로 읽힘
    "eval.final_qc.seed",  # watch_suite·forgetting_probe 의 qc_seed
    "eval.generation.scoring",  # a0_gen_* 의 scoring
    "eval.generation.engine",  # a0_gen_* 의 engine
    "eval.generation.thinking",  # a0_gen_* 의 thinking(문자열 "off")
    "eval.validity",  # a0_validity 의 validity(덩이 통째)
    "eval.measure_only.batch_invariant",  # a0m_gen_* 여섯의 batch_invariant(eval.md §39 — 2026-11-24)
    "eval.generation.reference_upper_engine.max_model_len",  # EV-ctx(2026-12-03 — eval.md §46): ev_ref_upper_gemma 다섯의 engine_max_model_len(선언 집합은 eval.generation 한 키로 접힘)
    "eval.generation.reference_upper_engine.max_num_seqs",  # EV-ctx: 같은 다섯의 engine_max_num_seqs
    # Gemma-4-12B LoRA 탐색 배선(2026-11-27 — D2-0710 ①): Gemma 단계가 실제로 읽음
    "cpt.gemma_lora.seq_start_bos",  # cpt_preflight_gemma_lora·cpt_pilot_lora_gemma 의 seq_start_bos
    "experiments.gemma_lora.it_start",  # 지시 출발 run 들의 enabled_by(사전학습·지시학습·평가가 함께 읽어 공용 decision.yaml 에 — FX1 cpt.yaml 소유 규칙)
    "sft.gemma_lora.instruct_lineage_lr",  # sft_short_gemma_cptit 의 lr
    "cpt.gemma_full.lr_peak",  # cpt_pilot_full_gemma·cpt_main_gemma 의 lr_peak(D2-0716 ① — GP-w)
    "sft.gemma_full.instruct_lineage_lr",  # sft_gemma_itcpt_full 의 lr
    # V1-fail-design(2026-11-28 — D2-0728 ③·D2-0732 · 설계 §16): 기반 LoRA 사전학습의 Gemma 전용 정점·바닥 · Gemma LoRA 학습률 탐침 점(cpt.gemma_lora 안 — 위 선언 한 키에 접힘)
    "cpt.gemma_lora.lr_peak",  # cpt_pilot_lora_gemma 의 lr_peak(null — 탐침 뒤 사람)
    "cpt.gemma_lora.decay_floor",  # cpt_pilot_lora_gemma 의 decay_floor(hundredth — 조율자 판단 ⓕ)
    "cpt.gemma_lora.lr_probe.lr1",  # cpt_lr_probe_gemma_lora base_lr1 의 lr_peak
    "cpt.gemma_lora.lr_probe.lr2",  # base_lr2
    "cpt.gemma_lora.lr_probe.lr3",  # base_lr3
    "sft.gemma_lora.records_share",  # sft_short_gemma_lora b0·loracpt 의 records_share(0.10 → 1.0 — 조율자 판단 ⓑ)
    # T3 어댑터 비병합 배선(2026-12-03 — eval.md §42): α 채점 단계가 실제로 읽음
    "eval.adapter_scales.a075",  # ev_sft_alpha_it_gemma it5_a075_* 다섯의 adapter_scale
    "eval.adapter_scales.a050",  # it5_a050_* 다섯의 adapter_scale
    # N3 응답 분포 축 배선(2026-12-03 — respgen.md §22 · mix.md §42): 자기 재작성·자기 생성·덧씌움 단계가 실제로 읽음
    "sft.selfrw.max_new",  # respgen_selfrw_gemma pick5 의 max_new
    "sft.selfrw.on_fail",  # 같은 run 의 on_fail
    "sft.selfrw.replay_share",  # mix_sft_overlay_it5 srw_rp10 의 replay_share
    "sft.selfrw.replay_share_rewrite_only",  # mix_sft_overlay_it5 srw_only 의 replay_share
    "sft.selfrw.replay_take.hf_aya",  # respgen_selfgen_gemma hf_aya 의 take(다른 원천 넷 같은 꼴)
    "sft.selfrw.teacher_batch",
    "sft.selfrw.teacher_max_model_len",  # RG-ctx(2026-12-03 D2-0960 — respgen.md §31): respgen_selfrw_gemma pick5_rej31b 의 engine_max_model_len(선언 집합은 sft.selfrw 한 키로 접힘)
    # 배선 회차 R2·MX-w(2026-11-22 — respgen.md §17 · 4B 배선 계획 §9): 재작성·지시학습 혼합 단계가 실제로 읽음
    "sft.respgen.batch",  # respgen_<원천> 아홉의 batch
    "sft.respgen.seed",  # respgen_<원천> 아홉의 seed
    "sft.respgen.include_general_mrc",  # respgen_aihub_news_mrc 의 enabled_by
    "sft.mix.police_share_extra_targets",  # sft_main·sft_instruct_start 의 police_share_extra
    "sft.mix.police_statute_ids_path",  # 위 둘의 police_statute_ids_path
    "sft.mix.police_statute_ids_sha256",  # 위 둘의 police_statute_ids_sha256
    "sft.mix.instruct_start_police_share_min",  # sft_instruct_start 의 police_share_min(MX-rw 실키 — 이제 읽힘)
    "sft.mix.instruct_start_general_ratio",  # sft_instruct_start 의 general_ratio
    # 배선 회차 S5(2026-11-22 — sft.md §35): 지시학습 단계가 실제로 읽음
    "sft.training.lr",  # sft_pre_full·sft_short_*(전체)·sft_b1_* 의 lr
    "sft.training.schedule",  # 모든 sft run 의 schedule(덩이 통째 — LoRA·C 도)
    "sft.training.short_share",  # sft_short_* 의 records_share
    "sft.training.memory",  # 모든 sft run 의 memory
    "sft.instruct_start.records_per_step",  # sft_pre_c·sft_c_* 의 records_per_step
    "sft.instruct_start.lr_points.p1",  # sft_c_* run lr1 의 lr(p2·p3 같은 꼴)
    "sft.alarm.eval_points_share",  # sft_pre_c·sft_c_* 의 alarm_points
    "sft.alarm.pilot_share",  # sft_b1_pilot5 의 records_share
    "sft.alarm.instruct_start",  # sft_c_seg2·seg3·final 의 alarm_judge(덩이 통째)
    "sft.alarm.base_start_pilot",  # sft_b1_main 의 pilot_gate(덩이 통째)
    # 섞기 거름 넷 sq-1 배선(2026-11-25 — mix.md §39.5): 지시학습 혼합 두 단계가 실제로 읽음
    "sft.mix.excluded_tasks",  # sft_main·sft_instruct_start 의 excluded_tasks(덩이 통째)
    "sft.mix.drop_foreign_script",  # 위 둘의 drop_foreign_script
    "sft.mix.drop_span_answer_not_in_rationale",  # 위 둘의 drop_span_answer_not_in_rationale
    "sft.mix.addenda_question_sources",  # 위 둘의 addenda_question_sources
    # 배선 회차 EX-w·EG-w(2026-11-26 — trainset.md §22.25·§22.26 · examgen.md §17.7): 기출꼴 규칙판·생성판 단계가 실제로 읽음(trainset·examgen 덩이 안의 새 잎)
    "trainset.sheet_frames.exam_item",  # trainset_exam_sheet_<원천> 의 frame
    "trainset.sheet_frames.exam_gen_item",  # trainset_exam_gen_sheet_<원천> 의 frame
    "trainset.exam.subjects",  # 풀·시트·문항 run 전부의 subjects(덩이 통째)
    "trainset.exam.in_force_on",  # 위와 같은 run 의 in_force_on
    "trainset.exam.extra_statutes",  # 위와 같은 run 의 extra_statutes(D2-0700 ② 헌법)
    # "trainset.exam.law_per_case_max" — 읽는 run 없음(법령 상한의 판례 연동 해제 D2-0708 ①, 2026-11-28 EX2-w 에서 뺌 — 키는 trainset 덩이 안에 값 그대로)
    "trainset.exam.max_items.law",  # trainset_exam_<원천> 의 max_items(원천마다 같은 꼴)
    "trainset.exam_gate.sample_n",  # 시트·문항 run 의 review_sample_n(D2-0694 의 80)
    "trainset.exam_gate.max_upper_95",  # 문항 run 의 review_max_upper(D2-0694 의 0.05 → D2-0723 ① 짝 {answer 0.05, easy 0.20} — EX2-w)
    "trainset.exam_gate.answer_defect_unit",  # EX2-w(trainset.md §22.32.8 ⑨): 규칙판 문항 run 의 review_answer_defect_unit(D2-0737 ① sheet)
    "trainset.exam_gate.easy_defect_unit",  # 위 run 의 review_easy_defect_unit(D2-0737 ① shape)
    "trainset.exam_gate.shapes_deferred.law",  # trainset_exam_<원천> 의 review_shapes_deferred(원천마다 같은 꼴 — D2-0737 ② · D2-0764)
    "trainset.exam_gate.filled_path.law",  # trainset_exam_<원천> 의 review_filled_path(원천마다 같은 꼴 — sha 도)
    "trainset.exam_gen.max_items.law",  # trainset_exam_gen_<원천> 의 max_items
    "trainset.exam_gen_gate.filled_path.law",  # trainset_exam_gen_<원천> 의 review_filled_path
    "examgen.true_vet.law",  # examgen_<원천> 의 true_vet(원천마다 같은 꼴)
    "examgen.anchor_quota.law",  # examgen_<원천> 의 anchor_quota
    "examgen.subject_targets",  # D2-0709: examgen_<원천> 의 subject_targets(EG2c — 잎 덩이 한 키로 읽음)
    "examgen.subject_other_max",  # D2-0709
    "examgen.article_share_max",  # D2-0709
    "examgen.judge_calibration.answer_sets",  # EJ1-w(examgen.md §20.9): examgen_judge_calibration 의 정답지 판정 파일(시트마다 둘 — 경로·sha)
    "examgen.judge_calibration.targets",  # D2-0737 ③ 문턱(재현율 0.85 · 특이도 0.70)
    "examgen.judge_calibration.split",  # 고침용·판정용 반 나누기
    "examgen.judge_calibration.repeats",  # 반복 판정 일치율(비결정 — D2-0750)
}
# 읽는 run 이 없어야 하는 것(UNREAD_NEW_KEYS)은 첫 줄 하나뿐 — 도구가 읽게 되는 회차가 거기서 빼 READ_NEW_KEYS 로 옮김. `holdout.eval_overlap_min_chars` 는 정제 가로지름 run 이 파라미터 min_chars 로 읽음(prep.md §17.7 — 평가 겹침 하한의 정본 한 곳), 정제 판 2 키(CLEAN_V2_KEYS)·pdf 표본·승인 여섯·open_groups·min_digits 도 run 이 읽음 — 읽는 키는 옛 단일 파일 사본에도 같은 값으로 더해 비교


def base_config_text() -> str:
    ok = subprocess.run(
        ["git", "-C", str(ROOT), "cat-file", "-e", f"{BASE_COMMIT}^{{commit}}"],
        capture_output=True,
    )
    if ok.returncode != 0:
        pytest.skip(f"기준 커밋 {BASE_COMMIT} 이 저장소에 없음")
    p = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:recipes/police/config.yaml"],
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        pytest.skip(f"{BASE_COMMIT} 판 config.yaml 을 꺼내지 못함")
    return p.stdout


def leaves(d, at=""):
    if isinstance(d, dict) and d:
        for k, v in d.items():
            yield from leaves(v, f"{at}.{k}" if at else str(k))
    else:
        yield at, d


def plans_of(root: Path) -> dict[str, object]:
    b = bundle(root)
    out: dict[str, object] = {}
    for st, sd in b.recipe["stages"].items():
        for r in sd.get("runs") or []:
            try:
                for p in R.plan_stage(
                    b, st, sample=None, limit=None, run_ids=[r["id"]], accept_risk=None
                ):
                    out[f"{st}/{p.run_id}"] = (
                        p.skipped,
                        p.run_key,
                        p.base_key,
                        json.dumps(p.params, sort_keys=True, ensure_ascii=False, default=str),
                    )
            except (R.RecipeError, resolver.RefError) as e:  # 막힌 run 도 같은 이유로 막혀야 함
                out[f"{st}/{r['id']}"] = str([x.code for x in e.problems])
    return out


@pytest.fixture(scope="module")
def cf1_world(tmp_path_factory, shared_tools):
    base = tmp_path_factory.mktemp("cf1")
    old, new = make_real(base, "old", shared_tools), make_real(base, "new", shared_tools)
    shutil.rmtree(old / "recipes/police/config")
    # 옛 단일 파일 = 기준 커밋의 config.yaml + 그 뒤 더해진 키·바뀐 값(지금 값과 같게). 나누기만의 효과를 보려고 값이 새로 생기거나 바뀐 키는 양쪽에 같게 둔다.
    head = yaml.safe_load(base_config_text())
    cur = R.read_base_config(new / "recipes/police")
    for key in sorted(NEW_KEYS_SINCE_BASE | CHANGED_VALUES_SINCE_BASE):
        src, dst, parts = cur, head, key.split(".")
        # 점 든 등록부 이름(qwen3.5-9b-base)은 지금 설정에 있는 가장 긴 앞머리로 붙여 읽음 — 맞는 앞머리가 없으면 남은 전부가 잎 이름
        while len(parts) > 1 and (
            n := next((i for i in range(len(parts) - 1, 0, -1) if ".".join(parts[:i]) in src), 0)
        ):
            part, parts = ".".join(parts[:n]), parts[n:]
            src, dst = src[part], dst.setdefault(part, {})
        leaf = ".".join(parts)
        dst[leaf] = src[leaf]
    # 지운 키는 옛 사본에서도 뺀다 — outdated.toml 에 규칙이 있는 키(mix 판 7 표 F 넷 등)가 옛 사본에 남으면 spine 이 계획 전에
    # outdated_key 로 멈춤. 지운 키는 어느 run 도 안 읽으므로(아래 시험이 확인) 「나누기만의 효과」 비교에 영향이 없다.
    now = dict(leaves(cur))
    for key in sorted(REMOVED_KEYS_SINCE_BASE):
        if any(p == key or p.startswith(key + ".") for p in now):
            continue  # 지금 설정에 아직 남은 지울 키(판 1 clean 넷 등)는 옛 사본에도 그대로
        *up, leaf = key.split(".")
        node = head
        for k in up:
            node = node.get(k) if isinstance(node, dict) else None
        if isinstance(node, dict):
            node.pop(leaf, None)
    (old / "recipes/police/config.yaml").write_text(
        yaml.safe_dump(head, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return {"old": old, "new": new, "po": plans_of(old), "pn": plans_of(new)}


def test_cf1_split_recipe_plans_are_byte_identical_to_the_single_file_recipe(cf1_world):
    """나누기 전(기준 커밋 88d6767 의 단일 config.yaml)과 지금 나눈 레시피 — 같은 순간의 소스·sources·recipe·gates 로 모든 run 의 params·run_key·base_key·건너뜀·막힘 이유가 같다."""
    po, pn = cf1_world["po"], cf1_world["pn"]
    assert po == pn, [k for k in po if po[k] != pn.get(k)][:5]
    planned = [v for v in po.values() if isinstance(v, tuple) and v[0] is None]
    assert len(planned) >= 56, f"계획이 선 run 이 {len(planned)} — 계약은 56 이상(§22.10 CF1)"


def test_cf1_the_only_keys_added_since_the_single_file_are_the_declared_ones_and_the_unread_one_is_unread(
    cf1_world,
):
    old = dict(leaves(yaml.safe_load(base_config_text())))
    new = dict(leaves(R.read_base_config(cf1_world["new"] / "recipes/police")))
    added = {
        next((k for k in sorted(NEW_KEYS_SINCE_BASE) if p == k or p.startswith(k + ".")), p)
        for p in set(new) - set(old)
    }  # 선언한 키 아래의 잎은 그 키 하나로 접음(qa_reserve 는 표) — 선언 밖 잎은 제 이름 그대로 남아 실패
    gone = {
        next((k for k in sorted(REMOVED_KEYS_SINCE_BASE) if p == k or p.startswith(k + ".")), p)
        for p in set(old) - set(new)
    }
    assert added == NEW_KEYS_SINCE_BASE and gone <= REMOVED_KEYS_SINCE_BASE, (
        f"나누며 선언 밖 키가 더해지거나 사라짐: 더해짐 {sorted(added ^ NEW_KEYS_SINCE_BASE)}, 선언 밖 사라짐 {sorted(gone - REMOVED_KEYS_SINCE_BASE)}"
    )
    changed = {k for k in old if k in new and new[k] != old[k]}
    assert changed == CHANGED_VALUES_SINCE_BASE, (
        f"기준 이후 값이 바뀐 키가 선언과 다름: 선언 밖 {sorted(changed - CHANGED_VALUES_SINCE_BASE)}, 선언했는데 안 바뀜 {sorted(CHANGED_VALUES_SINCE_BASE - changed)}"
    )
    rec = yaml.safe_load(
        (cf1_world["new"] / "recipes/police/recipe.yaml").read_text(encoding="utf-8")
    )
    used = {
        v
        for st in rec["stages"].values()
        for r in st.get("runs") or []
        for v in (
            *(r.get("params_from_config") or {}).values(),
            *([r["enabled_by"]] if r.get("enabled_by") else []),
        )
    }  # run 이 config 를 읽는 두 길: params_from_config(값이 params 로) · enabled_by(켜짐 스위치 — 건너뜀 여부)
    not_read = sorted(k for k in READ_NEW_KEYS if k not in used)
    assert not not_read, (
        f"레시피 run 이 읽는다고 적은 새 키를 아무 run 도 안 읽음(선언이 낡음): {not_read}"
    )
    read_new = {
        u
        for u in used
        for k in UNREAD_NEW_KEYS
        if u == k or u.startswith(k + ".") or k.startswith(u + ".")
    }  # 키 자신·그 아래 잎·그 위 부모 키(clean 통째로 읽기)를 모두 읽음으로 셈
    assert not read_new, "새 키를 run 이 읽으면 나누기 전후 정체가 달라짐(CF1 의 전제가 깨짐)"
    still = {k for k in REMOVED_KEYS_SINCE_BASE if any(p == k or p.startswith(k + ".") for p in new)}
    read_removed = {
        u
        for u in used
        for k in REMOVED_KEYS_SINCE_BASE
        if u == k or u.startswith(k + ".") or (k.startswith(u + ".") and k in still)
    }  # 부모 덩이 통째 읽기(mix 보기 cfg_cpt·cfg_synth ← cpt·synth, respgen models ← base_model.models — 2026-11-22 MX-w·R2)는
    #   옛 키가 아직 설정에 남아 있을 때만 「지우면 계획이 바뀜」 — 이미 지운 키는 부모를 읽어도 계획에 들 수 없다
    assert not read_removed, f"판 1 옛 키를 run 이 읽음(지우면 계획이 바뀜): {sorted(read_removed)}"


def test_cf1_negative_control_a_changed_value_in_a_split_file_changes_the_plans(
    cf1_world, tmp_path, shared_tools
):
    """음성 대조: 나눈 파일 하나의 값이 다르면 같은 비교가 거짓이 된다(비교가 값을 보고 있음)."""
    root = make_real(tmp_path, "mut", shared_tools)
    qa = R.read_base_config(root / "recipes/police")["qa"]["collect"]
    (root / "recipes/police/config.local.yaml").write_text(
        f"qa:\n  collect: {'sample' if qa != 'sample' else 'all'}\n", encoding="utf-8"
    )
    assert plans_of(root) != cf1_world["po"], (
        "qa.collect 를 바꿨는데 어느 run 의 계획도 안 바뀜 — 시험이 값을 안 봄"
    )


# ═══════════════════ CF2·CF3 — 겹침 거부·config.local ═══════════════════
@pytest.fixture
def real(tmp_path, shared_tools):
    return make_real(tmp_path, "r", shared_tools)


def cfg_dir(root: Path) -> Path:
    return root / "recipes" / "police" / "config"


def probe(root: Path):
    return cli(root, "run", "register", "--run", "hf_dolly15k", "--precheck-only", "--json")


def test_cf2_same_leaf_in_two_files_is_refused_naming_both_files_and_the_key(real):
    qa_val = R.read_base_config(real / "recipes/police")["qa"]["collect"]
    for label, body in (
        ("다른 값", "qa:\n  collect: other\n"),
        ("같은 값", f"qa:\n  collect: {qa_val}\n"),
    ):
        (cfg_dir(real) / "zz_dup.yaml").write_text(body, encoding="utf-8")
        p, doc = probe(real)
        assert p.returncode != 0 and "config_duplicate_key" in codes(doc), (label, p.stdout[-600:])
        msg = json.dumps(doc, ensure_ascii=False)
        assert "qa.collect" in msg and "ingest.yaml" in msg and "zz_dup.yaml" in msg, (
            f"{label}: 두 파일·키가 메시지에 없음"
        )
    (cfg_dir(real) / "zz_dup.yaml").write_text("qa: 5\n", encoding="utf-8")  # 매핑 대 잎
    p, doc = probe(real)
    assert "config_duplicate_key" in codes(doc), p.stdout[-400:]


def test_cf2_a_mapping_spanning_two_files_with_disjoint_keys_is_accepted_and_ignored_yaml_is_not_read(
    real,
):
    base = R.read_base_config(real / "recipes/police")
    assert {"use", "languages_allowed", "full_run_approval", "kci_train", "fetch", "record_filters"} == set(base["sources"]), (   # fetch·record_filters = 판 19(D2-0572)
        "sources 가 나눈 두 파일에 걸쳐 있음(키 집합이 안 겹침)"
    )
    (real / "recipes/police/extra.yaml").write_text(
        "qa:\n  collect: other\n", encoding="utf-8"
    )  # config/ 밖의 yaml 은 읽지 않음
    (cfg_dir(real) / "notes.txt").write_text(
        "qa:\n  collect: other\n", encoding="utf-8"
    )  # yaml 이 아닌 파일도
    p, doc = probe(real)
    assert "config_duplicate_key" not in codes(doc), p.stdout[-500:]


def test_cf2_negative_control_loader_without_the_duplicate_check_would_accept(real, tmp_path):
    """음성 대조: 겹침 검사(`if dups:`)를 끈 spine 사본은 같은 입력을 받아들인다 — 위 시험이 그 검사를 보고 있음."""
    (cfg_dir(real) / "zz_dup.yaml").write_text("qa:\n  collect: other\n", encoding="utf-8")
    mut = tmp_path / "core_src"
    shutil.copytree(CORE_SRC, mut, ignore=shutil.ignore_patterns("__pycache__"))
    f = mut / "pmodel_core" / "recipe.py"
    t = f.read_text(encoding="utf-8")
    old = '    if dups:\n        raise RecipeError([Problem("config_duplicate_key"'
    assert old in t, "recipe.py 의 겹침 검사가 바뀜 — 변이를 새로 지어야 함"
    f.write_text(
        t.replace(
            old, '    if False:\n        raise RecipeError([Problem("config_duplicate_key"', 1
        ),
        encoding="utf-8",
    )
    p, doc = cli(
        real,
        "run",
        "register",
        "--run",
        "hf_dolly15k",
        "--precheck-only",
        "--json",
        env_extra={"PYTHONPATH": str(mut)},
    )
    assert "config_duplicate_key" not in codes(doc), (
        "겹침 검사를 꺼도 거부됨 — 시험이 그 검사를 보고 있지 않음"
    )


def test_cf3_config_local_overrides_keys_of_the_split_files_and_unknown_keys_are_refused(real):
    rd = real / "recipes/police"
    before = bundle(real)
    local = rd / "config.local.yaml"
    local.write_text(
        "qa:\n  collect: sample\nscreening:\n  academic:\n    cpt_tiers: [A]\n", encoding="utf-8"
    )  # 둘 다 config/ingest.yaml 의 키
    b = bundle(real)
    assert b.config["qa"]["collect"] == "sample" and b.config["screening"]["academic"][
        "cpt_tiers"
    ] == ["A"]
    assert b.config_origin["qa.collect"] == "config_local"
    assert before.config_origin["qa.collect"] == "config:ingest.yaml", (
        "origin 은 나눈 파일 이름(logs 용)"
    )
    for bad in ("qa:\n  no_such_key_zz: 1\n", "no_such_section_zz:\n  a: 1\n"):
        local.write_text(bad, encoding="utf-8")
        with pytest.raises(R.RecipeError) as e:
            bundle(real)
        assert e.value.problems[0].code == "config_unknown_key", bad
    local.write_text("compute:\n  jobs_memory_floor_gb: 8\n", encoding="utf-8")  # 공통 파일의 키도
    assert bundle(real).config["compute"]["jobs_memory_floor_gb"] == 8


# ═══════════════════ CF5 — origin 은 logs 에만 ═══════════════════
def _tiny(tmp_path, name, *, split: bool):
    root = smoke.make_repo(tmp_path, name=name)
    if split:
        rd = smoke.recipe_dir(root)
        cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
        moved = {"stub": cfg.pop("stub")}
        (rd / "config.yaml").write_text(
            yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        (rd / "config").mkdir()
        (rd / "config" / "splitfile.yaml").write_text(
            yaml.safe_dump(moved, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
    return root


def test_cf5_file_names_are_not_in_the_artifact_identity_and_same_values_give_the_same_content_id(
    tmp_path,
):
    a, b = _tiny(tmp_path, "one", split=False), _tiny(tmp_path, "two", split=True)
    for r in (a, b):
        res = smoke.pmodel(r, "run", "make", "--run", "easy", "--json")
        assert res.rc == 0, str(res)
    da, db = (
        smoke.only_artifact(a, "stub-a", "items-easy"),
        smoke.only_artifact(b, "stub-a", "items-easy"),
    )
    ma, mb = smoke.manifest(da), smoke.manifest(db)
    assert ma["content_id"] == mb["content_id"] and ma["derivation_key"] == mb["derivation_key"], (
        "같은 값을 다른 파일에 두었더니 산출물 정체가 달라짐"
    )
    assert "splitfile" not in (db / "resolved_config.yaml").read_text(encoding="utf-8"), (
        "resolved_config.yaml 바이트에 설정 파일 이름이 있음(content_id 에 들어감)"
    )
    assert (da / "resolved_config.yaml").read_bytes() == (db / "resolved_config.yaml").read_bytes()
    # 출처(origin)가 logs 에 남는지는 도구 몫(ingest CF5 가 따로 봄) — 여기서는 정체 밖임만 고정


# ═══════════════════ RP2 — 「끝남」 run 은 다시 띄우지 않음 ═══════════════════
def _launches(root: Path) -> int:
    return smoke.trace_count(root, "stub-a")


def _drop_attempts(root: Path, run: str) -> None:
    for d in (root / "output" / "_runs" / "make" / run).glob("attempt_*"):
        shutil.rmtree(d)


def _rp2_scenario(root: Path, *, touch_source: bool, env_extra: dict | None = None):
    first = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert first.rc == 0 and _launches(root) == 1, str(first)
    _drop_attempts(root, "easy")  # 도구 단독 실행 산출물 = status 는 있고 spine 의 attempt 는 없음
    if touch_source:
        p = root / "tools" / "stub-a" / "src" / "pmodel_stub_a" / "cli.py"
        p.write_text(
            p.read_text(encoding="utf-8") + "\n# 소스 지문을 바꾸는 한 줄\n", encoding="utf-8"
        )
    return smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env=env_extra)


@pytest.mark.parametrize("touch_source", [False, True], ids=["same_key", "source_changed"])
def test_rp2_standalone_finished_run_is_not_launched_again(tmp_path, touch_source):
    """attempt 없는 산출물 run = 끝남(단독). 키가 같든(소스 그대로) 달라졌든(도구 소스가 바뀜 — 전량 재등록 사고의 모양) 도구를 다시 띄우지 않고 「이미 끝남」으로 셈."""
    root = smoke.make_repo(tmp_path)
    res = _rp2_scenario(root, touch_source=touch_source)
    assert res.rc == 0, str(res)
    run = res.doc["result"]["runs"][0]
    assert _launches(root) == 1, "끝남인 run 을 도구가 다시 떴음"
    assert run["state"] == "already_done" and run["note"].startswith("끝남"), run


def test_rp2_negative_control_without_the_guard_the_tool_is_launched_again(tmp_path):
    """음성 대조: `_already_done` 호출을 끈 spine 사본은 같은 상황에서 도구를 다시 띄운다."""
    root = smoke.make_repo(tmp_path)
    mut = tmp_path / "core_src"
    shutil.copytree(CORE_SRC, mut, ignore=shutil.ignore_patterns("__pycache__"))
    f = mut / "pmodel_core" / "runner.py"
    t = f.read_text(encoding="utf-8")
    old = "(fin := _already_done(bundle, plan, kin)) is not None"
    assert old in t, "runner 의 끝남 검사가 바뀜 — 변이를 새로 지어야 함"
    f.write_text(
        t.replace(old, "False and (fin := _already_done(bundle, plan, kin)) is not None", 1),
        encoding="utf-8",
    )
    pp = os.pathsep.join([str(mut), str(smoke.NETBLOCK)])
    res = _rp2_scenario(root, touch_source=True, env_extra={"PYTHONPATH": pp})
    assert _launches(root) == 2, (
        "끝남 검사를 꺼도 도구가 안 떴음 — 시험이 그 검사를 보고 있지 않음: " + str(res)[-400:]
    )


# ═══════════════════ JB1 — --jobs ═══════════════════
SLEEP = {"PMODEL_STUB_SLEEP": "3"}


def _set_floor(root: Path, gb: float) -> None:
    rd = smoke.recipe_dir(root)
    cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
    cfg["compute"]["jobs_memory_floor_gb"] = gb
    (rd / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def _starts(root: Path, runs: list[str]) -> list[float]:
    out = []
    for r in runs:
        ev = next(e for e in smoke.events(root, "make", r) if e["event"] == "submit")
        out.append(time.mktime(time.strptime(ev["ts"][:19], "%Y-%m-%dT%H:%M:%S")))
    return sorted(out)


def _jobs_run(tmp_path, name, *args, floor=0.0, env_extra=None, runs=("easy", "main")):
    root = smoke.make_repo(tmp_path, name=name)
    _set_floor(root, floor)
    cmd = ["run", "make", *[x for r in runs for x in ("--run", r)], *args, "--json"]
    return root, smoke.pmodel(root, *cmd, extra_env={**SLEEP, **(env_extra or {})}, timeout=240)


def test_jb1_two_jobs_run_two_runs_at_once_and_default_is_one_at_a_time(tmp_path):
    root, res = _jobs_run(tmp_path, "j2", "--jobs", "2")
    assert res.rc == 0 and [r["run_id"] for r in res.doc["result"]["runs"]] == ["easy", "main"], (
        str(res)
    )
    s = _starts(root, ["easy", "main"])
    assert s[1] - s[0] <= 1, f"--jobs 2 인데 둘째 run 이 {s[1] - s[0]:.0f}초 늦게 뜸(동시가 아님)"
    root1, res1 = _jobs_run(tmp_path, "j1")
    assert res1.rc == 0
    s1 = _starts(root1, ["easy", "main"])
    assert s1[1] - s1[0] >= 3, f"--jobs 없이는 하나씩이어야 함(둘째가 {s1[1] - s1[0]:.0f}초 뒤)"


def test_jb1_below_the_memory_floor_the_next_run_waits_for_the_running_one(tmp_path):
    """하한을 이 기계의 남은 메모리보다 훨씬 크게(가짜 큰 값) 두면 --jobs 2 여도 둘째는 첫째가 끝나야 뜬다. 끝내 다 돈다(교착 없음)."""
    root, res = _jobs_run(tmp_path, "jf", "--jobs", "2", floor=1.0e9)
    assert res.rc == 0 and len(res.doc["result"]["runs"]) == 2, str(res)
    s = _starts(root, ["easy", "main"])
    assert s[1] - s[0] >= 3, f"메모리 하한 아래인데 둘째가 {s[1] - s[0]:.0f}초 만에 뜸"


def test_jb1_a_failure_lets_started_runs_finish_and_starts_no_new_ones(tmp_path):
    """모든 run 이 실패하는 도구(open_socket) — --jobs 2 로 네 run 을 청하면 먼저 뜬 둘만 돌고 나머지는 띄우지 않는다(멈춤 규칙은 그대로)."""
    root, res = _jobs_run(
        tmp_path,
        "jx",
        "--jobs",
        "2",
        runs=("easy", "main", "gate", "final"),
        env_extra={"PMODEL_STUB_BREAK": "open_socket", "PMODEL_STUB_SLEEP": "1"},
    )
    assert res.rc != 0, str(res)
    assert _launches(root) == 2, f"실패 뒤에도 새 run 을 띄움(도구 기동 {_launches(root)}회)"


def test_jb1_negative_control_ignoring_jobs_makes_the_runs_sequential(tmp_path):
    """음성 대조: `--jobs` 를 무시하는 spine 사본(스레드풀 크기 1)은 동시 시험의 판정을 거짓으로 만든다."""
    mut = tmp_path / "core_src"
    shutil.copytree(CORE_SRC, mut, ignore=shutil.ignore_patterns("__pycache__"))
    f = mut / "pmodel_core" / "runner.py"
    t = f.read_text(encoding="utf-8")
    old = "ThreadPoolExecutor(jobs) if jobs > 1 else None"
    assert old in t, "runner 의 풀 생성이 바뀜 — 변이를 새로 지어야 함"
    f.write_text(t.replace(old, "None", 1), encoding="utf-8")
    pp = os.pathsep.join([str(mut), str(smoke.NETBLOCK)])
    root, res = _jobs_run(tmp_path, "jm", "--jobs", "2", env_extra={"PYTHONPATH": pp})
    s = _starts(root, ["easy", "main"])
    assert s[1] - s[0] >= 3, "풀을 없앴는데도 동시에 뜸 — 시험이 동시성을 보고 있지 않음"


# ═══════════════════ AL1 — pmodel show --approval-lines ═══════════════════
LINE = re.compile(
    r"^sources\.full_run_approval\.(\w+): (D2-____@([0-9a-f]{12})|\(표본 없음 — 먼저 .+\))( .*)?$"
)


def locked_runs_from_recipe(root: Path) -> dict[str, str]:
    """계약 문안으로 따로: 그 단계(register) run 가운데 params_from_config 에 full_run_approval 이 배선되고 켜진 것 → {run id: 설정 키}."""
    rd = root / "recipes" / "police"
    rec = yaml.safe_load((rd / "recipe.yaml").read_text(encoding="utf-8"))
    cfg = R.read_base_config(rd)
    out = {}
    for r in rec["stages"]["register"]["runs"]:
        key = (r.get("params_from_config") or {}).get("full_run_approval")
        if key is None:
            continue
        on = R.cfg_get(cfg, r["enabled_by"], None) if r.get("enabled_by") else True
        if on not in (False, None):
            out[r["id"]] = key
    return out


def test_al1_every_run_waiting_for_approval_gets_one_line_and_nothing_is_written(real):
    want = locked_runs_from_recipe(real)
    assert len(want) >= 25, want
    before = snapshot(real)
    p, _ = cli(real, "show", "--approval-lines", "register")
    assert p.returncode == 0, p.stderr[-500:]
    lines = p.stdout.splitlines()
    got = {}
    for ln in lines:
        m = LINE.match(ln)
        assert m, f"승인 줄 꼴이 아닌 출력 줄: {ln!r}"
        got[m[1]] = ln
    assert set(got) == set(want), (
        f"빠짐 {sorted(set(want) - set(got))} · 넘침 {sorted(set(got) - set(want))}"
    )
    assert all(ln.startswith(want[rid] + ": ") for rid, ln in got.items()), (
        "설정 키가 recipe 의 params_from_config 값과 다름"
    )
    assert all("표본 없음" in ln for ln in got.values()), "표본이 하나도 없는데 표본 id 가 나옴"
    assert snapshot(real) == before, "show --approval-lines 가 파일을 썼다(쓰기 없음이어야 함)"


@pytest.fixture(scope="module")
def al1_sampled(tmp_path_factory, shared_tools):
    """진짜 레시피 사본에서 합성 원천 하나(hf_dolly15k)로 표본 둘: 부분 표본(rows:1) 다음 실질 전체 표본(files:1) — 가장 최근 완성 표본이 줄에 나온다."""
    sys.path.insert(0, str(ROOT / "tools" / "ingest" / "tests"))
    import ingest_golden_lib as G  # noqa: PLC0415
    import v9_lib as V  # noqa: PLC0415

    root = make_real(tmp_path_factory.mktemp("al1"), "r", shared_tools)
    V.MK.build(
        root / "corpus", "hf_dolly15k", locations=G.sources_toml()["hf_dolly15k"]["location"]
    )
    return root


def _approval_line(root: Path, rid: str) -> str:
    p, _ = cli(root, "show", "--approval-lines", "register")
    return next(ln for ln in p.stdout.splitlines() if f".{rid}:" in ln)


def _raw_ids(root: Path) -> list[Path]:
    return sorted(
        (root / "out" / "ingest" / "hf-dolly15k-raw").glob("*/manifest.json"),
        key=lambda m: m.stat().st_mtime,
    )


def test_al1_line_carries_the_latest_complete_sample_raw_id(al1_sampled):
    root = al1_sampled
    p, doc = cli(
        root, "run", "register", "--run", "hf_dolly15k", "--sample", "files:1,rows:1", "--json"
    )
    assert p.returncode == 0, p.stdout[-800:] + p.stderr[-300:]
    ids = [m.parent.name for m in _raw_ids(root)]
    assert len(ids) == 1
    line = _approval_line(root, "hf_dolly15k")
    assert line == f"sources.full_run_approval.hf_dolly15k: D2-____@{ids[0]}", line
    # 두 번째 표본(다른 행 수)을 돌리면 가장 최근 완성 표본의 id 로 줄이 바뀐다
    time.sleep(1.1)
    p, doc = cli(
        root, "run", "register", "--run", "hf_dolly15k", "--sample", "files:1,rows:2", "--json"
    )
    assert p.returncode == 0, p.stdout[-800:] + p.stderr[-300:]
    ids2 = [m.parent.name for m in _raw_ids(root)]
    assert len(ids2) == 2 and ids2[-1] != ids[0]
    assert (
        _approval_line(root, "hf_dolly15k")
        == f"sources.full_run_approval.hf_dolly15k: D2-____@{ids2[-1]}"
    )
    # 실질 전체 표본(files:1 — 파일이 하나뿐)은 ingest 의 잠금이 표본으로 받지 않으므로(§17.3 ⑥) 실제 산출물로는 못 만든다 — 「승인 근거 안 됨」 표시는 spine 자기 시험(합성 measure)이 본다


def test_al1_negative_control_without_the_sample_id_the_line_says_no_sample(al1_sampled, tmp_path):
    """음성 대조: 완성 표본을 못 찾는 spine 사본(completed_outputs(sample=True) 가 항상 None)은 표본이 있는데도 「표본 없음」 줄을 낸다."""
    root = al1_sampled
    if not _raw_ids(root):
        cli(root, "run", "register", "--run", "hf_dolly15k", "--sample", "files:1,rows:1", "--json")
    mut = tmp_path / "core_src"
    shutil.copytree(CORE_SRC, mut, ignore=shutil.ignore_patterns("__pycache__"))
    f = mut / "pmodel_core" / "runner.py"
    t = f.read_text(encoding="utf-8")
    old = "(so := completed_outputs(bundle, stage, p.run_id, sample=True))"
    assert old in t, "runner.approval_lines 가 바뀜 — 변이를 새로 지어야 함"
    f.write_text(t.replace(old, "(so := None)", 1), encoding="utf-8")
    p, _ = cli(root, "show", "--approval-lines", "register", env_extra={"PYTHONPATH": str(mut)})
    line = next(ln for ln in p.stdout.splitlines() if ".hf_dolly15k:" in ln)
    assert "표본 없음" in line, (
        "표본 id 를 못 찾게 했는데도 id 줄이 나옴 — 시험이 표본 id 를 보고 있지 않음"
    )
