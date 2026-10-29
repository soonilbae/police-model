# ruff: noqa: PLC0415, N812 — register 와의 순환 import 회피·pydantic 늦은 import; M = vendored manifest 관례(spine.md §3)
"""경계 검사 — precheck(시작 전 전수 조사)·postcheck(종료 시 전수 조사), 설계 §2.4·D2-0048.

검사 이름은 tool.toml `[precheck].items`·`[[produces]].postcheck` 와 같다. 각 검사는 문제 목록을 돌려주는
순수 함수다(빈 목록 = 통과). precheck 는 실패를 한 번에 모아 보고하고(종료코드 2), postcheck 가 통과해야만
manifest 를 쓴다(S4). 생산자 postcheck = types.toml checks ∪ requires(하류 요구 전부).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import re
import shutil
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from . import ledger, rawfiles, source_set
from ._vendor import manifest as M
from .adapters.common import RENDER_VERSION
from .meaning import MEASURES_MEANING
from .params import (
    CACHE_IGNORE,
    IMPLEMENTED,
    OFFLINE_ENV,
    PRODUCES_QA,
    PRODUCES_TEXT,
    SUBSETS,
    RegisterParams,
)
from .shards import iter_shards, shard_paths

Problems = list[str]
RAW_ENUMS = {
    "format": set(rawfiles.FORMAT_BY_EXT.values()) | {"other"},
    "magic": {"pdf", "ole", "zip", "parquet", "html", "jpeg", "png", "gif", "bmp", "tiff", "text", "unknown"},
    "flags": {"format_mismatch", "response_stub", "junk_file", "unindexed", "archive_member", "noncanonical_twin",
              "encrypted", "parse_error", "noncurrent_version", "out_of_scope", "register_only"},
    "exclude_reason": {"response_stub", "junk_file", "noncurrent_version", "out_of_scope", "register_only"},
    "route": {"hwp2md", "pdf2md"},
    "relevance_tier_meta": {"A", "B", "C", "X"},
}
TEXT_FLAGS = {"empty_body", "body_in_attachment", "noncurrent_version", "superseded_version", "out_of_scope"}  # 스텁은 raw 쪽만(계약 v2)
DOC_ROLES = {"corpus", "qa_context"}           # types.toml [types.text_jsonl.enums].doc_role 사본
QA_CONTEXT_KINDS = {"mrc016_context", "news_mrc_context"}          # QA 레코드 안에서 뺀 지문 문서(doc_role 배정 규칙 ingest.md §2.3)
TEXT_EXCLUDE = {"empty_body", "body_in_attachment"}
#: tool.toml [measures].names — meaning.py 의 기계적 사본에서(개발 시험·toolspec --check 가 tool.toml 과 같은지 본다)
MEASURE_NAMES: tuple[str, ...] = tuple(MEASURES_MEANING["names"])
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def nfc_ok(s: str) -> bool:
    return unicodedata.normalize("NFC", s) == s


# ══════════════════════════ precheck ══════════════════════════
@dataclass
class Finding:
    """precheck 항목 하나의 결과. error = tool.toml [errors] 이름(status.json error_type 으로 실림)."""

    item: str
    error: str | None
    message: str

    def line(self) -> str:
        tag = f" ({self.error})" if self.error else ""
        return f"{self.item}{tag}: {self.message}"


def precheck(raw_params: dict[str, Any], corpus: Path, out: Path, *, raw_name: str | None = None,
             text_name: str | None = None, source_review: dict[str, Any] | None = None,
             value_origin: str | dict[str, str] = "sources.toml·config.yaml·recipe.yaml",
             create_output: bool = True, qa_name: str | None = None, how_out: dict[str, Any] | None = None,
             ) -> tuple[RegisterParams | None, list[Finding], list[Finding]]:
    """시작 전 전수 조사(§2.4). 반환: (params, 실패 목록, 알림 목록). 실패는 한 번에 모아 보고한다.

    항목마다 「무엇이 없고, 어디서 만들며, 어떤 명령으로」를 적고, 오류 이름은 tool.toml [errors] 를 쓴다.
    """
    from pydantic import ValidationError

    fail: list[Finding] = []
    info: list[Finding] = []
    try:
        params = RegisterParams.model_validate(raw_params)
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(str(x) for x in err["loc"])
            # 행위 이름 오타·값 오타만 rights_unknown_action. rights 자체가 없거나 객체가 아니면 스키마 문제(param_invalid)
            unknown_action = loc.startswith("rights.") and err.get("type") in ("extra_forbidden", "literal_error")
            name = "rights_unknown_action" if unknown_action else "param_invalid"
            item = "rights.actions_known" if unknown_action else "params.schema"
            where = (value_origin.get(loc.split(".")[0], "sources.toml·config.yaml·recipe.yaml")
                     if isinstance(value_origin, dict) else value_origin)
            fail.append(Finding(item, name, f"{loc} — {err['msg']} (값을 준 곳: {where})"))
        return None, fail, info
    if source_review is None:
        fail.append(Finding("params.schema", "param_invalid",
                            "source_review 가 없다 — 원천을 읽는 도구는 resolved_config 에 sources.toml 원천 항목의 "
                            "{source, pending_human_decision, basis} 를 싣는다(§2.2). --params 에는 {params, source_review} "
                            "꾸러미나 산출물의 resolved_config.yaml 을 준다"))
    elif (set(source_review) != {"source", "pending_human_decision", "basis"} or source_review.get("source") != params.source
          or not isinstance(source_review.get("pending_human_decision"), bool)):
        fail.append(Finding("params.schema", "param_invalid",
                            f"source_review 모양이 틀렸다(키 source·pending_human_decision(true|false)·basis, "
                            f"source = {params.source}): "
                            f"{source_review!r}"))
    ad = params.adapter
    # params.adapter_applicability — 어댑터가 쓰는 파라미터만 값(해시에 든 필드는 도구가 읽는다, §6.6)
    if ad in ("law", "admrul") and params.amend_tags is None:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"{ad} 에는 amend_tags 가 필수 — recipe.yaml 의 params_from_config(config.yaml convert.amend_tags)"))
    if ad not in ("law", "admrul") and params.amend_tags is not None:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable", f"{ad} 는 amend_tags 를 쓰지 않는다"))
    if ad == "admrul" and params.history_versions is None:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            "admrul 에는 history_versions 가 필수 — recipe.yaml 의 params_from_config"
                            "(config.yaml sources.use.admrul_history_versions)"))
    if ad != "admrul" and params.history_versions is not None:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"history_versions 는 admrul 만 — 지금 {ad}"))
    if params.attachments is not None and ad != "admrul":
        fail.append(Finding("params.adapter_applicability", "param_not_applicable", f"attachments 는 admrul 만 — 지금 {ad}"))
    if params.join is not None and ad != "precedent":
        fail.append(Finding("params.adapter_applicability", "param_not_applicable", f"join 은 precedent 만 — 지금 {ad}"))
    # 계약 판 5 — QA 어댑터(tool.toml [adapters].produces_qa)의 파라미터
    is_qa = ad in PRODUCES_QA
    for k, where in (("qa_extract", "recipe.yaml 의 그 run params_from_config(config.yaml qa.collect)"),
                     ("origin_method", "sources.toml 의 그 원천 항목 origin_method(모르면 unknown)")):
        v = getattr(params, k)
        if is_qa and v is None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable", f"{ad} 에는 {k} 가 필수 — {where}"))
        # 판 7(§12.2): origin_method·origin_model 은 text 어댑터에도(문서 metadata 의 생성 출처) — qa_extract 만 QA 전용
        if not is_qa and v is not None and k == "qa_extract":
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                f"{k} 는 QA 어댑터(produces_qa)만 — 지금 {ad}"))
    for k in ("review", "origin_parts"):
        if not is_qa and getattr(params, k) is not None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                f"{k} 는 QA 어댑터(produces_qa)만 — 지금 {ad}. sources.toml 의 그 원천 항목에서 지운다"))
    if not is_qa and params.third_party_excerpt:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"third_party_excerpt 는 QA 어댑터(produces_qa)만 — 지금 {ad}"))
    # origin_model 짝(판 7, D2-0113 ⑤): origin_method 하나로 정한다 — llm_permitted ⇒ 필수, llm_prohibited ⇒ 선택,
    # 그 밖 ⇒ 없음(qa_record 기록도 그 밖이면 null). origin_parts 값은 보지 않는다
    if params.origin_method == "llm_permitted" and not (params.origin_model or "").strip():
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            "origin_method = llm_permitted 이면 origin_model(생성 모델 이름)이 필수 — "
                            "sources.toml 의 그 원천 항목 origin_model"))
    # qa_context 문서는 origin_method 를 origin_parts.context 에서 받아(§12.2) metadata.origin_model 이 필수가 되는데,
    # origin_model 은 기록 origin_method 의 모델 하나뿐이라 구성요소별 모델 이름을 적을 자리가 없다(회차 4d)
    if (params.origin_parts is not None and params.origin_parts.context == "llm_permitted"
            and params.origin_method != "llm_permitted"):
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"origin_parts.context = llm_permitted 이면 origin_method 도 llm_permitted 여야 한다 — 지금 "
                            f"origin_method = {params.origin_method}. 문맥 문서의 생성 모델 이름(origin_model)은 기록 "
                            "origin_method 의 모델 하나로만 적힌다. sources.toml 의 그 원천 항목에서 origin_method·"
                            "origin_model 을 고치거나 origin_parts.context 를 바로잡는다"))
    if params.origin_model is not None and params.origin_method not in ("llm_permitted", "llm_prohibited"):
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"origin_model 은 origin_method 가 llm_permitted·llm_prohibited 일 때만 — 지금 origin_method = "
                            f"{params.origin_method}. sources.toml 의 그 원천 항목에서 origin_model 을 지운다"))
    for sub in params.register_only_subsets:
        if sub in params.out_of_scope_subsets:
            fail.append(Finding("params.subsets_known", "param_not_applicable",
                                f"register_only_subsets 의 {sub!r} 가 out_of_scope_subsets 에도 있다 — 한 곳에만 적는다(§12.8 ③)"))
    if is_qa and not params.qa_id_fields:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"{ad} 에는 qa_id_fields 가 필수(비지 않음) — sources.toml 의 그 원천 항목 qa_id_fields"))
    if not is_qa and params.qa_id_fields:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"qa_id_fields 는 QA 어댑터(produces_qa)만 — 지금 {ad}"))
    if params.out_of_scope_subsets and params.out_of_scope_mode is None:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            "out_of_scope_subsets 가 있으면 out_of_scope_mode 가 필수 — recipe.yaml 의 그 run "
                            "params_from_config(config.yaml qa.out_of_scope)"))
    if not params.out_of_scope_subsets and params.out_of_scope_mode is not None:
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            "out_of_scope_mode 는 out_of_scope_subsets 가 비지 않을 때만 — recipe.yaml 의 그 run 에서 뺀다"))
    # 계약 판 8 — route_assignment·relevance_meta·meta_index·academic_* 어댑터 적용 가능성
    if ad in ("police_pdf", "kci_meta") and params.route_assignment == "none":
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"{ad} 는 route_assignment = none 을 명시할 수 없음 — "
                            "값을 주지 않으면 by_canonical_format 으로 해석됨(§13.2). recipe.yaml 에서 route_assignment 줄을 지운다"))
    if ad not in ("police_pdf", "kci_meta") and params.route_assignment == "by_canonical_format":
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"route_assignment = by_canonical_format 는 police_pdf·kci_meta 만 — 지금 {ad}. "
                            "행정규칙 첨부의 경로 배정은 다음 회차 — 지금은 hwp2md 의 ingest_format 입력 방식"))
    if ad == "kci_meta" and params.relevance_meta == "none":
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            "kci_meta 는 relevance_meta = none 을 명시할 수 없음 — "
                            "값을 주지 않으면 rules_v3 으로 해석됨(§13.4 ⑤). recipe.yaml 에서 relevance_meta 줄을 지운다"))
    if ad != "kci_meta" and params.relevance_meta == "rules_v3":
        fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                            f"relevance_meta = rules_v3 는 kci_meta 만 — 지금 {ad}"))
    # meta_index·academic_* — kci_meta 전용
    if ad == "kci_meta":
        if params.meta_index is None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                "kci_meta 에는 meta_index 가 필수 — sources.toml 의 kci 원천 항목에 meta_index = {path, sha256, source} 를 적는다"))
        if params.academic_cpt_tiers is None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                "kci_meta 에는 academic_cpt_tiers 가 필수 — recipe.yaml 의 kci run params_from_config "
                                "(config.yaml screening.academic.cpt_tiers)"))
        if params.academic_c_tier_domains is None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                "kci_meta 에는 academic_c_tier_domains 가 필수 — recipe.yaml 의 kci run params_from_config "
                                "(config.yaml screening.academic.c_tier_include_domains)"))
        # academic_c_tier_domains 값이 DOMAIN_LABELS 밖이면 param_invalid
        if params.academic_c_tier_domains is not None:
            from .adapters.academic_rules import _DOMAIN_LABEL_SET
            bad_domains = [d for d in params.academic_c_tier_domains if d not in _DOMAIN_LABEL_SET]
            if bad_domains:
                fail.append(Finding("params.adapter_applicability", "param_invalid",
                                    f"academic_c_tier_domains 에 taxonomy 밖 분야 이름이 있다: {bad_domains} — "
                                    f"corpus/policecorpus/config/taxonomy.yaml 의 label 값만 허용"))
    else:
        if params.meta_index is not None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                f"meta_index 는 kci_meta 만 — 지금 {ad}"))
        if params.academic_cpt_tiers is not None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                f"academic_cpt_tiers 는 kci_meta 만 — 지금 {ad}"))
        if params.academic_c_tier_domains is not None:
            fail.append(Finding("params.adapter_applicability", "param_not_applicable",
                                f"academic_c_tier_domains 는 kci_meta 만 — 지금 {ad}"))
    # params.subsets_known — 하위 이름이 어댑터의 닫힌 목록(§4.6) 또는 all, out_of_scope 는 파일 단위 하위만
    known, file_level = SUBSETS.get(ad, ((), ()))
    for sub in params.register_only_subsets:
        if sub not in file_level:
            fail.append(Finding("params.subsets_known", "param_not_applicable",
                                f"register_only_subsets 의 {sub!r} 는 {ad} 의 파일 단위 하위가 아니다 — 하위(ingest.md §4.6): "
                                f"{', '.join(file_level) or '없음'}"))
    for sub in params.out_of_scope_subsets:
        if sub != "all" and sub not in file_level:
            fail.append(Finding("params.subsets_known", "param_not_applicable",
                                f"out_of_scope_subsets 의 {sub!r} 는 {ad} 의 파일 단위 하위가 아니다 — 하위(ingest.md §4.6): "
                                f"{', '.join(file_level) or '없음'}"))
    for q in params.qa_id_fields:
        if q.subset != "all" and q.subset not in known:
            fail.append(Finding("params.subsets_known", "param_not_applicable",
                                f"qa_id_fields 의 subset {q.subset!r} 는 {ad} 의 하위가 아니다 — 하위(ingest.md §4.6): "
                                f"{', '.join(known) or '없음'}, 또는 all"))
    if not params.id_fields and ad in PRODUCES_TEXT:
        fail.append(Finding("params.schema", "param_invalid",
                            "id_fields 가 비었다 — sources.toml 원천 항목의 id_fields(metadata.src 에 반드시 있어야 할 식별 필드)를 적는다"))
    for k, allowed in IMPLEMENTED.items():
        v = getattr(params, k)
        if v not in allowed and not (k in ("qa_extract", "out_of_scope_mode") and v is None):
            name = "adapter_not_implemented" if k == "adapter" else "param_value_not_implemented"
            # 구현 목록은 코드 상수(params.IMPLEMENTED — [adapters] 사본, 대조 시험)에서 만든다 — 회복 문구에 사본을 두지 않음(D2-0071 ③)
            impl = "·".join(str(x) for x in allowed if x is not None)
            fail.append(Finding("params.implemented", name, f"{k} = {v!r} 은 이 판에서 구현되지 않음 — 이 판의 구현: {impl}"))
    if not corpus.is_dir():
        fail.append(Finding("inputs.globs_resolve", "input_missing",
                            f"corpus_dir 가 없다: {corpus} — pmodel.toml corpus_dir 또는 --corpus-dir"))
    else:
        for g in params.inputs:
            if not [p for p in glob.glob(str(corpus / g)) if Path(p).is_file()]:
                fail.append(Finding("inputs.globs_resolve", "input_missing",
                                    f"glob 에 맞는 파일이 없다: {g} (corpus_dir {corpus} 아래)"))
        if params.attachments is not None:
            a = params.attachments
            for nm, rel, kind in (("index", a.index, "file"), ("base", a.base, "dir"), ("scan", a.scan, "dir")):
                p = corpus / rel
                if (kind == "file" and not p.is_file()) or (kind == "dir" and not p.is_dir()):
                    fail.append(Finding("inputs.globs_resolve", "input_missing", f"attachments.{nm} 가 없다: {rel}"))
            if not (a.scan.rstrip("/") + "/").startswith(a.base.rstrip("/") + "/"):
                fail.append(Finding("inputs.globs_resolve", "input_missing",
                                    f"attachments.scan({a.scan}) 이 base({a.base}) 아래가 아니다"))
        if params.join is not None and not (corpus / params.join.index).is_file():
            fail.append(Finding("inputs.globs_resolve", "input_missing", f"join.index 가 없다: {params.join.index}"))
        # inputs.split_index(판 7, §12.6) — sha256 고정 대조·열·split_map 밖 값
        fail += [Finding("inputs.split_index", name, msg) for name, msg in source_set.read_split_index(params, corpus)[1]]
        # inputs.meta_index(계약 판 8, §13.4 ②③) — sha256·-wal·표 모양·파일 짝
        if params.meta_index is not None:
            from .adapters import kci_meta as _kci_mod
            fail += [Finding("inputs.meta_index", name, msg) for name, msg in _kci_mod.check_meta(params, corpus)]
        # inputs.attach_kind_reserved(판 7, §12.10) — raw origin.subtype "record" 는 텍스트 원천 파일 행 전용
        if params.attachments is not None and (corpus / params.attachments.index).is_file():
            bad_kind = 0
            with open(corpus / params.attachments.index, encoding="utf-8") as fh:
                for ln in fh:
                    if ln.strip():
                        try:
                            bad_kind += json.loads(ln).get("kind") == "record"
                        except (ValueError, AttributeError):
                            continue
            if bad_kind:
                fail.append(Finding("inputs.attach_kind_reserved", "input_schema_mismatch",
                                    f"첨부 색인 {params.attachments.index} 에 kind = \"record\" 인 행 {bad_kind}개 — record 는 "
                                    "텍스트 원천 파일 행의 예약 값(raw origin.subtype). 색인을 만든 반입 도구에서 kind 를 고친다"))
        fail += [Finding("inputs.schema_probe", "input_schema_mismatch", m.split(": ", 1)[1] if m.startswith("inputs.") else m)
                 for m in schema_probe(params, corpus)]
    if params.rights.store not in ("allow", "poc_only"):
        fail.append(Finding("rights.store_allowed", "rights_store_denied",
                            f"store = {params.rights.store} — sources.toml 이 원천 항목에 store 를 적는다(사람 결정)"))
    for mod in ("pyarrow", "zstandard"):
        if importlib.util.find_spec(mod) is None:
            fail.append(Finding("env.python_deps", "env_missing_dependency", f"{mod} 를 import 할 수 없다 — `uv sync`"))
    # env.offline — ingest 에는 네트워크를 여는 경로가 없다. 오프라인 env 를 실제로 보고, 실행은 그 값을 스스로 켠 채 돈다
    missing_env = [k for k, v in OFFLINE_ENV.items() if os.environ.get(k) != v]
    info.append(Finding("env.offline", None, "오프라인 env 모두 켜짐" if not missing_env else
                        f"꺼진 오프라인 env {missing_env} — ingest 는 네트워크를 쓰지 않으므로 통과, 실행 중에는 도구가 켠다"))
    # output.dir_writable — create_output=False(시작 전 검사만)면 출력 루트에 아무것도 남기지 않는다: 없으면 만들지 않고
    # 가장 가까운 있는 조상 디렉터리의 쓰기 권한으로 판정, 있으면 _tmp-probe 를 만들었다 바로 지움
    probe_at = out
    try:
        if create_output:
            out.mkdir(parents=True, exist_ok=True)
        if out.is_dir():
            t = out / f"{M.TMP_DIR_PREFIX}probe"
            t.mkdir(exist_ok=True)
            t.rmdir()
        elif out.exists():
            raise OSError("디렉터리가 아니라 파일이다")
        else:
            probe_at = next(a for a in out.parents if a.exists())
            if not (probe_at.is_dir() and os.access(probe_at, os.W_OK | os.X_OK)):
                raise OSError(f"만들 자리({probe_at})에 쓸 권한이 없다")
    except OSError as e:
        fail.append(Finding("output.dir_writable", "output_not_writable", f"{out} 에 쓸 수 없다 — {e}"))
    else:
        need = sum(Path(p).stat().st_size for g in params.inputs for p in glob.glob(str(corpus / g)) if Path(p).is_file())
        free = shutil.disk_usage(probe_at).free
        if free < need * 3:  # 도구 상수: 텍스트 원천의 3배(partial 청크 + 산출 + 여유). 첨부는 복사하지 않음
            fail.append(Finding("env.disk_free", "disk_full", f"여유 {free:,} B < 필요 추정 {need * 3:,} B"))
    if not fail:
        stem = params.source.replace("_", "-")
        rep_info, rep_fail = by_key_report(params, out, raw_name or f"{stem}-raw", text_name or f"{stem}-text",
                                           source_review, qa_name=qa_name or f"{stem}-qa", corpus=corpus, how_out=how_out)
        info += rep_info
        fail += rep_fail
    return params, fail, info


def cached_problem(kind: str, d: Path) -> Finding | None:
    """by-key 적중 = 완성본 + 키 일치 + **내용이 manifest files[] 와 같음**. 다르면(변조·잘림) 재사용하지 않는다 —
    같은 내용으로 다시 만들어도 같은 content_id 자리라 그 완성본에 정착하므로 새로 만들 수도 없어 멈추고 알린다(§2.4 ⑧·§6.3)."""
    probs = M.verify_dir(d)
    if not probs:
        return None
    changed = "; ".join(p.strip() for p in probs[:6])
    return Finding("output.by_key", "artifact_check_failed",
                   f"{kind}: 같은 derivation_key 의 완성본 {d} 이 manifest 와 다르다({changed}) — 재사용하지 않고 멈춤. "
                   "같은 내용은 같은 자리로 가므로 그대로는 다시 만들 수 없다")


def by_key_report(params: RegisterParams, out: Path, raw_name: str, text_name: str,
                  source_review: dict[str, Any] | None, qa_name: str | None = None, *, corpus: Path | None = None,
                  how_out: dict[str, Any] | None = None) -> tuple[list[Finding], list[Finding]]:
    """output.by_key — (알림, 실패). 산출물마다(raw → text → qa, 그 어댑터가 내는 것만) 같은 derivation_key 의 완성본이
    있으면 내용을 대조한 뒤 「재사용될 것」(다르면 실패), partial 이 있으면 「이어서 할 것」.
    how_out 을 주면 역할마다 (적중, keyindex 의 이유)를 적는다 — 훑기 적중은 포인터를 다시 적어 실행 중 조회가 FOUND_INDEX 가
    되므로, 완료 줄의 이유는 이 조회의 것을 쓴다(계약 판 6 결함 ②)."""
    from . import source_set
    from .register import derivation, lookup_key

    found: list[Finding] = []
    roles: list[tuple[str, str, str]] = [("raw", "raw_files", raw_name)]
    if params.adapter in PRODUCES_TEXT:
        roles.append(("text", "text_jsonl", text_name))
    if params.adapter in PRODUCES_QA:
        roles.append(("qa", "qa_jsonl", qa_name or f"{params.source.replace('_', '-')}-qa"))
    parents: list[dict[str, Any]] = []
    inv = source_set.inventory(params, corpus) if corpus is not None else None
    for i, (role, kind, name) in enumerate(roles):
        key = derivation(params, list(parents), role, source_review, inv)
        hit, how = lookup_key(out, name, key)
        if how_out is not None:
            how_out[role] = (hit is not None, how)
        if hit is None:
            part = (out / "_partial" / key.split(":")[1]).is_dir()
            found.append(Finding("output.by_key", None, f"{kind}: 새로 만든다{' (partial 에서 이어서)' if part else ''}"))
            for _r, k2, _n in roles[i + 1:]:
                found.append(Finding("output.by_key", None, f"{k2}: 새로 만든다(앞 산출물 확정 뒤)"))
            return found, []
        bad = cached_problem(kind, hit)
        if bad:
            return found, [bad]
        last = i == len(roles) - 1
        found.append(Finding("output.by_key", None, f"{kind}: 재사용될 것 — {hit}{' (실행하지 않음)' if last else ''}"))
        m = M.read_manifest(hit) or {}
        parents.append({"role": role, "content_id": m.get("content_id")})
    return found, []


def schema_probe(params: RegisterParams, corpus: Path) -> Problems:
    """형식 머리 확인 — parquet 은 모든 파일의 열 목록, JSON 은 정렬한 첫·끝 파일의 최상위 키."""
    files = sorted({rawfiles.rel_nfc(Path(p), corpus): Path(p) for g in params.inputs
                    for p in glob.glob(str(corpus / g)) if Path(p).is_file()}.items())
    if not files:
        return []
    probs: Problems = []
    if params.adapter == "precedent":
        import pyarrow.parquet as pq

        need = {"판례정보일련번호", "사건명", "사건번호", "선고일자", "선고", "법원명", "사건종류명", "판결유형",
                "판시사항", "판결요지", "참조조문", "참조판례", "전문", "데이터출처명"}
        for rel, p in files:
            cols = set(pq.read_schema(p).names)
            if need - cols:
                probs.append(f"inputs.schema_probe: {rel} 에 열이 없다: {sorted(need - cols)} (input_schema_mismatch)")
    elif params.adapter in ("p115", "mrc016", "news_mrc"):
        probs += qa_schema_probe(params.adapter, files)
    elif params.adapter in ("aihub_criminal", "aihub_admin", "p019", "trustbench"):
        probs += label_schema_probe(params.adapter, files)
    else:
        top = {"law": "법령", "admrul": "AdmRulService"}.get(params.adapter)
        # 정렬 순으로 앞·뒤에서 「읽히는」 첫 파일을 탐침한다 — 스텁·깨진 파일 하나가 원천 전체를 막지 않게(§2.1)
        def first_ok(seq: list[tuple[str, Path]]) -> tuple[str, Any] | None:
            for rel, p in seq[:200]:
                try:
                    data = p.read_bytes()
                    if b"\xec\x9d\xbc\xec\xb9\x98\xed\x95\x98\xeb\x8a\x94" in data[:2000]:  # 「일치하는」 = 빈 응답
                        continue
                    return rel, json.loads(data)
                except (OSError, ValueError):
                    continue
            return None
        for probe in (first_ok(files), first_ok(files[::-1])):
            if probe is None:  # 전부 스텁·깨진 파일 — 형식 문제가 아니라 데이터 문제(실행이 no_documents 로 멈춤)
                continue
            rel, doc = probe
            if top and (not isinstance(doc, dict) or top not in doc):
                probs.append(f"inputs.schema_probe: {rel} 최상위에 `{top}` 가 없다 (input_schema_mismatch)")
    return probs


P115_PROBE = {"issue_qa": ("info", "jdgmnInfo"), "other_qa": ("id", "question", "answer"),
              "sbl": ("사건번호",)}


def qa_schema_probe(adapter: str, files: list[tuple[str, Path]]) -> Problems:
    """판 5: 하위가 여럿인 QA 어댑터는 하위마다(파일 이름의 배포 구조로 고른 묶음) 정렬 첫·끝 파일의 형식 머리.
    016 은 파일이 수백 MB 라 머리 64 KB 에서 최상위 `data` 목록이 시작하는지만 본다(전체 파싱은 raw 단계)."""
    from .adapters import mrc016

    probs: Problems = []
    groups: dict[str, list[tuple[str, Path]]] = {}
    for rel, p in files:
        name = rel.rsplit("/", 1)[-1]
        if adapter in mrc016.SHAPES:
            split, sub = mrc016.parse_name(name, adapter)
            if sub is None:
                probs.append(f"inputs.schema_probe: {rel} — 파일 이름이 {{TL,VL}}_<하위>.json 이 아니다(하위 = ingest.md §4.6: "
                             f"{', '.join(mrc016.SHAPES[adapter][0])}) (input_schema_mismatch)")
                continue
            groups.setdefault(sub, []).append((rel, p))
        else:
            g = "sbl" if name.startswith("SbL_") else ("other_qa" if name.startswith("Other_") else "issue_qa")
            groups.setdefault(g, []).append((rel, p))
    for g, seq in sorted(groups.items()):
        for rel, p in {seq[0][0]: seq[0], seq[-1][0]: seq[-1]}.values():
            try:
                if adapter in mrc016.SHAPES:
                    with open(p, "rb") as fh:
                        headb = fh.read(65536).decode("utf-8", errors="replace")
                    if not re.search(r'"data"\s*:\s*\[', headb):
                        probs.append(f"inputs.schema_probe: {rel} 머리에 최상위 `data` 목록이 없다 (input_schema_mismatch)")
                    continue
                doc = json.loads(p.read_bytes())
            except (OSError, ValueError) as e:
                probs.append(f"inputs.schema_probe: {rel} 을 읽지 못했다({type(e).__name__}) (input_schema_mismatch)")
                continue
            need = P115_PROBE[g]
            if not isinstance(doc, dict) or (g == "sbl" and not ({"판례일련번호", "행정심판재결례일련번호"} & set(doc))) \
                    or any(k not in doc for k in need):
                probs.append(f"inputs.schema_probe: {rel}({g}) 최상위 키가 기대와 다르다 — 필요 {list(need)} "
                             f"(input_schema_mismatch)")
    return probs


def label_schema_probe(adapter: str, files: list[tuple[str, Path]]) -> Problems:
    """회차 4b 의 파일 1 = 레코드 1 어댑터: 라벨 JSON(하위마다) 정렬 첫·끝 파일의 형식 머리를 어댑터의 라벨 판정으로.
    원천 CSV·XML 은 파일마다 raw 단계가 판정(형식이 틀린 파일 = parse_error)하므로 여기서는 보지 않는다."""
    from .adapters import lawqa, p019, trustbench

    groups: dict[str, list[tuple[str, Path]]] = {}
    for rel, p in files:
        name = rel.rsplit("/", 1)[-1]
        if not name.endswith(".json"):
            continue
        if adapter in lawqa.ADAPTERS:
            pl = lawqa.parse_label_name(name, adapter)
            sub = pl[0] if pl else None
        elif adapter == "p019":
            sub = p019.label_subset(name)
        else:
            pn = trustbench.parse_name(name)
            sub = pn[0] if pn else None
        if sub is not None:
            groups.setdefault(sub, []).append((rel, p))
    def why_not(sub: str, p: Path) -> str | None:
        try:
            doc = json.loads(p.read_bytes())
        except (OSError, ValueError) as e:
            return f"읽지 못했다({type(e).__name__})"
        return (lawqa.label_ok(doc) if adapter in lawqa.ADAPTERS else p019.label_ok(doc, sub) if adapter == "p019"
                else trustbench.label_ok(doc, sub))

    probs: Problems = []
    for sub, seq in sorted(groups.items()):
        # 정렬 앞·뒤에서 각각 모양이 맞는 첫 파일을 찾는다 — 깨진 파일 하나가 원천 전체를 막지 않게(§2.1, 그 파일은 raw parse_error)
        for side in (seq[:200], seq[::-1][:200]):
            whys = []
            for rel, p in side:
                w = why_not(sub, p)
                if w is None:
                    break
                whys.append(f"{rel}: {w}")
            else:
                probs.append(f"inputs.schema_probe: 하위 {sub} 의 앞·뒤 {len(side)}개 파일 중 기대 모양이 하나도 없다 — "
                             f"{whys[:2]} (input_schema_mismatch)")
                break
    return probs


# ══════════════════════════ 공통 ══════════════════════════
def check_layout(d: Path, sub: str, *, allow_empty: bool = False) -> Problems:
    """샤드 규약. allow_empty = 레코드 0 개면 샤드 0 개(디렉터리 없음)도 맞음(text_jsonl·qa_jsonl, 계약 판 5)."""
    probs: Problems = []
    sd = d / sub
    if not sd.is_dir():
        return [] if allow_empty else [f"layout.{sub}_shards: {sub}/ 가 없다"]
    names = sorted(x.name for x in sd.iterdir())
    exp = [f"shard_{i:06d}.jsonl.zst" for i in range(len(names))]
    if names != exp:
        probs.append(f"layout.{sub}_shards: 샤드 이름이 000000 부터 연속이 아니거나 다른 파일이 있다: {names[:5]}…")
    return probs


def check_artifact_common(d: Path, *, expected_params_hash: str | None, payload_dir: str) -> Problems:
    probs: Problems = []
    mp = d / M.MEASURES_NAME
    if not mp.is_file():
        probs.append("artifact.measures_present: measures.json 이 없다")
    else:
        meas = json.loads(mp.read_text(encoding="utf-8"))
        miss = [k for k in MEASURE_NAMES if k not in meas]
        extra = sorted(set(meas) - set(MEASURE_NAMES))
        if miss or extra:
            probs.append(f"artifact.measures_present: 키 집합이 선언과 다름 — 없음 {miss}, 선언 밖 {extra}")
    rc = d / M.RESOLVED_CONFIG_NAME
    if not rc.is_file():
        probs.append("artifact.resolved_config: resolved_config.yaml 이 없다")
    else:
        # 머리 세 줄(규칙 판·re-run·tool)과 본문 닫힌 키·cache_ignore 키 없음·규약 렌더와 바이트 같음 — vendored manifest 가 본다
        try:
            body = M.read_resolved_config(rc)["body"]
        except M.ManifestError as e:
            probs.append(f"artifact.resolved_config: {e}")
            body = None
        if body is not None:
            got = M.params_hash(body["params"])
            if "source_review" not in body:
                probs.append("artifact.resolved_config: 최상위 source_review 가 없다(원천을 읽는 도구는 필수, §2.2)")
            if list(body.get("params_hash_excludes", [])) != list(CACHE_IGNORE):
                probs.append("artifact.resolved_config: params_hash_excludes 가 tool.toml cache_ignore 와 다르다")
            if expected_params_hash is not None and got != expected_params_hash:
                probs.append(f"artifact.resolved_config: params_hash 재계산 {got} ≠ manifest {expected_params_hash}")
    if not (d / M.LOGS_DIR / M.RUN_CONTEXT_NAME).is_file():
        probs.append("artifact.resolved_config: logs/run_context.json 이 없다(실행 문맥 기록, 내용은 검사하지 않음)")
    allowed_top = {payload_dir, M.RESOLVED_CONFIG_NAME, M.MEASURES_NAME, M.MANIFEST_NAME, M.LOGS_DIR}
    extra = sorted(x.name for x in d.iterdir() if x.name not in allowed_top)
    if extra:
        probs.append(f"artifact.files_listed: 산출물에 계약 밖 파일이 있다: {extra}")
    if (d / M.MANIFEST_NAME).is_file():
        probs += [f"artifact.files_listed: {x}" for x in M.verify_dir(d)]
    return probs


def read_measures(d: Path) -> dict[str, Any]:
    p = d / M.MEASURES_NAME
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def manifest_provenance(d: Path, expected: str | None) -> str | None:
    """대조할 manifest provenance_class — register 중에는 쓸 값(manifest 를 아직 쓰지 않음), 단독 재검사는 manifest.json 의 값."""
    if (d / M.MANIFEST_NAME).is_file():
        return (M.read_manifest(d) or {}).get("provenance_class")
    return expected


def provenance_problems(d: Path, expected: str | None, units: Any, *, default: str | None, qa: bool) -> Problems:
    """ingest.provenance_derivation(§12.2) — 산출물의 기록·문서에서 다시 유도한 값 = manifest provenance_class."""
    got = manifest_provenance(d, expected)
    want = ledger.derive_provenance(units, default=default, qa=qa)
    return [] if got == want else [f"ingest.provenance_derivation: manifest provenance_class {got!r} ≠ 기록·문서에서 유도한 값 {want!r}"]


def raw_ledger_files(params: RegisterParams, corpus: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """raw 장부 파일 칸을 원천·raw 행에서 다시 셈 — 찾은 파일은 glob 을 다시 펴서, 등록은 텍스트 원천 파일 행, 잡파일은 그 행의 사유."""
    located = source_set.resolve_inputs(corpus, params.inputs)
    recs = [r for r in rows if (r.get("origin") or {}).get("subtype") == "record"]
    junk = sum(1 for r in recs if (r.get("triage") or {}).get("exclude_reason") == "junk_file")
    return ledger.file_fields(located=len(located), registered=len(recs), junk=junk)


def raw_stub_rows(rows: Any) -> int:
    return sum(1 for r in rows if (r.get("origin") or {}).get("subtype") == "record"
               and (r.get("triage") or {}).get("exclude_reason") == "response_stub")


# ══════════════════════════ raw_files postcheck ══════════════════════════
def postcheck_raw(d: Path, *, params: RegisterParams, corpus: Path, expected_params_hash: str | None,
                  facts: dict[str, Any] | None = None, threads: int = 16, expected_provenance: str | None = None) -> Problems:
    probs = check_layout(d, "index")
    rows: list[dict[str, Any]] = []
    try:
        for r in iter_shards(d / "index"):
            if not isinstance(r, dict):
                probs.append("jsonl.parse_utf8: 줄이 JSON 객체가 아니다")
                continue
            rows.append(r)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return probs + [f"jsonl.parse_utf8: {e}"]
    req = ("id", "path", "size", "sha256", "format", "magic", "source", "rights_ref", "origin", "attached_to", "triage")
    bad_fields = 0
    ids: list[str] = []
    enum_bad: Counter = Counter()
    for r in rows:
        if any(k not in r for k in req) or not isinstance(r.get("size"), int) or r.get("size", -1) < 0 \
                or not _HEX64.match(str(r.get("sha256"))) or not isinstance(r.get("origin"), dict) \
                or not isinstance(r.get("triage"), dict) or not isinstance(r.get("attached_to"), list):
            bad_fields += 1
            continue
        ids.append(r["id"])
        t = r["triage"]
        for k, val in (("format", r["format"]), ("magic", r["magic"])):
            if val not in RAW_ENUMS[k]:
                enum_bad[f"{k}={val}"] += 1
        for f in t.get("flags", []):
            if f not in RAW_ENUMS["flags"]:
                enum_bad[f"flag={f}"] += 1
        if t.get("exclude_reason") not in RAW_ENUMS["exclude_reason"] | {None}:
            enum_bad[f"exclude_reason={t.get('exclude_reason')}"] += 1
        if t.get("route") not in RAW_ENUMS["route"] | {None}:
            enum_bad[f"route={t.get('route')}"] += 1
        if t.get("relevance_tier_meta") not in RAW_ENUMS["relevance_tier_meta"] | {None}:
            enum_bad[f"relevance_tier_meta={t.get('relevance_tier_meta')}"] += 1
        # origin 선택 키 꼴 검사(계약 판 8 §13.5)
        org = r.get("origin") or {}
        if "lang" in org:
            import re as _re
            if not _re.fullmatch(r"[a-z]{2}", str(org["lang"])):
                enum_bad[f"origin.lang={org['lang']!r}"] += 1
        if "record_id" in org and not str(org["record_id"]).strip():
            enum_bad["origin.record_id=empty"] += 1
        p = r["path"]
        if not nfc_ok(p) or p.startswith("/") or ".." in PurePosixPath(p).parts or "\\" in p or not (
                r["id"] == f"raw:{p}" or re.fullmatch(re.escape(f"raw:{p}") + r"~[0-9a-f]{8}", r["id"])):
            probs.append(f"entry.path_relative_nfc: {p!r}")
    if bad_fields:
        probs.append(f"entry.required_fields: 필수 필드·형이 틀린 행 {bad_fields}")
    if len(set(ids)) != len(ids):
        probs.append(f"entry.id_unique: 겹치는 id {len(ids) - len(set(ids))}")
    if ids != sorted(ids):
        probs.append("entry.order_by_id: 줄 순서가 id 코드포인트 오름차순이 아니다")
    if enum_bad:
        probs.append(f"entry.enums: 닫힌 목록 밖 값 {dict(enum_bad)}")
    refs = {r.get("rights_ref") for r in rows} | {r.get("source") for r in rows}
    if refs - {params.source}:
        probs.append(f"entry.single_rights_ref: rights_ref/source 가 원천 키 하나가 아니다: {sorted(map(str, refs))}")
    by_id = {r["id"]: r for r in rows if "id" in r}
    for r in rows:
        t = r.get("triage") or {}
        if t.get("canonical") is False:
            tgt = by_id.get(t.get("canonical_of"))
            if tgt is None or (tgt.get("triage") or {}).get("canonical") is not True:
                probs.append(f"triage.canonical_pairing: {r['id']} → {t.get('canonical_of')}")
        if t.get("convert") is True and t.get("route") not in RAW_ENUMS["route"]:
            probs.append(f"triage.route_consistent: convert=true 인데 route={t.get('route')} ({r['id']})")
        if t.get("route") is None and t.get("convert") is True:
            probs.append(f"triage.route_consistent: route=null 인데 convert=true ({r['id']})")

    # entry.files_exist_size_match(하류 convert 요구) + ingest.sha256_from_bytes — 전수
    def stat_and_hash(r: dict[str, Any]) -> str | None:
        p = corpus / r.get("path_on_disk", r["path"])
        if not p.is_file():
            return f"없음 {r['path']}"
        if p.stat().st_size != r["size"]:
            return f"크기 {r['path']}"
        size, sha, _magic = rawfiles.hash_file(p)
        if sha != r["sha256"]:
            return f"sha {r['path']}"
        return None

    with ThreadPoolExecutor(max_workers=threads) as ex:
        bad = [x for x in ex.map(stat_and_hash, rows) if x]
    miss = [b for b in bad if not b.startswith("sha")]
    shabad = [b for b in bad if b.startswith("sha")]
    if miss:
        probs.append(f"entry.files_exist_size_match: {len(miss)}행 — {miss[:5]}")
    if shabad:
        probs.append(f"ingest.sha256_from_bytes: 바이트에서 다시 계산한 sha256 이 다른 행 {len(shabad)} — {shabad[:5]}")

    # ingest.route_rule(§13.6) — 모든 행이 §13.2 배정표·convert 규칙을 따름
    if params.route_assignment == "by_canonical_format":
        route_bad: list[str] = []
        for r in rows:
            t = r.get("triage") or {}
            fmt = r.get("format", "other")
            exp_route = rawfiles.ROUTE_BY_FORMAT.get(fmt)
            got_route = t.get("route")
            if got_route != exp_route:
                route_bad.append(f"{r['id']}: route {got_route!r} ≠ expected {exp_route!r}")
            # convert 규칙(§13.2):
            # - route=null → convert=null
            # - route 있고 exclude_reason ≠ null → convert=false
            # - route 있고 exclude_reason=null → convert=bool (true 또는 false — kci_meta 의 등급 기반 false 허용)
            exp_convert_null = (exp_route is None)
            got_convert = t.get("convert")
            got_exclude = t.get("exclude_reason")
            if exp_convert_null and got_convert is not None:
                route_bad.append(f"{r['id']}: route=null 이면 convert=null — got {got_convert!r}")
            if not exp_convert_null and got_convert is None and got_exclude is None:
                route_bad.append(f"{r['id']}: route={exp_route!r} 이고 exclude_reason=null 이면 convert 는 bool — got null")
            if not exp_convert_null and got_exclude is not None and got_convert is not False:
                route_bad.append(f"{r['id']}: route={exp_route!r} 이고 exclude_reason={got_exclude!r} 이면 convert=false — got {got_convert!r}")
        if route_bad:
            probs.append(f"ingest.route_rule: {len(route_bad)}행 — {route_bad[:3]}")

    # ingest.relevance_recheck(§13.6) — kci_meta: 메타 행을 다시 읽어 등급·convert 를 재계산해 행과 같음
    if params.adapter == "kci_meta" and params.meta_index is not None:
        try:
            from .adapters import kci_meta as _kci_chk
            from pathlib import PurePosixPath as _PPPC
            _meta_parent = str(_PPPC(params.meta_index.path).parent)
            _data_parent_c = _PPPC(params.meta_index.path).parent.name
            _conn_c = _kci_chk.open_meta(corpus / params.meta_index.path)
            _rows_c = _kci_chk.load_rows(_conn_c, params.meta_index.source)
            _conn_c.close()
            _ft_idx_c = _kci_chk.build_ft_index(_rows_c, _data_parent_c)
            relev_bad: list[str] = []
            cpt_set = set(params.academic_cpt_tiers or [])
            c_dom_set = set(params.academic_c_tier_domains or [])
            for r in rows:
                from .adapters import academic_rules as _ar
                pdf_rel = rawfiles.nfc(r.get("path", ""))
                key = pdf_rel[len(_meta_parent) + 1:] if pdf_rel.startswith(_meta_parent + "/") else pdf_rel
                meta_row = _ft_idx_c.get(key)
                if meta_row is None:
                    # 짝 없는 행: convert=False 여야 하고 등급 재계산 불가 → 실패(§13.4 ③)
                    got_convert = (r.get("triage") or {}).get("convert")
                    if got_convert is not False:
                        relev_bad.append(f"{r['id']}: 짝 메타 없음인데 convert={got_convert!r}(False 여야 함)")
                    continue
                scores = _ar.score_row(meta_row)
                row_sc = {**meta_row, **scores}
                exp_tier, _ = _ar.tier(row_sc)
                got_tier = (r.get("triage") or {}).get("relevance_tier_meta")
                if got_tier != exp_tier:
                    relev_bad.append(f"{r['id']}: relevance_tier_meta {got_tier!r} ≠ 재계산 {exp_tier!r}")
                dom = _ar.primary_domain(meta_row.get("domains"))
                in_cpt = exp_tier in cpt_set
                in_c_dom = (exp_tier == "C" and dom is not None and dom in c_dom_set)
                is_deleted = (meta_row.get("deleted") == 1)
                exp_convert = (not is_deleted) and (in_cpt or in_c_dom) and (r.get("triage") or {}).get("exclude_reason") is None
                got_convert = (r.get("triage") or {}).get("convert")
                if got_convert != exp_convert:
                    relev_bad.append(f"{r['id']}: convert {got_convert!r} ≠ 재계산 {exp_convert!r}")
            # matched = pdf_files 검사: 짝 없는 PDF 가 있으면 measure 차이로 잡음(§13.4 ③)
            # facts 는 실행 중에는 dict, 단독 postcheck 때는 None → measures.json 에서 읽음
            if facts is not None:
                _mj = facts.get("meta_join") or {}
            else:
                _meas_path = d / "measures.json"
                try:
                    with open(_meas_path, encoding="utf-8") as _mf:
                        _mj = (json.load(_mf).get("ingest.meta_join")) or {}
                except (OSError, json.JSONDecodeError):
                    _mj = {}
            _pdf_files = _mj.get("pdf_files") if isinstance(_mj, dict) else None
            _matched = _mj.get("matched") if isinstance(_mj, dict) else None
            if _pdf_files is not None and _matched is not None and _matched != _pdf_files:
                relev_bad.append(
                    f"ingest.meta_join.matched({_matched}) ≠ pdf_files({_pdf_files}) — 짝 없는 PDF 있음"
                )
            if relev_bad:
                probs.append(f"ingest.relevance_recheck: {len(relev_bad)}행 — {relev_bad[:3]}")
        except Exception as _exc:  # noqa: BLE001
            probs.append(f"ingest.relevance_recheck: 재계산 중 예외 — {_exc}")

    # ingest.meta_sha256_match(§13.6) — kci_meta: 행 sha256 = 짝 메타 행 ft_sha256(전수)
    if params.adapter == "kci_meta" and params.meta_index is not None:
        try:
            from .adapters import kci_meta as _kci_sha
            from pathlib import PurePosixPath as _PPPS
            _meta_parent_s = str(_PPPS(params.meta_index.path).parent)
            _data_parent_s = _PPPS(params.meta_index.path).parent.name
            _conn_s = _kci_sha.open_meta(corpus / params.meta_index.path)
            _rows_s = _kci_sha.load_rows(_conn_s, params.meta_index.source)
            _conn_s.close()
            _ft_idx_s = _kci_sha.build_ft_index(_rows_s, _data_parent_s)
            sha_bad: list[str] = []
            for r in rows:
                pdf_rel = rawfiles.nfc(r.get("path", ""))
                key = pdf_rel[len(_meta_parent_s) + 1:] if pdf_rel.startswith(_meta_parent_s + "/") else pdf_rel
                meta_row = _ft_idx_s.get(key)
                if meta_row is None:
                    # 짝 없는 행 — B1 과 동일, convert=False 를 이미 finish 에서 확인
                    continue
                ft_sha = (meta_row.get("ft_sha256") or "").strip()
                row_sha = r.get("sha256") or ""
                if not ft_sha:
                    # ft_sha256 이 빈 값 — 전수 검사 약속에서 빈 값도 실패(§13.6, 고칠 것 1)
                    sha_bad.append(f"{r['id']}: ft_sha256 이 빈 값(메타 행 오류)")
                elif row_sha and ft_sha != row_sha:
                    sha_bad.append(f"{r['id']}: sha256 {row_sha[:12]}… ≠ ft_sha256 {ft_sha[:12]}…")
            if sha_bad:
                probs.append(f"ingest.meta_sha256_match: {len(sha_bad)}행 — {sha_bad[:3]}")
        except Exception as _exc:  # noqa: BLE001
            probs.append(f"ingest.meta_sha256_match: 재계산 중 예외 — {_exc}")

    probs += raw_triage_recheck(rows, params=params, corpus=corpus, threads=threads)
    # ingest.census_closure — 원천을 다시 세어 대조(자기 measure 를 믿지 않음). 표본 실행은 같은 규칙으로 다시 고른 파일 수
    n_inputs = len({rawfiles.rel_nfc(p, corpus) for p in source_set.selected_inputs(params, corpus)[1]})
    n_record_rows = sum(1 for r in rows if (r.get("origin") or {}).get("subtype") == "record")
    if n_inputs != n_record_rows:
        probs.append(f"ingest.census_closure: 입력 파일 {n_inputs} ≠ 등록 행(record) {n_record_rows}")
    if params.attachments is not None:
        a = params.attachments
        with open(corpus / a.index, encoding="utf-8") as fh:
            index_lines = sum(1 for ln in fh if ln.strip())
        att = [r for r in rows if (r.get("origin") or {}).get("subtype") not in ("record", "unindexed")]
        direct = sum(1 for r in att if "archive_member" not in r["triage"]["flags"])
        archives = {r["path"][: len(r["path"]) - len(r["origin"].get("member", "")) - 1]
                    for r in att if "archive_member" in r["triage"]["flags"]}
        missing = (facts or {}).get("attach", {}).get("missing_rows") if facts else None
        if missing is None:
            meas_p = d / M.MEASURES_NAME
            missing = json.loads(meas_p.read_text(encoding="utf-8")).get("ingest.attach_rows_missing", 0) if meas_p.is_file() else 0
        if direct + len(archives) + missing != index_lines:
            probs.append(f"ingest.census_closure: 색인 행 {index_lines} ≠ 짝지은 행 {direct}+{len(archives)}(압축) + 없는 행 {missing}")
        scan_prefix = rawfiles.rel_nfc(corpus / a.scan, corpus).rstrip("/") + "/"
        disk = len(rawfiles.walk_files(corpus / a.scan))
        in_scan = sum(1 for r in rows if r["path"].startswith(scan_prefix))
        if disk != in_scan:
            probs.append(f"ingest.census_closure: 첨부 디렉터리 파일 {disk} ≠ 등록 행(짝 + unindexed) {in_scan}")
    # ingest.ledger_closure(판 7, §12.5) — raw 는 레코드를 넘기기만 함(emitted = 제외되지 않은 레코드, units = {})
    meas = read_measures(d)
    if meas.get("ingest.input_files") != n_record_rows:
        probs.append(f"ingest.ledger_closure: ③ input_files {meas.get('ingest.input_files')} ≠ 등록한 텍스트 원천 파일 행 {n_record_rows}")
    probs += ledger.closure_problems(meas.get("ingest.ledger"), files=raw_ledger_files(params, corpus, rows), meas=meas,
                                     stubs=raw_stub_rows(rows), emitted=None, units={}, sampled=bool(params.sample))
    got = manifest_provenance(d, expected_provenance)
    if got not in (None, "human"):
        probs.append(f"ingest.provenance_derivation: raw_files 의 provenance_class 는 human — {got!r}")
    probs += check_artifact_common(d, expected_params_hash=expected_params_hash, payload_dir="index")
    return probs


def raw_triage_recheck(rows: list[dict[str, Any]], *, params: RegisterParams, corpus: Path, threads: int = 16) -> Problems:
    """ingest.raw_triage_recheck — 파일 앞 바이트·이름·색인만으로 magic·flags·exclude_reason·canonical 짝을 다시 계산.

    정본 짝은 기록된 flags 를 쓰지 않고 첨부 색인(files.jsonl)에서 다시 짓는다: 별표 = (rules, label),
    일반 첨부 = (rules, NFC 파일명에서 확장자를 뗀 것), 짝 안에 HWP/HWPX 와 PDF 가 다 있으면 PDF 가 canonical = false.
    """
    def head_magic(r: dict[str, Any]) -> str:
        with open(corpus / r.get("path_on_disk", r["path"]), "rb") as f:
            return rawfiles.magic_of(f.read(rawfiles.HEAD_BYTES))

    with ThreadPoolExecutor(max_workers=threads) as ex:
        magics = list(ex.map(head_magic, rows))
    rec_err: dict[str, str | None] = {}
    rec_current: dict[str, str | None] = {}
    rec_subset: dict[str, str | None] = {}
    recs = [r for r in rows if (r.get("origin") or {}).get("subtype") == "record"]
    if recs:
        # 프로세스 풀을 쓰지 않는다 — forkserver 가 소켓을 열어 오프라인(소켓 차단) 환경에서 막힌다(env.offline)
        jobs = [(params.adapter, str(corpus / r.get("path_on_disk", r["path"]))) for r in recs]
        with ThreadPoolExecutor(max_workers=threads) as tx:
            res = list(tx.map(_rec_job, jobs))
        rec_err = {r["id"]: x[3] for r, x in zip(recs, res, strict=True)}
        rec_current = {r["id"]: x[4] for r, x in zip(recs, res, strict=True)}
        rec_subset = {r["id"]: x[5].get("subset") for r, x in zip(recs, res, strict=True)}
    # 색인에서 정본 짝 다시 짓기
    exp_noncanon: dict[str, str] = {}
    if params.attachments is not None:
        a = params.attachments
        by_path = {r["path"]: r for r in rows if (r.get("origin") or {}).get("subtype") not in ("record", "unindexed")
                   and not (r.get("origin") or {}).get("member")}
        groups: dict[tuple, list[dict[str, Any]]] = {}
        with open(corpus / a.index, encoding="utf-8") as fh:
            index_rows = [json.loads(line) for line in fh if line.strip()]
        for ir in index_rows:
            rel = rawfiles.nfc((Path(a.base) / ir["path"]).as_posix())
            row = by_path.get(rel)
            if row is None:
                continue
            rules = tuple(sorted(ir.get("rules") or []))
            if ir.get("kind") in ("annex", "annex_pdf"):
                key = ("annex", rules, rawfiles.nfc(str(ir.get("label") or "")))
            else:
                key = ("attach", rules, PurePosixPath(rawfiles.nfc(str(ir.get("filename") or ir.get("name") or ""))).stem)
            if key[2]:
                groups.setdefault(key, []).append(row)
        for grp in groups.values():
            hw = sorted(r["id"] for r, m in ((r, None) for r in grp)
                        if r["format"] in ("hwp", "hwpx") and not (r.get("triage") or {}).get("exclude_reason"))
            for r in grp:
                if r["format"] == "pdf" and hw:
                    exp_noncanon[r["id"]] = hw[0]
    bad: list[str] = []
    for r, mg in zip(rows, magics, strict=True):
        t = r.get("triage") or {}
        fmt = rawfiles.format_of(r["path"])
        flags: set[str] = set()
        reason = None
        exp = rawfiles.EXPECTED_MAGIC.get(fmt)
        if exp is not None and mg not in exp:
            flags.add("format_mismatch")
        if mg == "html" and fmt in rawfiles.DOCUMENT_FORMATS:
            flags.add("response_stub")
            reason = "response_stub"
        if rawfiles.is_junk(r["path"]):
            flags.add("junk_file")
            reason = reason or "junk_file"
        org = r.get("origin") or {}
        if org.get("subtype") == "unindexed":
            flags.add("unindexed")
        if org.get("member"):
            flags.add("archive_member")
        err = rec_err.get(r["id"])
        if org.get("subtype") == "record" and params.register_only:
            # 판 7(§12.8 ③): 원천 전체 등록만 — 사유는 register_only, 스텁·파싱 실패 flag 는 사실이라 그대로
            if err:
                flags.add("response_stub" if err == "response_stub" else "parse_error")
            flags.add("register_only")
            reason = "register_only"
        elif err == "response_stub":  # 스텁 판정이 먼저 — parse_error 아님(§3)
            flags.add("response_stub")
            reason = "response_stub"
        elif err:
            flags.add("parse_error")
        elif org.get("subtype") == "record" and rec_subset.get(r["id"]) in params.register_only_subsets:
            flags.add("register_only")
            reason = "register_only"
        elif (org.get("subtype") == "record" and params.history_versions == "register_only"
              and rec_current.get(r["id"]) == "N"):
            # 예외 규칙(tool.toml): 원천 레코드의 현행여부 = N 과 resolved_config 의 history_versions = register_only
            flags.add("noncurrent_version")
            reason = "noncurrent_version"
        elif org.get("subtype") == "record" and params.out_of_scope_mode == "register_only" and params.out_of_scope_subsets \
                and ("all" in params.out_of_scope_subsets or rec_subset.get(r["id"]) in params.out_of_scope_subsets):
            # 예외 규칙(tool.toml, 판 5): 어댑터 표의 하위 판정(파일 단위)과 resolved_config 의 out_of_scope_subsets·mode
            flags.add("out_of_scope")
            reason = "out_of_scope"
        canon_of = exp_noncanon.get(r["id"])
        if canon_of:
            flags.add("noncanonical_twin")
        got = (r.get("magic"), set(t.get("flags") or []), t.get("exclude_reason"), t.get("canonical"), t.get("canonical_of"))
        want = (mg, flags, reason, canon_of is None, canon_of)
        if got != want:
            bad.append(f"{r['id']} 기록 {got[0]},{sorted(got[1])},{got[2]},{got[3]},{got[4]} ≠ 재계산 {want[0]},{sorted(want[1])},{want[2]},{want[3]},{want[4]}")
    return [f"ingest.raw_triage_recheck: {len(bad)}행 — {bad[:3]}"] if bad else []


def _rec_job(job: tuple[str, str]) -> tuple[int, str, str, str | None, str | None, dict[str, Any]]:
    from .register import check_record_file

    return check_record_file(*job)


# ══════════════════════════ text_jsonl postcheck ══════════════════════════
_HEAD_LINE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]|$)")
_FENCE_ANY = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
_TABLE_SEP = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
_LIST_ITEM = re.compile(r"^((?:  )*)- ")


def _pipes(line: str) -> int:
    return len(re.findall(r"(?<!\\)\|", line))


def fence_states(lines: list[str], *, bases: list[int] | None = None) -> tuple[list[str | None], bool]:
    """줄마다 울타리 상태("open"·"in"·"close"·None)와 「닫히지 않은 울타리가 남았나」.

    「코드 울타리」 = 줄머리 공백 0~3 칸, 또는 목록 항목 안이면 그 항목의 이어 쓰기 들여쓰기(깊이 d → 2d+2 칸) + 0~3 칸 뒤의
    ``` · ~~~ 줄(§4.1 공백 규칙, 계약 판 4). 열린 항목의 내용 열은 목록 줄(`(  )*- `)이 열고, 그보다 덜 들여쓴 비어 있지 않은
    줄이 닫는다. 닫는 울타리는 같은 문자·같거나 긴 길이·여는 울타리와 같은 컨테이너 열 + 0~3 칸, 뒤에 글자 없음.
    """
    out: list[str | None] = []
    cols: list[int] = []          # 열린 목록 항목의 내용 열(오름차순)
    fence: tuple[str, int, int] | None = None  # (문자, 길이, 컨테이너 열)
    for ln in lines:
        if fence is not None:
            m = _FENCE_ANY.match(ln)
            if (m and m.group(2)[0] == fence[0] and len(m.group(2)) >= fence[1] and not m.group(3).strip()
                    and fence[2] <= len(m.group(1)) <= fence[2] + 3):
                out.append("close")
                fence = None
            else:
                out.append("in")
            continue
        if not ln.strip():
            out.append(None)
            continue
        lead = len(ln) - len(ln.lstrip(" "))
        cols = [c for c in cols if c <= lead]
        base = cols[-1] if cols else 0
        m = _FENCE_ANY.match(ln)
        if m and lead - base <= 3:
            out.append("open")
            fence = (m.group(2)[0], len(m.group(2)), base)
            if bases is not None:
                bases.append(base)
            continue
        if _LIST_ITEM.match(ln):
            cols.append(lead + 2)
        out.append(None)
    return out, fence is not None


#: CommonMark HTML 블록 시작 조건 1~6 의 태그(조건 7 — 아무 태그 — 은 문단을 끊지 못해 표 행으로 흡수됨: `<별표 1>`·`<b>`)
_HTML_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|"
    "fieldset|figcaption|figure|footer|form|frame|frameset|h1|h2|h3|h4|h5|h6|head|header|hr|html|iframe|legend|li|link|"
    "main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|"
    "title|tr|track|ul")
_HTML_BLOCK = (r"<(?:script|pre|style|textarea)(?:[\s>]|$)|<!--|<\?|<![A-Za-z]|<!\[CDATA\[|"
               rf"</?(?:{_HTML_BLOCK_TAGS})(?:[\s/>]|/>|$)")
_BLOCK_START = re.compile(r"^ {0,3}(?:#{1,6}(?:[ \t]|$)|>|[-+*](?:[ \t]|$)|\d{1,9}[.)](?:[ \t]|$)|(?i:" + _HTML_BLOCK + r")"
                          r"|(?:`{3,}|~{3,})|(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$)")


def _breaks_table(line: str) -> bool:
    """GFM 표를 끊는 다른 블록의 시작(ATX 헤딩·인용·목록·HTML·울타리·수평선) — 목록 항목 안이면 그 들여쓰기를 뗀 뒤."""
    return bool(_BLOCK_START.match(line.lstrip(" ") if line.startswith("  ") else line))


def dialect_problems(text: str) -> list[str]:
    """types.toml dialect.md_v1_syntax (a)~(d). 울타리 판정은 fence_states(목록 안 들여쓴 울타리 포함)."""
    out: list[str] = []
    lines = text.split("\n")
    states, unclosed = fence_states(lines)
    prev = ""
    for i, ln in enumerate(lines):
        if states[i] is None:
            h = _HEAD_LINE.match(ln)
            if h and len(h.group(1)) > 3:  # CommonMark 헤딩은 # 1~6 — 4~6 이 위반
                out.append(f"(a) 헤딩 깊이 {len(h.group(1))}: {ln[:40]!r}")
            if _TABLE_SEP.match(ln.strip()) and prev.strip().startswith("|"):
                ncol = _pipes(prev.strip())
                if _pipes(ln.strip()) != ncol:
                    out.append(f"(c) 표 구분 줄 열 수 다름: {prev[:40]!r}")
                j = i + 1
                while j < len(lines) and states[j] is None and lines[j].strip().startswith("|"):
                    if _pipes(lines[j].strip()) != ncol:
                        out.append(f"(c) 표 행 열 수 다름: {lines[j][:40]!r}")
                        break
                    j += 1
                else:
                    # GFM 은 표를 빈 줄·다른 블록 시작에서만 끊는다 — `|` 없이 바로 붙은 줄도 표 행(칸 1개)으로 흡수하므로
                    # 열 수가 다른 행이다(표 묶음의 열 수 규칙 (c)). 목록 항목 안 표에서 그 항목 밖으로 나가는 줄은 흡수되지 않음
                    lead = len(ln) - len(ln.lstrip(" "))
                    if (j < len(lines) and states[j] is None and lines[j].strip() and not _breaks_table(lines[j])
                            and len(lines[j]) - len(lines[j].lstrip(" ")) >= lead):
                        out.append(f"(c) 표 바로 뒤에 빈 줄 없이 붙은 줄(GFM 이 표 행으로 흡수): {lines[j][:40]!r}")
        prev = ln
    if unclosed:
        out.append("(b) 코드 울타리 짝이 맞지 않음")
    if "<!--" in text:
        out.append("(d) HTML 주석/쪽 표식")
    return out


_RELATED = re.compile(r"^\s*(?:[^,\n]{1,40},[^,\n]{1,60},\s*\d+심\s*-?\s*)+$")


def whitespace_problems(text: str) -> list[str]:
    """ingest.whitespace_rule(§4.1): ① text == strip ② 울타리 밖 끝 공백 줄 없음 ③ 울타리 밖 줄머리 공백은 목록 들여쓰기뿐."""
    out: list[str] = []
    if text != text.strip():
        out.append("① 앞뒤 공백")
    lines = text.split("\n")
    bases: list[int] = []
    states, _ = fence_states(lines, bases=bases)
    in_list = False
    k = -1
    base = 0
    for ln, stt in zip(lines, states, strict=True):
        if stt in ("open", "close"):
            # 렌더러는 울타리 줄을 정확히 그 컨테이너 열(0열, 또는 목록 항목의 이어 쓰기 들여쓰기 2d+2)에 둔다 —
            # CommonMark 가 허용하는 0~3 칸 여유는 울타리 인식에만 쓰고, 렌더러 출력의 들여쓰기로는 받지 않음(§4.1 ③)
            if stt == "open":
                k += 1
                base = bases[k]
            lead = len(ln) - len(ln.lstrip(" "))
            if lead != base:
                out.append(f"③ 울타리 줄 들여쓰기 {lead} ≠ 그 컨테이너 열 {base}: {ln[:30]!r}")
            continue
        if stt is not None:
            if ln.strip() and len(ln) - len(ln.lstrip(" ")) < base:
                out.append(f"③ 울타리 안 줄이 컨테이너 열 {base} 보다 덜 들여씀: {ln[:30]!r}")
            continue
        if not ln:
            continue
        if ln != ln.rstrip():
            out.append(f"② 끝 공백: {ln[-20:]!r}")
        lead = len(ln) - len(ln.lstrip(" "))
        if ln[:1] in ("\t", "\u3000") or (ln[:1].isspace() and ln[:1] != " "):
            out.append(f"③ 공백 아닌 들여쓰기 문자: {ln[:20]!r}")
        elif _LIST_ITEM.match(ln):
            in_list = True
        elif lead == 0:
            in_list = False
        elif not (in_list and lead % 2 == 0):
            out.append(f"③ 목록 밖 줄머리 공백: {ln[:30]!r}")
    return out


def body_lines(text: str) -> list[str]:
    """헤딩 줄(`#`)과 빈 줄을 뺀 줄 — triage 재계산용(어댑터와 다른 손으로)."""
    return [ln for ln in text.split("\n") if ln.strip() and not re.match(r"^#{1,6}\s", ln)]


def precedent_empty(text: str) -> bool:
    """판례 empty_body 재계산: 요약 섹션(## 판시사항 등)이 없고, 전문의 줄이 【연관판결】 값 줄뿐."""
    sec3 = None
    for ln in text.split("\n")[1:]:
        if re.match(r"^## (판시사항|판결요지|참조조문|참조판례)$", ln):
            return False
        if ln.startswith("### "):
            sec3 = ln[4:].strip()
            continue
        if not ln.strip() or ln.startswith("#"):
            continue
        if sec3 == "연관판결" and _RELATED.match(ln):
            continue
        return False
    return True


def body_hash_recheck(text: str) -> str | None:
    first, _, rest = text.partition("\n")
    norm = " ".join((rest if first.startswith("# ") else text).split())
    if not norm:
        return None
    import hashlib

    return "sha256:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()


def expected_doc_id(doc_kind: str, src: dict[str, Any], source: str = "") -> str | None:
    def s(k: str) -> str:
        return unicodedata.normalize("NFC", str(src.get(k) if src.get(k) is not None else "")).strip()

    def gu() -> str:
        return " ".join(s("별표구분").split()) or "별표"

    if doc_kind == "law_main":
        return f"law:{s('법령키')}"
    if doc_kind == "law_addenda":
        return f"law:{s('법령키')}:addenda"
    if doc_kind == "law_annex":
        return f"law:{s('법령키')}:annex:{gu()}:{s('별표키')}"
    if doc_kind == "precedent":
        return f"prec:{s('판례정보일련번호')}"
    if doc_kind == "admrul_main":
        return f"admrul:{s('행정규칙일련번호')}"
    if doc_kind == "admrul_addenda":
        return f"admrul:{s('행정규칙일련번호')}:addenda"
    if doc_kind == "admrul_annex":
        return f"admrul:{s('행정규칙일련번호')}:annex:{gu()}:{s('별표키')}"
    # 판 5 — 원천 키 접두(§3)
    if doc_kind == "p115_precedent":
        return f"{source}:prec:{_num(src.get('판례일련번호'))}"
    if doc_kind == "p115_adjudication":
        return f"{source}:adjud:{_num(src.get('행정심판재결례일련번호'))}"
    if doc_kind in ("mrc016_context", "news_mrc_context"):
        return f"{source}:{s('doc_id')}:{s('context_id')}"
    # 판 7 회차 4b
    if doc_kind.startswith("lawqa_"):
        from .adapters import lawqa

        kind = doc_kind[len("lawqa_"):]
        return f"{source}:{kind}:{s(lawqa.ID_COL.get(kind, ''))}" if kind in lawqa.ID_COL else None
    if doc_kind == "p019_judgment":
        return f"{source}:judgment:{s('file_stem')}"
    return None


def _num(v: Any) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return unicodedata.normalize("NFC", str(v if v is not None else "")).strip()


def _all_strings_nfc(x: Any) -> bool:
    if isinstance(x, str):
        return nfc_ok(x)
    if isinstance(x, dict):
        return all(nfc_ok(str(k)) and _all_strings_nfc(v) for k, v in x.items())
    if isinstance(x, list):
        return all(_all_strings_nfc(v) for v in x)
    return True


ORIGIN_METHODS = {"human", "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise"}  # types.toml 사본


def doc_origin_problems(meta: dict[str, Any], params: RegisterParams) -> list[tuple[str, str]]:
    """문서 하나의 생성 출처 키 — (검사 이름, 사람 말). 모양(metadata.origin_if_present)과 채우기 규칙(§12.1 text_jsonl 선택 키)."""
    from .qaflow import doc_origin
    from .register import doc_origin_meta

    out: list[tuple[str, str]] = []
    om, mdl, tp = meta.get("origin_method"), meta.get("origin_model"), meta.get("third_party_document")
    if "origin_method" in meta and om not in ORIGIN_METHODS:
        out.append(("metadata.origin_if_present", f"origin_method {om!r}"))
    if om == "llm_permitted" and not (isinstance(mdl, str) and mdl.strip()):
        out.append(("metadata.origin_if_present", "llm_permitted 인데 origin_model 없음"))
    elif om == "llm_prohibited" and "origin_model" in meta and not (isinstance(mdl, str) and mdl.strip()):
        out.append(("metadata.origin_if_present", "llm_prohibited 의 origin_model 이 빈 값"))
    elif om not in ("llm_permitted", "llm_prohibited") and "origin_model" in meta:
        out.append(("metadata.origin_if_present", f"origin_method {om!r} 인데 origin_model"))
    if "third_party_document" in meta and not isinstance(tp, bool):
        out.append(("metadata.origin_if_present", f"third_party_document {tp!r}"))
    want = doc_origin_meta(str(meta.get("doc_role")), doc_origin(params))
    got = {k: meta[k] for k in ("origin_method", "origin_model", "third_party_document") if k in meta}
    if got != want:
        out.append(("ingest.provenance_derivation", f"생성 출처 키 {got} ≠ 원천 항목 값으로 다시 지은 {want}(§12.1)"))
    return out


def postcheck_text(d: Path, *, params: RegisterParams, corpus: Path, raw_dir: Path,
                   expected_params_hash: str | None, expected_provenance: str | None = None) -> Problems:
    probs = check_layout(d, "documents", allow_empty=params.adapter in PRODUCES_QA)
    raw = {r["id"]: r for r in iter_shards(raw_dir / "index")}
    doc_raw_ids: Counter = Counter()  # 문서를 낸 원천 파일(QA 어댑터 수지)
    idf: dict[str, list[tuple[str, bool]]] = {}
    for f in params.id_fields:
        idf.setdefault(f.doc_kind, []).append((f.field, f.nullable))
    renderer = f"ingest.{params.adapter}"
    c: Counter = Counter()
    examples: dict[str, str] = {}
    last = None
    seen: set[str] = set()
    mains = 0
    attached = {a for r in raw.values() for a in r.get("attached_to", [])}
    recheck: list[tuple[str, str, dict[str, Any], str | None, list[str], str | None, bool]] = []
    current_ids: set[str] = set()
    prov_seen: set[str] = set()
    n_docs = 0

    def bad(name: str, ex: str) -> None:
        c[name] += 1
        examples.setdefault(name, ex)

    try:
        for path in shard_paths(d / "documents"):
            from .shards import read_jsonl_zst

            for r in read_jsonl_zst(path):
                if not isinstance(r, dict):
                    bad("jsonl.parse_utf8", str(path))
                    continue
                rid = r.get("id")
                if not (isinstance(rid, str) and rid and isinstance(r.get("text"), str)
                        and isinstance(r.get("source"), str) and r.get("source") and isinstance(r.get("metadata"), dict)):
                    bad("record.required_fields", str(rid))
                    continue
                if rid in seen:
                    bad("record.id_unique", rid)
                seen.add(rid)
                if last is not None and rid < last:
                    bad("record.order_by_id", rid)
                last = rid
                text, meta = r["text"], r["metadata"]
                if not nfc_ok(text) or not _all_strings_nfc(meta):
                    bad("text.nfc", rid)
                if not text:
                    bad("text.nonempty", rid)
                rd = meta.get("render")
                if not (isinstance(rd, dict) and rd.get("dialect") in ("md-v1", "raw")
                        and isinstance(rd.get("renderer"), str) and isinstance(rd.get("version"), str)):
                    bad("metadata.render", rid)
                if rd != {"dialect": "md-v1", "renderer": renderer, "version": RENDER_VERSION}:
                    bad("ingest.render_identity", rid)
                n_docs += 1
                for name, msg in doc_origin_problems(meta, params):
                    bad(name, f"{rid} {msg}")
                tri = meta.get("triage")
                if not (isinstance(tri, dict) and tri.get("exclude_reason") is not None):
                    prov_seen.add(meta.get("origin_method") or "human")
                if tri is not None and not (
                        isinstance(tri, dict) and isinstance(tri.get("flags"), list)
                        and all(f in TEXT_FLAGS for f in tri["flags"])
                        and tri.get("exclude_reason") in TEXT_EXCLUDE | {None}
                        and (tri.get("dup_group") is None or re.fullmatch(r"sha256:[0-9a-f]{64}", str(tri.get("dup_group"))))):
                    bad("metadata.triage_if_present", rid)
                kind = meta.get("doc_kind")
                src = meta.get("src") if isinstance(meta.get("src"), dict) else {}
                role = meta.get("doc_role")
                if "doc_role" in meta and role not in DOC_ROLES:
                    bad("metadata.doc_role_enum", f"{rid} {role!r}")
                # ingest.doc_role_rule — 판 5 부터 모든 문서에 적고, 배포 구조 규칙(§2.3)으로 다시 계산한 값과 같음
                if role != ("qa_context" if kind in QA_CONTEXT_KINDS else "corpus"):
                    bad("ingest.doc_role_rule", f"{rid} doc_kind {kind} doc_role {role!r}")
                doc_raw_ids[meta.get("raw_file_id")] += 1
                # metadata.source_identity — 식별 필드 목록은 params.id_fields(sources.toml)만이 정본(spine·도구에 원천 어휘를 두지 않음)
                for fld, nullable in idf.get(str(kind), []):
                    if fld not in src or (src[fld] in (None, "") and not nullable):
                        bad("metadata.source_identity", f"{rid} {fld}")
                for p in dialect_problems(text):
                    bad("dialect.md_v1_syntax", f"{rid} {p}")
                for p in whitespace_problems(text):
                    bad("ingest.whitespace_rule", f"{rid} {p}")
                tri_d = tri if isinstance(tri, dict) else {}
                empty = precedent_empty(text) if kind == "precedent" else not body_lines(text)
                recheck.append((rid, str(kind), src, tri_d.get("exclude_reason"), list(tri_d.get("flags") or []),
                                tri_d.get("dup_group"), empty))
                if kind == "admrul_main" and str(src.get("현행여부") or "").strip() == "Y":
                    current_ids.add(str(src.get("행정규칙ID") or "").strip())
                rr = raw.get(meta.get("raw_file_id"))
                if rr is None or rr.get("sha256") != meta.get("raw_sha256"):
                    bad("ingest.raw_file_ref", rid)
                exp = expected_doc_id(str(kind), src, params.source)
                if exp is None or not (rid == exp or re.fullmatch(re.escape(exp) + r":(?:[2-9]|[1-9]\d+)", rid)):
                    bad("ingest.doc_id_rule", f"{rid} ≠ {exp}")
                if kind in ("law_main", "precedent", "admrul_main"):
                    mains += 1
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        probs.append(f"jsonl.parse_utf8: {e}")
    # ingest.triage_recheck — 출력의 text·metadata·parent raw_files 만으로 다시 계산
    hcount: Counter = Counter()
    hmap: dict[str, str | None] = {}
    for path in shard_paths(d / "documents"):
        from .shards import read_jsonl_zst as _r

        for r in _r(path):
            h = body_hash_recheck(r.get("text", ""))
            hmap[r.get("id")] = h
            if h:
                hcount[h] += 1
    for rid, kind, src, exc, flags, dup, empty in recheck:
        exp_exc = None
        if empty:
            main_id = ":".join(rid.split(":")[:2])
            exp_exc = "body_in_attachment" if (kind.startswith("admrul") and main_id in attached) else "empty_body"
        exp_flags = {exp_exc} - {None}
        if kind.startswith("admrul"):
            cur = str(src.get("현행여부") or "").strip() == "Y"
            if not cur:
                exp_flags.add("noncurrent_version")
                if str(src.get("행정규칙ID") or "").strip() in current_ids:
                    exp_flags.add("superseded_version")
        h = hmap.get(rid)
        exp_dup = h if (h and hcount[h] >= 2) else None
        if exc != exp_exc or set(flags) != exp_flags or dup != exp_dup:
            bad("ingest.triage_recheck", f"{rid} 기록({exc}, {sorted(flags)}, {dup and dup[:15]}) ≠ 재계산({exp_exc}, {sorted(exp_flags)}, {exp_dup and exp_dup[:15]})")
    # ingest.record_document_closure — 원천 레코드를 다시 센다
    records = recount_records(params, corpus)
    meas = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8")) if (d / M.MEASURES_NAME).is_file() else {}
    perr = meas.get("ingest.records_parse_error", 0)
    stubs = raw_stub_rows(raw.values())
    ro = meas.get("ingest.records_register_only_excluded") or 0
    # 연혁 판 제외 — raw 행의 exclude_reason(raw_triage_recheck 가 원천 현행여부로 다시 잰 값). measure 와도 맞아야 함
    hist = sum(1 for r in raw.values() if (r.get("origin") or {}).get("subtype") == "record"
               and (r.get("triage") or {}).get("exclude_reason") == "noncurrent_version")
    hist_meas = meas.get("ingest.records_history_excluded")
    oos_meas = meas.get("ingest.records_out_of_scope_excluded")
    if (hist_meas or 0) != hist:
        probs.append(f"ingest.record_document_closure: records_history_excluded {hist_meas} ≠ raw 의 연혁 판 제외 행 {hist}")
    if hist and params.history_versions != "register_only":
        probs.append(f"ingest.record_document_closure: history_versions = {params.history_versions} 인데 연혁 판 제외 행 {hist}")
    if params.adapter in PRODUCES_QA:
        # QA 어댑터: 부등식만(등식은 qa 쪽 ingest.qa_record_closure). 문서를 낸 레코드는 제외 표시 레코드와 겹치지 않음
        excluded = {r["id"] for r in raw.values() if (r.get("origin") or {}).get("subtype") == "record"
                    and ((r.get("triage") or {}).get("exclude_reason")
                         or {"parse_error", "response_stub"} & set((r.get("triage") or {}).get("flags", [])))}
        overlap = sorted(set(doc_raw_ids) & excluded)
        if overlap:
            probs.append(f"ingest.record_document_closure: 제외 표시된 원천 파일에서 문서가 나옴 {overlap[:3]}")
        produced = len(doc_raw_ids) if params.adapter == "p115" else sum(doc_raw_ids.values())
        if produced + (perr or 0) + stubs + hist + (oos_meas or 0) + ro > records:
            probs.append(f"ingest.record_document_closure: 문서를 낸 레코드 {produced} + 파싱 실패 {perr} + 스텁 {stubs} + 연혁 판 "
                         f"{hist} + 범위 밖 {oos_meas} + 등록만 {ro} > 원천 레코드 {records}")
    elif mains + (perr or 0) + stubs + hist + (oos_meas or 0) + ro != records:
        probs.append(f"ingest.record_document_closure: main 문서 {mains} + 파싱 실패 {perr} + 빈 응답 스텁 {stubs} "
                     f"+ 연혁 판 제외 {hist} + 범위 밖 {oos_meas} + 등록만 {ro} ≠ 원천 레코드 {records}")
    # 판 7 — 원천을 다시 읽어 지문 단위·문서를 낸 레코드를 셈(QA 어댑터: ingest.embedded_context_recheck 와 장부 ③)
    emitted = mains
    if params.adapter in PRODUCES_QA:
        from .qachecks import source_census

        census = source_census(params, corpus, raw)
        emitted = census["with"]
        for key, name in (("embedded", "ingest.embedded_context_occurrences"),
                          ("embedded_without_items", "ingest.embedded_contexts_without_items")):
            if meas.get(name) != census[key]:
                probs.append(f"ingest.embedded_context_recheck: {name} {meas.get(name)} ≠ 원천에서 다시 센 값 {census[key]}")
    # ingest.ledger_closure — 파일 칸은 parent raw 의 장부와 같아야 함(같은 원천 집합), units = 실제로 쓴 문서 수
    raw_led = read_measures(raw_dir).get("ingest.ledger") or {}
    probs += ledger.closure_problems(meas.get("ingest.ledger"), files={k: raw_led.get(k) for k in ledger.FILE_FIELDS},
                                     meas=meas, stubs=stubs, emitted=emitted, units={"documents": n_docs},
                                     sampled=bool(params.sample))
    if meas.get("ingest.documents") != n_docs:
        probs.append(f"ingest.ledger_closure: ④ ingest.documents {meas.get('ingest.documents')} ≠ 쓴 문서 {n_docs}")
    # ingest.provenance_derivation(§12.2)
    probs += provenance_problems(d, expected_provenance,
                                 [{"metadata": {"origin_method": v, "triage": {"exclude_reason": None}}} for v in sorted(prov_seen)],
                                 default=params.origin_method, qa=False)
    for name, n in sorted(c.items()):
        probs.append(f"{name}: {n}건 (예: {examples[name]})")
    probs += check_artifact_common(d, expected_params_hash=expected_params_hash, payload_dir="documents")
    return probs


def input_files(params: RegisterParams, corpus: Path) -> list[tuple[str, Path]]:
    """이 실행의 텍스트 원천 파일(표본이면 같은 규칙으로 다시 고른 것)."""
    return sorted({rawfiles.rel_nfc(p, corpus): p for p in source_set.selected_inputs(params, corpus)[1]}.items())


def recount_records(params: RegisterParams, corpus: Path, threads: int = 16) -> int:
    """원천 레코드 수를 원천에서 다시 센다(자기 measure 를 믿지 않음): 판례 = parquet 행, 016 = 파일마다 data[] 원소 수
    (읽지 못한 파일은 1), 그 밖 = 파일 수."""
    files = input_files(params, corpus)
    if params.adapter == "precedent":
        import pyarrow.parquet as pq

        return sum(pq.ParquetFile(p).metadata.num_rows for _, p in files)
    if params.adapter in ("mrc016", "news_mrc"):
        def n(p: Path) -> int:
            try:
                doc = json.loads(p.read_bytes())
                return len(doc["data"]) if isinstance(doc, dict) and isinstance(doc.get("data"), list) else 1
            except (OSError, ValueError):
                return 1
        with ThreadPoolExecutor(max_workers=threads) as ex:
            return sum(ex.map(n, [p for _, p in files]))
    return len(files)


def postcheck_qa(d: Path, **kw: Any) -> Problems:
    """qa_jsonl postcheck — 본체는 qachecks.py(계약 판 5)."""
    from .qachecks import postcheck_qa as _pq

    return _pq(d, **kw)


# ══════════════════════════ 단독 실행용 ══════════════════════════
def _corpus_default() -> Path | None:
    import os
    import tomllib

    if os.environ.get("PMODEL_CORPUS"):
        return Path(os.environ["PMODEL_CORPUS"])
    for d in [Path.cwd(), *Path.cwd().parents]:
        if (d / "pmodel.toml").is_file():
            cfg = tomllib.loads((d / "pmodel.toml").read_text(encoding="utf-8"))
            if "corpus_dir" in cfg:
                return d / cfg["corpus_dir"]
    return None


def _find_parent(artifact_dir: Path, cid: str) -> Path | None:
    """parent raw_files 를 같은 output 의 ingest/ 아래에서 content_id 로 찾는다."""
    root = artifact_dir.resolve().parent.parent
    for p in sorted(root.glob("*/" + cid.split(":")[-1][: M.ID_DIR_LEN])):
        m = M.read_manifest(p)
        if m and m.get("content_id") == cid:
            return p
    return None


def recorded_corpus(artifact_dir: Path) -> str | None:
    """logs/run_context.json 에 적힌 corpus_dir(규칙 판 4: paths.corpus_dir.path, 옛 판: corpus_dir)."""
    p = Path(artifact_dir) / M.LOGS_DIR / M.RUN_CONTEXT_NAME
    if not p.is_file():
        return None
    try:
        ctx = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    c = ((ctx.get("paths") or {}).get("corpus_dir") or {}).get("path") if isinstance(ctx.get("paths"), dict) else None
    return c or ctx.get("corpus_dir")


def postcheck(artifact_dir: Path, *, corpus: Path | None = None, raw_dir: Path | None = None,
              used_parents: dict[str, Path] | None = None) -> Problems:
    """tool.toml `postcheck` 진입점 — 산출물 디렉터리 하나를 받아 타입(manifest.type)으로 분기해 다시 전수 검사.

    params 는 resolved_config.yaml 본문에서, corpus 는 인자 → logs/run_context.json(paths.corpus_dir) → PMODEL_CORPUS →
    pmodel.toml, text_jsonl 의 parent raw_files 는 인자 또는 manifest.parents 의 content_id 로 같은 output 아래에서 찾는다.
    used_parents 를 주면 검사에 실제로 쓴 parent(역할 → 디렉터리)를 거기 적는다(화면에 「검사에 쓴 parent」로 보임).
    """
    artifact_dir = Path(artifact_dir)
    m = M.read_manifest(artifact_dir)
    if m is None:
        return [f"manifest 가 없다(완료되지 않은 산출물): {artifact_dir}"]
    if corpus is not None and not Path(corpus).is_dir():
        return [f"corpus_dir 가 없다: {corpus} — 이 기계의 원천 위치를 준다"]
    stale = None
    if corpus is None:
        c = recorded_corpus(artifact_dir)
        if c and Path(c).is_dir():
            corpus = Path(c)
        elif c:
            stale = c  # 산출을 다른 기계로 옮겼다 — 기록된 절대경로가 낡았다
    corpus = corpus or _corpus_default()
    if corpus is None:
        why = (f"산출물에 기록된 corpus_dir({stale})가 이 기계에 없다(산출을 옮겼나?)" if stale
               else "corpus_dir 를 모른다")
        return [f"{why} — --corpus-dir 로 이 기계의 원천 위치를 주거나 PMODEL_CORPUS·pmodel.toml 을 둔다"]
    try:
        body = M.read_resolved_config(artifact_dir / M.RESOLVED_CONFIG_NAME)["body"]
    except M.ManifestError as e:
        return [f"artifact.resolved_config: {e}"]
    params = RegisterParams.model_validate(body["params"])
    if m["type"] == "raw_files":
        return postcheck_raw(artifact_dir, params=params, corpus=Path(corpus), expected_params_hash=m["params_hash"])
    if m["type"] == "qa_jsonl":
        found: dict[str, Path | None] = {}
        for role in ("raw", "text"):
            pr = [p for p in m.get("parents", []) if p.get("role") == role]
            found[role] = _find_parent(artifact_dir, pr[0]["content_id"]) if pr else None
            if pr and found[role] is None:
                return [f"qa_jsonl 의 parent {role} 산출물을 찾지 못했다({pr[0]['content_id'][:19]}…) — 같은 output 의 "
                        f"ingest/<원천>-{role}/ 아래에 있어야 한다"]
        if found["raw"] is None:
            return ["qa_jsonl 의 manifest.parents 에 raw 가 없다"]
        if used_parents is not None:
            used_parents.update({k: v for k, v in found.items() if v is not None})
        return postcheck_qa(artifact_dir, params=params, corpus=Path(corpus), raw_dir=found["raw"],
                            text_dir=found["text"], expected_params_hash=m["params_hash"])
    if m["type"] != "text_jsonl":
        return [f"ingest 가 내지 않는 타입: {m['type']}"]
    pr = [p for p in m.get("parents", []) if p.get("role") == "raw"]
    if raw_dir is None:
        raw_dir = _find_parent(artifact_dir, pr[0]["content_id"]) if pr else None
        if raw_dir is None:
            return ["text_jsonl 의 parent raw_files 를 찾지 못했다 — 같은 output 의 ingest/<원천>-raw/ 아래에 있어야 한다. "
                    "옮겼으면 --raw 로 그 raw_files 산출물 디렉터리를 준다"]
    else:
        rm = M.read_manifest(Path(raw_dir))
        if rm is None:
            return [f"--raw 가 산출물이 아니다(manifest.json 없음): {raw_dir} — --raw 를 빼면 manifest.parents 로 찾는다"]
        if rm.get("type") != "raw_files":
            return [f"--raw 에 {rm.get('type')} 산출물을 줬다: {raw_dir} — raw_files 산출물(ingest/<원천>-raw/<id>)을 주거나 "
                    "--raw 를 빼면 manifest.parents 로 찾는다"]
        if pr and rm.get("content_id") != pr[0]["content_id"]:
            return [f"--raw 의 content_id 가 이 text_jsonl 의 parent 와 다르다: {rm.get('content_id')} ≠ {pr[0]['content_id']} "
                    "— --raw 를 빼면 manifest.parents 로 맞는 것을 찾는다"]
    if used_parents is not None:
        used_parents["raw"] = Path(raw_dir)
    return postcheck_text(artifact_dir, params=params, corpus=Path(corpus), raw_dir=Path(raw_dir),
                          expected_params_hash=m["params_hash"])
