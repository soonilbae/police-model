"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(개발 시험 test_dev_errors_match_declaration 이 같은지 본다).

status.json 의 `error_type` 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""
from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "input_missing": {"class": "input", "exit": 2, "recovery": "레시피(--recipe 로 준 디렉터리)의 sources.toml 에서 그 원천 항목의 location(admrul 은 attachments 의 index·base·scan, precedent 는 join.index 도)과 pmodel.toml 의 corpus_dir 를 확인합니다. 원천 파일이 이 기계에 없으면: 지금 저장소에는 수집기가 없습니다 — 원천을 가진 기계에서 corpus_dir 아래 원천 파일을 같은 상대경로로 옮겨 오고, 등록한 뒤 raw 산출물의 content_id 가 원래 기계의 것과 같은지로 같은 원천인지 대조합니다. 수집기를 도구로 옮기는 일은 계획 T-05 입니다(spine 이 생기면 `pmodel run collect`)"},
    "input_schema_mismatch": {"class": "input", "exit": 2, "recovery": "원천 형식이 어댑터가 기대하는 모양과 다릅니다. 원천 수집 판(날짜)을 확인하고, 형식이 바뀐 것이면 어댑터를 고친 새 도구 판이 필요합니다(docs/tools/ingest.md 「입력」)"},
    "adapter_not_implemented": {"class": "config", "exit": 2, "recovery": "이 도구 판이 구현한 어댑터는 tools/ingest/tool.toml [adapters].implemented 에 적힌 것뿐입니다(목록은 그 한 곳에 있고 이 문구에 옮기지 않습니다). 레시피의 config.local.yaml 에서 그 run 의 켜기 키(recipe.yaml 의 그 run 의 enabled_by 에 적힌 sources.use.<키> — 원천 키와 다를 수 있음)를 false 로 두거나 recipe.yaml 의 그 run 을 빼고, 어댑터가 생긴 도구 판을 기다립니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"},
    "param_value_not_implemented": {"class": "config", "exit": 2, "recovery": "이 판에서 qa_extract 는 all 만, out_of_scope_mode 는 register_only 만, split_restore 는 none 만 됩니다. route_assignment=by_canonical_format 은 police_pdf·kci_meta 어댑터에서만, relevance_meta=rules_v3 은 kci_meta 어댑터에서만 됩니다 — 다른 어댑터는 none 이어야 합니다. qa_extract: config.local.yaml 의 qa.collect 를 지우거나 all 로 둡니다. out_of_scope_mode: config.local.yaml 의 qa.out_of_scope 를 지우거나 register_only 로 둡니다(include 는 ingest 회차 4 에서). 나머지: 도구 기본값(none)이므로 recipe.yaml 에 값을 적었다면 지웁니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"},
    "rights_store_denied": {"class": "rights", "exit": 2, "recovery": "레시피(--recipe 로 준 디렉터리)의 sources.toml 에서 이 원천 항목에 store 를 적습니다(적히지 않은 행위는 차단). 값은 사람이 정하는 권리 결정이고 근거(basis)에 그 결정 번호를 적습니다. spine 이 생기면 `pmodel decide` 의 원천 권리 입력이 이 표를 씁니다"},
    "disk_full": {"class": "resource", "exit": 2, "recovery": "output_dir 의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮깁니다"},
    "no_documents": {"class": "data", "exit": 1, "recovery": "원천 레코드를 하나도 읽지 못했습니다. measures 의 records_parse_error 와 logs/ 를 보고 원천 파일이 깨졌는지 확인합니다"},
    "postcheck_failed": {"class": "contract", "exit": 1, "recovery": "register 실행 중 새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. 결정적 도구라 그대로 다시 돌리면 같은 실패가 납니다 — <output>/_runs/register/<원천>/status.json 의 실패 항목을 담당자(도구 결함이면 도구 관리자 — 저장소 이슈, 원천 결함이면 원천을 마련한 담당)에게 넘기고, 고친 판으로 다시 실행합니다"},
    "artifact_check_failed": {"class": "contract", "exit": 1, "recovery": "이미 있는 산출물이 계약 검사를 통과하지 못했습니다. 산출물은 고치지 않습니다(불변). 세 경우가 있습니다 — ① 단독 재검사(postcheck --artifact)에서 걸림: 옮기거나 복사하다 파일이 깨졌거나 손으로 고쳤다면 그 산출물을 은퇴하고(먼저 저장소 루트에서 `uv run --offline python -m pmodel_core.retire output/ingest/<이름>/<12자>` 로 점검하고, 통과하면 그 디렉터리를 output/_retired/ingest/<이름>/ 로 옮김) 같은 레시피로 다시 만듭니다. 원천 루트를 옮긴 기계라면 --corpus-dir 로 이 기계의 원천 위치를 주고 다시 검사합니다. 산출물을 만든 도구 판과 지금 도구 판이 다르면(manifest producer.tool_version) 지금 도구로 다시 만들어 비교합니다. ② register 가 재사용하려던 같은 derivation_key 의 완성본이 manifest 와 다름(시작 전 검사 output.by_key 또는 실행 중 재대조, status.json 에 기록): 같은 내용은 같은 자리로 가므로 그대로는 다시 만들 수 없습니다 — 메시지에 적힌 그 완성본을 은퇴하고(먼저 저장소 루트에서 `uv run --offline python -m pmodel_core.retire <그 디렉터리>` 로 자식이 없는지 점검하고, 통과하면 output/_retired/ingest/<이름>/ 로 옮김) 같은 명령을 다시 실행합니다. ③ 부모를 먼저 은퇴함(재검사가 manifest 의 parent 를 찾지 못함): output/_retired/ingest/<이름>/ 에 그 부모가 있으면 되돌리거나(mv 로 제자리에) 이 산출물도 은퇴합니다"},
    "param_invalid": {"class": "config", "exit": 2, "recovery": "레시피 값이 도구 스키마에 맞지 않거나 없어진 키를 씁니다. 메시지의 키 이름과 이주 안내대로 config.local.yaml 또는 recipe.yaml 을 고칩니다"},
    "param_not_applicable": {"class": "config", "exit": 2, "recovery": "이 어댑터가 쓰지 않는 파라미터에 값이 있거나 필요한 값이 없습니다(amend_tags·history_versions·attachments·join, QA 어댑터의 qa_extract·origin_method·qa_id_fields, 범위 밖 하위가 있을 때의 out_of_scope_mode, origin_method = llm_permitted 일 때의 origin_model), 또는 하위 이름이 어댑터 표에 없습니다. recipe.yaml 의 그 원천 run(params_from_config)이나 sources.toml 의 그 원천 항목(origin_method·origin_model·qa_id_fields·out_of_scope_subsets)을 고칩니다. origin_method 를 모르면 unknown 을 적습니다 — human·llm_assisted 는 원천 설명서를, llm_permitted 는 생성 모델과 그 약관까지 확인한 사람이 정하는 값입니다(학습·평가 사용에 영향). llm_permitted 이면 origin_model 에 생성 모델 이름을 적고, 아니면 origin_model 을 지웁니다. 하위 이름은 docs/tools/ingest.md §4.6 표에서 확인합니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"},
    "rights_unknown_action": {"class": "rights", "exit": 2, "recovery": "sources.toml 의 행위 이름 또는 값이 목록(download·store·train·evaluate·rag_index·serve_output·distribute·serve_passage·cross_border_process·release_weights / deny·poc_only·allow) 밖입니다. 오타를 고칩니다"},
    "split_index_changed": {"class": "data", "exit": 2, "recovery": "원천 디렉터리의 `_intake/members.tsv`(반입 때 만든 파일 목록 — 파일마다 split 을 적은 표)가 sources.toml 의 `split_index.sha256` 과 다릅니다. 반입을 다시 했다면 반입 기록 문서(`docs/data/corpus-intake-*.md`)에 적힌 새 해시와 `sha256sum <그 파일>` 결과가 같은지 보고 sources.toml 의 값을 그 해시로 고칩니다. 반입을 다시 하지 않았는데 다르면 누가 파일을 고친 것이니 고치지 말고 관리자에게 알립니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"},
    "input_is_sample": {"class": "input", "exit": 2, "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 원천 단계를 `--sample` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 같은 `--sample` 을 붙입니다"},
    "env_missing_dependency": {"class": "environment", "exit": 2, "recovery": "pyarrow 또는 zstandard 를 불러오지 못했습니다. 저장소 루트에서 `uv sync` 로 data-cpu 환경을 다시 설치합니다(spine 이 생기면 `pmodel setup`)"},
    "paths_unknown": {"class": "environment", "exit": 2, "recovery": "corpus_dir·output_dir 를 모릅니다. 저장소 루트의 pmodel.toml 에 corpus_dir·output_dir 를 적거나(허용 키: corpus_dir·output_dir·work_dir·recipe, 모르는 키는 거부 — docs/tools/spine.md) --corpus-dir·--out 을 줍니다"},
    "internal_error": {"class": "bug", "exit": 1, "recovery": "예상하지 못한 예외입니다. status.json 의 traceback 을 붙여 도구 결함으로 도구 관리자(저장소 이슈)에게 알립니다. 같은 명령 재실행은 끝난 청크부터 이어 가지만 같은 자리에서 다시 실패할 수 있습니다"},
    "output_not_writable": {"class": "environment", "exit": 2, "recovery": "output_dir 에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다"},
    "meta_index_changed": {"class": "data", "exit": 2, "recovery": "meta_index.path(corpus.sqlite)의 sha256 이 sources.toml meta_index.sha256 과 다르거나 WAL 파일이 남아 있습니다. 반입을 다시 했다면 반입 기록 문서의 새 해시와 `sha256sum <그 파일>` 결과가 같은지 보고 sources.toml 의 meta_index.sha256 을 그 해시로 고칩니다. 반입을 다시 하지 않았는데 다르면 고치지 말고 관리자에게 알립니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"},
    "meta_record_missing": {"class": "input", "exit": 2, "recovery": "PDF 파일에 corpus.sqlite 의 짝 메타 행이 없습니다(ft_path 로 찾지 못함). corpus.sqlite 의 ft_path 접두와 이 원천의 파일 경로를 대조하고, 메타데이터가 없는 파일은 반입 기록을 확인합니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"},
}


def exit_code(name: str) -> int:
    return int(ERRORS.get(name, ERRORS["internal_error"])["exit"])  # type: ignore[arg-type]


def recovery(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["recovery"])
