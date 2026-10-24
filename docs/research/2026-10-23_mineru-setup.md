# MinerU 설치·가중치 고정·이 기계 최적화 — pdf2md 실행 환경 (2026-10-23 실측)

> **박제 문서.** 이 날짜 기준 설치·측정이다. 판이 바뀌면 새 문서로 정정한다.
> 물음(사람): 「MinerU 를 최신본으로 업데이트하고, 함께 사용할 모델도 최적화해줘」. 이미 정해진 것: 텍스트층 방식(txt)만, OCR 결과 글자는 걷어냄, 쪽 정보 보존, 판본 고정, 외부 전송 차단, 파일럿 먼저.
> 선행: `docs/research/2026-10-23_mineru-optimization.md`(같은 날 조사 — 판본·등급·공급망·추천 표·§12 실측 목록), `work/research/2026-10-23_v1_pdf_conversion/REPORT.md` 9·10번·§4.J·§4.K, `docs/design/architecture.md` 「도구별 GPU 이미지·lock」.
> 확인 수준: **㉠ 내가 잰 것**(이 기계에서 직접) · **㉡ 원문에서 읽은 것**(설치된 소스·PyPI·GitHub·HF API 응답) · **[추정]** 잰 값에서 어림.
> **범위**: 설치 검증용 소표본(137쪽)이다. 파일럿(KCI 50·매뉴얼 20·교재 2)이 아니다 — 품질 판정·등급 결정은 파일럿에서 한다.

---

## 0. 결론 (맨 위)

| # | 결론 | 근거 |
|---|---|---|
| 1 | **설치 판 = mineru 4.0.11**(2026-10-08 공개). 최신 안정판은 4.0.12(2026-10-11)지만 **공개 12일째라 2주 규칙에 걸려** 직전 판을 골랐다. 의존도 같은 규칙으로 묶었다: docvortex **0.5.12**(10-08), mineru-vl-utils **2.0.5**(09-19), vllm **0.28.0**(08-26), torch **2.13.0+cu130**(07-08), 파이썬 **3.12.14**(빌드 20260929). 간접 의존 256개 전부 `exclude-newer = 2026-10-09` 로 고정(가장 늦은 것 gradio 6.30.0, 10-08 22:24). | ㉡ PyPI JSON·GitHub 릴리스 API, `containers/extract-gpu/uv.lock` |
| 2 | **4.0.12 에는 우리에게 중요한 수정 3개가 있다** — ① PDF 텍스트층의 **CJK 경계 문장부호·생성 공백 처리 수정** ② **레이아웃 모델(PP-DocLayoutV2) 분류 문턱 복구** ③ torch CPU 스레드 상한 반영. 4.0.12 는 **2026-10-25 02:24 UTC** 에, docvortex 0.5.16 은 10-24 20:13 UTC 에 2주를 채운다. → **파일럿은 4.0.12 로 다시 고정한 뒤 돌리는 것을 추천**(사람이 정할 것 [1]). 이번 설치·측정 절차는 판만 바꿔 그대로 다시 돌릴 수 있다. | ㉡ 4.0.12 릴리스 노트 |
| 3 | **격리 환경**: `envs/extract-gpu/`(git 무시), lock 은 설계 관례 자리 `containers/extract-gpu/`(`uv.lock` + 해시 붙은 `requirements.lock.txt`). torch 는 **GPU 빌드(cu130) 확인**: `torch.cuda.is_available() = True`, 장치 `NVIDIA A100 80GB PCIe` ×2. 메인 `uv.lock` 은 바뀌지 않음(수정 시각 10-16 그대로). | ㉠ |
| 4 | **가중치 2묶음, 커밋 해시 고정·sha256 기록**: 소형 모델 묶음 `opendatalab/MinerU-4_models_torch@2b3afb86…`(895 MB, 14파일) · VLM `opendatalab/MinerU2.5-Pro-2605-1.2B@08aaea84…`(2.33 GB, 13파일). 둘 다 HF 표기 **Apache-2.0**(카드 한 줄뿐, LICENSE 파일은 없음). 파일 sha256 은 HF 의 LFS 해시와 일치. 표기 없는 ONNX 묶음·개인 계정 GGUF 는 **받지 않았다**. | ㉡ HF API, ㉠ sha256 |
| 5 | **외부 전송 차단 확인**: 모든 실측을 **네트워크 없는 이름공간**(`unshare -rn`, 루프백만)에서 돌렸고 34개 설정 전부 성공·로그에 외부 접속 시도 흔적 0. 모델은 `MINERU_MODEL_SOURCE=local` 로만 읽고, vLLM 사용 통계·HF 원격 측정·Gradio 통계를 끔. `mineru` CLI(사용 통계 기본 켜짐)는 쓰지 않는다. | ㉠, ㉡ 소스 |
| 6 | **flash 등급(CPU) — 지금 바로 전량 가능**: 워커 1개 6.3쪽/초, 워커 64개 **약 235~247쪽/초**(표본 4벌 3,424쪽), 워커당 RSS 약 0.75 GB(큰 교재 749쪽 한 번에 2.4 GB). 실패·멈춤 0, 텍스트층 밖 글자 0.01~0.1%(하이픈·말줄임표 정규화 수준), **OCR·GPU 0**. [추정] KCI 66.1만 쪽 ≈ 45~50분. | ㉠ §6.1 |
| 7 | **standard 등급(VLM) — 지금 9GB 상태에서 최고 5.7쪽/초**: VLM 서버(vLLM)를 GPU0 에 `0.06` 몫으로, 소형 모델 워커를 GPU1 에 4개 + GPU0 에 1개. 병목은 VLM 이 아니라 **워커 쪽 소형 모델**(VLM 은 동시 요청 최대 약 20·생성 약 1,000토큰/초로 여유). 그러나 카드 여유가 **약 1 GB** 까지 줄어 위험 → 안전 추천은 **GPU1 워커 3개 + VLM 0.06 (약 4쪽/초)**. [추정] KCI 전량 ≈ 46시간. | ㉠ §6.2 |
| 8 | **standard 는 txt 방식에서도 OCR 인식을 돌린다**(표본 137쪽에서 OCR 인식 조각 42~76개, 수식 인식 96건) — 조사 문서 §3.1 을 실측으로 확인. 출력 글자 중 **텍스트층에 없는 글자 6.3%**(대부분 수식 LaTeX, 그다음 목차 말줄임표·OCR 로 들어온 한글 몇 자). 「OCR 결과 글자는 걷어냄」 규칙은 pdf2md 병합 단계가 반드시 해야 한다. 정규화가 **말없이 버린 블록 18개/137쪽**도 있다. | ㉠ §6.3 |
| 9 | **쪽 정보는 두 등급 모두 보존**: 34개 설정 전 작업(1,496개)에서 `page_idx` 가 원본 쪽 번호와 정확히 일치(쪽 범위로 나눠 돌려도 원본 번호 유지), 모든 블록에 0~1 bbox. | ㉠ |

---

## 1. 판본 선택 (㉡ 2026-10-23 02:37 UTC 조회)

규칙: 「공개된 지 2주가 안 된 판은 쓰지 않는다」 → 기준 시각 **2026-10-09 02:37 UTC 이전 공개분만**. lock 에는 여유를 두어 `exclude-newer = 2026-10-09T00:00:00Z`.

| 패키지 | PyPI 최신(공개일) | **채택**(공개일) | 이유 |
|---|---|---|---|
| mineru | 4.0.12 (10-11 02:24) | **4.0.11** (10-08 18:22) | 4.0.12 는 12일째. 4.0.11 이 직전 안정판(사전 공개 아님) |
| docvortex | 0.6.0 (10-22) · 0.5.18 (10-22) · 0.5.16 (10-10) | **0.5.12** (10-08 17:12) | mineru 4.0.11 의 하한(`>=0.5.12,<1`)이면서 2주 지난 마지막 판. 0.5.13~0.5.15 는 10-09 03:49 이후라 제외 |
| mineru-vl-utils | 2.0.7 (10-10) · 2.0.6 (10-09 16:30) | **2.0.5** (09-19) | 하한 `>=2.0.5` |
| vllm | 0.32.0 (10-18) · 0.31.0 (10-05) | **0.28.0** (08-26) | mineru[full] 이 `<0.29` 로 묶음 |
| torch | 2.14.1 (09-30) | **2.13.0** (07-08) | vllm 0.28.0 이 `==2.13.0` 고정. PyPI 기본 빌드가 **cu130**(드라이버 595 / CUDA 13.2 에서 동작) |
| transformers | — | 5.19.0 (10-06) | mineru[torch] `>=5.10.1,<6` 안에서 기준일 이전 최신 |
| CPython | 3.12.15 (빌드 20261013) | **3.12.14** (빌드 20260929) | 3.12.15 빌드가 10일째라 내림. 설계 기준 3.12 |

- **4.0.11 과 4.0.12 의 차이(㉡ 릴리스 노트)**: 4.0.12 = V1 API 편의 경로·라우터 개선·**CJK 경계 문장부호/생성 공백 수정**·**PP-DocLayoutV2 분류 문턱 복구**·**torch CPU 스레드 상한**·엔진 사망 감지(503)·Swagger 오프라인. 4.0.11 = `/v1/models` 정리·OpenCV 직접 의존 제거·CLI 덮어쓰기 수정·docvortex 하한 0.5.12. v1(policecorpus)은 4.0.12 를 썼다.
- 4.0.12 이후 dev 에만 있는 수정(직인 OCR 폭 0 조각 예외, #5644)은 어느 쪽에도 없다.

## 2. 격리 환경 (㉠)

| 항목 | 자리 | 비고 |
|---|---|---|
| 판본 선언 | `containers/extract-gpu/pyproject.toml` · `.python-version` | `mineru[full]==4.0.11`·`docvortex==0.5.12`·`mineru-vl-utils==2.0.5`·`vllm==0.28.0`, `exclude-newer`, linux x86_64 만 |
| lock | `containers/extract-gpu/uv.lock`(257 패키지, 파일마다 sha256·공개 시각) · `requirements.lock.txt`(`uv export`, 해시 550개 — pip `--require-hashes` 용) | 설계 관례 `containers/<image>/uv.lock`. 루트 workspace 와 분리(루트 `uv.lock` 무변경) |
| 가상환경 | `envs/extract-gpu/`(git 무시 — 최상위 화이트리스트 밖) | 파이썬은 `envs/_python/`(uv 관리 CPython 3.12.14) |
| 재현 | `scripts/research/2026-10-23_mineru_setup/setup_env.sh` | `uv sync --frozen` 후 판·GPU 확인, 다르면 실패로 끝남 |
| 설치 확인 | torch `2.13.0+cu130`, CUDA 13.0, `is_available() True`, `NVIDIA A100 80GB PCIe` ×2, `mem_get_info` 남는 몫 8.0 GiB | 설치 뒤 `setup_env.sh` 의 점검과 같은 값 |

- **저장소 밖 쓰기 점검(㉠)**: uv 캐시(`~/.cache/uv`, 허용) 말고는 `uv python install` 이 만든 `~/.local/bin/python3.12` 링크 하나뿐이었고 지웠다(재현 스크립트는 `--no-bin`). `~/.config/vllm/usage_stats.json` 은 10분마다 갱신되지만 **다른 vLLM 서비스 2개**가 쓰는 것이다(uuid 2개, MinerU 모델 기록 0 — 그 서비스들은 사용 통계가 켜져 있음, 우리 범위 밖이라 손대지 않음).
- 원천 빌드(sdist)는 jieba 0.42.1 하나뿐(순수 파이썬 패키지, uv 의 표준 빌드). 받은 패키지의 다른 스크립트는 실행하지 않았다.
- `mineru-llama-cpp 0.1.2`(llama.cpp 바이너리 포함)는 mineru 기본 의존이라 같이 깔린다. **쓰지 않는다**(VLM 엔진을 `vllm` 로 명시).
- vLLM 은 기본적으로 실행 중 **ninja 로 FlashInfer 샘플러를 JIT 빌드**하려다 실패한다(이 기계엔 ninja 없음) → `VLLM_USE_FLASHINFER_SAMPLER=0` 로 미리 빌드된 커널만 쓰게 했다(실행 중 코드 생성·빌드 금지와도 맞음).

## 3. 모델 가중치 (㉡ HF API, ㉠ sha256)

자리: `models/mineru/<묶음 이름>/`(git 무시). 목록·해시: **`containers/extract-gpu/mineru-weights.lock.json`**(커밋 대상). 받는 스크립트: `scripts/research/2026-10-23_mineru_setup/download_weights.py`(`--verify` 로 대조만).

| 묶음 | 저장소@커밋 (커밋 시각) | 쓰는 등급 | 크기 | 라이선스 표기 |
|---|---|---|---|---|
| MinerU-4_models_torch | `opendatalab/MinerU-4_models_torch@2b3afb86f4d23fa623f6b2f4b2279ed4ef93a89d` (2026-09-10) | basic·standard | 894.9 MB / 14파일 | HF 카드 `license: apache-2.0` 한 줄. LICENSE 파일 없음. 안의 모델은 PaddlePaddle 계열(PP-DocLayoutV2·PP-FormulaNet+-M·PP-OCRv6 det/rec·직인 PP-OCRv4 det·SLANet+·UNet·PP-LCNet 표 분류) — 각 원 모델의 라이선스 원문은 묶음에 없음 |
| MinerU2.5-Pro-2605-1.2B | `opendatalab/MinerU2.5-Pro-2605-1.2B@08aaea840498d49ce16247b6263196cf02814885` (2026-10-08 14:26, 「Transformers 5·vLLM 용 tied embedding 선언」) | standard | 2,328.0 MB / 13파일 | HF 카드 `license: apache-2.0`. LICENSE 파일 없음. 구조 `Qwen2VLForConditionalGeneration`, **사용자 코드 없음**(`auto_map` 없음 → `trust_remote_code` 불필요) |

주요 파일 sha256(전체 목록은 lock 파일):

| 파일 | sha256 |
|---|---|
| VLM `model.safetensors` (2,312,126,640 B) | `abf8681ca63b8dec…`(lock 파일에 전체) |
| `Layout/PP-DocLayoutV2/model.safetensors` | `e60f3725aeedc88f…` |
| `MFR/pp_formulanet_plus_m/PP-FormulaNet_plus-M.pth` | `bd9d40fd9c775980…` |
| `OCR/paddleocr/ch_PP-OCRv6_small_rec_infer.safetensors` | `f65a332afe5aa663…` |
| `OCR/paddleocr/ch_PP-OCRv6_tiny_det_infer.safetensors` | `cae3c88d2a9902fd…` |
| `OCR/paddleocr/seal_PP-OCRv4_det_infer.pth` | `a7777ca66448ab90…` |
| `Table/slanet-plus.onnx` · `unet.onnx` · `PP-LCNet_x1_0_table_cls.onnx` | `d57a942a…` · `0ea48d3a…` · `c84bf1d7…` |

- **피클 가중치(`.pth`) 2개**: MinerU 4.0.11 은 둘 다 `torch.load(..., weights_only=True)` 로 읽는다(㉡ `predict_formula.py:62`, `base_ocr_v20.py:73`) — 임의 코드 실행 경로 없음. 단 `base_ocr_v20.py:75` 에 `TypeError` 때 `weights_only` 없이 다시 읽는 분기가 있다(torch 2.13 에선 타지 않음).
- **받지 않은 것**: `opendatalab/MinerU-4_models_onnx`(HF 라이선스 표기 없음 — basic 등급 CPU 경로용, 이번 범위 밖), `jinzhenj/MinerU2.5-Pro-2605-1.2B-GGUF`(개인 계정·표기 없음 — llama.cpp 엔진용, 채택 안 함).
- MinerU 가 local 로 인정하려면 디렉터리 경로에 `.mineru_complete` 표식이 있어야 한다(㉡ `model/download.py`). 받는 스크립트가 넣는다. 확인: `verify_model_repo()` 두 묶음 모두 `ready=True`.

## 4. 라이선스 (㉡ 설치된 배포판 메타데이터·원문)

원문 보관: `docs/licenses/extract-gpu/` — `mineru-4.0.11_LICENSE.md`(MinerU Open Source License = Apache-2.0 + 추가 조건 3개, 조사 문서 §8 과 같은 문면), `docvortex-0.5.12_LICENSE.md`(MIT) + 동봉 이미지 처리 코드 `LICENSE-OPENCV`(Apache-2.0)·`LICENSE-CAROTENE`(BSD-3), `mineru-vl-utils-2.0.5_LICENSE.md`(Apache-2.0), 그리고 깔린 257개 전부의 표기 목록 `THIRD_PARTY.tsv`(`license_survey.py` 로 생성).

| 주의 | 패키지 |
|---|---|
| **라이선스 메타데이터 없음** | `mineru-llama-cpp 0.1.2`(쓰지 않지만 깔림 — MinerU 팀 배포, 표기 없음), `cuda-toolkit 13.0.3.0`, `humming-kernels 0.1.12`, `quack-kernels 0.6.4`, `openai-harmony 0.0.8`, `resvg_py 0.5.0`, `torchcodec 0.17.0`(vllm·torch 간접 의존) |
| 약한 copyleft | `pycountry 26.2.16` — LGPL-2.1-only(동적 import 로만 쓰임) |
| NVIDIA 독점(재배포 조건 있음) | `nvidia-*` CUDA 런타임·cuDNN·NCCL·cuSPARSELt·cutlass-dsl 등 25개 — P11 오프라인 번들에 넣을 때 NVIDIA 재배포 조건 확인 필요 |
| AGPL·GPL | 없음 |

## 5. 오프라인·사용 통계·원격 주소

실행 환경 변수는 **`containers/extract-gpu/mineru.env`** 한 곳(spine 의 오프라인 주입과 같은 키 + MinerU·vLLM 전용).

| 막는 길 | 설정 | 확인 |
|---|---|---|
| 모델 자동 내려받기(HF·ModelScope, `auto` 면 huggingface.co 에 접속해 보고 고름) | `MINERU_MODEL_SOURCE=local`, `MINERU_MODEL_BASE_DIR=<repo>/models/mineru`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_DATASETS_OFFLINE=1` | ㉠ 네트워크 없는 이름공간에서 `config.model` = local·경로 확인, 두 묶음 `ready` |
| MinerU 설정 파일이 홈(`~/.mineru`)에 생김 | `MINERU_HOME=<repo>/envs/mineru-home` | ㉠ |
| LLM 보조 기본 주소(dashscope) | 기능 기본 꺼짐 + `MINERU_LLM_AIDED_BASE_URL=http://127.0.0.1:9/v1` 로 덮음 | ㉡ `config.py` |
| VLM 원격 주소 | `server_url` 은 우리가 띄운 `http://127.0.0.1:30000` 만 `VlmConfig` 로 명시. 비우면 워커 안 엔진 | ㉡ |
| `mineru` CLI(doclib) 사용 통계 → mineru.net(동의 미설정이어도 전송) | **`mineru` CLI 를 쓰지 않음**. 파이썬 `MinerUParser` 와 `mineru-kit vlm-server` 만 사용 | ㉡ `doclib/telemetry/*` |
| `mineru-kit parse`·`MinerUApiParser` 기본 주소 `https://mineru.net/api` | 쓰지 않음(쓰면 주소 항상 명시) | ㉡ `kit/commands/parse.py`, `parser/api_client.py` |
| vLLM 사용 통계(기본 켜짐) | `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1` | ㉡ |
| HF·Gradio 원격 측정 | `HF_HUB_DISABLE_TELEMETRY=1`, `GRADIO_ANALYTICS_ENABLED=False` | ㉡ |
| 저장소 밖 캐시·임시 파일(vLLM torch.compile·Triton·inductor·FlashInfer·CUDA·TMP) | `bench.py` 가 `envs/` 아래로 돌림(`VLLM_CACHE_ROOT`·`TRITON_CACHE_DIR`·`TORCHINDUCTOR_CACHE_DIR`·`XDG_CACHE_HOME`·`TMPDIR` 등) | ㉠ 컴파일 캐시가 `envs/cache/vllm/…` 에 생김 |

**구조적 차단(㉠)**: `run_offline.sh` 가 `unshare -rn`(사용자 이름공간 + 빈 네트워크, 루프백만 켬)으로 실측 전체를 감싼다. 이 상태에선 바깥 주소로 나가는 연결이 불가능하고, 34개 설정이 전부 이 상태에서 돌았다. 로그 전체에서 `huggingface.co`·`mineru.net`·이름 풀이 실패 같은 흔적 0건. → pdf2md 의 실행기도 같은 방식(네트워크 없는 이름공간 또는 컨테이너 `--network none`)을 기본으로 둘 것을 권한다(설계 범위).

## 6. 실측

### 6.0 표본과 방법

- 표본(`scripts/research/2026-10-23_mineru_setup/samples.json`, 입력은 corpus 원본을 읽기만): KCI 3편(15·26·34쪽 — 수식 많은 범죄학 1, 상담학 1, 법학 1), 경찰 매뉴얼 2개(25·7쪽), 교재 1편(「교통사고수사론」 749쪽 중 앞 30쪽) = **137쪽**. 처리량 비교는 꼬리 효과를 줄이려 10쪽 묶음·2~4벌로도 돌림. 큰 PDF 는 같은 교재 749쪽 전체(flash)·앞 120쪽(standard).
- 방법: `bench.py` 가 워커 프로세스 N개(파일 하나 = 작업 하나, 쪽 범위 지정 가능)에 작업을 나눠 주고, 작업마다 제한 시간(60초 + 쪽당 2초) 초과 = 멈춤으로 기록하고 워커를 새로 띄운다. 0.5초마다 우리 프로세스 전체의 RSS·스레드 수·CPU, 1초마다 nvidia-smi 로 우리 프로세스 GPU 메모리와 카드별 사용량을 잰다. 산출 middle JSON 마다 ① `page_idx` 가 기대 쪽 목록과 같은지 ② bbox 가 0~1 인지 ③ **출력 글자 중 같은 쪽 텍스트층(pypdfium2)보다 많이 나온 글자 비율**(공백 제외, 블록 유형별)을 센다. 워커 로그에서 모델 단계별 처리 건수(진행 막대 — 같은 막대가 두 번 찍힐 수 있어 상한값)와 정규화가 버린 블록 수를 센다.
- 공통 설정: `ocr_mode="txt"` 명시, `image_analysis=False`, VLM 엔진 vllm, 소형 모델 torch. **다른 vLLM 프로세스(각 GPU 72.5 GB)는 건드리지 않았다** — 전후 nvidia-smi 의 그 두 프로세스 메모리 72,506 MiB 그대로, 우리 실행 뒤 카드 사용량이 매번 72,515 MiB 로 돌아옴.
- 전체 표(34개 설정): `work/research/2026-10-23_mineru_setup/tables.md`(`report_tables.py` 로 생성). 아래는 요점.

### 6.1 flash 등급 (CPU, GPU 0)

| 설정 | 워커 × 스레드 | 쪽 | 쪽/초 | 최대 RSS | 최대 스레드 | 실패 |
|---|---|---|---|---|---|---|
| flash_w1_t1 | 1 × 1 | 137 | **6.30** | 0.9 GB | 4 | 0 |
| flash_w1_t4 | 1 × 4 | 137 | 6.16 | 0.9 GB | 13 | 0 |
| flash_w1_t4_r3(렌더 스레드 3) | 1 × 4 | 137 | 6.21 | 0.9 GB | 13 | 0 |
| flash_w6_t1 | 6 × 1 | 137 | 21.5 | 4.7 GB | 24 | 0 |
| flash_w12_t2_chunk10 | 12 × 2, 10쪽 묶음 | 137 | 30.7 | 9.0 GB | 84 | 0 |
| flash_mid_x4_w32 | 32 × 1, 10쪽 묶음, 4벌 | 3,424 | 183.7 | 24.7 GB | 128 | 0 |
| flash_mid_x4_w64 | 64 × 1, 10쪽 묶음 | 3,424 | 234.9 | 48.2 GB | 256 | 0 |
| flash_mid_x4_w64_chunk50 | 64 × 1, 50쪽 묶음 | 3,424 | **246.9** | 52.2 GB | 256 | 0 |
| flash_mid_x4_w100 | 100 × 1, 10쪽 묶음 | 3,424 | 242.7 | 74.3 GB | 400 | 0 |
| flash_bigbook(교재 749쪽 통째) | 1 × 1, 창 64 / 16 | 749 | 8.18 / 8.15 | 2.4 GB / 2.4 GB | 4 | 0 |

- flash 는 **사실상 한 코어짜리**다 — 스레드 상한·렌더 스레드를 늘려도 그대로(6.2~6.3쪽/초). 병렬은 프로세스 수로만. 64개 넘으면 늘지 않음(이 시각 다른 사용자 부하 평균 약 40).
- 처리 창 크기(`MINERU_PROCESSING_WINDOW_SIZE` 64 ↔ 16)는 flash 에 영향 없음. 749쪽을 한 번에 돌려도 RSS 2.4 GB 라 **flash 는 쪽 나누기가 필요 없다**(나누면 작업 수가 늘어 병렬 꼬리만 줄어듦).
- 텍스트층 밖 글자: 0.01%(137쪽)·0.10%(749쪽) — 하이픈·말줄임표 같은 정규화. OCR·수식 인식·VLM 단계 0.
- 블록 분류 차이(같은 137쪽, ㉠): flash = text 884·image 152·equation 107·header 101·page_number 54·**ref_text 0**; standard = text 444·**ref_text 170**·paragraph_title 144·page_number 99·header 93·footer 57·image 45·equation 20. → flash 는 **참고문헌을 본문으로**, 그림·수식을 과다 판정하고 쪽 번호를 덜 찾는다. 품질 판정은 파일럿에서(사람이 정할 것 [2]).

### 6.2 standard 등급 (VLM) — 지금 9GB 상태

VLM 은 `mineru-kit vlm-server --engine vllm`(OpenAI 호환, 127.0.0.1) 하나를 GPU0 에, 워커는 소형 모델(레이아웃·OCR det/rec·수식·표)을 각자 올린다.

| 설정 | 워커(소형 모델 장치 × 수) | VLM 몫 | 쪽 | 쪽/초 | 우리 GPU 최대 | 카드 최대 사용 GPU0 / GPU1 (여유) | 실패 |
|---|---|---|---|---|---|---|---|
| std_w1_smallcpu | CPU × 1 (스레드 8) | 0.09 | 137 | 0.73 | 7.1 GB | 79,753 / — MiB | 0 |
| std_w4_smallcpu | CPU × 4 (스레드 8) | 0.09 | 137 | 1.56 | 8.0 GB | 80,693 / — | 0 |
| std2_w8_cpu_t8 | CPU × 8 (스레드 8) | 0.06 | 274 | 3.50 | 5.6 GB | 78,209 / — (CPU 평균 17코어·최대 61코어) | 0 |
| std2_w16_cpu_t4 | CPU × 16 (스레드 4) | 0.06 | 274 | 3.44 | 5.0 GB | 77,685 / — (CPU 최대 61코어) | 0 |
| std2_w1_gpu1 | GPU1 × 1 | 0.09 | 274 | 1.64 | 11.5 GB | **81,079** / 76,221 (GPU0 여유 0.8 GB) | 0 |
| std2_w3_gpu1 | GPU1 × 3 | 0.09 | 274 | 4.01 | 14.8 GB | 80,907 / 79,338 | 0 |
| std2_w4_gpu1 | GPU1 × 4 | 0.09 | 274 | 4.82 | 16.0 GB | 80,725 / **80,700** (GPU1 여유 1.2 GB) | 0 |
| std2_w5_gpu01 | GPU0 × 1 + GPU1 × 4 | **0.06** | 274 | **5.72** | 14.7 GB | 80,918 / 80,348 (둘 다 여유 ~1 GB) | 0 |
| std2_w9_gpu01cpu | GPU0×1 + GPU1×4 + CPU×4 | 0.06 | 274 | 4.13 | 14.4 GB | 79,830 / 80,360 | 0 |
| std_w2_gpu1 u06 / u09 | GPU1 × 2 | 0.06 / 0.09 | 137 | 2.47 / 2.41 | 10.0 / 12.4 GB | 77,609 / 80,073 (GPU0) | 0 |
| std_w2_gpu1 u06 seq16 | GPU1 × 2 | 0.06, 최대 동시 시퀀스 16 | 137 | 2.43 | 9.8 GB | 77,601 | 0 |
| std_w2_gpu1 conc8 | GPU1 × 2, 워커당 VLM 동시 요청 8 | 0.09 | 137 | 2.42 | 12.2 GB | 79,909 | 0 |
| std_w2_gpu1 chunk10 | GPU1 × 2, 10쪽 묶음 | 0.09 | 137 | 2.40 | 11.7 GB | 80,379 | 0 |
| std_inproc_w1 | 워커 안 vLLM(서버 없음) | 0.1(고정) | 137 | **기동 실패** | — | — | 6/6 |

읽는 법(㉠):
- **VLM 은 병목이 아니다.** 몫 0.06(KV 0.86 GiB, 서버 GPU 4.2 GB) ↔ 0.09(6.6 GB), 최대 동시 시퀀스 16 ↔ 64, 워커 동시 요청 8 ↔ 100 모두 쪽/초 차이 ±2% 안. 서버 로그상 동시 실행 요청 최대 약 20개, 생성 최대 약 840~1,170 토큰/초.
- **병목은 워커(소형 모델)**: GPU 워커 1개 ≈ 1.6쪽/초, 늘리면 개당 약 +1.0~1.2쪽/초(1→1.64, 3→4.01, 4→4.82, 5→5.72). CPU 워커는 개당 약 0.4쪽/초이고 8개 넘어 늘려도 3.5쪽/초에서 멈추며 **코어를 최대 61개** 먹는다(다른 서비스에 부담).
- **GPU 워커 1개 ≈ 2.1~2.5 GB**(CUDA 문맥 + 소형 모델 + 활성값). GPU1 의 남는 8.4 GB 에는 3개가 안전, 4개면 여유 1.2 GB.
- **VLM 몫 0.09 는 너무 빠듯**: 서버 시작 검사는 통과하지만(남는 몫 ≥ 0.09 × 79.25 GiB) 실행 중 최대 사용이 81,079 MiB 까지 가 GPU0 여유가 0.8 GB 로 줄었다([추정] 큰 쪽 이미지의 비전 인코더 활성값 — 원인은 확인하지 않음). 0.06 이면 서버 최대 약 5.7 GB.
- **워커 안 vLLM(서버 없이)은 9GB 상태에서 불가**: MinerU 파이썬 API 에는 워커 안 엔진의 메모리 몫을 정하는 설정이 없고 기본값 0.1(7.93 GiB)을 요구 → 소형 모델이 먼저 올라가 남는 몫 7.25 GiB < 7.93 GiB 로 vLLM 이 거부(㉠ 로그 「Free memory … less than desired GPU memory utilization」). → **standard 는 반드시 「VLM 서버 1 + 워커 N」 구성**.
- 다른 VLM 엔진: lmdeploy 는 Linux 에서 mineru 가 의존으로 두지 않고(윈도용), llama.cpp 는 개인 계정 GGUF·표기 없음이라 받지 않았다 → **비교 가능한 엔진은 vllm 하나**(㉡ `pyproject` extra, 조사 문서 §10).

### 6.3 standard 의 「txt 인데 모델 글자」 (㉠)

137쪽 한 벌 기준(워커 로그 진행 막대 합, 상한값): 레이아웃 약 204~234회(쪽 수 × 최대 2), OCR 검출 1,147~1,961 조각, **OCR 인식 42~76 조각**, 수식 인식 96건, VLM 요청 89~134건.

| 블록 유형 | 텍스트층 밖 글자 / 출력 글자 (std_w1_smallcpu) | 무엇 |
|---|---|---|
| equation | 3,437 / 3,599 (95%) | 수식 LaTeX(`\`, `{}`, `\mathrm` …) — 수식 인식이 텍스트층 글자를 LaTeX 로 바꿈 |
| text | 2,696 / 15,729 (KCI 수식 논문 1편) | 행내 수식 LaTeX |
| index(목차) | 840 / 6,517 (교재) | 「…」 828자(점선 지시선을 말줄임표로 정규화) + **한글 몇 자(별·빨·톰·뱅·베·혼·펀·팜·굵 등)** — 텍스트층에 없는 글자 = OCR 로 채워진 글자 |
| table·chart·header·footer | 수십 자 | 표·차트 숫자, 머리말 한자(日) 등 |

- 전체 비율 **6.3%**(flash 0.01%). 「OCR 결과 글자는 걷어냄」은 이 대조(텍스트층에 없는 글자)로 구현 가능함을 확인 — 단 수식 LaTeX 처럼 **글자가 아니라 표기법**인 것과 OCR 로 들어온 한글을 가르는 규칙이 필요(pdf2md 계약에서 정할 일, 설계 범위).
- MinerU 정규화가 **경고만 남기고 텍스트 블록을 버림**: 137쪽에 18개(쪽 10개에서, `PDF text block normalization: dropped=N`). flash 는 0. 버린 블록 수를 manifest 에 남기고, 버린 자리의 텍스트층 글자는 기하 재추출과 대조로 되살릴지 정해야 한다(v1 REPORT 「정규화가 블록 210개를 말없이 버림」과 같은 현상).

### 6.4 스레드 상한·큰 PDF (㉠)

| 설정 | 무엇 | 쪽 | 쪽/초 | 최대 RSS | 최대 스레드 | CPU 평균 | GPU1 최대(워커 몫) |
|---|---|---|---|---|---|---|---|
| std3_w2_cpu_nocap | CPU 워커 2, **스레드 상한 없음**(MinerU·torch 기본) | 137 | 1.20 | 14.5 GB | **731** | **31.5코어** | — |
| std3_w2_cpu_t4 | CPU 워커 2, 스레드 4 | 137 | 0.84 | 14.5 GB | 192 | 3.9코어 | — |
| std3_big120_win64 | 교재 앞 120쪽, GPU1 워커 1, 처리 창 64 | 120 | 1.96 | 9.8 GB | 142 | 1.1코어 | 74,573 MiB(약 2.1 GB) |
| std3_big120_win16 | 같은 120쪽, 처리 창 16 | 120 | 1.87 | 7.8 GB | 142 | 1.1코어 | 73,999 MiB(약 1.5 GB) |
| std3_big120_chunk30_w4 | 같은 120쪽을 30쪽씩 4작업, GPU1 워커 4 | 120 | **4.78** | 17.3 GB | 255 | 1.8코어 | 78,726 MiB |

- **스레드 상한은 꼭 둔다**(v1 「호출마다 805 스레드」 재현): 상한이 없으면 CPU 워커 2개가 스레드 731개·평균 31코어를 써서 1.20쪽/초, 상한 4 면 192개·3.9코어로 0.84쪽/초 — **코어당 효율 약 5.7배**. 4.0.11 에는 torch CPU 스레드를 묶는 MinerU 설정이 없어(4.0.12 에서 추가) 워커가 `torch.set_num_threads` 와 `OMP/MKL/OPENBLAS/RAYON_NUM_THREADS`·`MINERU_INTRA_OP_NUM_THREADS` 를 직접 준다(`worker.py`).
- **큰 PDF**: standard 의 처리 창을 64 → 16 으로 줄이면 워커 GPU 몫 약 0.6 GB·RSS 약 2 GB 가 줄고 속도는 5% 느려짐. 큰 교재는 **쪽 범위(예 30쪽)로 나눠 여러 워커에** 주면 한 권도 병렬이 되고(4.78쪽/초), 쪽 번호는 원본 그대로 남는다(`page_idx` 일치). flash 는 나눌 필요 없음(§6.1).
- `MINERU_VIRTUAL_VRAM_SIZE` 는 4.0.11 에서 소형 모델 배치에 영향이 없다(배치 상수 고정 — `backend/analysis/pdf/constants.py`). VLM 기본 몫 계산에만 쓰인다 → 손잡이로 쓰지 않음.

### 6.5 멈춤·실패

- 34개 설정·작업 1,496개에서 **제한 시간 초과(멈춤) 0, 워커 죽음 0, 재시작 0**. 유일한 실패는 워커 안 vLLM 기동 실패(§6.2, 설정 문제 — 의도한 측정).
- 워커 잠금 충돌(v1 J5)은 이번 구성(api-server 를 쓰지 않고 파이썬 파서 직접)에선 생기지 않는다. 쓰기 자리는 워커마다 다른 파일.

## 7. 이 기계 추천 설정

| 항목 | 지금(GPU 마다 약 8.4 GB 남음) | GPU 를 비운 경우 [추정] |
|---|---|---|
| 판 | 4.0.11 고정(지금 lock) → **10-25 이후 4.0.12 + docvortex 0.5.16 으로 다시 고정하고 같은 측정 반복**([1]) | 같음 |
| 등급 | **flash 로 전량 바로 가능**(KCI 66.1만 쪽 ≈ 45~50분). standard 는 파일럿 비교 뒤([2]) | standard 기본 후보 |
| OCR 방식 | `txt` 명시(auto 금지), `image_analysis=False` | 같음 |
| flash 병렬 | 파일 하나 = 작업 하나, 워커 **48~64개**, 워커당 스레드 1(`OMP/MKL/OPENBLAS/RAYON_NUM_THREADS=1`, `torch.set_num_threads(1)`), RSS 워커당 약 0.8 GB(큰 교재 2.4 GB) → 64개 ≈ 50 GB | 같음 |
| VLM(standard) | `mineru-kit vlm-server --engine vllm`, GPU0, **`--gpu-memory-utilization 0.06`**, `--max-num-seqs 64`, 모델은 로컬 경로(커밋 고정), 127.0.0.1 | GPU 마다 서버 1개, 몫 **0.15~0.25**(조사 문서 §4.3 의 0.25 는 이번 측정상 과함 — VLM 은 동시 20요청에도 여유) |
| standard 워커 | **GPU1 에 3개**(안전, ≈ 4쪽/초) — 여유 1 GB 를 감수하면 GPU1 4 + GPU0 1(5.7쪽/초). CPU 워커는 섞지 않음(느리고 코어 과소비) | GPU 마다 워커 8~12개(워커당 ≈ 2.5 GB, 개당 +1~1.2쪽/초) → 2장 합 **약 15~20쪽/초**(v1 20.1쪽/초와 같은 범위) → KCI 전량 ≈ 9~12시간 |
| 워커 스레드 | 워커당 4(GPU 워커는 CPU 를 2~3코어만 씀) | 112 ÷ 워커 수, 상한 4 |
| VLM 동시 요청 | MinerU 기본(워커당 100) 그대로 — 바꿔도 차이 없음 | 같음, 서버 쪽 `--max-num-seqs` 로 묶음 |
| 큰 PDF | flash: 나누지 않음. standard: 처리 창 **16~32**(GPU 몫 절약), 300쪽 넘는 교재는 **30~50쪽 범위로 나눠** 여러 워커에 | 처리 창 64(기본), 나누기는 같음 |
| 파일당 제한 | 60초 + 쪽당 2초(이번 최대 쪽당 약 1.6초 — standard CPU 워커) | 같음 |
| 오프라인 | `containers/extract-gpu/mineru.env` + 네트워크 없는 이름공간(`run_offline.sh` 방식) | 같음 |
| 실행 중 빌드 금지 | `VLLM_USE_FLASHINFER_SAMPLER=0`, 캐시는 저장소 안(`envs/cache`) | 같음 |

## 8. 남은 위험

1. **4.0.11 은 레이아웃 분류 문턱이 빠진 판**(4.0.12 에서 「복구」)일 수 있다 — 이번 standard 블록 분류 수치는 4.0.12 에서 달라질 수 있다. 파일럿은 4.0.12 로 하길 권함.
2. **GPU 여유가 1 GB 안팎**인 구성은 다른 vLLM 서비스가 순간 메모리를 더 잡으면 **우리 쪽**이 메모리 부족으로 죽는다(그 서비스는 시작 때 메모리를 미리 잡아 두므로 우리가 그쪽을 죽일 가능성은 낮지만 0 은 아님). 안전 구성(GPU1 워커 3 + VLM 0.06)을 기본으로.
3. 소형 모델 묶음 안의 PaddlePaddle 원 모델들의 **개별 라이선스 원문이 묶음에 없다**(카드에 Apache-2.0 한 줄). P11 배포 묶음 전에 원 모델 저장소 표기를 확인해야 한다.
4. `mineru-llama-cpp`·`cuda-toolkit` 등 **라이선스 표기 없는 의존 8개**가 함께 깔린다(쓰지 않거나 간접). 배포 번들에 넣을지 판단 필요.
5. 처리량은 **137~3,424쪽 소표본**이고 같은 시각 다른 사용자의 CPU 부하(평균 약 40)가 섞였다 — 파일럿에서 다시 잰다. GPU 를 비운 경우의 값은 측정이 아니라 추정.
6. standard 의 OCR·수식 글자를 걷어내는 규칙(수식 LaTeX 는 남기고 OCR 한글은 버리는 식의 구분)이 아직 계약에 없다.
7. 정규화가 말없이 버리는 블록(137쪽에 18개)의 글자 유실.
8. vLLM 0.28 은 mineru 의 `<0.29` 상한 때문에 최신(0.32)보다 4판 뒤다. 보안 수정이 필요해지면 MinerU 상한이 풀릴 때까지 묶인다.

## 9. 사람이 정할 것

```
── 사람이 정할 것 [1] ──
  변수      : 「파일럿과 본실행에 쓸 MinerU 판」 (containers/extract-gpu 의 고정 판)
  지금 값   : 4.0.11 (2주 규칙 때문에 최신 4.0.12 의 직전 판)
  후보      : ① 4.0.11 그대로 파일럿
              ② 10-25(4.0.12 가 2주 되는 날) 이후 4.0.12 + docvortex 0.5.16 으로 다시 고정하고 이 측정을 한 번 더 돌린 뒤 파일럿
              ③ 2주 규칙을 이번만 예외로 두고 지금 4.0.12
  선행 연구 : 저장소 안 — v1 은 4.0.12 를 씀(조사 문서 §2), 4.0.12 릴리스 노트의 한국어 관련 수정 2개(CJK 경계 문장부호·공백, 레이아웃 분류 문턱)
              저장소 밖 — 없음
  영향      : 파일럿 품질 수치의 대표성, 일정(이틀)
  추천      : ② — 이틀 기다리면 규칙을 지키면서 한국어 띄어쓰기·레이아웃 수정이 든 판으로 파일럿을 할 수 있고, 다시 고정·측정은 스크립트로 바로 됨
  되돌리기  : 가능 — lock 파일만 바꾸면 됨

── 사람이 정할 것 [2] ──
  변수      : 「PDF 변환 기본 등급」 (조사 문서 [1] 과 같은 결정 — 이번 실측으로 숫자가 생김)
  지금 값   : 정하지 않음
  후보      : ① flash — 지금 바로 전량(KCI 약 45~50분, GPU 0, OCR 0). 참고문헌을 본문으로 분류하고 그림·수식을 과다 판정
              ② standard — 참고문헌·쪽 번호·제목 분류가 나음. 지금 상태로 KCI 약 46시간, GPU 를 비우면 약 9~12시간. OCR·수식 글자를 걷어내는 규칙이 꼭 필요
              ③ 파일럿에서 둘 다 재고 정함
  선행 연구 : 저장소 안 — 이 문서 §6.1(블록 분류 차이)·§6.2(처리량), 조사 문서 §3
              저장소 밖 — 없음(텍스트층 한국어에서 등급 비교 자료 없음)
  영향      : 일정, 쪽 역할(머리말·참고문헌) 제거 품질, 「OCR 하지 않음」 규칙을 지키는 방식
  추천      : ③ — 파일럿 50편을 두 등급으로 재고, flash 의 참고문헌 분류 손실이 prep 에서 메워지면 flash 기본(GPU·OCR 위험 0)
  되돌리기  : 가능 — 원본은 그대로, 다시 돌리면 됨
```

## 10. 다시 돌리는 법

```
# 1) 환경(네트워크 필요): lock 그대로 설치하고 판·GPU 확인
scripts/research/2026-10-23_mineru_setup/setup_env.sh
# 2) 가중치(네트워크 필요): 커밋 고정으로 받고 lock 에 sha256 기록 / 대조만
envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/download_weights.py [--verify]
# 3) 실측(네트워크 없는 이름공간): 설정 하나 / 묶음
scripts/research/2026-10-23_mineru_setup/run_offline.sh <이름> '<설정 JSON>'
scripts/research/2026-10-23_mineru_setup/sweep.sh scripts/research/2026-10-23_mineru_setup/sweep_standard2.txt
# 4) 표
envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/report_tables.py
```

## 11. 파일

| 자리 | 내용 | git |
|---|---|---|
| `containers/extract-gpu/pyproject.toml`·`.python-version`·`uv.lock`·`requirements.lock.txt` | 판본 선언·lock(해시) | 대상 |
| `containers/extract-gpu/mineru-weights.lock.json` | 가중치 저장소·커밋·파일 sha256·크기·라이선스 표기 | 대상 |
| `containers/extract-gpu/mineru.env` | 오프라인·통계 끔·주소·JIT 금지 환경 변수 | 대상 |
| `docs/licenses/extract-gpu/` | MinerU·docvortex(+이미지 코드)·mineru-vl-utils 라이선스 원문, 257개 표기 목록 `THIRD_PARTY.tsv` | 대상 |
| `scripts/research/2026-10-23_mineru_setup/` | `setup_env.sh`·`download_weights.py`·`bench.py`·`worker.py`·`run_offline.sh`·`sweep.sh`·`sweep_*.txt`·`samples.json`·`inspect_extra.py`·`license_survey.py`·`report_tables.py` | 대상 |
| `envs/extract-gpu/`·`envs/_python/`·`envs/cache/`·`envs/mineru-home/`·`envs/hf-home/`·`envs/tmp/` | 가상환경·파이썬·실행 캐시 | 무시(최상위 화이트리스트 밖) |
| `models/mineru/` | 가중치 3.1 GB | 무시 |
| `work/research/2026-10-23_mineru_setup/runs/<설정>/` | 설정별 `summary.json`·`results.jsonl`·`middle/*.json`(변환 결과)·`logs/` | 무시 |
| `work/research/2026-10-23_mineru_setup/tables.md` | 34개 설정 전체 표 | 무시 |

## 출처 (2026-10-23 조회)

- PyPI JSON: https://pypi.org/pypi/mineru/json , /docvortex/json , /mineru-vl-utils/json , /vllm/json , /torch/json , https://pypi.org/pypi/mineru/4.0.11/json
- GitHub 릴리스: https://github.com/opendatalab/MinerU/releases/tag/mineru-4.0.11-released , https://github.com/opendatalab/MinerU/releases/tag/mineru-4.0.12-released
- HF API: https://huggingface.co/api/models/opendatalab/MinerU-4_models_torch/commits/main , https://huggingface.co/api/models/opendatalab/MinerU2.5-Pro-2605-1.2B/commits/main
- python-build-standalone 목록: `uv python list 3.12 --all-versions --only-downloads`
- 설치된 소스: `mineru/model/registry.py`·`model/download.py`·`config.py`·`model/vlm/runtime.py`·`model/vlm/engine_utils.py`·`kit/vlm_server/vllm_server.py`·`backend/analysis/pdf/window.py`·`constants.py`, vLLM `v1/worker/utils.py`(`request_memory`)

---

## 12. 4.0.12 재고정 (2026-10-24)

> 사람 결정 D2-0216 ①: 위 §0~§11 은 4.0.11 기준 박제이고, 이 절이 그 뒤의 정정이다. 「공개 2주 미만 판 금지」 규칙의 **사람 예외는 mineru 4.0.12 하나뿐**(네트워크 내려받기 범위 = mineru 4.0.12·그 의존성·모델 가중치). 확인 수준: ㉠ 이 기계에서 잰 것 · ㉡ 원문(PyPI·GitHub·HF·설치된 소스)에서 읽은 것.

### 12.1 4.0.11 → 4.0.12 에서 바뀐 것 (㉡)

출처: https://github.com/opendatalab/MinerU/releases/tag/mineru-4.0.12-released (게시 2026-10-11 02:21 UTC), https://github.com/opendatalab/MinerU/releases/tag/mineru-4.0.11-released , GitHub API 응답을 **2026-10-24 13:33 UTC** 에 조회. PyPI https://pypi.org/pypi/mineru/4.0.12/json (업로드 2026-10-11 02:24 UTC).

- 새 기능: 자체 서버/라우터의 `/v1/tasks`·`/v1/file_parse`, 업로드 재사용(SHA-256 사전 확인) — **우리는 쓰지 않음**(파이썬 `MinerUParser`·`mineru-kit vlm-server` 만 사용).
- 개선: 라우터 부하 분산, 자원 보존 24시간 기본(`MINERU_API_RETENTION_SECONDS`, API 서버 내부 정리 — 원격 아님), 엔진 사망 감지(503 `engine_dead`), **torch CPU 스레드 상한 반영**, Swagger/ReDoc 로컬 자원.
- 수정(우리에게 중요): **PDF 텍스트층 CJK 경계 문장부호·생성 공백 처리 수정**, **PP-DocLayoutV2 분류 문턱 복구**(모델 설정의 `class_thresholds` 사용 — 우리가 고정한 가중치 `config.json` 에 25개 값 있음 ㉠), Office 표 하이퍼링크.
- 의존: docvortex 하한 0.5.12 → **0.5.16**, **fastapi-offline ≥1.7.7 신규**.
- 코드 차이 ㉠: 4.0.11 휠을 받아(sha256 `1d4370f8…8a8a`) 설치된 4.0.12 와 `diff -r` — 달라진 항목 22개(바뀐 파일 17 + 새 파일 5: 라우터 tasks.py·runtime/cpu_threads.py·vlm/errors.py·parser/task_api.py·utils/retention.py — PDF 네이티브 텍스트·레이아웃 3종·라우터·VLM 런타임·실행 포함).

### 12.2 판 변화 (㉠ `uv.lock` 대조 — 간접 의존 258개 중 바뀐 것은 이 표가 전부)

| 패키지 | 이전 | 이후 | 업로드(UTC, ㉡ lock) | 까닭 |
|---|---|---|---|---|
| mineru[full] | 4.0.11 | **4.0.12** | 2026-10-11 02:24 | 사람 결정 |
| docvortex | 0.5.12 | **0.5.16** | 2026-10-10 20:13 | 4.0.12 의 하한(`>=0.5.16,<1`) — 하한이라 더 내릴 수 없음 |
| fastapi-offline | (없음) | **1.7.7** | 2026-06-19 20:43 | 4.0.12 신규 의존(`>=1.7.7,<2`) |
| filelock | 4.0.12 | **3.32.7** | — | docvortex 0.5.16 이 `filelock<4` 를 요구해 내려감(버전 번호 체계 우연 일치, mineru 와 무관) |
| mineru-vl-utils | 2.0.5 | 2.0.5 | 2026-09-19 | 4.0.12 도 하한 `>=2.0.5` — 올리지 않음 |
| vllm · torch · transformers · CPython | 0.28.0 · 2.13.0+cu130 · 5.19.0 · 3.12.14 | 그대로 | | |

- lock 선언 변경: `exclude-newer` 2026-10-09 → **2026-10-12**(4.0.12 를 허용하려면 10-11 02:24 를 지나야 함). uv 가 이미 잠긴 판을 유지하므로 위 4개 외 판은 그대로(㉠ `uv.lock` 258개, `requirements.lock.txt` 해시 552개 — 앞뒤 대조에서 달라진 `==` 줄이 위 4개뿐).
- 재설치: `setup_env.sh`(기존 `envs/extract-gpu/`, lock 그대로) → 판·GPU 확인 OK(torch 2.13.0+cu130, A100 80GB ×2, `want` 표는 4.0.12·0.5.16 으로 갱신).

### 12.3 모델 가중치: **같음** (㉠㉡)

- 4.0.12 의 `model/registry.py` 는 4.0.11 과 같은 저장소 이름(`MinerU-4_models_torch`, `MinerU2.5-Pro-2605-1.2B`)을 쓰고 고정 revision 을 요구하지 않는다(파일이 diff 에 없음 ㉠).
- HF API(2026-10-24 조회) 최신 커밋 = lock 의 커밋: `MinerU-4_models_torch@2b3afb86…`(2026-09-10), `MinerU2.5-Pro-2605-1.2B@08aaea84…`(2026-10-08). 새 커밋 없음.
- `download_weights.py --verify`: 두 묶음 모두 OK(14·13파일, sha256 lock 과 일치). **내려받기·lock 수정 없음.**

### 12.4 끈 값·원격 점검 (설치된 4.0.12 소스 grep, ㉠)

- 새 환경 변수: `MINERU_API_RETENTION_SECONDS` 하나(자체 API 서버 보존 기간 — 원격 아님, 우리는 API 서버를 쓰지 않음). **`mineru.env` 에 더한 값 없음**(머리 주석의 판 번호만 4.0.12 로).
- 새 원격 기본 주소: 없음. 추가된 URL 문자열은 ReDoc 로고 CDN 을 **지우는** 치환 하나뿐(fastapi-offline 이 로컬 자원 제공).
- 새 통계 수집: 없음. doclib 의 telemetry 코드는 4.0.11 과 바이트 동일(diff 에 없음) — 여전히 `mineru` CLI 를 쓰지 않음. docvortex 0.5.12→0.5.16 도 네트워크·환경 변수 관련 추가 줄 없음.
- 기존 끈 값 유지: `MINERU_MODEL_SOURCE=local`, `HF_HUB_OFFLINE=1`, `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1`, `GRADIO_ANALYTICS_ENABLED=False` 등.
- **망 없는 이름공간(`run_offline.sh`) 확인 실행** ㉠(소표본 137쪽, 이전과 같은 표본):

| 설정 | 쪽 | 실패 | page_idx | 쪽/초 | 텍스트층 밖 글자 | 정규화 버림 블록 | 4.0.11 때(같은 표본) |
|---|---|---|---|---|---|---|---|
| flash, 워커 4(CPU) | 137/137 | 0 | 정확 | 13.3 | 0.0001 | 0 | 워커 6개 21.1쪽/초, 0.0001, 0 |
| standard, 워커 2(GPU1)+VLM(GPU0, 0.06) | 137/137 | 0 | 정확 | 2.34 | 0.0642 | 18 | 2.40쪽/초(워커 2, 10쪽 묶음), 0.0634, 18 |

  로그에서 `huggingface.co`·`mineru.net`·이름 풀이 실패 흔적 0건. 쪽/초는 워커 수가 달라 비교용이 아니다(품질 차이는 파일럿에서 본다). 실행 뒤 GPU 메모리 0 MiB, 남은 프로세스 없음.
- 위 이름 `v4012_flash`·`v4012_std` 의 산출은 `work/research/2026-10-23_mineru_setup/runs/` (git 제외).

### 12.5 공개 2주 미만 의존성 (㉠ lock 의 파일 업로드 시각, 기준 2026-10-24 → 2026-10-10 이후)

| 패키지 | 판 | 업로드(UTC) | 2주 채우는 시각 | 직전 판으로 내릴 수 있나 |
|---|---|---|---|---|
| mineru | 4.0.12 | 2026-10-11 02:24 | 2026-10-25 02:24 | 해당 없음 — 이것이 사람 예외 대상(내리면 4.0.11 = 결정 반대) |
| docvortex | 0.5.16 | 2026-10-10 20:13 | 2026-10-24 20:13(오늘 저녁) | **내릴 수 없음** — mineru 4.0.12 의 요구가 `docvortex>=0.5.16` 이고 0.5.16 이 그 하한(0.5.17 은 없고 그 다음이 0.5.18) |

- 이 두 개 말고는 lock 258개 모두 2026-10-09 이전 업로드(가장 늦은 간접 의존: gradio 6.30.0 10-08 22:24, pydantic 2.14.0 10-08 14:34, pydantic-core 2.50.0, nvidia-cudnn-frontend 1.31.0 10-08 18:06 — 모두 16일 안팎). 따라서 **내리는 결정이 필요한 패키지는 없음**(docvortex 는 내릴 수 없음, 예외 없이는 mineru 4.0.12 를 쓸 수 없다는 뜻이므로 사람 예외가 docvortex 0.5.16 까지 사실상 포함한다 — 사람에게 알림 필요).

### 12.6 알아둘 것 (라이선스)

- **docvortex 0.5.16 은 배포판에서 동봉 이미지 코드 라이선스 원문 3개(`LICENSE-OPENCV`·`LICENSE-CAROTENE`·README)를 뺐다**(0.5.12 에는 `dist-info/licenses/licenses/image/` 에 있었음 ㉠; 0.5.16 휠·sdist 모두 `LICENSE.md` 하나뿐). 메타데이터 라이선스 표기는 여전히 `MIT AND Apache-2.0 AND BSD-3-Clause`이고, 소스(`docs/opencv-removal.md`, `image_numeric.rs`)에는 OpenCV/Carotene 규칙을 참고한 구현이 남아 있다. 즉 **조건 자체는 같지만 고지 파일이 배포판에서 빠진 것** — 0.5.12 에서 받아 둔 원문(`docs/licenses/extract-gpu/docvortex-0.5.12_image_*`)을 사람용 사본으로 유지한다.
- mineru 4.0.12 `LICENSE.md` 와 docvortex 0.5.16 `LICENSE.md` 는 이전 판과 **바이트 동일**(sha256 `2d9aeb5d…`, `ff54576f…` ㉠) → 추가 조건 3개 변화 없음.
- pdf2md 의 시작 전 검사 `env.engine_license` 는 판별 원문 목록이 없으면 막는다(처음 돌렸을 때 실제로 막힘) → `tools/pdf2md/LICENSES/` 에 새 판 사본·`INDEX.tsv` 행을 더했다(README 절차대로, 코드 `src` 변경 없음). 사람용 사본·`THIRD_PARTY.tsv` 도 갱신(258개).

### 12.7 확인 (㉠)

`uv run --offline --frozen pmodel run pilot_pdf --run kci --sample files:50 --precheck-only` → 엔진 판 4.0.12 로 **통과**(위 라이선스 목록 갱신 뒤). 동결 v4 해시(`work/team/freeze_pdf2md_v4.sha`) 불일치 0.

### 12.8 다시 돌리는 법 (판만 바뀜)

§10 그대로: `setup_env.sh` → `download_weights.py --verify` → `run_offline.sh`. `pyproject.toml` 의 판 두 줄과 `exclude-newer` 만 이 절 값이다.
