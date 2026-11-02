# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 가 같은지 본다).

status.json 의 `error_type` 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나 없어진 키를 씁니다. 메시지의 키 이름대로 config.local.yaml 또는 recipe.yaml 의 pilot_pdf(파일럿)·convert_pdf(전체) 단계를 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "이 판에서 변환 등급은 flash·standard 만 됩니다(basic·advanced 는 구현하지 않음 — advanced 는 텍스트층 대신 그림 글자 인식을 섞음). config.local.yaml 의 convert.pdf_tier 를 flash 또는 standard 로 둡니다",
    },
    "param_not_applicable": {
        "class": "config",
        "exit": 2,
        "recovery": "입력 방식이나 엔진 값이 맞지 않습니다(메시지에 어느 것인지 있음). ① 입력 방식: 보통 변환 단계(convert_pdf)는 원본 파일 목록(consumes raw)이 있어야 하고, 파일럿 단계(pilot_pdf)는 원천 행과 선정 목록(config convert.pdf_pilot.selection)만 — 둘을 함께 주거나 둘 다 없으면 멈춥니다. ② 엔진: mineru 이면 판(config convert.pdf_engine_version)이 있어야 하고 fake 이면 없어야 합니다. recipe.yaml 의 그 단계와 params_from_config 를 확인합니다",
    },
    "tier_undecided": {
        "class": "config",
        "exit": 2,
        "recovery": "변환 등급이 아직 정해지지 않았습니다(config convert.pdf_tier = decide_after_pilot). 파일럿은 config.local.yaml 에 `convert:` 아래 `pdf_tier: flash` 한 줄을 적고 원천마다 표본 실행(`pmodel run pilot_pdf --run kci --sample files:50` 등 — docs/tools/pdf2md.md §0), 같은 표본을 `pdf_tier: standard` 로 바꿔 한 번 더 돌립니다. 결과를 사람이 보고 등급을 정하면 config.yaml 의 값을 고치고 config.local.yaml 의 그 줄을 지웁니다",
    },
    "no_rows_selected": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 원본 파일 목록에 PDF 변환으로 배정된 행이 없습니다(convert = true, route = pdf2md 인 행 0). ① 지금 판에서는 풀리지 않습니다 — 원본 파일 목록에 변환 경로를 적는 일(ingest 의 경로 배정)이 아직 없습니다 ② ingest 가 경로 배정을 하는 판이 들어오면(docs/tools/pdf2md.md §8) ③ `pmodel run register --run <원천>` 으로 그 원천을 다시 등록한 뒤 이 명령을 다시 돌립니다. 그 전에 결과를 보려면 파일럿 방식(`pmodel run pilot_pdf`, §5.2)을 씁니다",
    },
    "input_route_format": {
        "class": "input",
        "exit": 2,
        "recovery": "PDF 변환으로 배정된 행 가운데 PDF·그림이 아닌 형식이 있거나 제외 표시가 붙은 행이 있습니다 — 입력 산출물을 만든 ingest 의 경로 배정 결함입니다. 그 원본 파일 목록의 status.json 과 함께 도구 관리자에게 알립니다(저장소 이슈)",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물 또는 그 원천 파일이 이 기계에 없습니다. 원본 파일 목록이 아직 없으면 먼저 `pmodel run register --run <원천>` 으로 만듭니다(그 원천의 등록 어댑터가 있어야 함 — 없으면 파일럿 방식 `pmodel run pilot_pdf`). 있는데도 못 찾으면 recipe.yaml 의 consumes 참조와 pmodel.toml 의 corpus_dir·output_dir 를, 원천 파일을 다른 기계에서 옮겨 왔다면 같은 상대경로에 두었는지 봅니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 원천 단계를 `--sample` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 같은 `--sample` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물끼리 맞지 않습니다(메시지에 어느 것인지 있음). 명령 digits: ① md 산출물의 raw 부모가 받은 raw 와 다름 — 레시피 consumes 의 md 와 raw 를 같은 원천의 것으로 맞춥니다 ② md 문서의 원본 행이 raw 원본 파일 목록에 없음 — md 를 만든 때와 다른 원본 파일 목록입니다 ③ md 가 파일럿 방식 산출물이라 raw 부모가 없음 — 보통 방식(convert_pdf)의 산출물을 씁니다. 산출물은 고치지 않습니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 철회되었거나 은퇴했습니다. `pmodel show` 로 그 산출물의 상태를 보고, 새 원본 파일 목록을 만들어 승인한 뒤 다시 돌립니다",
    },
    "rights_store_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력 산출물의 권리에 보관(store)이 허용되지 않았습니다. 레시피(--recipe 로 준 디렉터리)의 sources.toml 에서 그 원천 항목의 store 값을 확인합니다 — 값은 사람이 정하는 권리 결정이고 근거(basis)에 결정 번호를 적습니다",
    },
    "env_missing_dependency": {
        "class": "environment",
        "exit": 2,
        "recovery": "pypdfium2·zstandard·pydantic 을 불러오지 못했거나 pypdfium2 판이 엔진 환경 lock(containers/extract-gpu/uv.lock)과 다릅니다. 저장소 루트에서 `uv sync` 로 data-cpu 환경을 다시 설치합니다(설치를 한 번에 하는 `pmodel setup` 은 아직 없음)",
    },
    "engine_env_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "변환 엔진 실행 환경(저장소의 envs/extract-gpu)을 찾지 못했습니다. 다른 자리에 설치했다면 환경 변수 PMODEL_PDF2MD_ENGINE_PYTHON 에 그 파이썬 경로를 줍니다. 처음 설치는 네트워크가 되는 때에 `scripts/research/2026-10-23_mineru_setup/setup_env.sh`(지금은 GPU 가 있는 기계만 끝까지 통과 — GPU 없이 가벼운 등급만 쓰는 설치·폐쇄망 설치 꾸러미는 아직 없음)로 합니다",
    },
    "engine_version_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "설치된 변환 엔진(MinerU)이나 함께 쓰는 꾸러미의 판이 설정한 판과 다릅니다(메시지에 둘 다 있음). 다른 판으로는 돌리지 않습니다. 운영자가 할 일: 저장소를 최신으로 받은 뒤 엔진 환경을 다시 설치합니다. 설정 판이 저장소의 엔진 환경 판보다 앞서 있으면 판을 다시 고정하는 작업 전이라 멈추는 것이 정상입니다. 그동안 **표본 실행(사전 파일럿)만** config.local.yaml 에 설치된 판을 적어 돌릴 수 있습니다(docs/tools/pdf2md.md §5.2) — 전체 실행은 같은 판의 파일럿 승인이 있어야 열립니다. 판 올리는 절차는 §6.2",
    },
    "engine_weights_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "표준 등급이 쓰는 모델 가중치(저장소의 models/mineru)가 고정 목록(containers/extract-gpu/mineru-weights.lock.json)과 다르거나 없습니다. 네트워크가 되는 때에 `envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/download_weights.py` 로 받고 같은 명령에 `--verify` 를 붙여 대조합니다. 가중치 없이 돌리려면 등급을 flash 로 둡니다",
    },
    "engine_license_unknown": {
        "class": "environment",
        "exit": 2,
        "recovery": "설치된 변환 엔진 판의 라이선스 원문이 도구에 동봉한 원문(tools/pdf2md/LICENSES/INDEX.tsv)과 다릅니다 — 판이 바뀌면 라이선스를 새로 확인해야 실행됩니다. 도구 관리자가 새 판의 원문을 LICENSES 에 넣고 조건이 바뀌었는지 사람이 확인한 판을 받아 씁니다",
    },
    "engine_network_open": {
        "class": "environment",
        "exit": 2,
        "recovery": "변환 엔진을 외부 망과 끊긴 상태로 띄울 수 없습니다(문서가 밖으로 나갈 길이 남음). 확인: `unshare -rn true` 가 오류 없이 끝나면 이 기계에서 됩니다. 「Operation not permitted」 이면 관리자에게 「사용자 네트워크 이름공간(unprivileged user namespace)을 허용해 달라」고 요청합니다. 컨테이너로 돌리는 길은 아직 없습니다",
    },
    "gpu_unavailable": {
        "class": "environment",
        "exit": 2,
        "recovery": "표준 등급에 쓸 GPU 가 보이지 않거나 남은 메모리가 모자라거나, 엔진 환경이 GPU 를 쓰지 못합니다(메시지에 어느 것인지 있음). `nvidia-smi` 로 다른 프로세스가 GPU 를 쓰는지 봅니다. 엔진 환경만 따로 점검하는 명령은 아직 없습니다 — 메시지의 판·장치 정보를 도구 관리자에게 넘깁니다. GPU 없이 돌리려면 등급을 flash 로 둡니다",
    },
    "disk_full": {
        "class": "resource",
        "exit": 2,
        "recovery": "output_dir 또는 work_dir(엔진 결과 캐시)의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir·work_dir 를 큰 디스크로 옮깁니다. 엔진 결과 캐시(<work_dir>/pdf2md/engine_cache)는 지워도 다시 계산됩니다",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "output_dir 또는 work_dir 에 쓸 수 없습니다. pmodel.toml 의 경로와 권한을 확인합니다",
    },
    "paths_unknown": {
        "class": "environment",
        "exit": 2,
        "recovery": "corpus_dir·output_dir·work_dir 를 모릅니다. 저장소 루트의 pmodel.toml 에 적거나 --corpus-dir·--out 을 줍니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "convert 실행 중 새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. status.json 의 실패 항목을 도구 관리자(저장소 이슈)에게 넘기고, 고친 판으로 다시 실행합니다. 엔진 결과 캐시는 남아 있어 다시 돌릴 때 GPU 를 다시 쓰지 않습니다",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "이미 있는 산출물(입력 원본 파일 목록 또는 재사용하려던 완성본)이 계약 검사를 통과하지 못했습니다. 산출물은 고치지 않습니다(불변). 먼저 저장소 루트에서 `uv run --offline python -m pmodel_core.retire <그 디렉터리>` 로 점검하고, 통과하면 output/_retired/<도구>/<이름>/ 로 옮긴 뒤 같은 레시피로 다시 만듭니다",
    },
    "pilot_selection_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "파일럿 선정 목록이 설정과 맞지 않습니다(메시지에 어느 행·무엇인지 있음): 목록 파일 sha256 이 config convert.pdf_pilot.selection.sha256 과 다름, 그 원천의 행이 없음, 경로가 원천 위치 밖, 파일 바이트가 목록의 sha256·크기와 다름, 또는 --sample files 수가 목록 행 수와 다름. 목록을 새로 만들었으면 저장소 루트에서 `sha256sum recipes/police/pilots/pdf2md_pilot_2026-10.tsv` 로 잰 64자 값 전체를 config.yaml 의 convert.pdf_pilot.selection.sha256 에 적습니다. 목록을 바꾸지 않았는데 다르면, 또는 원천 파일이 바뀌었으면 고치지 말고 관리자에게 알립니다",
    },
    "pilot_requires_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "파일럿 방식은 표본 실행으로만 돕니다 — 같은 명령에 `--sample files:<그 원천 목록 행 수>` 를 붙입니다(docs/tools/pdf2md.md §5.2)",
    },
    "full_run_not_approved": {
        "class": "human",
        "exit": 2,
        "recovery": "PDF 전체 변환(또는 그 원천의 파일럿 수보다 큰 표본 실행)은 같은 엔진 판·같은 등급으로 돌린 파일럿 결과를 사람이 보고 승인한 뒤에만 돕니다. 메시지에 승인 값이 비었는지, 적힌 파일럿 표본이 없는지, 그 표본과 지금 실행의 원천·등급·도구 판·엔진 판 중 무엇이 다른지, 또는 표본 크기가 파일럿 수(config convert.pdf_pilot 의 그 원천 몫)를 넘는지가 적힙니다. ① 파일럿을 돌리고(docs/tools/pdf2md.md §0) ② 결과를 사람에게 보고하고 ③ 사람이 정한 결정 번호와 그 파일럿 표본 산출물 id(앞 12자)를 이 기계의 config.local.yaml 의 convert.pdf_full_run_approval 에 `D2-NNNN@<id 12자>` 로 적고(원천이 여러 개면 쉼표로 이어 `D2-NNNN@<id>,D2-NNNN@<id>` — 항목 하나가 이 실행과 맞으면 통과. 배포 config.yaml 의 값은 null 그대로) ④ config.local.yaml 의 판·등급 덮기를 지운 뒤 다시 돌립니다. 다른 엔진 판(예: 사전 파일럿 4.0.11)으로 만든 표본은 승인으로 쓸 수 없습니다",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다. status.json 의 traceback 을 붙여 도구 결함으로 도구 관리자(저장소 이슈)에게 알립니다. 같은 명령 재실행은 끝난 청크부터 이어 갑니다",
    },
}


def exit_code(name: str) -> int:
    return int(ERRORS.get(name, ERRORS["internal_error"])["exit"])  # type: ignore[arg-type]


def recovery(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["recovery"])


def error_class(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["class"])
