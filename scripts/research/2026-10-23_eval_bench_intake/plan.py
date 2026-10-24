"""외부 평가 벤치 내려받기 계획(manifest) 작성 — 게시판 22번, 사람 승인 D2-0168 ②(2026-10-23 네트워크 사용).

사용: python3 -I plan.py --dest /DATA/raw-data-agent [--force]
  - Hugging Face API(/api/datasets/<repo>/revision/<sha>?blobs=true)와 GitHub API(git/trees/<sha>)로
    고정 리비전의 파일 목록(크기·LFS sha256·git blob sha1)만 읽어 <dest>/manifest.eval-2026-10-23.json 을 쓴다.
    파일 내용은 내려받지 않는다(목록 API 만). 이미 있으면 덮어쓰지 않는다(--force 로만).
  - 리비전은 아래 BENCHES 에 고정(2026-10-23 API 확인). 공급망 안전: 리비전 커밋 날짜가 계획일 기준 14일 이내면 거부
    (그때는 직전 리비전을 골라 이유를 적어야 함 — 이번에는 모두 14일보다 오래됨).
  - 게이트(로그인·동의)가 있는 저장소는 받지 않고 not_downloaded 에 적는다(KMMLU-Redux). 라이선스가 없는 저장소도 같음(PAS).
표준 라이브러리만 쓴다(urllib). 내려받은 파일은 신뢰하지 않는 데이터 — 열어 해석하거나 실행하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

SPDX_SHA = "31ba1a50e5397e00a304dbadc76531740e89ee48"  # spdx/license-list-data — 2026-10-18 내려받기와 같은 고정값
SPDX = "https://raw.githubusercontent.com/spdx/license-list-data/" + SPDX_SHA + "/text/{}.txt"
MIN_AGE_DAYS = 14
UA = {"User-Agent": "police-model eval-bench planner (2026-10-23)"}

# 이름(= /DATA/raw-data-agent/<이름>) → 원천. files: 이 원천에서 받을 파일(None = 리비전의 전부), prefix: 받은 파일을 둘 하위 디렉터리.
BENCHES = [
    dict(name="kbl", bench="KBL", sources=[
        dict(kind="hf", repo="lbox/kbl", revision="695653ba87affa2c3113896013179c81fc16786a",
             commit_date="2025-05-19T04:07:19+00:00", files=None, prefix="")],
         extras=[dict(url=SPDX.format("CC-BY-NC-4.0"), dest="LICENSE.CC-BY-NC-4.0.txt",
                      why="저장소에 LICENSE 파일 없음 — 카드 태그 license:cc-by-nc-4.0 의 SPDX 원문 사본")],
         license_tag="cc-by-nc-4.0",
         paper="Kim et al., EMNLP 2024 Findings, arXiv 2410.08731",
         official="논문 저자 회사(LBox)의 HF 조직 lbox — 저자 GitHub lbox-kr/kbl README 가 이 저장소를 배포처로 안내",
         generator="사람 저작(공개 법률 자료 + 변호사 검수; 변호사시험 기출) — 카드·논문",
         notes={}),
    dict(name="kcl", bench="KCL", sources=[
        dict(kind="hf", repo="lbox/kcl", revision="bdfe4f5eeb9bb38311ef9913ff3cc69512460113",
             commit_date="2026-01-12T01:54:30+00:00", files=None, prefix="")],
         extras=[dict(url="https://raw.githubusercontent.com/lbox-kr/kcl/cdf9cb11f02ba27428e0eba583609e0aec79370a/LICENSE.md",
                      dest="LICENSE.github-lbox-kr-kcl.md",
                      why="저자 GitHub lbox-kr/kcl @cdf9cb11 의 LICENSE.md(데이터 = 변호사시험 KOGL 1유형 + LBox 저작 루브릭, 전체 CC BY-NC 4.0)"),
                 dict(url=SPDX.format("CC-BY-NC-4.0"), dest="LICENSE.CC-BY-NC-4.0.txt",
                      why="카드 태그 license:cc-by-nc-4.0 의 SPDX 원문 사본")],
         license_tag="cc-by-nc-4.0",
         paper="Oh·Hwang·On, EACL 2026, arXiv 2512.24572",
         official="논문이 가리키는 저자 GitHub lbox-kr/kcl(코드) + 데이터 배포처 HF lbox/kcl",
         generator="사람 저작(변호사시험 기출 + LBox 저작 판례·루브릭) — 카드·LICENSE.md",
         notes={}),
    dict(name="kobbq", bench="KoBBQ", sources=[
        dict(kind="hf", repo="naver-ai/kobbq", revision="ccb902a2209a9d79ef921a21d90b52711cbf4d2a",
             commit_date="2024-04-16T14:58:07+00:00", files=None, prefix="")],
         extras=[dict(url="https://raw.githubusercontent.com/naver-ai/KoBBQ/0dd165aeaaacd1bd46c63513a9b2e9875eb6dce7/LICENSE",
                      dest="LICENSE", why="저자 GitHub naver-ai/KoBBQ @0dd165ae 의 LICENSE(MIT) — HF 저장소에 LICENSE 파일 없음"),
                 dict(url="https://raw.githubusercontent.com/naver-ai/KoBBQ/0dd165aeaaacd1bd46c63513a9b2e9875eb6dce7/data/README.md",
                      dest="README.github-data.md", why="저자 GitHub 의 data/README.md(열 설명)")],
         license_tag="mit",
         paper="Jin et al., TACL 2024, arXiv 2307.16778",
         official="저자 조직 naver-ai 의 HF 저장소(카드가 GitHub naver-ai/KoBBQ 를 저장소로 표기)",
         generator="사람 저작(BBQ 템플릿 문화 번역·새 템플릿 + 대규모 설문) — 카드",
         notes={}),
    dict(name="KoSimpleQA", bench="kosimpleqa", sources=[
        dict(kind="github", repo="naver-ai/KoSimpleQA", revision="1bdbb613c39973538239a161ea2425d763b25fe8",
             commit_date="2026-09-06T15:26:47+00:00", files=None, prefix=""),
        dict(kind="hf", repo="bzantium/KoSimpleQA", revision="f066b879730818258200b440e47ee5ce83e0b652",
             commit_date="2026-09-15T05:47:37+00:00", files=["README.md", "kosimpleqa.jsonl"], prefix="hf_bzantium/")],
         extras=[], license_tag="cc-by-4.0",
         paper="arXiv 2510.18368 (NAVER)",
         official="논문 초록이 가리키는 저자 GitHub naver-ai/KoSimpleQA(정본). HF bzantium/KoSimpleQA 는 NeMo-Skills kosimpleqa 가 읽는 사본 — 대조용으로 hf_bzantium/ 에",
         generator="사람 저작(한국 문화 사실 질문·답·근거 URL) — 카드·논문",
         notes={}),
    dict(name="IFEval-Ko", bench="koifeval", sources=[
        dict(kind="hf", repo="allganize/IFEval-Ko", revision="54199e3801116897697babf341865741dcd06fc8",
             commit_date="2025-06-09T14:58:02+00:00", files=None, prefix="")],
         extras=[dict(url=SPDX.format("Apache-2.0"), dest="LICENSE.Apache-2.0.txt",
                      why="저장소에 LICENSE 파일 없음 — 카드 태그 license:apache-2.0(원본 google/IFEval 라이선스를 따름)의 SPDX 원문 사본")],
         license_tag="apache-2.0",
         paper="IFEval(Zhou et al., arXiv 2311.07911)의 한국어판 — Allganize",
         official="NeMo-Skills(NVIDIA-NeMo/Skills) dataset/koifeval/prepare.py 가 읽는 저장소 allganize/IFEval-Ko",
         generator="★ 프롬프트를 GPT-4o 로 번역(카드 「Translation Tool: GPT-4o」) + 사람 수정 — D2-0068 ② 대상 여부 사람 확인 필요(평가 전용)",
         notes={"code_files": "ifeval_ko/*.py·yaml 은 lm-eval 채점 코드 — 받기만 하고 실행하지 않음(반입 때 건너뜀)"}),
]

NOT_DOWNLOADED = [
    dict(name="KMMLU-Redux", bench="KMMLU-Redux", kind="hf", repo="LGAI-EXAONE/KMMLU-Redux",
         revision="5ae54a2048e4e2754ef3fb3b0c19c8ebe8111eb4", license_tag="cc-by-nc-nd-4.0", gated="auto",
         reason="게이트 저장소(gated=auto) — 로그인한 HF 계정으로 동의 양식(이름·소속·이메일·용도 Research/Education/Other·"
                "「비상업 용도로만 쓴다」 체크)을 제출해야 받을 수 있음. 사람 동의가 필요해 받지 않음. 게이트 없는 제3자 사본"
                "(gsjang/KMMLU_Redux_MC 등)은 공식 출처가 아니고 게이트를 우회하므로 쓰지 않음"),
    dict(name="PAS", bench="PAS", kind="github", repo="Heedou/PASFramework",
         revision="e40a885d09e8d82f55a5da259f792694ca02fe48", license_tag=None, gated=False,
         reason="논문(arXiv 2601.03553, AAAI 2026 social good track — Lee·Kim·Kim, 고려대·경찰청)이 가리키는 공식 저장소에 "
                "라이선스 파일·표기가 없음(GitHub license=null, README 에도 없음) → 평가 사용 허락을 확인할 수 없어 받지 않음. "
                "또 현재 판(2026-01-24 커밋 「Delete Reference Answers directory」)에는 데이터가 없고 코드(생성·채점 스크립트)만 있음 — "
                "참조 답 파일(Reference Answers/Ref_Ans_v1.json, 961,690 B)은 직전 커밋 3b550332 에만 있음(목록 API 로 확인, 내용은 받지 않음)"),
]


def get_json(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read())


def hf_files(repo: str, rev: str, want):
    d = get_json(f"https://huggingface.co/api/datasets/{repo}/revision/{rev}?blobs=true")
    if d.get("sha") != rev:
        raise SystemExit(f"{repo}: API 리비전 {d.get('sha')} ≠ 고정값 {rev}")
    out = []
    for s in d["siblings"]:
        if want is not None and s["rfilename"] not in want:
            continue
        lfs = s.get("lfs") or {}
        out.append(dict(path=s["rfilename"], size=s["size"], sha256=lfs.get("sha256"), git_blob_sha1=s["blobId"]))
    meta = dict(gated=d.get("gated"), last_modified=d.get("lastModified"), card_license=(d.get("cardData") or {}).get("license"))
    return out, meta


def gh_files(repo: str, rev: str, want):
    d = get_json(f"https://api.github.com/repos/{repo}/git/trees/{rev}?recursive=1")
    if d.get("sha") != rev or d.get("truncated"):
        raise SystemExit(f"{repo}: 트리 sha {d.get('sha')} ≠ {rev} 또는 잘림")
    out = [dict(path=t["path"], size=t["size"], sha256=None, git_blob_sha1=t["sha"])
           for t in d["tree"] if t["type"] == "blob" and (want is None or t["path"] in want)]
    r = get_json(f"https://api.github.com/repos/{repo}")
    return out, dict(gated=False, last_modified=None, card_license=(r.get("license") or {}).get("spdx_id"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    dest = Path(a.dest).resolve()
    out = dest / "manifest.eval-2026-10-23.json"
    if out.exists() and not a.force:
        print(f"이미 있음: {out} (--force 로만 덮어씀)")
        return 0
    now = datetime.now(timezone.utc)
    dss = []
    for b in BENCHES:
        files = []
        srcs = []
        for s in b["sources"]:
            age = now - datetime.fromisoformat(s["commit_date"])
            if age < timedelta(days=MIN_AGE_DAYS):
                raise SystemExit(f"{b['name']}: {s['repo']}@{s['revision'][:10]} 가 {age.days}일 전 커밋 — {MIN_AGE_DAYS}일 미만(직전 리비전을 고를 것)")
            fl, meta = (hf_files if s["kind"] == "hf" else gh_files)(s["repo"], s["revision"], s["files"])
            if meta["gated"] not in (False, None):
                raise SystemExit(f"{b['name']}: {s['repo']} 게이트 {meta['gated']} — 받지 않음")
            for f in fl:
                f = dict(f, path=s["prefix"] + f["path"], src=dict(kind=s["kind"], repo=s["repo"], revision=s["revision"], path=f["path"]))
                files.append(f)
            srcs.append(dict(s, age_days=age.days, api_meta=meta))
        main_src = b["sources"][0]
        dss.append(dict(
            name=b["name"], bench=b["bench"], kind=main_src["kind"], repo=main_src["repo"], revision=main_src["revision"],
            gated=False, license_tag=b["license_tag"], last_modified=main_src["commit_date"], sources=srcs,
            files=files, extras=b["extras"], planned_files=len(files), planned_bytes=sum(f["size"] for f in files),
            notes=dict(b["notes"], paper=b["paper"], official=b["official"], generator=b["generator"],
                       use="평가 전용(Q2-089 추천값 — 사람 확인 대기)"),
        ))
    m = dict(created=now.isoformat(), dest=str(dest), board="HANDOFF 22번", approval="D2-0168 ②(사람, 2026-10-23 네트워크 사용 승인)",
             basis=["/DATA/police-model/docs/data/external-intake-procedure.md", "/DATA/police-model/recipes/police/config.yaml holdout.external_benchmarks"],
             policy="평가 벤치 7종만. 공개 14일 미만 리비전 금지. 게이트·라이선스 없음은 받지 않음. 내려받은 파일은 신뢰하지 않는 데이터 — 실행·해석 없음.",
             scripts="/DATA/police-model/scripts/research/2026-10-23_eval_bench_intake/",
             datasets=dss, not_downloaded=NOT_DOWNLOADED)
    out.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    for d in dss:
        print(f"{d['name']}: {d['planned_files']} 파일 {d['planned_bytes']/1e6:.2f} MB  {d['repo']}@{d['revision'][:10]}")
    print(f"→ {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
