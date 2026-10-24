# NeMo · OLMo 생태계 — 모듈성 관점 분석 (2026-10-14)

> 원래 `docs/design/architecture.md` §2 에 있던 내용을 옮긴 것입니다. 설계 재검토 결과는 [`2026-10-14_design-review.md`](2026-10-14_design-review.md) 를 보십시오.

## NeMo · OLMo 심층 분석 — 모듈성의 관점에서

> 후속: 소프트웨어 설계 수준(설정·CLI·실행기·산출물·데이터 계약·테스트) 분석은 [`2026-10-15_sw-design-nemo-olmo.md`](2026-10-15_sw-design-nemo-olmo.md)(저장소 15개 로컬 복제, 읽기 전용)에 있습니다.

9/30 문서가 「무엇을 하나」를 보았다면, 이번에는 **「도구 사이를 무엇이 잇나」**를 봅니다.

### 1 NeMo — 저장소는 나뉘었지만 판은 묶여 있다

| 저장소 | 맡은 일 | 최신판 (확인일 10-14) |
|---|---|---|
| Curator | 정제, dedup, 분류, PII, **Megatron `.bin/.idx` writer**, Nemotron-Parse PDF | 1.4.0 (10-09). Slurm 위 Ray(SlurmRayClient) 지원, GlotLID |
| DataDesigner | 합성 데이터. 출력은 Parquet + `metadata.json`(config hash). 중단 후 재개 가능 | 0.9.5 (10-13). provider 는 OpenAI 호환(vLLM)·anthropic 둘 |
| Megatron-Bridge | Megatron Core 학습 루프 + **HF↔Megatron 변환(AutoBridge)** | 0.6.2 (09-18). EXAONE, Qwen3, Gemma 지원 |
| Automodel | HF 모델을 변환 없이 FSDP2 로 학습. 출력이 HF 호환 | 0.6.0 (08-26) |
| NeMo-RL | SFT, DPO, GRPO, 증류. vLLM·SGLang 생성 | v0.7.0 (07-25). **PyPI 배포 없음**(git·컨테이너로만) |
| Gym | 환경, verifier, rollout. `gym eval reverify` 로 추론 없이 보상만 재계산 | 0.7.0 (10-12) |
| Evaluator | 평가 오케스트레이션. **OpenAI 호환 endpoint 만** 받음 | launcher 0.2.6 |
| Guardrails | 배포 안전장치 | 0.24.1 |
| Run | executor 추상화(Local/Slurm/Docker). 「1.0 전, API 변경 가능」 | 0.11.1 |
| **Nemotron (steps)** | **레시피 + step 라이브러리 + 단계 간 오케스트레이터** | v0.1.0 (03-24), main 10-06 |
| ~~Microservices~~ | K8s Customizer 등 | **2026-10-01 sunset** → NeMo Platform |

**분리한 이유**(NVIDIA 공식 설명): 코드 찾기 어려움, 컨테이너 크기, Lightning 기반 trainer 의 경직성. NeMo 2 는 25.11 부터 deprecated 되었고, **모델 정의의 원천이 HF config 로** 옮겨 갔습니다.

**분리 뒤에 남은 결합**(원문 확인):
- NeMo-RL 의 `pyproject.toml` 은 Megatron-Bridge·Automodel·Gym 을 **git submodule** 로 끌어오고, `override-dependencies` 가 수십 줄입니다. 주석에 충돌 기록이 그대로 남아 있습니다.
- Python 하한이 도구마다 다릅니다. RL 은 3.13, Bridge 는 3.12, Curator 는 3.11 이상입니다. 그래서 **한 환경에 공존할 수 없습니다.** NeMo-RL 은 Ray actor 마다 별도의 uv venv 를 만들어서 이 문제를 피합니다.
- 같은 기능을 여러 도구가 중복해서 하고, 입력 형식도 서로 다릅니다. SFT 를 Bridge·Automodel·NeMo-RL 세 곳에서 할 수 있는데, Bridge 는 `input/output` 이나 packed parquet 를, RL·Automodel 은 `messages` 를 받습니다.
- NVIDIA 가 이 문제를 풀려고 만든 접착층이 바로 **Nemotron steps 와 `types.toml`** 입니다.

### 2 Nemotron steps — 우리가 하려는 것의 선행 구현

```
types.toml (발췌·요약)
  raw_jsonl / filtered_jsonl / synthetic_jsonl  --is_a-->     training_jsonl   (OpenAI messages JSONL)
  packed_parquet          input_ids + loss_mask
  binidx                  Megatron bin/idx + blend.json
  checkpoint_megatron     --convert_to-->  checkpoint_hf        (convert/megatron_to_hf)
  checkpoint_hf           --convert_to-->  checkpoint_megatron  (convert/hf_to_megatron)
  checkpoint_lora         --convert_to-->  checkpoint_hf        (convert/merge_lora)
  eval_results · benchmark_parquet · env_toml
```

- step 마다 `step.toml`(consumes · produces · parameters · strategies · errors · models)과 `config/default.yaml`, **`config/tiny.yaml`** 이 있습니다. tiny 설정으로 **사슬 전체를 연기 시험(smoke test)** 하는 것이 규약입니다.
- 계보: 산출물은 Pydantic 타입이고 `metadata.json` 에 동기화됩니다. 앞 단계 값은 `${art:data,pack_size}` 로 읽고, 버전은 `art://name:v3` 로 지정합니다. **manifest 백엔드는 항상 켜져 있고 W&B 는 선택**입니다. 「manifest only = Offline」이 문서에 명시되어 있습니다.
- **Air-gap**: `airgap.yaml` 에서 step 을 고르면 step 별 이미지 TAR 와 `airgap-manifest.yaml` 을 만들어 줍니다. 의존 step 은 자동으로 포함됩니다.
- NVIDIA 문서의 경고: 「**산출물 타입이 맞는 것만으로는 부족하다. tokenizer, chat template, max seq length 가 모든 step 에서 같아야 한다.** 어긋나면 loss 곡선은 그럴듯한데 하류 품질이 나쁘다.」 그리고 「RL 은 Megatron 체크포인트로 warm start 한다. AutoModel 로 SFT 했다면 변환 step 을 넣어라.」

### 3 OLMo — 형식으로 이어진 느슨한 사슬

```
olmOCR ─► Dolma JSONL (+attributes) ─► 토큰 .npy + 믹스 목록 ─► OLMo-core (pretrain·mid·long·SFT)
        ─► DCP ─(HF 변환)─► open-instruct (DPO·RLVR) ─► HF ─► OLMES (vLLM)
```

| 저장소 | 상태 (10-14) |
|---|---|
| OLMo-core | **v3.0.0 (10-01)**. MoE·MXFP8 중심. Qwen3·Gemma 3 HF 변환과 round-trip. 학습 종료 시 자동 HF 변환(`HFConverterCallback`). v3.0 에서 API 일부 제거, resume 이 bit-identical 하지 않을 수 있음 |
| open-instruct | v0.3.0, 활발. 비동기 GRPO. 다만 README 가 **「Qwen3 SFT 는 OLMo-core SFT 를 권장」**합니다. SFT 의 주인이 바뀐 것입니다 |
| olmOCR · olmes · decon · datamap-rs · duplodocus · dolma3 | **2026-03 이후 사실상 정지** |
| olmo-cookbook | 단계 간 CLI 이지만 **Beaker(AI2 내부) 전제**. 설정을 commit·push 한 뒤에 launch 합니다. 즉 **git commit 이 계보 키**입니다 |

**OLMo 의 「model flow」는 절반만 독립 단계입니다.** 각 단계의 산출물(중간 체크포인트, Dolmino·Longmino·Dolci 데이터)이 **공개된 불변 산출물**이라서 어디서든 갈라져 나갈 수 있다는 점은 독립 단계의 모범입니다. 반면 코드는 Beaker 와 OLMo-core 에 단단히 묶여 있고, 단계 사이마다 **model souping(병합)** 이 끼어 있습니다. 병합 자체가 하나의 단계라는 뜻입니다.

### 4 두 생태계를 모듈성 축으로 비교

| 축 | NeMo | OLMo | v2 가 가져갈 것 |
|---|---|---|---|
| 저장소 분할 | 기능별, 계속 재편 중 | 기능별이지만 실질 중심은 2개 | 기능별 분할 |
| 데이터 인계 | `messages` JSONL, packed Parquet, bin-idx + blend.json(**성문화**) | Dolma JSONL, npy + 목록(**관례**) | **성문화** — 타입 사전 |
| 체크포인트 인계 | torch_dist/DCP ↔ HF 를 **명시적 convert step** 으로 | DCP → HF 변환 | 교환 형식은 HF 로 고정. 변환은 독립 도구 |
| 단계 간 오케스트레이터 | Nemotron steps(타입·manifest·airgap), 별도로 Skills `ns` | cookbook + Beaker(외부에서 쓰기 어려움) | 얇은 자체 CLI + 타입 호환 |
| 계보 | `art://name:vN`, manifest JSON | git commit, Beaker, 공개 URL | manifest JSON + 해시(우리 v1 방식의 확장) |
| 판 결합 | **매우 강함** | 중간, 하위호환 보장 없음 | 도구마다 컨테이너. 판은 manifest 에 남김 |
| 판정·기록 | 없음(작업 성공/실패만) | 논문 서술 | **우리 것** — 3값 판정, D-번호, frozen |

### 5 9/30 이후 바뀐 것

- OLMo-core v3.0.0(10-01), Curator 1.4.0(10-09), Gym 0.7.0(10-12), DataDesigner 0.9.5(10-13)가 나왔습니다.
- **NeMo Microservices 가 sunset** 되었습니다(10-01). K8s 기반 Customizer 나 Evaluator 에 기대는 설계는 하지 않습니다.
- 9/30 문서가 다루지 않은 **Nemotron steps·types.toml·airgap 번들**을 새로 확인했습니다.
- OLMo 의 데이터·평가 도구 정체가 확인되었습니다. 그래서 9/30 의 「OLMES 프로파일 이식」, 「decon 방식 참고」는 **코드 의존이 아니라 방법 이식으로만** 해야 한다는 판단이 더 강해졌습니다.

### 6 확인 수준

- **직접 확인**(raw 파일, API, PyPI): 판·날짜 전부, NeMo-RL·Bridge pyproject 의 고정값과 submodule, Bridge 체크포인트·데이터 문서, Nemotron 의 `types.toml`·`step.toml`·artifacts·airgap 문서, OLMo-core 릴리스 노트, open-instruct README, 저장소별 마지막 push 시각.
- **추론**: OLMo-core SFT → open-instruct 구간이 HF 로 넘어간다는 것, air-gap 에서 per-actor venv 가 실패할 가능성, NVIDIA 오케스트레이터가 Nemotron steps 로 수렴할 전망.
- **확인 못 함**: Nemotron-Parse 와 olmOCR 의 한국어 성능, NeMo-RL 의 EXAONE 지원, NGC 컨테이너의 GH200(arm64) 판 범위, KISTI 6호기의 Pyxis/Enroot 유무.

출처 목록은 부록 A 에 있습니다.

---


## 부록 A. 출처 (2026-10-14 접속)

**NeMo** — github.com/NVIDIA-NeMo (조직 README) · NVIDIA-NeMo/Nemotron (`src/nemotron/steps/types.toml`, `steps/sft/megatron_bridge/step.toml`, `docs/nemotron/artifacts.md`, `docs/nemo_runspec/artifacts.md`, `docs/steps/airgap.md`, `docs/train-models/explanation/artifact-graph.md`, `docs/train-models/how-to/data-and-checkpoint-formats.md`) · NVIDIA-NeMo/RL (`pyproject.toml`, `.gitmodules`, `docs/guides/sft.md`, `docs/design-docs/uv.md`, `nemo_rl/models/megatron/community_import.py`) · NVIDIA-NeMo/Megatron-Bridge (`pyproject.toml`, `docs/training/checkpointing.md`, `docs/training/data-preparation.md`, `docs/nemo2-migration-guide.md`) · NVIDIA/Megatron-LM releases · NVIDIA-NeMo/Curator releases · NVIDIA-NeMo/DataDesigner · NVIDIA-NeMo/Skills · Automodel · Gym · Evaluator · Run · docs.nvidia.com/nemo-framework/user-guide/25.09/changelog.html · NeMo Microservices 26.3 archive(sunset 공지) · NV-Ingest 26.1 release notes · huggingface.co/nvidia/NVIDIA-Nemotron-Parse-v1.1 · huggingface.co/datasets/nvidia/Nemotron-CC-v2 · PyPI JSON(nemo-curator, data-designer, megatron-bridge, megatron-core, nemo-automodel, nemo-gym, nemo-run, nemoguardrails, nemo-evaluator, nemo-rl)

**OLMo** — github.com/allenai/OLMo-core (+releases) · allenai/open-instruct · allenai/olmocr · allenai/decon · allenai/dolma3 · allenai/olmo-cookbook · allenai/olmes · allenai/dolma · allenai/datamap-rs · allenai/duplodocus · arXiv:2512.13961 (Olmo 3) · siliconangle.com 2026-10-02 (OLMo-core 3 보도, AI2 자체 측정)

**우리 저장소** — `README.md` · `미래계획.md` · `플랫폼비교.md` · `agent_plan/REVIEW_2026-09-04_overmanagement.md` · `agent_plan/decisions_for_human_2026-10-13.md` · `사업제안_KISTI6호기_2026-09-30.md` · `pipeline/stages/s09_pretrain/run.py` · `pipeline/stages/s12_reinforce/run.py` · `contracts/*` (줄 수 실측)
