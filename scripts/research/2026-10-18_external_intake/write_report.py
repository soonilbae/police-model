"""외부 공개 데이터 13종 목적지의 _intake 기록을 모아 docs/data/corpus-intake-2026-10-18.md 의 결과표를 쓴다.

읽는 것: source_manifest.json · intake_summary.json(records 포함) · verify.json · generator_check.json · raw_check_post.json.
표 뒤에 사람이/에이전트가 덧붙인 절(「> 표의 」 표식부터)은 보존한다(2026-10-17 write_report.py 와 같은 규칙).

예: python3 -I write_report.py /DATA/police-model/docs/data/corpus-intake-2026-10-18.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

C = Path("/DATA/police-model/corpus")
TARGETS = [  # (원본 이름, 목적지 상대, 용도) — 절차 §2 배치 표 순서
    ("fineweb-2", "replay/fineweb-2_kor_Hang", "되새김 한국어 웹"),
    ("finemath", "replay/finemath-4plus", "되새김 수학"),
    ("fineweb-edu", "replay/fineweb-edu_sample-10BT", "되새김 영어"),
    ("stack-edu", "replay/stack-edu", "되새김 코드(메타데이터만)"),
    ("oasst2", "instruct/oasst2", "지시 일반(사람)"),
    ("databricks-dolly-15k", "instruct/databricks-dolly-15k", "지시 일반(사람)"),
    ("aya_dataset", "instruct/aya_dataset", "지시 일반(사람)"),
    ("smoltalk2", "instruct/smoltalk2_qwen3", "지시 일반(허용 모델)"),
    ("YiSang-HighQuality", "instruct/YiSang-HighQuality", "지시 일반(허용 모델)"),
    ("YiSang-STEM_Code-Unfiltered", "instruct/YiSang-STEM_Code-Unfiltered", "지시 일반(허용 모델)"),
    ("Magpie-Ko-Qwen2.5-Reasoning-Raw", "instruct/Magpie-Ko-Qwen2.5-Reasoning-Raw", "지시 일반(허용 모델)"),
    ("SQuARe", "safety/SQuARe", "안전"),
    ("Nemotron-Safety-Guard-Dataset-v3", "safety/Nemotron-Safety-Guard-Dataset-v3", "안전"),
]


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def main() -> None:
    out = Path(sys.argv[1])
    rows = []
    tot = dict(files=0, bytes=0, rows=0, raw=0, skipped=0)
    for name, rel, use in TARGETS:
        d = C / rel / "_intake"
        M, S, V = load(d / "source_manifest.json"), load(d / "intake_summary.json"), load(d / "verify.json")
        G, P = load(d / "generator_check.json"), load(d / "raw_check_post.json")
        nrows = S["records"]["rows_total"]
        tot["files"] += S["data_files"]
        tot["bytes"] += S["data_bytes"]
        tot["rows"] += nrows
        tot["raw"] += S["raw_files_total"]
        tot["skipped"] += S["skipped"]
        subsets = "<br>".join(f"`{k}` {v['files']}" for k, v in S["by_subset"].items())
        if G:
            fields = sorted({c for s in G["subsets"].values() for c in s["model_fields"]})
            gen = ("통과" if G["ok"] else "**실패**") + (f"(필드 {', '.join(f'`{c}`' for c in fields)})" if fields else "(필드 없음 — 카드 판정)")
            ss = G["subsets"].values()
            gen += (f"; 응답 {sum(s['texts_scanned'] for s in ss):,}개 중 금지 모델 자기소개 표지 {sum(s['self_forbidden'] for s in ss):,}"
                    + (f"; 응답 열 없는 하위셋 {sum(1 for s in ss if not s['texts_scanned'])}" if any(not s["texts_scanned"] for s in ss) else ""))
        else:
            gen = "해당 없음(웹)"
        sk = {k: v for k, v in S["skipped_by_reason"].items() if not k.startswith(("doc:", "record:"))}
        extra = []
        if M.get("subsets_excluded"):
            extra.append("제외 " + ", ".join(f"`{x['subset']}`" for x in M["subsets_excluded"]))
        if sk:
            extra.append("건너뜀 " + ", ".join(f"{k} {v}" for k, v in sorted(sk.items())))
        if S.get("transforms", {}).get("gunzip"):
            extra.append(f"gunzip {S['transforms']['gunzip']}")
        verdict = "통과" if V.get("ok") and V.get("samples_ok") and P.get("ok") else "**실패**"
        rows.append(f"| {name} | `{M['repo']}`@`{M['revision'][:10]}` | `corpus/{rel}/` | {use} | {M['use_status']} | "
                    f"{S['data_files']:,} | {S['data_bytes']:,} ({S['data_bytes'] / 2**30:.2f} GiB) | {nrows:,} | {subsets} | "
                    f"{M['license']['card_tag']} | {gen} | 검증 {verdict}; 원본 불변 {P['compare']['changed_count']} 변경"
                    + ("; " + "; ".join(extra) if extra else "") + " |")
    L = ["# 외부 공개 데이터 13종 corpus 반입 결과 (2026-10-18)\n",
         "> 작업: `/DATA/raw-data-agent` 의 Hugging Face·GitHub 데이터 13종을 절차 `docs/data/external-intake-procedure.md` 대로 corpus 에 반입(사용 결정 D2-0103). 원본은 읽기 전용, 옮기는 방법은 **하드 링크**(원본과 같은 inode — corpus 쪽도 읽기 전용으로 다룸), 옮긴 뒤 sha256 을 내려받기 때의 `checksums.sha256` 과 전수 대조. 데이터 내용 분석(규모·언어·중복·겹침)은 하지 않았다 — 반입 뒤 할 일(절차 §7).",
         "> 도구: `scripts/research/2026-10-18_external_intake/` (`intake_hf.py` 반입, `count_records.py` 행 수, `check_generators.py` 금지 모델 확인, `raw_check.py` 시작 조건·원본 불변, `selftest.sh`·`make_synth.py` 합성 표본, `regress_aihub_verify.sh` 검증 회귀, `write_report.py` 이 표, `run_all.sh` 호출 기록) + `scripts/research/2026-10-17_corpus_intake/verify_intake.py`(sha256 모드)·`write_readme.py`(외부 분기). 목적지마다 `_intake/README.md`·`source_manifest.json`·`members.tsv`·`skipped.tsv`·`intake_summary.json`·`verify.json`·`generator_check.json`·`raw_check_{pre,post}.json`·카드·라이선스 사본.\n",
         "## 결과표\n",
         "| 데이터셋 | 저장소@리비전 | 목적지 | 용도 | 사용 상태(D2-0103) | 파일 | 바이트 | 행 수 | 하위셋(파일 수) | 라이선스(카드 태그) | 금지 모델 확인 | 비고 |",
         "|---|---|---|---|---|---:|---:|---:|---|---|---|---|", *rows,
         f"| **합계** | | | | | **{tot['files']:,}** | **{tot['bytes']:,}** ({tot['bytes'] / 2**30:.2f} GiB) | **{tot['rows']:,}** | | | | 원본 파일 {tot['raw']:,} = 옮김 {tot['files']:,} + 건너뜀·사본 {tot['skipped']:,} |", ""]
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
