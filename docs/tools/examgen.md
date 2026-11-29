# examgen — 기출꼴 문항 「생성 몫」 거짓 보기 생성 도구 계약 (판 1 문안 2026-11-26 — 구현 회차 EG1~EG4 대기 · **판 2 = §17 EG2b**: 참 보기 판정·문서 단위 계보·표본 속도 · **판 3 문안 = §20 EJ1**: 생성 지시·판정 강화 + 판정 탐지력 보정 · **§20.12 EG-fail**: 생성판 시범 탈락 원인 분해·고침 안 — 구현 전)

> 근거: 장부 **D2-0700**(사람 결정 — 「참 = 원문, 거짓만 생성 + 엄격 검증」 경로를 엶, 헌법 추가, 죄명 짝 표) · D2-0699(규칙판 547 — 양의 상한이 구조적으로 낮고 경찰학·경찰행정학·경찰실무 재료가 없음) · D2-0694(표본 80 · 결함 95% 상한 5%, 규칙판·생성 몫 모두) · D2-0693(외부 기출 안 씀) · D2-0689 ①(기출꼴 SFT · 「생성된 기출꼴 문항의 품질을 조심」) · D2-0695(규칙판 계약 처분 [가]·[나]·[라]). 규칙판 계약 = `docs/tools/trainset.md` §22(특히 §22.20·§22.21), 이 도구와 짝을 이루는 trainset 쪽 계약 = 같은 문서 **§22.22**. 생성 엔진 `docs/design/generation-engine.md`(이하 「엔진」)·생성 공통 `docs/design/generation-common.md` — 꼴은 기존 생성 도구 sftgen·casegen 을 따른다.
>
> 이 문서는 **계약 문안**이다. tool.toml·`[parameters]`·코드·묶음(`pack/`)·types.toml·레시피·config 실키는 구현·배선 회차(§12)가 한 커밋씩 넣는다. 수치: ㉠ = 이 회차가 셈 · ㉡ = 계약·장부 원문에서 읽음 · ㉢ = 남이 잰 값(그 자리 직접 확인) · [추론] = 재지 않은 어림.
>
> **봉인 규칙**(D2-0691 그대로): 이 문안을 짓는 동안 봉인 평가 몫(2026 최종 418 · 2022~25 최종 996 · 봉인 보조 1,000)과 개발 기출 299·505 의 원천 파일·문항 글을 읽지 않았고 2026 기출 내용을 쓰지 않았다. 구현·검수 회차도 같다 — 문항 글 대조는 기존 근접 색인(B4)으로만.

---

## 0. 한 줄 요약

**참 보기 = 원문 문장 그대로, 거짓 보기만 모델이 쓴다.** 원문 문장 하나(법령 조문·판결요지·경찰대학 교재·경찰 업무 매뉴얼)마다 생성 서버(Qwen3.5-122B)가 **법적 요점 한 곳만** 틀리게 다시 쓰고 → 코드가 「원문과 다른 곳이 어절 한 구간」인지 잰 뒤 → **판정 모델 둘**(같은 Qwen 의 눈 가린 새 요청 · gpt-oss-120b 판정 칸)이 모두 「원문에 비추어 틀림 · 관련 문장이 참으로 만들지 않음」일 때만 채택한다. 채택된 거짓 문장은 산출 `exam_false_jsonl` 로 나가고, **문항 짓기·지름길 검사·어휘 학습 자·근접 대조·검수 관문·결정적 응답은 규칙판 코드(trainset `exam_gen` — §22.22)가 그대로 맡는다.** 이 도구는 「거짓 문장 하나를 쓰고 검증」만 한다.

## 1. 자리 — 어느 도구에 두나(설계 범위 안의 결정 · 장부 기록 요청)

| 안 | 판단 |
|---|---|
| trainset `exam` 에 생성 경로를 넣음 | 버림 — trainset 은 모델 호출 0·네트워크 없는 도구(§22 원칙 「규칙으로 확정 못 하면 버림, 생성으로 넘기지 않음」 D2-0092 ①). 엔진 사본을 들이면 tool.toml `[source]` 가 바뀌고 네트워크 명령이 생김. 다른 에이전트가 지금 tools/trainset 을 고치는 중 |
| sftgen 새 꼴 | 버림 — sftgen `src`·`pack` 을 고치면 실행 열쇠가 바뀌어 끝난·도는 sftgen 단계가 낡음(casegen.md §1 과 같은 이유). 단위가 조각(`source_chunks`)이라 「원문 한 문장」 단위와 맞지 않음 |
| qagen · casegen 에 더함 | 버림 — 같은 낡음. qagen 은 사전학습 문답(봉인된 계보 — 엔진 §E7.6 「봉인된 단계의 도구는 뒤에서 고치지 않음」), casegen 은 사안 적용 갈래(D2-0554) |
| **새 도구 `examgen`(묶음 `sft-exam`) + trainset 두 새 명령(`exam_pool`·`exam_gen`)** | **고름.** 생성·판정(네트워크)은 새 도구 하나에 가두고 다른 도구의 열쇠를 건드리지 않음(casegen 선례). 문장 자르기·주제·경계·문항 짓기·지름길·어휘 자·검수 관문·응답 틀은 **trainset 코드를 사본 없이 그대로** 씀 — trainset 이 문장 후보를 산출로 내고(`exam_pool`), 채택된 거짓 문장을 받아 문항을 짓는다(`exam_gen`). 규칙 한 벌의 주인이 하나(trainset)라 판이 갈리지 않음 |

흐름(원천별 run — 권리 최솟값 전파, build·cpt·exam 과 같은 이유):

```
trainset exam_pool <원천>  ──(exam_pool_jsonl: 참 후보 문장 + 주제·과목·이웃 문장)──┐
        │                                                                          ▼
        │                                         examgen generate <원천>  (Qwen 생성 + Qwen 눈 가린 판정 + gpt-oss 판정)
        │                                                                          │
        ▼                                                                          ▼ (exam_false_jsonl: 채택된 거짓 문장)
trainset exam_gen <원천>  ◀── 정제 원문(참 보기) ──────────────────────────────────┘
        │  문항 짓기 §22.6 · 지름길 §22.7 · 어휘 자 · 근접 B4·B7 · 다른 곳이 같은 말(기계) · 검수 관문(갈래 = 원천) · 응답 ex-resp
        ▼
  exam_gen_sft_jsonl(is_a synthetic_sft_jsonl — mix 의 「생성」 역할로 들어가 생성분 상한에 셈)
```

## 2. 하는 일 · 하지 않는 일

- **하는 일**: `exam_pool_jsonl` 의 문장(닻)마다 거짓 문장 하나를 쓰고(생성 칸) · 결정 검사(C1) · 눈 가린 Qwen 판정(생성 둘째 단계) · gpt-oss 판정(C2) · 망침 표본으로 판정 감도를 잼 · 채택분을 `exam_false_jsonl` 로.
- **하지 않는 일**: 참 보기를 쓰거나 고치지 않는다(참은 언제나 원문 그대로 — trainset 이 원문에서 자름). 문항·응답·정답을 짓지 않는다(trainset `exam_gen`). 「사례형(甲의 죄책)」·해설 글을 쓰지 않는다(§22.12 자리 그대로 닫혀 있음). 평가 문항을 만들지 않는다. 앞 단계 산출의 상태를 바꾸지 않는다(D2-0048). 판정 탈락분을 고쳐 써서 다시 판정하지 않는다(아래 §4 ⑤ — 「통과할 때까지」 금지).

## 3. 단위 · 입력 · 출력

| 역할 | 타입 | 필수 | 무엇 |
|---|---|---|---|
| `pool` | `exam_pool_jsonl`(trainset `exam_pool` — §22.22.1) | 예(주 입력, 원천 하나) | 단위 = 문장 하나(닻). 문장 글·원 구간·주제·과목·앞뒤 문장·**이웃 문장 8**(같은 범위 안 비슷한 문장 — §22.22.1 ⑤) |
| `registry`·`blocklist`·(`registry_final`) | 엔진 공통 | 예 | 경계 재확인(`gen.no_held_out`) — 닻은 이미 trainset 경계 B1~B3 를 지났지만 생성 산출의 공통 보증을 같은 함수로 다시 셈 |
| 산출 `false` | **`exam_false_jsonl`**(새 — §8) | — | 채택된 거짓 문장만 · `units/`(엔진 단위 장부 `generation_units`) · 호출 기록 |

- **원천**: 법령(헌법 포함 — `trainset.exam.extra_statutes`, D2-0700 ②) · 판례 · `police_textbook`(경찰대학 교재 24편) · `police_manual`(경찰 업무 매뉴얼). `police_investigation_textbook`(수사 사례 사건기록 분석 2편)은 **넣지 않는다** — 내용이 가명 사건 하나의 사실이라 사건 고유 지시(D2-0464 「사건 고유의 날짜·이름은 묻지 않음」)와 같은 성격(설계 범위 안의 결정).
- **닻 고르기**(`eg.units` — 엔진 `prepare` 훅): 풀의 문장을 과목 층마다 `sha256("eganc:<seed>:<문장 열쇠>")` 순으로, 과목 몫(`examgen.anchor_quota` — 과목 → 닻 수, §11)만큼. 파일럿은 `--limit`(엔진 표본 규약). 이미 앞 run 이 쓴 닻은 재사용 장부(`reuse` — 엔진 공통)로 이어 받음.

## 4. 칸 조합(엔진 §E3.1 고정 순서 위)

```
units(eg.units) → assign(eg.assign — 없음: 바꿀 요점은 모델이 고름) → context(eg.context — 원천 머리·주제·앞뒤 문장·이웃 8)
  → generate 단계 write (호출 칸 gen.write — Qwen, 생성 샘플링)  → check(§5 C1 쓰기 검사) → rewrite ≤ 1(c1, 피드백 = 걸린 검사)
  → generate 단계 assess(호출 칸 gen.assess — Qwen, 새 요청·눈 가림·temperature 0) → check(§5 C1 판정 검사) → 고쳐 쓰기 없음(피드백 플러그인이 None)
  → judge(판정 역할 gpt-oss — 도구 반복 verify_quote, 점검표 §6)  ── 탈락 → 고쳐 쓰기 없음(c2 재시도 0)
  → record(eg.record — 채택 단위마다 거짓 문장 레코드 하나)
  → (run 끝) probe(eg.break_to_source — 채택분의 거짓 문장을 원 문장(참)으로 바꿔 같은 판정 칸 — 「틀림」이라 하면 판정이 둔함)
```

① **판정 모델 둘 = Qwen(눈 가린 새 요청) + gpt-oss**(설계 범위 안의 결정 — 조율자 확인 요청 §13 ①). 까닭: spine 은 run 하나에 끝점 둘(생성 `PMODEL_ENDPOINT` · 짝 `PMODEL_PAIRED_ENDPOINT`)만 넘기고 엔진 판정 역할 상한은 1(`ROLE_LIMITS.judge = 1` — 엔진 §E3.6 ㉡), 등록된 끝점 가운데 셋째(`solar-open-100b`)는 그 서버가 gpt-oss 로 바뀌어 서빙되지 않는다(`pmodel.toml` 주석 ㉠). 그래서 두 판정자 = gpt-oss(판정 칸) + Qwen(생성 역할의 **둘째 단계** — 생성 대화와 분리된 새 요청, 작성자를 밝히지 않음, 「왜 틀렸는지」·「바꾼 종류」를 넣지 않음). 둘 다 「틀림」이어야 채택(AND)이라 Qwen 의 자기 선호(Panickssery 2024 — 엔진 조사 ㉡)는 채택을 **늘리지 못하고** 거를 힘만 약하게 한다. 셋째 독립 모델이 필요하면 spine·엔진 변경(Q-E8 끝점 목록)이 먼저다.
② **assess 단계 고쳐 쓰기 없음**: 엔진 `rewrite.after_c1 = 1` 은 고정(엔진 `validate_runtime` ㉡)이지만 C1 피드백 플러그인이 assess 단계에는 `None` 을 내 고쳐 쓰지 않는다(casegen 「서류 쪽 이유는 c2 피드백이 None」 선례 ㉡ `tools/casegen/pack/pack.yaml` 31행). 「틀렸다고 다시 판정하라」는 압력이 생기지 않게.
③ **판정 탈락 고쳐 쓰기 없음**(`after_c2` = 0 — 계약 상수. 엔진이 파라미터 참조만 받으면 파라미터 `c2_retry` 기본 0·config 에 두지 않음). D2-0700 「엄격 검증」 — 탈락분은 버리고 닻을 더 쓴다.
④ **assess 단계 temperature 0**: 판정 칸과 같은 계약 상수(`JUDGE_SAMPLING` 꼴). 엔진은 지금 생성 샘플링을 단계 구분 없이 준다(`rt.gen_sampling(len(system)+len(user), len(unit.text))` — `packflow.py` 473행 ㉠) → **엔진 공백 ①**(§12): 단계 이름을 받는 생성 샘플링(묶음 `steps[].sampling: judge` 꼴). 엔진 판을 올리기 전에는 이 도구의 `gen_sampling` 이 단계를 알 수 없으므로 EG2 의 선행 일감.
⑤ 생성 칸은 단일 호출, 판정 칸은 도구 반복(D2-0486 ② — sftgen·casegen 과 같은 근거). 호출 칸 이름 `gen.write`·`gen.assess`·`judge`·`probe` 는 시드 식에 들어가므로 판 1 뒤 바꾸지 않는다.

### 4.1 생성 프롬프트(`prompts/write.user.txt` — 판 `egw-1`, skill `eg-base`)

시스템(요지 — 정본은 묶음 파일): 「당신은 법률 시험 문항의 **틀린 보기**를 만드는 출제 보조입니다. 주어진 원문 문장 하나에서 **법적 요점 한 곳만** 바꿔, 원문에 비추어 분명히 틀린 문장을 하나 쓰십시오.」

규칙(묶음 글 — 차례 그대로):
1. **바꾸는 곳은 한 군데** — 이어진 몇 어절(넷 이하) 안. 나머지는 원문과 글자·띄어쓰기·문장부호까지 같게.
2. 바꿀 요점의 종류를 하나 고름(닫힌 목록 `EG_KINDS_V1`): `agent` 주체·권한자 · `requirement` 요건·조건 · `effect` 효과·결론 · `term` 기간·기한·수치 · `scope` 범위·대상·예외 · `procedure` 절차·순서 · `concept` 정의·개념·용어 · `modality` 재량·의무.
3. **하지 말 것**: (가) 「않다·아니다·없다·못」을 넣어 틀리게 하기(부정 단순 삽입) (나) 원문의 부정만 걷어 내기 (다) 문장을 통째로 바꾸거나 다른 문장으로 갈아 끼우기 (라) 원문에 없는 사례·사람·사실을 덧붙이기 (마) 말투·어순·띄어쓰기만 바꾸기 (바) 상식만으로 틀림이 드러나는 엉뚱한 값(예: 「3일」→「300년」) (사) 「반드시·항상·언제나·모든·오직·만」 같은 단정어를 넣어 틀리게 하기 (아) **같은 법령·교재의 다른 문장(아래 「관련 문장」)으로 보면 맞는 말**이 되게 바꾸기.
4. 바꾼 문장은 혼자 읽혀도 자연스러운 법률·실무 문장이어야 함.
5. 바꿀 만한 법적 요점이 없으면(사실 서술·연혁·통계 등) 만들지 말고 `abstain: true`.

〔EJ1 판 3 — §20.1: 「하지 말 것」에 (자) 한 문장 안 모순 · (차) 동의어·조 번호만 · (카) 넓은 말↔좁은 말 을 더함(묶음 판 `egw-2`) · 결정 검사 `eg.repeat_word`·`eg.ref_only`·`eg.number_order`〕

사용자 턴: 원천 머리(법령 = 「<법령 이름> 제N조」 · 판례 = 「판례(판결요지)」 · 교재 = 「경찰대학 교재 「<책 이름>」 <절 제목>」 · 매뉴얼 = 「경찰 업무 매뉴얼 <절 제목>」) · 주제 글 · **원문 문장** · 앞뒤 문장(맥락 — 바꾸지 않음) · 관련 문장(이웃 8, 번호).

출력 스키마(`schemas/write.schema.json`, 최종 답 도구 `WriteOut`): `{abstain: bool, kind: EG_KINDS_V1 | null, from: str, to: str, statement: str, why_false: str}` — `abstain = true` 면 나머지 빈 값. `from`·`to`·`why_false` 는 검사·기록 재료일 뿐 판정 단계에 넘기지 않는다(눈 가림).

### 4.2 눈 가린 Qwen 판정(`prompts/assess.user.txt` — 판 `ega-1`)

「아래 **원문 문장**과 **관련 문장들**을 근거로 **진술**을 판단하십시오.」 — 원문 · 관련 문장(이웃 8, 번호) · 진술(= write 단계 `statement` 만). 「생성」·「바꾼」·「틀린 보기」 같은 말을 쓰지 않는다(작성자·의도 가림). 출력(`AssessOut`): `{label: same | false | undecidable, point: str, made_true_by: [번호], quote: str}` — `point` = 진술에서 원문과 어긋나는 구절, `made_true_by` = 진술을 참으로 만드는 관련 문장 번호, `quote` = 그 판단의 원문 근거 구절(원문 글 그대로).

### 4.3 gpt-oss 판정(`prompts/judge.user.txt` — 판 `egj-1`, 점검표 §6)

assess 와 같은 재료(원문 · 관련 문장 · 진술 — 이 칸도 `why_false`·`kind` 를 보지 않음) + 점검표. 최종 답(`JudgeOut`): `{verdict: pass | fail, label: same | false | undecidable, point, made_true_by: [번호], reasons: [EGJ_REASONS_V1], quotes: [{claim, quote}]}`. 판정 도구 = `verify_quote` 하나(원문 문장 안 인용 확인 — 엔진 공통 함수), 호출 상한 = 엔진 공통 파라미터 `judge_max_model_calls`. 코드가 인용을 다시 대조(`quote_recheck: true`).

〔EJ1 판 3 — §20.2: 두 판정 모두 결함 코드별 질문 `codes{ga, na, ma, ba, sa}` 를 답하고 채택 = 지금 조건 ∧ codes 모두 거짓(묶음 판 `ega-2`·~~`egj-2`~~ `egj-3`(EJ1-w 정정 — `egj-2` 는 EG2b 가 이미 씀, §20.9 ①) · 레코드 칸 불변)〕

## 5. 결정 검사 — `checks.yaml`(전부 `always: true` 탈락 검사, 단계별)

**write 단계**(실패 → 고쳐 쓰기 한 번, 그래도 실패 → `check_failed{stage: c1, step: write}`):

| 검사 | 무엇 | D2-0700 조건 |
|---|---|---|
| `eg.abstain` | `abstain = true` → 탈락(고쳐 쓰지 않음 — 피드백 None, 이름별로 셈) | 생성 품질(억지 변형 막기) |
| `eg.form` | 스키마 · `kind ∈ EG_KINDS_V1` · `statement`·`from`·`to` 비지 않음 | — |
| `eg.single_span` | **원문과 다른 곳 한 군데**: NFC 뒤 공백으로 어절을 나눠 어절 차이(`difflib.SequenceMatcher`, 자동 군더더기 끔)의 같지 않은 덩이가 **정확히 하나** · 원문 쪽 바뀐 어절 ≤ 4 · 새 쪽 ≤ 6(`EG_SPAN_V1`) · 바뀐 글자 ≤ 원문 글자의 40% · 덩이 밖 글은 바이트 같음(공백 하나 차이도 다른 곳으로 셈). 기록할 `edit.at` = 그 덩이의 원문 코드포인트 구간에서 앞뒤 공통 글자를 걷어 낸 최소 구간(`from`·`to` 도 그 구간 글) | ① 다른 곳 한 군데(기계) · 「문장 통째 바꾸기」 금지 |
| `eg.declared_match` | 모델이 적은 `from`·`to` 가 기계 차이 구간과 맞음(NFKC·공백 제거 뒤 포함 관계) — 어긋나면 모델이 무엇을 바꿨는지 스스로 모르는 것 | 생성 품질 |
| `eg.neg_not_added` | 부정 형태소 셈(trainset `EX_NEG_RE` 와 같은 규칙 — 「뿐(만) 아니라」·「아니라」 대조·「면할 수 없」 셈 밖)이 늘지 않음 | 「부정 단순 삽입」 금지 |
| `eg.neg_only` | 차이가 부정 표지를 걷어 낸 것뿐이면 탈락(그 꼴은 규칙판 `neg_drop` 이 이미 공급 — 생성 몫은 다른 요점으로) | 지름길(긍정문 = 거짓) 막기 |
| `eg.trivial` | 바뀐 글이 NFKC·공백·문장부호 제거 뒤 같음 · 차이가 조사 바꿈뿐(닫힌 목록 `EG_PARTICLES_V1` — 은/는·이/가·을/를·의·에/에서·와/과·로/으로) | 「말투만 바꾸기」 금지 |
| `eg.absolutizer` | `to` 에 단정어(`EX_CUE_TOKENS` 의 「반드시·항상·언제나·모든·만」 + 「오직·전혀·절대」)가 새로 들어감 | 낱말 지름길 |
| `eg.length` | 진술 40~200자(`EX_LEN_V1` 과 같은 창) · 원문 대비 글자 수 차 ≤ 20% | 길이 지름길 |
| `eg.number_scale` | 수치를 바꿨으면 새 값이 원 값의 1/10 ~ 10 배 안 · 단위 같음 | 「엉뚱한 값」 금지 |
| `eg.self_contained` | 진술 첫 낱말이 지시어·이음말 목록이 아님(trainset 자족성 목록과 같은 규칙 — 바꾼 곳이 문장 머리면 새로 생길 수 있음) | 혼자 읽힘 |

**assess 단계**(실패 → 고쳐 쓰기 없음, `check_failed{stage: c1, step: assess}`):

| 검사 | 무엇 | D2-0700 조건 |
|---|---|---|
| `eg.assess_false` | `label = false` | ② 판정 모델 하나째 「원문에 비추어 틀림」 |
| `eg.assess_elsewhere` | `made_true_by = []` | ③ 다른 문장이 참으로 만들지 않음(판정) |
| `eg.assess_point` | `point` 가 진술의 기계 차이 구간과 겹침(코드포인트) — 「다른 까닭으로 틀림」에 동의한 것을 거름 | ① 과 ② 의 짝 |
| `eg.assess_quote` | `quote` 가 원문 문장 안에 있음(NFC·공백 정규화 — 엔진 `verify_quote` 와 같은 함수) | 근거 원문 대조 |

**judge 칸**(gpt-oss — 엔진 판정 칸 규칙): `verdict = pass` **그리고** 코드 대조 `label = false` · `made_true_by = []` · `point` 가 차이 구간과 겹침 · 인용 재대조 통과일 때만 채택. 하나라도 어기면 `c2.<이유>`(엔진 꼴 — `c2.verdict_fail`·`c2.quote_missing`·`c2.no_quote`·`c2.parse`·`c2.judge_incomplete` + 이 도구 코드 대조 `c2.eg_label`·`c2.eg_elsewhere`·`c2.eg_point`).

## 6. 판정 점검표 — `checklists/judge.yaml`(판 `egj-1`)

항목(모두 「예」여야 `pass`): ① 진술은 원문에 비추어 **틀렸다**(원문과 같은 뜻이거나 원문만으로 판단할 수 없으면 아니오) ② 틀린 곳은 **한 군데**다 ③ 관련 문장 가운데 진술을 **참으로 만드는 문장이 없다**(같은 법령의 다른 조·같은 교재의 다른 대목이 그 말을 하는 경우 아니오) ④ 바뀐 것은 **법적·실무적 요점**이다(말투·조사·사소한 표현 아님) ⑤ 상식만으로 바로 틀림이 드러나는 **엉뚱한 값·말**이 아니다 ⑥ 진술은 혼자 읽혀도 뜻이 선다. 이유 코드 닫힌 목록 `EGJ_REASONS_V1 = {not_false, multi_point, true_elsewhere, trivial_change, implausible, not_self_contained, other}`(항목 ①~⑥ 순서 짝 + other). 인용 = 원문 문장 안 구절 1~3, 각 200자 안(sftgen·rephrase 판정 skill 과 같은 규칙 ㉡ 생성 공통 §G6.1 판 2.1).

〔EJ1 판 3 — §20.2: 점검표 판 ~~`egj-2`~~ 2(`checklists/judge.yaml` 의 `id: egj-checklist · version: 2` — EJ1-w 정정 §20.9 ①) · 이유 코드 `EGJ_REASONS_V2`〕

## 7. 망침 표본(판정 감도)

엔진 `probe` 칸 · 망침 플러그인 `eg.break_to_source` — 채택분 가운데 `sha256("probe:<seed>:<unit_id>")` 순 앞 `judge_probes`(엔진 공통 파라미터 — config `synth.generation.judge_probes`) 개의 진술을 **원문 문장 그대로**로 바꿔 같은 판정 칸(새 대화)에 보냄 → `pass` 가 나오면 「참을 틀림이라 함」. measure `examgen.judge_probe{n, caught, sensitivity}` — 기대 1.0. 산출에 실리지 않음(호출 기록 `cell = probe`). Qwen assess 단계의 같은 감도는 파일럿 시트(§10)의 두 판정 일치표로 본다.

## 8. 산출 타입 제안 — `exam_false_jsonl`(types.toml 반영은 구현 회차 EG3 — test-engineer 와 한 커밋)

```toml
[types.exam_false_jsonl]
status = "v1-draft"   # 생산자 examgen generate(docs/tools/examgen.md §8) — 소비자 trainset exam_gen(trainset.md §22.22.2)
provenance_class = "synthetic"
summary = "원문 한 문장의 법적 요점 한 곳을 모델이 틀리게 다시 쓴 거짓 진술 — 기계 차이 한 구간 + 두 판정 모델이 모두 「원문에 비추어 틀림」인 채택분만"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, meta{source, source_doc_id, unit_key, topic_key, subject, split, exposure_key}, anchor{key, doc_id, start, end, text}, statement, edit{kind, gen_kind, at[], from, to}, judges{assess{model, label, point, quote}, judge{model, outcome, label, point, reasons[], quotes[]}}, gen{unit_id, unit_key, chunk_sha256, use, pack{id, version, request_digest}, generator{name, family}, attempts, flags[]}}"
# judges.judge.outcome = 판정 칸 최종 답(pass | fail — 채택분은 pass 뿐). id = "egf:" + anchor.key + ":" + sha256(statement)[:16]. anchor = exam_pool_jsonl 의 문장(key = "<doc_id>#<start>-<end>", 정제 학습 뷰 글 [start, end) 코드포인트, NFC).
# edit.kind = "gen"(생산자 표의 닫힌 값 하나) · gen_kind ∈ 생산자 EG_KINDS_V1 · at = 원문 좌표 최소 차이 구간 · statement = anchor.text 의 at 구간을 to 로 바꾼 글.
# gen.chunk_sha256 = 원문 문서 학습 뷰 글 sha256(단위가 조각이 아니라 문장 — casegen 의 「원천 문서 본문 sha256」과 같은 뜻) · gen.unit_id = 닻 key.
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "egf.single_site",      # statement = anchor.text 에 edit 한 자리 바꿈을 적용한 글 · 어절 차이 덩이 하나 · 부정 셈이 늘지 않음 · 부정 걷기만이 아님
          "egf.judged_false",     # judges.assess.label = false · judges.judge.outcome = pass ∧ label = false · 두 made_true_by 빈 목록 · 두 point 가 at 과 겹침
          "egf.anchor_text"]      # anchor.text = 부모 exam_pool_jsonl 의 그 key 글과 바이트 같음
requires = ["gen.single_model", "gen.no_held_out",   # 생성 공통과 같은 뜻 — 소비자(trainset exam_gen)가 다시 셈
            "egf.single_site"]                         # 소비자: 받은 거짓 문장이 원문 한 자리 바꿈 — trainset 이 정제 원문으로 다시 셈(§22.22.2 ③)
```

## 9. 파라미터 · precheck · postcheck · measures · 오류

**파라미터**(pydantic — `[parameters]` 생성물, 엔진 `GenParamsBase` 를 이음): 엔진 공통 칸(sftgen.md §10 의 목록 그대로 — `registry`·`blocklist`·`reuse`·`model`·`paired_models`·`paired_model_specs`·`scope`·`loop_runner`·`judge_max_model_calls`·`judge_max_tokens`·`http_retries`·`abort_after_consecutive_failures`·`judge_probes`·`sampling`·`seed`·`engine`·`log_level`) + `pool`(입력) · `anchor_quota`(과목 → 닻 수 | null — null 이면 풀 전부, ← config `examgen.anchor_quota.<원천>`) · `share_tags_known`(mix 생산자 기록값 대조 짝 — trainset exam 과 같은 키).

**precheck**(전수): 엔진 공통(`pack.*`·`plugins.registered`·`params.implemented`·`endpoint.key_present`·`endpoint.roles`·`judge.paired`(판정 모델 ≠ 생성 모델 — D2-0453 ②)·`reuse.same_model`·`registry.version`·출력 자리 빔) · `inputs.pool_source`(풀의 원천 ∈ 네 원천 — 아니면 `source_not_allowed`) · `inputs.pool_registry_same`(풀을 지을 때의 보존 목록 = 이 run 의 `registry` — 다르면 `input_invalid`) · `inputs.rights`(B5 — 풀 산출의 권리 최솟값이 학습 허용) · `params.anchor_quota_subjects`(열쇠 ⊆ 과목 표 `EG_SUBJECTS_V1`).

**postcheck**: 엔진 공통 `gen.*`·`calls.*`(`calls.paired_routing` — judge·probe = gpt-oss, gen.write·gen.assess = Qwen) + 타입 checks(§8) + `eg.rederive`(호출 기록 재생으로 같은 레코드 — 엔진 `replay`).

**measures**: `examgen.counts{anchors, abstain, c1{<검사>: n}, assess{false, same, undecidable, elsewhere, point_miss}, judge{pass, fail{<이유>: n}}, adopted}` · `examgen.by{source, subject, gen_kind}{anchors, adopted}` · `examgen.agree{assess_false_judge_pass, assess_false_judge_fail, …}`(두 판정 일치표) · `examgen.span{from_eojeol, to_eojeol, chars}{p50, p90, max}` · `examgen.judge_probe` · 엔진 공통 `calls{gen, judge, probe}`·`tokens_by_cell`·`judge_calls_per_unit`.

**오류**(회복 재료 — 무엇이 / 왜 / 어떻게): 엔진 공통 이름 그대로(`endpoint_auth_failed`·`endpoint_unavailable`·`param_invalid`·`input_invalid`·`judge_self_judging`·`source_not_allowed`). 새 이름 없음. `input_invalid`(풀 보존 목록 다름)의 회복 글: 「거짓 문장의 재료 풀(`trainset exam_pool <원천>`)을 지을 때의 보존 목록이 이 실행과 다릅니다. 평가 보존 문장이 거짓 보기 재료로 새지 않게 같은 목록이어야 합니다. 풀 단계를 지금 보존 목록으로 다시 돌린 뒤 이 단계를 다시 돌립니다.」

**네트워크**: tool.toml `[commands.generate] network = true` + config `compute.network_stages` 에 이 도구 단계 이름(우리 끝점만 — 네트워크 단계 상시 승인 D2-0479 ②). 끝점 = `pmodel.toml [endpoints."qwen3-5-122b-a10b"]`(생성·assess) · `[endpoints."gpt-oss-120b"]`(판정·망침 — config `synth.generation.cross_judge.pairs` 의 한 쌍 그대로 ㉡). precheck `network.endpoint_only`(엔진 공통 — 끝점 밖 연결 0).

## 10. 시범 · 검수 · 넓히기(D2-0700 ⑥ · D2-0694)

1. **시범**: 원천 갈래(법령·판례·교재·매뉴얼)마다 채택 문항 약 200 을 목표로 `pmodel run examgen_<원천> --limit <닻 수>` — 닻 수 어림 = 200 × 1.67(문항당 거짓 보기 — 부정 발문 2/3 × 1 + 긍정 1/3 × 3) ÷ (채택률 × 문항 짓기 수율) ≈ **약 1,200**[추론 — 채택률 0.45 · 수율 0.65 가정, 시범이 잼]. **「시범 200」을 갈래마다 200 으로 읽었다**(합 200 이면 갈래 넷 × 표본 80 을 뽑을 수 없음 — §13 ③ 확인 요청).
2. `trainset exam_gen <원천>`(시범 산출 입력, 판정 파일 없음 → 전부 보류 — 규칙판 T12 흐름) → `trainset sheet --frame exam_gen_item`(갈래마다 표본 80 — sha256 순) → 두 에이전트(서로 다른 모델)가 정답을 보지 않고 먼저 풀고(독립 풀이) 결함 판정 — 결함 = 규칙판 §22.9 ② (가)~(라) + **(마) 거짓 보기가 법적 요점이 아니라 사소한 차이 (바) 거짓 보기가 상식만으로 드러남 (사) 참 보기(교재·매뉴얼)가 지금 법·현행 실무와 다름** · 어느 한쪽이라도 결함이면 결함(엄한 쪽).
3. **채택 = 표본 80 · Wilson 95% 상한 ≤ 5%**(D2-0694 — 결함 0 이면 4.6% 통과, 1 이면 6.7% 탈락 ㉡ 조사 문서 §4). 통과한 갈래만 판정 파일 경로·sha 를 config 에 적고 넓힘(`examgen` 전체 → `trainset exam_gen` 전체). 탈락 갈래: 묶음 프롬프트·검사를 고쳐 판 올림 → 새 시범·새 시트로 한 번 더 → 그래도 탈락이면 그 갈래는 이 판에서 뺌(규칙판 재검수와 같은 흐름).
   〔EJ1·EX2 판 올림 — 결함 종류 둘(정답 ≤ 0.05 · 쉬움 ≤ 0.20 — D2-0723 ①)은 trainset.md §22.32.1, 시범 전에 판정 탐지력 보정(§20.3)을 먼저 통과해야 함〕
4. 판정 일치표(`examgen.agree`)와 시트의 결함 행을 대조해 「두 판정 모두 통과했는데 결함」의 꼴을 보고에 적음(다음 판 점검표 재료).
5. 난이도 확인(GPU — 규칙판 §22.9 ③ 기준 그대로, EX-gpu 회차와 함께).

## 11. 양 · 시간 어림

| 잼 | 값 |
|---|---|
| 참 후보 문장(교재 24편) | 약 **2.2만**(문장 4.07만 중 — 길이 40~200·지시어 머리·「그림·표·사례·앞서」 지시 뺌) ㉠ 2026-11-26 승인 판 `output/prep/police-textbook-md-clean/4489cb67d533` 을 잠정 규칙으로 셈(스크립트 `/tmp/exgen_est/count.py`, 저장소 밖 일회성) |
| 참 후보 문장(매뉴얼 1,283 문서) | 약 **9.7만**(17.4만 중) ㉠ 같은 법, `police-manual-md-clean/bcda124b72fa` |
| (참고) 수사 교재 2편 | 991 ㉠ — 넣지 않음(§3) |
| 법령 · 판례 묶음에 든 참 문장 | 13,475 · 10,049 ㉡ trainset.md §22.20 건조 실행 표(EX1c) |
| 잠정 규칙과 §22.22.1 정식 규칙의 차 | 교재·매뉴얼은 의견·연혁·통계 문장(`opinion`·`time_bound`)과 조문 번호 든 문장(`statute_ref_tb`)을 더 뺌 → 위 수의 5~7 할[추론 — EG1 건조 실행이 잼] |

문항 어림[추론]: 목표 **생성 몫 약 5,000 문항**(규칙판 547 과 합쳐 D2-0695 의 4천~7천 범위) → 채택 거짓 문장 ≈ 5,000 × 1.67 ≈ 8,400 → 닻 ≈ 8,400 ÷ (채택률 0.3~0.6 × 문항 짓기 수율 0.5~0.8) ≈ **1.7만~5.6만**(풀 합 약 14만 — 재료는 넉넉, 묶는 쪽은 과목 몫). 수율 가정의 근거: 규칙판은 어휘 관문이 판례 닻 9,865 가운데 9,587 을 거부 ㉡ §22.20 — 생성 거짓은 바뀌는 낱말이 모델마다 흩어져 그보다 덜 묶일 것으로 보나 재지 않았다 → 시범의 첫 잼.

호출·시간[추론]: 닻 하나 = 생성 약 1.2(C1 고쳐 쓰기 포함) + assess 약 0.8(쓰기 통과분) + 판정 약 0.6(assess 통과분, 도구 반복 평균 1.0 호출 가정) ≈ **2.6 호출** → 4.4만~14.6만 호출. 처리량 기준 = 매뉴얼 대량 시간당 약 6,900 호출(㉢ — 장부 D2-0518 행 직접 확인; 판정 호출 섞인 값) → **약 7~21 시간**(끝점 둘 병렬, GPU 회차 아님). 시범(갈래 넷 × 닻 약 1,200 ≈ 1.25만 호출) ≈ **약 2 시간**. 호출당 입력 약 1.5천·출력 약 0.2천 토큰[추론 — 이웃 8 문장이 입력의 대부분].

과목 몫: 목표 = 기출 과목 분포(D2-0700 — 헌법·경찰학·형사법·형사소송법·형법·경찰행정학·경찰실무·범죄학). 값은 조율자가 개발 기출의 **과목 칸 집계**(문항 글을 읽지 않는 메타 셈)로 config `examgen.subject_targets` 에 옮김 — 이 회차는 값을 쓰지 않는다. 닻 몫(`examgen.anchor_quota.<원천>`) = 목표 ÷ 시범에서 잰 갈래·과목별 채택·수율(조율자가 시범 보고 뒤 정함). **범죄학**은 전용 교재가 없다(교재 24편 가운데 「범죄자 프로파일링」 정도 ㉠ 제목 목록) — 몫이 비어도 막지 않고 measure 로 보고.

## 12. 구현 회차 · 수용 시험 · 영향받는 것

| 회차 | 맡음 | 내용 | 어림 |
|---|---|---|---|
| **EG0**(이 문서 + trainset §22.22) | contract-designer | 계약 문안 | 끝 |
| **EG1** | tool-builder trainset | `exam_pool`(§22.22.1 — 법령·판례는 지금 `ex-true-3`·주제 함수 그대로, 교재·매뉴얼 새 규칙 `ex-true-tb-1`, 이웃 8, 과목 표) · `exam_gen`(§22.22.2 — 지금 `exam` 문항 짓기 길에 「거짓 공급 = 받은 거짓 문장」 갈래만 더함) · `sheet --frame exam_gen_item` · 건조 실행(풀은 실데이터 넷, `exam_gen` 은 가짜 거짓 산출 — 그림자 출력 루트) · 호환 증명(기존 명령 content_id 같음). **선행**: 지금 도는 trainset 회차가 들어간 뒤 | 1.5~2 실작업일 |
| **EG2e** | tool-builder(엔진 판) | 엔진 공백 ① 단계별 생성 샘플링(`steps[].sampling: judge`) · ② 주 입력이 `exam_pool_jsonl` 인 단위(엔진 `GenTool.main_input` — casegen 의 문서 입력 gc-13 꼴로 받는지 확인, 안 되면 같은 꼴로 넓힘) · 동기화 명령으로 examgen 사본만 | 0.3 실작업일 |
| **EG2** | tool-builder examgen(새 도구) | 엔진 §E4.6 의 파일 목록 · 묶음 `sft-exam`(프롬프트 셋·스키마 셋·`checks.yaml`·점검표·skill `eg-base`) · 플러그인(`eg.units`·`eg.context`·검사 §5·`eg.c1_feedback`(assess 에 None)·`eg.record`·`eg.break_to_source`) · `fake` 엔진 건조 실행 · 풀 fixture 로 EG1 과 나란히 | 1.5~2 실작업일 |
| **EG3** | test-engineer | 수용 시험(아래) · types 셋(`exam_pool_jsonl`·`exam_false_jsonl`·`exam_gen_sft_jsonl`) 한 커밋 · 분야 어휘 0 · tool.toml ↔ 스키마 | 0.7 실작업일 |
| **EG4** | tool-builder mix | `typechecks.IS_A` 에 `exam_gen_sft_jsonl: synthetic_sft_jsonl` 한 줄 · `gen.unit_lineage` 의 **문서 단위 갈래**(조각이 아니라 문서 sha — casegen 회차 MX 와 같은 공백, 한 번에) · 생산자 기록값 대조 짝에 trainset `exam_gen` 의 `share_tags_known` | 0.3 실작업일 |
| **EG-w** | contract-designer | 레시피 단계(원천 넷 × {`trainset_exam_pool_*`·`examgen_*`(each_model Qwen, network)·`trainset_exam_gen_sheet_*`·`trainset_exam_gen_*`}) · config 실키(§11 · trainset §22.22.5) · `compute.network_stages` · 혼합 `sft_main`·`sft_instruct_start` 의 `generated` 에 산출 넷 | 0.3 실작업일 |
| **EG-pilot** | 조율자(`pmodel run`) + 두 판정 에이전트 | §10 — 시범(끝점 약 2 시간) · 시트 4 갈래 × 80 × 판정 2 · 보고 → 사람 | 0.7 실작업일 |
| **EG-bulk** | 조율자 | 통과 갈래만 전체(끝점 약 7~21 시간[추론]) → 승인 → 혼합 | — |

tool-builder 일감 합 ≈ **3.5~4.5 실작업일**(EG1 + EG2e + EG2 + EG4). 줄이는 길: EG1 의 `exam_gen` 은 새 문항 짓기를 쓰지 않고 `exam` 의 고르기·지름길·관문 함수를 그대로 부름(거짓 공급만 바꿈) — 새 코드는 교재·매뉴얼 자르기 · 풀 산출 · 거짓 산출 읽기 · 생성 계보 사후 검사뿐.

**수용 시험**(test-engineer — 구현자와 분리, 음성 대조 = 일부러 깨뜨려 잡히는지):

| # | 시험 | 음성 대조(잡혀야 함) |
|---|---|---|
| TS-EG1 | 한 군데 차이 | 두 곳 바꾼 진술 · 공백만 다른 진술 · 조사만 바꾼 진술 · 문장 절반 이상 바꾼 진술 → `eg.single_span`·`eg.trivial` |
| TS-EG2 | 부정·단정어 | 「않는다」를 넣은 진술 → `eg.neg_not_added` · 부정만 걷은 진술 → `eg.neg_only` · 「반드시」를 넣은 진술 → `eg.absolutizer` · 「3일 → 300년」 → `eg.number_scale` |
| TS-EG3 | 눈 가림 | assess·judge 요청 바이트에 `why_false`·`kind` 글이 없음(가짜 엔진 요청 기록으로) |
| TS-EG4 | 고쳐 쓰기 없음 | assess `same` → 그 단위 호출 수 = 생성 1 + assess 1(고쳐 쓰기 0) · 판정 `fail` → 판정 뒤 생성 호출 0 |
| TS-EG5 | 두 판정 AND | assess `false` + 판정 `fail` → 탈락 · assess `same` + 판정 `pass` → 탈락(판정 칸에 가지 않음) · 판정 `pass` 인데 `made_true_by` 비지 않음 → `c2.eg_elsewhere` · `point` 가 차이 구간 밖 → `c2.eg_point`·`eg.assess_point` |
| TS-EG6 | 인용 | 원문에 없는 `quote` → `eg.assess_quote`·`c2.quote_missing` |
| TS-EG7 | 산출 꼴 | `statement` ≠ 원문 + 한 자리 바꿈 레코드 → `egf.single_site` · 판정 칸 빈 레코드 → `egf.judged_false` |
| TS-EG8 | 망침 표본 | 원문 그대로 진술에 `pass` 를 내는 가짜 판정 → `judge_probe.sensitivity` < 1 로 보고 |
| TS-EG9 | 끝점·네트워크 | 판정 모델 = 생성 모델 → `judge_self_judging` · 끝점 밖 연결 0(GN-07 꼴) |
| TS-EG10 | 결정성 | 같은 입력·같은 가짜 엔진 두 번 → 레코드 바이트 같음 · `replay` 재생 같음 |
| TS-EG11 | trainset 쪽(§22.22) | §22.22.6 표 |

**영향받는 도구**(조율자 통지용): **trainset**(EG1 — 명령 둘 + 시트 틀 하나, 기존 명령 호환) · **examgen**(새) · **mix**(EG4 — is_a 한 줄 · 문서 단위 계보 갈래 · 대조 짝) · 엔진 `packages/pmodel-gen`(EG2e — 동기화는 examgen 만, 다른 생성 도구 사본은 그대로라 낡음 없음) · respgen·sft(없음 — mix 의 생성 역할은 응답 꼴 검사 밖이고 응답은 결정적 틀 ㉠ `sftmix.py` 1660행 「`x.role == "human"` 일 때만」) · eval(EX-gpu 때 난이도 확인 — 규칙판과 같은 경로) · spine(없음).

## 13. 조율자 확인 요청(고르지 않음 — 결정 문구 해석)

| # | 무엇 | 이 문안의 읽기 | 다르게 읽으면 |
|---|---|---|---|
| ① | 「판정 모델 둘」 | gpt-oss(판정 칸) + Qwen(눈 가린 새 요청 — 생성 모델과 같은 모델) — 끝점 둘·판정 역할 상한 1 안에서 가능한 유일한 서로 다른 두 모델 | 생성 모델과 다른 모델 둘이 필요하면: 셋째 끝점 서빙 + spine 끝점 목록(엔진 Q-E8) + 판정 역할 상한 예외(D2-0478 이 지운 「두 모델 동시」를 되살림 — 사람 결정) |
| ② | 「참 보기 3 · 거짓 보기 1」과 「긍정 발문 약 1/3」 | 부정 발문 문항 = 참 3 + 거짓 1, 긍정 발문 문항 = 참 1 + **거짓 3**(거짓 셋 모두 같은 채택 조건) — 결정 문구는 부정 발문 꼴을 적은 것으로 읽음 | 생성 거짓을 문항당 하나로 묶으면 긍정 발문 문항을 지을 수 없음 → 발문 비율(약 2/3 : 1/3, D2-0689 실측 방향)을 포기해야 함 |
| ③ | 「시범 200」 | 원천 갈래마다 약 200 문항(표본 80 을 뽑을 모집단) | 합 200 이면 갈래 넷 × 80 = 320 표본을 못 뽑음 |
| ④ | 생성 몫의 혼합 자리 | mix 의 **생성** 역할(생성분 상한 `sft.mix.generated_share_max` — D2-0501 에 듦). 규칙판 처분 「경찰 몫 안에서 전부 넣음」(D2-0695 [라])은 규칙판(사람 저작 역할)에 대한 것 | 생성 몫도 「반드시 넣음」으로 하려면 생성분 상한과 부딪힘 → 사람 결정 |

## 14. 장부에 올릴 「설계 범위 안의 결정」 후보(조율자 기록용)

1. 새 도구 `examgen`(묶음 `sft-exam`) + trainset 새 명령 `exam_pool`·`exam_gen` — 생성은 새 도구, 규칙은 trainset 한 벌(§1).
2. 판정 둘 = Qwen 눈 가린 둘째 단계 + gpt-oss 판정 칸, AND · assess·판정 탈락 고쳐 쓰기 0(§4 ①~③).
3. 기계 「한 군데」 = 어절 차이 덩이 하나(원문 ≤ 4 · 새 ≤ 6 어절 · 글자 40% 이하) · 부정 넣기·부정만 걷기·조사만·단정어·길이 20%·수치 10 배 금지(§5).
4. 새 타입 셋 — `exam_pool_jsonl`(derived) · `exam_false_jsonl`(synthetic) · `exam_gen_sft_jsonl`(synthetic, is_a `synthetic_sft_jsonl` — mix 생성 역할·생성분 상한에 셈).
5. 원천 = 법령(헌법 포함)·판례·경찰대학 교재·경찰 업무 매뉴얼, 수사 교재(사건기록)는 뺌(§3).
6. 검수 갈래 = 원천(D2-0700 「꼴(원천 갈래)마다」) · 결함 항목에 (마)(바)(사) 더함(§10).

## 15. v1 · 선행 연구(원칙 11 — 짧게)

- **v1**(D2-0054): §22.15 가 옮긴 기록(㉢ — `dsm/pipeline/stages/s03_augment/_s03lib/derive.py` 「f_mcq4」·`prompts/f_mcq4.yaml` `distractor_policy` — 규칙판 회차 기록) — v1 은 모델이 오답을 고르는 경로를 버렸다. 이 도구는 오답(거짓 보기)을 모델이 **쓰되** 「원문 한 자리」·두 판정·관문으로 묶는다 — v1 이 버린 까닭(근거 없는 오답)을 원문 차이 구간 기록으로 막는 차이. EG2 구현 전에 tool-builder 가 v1 의 그 두 파일을 직접 읽는다.
- **COLIEE 과제 4**(조사 문서 §4 ㉡): 시험 보기 = 원문 대조 가능한 참/거짓 문장 — 같은 구조.
- **Schuster et al. 2019**(부정 표현 ↔ 반박 상관): `eg.neg_not_added`·`eg.neg_only`.
- **Balepur et al. 2024**(보기만 기준선): trainset 겉모양 기준선·어휘 학습 자를 그대로(§22.22.2).
- **Moore et al. 2023 · BenchMarker 2026**(LLM 오답이 「정답 둘」·「말 안 되는 오답」을 만듦 — 조사 2026-11-19 ㉡): 점검표 ③(다른 문장이 참으로 만듦)·⑤(엉뚱함)와 결함 (마)(바)의 근거.
- **Panickssery 2024**(자기 선호): §4 ① — Qwen 판정을 AND 의 한쪽으로만 씀.

## 16. 구현 회차 EG2e·EG2 기록(2026-11-26 — tool-builder, 원격 호출 0·가짜 엔진만)

### 16.1 한 것

| 회차 | 무엇 | 자리 |
|---|---|---|
| **EG2e** 엔진 판 gc-14 | ① 단계별 생성 샘플링 `steps[].sampling: judge`(그 단계는 생성 모델이 부르되 판정 칸 계약 상수 — temperature 0) ② 판정 칸 코드 대조 플러그인 종류 `judge_check`(검사 쪽 — 판정 pass 를 도구 규칙 이름 `c2.<이름>` 으로 내림) ③ C1 피드백 플러그인이 None 을 내면 고쳐 쓰지 않음(§4 ②·§5 eg.abstain 의 전제). 주 입력이 `exam_pool_jsonl` 인 단위는 gc-13 `GenTool.main_input` 으로 이미 됨(엔진 변경 없음) | `packages/pmodel-gen`(packflow·flow·pack·registry·`__init__`) · 시험 `tests/test_step_sampling_gc14.py`(9 — 음성 대조: 모르는 샘플링 표지 → pack_invalid, 플러그인 없는 묶음은 옛 동작) · `RELEASES.json` gc-14 · 사본 동기화는 **examgen 만**(다른 생성 도구 사본은 gc-11~13 그대로 — 낡음 없음) |
| **EG2** 새 도구 | 묶음 `sft-exam` 판 1(프롬프트 셋 egw-1·ega-1·egj-1 · 스키마 셋 · `checks.yaml` 15 · 점검표 egj-1 · skill eg-base·ega-base·egj-base) · 플러그인(`eg.units`·`eg.context`·검사 15·`eg.c1_feedback`·`eg.judge_check`·`eg.break_to_source`·`eg.record`) · precheck(엔진 공통 + `params.not_accepted`·`params.anchor_quota_subjects`·`judge.paired`(같은 모델이면 judge_self_judging)·`inputs.pool_source`·`inputs.pool_registry_same`·`inputs.rights`) · postcheck(타입 checks + requires + 엔진 공통 + `eg.rederive`·`eg.ledger_matches`·`eg.checks_ran`) · measures(§9 + `examgen.anchors`) · 가짜 엔진(`fakeeg.py` — 쓰기·판정 단계·판정 칸 손잡이) · tool.toml(parameters 생성물) | `tools/examgen/**` |
| types | `exam_pool_jsonl`·`exam_false_jsonl` 블록을 계약 문안대로(EG3 test-engineer 소유 표시) | `packages/pmodel-core/src/pmodel_core/spec/types.toml` |

### 16.2 계약과 다르게 한 곳 · 계약 질문(조율자 확인 요청 — 고르지 않은 것은 선택지만)

1. **types 의 checks·requires 겹침**: 계약 문안(§8 · trainset §22.22.1 ⑥)은 `egf.single_site`·`pool.anchor_text` 를 checks 와 requires 양쪽에 적었으나 계약 시험 `test_check_names_unique_and_well_formed`(checks ∩ requires = ∅)가 막음 → **requires 에만** 둠(requires ⊆ 생산자 postcheck 규칙이 생산자 검사를 강제하므로 뜻 같음). 다른 길: (b) checks 에만 두고 소비자 재검사는 trainset 계약 문장으로만 (c) 계약 시험 규칙을 바꿈. EG3 확인 요청.
2. **`gen.chunk_sha256`**: 계약 §8 주석은 「원문 문서 학습 뷰 글 sha256」인데 이 도구 입력(풀)에는 문서 글이 없음 → **원문 문장(닻 글) sha256**(단위 열쇠 입력과 같은 값)으로 적음. 다른 길: (a) 풀 레코드가 문서 sha 칸을 가짐(EG1 — 지금 싸다) (b) examgen 이 정제 입력을 더 받음(계약 입력 변경) (c) 지금대로 두고 mix EG4 의 문서 단위 계보 갈래가 문장 sha 로 대조. EG4 가 정할 일과 맞물림.
3. **「만들지 않음」(abstain)**: 계약 §4.1 「나머지 빈 값」대로 진술을 비우면 엔진 내장 빈 양식 검사(c1.empty_form)가 먼저 걸려 묶음 검사가 돌지 않아 `eg.abstain` 이름으로 셀 수 없음 → 프롬프트·스키마가 진술에 「만들지 않음」을 적게 함, `kind` 는 `none`(엔진 스키마 검사기가 null 합집합을 모름). 모델이 빈 진술을 내도 고쳐 쓰지 않고(피드백 None) measure `examgen.counts.abstain` 은 호출 기록에서 셈.
4. **원천 머리 글**: §4.1 의 「<법령 이름> 제N조」·「「<책 이름>」 <절 제목>」을 지을 칸이 풀 레코드에 `topic_label` 하나뿐 → 머리 = 법령 `topic_label` · 교재 「경찰대학 교재 <topic_label>」 · 매뉴얼 「경찰 업무 매뉴얼 <topic_label>」 · 판례 「판례(판결요지)」. EG1 이 `topic_label` 에 법령 이름·조와 책 이름을 담는지 확인 요청.
5. **망침 표본**: 판정 칸 코드 대조(`c2.eg_*`)는 판정 칸에만 걸고 망침 칸은 판정의 pass/fail 그대로 감도를 셈(§7 「pass 가 나오면」 글자 그대로).
6. **`eg.rederive`**: 엔진 재생(replay run)이 아니라 단위 장부의 마지막 쓰기·판정 단계·판정 칸 응답에서 레코드(진술 정리·한 자리 차이·두 판정 칸)를 다시 지어 대조. 엔진 replay 로 같은 산출을 내는 것은 `engine = replay` 실행으로 따로 확인할 수 있음.
7. `registry_final`(§3 괄호)은 받지 않음 — 엔진 공통 칸이 아님. 필요하면 계약에서 역할을 확정.

### 16.3 설계 범위 안의 결정(장부 기록 요청)

- 눈 가린 판정 단계의 글 칸 = `label`(구조 출력 칸 — 엔진 내장 검사가 짧은 판정 글을 빈 양식으로 보지 않게). 판정 칸의 「후보」 자리는 쓰기 단계 진술(문맥 플러그인이 덮음).
- 한 자리 차이 셈: 어절 덩이 하나 + 덩이 밖 바이트 같음은 「최소 구간이 덩이(앞뒤 공백 포함) 안」으로 셈 · 바뀐 글자 = 최소 구간 원문·새 쪽의 긴 쪽 ≤ 원문 40% · 수치·조사 대조는 어절 덩이 글로(최소 구간은 「3일 → 300년」에서 「일 → 00년」처럼 낱말을 자름).
- 부정 걷기만(`eg.neg_only`): 부정 셈이 줄고, 바뀐 덩이에서 부정 표지(앞 「지」 포함)를 걷고 「없」→「있」으로 둔 자모 거리 ≤ 3 → 걷기만. 「적용되지 아니한다 → 적용된다」·「할 수 없다 → 할 수 있다」를 잡고 「당사자 → 피해자」는 안 잡음(시험 고정).
- 닻 고르기: 과목 층마다 sha256(eganc:seed:열쇠) 순 앞 몫 → 같은 순으로 앞 limit. 고르지 않은 닻은 장부 줄 없음, 보존·원천 밖 닻은 건너뜀 줄.
- 부정 셈·자족성 목록·단정어 셈은 trainset `examrules.py` 사본(도구끼리 import 금지) — trainset 쪽을 고치면 이 사본도(시험 `test_neg_regex_copy_matches_trainset_rule`).

### 16.4 v1 에서 가져온 것 / 버린 것(D2-0054 — `dsm/pipeline/stages/s03_augment/prompts/f_mcq4.yaml`·`_s03lib/derive.py` 직접 읽음)

- **가져온 것(사고 → 자동 검사)**: v1 은 모델이 오답 글을 자유로 지으면 「길이·말투가 갈려 그 자체가 단서」(무맥락 초과 +29.3%, 보기 길이 편향 75.4% — f_mcq4 주석 ㉡)였고, 그래서 오답을 코드가 고르게(`distractor_policy.supplied_by: code`)·값 치환(「숫자만 다른 같은 문장」) 쪽으로 갔다. 이 도구는 모델이 거짓을 **쓰되** 같은 원인을 기계 검사로 막음 — 한 자리 차이(어절 ≤4·≤6)·길이 차 ≤20%·단정어·부정 넣기 금지·수치 10배(v1 「조문 번호를 바꾸면 법 지식으로 고를 수 있다」와 같은 취지의 엉뚱한 값 막기). 어휘 학습 자·겉모양 기준선은 trainset `exam_gen` 이 그대로(§22.22.2 ④).
- **가져온 것(동작)**: 「정답 위치는 코드가 정함」(v1 option_order.shuffled_by: code) — 이 도구는 문항을 짓지 않고 trainset 규칙판 길(정답 자리 해시)이 맡음.
- **버린 것**: 오답 후보 풀에서 번호로 고르기(v1 forward) — 원문 한 문장의 참/거짓 꼴(기출 서술문)과 맞지 않음. KB 인접 죄명 오답 — v1 이 「발문만 보고 고를 수 있다」고 스스로 기록. 풀 하한 계약값(6 ↔ 4 왕복) — 이 도구는 닻마다 독립.

### 16.5 가짜 엔진 건조 실행(지어낸 법령꼴 문장 7 — 봉인 문항·기출 글 열람 0)

기본 손잡이: 닻 7 = 보존 문서 1(건너뜀 `held_out`) + 생성 6 → **채택 6**, 망침 표본 4/4 잡음(감도 1.0), 단독 postcheck 두 산출 모두 통과. 손잡이별 탈락(시험 `tests/test_generate.py`): 두 곳 바꿈·통째 바꿈 → `eg.single_span` · 조사만 → `eg.trivial` · 부정 넣기 → `eg.neg_not_added` · 「반드시」 → `eg.absolutizer` · from/to 엉뚱 → `eg.declared_match` · 「그러나」 머리 → `eg.self_contained` · 「30일 → 3000년」 → `eg.number_scale` · 만들지 않음 → `eg.abstain`(호출 = 쓰기 1, 고쳐 쓰기 0) · 눈 가린 판정 same → `eg.assess_false`(호출 = 쓰기 1 + 판정 단계 1, 판정 칸 0) · elsewhere·off_point·bad_quote → `eg.assess_elsewhere`·`eg.assess_point`·`eg.assess_quote` · 판정 fail → `c2.verdict_fail` · 판정 pass 인데 label same·made_true_by 있음·point 밖 → `c2.eg_label`·`c2.eg_elsewhere`·`c2.eg_point` · 원문에 없는 인용 → `c2.quote_missing` · 이웃에 진술과 같은 문장 → `eg.assess_elsewhere` · 늘 pass 판정 → 감도 0.0 보고(멈추지 않음). 시작 전 거부: 판정 모델 = 생성 모델 → `judge_self_judging` · 풀 보존 목록 다름 → `input_invalid`(inputs.pool_registry_same) · 수사 교재 원천 → `source_not_allowed`. 같은 입력 두 번 → 레코드 바이트 같음. 보낸 호출 10 뒤 죽였다가 같은 명령 → 이어 받아 채택 6.

### 16.6 data-engineer 검증(같은 회차) 뒤 고친 것 · 남긴 것

구조·수지(풀 7 = 장부 7, generated 6 = 레코드 6, statement 복원 6/6, 호출·토큰 재합산)는 결함 0. 실데이터 독립 자(승인 법령·판례 정제 44 문장 — 봉인 몫 아님)에 규칙·손 바꿈을 대 본 결과로 고친 것:

- **A 조사 오탐** — 「지급받은 → 지급받을」처럼 동사·형용사 어간 뒤 은·는·을·이(관형사형·명사형 어미)를 조사로 걷어 `eg.trivial` 로 막던 것 → 어간 끝 목록 뒤에서는 걷지 않음(시험 고정).
- **B·B2 단위** — 닫힌 단위 목록 밖(mm·km)을 「단위 없음」끼리 같다고 보던 것 → 영문 1~4 자·㎡ 등 더함 · 숫자와 단위 사이 공백을 건너뛰지 않음(「10 초과」의 「초」).
- **J 전부 탈락 run 의 사후 검사** — 앞 검사 탈락으로 뒤 검사가 skip 인 시도만 모인 run(전부 「만들지 않음」)이 `eg.checks_ran` 에 걸려 산출이 막히던 것 → 어느 검사든 탈락한 시도는 도달로 세지 않음.
- **measures** — `counts.c1` 은 첫 탈락 이유 하나(장부 dropped 와 같은 셈) · `assess.point_miss` 는 label = false 일 때만 · `by.gen_kind` 는 채택 수만(닻 수 0 을 적지 않음) · `anchors.not_chosen`(풀 = 장부 줄 + 고르지 않은 닻) · `c1_pass_first` 문안에 「엔진 공통 셈 — 첫 단계(쓰기) 첫 시도만」을 밝힘.
- 결정 검사 판은 eg-check-1 그대로(산출이 아직 없음 — 첫 실생성 전 고침).

남긴 것(설계 사실 또는 사람·계약 몫 — 시범 시트에서 볼 것):
- **효과 뒤집기 막힘**: 「적용한다 → 적용하지 않는다」 같은 가장 자연스러운 법률 거짓이 계약의 부정 넣기 금지(`eg.neg_not_added`)로 구조적으로 안 나옴 → 생성 몫이 주체·기간·양태 쪽으로 쏠림. 계약 그대로(D2-0700 「부정 단순 삽입」 금지).
- **인접 두 곳**: 어절 4·6 안에서 수치와 방향이 함께 바뀜(「20퍼센트 이하 → 40퍼센트 이상」)은 기계로는 한 군데 — 판정 점검표 ②(`multi_point`)에 맡김. 시범 시트에서 그 판정 몫을 따로 볼 것.
- **10 배 경계**: 「15일 → 150일」·「제42조 → 제420조」는 계약 문안(1/10~10 배 안)대로 통과. 좁힐지는 사람 변수 후보 — 시범 시트의 「상식만으로 드러남」 결함 비율을 보고 정할 것.
- **닫힌 목록이 놓치는 꼴**: 말투(「있다 → 있습니다」)·조사 「에게는 → 는」·부정 표지 「안」 — 앞 둘은 판정 몫, 뒤 둘은 trainset `examrules` 사본과 한 번에 정할 일.
- **edit 최소 구간**: 「이상 → 이하」가 `상 → 하`, 「15일 → 150일」이 `'' → 0`(삽입)으로 기록됨 — 계약 §5 문안(앞뒤 공통 글자를 걷은 최소 구간) 그대로지만 사람이 읽는 표시로는 뜻이 없음. trainset `exam_gen` 의 해설 줄(「<to>」가 아니라 「<from>」)이 이 칸을 쓰면 어절 덩이 글(egrules `Diff.frm_block`·`to_block`)이 필요할 수 있음 — EG1 확인 요청.
- `gen.attempts` = 그 닻의 시도 줄 수(쓰기 + 눈 가린 판정 단계 — casegen 과 같은 셈). 고쳐 쓰기 없이 채택되면 2.

## 17. 구현 회차 EG2b — 보정 셋(2026-11-26 — tool-builder, 조율자 처분 D2-0703 ①②③, 원격 호출 0·가짜 엔진만 · 계약 판 2)

> **봉인 규칙**: 봉인 평가 몫·개발 기출 299·505 의 원천 파일·문항 글을 읽지 않았고 2026 기출 내용을 쓰지 않았다. 실데이터 눈 확인은 승인 정제 원천(매뉴얼 문서 머리·풀 문장)만.

### 17.1 고친 것

| # | 무엇 | 어떻게 | 자리 |
|---|---|---|---|
| ① 계보 | `gen.chunk_sha256` 이 닻 문장 sha 라 trainset `exam_gen` 의 `gen.unit_lineage`(계약 글자 — 문서 학습 뷰 글 sha)가 실패(§16.2 ② · trainset §22.27 ①) | 풀 레코드 `meta.doc_sha256`(EG1 이 지음)을 그대로 옮김(레코드 판 egf-2). 시작 전 `inputs.pool_doc_sha`(칸 없는 옛 풀 → input_invalid) · 사후 `gen.unit_lineage` 가 부모 풀의 그 칸과 대조. 단위 열쇠 입력은 그대로 닻 문장 sha(재생·캐시 정체 불변) | `egchk.build_record` · `checks.pool_findings`·`post_out` |
| ② 속도 | 법령 전체 풀(12,318)에 `--limit 300` 이 CPU 17 분에도 안 끝남 | ㉠ cProfile: 닻 고르기의 `is_held` 가 엔진 `HeldUnits.whole_docs`·`items`(부를 때마다 보존 줄 전부를 다시 훑는 속성)를 닻마다 불러 **닻 160 개에 41 초**(다 고르면 약 53 분 — 풀 크기 × 보존 줄 수). 풀 읽기(2 초)·이웃 대조는 원인 아님. → 도구 쪽 색인 `plan.HeldIndex` 를 한 번 지어 닻 고르기·사후 검사·보존 겹침 measure 가 같이 씀(엔진은 안 고침 — 같은 속성을 쓰는 다른 생성 도구는 단위 수가 작거나 문서 id 집합을 씀) | `plan.held_index`·`is_held` |
| ③ 참 보기 판정 | 교재·매뉴얼 참 문장 결함 30~60%(§22.27 ④) — 규칙만으로 검수 기준을 못 넘음 | 새 생성 단계 `vet`(눈 가린 Qwen 새 요청 · temperature 0 — gc-14 `sampling: judge`)이 **닻 문장 자체**를 「혼자 읽혀 뜻이 섬 · 지금 한국 경찰·법 제도의 사실 진술 · 글 깨짐 없음」 세 항목으로 판정(`eg.vet_ok` — verdict ok **그리고** 세 항목 참, 고쳐 쓰기 없음) → 통과한 닻만 쓰기 단계로. 판정 칸(gpt-oss)도 같은 호출 안에서 `<원문 점검>` 세 칸 `src_*` 를 답하고 코드가 셈(`c2.eg_source`). 두 판정 결과는 산출 `judges.vet` · 단위 장부 `c2.src_*` 에 남음. 파라미터 `true_vet`(교재·매뉴얼 풀이면 켬 필수 — 끄면 시작 전 `params.true_vet` param_invalid, 법령·판례는 선택). 끄면 엔진 gc-15 가 그 단계를 부르지 않음 | 묶음 sft-exam 판 2 · 엔진 gc-15 · `egchk`·`egreq`·`checks`·`cli` |
| ④ 경찰 밖 문서 | 매뉴얼 풀의 기업회계기준 등(풀 5.1% 이상) | trainset `exam_pool` 쪽(규칙 주인) — trainset.md §22.28 | `tools/trainset` |

**참 보기를 고르는 쪽(trainset `exam_gen` — §22.28)**: 받은 거짓 레코드의 `judges.vet` 이 두 판정 모두 통과인 원 문장만 **참 보기 후보와 거짓 보기 닻** 둘 다로 씀(닻이 결함이면 거짓도 무의미 — D2-0703 ①). 교재·매뉴얼은 판정 없는 거짓 산출을 시작 전에 거부.

### 17.2 엔진 gc-15(packages/pmodel-gen — 사본 동기화는 examgen 만)

`steps[].when: {param: 이름}` — 거짓으로 풀린 단계는 호출·검사 없이 건너뜀. 칸 이름(gen.<단계>)·시드 식은 **전체 단계 목록 기준 그대로**(시험: 켠 run 과 끈 run 의 쓰기 칸 단위 열쇠가 같음). 숫자·불리언을 직접 적거나 마지막 단계(판정이 붙는 단계)에 달면 pack_invalid. 첫 호출 길이 measure 는 켜진 첫 단계 칸. YAML 1.1 이 `on:` 열쇠를 참·거짓으로 읽어(엔진 `loop.<칸>.on` 은 이미 `pop(True)` 로 되살림) 이름을 `when` 으로 함. 선언이 없으면 옛 동작(요청 바이트·호출 열쇠 불변). 시험 `tests/test_step_when_gc15.py` 6.

### 17.3 칸 · 계약 정리(판 2)

- **묶음 sft-exam 판 2**: 칸 `gen.vet`(프롬프트 `egv-1` · skill `egv-base` · 스키마 `VetOut{verdict: ok|bad, standalone, current_fact, intact, reasons[EGV_REASONS]}`) · 판정 프롬프트 `egj-2`(사용자 턴 `{source_check}` 자리 — true_vet 켬일 때만 `<원문 점검>` 글, 끄면 빈 글이라 법령·판례 판정 요청에 원문 점검이 없음) · 판정 스키마 `src_standalone`·`src_current_fact`·`src_intact`(선택 칸 — 켬일 때 빠지면 `c2.eg_source`) · skill `egj-base` v2 · 검사 `eg.vet_ok`(단계 vet). 까닭 코드 닫힌 목록 `EGV_REASONS = {context_dependent, unnamed_definition, opinion, foreign, statistic, case_narrative, past_or_plan, broken, other}`.
- **산출 레코드 egf-2**(types `exam_false_jsonl` record 에 반영 — EG3 확인 요청): `judges.vet = {assess{model, outcome(ok|bad), standalone, current_fact, intact, reasons[]}, judge{model, standalone, current_fact, intact}} | null`(끔 = null). 칸 이름 `outcome` — spine 어휘 시험이 `verdict` 를 도구 이름으로 막음. `gen.chunk_sha256` = 풀 `meta.doc_sha256`.
- **사후 검사 새 이름 `eg.vetted`**: 켬 — judges.vet 두 칸 통과 + 장부 마지막 vet 단계 응답·판정 칸 `src_*` 와 같음 / 끔 — null 이고 장부에 vet 호출 없음.
- **시작 전 새 이름**: `params.true_vet` · `inputs.pool_doc_sha`.
- **measure**: `examgen.counts.vet = {assess{ran, ok, bad, reasons{코드: n}}, judge{judged, ok, bad{칸: n}}} | null`(끔 = null — 「재지 않음」). `c1` 은 쓰기 단계 탈락만(vet 단계 탈락은 `vet.assess.bad`). `c1_pass_first`·`chunk_tokens` 문안을 「켜진 첫 단계」로.
- **contract_version 2**(도구 판 0.1.0 그대로 — 판 올림은 uv.lock 까지 번지고 끝난 산출이 없음).

### 17.4 설계 범위 안의 결정(장부 기록 요청)

| # | 결정 | 까닭 |
|---|---|---|
| ⑴ | 참 보기 판정 = **같은 run 의 첫 단계**(닻 단위) + 판정 칸 원문 점검(같은 호출) — 따로 된 「판정 명령」을 두지 않음 | 엔진은 run 하나에 산출 하나·명령 `generate` 고정(gencli 곳곳에 글자로)이라 둘째 명령은 엔진 일반화가 먼저. 이 꼴은 gpt-oss 호출을 **늘리지 않고**(원래 판정 호출에 세 칸), 결함 닻은 쓰기 전에 멈춰 Qwen 쓰기·판정 호출이 오히려 줆 |
| ⑵ | 참 보기 후보 = **거짓이 채택된 닻**(두 판정 통과) — 판정만 통과하고 거짓이 떨어진 문장은 참 보기로 안 씀 | gpt-oss 원문 점검은 판정 칸까지 간 닻만 받음 · 산출이 채택 레코드뿐이라 보수 쪽. 손실 = 쓰기·눈 가린 판정에서 떨어진 판정 통과 문장(참 후보 수가 거짓 채택 수에 묶임) — 시범에서 문항 수가 모자라면 「판정 통과 문장 목록」 산출(새 타입)을 다음 판으로 |
| ⑶ | vet 단계 입력 = 원천 머리·주제·원문 문장만(앞뒤·관련 문장 없음) | 「혼자 읽힘」을 앞 글로 메우지 않게 — 문항 보기는 앞 글 없이 나감(발문의 주제 글만 있음 — 머리·주제를 같이 줌) |
| ⑷ | `verdict = ok` 만 믿지 않고 세 항목 모두 참이어야 통과 | 모델이 항목은 아니오로 적고 verdict 만 ok 로 내는 꼴을 코드가 막음(시험 `v:missing`) |
| ⑸ | 법령·판례 = `true_vet` 기본 거짓(파라미터 — config `examgen.true_vet.<원천>` 제안) | 조율자 처분 「법령·판례는 이 판정 없이(규칙으로 충분 — 선택 파라미터)」 |
| ⑹ | true_vet 켬이면 닻 차례 앞에 `sha256(egtop:<seed>:<주제 열쇠>)` — 표본이 주제째(닻 고르기 판 eg-anchor-2) | 참 후보가 채택 닻에 묶여(⑵) sha 순 표본은 주제마다 흩어져 문항(주제 안 서로 다른 단위 넷)을 못 지음 — 끔이면 옛 차례 그대로(법령·판례 참 후보는 풀 전부) |

### 17.5 v1 에서 가져온 것 / 버린 것(D2-0054 — `dsm/pipeline/stages/s03_augment/prompts/_common.yaml`·`f_mcq4.yaml` 직접 읽음)

- **가져온 것**: 「본문은 모델이 다시 쓰지 않는다(원문 문자열 그대로 복사)」(`_common.yaml body_is_copied_not_generated`) — 판정은 참 보기를 **거르기만** 하고 고쳐 쓰지 않음. 「문맥 없이는 성립하지 않는 형식」(같은 파일 source_binding 주석 — 사건 사실 없이 죄명을 못 물음) → 「혼자 읽힘」 항목.
- **버린 것**: 문맥 칸을 붙여 그런 문항을 살리는 길(v1 은 계약 조문과 어긋나도 context 칸을 둠) — 기출꼴 보기는 문맥 칸이 없어 거르는 것 말고 길이 없음. v1 에는 참 보기 문장의 자족·현행 판정이 없었음(㉠ prompts grep — 자족 낱말은 형식 메타 standalone 뿐).

### 17.6 가짜 엔진 건조 실행(그림자 루트 — 승인 run 의 경계 재료 참조 그대로, seed 0) ㉠

| 원천 | 풀(문장) | examgen `--limit 300` | `--limit 3000` | 참 보기 판정(가짜 `v:sha35`) | 채택 | trainset exam_gen 문항(가짜 관문) | 사후 검사 |
|---|---|---|---|---|---|---|---|
| 법령(헌법 더함 — 새 풀, doc_sha256 칸) | 12,318(4.6 분 · 8.4 GB) | **10.5 초**(348 MB — 전에는 17 분+ 안 끝남) | 52.9 초(680 MB) | 끔(호출 0) | 1,687 | **484**(관문 표본 80 통과) | 모두 통과 — **`gen.unit_lineage` 닫힘**(EG1 이 이 한 검사로만 실패하던 경로) |
| 경찰대학 교재 | 8,725(4.5 분 · 7.5 GB) | 9.4 초 | 43.6 초(주제째 고르기) | 3,000 가운데 통과 1,966 · 탈락 1,034(쓰기 호출 없음) · 판정 칸 원문 점검 263/263 통과 | 263 | 42(관문 기준을 풀어 경로만) | 모두 통과(`trainset.exam_gen_true_vetted` 포함) |
| 경찰 업무 매뉴얼 | **16,377**(EG1 18,145 − 경찰 밖 문서 1,768 · 6.1 분 · 7.7 GB) | 11.0 초 | 48.3 초 | 통과 1,941 · 탈락 1,059 · 원문 점검 460/460 | 460 | 94(같음) | 모두 통과 |

- 주제째 고르기 효과 ㉠(교재 같은 limit 3000): 옛 sha 순 — 채택 326 가운데 `no_topic_group` 199 · 관문 앞 문항 34 / 주제째 — 채택 263 가운데 `no_topic_group` 98 · 문항 42. 가짜 쓰기 대역이 몇 꼴(「하여야 한다」 등)만 바꿔 채택이 적음 — 실끝점에서는 채택이 늘어 문항도 늘 것[추론].
- 가짜 손잡이 `src_sha8` 은 `v:sha35` 와 같은 해시라 부분집합이 되어 실데이터에서 `c2.eg_source` 가 0 건 — 그 경로는 단위 시험(`src_bad`·`src_missing`)이 덮음.
- 망침 표본 감도 1.0(세 원천 모두 4/4).
- 눈 확인(교재 문항): 응답·근거 줄 꼴 그대로. **발견 — 교재 주제 글 끝에 붙은 각주 번호**(「마약범죄 수사123)」 — 교재 풀 문장 672 개의 주제 글, 발문에 그대로 나옴) → trainset `topic_text` 에서 뗌(§22.28 ③ — 이 표의 교재 실행은 고치기 전 풀).
- **호출 수 어림**[추론 — 실끝점 없음]: 참 보기 판정은 닻마다 Qwen 호출 +1(temperature 0, 짧은 답) · gpt-oss 호출 +0(원래 판정 호출에 세 칸). 판정에서 떨어진 닻은 쓰기(≈1.1)·눈 가린 판정(1)·판정 칸(≈2 — 인용 확인 차례 포함, ㉠ 가짜 run 판정 칸 호출 = 판정 닻 × 2)을 부르지 않음. 교재·매뉴얼 전체 닻 25,102 에 결함 40%[data-engineer ㉢ 관대 37~38%·엄한 60~62% 의 사이]면 vet +25,102 · 줄어듦 약 10,000 × 4.1 ≈ 41,000 → **알짜 약 1.6 만 호출 줄어듦**. 시범(갈래당 닻 약 1,200)은 vet +1,200 · 줄어듦 약 2,000.

- **마지막 판**(data-engineer 검증 뒤 trainset 쪽 고침 — trainset.md §22.28): 교재 풀 8,650 · 매뉴얼 15,850 으로 다시 지어 같은 경로 — examgen 표본 300 교재 9.9 초·매뉴얼 11.6 초, exam_gen 문항 40·94, 사후 검사 모두 통과.
- **data-engineer 독립 검증 ㉢**: 계보 세 겹(풀 doc_sha256 ↔ 학습 뷰 다시 셈 · examgen chunk_sha256 ↔ 부모 풀 · exam_gen meta.gen ↔ 첫 거짓 보기 문서) 법령 1,687/484·교재 263/42·매뉴얼 460/94 전부 일치 · vet 탈락 닻(교재 1,034·매뉴얼 1,059)이 레코드에 0 · 표본 300 = 10.0~11.0 초 재확인. 한계: 거짓 보기 문서가 둘 이상인 문항이 없어 「첫 거짓 보기」 모호 사례는 못 봄.

### 17.7 넘길 것

- **test-engineer(EG3)**: `tests/test_eg2b.py`(11 — 계보 음성 대조·옛 풀 거부·색인 멱등·교재 끔 거부·켬 채택·vet bad 쓰기 안 부름·verdict 만 ok 음성 대조·판정 칸 원문 점검 거짓/빠짐·법령 끔 호출 0·judges.vet 바꿈 → eg.vetted·주제째 고르기·참 보기 판정 run 죽였다 이어 받기)를 계약 시험으로 넓힘 · types `exam_false_jsonl` record(judges.vet · egf-2) 확인.
- **contract-designer(EG-w)**: config 키 `examgen.true_vet.{law: false, precedent: false, police_textbook: true, police_manual: true}`(제안) → 단계 `examgen_<원천>` 파라미터 `true_vet`. 교재·매뉴얼 단계는 true 가 아니면 시작 전 거부. 〔2026-11-26 반영 — §18〕
- **contract-auditor**: 엔진 gc-15·묶음 판 2·types record 변경의 설계 부합.
- **data-engineer**: 실끝점 시범에서 vet 단계 판정의 정밀도(통과 문장 표본 결함률 — 기준 95% 상한 5%)·재현율(떨어진 문장 가운데 멀쩡한 것) 표본 판정. 가짜 엔진 수치는 판정 품질이 아님.

## 18. 배선 기록 — EG-w(2026-11-26, contract-designer — 레시피·config, 도구 코드 무변경)

단계 `examgen_<원천>`(원천 넷 — `recipe.yaml`, 흐름 research uses · `compute.network_stages`)과 그 앞뒤 trainset 단계(풀·시트·문항)의 배선 정본 기록은 **trainset.md §22.29**(같은 값 한 곳 — 여기 되풀이하지 않음). 이 도구 쪽 요점:

- 설정 덩이 `config/examgen.yaml`: `true_vet.<원천>`·`anchor_quota.<원천>`(→ 파라미터 같은 이름) · `pilot_anchors`·`subject_targets`(읽는 run 없음 — 시범은 명령 줄 `--limit <pilot_anchors>`, 과목 목표는 `anchor_quota` 를 정하는 재료). 엔진 공통 칸은 `synth.generation.*`(scope 는 `bulk.scope_value` · concurrency 는 `bulk.concurrency`), `c2_retry` 는 잇지 않음(§4 ③ 계약 상수).
- 입력: `pool` ← `<원천 앞머리>-exam-pool@approved` · `registry` ← `id-registry-study-v0@approved`(풀과 같은 보존 목록 — §9 `inputs.pool_registry_same`; 생성 공통 단계의 v0.1 판 고정과 다름) · `blocklist` ← `blocklist-v01@v2`. `reuse` 는 잇지 않음(시범·전체가 같은 단계).
- 산출 역할 열쇠 `"false"` 는 레시피에서 따옴표(YAML 1.1 불리언).
- 파라미터 확인 ㉠: 원천 넷 모두 `ExamgenParams` 검증 + `checks.validate`(params.*·judge.paired·generator.license_allowed) 지적 0.

## 19. 구현 회차 EG2c — 닻 고르기의 과목 목표 · 「그 밖」 상한 · 조마다 상한(2026-11-26 — tool-builder, 조율자 처분 D2-0708 ①② · 원격 호출 0 · 가짜 엔진만 · 계약 판 2 그대로)

> **봉인 규칙**: 봉인 평가 몫·개발 기출 299·505 의 문항 글을 읽지 않았고 2026 기출 내용을 쓰지 않았다. 과목 목표 수치는 조율자 지시의 숫자(기출 과목 분포 백분율)만 썼다. 실데이터는 승인 풀 넷(법령 e2057a02e390 · 판례 20d0e9d8e40a · 교재 db4fdb7883a0 · 매뉴얼 cef66a023f2b)과 EX1e 건조 실행의 판례 풀 레코드(1,549 — 조 단위 주제)만.

### 19.1 고친 것

| # | 무엇 | 어떻게 | 자리 |
|---|---|---|---|
| ① 과목 목표 | 법령 시범 닻의 75% 가 「그 밖」(풀 순서대로 고름 — 풀의 76% 가 그 밖) | 새 파라미터 `subject_targets`(과목 → 비중): **이 풀에 닻이 있는 과목만으로 비중을 다시 나눠**(「원천 안」 — 풀에 없는 과목 몫은 다른 원천이 채움) 과목 몫 = 목표 크기 × (1 − 그 밖 상한)을 최대 나머지로. 목표 크기 = `limit`(없으면 조 상한 아래 고를 수 있는 닻 전부). 몫이 풀보다 크면 **있는 만큼만**(다른 과목으로 돌리지 않음) — measure `examgen.anchors.targets.by_subject.<과목>.short` 와 `not_in_pool`(목표 비중이 있는데 풀에 닻이 없는 과목)로 보고 | `plan.choose` |
| ② 「그 밖」 상한 | — | 새 파라미터 `subject_other_max`: 그 밖 ≤ ⌊목표 크기 × r⌋ **그리고** ≤ ⌊고른 과목 닻 × r/(1−r)⌋(= 고른 전체의 r 이하 — 과목 몫이 모자라도 그 밖 비중이 r 을 넘지 않음). null 이면 상한 없음(과목 목표가 있으면 그 밖이 남은 자리를 채움). 과목 목표 없이 이것만 주면 과목 닻 전부 + 그 밖 상한 | `plan.choose` |
| ③ 조마다 상한 | 판례 닻·문항이 형법 제355조에 쏠림 | 새 파라미터 `article_share_max`: 한 조의 닻 ≤ max(1, ⌊고른 전체 × a⌋). 고른 전체가 상한 때문에 줄면 상한을 다시 셈(고정점 — 줄기만 하므로 끝남, 최대 64 번 · 실데이터 1~3 번). 조 열쇠(`plan.article_key`) = 법령 문장 「법령ID:조」(topic_key + unit_key) · 판례 문장 = 주제 조(EX1e 의 topic_key 「법령ID:제N조」 — `^\d{6}:제\d+조(의\d+)?$` 꼴만; EX1e 전 풀의 장 단위 주제 「001692:제1편제2장」은 조 밖) · 교재·매뉴얼은 조 밖(measure `no_article`) | `plan.article_key`·`plan.choose` |
| ④ 시작 전 | — | `params.subject_targets`(param_invalid): 열쇠가 과목 표의 그 밖 밖 과목이 아님(「그 밖」은 비중이 아니라 상한으로만) · 비중이 모두 0 · `anchor_quota` 와 함께 줌. 범위(비중 ≥ 0 · r ∈ [0,1] · a ∈ (0,1])는 pydantic | `checks._after_required` |
| ⑤ 옛 거동 | — | 세 파라미터가 모두 null(레시피가 안 줌)이면 **옛 고르기 코드 길 그대로**(`choose` 를 부르지 않음) — measure 에 `targets` 칸도 쓰지 않음. 고르는 법 판(`ANCHOR_RULE` eg-anchor-2)은 그대로 — 새 고르기는 파라미터로 갈라지고 파라미터가 산출 params 에 남음 | `plan.plan_units` |
| ⑥ 호환 | 코드를 고치면 run_key 의 source_digest 가 바뀜 | tool.toml `[compat] compatible_from = 2 · commands = ["generate"]` — params·inputs 가 같은 끝난 run 은 「끝남(호환)」(§19.4 증거) | `tool.toml` |

### 19.2 계약 문안 갱신 요청(contract-designer — 이 역할은 계약 절을 고치지 않음)

- §3 「닻 고르기」 줄 끝에 더함: 「과목 목표(`subject_targets` ← config `examgen.subject_targets`) · 그 밖 상한(`subject_other_max`) · 조마다 상한(`article_share_max`) — §19.1 ①②③. 셋 모두 null 이면 위 고르기 그대로」.
- §9 파라미터 목록에 셋 더함(뜻은 §19.1 ①②③ · tool.toml `[parameters]` doc 이 정본 문구) · precheck 목록에 `params.subject_targets` · measure `examgen.anchors` 의 `targets` 칸(tool.toml `[measures]` 줄 주석).
- §11 「과목 몫」 문단: `subject_targets` 는 이제 **읽는 run 이 있음**(파라미터 같은 이름) — 「anchor_quota 를 정하는 재료」 서술을 「과목 목표 비중 — 원천마다 풀 안 과목으로 다시 나눔, anchor_quota 와 함께 못 줌」으로.

### 19.3 실데이터 건조 실행 — 닻 과목·조 분포 전후(모델 호출 0 · seed 0 · 목표 = 조율자 지시 헌법 18·경찰학 18·형사법 16·형사소송법 13·형법 12·경찰행정학 10·경찰실무 10·범죄학 5, 그 밖 상한 0.10, 조 상한 0.05) ㉠

| 원천(풀) | 시범 limit 1,200 — 전 | 시범 limit 1,200 — 후 | 모자람 · 풀에 없음 |
|---|---|---|---|
| 법령(12,318) | 1,200: 그 밖 905(75%) · 경찰학 189(16%) · 형사소송법 56 · 형법 36 · 헌법 14 | **1,010**: 경찰학 319(32%) · 형사소송법 230(23%) · 형법 212(21%) · 헌법 148(15%) · 그 밖 101(10%) | 헌법 171(풀 148 전부) · 없음 형사법·경찰행정학·경찰실무·범죄학 |
| 판례(EX1e 풀 1,549) | 1,200: 형법 697(58%) · 형사소송법 202 · 그 밖 169 · 경찰학 132 — **조 상위 제355조 80(6.7%)** · 제347조 73(6.1%) | **792**: 형법 301(38%) · 형사소송법 242(31%) · 경찰학 170(21%) · 그 밖 79(10%) — 조 상위 형사소송법 제298조 39(4.9%) · 형법 제355조 39(4.9%) · 제347조 33(4.2%) | 경찰학 282 · 형사소송법 85 |
| 경찰대학 교재(8,650 · 주제째) | 1,200: 경찰실무 923(77%) · 경찰행정학 136 · 그 밖 92 · 경찰학 35 · 범죄학 14 | **1,052**: 경찰학 319(30%) · 경찰행정학 251(24%) · 경찰실무 251(24%) · 범죄학 126(12%) · 그 밖 105(10%) | 경찰학 133 |
| 경찰 업무 매뉴얼(15,850) | 1,200 모두 경찰실무 | 같음(과목 하나) | — |

- 전체(limit 없음): 법령 12,318 → **3,272**(과목 닻 전부 2,945 + 그 밖 327 = 10%) · 판례 1,549 → 854(제355조 117 → 42) · 교재 8,650 → 3,327(경찰실무 6,952 → 1,811 — 목표 비중대로 잘림) · 매뉴얼 15,850 그대로. **목표를 주면 전체 실행의 닻이 크게 준다**(목표 크기 = 고를 수 있는 닻 전부를 비중으로 나누므로 큰 과목이 잘림) — 전체 양은 `limit` 로 정하는 것이 뜻이 분명함(§19.6 ②).
- 판례의 「약 30%」(D2-0708 ②)는 규칙판 **문항**의 비중이고, 생성판 닻 고르기 전 비중은 6.7%(EX1e 풀 — 조 단위 주제가 이미 흩음). 상한 0.05 로 4.9%.
- 가짜 엔진 끝까지(그림자 루트 — 승인 경계 재료 참조, seed 7, limit 1,200): 법령 채택 `T 1,200 · 고른 1,010 · 조 상한 50(2 번)` · 교재(참 보기 판정 켬) 1,052 · 판례(EX1e 전 풀 — 조 단위 주제가 13 조뿐이라 상한이 거의 안 걸림) 1,200 — 사후 검사 모두 통과(manifest 씀), measure `examgen.anchors.targets` 가 위 표와 같은 수.
- 스크립트: `/home/knpu/.claude/jobs/e23e1d7f/tmp/eg2c/dist.py`(분포) · `eg_run.py`(가짜 엔진) · `cmp_out.py`(산출 대조).

### 19.4 옛 거동 · 낡음 ㉠

- **같은 풀·같은 params(새 칸 없음)로 기준 코드(HEAD) vs 이 코드**(가짜 엔진, 법령 표본 300 · 교재 표본 300 참 보기 판정 켬): 레코드 160·72 줄과 단위 줄 300 이 **열쇠 지문 칸(unit_key)을 뺀 뒤 같음** · 호출 줄 794 은 `t_start`(시각)·`unit_key` 만 다름 · measures 는 `examgen.throughput`(시간·메모리)만 다름. content_id 는 다름 — 까닭: unit_key 에 요청 쪽 플러그인(`eg.units` = plan.py)의 import 닫힘 지문이 들고(plan.py·params.py 가 닫힘 안 — `registry.closure_files`), logs 의 measures_meaning(새 measure 문구)도 산출에 듦. **새 파라미터는 params.py 에 있어야 하므로 이 지문 변화는 피할 수 없음**.
- run_key: 성분에 source_digest 가 있어 examgen 단계 넷의 run_key 는 **바뀜**(조율자 전제 「기본값이 옛 거동이면 run_key 불변」은 params 만 본 것 — spine `recipe.plan` 의 run 성분 = 규칙 판·단계·도구 판·계약 판·명령·**source_digest**·params·inputs). 그래서 `[compat]`(§19.1 ⑥)으로 끝난 run 을 「끝남(호환)」에 둠.
- `pmodel status` 전후(그림자 루트 — 기준 트리 HEAD vs 이 작업 트리): 단계 12(examgen 넷 · trainset 풀 넷 · 생성판 시트·문항 법령 · 규칙판 시트·문항 법령)의 상태·이유·다음 명령이 **경로 줄 말고 모두 같음** — examgen 넷 「실행 가능」(법령은 「표본 판 있음 e09096bc3fe4」 그대로 — 표본 run 은 낡음 판정 대상이 아님), 풀 법령 「끝남」(EX1e 코드로 다시 지은 attempt_002) · 판례 「실행 중」 · 교재·매뉴얼 「낡음」(EX1e 코드 판 — 재빌드 대기) 그대로. 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/eg2c/st_*.sh`·`st_cmp.py`.
- trainset 쪽은 이 회차에 고치지 않음(§19.5) — trainset 단계 run_key 불변.

### 19.5 trainset 법령 규칙판의 판례 연동 풀기(D2-0708 ①) — 코드 보류 · 보고

- **까닭**: trainset 의 source_digest(`tools/trainset/src`)를 바꾸면 **지금 다시 짓는 중인 풀 넷**(`trainset_exam_pool_*` — `[compat]` 밖 명령 exam_pool)의 run_key 가 바뀌어 다시 지은 뒤 「낡음: 코드 판 변경」이 됨(지시 「풀 재빌드 단계 run_key 가 바뀌면 보고하고 멈춤」). exam_pool 을 `[compat]` 에 넣는 길은 위험 — 아직 다시 짓지 않은 풀(판례·교재·매뉴얼 attempt_001 = EX1e 전 코드)도 params·inputs 가 같아 「끝남(호환)」으로 보여 재빌드가 건너뛰어짐.
- **지금 코드로 이미 되는 것**: `exam_case` 는 이미 선택 입력(`required = false`)이고, 안 주면 법령 상한은 `max_items` 만(`examcmd.law_cap` 이 None). 그래서 **배선만으로 연동이 풀림**: 레시피 `trainset_exam_law` 의 `consumes.exam_case` 줄과 `params_from_config.law_per_case_max` 줄을 뺌(config `trainset.exam.law_per_case_max` 는 읽는 run 이 없어짐 — 지우거나 「읽는 run 없음」 표시). 단 config 값을 `null` 로 두고 배선을 남기면 지금 코드는 pydantic 에서 거부(float) — 조용히 지나가지는 않음.
- **준비한 패치**(커밋 안 함 — `/home/knpu/.claude/jobs/e23e1d7f/tmp/eg2c/trainset-law-per-case-null.patch`): `law_per_case_max: float | None`(기본 1.5 그대로 — 끝난 산출 거동 같음) · null 이면 `law_cap` None · null 인데 exam_case 를 주면 시작 전 param_invalid · 자기 시험 1(null → 연동 없음, 1.5 → 옛 상한 15). trainset 시험 62 통과(패치 적용 상태). 풀 재빌드가 모두 끝나 승인된 뒤, 또는 다음 trainset 고침과 함께 넣으면 풀 넷이 한 번 더 낡음(다시 지으면 레코드 같음 — exam_pool 경로 불변).

### 19.6 설계 범위 안의 결정(장부 기록 요청) · 남긴 것

| # | 결정 | 까닭 |
|---|---|---|
| ⑴ | 과목 목표 비중을 **풀 안 과목으로 다시 나눔** | 원천 run 하나는 다른 원천을 못 봄 — 매뉴얼(과목 하나)은 1,200 전부 경찰실무, 법령은 헌법·경찰학·형법·형사소송법 사이 비. 다시 나누지 않으면 매뉴얼 1,200 중 120 만 고름 |
| ⑵ | 모자람을 다른 과목으로 돌리지 않음 | 조율자 지시 「있는 만큼만 + 보고」 — 그래서 시범 닻이 1,200 보다 적을 수 있음(법령 1,010 · 판례 792 · 교재 1,052) |
| ⑶ | 「그 밖」은 비중이 아니라 상한(별도 파라미터) | 지시 「그 밖은 상한 예 10%」 — 비중으로 두면 풀 안 다시 나누기에서 10% 를 넘음(법령 10/71 = 14%) |
| ⑷ | 조 상한은 법령·판례만(교재·매뉴얼은 조가 없음) · 기준은 고른 전체(고정점) | 지시 「같은 조 닻 몫 상한」 — 목표 크기 기준이면 모자람으로 고른 전체가 줄 때 비중이 상한을 넘음 |
| ⑸ | 고르는 법 판 `eg-anchor-2` 그대로 | 판 문자열은 산출 정체(`engine_versions`)에 들어 올리면 옛 run 도 갈림 — 새 고르기는 파라미터가 산출 params 에 남아 구별됨 |

남긴 것(조율자 — 고르지 않음):
1. **「형사법」 과목은 어느 풀도 짓지 않음**(trainset `subject_of_law` 는 형법·형사소송법·헌법·경찰학·그 밖만 — 형사법 16% 몫은 `not_in_pool` 로만 보고, 풀 안 다시 나누기로 사실상 다른 과목에 흩어짐). 선택지: (a) config 에서 형사법 비중을 형법·형사소송법에 얹음(기출 「형사법」 = 형법 + 형사소송법 — 코드 변경 없음) (b) trainset 과목 표에 특별 형사법(마약류 관리법·특정범죄 가중처벌법 등)을 「형사법」으로(풀 재빌드 — 법령 그 밖 9,373 가운데 상위 30 법령은 대부분 선거·군사·상사·세법이라 효과 작음 ㉠) (c) 그대로. **추천 (a)** — 코드·재빌드 없이 형사 계열 비중(기출 41%)을 살림.
2. 전체 실행 양: 목표를 주고 limit 없이 돌리면 큰 과목이 잘림(교재 경찰실무 6,952 → 1,811). 전체 실행도 명령 줄이 아니라 레시피 값으로 크기를 정하려면 새 키(예 `examgen.anchor_total.<원천>`)와 배선이 필요 — 지금은 limit 가 표본 표지라 전체 실행에 못 씀.
3. 법령 헌법 닻은 풀 전체가 148(목표 몫 319) — 헌법 몫을 채우려면 풀이 더 필요(헌법 조문 수 자체가 작음).

### 19.7 v1 에서 가져온 것 / 버린 것(D2-0054)

v1 생성 단계(`dsm/pipeline/stages/s03_augment`)에는 과목·조 몫 고르기가 없었음(이 회차에 더한 v1 재료 없음 — §16.4 와 같음). 가져온 원칙은 「고르기·위치는 코드가 결정적으로」(sha256 순 · 최대 나머지).

### 19.8 시험

`tests/test_eg2c.py` 8 — 세 칸 null = 옛 고르기 · 풀 안 다시 나누기·몫 합·short·not_in_pool · 그 밖 상한(목표 없이·상한 없이 남은 자리 채움) · 조 상한(음성 대조: 끄면 한 조 30% 넘음) · 장 단위 주제·교재는 조 밖 · 결정적(seed 바꾸면 다름) · 시작 전 거부 셋 + a = 0 · 가짜 끝점 끝까지(사후 검사 통과·measure targets) + **보낸 호출 5 뒤 죽였다가 같은 명령으로 이어 받아 같은 닻**. 제품 코드 망가뜨리기 5 가운데 4 를 시험이 잡음(그 밖 상한의 비중 대조 끔 · 조 상한 끔 · 그 밖 열쇠 거부 끔 · 장 단위 주제를 조로) — 남은 1(풀 안 다시 나누기 조건에서 「풀에 닻 있음」을 뺌)은 같은 뜻의 중복 조건이라 산출이 안 바뀜(과목 목록이 이미 풀의 과목에서 옴). examgen 시험 전체 65 통과 · toolspec `--check` 통과 · 계약 시험(tools·types·gen_vendor·vendor·structure·negative) 291 통과.

## 20. 판 3 문안 — EJ1: 생성 지시·판정 강화 + 판정 탐지력 보정(사람 결정 D2-0723 ②, 계약 문안 2026-11-28 — 구현 회차 EJ1 대기)

> **근거**: D2-0723 ②(「생성판은 생성 지시·판정 기준 강화 — **판독된 722행(법령 규칙판 441 + 생성판 시트 281)을 정답지로 판정 탐지력을 먼저 재고 조정**, 끝나면 판정자 둘 전수 재판독」) · D2-0710 ②(생성 서버 판정 둘이 결함 거짓 보기의 94% 를 통과 — 판정이 너무 관대 · 결함 대부분 (바) 한 문장 안 모순 · (마) 동의어·조 번호만 · (가) 넓은/좁은 말) · D2-0731(생성 서버를 이 서버 vLLM 으로 — 끝점 주소·동시성은 열쇠 밖, 이 절과 독립). 결함 종류 둘·관문 기준 짝은 `docs/tools/trainset.md` **§22.32.1**(규칙판·생성판 공통 — 이 절은 그 기준을 다시 적지 않음).
> **봉인 규칙**: §0 앞머리와 같음. 예시는 지어낸 문장으로만 적는다(검수 시트·기출 글 복사 금지 — 묶음 프롬프트에도 같음).
> **수치 출처**: ㉠ = 이 회차가 판정 파일·시트 key 로 셈(`work/exam-fix/tmp/EX2-c/`) · ㉡ = 장부·계약 원문 · [추론].

### 20.1 생성 지시 강화(ⓐ — 묶음 `prompts/write.user.txt` 판 `egw-2`, skill `eg-base` 판 올림)

§4.1 규칙 3 「하지 말 것」에 셋을 더한다(차례 = (아) 뒤):
- (자) **한 문장 안 모순** — 바꾼 곳이 같은 문장의 다른 수·기간·기관·금지/예외 틀과 맞물리지 않게 하기 금지(지어낸 예: 「3일 이상 10일 이하」에서 10일을 2일로 바꾸기 · 「누구도 …을 받지 아니하며, … 해서는 아니 된다」의 뒤 절만 허용으로 · 「A장관은 … A장관에게 보고」처럼 자기에게). 바꾼 낱말의 원래 글이 같은 문장 다른 곳에 남아 어긋나는 것도 같다.
- (차) **동의어·같은 뜻 다른 말·조·항·호 번호만 바꾸기 금지** — 법적 요점이 그대로이거나 법을 알아도 번호 외우기만 묻게 됨.
- (카) **넓은 말 ↔ 좁은 말 바꾸기 금지**(상위어·하위어: 지어낸 예 「공무원」↔「경찰공무원」 · 「물건」↔「재물」) — 거짓이 원문으로 확정되지 않음((가) 결함의 주된 꼴 ㉡ D2-0710).

결정 검사(`checks.yaml` — write 단계, 실패 → 고쳐 쓰기 한 번, 피드백 = 걸린 검사 글):

| 검사 | 무엇 | ㉠ 생성판 시트 281 행 |
|---|---|---|
| `eg.repeat_word`(새) | 원형 잔존·새 낱말 기존재 — `from`·`to`(끝 조사 뗀 글, 두 글자 이상)가 바꾼 자리 밖 같은 문장 글에 부분 문자열로 있음(trainset §22.32.2 C1·C2 와 같은 판정 — 같은 함수의 사본, 사본 동기 시험) | 두 판정자 모두 결함 133 행 가운데 ~~45~~ **43** 행의 거짓 보기에 걸림 · 두 판정자 모두 통과 94 행 가운데 ~~9~~ **10** 행(EJ1-w 정정 — 구현 실측 ㉠ §20.8 ⑦: 계약 정의 글자 그대로 셈. 45·9 는 이 문안 회차의 일회성 셈으로 재현되지 않음) |
| `eg.ref_only`(새) | 원문과의 차이가 조·항·호 번호(「제N조」·「제N항」·「제N호」·「N의M」)뿐 | 결함 행 2 |
| `eg.number_order`(새) | trainset §22.32.2 V1(같은 단위 수 순서 보존)과 같은 판정 | 0(그래도 둠 — 생성 몫에 수치 바꿈이 늘면 규칙판과 같은 결함이 같은 길로 나옴) |

### 20.2 판정 칸 나누기(ⓑ — `prompts/assess.user.txt` 판 `ega-2` · `prompts/judge.user.txt` 판 ~~`egj-2`~~ **`egj-3`** · 점검표 `checklists/judge.yaml` 판 ~~`egj-2`~~ **2**(`egj-checklist` version 2) — EJ1-w 정정 §20.9 ①)

두 판정(눈 가린 Qwen assess · gpt-oss judge)이 같은 재료(원문 · 관련 문장 · 진술 — 지금처럼 `why_false`·`kind` 를 보지 않음)에 **결함 코드별 질문**을 하나씩 답한다. 코드 뜻의 정본 = trainset §22.32.1 ① 표.

| 칸 | 질문(묶음 글 요지) | 결함 코드 |
|---|---|---|
| `codes.ga` | 원문·관련 문장에 비추어 진술이 사실상 참이거나(뜻이 같음 · 넓은/좁은 말로 참이 됨 · 다른 문장이 참으로 만듦), 틀렸다고 확정할 수 없는가 | (가) |
| `codes.na` | 진술이 혼자 읽혀 뜻이 서지 않는가 | (나) |
| `codes.ma` | 바뀐 것이 법적·실무적 요점이 아니라 말투·동의어·조사·조 번호뿐인가 | (마) |
| `codes.ba` | 법을 몰라도 진술 **안의** 모순이나 상식만으로 틀림이 드러나는가(같은 문장의 다른 수·기간과 크기 순서가 안 맞음 · 바꾼 낱말이 문장 다른 곳과 어긋남 · 상식 밖 값·형량·주체) | (바) |
| `codes.sa` | 원문(참 문장) 자체가 지금 법·현행 실무와 다를 수 있는가(`true_vet` 와 같은 뜻 — 법령·판례는 「아니오」가 기본) | (사) |

- (다)(라)는 **문항 단위**(발문 주제·풀이 근거)라 이 칸 밖 — trainset 문항 짓기·검수 시트가 맡음.
- 출력 스키마: `AssessOut`·`JudgeOut` 에 `codes{ga, na, ma, ba, sa: bool}` + `code_note: str`(200 자 안)을 더함. **채택 = 지금 조건 ∧ 두 판정의 `codes` 모두 거짓**. 코드 대조 탈락 이름: assess `eg.assess_codes` · judge `c2.eg_codes`(엔진 꼴 이름 — 새 오류 이름 아님, measure 의 탈락 사유).
- 점검표 이유 코드 `EGJ_REASONS_V2 = V1 + {easy_contradiction, trivial_or_synonym, broad_narrow, stale_anchor}`(코드 (바)·(마)·(가) 넓은/좁은·(사) 짝).
- **레코드 칸은 바꾸지 않는다**: `codes` 는 호출 기록과 measures(`examgen.counts.codes{<코드>: n}`)에만 — `exam_false_jsonl` 의 record 문자열이 그대로라 types.toml·소비자(trainset `exam_gen`) 무변경(record 문자열은 시험 오라클이 파싱 — 칸을 더하면 계약 판 올림 + fixture 수십 개).

### 20.3 판정 탐지력 보정(ⓒ — 새 명령 `examgen calibrate` · 새 단계 `examgen_judge_calibration`)

**하는 일**: 사람 쪽 두 판정자가 이미 판독한 시트 행을 정답지로, **생성 run 과 같은 두 판정(같은 묶음 판·같은 샘플링 — temperature 0)** 의 탐지력(재현율·특이도·정밀도)을 잰다. 산출은 보정 보고뿐 — 학습 자료가 아니고 어느 단계도 consumes 하지 않는다(정체성 키 밖: 학습 자료 계보·실행 열쇠에 들지 않음).

| 역할 | 타입 | 필수 | 무엇 |
|---|---|---|---|
| `sheets` | audit_sheet(틀 `exam_item`·`exam_gen_item` 만, 여럿) | 예 | 판독된 시트 — 고정 판 `@v<N>`(표본 산출이라 승인 별칭 없음 · 〔EJ1-w ㉠〕 생성판 넷은 표본 산출이라 전체 실행 입력이 못 됨 → 보정은 표본 실행으로 돎, §20.9 ③). 지금 다섯: `trainset-exam-sheet-law@v2`(0d545fbc969f, 441 행) · `trainset-exam-gen-sheet-{law, precedent, police-textbook-md, police-manual-md}@v1`(281 행) ㉠ |
| `pools` | exam_pool_jsonl(여럿 — 원천마다) | 예 | 관련 문장(이웃 8) 재료 — 닻 열쇠로 찾음. 없으면 이웃 = 빈 목록 + 셈 `anchor_not_in_pool`(그 행도 판정은 함) |

**파라미터**: 엔진 공통 칸(§9 — `model`·`paired_models`·`sampling`·`judge_max_model_calls`·…) + `answer_sets`(← config `examgen.judge_calibration.answer_sets` — 시트 산출 이름 → 판정 파일 둘 `[{path, sha256}]`) + `targets`(← config `examgen.judge_calibration.targets` = `{recall_min, specificity_min, positives_min}`) + `split`(← 같은 덩이 `split: half` — 아래 ⑤).

① **정답지(닫힌 규칙 — 판정 파일에서 기계로 유도, 따로 짓는 파일 없음)**: 판정 파일 꼴·코드 표 = trainset §22.32.1 ①②(같은 parse 사본 — 사본 동기 시험). 행 **양성** = 두 판정자 모두 `verdict = 결함` **이고** 두 판정자의 코드가 모두 {(가)·(마)·(바)} 가운데 하나 이상(생성 판정이 보는 거짓 진술의 결함) · **음성** = 두 판정자 모두 `통과` · 그 밖 **제외**(사유별 셈: 판정자 엇갈림 · 둘 다 결함이나 코드가 (나)(다)(라)(사)뿐 — 문항·참 보기 결함). 독립 풀이는 쓰지 않음. 판정 파일의 행 집합 = 시트 행 전부(아니면 `input_invalid`). **근거 칸 `basis`: 결함 행은 비지 않음 · 통과 행은 빈칸 허용**(〔EJ1-w 정정 — trainset §22.32.1 ② 와 같은 판정, 조율자 처분 §20.8 ⑨ (b)〕 — 정답지 유도는 근거 칸을 쓰지 않음).
   ㉠ 지금 다섯 시트: 양성 **204**(규칙판 95 · 생성판 109) · 음성 **375**(281 · 94) · 제외 143(엇갈림 115 · 코드 밖 28) · 거짓 보기 1,446.
② **단위·예측**: 행의 **거짓 보기 하나마다** 두 판정을 부름 — 진술 = 시트 key 의 원 구간 글에 `edit` 를 적용한 글, 원문 = 원 구간 글, 관련 문장 = 풀의 그 닻 이웃 8. 보기의 「채택 안 됨」 = 생성 run 과 **같은 판단 함수**(§5 assess 검사 · judge 칸 코드 대조 · §20.2 codes — AND). 행 예측 결함 = 거짓 보기 하나라도 채택 안 됨. 판정 하나씩의 결과도 따로 셈(어느 판정이 놓치는지). 〔EJ3 — 「같은 판단 함수」는 채택 규칙 판 2 `eg-accept-2`(경성 + 쉬움 셋 중 둘 + 기록만, assess 두 번 — §20.11 ③)로 바뀜 · 판정 하나씩의 결과 = 「단독 신호」 몫(§20.11 ⑧ X3)〕
③ **산출 `exam_judge_calibration`**(새 타입 제안 — types.toml 반영은 구현 회차와 test-engineer 한 커밋):
```toml
[types.exam_judge_calibration]
status = "v1-draft"   # 생산자 examgen calibrate(docs/tools/examgen.md §20.3) — 소비자 없음(사람·조율자가 읽는 보정 보고)
provenance_class = "derived"
summary = "검수 판정 파일에서 유도한 정답지로 잰 생성 판정 둘의 탐지력 보고 — 학습 자료 아님"
files = ["report.json", "labels.jsonl", "predictions.jsonl"]
record = "{row_id, sheet, half, label, codes_a[], codes_b[]} | {row_id, sheet, option, assess{label, codes{}}, judge{verdict, label, codes{}}, rejected}"
# labels.jsonl = 정답지(글 없음 — row_id·코드만). report.json = measures 와 같은 숫자 + labels_sha256 + 판정 파일 sha 둘씩 + 묶음 판.
checks = ["calib.labels_derive",   # labels.jsonl = 입력 판정 파일로 다시 유도한 것과 바이트 같음
          "calib.counts",          # 양성·음성·제외 합 = 시트 행 합 · 예측 줄 = 거짓 보기 수
          "calib.no_text"]         # labels·predictions 에 진술·원문 글 칸 없음(저장소 밖 산출이지만 검수 글 복제 막음)
requires = []
```
   〔EJ1-w 정정〕 위 블록은 문안이다 — **정본 = `packages/pmodel-core/src/pmodel_core/spec/types.toml` 의 `exam_judge_calibration`**(병합 8f03631). 문안과 다른 곳: `files` += `calls/shard_{idx:06d}.jsonl.zst`(호출 기록 — 재생·캐시 자리) · record 의 `judge{verdict, …}` → `judge{answer, …}`(spine 어휘 검사 — types.toml 에 도구 이름 verdict 금지) · predictions 칸 += `item`·`true_vet`·`assess.rejected·reasons`·`judge.rejected·outcome` · `label` 값 = positive·negative·excluded_disagree·excluded_non_false_codes(§20.8 ③). 도구 고유 postcheck `calib.report_matches`(report.json = measures 의 같은 숫자) 더함(tool.toml `[[produces]]`).
④ **measures**: `examgen.calibration{positives, negatives, excluded{disagree, non_false_codes}, recall, specificity, precision, recall_ci95_low, by_half{tune, judge}, by_source{<원천>: {recall, specificity}}, by_code{ga, ma, ba: recall}, per_step{assess: {recall, specificity}, judge: {…}}, anchor_not_in_pool, verdict, labels_sha256}` + 엔진 공통 `calls`·`tokens_by_cell`.
   〔EJ1-w 정정 — 칸 목록의 정본 = `tools/examgen/tool.toml` `[measures]` 의 `examgen.calibration` 줄(이 목록은 문안)〕 구현 기록(§20.8)과 맞춘 점: ⓐ **`tune_misses{false_negative[], false_positive[], by_code{ga, ma, ba}[]}`(고침용 반 오답 행 id — 판정용 반은 내지 않음)는 measure 의 `calibration` 덩이에도 있다**(report.json = measures 와 같은 숫자 원칙) ⓑ 미판정 `unjudged{…, by_endpoint{<등록부 이름>: {<결과>: n}}, timeout_s{<등록부 이름>: 초}}` — **열쇠는 pmodel.toml 끝점 등록부 이름**(qwen3-5-122b-a10b · gpt-oss-120b — 서빙 모델 이름이 아님) ⓒ `repeat{…}`·`fix_round`·`max_fixes`·`disposition`(pass·fix·hold) ⓓ **report.json 에는 실행마다 다른 칸이 없다** — 호출 수(`total`·`sent`·`cached_*`)와 재생 기준(`replayed_from`)은 measures `examgen.calls` 에만(TS-EJ1-6 「재생 → report.json 바이트 같음」의 전제).
⑤ **판정(3값 — 닫힌 규칙)**: 행을 `sha256(row_id)` 첫 바이트 짝·홀로 반씩 — **짝 = 고침용**(판정 프롬프트를 고칠 때 보는 반 — 오답 행 목록을 보고에 냄) · **홀 = 판정용**(합격은 이 반의 수치로만 — 같은 722 행으로 고치고 재는 과적합을 막음). `insufficient` = 판정용 반의 양성 또는 음성 < `positives_min` · `pass` = 판정용 반 `recall ≥ recall_min ∧ specificity ≥ specificity_min` · `fail` = 그 밖. 특이도 하한을 두는 까닭: 다 떨어뜨리는 판정은 재현율 1.0 — 하한 없이는 판정이 생성 몫을 다 버려도 통과.
⑥ **미달 시 처분(닫힌 규칙)**: `fail` → 판정 묶음(ega·egj — 생성 쪽 egw 는 아님)을 고쳐 판을 올리고(~~egj-2 → -3~~ 첫 판 `ega-2`·`egj-3` → 고친 판 `ega-3`·`egj-4` — EJ1-w 정정 §20.9 ①) `calibrate` 를 다시 돌림. **고침은 최대 2회**(~~판 egj-4 까지~~ 판 **`egj-5`·`ega-4` 까지** — 고침 횟수 = 두 판정 프롬프트 판 번호 − 첫 판(`calib.CALIB_BASE_PROMPTS` = ega 2·egj 3) 가운데 큰 쪽 — 고칠 때마다 프롬프트 id 의 판 번호를 올림). 세 번째 판도 `fail`(또는 `insufficient`) → **생성판 보류**: `trainset.exam_gen_gate.filled_*` 를 적지 않고(산출 0 — 섞기에 안 들어감) 조율자가 D2-0723 ② 대안((나) 생성판만 / (다) 기출꼴 없이) 판단 재료로 보고. `pass` 된 묶음 판으로만 examgen 시범 → 시트 → 두 판정자 재판독(그 재판독이 정답지 밖 새 행에서의 진짜 시험). 고친 판마다 「바뀐 지시 줄」과 판정용 반 수치를 보고에 남김(고친 프롬프트에 정답지 행 글을 넣지 않음 — 예시는 지어낸 문장). 〔EJ2 — 고침 1회차 기록·문안 = §20.10〕 〔EJ3 — 고침 2회차 = §20.11: **고침 횟수 = 판정 프롬프트 판 차의 큰 쪽 + (채택 규칙 판 − 1)**(상한 2 그대로 · 2회차 = 채택 규칙 판 2, 프롬프트 그대로) · 보기 「채택 안 됨」 판단 = 채택 규칙 판 2 `eg-accept-2`(§20.11 ③)〕
⑦ **호출 어림**: 거짓 보기 1,446 × (assess 1 + judge 도구 반복 1~3) ≈ 3,000~5,800 호출[추론] — 법령 시범 5,178 호출 ≈ 1시간(외부 끝점 동시 32 ㉡ D2-0708) 비례 **약 1시간**, 고침 2회까지 합쳐 약 3시간. 이 서버 vLLM 서빙(D2-0731)이면 더 짧음(끝점 주소는 열쇠 밖 — 같은 run).
⑧ **precheck**(전수): 엔진 공통(`pack.*`·`endpoint.*`·`judge.paired`) · `inputs.sheet_frames`(틀이 둘 밖이면 `input_invalid`) · `inputs.answer_sets`(시트마다 판정 파일 둘 · sha 대조 · 판정 모델 서로 다름 — 다르면 `review_mismatch` 꼴의 `input_invalid` 회복 글: 「보정 정답지 판정 파일 <경로>의 sha256 이 config 와 다릅니다 …」) · `params.targets`(0~1 · positives_min ≥ 1) · `params.not_accepted`(generate 전용 칸 `pool`·`anchor_quota`·`subject_*`·`article_share_max` 를 주면 `param_invalid` — `limit` 은 §20.9 ③ 정정으로 받음) · 출력 자리 빔. 오류 이름은 엔진 공통 그대로(새 이름 없음).
⑨ **정답지 파일 자리·sha**: 판정 파일 열 개(시트 다섯 × 판정자 둘)를 `recipes/police/reviews/examgen/calib/<시트 id 앞 12>-<A|B>.jsonl` 로 옮겨 싣고(지금 `work/exam-rev3`·`work/exam-rev2` — git 밖), 경로·sha256 을 config `examgen.judge_calibration.answer_sets` 에 적는다(trainset 판정 파일 `recipes/police/reviews/trainset/` 선례). 산출의 `labels.jsonl` sha256 이 report·measure 에 남아 「같은 정답지로 잰 수치」인지 판마다 대조된다. 판정 파일에는 문항 글이 없다(코드·근거 글 — 근거 칸이 보기 글 일부를 인용함: 저장소에 싣기 전 조율자 확인 — 봉인·개발 기출 글은 아님 ㉠ 시트 원천 = 정제 법령·판례·교재·매뉴얼).

### 20.4 판 · 호환 · 배선

- `contract_version` 2 → **3**(새 명령 `calibrate` + 새 출력 타입). `commands` += `calibrate`(network = true — 우리 끝점만). **`[compat].commands` 에서 `generate` 를 뺌** — 묶음 판(egw-2·ega-2·~~egj-2~~ egj-3)이 바뀌어 산출이 달라지므로 호환이 아님(남기면 시범 run 이 「끝남(호환)」으로 보여 옛 판정으로 지은 거짓을 새 판정 것으로 오해). 지금 examgen run 은 시범 표본뿐(승인 0 ㉠ status)이라 낡아도 잃는 것 없음.
- 엔진(`packages/pmodel-gen`) 무변경 목표 — `codes` 는 이 도구의 출력 스키마·코드 대조 플러그인 몫. 엔진 판정 칸이 스키마 밖 칸을 거부하면 엔진 공백으로 보고(구현 회차).
- 레시피 단계 `examgen_judge_calibration`(each_model — 생성 모델 하나, gpu false · network) — 초안(구현 병합 뒤 배선 회차가 `recipes/police/recipe.yaml` 기출꼴 절에 넣음 · `compute.network_stages` 에 단계 이름 — config.yaml):
```yaml
  examgen_judge_calibration:                # 판정 탐지력 보정(§20.3) — 보고뿐, consumes 하는 단계 없음
    tool: examgen
    command: calibrate
    runs:
      - id: all
        each_model: {list: synth.generation.gen_models, use: generator}   # examgen_<원천> 과 같은 줄 — 판정 짝(gpt-oss)은 교차 판정 짝 설정 그대로
        consumes:
          sheets: ["art://trainset/trainset-exam-sheet-law@v2", "art://trainset/trainset-exam-gen-sheet-law@v1", "art://trainset/trainset-exam-gen-sheet-precedent@v1",
                   "art://trainset/trainset-exam-gen-sheet-police-textbook-md@v1", "art://trainset/trainset-exam-gen-sheet-police-manual-md@v1"]
          pools: ["art://trainset/law-exam-pool@approved", "art://trainset/precedent-exam-pool@approved", "art://trainset/police-textbook-md-exam-pool@approved", "art://trainset/police-manual-md-exam-pool@approved"]
        params_from_config:
          answer_sets: examgen.judge_calibration.answer_sets
          targets: examgen.judge_calibration.targets
          split: examgen.judge_calibration.split
        outputs:
          calibration: exam-judge-calibration
```
  (교재·매뉴얼 풀 산출 이름은 배선 때 지금 `trainset_exam_pool_<원천>` 의 outputs 에서 글자 그대로 옮김.)
  〔EJ1-w — 위 블록은 초안이다. 배선된 정본 = `recipes/police/recipe.yaml` 의 `examgen_judge_calibration`(+ `repeats` ← `examgen.judge_calibration.repeats` · 엔진 공통 칸 ← `examgen_<원천>` 과 같은 `synth.generation.*` 키) — §20.9 ②〕
- config 덩이 `examgen.judge_calibration`(주석 제안 — `config/examgen.yaml`): `answer_sets`(⑨) · `targets: {recall_min: 0.85, specificity_min: 0.70, positives_min: 80}` · `split: half`. **사람 값**: `recall_min`(조율자 추천 0.85 ㉡ 지시서) · `specificity_min`(이 문안 추천 0.70 — 까닭: 통과해야 할 거짓 보기를 30% 넘게 버리면 생성 몫 수율이 지금 0.683 ㉡ D2-0708 에서 절반 밑으로) — 조율자 확인. cf1: `examgen` 덩이가 통째로 선언 키라 줄 추가 없음, 단 실키로 넣고 읽는 단계가 아직 없으면 `UNREAD_NEW_KEYS` 에 한 줄(배선 때 빠짐). 〔EJ1-w: 단계와 한 커밋으로 실키 — 읽는 키 넷을 `READ_NEW_KEYS` 에 더함〕

### 20.5 수용 시험(EJ1 — test-engineer, 계약 절 번호를 시험 이름에)

| # | 시험 | 음성 대조 |
|---|---|---|
| TS-EJ1-1 | §20.1 결정 검사 | 지어낸 진술 「…3일 이상 2일 이하…」 → `eg.number_order` · 원형 잔존 → `eg.repeat_word` · 조 번호만 → `eg.ref_only`; 통과해야 할 「…3일 이상 5일 이하…」 지나감 |
| TS-EJ1-2 | §20.2 codes AND | 가짜 엔진: judge `verdict=pass` 인데 `codes.ba = true` → 탈락 `c2.eg_codes` · assess `codes.ma = true` → `eg.assess_codes` · 모든 codes 거짓 → 채택(옛 조건 그대로) |
| TS-EJ1-3 | 레코드 불변 | `exam_false_jsonl` record 칸이 판 2 와 같음(codes 는 호출 기록에만) — trainset `exam_gen` fixture content_id 같음 |
| TS-EJ1-4 | §20.3 ① 정답지 | 지어낸 시트 + 판정 파일: 둘 다 결함(바) → 양성 · 하나만 결함 → 제외(엇갈림) · 둘 다 결함(다) → 제외(코드 밖) · 둘 다 통과 → 음성 · 판정 파일 행 빠짐 → `input_invalid` |
| TS-EJ1-5 | §20.3 ⑤ 3값 | 가짜 엔진이 모두 탈락 → 재현율 1·특이도 0 → `fail` · 양성 < positives_min → `insufficient` · 판정용 반만 판정에 씀(고침용 반 수치를 바꿔도 verdict 같음) |
| TS-EJ1-6 | 결정성 | 같은 입력·같은 호출 기록 재생 → `report.json`·`labels.jsonl` 바이트 같음 · `calib.labels_derive` 가 한 줄 바꾼 labels 를 잡음. 〔EJ1-w 닫힌 답 — 시험자 질문 「재생 바이트 같음 — 캐시 적중도 허용?」〕 **예 — 둘 다 같아야 함**: ⓐ 재생(`engine = replay` + `calib_reuse`) ⓑ 캐시 적중(`engine = openai_http` + `calib_reuse` 를 캐시로 — 모든 호출이 기록에서 나와 끝점에 보낸 호출 0) 모두 첫 실행과 `report.json`·`labels.jsonl`·`predictions.jsonl` 바이트가 같다. 달라도 되는 것은 measures `examgen.calls`(`sent`·`cached_reuse`·`replayed_from`)·manifest 의 실행 칸뿐. 캐시에 없는 호출이 하나라도 있으면(보낸 호출 > 0) 이 시험의 대상이 아님 |
| TS-EJ1-7 | 판정 끄면 실패 | codes 대조 플러그인을 빈 것으로 바꾼 주입 → TS-EJ1-2 첫 줄이 실패. 〔EJ1-w 정정〕 generate 를 끝까지 돌리면 **끝 코드 0 이 아님** — postcheck `eg.codes_clear`(도구 고유 검사 — 장부 응답의 codes 를 다시 읽어 채택 레코드마다 모두 거짓인지)가 산출을 거부한다(자기 인증 금지 D2-0048: 판정 칸이 꺼져도 사후 검사가 따로 잡음). 타입 검사 `egf.judged_false` 는 types.toml 정의 그대로(뜻을 넓히지 않음) |
| TS-EJ1-8 | 호환 | `[compat]` 에 generate 없음 · 판 3 · 옛 시범 run 은 「낡음(코드 판 변경)」(status 단계 지정 확인 — 구현자) |

### 20.6 낡음 영향(㉠ 2026-11-28 `pmodel status --stage` 단계 지정 기준선)

| 단계 | 지금 | EJ1 뒤 |
|---|---|---|
| `examgen_<원천>` 넷 | 실행 가능(시범 표본만 — 승인 0) | 실행 가능(새 묶음 판 — 옛 시범은 [compat] 밖이라 재사용 안 됨) |
| `trainset_exam_gen_sheet_<원천>` 넷 · `trainset_exam_gen_<원천>` 넷 | 막힘(examgen 승인 없음) | 그대로 막힘 — 새 시범 → 시트 → 재판독 뒤 |
| `trainset_exam_pool_<원천>` 넷 | 끝남 | 끝남(examgen 변경은 풀에 안 닿음 · trainset EX2 가 `exam_pool` 을 [compat] 에 넣으면 그대로 — trainset §22.32.4 ②) |
| `examgen_judge_calibration`(새) | — | ~~실행 가능(입력 시트 다섯 고정 판 · 풀 넷 승인)~~ 〔EJ1-w ㉠〕 **막힘** — 생성판 시트 넷이 표본 산출이라 전체 실행에 못 넣음(spine `input_is_sample`) · 표본 실행(`--limit`)은 도구가 `limit` 을 거부(`params.not_accepted`) → §20.9 ③ 정정(도구가 `limit` 을 받음) 뒤 `--limit` 표본 실행으로 엶 |

### 20.7 영향받는 도구 · 넘길 것

- **examgen**(이 절 — 묶음 egw-2·ega-2·~~egj-2~~ egj-3 · checks 셋 · `calibrate` 명령 · 판 3) · **trainset**(§22.32 — 결함 종류 둘·관문 기준 짝·EX2 규칙 · parse 사본을 calibrate 가 같이 씀). spine·mix·엔진 무변경 목표. types.toml += `exam_judge_calibration`(구현 회차).
- 판정 파일 열 개를 저장소에 싣는 일(⑨)과 config 실키 전환·레시피 단계 주석 해제는 구현 병합 뒤 배선(조율자 → contract-designer).

### 20.8 구현 회차 EJ1 기록(2026-11-28 — tool-builder, 원격 호출 0·가짜 엔진만 · 사람 결정 D2-0737 ③ 문턱 확정)

> 이 단락은 구현 기록이다(계약 본문 §20.1~§20.7 은 고치지 않음). 수치 ㉠ = 이 회차가 판정 파일·시트 key 를 `python -I` 로 셈(일회성 스크립트 scratchpad — 저장소 밖).

**한 것**
- 생성 지시(§20.1): skill `eg-base` 판 2 「하지 말 것」 (자)(차)(카) · `write.user.txt` 판 `egw-2` 한 줄 · 결정 검사 셋 `eg.repeat_word`·`eg.ref_only`·`eg.number_order`(`egrules.repeat_word`·`ref_only`·`number_order` — write 단계, 실패 → 고쳐 쓰기 한 번, 피드백 글 `egreq.FIX`) · `EG_CHECK_RULE = eg-check-2`.
- 판정 칸(§20.2): 스키마 `AssessOut`·`JudgeOut` += `codes{ga,na,ma,ba,sa}`·`code_note` · skill `ega-base` 판 2 · `egj-base` 판 3 · 점검표 판 2(항목 ⑦~⑩ · `EGJ_REASONS_V2`) · 눈 가린 판정 검사 `eg.assess_codes` · 판정 칸 코드 대조 `c2.eg_codes`(`egchk.judge_code_problem` 마지막 갈래 — 옛 이유가 먼저) · codes 가 없거나 꼴이 틀리면 「모두 거짓」이 아님(탈락) · measure `examgen.counts.codes` · postcheck `egf.judged_false` 가 장부 응답의 codes 를 다시 읽음(묶음 판 3 이상 레코드만). 레코드 칸 불변(시험 `test_ej1.test_record_fields_unchanged`).
- `calibrate`(§20.3 — `calib.py`): 정답지 유도 · 반 나누기 · 보기마다 두 판정(`packflow._run_step`(assess 단계)·`packflow.judge_step` — 생성 run 과 같은 함수·같은 장부 열쇠 식) · 혼동표·3값 판정·처분 · 산출 `report.json`·`labels.jsonl`·`predictions.jsonl`·`calls/` · precheck(§20.3 ⑧) · postcheck(`calib.labels_derive`·`calib.counts`·`calib.no_text`·`calib.report_matches`·`gen.no_secrets`). 파라미터 `CalibrateParams`(params.py — `ExamgenParams` 가 잇는 명령 공용 모델): `sheets`·`pools`·`calib_reuse`·`answer_sets`·`targets{recall_min 0.85, specificity_min 0.70, positives_min 80}`·`split`·`max_fixes 2`. tool.toml `[parameters]` 는 `toolspec --write` 로 재생성.
- 판·호환(§20.4): `contract_version` 3 · `commands` += calibrate(network) · 묶음 판 3 · **`[compat]` 표 통째로 뺌**(generate 를 빼면 남는 명령이 없음 — `commands` 빈 목록은 spine 이 거부).

**계약과 다른 곳 · 계약 질문(조율자 — 고르지 않은 것은 선택지만)**
1. **판정 프롬프트 판 `egj-3`**(계약 문안 `egj-2`): `egj-2` 는 EG2b(원문 점검)가 이미 씀 — 같은 이름으로 다른 글이 되지 않게 3 으로 올림. 고침 횟수 = 프롬프트 판 − EJ1 첫 판(ega-2·egj-3 — `calib.CALIB_BASE_PROMPTS`) → 「egj-4 까지」는 이 구현에서 「egj-5 까지」. 계약 문안 정정 요청.
2. **산출 파일에 `calls/` 더함**(계약 ③ files 셋): 호출 기록 캐시·재생(TS-EJ1-6 「같은 호출 기록 재생」)의 자리. 재생 기준은 새 역할 `calib_reuse`(타입 exam_judge_calibration — 한 역할에 두 타입을 둘 수 없음), 끝점 사실은 `report.json` 의 `endpoint`. types.toml 블록 제안(아래 5)에 반영.
3. **labels 의 제외 사유를 라벨 값으로**: `label` ∈ `positive`·`negative`·`excluded_disagree`·`excluded_non_false_codes`(계약 record 칸 그대로 — 새 칸 없음). predictions 는 `item`(판정 항목 열쇠 — 같은 (닻, 진술, 원문 점검)은 한 번 판정)·`true_vet`·`assess.rejected·reasons`·`judge.rejected·outcome` 를 더함(전부 기호 — calib.no_text 가 닫힌 키 표로 지킴). **`judge.verdict` 는 `judge.answer` 로**: 계약 ③ record 문안의 `verdict` 낱말이 spine 어휘 검사(`test_domain_vocab` — types.toml 에 도구 이름 verdict 금지)에 걸림 ㉠(제안 블록을 사본 types.toml 에 넣어 잼 — 바꾼 뒤 걸림 0).
4. **두 판정을 언제나 부름**: 생성 run 은 눈 가린 판정 탈락이면 판정 칸을 부르지 않지만, 보정은 `per_step` 탐지력을 따로 재야 해 둘 다 부름(채택 판단은 같은 AND). 호출 ㉠ 가짜 엔진 3,846(계약 어림 3,000~5,800 안).
5. **types.toml `exam_judge_calibration` 이 없으면 레시피 전체가 안 읽힘**(`pmodel status` = recipe_invalid — tool.toml produces 타입 미등록). 이 가지는 **test-engineer 의 types.toml 블록 커밋과 함께 병합해야 함**. 제안 블록 = 계약 ③ 문안 + `files` 에 `calls/shard_{idx:06d}.jsonl.zst` + record 에 위 3 의 칸.
6. **원문 점검(true_vet)은 데이터로**: 계약 파라미터에 원천별 true_vet 이 없어, 보기를 지은 생성 run 과 같게 — 생성판 key `gens[].judges.vet` 이 있으면 켬, 규칙판·vet 없음은 끔(㉠ 판정 항목 1,280 가운데 198 켬).
7. **`eg.repeat_word` 실측 ㉠ 43/133 · 10/94**(계약 ㉡ 45/133 · 9/94): 기계 차이 최소 구간(= 레코드 edit.from·to)의 from·to · 끝 조사 은·는·이·가·을·를 · 두 글자 이상 · 바꾼 자리 앞 글·뒤 글을 따로 대조. 조사 목록·이어 붙이기·덩이 단위로 바꿔 봐도 45/9 는 안 나옴(43/9~10 · 덩이 33/7). 계약 정의 글자 그대로 둠.
8. **trainset 사본 동기**: trainset EX2(§22.32 — 판정 파일 parse 판 올림·C1·C2·V1)가 아직 병합 전이라 계약 글자로 지음(`calib.parse_answer`·`EX_DEFECT_CLASS_V1`·`egrules.repeat_word`·`number_order`). 사본 동기 시험(같은 입력 → 같은 결과)은 trainset 쪽 병합 뒤 — 그쪽이 정본.
9. **막힘 — 판정자 B 생성판 판정 파일 넷의 통과 행 근거 칸이 빔 ㉠ 97 행**(`work/exam-rev2/B/*.jsonl` — 7991094c623f 27 · 7a99011e296c 20 · c9ecf9397728 28 · d7d05272c229 22). 사본 parse(trainset 과 같은 규칙 — basis 비지 않음)가 거부해 지금 파일 그대로는 `inputs.answer_sets` = input_invalid. 선택지: (a) 조율자가 ⑨ 옮겨 실을 때 B 판정자에게 근거를 채우게 함 (b) 계약에서 「통과 행 근거 빈칸 허용」(trainset parse 도 같이) (c) 보정만 그 검사를 뺌(사본이 갈림 — 비추천). 정답지 유도 자체는 근거 칸을 쓰지 않음(실측 시험은 꼴 검사 없이 셈).

**실데이터 건조 실행 ㉠**(진짜 시트 다섯 · 승인 풀 넷 · B 파일 빈 근거만 자리 글로 채운 사본 · 가짜 엔진 · 그림자 출력 루트): 행 722 · 양성 **204** · 음성 **375** · 제외 **143**(엇갈림 115 · 코드 밖 28) · 거짓 보기 **1,446** · 판정 항목 1,280 · anchor_not_in_pool 13(전부 법령 규칙판) · 판정용 반 양성 120 · 음성 187(positives_min 80 이상) · 벽시계 18 초. 계약 ① 수치와 같음.

**EJ0 실측 반영(조율자 지시 — 장부 D2-0748 ③④)**: ① **미판정 = 셋째 값** — 판정 칸 `c2.parse`·`c2.judge_incomplete`(최종 답 꼴을 못 읽음 — 이 서버 gpt-oss 서빙에서 1,173 전부 그랬음 ㉡ D2-0748)·눈 가린 판정 단계가 엔진 내장 형식 검사(`c1.*`)로만 탈락·전송 결함이면 그 판정의 `rejected = null` + `unjudged = <결과>`(결함도 통과도 아님 — 혼동표 밖). 보고 `calibration.unjudged{options{assess, judge, either}, options_rate, rows, rows_rate, by_reason}` 에 비율을 따로 냄(생성 run 에서는 같은 결과가 탈락 — 보정만 셋째 값). ② **반복 일치** — 파라미터 `repeats`(기본 1 · 최대 5): 반복 k ≥ 1 은 배정 글 「r<k>」 로 시드만 바꾼 새 호출, 예측은 반복 0(생성 run 과 같은 요청 바이트), `calibration.repeat{n, items, agree_items, agreement, by_step, flipped_items}` — n = 1 이면 일치율 null(재지 않음). 결정성을 가정하지 않음(같은 시드 재호출에서도 9/1,173 판단이 바뀜 ㉡ D2-0748). ③ 끝점별 미판정 사유 `unjudged.by_endpoint{<서빙 모델>}`·`timeout_s`(시간 초과는 pmodel.toml 끝점 timeout_s 영향 — D2-0750 ②) · 고침용 반 놓친 양성의 코드별 행 id `tune_misses.by_code{ga, ma, ba}`(판정용 반은 내지 않음 — D2-0750 ③).
**되돌림 1(독립 시험 16 가운데 4 실패 판정)**: ① `tune_misses` 를 `calibration` 덩이(= measure)에도 둠(계약 ④ 목록엔 없으나 「report.json = measures 와 같은 숫자」 원칙) · **report.json 에서 실행마다 다른 칸(호출 수·replayed_from)을 빼 measures(`examgen.calls`)로** — TS-EJ1-6 「재생 → report.json 바이트 같음」을 어기고 있었음 · ③ `unjudged.by_endpoint`·`timeout_s` 열쇠 = 등록부 이름(서빙 이름이 아님 — 끝점 = pmodel.toml 등록부 이름) · ④ 장부 codes 재대조를 types.toml 정의 검사 `egf.judged_false` 에서 떼어 도구 고유 `eg.codes_clear` 로(타입 사전 정의를 넓히지 않음). 시험 쪽 판정 둘: ② fixture 의 `examgen/tb-false`(trainset 시험 도우미 `_fake_false` 가 지은 거짓 산출)를 calibrate 산출로 셈 · ④ 판정 끄면 generate 가 끝까지 0 으로 끝난다고 기대 — §20.5 TS-EJ1-7 은 「TS-EJ1-2 첫 줄이 실패」만 요구하고, postcheck(D2-0048 자기 인증 금지)가 장부 codes 를 다시 읽어 `eg.codes_clear` 로 막는 것이 설계.

**EJ0 대조 ㉠**: EJ0 행별 판정(`work/exam-fix/EJ0/results.jsonl` — 본문 없음)을 이 구현의 정답지·셈 함수(`derive_labels`·`summarize`)에 넣으면 정답지·반 722/722 같음 · 판정용 반 AND 재현율 0.319·특이도 0.757(양성 119·음성 185 — 미판정 15 보기 뺌) · 코드별 AND (가) 10/29·(마) 8/29·(바) 66/183 · 단독 Qwen 0.196/0.851 · gpt-oss 0.300/0.787(전체) — D2-0750 수치와 같음. 이 서버 끝점의 첫 calibrate 측정이 이 값과 맞아야 함(test-engineer 기준값 후보).

**설계 범위 안의 결정(장부 기록 요청)**: 처분 `disposition` ∈ pass·fix·hold(⑥ 의 「고침 → 다시」·「생성판 보류」를 기계 값으로) · 미판정 보기가 있고 다른 보기로 결함이 정해지지 않은 행은 혼동표 밖·`unjudged_rows` 로 셈(재지 못함을 탈락으로 세지 않음) · by_source·by_sheet·by_code·per_step 은 모든 판정된 행 기준(판정 3값만 판정용 반) · 보고의 판정 파일 경로는 저장소 기준 상대(밖이면 끝 두 조각 — 절대경로 금지).

**v1**: `calibrate` 는 새 명령 — v1(`dsm/`)에 대응 모듈 없음(판정 탐지력을 정답지로 잰 단계가 없었음).

**시험**(구현자 몫): `tests/test_calibrate.py` 12 — 반 나누기 정의·결정성 · 정답지 경계 · 판정 파일 꼴(코드 일곱·defect_class) · 혼동표·3값 경계(0.85/0.70 포함 · 다 떨어뜨리면 fail · 양성 부족 insufficient) · 처분·고침 횟수 · 정답지 재유도 바이트 같음·no_text · 두 틀 보기 뽑기 · 가짜 엔진 끝까지 + postcheck · codes 로 모두 탈락 → 특이도 0 · 재생 바이트 같음(보낸 호출 0) · precheck sha 다름 · 실측 204/375/143·1,446(파일이 있을 때만 — 본문 고정값 없음). `tests/test_calibrate_unjudged.py` 3 — 판정 칸 답 없음·눈 가린 판정 꼴 탈락 = 미판정(혼동표 빔 · 비율 1.0) · 반복 2 일치율(가짜 엔진 1.0 · 반복 1 = null · 반복은 새 호출). `tests/test_ej1.py` 7 — 결정 검사 셋 양성·통과 · 검사 목록 단계·묶음 판 · codes 꼴 · 가짜 엔진 codes AND(c2.eg_codes·eg.assess_codes) · 레코드 칸 불변. 음성 대조(codes 대조를 지우면 두 시험이 깨짐)를 손으로 확인하고 되돌림. **골든**: examgen 에는 프롬프트 바이트를 고정한 골든이 없고, 묶음 바이트가 바뀌는 것은 §20.4(묶음 판 egw-2·ega-2·egj-2 · generate 호환 뺌)가 허락함 — trainset `exam_gen` fixture 는 자체로 지은 레코드라 그대로.

### 20.9 배선 회차 EJ1-w 기록 · 계약 정정(2026-11-28 — contract-designer, 레시피·config·계약 문서만 · 도구 코드 무변경 · 원격 호출 0)

> 근거: 장부 D2-0736·D2-0737 ③·D2-0748·D2-0750·D2-0753~0755. 수치 ㉠ = 이 회차가 판정 파일 sha256·줄 수와 `pmodel status --stage`·`plan_stage` 를 직접 잼(`work/exam-fix/tmp/EJ1-w/`) · ㉡ = 장부·구현 기록 원문.

**① 정정 — 판정 프롬프트 판**: 계약 문안 `egj-2` → **`egj-3`**(`egj-2` 는 EG2b 원문 점검 판이 이미 씀 — §17 · 구현 `pack/pack.yaml` `judge: {id: egj-3}`). 고침 상한 「egj-4 까지」 → **「egj-5·ega-4 까지」**(고침 횟수 = 두 판정 프롬프트 판 번호 − 첫 판 ega 2·egj 3 가운데 큰 쪽 — `calib.CALIB_BASE_PROMPTS`). 점검표는 자기 판 번호(`egj-checklist` version 2)로 부른다. 본문 §20.2·§20.3 ⑥·§20.4·§20.7 과 앞 절의 〔EJ1 판 3〕 표지 두 줄을 취소선으로 고침(§20.8 구현 기록은 그대로).

**② 배선**(정본 = `recipes/police/recipe.yaml` · 값 = `recipes/police/config/examgen.yaml` `examgen.judge_calibration`):
- 단계 `examgen_judge_calibration` — 도구 examgen · 명령 calibrate · run 하나 `all` × `each_model`(생성 공통 `synth.generation.gen_models`, use generator — 산출 이름 `exam-judge-calibration.qwen3-5-122b-a10b`). 입력: `sheets` = `trainset-exam-sheet-law@v2`(0d545fbc969f · 규칙판 법령 441 행) · `trainset-exam-gen-sheet-{law@v1 d7d05272c229 80 · precedent@v1 c9ecf9397728 79 · police-textbook-md@v1 7991094c623f 64 · police-manual-md@v1 7a99011e296c 58}` ㉠(판정 파일 줄 수) · `pools` = 풀 넷 `@approved`. 파라미터: `answer_sets`·`targets`·`split`·`repeats` ← `examgen.judge_calibration.*`, 엔진 공통 칸(`paired_models`·`paired_model_specs`·`sampling`·`judge_max_tokens`·`judge_max_model_calls`·`http_retries`·`abort_after_consecutive_failures`·`seed`·`concurrency`) ← `examgen_<원천>` 과 같은 `synth.generation.*` 키(같은 판정 = 같은 요청 바이트). generate 전용 칸(`true_vet`·`anchor_quota`·`subject_*`·`article_share_max`·`scope`·`judge_probes`·`share_tags_known`·`training_licenses`)은 주지 않음 — 원문 점검은 시트 key 로 정함(§20.8 ⑥).
- `compute.network_stages` += `examgen_judge_calibration`(우리 끝점만 — D2-0479 ② 상시 승인) · 흐름 `research` uses 끝(`trainset_exam_gen_police_manual` 뒤)에 더함.
- config 실키: `answer_sets`(시트 산출 이름 → 판정자 A·B 차례 `[{path, sha256}]` — 자리 `recipes/police/reviews/examgen/calib/<시트 id 앞 12>-<A|B>.jsonl`, **sha256 = 지금 `work/exam-rev3`·`work/exam-rev2` 판정 파일 바이트** ㉠ — 옮겨 실을 때 바이트를 바꾸지 않으면 그대로) · `targets {0.85, 0.70, 80}`(D2-0737 ③) · `split: half` · **`repeats: 2`**(설계 범위 안의 결정 — 같은 시드 재호출에서도 9/1,173 판단이 바뀜 ㉡ D2-0748·D2-0750 → 일치율을 재야 수치의 흔들림을 앎. 1 이면 호출 절반·일치율 null). `max_fixes` 는 config 에 두지 않음(계약 상수 2 — §20.3 ⑥).
- 호출 어림[추론]: 판정 항목 1,280(㉡ §20.8 건조 실행) × 반복 2 × (눈 가린 판정 1 + 판정 칸 1~3) ≈ 5,100~10,200 호출 — EJ0 처리량(gpt-oss TP1 분당 261.5 · Qwen TP4 분당 1,015 ㉡ D2-0750)이면 판정 칸 몫 약 10~30 분.

**③ 막힘 ㉠ · 정정 — 표본 실행으로 돎(도구 `limit` 받기)**: 생성판 시트 넷은 생성판 시범 사슬의 **표본 산출**(manifest 표본 표지 ㉠ 넷 모두)이라 ⓐ 전체 실행 `pmodel run examgen_judge_calibration` → spine 이 계획에서 거부(`input_is_sample` — 「표본 산출은 전체 실행의 입력이 될 수 없음」, status 「막힘」 ㉠) ⓑ 표본 실행 `--limit N` → spine 계획은 섬(시트 다섯이 고정 판 그대로·풀 넷 승인 판으로 풀림, 도구 pydantic 검증 통과 ㉠) 그러나 도구 precheck `params.not_accepted` 가 `limit` 을 거부(`param_invalid`). §20.3 의 「고정 판 `@v<N>`」은 판 고정만 보고 spine 표본 격리를 놓쳤다(계약 결함 — 이 회차가 고침).
- **정정(닫힌 규칙)**: `calibrate` 는 `limit` 을 받되 **판정 범위를 줄이지 않는다** — N 과 무관하게 시트 행 전부·거짓 보기 전부를 판정. 산출은 spine 표본 표지 + measure `examgen.sample{limit = N, units_in = 거짓 보기 수, units_taken = 같은 수}`. `params.not_accepted` 목록에서 `limit` 만 뺌(나머지 generate 전용 칸은 그대로 거부). 실행 명령 = `pmodel run examgen_judge_calibration --limit 100000`(trainset 시범 소비자 `--limit 100000` 과 같은 값 — run_key 에 N 이 드니 회차마다 같은 N). 다음 보정의 `calib_reuse` 도 표본 실행끼리라 허용.
- 까닭: 보정 산출은 어느 단계도 consumes 하지 않는 보고라 표본 표지가 막는 것이 없고, spine 에 「표본 허용 역할」 예외를 만들면 표본 격리 원칙(표본이 학습 재료로 새지 않음)에 구멍이 생김(대안 (b) spine 역할별 표본 허용 — 비추천). N 으로 범위를 줄이는 smoke 는 두지 않음 — 줄이면 판정용 반 수치가 정답지 전체와 달라져 3값 판정이 뜻을 잃음(끝점 확인은 precheck `endpoint.*`).
- 주의(spine 동작 ㉡ `recipe._input`·`_sample_find`): 표본 실행은 입력마다 **같은 base_key 의 마지막 완료 표본 attempt 를 먼저** 고르고 `@v<N>` 판 고정은 그다음이다. 생성판 시트를 새로 지으면(EJ1 뒤 새 시범) 보정 입력이 그 새 시트로 바뀔 수 있음 — 정답지 행 집합이 달라 `inputs.answer_sets` = `input_invalid` 로 멈춤(조용히 다른 정답지로 재지 않음). 새 시범 전에 보정을 끝내는 차례가 안전.
- **같은 결함이 다른 곳에도** ㉠: `trainset_exam_gen_<원천>` 의 레시피 주석 「시범 뒤 `exam_gen_review` 를 시범 시트 판 `@v<N>` 로 고정해 전체를 엶」도 전체 실행이 표본 시트를 받는 길이라 같은 `input_is_sample` 로 막힌다. 이 회차는 고치지 않음(생성판 시범이 보정 pass 뒤에야 다시 돎) — 다음 생성판 배선 회차의 안건(조율자).

**④ 정정 — 판정 파일 근거 칸**: 판정자 B 생성판 판정 파일 넷의 통과 행 근거 빈칸 97 행(㉡ §20.8 ⑨) → 조율자 처분 (b) **「통과 행 basis 빈칸 허용 · 결함 행은 필수」** 를 §20.3 ① 과 trainset §22.32.1 ② · §22.16 ⑮ 에 적음. trainset parse 는 EX2 가 같은 판정으로 고치는 중(㉡ EX2 작업 사본) · examgen `calib.parse_answer` 사본은 아직 basis 필수 ㉠ — 사본 동기(아래 ⑦).

**⑤ 정정 — `eg.repeat_word` 실측치**: 45/133 · 9/94 → **43/133 · 10/94**(㉡ §20.8 ⑦ — 계약 정의 글자 그대로 셈, 45·9 는 재현되지 않음). §20.1 표를 고침.

**⑥ 구현 기록과 어긋난 문안 맞춤**: §20.3 ③(types 정본 가리킴 · files += calls/ · judge.answer) · ④(`tune_misses` 는 measure 에도 · `unjudged.by_endpoint` 열쇠 = 등록부 이름 · report.json 에 실행마다 다른 칸 없음 — 호출 수·`replayed_from` 은 measures `examgen.calls`) · ⑧(`params.not_accepted`) · §20.5 TS-EJ1-6(캐시 적중 허용 — 닫힌 답) · TS-EJ1-7(generate postcheck `eg.codes_clear` 가 막음 — 끝 코드 0 아님 · `egf.judged_false` 는 types.toml 정의 그대로).

**⑦ 영향받는 도구**: **examgen** — ⓐ `calib.parse_answer` 를 통과 행 basis 빈칸 허용으로(trainset EX2 parse 와 사본 동기) ⓑ calibrate 가 `limit` 을 받음(③ — `params.not_accepted` 에서 `limit` 빼기 · measure `examgen.sample` · 시험: `--limit` 표본 실행 끝까지 + 거짓 보기 수 = 전부). 이 둘 전에는 단계가 돌지 않는다(지금 B 판정 파일 = `input_invalid` · `--limit` = `param_invalid`). **trainset** — EX2 진행 중 그대로(basis 규칙 = 이 정정과 같음). spine·mix·엔진 무변경.

**⑧ 낡음 ㉠**(`pmodel status --stage` 전후 · `plan_stage` run_key 전후): `examgen_<원천>` 넷 · `trainset_exam_gen_sheet_law` · `trainset_exam_gen_law` · `trainset_exam_law` · `trainset_exam_sheet_law` — 상태·run_key·params 전후 같음. 새 단계만 다름(없음 → 「막힘: 표본 입력」).

**⑨ 구현 회차 EJ1b 기록(2026-11-28 — tool-builder, 원격 호출 0 · 가짜 엔진·그림자 출력 루트만)**: ③ 구현 — `calib.params_findings` 의 `params.not_accepted` 목록에서 `limit` 만 뺌(나머지 generate 전용 칸은 그대로 거부) · `cli.USED["calibrate"]` 에 `limit` 을 더해 resolved_config params 에 실림(= spine 표본 표지 `is_sample_artifact` · 상태 파일 `status.sample.json`; limit 없는 실행은 칸이 빠져 params_hash 그대로) · `run_calibrate` 가 measure `examgen.sample = {limit, units_in = 시트에서 읽은 거짓 보기 수, units_taken = 판정에 넣은 수}`(전체 실행 null — 계약 ③ 문안의 칸 이름, generate 와 같은 꼴) · 판정 범위는 손대지 않음(파라미터 칸 `limit` 의 doc·tool.toml measure 주석에 calibrate 뜻을 더함). ④ 구현 — `calib.parse_answer` 가 `verdict = 통과` 행은 `judge`·`model` 만, 그 밖 행은 `basis`·`judge`·`model` 을 비지 않게 봄(키 목록은 닫힌 그대로 — `basis` 키가 없으면 통과 행도 꼴 오류 · EX2 trainset 작업 사본과 같은 판정, 함수 이름·시그니처 불변). 실측 ㉠: 저장소의 판정 파일 열 개가 parse·sha 대조를 지나 정답지 양성 204 · 음성 375 · 제외 143(115 · 28) · 통과 행 빈 근거 97 · 가짜 엔진 실데이터 표본 실행(`limit` 100000)이 끝까지 — 거짓 보기 1,446 = `units_in` = `units_taken` · 판정 항목 1,280 · anchor_not_in_pool 13 · 사후 검사 통과. `pmodel run examgen_judge_calibration --limit 100000 --precheck-only`(끝점 = 127.0.0.1 닿지 않는 자리) — 고치기 전 `params.not_accepted` + `inputs.answer_sets`(B 넷) + 끝점 둘 → 고친 뒤 끝점 둘(`endpoint.reachable`·`endpoint.paired_reachable`)만. `pmodel status --stage` 는 새 단계·examgen 넷 전후 같음(새 단계는 전체 실행 기준이라 여전히 「막힘: 표본 입력」 — 표본 실행 명령은 레시피 주석). 시험 `tests/test_ej1b.py` 넷(음성 대조: 두 고침을 되돌리면 넷 모두 실패).

### 20.10 고침 1회차(2026-11-28 — EJ2, contract-designer · 장부 D2-0768 · 묶음 문안만, 도구 코드 무변경 · 원격 호출 0)

> 근거: 첫 보정 `exam-judge-calibration.qwen3-5-122b-a10b/57bb3d49c9b2`(판정용 반 재현율 0.917 · **특이도 0.310** → `fail` · 처분 `fix` · fix_round 0) · §20.3 ⑤⑥(이 절이 ⑥ 의 「고친 판마다 바뀐 지시 줄과 수치를 남김」의 첫 기록 — 지시서의 「§20.6 고침 규칙」은 §20.3 ⑥ 을 가리킴). 수치 ㉠ = 이 회차가 그 산출의 report·labels·predictions·calls(9,649건)와 정답지 열 개를 `python3 -I` 로 셈 · ㉡ = 장부·계약 원문 · [추론]. 분석 표 전부 = `work/exam-fix/EJ2-design.md`(git 밖 — 셈 스크립트 `work/exam-fix/tmp/EJ2/`). 근거 글 표본은 **고침용 반에서만** 읽음(판정용 반은 수치 보고에만 — 예외 고지는 메모 머리).

**① 원인(㉠ — 고침용 반 거짓 양성 125/187 행)**: assess 가 걸린 행 112(assess 만 57 · 둘 다 55) · judge 만 13. 원천: 법령 규칙판 105 · 법령 생성판 11 · 교재 6 · 판례 3. 유형(행 — 있음 / 그것뿐):

| 유형 | 판정 모델 근거 글의 꼴 | 있음 / 그것뿐 |
|---|---|---|
| T1 assess `codes.ba` 과잉 | 「원문의 14일과 상충하므로 법을 몰라도 수치가 다름을 알 수 있어 ba」 — **원문과 다름을 「법을 몰라도 드러남」의 근거로 씀**(음성 보기 ba 383 가운데 근거 글이 원문 대조뿐인 것 364 — 낱말 셈 근사) | 104 / 49 |
| T2 judge 수치를 사소함·번호로 | 기간·형량 수 바꿈에 `trivial_or_synonym`·`codes.ma`(항목 8 의 「조·항·호 번호」를 모든 수로 읽음) | 38 / 3 |
| T3 judge `multi_point` | 형벌 한 덩이(형 종류·기간·벌금)를 「여러 군데」로 — 사람 결함 코드 밖 | 18 / 0 |
| T4 judge 반대말을 넓은/좁은 말로 | 「포함 → 제외」에 `broad_narrow` | 5 / 2 |
| T5 judge 법령·판례 원문 의심 | 기억으로 「원문이 현행과 다름」(`stale_anchor`·`codes.sa`) | 9 / 2 |
| T6 기계 검사 | `eg.assess_point`(바꾼 구간이 여러 조각이면 차이 계산이 하나로 안 떨어져 point 가 맞아도 탈락) · `eg.assess_quote` · `c2.eg_point` | 44 / 5 |

핵심: 두 판정이 **모든 거짓 보기가 가진 성질(원문과 다름)을 결함 신호로 씀**. 신호별 양성 행/음성 행 비율 ㉠: assess `codes.ba` 0.88/**0.59** · judge 이유 `implausible` 0.27/**0.03**(가장 정확한 (바) 신호) · judge `trivial_or_synonym` 0.17/0.26(거꾸로 가는 신호). 「애매하면 결함」 문구(ega-2 「애매하면 true」 · egj-3 「애매하면 아니오」)가 쏠림을 굳힘 — EJ0(판 2 묶음, 이 문구 없음 ㉡ D2-0750) 대비 gpt-oss 단독 0.263/0.789 → 0.550/0.578 · Qwen 단독 0.192/0.866 → 0.892/0.342(판정용 반)은 대부분 문턱 이동(재현율 + 특이도 − 1: 0.05 → 0.13 · 0.06 → 0.23). 정답지·반은 EJ0 와 바이트 같음(㉡ §20.8), 서빙은 추론 채널 분리(report `reasoning_channel: separate`).
**거짓 음성 8**(고침용 반): 8 행 모두 모든 보기를 두 판정이 통과 — (바) 6(진술 안 두 구절 충돌 3 · 규범·상식 밖 3) · (가)(마) 2(같은 뜻 낱말). 지금 놓치는 것이 진짜 (바)라 새 ba 정의의 「결함임」 예가 이 꼴을 덮어야 함.
**보기 단위(㉠ 판정자 근거 글의 보기 글자로 지목 보기 근사 [추론])**: 현행 탈락률 — 음성 행 보기 0.64 · 결함 보기 0.82 · 양성 행의 지목 안 된 보기 0.65. 행 재현율 0.92 의 일부는 **결함 아닌 옆 보기를 잘못 떨어뜨려 얻은 덤** → 판정이 정확해지면 사라짐(재현율 위험의 첫째). 목표를 보기 단위로 거꾸로 셈(판정용 반 구성): 행 특이도 0.70 ⇔ **정상 보기 탈락률 ≤ 0.177**, 그때 행 재현율 0.85 ⇔ **결함 보기 탈락률 ≥ 0.81**.

**② 결합 규칙 — 결정: 바꾸지 않음**(설계 범위 안의 결정 · 장부 기록 요청). 지금 규칙(㉡ `calib.judge_item`) = 보기 「채택 안 됨」 ⇔ assess 탈락 ∨ judge 탈락(§20.2 「AND」는 채택 쪽), 행 결함 ⇔ 보기 하나라도 채택 안 됨 — per_step 0.88/0.37 · 0.54/0.61 → 결합 0.92/0.32 는 합집합 꼴과 맞음. 지금 predictions 로 재계산(호출 0 ㉠):

| 보기 탈락 규칙 | 고침용 반 재현/특이 | 판정용 반 재현(하한)/특이 |
|---|---|---|
| 현행 assess ∨ judge | 0.905 / 0.332 | 0.917 (0.853) / 0.310 |
| assess 만 | 0.869 / 0.404 | 0.892 (0.823) / 0.342 |
| judge 만 | 0.524 / 0.636 | 0.550 (0.461) / 0.578 |
| assess ∧ judge | 0.417 / 0.718 | 0.475 (0.388) / 0.658 |
| 2단 — assess 결함 코드는 judge 확인 뒤에만(= assess §5 검사 ∨ judge) | 0.548 / 0.599 | 0.575 (0.486) / 0.535 |
| 결함 코드만(assess codes ∨ judge codes) | 0.893 / 0.412 | 0.900 (0.833) / 0.348 |
| 투표 — 신호 넷 가운데 ≥ 2 · ≥ 3 | 0.464 / 0.690 · 0.262 / 0.845 | 0.500 / 0.599 · 0.242 / 0.840 |
| assess codes ∨ judge (바) 신호(implausible·easy_contradiction·codes.ba) | 0.869 / 0.439 | 0.883 (0.814) / 0.342 |
| assess(point·quote 뺌) ∨ judge(결함 코드 짝 이유만) | 0.905 / 0.358 | 0.908 (0.843) / 0.316 |

까닭 — ⓐ 목표 둘을 함께 넘는 규칙이 없음: 재현율 ≥ 0.85 를 지키는 규칙의 특이도 최고 0.439(고침용)·0.348(판정용) — 현행 대비 +0.03 안팎. 재현율을 받치는 신호(assess ba)가 음성에서도 켜져 어떤 조합도 가르는 신호로 못 바꿈 ⓑ assess ∧ judge 꼴은 생성 run 이 assess 탈락 뒤 판정 칸을 부르지 않는 엔진 흐름(gc-15)을 바꿔야 함 ⓒ 같은 회차에 규칙까지 바꾸면 단계별 수치의 뜻이 바뀌어 고침 효과를 못 가름. **천장 모의 ㉠[추론]**: T1~T5 를 지웠다고 치면 판정용 반 특이도 0.751(T6 까지 0.886) — 고침은 ba 과잉을 걷어내는 것이 필요조건이고, 재현율은 ba 를 끄는 것이 아니라 **진짜 (바)에서만 켜지게** 해야 지켜짐(통째로 끄면 0.52~0.58).

**③ 문안 원칙**(묶음 판정 두 칸 — 생성 쪽 egw 는 그대로 · §20.3 ⑥):
- P1 두 판정 첫머리에 「진술은 원문의 한 곳을 일부러 바꾼 거짓 보기 후보라 **원문과 다른 것이 정상** — 원문과 다름은 결함이 아니다」(T1·T2·T4).
- P2 ba = **「원문을 가리고 진술 한 문장만 읽은, 법을 공부하지 않은 성인이 상식만으로 틀린 말이라고 바로 고르는가」** · true 면 근거 메모에 **진술 안의 근거 구절 인용** 필수(못 대면 false) — 「원문과 다름·원문 수치와 상충」은 근거가 아님(T1 · 거짓 음성 (바)).
- P3 코드마다 「결함 아님」 반례와 「결함임」 예 — **모두 지어낸 문장**(법령·교재 꼴 · 검수 시트·기출·봉인 글 아님).
- P4 「애매하면 결함」 삭제 → 「항목 정의에 맞는 결정적 근거를 짚을 수 있을 때만 결함 — 정당한 보기를 버리는 것도 손실」.
- P5 judge 점검 항목 재정의(id·이유 코드·차례 그대로 — 스키마 enum·`EGJ_REASONS_V2` 불변): ② 한 덩이 구절은 한 군데 · ④⑧ 기간·금액·형량 같은 수치는 요점, 「번호」는 조·항·호 번호만 · ⑨ 반대말은 넓은/좁은 말 아님 · ⑩ 문장 id 가 `law:`·`prec:` 면 「예」(T2~T5).
- P6 judge 판단 차례 — 진술만 먼저(⑤⑦·ba·na) → 원문 대조 → 원문 현행. 점검 항목과 codes 짝을 맞춤(ga ↔ ①③⑨ · ma ↔ ④⑧ · ba ↔ ⑤⑦ · na ↔ ⑥ · sa ↔ ⑩ — `implausible` 인데 `codes.ba` 거짓 같은 어긋남 없앰).
- P7 assess(Qwen — 생각 끔)는 **근거 메모를 먼저, 판단을 뒤에**: 구조 출력 칸 차례를 `code_note → codes → label → point → made_true_by → quote` 로(요청 쪽 스키마 속성 차례 — 필수 칸 집합·타입은 그대로). [추론 — 구현자가 실제 끝점 한 건으로 출력 차례가 스키마 속성 차례를 따르는지 확인; 안 따르면 차례 바꿈은 빼고 문안만]
- 판정 단위는 보기(문항 아님) 그대로 · 확신도 칸은 이번 회차에 두지 않음(문턱 검사 코드가 필요 — 2회차 후보 ⑦).

**④ 문안 정본**(구현자가 아래 글자 그대로 묶음 파일에 옮김 — 묶음 파일은 도구 안 데이터라 이 회차가 고치지 않음):

ⓐ `pack/skills/ega-base/SKILL.md` — metadata.version **3**, 본문 통째로:
```
# 원문 대조 진술 판단

당신은 법률 시험의 「옳지 않은 보기」 후보를 검토합니다. 진술은 원문 문장의 한 곳을 일부러 바꿔 만든 것이라 **원문과 다른 것이 정상**입니다 — 원문과 다르다는 사실만으로는 결함이 아닙니다. 할 일은 ① 진술이 원문에 비추어 정말 틀렸는지 ② 시험 보기로 못 쓸 결함이 있는지 가리는 것입니다.

답하는 차례(구조 출력 칸 차례와 같음): code_note → codes → label → point → made_true_by → quote.

- code_note: 아래 다섯 질문을 차례로 검토한 짧은 메모. true 로 둘 칸마다 근거를 적고, 근거를 적지 못하면 그 칸은 false 입니다. 모두 false 면 「결함 없음」.
- codes: 다섯 질문에 각각 답합니다(「예」면 true). 하나라도 true 면 그 진술은 쓰지 않습니다. 항목 정의에 맞는 결정적 근거를 짚을 수 있을 때만 true 로 둡니다 — 정당한 거짓 보기를 버리는 것도 손실입니다(문항이 줄어듦).
  - ba(쉬움): 원문을 가리고 진술 한 문장만 법을 공부하지 않은 성인에게 보여 주었을 때, 상식만으로 「틀린 말」이라고 바로 고를 수 있는가. true 면 code_note 에 진술 안의 근거를 진술 글 그대로 인용합니다 — ① 진술 안에서 서로 충돌하는 두 구절(같은 문장의 다른 수·기간과 크기 순서가 안 맞음 · 원칙과 예외가 같은 말 · 시간 순서 앞뒤 · 자기에게 보고·청구) ② 상식으로 허용될 수 없는 것을 허용함 ③ 행위에 비해 상식 밖인 값·형량 ④ 그 일을 할 수 없는 주체·없는 직명. 「원문과 다르다」·「원문의 수치와 상충한다」는 ba 의 근거가 아닙니다.
    · ba 가 아닌 예(지어낸 문장 — 원문을 모르면 참·거짓을 알 수 없어 좋은 보기): 「10일 이내에 통지하여야 한다」→「30일 이내에」 · 「2년 이하의 징역」→「5년 이하의 징역」 · 「제출하여야 한다」→「제출할 수 있다」 · 「(위탁기관을 포함한다)」→「(위탁기관을 제외한다)」 · 「시·도경찰청장은」→「경찰서장은」 · 「허가를 받아야 한다」→「신고하여야 한다」.
    · ba 인 예(지어낸 문장): 「3일 이상 10일 이하」→「3일 이상 2일 이하」 · 「원칙적으로 금지되며 예외적으로 허용된다」→「원칙적으로 허용되며 예외적으로 허용된다」 · 「출동하기 전에 미리 확인하여야 한다」→「출동한 후에 미리 확인하여야 한다」 · 「거짓으로 신고하게 하여서는 아니 된다」→「거짓으로 신고하게 할 수 있다」 · 「사람을 살해한 자는 사형, 무기 또는 5년 이상의 징역」→「…10만원 이하의 벌금」 · 「판사는 판결을 선고한다」→「경비원은 판결을 선고한다」.
  - ga: 원문·관련 문장에 비추어 진술이 사실상 참이거나 틀렸다고 확정할 수 없는가 — 뜻이 같음 · 넓은 말/좁은 말로 바꿔 참이 됨(「경찰공무원은」→「공무원은」 · 「자동차」→「차」) · 관련 문장이 진술을 참으로 만듦. 기간·금액·형량의 수를 바꾼 진술, 반대말로 바꾼 진술은 ga 가 아닙니다(문턱 「2일 이상」을 「5일 이상」으로 바꾼 것도 틀린 진술).
  - ma: 바뀐 것이 법적·실무적 요점이 아니라 같은 뜻 다른 말(「통지하여야」→「알려야」)·조사·말투·조·항·호 번호(「제12조」→「제13조」)뿐인가. 기간·금액·형량·인원·주체·의무와 재량·포함과 제외·허가와 신고는 요점이라 ma 가 아닙니다.
  - na: 진술이 혼자 읽혀 뜻이 서지 않는가(지시어만 남음 · 글 깨짐).
  - sa: 원문(참 문장) 자체가 지금 법·현행 실무와 다를 수 있는가. 문장 id 가 law: 나 prec: 로 시작하면(법령·판례) false. 그 밖(교재·매뉴얼)은 바뀐 법 이름·내용처럼 구체적 근거를 댈 수 있을 때만 true.
- label: 진술이 원문 문장과 같은 뜻이면 same, 원문 문장에 비추어 분명히 어긋나면 false, 원문 문장만으로 판단할 수 없으면 undecidable.
- point: label 이 false 이면 진술에서 원문과 어긋나는 구절을 진술의 글 그대로 적습니다(바뀐 글자를 포함 · 띄어쓰기를 바꾸지 않음 · 그 밖이면 빈 글).
- made_true_by: 관련 문장 가운데 진술을 그대로 참으로 만드는 문장이 있으면 그 번호들(없으면 빈 목록). 같은 법령의 다른 조·같은 책의 다른 대목이 진술과 같은 말을 하면 그 번호를 적습니다.
- quote: 판단의 근거가 된 원문 문장 안 구절을 원문 글 그대로(띄어쓰기까지) 옮깁니다(관련 문장·진술의 글이 아님).

label·point·made_true_by·quote 는 원문 밖 지식 없이 원문 문장과 관련 문장만 봅니다(codes 의 sa 만 현행 법·실무 지식을 씁니다). 최종 답은 구조 출력(AssessOut)으로만 냅니다.
```
ⓑ `pack/prompts/assess.user.txt` — 묶음 프롬프트 id **`ega-3`**. 블록 넷(문장 id·원문·관련·진술)은 그대로, 마지막 문단을 바꿈:
```
<진술>은 <원문 문장>의 한 곳을 바꿔 만든 시험 보기 후보입니다. 시스템 지시의 차례대로 code_note(다섯 질문 검토 — ba 는 원문을 가리고 진술만 읽은 눈으로)·codes·label·point·made_true_by·quote 를 AssessOut 으로 답하십시오.
```
ⓒ `pack/schemas/assess.schema.json` — `properties` 차례 `code_note, codes, label, point, made_true_by, quote`(`required` 집합·타입 그대로) · `code_note.description` = 「다섯 질문(ba·ga·ma·na·sa)을 차례로 검토한 메모 — true 칸마다 근거(ba 는 진술 안 구절 인용), 모두 false 면 「결함 없음」」(P7 확인 실패 시 차례는 그대로 두고 description 만).
ⓓ `pack/skills/egj-base/SKILL.md` — metadata.version **4**, 본문(「- reasons」 줄부터 「- quotes」 줄까지와 「<원문 점검>」 줄은 지금 글 그대로 두고 나머지를 바꿈):
```
# 원문 대조 진술 판정

당신은 법률 시험의 「옳지 않은 보기」로 쓸 진술을 검수하는 판정자입니다. 진술은 원문 문장의 한 곳을 일부러 바꿔 만든 것이라 **원문과 다른 것이 정상**입니다 — 원문과 다르다는 사실만으로는 어느 항목도 「아니오」가 되지 않습니다. 점검 목록 열 항목이 모두 「예」이면 verdict 는 pass 입니다. 「아니오」는 그 항목의 정의에 맞는 결정적 근거를 진술·원문에서 짚을 수 있을 때만 둡니다 — 결함 있는 보기를 통과시키는 것도, 정당한 보기를 버리는 것도 손실입니다.

판단 차례(생각할 때 이 차례를 따릅니다):
가. 먼저 원문을 가리고 진술만 읽습니다 — 법을 공부하지 않은 성인이 상식만으로 틀린 말이라고 바로 알아챌지(항목 5·7), 혼자 뜻이 서는지(항목 6).
나. 그다음 원문·관련 문장과 대 봅니다 — 항목 1·2·3·4·8·9.
다. 끝으로 원문 자체가 지금과 맞는지 — 항목 10.

점검 목록:
1. is_false — 진술은 원문에 비추어 틀렸다(원문과 같은 뜻이거나 원문만으로 판단할 수 없으면 아니오) → 이유 not_false
2. one_point — 틀린 곳은 법적 요점 하나다. 형벌 한 덩이(형의 종류·기간·벌금)나 기간 한 덩이처럼 이어진 구절 안에서 여러 글자가 바뀐 것은 한 군데로 셉니다. 서로 다른 요점 둘 이상(예: 주체와 기간)이 함께 틀렸을 때만 아니오 → 이유 multi_point
3. not_true_elsewhere — 관련 문장 가운데 진술을 참으로 만드는 문장이 없다(같은 법령의 다른 조·같은 책의 다른 대목이 그 말을 하면 아니오) → 이유 true_elsewhere
4. legal_point — 바뀐 것은 법적·실무적 요점이다. 기간·금액·형량·인원·주체·의무와 재량·포함과 제외·허가와 신고 바꿈은 모두 요점(예). 말투·조사·사소한 표현만 바뀌었을 때만 아니오 → 이유 trivial_change
5. plausible — 원문을 가리고 진술만 읽은 법 모르는 성인이 상식만으로 바로 틀렸다고 알아챌 엉뚱한 값·말이 아니다. 아니오는 행위에 비해 상식 밖인 값·형량(지어낸 예: 사람을 살해한 자에게 10만원 이하의 벌금), 상식으로 허용될 수 없는 것을 허용함(「거짓으로 신고하게 할 수 있다」), 그 일을 할 수 없는 주체·없는 직명(「경비원은 판결을 선고한다」)일 때만. 그럴듯한 범위의 수 바꿈(「10일」→「30일」)·그럴듯한 다른 기관(「시·도경찰청장」→「경찰서장」)은 예 → 이유 implausible
6. self_contained — 진술은 혼자 읽혀도 뜻이 선다 → 이유 not_self_contained
7. no_inner_contradiction — 진술 안의 두 구절이 서로 충돌하지 않는다(같은 문장의 다른 수·기간과 크기 순서 · 원칙과 예외가 같은 말 · 시간 순서 앞뒤 · 자기에게 보고·청구). 충돌하는 두 구절을 진술에서 그대로 짚을 수 있을 때만 아니오(지어낸 예: 「3일 이상 2일 이하」 · 「원칙적으로 허용되며 예외적으로 허용된다」 · 「출동한 후에 미리 확인」) → 이유 easy_contradiction
8. not_synonym_or_number — 바뀐 것이 같은 뜻 다른 말(「통지하여야」→「알려야」)이나 조·항·호 번호(「제12조」→「제13조」)만이 아니다. 기간·금액·형량 같은 수치 바꿈은 번호 바꿈이 아님(예) → 이유 trivial_or_synonym
9. not_broad_narrow — 넓은 말 ↔ 좁은 말(상위어·하위어 — 「경찰공무원」↔「공무원」 · 「자동차」↔「차」) 바꿈이 아니다. 반대말 바꿈(포함↔제외 · 이상↔이하 · 하여야↔할 수 있다 · 허가↔신고)은 넓은/좁은 말이 아님(예) → 이유 broad_narrow
10. anchor_current — 원문(참 문장) 자체는 지금 법·현행 실무와 맞는다. 문장 id 가 law: 나 prec: 로 시작하면(법령·판례) 기억으로 의심하지 말고 예. 그 밖(교재·매뉴얼)은 바뀐 법 이름·내용처럼 구체적 근거를 댈 수 있을 때만 아니오 → 이유 stale_anchor

- codes: 결함 코드별 질문 다섯 — 점검 항목과 짝입니다(ga ↔ 1·3·9 · ma ↔ 4·8 · ba ↔ 5·7 · na ↔ 6 · sa ↔ 10). 짝 항목을 「아니오」로 둔 근거가 그 코드의 뜻에 맞으면 true, 짝 항목이 모두 「예」면 false(항목과 codes 가 어긋나지 않게). 항목 2(multi_point)는 짝 코드가 없습니다.
  - ga: 원문·관련 문장에 비추어 진술이 사실상 참이거나(뜻이 같음 · 넓은/좁은 말로 참이 됨 · 다른 문장이 참으로 만듦), 틀렸다고 확정할 수 없는가 — 문턱 수를 바꾼 진술(「2일 이상」→「5일 이상」)은 틀린 진술이라 ga 가 아님
  - na: 진술이 혼자 읽혀 뜻이 서지 않는가
  - ma: 바뀐 것이 법적·실무적 요점이 아니라 말투·같은 뜻 다른 말·조사·조·항·호 번호뿐인가
  - ba: 원문을 가리고 진술만 읽은 법 모르는 성인이 진술 안의 충돌이나 상식만으로 틀림을 알아채는가
  - sa: 원문(참 문장) 자체가 지금 법·현행 실무와 다를 수 있는가(법령·판례는 false)
- code_note: true 인 칸마다 근거 한두 문장 — ba 는 진술 안의 충돌 구절이나 상식 밖 값을 진술 글 그대로 인용(「원문과 다름」은 근거가 아님). 모두 false 면 빈 글.
```
ⓔ `pack/prompts/judge.user.txt` — 묶음 프롬프트 id **`egj-4`**. 블록(문장 id·원문·관련·진술·`{source_check}`)은 그대로, 마지막 문단을 바꿈:
```
<진술>은 <원문 문장>의 한 곳을 바꿔 만든 시험 보기 후보입니다. 시스템 지시의 판단 차례(먼저 진술만 → 원문 대조 → 원문 현행)대로 점검 목록 열 항목마다 판단해 판정하십시오. 한 항목이라도 「아니오」이면 verdict 는 fail 입니다. 구조 출력 도구 JudgeOut 으로 verdict·label·point·made_true_by·reasons·quotes·codes(결함 코드별 질문 다섯 — 점검 항목과 짝)·code_note 를 답하십시오. quotes 는 <원문 문장> 안 구절 1~3개를 글자 그대로 — 넣기 전에 verify_quote 로 확인하십시오.
```
ⓕ `pack/checklists/judge.yaml` — `version: 3`. 항목 id·차례·`reasons` 목록·`fail_if_false` 그대로, `ask` 글만 ⓓ 의 항목 1~10 글(「→ 이유 …」 앞까지)과 같게. 머리 주석에 「판 3 = 고침 1회차 §20.10」.
ⓖ `pack/pack.yaml` — `version: "4"`(요청 쪽 파일을 고쳤으므로 — `pack.version_bumped`) · `prompts.gen.assess.id: ega-3` · `prompts.judge.id: egj-4`. `gen.write`(egw-2)·`gen.vet`(egv-1)·`checks.yaml`·플러그인·흐름은 그대로(검사 쪽 무변경 — 결합 규칙 유지 ②).

**⑤ 판 · 호환**: 도구 `contract_version` 3 그대로(명령·산출 타입·칸 불변) · `[compat]` 없음 그대로 · 묶음 판 3 → **4** · 고침 횟수 = `calib.fix_round({gen.assess: ega-3, judge: egj-4})` = **1**(`CALIB_BASE_PROMPTS` ega 2·egj 3 — 코드 무변경) · 남은 고침 1회(판 상한 `ega-4`·`egj-5`). 묶음 지문이 바뀌어 `examgen_<원천>` 넷의 옛 시범 run 은 낡음(승인 0 ㉡ — 잃는 것 없음, §20.6 와 같은 뜻).

**⑥ 재실행 규칙**:
- 명령 = `pmodel run examgen_judge_calibration --limit 100000`(표본 실행 — §20.9 ③, 첫 보정과 같은 N). 입력 다섯 시트는 같은 판으로 풀림[추론 — spine 표본 입력 고르기 ㉡ `recipe._sample_find`: 표본 attempt 는 상류의 **지금** base_key 와 같아야 먼저 골림 → 규칙판 법령은 전체 실행 산출이라 `@v2`(0d545fbc969f — D2-0767 의 새 시트 cc5171e04cee 는 `@v3` 이라 안 골림), 생성판 넷은 묶음이 바뀌어 상류 base_key 가 달라지니 `@v1` 그대로]. 실행 전 `--precheck-only` 로 확인(조율자).
- 결과 대조 셋: 판정용 반 3값(합격 = 이 반 수치만 — §20.3 ⑤) · `labels_sha256` 이 첫 보정과 같음(`bc191f7d…` — 같은 정답지) · `fix_round = 1`. 보고에 남길 것(§20.3 ⑥): 바뀐 지시 줄(이 절 ④) · 판정용 반 수치 · per_step(어느 판정이 나아졌나) · 고침용 반 거짓 양성 유형 재분해(메모의 셈 스크립트를 새 산출에 그대로 — 판정용 반은 수치만).
- 재현율 지킴 선: 판정용 반 점 추정 ≥ 0.85(3값 규칙) — 설계 쪽 경보로 고침용 반 재현율 < 0.85 또는 결함 보기 탈락률(메모 §2.4 근사) < 0.81 이면 2회차는 재현율 쪽 고침부터.
- **호출 비용 — 전부 재호출**: 묶음 요청 쪽 파일이 바뀌면 단위 열쇠(㉡ 엔진 사본 `keys.unit_key_base` — 묶음 요청 쪽 지문이 듦)가 바뀌어 **두 판정 모든 호출의 시드·열쇠가 새것**(assess 만 고쳐도 judge 까지 다시 부름). 첫 실행 ㉠ 126 분 · 호출 9,649(assess 2,563 · judge 7,086 — 판정 항목 1,280 × 반복 2 · judge 항목당 평균 2.77 턴).
  · 결합 규칙·검사 쪽(checks.yaml·판정 칸 코드 대조·`calib.py` 셈)만 바꾸는 회차라면 열쇠 불변 → 이전 보정 산출을 `calib_reuse` 로 주면 보낸 호출 0(재계산만). 단 지금 레시피에 `calib_reuse` 배선이 없고, 같은 단계 산출을 자기 입력으로 주면 표본 실행이 그 단계의 마지막 표본을 먼저 골라 실행마다 입력이 바뀜(낡음이 끝나지 않는 자기 참조) — 그런 회차가 생기면 배선을 따로 설계. 이번 결합 판단은 ② 의 재계산(호출 0)으로 갈음.
- **시간 줄이기(운영 — 조율자)** ㉠: judge 병목은 **장비보다 동시 수** — 동시 32 에서 gpt-oss 분당 56 호출 · 지연 중앙 32 초 · 초당 출력 약 1,080 토큰(호출당 1,156). EJ0 동시 128 실측 초당 1,558 토큰(㉡ D2-0750) → 동시 128 이면 약 88 분[추론]. ① 동시 수: 이 단계 `concurrency` ← `synth.generation.bulk.concurrency`(생성 공통 — 사람 값 D2-0503 의 32). 값을 바꾸면 그 키를 읽는 생성 단계들의 run_key 가 바뀜(이 도구 `cache_ignore` 는 `log_level` 뿐) → **보정 전용 키 `examgen.judge_calibration.concurrency`(추천 128 — 까닭: EJ0 가 같은 서빙(gpt-oss TP1)을 동시 128 로 재서 초당 1,558 토큰·p95 40 초 ㉡ D2-0750 — 지금 동시 32 의 약 1.4 배 처리량)를 따로 두는 안**을 조율자·사람에게 올림(이번 회차는 키를 만들지 않음). ② gpt-oss 텐서 병렬 2(같은 포트 — 끝점 표 그대로, 서버 재시작) · ③ 복제 2대(포트 둘): 끝점 등록부는 주소 하나라 앞단 분배기(round-robin 프록시)가 있어야 함 — 주소·동시성은 정체성 밖이라 run 은 같음, 단 분배기의 `/v1/models` 응답이 서빙 하나와 같아야 report 끝점 사실(models_sha256)이 같음. 가능 — 저장소 밖 운영 일. ①과 ②·③을 겹치면 반 이하[추론].

**⑦ 1회차도 `fail` 이면 — 2회차 후보**〔EJ3 — 넷의 어림과 처분 = §20.11 ④: ⓑ 는 반복 표로 채택 · ⓒ 는 고친 셈 + 기록만 · ⓐ ⓓ 안 함〕(조율자 판단 재료 · 고르지 않음 · 남은 1회): ⓐ ba 를 **원문 없는 따로 호출**(진술 한 문장만 — 「법을 몰라도」를 구조로 강제; 묶음 흐름 단계 + `calib.judge_item` 이 그 단계도 부름 — 코드) ⓑ 결함 코드별 **확신도 칸 + 문턱**(고침용 반에서 문턱을 재계산으로 고름 — 스키마 + 검사 코드) ⓒ `eg.assess_point` 다중 구간(T6 — 검사 쪽, 열쇠 불변) ⓓ assess 생각 켬. 2회차까지 `fail` 이면 §20.3 ⑥ 대로 생성판 보류.

**⑧ 수용 시험 영향**(test-engineer — 묶음 파일 바꾸는 구현 회차와 한 병합): `tools/examgen/tests/test_ej1.py` 57 행 묶음 판 `"3"` → `"4"` · 58~62 행 묶음 프롬프트 id `ega-2`·`egj-3` → `ega-3`·`egj-4`(`egw-2` 그대로) ㉠ · 점검표 판·스키마 속성 차례를 고정한 시험은 없음 ㉠(grep) · `test_calibrate.py` 의 `fix_round` 시험은 그대로 통과(상수 무변경) · 스키마 enum·`EGJ_REASONS_V2`·codes 칸 불변이라 점검표↔스키마 대조 시험 그대로 · 골든 없음(§20.8 — 묶음 바이트 고정 골든 없음) · trainset `exam_gen` fixture 무관(레코드 칸 불변). 새 시험 하나 권함: 「assess 스키마 `required` 집합이 판 3 과 같음」(차례만 바뀜) · 「점검표 항목 id·이유 코드 차례가 판 2 와 같음」(ask 글만 바뀜).

**⑨ 영향받는 도구**: **examgen** 만 — 묶음 데이터 파일 일곱(ⓐ~ⓖ) · 코드·tool.toml·types.toml·레시피·config 무변경. spine·mix·엔진·trainset 무변경.

**⑩ 조율자 다음 명령 줄**: ① tool-builder — ④ ⓐ~ⓖ 를 글자 그대로 옮김 + P7 실제 끝점 한 건 확인(출력 차례) + 가짜 엔진 끝까지 + `pmodel run examgen_judge_calibration --limit 100000 --precheck-only` → test-engineer — ⑧ ② (선택) 동시 수 보정 전용 키를 사람에게 · gpt-oss 텐서 병렬 2 재시작 ③ `pmodel run examgen_judge_calibration --limit 100000` ④ 결과를 설계자에게 — 판정용 반 3값·per_step·유형 재분해 → `pass` 면 그 묶음 판으로 examgen 시범(§20.3 ⑥) · `fail` 이면 ⑦ 에서 2회차.

**⑪ 구현 기록(EJ2-impl · 2026-11-28 — tool-builder, 묶음 데이터 파일 일곱 + 시험 · 코드·tool.toml·types·레시피 무변경 · 실제 끝점 호출 1)**: ④ ⓐ~ⓖ 를 이 절 코드 블록에서 기계로 뽑아 글자 그대로 옮김(ⓓ 는 지금 글의 「- reasons」~「- quotes」 다섯 줄을 항목 10 뒤 빈 줄 다음·「- codes」 앞에, 「- <원문 점검>」 줄을 맨 끝에 둠 · ⓒ 는 `properties` 차례와 `code_note.description` 만 — `required` 배열·codes 다섯 칸 설명·타입 그대로 · ⓕ ask 는 ⓓ 항목 글의 「→ 이유」 앞까지). ㉠ 가짜 엔진 calibrate(첫 보정 attempt_002 파라미터 + engine fake · 그림자 출력 루트): report `pack.version` 4 · `pack.prompts` ega-3/egj-4 · `pack.request_digest` 103b3e0d… → cac82c2c… · `pack.check_digest` b50d90df… 그대로(검사 쪽 무변경) · `labels_sha256` bc191f7d… 그대로 · `fix_round` 1. ㉠ P7 확인: 엔진은 스키마를 파일 차례 그대로 보냄(`request.http_body` — 단 calls 장부의 `request` 는 canonical 정렬이라 거기서 차례를 읽으면 안 됨). gpt-oss(:8010) 판정 1건(지어낸 법령꼴 「10일 이내」→「30일 이내」 · 도구 정의는 묶음 파일 차례 · 한 번에 최종 답을 보려고 `tool_choice` 를 JudgeOut 이름으로 강제 — 실제 run 은 required)의 JudgeOut 인수 칸 차례 = 스키마 속성 차례(verdict→…→codes→code_note, 선택 칸 src_* 생략) — 끝점이 속성 차례를 따름(판정은 pass·codes 모두 거짓 = 새 문안의 뜻대로). Qwen(:8011, assess 쪽)은 꺼져 있어 확인 못 함 — 조율자 확인 대기(안 따르면 ③ P7 대로 차례 바꿈만 되돌림). ㉠ `pmodel run examgen_judge_calibration --limit 100000 --precheck-only`(그림자 출력 · 실제 끝점 url · 더미 키): 실패 `endpoint.reachable` 하나(Qwen 꺼짐) · 입력 = 규칙판 법령 `@v2` + 생성판 넷 `@v1`(⑥ 추론과 같음). ㉠ 시험: `tests/test_ej1.py` 묶음 판·프롬프트 id 갱신 + 새 둘(assess 스키마 필수 칸 집합 불변·속성 차례 / 점검표 항목 id·이유 코드 차례·fail_if_false 불변) · `tests/test_generate.py` 두 곳은 `gen.write`·`gen.assess` 호출 차례를 고정하고 있었으나 둘은 정렬 순위가 같아 차례가 call_key(묶음 지문이 듦)로 갈림 → 묶음 판마다 뒤집힐 수 있어 집합 비교로 바꿈 · examgen 시험 116 통과 · `toolspec --check` 통과. ㉠ 낡음(`pmodel status --stage` 단계 다섯, 고치기 전 HEAD 사본 뿌리 / 고친 뒤 — 같은 그림자 출력): 전후 JSON 바이트 같음 — 생성 단계 넷 「실행 가능」(전체 실행 이력 없음 · 표본 판만), 보정 단계 「막힘」(전체 실행 기준 — 입력이 표본 산출). 표본 시범 run·첫 보정은 묶음 지문이 바뀌어 다음 표본 실행에서 새 열쇠(⑤ 와 같은 뜻 — 승인 0, 잃는 것 없음).

### 20.11 고침 2회차(2026-11-29 — EJ3, contract-designer · 장부 D2-0782 · 마지막 고침 · **채택 규칙 판 2, 판정 프롬프트 그대로** · 원격 호출 0)

> 근거: 1회차 보정 `exam-judge-calibration.qwen3-5-122b-a10b/60abd154addf`(판정용 반 재현율 0.950 · **특이도 0.439** → `fail` · fix_round 1) · §20.3 ⑤⑥ · §20.10. 수치 ㉠ = 이 회차가 그 산출(calls 9,735건)과 0회차 산출 · 정답지 열 개를 `python3 -I` 로 셈 · ㉡ = 장부·계약 원문 · [추론]. 표 전부 = `work/exam-fix/EJ3-design.md`(git 밖 — 스크립트 `work/exam-fix/tmp/EJ3/`). 근거 글 표본은 **고침용 반에서만**(40 보기). 고지: 결합 규칙 표에 판정용 반 수치가 함께 찍혔다 — 규칙은 ③ 의 원칙으로 고르고 고침용 반 통과를 확인했으며, 판정용 반에서 재현율이 더 높은 다른 규칙은 고르지 않았다(메모 머리).

**① 1회차가 줄인 것 · 남은 것(고침용 반 거짓 양성 행 — 있음 / 그것뿐, 0회차 → 1회차)** ㉠: 행 125 → **108**(assess 만 57 → 56 · 둘 다 55 → 39 · judge 만 13 → 13).

| 유형 | 0회차 | 1회차 | 남은 꼴(근거 글) |
|---|---|---|---|
| T1 assess ba 과잉 | 104 / 49 | **52 / 25** | 반대말 바꿈(포함↔제외 · 없다↔있다)을 「정의 모순」이라 부름 — 근거가 법 지식(보호 원칙·일사부재리·법정형 상한)이거나 원문을 다시 끌어옴. ega-3 의 「ba 아닌 예」를 그대로 어김 |
| T2~T5 judge 오독(수치=사소함 · multi_point · 넓은/좁은 · 원문 낡음) | 38·18·9·9 | **4·3·0·2** | 거의 없앰 |
| T6 기계(assess point·quote · judge c2) | 32 · 12 | 34 · 24 | **검사 쪽 결함**: 차이가 두 조각인 규칙판 보기에서 `egrules.diff` 가 `ok = false` 라 point 겹침을 보지도 않고 탈락(보기 1,446 가운데 96) · Qwen 이 띄어쓰기를 넣어 인용(「1 년」) — 고친 셈으로 assess point 120 → 6 · judge point 54 → 6 · assess quote 79 → 11 |
| **T8 judge 쉬움 과잉(새)** | 3 / 0 | **22 / 4** | 「법정 최고형과 달라 법을 모르는 사람도 안다」 — 법 지식을 상식이라 부름(egj-4 가 쉬움 정의를 넓힌 부작용) |
| **T9 assess ga 과잉(새)** | 0 / 0 | **28 / 14** | 근거 메모엔 「명백히 틀린 진술」, 칸은 ga = true — 질문(「확정할 수 없는가」)의 예/아니오 극성을 뒤집음(ega-3 부작용) |

신호(양성 행/음성 행) ㉠: assess codes.ba 0.88/0.59 → **0.87/0.29**(음성만 반으로 — 1회차 고침의 효과) · judge 쉬움 신호(implausible·easy_contradiction·codes.ba) **0.56/0.12**(가장 정확하나 양성의 절반) · assess codes.ga 0.20/0.15 · 기계 point 0.19/0.11 · judge multi_point·trivial 0.03/0.03.

**② 결합 규칙 재계산(지금 predictions·calls — 호출 0) — 핵심 질문의 답: AND·2단은 이번에도 닿지 않는다** ㉠:

| 보기 탈락 규칙 | 고침용 재현/특이 | 판정용 재현(하한)/특이 |
|---|---|---|
| 현행 assess ∨ judge | 0.976 / 0.416 | 0.950 (0.895) / 0.439 |
| assess 만 · judge 만 | 0.940 / 0.486 · 0.655 / 0.716 | 0.917 / 0.519 · 0.729 (0.642) / 0.706 |
| AND(둘 다 탈락해야) | 0.595 / 0.803 | **0.644** (0.554) / 0.802 |
| 2단(assess 탈락 → judge 확인) ∨ assess 기계·label | 0.643 / 0.746 | **0.667** (0.578) / 0.749 |
| 결함 코드만(assess codes ∨ judge 코드·이유) | 0.976 / 0.503 | 0.950 / 0.492 |
| 경성 ∨ assess ba(한 번) | 0.916 / 0.667 | 0.899 / 0.668 |
| 경성 ∨ assess ba 두 번 모두 | 0.892 / 0.760 | 0.807 (0.727) / 0.743 |
| **경성 ∨ 셋 중 둘(assess ba 두 번 + judge 쉬움 한 번)** | **0.892 / 0.727** | **0.866 (0.793) / 0.727** |
| 위 + 고친 기계 검사(point·quote) 탈락 | 0.904 / 0.705 | 0.866 / 0.717 |
| 위 + judge 원문 점검(`c2.eg_source`) 탈락 | 0.904 / 0.710 | 0.874 / 0.706 |
| 위 + assess codes.ga 탈락 | 0.940 / 0.628 | 0.883 / 0.642 |
| 경성 ∨ 넷 중 둘(judge 두 번까지) | 0.916 / 0.716 | 0.891 / 0.690 |

(경성 = ③ (가). 「셋 중 둘」 = assess 두 번 가운데 쉬움 수 + judge 쉬움 ≥ 2.) judge 홀로 0.70/0.71 이어도 AND 는 재현율 0.64 — judge 가 놓치는 양성의 절반을 assess 가 받치고 있었다. 두 목표에 닿는 것은 **두 갈래를 함께 바꾼 규칙**뿐: ⓐ 가르는 힘 없는 탈락 신호(기계 point·quote — 대부분 검사 결함, assess ga — 극성 혼동, judge 항목 2·4·8·9)를 판단에서 빼고 ⓑ 반복 두 번의 일치를 확신도 대신 씀(⑦ 후보 ⓑ 를 스키마 없이).

**③ 결정: 채택 규칙 판 2 `eg-accept-2`**(생성 run 과 보정이 같은 함수 — §20.3 ② · 설계 범위 안의 결정, 장부 기록 요청). 거짓 보기 하나의 판단. 재료: **A1** = assess 호출(지금 그대로) · **A2** = assess 둘째 호출(같은 요청 바이트 — 씨앗만 배정 「r1」, 보정 반복 1 의 assess 호출과 같은 call_key) · **J** = judge 호출(지금 그대로, 도구 반복 포함).
- (가) **경성 탈락**(하나라도면 탈락 — 사람 결정 D2-0700 「판정 모델 둘 모두 원문에 비추어 틀림 · 다른 문장이 참으로 만들지 않음」과 정답 결함 (나)(사)): A1 `label ≠ false`(`eg.assess_false`) · `made_true_by ≠ []`(`eg.assess_elsewhere`) · `codes.na`·`codes.sa` / J 점검 항목 1 `is_false`·3 `not_true_elsewhere`·6 `self_contained`·10 `anchor_current` 「아니오」(이유 `not_false`·`true_elsewhere`·`not_self_contained`·`stale_anchor`) · `codes.na`·`codes.sa` · 코드 대조 `c2.eg_label`·`c2.eg_elsewhere`.
- (나) **쉬움 표**: 표 = [A1 `codes.ba`] + [A2 `codes.ba`] + [J 쉬움 = 항목 5 `plausible`·7 `no_inner_contradiction` 「아니오」(이유 `implausible`·`easy_contradiction`) 또는 `codes.ba`] — **표 ≥ 2 면 탈락**(새 이름 `eg.easy_vote`).
- (다) **기록만**(탈락 아님 — 레코드 `gen.flags` · measure `examgen.flags` 에 셈): A1 point 밖·quote 밖(**고친 셈** — point 는 `diff.ok` 를 요구하지 않고 최소 구간 `at_new` 로 겹침, quote 는 공백을 지운 포함 관계) · A1 `codes.ga`·`codes.ma` · A2 의 ba 밖 칸 전부 · J 항목 2·4·8·9 「아니오」(`multi_point`·`trivial_change`·`trivial_or_synonym`·`broad_narrow`) · J `codes.ga`·`codes.ma` · J point 밖(`c2.eg_point`, 고친 셈) · 인용 재대조 실패(`c2.quote_missing`·`c2.no_quote`) · J 원문 점검(`c2.eg_source` — 닻 문장의 일은 trainset 이 `judges.vet` 두 판정 통과로 이미 거름 ㉡ D2-0703 ① · §17 · trainset §22.28 → 최종 자료는 같음; 레코드 `judges.vet` 그대로). 닫힌 표지 목록 `EG_FLAGS_V1` = `assess_point_miss`·`assess_quote_miss`·`assess_ga`·`assess_ma`·`judge_point_miss`·`judge_quote_miss`·`judge_source`·`judge_multi_point`·`judge_trivial`·`judge_broad_narrow`·`judge_ga`·`judge_ma`·`easy_vote_1`(표 1 — 채택됐으나 쉬움 한 표).
- (라) 미판정: A1 형식 실패 · J 형식 실패(`c2.parse`·`c2.judge_incomplete`)는 지금처럼 미판정 · **A2 형식 실패도 미판정**(표를 셀 수 없음).
- 생성 run 호출 차례: write → A1 → (경성이면 탈락 · 끝) → A2 → (A1·A2 모두 ba 면 `eg.easy_vote` 탈락 · 끝 — judge 를 부르지 않음) → J → (J 경성 → 탈락) → (표 ≥ 2 → `eg.easy_vote`) → 채택. 보정은 지금처럼 모두 부름(반복 2 — A2 = 반복 1 의 assess, J = 반복 0 의 judge; 반복 1 의 judge 는 일치 측정만).
- 고른 원칙(판정용 반 최고값이 아님): ① 경성 = 사람 결정과 정답 결함 ② 우도비 ≤ 1.7 인 탈락 신호(기계 point 1.7·quote 1.4 · assess ga 1.3 · judge multi_point·trivial 1.0)와 드문 것(broad_narrow)은 기록으로 ③ 남는 쉬움 판단은 가진 독립 판단 셋의 **다수결** — 칸을 고르는 손잡이가 없는 가장 단순한 대칭 규칙이고 judge 를 한 번만 부르는 가장 싼 표 규칙(넷 중 둘은 판정용 반 0.690 미달). 고침용 반 0.892/0.727 로 두 목표 통과.

**④ 판정 프롬프트: 바꾸지 않음(ega-3 · egj-4 그대로 — 문안 없음)**. 까닭: ⓐ 판 2 는 지금 응답 분포에서 잰 것 — 프롬프트를 바꾸면 분포가 바뀌어 미리 잴 수 없고, 마지막 회차라 모르는 것을 늘리지 않음 ⓑ 1회차 고침의 부작용 둘(T8·T9)이 그 위험을 보여 줌 ⓒ 남은 거짓 양성의 절반(Qwen 이 두 번 모두 쉬움 · judge 는 아님 — 법 지식 근거)을 겨눌 문안(「법 지식으로 아는 것은 상식이 아님」)은 규칙판 형벌 바꿈에 대한 사람 (바) 판정(㉡ D2-0723 ① penalty_swap 34)과 맞물려 재현율을 깎을 수 있음. §20.10 ⑦ 후보 넷 ㉠[추론]: **ⓐ 원문 없는 ba 따로 호출** — 남은 핵심 거짓 양성(assess 두 번 ba 인 음성 보기)의 근거 글에 원문 대조 낱말이 든 비율 0.47, 참 양성 0.37 → 원문을 가려도 둘을 비슷하게 잃음(가르는 힘 작음 · 법 지식 근거는 남음) — 안 함 · **ⓑ 확신도 문턱** — 반복 두 번의 일치로 대신(③) · **ⓒ point 다중 구간** — 고침(③ (다)의 고친 셈 · 기록만) · **ⓓ assess 생각 켬** — 잴 재료 없음 · 판단 앞 긴 글이 이미 일치를 떨어뜨림(⑥) — 안 함.

**⑤ 기대치 · 통과 공산** ㉠[추론]: 지금 응답으로 다시 셈 — 판정용 반 **재현율 0.866(하한 0.793) · 특이도 0.727**(거짓 음성 16 · 거짓 양성 51 — 문턱까지 2 행 · 5 행) · 정밀도 0.67(1회차 0.52) · 고침용 반 0.892/0.727 · 코드별 재현 바 0.91 · **가 0.74 · 마 0.71**(1회차 0.84 — (가)는 정답 결함 쪽, 재판독이 지킴) · 원천별 특이 법령 규칙판 0.74 · 법령 생성판 0.77 · 교재 0.77 · 매뉴얼 0.77 · **판례 0.45**(음성 20) · 음성 행 보기 탈락률 0.399 → 0.171(EJ2 가 거꾸로 센 목표 ≤ 0.177 안) · 보기 단위 판단 반복 일치 0.943. **새 호출로 재면** 관측 한 번에서 「표 1」이던 갈린 보기의 약 4 분의 1 이 「표 2」가 되어 기대 특이도 ≈ **0.70(±0.02)** · 재현율 ≈ 0.88 — 잡음 모의 통과 공산 0.46(보기마다 두 판정을 관측 비율로 다시 뽑음 — 가장 현실적) · 0.90(judge 만 섞음) · 0.25(비관 모형) → **반반 안팎**. 결합 규칙은 판정을 문턱 위로 올릴 뿐 여유를 만들지 못한다(지금 두 판정의 가르는 힘의 한계).

**⑥ 반복 일치 0.776 의 까닭** ㉠: 두 판정 모두 temperature 0 — 시드가 아니라 **배치에 따른 수치 비결정성**으로 갈림. ega-3 가 근거 메모를 먼저 쓰게 하자(P7) assess 출력 토큰 중앙 144 → 318, codes 다섯 칸 일치 0.856 → 0.769(출력 길이 사분위 최장 0.57) — 떨어진 몫은 **ga(T9 극성 혼동)와 기계 검사**이고 **codes.ba 일치는 0.866 → 0.892 로 올랐다**. judge 0.772 → 0.785. 판 2 는 ga·기계 검사를 판단에 쓰지 않아 그 불안정을 받지 않음. **반복 2 로 충분**: 판 2 는 반복 1 의 assess 를 판단 재료로 쓰므로 반복 2 가 최소이자 필요 → 보정 precheck `params.repeats_for_rule`(반복 < 2 → `param_invalid`) · config `examgen.judge_calibration` 의 반복 값 그대로.

**⑦ 판 · 호환 · 고침 횟수**: 묶음 판 4 → **5**(흐름 선언이 바뀜 — `pack.version_bumped`) · 프롬프트 id `ega-3`·`egj-4` 그대로 · 엔진 **gc-16**(아래 ⑧ E1) · 도구 `contract_version` 3 → **4**(채택 판단·레코드 칸 뜻이 바뀜 — 산출 타입·칸 이름 불변, `[compat]` 없음) · **고침 횟수 = 판정 프롬프트 판 차의 큰 쪽 + (채택 규칙 판 − 1)** — 상수 `ACCEPT_RULE = "eg-accept-2"`(첫 판 `eg-accept-1` = 지금 규칙)를 `calib.fix_round` 가 더함 → 이번 = 1 + 1 = **2**(= `max_fixes`, 마지막). §20.3 ⑥ 의 「판 번호로 셈」을 이 식으로 넓힘(상한 2 회 그대로). report 에 `accept_rule` 칸. 정답지·반·`CALIB_RULE`(eg-calib-1 — 정답지 유도·반 나누기) 그대로 → `labels_sha256` bc191f7d… 같음.

**⑧ 구현자 할 일**(tool-builder · test-engineer — 조율자가 순서를 정함):
- **E1 엔진 gc-16(packages/pmodel-gen — 사본 동기화는 examgen 만, 다른 묶음은 선언이 없으면 옛 동작)**: ⓐ 생성 단계 반복 표 `steps[].votes: 2` — 같은 단계를 같은 요청 바이트로 한 번 더(둘째는 배정 「r1」 씨앗 — 보정 반복 1 과 같은 call_key) 부르고 두 구조 출력을 검사 쪽에 넘김 ⓑ 판정 결정 훅 `plugins.judge_decide`(검사 쪽) — 선언되면 판정 칸 최종 결과를 모델 `verdict` 가 아니라 훅이 정함(인용 재대조 결과·점검 항목·codes·앞 단계 메모를 받아 `pass` 또는 `c2.<이름>` 을 돌려줌; `fail` 판정도 `pass` 로 둘 수 있음). 선언 없으면 지금 `check_judge`·`judge_check` 그대로.
- **X1 examgen 검사(`checks.yaml`·`plugins_check.py`·`egchk.py`)**: assess 단계 = ③ (가)의 A1 경성 + 「A1·A2 모두 ba」 → 탈락 · 나머지 = 기록 · `eg.assess_point`·`eg.assess_quote` 를 고친 셈으로 바꾸고 기록으로 · judge = `eg.judge_decide`(③ (가)(나)(다)) · `judge_code_problem` 의 point 대조를 고친 셈으로.
- **X2 레코드**: `judges.judge.outcome` = 판 2 판단의 judge 몫 결과(채택 레코드는 `pass` — 모델 `verdict` 가 `fail` 이어도 기록만 항목뿐이면 `pass`) · `judges.judge.reasons[]` = 모델이 낸 이유 그대로(채택 레코드에도 남을 수 있음) · `gen.flags` = ③ (다)의 `EG_FLAGS_V1` 가운데 켜진 것(정렬). postcheck `egf.judged_false`·`eg.rederive` 는 호출 장부에서 A1·A2·J 를 다시 읽어 판 2 를 재계산.
- **X3 보정(`calib.py`)**: `judge_item` 이 반복 0·1 의 assess 와 반복 0 의 judge 로 판 2 를 셈(반복 1 결과가 있어야 하므로 반복 모두 끝난 뒤 보기 판단) · predictions 칸 이름 그대로 — `rejected` = 판 2 판단, `assess.rejected` = assess 몫(A1 경성 ∨ A1·A2 모두 ba), `judge.rejected` = judge 몫(J 경성 ∨ J 쉬움 — 「단독 신호」, 둘의 합집합이 `rejected` 와 같지 않을 수 있음), `assess.reasons[]` 에 표 표지(`vote.a1`·`vote.a2`)를 남겨 `calib.report_matches` 가 predictions 만으로 다시 셀 수 있게 · `per_step` 뜻 = 위 몫 · `fix_round`·`accept_rule` · precheck `params.repeats_for_rule`.
- **X4 measures**(`tool.toml` `[measures]`): `examgen.flags{<EG_FLAGS_V1>: n}` · `examgen.votes{a2, a1_j, a1_only, j_only, none}` · 보정 `examgen.calibration` 에 `accept_rule`. 검사 이름 더함: `eg.easy_vote`·`eg.judge_decide`·`params.repeats_for_rule`.
- **X5 묶음 데이터**: `pack.yaml` `version: "5"` · `engine: {min: gc-16}` · `flow.generate.steps` 의 assess 에 `votes: 2` · `plugins.judge_decide: [eg.judge_decide]` · 머리 주석에 「판 5 = §20.11」. 프롬프트·skill·스키마·점검표 파일 무변경.
- **X6 types.toml(test-engineer 와 한 커밋 — 레코드 줄 무변경)**: `exam_false_jsonl` 주석 `judges.judge.outcome` → 「판정 칸 몫의 채택 결과(pass | fail — 채택분은 pass 뿐; examgen 판 2 에서는 모델 verdict 가 아니라 채택 규칙 eg-accept-2 의 judge 몫 — docs/tools/examgen.md §20.11)」 · `egf.judged_false` 주석 → 「judges.assess.label = false · judges.judge.outcome = pass ∧ label = false · 두 made_true_by 빈 목록(point 겹침은 gen.flags 로 — §20.11)」.
- **T 시험**(test-engineer — 계약 절 번호를 이름에): 판 2 진리표(③ (가)~(라) — 표 0·1·2·3 × 경성 유무 × 미판정) · 생성 run 호출 차례(A1·A2 모두 ba 면 judge 를 부르지 않음 · 경성이면 A2 도 부르지 않음) · 보정 = 생성과 같은 함수(같은 응답 → 같은 판단) · 고친 point(두 조각 차이에서 겹침 참) · 고친 quote(띄어쓰기 넣은 인용 참) · `fix_round` = 2 · 반복 1 이면 `param_invalid` · `report_matches` 가 predictions 만으로 판 2 숫자를 다시 셈 · 엔진 gc-16 의 기본 꺼짐(다른 묶음 판단 불변) · `test_ej1.py` 묶음 판 `"4"` → `"5"`.
- **확인 셈(구현자 — 가짜 엔진)**: 1회차 calls 를 재생해 판 2 를 셀 수 있으면(열쇠가 바뀌면 불가 — 아래 ⑨) 이 절 ⑤ 의 「지금 응답으로 다시 셈」 값(판정용 반 0.866/0.727 · 고침용 0.892/0.727)이 나와야 함.

**⑨ 재실행 규칙(fix_round 2 — 마지막)**:
- 묶음 판·엔진 판이 바뀌어 단위 열쇠가 바뀜(㉡ §20.10 ⑥ — 묶음 요청 쪽 지문·엔진 사본 지문) → **새 호출 전부**(1회차 ㉠ 88 분 · 호출 9,735). 구현자가 요청 쪽 지문·엔진 지문 불변을 보이면 `engine = replay` + `calib_reuse` = 1회차 산출로 갈음할 수 있으나 **어느 쪽으로 잴지는 실행 전에 정하고, 결과를 본 뒤 다시 돌려 고르지 않는다**(한 번 · 그 결과로 처분).
- 명령 = `pmodel run examgen_judge_calibration --limit 100000`(§20.10 ⑥ 과 같음 · 실행 전 `--precheck-only`). 서빙 둘(Qwen · gpt-oss)이 필요 — 8장 출발 전 점검과 겹치지 않는 창에(조율자).
- 결과 대조: 판정용 반 3값 · `labels_sha256` = bc191f7d… · `fix_round = 2` · `accept_rule = eg-accept-2` · 프롬프트 `ega-3`·`egj-4` · 묶음 판 5. 보고에 남길 것: 판정용 반 수치 · per_step · `examgen.votes` · 고침용 반 거짓 양성 재분해(메모 스크립트 그대로).
- `pass` → 판 5 묶음으로 examgen 시범 → 시트 → 두 판정자 재판독(§20.3 ⑥ 그대로). `fail`·`insufficient` → `disposition = hold` → ⑩.

**⑩ 미달 시 처분(§20.3 ⑥ 「보류」) · 사람 판단 재료**: 보류 = 생성판 넷을 이번 판에서 쓰지 않음(`trainset.exam_gen_gate.filled_*` 안 적음 — 산출 0). 그때 기출꼴 SFT 자료 = **규칙판 법령의 이번 판 꼴(value · modal)만** — 관문 앞 문항 value 203 · modal 848(㉡ D2-0778 건조 실행), 새 시트 415 행 재판정(㉡ D2-0781 진행 중) 결과로 꼴마다 통과가 갈림(옛 시트는 value 통과 · modal 탈락 ㉡ D2-0775). 생성판 목표 약 5,000 문항(§11 어림)의 1/5 ~ 1/25. D2-0723 ② 대안(㉡ 「2일 뒤에도 상한을 넘으면 (나) 생성판만 / (다) 기출꼴 없이」) 가운데 (나)는 생성판이 보류되면 그대로는 성립하지 않는다 → 사람에게 묻는 문안(값·범위 결정 — 조율자가 결과 수치를 채워 올림):

> 기출꼴 생성 자료를 거르는 자동 판정이 마지막 조정 뒤에도 정해 둔 기준(결함 있는 보기를 85% 이상 잡으면서 정상 보기를 70% 이상 살림)에 못 미쳤습니다(이번 결과: 잡음 ○○% · 살림 ○○%). 기준대로라면 생성한 기출꼴 자료는 이번 판에서 쓰지 않습니다. 다음 가운데 골라 주십시오.
> (1) 규칙으로 만든 법령 기출꼴만 씀 — 사람 검수를 통과한 꼴만(수치 바꿈 · 의무/재량 바꿈 꼴, 많아야 약 1천 문항, 검수 결과에 따라 약 200 문항까지 줄 수 있음).
> (2) 생성 자료도 씀 — 자동 판정이 기준보다 조금 느슨한 채로 시범 200 문항을 만들고, 사람 판정자 둘이 다시 검수해 결함 상한(정답 5% · 쉬움 20%)을 넘지 않는 갈래만 넓힘. 자동 판정은 정상 보기를 얼마나 버리느냐(효율)의 문제이고, 품질은 사람 검수가 지킴.
> (3) 기출꼴 자료 없이 진행.
> **추천**: 결과가 잡음 85% 이상 · 살림 65% 이상이면 **(2)** — 기출꼴이 경찰 기출 성적을 올릴 핵심 재료인데 (1)은 양이 생성 목표의 5 분의 1 이하이고, 품질은 어차피 사람 검수가 막습니다. 그보다 낮으면 (1).

**⑪ 영향받는 도구**: **examgen**(코드 — 검사·판정 훅·레코드·보정·postcheck · `tool.toml` 검사 이름·measures·contract_version · 묶음 `pack.yaml` 하나) · **엔진 pmodel-gen gc-16**(examgen 사본만 동기화 · 선언 없는 묶음은 옛 동작) · **types.toml** 주석 둘(레코드 줄·검사 이름 무변경). trainset·mix·spine·레시피·config 무변경(닻 거름은 trainset 이 `judges.vet` 으로 그대로 — 기록만으로 내린 원문 점검과 겹침).

**⑫ 장부에 올릴 「설계 범위 안의 결정」 후보(조율자 기록용)**: ① 2회차 = 채택 규칙 판 2(경성 + 쉬움 셋 중 둘 + 기록만) · 프롬프트 그대로 ② 고침 횟수 = 프롬프트 판 차 + 채택 규칙 판 차(상한 2 그대로) ③ judge 원문 점검은 examgen 판단에서 기록으로(닻 거름은 trainset `judges.vet` — D2-0703 ① 집행 자리 하나로) ④ 기계 point·quote 검사는 고친 셈 + 기록만 ⑤ 2회차 측정 방식은 실행 전에 정하고 한 번으로 처분.

**구현 회차 EJ3-impl 기록(2026-11-29 — tool-builder · 원격 호출 0 · 가짜 엔진·재생만)**: 엔진 **gc-16**(`packages/pmodel-gen` — `steps[].votes`: 첫 호출이 그 단계 검사를 통과해야 둘째를 부름 · 둘째 배정 = `vote_assignment` 「r1」(배정이 빈 단위) → 보정 반복 1 과 같은 시드·call_key · 구조 출력 묶음 `ctx.state.memo["votes"][<단계>]` · 둘째 호출에도 내장 c1.* · 단위 줄 시도에 `votes[{vote, call_keys}]`(첫 호출 `call_keys` 와 따로 — 「마지막 응답 = 첫 호출」 읽기 불변) / `plugins.judge_decide`: 판정 답을 읽었을 때만 부름, None 이면 옛 judge_check 길 · RELEASES gc-16 · 사본 동기화 examgen 만) · examgen 순수 모듈 `egaccept.py`(판 2 판단 · `EG_FLAGS_V1` · 고친 point(최소 구간 `at_new`)·quote(공백 지운 포함 ∨ verify_quote) — 생성 검사·판정 결정 훅·보정·postcheck 가 같은 함수) · 레코드 판 egf-3 · 엔진 판 정체에 `eg_accept`. **설계 범위 안의 결정**(조율자 확인): ① 판정 칸 쉬움 표 탈락 결과 이름 = 계약 이름 `eg.easy_vote` 에 판정 칸 앞머리를 붙인 `c2.eg.easy_vote`(단위 줄 이유는 `c2.` 앞머리 이름만 그대로 남음 · 눈 가린 판정 단계에서는 `eg.easy_vote` 그대로) · 판정 칸 경성 이유(항목 1·3·6·10)는 결과 `fail`(단위 줄 `c2.verdict_fail`) ② A2 codes 를 못 읽으면 `eg.easy_vote` 탈락(A1 의 같은 경우 `eg.assess_codes` 탈락과 대칭 — 형식 실패 c1.* 만 미판정) ③ 이유 `other` 는 경성·쉬움·기록 어디에도 없음(1회차 판정 fail 답 567 가운데 0 ㉠ — 계약 질문 후보) ④ 보정은 눈 가린 판정 전부(반복 모두) → 판정 칸 전부 두 단계로 부르고 반복 k 의 판단 = A1 반복 k · A2 반복 k+1(돌아 감) · J 반복 k(일치 측정 — 설계 메모 0.943 은 A 짝 고정 셈) ⑤ `examgen.votes` 는 판정 칸 경성이면 a2 밖 칸을 세지 않음(보정 예측에서 J 쉬움을 가를 수 없어 두 명령을 같은 셈으로) · calibrate 의 `examgen.flags` = null ⑥ **`eg.vetted`(§17) 를 묶음 판 5 에서 좁힘** — 판정 칸 `src_*` 는 기록만이라 「통과」를 요구하지 않고 장부 대조만(③ (다) 「레코드 judges.vet 그대로」와 §17 「두 칸 통과」가 부딪힘 — 계약 문안 정정 요청) ⑦ `eg.codes_clear` 판 5 = 경성 (나)(사) 거짓 · 쉬움 표 < 2. **재계산 대조**(1회차 산출 60abd154addf 를 `engine = replay`·`calib_reuse` 로 그림자 출력 루트에서 재생 — 보낸 호출 0 · 재사용 9,735 · `replay_miss` 없음 = 묶음 판·엔진 판이 바뀌어도 호출 열쇠 불변 ㉠): 판정용 반 재현율 **0.8667**(하한 0.794) · 특이도 **0.7273**(tp 104 · fn 16 · fp 51 · tn 136) · 고침용 반 0.8929 / 0.7322 · verdict pass · fix_round 2 · labels bc191f7d… — 설계자 셈(0.866/0.727 · 0.892/0.727)과 행 5 개가 다름: 미판정 2 행(A 두 표 + 판정 칸 c2.parse — 설계 스크립트는 그 보기를 빼 행을 셈 밖에 둠, 구현은 생성 run 차례대로 A 두 표 탈락) · 반복 짝짓기 3 행(설계 스크립트는 반복 0 응답을 verdict·codes 가 같은 것으로 골라 두 반복이 같으면 다른 반복의 이유를 읽음 — 구현은 시드로 정확히 반복 0, 1회차 예측의 응답 칸과 1,446 보기 모두 일치 ㉠). ⑨ 의 재측정 방식(새 호출 vs 재생)은 이 대조와 별개로 조율자가 실행 전에 정함.

### 20.12 EG-fail — 생성판 시범 넷 관문 탈락의 원인 분해 · 생성 규칙 고침 안(2026-11-29, contract-designer · 장부 D2-0807 · **구현 전** — 사람 질문 ⓛ 결정 뒤 구현 회차 · 원격 호출 0 · 도구 코드·tool.toml·types.toml·레시피·판정 파일 무변경)

> 근거: D2-0807(시범 넷 판정 끝 — 합집합 정답 결함 법령 17/80 · 판례 25/47 · 교재 7/24 · 매뉴얼 10/19, 모두 탈락) · D2-0801(보정 2회차 결과 사용 — 묶음 판 5 · 채택 규칙 판 2) · §10 ③(탈락 갈래는 고쳐 한 번 더 · 그래도 탈락이면 이 판에서 뺌) · §20.11 · trainset §22.32.12. 수치 ㉠ = 이 회차가 시트 key 넷 · 판정 A·B 여덟 · 시트 부모 거짓 레코드 넷 · 보정 `2a9be5f8c1c4` · 판례·법령 정제 산출의 원천 칸으로 셈(`python3 -I`, 스크립트 `work/exam-fix/tmp/EG-fail/`) · ㉡ = 장부·계약 원문 · [추론]. **표 전부 = `work/exam-fix/EG-fail-design.md`**(git 밖). 결함 행 59 전수(A∪B 정답 결함)를 두 판정 근거 글 + 보기·원문 대조로 이 회차가 손 분류(`classify.py`) — 판정 파일·관문 셈은 바꾸지 않는다. 봉인 규칙 §0 그대로(읽은 글 = 시트 행 · 판정 근거 글뿐).

**① 유형 · 자리 ㉠**(행마다 주 원인 하나)

| 유형 | 법령 | 판례 | 교재 | 매뉴얼 | 합 | 둘 다 / A만 / B만 |
|---|---|---|---|---|---|---|
| T1 목록·수식어 축약(나열 한 몫을 지움 — 사실상 참) | 5 | 0 | 0 | 1 | 6 | 2 / 0 / 4 |
| T2 동의어(비교교량→비교형량 · 지득→기억 · 고지→설명 …) | 1 | 5 | 2 | 0 | 8 | 3 / 1 / 4 |
| T3 넓은 말↔좁은 말 | 0 | 2 | 0 | 0 | 2 | 2 / 0 / 0 |
| T4 다른 조문·판례·문서가 참으로 만듦 | 3 | 1 | 0 | 1 | 5 | 0 / 2 / 3 |
| T5 현행성(판례 변경·구법 · 시행 전·개정 · 조직 개편) | 4 | 8 | 1 | 7 | 20 | 9 / 11 / 0 |
| T6 지시어·자족성(「위와 같은」·「이 절」·「본장」·「반대로」·「여기에는」·판결요지 안 사건 사실 문장 · 바꿔서 깨진 문장) | 4 | 5 | 2 | 0 | 11 | 5 / 6 / 0 |
| T7 주제 어긋남 | 0 | 4 | 0 | 1 | 5 | 2 / 3 / 0 |
| T8 그 밖(중의성 · 교재 서술 정확성) | 0 | 0 | 2 | 0 | 2 | 0 / 1 / 1 |

- **자리**: 생성(거짓 보기의 바꿈) **23** · 거짓 보기의 바탕 원문(닻) 12 · 참 보기 19 · 문항 주제 5 → **생성 쪽은 59 가운데 23(39%)**. 나머지 36 은 examgen 판정이 보지 않는 재료(풀 `exam_pool` 의 참 보기·닻·주제)의 결함.
- **판단**(셋째 읽기): 정당 41 · 경계 13 · 과잉 5(과잉 = 거짓 보기의 바탕 조문이 시행 전·개정이지만 그 보기는 지금 법으로도 거짓 — 정답 불변. 판정자 A 의 법령 (사) 넷 가운데 셋). 정당만 세도 법령 10/80(상한 0.215) — 판정 과잉이 탈락 까닭이 아님.
- **「둘 다」가 높은 판례(14)·매뉴얼(6)의 뜻**: 판례 14 = 생성 5 · 참 보기 5 · 닻 2 · 주제 2, 매뉴얼 6 = 참 보기 3 · 닻 2 · 생성 1 — 두 판정자가 함께 본 결함의 대부분이 **재료의 현행성·자족성**(옛 판례 · 개편 전 조직명 · 지시어). 판정 잡음이 아니라 풀이 낡은·혼자 안 읽히는 문장을 내보냄.
- 판정자 성향: A(Codex)는 현행성·지시어(T5 A만 11 · B만 0), B(opus)는 사실상 참(T1·T2·T4 B만 11). 합집합이 서로를 메움(판정자 하나면 법령 A 10 · B 10).

**② 생성 쪽 원인 — 변형 꼴별 결함률 ㉠**(시트 거짓 보기 306 전수 · 생성 결함 23): `term` 0/80 · `effect` 0/37 · `modality` 1/30 · `requirement` 1/10 · `procedure` 3/30 · `concept` 8/59(동의어 6) · `agent` 4/25(지움 3) · `scope` 6/35(다른 조문 3 · 지움 2). 바꿈 꼴: **지움(새 쪽 글이 빈 글이거나 원문 쪽의 부분) 6/19 = 0.316** · 바꿈 17/281 = 0.060 · 끼움 0/6. 생성 결함인 지움 6 은 모두 나열·묶음 말의 한 몫(「또는 오프라인」·「및 안보수사2과장」·「또는 변호인」·「, 검찰총장」·「등」·「판사」)을 지움 — 남은 진술이 원문에 함의돼 참(약한 주장). 채택 거짓 전체의 지움 몫 ㉠ 법령 26/605 · 판례 10/162 · 교재 5/159 · 매뉴얼 8/171.
**현행성 결함의 자료 경로 ㉠**: ⓐ 법령 — 풀은 **문서 단위** 시행일자만 거름(`exam.law_material` — 원천 칸 `시행일자` > 기준일이면 문서째). 조 단위 시행 거름(R2·R2′ `examrules.law_in_force`)은 규칙판 문항 짓기에만 있어 생성판 풀을 지나감(걸린 조: 형사소송법 제220조의2 `[본조신설 2026.8.4]` · 제261조 `<개정 2026.8.4>` · 의료법 제34조의7 `[본조신설 2025.12.23]` · 형사소송법 제59조의3 — 마지막은 꼬리표 없음) ⓑ 판례 — 시트 풀(1,549 문장)의 바탕 판례 선고 연대 1990년대 554 · 2000년대 342 · 2010년대 336 · 2020년대 317, 현행성·주제 원인 보기 15 가운데 14 가 2008 이전 선고 · 법령·판례 참 보기는 판정이 없음(`judges.vet = null` 162/162) ⓒ 교재·매뉴얼 — 참 보기 판정(`true_vet`·`current_fact`)이 조직 개편(지방경찰청 → 시·도경찰청 2021 · 학교폭력대책자치위원회 → 교육지원청 심의위원회 2020)을 통과시킴(매뉴얼 현행성 7 가운데 5) ⓓ 판례 주제 — 풀 주제 열쇠가 판례 `참조조문` 의 조 번호를 **현행 법령의 조 제목**으로 읽음(구 관세법 제180조 관세포탈 판례 넷이 현행 제180조 「특허보세구역 감독」 발문에).

**③ 모델 판정이 왜 못 걸렀나 ㉠**: ⓐ 채택 규칙 판 2 의 경성 탈락은 「원문에 비추어 틀림」 — 지운·동의어 진술은 원문과 글이 달라 두 판정 모두 「틀림」(§20.10 ① T1 과 같은 쏠림). 「사실상 참」 질문 `codes.ga` 는 판 2 에서 기록만(§20.11 ③ (다) — 우도비 1.3) ⓑ 기록 표지도 못 가름 — 생성 결함 23 보기 vs 결함 행 밖 거짓 보기 215: 표지 하나라도(쉬움 한 표 밖) 0.217 / 0.102 · `assess_ga` 0.087 / 0.056 ⓒ **보정의 (가) 재현율 0.774 는 이 꼴을 재지 않음**: 정답지 양성 204 가운데 (가) 행 31 · 거짓 보기 셋인 24 행은 22 탈락이나 음성 보기 탈락률 0.224 라 덤 공산 ≈ 0.40[추론] · **거짓 보기 하나인 (가) 7 행은 2 만 탈락** · 정답지 재료(규칙판 꼴 ㉡ value·modal·agent·antonym·neg_drop·penalty_swap)에 지움 꼴이 없음 ⓓ T4 는 구조상 못 잡음 — 판정에 주는 관련 문장은 닻과 비슷한 이웃 8 뿐이라 참으로 만드는 조(국민기초생활 보장법 제19조 등)를 지목할 수 없음 ⓔ 36 행(참 보기·닻·주제)은 examgen 판정 밖.

**④ 고침 안 · 우선순위 · 투영 ㉠**(이번 결함 행 가운데 그 안이 막았을 행 — 행 술어 `proj2.py`, 표본 안 어림 · 새 문항이 들일 결함은 셈 밖)

| 차례 | 안 | 자리 · 무엇 | 막는 행 법령/판례/교재/매뉴얼 | 비용 ㉠ |
|---|---|---|---|---|
| 1 | ㉮-1 지움 금지 | examgen 결정 검사 `eg.no_delete`(새 — write 단계 · 새 쪽 덩이가 빈 글이거나 원문 쪽 덩이의 부분 문자열이면 탈락 → 고쳐 쓰기 한 번) | 5 / 0 / 0 / 1 | 채택분 4~6% |
| 2 | ㉯ 현행성 거름(풀) | trainset `exam_pool` 새 규칙 판: **㉯-1** 법령 조 단위 시행 거름(`examrules.law_in_force` 그대로 — R2·R2′) · **㉯-2** 판례 개정표 대조(원천 칸 `참조조문` 의 「구 X(… 개정되기 전의 것) 제N조」로 (법령, 조) → 마지막 개정일 표 ㉠ 6,997 열쇠 · 그 조를 「구」 없이 인용한 판례의 원천 칸 `선고일자` < 개정일이면 그 판례 문장을 뺌 — 원천이 적어 둔 칸만, 제목·내용 휴리스틱 아님) · **㉯-3** 교재·매뉴얼 낡은 조직명 닫힌 목록(지방경찰청 · 학교폭력대책자치위원회 · 자치위원회 · 안전행정부 · 행정자치부 · 국민안전처) | ㉯-1 3(모두 과잉·경계 행) · ㉯-2 판례 10(현행성 6 + 주제 4) · ㉯-3 매뉴얼 5 | ㉯-1 조 시행 전 129/13,339(㉡ §22.32.11 ⑦) · ㉯-2 판례 풀 1,549 → 886 · ㉯-3 교재 14/8,650 · 매뉴얼 144/15,850 |
| 3 | ㉲ 자족성 넓힘(풀) | 같은 새 규칙 판: 문장 안 「위와 같은 · 위 <명사> · 이 절 · 이 장 · 본장 · 본절 · 다음 산식」 + 문장 머리 「반대로 · 여기에는 · 여기서 · 이러한 · 이와 같이 · 그러한 · 이 경우」 + 판례 참 문장의 과거 시제 끝(「…었다/였다/졌다」 — 판결요지 안 사건 사실) | 3 / 5 / 0 / 0 | 법령 85/12,164 · 판례 103/1,549 · 교재 158/8,650 · 매뉴얼 255/15,850 |
| 4 | ㉮-2 꼴 제한(법령만 권함) | examgen 검사 `eg.kind_allowed`(새 — `gen_kind` ∈ 원천별 허용 집합 · 법령 = `term`·`effect`·`modality`·`agent`) | (1 위에) +3 / (+8) / (+3) / (+1) | 채택분 남음 법령 0.69 · 판례 0.43 · 교재 0.38 · 매뉴얼 0.52 |
| 보류 | ㉰ 판정 프롬프트 반례 | `ega-4`·`egj-5`(「나열 한 몫을 지운 진술 · 허용 진술의 조건을 좁힌 진술은 원문이 함의해 참」) | 투영 불가(새 응답 분포) | **고침 횟수 3 > 상한 2**(§20.3 ⑥ · §20.11 ⑦) · 묶음 요청 지문 → 보정 전부 재호출 — 차례 1 이 같은 꼴을 기계로 막으므로 **권하지 않음** |
| 보류 | ㉱ 긍정 발문 줄이기 | trainset 문항 짓기 | 행 결함은 이 표본에서 줄지 않음(법령 생성 결함 행 긍정 6/48 · 부정 4/32 = 같은 0.125) | 효과는 수율 쪽(부정 발문 = 거짓 하나로 문항 하나) — 결함 고침 안이 아님 |

- 차례 1·4 는 **검사 쪽만**(`checks.yaml`·`egchk.py`) — 생성 지시·판정 묶음 글을 바꾸지 않으므로 판정 호출 열쇠 불변(㉡ §20.11 EJ3-impl 재계산 대조: 묶음 판·엔진 판이 바뀌어도 호출 열쇠 불변) → 보정 산출 재생 대조로 갈음 가능. 동의어(T2)는 기계로 못 잡는다 — 지시 글로 막으려면 `egw-3`(생성 지시 판 올림)이 필요하나 같은 묶음 요청 지문이라 보정 호출이 모두 새로 됨[㉡ §20.10 ⑥] → 차례 4(꼴 제한)로 갈음.
- 차례 2·3 은 **풀 전용 규칙**으로 — 참 문장 함수 `ex-true-5` 는 승인된 규칙판 907(D2-0799)과 공유하므로 건드리지 않는다(바꾸면 규칙판 산출이 낡음).
- **합친 투영**(정당·경계·과잉 모두): 법령 17 → 차례 1~3 뒤 **6**(상한 0.154) → 차례 4 까지 **3**(0.105, 정당 2) · 판례 25 → 10 → 2 · 교재 7 → 7 → 4 · 매뉴얼 10 → 4 → 3. **법령 최선 투영 3/80 도 관문(80 행 · 정답 결함 0 — 결함 d 에 필요한 행 ㉠ 0 → 73 · 1 → 110 · 2 → 142 · 3 → 173) 탈락.** 이번 판정자 과잉+경계 7/80 은 고침과 무관하게 새 시트에도 생길 수 있다[추론]. 판례는 ㉯-2 뒤 풀 886 문장이라 80 행을 못 채움(약 25~50 행[추론]) · 교재·매뉴얼은 80 행에 닻 약 4,000·5,050(㉡ §22.32.12 ②).

**⑤ 시한 · 자원 — 사람 질문 ⓛ 재료**: 시범 실측 ㉠ 법령 닻 1,084 · 36 분 · 판례 868 · 30 분 · 교재 1,052 · 24 분 · 매뉴얼 1,200 · 23 분(넷 병렬) · 판정자 둘 170 행 약 12 분. (2) 고침 뒤 재생성의 현실적 일정[추론]: 사람 결정 → 구현 한 회차(examgen 검사 둘 + trainset 풀 규칙 판 — tool-builder·test-engineer, 약 반나절) → 서빙 창(약 2 시간 ㉢ D2-0807 조율자 어림 — 법령 1,200 닻이면 약 40 분, 교재·매뉴얼 80 행 몫은 각 약 1.3~1.7 시간이라 같은 창에 빠듯) → 시트 → 판정 둘 → 관문 — 그리고 §10 ③ 에 따라 **이번이 마지막 재시도**(또 탈락이면 그 갈래는 이 판에서 뺌). 투영상 법령도 결함 0 에 못 닿아 통과 공산이 낮다. (1) 규칙판 907 만으로 가면 기출꼴 SFT 자료 = 법령 907 문항(modal 816 · value 241 변형, 부정 발문 832 · 긍정 75 ㉡ D2-0797) — 생성판 목표 약 5,000(§11 어림)의 약 18% · 경찰학 교재·매뉴얼 재료 0(섞기 몫은 config 를 직접 확인). **추천(사람 결정 재료 — 고르지 않음): (1) 보류.** 까닭 한 줄: 고쳐도 가장 좋은 투영(법령 3/80)이 「80 행 중 결함 0」에 못 미쳐, 구현 반나절과 서빙 2 시간을 마지막 재시도에 쓰고도 탈락할 공산이 크다 — 고침 안 차례 1~3(서빙 없이 구현 가능)은 다음 서빙 창(사전학습 뒤)에 쓸 수 있게 미리 넣어 둔다.

**⑥ 구현자 할 일(구현 전 — 사람 ⓛ 결정 뒤 조율자가 순서를 정함)**: **X7 examgen** — `eg.no_delete`·`eg.kind_allowed`(write 단계 결정 검사 · 실패 → 고쳐 쓰기 한 번, 피드백 = 걸린 검사 글) · 허용 집합 = 계약 상수 `EG_KINDS_ALLOWED_V1 = {law: {term, effect, modality, agent}, 그 밖 원천: EG_KINDS_V1 전부}`(차례 4 를 안 쓰면 모두 전부) · measure `examgen.counts.c1` 에 두 이름 · 묶음 판 5 → 6(`checks.yaml` 만 — 프롬프트·skill·스키마·점검표 무변경) · `contract_version` 그대로 여부는 구현 범위. **X8 trainset** — 풀 규칙 판 `ex-pool-1` → `ex-pool-2`: ㉯-1·㉯-2·㉯-3·㉲(풀 measure `trainset.exam_pool.dropped{not_in_force_article, prec_stale_article, stale_org, not_self_contained_v2, prec_fact_sentence}` — 이름은 구현 범위) · 판례 개정표는 같은 run 의 정제 판례 원천 칸에서 유도(따로 짓는 파일 없음 — 정답지 유도 §20.3 ① 과 같은 원칙) · 「구 …」 표기·과거 시제·지시어·조직명 목록은 계약 상수. **T 시험**(test-engineer — 계약 절 번호를 이름에): 지움·끼움·바꿈 진리표 · 꼴 허용 집합 · 풀 거름 다섯의 지어낸 문장 음성 대조 · `ex-true-5` 산출 바이트 불변(규칙판 907 의 `trainset_exam_law` 가 낡지 않음 — status 로 확인).

**⑦ 영향받는 도구**: examgen(검사 둘 · 묶음 판 6 — 끝난 시범 넷 낡음, 보정 단계는 호출 열쇠 불변이 확인되면 재생) · trainset(`exam_pool` 규칙 판 — 생성판 풀 넷 · examgen 넷 · `exam_gen` 넷 · 시트 넷 낡음 · 규칙판 `exam` 무변경 목표) · types.toml·spine·mix·레시피·config 무변경(새 키 없음 — 목록은 계약 상수).

**⑧ 장부에 올릴 「설계 범위 안의 결정」 후보(조율자 기록용)**: ① 결함 원인의 61% 는 examgen 판정 밖 재료(참 보기·닻·주제)라 고침의 주 자리는 trainset 풀 ② 「사실상 참」은 판정 프롬프트(고침 상한 초과)가 아니라 기계 검사(지움 금지)로 막음 ③ 판례 현행성 판정자 = 원천 칸 `참조조문`·`선고일자`(개정표 대조) — 제목·내용 휴리스틱 아님 ④ 거름은 풀 전용 규칙 판으로, 규칙판과 공유하는 참 문장 함수는 건드리지 않음 ⑤ 꼴 제한은 법령만(다른 원천은 채택분 절반 넘게 잃음).

**⑨ 사람 값 — 이 회차는 올리지 않음(정보)**: 생성판 관문은 꼴 `gen` 하나 · 시트 80 행이라 「결함 0」만 통과하고, 규칙판은 시트 전체 416 행으로 12 결함(0.0497)까지 통과했다(㉡ D2-0797) — 같은 상한 5% 가 셈 단위 때문에 생성판에 더 엄하게 걸린다. 시트 크기·셈 단위는 사람 기준(D2-0694 · D2-0723)이라 바꾸려면 열린 결정 제안이 먼저다. 이 회차 추천((1) 보류)은 이 길을 쓰지 않는다.

**구현(재생성 전) — EG-fix**(2026-11-29, tool-builder · 장부 D2-0809 · 고침 안 차례 1~3만 — 차례 4 꼴 제한 `eg.kind_allowed` 는 이 회차 밖 · 모델 호출 0 · 산출 쓰기 0 · 수치 ㉠ = 이 회차가 시트 넷·시범 거짓 레코드 넷·끝난 풀 넷의 resolved_config 로 새 코드를 건조 실행해 셈, 스크립트 `work/exam-fix/tmp/EG-fix/`): **examgen** — `egrules.deletion_only`(기계 차이 최소 구간 `to` 가 빈 글(공백뿐 포함)이거나 `from` 의 더 짧은 부분이면 지움 · 끼움은 밖) · `egchk.chk_no_delete`(쓰기 단계 · 한 자리 차이가 아니면 재지 않음) · `egreq.FIX["eg.no_delete"]`(고쳐 쓰기 피드백) · 사후 검사 `checks.no_delete_problem`(묶음 판 6 이상 레코드만 — 옛 산출 단독 재검사는 해당 없음, tool.toml postcheck `eg.no_delete`) · `EG_CHECK_RULE` eg-check-3 · 묶음 판 6(`checks.yaml` 한 줄 — `eg.trivial` 다음 · 프롬프트·skill·스키마·점검표 무변경). **호출 열쇠 불변**: 판 6 요청 지문 = 시범 넷 단위 장부 머리의 판 5 요청 지문(b91e6f2be916…) — checks.yaml 은 검사 쪽 지문(check_digest)만 바꾸고 call_key 는 (끝점 모델·요청 바이트·시드)라 판정·생성 호출이 그대로 재생됨(시험 `test_egfix.test_pack6_request_digest_unchanged`) · 고침 횟수(`calib.fix_round`) 2 그대로. **trainset** — 새 모듈 `poolcur.py`(풀 규칙 판 `ex-pool-2` — `exampool.build` 가 재료 함수 뒤·주제 작음 앞에서 부름, 차례 `not_in_force_article`·`prec_stale_article`·`stale_org`·`not_self_contained_v2`·`prec_fact_sentence`) · ㉯-1 `law_status`(= `exam.rule_select` 와 같은 `examrules.law_in_force(…, in_force_on)` · R2′ 그대로) · ㉯-2 `amend_table`·`amend_keys`·`plain_cites`·`stale_hits`(계약 상수 `EX_PREC_AMEND_RE_V1`·`EX_PREC_CITE_RE_V1` — 같은 run 판례 원천 칸 `참조조문`·`선고일자`(`examrules.case_date`), 선고일자를 못 읽으면 남기고 `prec.undated_kept` 로 셈) · ㉯-3 `EX_POOL_STALE_ORG_V1`(계약 목록 여섯 그대로) · ㉲ `EX_POOL_DEMONSTRATIVE_V1`·`EX_POOL_HEAD_V1`·`EX_POOL_PREC_PAST_V1`(「…었다·였다·졌다」) · measure `trainset.exam_pool.filter`{rule, dropped{다섯 — 그 갈래에 안 쓰는 거름은 null}, prec{amend_keys, undated_kept}, law_articles} · 장부 `trainset.exam_pool.ledger.sentences.dropped` 에 다섯 이름(수지 닫힘). 참 문장 함수 `ex-true-5`·`exam.law_material`·`prec_material`·규칙판 경로는 무변경 — **승인된 규칙판 `law-exam/5d73c5047b3b` 907 문항을 새 코드로 다시 지어 레코드 바이트 같음**(sha256 eb6818e9437f…) · [compat] 에서 exam_pool 을 빼고 exam 을 더함(tool.toml 주석 — exam 출력 규칙을 다음에 바꾸는 회차는 다시 뺌). **투영 검증 ㉠**: ① 지움 — 시트 거짓 보기 306 에서 지움 19 · 결함 행 T1 6 행(법령 5·매뉴얼 1) **모두 걸림** · 정상 거짓 보기 탈락 13/306 = 0.042 · 시범 채택분 전체 법령 26/605 · 판례 10/162 · 교재 5/159 · 매뉴얼 8/171(④ 표 「4~6%」와 같음). ② 법령 — 출제 범위 조 시행 9,018 · 시행 전 129 · 꼬리표 없음 4,155 · 읽지 못함 37(trainset §22.32.11 ⑦ 과 같음) · 풀 12,164 → **11,950**(조 시행 전 176 문장 · 지시어 64) · 시트 T5 법령 4 행 모두 바탕 조가 풀에서 빠짐(④ 표 3 + 형사소송법 제59조의3 — R2′ 로 잡힘) · 판례 — 개정표 7,039 열쇠(시제품 6,997 을 모두 포함) · ㉯-2 만 시트 풀 1,549 에 대면 **874**(설계 어림 886 — 다섯 낱말 넘는 법령 이름을 끝까지 읽어 +14 · 시제품의 「형사소송규칙 제118조」→ 앞 법령 오독 −2) · ex-pool-2 전체 뒤 새 풀 **716**(개정표 995 · 지시어 37 · 과거 시제 11 문장 + 주제 작음 재계산) · 시트 결함 행 T5 7 · T7 4 · T6 5 막힘(④ 표 10 · 5) · 교재 8,650 → 8,610(조직명 17 · 지시어 19) · 매뉴얼 15,850 → 15,561(조직명 175 · 지시어 144) · 매뉴얼 T5 조직명 행 **4/5**(다섯째 57545b10 은 원문 오기 「지방경찰정」 — 계약 목록 밖). ③ ㉲ 비용(실측) — 법령 64/12,164(0.5%) · 판례 52/1,549(3.4% — 지시어 50 · 과거 시제 2) · 교재 19/8,650(0.2%) · 매뉴얼 144/15,850(0.9%)(설계 셈 85·103·158·255 보다 적음 — 시제품 정규식의 「이 절」이 「이 절차」를, 「위 <이름>」이 「행위 등은」·「범위 내의」를 잡던 것을 낱말 경계로 막음). **계약과 다른 곳 · 질문(조율자)**: ⓐ 지움 정의를 글자 그대로 따르면 수치 자리 지움(「1천500만원 → 1천만원」 — 최소 구간 「500」→ 빈 글)도 걸림 — 시범 채택 법령 26 가운데 8 · 시트 정상 거짓 13 가운데 4(값 바꿈 꼴 term·effect) — (a) 그대로(고쳐 쓰기 한 번으로 회복) (b) 원문 쪽이 숫자뿐이면 밖 (c) 어절 덩이 기준으로 바꿈 ⓑ 낡은 조직명 목록에 오기 「지방경찰정」을 더할지 ⓒ 계약 ④ 3 의 비용 셈(85·103·158·255)은 시제품 정규식 기준 — 구현 수치로 정정 필요. **낡음 ㉠**(`pmodel status --stage`, 커밋 전 본 저장소 · 뒤 worktree): 풀 넷 `trainset_exam_pool_{law, precedent, police_textbook, police_manual}` 끝남 → **낡음(코드 판 변경)** · `trainset_exam_law` 끝남 → 끝남 · `trainset_exam_sheet_law` 끝남 그대로 · `examgen_law`·`examgen_precedent` 실행 가능 그대로 · `trainset_exam_gen_sheet_law`·`trainset_exam_gen_law` 막힘(앞 단계) 그대로. 시험: examgen 199 통과(새 `test_egfix` 13 · 묶음 판 문자열 고정 3 곳 갱신) · trainset 517 통과(새 `test_trainset_egfix` 24 · 풀 바이트 고정 4 곳(EX2~EX5 계약 시험 — 셋은 「본장」 문장이 빠져 5 → 4, 하나는 레코드 rules.pool 판만)·[compat] 고정 1 곳 갱신) · 음성 대조(규칙 끄면 해당 시험 실패 — 지움 · 조 시행 · 개정표 · 조직명 · 과거 시제) · `toolspec --check` 둘 0.

**구현(재생성 전) 둘째 — 조율자 판단 D2-0813 반영**(2026-11-29, tool-builder · 설계자 확인 대상): ⓐ 지움 검사 밖 — 원문 쪽 구간이 수치뿐(`egrules.EG_NUMERIC_SPAN_V1` — 숫자 + 자릿수 낱말 천·백·십·만·억·조 + 단위, 「500」·「1천500만원」·「30일」)이면 값 바꿈이라 `eg.no_delete` 를 재지 않음(① (b) · 어절 덩이 기준은 다음 설계 회차 재료) → ㉠ 시트 결함 T1 6 행 그대로 **모두 걸림** · 정상 거짓 보기 탈락 13 → **9/306 = 0.029** · 시범 채택분 법령 26 → **20/605 = 0.033** · 판례 10/162 · 교재 5/159 · 매뉴얼 8/171 그대로. ⓑ 낡은 조직명 목록 `EX_POOL_STALE_ORG_V1` 에 원문 오기 「지방경찰정」을 더함(② — 오기도 학습 재료가 됨) → ㉠ 매뉴얼 T5 조직명 행 **5/5** · 끝난 풀 위 추가로 빠지는 문장 매뉴얼 2/15,850 · 교재 0/8,650. ⓒ 계약 §20.12 ④ 3 의 비용 수치 정정은 설계자 몫(이 단락은 위 실측만 적음). 판 문자열은 그대로(묶음 판 6 · eg-check-3 · ex-pool-2 — 둘 다 끝난 산출이 없는 판 안의 고침).
