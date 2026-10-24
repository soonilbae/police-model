"""여섯 목적지의 _intake/intake_summary.json + verify.json 을 모아 docs/data/corpus-intake-2026-10-17.md 의 결과표를 쓴다.

예: python3 -I write_report.py /DATA/police-model/docs/data/corpus-intake-2026-10-17.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

C = Path("/DATA/police-model/corpus")
TARGETS = [  # (원천 디렉터리, 목적지 상대, 비고)
    ("009.전문분야_기술과학_한국어 멀티세션 데이터", "replay/전문분야_기술과학_한국어_멀티세션_데이터", "replay(D2-0014)"),
    ("017.뉴스 기사 기계독해 데이터", "replay/뉴스_기사_기계독해_데이터", "replay(D2-0014); 016·151 과 같은 꼴(TL_*.json 하나 = 과제 하나)"),
    ("023.국회 회의록 기반 지식검색 데이터", "replay/국회_회의록_기반_지식검색_데이터", "replay(D2-0014); Sublabel(SLAB_*.json) 루트 평면"),
    ("029.대규모 구매도서 기반 한국어 말뭉치 데이터", "replay/대규모_구매도서_기반_한국어_말뭉치_데이터", "replay(D2-0014); 라벨도 zip 하나 = 디렉터리 하나(perzip)"),
    ("23.민간 민원 상담 LLM 사전학습 및 Instruction Tuning 데이터", "policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터", "도메인 인접 지시 데이터"),
    ("24.공공 민원 상담 LLM 사전학습 및 Instruction Tuning 데이터", "policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터", "도메인 인접 지시 데이터"),
    ("022.요약문 및 레포트 생성 데이터", "aihub/요약문_및_레포트_생성_데이터", "3차 반입; 라벨 루트 평면(zip 내부 디렉터리 버림)·원천 source/{TS1,VS1}/; 원천 ⊆ 라벨 전수 → 삭제 후보"),
    ("045.지식검색 대화", "aihub/지식검색_대화", "3차 반입; 라벨도 zip = 디렉터리(TL_<주제>/; T/V 이름 겹침 1,827쌍)·원천 TSV source/; 라벨 본문이 교정본이라 원천 유지"),
    ("046.공감형 대화", "aihub/공감형_대화", "3차 반입; 라벨도 zip = 디렉터리(TL_<감정>_<관계>/; 겹침 3,182쌍)·원천 TSV source/; 425,362/425,367행 일치(5행 라벨 오타) → 사람 판단"),
    ("119.국가기록물 대상 초거대AI 학습을 위한 말뭉치 데이터", "replay/국가기록물_대상_초거대AI_학습을_위한_말뭉치_데이터", "3차 반입(replay); 라벨 루트 평면·원천 source/<zip>/; 라벨이 원천 극히 일부만 다룸 → 원천 유지"),
    ("121.한국어 성능이 개선된 초거대AI 언어모델 개발 및 데이터(71748 전체판)", "aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터", "추가 반입(2026-10-17 2차); 말뭉치 원천 zip = 디렉터리(`TS_01_구어체_SL01/`…), RLHF 라벨 루트·원천 `source/`, `Other/` 는 zip 내부 구조 보존; 기존 RAG·RLHF 부분 사본의 상위집합(§121 대조)"),
]


def keys_summary(V: dict) -> str:
    seen = []
    for s in V["samples"]:
        if not s.get("ok"):
            k = f"{Path(s['path']).suffix.lstrip('.')}: 파싱 실패"
        elif s.get("type") == "object":
            k = "{" + ",".join(s["keys"][:8]) + "}"
        elif s.get("type") == "array":
            it = (s.get("item") or {}).get("keys") or []
            k = "[{" + ",".join(it[:8]) + "}]" if it else f"[len {s['len']}]"
        elif s.get("type") == "table":
            k = f"표 {s['ncols']}열(첫 행: " + ", ".join(h[:20] for h in s["header"][:3]) + " …)"
        elif s.get("type") == "workbook":
            k = "xlsx: " + "; ".join(f"{n}({','.join(c for c in cols[:6] if c)})" for n, cols in s["sheets"].items())
        elif s.get("type") == "text":
            k = "txt"
        else:
            k = "?"
        tag = f"{s['group'].split('/')[1]} " + k
        if tag not in seen:
            seen.append(tag)
    return "<br>".join(seen)


def main() -> None:
    out = Path(sys.argv[1])
    rows = []
    tot_files = tot_bytes = tot_zip = 0
    issues = []
    for raw, rel, note in TARGETS:
        d = C / rel / "_intake"
        S = json.loads((d / "intake_summary.json").read_text(encoding="utf-8"))
        V = json.loads((d / "verify.json").read_text(encoding="utf-8"))
        tot_files += S["extracted"]
        tot_bytes += S["extracted_bytes"]
        tot_zip += S["zip_bytes"]
        by = S["by_split_kind"]
        split = "<br>".join(f"{k} {v['files']:,}" for k, v in by.items())
        fmt = ", ".join(f"{k} {v:,}" for k, v in sorted(V["formats"].items()))
        verdict = "통과" if V["ok"] else "**실패**"
        extra = []
        if S["skipped"] or S["rejected"]:
            extra.append(f"건너뜀 {S['skipped']}·거부 {S['rejected']}")
        if S["renamed"]:
            extra.append(f"이름 충돌 {S['renamed']}")
        if S["nfc_changed"]:
            extra.append(f"NFC 변경 {S['nfc_changed']}")
        if S["leading_slash"]:
            extra.append(f"멤버 이름 선행 `/` {S['leading_slash']:,}(무해)")
        if not V.get("samples_ok", True):
            bad = [s["path"] for s in V["samples"] if not s.get("ok")]
            extra.append("표본 파싱 실패 " + ", ".join(f"`{b}`" for b in bad))
            issues.append((rel, bad))
        if V.get("samples_json_strict_fail"):
            extra.append("strict JSON 실패(관대 모드 통과) " + ", ".join(f"`{b}`" for b in V["samples_json_strict_fail"]))
        rows.append(f"| {raw} | `corpus/{rel}/` | {S['extracted']:,} | {S['extracted_bytes']:,} ({S['extracted_bytes']/2**30:.2f} GiB; zip {S['zip_bytes']/2**30:.2f} GiB) | {split} | {fmt} | {keys_summary(V)} | 검증 {verdict}; {note}" + ("; " + "; ".join(extra) if extra else "") + " |")
    L = ["# AI Hub 신규 6종(+121 전체판, +3차 4종) corpus 반입 결과 (2026-10-17)\n",
         "> 작업: `/DATA/raw-data` 의 AI Hub 데이터 6종을 기존 corpus 와 같은 평면 구조(zip 없음)로 반입. 원천은 읽기 전용, 압축 해제는 `python3 -I` 스크립트(경로 탈출·심볼릭 링크 거부)로, 풀면서 CRC32 를 zip 과 대조. 데이터 내용 분석(스키마·품질)은 하지 않았다 — 다음 단계 몫.",
         "> 도구: `scripts/research/2026-10-17_corpus_intake/` (`intake_aihub.py` 반입, `verify_intake.py` 검증, `write_readme.py`·`write_report.py` 문서, `run_all.sh` 호출 기록). 목적지마다 `_intake/README.md`·`zip_manifest.jsonl`·`members.tsv`·`skipped.tsv`·`intake_summary.json`·`verify.json`(T-15 split 복원 근거).\n",
         "## 결과표\n",
         "| 데이터셋 | 목적지 | 파일 수 | 바이트(풀린 것; zip) | split/kind 별 수 | 형식 | 최상위 키(표본) | 비고 |",
         "|---|---|---:|---:|---|---|---|---|", *rows,
         f"| **합계** | | **{tot_files:,}** | **{tot_bytes:,}** ({tot_bytes/2**30:.2f} GiB; zip {tot_zip/2**30:.2f} GiB) | | | | |", ""]
    # 표 뒤에 사람이/에이전트가 덧붙인 절(「> 표의 …」 표식부터)은 보존한다
    tail = ""
    if out.exists():
        old = out.read_text(encoding="utf-8")
        i = old.find("\n> 표의 ")
        if i >= 0:
            tail = old[i:]
    out.write_text("\n".join(L) + tail, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
