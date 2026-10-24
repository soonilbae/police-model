"""외부 공개 데이터 내려받기 계획(manifest.json) 작성.

사용: python -I plan.py --dest /DATA/raw-data-agent
  - HF API 로 저장소 id·리비전 sha·파일 목록(크기·LFS sha256·git blob sha1)을 읽어
    <dest>/manifest.json 에 데이터셋별 선택 파일 목록을 고정한다.
  - 리비전은 아래 PINS 에 고정(2026-10-16 survey 와 같은 값; 2026-10-18 API 재확인).
  - 이미 manifest.json 이 있으면 덮어쓰지 않는다(--force 로만). 이어받기는 download.py 가 맡는다.
내려받은 파일은 열지 않는다(목록 API 만 사용).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi

SPDX_SHA = "31ba1a50e5397e00a304dbadc76531740e89ee48"  # spdx/license-list-data main @ 2026-10-18
SPDX = "https://raw.githubusercontent.com/spdx/license-list-data/" + SPDX_SHA + "/text/{}.txt"
CC_TOU = "https://commoncrawl.org/terms-of-use"

FW2_SEED = "police-model/2026-10-18/fineweb-2-kor_Hang-sample/v1"
FW2_MIN, FW2_MAX = 30e9, 40e9
FINEMATH_CAP = 100e9

SMOLTALK2_ALLOWED = {
    # 하위셋(파일 접두): (생성 모델, 비고)
    "SFT/aya_dataset_Qwen3_32B_think": ("Qwen3-32B", "프롬프트=aya(사람, Apache-2.0)"),
    "SFT/multi_turn_reasoning_if_think": ("Qwen3-235B-A22B(추가 턴)+Qwen3-32B(응답)", "씨앗 프롬프트=Tulu 3 Personas IF(프롬프트 GPT-4o 생성[추론])"),
    "SFT/smoltalk_everyday_convs_reasoning_Qwen3_32B_think": ("Qwen3-32B", "프롬프트=smoltalk everyday-conversations(생성기 카드 미표기)"),
    "SFT/smoltalk_multilingual8_Qwen3_32B_think": ("Qwen3-32B", "프롬프트=smoltalk(smol-magpie-ultra 계열=Llama-3.1-405B 프롬프트[추론])"),
    "SFT/smoltalk_systemchats_Qwen3_32B_think": ("Qwen3-32B", "프롬프트=smoltalk systemchats-30k(생성기 카드 미표기)"),
    "SFT/table_gpt_Qwen3_32B_think": ("Qwen3-32B", "프롬프트=Table-GPT"),
    "SFT/LongAlign_64k_Qwen3_32B_yarn_131k_think": ("Qwen3-32B", "프롬프트=LongAlign-64k(원 LongAlign 질문은 Claude 2.1 생성이라 알려짐[추론] — 프롬프트 출처 주의)"),
    "Preference/tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think": ("chosen Qwen3-32B / rejected Qwen3-0.6B", "프롬프트=Tulu 3 8B 선호 혼합"),
    "SFT/smoltalk_multilingual_8languages_lang_5_no_think": ("Qwen(버전 미표기)", "카드: 프롬프트를 Qwen 으로 8개 언어 번역 후 같은 모델로 응답. 새 셋이나 카드 Apache 목록에 없음 — 라이선스 확인 필요"),
}
SMOLTALK2_EXCLUDED = {
    "Mid/Llama_Nemotron_Post_Training_Dataset_reasoning_r1": "DeepSeek-R1(MIT, 허용 계열이나 Qwen3 아님) — 원 저장소에서 행 단위 필터가 깨끗",
    "Mid/OpenThoughts3_1.2M": "QwQ-32B(Qwen 계열, Apache) 이나 Qwen3 아님·56 GB — 필요하면 open-thoughts/OpenThoughts3-1.2M 원본",
    "SFT/OpenThoughts3_1.2M_think": "QwQ-32B, Qwen3 아님(위와 같음)",
    "SFT/OpenThoughts3_1.2M_no_think_no_think": "QwQ-32B, Qwen3 아님",
    "SFT/s1k_1.1_think": "DeepSeek-R1(MIT), Qwen3 아님",
    "SFT/smolagents_toolcalling_traces_think": "DeepSeek-V3-0324(MIT), Qwen3 아님",
    "SFT/Mixture_of_Thoughts_science_no_think": "DeepSeek-R1 출력(추론 흔적 제거), Qwen3 아님",
    "SFT/OpenHermes_2.5_no_think": "GPT-4 출력 — 금지",
    "SFT/smoltalk_smollm3_smol_magpie_ultra_no_think": "Llama-3.1-405B 출력 — 금지",
    "SFT/smoltalk_smollm3_everyday_conversations_no_think": "smoltalk v1(Llama 계열 생성[추론]) — 금지/불명",
    "SFT/smoltalk_smollm3_systemchats_30k_no_think": "smoltalk v1(Llama 계열 생성[추론]) — 금지/불명",
    "SFT/smoltalk_smollm3_explore_instruct_rewriting_no_think": "smoltalk v1 — 생성기 불명",
    "SFT/smoltalk_smollm3_smol_rewrite_no_think": "smoltalk v1(Llama 계열 생성[추론])",
    "SFT/smoltalk_smollm3_smol_summarize_no_think": "smoltalk v1(Llama 계열 생성[추론])",
    "SFT/tulu_3_sft_personas_instruction_following_no_think": "GPT-4o 생성(Tulu 3 Personas) — 금지",
    "SFT/table_gpt_no_think": "원 Table-GPT 응답(GPT-3.5/4 생성[추론]) — 금지",
    "SFT/hermes_function_calling_v1_no_think": "원 hermes-function-calling(생성기 GPT 계열[추론]) — 금지/불명",
    "SFT/xlam_traces_no_think": "원 xLAM(생성기 불명) — 불명",
    "SFT/LongAlign_64k_context_lang_annotated_lang_6_no_think": "원 LongAlign 응답(Claude 2.1 생성[추론]) — 금지",
    "Preference/llama_3.1_tulu_3_8b_preference_mixture_no_think": "Tulu 3 선호 혼합(GPT-4o 등 다수 생성기) — 금지",
}

LIC = {"apache-2.0": "Apache-2.0", "odc-by": "ODC-By-1.0", "cc-by-4.0": "CC-BY-4.0",
       "cc-by-sa-3.0": "CC-BY-SA-3.0", "mit": "MIT"}


def tree(api, repo, rev, prefix=None):
    out = []
    for f in api.list_repo_tree(repo, repo_type="dataset", revision=rev,
                                path_in_repo=prefix, recursive=True, expand=True):
        if not hasattr(f, "size"):
            continue
        out.append({"path": f.path, "size": f.size,
                    "sha256": f.lfs.sha256 if getattr(f, "lfs", None) else None,
                    "git_blob_sha1": f.blob_id})
    return sorted(out, key=lambda x: x["path"])


def hfds(api, name, repo, rev, select, lic_tag, notes, extra=None, card=True):
    info = api.dataset_info(repo, revision=rev)
    assert info.sha == rev, (repo, info.sha, rev)
    files = select(api, repo, rev)
    if card and not any(f["path"] == "README.md" for f in files):
        files = readme(api, repo, rev) + files
    extras = []
    if lic_tag in LIC:
        extras.append({"url": SPDX.format(LIC[lic_tag]), "dest": f"LICENSE.{LIC[lic_tag]}.txt",
                       "why": f"저장소에 LICENSE 파일 없음 — 카드 태그 license:{lic_tag} 의 SPDX 원문 사본"})
    extras += extra or []
    return {"name": name, "kind": "hf", "repo": repo, "revision": rev,
            "gated": info.gated, "license_tag": lic_tag,
            "last_modified": info.last_modified.isoformat() if info.last_modified else None,
            "files": files, "extras": extras, "notes": notes}


def readme(api, repo, rev):
    out = []
    for f in api.get_paths_info(repo, ["README.md"], repo_type="dataset", revision=rev, expand=True):
        out.append({"path": f.path, "size": f.size,
                    "sha256": f.lfs.sha256 if getattr(f, "lfs", None) else None,
                    "git_blob_sha1": f.blob_id})
    return out


def sel_prefix(*prefixes, subdir=None):
    def f(api, repo, rev):
        allf = tree(api, repo, rev, subdir)
        return [x for x in allf if x["path"].startswith(prefixes)]
    return f


def sel_all(api, repo, rev):
    return tree(api, repo, rev)


def fw2_select(api, repo, rev):
    allf = tree(api, repo, rev, "data/kor_Hang")
    train = [x for x in allf if x["path"].startswith("data/kor_Hang/train/")]
    order = sorted(train, key=lambda x: hashlib.sha256((FW2_SEED + ":" + x["path"]).encode()).hexdigest())
    chosen, tot = [], 0
    for x in order:
        if tot >= FW2_MIN:
            break
        if tot + x["size"] > FW2_MAX:
            continue
        chosen.append(x)
        tot += x["size"]
    return sorted(chosen, key=lambda x: x["path"])


def finemath_select(api, repo, rev):
    sub = tree(api, repo, rev, "finemath-4plus")
    tot = sum(x["size"] for x in sub)
    if tot > FINEMATH_CAP:
        out, t = [], 0
        for x in sub:
            if t + x["size"] > 30e9:
                break
            out.append(x)
            t += x["size"]
        sub = out
    return sub


def gh_tree(repo, sha, prefixes, exact):
    url = f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"
    with urllib.request.urlopen(url, timeout=60) as r:
        t = json.load(r)
    assert not t.get("truncated")
    out = []
    for e in t["tree"]:
        if e["type"] != "blob":
            continue
        if e["path"] in exact or e["path"].startswith(prefixes):
            out.append({"path": e["path"], "size": e["size"], "sha256": None, "git_blob_sha1": e["sha"]})
    return sorted(out, key=lambda x: x["path"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    dest = Path(a.dest)
    mpath = dest / "manifest.json"
    if mpath.exists() and not a.force:
        print(f"{mpath} 이미 있음 — 그대로 둠(--force 로 재작성)")
        return 0
    api = HfApi()
    cc = [{"url": CC_TOU, "dest": "COMMONCRAWL_TERMS_OF_USE.html", "why": "Common Crawl 이용약관(카드가 함께 따르라고 함)"}]
    D = []
    D.append(hfds(api, "fineweb-2", "HuggingFaceFW/fineweb-2", "af9c13333eb981300149d5ca60a8e9d659b276b9",
                  fw2_select, "odc-by",
                  {"subset": "kor_Hang / train",
                   "sampling": f"train 샤드 25개 중 sha256('{FW2_SEED}:'+경로) 오름차순으로 누적 {FW2_MIN/1e9:.0f}~{FW2_MAX/1e9:.0f} GB 될 때까지 선택(결정적). 샤드 목록 앞쪽부터가 아님.",
                   "full_size_bytes_kor_Hang_parquet": 105_815_000_000,
                   "card_stats": "kor_Hang 전체 48,613,120,582 단어·60,874,355 문서·213.43 GB(UTF-8 본문) — 저장소 parquet 합계는 약 105.8 GB(압축)"},
                  cc))
    D.append(hfds(api, "finemath", "HuggingFaceTB/finemath", "e92b25a616738fe95dc186b64dfb19f9c8525594",
                  finemath_select, "odc-by",
                  {"subset": "finemath-4plus 전체(64 파일, 약 18.4 GB < 100 GB 이므로 표본 아님)"}, cc))
    D.append(hfds(api, "stack-edu", "HuggingFaceTB/stack-edu", "eeec5caac5cc3758a18f1d3ba4416837a9ba814c",
                  sel_all, "none",
                  {"subset": "15개 언어 메타데이터 parquet 전체(본문 없음, SWHID/blob_id 만)",
                   "body": "본문은 받지 않음(지시). 방법: 각 행의 blob_id 로 s3://softwareheritage/content/<blob_id> (gzip) 를 받음. 카드 예시는 boto3 + AWS 자격 증명(AWS_ACCESS_KEY_ID/SECRET), us-east-1 16코어에서 약 6시간.",
                   "credentials": "the-stack-v2 카드: 'Downloading data in bulk requires an agreement with SoftwareHeritage and INRIA' + AWS 자격 증명 설정. the-stack-v2(-train-full-ids) 는 HF 게이트(auto, 이용약관 동의 체크) — 사람 동의 필요. 2026-10-18 확인: 버킷 목록 조회는 익명 HTTP 200(기술적 접근은 열려 있으나 대량 수신은 협약 조건).",
                   "license": "HF 태그 없음. 카드: 'refer to the-stack-v2 for the data license' — 파일별 원 라이선스(detected_licenses/license_type) 를 따름. 허용(permissive) 파일만 걸러야 함.",
                   "classifier_note": "교육성 분류기 학습 라벨은 Llama3-70B-Instruct 합성 주석(카드) — 출력 본문이 아니라 필터 라벨"},
                  [{"url": "https://huggingface.co/datasets/bigcode/the-stack-v2-train-full-ids/resolve/a2794ee92da674c5d6527bb1de6321a6acebc02b/README.md",
                    "dest": "THE-STACK-V2-train-full-ids.README.md", "why": "라이선스·이용약관을 따르라고 지정한 상위 카드(rev a2794ee92d)"}]))
    D.append(hfds(api, "fineweb-edu", "HuggingFaceFW/fineweb-edu", "87f09149ef4734204d70ed1d046ddc9ca3f2b8f9",
                  sel_prefix("sample/10BT/", subdir="sample/10BT"), "odc-by", {"subset": "sample-10BT(sample/10BT/*.parquet 14 파일)"}, cc))
    D.append(hfds(api, "oasst2", "OpenAssistant/oasst2", "179dd21fc55192153d94adb0e0ce8f69e222bf75",
                  sel_all, "apache-2.0", {"subset": "전체(jsonl.gz 원본 + parquet)"}))
    D.append(hfds(api, "databricks-dolly-15k", "databricks/databricks-dolly-15k", "bdd27f4d94b9c1f951818a7da7fd7aeea5dbff1a",
                  sel_all, "cc-by-sa-3.0", {"subset": "전체"}))
    D.append(hfds(api, "aya_dataset", "CohereLabs/aya_dataset", "f9ea04583f02a8f86404ff6c58bf75fe637df8a2",
                  sel_all, "apache-2.0", {"subset": "전체(train/test/demographics)", "id_note": "옛 id CohereForAI/aya_dataset → 현재 CohereLabs/aya_dataset"}))
    D.append(hfds(api, "smoltalk2", "HuggingFaceTB/smoltalk2", "fc6cc2103c066455aade5d7fbb346039ae36ca5e",
                  sel_prefix(*[p + "-" for p in SMOLTALK2_ALLOWED]), "none",
                  {"subset": "Qwen 생성 하위셋만(파일 접두로 선택 가능)",
                   "license": "HF 태그 없음. 카드: 새 하위셋(aya_dataset-Qwen3-32B, multi-turn-reasoning-if, smolagents-toolcalling-traces, smoltalk-everyday-convs-reasoning-Qwen3-32B, smoltalk-multilingual8-Qwen3-32B, smoltalk-systemchats-Qwen3-32B, table-gpt-Qwen3-32B, tulu_3_8b_pref_mix_qwen3_32b_qwen3_06b_think) 는 Apache-2.0, 기존 셋은 원 라이선스.",
                   "downloaded_subsets": {k: {"generator": v[0], "note": v[1]} for k, v in SMOLTALK2_ALLOWED.items()},
                   "excluded_subsets": SMOLTALK2_EXCLUDED},
                  [{"url": SPDX.format("Apache-2.0"), "dest": "LICENSE.Apache-2.0.txt", "why": "새 하위셋 라이선스(카드 License 절) SPDX 원문"}]))
    yis_notes = {"license_mismatch": "카드 YAML license: apache-2.0 / 논문(arXiv 2510.04230)은 MIT 라고 적음 — 불일치(survey 2026-10-16 기록). 사람 확인 필요.",
                 "generator": "Qwen3-32B(카드). 프롬프트: 한국 Q&A·커뮤니티 크롤 + OpenThought 프롬프트 Gemini-2.5-Flash 번역(논문, survey)"}
    D.append(hfds(api, "YiSang-HighQuality", "KOREAson/YiSang-HighQuality", "99fb0d08c93d9a24105982ff3d03c2054207e50f",
                  sel_all, "apache-2.0",
                  dict(yis_notes, subset="전체(파일 8개) — 주의: 열이 instruction/response 두 개뿐이고 하위셋(OpenThought/Code/Science/Exams) 표시 열·파일 구분이 없음(카드 dataset_info). 파일 단위로 Code·Science 만 고를 수 없어 전체를 받음. Exams·Gemini 번역 OpenThought 제외는 반입 단계에서 내용 기반으로 해야 하고 정확히 가를 방법이 없을 수 있음 — 사람 결정 필요.")))
    D.append(hfds(api, "YiSang-STEM_Code-Unfiltered", "KOREAson/YiSang-STEM_Code-Unfiltered", "b9f58b439fb55f3df3c8b87e752e7c058f6e93e1",
                  sel_all, "apache-2.0",
                  dict(yis_notes, subset="전체(25 파일, 약 5.5 GB) — 같은 조직의 STEM·코딩 전용판: 웹 수집 한국어 STEM/코딩 프롬프트 128,524개에 Qwen3-32B 궤적 1,116,000개(카드). Exams·OpenThought 번역분이 없는 파일 단위 대안(survey 에는 없던 저장소 — 2026-10-18 API 로 발견). 프롬프트 크롤 출처의 법적 분류(A/B/C)는 카드에 없음.")))
    D.append(hfds(api, "Magpie-Ko-Qwen2.5-Reasoning-Raw", "werty1248/Magpie-Ko-Qwen2.5-Reasoning-Raw", "3c0bbfd32a8aef544046aa9d17df105352615197",
                  sel_all, "apache-2.0",
                  {"subset": "전체", "generator": "질문 Qwen2.5-32B-Instruct(Apache), 답 Qwen2.5-72B-Instruct(Qwen License — 학습 모델 배포 시 'Built with Qwen' 표기, §4(b)) via openrouter/Together(카드)"},
                  [{"url": "https://huggingface.co/Qwen/Qwen2.5-72B-Instruct/resolve/main/LICENSE", "dest": "QWEN2.5-72B-LICENSE.txt", "why": "답 생성 모델 라이선스(Qwen License) 사본"}]))
    D.append(hfds(api, "Nemotron-Safety-Guard-Dataset-v3", "nvidia/Nemotron-Safety-Guard-Dataset-v3", "a3f7ecb3433d1933701a83f18de16c36934a7f51",
                  sel_prefix("ko/", subdir="ko"), "cc-by-4.0",
                  {"subset": "ko/ 만(train/valid/test jsonl). adapted_samples.zip(다국어 적응 표본)은 받지 않음",
                   "id_note": "CultureGuard 데이터셋(구 이름 Nemotron-Content-Safety-Dataset-Multilingual-v1)",
                   "generator": "Aegis 2.0 을 CultureGuard 파이프라인으로 문화 적응·번역(논문: Mixtral-8x22B 적응 + Google 번역; 한국어 확장 절차는 논문에 없음 — survey)"}))
    gh_files = gh_tree("naver-ai/korean-safety-benchmarks", "e32837cd19c45564ab00083fbb2a4b89ecdf83f3",
                       ("data/SQuARe/",), {"LICENSE", "NOTICE", "README.md"})
    D.append({"name": "SQuARe", "kind": "github", "repo": "naver-ai/korean-safety-benchmarks",
              "revision": "e32837cd19c45564ab00083fbb2a4b89ecdf83f3", "gated": False, "license_tag": "MIT(GitHub API spdx)",
              "files": gh_files, "extras": [],
              "notes": {"subset": "data/SQuARe/** (질문·응답 train/valid/test/test_ood + with_raw_annotations) + LICENSE·NOTICE·README. KoSBi 는 받지 않음",
                        "generator": "HyperCLOVA(NAVER 자사) 생성 + 사람 주석(논문 arXiv 2305.17696)",
                        "pushed_at": "2023-06-29T03:39:35Z"}})
    for d in D:
        d["planned_files"] = len(d["files"])
        d["planned_bytes"] = sum(f["size"] for f in d["files"])
    m = {"created": datetime.now(timezone.utc).isoformat(), "dest": str(dest),
         "basis": "/DATA/police-model/docs/research/2026-10-16_open-corpora-survey.md",
         "policy": "GPT·Claude·Gemini·Llama 출력 금지, Qwen·Gemma·Apache/MIT 계열 모델 출력만 허용. 내려받은 파일은 신뢰하지 않는 데이터 — 압축 해제·실행 없음.",
         "scripts": "/DATA/police-model/scripts/research/2026-10-18_external_download/",
         "datasets": D}
    dest.mkdir(parents=True, exist_ok=True)
    tmp = mpath.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1))
    tmp.replace(mpath)
    for d in D:
        print(f"{d['name']:36s} {d['planned_files']:4d} files {d['planned_bytes']/1e9:8.2f} GB  rev {d['revision'][:10]}")
    print("total GB", round(sum(d["planned_bytes"] for d in D) / 1e9, 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
