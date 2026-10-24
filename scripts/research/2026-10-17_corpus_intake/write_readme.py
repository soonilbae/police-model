"""목적지/_intake/intake_summary.json + verify.json 으로 목적지/_intake/README.md 를 쓴다.

예: python3 -I write_readme.py <dest> --raw-note "..." [--layout-note "..."]

(2026-10-18 분기) intake_summary.json 의 source_kind 가 "external"(intake_hf.py 반입)이면 외부 공개 데이터용 문서를 쓴다
(source_manifest.json·verify.json(sha256 모드)·generator_check.json·raw_check_{pre,post}.json 을 읽음). AI Hub 쪽 출력은 그대로.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def fmt_bytes(n: int) -> str:
    return f"{n:,} B ({n / 2**30:.2f} GiB)"


def sample_line(s: dict) -> str:
    if not s.get("ok"):
        return f"- `{s['path']}` — **실패**: {s.get('error') or s.get('note')}"
    t = s.get("type")
    if t == "object":
        detail = "JSON 객체, 최상위 키 " + ", ".join(f"`{k}`" for k in s["keys"])
    elif t == "array":
        it = s.get("item") or {}
        detail = f"JSON 배열(len {s['len']}), 원소 최상위 키 " + ", ".join(f"`{k}`" for k in it.get("keys", [])) if it.get("keys") else f"JSON 배열(len {s['len']})"
    elif t == "table":
        detail = f"{s['format'].upper()} {s['ncols']}열, 첫 행(머리글 여부는 다음 단계에서) " + ", ".join(f"`{h}`" for h in s["header"][:12])
    elif t == "workbook":
        detail = "XLSX 시트 " + "; ".join(f"`{n}`: " + ", ".join(f"`{c}`" for c in cols[:10] if c) for n, cols in s["sheets"].items())
    elif t == "text":
        detail = f"TXT(UTF-8), 첫 줄 「{s['first_line'][:80]}」"
    else:
        detail = t or "?"
    return f"- `{s['path']}` ({s['group']}, {s['bytes']:,} B) — {detail}"


def sample_line_ext(s: dict) -> str:
    if not s.get("ok"):
        return f"- `{s['path']}` — **실패**: {s.get('error') or s.get('note')}"
    t = s.get("type")
    if t in ("parquet", "jsonl"):
        rows = f", 전체 {s['rows']:,}행" if s.get("rows") is not None else ""
        detail = f"{t.upper()} 레코드 {s['records_read']}개 파싱{rows}; 최상위 필드 " + ", ".join(f"`{k}`" for k in s["keys"])
        return f"- `{s['path']}` ({s['group']}, {s['bytes']:,} B) — {detail}"
    return sample_line(s)


def write_external(dest: Path, intake: Path, S: dict, V: dict, layout_note: str) -> None:
    M = json.loads((intake / "source_manifest.json").read_text(encoding="utf-8"))
    G = json.loads((intake / "generator_check.json").read_text(encoding="utf-8")) if (intake / "generator_check.json").exists() else None
    pre = json.loads((intake / "raw_check_pre.json").read_text(encoding="utf-8")) if (intake / "raw_check_pre.json").exists() else None
    post = json.loads((intake / "raw_check_post.json").read_text(encoding="utf-8")) if (intake / "raw_check_post.json").exists() else None
    corpus_rel = dest.as_posix().split("/corpus/", 1)[1] if "/corpus/" in dest.as_posix() else dest.name
    R = S.get("records") or {}
    L = [f"# 반입 기록 — {S['dataset']} (외부 공개 데이터)\n"]
    L.append(f"- 반입 일시: {S['started']} ~ {S['finished']} ({S['seconds']} s), 검증 {V['verified']}" + (" — **파일럿(--limit-files)**" if S.get("pilot") else ""))
    L.append(f"- 원천: `{M['raw_dir']}` (읽기 전용) ← {M['kind']} `{M['repo']}` 리비전 `{M['revision']}` (최종 수정 {M.get('last_modified')}), 내려받기 {M['downloaded'].get('started')} ~ {M['downloaded'].get('finished')} ({M['downloaded'].get('status')})")
    L.append(f"- 목적지: `corpus/{corpus_rel}/`")
    L.append(f"- 사용 상태: **{M['use_status']}**" + (f" (근거 {M['decision']})" if M.get("decision") else ""))
    for n in M.get("notes") or []:
        L.append(f"  - {n}")
    lic = M["license"]
    L.append(f"- 라이선스: 카드 태그 `{lic.get('card_tag')}`; 사본 " + ", ".join(f"`{f['intake']}`(sha256 {f['sha256'][:12]}…)" for f in lic["files"]) +
             (f"; manifest 메모: {lic['manifest_license_note']}" if lic.get("manifest_license_note") else "") +
             (f"; **불일치**: {lic['license_mismatch']}" if lic.get("license_mismatch") else ""))
    if M.get("generator"):
        L.append(f"- 생성 출처(카드·manifest): {M['generator']}")
    L.append(f"- 도구: `{S['tool']}` (--link {S['options']['link']}, --prefer {S['options']['prefer']}"
             + (f", --subset-include `{S['options']['subset_include']}`" if S['options'].get('subset_include') else "")
             + (f", --subset-exclude `{S['options']['subset_exclude']}`" if S['options'].get('subset_exclude') else "")
             + (f", --limit-files {S['options']['limit_files']}" if S['options'].get('limit_files') is not None else "")
             + "), 검증 `verify_intake.py`(sha256 모드)·`count_records.py`·`check_generators.py`·`raw_check.py`, 이 문서 `write_readme.py`\n")
    L.append("## 배치 규칙(절차 docs/data/external-intake-procedure.md §2)\n")
    L.append("- 데이터 파일(.parquet·.jsonl·.json·.csv)만, 저장소 안의 하위셋 디렉터리 구조 그대로(접두 없음). 하드 링크(`--link hard`)는 원본과 같은 inode — **목적지 파일을 제자리에서 고치면 원본도 바뀌므로 corpus 쪽도 읽기 전용으로 다룬다**")
    L.append("- 부산물(.cache/·*.lock·*.metadata·.gitattributes)·비데이터는 옮기지 않고 `_intake/skipped.tsv` 에. 카드 `README.md` → `_intake/README.card.md`, 라이선스·NOTICE·약관 사본 → `_intake/`, 내려받기 기록 → `_intake/raw_checksums.sha256`·`raw_download_status.json`")
    L.append("- 같은 내용의 두 꼴은 parquet 우선(gz 건너뜀); parquet 이 없으면 gz 를 풀어 둔다 — corpus 에 압축 파일 없음. 이름은 NFC")
    L.append("- 하위셋·분할은 경로에서 읽는다(샤드 접미 제거; `train`/`test`/`valid…` 조각 또는 `_<분할>` 꼬리를 분할로). `members.tsv` 의 subset·split 열")
    if layout_note:
        L.append(f"- {layout_note}")
    L.append("")
    L.append("## 수량\n")
    L.append("| 하위셋 | 파일 | 바이트 | 행 수 | 분할(파일 수) | 열(최상위 필드) | 메모 |")
    L.append("|---|---:|---:|---:|---|---|---|")
    rb = (R.get("by_subset") or {})
    for k, v in S["by_subset"].items():
        r = rb.get(k, {})
        cols = ", ".join(f"`{c}`" for c in (r.get("columns") or [])[:12]) + (f" (열 구성 다른 파일 {r['column_variants']})" if r.get("column_variants") else "")
        rows = f"{r['rows']:,}" if r.get("rows") is not None else "-"
        L.append(f"| `{k}` | {v['files']:,} | {v['bytes']:,} | {rows} | " + ", ".join(f"{a} {b}" for a, b in v["splits"].items()) + f" | {cols} | {'; '.join(v.get('notes') or [])} |")
    tot_rows = f"{R['rows_total']:,}" if R.get("rows_total") is not None else "-"
    L.append(f"| **합계** | **{S['data_files']:,}** | **{S['data_bytes']:,}** ({S['data_bytes'] / 2**30:.2f} GiB) | **{tot_rows}** | | | |")
    L.append("")
    L.append(f"- 원본 파일 {S['raw_files_total']:,}개 = 옮김 {S['data_files']:,} + 건너뜀 {S['skipped']:,}(" + ", ".join(f"{k} {v}" for k, v in sorted(S["skipped_by_reason"].items())) + f") + 거부 {S['rejected']}")
    if M.get("subsets_excluded"):
        L.append("- 제외 하위셋: " + "; ".join(f"`{x['subset']}` — {x['reason']}" + (f" (manifest: {x['manifest'].get('note')})" if x.get("manifest") else "") for x in M["subsets_excluded"]))
    L.append(f"- 형식: " + ", ".join(f"{k} {v:,}" for k, v in sorted(V["formats"].items())) + f"; 옮긴 방법: " + ", ".join(f"{k} {v}" for k, v in S["transforms"].items()) + f"; NFC 로 바뀐 이름 {S['nfc_changed']}")
    if R:
        L.append(f"- 행 수 셈: {R.get('method')}")
    L.append("")
    L.append("## 검증(절차 §5)\n")
    L.append(f"1. 개수: 디스크 {V['files_on_disk']:,} = members.tsv {V['files_in_members_tsv']:,} = 원본 {V['raw_files_total']:,} − 건너뜀 {V['skipped_rows']:,} → {'일치' if V['count_ok'] else '**불일치**'} (원본 파일 집합 = members ∪ skipped)")
    L.append(f"2. 무결성: sha256 전수 {V['sha256_checked']:,}건 — 목적지 = members.tsv = 원본 `checksums.sha256`, 불일치 {V['sha256_mismatch']}")
    L.append(f"3. 규칙: 목적지 안 압축·부산물 {len(V['compressed_or_byproduct_inside'])}, 심볼릭 링크 {len(V['symlinks_inside'])}, NFC 아닌 이름 {V['non_nfc_count']}")
    L.append(f"4. 읽기 표본: {len(V['samples'])}파일(하위셋마다 최대 2, 레코드 5개) → {'전부 파싱' if V['samples_ok'] else '**파싱 실패 있음**'}; 행 수·열은 위 표(전수)")
    if G:
        fields = sorted({c for s in G["subsets"].values() for c in s["model_fields"]})
        L.append(f"5. 금지 모델 확인: {'**통과**' if G['ok'] else '**실패**'} — 레코드 모델 필드 " + (", ".join(f"`{c}`" for c in fields) if fields else "없음(카드·하위셋 이름으로만 판정)") +
                 f"; 하위셋 이름 금지 표지 {sum(1 for s in G['subsets'].values() if s['subset_name_forbidden'])}; 응답 본문 자기소개 표지(참고) 금지 모델 {sum(s['self_forbidden'] for s in G['subsets'].values()):,}건·Qwen {sum(s['self_qwen'] for s in G['subsets'].values()):,}건(`_intake/generator_check.json`)")
        for k, s in G["subsets"].items():
            if s["model_fields"]:
                L.append(f"   - `{k}`: " + "; ".join(f"{c} = " + ", ".join(f"`{v}` {n:,}" for v, n in vc.items()) for c, vc in s["model_fields"].items()))
    else:
        L.append("5. 금지 모델 확인: 해당 없음(대화 생성 데이터 아님)")
    if pre and post:
        c = post.get("compare") or {}
        L.append(f"6. 원본 불변: 반입 전 {pre['at']}(sha256 -c {pre.get('sha_checked', '-')}건 불일치 {len(pre.get('sha_mismatch') or [])}) → 반입 뒤 {post['at']}: 크기·mtime 바뀐 파일 {c.get('changed_count')}, checksums.sha256 동일 {c.get('checksums_file_same')}" +
                 (f", sha256 -c 재대조 {post.get('sha_checked')}건 불일치 {len(post.get('sha_mismatch') or [])}" if post.get("sha_checked") else "") + f" → {'통과' if post['ok'] else '**실패**'}")
    else:
        L.append("6. 원본 불변: (raw_check 기록 없음)")
    ok_all = V["ok"] and V["samples_ok"] and (G is None or G["ok"]) and (post is None or post["ok"])
    L.append(f"\n판정: {'**통과**' if ok_all else '**실패**'}\n")
    L.append("## 표본(읽기만; 파싱 여부와 최상위 필드 — 내용 분석은 다음 단계)\n")
    for s_ in V["samples"]:
        L.append(sample_line_ext(s_))
    L.append("")
    L.append("## 복원\n")
    L.append(f"- {M['restore']}")
    L.append("")
    (intake / "README.md").write_text("\n".join(L), encoding="utf-8")
    print(intake / "README.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dest")
    ap.add_argument("--layout-note", default="")
    args = ap.parse_args()
    dest = Path(args.dest).resolve()
    intake = dest / "_intake"
    S = json.loads((intake / "intake_summary.json").read_text(encoding="utf-8"))
    V = json.loads((intake / "verify.json").read_text(encoding="utf-8"))
    if S.get("source_kind") == "external":
        write_external(dest, intake, S, V, args.layout_note)
        return
    corpus_rel = dest.as_posix().split("/corpus/", 1)[1] if "/corpus/" in dest.as_posix() else dest.name

    L = []
    L.append(f"# 반입 기록 — {S['dataset']}\n")
    L.append(f"- 반입 일시: {S['started']} ~ {S['finished']} ({S['seconds']} s), 검증 {V['verified']}")
    L.append(f"- 원천: `{S['raw_dir']}` (읽기 전용, zip {S['zips']}개, {fmt_bytes(S['zip_bytes'])})")
    L.append(f"- 목적지: `corpus/{corpus_rel}/`")
    L.append(f"- 도구: `{S['tool']}` (--label-layout {S['label_layout']}, --sublabel {S['sublabel_layout']}), 검증 `verify_intake.py`, 이 문서 `write_readme.py`\n")
    L.append("## 배치 규칙\n")
    L.append("- 라벨링데이터(TL_/VL_) 멤버 → " + ("루트에 평면(파일 이름은 zip 멤버의 basename 그대로)" if S["label_layout"] == "flat" else "zip 하나 = 하위 디렉터리 하나(`<zip 이름>/`), 그 안은 평면"))
    L.append("- 원천데이터(TS_/VS_) 멤버 → `source/<zip 이름>/` 아래 평면(형사법·신뢰성 벤치 관행)")
    if any(k.startswith("Sublabel") for k in S["by_split_kind"]):
        L.append("- Sublabel(SbL) 멤버 → " + ("루트에 평면(멤버 이름이 이미 `SLAB_` 접두로 구별됨; 115 관행 = 루트 평면·접두 구별)" if S["sublabel_layout"] == "flat" else "`Sublabel/` 아래 평면"))
    L.append("- Training/Validation/Sublabel 구분은 디렉터리가 아니라 `_intake/members.tsv`(path ↔ zip·멤버·split·kind) 와 `_intake/zip_manifest.jsonl`(zip 마다 멤버 이름·크기·CRC32)로 복원한다(T-15)")
    L.append("- zip 안의 하위 디렉터리는 버리고 basename 만 썼다. 이름 충돌 시 서로 다른 zip 이면 `<zip 이름>_<basename>`, 같은 zip 안이면 `<내부 디렉터리>__<basename>`")
    L.append("- 파일 이름은 NFC. `__MACOSX/`, `.DS_Store`, `._*`, 0 바이트 멤버는 건너뛰고 `_intake/skipped.tsv` 에 기록. 경로 탈출(`..`)·절대 경로(드라이브)·심볼릭 링크 멤버는 거부")
    L.append("- **원천 삭제 시 검증 규칙**(D2-0078): 사람이 `remove_sources.sh` 로 `source/` 를 지우고 `_intake/source_removed.json` 을 남기면, `verify_intake.py` 는 kind=원천 멤버를 「디스크 = members」·CRC·표본 검사에서 빼고(members.tsv·zip_manifest.jsonl 은 그대로 복원 근거) 대신 그 기록의 files·bytes 가 members.tsv 의 원천 합과 같은지와 `source/` 부재를 검사한다. 라벨 쪽 검사는 변함없다")
    if args.layout_note:
        L.append(f"- {args.layout_note}")
    L.append("")
    L.append("## 수량\n")
    L.append("| split/kind | zip 수 | 파일 수 | 바이트 |")
    L.append("|---|---:|---:|---:|")
    for k, v in S["by_split_kind"].items():
        L.append(f"| {k} | {S['zips_by_split_kind'].get(k, 0)} | {v['files']:,} | {v['bytes']:,} |")
    L.append(f"| **합계** | {S['zips']} | **{S['extracted']:,}** | **{S['extracted_bytes']:,}** ({S['extracted_bytes'] / 2**30:.2f} GiB) |")
    L.append("")
    L.append(f"- zip 멤버 총수 {S['members']:,} − 건너뜀 {S['skipped']} − 거부 {S['rejected']} = 풀린 파일 {S['extracted']:,}")
    L.append(f"- 형식: " + ", ".join(f"{k} {v:,}" for k, v in sorted(V["formats"].items())))
    L.append(f"- NFC 로 바뀐 이름 {S['nfc_changed']}개, 선행 `/` 가 붙은 멤버 이름 {S['leading_slash']:,}개(basename 만 쓰므로 영향 없음), 이름 충돌로 바꾼 이름 {S['renamed']}개")
    if S["renames"]:
        L.append("  - 바꾼 이름(최대 200): " + "; ".join(f"`{r['member']}`→`{r['final']}` ({r['why']})" for r in S["renames"][:20]) + (" …" if len(S["renames"]) > 20 else ""))
    L.append("")
    L.append("## 검증\n")
    L.append(f"- 디스크 파일 수 {V['files_on_disk']:,} = members.tsv(검사 대상) {V.get('files_checked', V['files_in_members_tsv']):,} = 기대치 {V['expected_files']:,} → {'일치' if V['count_ok'] else '**불일치**'}")
    rc = V.get("source_removed_check")
    if rc:
        sr = V["source_removed"]
        L.append(f"- 원천 삭제됨({sr.get('at')}, {sr.get('decided_by')}): 기록 files {rc['record_files']:,}·bytes {rc['record_bytes']:,} vs members.tsv 원천 합 {rc['members_source_files']:,}·{rc['members_source_bytes']:,}, `source/` 부재 {rc['source_dir_absent']} → {'일치' if rc['ok'] else '**불일치**'}. 복원: {sr.get('restore')}")
    L.append(f"- CRC32 전수 대조 {V['crc_checked']:,}건, 불일치 {V['crc_mismatch']}")
    L.append(f"- 목적지 안 zip {len(V['zips_inside'])}개, NFC 아닌 이름 {V['non_nfc_count']}개")
    L.append(f"- 판정: {'**통과**' if V['ok'] else '**실패**'}")
    L.append("")
    L.append("## 표본(읽기만; 파싱 여부와 최상위 키 — 내용 분석은 다음 단계)\n")
    for s in V["samples"]:
        L.append(sample_line(s))
    L.append("")
    (intake / "README.md").write_text("\n".join(L), encoding="utf-8")
    print(intake / "README.md")


if __name__ == "__main__":
    main()
