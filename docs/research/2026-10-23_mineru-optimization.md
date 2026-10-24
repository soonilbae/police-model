# MinerU 최적화 조사 — pdf2md 설계용 (2026-10-23 조사)
> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 조사 범위: MinerU 로 텍스트층 PDF 를 Markdown 으로 바꿀 때의 판본·등급·처리량·오류·쪽 정보·텍스트층 판정·라이선스, 그리고 대안. **OCR 은 쓰지 않는다(D2-0022)** 는 전제를 둔다.
- 확인 수준 표기: **㉠ 내가 잰 것**(이 기계·저장소에서 직접 센 값) · **㉡ 원문에서 읽은 것**(소스 코드·릴리스 노트·API 응답 원문) · **㉢ 남에게 들은 것**(블로그·검색 요약·업체 주장. 옮기지 않고 「직접 확인」으로 둔다).
- 읽은 소스: `mineru-4.0.12-py3-none-any.whl`(sha256 `a3ff8582…6eab`), `docvortex-0.6.0-cp311-abi3-manylinux_2_28_x86_64.whl`(sha256 `cbf53704…d804`), `mineru_vl_utils-2.0.7`(sha256 `3bf184c3…db7`). 내려받기만 하고 **설치·실행하지 않았다**(git 제외 작업 영역 `work/research/` 에 풀어서 읽음).

---

## 0. 우리 계획을 바꿔야 할 것 (맨 위)

| # | 발견 | 바꿔야 할 곳 | 확인 수준 |
|---|---|---|---|
| 1 | **MinerU 의 「텍스트층 방식(txt)」도 OCR 을 한다.** basic·standard 등급의 txt 모드는 ① 텍스트층 글자가 모자란 조각(빈 칸·글자 수 대비 너비가 넓은 조각) ② 사용자 영역 문자(PUA)가 몰린 조각 ③ 쪽당 글자가 65,535 를 넘는 쪽을 **OCR 인식으로 채운다**(후처리 OCR). 직인(도장) 영역도 별도 OCR 한다. 끄는 설정이 없다. 출력(middle JSON)에는 어느 글자가 OCR 로 들어왔는지 표시가 남지 않는다. 게다가 4.0 의 OCR 인식 모델(PP-OCRv6 small, 중국어 계열)은 **한국어 지원이 확인되지 않는다**(2차 출처는 「미지원」). | 설계 §4 pdf2md 「MinerU 는 txt 로 돌리고 OCR 은 쓰지 않음」 문장이 사실과 다름. **병합 규칙에 「텍스트층에 없는 글자 제거」를 넣거나, OCR 이 전혀 없는 flash 등급을 쓰는 것** 중 사람 결정 필요(아래 [2]) | ㉡ 소스 `backend/analysis/pdf/text/native.py`·`content.py`·`ocr.py` |
| 2 | **v1 은 txt 를 강제하지 않았다.** v1 의 호출(`MinerUApiParser(api_url, tier)`)은 OCR 방식 필드를 빼서 서버 기본값 `auto` 로 돌았다. auto 는 MinerU 가 문서 단위(최대 10쪽 표본)로 판정해 `ocr` 이 나오면 **전체 OCR** 로 처리한다. v1 표본 60건은 모두 `parse_mode: txt` 로 나왔지만, 규칙으로 보장된 것이 아니다. | pdf2md 는 `ocr_mode="txt"` 를 **명시**한다(설계 범위 안의 결정). auto 금지 | ㉡ `parser/api_client.py`, ㉠ v1 표본 60건 집계 |
| 3 | **판본 체계가 바뀌었다.** 설계 문서의 `parse_method txt`·`middle.json page_idx`·「pipeline/vlm 백엔드」는 2.x 용어다. v1 은 **4.0.12**(2026-10-11)를 썼고, 4.0 에서는 백엔드 대신 **등급 4개(flash/basic/standard/advanced)**, 옵션 이름은 `ocr_mode`(`--ocr-mode`), 출력은 `docvortex.middle` 2.0 스키마다. **수식·표 인식 켜고 끄기 옵션은 4.0 에서 없어졌다.** | 설계 §4·§6.7 의 용어를 4.0 기준으로 바꿈(쪽 번호 키 `page_idx` 는 그대로 있음) | ㉡ 릴리스 노트·이전 안내·소스 |
| 4 | **GPU 가 9GB 만 남는 지금 상태로는 standard 등급을 여러 워커로 못 돌린다.** VLM 서버의 기본 메모리 몫은 80GB 카드에서 0.1(8GB)이고, 남는 약 1.2GB 로는 워커마다 올리는 소형 모델(레이아웃·OCR·수식·표)을 담을 수 없다. 반면 **flash 등급 + txt 는 추론 모델도 GPU 도 쓰지 않는다**(CPU 112코어로 병렬). | 일정·예산: 「GPU 를 비운 창에서 standard」 vs 「지금 flash」 선택 필요(아래 [1]·[4]) | ㉠ nvidia-smi, ㉡ `model/vlm/engine_utils.py` |
| 5 | **라이선스(Q2-015)는 사실 확인이 끝났다.** 4.0.12 = 「MinerU Open Source License」(Apache-2.0 + 추가 조건 3개). 2.x(2.7.6 까지)와 3.0.0 은 **AGPL-3.0**. 모델 가중치(VLM·소형 모델 묶음)는 Hugging Face 표기 Apache-2.0. **2.x 로 내려가면 안 된다.** | Q2-015 를 닫을 재료(아래 [3]) | ㉡ wheel 의 `LICENSE.md` 원문, PyPI 메타, HF API |
| 6 | **공급망 위험 3가지**: ① `docvortex` 가 `>=0.5.16,<1` 범위로만 묶여 있어 오늘 새로 깔면 어제(2026-10-22) 나온 0.6.0 이 들어온다(4.0.12 보다 나중 판) ② VLM 기본 엔진이 llama.cpp 이고 그 가중치(GGUF)는 **개인 계정 저장소**(`jinzhenj/…-GGUF`)에서 받는다 ③ VLM 가중치 저장소가 2026-10-08 에 갱신됐다(같은 이름, 다른 내용 가능). 또 `mineru` 명령 계열(doclib)에는 **기본 켜짐 원격 사용 통계 전송**(동의 상태 「미설정」이어도 전송, 소스 주석 「prerelease 뒤 복구」)이 있고, API 클라이언트는 주소를 안 주면 **클라우드(mineru.net)** 가 기본값이다. | 잠금 파일에 docvortex·mineru-vl-utils 정확 판본 고정, VLM 엔진은 vllm 로 명시, 가중치는 커밋 해시로 고정, `mineru-kit`/파이썬 API 만 쓰고 주소는 항상 명시(설계 범위) | ㉡ wheel METADATA, `model/registry.py`, `doclib/telemetry/*`, HF API |

---

## 1. 이 기계와 저장소의 현재 상태 (㉠)

| 항목 | 값 |
|---|---|
| GPU | A100 80GB PCIe ×2, 각 72,515 MiB 사용 중(다른 vLLM) → 남는 몫 약 9,405 MiB(≈ 9.2 GiB) |
| 드라이버 | 595.91.07 / CUDA 13.2 — v1 문서의 「드라이버 570 용 CUDA 12 고정」은 **이 기계에선 필요 없음**(v1 문서 스스로 「580 이상이면 고정 불필요」) |
| CPU·메모리 | `nproc` = 112, RAM 503 GiB |
| MinerU 설치 | **없음**(`uv pip list`·conda 환경·`~/.mineru`·HF 캐시 모두 없음). conda 의 `vllm` 환경에 vllm 0.28.0·torch 2.13.0 이 있으나 이는 운영 중인 다른 서비스용 — 같이 쓰지 않는다 |
| uv 캐시 | pymupdf·pypdfium2 색인 메타만 있음. mineru 휠 없음 |
| v1 판본·설정 | `corpus/policecorpus/docs/MINERU.md`, `scripts/mineru_serve.sh`, `policecorpus/extract.py`(읽기만). 판본 **mineru 4.0.12**(출력의 `metadata.producer.version`), 등급 standard, VLM `MinerU2.5-Pro-2605-1.2B`, vLLM 0.26.0 + torch 2.11 cu128, GPU당 VLM 서버 1개(`--gpu-memory-utilization 0.5`, 40GB 카드) + api-server 8개 × 동시 2, 앞단 라우터 |
| v1 출력 표본 | `corpus/policecorpus/data/mineru/doaj/oa/*.json` 60건(DOAJ, 813쪽): 60/60 `tier=standard`·`parse_mode=txt`. 블록 유형 수: text 4,733 · ref_text 3,470 · paragraph_title 1,307 · header 1,136 · page_number 780 · page_footnote 377 · footer 279 · table 143 · aside_text 95 · chart 85 · doc_title 61 · image 59 · equation 24. 조각(span) 단위에 점수·출처(텍스트층/OCR) 표시 **없음** |
| 대상 규모 | KCI: 요청서 「약 72만 쪽」, `docs/data/corpus-review.md` 17행 「24,844건, 66.1만 쪽」 — 둘이 다르므로 **그 파일을 직접 확인**. 교재: 24편 7,063쪽 + 2편 462쪽(`docs/data/corpus-intake-2026-10-22.md` 11·12행). 매뉴얼 1,351개(쪽수는 같은 파일 62행의 「이미지 전용 면 약 7.3%(3,949쪽)」 기록 참고 — 직접 확인) |

---

## 2. 판본: v1 판본과 최신, 계열 차이 (㉡)

| 계열 | 마지막/주요 판 (날짜) | 라이선스 | 요점 |
|---|---|---|---|
| 2.x | 2.7.6 (2026-02-06) | **AGPL-3.0** | 백엔드 `pipeline`/`vlm-*`/`hybrid-auto-engine`(2.7.0 기본), `-m auto/txt/ocr`, 수식·표 켜고 끄기, `middle.json`(`pdf_info[].page_idx`)·`content_list.json`·`model.json` |
| 3.x | 3.0.0 (2026-03-29) · 3.1.0 (2026-04-18) · 3.3 (06-11) · 3.4 (06-18) | 3.0.0 AGPL-3.0 → **3.1.0 부터 MinerU OSL** | 3.0 에서 AGPL 모델 2개·CC-BY-NC-SA 모델 1개 제거, 라우터 도입. VLM 2.5-Pro-2604 → 2605(3.3). OCR PP-OCRv6(3.4) |
| **4.0** | 4.0.0 (2026-09-16) … **4.0.12 (2026-10-11, PyPI 최신, 오늘 기준)** | MinerU OSL | 백엔드 선택을 **등급 4개**로 대체. `mineru.json` 폐기 → `$MINERU_HOME/config.yaml`. 출력 `docvortex.middle` 스키마 2.0. 옛 `/file_parse`·`/tasks` 없음(V1 API). 수식·표 스위치 없음. `language` 인자 제거(4.0.3) |

- **v1 = 4.0.12 = 최신 안정판**이다. 2.x 와 비교할 일은 없다(라이선스 때문에 후보도 아님).
- 4.0.12 이후 dev 에만 들어간 수정이 있다: 직인 OCR 이 폭 0 조각에서 죽는 문제(#5644, PR #5638, 「PyPI 최신은 여전히 4.0.12」라고 개발자가 2026-10-19 에 답함). → 다음 판(4.0.13 등)이 나오면 실패 파일만 다시 돌린다.

### 2.1 용어 대응 (설계 문서 고칠 때)

| 설계 문서(2.x 용어) | 4.0 |
|---|---|
| `parse_method txt` | `ocr_mode="txt"`(파이썬) / `--ocr-mode txt`(CLI). 결과는 `extensions.mineru.parse_mode` |
| backend `pipeline` / `vlm-*` | 없음. `tier` = flash / basic / standard / advanced (내부 effort = flash / medium / high / xhigh, `parser/tier.py`) |
| `middle.json` 의 `pdf_info[].page_idx` | `pages[].page_idx`(0부터), `pages[].blocks[]` |
| 수식 끄기 `-f false`, 표 끄기 `-t false` | **없음.** 등급으로만 바뀜 |

---

## 3. 등급별로 txt 모드에서 실제로 하는 일 (㉡ 소스 `backend/analysis/pdf/window.py`·`ocr.py`·`text/content.py`)

| 단계 | flash + txt | basic + txt | **standard + txt (v1)** | advanced + txt |
|---|---|---|---|---|
| 쪽 렌더링(200dpi, `DEFAULT_PDF_IMAGE_DPI=200`) | 그림 블록 자를 때만 | 전 쪽 | 전 쪽 | 전 쪽 |
| 레이아웃 모델(PP-DocLayoutV2, 읽기 순서 포함) | **없음**(docvortex 규칙 기반 분석) | GPU/CPU | GPU | VLM 이 레이아웃까지 |
| 본문 글자 | 텍스트층 | 텍스트층 | 텍스트층(VLM 은 본문·제목·머리말·각주·참고문헌·캡션을 **추출하지 않음** — `NOT_EXTRACT_TYPES`) | VLM 인식 섞임(v1: 「사고율→사고울」) |
| 표 | 규칙 기반 | 텍스트층 표 우선, 아니면 소형 표 모델(SLANet+·UNet) | 텍스트층 표 우선, 아니면 VLM | VLM |
| 행내 수식 인식(PP-FormulaNet+) | 없음 | 켜짐 | 켜짐(표 밖) | — |
| OCR 검출(det) | 없음 | 켜짐 | 켜짐(글자 칸 위치용) | 켜짐 |
| **후처리 OCR 인식(rec)** — 텍스트층 부족 조각 | **없음** | **있음** | **있음** | 있음 |
| 직인 OCR | 없음 | 있음 | 있음 | 없음 |
| GPU 필요 | 아니오 | 선택(ONNX 로 CPU 가능) | 예(VLM) | 예 |

- **끌 수 있는 것**: 그림 분석(`--disable-image-analysis`, advanced 에서만 의미), advanced·flash 등급 자체(`api-server --no-advanced`/`--no-flash`), 원격 사용(`--remote` 를 안 주면 꺼짐). 
- **끌 수 없는 것**: basic/standard 의 수식 인식·표 모델·OCR 검출·후처리 OCR·직인 OCR. 4.0 에 설정 키가 없다(`config.py` 전체와 환경 변수 목록을 확인).
- **품질 영향(알려진 것)**: 수식 인식이 텍스트층 글자를 LaTeX 로 바꾸며 원소 기호를 다른 것으로 바꾼 사례(#5646, basic, 4.0.12: `LiTMO2 → LiTiO2`). VLM 표가 표 머리 위 정보 줄을 잃는 사례(#5554, standard/advanced, 열림). → **우리 병합 규칙(텍스트 노드는 텍스트층과 대조)이 이 둘을 잡아야** 한다. 행내 수식 블록(`equation_inline`)은 v1 표본 60건에 228개.

### 3.1 「txt 인데 OCR」의 정확한 조건 (㉡ `text/native.py`)

- 쪽 글자 수 > 65,535 → 그 쪽 본문 조각 전부 OCR.
- 조각의 `글자 수 × 높이 < 너비 × 0.5` → 「빈 조각일 수 있음」으로 OCR.
- PUA 문자가 일정 수 이상이고 연속되거나 비율이 높으면 OCR(인식 점수가 낮으면 원래 글자로 되돌림).
- 대비 < 0.17 인 조각은 OCR 하지 않고 버림.
- 한국어 PDF 에서는 **PUA 로 매핑된 옛 한글 글꼴·특수 기호**, 글자 간격이 넓은 제목 줄이 여기 걸릴 수 있다. 인식 모델이 한국어를 못 읽으면 엉뚱한 글자가 들어간다. 건수는 파일럿에서 잰다(§12).

---

## 4. 처리량

### 4.1 측정된 값 — 조건과 함께

| 출처 | 무엇을 쟀나 | 값 | 우리 값인가 |
|---|---|---|---|
| v1 `MINERU.md`(2026-10-12) ㉡ | KCI 80건 1,987쪽, mineru 4.0.12 standard, A100 **40GB** ×2, 드라이버 570 | 라우터 기본(GPU당 워커 1) 5.1쪽/초 · 워커마다 VLM 4개 13.2쪽/초 · **GPU당 VLM 서버 1 + 워커 8×동시 2 = 20.1쪽/초**(건당 1.2초) | 가장 가깝다. 단 GPU 메모리 몫이 다르고(40GB 의 0.5 = 20GB) 표본이 작다 → 재측정 |
| `rebuild-plan.md` P1 행 ㉢ | 위 v1 값의 요약(「16~20쪽/초, 10~12.5시간」) | — | 원 출처는 위 행 |
| Datalab(Marker 업체) 공개 표 ㉢ | olmOCR-Bench, B200 1대, 업체 측정 | MinerU pipeline(GPU) 0.54쪽/초 · Marker balanced 2.9 · Marker OCR 끔(CPU) 23.7 · docling(GPU) 2.1 | **아님**: OCR 포함 혼합 문서, 영어 중심, 3.x 이전 판, 업체 측정 |
| Friendli 모델 페이지 ㉢ | MinerU2.5-Pro 파생, vLLM 0.11, GPU 미상 | 스레드 변수 1 로 2.63 → 3.60쪽/초 | 아님(전 쪽 VLM 인식 조건) |

- 산수(㉠ 계산, 입력은 위 v1 값): 72만 쪽 ÷ 20.1쪽/초 ≈ 35,800초 ≈ **9.9시간**(GPU 2장 전부 쓸 때). 66.1만 쪽이면 약 9.1시간.

### 4.2 손잡이 (㉡ 소스에서 읽은 기본값)

| 손잡이 | 기본값 | 뜻·권고 |
|---|---|---|
| `api-server --concurrency` | 1 | 워커당 동시 작업. v1 은 2 |
| api-server 프로세스 수 | — | v1 의 핵심 발견: 파싱 워커 하나가 **CPU 1코어에 묶여** 병목 → GPU당 8개 띄워야 GPU 가 찬다 |
| `vlm-server --gpu-memory-utilization` | 미지정 시 `max(round(6/VRAM,2), 0.1)` → 80GB 에서 **0.1(8GB)** | vLLM 은 카드 전체 대비 비율. 다른 vLLM 이 72GB 를 쥐고 있으면 0.11 이 상한 |
| `MINERU_VIRTUAL_VRAM_SIZE` | 자동 감지(GB 정수) | 소형 모델 배치·VLM 기본 몫 계산에 쓰임. 공유 GPU 에서는 실제 남는 양으로 낮춰 줄 수 있음 |
| `MINERU_PROCESSING_WINDOW_SIZE` | 64쪽 | 렌더→추론을 이 쪽 수씩. 큰 교재의 메모리 상한 손잡이 |
| `MINERU_PDF_RENDER_THREADS` / `MINERU_PDF_RENDER_TIMEOUT` | 3 / 300초 | 렌더 스레드·창 하나 렌더 제한 |
| `MINERU_CPU_NUM_THREADS`(또는 `OMP_NUM_THREADS`) | 8 (실효 CPU 수로 제한) | torch CPU 연산 스레드. 워커 수 × 이 값 ≤ 112 로 |
| `MINERU_INTRA_OP_NUM_THREADS` / `INTER` | 4 / 1 | ONNX 세션 스레드 |
| `MINERU_DEVICE_MODE` | 자동 | `cpu` 로 소형 모델을 CPU 에 |
| `MINERU_MODEL_SMALL_BACKEND` / `MINERU_MODEL_VLM_ENGINE` | auto / auto(llama.cpp) | torch·onnx / **vllm 로 명시** |
| `api-server --allow-local-source` | 끔 | 같은 기계면 업로드 대신 경로로 읽게 해 복사를 줄임 |
| `--retention-seconds` | 24시간(4.0.12) | v1 은 600초. 결과를 받자마자 지우게 짧게 |
| 렌더 DPI | 200(docvortex 상수) | **바꾸지 않는다**: 설정 키가 없고 레이아웃 모델 입력과 묶여 있음 |
| 쪽 범위 `page_range="1-200"` | 전체 | 쪽 번호(`page_idx`)는 원본 기준으로 남음(이전 안내 원문) → 큰 PDF 를 나눠도 쪽 정보가 깨지지 않음 |

### 4.3 GPU 메모리 두 경우

- **남는 약 9GB(지금)**: VLM 8GB + 워커 N개의 CUDA 문맥·소형 모델이 들어가지 않는다(㉡ 기본 몫 계산, ㉢ 워커당 메모리는 v1 구성에서 거꾸로 추정한 값이라 재측정). 할 수 있는 것: ① **flash + txt**(GPU 0, 112코어 병렬) ② basic + ONNX 를 CPU 로(`MINERU_DEVICE_MODE=cpu`, `small_backend=onnx`) ③ GPU 하나에 VLM 만 0.1 로 띄우고 소형 모델은 CPU — 셋 다 속도는 미측정. 다른 vLLM 이 쓰는 메모리를 건드릴 위험도 함께 본다.
- **GPU 를 비운 경우**: v1 구성(GPU당 VLM 1 + 워커 8×2)을 그대로 올리면 된다. 80GB 카드라 VLM 몫은 0.25(20GB, v1 과 같은 절대량)부터 시작해 워커를 8 → 12 → 16 으로 늘려 본다.

---

## 5. 오류 줄이기 — 알려진 이슈 (㉡ GitHub API 로 2026-10-23 조회)

| 이슈 | 판·등급 | 증상 | 상태·대처 |
|---|---|---|---|
| #5644 / #5657 | 4.0.12 / basic | 직인 OCR·자르기가 폭 0 조각에서 예외 → 그 파일 실패 | dev 에서만 수정(PR #5638). **파일 단위 격리 + 실패 파일 다음 판에서 재시도** |
| #5617 → #5552 | 4.0.4 · docvortex 0.4.17 | 특정 PDF 에서 **영구 멈춤**, 뒤 작업까지 막음(`_reattach_cross_lane_short_tails` 수렴 실패) | docvortex 0.4.18 에서 수정. **파일별 벽시계 제한·워커 재시작은 우리 쪽에서** |
| #5585 | 4.0.x | 동시 작업 여럿이면 API 서버 전체가 멈춘 듯(장치 잠금을 렌더 대기 중 잡고 있음), `/v1/health` 는 200 | 닫힘(같은 날). 건강 검사만 믿지 말고 **작업별 진행 시간**을 본다 |
| #5604 | 4.0.8 / standard | VLM 출력이 UTF-8 다바이트 중간에서 잘리면 창 전체(=문서) 실패 | 4.0.12 이전 수정으로 닫힘. 한국어에 직접 해당 → 실패율 실측 |
| #5636 / #5635 | 4.0.12 / standard·auto | 숨은 텍스트층 이상(합자 뒤 실제 공백, 하이픈이 U+FFFE) → **경고 없이** 「mo mentum」, 첫 글자 큰 문자 누락 | 닫힘. 우리 띄어쓰기·텍스트층 대조가 잡을 대상 |
| #5646 | 4.0.12 / basic | 행내 수식 인식이 글자를 바꿈 | 닫힘(10-19). 판 고정 후 대조 검사 |
| #5565 | 4.0.0~4.0.5 / advanced | 줄 정보 없는 본문 블록 통째 삭제 | 4.0.6 수정 |
| #5648 | 4.0.11 | 위첨자·아래첨자 동시 → 검증 예외 | 닫힘 |
| #5609 | 4.0.10 | 문서마다 `gc.collect()` 0.3초 | 「계획 없음」으로 닫힘. 작은 문서 많은 KCI 에서 고정비 |
| #5652·#5553 | 4.0.x | 쪽을 넘는 표 병합에서 열 섞임·표 손실 | 쪽 경계에서 표를 다시 나눌 수 있게 원 블록 보존 |
| #5628 | basic | 쪽 머리 제목이 아래 본문보다 뒤 순서 | 닫힘. 2단 읽기 순서는 파일럿 표본으로 확인 |
| #5554 (열림) | standard/advanced | VLM 표가 머리 위 정보 줄 누락 | 열림 |

- **한국어·띄어쓰기 전용 이슈는 찾지 못했다**(「korean」 검색 10건 모두 2.x 이전 언어 설정·데모). 4.0.9 「영어 단어 공백 소실 수정」, 4.0.12 「CJK 경계 문장부호·생성 공백 처리 수정」이 가장 가깝다. 4.0 의 공백 규칙(㉡ 소스): 글자 간격 > **글자 너비 중앙값 × 0.25** 이면 공백 삽입, PDFium 이 만든 공백은 **한자 사이에서만** 제거(한글엔 적용 안 됨). flash 경로(docvortex)는 글자 높이 × 0.35. 우리 기하 재추출 기준(글자 크기 × 0.15, D2-0024)과 다르다 → 병합 규칙의 「공백만 다른지」 검사가 이 차이를 흡수해야 한다.
- v1 이 남긴 한계: 양쪽 정렬 한국어 PDF 에서 줄 끝 끊긴 단어 사이 공백(「공범이 있 게」) — 등급과 무관(v1 문서). prep 의 줄끝 이음 판정 대상(D2-0024 ②).
- **권장 대처(설계 범위)**: 파일 하나 = 작업 하나, 프로세스 격리, 벽시계 제한(쪽 수 비례 + 상한), 1회 재시도(새 워커), 그래도 실패면 `실패` 표시하고 다음 MinerU 판에서 재시도. 실패·멈춤·재시도 수는 manifest 에 남긴다.

---

## 6. 쪽 정보 보존 (㉡ 이전 안내 「Output File Format」, docvortex `schema.py`·렌더러, ㉠ v1 표본)

- **저장 파일**(`ParseResult.save`): `markdown.md`, `middle_json.json`, `structured_content.json`, `images/`, 원 모델 출력이 있으면 `model_output.json`. 2.x 의 `content_list.json` 은 함수로 남음(V2 는 쪽별 묶음 `list[list[dict]]`).
- **middle JSON 2.0**: `schema = "docvortex.middle"`, `schema_version = "2.0"`, `metadata.producer.version`, `extensions.mineru = {tier, parse_mode}`(실제로 쓰인 값), `extensions.docvortex_layout.pages[] = {page_idx, width_pt, height_pt, image_rotations?}`, `pages[] = {page_idx(0부터), blocks[]}`, 블록 = `{type, index(쪽 안 읽기 순서), bbox, content, level?, continues_prev?}`.
- **bbox 는 쪽 크기 대비 0~1 정규화**(검증기가 0~1 밖이면 거부), 원점 왼쪽 위(v1 표본에서 머리말 y≈0.05). pt 로 바꾸려면 `width_pt·height_pt` 를 곱한다. 회전 쪽은 크기도 bbox 방향을 따른다.
- **인쇄된 쪽 번호**: `page_number` 블록의 글자 → 설계의 `label`. 물리 쪽은 `page_idx + 1`.
- **Markdown 렌더 두 방식**(docvortex): 기본(DEFAULT)은 머리말·꼬리말·쪽 번호·방주를 빼고 **쪽을 넘는 문단(`continues_prev`)을 이어 붙여 쪽 경계를 지운다**. 전체(FULL, `markdown(add_markers=True)`)는 쪽마다 `\n\n---\n\n` 로 나누지만 이 구분자는 본문의 가로줄과 구별되지 않고 보조 블록도 남는다.
- **권고(설계 범위)**: middle JSON 을 정본으로 보관하고, Markdown 은 **우리가 쪽별로 렌더해** `<!-- page: N label="…" -->` 를 넣는다(v1 이 이미 쪽별 블록을 걸러 `ParseResult.from_dict` 로 다시 렌더했다). 쪽을 넘는 문단은 `continues_prev` 를 `page_map` 에 남겨 prep 이 다시 잇게 한다. 블록 bbox 는 page_map 옆에 블록 단위로 남겨 기하 재추출(쪽 단위)과 대조에 쓴다.

---

## 7. 텍스트층 판정 (OCR 필요 파일 거르기)

### 7.1 MinerU 자체 판정 (㉡ docvortex `document/pdf/classify.py`, MIT)

문서 단위, **최대 10쪽 표본**(고르게)으로 아래 중 하나면 `ocr`:
- 표본 쪽의 극단 가로세로비(> 10) · 정리된 글자 수 평균 < **50/쪽** · PDFium 유니코드 매핑 오류 ≥ **4%** · **ToUnicode 없는 CID 글꼴** 사용 ≥ 1%·30자 · 라틴 문자셋 글꼴이 CJK 로 풀림 · 이상 문자(NUL·U+FFFD·제어·PUA) ≥ **3%**(300자 이상일 때) · U+7280–72DF 의심 한자 · 다른 문자계 혼입 · ASCII 기호 연속 · **이미지 위에 그려지지 않은(투명) 글자**가 그 쪽 글자의 절반 이상(=기존 OCR 텍스트층).
- 한계: ① 10쪽 표본이라 부분 스캔 문서의 쪽별 판정이 아님 ② 한글 음절(U+AC00–D7A3)은 「CJK」 범위에 없고 **한글 자모(U+1100–11FF)는 「의심 문자계」 목록에 있음** → 옛 한글·자모 분해(NFD) PDF 가 잘못 걸릴 수 있음(건수 미측정) ③ 판정 실패 시 예외면 `ocr`.

### 7.2 저장소 안 선행 (㉡)

- `docs/data/document-screening.md`·`scripts/research/2026-10-15_doc_screen/s1_scan.py`(PyMuPDF, 탐색용): 쪽별 공백 아닌 글자 < 200 이면 「낮은 쪽」, 이미지 낮은 쪽, `(cid:` 수, U+FFFD·PUA·제어 문자 수. 이 스캔으로 KCI·DOAJ 29,411개 중 OCR 전용 1,219 + 전체 깨짐 약 328 을 냈다(설계 §5.5). 배포 구현은 pypdfium2·pdfminer.six 로 다시(D2-0024).

### 7.3 저장소 밖 선행

- **FinePDFs**(Hugging Face, 2025, 데이터 카드 v1.5.0, ODC-By): 사람 라벨 1,350개 PDF 로 **XGBoost** 학습, 특징 = 문서 7개 + 표본 8쪽의 쪽 특징 120개. 텍스트층 경로는 Docling(PyMuPDF 백엔드 + 레이아웃 Heron int8), 스캔은 RolmOCR. 문서 단위 경로 선택. 한국어(`kor_Hang`) 109만 문서 포함. ㉡ 데이터 카드 원문. — 조건 차이: 웹 PDF 전 언어, 문서 단위, OCR 을 하는 설계.
- 그 밖(㉢, 미확인): Firecrawl `pdf-inspector`(Rust) 쪽별 분류, 기본 문턱 텍스트 쪽 비율 0.6. 확인 안 함.
- **권고(설계 범위)**: triage 는 쪽별 지표(우리 기존 기준)를 정본으로 두고, **MinerU 판정을 신호 하나로 같이 기록**한다(docvortex 는 MIT 라 triage 에서 직접 불러도 됨). 둘이 다른 파일은 표본을 사람 확인 큐로. 우리 기준에 없는 두 신호 — **ToUnicode 없는 CID 글꼴 비율**과 **투명 글자(기존 OCR 텍스트층)** — 를 쪽 지표에 더한다. 투명 글자를 어떻게 다룰지는 사람이 정한다(아래 「사람이 정할 것 [3]」).

---

## 8. 라이선스·공급망 (사실만)

| 구성 | 판 | 라이선스 | 근거 |
|---|---|---|---|
| mineru | 4.0.12 | **MinerU Open Source License** = Apache-2.0 + ① 본인·계열사 합산 **월 활성 사용자 1억 초과 또는 월 매출 2,000만 달러 초과** 시 별도 상용 라이선스 ② **MinerU 기반 온라인 서비스를 제3자에게 제공**하면 화면이나 공개 문서에 MinerU 사용을 눈에 띄게 표기 ③ 위반 시 자동 종료 | ㉡ wheel `licenses/LICENSE.md` 원문 |
| mineru | 2.7.6 / 3.0.0 | AGPL-3.0 | ㉡ PyPI 메타 |
| docvortex | 0.6.0 | MIT AND Apache-2.0 AND BSD-3-Clause (Rust 확장 포함) | ㉡ wheel METADATA |
| mineru-vl-utils | 2.0.7 | Apache-2.0 | ㉡ |
| VLM `opendatalab/MinerU2.5-Pro-2605-1.2B` | 커밋 `08aaea84…`(2026-10-08 갱신) | Apache-2.0(HF 표기) | ㉡ HF API |
| 소형 모델 묶음 `opendatalab/MinerU-4_models_torch` | 커밋 `2b3afb86…`(2026-09-10) | Apache-2.0(HF 표기). 안: PP-DocLayoutV2, PP-FormulaNet+-M, PP-OCRv6 tiny det·small rec, 직인 PP-OCRv4 det, SLANet+, UNet, PP-LCNet 표 분류 | ㉡ HF API |
| `opendatalab/MinerU-4_models_onnx` | `358310b4…` | **HF 에 라이선스 표기 없음** | ㉡ HF API |
| `jinzhenj/MinerU2.5-Pro-2605-1.2B-GGUF`(llama.cpp 기본 경로) | `9185688a…` | **표기 없음, 개인 계정** | ㉡ HF API |
| 의존성 중 주의 | `gradio`, `modelscope`, `jieba`, `onnxruntime`, `pypdf`, `pypdfium2`(BSD-3/Apache) | 각자 확인 필요(이번 범위 밖) | ㉡ METADATA |

- 우리 배포에 미치는 영향(사실 정리, 법률 판단 아님): Apache-2.0 기반이라 **우리 코드(Apache-2.0 예정)와 함께 의존성으로 두는 데 AGPL 같은 소스 공개 의무는 없다.** 문턱 ①은 기관 규모상 해당하지 않는다. ②는 「MinerU 를 써서 제3자에게 온라인 서비스」일 때만 — 기관 운영자가 로컬에서 변환하는 우리 사용 형태는 해당하지 않는 것으로 읽히나, **변환 결과를 쓰는 검색·답변 서비스를 외부에 열면 표기 의무 여부를 다시 본다.** LICENSE 원문은 배포 묶음에 그대로 넣는다(Apache-2.0 4조).
- 네트워크: `mineru` CLI 계열의 doclib 는 사용 통계를 `https://mineru.net/metrics/v2/metrics` 로 2시간마다 보낸다(동의 「미설정」이어도, 「비활성」일 때만 멈춤 — `doclib/telemetry/service.py` 주석 「recover after prerelease」). `mineru-kit`·파이썬 파서 경로는 이 모듈을 쓰지 않는다. `MinerUApiParser` 의 기본 주소는 `https://mineru.net/api`. LLM 보조 기능 기본 주소는 dashscope(꺼짐이 기본). → **경찰 문서가 밖으로 나갈 수 있는 길이 셋** 있으니 오프라인 강제(spine 의 오프라인 환경 변수) + 주소 명시 + `mineru` CLI 미사용.

---

## 9. 대안 비교 (짧게)

| 도구 | 판(PyPI, 2026-10-23) | 코드 / 가중치 라이선스 | 텍스트층 한국어 비교 자료 | 판단 |
|---|---|---|---|---|
| **Docling** | 2.142.0 | MIT / 레이아웃 Heron Apache-2.0 | 한국어 전용 비교 없음. FinePDFs 가 텍스트층 경로로 채택(속도 대비 성능) | **유력한 예비 엔진**. 라이선스 깨끗, CPU 로 돈다. 표는 휴리스틱(FinePDFs 가 표 누락·어순 오류를 한계로 적음) |
| Marker | 2.0.0 (2026-07-20) | 코드 **Apache-2.0**(예전 GPL 에서 바뀜) / 가중치 수정 AI Pubs Open Rail-M — **연구·개인·자금 또는 매출 500만 달러 미만 스타트업만 무료** | 업체 표: OCR 끔 CPU 23.7쪽/초(B200 호스트, 점수 43.6) | 채택 안 함 — 가중치 조건이 기관 배포에 맞지 않음 |
| PyMuPDF4LLM | 2.0 | **AGPL-3.0** | — | 채택 안 함(D2-0024, 탐색용만) |
| pdfplumber / pdfminer.six | 0.11.10 / 20260107 | MIT / MIT | 레이아웃 모델 없음 — 머리말·참고문헌 분류 없음 | 기하 재추출·triage 의 바탕(이미 D2-0024) |
| pypdfium2 | 5.14.0 | BSD-3 / Apache-2.0 | 글자 좌표·빠름 | triage 쪽별 지표의 바탕 |
| MinerU flash 등급 | 4.0.12 | MinerU OSL(docvortex MIT) | 없음 — 우리가 처음 잰다 | standard 와 파일럿에서 비교할 후보 |

- 「텍스트층 한국어 PDF 에서 위 도구들을 같은 조건으로 비교한 공개 자료」는 **찾지 못했다 — 선행 연구 없음, 우리가 처음 재는 값.** 공개 비교(olmOCR-Bench·OmniDocBench)는 영어·중국어 중심이고 OCR 을 포함한다.

---

## 10. 채택하지 않은 것과 이유

- **advanced 등급**: 텍스트층 대신 VLM 인식을 섞어 한글 오인식(v1 실측 「사고율→사고울」), 30% 느림, 4.0.0~4.0.5 에 본문 블록 삭제 회귀. → `--no-advanced`.
- **auto OCR 방식**: 10쪽 표본 판정이 `ocr` 이면 전체 OCR — D2-0022 위반. → `txt` 강제.
- **llama.cpp VLM(기본값)**: 개인 계정 GGUF·라이선스 표기 없음, A100 에서 vLLM 보다 이점 없음.
- **MinerU 의 Markdown 을 그대로 쓰기**: 기본은 쪽 경계를 지우고, FULL 의 구분자는 가로줄과 섞인다.
- **렌더 DPI 조정**: 설정 키가 없음(상수 200). 손대려면 MinerU 를 고쳐야 한다.
- **2.x 로 내려가 수식·표 끄기**: AGPL-3.0.
- **v1 conda 설치 절차(CUDA 12 고정)**: 이 기계 드라이버(595/CUDA 13.2)에서는 필요 없고, conda 대신 uv 잠금으로 간다.

---

## 11. 추천 설정 표

| 항목 | GPU 를 비운 경우 (본 실행) | 남는 9GB 경우 (지금) | 근거 |
|---|---|---|---|
| 판본 | `mineru==4.0.12`, `docvortex`·`mineru-vl-utils`(2.0.7)·`vllm`(<0.29, CUDA 13 휠)을 **잠금 파일에 정확히 고정**. docvortex 판은 파일럿에서 쓴 것으로 | 같음 | §2, §0-6 |
| 등급 | **standard**(파일럿에서 flash 와 비교 뒤 확정 — [1]) | **flash**(GPU·추론 모델 0) | §3, §4.3 |
| OCR 방식 | **`txt` 명시**(auto 금지) | 같음 | §0-2 |
| 끄는 기능 | advanced 등급(`--no-advanced`), 그림 분석(`--disable-image-analysis`), 원격(`--remote` 안 줌) | flash 는 끌 것이 없음 | §3 |
| 끌 수 없는 것의 처리 | 후처리 OCR·직인 OCR·수식 인식 결과는 **텍스트층과 대조해 텍스트층에 없는 글자를 걷어냄**(병합 규칙에 추가, [2]) | 해당 없음(OCR 없음) | §3.1 |
| VLM | vllm, 로컬 경로, 가중치 커밋 해시 고정, GPU당 1개, `--gpu-memory-utilization 0.25`부터 | 쓰지 않음 | §4.2 |
| 소형 모델 | torch(GPU) | (basic 을 쓸 경우) onnx + `MINERU_DEVICE_MODE=cpu` | §4.2 |
| 병렬 | GPU당 api-server 8개 × `--concurrency 2`(v1)에서 시작, 12·16 시험 | 파일 단위 프로세스 풀, 프로세스 수 ≈ 코어 수 ÷ 스레드 수 | §4.1 |
| CPU 스레드 | `MINERU_CPU_NUM_THREADS` = 112 ÷ 전체 워커 수(예 16워커 → 4~6) | `MINERU_PDF_RENDER_THREADS` 1~3 | §4.2 |
| 큰 PDF | `MINERU_PROCESSING_WINDOW_SIZE` 64(기본), 교재 500쪽 초과는 32 · 실패 시 쪽 범위로 나눠 재실행(`page_idx` 원본 유지) | 같음 | §4.2 |
| 렌더 DPI | 200(변경 불가, 기본) | 같음 | §4.2 |
| 파일당 제한 | 벽시계 **60초 + 쪽당 2초, 상한 1시간**(파일럿에서 99.9 백분위로 다시 정함) | 같음(flash 는 더 짧게) | §5 |
| 재시도 | 새 워커에서 1회 → 실패 표시, 다음 판에서 재시도. 워커가 진행 없이 제한 시간 넘으면 그 워커 재시작 | 같음 | §5 |
| 결과 보존 | `--retention-seconds` 600, middle JSON 을 정본으로 저장, Markdown·page_map 은 우리가 쪽별 렌더 | 같음 | §6 |
| 오프라인·보안 | `MINERU_MODEL_SOURCE=local`, `HF_HUB_OFFLINE=1`, API 주소 항상 명시, `mineru` CLI(doclib) 미사용, `--allow-local-source` | 같음 | §8 |

※ 위 값 중 사람이 정할 것은 등급([1])·OCR 잔여 처리([2])·투명 글자([3])·실행 시점([4]) 넷이다. 나머지는 설계 범위 안의 결정이고 장부에 그렇게 적는다.

---

## 12. 이 기계에서 실측해야 할 것

1. **KCI 50건(+ 매뉴얼 20·교재 2편 일부)을 flash / basic / standard 세 등급으로**: 쪽당 시간, 블록 유형 일치율(머리말·꼬리말·쪽 번호·참고문헌·각주), 표 수, 읽기 순서(2단) 표본 판정, **텍스트층 글자열 대비 MinerU 본문의 공백 아닌 글자 일치율**.
2. **txt 모드 후처리 OCR 발생 건수**: 로그(`Fallback to post-OCR`)·`model_output.json` 과 텍스트층 대조로 「텍스트층에 없는 글자」가 몇 % 인지, 한국어 조각에서 무엇이 들어오는지.
3. **standard 처리량**(GPU 비운 경우): GPU당 워커 8/12/16 × 동시 1/2, VLM 몫 0.15/0.25/0.5 — 쪽/초, GPU·CPU 사용률, 워커당 GPU 메모리.
4. **9GB 경우**: flash 의 CPU 병렬 쪽/초(프로세스 28/56/112), basic+ONNX CPU 쪽/초, 다른 vLLM 서비스 지연에 영향 없는지.
5. **멈춤·실패율**: 매뉴얼 1,351개 전체를 flash 로 한 번(빠름) 돌려 예외·제한 초과 파일 목록 → standard 로 그 파일만.
6. **MinerU 판정 vs 우리 쪽별 판정 불일치**: KCI·매뉴얼 전체에서 docvortex `classify()` 결과와 우리 지표가 다른 파일 수, 투명 글자(기존 OCR 층) 파일 수, 한글 자모 때문에 `ocr` 로 잘못 간 파일 수.
7. **큰 교재**: 최대 쪽 수 파일에서 창 크기 64/32 의 최대 RSS·GPU 메모리·시간.
8. **판본 고정 확인**: 설치 직후 `docvortex`·`mineru-vl-utils`·`vllm`·`torch` 판과 VLM·소형 모델 커밋 해시를 manifest 에 기록, 오프라인에서 모델 내려받기가 일어나지 않는지(네트워크 차단 상태 실행).

---

## 13. 사람이 정할 것 (`docs/decisions/open.md` Q2 로 등록 제안)

```
── 사람이 정할 것 [1] ──
  변수      : 「PDF 를 바꿀 때 MinerU 의 어느 품질 등급을 기본으로 쓸지」 (config: convert.pdf_engine 아래 새 키 — 예 convert.pdf_tier)
  지금 값   : 정해진 값 없음. v1 은 standard. 설계 문서는 2.x 용어(txt 방식)만 적음
  후보      : ① standard — 레이아웃 모델 + 표·수식은 VLM. 품질 기대 최고, GPU 2장을 약 10시간 비워야 함
              ② flash — 추론 모델·GPU·OCR 없음, CPU 로 지금 바로 가능. 머리말·참고문헌·표 분류가 규칙 기반이라 품질 미확인
              ③ 파일럿에서 둘 다 재고 정함 — 결정이 파일럿 뒤로 밀림
  선행 연구 : 저장소 안 corpus/policecorpus/docs/MINERU.md(v1: standard 20.1쪽/초, advanced 는 한글 오인식으로 제외) /
              저장소 밖 없음 — 텍스트층 한국어에서 등급을 비교한 자료 없음(우리가 처음 잼)
  영향      : 일정(GPU 확보 시점), 쪽 역할 분류 품질(prep 의 쪽 역할 제거 정확도), 「OCR 하지 않음」 규칙 지키는 방법([2])
  추천      : ③ — 50건 파일럿에서 두 등급을 같은 수락 기준으로 재고, 차이가 작으면 flash 를 기본으로(규칙 위반 위험·GPU 비용이 0)
  되돌리기  : 가능 — 원본은 그대로이고 등급만 바꿔 다시 돌리면 됨(시간 비용만)

── 사람이 정할 것 [2] ──
  변수      : 「텍스트층 방식인데도 MinerU 가 OCR 로 채우는 글자를 어떻게 할지」 (D2-0022 「OCR 하지 않음」의 적용 범위)
  지금 값   : 설계는 「txt 로 돌리면 OCR 없음」이라고 가정 — 사실과 다름(§3.1)
  후보      : ① 걷어냄 — 텍스트층에 없는 글자(OCR·수식 인식이 바꾼 글자)는 병합 단계에서 버리거나 텍스트층 문자열로 바꿈. 규칙 그대로, 구현 하나 추가
              ② 허용하되 표시 — 그 조각을 「OCR 보충」으로 표시하고 품질 구간을 낮춤. 글자는 살지만 규칙에 예외가 생김
              ③ flash 등급만 사용 — OCR 이 구조적으로 없음. 품질은 [1] 결과에 달림
  선행 연구 : 저장소 안 docs/research/2026-10-15_spacing.md(병합 규칙: 공백 아닌 글자는 텍스트층과 같아야 함 — 이미 같은 방향) /
              저장소 밖 없음(MinerU 문서에 이 동작 설명 없음, 소스로만 확인)
  영향      : D2-0022 의 해석, pdf2md 수락 기준(「공백 아닌 글자열이 텍스트층과 같음 ≥ 99.5%」를 MinerU 출력 전체에 적용할지)
  추천      : ① — 이미 정한 「공백 아닌 글자는 텍스트층과 같아야 한다」 수락 기준을 MinerU 출력 전체로 넓히는 것뿐이고, 한국어를 못 읽는 OCR 글자가 섞이는 것을 막음
  되돌리기  : 가능 — middle JSON 원본을 보관하므로 규칙만 바꿔 다시 렌더

── 사람이 정할 것 [3] ──
  변수      : 「스캔 이미지 위에 이미 OCR 된 투명 글자가 깔린 PDF(남이 만든 OCR 텍스트층)를 텍스트층으로 인정할지」 (fixed.ocr_only_pdf 의 판정 범위)
  지금 값   : 정해지지 않음. 지금 기준(쪽당 글자 수·깨짐)으로는 글자가 많아 「텍스트층 있음」으로 통과할 수 있음. MinerU 는 이런 문서를 OCR 대상으로 분류
  후보      : ① 제외 — OCR 전용 PDF 와 같이 취급(쪽 단위로 투명 글자 쪽 제외). D2-0022 의 취지(OCR 품질)와 같음
              ② 포함하되 품질 구간을 낮춤 — 글자는 살리지만 한국어 OCR 오류가 학습에 들어감
              ③ 건수를 먼저 재고 정함 — triage 에 표시만 하고 파일럿 뒤 결정
  선행 연구 : 저장소 안 docs/data/document-screening.md(OCR 전용 약 1,550건 — 투명 글자는 따로 세지 않음) /
              저장소 밖 docvortex classify(투명 글자가 쪽 글자의 절반 이상이면 OCR 문서로 판정), FinePDFs(문서 단위 분류기, OCR 을 하는 설계라 조건 다름)
  영향      : 제외 건수(KCI 오래된 논문·매뉴얼 스캔본), 학습 데이터 품질
  추천      : ③ 뒤 기본 ① — 건수를 모르고 정하면 영향이 안 보이니 triage 에 표시만 먼저 하고, 기본값은 D2-0022 취지대로 제외
  되돌리기  : 가능 — 제외는 삭제가 아니라 사유 표시

── 사람이 정할 것 [4] ──
  변수      : 「KCI 전량 변환을 언제·어떤 GPU 조건에서 돌릴지」 (일정·예산)
  지금 값   : 계획 P1 「2×A100 약 10~12시간」 — GPU 를 비운다는 전제. 지금은 각 GPU 72GB 를 다른 vLLM 이 씀
  후보      : ① 다른 vLLM 을 내리는 창(약 10시간)을 잡아 standard 로 일괄
              ② 지금 상태로 flash(CPU)로 전량 → 품질 문제 쪽만 나중에 standard 로 재변환
              ③ GPU 하나만 비워 standard 반속도(약 20시간 추정, 미측정)
  선행 연구 : 저장소 안 MINERU.md(v1 20.1쪽/초, 40GB×2) · rebuild-plan.md P1 / 저장소 밖 없음
  영향      : P1 일정, 운영 중 서비스 중단 여부
  추천      : ② — 지금 바로 시작할 수 있고 서비스를 멈추지 않으며, [1] 파일럿 결과가 flash 로 충분하면 그대로 끝남
  되돌리기  : 가능 — 원본 불변, 재변환 가능
```

- Q2-015(MinerU 라이선스)는 §8 사실로 닫을 수 있다: 「4.0.12 고정, LICENSE 원문 동봉, 외부 온라인 서비스로 열 때 표기 의무 재검토」 — 조율자가 기록.

---

## 출처 (2026-10-23 조회)

- MinerU 저장소·README: https://github.com/opendatalab/MinerU
- 4.0.0 릴리스(2026-09-16): https://github.com/opendatalab/MinerU/releases/tag/mineru-4.0.0-released
- 릴리스 목록(4.0.3~4.0.12): https://github.com/opendatalab/MinerU/releases
- 변경 이력(2.x·3.x 날짜·라이선스 변경): https://opendatalab.github.io/MinerU/reference/changelog/
- 3.x → 4.0 이전 안내: https://opendatalab.github.io/MinerU/reference/migration_4/
- 출력 파일 형식: https://opendatalab.github.io/MinerU/reference/output_files/
- CLI 도구·고급 인자: https://opendatalab.github.io/MinerU/usage/cli_tools/ , https://opendatalab.github.io/MinerU/usage/advanced_cli_parameters/
- PyPI: https://pypi.org/project/mineru/4.0.12/ , https://pypi.org/project/docvortex/ , https://pypi.org/project/mineru-vl-utils/
- 이슈: https://github.com/opendatalab/MinerU/issues/5644 , /5657 , /5617 , /5552 , /5585 , /5604 , /5636 , /5635 , /5646 , /5565 , /5648 , /5609 , /5652 , /5553 , /5628 , /5554
- HF 모델: https://huggingface.co/opendatalab/MinerU2.5-Pro-2605-1.2B , https://huggingface.co/opendatalab/MinerU-4_models_torch , https://huggingface.co/opendatalab/MinerU-4_models_onnx , https://huggingface.co/jinzhenj/MinerU2.5-Pro-2605-1.2B-GGUF
- FinePDFs 데이터 카드: https://huggingface.co/datasets/HuggingFaceFW/finepdfs
- Marker: https://github.com/datalab-to/marker (업체 벤치 표), MarkTechPost 요약 https://www.marktechpost.com/2026/07/24/datalab-marker-v2-vs-mineru-docling-and-liteparse-benchmark-breakdown/ (㉢)
- Docling: https://github.com/docling-project/docling , https://huggingface.co/docling-project/docling-layout-heron
- PP-OCRv6 언어(㉢, 공식 아님): https://docs.rs/crate/ocr-rs/2.4.1 , https://wikidocs.net/441124
- Friendli(㉢): https://friendli.ai/models/aijiag/MinerU2.5-Pro-2605-0.6B
- 저장소 안: `corpus/policecorpus/docs/MINERU.md`, `corpus/policecorpus/scripts/mineru_serve.sh`, `corpus/policecorpus/policecorpus/extract.py`, `docs/design/architecture.md` §4·§5.5·§6.7, `docs/research/2026-10-15_spacing.md`, `docs/data/document-screening.md`, `docs/data/corpus-intake-2026-10-22.md`, `docs/decisions/open.md` Q2-015
