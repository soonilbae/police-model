# 생성 엔진과 생성기 묶음 — 공통은 코드(엔진), 생성기별 역할은 묶음(skill 자료 + 도구) · 설계 정본 판 4.1

> **상태(2026-11-14)**: 설계 정본 **판 2** 문안 — 판 1(커밋 `df7a2fc`)에 정합 감사 [`docs/reviews/2026-11-14_generation-engine-audit.md`](../reviews/2026-11-14_generation-engine-audit.md)(지적 GE1~GE27)를 반영했다. 코드·`tool.toml`·config·레시피·types.toml 은 **바꾸지 않음** — 이 문서의 표·시그니처·선언 꼴을 이행 회차(§E9)가 옮긴다. config 에 둘 값은 **키 제안**만 적는다(§E10 Q-E12 — config 를 고치는 것은 조율자 몫).
>
> **판 2 표시**: 판 1 에서 바뀐 곳은 문장 끝에 〔GE번호〕로 적는다(재감사용). 무엇을 어디서 고쳤는지의 목록은 §E13, 미룬 권고는 §E13.3.
>
> **판 2.1(2026-11-14, 단계 1 회차 첫 일)**: 재감사 [`docs/reviews/2026-11-14_generation-engine-reaudit.md`](../reviews/2026-11-14_generation-engine-reaudit.md)(GE28~GE49) 가운데 **GE28·29·30·31·36·37·39** 의 문안을 고쳤다(§E13.4). 나머지(GE32~35·38·40~49)는 그 지적이 가리킨 단계 전에 고친다.
>
> **판 3(2026-11-14, 단계 1·2·2 보완 병합 뒤 — 구현에 맞춤)**: 이행 단계 1(병합 `8a2abf9`, 장부 D2-0474)·단계 2(병합 `895bf38`)·단계 2 보완(병합 `b15ea2a` — 엔진 `gc-5` 공통 단위 흐름 `packflow`)이 master 에 들어간 뒤, **구현이 설계와 달라졌거나 설계에 없던 것**을 이 정본에 옮겼다. 근거는 실제 코드(파일:줄 — 이 판을 쓸 때 master `b15ea2a` 기준 ㉠)와 두 도구 계약 문서의 회차 메모(`docs/tools/rephrase.md`·`qagen.md` 「생성 엔진 이행 단계 2(보완) 회차 메모」). 판 3 에서 고친 곳은 문장 끝에 〔판 3〕으로 적고, 목록은 §E13.5, **설계와 구현이 아직 다른 곳(구현이 고칠 것)** 은 §E9.9, 단계 3 시작 조건은 §E9.2 「단계 3 시작 조건」. 코드·config·types.toml·tool.toml 은 이 판에서도 바꾸지 않는다.
>
> **판 4(2026-11-14, 공통 명령 틀 이전 병합 뒤 — 구현에 맞춤 + 단계 3 준비 설계)**: 이행 단계 2 의 남은 일 「공통 명령 틀 이전」(병합 `59608c7`, 구현 커밋 `95bf311`, 엔진 `gc-6`)이 master 에 들어간 뒤 ① §E2.3 `gencli` 표를 구현 꼴(`GenTool` 훅·`Prepared`·`RunCtx`·`GenCheck` 함수표·`RunEnvMixin`·`bound`)로 맞추고 ② §E9.9 의 차이 가운데 이행된 것을 닫고 ③ 단계 3(판정 방식 비교)의 준비 설계를 새 절 §E9.10 에 적었다. 근거는 실제 코드(파일:줄 — master `59608c7` 기준 ㉠)와 두 도구 계약 문서의 「생성 엔진 이행 단계 3 회차 메모」. 판 4 에서 고친 곳은 문장 끝에 〔판 4〕, 목록은 §E13.6. 코드·config·types.toml·tool.toml 은 이 판에서도 바꾸지 않는다(§E9.10 의 타입·config·tool.toml 은 **제안**). 봉인 단계 도구(`tools/pbench` 등)는 언급만 하고 고치지 않는다(D2-0475).
>
> **판 4.1(2026-11-14, 판 4 감사 반영)**: 감사 [`docs/reviews/2026-11-14_generation-engine-audit-v4.md`](../reviews/2026-11-14_generation-engine-audit-v4.md)(GE50~GE71)과 결정 **D2-0477**(Q-E18 닫힘)·**D2-0478**(생성 Qwen·판정 gpt-oss 고정, 판정 모델을 바꾸는 갈래 삭제, Q-E14 닫힘·Q-E15~Q-E17 확정)·**D2-0479**(품질 개선 갈래 채택 규칙·네트워크 단계 상시 승인·모델 설정 한 쌍 정리)를 반영했다. 같은 판 안에서 재감사(GE72~GE83)도 반영했다. 고친 곳은 대부분 §E9.10(단계 3 준비 설계)·§E10(안건)이고 문장 끝에 〔GE번호〕, 처리표는 §E13.7. 코드·config·types.toml·tool.toml 은 이 판에서도 바꾸지 않는다(제안만).

> **판 4.2(2026-11-15, 판정 방식 비교 회차 2 구현 반영 — 엔진 `gc-7`)**: 명령 셋(`audit_import`·`rejudge`·`judge_compare`)·판정 탭·판정 변형 폴더·공통 오류 정본을 구현하며 회차 1 감사 [`docs/reviews/2026-11-15_judge-compare-round1-audit.md`](../reviews/2026-11-15_judge-compare-round1-audit.md)(GE84~GE97)의 문서 몫을 반영했다 — Q-E20 닫힘·값 1.5(GE87), `current_matches_base` 의 범위(GE93), `judge_compare.recompute` 의 범위(GE92), 「단계 3」 두 뜻(GE96). §E9.9 ⑨⑩ 닫음. 구현이 타입 record 에 더한 칸은 §E13.8(계약 회차에 반영 요청).
>
> **판 4.3(2026-11-15, SFT 문답 생성기 계약 회차 — D2-0485)**: 카드 ③ 을 도구 `sftgen` 계약 판 1 문안([`docs/tools/sftgen.md`](../tools/sftgen.md))에 맞춰 보강하고, 첫 여러 단계 생성기가 드러낸 엔진 공백 넷(ⓐ~ⓓ — 카드 ③ 끝 행, 모두 우회 가능해 엔진 변경 0)을 적었다. 코드·config·types.toml·tool.toml 은 바꾸지 않음(제안).
>
> **판 4.3.1(2026-11-15, sftgen 계약 판 1.1 — 감사 GE98~GE127 · D2-0486 · D2-0487 반영)**: 판 4.3 의 「모두 우회 가능해 엔진 변경 0」은 **틀렸다**(GE98) — 망침 칸·판정 다시 하기는 단위 상태를 새로 만들어 앞 단계 글(질문)을 잃으므로 판정 틀의 `{question}` 이 비어 `pack_invalid` 로 멈춘다. 그래서 카드 ③ 에 **엔진 변경 하나**(앞 단계 글 되살리기 — 엔진 gc-8 다음 판, sftgen 만 새 사본, qagen·rephrase 사본 그대로)를 적고, 공백 ⓓ(run 끝 훅 없음)는 사실이 아니어서 지웠다(`GenTool.after_run` 있음 — GE101), 공백 ⓔ(점검표 항목 꼴 거름 없음 — GE104)를 더했다. 판정 칸은 도구 반복으로 바꿨다(D2-0486 ② — GE100). 상세는 [`docs/tools/sftgen.md`](../tools/sftgen.md) §6.3·§17.3·§19.
>
> **엔진 gc-10(2026-11-15, 사람 결정 D2-0494 — sftgen 보존 대조 조항 단위)**: `gencli.HeldUnits`(보존 목록 줄 — 문서째 `whole_docs` = `item_key` null 인 단위의 문서 · 조 단위 `items` = 문서 → 조 열쇠)·`held_of`·`GenTool.held_units`(기본 거짓)·`RunCtx.held_units`. 참인 도구만 `prepare` 셋째 인자로 `HeldUnits` 를 받는다(`rejudge` 도 같은 함수로 읽음). 기본이 거짓이라 옛 도구의 동작·요청 바이트는 같다 — 사본은 sftgen 만 gc-10, qagen·rephrase 는 gc-8 그대로(`devtools vendor status` 「뒤처짐 — 실패 아님」). `RELEASES.json` 에 gc-10 행. 상세는 [`docs/tools/sftgen.md`](../tools/sftgen.md) §23. **2026-11-15(D2-0497 ②)**: qagen 도 gc-10 으로 동기화하고 `held_units = True` 로 조항 단위 보존을 씀(상세 [`docs/tools/qagen.md`](../tools/qagen.md) 「D2-0497 ② 회차 메모」) — 사본은 이제 sftgen·qagen 이 gc-10, rephrase 만 gc-8(뒤처짐 — 실패 아님).
>
> **엔진 gc-11(2026-11-16, 사람 결정 D2-0498 · 범위 D2-0499 — 대량 생성 전 구현)**: ① `scope = all` 구현 — 산출 용도 `train`(학습 재료), 생성 모델 라이선스가 `training_licenses` 밖이면 시작 전 `generator_license_denied`(`generator.license_allowed` — 파일럿은 기록만). ② 새 모듈 `selection.py` — 해시 몫 `part{of, take, by: chunk|doc}`(조각 id·문서 id sha256 앞 8바이트 mod of, 소금 `gen.part` — 시드와 무관) · 원천별 부분 몫 `subsets{층: 해시 몫}`(소금 `gen.subset:<층>` — 시범 몫과 독립) · 경찰 소관 거름 `police_ministries`(sftgen `ministries_of` 규칙을 엔진으로 — 법령 `소관부처`·행정규칙 `소관부처명`, 쉼표 값) · 원천 필드 거름 `src_filters{층: {필드: 값}}`. 몫 밖 조각은 장부에 줄이 없고(표본 실행과 같은 뜻), 소관·원천 필드로 빠진 조각은 `skipped(ministry|src_field)`. ③ 동시 단위 수 파라미터 `concurrency`(null = 끝점 표 `max_concurrency`). 새 칸은 모두 실행(run) 쪽(`keys.COMMON_KEY_SIDE`) — 단위 열쇠·호출 시드에 들지 않아 **시범 몫 run 의 자리 = 전체 run 의 같은 자리 = 같은 요청 바이트**, 전체 run 이 시범 단위 장부를 `reuse` 로 읽으면 시범 자리는 보낸 호출 0. 도구 규칙: run 전체에 걸친 결정(설명형 몫 상한·이웃 조각·보존 조항 대응 색인)은 몫으로 거르기 **전** 입력 전부로 짓는다 — 예외는 run 끝 중복 제거(sftgen `sg.dedup`·qagen 같은 꼴)로, 요청은 같고 판정만 전체 run 이 정본. `Prepared.selection`·`RunCtx.concurrency`(기본값 — 옛 도구 동작 같음), 도구가 `[measures]` 에 `<도구>.selection` 을 선언하면 엔진이 채움. 사본: rephrase·sftgen gc-11, qagen 은 따로 맞춤(다른 작업자의 gc-10 회차 병합 뒤 — 「뒤처짐 — 실패 아님」). `RELEASES.json` 에 gc-11 행. 상세는 [`docs/tools/rephrase.md`](../tools/rephrase.md)「대량 생성 범위 회차 메모」·[`docs/tools/sftgen.md`](../tools/sftgen.md) §24.
>
> **근거 결정**: **D2-0470**(자체 경량 · 공통 엔진 + 생성기 묶음 · 도구 두 갈래 · 검증기 정본 한 곳 · 출력 스키마 = JSON Schema 파일 · 대상 다섯) · **D2-0471**(판 1 후속 — ① LLM 도구·판정 반복은 이행 동안 유지 ② 판정 비교 조건·비열등 폭 ③ 구현 전 감사 ④ 기준 장부 ⑤ 새 표본 감사는 판정 비교 뒤) 〔GE14〕 · **D2-0473**(사람 결정 — ① 풀이 칸만 한 run 여러 모델 허용 ② 새 멈출 기준과 정답 감사 상한은 둘 다 대량 생성의 문) 〔판 3〕 · **D2-0474**(단계 1 완료) · **D2-0475**(봉인 단계 도구 선언 불변 — §E7.6) 〔판 3〕 · **D2-0477**(gc-6 완료·Q-E18 — audit14·15 = 새 표본 감사, 개발 묶음에 넣음) · **D2-0478**(모델 역할 고정 — 판정 비교 갈래 셋, Q-E15~Q-E17) · **D2-0479**(GE57·GE60·GE69 결정) 〔판 4.1〕 · D2-0468(멈출 기준·표본 분리·판정 방식 고르기) · D2-0469(규칙 정리) · D2-0441 ④(바깥 흐름 코드 고정) · D2-0442 ①③(한 생성 갈래 안 모델 섞지 않음 · 자기 판정 위험 보완) · D2-0453 ②(교차 판정 — D2-0442 의 판정 칸 대체) · D2-0456(다르게쓰기 생성 Qwen 하나) · D2-0443(엔진·장부·열쇠 둘·`reuse`) · D2-0464(CPT 문답 기준) · D2-0466·0467(다양성·문체) · D2-0021(실행 시점에 에이전트 없음) · **D2-0282 ⑤·D2-0285 ①**(설정은 공통 config.yaml + 단계별 설정 파일, 같은 키는 한 파일에만 — 옛 D2-0049 를 대체) 〔GE22〕.
> **조사(다시 조사하지 않고 인용)**: 「조사 P」 = [`docs/research/2026-11-14_pydantic-ai-generation-architecture.md`](../research/2026-11-14_pydantic-ai-generation-architecture.md)(§2 실험·§3 구조·§3.10 카드·§3.11 지도·§4.2 단계) · 「조사 F」 = [`docs/research/2026-11-14_generation-framework-architecture.md`](../research/2026-11-14_generation-framework-architecture.md)(실측 §1·사람이 정할 것 [2]~[4]).
> **이 문서가 대체하는 곳**: [`generation-common.md`](generation-common.md) 의 §G1 ③ 의 `gencore.py`·`factcheck.py` 행과 「패키지로 두지 않는 이유」, §G3 상태 기계 그림의 「에이전트」 낱말(칸 실행 방식만 — 상태의 뜻은 그대로)(감사 요약 「대체 표시」 행), §G4.3 의 「LangChain `wrap_model_call` 미들웨어」 표현, §G5.1 의 `chat_model()`, §G6.1(deepagents 최소 꼴), §G6.2 ①·③ 의 「에이전트를 지음·판정 도구 목록」, §G6.4 의 잠금 내용, §G6.5 의 skill 자리. **그대로 정본으로 남는 곳**: §G0·§G2(조각)·§G3(상태 기계의 뜻·상태 닫힌 목록)·§G4.1·§G4.2·§G4.4(열쇠·시드·재개)·§G5.2~§G5.4(끝점 표·요청 꼴·전송)·§G6.2 의 나머지(작성자 가림·출력 구조·인용 재대조·망침 표본·판정 비용)·§G6.3(단, 「한 run = 한 모델」의 지금 뜻은 이 문서 §E3.6 이 정리)〔GE11〕·§G7~§G16. 거기 적힌 일을 **어느 코드가 하는지**만 이 문서로 옮겨 온다.
> **표기**: ㉠ = 이 문서를 쓰며 내가 잰 값(코드·산출·`sha256sum`·`grep`) · ㉡ = 원문(설계·장부·config)에서 읽은 값 · 조사 P·F 의 수치는 그 문서의 절을 가리키고 옮겨 적지 않는다. 설정 **값**은 config 를 가리키고 이 문서에 복제하지 않는다. 「재현」 낱말은 §E1.1 의 세 단계 가운데 어느 것인지 ①·②·③ 으로 적는다.

---

## E0. 한눈에

```
                     packages/pmodel-gen/src/pmodel_gen/   (정본 — 생성기마다 다르지 않은 것 전부)
                     endpoint · request · transport(http·replay) · fake · ledger · schema · pack · registry · keys · cells/{single,judge,tool_loop}
                     flow(상태 기계) · packflow(칸 전부 — 판 3) · cleanup · quotes · measures · output · scope · factcheck · errors · canon
                     gencli · gencheck · params · runenv · compare · bound(판 4 — gc-6)  (사본에 싣지 않음: devtools · testing/*)   packages/pmodel-gen/RELEASES.json {gc-3 … gc-6}
                                  │  기계 사본(동기화 명령 — §E7.2), 손으로 고치지 않음
          ┌───────────────────────┼─────────────────────────────┐
tools/rephrase/                tools/qagen/                   tools/<새 생성기>/
  src/pmodel_rephrase/           src/pmodel_qagen/              src/pmodel_<이름>/
    _vendor/pmodel_gen/            _vendor/pmodel_gen/            _vendor/pmodel_gen/
    _vendor/pmodel_verify/(선택)    _vendor/pmodel_verify/         _vendor/pmodel_verify/
    (factcheck 는 엔진 정본으로 감 — 판 3)
    plugins.py · pluginreg.py · plugins_request.py · plugins_check.py  ← 코드 플러그인 등록(요청 쪽·검사 쪽 모듈 분리 — 판 3)
    rpreq.py · rpchk.py · rptypes.py   qgreq.py · qgchk.py · qgtypes.py   ← 규칙 코드(요청 쪽 / 검사 쪽 / 공용 타입)
    units.py(접착 — RunEnv = 도구 칸 + RunEnvMixin) · params.py(도구 고유 칸) · cli.py(GenTool 하나 + 훅) · checks.py(도구 고유 검사)   (공통부는 gc-6 에서 엔진으로 — 판 4)
  pack/  ← 생성기 묶음(자료)      pack/                           pack/
    pack.yaml · skills/ · prompts/ · schemas/ · tools/ · forms.yaml · checklists/ · checks.yaml · record.yaml
  tool.toml (도구 계약 — 지금 꼴 + [engines.replay])
```

- **엔진** = 칸 순서·재시도·장부·캐시·재생·측정·쓰기 틀. 생성기 고유 자료를 갖지 않는다.
- **생성기 묶음** = skill·프롬프트·출력 스키마·꼴·판정 점검표·검사 목록·레코드 꼴 — **파일**. 사람이 정하는 값은 갖지 않고 파라미터 **이름**으로 가리킨다(§E4.5) 〔GE10〕.
- **코드 플러그인** = 단위 나누기·정답 구간·배정·맥락·결정 검사·고쳐 쓰기 피드백·고르기·검증·거름·망침·레코드 짓기 — 이름으로 등록, 설정·묶음은 이름으로 고름 〔GE6〕.
- **LLM 도구** = 모델이 부르는 함수 — 엔진 기본 **끔**(D2-0470 ③).
- **도구 폴더는 생성기마다 하나**(조사 P [3] (가) — D2-0470 ②): spine·도구 계약·`tool.toml` 단위는 그대로다.

## E1. 원칙과 범위

1. **자체 경량**(D2-0470 ①): 칸 실행은 우리 코드. deepagents·langchain·langchain-core·langgraph·langchain-openai·langsmith 를 생성 환경에서 뺀다(잠금 절차 §E9.8 〔GE15〕). 엔진 의존 = 표준 라이브러리 + `httpx`(전송 모듈 안에서만 늦게 import) · `zstandard` · `pyyaml` · `pydantic`(공통 파라미터 모델에서만). JSON Schema 검사 꾸러미는 쓰지 않고 엔진의 작은 검사기(§E2.3 `schema`)로 한다 — `jsonschema` 는 두 환경 어디에도 없다 ㉠.
2. **요청 본문은 엔진이 바이트까지 결정한다**: 메시지 꼴, 도구 인수 `canonical`(키 정렬·공백 없음), 스키마 파일 바이트, 차례별 시드, `extra_body`. 반복 구현(§E3.4)이나 나중에 꽂을 틀은 「다음에 무엇을 보낼지」만 정하고 본문은 엔진 함수로 짓는다. 근거: 본문을 우리가 지으면 반복을 누가 돌리든 지난 장부 호출 열쇠가 같고, 틀이 본문을 지으면 한 차례도 같지 않았다(조사 P §0 ①②·§2.4·§2.5).
3. **엔진이 보장하는 재현(②단계 — §E1.1)의 규약은 바꾸지 않는다**: 호출 열쇠 `call_key`(모델 호출 한 번 — 캐시·기록) · 단위 열쇠 `unit_key`(요청을 짓는 규칙의 이름표) · 실행 열쇠(소스 지문 포함)의 뜻은 생성 공통 §G4 그대로. 캐시·재생은 장부 한 곳(§E2 `ledger`), 실행 사이 재사용은 명시 입력 `reuse` 만, `work/` 에 숨은 캐시 없음.
4. **흐름은 코드가 고정**(D2-0441 ④): 칸 순서는 엔진 하나(§E3.1). 묶음은 칸마다 켬/끔·이름·파라미터 이름만 적고, 설정에 식·조건 분기·`모듈:함수` 경로를 쓰지 않는다(D2-0042~0047 의 `_target_` 금지와 같은 선). 모델이 흐름을 고르지 않는다.
5. **오프라인**: 네트워크는 `generate` 명령의 끝점들(§E3.6 모델 역할 표 — 지금은 생성·판정 짝 둘)뿐(생성 공통 §G5.4). 관측·추적 송신 없음. 시험·이행 확인은 가짜 끝점(`fake`)과 장부 재생 엔진(`replay` — §E2.5)으로 원격 호출 0 〔GE2〕.
6. **설정은 파일**: 사람이 정하는 값 = config(공통 config.yaml + 단계별 설정 파일, 같은 키는 한 파일에만 — D2-0282 ⑤·D2-0285 ①) → spine 이 도구 파라미터로 넣음 · 생성기 고유 계약 상수(skill·스키마·점검표·검사 목록) = 묶음 파일 · 기계 값(끝점 주소·동시성·인증 변수 이름·인터프리터 경로) = `pmodel.toml` 〔GE22〕.
7. **도구 독립**: 도구끼리 import 하지 않음. 엔진은 `pmodel_core`·도구 모듈을 import 하지 않는다(도구 고유의 틀·manifest 사본은 주입받음 — §E2.4). 엔진 사본은 도구 `src` 안에 있다.
8. **뒤 단계가 앞 단계를 낡게 하지 않음**: 엔진 정본을 고쳐도 **동기화한 도구만** 열쇠가 바뀐다(§E7).
9. **생성 산출은 한 번 만들면 고정 자료**(운영 원칙 — 사람 확인 2026-11-14): 다음 단계는 저장된 산출을 읽고, 「다시 생성해서 같은 것을 얻는 것」에 기대지 않는다(§E1.1 ③). 비교·감사에 쓰는 표본(개발 묶음 포함)도 같은 규칙 — 산출물로 저장한 판만 판단 근거가 된다(§E9.2 단계 3).

**범위 안**: 모델을 부르는 생성 도구 — 다르게쓰기 `rephrase`, CPT 문답 `qagen`, 앞으로의 SFT 문답·RL 문답·최종 평가 문답 생성기(RL·평가의 「엔진 변경 0」 주장 범위는 사람 결정 Q-E11 에 달림 — §E4.6) 〔GE11〕.
**범위 밖**: 조각 `chunk`(모델 없음), `derive`(결정적), `pbench` 봉인, 사람 감사 작업. 그리고 **`_frame.py`·`toolspec.py`** — 이 둘은 생성 전용이 아니라 `chunk`·`derive`·`pbench`·`qagen`·`rephrase` 다섯 도구가 바이트 같은 사본으로 함께 쓰는 실행 틀이다(sha256 다섯 벌 같음 ㉠). 조사 P §3.2·§3.11 의 「`_frame`·`toolspec` → 엔진 `frame`」 은 이 사실과 맞지 않아 **고쳤다**: 엔진은 그 둘을 옮기지 않고, 도구가 가진 사본을 주입받아 쓴다(§E2.4, 열린 질문 Q-E7).

### E1.1 재현성의 세 단계(판 2 — 사람 확인 2026-11-14)

이 문서와 생성 공통의 「재현성」은 아래 셋 가운데 하나다. 각 절은 어느 단계인지 적는다.

| 단계 | 무엇이 같은가 | 보장하나 | 쓰임 |
|---|---|---|---|
| **① 모델 출력 자체** | 같은 요청에 같은 글 | **보장하지 않음 — 목표가 아님**. 같은 요청이라도 vLLM 일괄 처리(batch 구성에 따른 수치 차)·서버 판 변화로 글이 달라질 수 있다 | — |
| **② 엔진이 보장하는 것** | ⓐ 같은 입력·같은 설정(파라미터·묶음·엔진·플러그인 판)이면 **요청 본문이 바이트까지 같다**(`call_key` 같음). ⓑ 원응답은 모두 호출 장부에 남는다(`calls` 샤드). ⓒ 장부를 재생하면(`reuse` 입력 + `replay` 엔진) 그 뒤의 코드 처리 — 정리·검사·고르기·판정 처리(인용 재대조)·검증·거름·레코드 짓기 — 가 **완전히 같다**(산출·단위 장부 바이트, §E9.5 의 미리 적은 칸 제외) | **보장함** — 계약 시험이 지킴(§E7.1·§E9.5) | 코드 변경 동등성 확인(이행 단계 1·2), 추적·감사(어느 글이 어느 요청·응답에서 왔나), 비용 절약(같은 호출을 다시 보내지 않음) |
| **③ 다시 생성** | 같은 설정으로 새로 생성했을 때 통과율·결함률 **분포** | **통계적으로만 기대** — 같은 글·같은 통과 집합을 기대하지 않음 | 파일럿·표본 감사의 영역(구간·짝 부트스트랩으로 비교, D2-0468 ② 새 표본 한 번) |

- **운영 원칙**(§E1 ⑨): 생성 산출은 한 번 만들면 고정 자료로 저장하고, 다음 단계(mix·감사·비교)는 저장본을 쓴다. ③ 은 「같은 설정이 비슷한 품질을 낸다」는 기대이지 「저장본을 다시 만들 수 있다」는 약속이 아니다.
- ② 의 「같은 입력」에는 **장부 재생의 대상이 되는 응답**이 포함된다: 모델 응답이 바뀌면(① 이 깨짐) 다음 차례 요청도 바뀌므로, ⓐ 는 「앞 차례 응답이 같을 때」의 보장이다. 그래서 동등성 확인은 언제나 장부 재생으로 한다(새 생성으로 하지 않음).
- 이 문서의 각 낱말: §E1 ③ 「재현 규약」 = ② · §E3.5 「동등성 확인」 = ② · §E7 전체 = ② · §E9.2 단계 1·2 = ② · 단계 3 의 비교 수치·단계 4 감사 = ③.

## E2. 엔진 모듈 경계와 공개 인터페이스

### E2.1 자리

- 정본: `packages/pmodel-gen/`(작업 공간 구성원, 배포 이름 `pmodel-gen`, import 이름 `pmodel_gen`). `src/pmodel_gen/` 아래 **모든 모듈은 상대 import 만** 쓴다(사본이 `pmodel_<도구>._vendor.pmodel_gen` 으로 import 되므로).
- 판: `pmodel_gen/__init__.py` 의 `GENCORE_VERSION`(지금 `gencore.py` 의 `"gc-2"` ㉠ 를 이어 이행 첫 판 `"gc-3"`) + 판별 바이트 기록 `packages/pmodel-gen/RELEASES.json`(§E7.1 ⑥) 〔GE8〕. 판 올림 규칙 §E7.4, 판 축 셋의 관계 §E7.5 〔GE24〕.
- 시험: `packages/pmodel-gen/tests/`(엔진 단위 시험·장부 재생 시험), 사본 동일성은 `packages/pmodel-testing`(§E7.1).
- spine 줄 상한(D2-0046)은 spine(`pmodel-core`)의 규칙이고 이 패키지에는 걸리지 않는다. 대신 엔진 크기를 이행 단계마다 measure 로 남긴다(§E9).

### E2.2 모듈 표

| 모듈 | 책임 | 지금 어디서 오나 ㉠ | 외부 의존 |
|---|---|---|---|
| `errors` | 생성 공통 오류 이름·회복 문구 목록, 예외 꼴 | `gencore.GenError`·`TransportFailure`·`AuthFailure` · 두 `errors.py` 의 공통 줄 | — |
| `canon` | `canonical`·`sha_hex`·NFC·정규화 보조 | `gencore.canonical`·`sha_hex`·`norm_cmp` | — |
| `endpoint` | 모델 역할 표(§E3.6) 읽기 — 역할마다 끝점 표(env)·등록부 항목 → 모델 명세, `extra_body` 짓기, 끝점 사실(`/v1/models`·`/version`) 읽기와 precheck 판정 〔GE11〕 | `gencore.EndpointInfo`·`endpoint_from_env`·`ENDPOINT_ENV`·`PAIRED_ENDPOINT_ENV`·`extra_body_of`·`paired_choice`·`RESERVED_REQUEST_FIELDS` · 두 `cli.py` 의 `_endpoint_probes`(사본 아닌데 같은 일) | `httpx`(사실 읽기만) |
| `request` | **요청 본문 짓기**: 장부 꼴 요청, 도우미 차례·도구 차례 꼴, 장부 꼴 → 보낼 본문, 정규화, `call_key` | `gencore.http_body`·`normalize_request`·`call_key` · `lc_to_openai`·`raw_to_ai` 의 메시지 꼴 규칙 | — |
| `transport` | 비동기 전송·끝점별 세마포어·시간 초과·전송 재요청(대기 2·4·8초)·인증 실패 구분 · **실행 엔진 셋**: `http`(`openai_http`) · `fake`(가짜 응답 — 응답 짓기는 도구가 주입) · `replay`(장부 재생 — §E2.5) 〔GE2·GE17〕 | `gencore.Engine`·`HttpEngine`·`EngineResult`·`FakeEngine`·`FakeKnobs` · qagen `fakeqa.py`(도구 쪽 응답 짓기로 남음) | `httpx`(`http` 만) |
| `ledger` | 시드 넣기·캐시 조회(이 run 부분 산출 → `reuse`)·원응답 기록·같은 열쇠 동시 호출 한 번·연속 실패 중단 — 역할마다 장부 하나(같은 기록 샤드) | `gencore.CallLedger`·`CallCtx`·`CallResult`·`seed_for` | `zstandard` |
| `schema` | 묶음의 JSON Schema 파일 읽기, `response_format`·최종 답 도구 정의 짓기, 응답 인수 검사(작은 검사기) | 두 `units.py` 안 출력 스키마 dict | — |
| `pack` | 묶음 읽기·선언 검사·지문·skill 머리 검사·skill 이어 붙이기·프롬프트 틀 채우기·파라미터 참조 풀기(§E4.5) | `gencore.Skill`·`load_skill`·`compose_system_prompt` · 두 `units.py` 의 `gen_skill_names`·`judge_skill_names`·`prompt_template`·`prompts_sha256` | `pyyaml` |
| `registry` | 코드 플러그인·LLM 도구·검증기 이름 등록표, 이름 풀기, 기술자(descriptor)·import 닫힘 지문(§E5.1) 〔GE5〕, 용도 **어휘**(`cpt`·`sft`·`rl`·`bench` — 「열림」 상수 없음 §E4.2) 〔GE11〕 | `gencore.PurposeSpec`·`register_purpose`(씨앗)·`PURPOSES_OPEN`·`PURPOSES_RESERVED` | — |
| `cells/*` | 칸 실행기(§E3) — `generate`·`check`·`rewrite`·`select`·`solve`·`verify`·`filter`·`judge`·`record`·`probe` + `tool_loop`(반복 구현 자리) · 칸 계약 상수(판정 샘플링 `JUDGE_SAMPLING`, 호출 칸 이름 `CELLS`) 〔GE21〕 | `gencore.run_single`·`run_agent`·`check_judge`·`check_judge_snapped`·`snap_judge_quotes`·`JUDGE_SAMPLING`·`CELLS` · 두 `units.py` 의 `gen_attempt`·`gen_nbest`·`judge_text`/`judge_candidate`·`roundtrip`·`run_probes`·`probe_order` | — |
| `flow` | 단위 상태 기계 — 묶음 `flow` 를 읽어 칸 순서·재시도 정책·상태·이유를 고정, 단위 병렬 실행 | `gencore.run_state_machine`·`run_units`·`UnitOutcome`·`GenAttempt`·`C1Result`·`JudgeOutcome`·`c2_dict` · 두 `units.py` 의 `process_unit`·`process_slot` 공통부 | — |
| `cleanup` | 정리 `clean-gen-1` 과 엔진 내장 C1 항목 — 검사 id 는 **지금 이름 그대로** `c1.refusal`·`c1.empty_form`·`c1.think_leak`·`c1.truncated`·`c1.form_parse`·`c1.call_limit` ㉠ 〔GE1〕 | `gencore.clean_generated`·`is_refusal`·`is_empty_form`·`think_leak`·`_emitted_chars`·`BOILERPLATE_*` | — |
| `quotes` | 인용 찾기·맞춤·재대조(판정 칸과 LLM 도구 `verify_quote` 가 같은 함수) | `gencore.verify_quote`·`verify_quotes`·`snap_quote`·`find_norm`·`norm1` | — |
| `measures` | 칸별 호출·토큰·지연, 상태·손실 장부, 비밀 검사, 분위수 | `gencore.gen_measures`·`commit_outcomes`·`secrets_problems`·`quantiles`·`usage_of`·`pct` | — |
| `output` | 레코드 쓰기 틀: 산출 샤드·단위 장부 샤드·호출 기록 샤드·`units.json` 머리·손실 장부 보존식 | `gencore.commit_outcomes` 의 쓰기부 · 두 `cli.py` 의 같은 쓰기 줄 | `zstandard` |
| `gencli` | 생성 명령 공통 틀(`generate`·`compare`·`sheet`) — 공통 precheck·postcheck 항목 구현, 공통 파라미터 모델(`GenParamsBase`) | 두 `cli.py`(64% 같음 — 조사 P §0 ④)·`checks.py`(49~55%)·`params.py`(62~77%)·`meaning.py` 의 같은 부분 | `pydantic`(파라미터 모델만) |
| `compare` | 파일럿 비교표(짝 부트스트랩) | rephrase `compare.py`(정본) · `gencore` 의 비교 보조 | — |
| `testing/*` | **사본에 싣지 않음**(개발·시험 전용) 〔GE17〕 — 사슬 묶기·응답/도구 신탁·본문 대조(`chains`)·재생 대조 스크립트(`replay_diff`) | 조사 P 실험의 `chains.py`·`exp_parity_lib.py` | — |
| `devtools` | 사본 동기화·검사·판 기록·묶음 뽑기 명령(§E7.2) — **사본에 싣지 않음** | `toolspec.sync_copies` 의 착상 | — |

- **판 3 — 구현된 모듈 구성(master `b15ea2a` ㉠)** 〔판 3〕: 위 표에서 달라진 것만 적는다.
  - `keys`(새, `keys.py`) — `unit_key` 판 2 식·`checker_version` 식·파라미터 열쇠 쪽 공통 표 `COMMON_KEY_SIDE`·`params_of_side`(§E7.3). 표의 `gencli` 몫이던 `key_side_of` 가 여기 있다.
  - `packflow`(새, `packflow.py` 1,086줄) — 칸 실행기 전부(generate·check·rewrite·select·solve·verify·filter·judge·record·probe)와 `PackRuntime`·`PluginCtx`·`UnitState`·`Draft`·`CheckOne`·`Scored`·`FilterResult`·`SolveResult`. 표의 `cells/*` 는 칸마다 파일이 아니라 `cells/single.py`(단일 호출)·`cells/judge.py`(판정 결과 검사·인용 맞춤·`JUDGE_SAMPLING`)·`cells/tool_loop.py`(반복 구현) 셋이고, 칸 순서·조합은 `packflow` 한 곳이다. `flow.py` 는 상태 기계(`run_state_machine`·`run_units`·`UnitOutcome`)만 남았다.
  - `fake`(새, `fake.py`) — 가짜 응답 엔진 `FakeEngine`·`FakeKnobs` 가 `transport` 밖 모듈로 나뉨(사본에 실림). 문답 고유 응답은 qagen `fakeqa.QagenFakeEngine`(하위 클래스)이 도구에 남는다 — 「`fake_responder` 주입」이 아니라 **하위 클래스**다.
  - `scope`(새, `scope.py`) — 생성 공통 postcheck 이름 정본(GE29). 이름마다 구현 함수를 다는 일은 `gencli` 이전 몫.
  - `factcheck`(`pmodel_gen/factcheck.py` 2,702줄) — 공용 사실 검사의 **정본이 엔진으로 감**(두 도구 사본은 지움 — `docs/tools/rephrase.md` 단계 2 회차 메모). 자리는 Q-E5 (가) 쪽이나 하위 폴더 `plugins/fact` 가 아니라 엔진 최상위 모듈이다(§E10 Q-E5).
  - 〔판 4 — gc-6, 병합 `59608c7` ㉠〕 **공통 명령 틀 모듈 여섯**: `gencli`(959줄 — `GenTool`·`Prepared`·`RunCtx`·`run_generate`·`precheck`·`main`) · `gencheck`(662줄 — 공통 precheck/postcheck 함수와 `COMMON_PRECHECK`·`COMMON_POSTCHECK` 함수표) · `params`(299줄 — `GenParamsBase`·`GenModel`·`PairedSpec`·`Sampling`·`ArtRef`) · `runenv`(260줄 — `RunEnvMixin`·`harness_version`) · `compare`(713줄 — rephrase `compare.py` 에서 옮김, 도구 이름은 `GenTool.name` 에서 받음) · `bound`(36줄 — 실행 틀·manifest 사본의 늦은 참조 `F`·`M` 과 `bind`). 시험 전용 `testing/params_spy.py`(108줄 — 사본에 싣지 않음, 엔진 안 import 없음 — 도구 시험이 파일 경로로 불러 씀). 두 도구에서 줄어든 양은 회차 메모(`docs/tools/rephrase.md`·`qagen.md` 「생성 엔진 이행 단계 3 회차 메모」)에 있다.
  - **아직 없는 모듈**: `endpoint.roles_from_env`(Q-E8 — spine 여러 끝점 전달이 생길 때) · `errors.ERRORS`(공통 오류 회복 문구 정본 — 지금도 도구 `tool.toml [errors]`·`errors.py` 사본이 정본이고 `gencli.main` 은 `GenTool.errors` 로 도구 사본을 받는다 ㉠ `tools/rephrase/src/pmodel_rephrase/cli.py:369`, §E9.9 ⑨) 〔판 4〕.
- 공용 사실 검사 `factcheck.py`(두 도구 바이트 같은 사본 2,702줄 ㉠ — 판 3 에서 엔진 정본 하나로 옮겨짐)의 정본 자리는 Q-E5(추천 (가) `pmodel_gen/plugins/fact` — 구현은 `pmodel_gen/factcheck.py`). **등록 이름은 어느 자리에 두든 지금 검사 id 그대로**(`rp.numbers`·`rp.modality` … — 이 모듈이 직접 내는 id ㉠, qagen 은 그 함수를 `qg.fact_preserve` 로 감쌈 ㉠). 공용 꾸러미에 새 이름 앞머리(`fact.*`)를 두지 않는다 〔GE1〕.
- 사본에 싣는 모듈 = 위 표에서 `testing/*`·`devtools` 를 뺀 전부. 그래서 시험 코드를 고쳐도 도구 열쇠가 바뀌지 않는다 〔GE17〕. 실행 엔진(`fake`·`replay`)은 `transport` 안이라 사본에 실린다.

### E2.3 공개 인터페이스(시그니처 수준 — 이름은 구현자가 다듬되 뜻과 인자는 이 표를 지킴)

```python
# errors
class GenError(Exception):          # error ∈ tool.toml [errors] 이름, message(한국어), item(precheck/postcheck 항목 id — 없으면 error) 〔판 3 — 구현 인자 이름〕
    def __init__(self, error: str, message: str, item: str | None = None): ...
class TransportFailure(Exception):  # kind ∈ {"transport", "http_4xx"}, status: int | None — 단위 상태 gen_failed{kind}
class AuthFailure(Exception): ...   # 401/403 → run 중단(endpoint_auth_failed)
@dataclass(frozen=True)
class ErrorSpec: name: str; recovery: str            # 회복 문구 정본(Nemotron 식 — 무엇을 고치면 되나)
ERRORS: Mapping[str, ErrorSpec]     # endpoint_* · thinking_not_off · params_undecided · skill_version_not_bumped ·
                                    # pack_invalid · pack_version_not_bumped · plugin_unknown · generator_license_denied ·
                                    # replay_needs_reuse · replay_miss 〔GE2〕 · role_model_not_allowed 〔GE11〕
                                    # (판 1 의 purpose_not_open 은 지움 — §E4.2 〔GE11〕)

# canon
def canonical(obj: Any) -> str                 # sort_keys, separators=(",", ":"), ensure_ascii=False
def sha_hex(data: str | bytes) -> str
def nfc(s: str) -> str

# endpoint — 모델 역할 표(§E3.6) 〔GE11〕
@dataclass(frozen=True)
class EndpointInfo: name: str; url: str; key_env: str; model: str; max_len: int; max_concurrency: int; timeout_s: float
@dataclass(frozen=True)
class ModelSpec:                    # config 등록부 항목(spine each_model 이 넣음) — 파라미터 model·paired_model_specs 에서
    name: str; family: str; repo: str | None; revision: str | None; license: str
    chat_template_kwargs: Mapping[str, Any]; request_fields: Mapping[str, Any] | None; reasoning_channel: str | None
ROLES = ("generator", "judge", "solver")        # 닫힌 목록 — 칸 → 역할 표는 §E3.6
@dataclass(frozen=True)
class RoleModel: role: str; spec: ModelSpec; endpoint: EndpointInfo
def roles_from_env(env: Mapping[str, str], params: GenParamsBase) -> Mapping[str, Sequence[RoleModel]]   # 〔판 3〕 아직 없음 — 지금은 도구가 endpoint_from_env 둘(PMODEL_ENDPOINT·PMODEL_PAIRED_ENDPOINT)로 역할 장부를 지음
    # 읽는 env: PMODEL_ENDPOINTS(이름 → 끝점 표 JSON — spine 안건 Q-E8, 있으면 우선) 또는 지금 둘(PMODEL_ENDPOINT·PMODEL_PAIRED_ENDPOINT)
    # 역할별 모델 수 제한은 role_limits(아래) — 넘으면 GenError("role_model_not_allowed")
ROLE_LIMITS: Mapping[str, int | None]   # {"generator": 1, "judge": 1, "solver": None} — solver 상한 없음(D2-0473 Q-E11 (가), endpoint.py:146) 〔판 3〕
CELL_ROLE = {"generate": "generator", "rewrite": "generator", "judge": "judge", "probe": "judge", "solve": "solver"}   # solve 만 묶음이 judge|solver 고름
def check_role_limits(roles: Mapping[str, Sequence[Any]], limits=None) -> None   # 넘거나 역할 밖·generator 없음 → GenError("role_model_not_allowed", item "endpoint.roles") (endpoint.py:157) 〔판 3〕
def extra_body_of(model: ModelSpec) -> dict[str, Any]
async def read_facts(ep: EndpointInfo, key: str) -> EndpointFacts      # served_model, max_model_len, server_version, models_sha256
def endpoint_findings(ep, facts, model: ModelSpec, probes: ProbeAnswers) -> list[Finding]   # precheck endpoint.* 판정

# request — 본문은 언제나 여기서만 짓는다
def build_request(*, model: ModelSpec, served_model: str, messages: Sequence[Mapping], sampling: Mapping[str, Any],
                  max_tokens: int, response_schema: SchemaRef | None = None, schema_name: str | None = None,
                  tools: Sequence[ToolDef] | None = None, tool_choice: str | Mapping | None = None) -> dict[str, Any]
                  # 장부 꼴 요청 {model, messages, tools?, tool_choice?, response_format?, sampling, extra_body} — seed 는 ledger 가 넣음
def system_user(system: str, user: str) -> list[dict[str, Any]]
def assistant_turn(raw_message: Mapping[str, Any]) -> dict[str, Any]   # 도구 인수를 canonical 로 다시 씀, 빈 글은 None
def tool_turn(tool_call_id: str, result: Any) -> dict[str, Any]       # 결과가 dict 면 canonical 문자열
def http_body(req: Mapping[str, Any]) -> dict[str, Any]               # 장부 꼴 → 보낼 본문(sampling·extra_body 펼침)
def normalize_request(req: Mapping[str, Any]) -> dict[str, Any]       # 무작위 id 지우기·키 정렬
def call_key(served_model: str, model_name: str, req: Mapping[str, Any]) -> str

# transport — 실행 엔진 셋(파라미터 engine 의 닫힌 목록 openai_http | fake | replay) 〔GE2〕
@dataclass(frozen=True)
# 〔판 3 — 구현 이름(transport.py:20·27·47·65·152, fake.py:50·81)〕 설계 판 2 의 RawResponse·send·facts·aclose·*Transport 이름 대신:
@dataclass
class EngineResult: raw: dict[str, Any]; status: int; tries: int; latency_ms: list[float]
class Transport(Protocol):          # 호출 장부가 모델에 닿는 유일한 길 — 시험·새 구현은 이 꼴만 채우면 됨
    name: str; version: str         # 레코드 gen.engine{name, version}
    replay_only: bool               # 참이면 장부가 캐시에 없는 열쇠를 **보내기 전에** replay_miss 로 멈춤
    async def chat(self, body: dict[str, Any]) -> EngineResult: ...
    async def get_json(self, path: str) -> dict[str, Any]: ...        # 끝점 사실 — http 는 /v1/models·/version
    def models_fingerprint(self, models: Mapping[str, Any]) -> str: ...
    async def close(self) -> None: ...
class Engine: ...                   # 위 꼴을 채우는 기반 클래스
class HttpEngine(Engine):           # httpx 는 이 클래스 안에서만 — 전송 재요청(대기 2·4·8초)·인증 실패 구분
class FakeEngine(Engine):           # fake.py — 서빙 이름 = 끝점 표 model, 응답 손잡이 FakeKnobs.from_env(); 문답 응답은 qagen fakeqa.QagenFakeEngine(하위 클래스)
class ReplayEngine(Engine):         # §E2.5 — 기준 장부 units.json 의 끝점 사실을 돌려주고, chat 은 언제나 replay_miss(replay_only = True)

# ledger — 칸 실행기가 모델에 닿는 유일한 통로
@dataclass(frozen=True)
class CallCtx: tool: str; unit_id: str; unit_key: str; attempt: int; cell: str; assignment: str; base_seed: int
@dataclass(frozen=True)
class CallResult: raw: Mapping[str, Any]; record: Mapping[str, Any]; source: Literal["sent", "partial", "reuse"]; call_key: str
class CallLedger:
    def __init__(self, *, transport: Transport, role: RoleModel, served_model: str,
                 partial_dir: Path | None, reuse_dirs: Sequence[Path], abort_after: int): ...
    async def call(self, req: dict[str, Any], ctx: CallCtx, turn: int) -> CallResult   # 정규화→열쇠→시드→캐시→전송→기록
    counts: Mapping[str, int]       # {sent, cached_partial, cached_reuse}
    records: Sequence[Mapping[str, Any]]
ModelCall = Callable[[dict[str, Any], CallCtx, int], Awaitable[CallResult]]   # = CallLedger.call 의 꼴
def seed_for(tool: str, base_seed: int, unit_id: str, assignment: str, attempt: int, cell: str, turn: int) -> int  # §G4.2 식 그대로
    # assignment 에는 후보 번호 표지 「#c{j}」(j ≥ 1)가 붙을 수 있음 — §E3.1 〔GE7〕

# schema
@dataclass(frozen=True)
class SchemaRef: rel: str; sha256: str; obj: Mapping[str, Any]        # 파일 바이트 sha256 — 본문에는 obj 를 그대로 실음
def load_schema(pack: Pack, rel: str) -> SchemaRef
def response_format_of(s: SchemaRef, name: str) -> dict[str, Any]      # {type: json_schema, json_schema: {name, schema, strict: true}}
def final_tool_of(s: SchemaRef, name: str, description: str) -> ToolDef
def validate(value: Any, s: SchemaRef) -> list[str]                    # object·required·enum·string·integer·boolean·array·additionalProperties
                                                                       # 오류 글은 한국어, 모델에 되돌리지 않음(C1 이유 c1.form_parse 로만)

# pack
@dataclass(frozen=True)
class Skill: name: str; version: int; sha256: str; body: str
    def descriptor(self) -> dict[str, Any]     # {name, version, sha256} — 지금 unit_key.skills[] 꼴 그대로
@dataclass(frozen=True)
class Pack: root: Path; decl: Mapping[str, Any]; id: str; version: str; purpose: str
    request_digest: str; check_digest: str; files: Mapping[str, str]  # 상대 경로 → sha256
    param_refs: Mapping[str, str]              # 묶음 자리 경로 → 파라미터 이름(§E4.5) 〔GE10〕
def load_pack(root: Path, *, engine_version: str) -> Pack               # 선언 꼴 검사(§E4.2) 실패 → GenError("pack_invalid")
def resolve_refs(pack: Pack, params: GenParamsBase) -> ResolvedFlow     # 파라미터 참조를 닫힌 변환표(§E4.5)로 값으로 — 표 밖 꼴은 pack_invalid 〔GE27〕
def compose(pack: Pack, cell: str, axes: Mapping[str, str]) -> list[Skill]   # compose 규칙 + 배정 축 값
def system_prompt(skills: Sequence[Skill]) -> str                       # 정해진 이음 규칙(지금 compose_system_prompt 와 같은 바이트)
def render(pack: Pack, prompt: str, slots: Mapping[str, str]) -> str     # {자리} 채우기 — 모르는 자리·남은 자리 = 오류
def pack_findings(now: Pack, approved: Pack | None) -> list[Finding]     # skills.version_bumped·pack.version_bumped

# registry
KINDS = ("units", "span", "assign", "context", "feedback", "check", "select", "verify", "filter", "breaker", "record", "llm_tool")  # feedback 〔GE6〕
KEY_SIDE = {"units": "request", "span": "request", "assign": "request", "context": "request", "feedback": "request", "llm_tool": "request",
            "check": "check", "select": "check", "verify": "check", "filter": "check", "breaker": "check", "record": "check"}   # §E4.4 〔GE5〕
PURPOSES = ("cpt", "sft", "rl", "bench")   # 어휘만 — 「열림」 상수 없음 〔GE11〕
@dataclass(frozen=True)
class PluginInfo: kind: str; name: str; version: int; fn: Callable[..., Any]
    module: str; closure_sha256: str           # import 닫힘 지문(§E5.1) 〔GE5〕
    reads_params: tuple[str, ...]              # 이 플러그인이 읽는 파라미터 이름 — 요청 쪽이면 그 값이 unit_key 에 듦 〔GE4·GE5〕
    def descriptor(self) -> dict[str, Any]     # {kind, name, version, closure_sha256}
class Registry:
    def register(self, kind: str, name: str, *, version: int, reads_params: Sequence[str] = ()) -> Callable[[F], F]   # 데코레이터
    def add_verifiers(self, table: Mapping[str, VerifierInfo]) -> None              # pmodel_verify 사본의 표를 받음(§E6)
    def get(self, kind: str, name: str) -> PluginInfo                               # 없으면 GenError("plugin_unknown")
    def resolve(self, pack: Pack, chosen: Mapping[str, Sequence[str]]) -> Resolved  # 묶음 선언 ∪ 설정이 고른 이름 → 실체
    def descriptors(self, kinds: Iterable[str], names: Iterable[str]) -> list[dict[str, Any]]

# flow
@dataclass(frozen=True)
class Runtime:                      # 칸 실행기가 받는 모든 것 — 전역 상태 없음
    tool: ToolContext; pack: Pack; flow: ResolvedFlow; plugins: Resolved; params: GenParamsBase    # 〔판 4〕 ToolContext = gencli.GenTool(아래). 구현의 칸 실행 꼴은 PackRuntime(§E3.3)
    calls: Mapping[str, Sequence[ModelCall]]     # 역할 → 그 역할 모델들의 장부 통로(§E3.6) 〔GE11〕
    loop_runner: ToolLoopRunner
async def run_unit(rt: Runtime, unit: Unit) -> UnitOutcome          # §E3.1 의 순서 하나
async def run_units(rt: Runtime, units: Sequence[Unit], *, concurrency: int, on_done: Callable[[UnitOutcome], None]) -> list[UnitOutcome]
STATUSES = ("generated", "check_failed", "gen_failed", "skipped")   # 생성 공통 §G3 닫힌 목록 그대로

# output
class OutputWriter:
    def __init__(self, tool: ToolContext, out_dir: Path, *, output_role: str, shard_records: int): ...   # 〔판 4〕 구현은 클래스가 아니라 output.commit_outcomes 함수 + gencli.run_generate 의 쓰기 줄
    def add(self, outcome: UnitOutcome, records: Sequence[Mapping[str, Any]]) -> None
    def close(self, header: Mapping[str, Any]) -> WriteSummary          # 산출 샤드·units 샤드·calls 샤드·units.json·손실 장부(보존식 검사)

# measures
def gen_measures(prefix: str, outcomes: Sequence[UnitOutcome], records: Sequence[Mapping], *, wall: float,
                 ledger_counts: Mapping[str, int], concurrency: int) -> dict[str, Any]    # 지금 시그니처 그대로(이름 앞머리 = 도구)
def secrets_problems(out_dir: Path, key_values: Sequence[str]) -> list[str]

# gencli — 도구 cli 는 GenTool 하나를 짓고 main(tool) 을 부른다. 도구 몫 = 단위 나누기·실행 환경·단위 장부 줄·고유 measure·고유 검사 〔판 4 — 구현 이름(gencli.py:52·66·102·506·881·929)〕
#   판 2·3 의 이름 ToolContext 는 구현 이름 GenTool 로 맞춘다(같은 자리 — 「도구가 주입하는 맥락」). 아래 판 2 의 칸 frame·manifest·fake_responder·extra_measures 는 각각
#   bound.bind(frame=…, manifest=…)(도구 gencore.py 껍데기가 부름 — tools/rephrase/src/pmodel_rephrase/gencore.py:123) · GenTool.fake_engine(하위 클래스를 고름) · GenTool.measures 훅으로 갔다.
@dataclass
class Prepared:                     # 도구 prepare 훅이 입력에서 지은 실행 재료
    units: list[PackUnit]; skipped: list[UnitOutcome]; units_taken: int; n_input: int
    make_env: Callable[[CallLedger, int], RunEnv]                          # (생성 모델 호출 장부, 서빙 최대 길이) → 도구 RunEnv
    state: Any = None                                                     # 훅끼리 주고받는 자리(조각 배정표 등)
@dataclass
class RunCtx:                       # generate 한 번에서 훅이 읽는 모든 것 — p·env·prepared·chunks·registry·blocklist·extras·reuse·held·keys·
    ...                             #   outcomes(단위 id 순)·calls·all_counts·records·probe·facts·judge_facts·wall·t0·t_read·rss_read·endpoint·unit_by_id·state
@dataclass
class GenTool:                      # 도구 하나의 맥락(판 2 ToolContext) — 값 칸 + 훅
    # 값: name·version·contract_version·params_cls·cache_ignore·outdated·meaning·errors(도구 사본 — §E9.9 ⑨)·pack()·registry()·pack_dir·
    #     pack_output(산출 타입, 역할)·out_role·out_dir·out_name·units_name·units_head·check_prefix·unit_label·measure_names·compare_enabled(기본 False)
    # 훅(필수): params_for·engine_versions·prepare(p, chunks, held, keys, extras) → Prepared·runtime_of(env, engine) → PackRuntime·
    #     fake_engine(knobs, served_model) → Engine·ledger_lines(ctx) → (단위 장부 줄, 계수)·measures(ctx, m)·held_overlap(ctx)·gen_skill_names·judge_skill_names·
    #     gen_tools·judge_tools·prompt_ids·post_out·post_units·validate(raw, command) → (params, findings)·postcheck·skills_check(skills_dir)·toolspec_main
    # 훅(선택, 기본 아무 일 없음): extra_inputs(qagen covered)·extra_findings·after_run(qagen 중복 거름)·retry_label·extra_header·setup_exclude·engine_factory(시험)
def run_generate(tool: GenTool, **kw) -> dict[str, Any]   # 옛 두 _run_generate 의 순서 그대로: 입력 읽기 → prepare → 끝점 0번 검사 → make_env → runtime_of → run_units → ledger_lines → measures → units.json → 확정
def precheck(tool: GenTool, command: str, raw: dict, out: Path) -> list[Finding]   # validate → generate 면 gencheck.generate_precheck, compare 면 갈래 입력·폐기·같은 조건 → 산출 폴더
def main(tool: GenTool, argv: Sequence[str] | None = None) -> int   # 명령 generate(+ compare_enabled 면 compare)·개발 명령 postcheck·toolspec. spine protocol 1 은 F.run_protocol(도구 _frame)이 함
                                                                    # 명령 sheet 는 아직 없음(§E9.7) · 추적 환경 변수(TRACING_VARS)는 main 이 지움
# params — 공통 파라미터 모델 〔판 4 — params.py:110〕
class GenParamsBase(BaseModel):     # 공통 칸 28 ㉠: chunks·registry·blocklist·eval_index·reuse·model·paired_models·paired_model_specs·purpose·scope·harness·loop_runner·
    ...                             #   agent_max_model_calls·judge_max_model_calls·judge_max_tokens·http_retries·abort_after_consecutive_failures·judge_probes·sampling·strata·
                                    #   boundary_terms·min_chars·training_licenses·seed·engine·limit·log_level·num_workers. 도구 모델이 이어 받아 고유 칸을 더함(extra=forbid·frozen)
                                    # 열쇠 쪽 표지는 keys.COMMON_KEY_SIDE(공통)·도구 params.KEY_SIDE(고유) → keys.key_side_of(field, table)(아래 「판 3」 둘째 줄)
# runenv — 도구 RunEnv 의 공통 메서드 〔판 4 — runenv.py:34〕
class RunEnvMixin:                  # 도구 RunEnv 는 데이터클래스로 자기 칸만 선언(위치 인자 시험 때문에 상속 대신 믹스인) + 클래스 상수 TOOL_NAME·KEY_SIDE + _pack()·_registry()
    def resolved(self); def plugin(self, kind, name=None); def verifier(self, name)                       # 플러그인·검증기 풀기
    def harness_identity(self); def pack_identity(self); def gencore_identity(self); def judge_identity(self)  # 레코드·units.json 의 정체
    def key_base(self); def checker_version(self) -> str; def unit_key(self, unit_id, chunk_sha256, assignment)  # 열쇠 식 입력(§E7.3)
    def runtime(self, ...) -> PackRuntime                                                              # 엔진 흐름 입력(§E3.3)
# gencheck — 공통 precheck/postcheck 함수와 이름 → 함수표 〔판 4 — gencheck.py:630·653〕 (클래스 GenCheck 는 없다 — 모듈 함수표)
COMMON_PRECHECK: dict[str, Callable[..., list[Finding]]]   # params.outdated|schema|decided|implemented → validate_params · endpoint.declared|key_present|reachable|model_matches → endpoint_findings ·
                                                           # endpoint.roles → roles_findings · network.endpoint_only → proxy_findings · skills.present|version_bumped → skills_findings ·
                                                           # pack.valid|version_bumped|output_matches · plugins.registered → pack_precheck · reuse.same_tool|same_model → reuse_findings · replay.reuse_present → replay_findings
                                                           # 한 함수가 여러 항목을 낸다. 항목 이름 목록의 정본은 도구 tool.toml [precheck] items(계약), 여기는 구현 자리
COMMON_POSTCHECK: dict[str, Callable[..., list[Finding]]]  # gen.no_secrets → secret_scan · calls.fields|single_model|paired_routing → calls_problems · calls.keys_resolve → call_keys_resolve_problem ·
                                                           # replay.sent_zero → replay_sent_zero · units.header|order_by_id → units_header_problems
                                                           # 레코드 꼴에 닿는 gen.fields·gen.unit_lineage·gen.no_held_out·gen.single_model·gen.use_matches_scope 는 도구가 구현(post_out), compare.recompute 는 compare.post_report
                                                           # **이름 목록의 정본 = `pmodel_gen/scope.py`(stdlib 만)** — 계약 시험이 이 파일을 경로로 읽어 postcheck 이름 범위를 정함 〔GE29〕
# bound — 실행 틀·manifest 사본의 늦은 참조 〔판 4 — bound.py〕
F: Any; M: Any                      # 엔진 코드가 F.load_input·M.read_manifest 처럼 씀. 묶기 전에 쓰면 GenError("engine_unbound", …, "engine.bound")
def bind(*, frame: ModuleType, manifest: ModuleType) -> None
```

**판 3 — 위 표와 구현의 관계** 〔판 3〕:
- ~~`gencli`(`ToolContext`·`GenParamsBase`·`main`·`COMMON_PRECHECK`/`COMMON_POSTCHECK` 함수표)는 **아직 없다**~~ → 〔판 4〕 gc-6 에서 생겼다(위 표). 엔진 흐름에는 `GenTool.runtime_of(env, engine)`(도구 훅 — 안에서 `RunEnvMixin.runtime`)이 지은 `PackRuntime`(§E3.3)을 넘긴다(`gencli.py:686`).
- 열쇠 쪽 표지는 `keys.key_side_of(field, table)` — 도구 표(`params.py KEY_SIDE`) → 엔진 공통 표(`keys.COMMON_KEY_SIDE`) 순으로 찾고, 없으면 `param_invalid`(항목 `params.schema`)(`keys.py:61`).
- 칸 실행기 이름은 `run_pack_unit(rt, unit)`·`run_pack_probes(rt, units, outcomes)`(`packflow.py:941·1019`) — 위 `run_unit`·`run_units` 자리. 단위 병렬은 `flow.run_units(items, worker, concurrency=…)` 그대로.
- 등록표는 `Registry.resolve(pack)` 가 **`checks.yaml` 의 검사 이름을 스스로 더한다** — 묶음 `plugins:` 에 `check` 를 다시 적지 않는다(`registry.py` `resolve`, 「켠 검사 이름은 checks.yaml 이 정본」). 검증기는 `verify:` 이름으로 고른다(`Resolved.verifiers`).

### E2.4 엔진이 갖지 않는 것

- 생성기 고유 자료(판정 점검표·이유 코드 목록·꼴별 스키마·skill) — 지금 `gencore.py` 안의 `RJ_CHECKLIST_V1·V2`·`QJ_CHECKLIST_V1`·`RJ_REASONS_V1`·`QJ_REASONS_V1` ㉠ 은 각 묶음 `checklists/`·`schemas/` 로 나간다(§E9.4).
- 도구 실행 틀(`_frame.py`)·manifest 사본·`toolspec.py` — 도구가 **주입**한다. 엔진 정본은 이 둘을 import 할 수 없다(정본 자리에서 상대 import 대상이 없음). 〔판 4〕 주입 길 = `bound.bind(frame=…, manifest=…)`(도구 `gencore.py` 껍데기 123행이 부름 ㉠ — `output.bind` 도 같은 꼴) — 판 2 의 `ToolContext.frame`·`.manifest` 칸 자리.
- 검증기 정본(§E6) — 도구가 `Registry.add_verifiers` 로 주입한다.
- 정답 구간·오답 고르기(`qakit.py`) — 정본은 qagen 그대로. **`qakit.py` 는 등록표를 import 하지 않는다**(엔진 없는 도구에도 사본이 갈 수 있게) — 등록은 qagen `plugins.py` 가 qakit 함수를 감싸서 한다. derive 사본은 **아직 없다** ㉠(`tools/derive/src/` 에 `qakit.py` 없음 — 생성 공통 §G1 ③ 표의 「derive」 는 예정) 〔GE16〕.
- 가짜 응답의 내용(`fakeqa.py`) — 도구가 `ToolContext.fake_responder` 로 준다. 〔판 3〕 구현은 주입이 아니라 엔진 `fake.FakeEngine` 의 **하위 클래스**(qagen `fakeqa.QagenFakeEngine`)를 도구가 고른다(`tools/qagen/src/pmodel_qagen/cli.py:505`).

### E2.5 장부 재생 엔진 `replay` 〔GE2〕

판 1 은 이행 단계 1 확인을 「`reuse` 로 원격 호출 0」으로 적었으나 그대로는 성립하지 않는다 ㉠: ⓐ 시작 전 끝점 검사가 `/v1/models` 를 **장부 밖**에서 실제로 요청한다(rephrase `cli.py` `_endpoint_probes` 의 `engine.get_json("models")`, 438행) ⓑ `fake` 엔진은 서빙 이름이 `fake-model`(rephrase `cli.py` 663행)이라 `call_key`(서빙 이름 포함)가 기준 장부와 갈려 캐시가 하나도 맞지 않는다 ⓒ `tool.toml [engines]` 에 재생 엔진이 없다. 그래서 실행 엔진을 하나 더 둔다.

| 항목 | 정의 |
|---|---|
| 이름·자리 | 파라미터 `engine` 닫힌 목록에 `replay`(지금 `openai_http`·`fake` ㉠). `tool.toml [engines.replay] image = "pmodel/gen-agent"`. 구현은 `transport.ReplayEngine`(`transport.py:65` — 사본에 실림, 실행 기능) 〔판 3 — 이름〕 |
| 입력 | **`reuse`(기준 장부, 지금 소비 역할 이름 그대로 ㉠) 필수** — 없으면 precheck `replay.reuse_present` → `replay_needs_reuse` |
| 끝점 사실 | 기준 장부 `units.json` 의 `endpoint`(생성 역할)·`judge_model.endpoint`(판정 역할) ㉠ 를 그대로 돌려줌 — `/v1/models`·`/version` 요청 없음. 서빙 이름(`model.served_model`·`judge_model.served_model`)·최대 길이도 그 값이라 `call_key` 가 기준과 같고, `models_sha256` 도 기준 값을 그대로 적음. **env 의 끝점 표(`PMODEL_ENDPOINT`·`PMODEL_PAIRED_ENDPOINT`)는 읽지 않는다**(env 가 있어도 무시 — 재생이 실제 끝점 값에 끌리지 않게). 기준에 그 칸이 없으면 `replay_needs_reuse`(기준 장부 꼴이 옛 판) 〔GE30〕 |
| 건너뛰는 precheck | 호출 없는 끝점 검사 넷 `endpoint.declared`·`endpoint.key_present`·`endpoint.reachable`·`endpoint.model_matches`(교차 판정의 `endpoint.paired_*` 포함) — 엔진이 `openai_http` 가 아니면 그 검사는 해당 없음이고, 서빙 이름 대조는 기준 장부 값으로 이미 같다. 호출형 0번 검사(`endpoint.think_off`·`tool_calls`·`json_schema`·`fixed_prompt_tokens`)는 건너뛰지 **않고** 기준 장부의 `probe` 기록에서 나온다 〔GE30〕 |
| 네트워크 선언(spine) | 도구 `tool.toml [commands.generate] network = true` 는 **명령 단위**라 재생 run 에도 끝점 키 env 가 넘어간다. 재생 엔진이 그 env 를 읽지 않으므로 안전하지만, 엔진 단위로 network 를 끄는 선언은 spine 보강 몫이다(권고 — 이 문서가 바꾸지 않음). 연결 0 은 확인 스크립트가 하위 프로세스에 소켓 연결을 막아 시험한다 〔GE30〕 |
| 엔진 고르기 | 파라미터 `engine` 으로만 — **env(`PMODEL_REPHRASE_ENGINE`·`PMODEL_QAGEN_ENGINE`)로 엔진을 덮어쓰는 길을 없앤다**(재생 run 의 resolved_config·실제 엔진이 갈라질 수 없게). 시험은 파라미터 `engine = fake` 로 고른다 〔GE37〕 |
| 산출 처리 | **재생 산출은 승인하지 않는다.** 한 번 대조한 뒤 은퇴(별도 출력 루트에서 돌리거나, 정식 출력 루트에서는 별도 산출 이름 — `recipe.yaml` 의 `@gate_passed` 가 승인 대기 후보로 세지 않게). 기준은 **한 run 이 내는 두 산출 모두**다: 단위 장부(`…-units`)와 짝 산출(다르게쓰기 `documents`·문답 `records`) — 지금 기준: 다르게쓰기 `rephrase-pilot-units…/e948c598febc` + `rephrase-pilot…/e73261bd7a58`, 문답 `qagen-pilot-units…/3ca83ba5252c` + `qagen-pilot…/a8d7992581b5`(재감사 확인 ㉠) 〔GE39〕 |
| 끝점 0번 검사 호출 | 지금처럼 장부를 지나므로(칸 `probe`, `unit_id` null ㉠) `reuse` 에서 나옴 — 기준 장부 호출 기록에 그 줄이 있어야 함(구현 회차가 기준 장부에서 셈) |
| 전송 | `send` 는 **언제나** `replay_miss` 로 run 을 멈춤(끝 코드 = 도구 실패, 단위 상태 `gen_failed` 로 내리지 않음). 메시지에 `call_key`·칸·단위 id·차례 — 첫 차이를 바로 가리킴. 캐시가 맞으면 `send` 까지 오지 않음 |
| 기록 | 레코드 `gen.engine = {name: replay, version}` · `units.json` 에 `replayed_from: <기준 장부 content_id>` · measure `calls.sent = 0`(postcheck `replay.sent_zero` 실패 항목) |
| 네트워크 | 연결 0(GN-07 이 끝점 밖 연결 0 을 보는 것과 같은 시험으로 「연결 0」) |
| 실행 길 | 정식 길은 spine 명령(사람 지시 — 데이터 산출의 실행은 pmodel 명령으로만): 기준 장부의 resolved_config 를 다시 쓰고 `engine = replay`·`reuse = 기준 장부` 만 바꾼 run — 명령 꼴(`pmodel tool <도구> generate -c …` 에 무엇을 덧붙이나)은 spine.md `pmodel tool` 규칙에서 고른다(조율자 몫). **단계 1 의 동등성 확인(개발 시점 검증)은 도구 CLI 를 직접 부르는 확인 스크립트 `testing/replay_diff`** 가 한다 — 별도 샌드박스 출력 루트에만 쓰고 기준 장부는 읽기만 한다(재생 산출은 위 「산출 처리」대로 은퇴) 〔GE30〕 |

## E3. 칸(cell)

### E3.1 고정 순서 — 생성 공통 §G3 상태 기계를 칸으로 쓴 것(판 2 — 코드 순서대로 고침 〔GE7〕, 단계별 검사 〔GE11〕)

```
units ─(생성 전 제외)→ skipped{이유}
  → (span) → assign → context
  → generate: 단계(step)를 차례로 — 단계 s 마다
  │    ① 요청 짓기 → 후보 n 개(첫 바퀴 attempt 0 에서만, 후보 j ≥ 1 은 배정 글에 「#c{j}」) → clean → check(단계 s 의 검사)  — 후보마다 C1 을 모두 돌림
  │    ② select(n > 1): 순위 = (C1 탈락 검사 수 ↑, select 플러그인 점수 ↓, 후보 번호 ↑) — 통과 후보가 없어도 탈락이 가장 적은 후보를 고름
  │    ③ 고른 후보가 C1 탈락 → rewrite(c1: 고른 후보 글 + feedback 플러그인 글) ≤ R1 → clean → check
  │         ── 끝내 탈락 → check_failed{stage: c1(, step: s)}
  │    ④ 단계 s 결과 → 단계 s+1 프롬프트 자리
  → solve(켬일 때) → verify ── 불일치 → check_failed{stage: c2}
  → filter(켬일 때) ── 거름 → check_failed{stage: filter}
  → judge(C2) ── 탈락 → rewrite(c2: 대상 단계 = flow.rewrite.c2_step, 기본 마지막 단계) ≤ R2 → clean → check → (solve → verify → filter →) judge
  │         ── 끝내 탈락 → check_failed{stage: c2}
  → record → generated
(run 끝) probe — judge 를 통과한 단위 가운데 결정적 순서로 앞 n 개를 망쳐 같은 판정 칸으로 다시 판정(산출에 안 실림)
```

- **후보 여럿의 규약은 지금 코드 그대로**(rephrase `units.gen_nbest`, 1051~1079행 ㉠): 후보는 첫 바퀴에서만 n 개 동시에 만들고, 모두 C1 을 돌린 뒤 하나만 고르며, 그 하나만 고쳐 쓰기·판정으로 간다. 판 1 의 「C1 → 고쳐 쓰기 → select」 순서는 틀렸다. 후보 일부의 전송 실패는 건너뛰고 전부 실패면 단위 `gen_failed`. 고른 후보의 호출 열쇠가 앞, 나머지 후보 호출은 뒤에 이어 적어 비용·장부가 맞음(지금 그대로).
- **후보 번호와 시드**(지금 규약 그대로, rephrase `units.py` 913행 ㉠): 후보 0 은 배정 글 그대로(옛 1 후보 호출과 같은 바이트 → 캐시 재생), 후보 j ≥ 1 은 `CallCtx.assignment = "<배정>#c{j}"` — 시드 식(§G4.2)의 배정 칸에 들어가 시드가 갈린다. §E9.5 「같아야 하는 것」에 든다.
- **전송 결함**(재시도로 세지 않음) 〔판 3 — 동작 변화〕: 생성 칸(generate·rewrite — 후보 전부 실패 포함)은 `gen_failed{transport | http_4xx}`. **판정 칸·풀이 칸의 전송 결함은 단위 `check_failed{stage: c2, reasons: [c2.judge_incomplete]}`** 로 내려가고 run 을 세우지 않는다(`packflow.py:643`·`:759` — 옛 다르게쓰기는 판정 칸 예외가 run 전체로 올라갔고 문답은 이미 이 꼴이었음. 「데이터 실패는 파이프라인을 세우지 않는다」). 401·403 은 어느 칸이든 `endpoint_auth_failed` 로 run 중단, **연속 전송 실패 상한**(`abort_after_consecutive_failures` → `endpoint_unavailable`)은 칸을 가리지 않고 호출 장부가 세므로 그대로 유지된다(`ledger.py:137`). 재생 동등성에는 걸리지 않는다(기준 장부에 판정 전송 결함 0 — 재감사 ㉠). 생성 공통 §G3 의 대체 표시에 같은 문장을 더했다.
- 재시도 횟수 R1·R2 와 「단위당 생성 바퀴 상한」은 묶음 `flow.rewrite` 와 그것이 가리키는 파라미터(§E4.5)가 정하고, 엔진은 그 둘을 넘지 않게 지킨다. 엔진이 아는 재시도 갈래는 「C1 탈락 → 고쳐 쓰기」와 「판정 탈락 → 고쳐 쓰기」 둘뿐이다.
- **단계별 검사**(새 — SFT 질문 → 응답 같은 여러 단계 생성기): 단계마다 자기 검사 목록(`checks.yaml` 의 `steps:` — §E4.3)·자기 고쳐 쓰기 R1 을 갖는다. 단계가 하나인 묶음(이행하는 두 도구)은 지금 동작과 같다 〔GE11〕.
- `stage: filter`·`step` 은 새 생성기에만 생긴다 — `generation_units` 의 `stage` 닫힌 목록에 `filter` 를 더하고 `check_failed` 에 선택 칸 `step` 을 두는 **타입 사전 제안**(§E11 ③). 이행하는 두 도구는 쓰지 않는다.
- **호출 칸 이름**(`CallCtx.cell` — 시드 식에 들어감)은 **지금 값을 그대로**: `gen`(generate·rewrite 모두 — attempt 로 가름) · `judge` · `roundtrip`(qagen 의 solve) · `probe`. 새 이름은 둘만 더한다: 단계가 둘 이상인 묶음의 생성 칸 `gen.<단계 이름>`(단계마다 시드가 겹치지 않게 — 단계 하나면 `gen` 그대로) · 풀이 칸 `solve.<모델 이름>.<k>`(여러 모델은 Q-E11 뒤). 이름을 바꾸면 시드가 바뀌어 지난 장부 재생이 깨진다 〔GE11〕.

### E3.2 칸 표

| 칸 | 하는 일 | 모델 역할(§E3.6) | 묶음이 정하는 것 | 결과 꼴 | 탈락 이유(닫힌 꼴) |
|---|---|---|---|---|---|
| `generate` | 단위·배정·맥락으로 요청을 짓고 후보 n 개(첫 바퀴만)를 받음. `steps` 가 둘 이상이면 차례로, 앞 단계 결과가 뒤 단계 프롬프트 자리로 | `generator` | 단계별 skill 이어 붙이기·프롬프트·출력 스키마·최종 답 도구 이름·n(파라미터 이름) | `Draft{step, text|fields, raw_ref, finish_reason}` | `c1.form_parse`·`c1.truncated`·`c1.call_limit`(반복 칸) 〔GE1〕 |
| `check` | 정리 뒤 결정 검사(엔진 내장 `c1.*` + 묶음 `checks.yaml` 의 검사 중 파라미터가 켠 것 — 단계별) | 없음 | 검사 목록·별칭·적용 꼴·매개값의 파라미터 이름(모드는 파라미터 — §E4.3) 〔GE10〕 | `CheckReport{passed, failed[{check, detail, span}], recorded[…]}` | **검사 id 그대로** — 엔진 내장 `c1.refusal`·`c1.empty_form`·`c1.think_leak`·`c1.truncated`·`c1.form_parse` · 도구 검사 `rp.*`(다르게쓰기)·`qg.*`(문답) ㉠ 〔GE1〕 |
| `rewrite` | 지난 글 + 피드백 글(`feedback` 플러그인이 검사 실패·판정 점검 항목에서 지음)을 **새 요청**으로 — 대화 이어 붙이기 아님 | `generator` | 피드백 틀(프롬프트)·`feedback` 플러그인 이름·R1·R2 | `Draft`(attempt + 1, `feedback_sha256`) | 위와 같음 |
| `select` | n 후보 중 하나 — 순위 §E3.1 ② | 없음 | `select` 플러그인 이름 | 고른 후보 번호 | (고른 후보가 탈락이면 rewrite 로) |
| `solve` | 질문을 모델이 풀게 함: 모드(`with_source` 원문 보고 · `closed_book` 원문 없이) × 모델 × k(역할 모델 전부 × k 회 동시) | `judge`(qagen 왕복 — 지금 ㉠) 또는 `solver` | 모드·k(파라미터 자리 `flow.solve.k`)·풀이 스키마·최종 답 도구·역할 · 〔판 3〕 `prompt`(묶음 `prompts` 의 칸 이름, 기본 `solve` — `system` 틀이 있으면 그것, 없으면 그 칸의 `compose`)·`cell`(모델 하나 × k = 1 일 때만 쓰는 호출 칸 이름 — qagen `roundtrip`, 그 밖은 `solve.<모델>.<k>`)·`c2_key`(풀이 결과를 단위 줄 `c2.<키>` 에도 적음 — qagen `roundtrip`)·`answer_field`(기본 `answer`) | `SolveResult{model, k, answer, match, score, detail, call_keys}` 〔판 3〕 | — (판정은 verify). 전송 결함 → `c2.judge_incomplete` 〔판 3〕 |
| `verify` | 풀이 답 ↔ 코드 정답 대조 — 검증기 이름@판(§E6). 단위의 `expected`·`verify_args` 를 검증기 인수로 | 없음 | 검증기 이름(`verifier`)·인수(`args`)·〔판 3〕 탈락 이유 이름 `reason`(없으면 `v.<검증기>`) | `{match, score, detail}` | `flow.verify.reason`(qagen `c2.roundtrip_mismatch` — 옛 이름 그대로 ㉠) · 새 생성기 `v.<검증기>` |
| `filter` | 풀이 결과 묶음 → 남길지(정답률 구간·변별) | 없음 | `filter` 플러그인 이름 + 경계 값의 **파라미터 이름**(값은 config — §E4.5) 〔GE11〕 | `FilterResult{keep, pass_rate, reason}` | `f.<이유>` |
| `judge` | 점검표 구조 출력 판정 → 코드가 인용을 다시 대조(생성 공통 §G6.2 ④⑤ 그대로) | `judge` | 점검표·판정 스키마·판정 skill·이유 코드 목록·인용 재대조 켬 · 〔판 3〕 `record_fields`(판정 출력에서 **기록만** 하는 칸 — 판정 결과에 영향 없음, 불리언 값만 단위 줄 `c2.<칸>` 에 적음 — qagen `[ambiguous]`, `packflow.py:657`) | `JudgeOutcome`(`JudgeResult{outcome, items, reasons, quotes_ok, …}`) | `c2.<이유 코드>`·`c2.quote_missing`·`c2.no_quote`·`c2.parse`·`c2.judge_incomplete`(호출 상한 **및 판정 칸 전송 결함** 〔판 3〕)·`c2.verdict_fail` ㉠ |
| `record` | 단위 결과 → 산출 레코드(플러그인). 〔판 3〕 **생성 전 제외(`skipped`)를 뺀 모든 단위**(채택·`check_failed`·`gen_failed`)에서 불림 — 모든 단위의 단위 장부 부가 칸(`outcome.extra`)을 채우고, 채택분만 레코드를 돌려줌(`packflow.py:1005`) | 없음 | `record.yaml`·`record` 플러그인 | 레코드 dict 목록(탈락 단위는 빈 목록) | — |
| `probe` | 판정 감도: 통과분을 `breaker` 플러그인으로 망쳐 같은 판정 칸으로 | `judge` | 망침 플러그인·n(파라미터 이름) | measure `<도구>.judge_probe` | — |
| `tool_loop`(선택) | 위 모델 칸(`generate`·`rewrite`·`judge`·`solve`)의 **실행 방식**: LLM 도구를 붙인 반복. 기본 끔 | 그 칸의 역할 | 칸별 도구 이름·호출 상한 파라미터 이름·반복 구현 이름 | 그 칸의 결과 꼴 | `c1.call_limit`·`c2.judge_incomplete` |

### E3.3 칸 실행기 인터페이스

```python
@dataclass(frozen=True)
class UnitCtx: unit: Unit; assignment: Mapping[str, str]; context: Mapping[str, str]; attempt: int; step: str | None

class Cell(Protocol):
    kind: str                                   # 위 표의 이름
    async def run(self, rt: Runtime, uc: UnitCtx, state: UnitState) -> CellResult: ...

# 모델 칸은 아래 둘 가운데 하나로만 모델에 닿는다(둘 다 ledger 를 지남):
async def single(rt: Runtime, call: ModelCall, req: dict, ctx: CallCtx) -> CallResult        # 단일 호출 — 틀을 거치지 않음
async def looped(rt: Runtime, call: ModelCall, spec: LoopSpec, ctx: CallCtx) -> LoopResult     # rt.loop_runner.run(...)
```

- **판 3 — 구현 꼴**(`packflow.py:162·180·204`) 〔판 3〕: 칸은 클래스가 아니라 `packflow` 안 함수(`_gen_call`·`_c1`·`_nbest`·`_solve_and_verify`·`_judge_call`·`run_pack_probes`)이고, 모두 `PackRuntime`(묶음·풀린 `flow`/`loop`·등록 결과·파라미터·역할별 호출 장부 `role_ledgers`·역할별 `extra_body`·샘플링·`unit_key` 함수·`loop_runner`·`seed`·도구가 주는 실행 전체 자료 `shared`)과 단위 하나의 `PluginCtx`(`unit`·`axes`·`assignment`·`state: UnitState`)를 받는다. 역할 장부가 없을 때 `judge` 는 `generator` 를, `solver` 는 `judge` 를 쓴다(같은 모델 판정 = 옛 동작 — `PackRuntime.ledgers_of`). 시작 전 `validate_runtime` 이 묶음이 이 흐름이 아는 칸만 쓰는지·단계 이름 중복·후보 여럿이면 `select` 있음·`after_c1 = 1`·`verify`/`filter` 는 `solve` 와 함께·`loop` 도구 이름 등록을 본다(`pack_invalid`·`plugin_unknown`).
- 칸은 `UnitState`(그 단위의 지난 칸 결과)만 읽고 쓴다. 다른 단위·다른 단계의 상태를 바꾸지 않는다(D2-0048).
- 단일 호출이 기본이다. `looped` 는 묶음이 그 칸에 LLM 도구를 켰을 때만 쓰인다.
- 칸이 고르는 장부 통로는 §E3.6 칸 → 역할 표가 정한다(칸이 모델을 고르지 않음).

### E3.4 도구 반복 칸과 어댑터 자리

```python
# 〔판 3 — 구현 꼴(cells/tool_loop.py:38·60·236·249·261·283)〕
@dataclass
class LoopSpec:
    system: str; user: str
    tools: Sequence[ToolSpec]               # llm_tool 플러그인이 이 단위에 낸 도구(None 을 낸 도구는 빠짐) — 정의 바이트는 묶음 tools/<이름>.json
    final_schema: dict[str, Any]            # 최종 답 도구 스키마(묶음 스키마 파일의 깊은 복사) + final_name(RephraseOut·JudgeOut 등 ㉠)
    final_name: str
    call_limit: int                         # 파라미터(Q2-162 의 상한 값) — null 이면 precheck 거부(지금 동작)
    sampling: Mapping[str, Any]; extra_body: Mapping[str, Any]
    # 마지막 호출 최종 답 강제·글로만 답하면 한 번 강제(생성 공통 §G6.1 판 2.1)는 own 의 고정 동작 — 끄는 손잡이 없음
@dataclass
class AgentRun:                             # 설계 판 2 의 LoopResult 자리
    structured: dict | None; status: str    # ok | call_limit | no_structured
    n_calls: int; call_keys: list[str]; finish_reasons: list[str]; tool_uses: Counter; raws: list[dict]; …
class ToolLoopRunner:                       # Protocol 꼴 기반 클래스
    name: str                               # "own" | (나중) "pydantic_ai"
    version: str                            # unit_key.harness{kind, runner, version} 에 듦 — own 은 "own-1"
    async def run(self, spec: LoopSpec, ledger: CallLedger, ctx: CallCtx) -> AgentRun: ...   # 모델에는 ledger.call 로만 닿음
LOOP_RUNNERS: dict[str, Callable[[], ToolLoopRunner]] = {"own": OwnLoopRunner}   # 파라미터 loop_runner 의 닫힌 목록
def loop_runner_of(name: str | None) -> ToolLoopRunner   # null = own, 목록 밖 = GenError("param_invalid")(시작 전)
```

- 구현 `own`(기본): 모델 호출 → 도구 실행 → … → 최종 답 도구. 실험의 `run_tools_loop`(조사 P §2.5)를 옮기되 본문은 `spec.build` 로, 도구 결과는 `request.tool_turn` 으로. 도구 인수 검사(스키마 검사기)와 같은 차례 도구 여럿의 실행 순서(나온 순서)를 정한다.
- 반복 구현은 파라미터 `loop_runner`(닫힌 목록 `LOOP_RUNNERS`, 기본 `own` — 두 도구 `params.py` 는 `Literal["own"]`)로 고르며 이름·판이 `unit_key.harness{kind, runner, version}` 에 든다(§E7.3 — 열쇠 쪽 `request`). 목록 밖 구현을 고른 run 은 시작 전 거부(파라미터 스키마 `params.schema` 또는 `loop_runner_of` 의 `param_invalid`) 〔판 3〕.
- `pack.yaml loop` 의 열쇠는 흐름 칸 이름이 아니라 **호출 칸 이름**(`gen`·`judge`·`roundtrip`·`solve` — `pack.LOOP_CELLS`)이다. `loop.<칸>.on` 이 없으면 켬, `call_limit` 이 비면 시험용 옛 기본값(`gen` 3·`judge` 4 — 실제 run 은 precheck 가 null 을 막음)(`packflow.py:77`). 다만 풀이 칸은 지금 언제나 단일 호출이라 `loop.roundtrip`·`loop.solve` 는 선언 검사를 지나도 쓰이지 않는다(§E9.9 ③) 〔판 3〕.
- 틀이 들어오는 자리는 `cells/tool_loop_<이름>.py` 한 파일뿐이고, 그 파일만 생성 환경 잠금에 그 틀을 요구한다.

### E3.5 다른 틀(예: Pydantic AI)을 꽂는 조건과 동등성 확인(② 단계)

꽂는 **조건**(모두 만족해야 계약 판에 올림):
1. 도구 반복이 품질에 기여함이 **재어진** 생성기가 있다(조사 F §0 ②·⑤ — 지금 생성기 다섯에는 없음). D2-0470 ① 「도구 반복 생성기가 생기면 그 자리에서 다시 비교」.
2. **어댑터 꼴만**: 틀의 「사용자 정의 모델」 자리에 우리 `ModelCall` 을 넣는다. 틀 내장 OpenAI 모델·전송·재시도는 쓰지 않는다(조사 P §2.4 — 본문 0% 같음, 동작이 조용히 바뀜).
3. 틀의 출력 검증 재시도는 끈다(대화 이어 붙이기 재시도는 우리 attempt 규약과 뜻이 다름 — 조사 P §1.3). 쓰려면 attempt 규약을 바꾸는 사람 결정이 먼저.
4. 모델에게 가는 글(검증 오류·출력 지시)이 모두 우리 한국어 글이다 — 틀이 덧붙이는 영어 지시·영어 오류를 어댑터가 막음.
5. 스키마를 틀이 다시 짓지 않는다(깊은 복사로 넘김 — 조사 P §2.5 ②).
6. 잠금 파일·2주 규칙, 틀 판을 올릴 때마다 아래 동등성 확인을 다시 함.

**동등성 확인**(원격 호출 0 — `replay` 엔진):
- 자료: 같은 묶음 판·같은 검사기 판으로 만든 지난 파일럿 단위 장부의 호출 기록.
- 도구: `pmodel_gen.testing.chains`(개발 전용 — 사본에 안 실림) — `build_chains(records, cell)`(단위·attempt·칸으로 사슬 묶기) · 응답 신탁(그 차례의 기록된 원응답을 돌려줌) · 도구 신탁(다음 차례 요청의 도구 메시지에서 기록된 도구 결과를 돌려줌) · `compare_chain(runner, chain) → ChainDiff{first_turn, field, ours, recorded}`.
- 통과 기준: 모든 사슬에서 **새 구현이 낸 요청의 `call_key` = 기록의 `call_key`**, 사슬 차례 수 같음, 결과 상태 같음 — `own` 과 새 구현 둘 다 100%. 실패하면 `ChainDiff` 의 첫 차이 차례를 고친다.
- 그 뒤에야 도구 반복 칸에서만 새 구현과 `own` 을 짝 비교(같은 조각, 유효 채택률·감사 결함률·토큰 — ③ 단계)한다.

### E3.6 모델 역할 — 칸이 어느 모델로 가나, 그리고 「한 run = 한 모델」의 지금 뜻 〔GE11〕

**지금 사실 ㉠**:
- spine 은 펼친 모델 run 에 끝점 env 둘을 넘긴다 — `PMODEL_ENDPOINT`(그 run 의 모델)·`PMODEL_PAIRED_ENDPOINT`(파라미터 `paired_models` 가 가리키는 짝 — 교차 판정) (`pmodel_core/runner.py` 222~228행, `config.py` 53~54행). 도구는 `gencore.endpoint_from_env` 로 둘을 읽는다(284행).
- 그래서 지금 한 run 안 모델은 **생성 모델 하나 + 판정 모델 하나까지** 둘이다(교차 판정 — D2-0453 ②, 다르게쓰기 D2-0456·문답 D2-0459 모두 Qwen 생성 + gpt-oss 판정 ㉡). 기준 장부 둘도 이 꼴이다 ㉠(`units.json` `model` = qwen3-5-122b-a10b, `judge_model` = gpt-oss-120b).
- postcheck: `gen.single_model`(산출 안 생성 모델 하나 — types.toml `requires` 두 곳이 요구, 근거 D2-0442 ㉠) · `calls.single_model`(호출 모델 ∈ {서빙 모델, 판정 모델} — 이름은 「single」 이나 지금 뜻은 「허용 집합 밖 없음」 ㉠, rephrase `checks.py` 763행) · `calls.paired_routing`(판정·왕복·망침 칸 = 판정 모델, 나머지 = 생성 모델 ㉠) · `reuse.same_model`(재사용 장부의 모델 = 이 run 모델).

**D2-0442 와 지금 규칙의 관계**: D2-0442 ① 「생성·검증의 모든 칸이 그 실행에 정한 한 모델 — 섞지 않음」 가운데 **판정 칸의 모델**은 D2-0453 ② 가 교차 판정으로 대체했다(장부 문구 「D2-0442 「한 모델로 생성·검증」 대체」 ㉡). 그래서 지금 살아 있는 규칙은 셋이다: ⓐ 산출의 **생성 모델은 하나**(D2-0442 ① 의 생성 쪽 — `gen.single_model`) ⓑ **칸마다 모델이 하나로 정해지고 섞이지 않음**(D2-0442 ① 「섞지 말고」 — `calls.paired_routing`) ⓒ 판정 칸은 짝 모델(D2-0453 ②). 생성 공통 §G6.3 의 「한 run = 한 모델」은 이 셋으로 읽는다(그 절 판 2.5 괄호가 이미 「호출 기록의 모델이 둘」이라 적음 ㉡).

**엔진 기능(예외 결정과 무관하게 판 2 에서 정의)**:

| 기능 | 정의 |
|---|---|
| 역할 닫힌 목록 | `generator`(generate·rewrite) · `judge`(judge·probe, qagen 왕복 solve) · `solver`(새 생성기의 solve). 칸 → 역할 표는 **엔진 고정**, 묶음은 solve 칸의 역할(`judge` 또는 `solver`)만 고름 |
| 여러 끝점 | `endpoint.roles_from_env` — 역할마다 `RoleModel` 목록. env 는 지금 둘을 그대로 읽고(`generator` ← `PMODEL_ENDPOINT`, `judge` ← `PMODEL_PAIRED_ENDPOINT` 없으면 `generator`), spine 이 `PMODEL_ENDPOINTS`(이름 → 끝점 표 JSON)를 넘기면 그것을 씀(Q-E8 — spine 안건) |
| 장부 | 역할 모델마다 `CallLedger` 하나(서빙 이름이 다르므로), 기록 샤드는 하나 |
| 역할별 상한 | `ROLE_LIMITS = {generator: 1, judge: 1, solver: None}`(`endpoint.py:146`) — 넘으면 `role_model_not_allowed`. **generator·judge 상한 1 은 지금 규칙 ⓐⓒ 그대로**, **solver 는 상한 없음**(D2-0473 ① — Q-E11 (가) 채택) 〔판 3〕. 지금 두 도구는 `units.runtime_of` 가 흐름을 짓기 직전에 `check_role_limits` 를 부른다(`tools/rephrase/src/pmodel_rephrase/units.py:338` — 항목 이름 `endpoint.roles`, 이 이름은 `tool.toml [precheck] items` 에 없음 → §E9.9 ②) |
| postcheck 일반화 | `calls.paired_routing` 을 「칸 → 역할 → 그 역할 모델 집합」 대조 하나로 구현(이름은 그대로 — 측정·오류 이름 호환), `calls.single_model` 은 「호출 모델 ∈ 역할 표 모델 전체」, `reuse.same_model` 은 「재사용 장부의 역할 표 ⊆ 이 run 역할 표(같은 역할에 같은 모델)」. `gen.single_model` 은 바꾸지 않음(ⓐ) |
| 풀이 칸 이름 | `solve.<모델 이름>.<k>` — 여러 모델이어도 시드가 겹치지 않음 |
| 레코드 | 풀이 결과는 단위 장부 `solve[{model, k, answer, verdict}]` 로 — 산출 레코드의 `generator` 는 그대로 하나 |

**사람 결정 — Q-E11 닫힘(D2-0473 ①, 「추천대로」 — (가) 채택)** 〔판 3〕: 풀이 칸(`solver` 역할)만 한 run 안에서 여러 모델을 허용한다(D2-0442 의 예외). 생성·판정 칸은 지금 규칙 그대로. 엔진 쪽은 `ROLE_LIMITS.solver = None`·`packflow` 의 풀이 칸(역할 모델 전부 × k)·`filter` 칸까지 구현됨(가짜 RL 류 묶음 — 2모델 × k = 2 + verify + filter — 를 엔진 수정 없이 돌리는 시험, 커밋 `0f61be3`). 남은 것은 spine 이 풀이 모델 목록 끝점을 넘기는 길(Q-E8 (가))과 RL·평가 생성기 계약 회차. 아래 (가)·(나) 는 결정 전 문안(이력).
- **(가) 예외 채택**: `ROLE_LIMITS.solver = None`(상한은 config 모델 목록 길이), spine 이 `PMODEL_ENDPOINTS` 로 풀이 모델 목록을 넘김(Q-E8 (가)), 거름(`filter`)이 한 단위 안 여러 모델 결과를 한 곳에서 셈 → RL·평가 생성기가 「엔진 변경 0」 범위에 듦(§E4.6). types.toml 의 `gen.single_model` 요구는 그대로(생성 모델은 여전히 하나).
- **(나) 미채택**: `ROLE_LIMITS.solver = 1` 이고 solver 를 따로 두지 않음(solve 칸 = `judge` 역할 — 지금 qagen 왕복과 같은 꼴). 정답률 거름처럼 여러 모델 결과가 필요한 생성기는 모델마다 run 을 나누고 뒤 단계가 합쳐야 함 → RL·평가 생성기는 「엔진 변경 0」 주장에서 빠짐(§E4.6 을 낮춤).

## E4. 생성기 묶음(generator pack)

### E4.1 폴더

자리는 그 생성기 도구 폴더의 `pack/`(도구 하나 = 묶음 하나). 도구 `tool.toml [source].include` 에 `tools/<도구>/pack` 을 넣어 묶음을 고치면 실행 열쇠가 바뀌게 한다(지금 `tools/<도구>/skills` 를 넣는 것과 같은 이유 — 생성 공통 §G6.5).

```
tools/<도구>/pack/
  pack.yaml                    # 묶음 선언(§E4.2)
  skills/<skill 이름>/SKILL.md # Agent Skills 꼴 — YAML 머리 name·description·metadata.version(정수), 본문 = 지시
  prompts/<칸>.user.txt        # 사용자 메시지 틀({자리} 채움) · 필요하면 <칸>.system.txt
  schemas/<이름>.schema.json   # 출력 스키마 정본(D2-0470 ⑤) — 요청 본문에 그대로 실림
  tools/<도구 이름>.json        # LLM 도구 정의 {name, description, parameters} — 함수는 코드 플러그인(llm_tool)
  forms.yaml                   # 꼴 목록(문답 계열) — 꼴 → 스키마·skill 축 값·점검표 항목(요청 쪽만 — 레코드 매핑은 record.yaml) 〔GE21〕
  checklists/<이름>.yaml        # 판정 점검표 — 항목 id·질문(쉬운 한국어)·해당 꼴·어기면 fail 여부 · 이유 코드 닫힌 목록
  checks.yaml                  # 결정 검사 목록 — 이름·별칭·적용 꼴·단계·매개값 파라미터 이름(모드 없음) 〔GE10〕
  record.yaml                  # 레코드 꼴 — kind + 칸 매핑 + 꼴별 매핑
```

- skill 폴더 이름은 **지금 이름 그대로**(`rp-base`·`rp-src-law`·`qj-form-mcq4` …) 둔다. 이름을 바꾸면 `name` 이 든 열쇠가 바뀌므로, 자리만 옮기고 판·sha256 을 잇는다(조사 P §3.3 지도). 이어 붙이기는 이름 틀(`rp-src-{stratum}`)로 적는다.
- 데이터 묶음에 코드는 없다. 조건 분기가 필요하면 플러그인 코드로 간다(§E1 ④).

### E4.2 `pack.yaml` 선언 꼴 `pack-1`

```yaml
schema: pack-1                    # 선언 꼴 판 — 엔진이 아는 판만 읽음(모르면 pack_invalid)
id: cpt-rephrase                  # 묶음 id — 도구 안에서 하나, 레코드·장부에 실림
version: "2.13"                   # 묶음 판(사람이 부르던 「생성 판」 이름을 이음 — §E7.5). 요청 쪽 파일이 바뀌면 올림(§E4.4)
purpose: cpt                      # cpt | sft | rl | bench — 엔진 어휘(「열림」 상수 없음 — 아래)
output: {type: synthetic_text_jsonl, role: pieces}       # types.toml 타입 · tool.toml produces 역할과 같아야 함(precheck pack.output_matches)
engine: {min: gc-5}               # 이 묶음을 읽는 데 필요한 최소 엔진 판 — 사본 판 < min 이면 pack_invalid(pack.py:270·303). 검사 쪽 지문에만 듦(묶음 판을 올리지 않아도 됨) 〔판 3〕
extracted_from: {tool: rephrase, content_id: "<기준 장부 content_id>", calls: <뽑은 호출 수>}   # 이행 때 스키마·도구 정의를 뽑은 장부(기록 쪽) 〔GE26〕
plugins:                          # (가) 코드 플러그인 이름 — kind → 이름 목록. 등록표에 없으면 시작 전 거부(plugin_unknown)
  units: [rp.units]
  assign: [rp.assign]
  context: [rp.preserve_list, rp.neighbors, rp.law_names]
  feedback: [rp.c1_feedback, rp.c2_feedback]                 # 〔GE6〕
  select: [rp.most_diverse]
  breaker: [rp.break_fact]
  record: [rp.cpt_piece]
  llm_tool: [read_neighbor, check_draft, law_full_name, read_source, verify_quote]   # 등록만 — 켜는 곳은 loop
compose:                          # skill 이어 붙이기 — {축} = assign 플러그인이 낸 값, 끝의 ? = 그 skill 이 없으면 건너뜀
  gen:   [rp-base, "rp-src-{stratum}", "{style_skill}"]          # 〔판 3〕 축 값이 skill 이름 전체일 수 있음(지금 묶음 ㉠)
  judge: [rj-base, "rj-src-{stratum}?", "{law_verbatim_skill}?"]  # ? = 그 skill 이 없거나 축 값이 비면 건너뜀
prompts:                          # 칸 → {id(사람이 읽는 판 이름 — 지금 rp-6·rj-8), user, system?}
  gen:   {id: rp-6, user: prompts/gen.user.txt}
  judge: {id: rj-8, user: prompts/judge.user.txt}
flow:                             # 칸 켬/끔·이름·파라미터 참조 — 순서는 엔진이 고정(§E3.1). 없는 칸 = 끔
  generate:
    steps: [{name: text, schema: schemas/rephrase.schema.json, final_tool: RephraseOut}]
    n: {param: n_candidates}                 # 사람 값이 있는 자리는 숫자 대신 파라미터 이름 〔GE10〕
  check:   {bundle: checks.yaml}
  rewrite: {after_c1: 1, after_c2: {param: c2_retry}}       # after_c1 = 1 은 결정(D2-0441 ④ 재시도 한 번)이라 계약 상수
  select:  {plugin: rp.most_diverse}
  judge:   {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true}
  probe:   {breaker: rp.break_fact, n: {param: judge_probes}}
loop:                             # (나) LLM 도구 반복 — 칸 → 설정. 이 열쇠가 없으면 그 칸은 단일 호출(엔진 기본 = 끔)
  gen:   {on: {param: harness}, tools: [read_neighbor, check_draft, law_full_name], call_limit: {param: agent_max_model_calls}}
  judge: {tools: [read_source, read_neighbor, verify_quote], call_limit: {param: judge_max_model_calls}}
forms: forms.yaml                 # 선택(문답 계열)
record: record.yaml
```

- 판 1 의 `overrides` 표(「파라미터 → 묶음 경로」 + 묶음 안 숫자 기본값)는 **지웠다**. 묶음 안 숫자(예시 `n: 1`·`after_c2: 0`·`probe n: 0`)가 config 값(`rephrase.n_candidates`·`synth.generation.c2_retry`·`synth.generation.judge_probes` ㉡)과 달라 사실상 두 번째 기본값 파일이 되었기 때문이다(같은 키는 한 곳 — D2-0282 ⑤·D2-0285 ①) 〔GE10〕. 이제 **파라미터가 있는 값은 묶음에 파라미터 이름만** 있고, 값은 언제나 config → spine → 파라미터에서 온다.
- **판 3 — 구현이 더한 선언 키**(두 묶음과 `packflow.py` ㉠ — 모두 요청 쪽 선언 `flow` 안이라 `request_digest` 에 든다. 이 키를 더하면서 요청 바이트는 그대로였으므로 문답 묶음 판만 3.4 → 3.5 로 올림) 〔판 3〕:

  | 키 | 뜻 | 없을 때 | 쓰는 묶음 ㉠ | 근거 |
  |---|---|---|---|---|
  | `flow.solve.prompt` | 풀이 칸이 쓸 `prompts` 의 칸 이름(그 칸에 `system` 틀이 있으면 그것, 없으면 그 칸의 `compose` 로 시스템 글) | `solve` | `cpt-qa`: `roundtrip` | `packflow.py:677` |
  | `flow.solve.cell` | 호출 칸 이름(시드 식에 듦) — **모델 하나 × k = 1 일 때만** 씀 | `solve.<모델>.<k>` | `roundtrip`(지금 이름 — 바꾸면 시드가 바뀌어 재생이 깨짐) | `packflow.py:685` |
  | `flow.solve.c2_key` | 풀이 결과 `{answer, match, call_keys}`(전송 결함이면 `transport: true`)를 단위 줄 `c2.<키>` 에도 적음(결과가 하나일 때) | 안 적음 | `roundtrip` | `packflow.py:760·770` |
  | `flow.solve.answer_field` | 풀이 스키마에서 답 칸 | `answer` | (기본) | `packflow.py` `_solve_one` |
  | `flow.verify.reason` | 검증 불일치 탈락 이유 이름 | `v.<검증기>` | `c2.roundtrip_mismatch`(옛 이름) | `packflow.py:784` |
  | `flow.judge.record_fields` | 판정 출력에서 **기록만** 할 칸 목록(판정 결과에 영향 없음, 불리언만 단위 줄 `c2` 에) | 없음 | `[ambiguous]`(D2-0464) | `packflow.py:657` |
  | `flow.rewrite.c1_feedback` · `flow.rewrite.c2_feedback` | C1 탈락·판정 탈락 고쳐 쓰기의 `feedback` 플러그인 이름 | **c1 = `plugins.feedback` 의 첫째, c2 = 둘째**(c2 고쳐 쓰기가 켜졌는데 둘째가 없으면 `pack_invalid`) | (기본 — `cpt-rephrase` 는 `[rp.c1_feedback, rp.c2_feedback]` 순서, `cpt-qa` 는 c1 하나) | `packflow.py:881·887` |
  | `flow.generate.steps[].text_field` | 구조 출력에서 글을 꺼낼 칸 | 스키마의 문자열 속성이 **하나뿐**이면 그 속성, 아니면 `text` | (기본 — `text`·`question`·`statement`) | `packflow.py:406` |
  | `forms`(최상위, 선택) | 꼴 목록 파일 — 단위의 배정 축 `form` 이 그 꼴이면 그 꼴의 `schema`·`final_tool` 로 바꿈(글 칸은 위 추정 규칙) | 단계 선언 그대로 | `cpt-qa`: 참거짓 꼴 → `StatementOut` | `packflow.py:396` |
  | `engine.min` | 이 묶음을 읽는 최소 엔진 판(`gc-<정수>` 비교) | 필수 | `gc-5` | `pack.py:270·303` |

  - 파라미터 참조 자리(값을 직접 적으면 거부)는 `flow.generate.n`·`flow.rewrite.after_c2`·`flow.probe.n`·**`flow.solve.k`**(새)·`loop.<칸>.on`·`loop.<칸>.call_limit` 이다(`pack.PARAM_SLOTS`, `pack.py:218`) 〔판 3〕.
  - `flow.generate.n` 이 없으면 1(후보 하나), `loop.<칸>.on` 이 없으면 켬(`cpt-*` 의 `loop.judge` 는 늘 켬 — 지금 동작) 〔판 3〕.
- **용도 「열림」 상수 없음**: 지금 `gencore.PURPOSES_OPEN = ("cpt",)` ㉠ 은 새 용도를 열 때 엔진을 고치게 한다(「엔진 변경 0」과 충돌). 판 2 는 엔진이 용도 **어휘**(`PURPOSES`)만 알고, 그 용도가 허용되는지는 **도구 계약**이 정한다 — 묶음 `purpose` ∈ 어휘 ∧ `output` 이 `tool.toml produces` 와 같음(`pack.output_matches`). 오류 `purpose_not_open` 은 계약 판 2 에서 지움 〔GE11〕.

선언 검사(`load_pack` — 실패는 `pack_invalid`, precheck 항목 `pack.valid`):

| 검사 | 내용 |
|---|---|
| 꼴 | `schema` 를 엔진이 앎 · 필수 키(`schema`·`id`·`version`·`purpose`·`output`·`engine`·`plugins`·`compose`·`prompts`·`flow`·`record`) · 모르는 최상위 키 거부 |
| 파일 | 선언이 가리키는 모든 파일이 묶음 안에 있음, 묶음 밖 경로(`..`·절대 경로) 거부, 묶음 안에 선언이 안 가리키는 파일이 있으면 거부(지문에 몰래 드는 파일 없게) |
| skill | 머리 `name` = 폴더 이름, `metadata.version` 정수, `compose` 틀이 나올 수 있는 모든 축 값에서 필수 skill 이 있음(축 값 목록은 `assign` 플러그인이 냄) |
| 스키마 | JSON 으로 읽힘, 엔진 검사기가 아는 키워드만, 최상위 `type: object`·`additionalProperties: false` |
| 칸 | `flow` 칸 이름 ∈ §E3.2, `loop` 의 칸 ∈ 호출 칸 이름(`gen`·`judge`·`roundtrip`·`solve` 〔판 3〕), `loop.*.tools` ⊆ `plugins.llm_tool`, solve 칸 역할 ∈ {`judge`, `solver`} |
| 파라미터 참조 | `{param: <이름>}` 의 이름이 `GenParamsBase` 또는 도구 파라미터에 있음 · 참조 자리와 파라미터 꼴의 짝이 §E4.5 변환표 안 〔GE27〕 · **파라미터가 있는 자리에 숫자·불리언을 직접 적으면 거부**(시험 `test_pack_no_param_values` — 판 1 `test_pack_no_config_keys` 가 키 이름만 비교하던 구멍을 막음) 〔GE10〕 |

### E4.3 나머지 묶음 파일의 꼴

- **`forms.yaml`**(문답 계열): `forms: [{id: mcq4, schema: schemas/mcq4.schema.json, final_tool: QuestionOut, axes: {form: mcq4}, checklist_items: [...]}]`. 꼴 id 는 지금 qagen 꼴 이름(`span_question`·`truefalse`·`mcq4`·`value_question`·`list_question`·`reverse_question`·`application`) 그대로. 레코드 매핑은 여기 두지 않고 `record.yaml forms:` 로 — 그래서 이 파일 전체가 요청 쪽 지문이다 〔GE21〕.
- **`checklists/<이름>.yaml`**: `{id, version, reasons: [이유 코드…], items: [{id, ask, forms?: [...], fail_if_false: true}]}` — 지금 `RJ_CHECKLIST_V2`·`QJ_CHECKLIST_V1`·`RJ_REASONS_V1`·`QJ_REASONS_V1` 의 글을 바이트 그대로 옮긴다(판정 사용자 메시지가 같아야 재생이 됨).
- **`checks.yaml`** 〔GE1·GE10·GE18〕:
  ```yaml
  checks:                                   # 목록(카탈로그) — 이름 = 지금 검사 id 그대로
    - {name: rp.numbers,  forms: null, step: text, args: {boundary_terms: {param: boundary_terms}}}
    - {name: rp.hedges,   step: text}
    - {name: rp.diversity, step: text, args: {floor: {param: diversity_floor}, jaccard_max: {param: jaccard_max}}}
  aliases: {numbers: rp.numbers, proviso: rp.conditions, truncation: rp.fluency, joined_words: rp.fluency, qualifiers: rp.hedges, boundary_pairs: rp.numbers}
  modes_from: {fail: fact_checks}           # 모드는 파라미터(config 이름 목록)가 정함 — 묶음엔 모드 값이 없음
  ```
  - **이름은 지금 검사 id 그대로**(`rp.*`·`qg.*`·엔진 내장 `c1.*` ㉠). 판 1 의 `fact.*`·`qa.*`·`gen.*` 새 이름은 기준 장부의 탈락 이유 이름과 달라 「탈락 이유가 같아야 함」(§E9.5)을 깨므로 쓰지 않는다. 이름 바꾸기는 하려면 **별도 회차**(옛 이름 → 새 이름 대응표 · 계약 판 올림 · measure 키·비교표·감사 시트 이주 · §E9.5 차이 목록에 그 칸)로 〔GE1〕.
  - **모드(fail / record)는 사람 결정 값**(D2-0469 ①②③ 등 — 「기록만」 결정)이므로 묶음에 두지 않는다. `modes_from` 은 모드 → 파라미터 이름표: 지금 config 는 「켤(fail) 검사 이름 목록」 하나 ㉡(`rephrase.fact_checks`·`synth.fact_checks`)와 일부 개별 모드 파라미터(`rephrase.diversity_mode: record` ㉡)를 가진다. 그대로 읽되, 개별 모드 파라미터가 늘어나면 「기록만 목록」 파라미터 하나로 모으는 것을 config 회차에 제안한다(§E10 Q-E12 ③) 〔GE10〕. 검사 **안의 하위 규칙** 「기록만」(예: D2-0469 ② 기대 어체)은 결정된 규칙의 구현이므로 플러그인 코드·판에 둔다.
  - 판 1 의 `config_key: fact_checks`(config 키 이름을 묶음에 적음)는 지웠다 — 묶음은 config 키를 모르고 **파라미터 이름**만 안다(config 키 → 파라미터는 레시피의 `params_from_config` 몫) 〔GE18〕.
  - 엔진 내장 C1 항목(`c1.refusal`·`c1.empty_form`·`c1.think_leak`·`c1.truncated`·`c1.form_parse`)은 언제나 켜짐이라 적지 않는다 〔GE1〕.
  - `step` 은 단계별 검사(§E3.1) — 단계가 하나인 묶음은 생략 가능.
  - **판 3 — 구현이 더한 검사 항목 키**(`packflow.py:335~357`·`:512~`) 〔판 3〕: ⓐ `always: true` — 파라미터와 무관하게 언제나 탈락 검사(모드 결정이 이미 「언제나 탈락」인 검사 — 다르게쓰기 `rp.no_new_entities` 등, 문답은 전부). 그 밖은 `modes_from.fail` 이 가리키는 파라미터(이름 목록, `aliases` 풀이 뒤)에 든 것만 탈락, 나머지는 「기록만」(단위 장부 c1 표에 `skip`, 판정 요약에 알림). `modes_from` 이 없으면 전부 탈락. ⓑ `table_when_enabled: true` — 그 검사를 **켠 run 에서만** 돌리고 c1 표에 올림(끄면 돌리지도 않음 — 옛 c1 표 모양 그대로, 다르게쓰기 `rp.diversity`). ⓒ 목록 순서 = c1 표·탈락 이유가 쌓이는 순서(기준 장부와 같게 맞춤). ⓓ 묶음 검사 이름이 엔진 내장 항목과 같을 수 있다 — 문답 `c1.form_parse`(빈칸 표시·참거짓 진술 꼴)는 목록 맨 앞의 묶음 검사이고, 내장 항목(구조 출력 해석 실패)과 같은 이름으로 같은 칸에 적힌다(지금 검사 id 그대로 — GE1). ⓔ 내장 항목(`c1.form_parse`·`c1.refusal`·`c1.empty_form`·`c1.call_limit`·`c1.truncated`)이 하나라도 걸린 글에는 묶음 검사를 돌리지 않는다(생각 샘 `c1.think_leak` 만 예외 — 지금 두 도구와 같은 규칙).
  - 검사 `args` 의 `{param: 이름}` 은 실행 때 파라미터 값으로 바뀐다(`_enabled_checks`). 이 자리의 이름 존재 검사는 지금 `load_pack` 이 하지 않는다(§E9.9 ④) 〔판 3〕.
- **`record.yaml`**: `{kind: cpt_text | cpt_qa | sft_chat | rl_task | bench_item, plugin: <record 플러그인 이름>, fields: {...}, forms: {<꼴 id>: {...}}}` — 레코드 꼴의 정본은 types.toml 이고, 이 파일은 그 타입을 어느 플러그인이 짓는지와 칸·꼴 매핑만 적는다(타입 꼴을 복제하지 않음).
- **`tools/<이름>.json`**: `{name, description, parameters}`. 이행 때는 지난 장부의 요청에 실린 정의를 그대로 뽑아 만든다(손으로 다시 쓰지 않음 — §E9.5).
- **`schemas/<이름>.schema.json`**: 같은 이유로 이행 때 지난 장부의 요청(`tools[].function.parameters`·`response_format.json_schema.schema`)에서 뽑는다.

### E4.4 지문 — 무엇이 어느 열쇠에 드나(판 2 — 경계를 「요청을 짓는 길」로 〔GE5〕)

**경계 규칙**: 요청 본문의 어느 바이트든 바꿀 수 있는 것은 모두 **요청 쪽**이다 — 첫 요청뿐 아니라 고쳐 쓰기 요청, 도구 반복의 도구 결과 차례, 판정·풀이 요청까지. 검사 쪽은 「마지막 요청이 나간 뒤 판정·기록만 바꾸는 것」이다. 판 1 의 경계는 세 곳에서 샜다 ㉠: ① LLM 도구 `check_draft` 가 검사 결과를 대화에 넣는다(rephrase `units.py` 의 `check_draft_tool`) ② 보존 목록 등 맥락이 켠 검사 설정에 기댄다(`user_prompt` 가 `rp.hedges` 를 켰을 때만 `qualifier_lines` 를 넣음 — 913행 앞 ㉠, 그래서 지금 코드가 `checks_rev` 를 열쇠에 넣음 — 833행 ㉠) ③ 플러그인 지문이 모듈 파일 하나만 셌다(`rpcheck`·`sentcheck`·`diversity`·`qakit`·`factcheck` 를 import 해 쓰는 플러그인의 변경이 안 잡힘).

| 갈래 | 무엇 | 지문 | 들어가는 곳 |
|---|---|---|---|
| **요청 쪽** | 묶음: `pack.yaml` 의 `schema`·`id`·`purpose`·`compose`·`prompts`·`flow`·`loop` · `skills/`·`prompts/`·`schemas/`·`tools/`·`forms.yaml`·`checklists/` · **요청 쪽 플러그인**(`units`·`span`·`assign`·`context`·`feedback`·`llm_tool`)의 import 닫힘 지문 · **요청 쪽 파라미터 값**(§E7.3 표) · 엔진 사본 tree_digest | `request_digest`(묶음) + `unit_key`(전체 — §E7.3) | `unit_key` · 레코드 `gen.pack` · `units.json` 머리 |
| **검사·기록 쪽** | `pack.yaml` 의 `plugins`·`output`·`engine`·`record`·`extracted_from` · `checks.yaml` · `record.yaml` · 검사 쪽 플러그인(`check`·`select`·`verify`·`filter`·`breaker`·`record`) 닫힘 지문 · 검사 쪽 파라미터 값 · 검증기 · 엔진 tree_digest | `check_digest`(묶음) + `checker_version`(전체) | `checker_version`(§E7.3) · `units.json` 머리 |
| 묶음 전체 | `pack/` 폴더 | 도구 소스 지문 | 실행 열쇠(spine run_key — `[source].include`) · 도구 derivation_key `source_digest`(§E7.3) |

- **검사 결과가 요청으로 흘러드는 길은 셋뿐이고 각각 잡힌다**: 피드백 글(`feedback_sha256` — 생성 공통 §G4.1 예외 그대로) · 고른 후보 글과 도구 반복의 도구 결과(그 다음 요청의 `call_key`) · 검사 코드를 import 하는 요청 쪽 플러그인(`check_draft` 같은 `llm_tool`, 켠 검사에 따라 맥락을 바꾸는 `context` — import 닫힘 지문과 `reads_params` 로 `unit_key` 에). 그래서 「단위 시도의 정체 = (`unit_key`, `checker_version`)」 두 값이 같으면 같은 입력에서 같은 요청 본문이 나온다(② 단계 ⓐ).
- **`checks.yaml` 이 요청 쪽이 되는 경우**: 판 2 묶음에서 `checks.yaml` 을 읽는 요청 쪽 플러그인(예: 맥락이 켠 검사 목록을 봄)은 `reads_params` 에 `fact_checks` 를 적고 `checks.yaml` 바이트를 자기 닫힘 지문에 더한다 — 그 플러그인이 있는 묶음에서는 `checks.yaml` 이 사실상 요청 쪽이 된다(보수 쪽으로 넉넉히).
- **`version`(묶음 판)**: 요청 쪽 묶음 지문이 직전 승인 산출의 같은 묶음과 다른데 `version` 이 같으면 precheck `pack.version_bumped` 가 거부한다(지금 `skills.version_bumped` 와 같은 규칙을 묶음 단위로 — skill 단위 규칙도 그대로 둠). 검사 쪽만 바뀐 것은 판을 올리지 않아도 된다(`checker_version` 이 가름).
- 지문 계산은 엔진 `pack.load_pack`·`registry` 한 곳에서만 한다(도구가 따로 셈하지 않음).

### E4.5 설정·파라미터·묶음 값의 관계

| 값의 종류 | 자리 | 예 |
|---|---|---|
| 사람이 정하는 값(기준·상한·비율·모델 목록·검사 켬/기록만) | config → spine(`params_from_config`) → 도구 파라미터(`params.py` 가 `tool.toml [parameters]` 를 생성) | 생성 모델·교차 판정 짝·호출 상한·후보 수·켤 검사 이름·다양성 하한·거름 경계 |
| 생성기 계약 상수 | 묶음 파일 | skill·점검표·스키마·검사 목록·결정된 재시도 한 번 |
| 기계 값 | `pmodel.toml` | 끝점 주소·동시성·시간 초과·인증 변수 이름·인터프리터 경로 |

- **묶음이 사람 값에 닿는 길은 파라미터 참조 `{param: <이름>}` 하나뿐**이다 〔GE10〕. 참조된 파라미터의 열쇠 쪽(§E7.3 표)이 그 값이 어느 열쇠에 드는지를 정한다.
- **참조 변환표(닫힌 표 — 이 밖은 `pack_invalid`)** 〔GE27〕:

  | 묶음 자리의 꼴 | 파라미터 꼴 | 변환 |
  |---|---|---|
  | 정수(횟수·n) | 정수 | 그대로 |
  | 정수(횟수) | 불리언 | `true → 1`, `false → 0`(지금 `c2_retry` ㉠) |
  | 켬/끔(`loop.<칸>.on`) | 불리언 | 그대로 |
  | 켬/끔(`loop.<칸>.on`) | 닫힌 목록 `harness` | `agent → 켬`, `single_call → 끔`(지금 뜻 ㉠ — 이 짝 하나만 엔진 표에 적음) |
  | 정수 상한(`call_limit`) | 정수 또는 null | 정수 그대로, null → 그 칸이 켜져 있으면 precheck 거부(지금 Q2-162 동작) |
  | 검사 매개값(`checks.yaml args`) | 아무 꼴 | 그대로(검사 플러그인이 꼴 검사) |
  | 거름 경계(`flow.filter.args`) | 수·수 쌍 | 그대로(filter 플러그인이 꼴 검사) 〔GE11〕 |
  | 모드 목록(`modes_from`) | 이름 목록 | 이름 → `aliases` 로 등록 이름 → 그 모드 |

- 같은 값을 config 와 묶음 두 곳에 두지 않는다(D2-0282 ⑤·D2-0285 ①). 묶음 파일에 파라미터가 있는 자리의 값이 직접 적히면 선언 검사가 막는다(§E4.2 표).
- **거름 값 경로**(새 — RL·평가): `flow.filter: {plugin: <이름>, args: {pass_rate_min: {param: <이름>}, pass_rate_max: {param: <이름>}}}` — 경계 **값**은 config(그 생성기 계약 회차가 키를 정하고 researcher 제안 꼴로 사람에게 — Q-E10). 엔진은 참조를 풀어 플러그인 `args` 로 넘길 뿐이다 〔GE11〕.

### E4.6 새 생성기를 만들 때 하는 일(파일 목록)

엔진 코드를 고치지 않는 것이 목표다(이행 단계 5 의 수용 기준 — §E9.2). **이 목표가 성립하는 범위는 사람 결정 Q-E11 에 달린다** 〔GE11〕:
- 판 2 에서 정의한 엔진 기능(단계별 검사·고쳐 쓰기 §E3.1, 단계별 호출 칸 이름, 용도 어휘 §E4.2, 거름 값 경로 §E4.5, 역할 표 §E3.6)으로 **생성 모델 하나 + 판정 모델 하나로 끝나는 생성기**는 예외 결정과 무관하게 범위 안 — CPT 다르게쓰기·CPT 문답·SFT 문답(질문 → 응답 → 판정, 풀이 없음). SFT 는 산출 타입(Q-E6)이 정해진 뒤.
- **(가) 예외 채택**이면 풀이 모델 여럿이 필요한 RL·평가 생성기도 범위 안. 〔판 3〕 **D2-0473 ① 로 (가) 채택** — RL·평가 생성기도 범위 안이다. 엔진 쪽은 가짜 RL 류·평가 류 묶음을 엔진 수정 없이 돌리는 시험으로 확인됨(커밋 `0f61be3`). 남은 조건: spine 여러 끝점 전달(Q-E8)·`units`/`span` 이 엔진 쪽 꼴로 오는 것(§E9.9 ⑥ ⑧).
- **(나) 미채택**이면 RL·평가 생성기는 「엔진 변경 0」 주장에서 빠진다 — 모델별 run 과 합치는 뒤 단계가 따로 필요(엔진 밖).
- 감사 지시는 (나) 를 「CPT 계열만」으로 낮추라고 했으나, SFT 는 풀이 칸이 없어 이 예외와 무관하므로 (나) 에서도 범위에 둔다(다르게 판단 — 근거: §E3.6 역할 표에서 SFT 는 generator·judge 둘만 씀).

| # | 파일 | 할 일 |
|---|---|---|
| 1 | `docs/tools/<도구>.md` | 도구 계약(입출력 타입·precheck·검사·measure·오류) — 이 문서와 생성 공통을 가리키고 묶음 선언을 「계약」 절에 둠 |
| 2 | `packages/pmodel-core/src/pmodel_core/spec/types.toml` | 산출 타입이 없으면 제안 → 계약 회차가 넣음(§E8 카드마다 적음) |
| 3 | `tools/<도구>/pyproject.toml` · `README.md` | 작업 공간 구성원 · 운영자 안내 |
| 4 | `tools/<도구>/src/pmodel_<도구>/__init__.py` | `TOOL`·`TOOL_VERSION`·`CONTRACT_VERSION` |
| 5 | `…/_vendor/pmodel_gen/` · `_vendor/pmodel_verify/`(검증기를 쓰면) · `_vendor/manifest.py`·`keyindex.py` | **동기화 명령으로만** 만듦(§E7.2) |
| 6 | `…/_frame.py` · `toolspec.py` | 지금 다섯 도구와 같은 바이트 사본(§E1 범위 밖 — 그 규칙 그대로) |
| 7 | `…/params.py` | `GenParamsBase` 를 이어 생성기 고유 파라미터만 더함 — **칸마다 열쇠 쪽 표지**(§E7.3) 〔GE4〕 |
| 8 | `…/plugins.py` | 새 결정 규칙만 `@registry.register(kind, name, version=, reads_params=)` 로 — 공용 꾸러미(사실 검사·검증기)는 함수를 불러 자기 검사 id 로 등록 〔GE1〕 |
| 9 | `…/cli.py` | `GenTool`(판 2 의 `ToolContext`)을 짓고 `gencli.main` 을 부름 — 필수 훅(`prepare`·`ledger_lines`·`measures`·`runtime_of` 등, §E2.3)과 플러그인 등록·고유 measure·고유 검사 연결만 〔판 4〕 |
| 10 | `…/errors.py`·`meaning.py` | `toolspec --sync-copies` 사본(지금 규칙 그대로) |
| 11 | `tools/<도구>/pack/` | §E4.1 의 파일 전부 |
| 12 | `tools/<도구>/tool.toml` | 지금 두 생성 도구와 같은 꼴(`image`·`[source].include = [src, pack]`·`[commands.generate] network = true`·`[engines.openai_http]`·`[engines.fake]`·`[engines.replay]`) 〔GE2〕 |
| 13 | `tools/<도구>/tests/` | 순수 플러그인 시험 + 가짜 끝점 종단 시험 하나 + 묶음 선언 검사 + 열쇠 쪽 시험(§E7.3) |
| 14 | 레시피·config·gates(배선 회차) | 단계·`compute.network_stages`·config 실키 — 이 설계 범위 밖, 배선 회차 |

## E5. 「도구」 두 갈래와 등록

### E5.1 (가) 코드 플러그인 — 종류별 프로토콜

**판 3 — 구현 꼴**(`packflow.py:14~17` 모듈 설명이 정본 목록, 커밋 `0f61be3`) 〔판 3〕. **엔진 흐름이 부르는 플러그인은 모두 첫 인자가 `PluginCtx`** 다(`packflow.py:180` — 읽기 전용 자료: `params`·`shared`(도구가 준 실행 전체 자료 — 두 도구는 `RunEnv`)·`unit`·`axes`·`assignment`·`state: UnitState`·`enabled`(이 단계에서 탈락시키는 검사 이름 집합)). 판 2 의 종류별 서로 다른 인자 꼴은 버렸다.

```python
# units — 입력 산출을 단위로. 생성 전 제외는 skip_reason 으로(생성 공통 §G3 의 skipped 이유 닫힌 목록)
#   〔판 3〕 흐름 밖 — 지금은 도구 cli 가 단위 목록을 지을 때 도구 고유 인자로 부른다(rephrase cli.py:208 `fn(p, rows, held)`, qagen qgtypes.plan_slots).
#   〔판 4 — gc-6〕 첫 인자도 PluginCtx: `fn(PluginCtx.for_build(params), *도구 인자)` — 입력을 읽은 직후라 rt·unit·state 는 None, ctx.params 만 읽힘(packflow.py:182~198).
#   부르는 자리는 gencli.run_generate 가 부르는 도구 훅 GenTool.prepare 안(gencli.py:609 → rephrase cli.py:165·qagen cli.py:175). 단위 목록 짓기의 「엔진 자리」 = prepare 훅
#   단위 꼴은 `id`·`text` 만 있으면 됨(PackUnit: id, sha256, text, stratum, meta, skip_reason, assignment?, expected?, verify_args?)
# span — 코드가 고정하는 값(정답 구간·오답·거짓 값·근거 구간) — 〔판 3〕 units 와 같이 흐름 밖(qagen 이 자리 계획 때 qakit 을 감싸 부름)

def assign(ctx: PluginCtx) -> Mapping[str, str]                          # 배정 축 값 → compose·forms 의 {축}. 단위에 assignment 가 있으면 그 글이 배정 글
def context(ctx: PluginCtx, cell: str, text: str | None) -> Mapping[str, str]   # 프롬프트 자리 값 — 칸(gen·judge·solve·probe)마다 불림, 여럿이면 합침
def feedback(ctx: PluginCtx, report: C1Result | JudgeOutcome, x: GenAttempt | str) -> str | None
    # c1: (ctx, C1Result, GenAttempt) · c2: (ctx, JudgeOutcome, 판정받은 글) — None·빈 글이면 그 고쳐 쓰기를 하지 않음
def check(ctx: PluginCtx, draft: Draft, args: Mapping[str, Any]) -> CheckOne | Sequence[CheckOne]
    # 〔판 3〕 **목록을 낼 수 있음** — 한 검사가 같은 글에서 지적을 여러 번(낸 순서대로 탈락 이유에 이어 붙음, packflow.py:560)
@dataclass(frozen=True)
class CheckOne: check: str; passed: bool | None; detail: Any = ""; span: tuple[int, int] | None = None; note: str | None = None
    # passed None = 재지 못함(skip) · note = 탈락시키지 않고 판정 요약에만 알리는 기록
def select(ctx: PluginCtx, cands: Sequence[Cand]) -> Sequence[Scored | tuple]
@dataclass(frozen=True)
class Scored: key: tuple[Any, ...]; info: Mapping[str, Any] = {}
    # 〔판 3 — GE32〕 점수가 아니라 **정렬 열쇠 튜플**(작을수록 앞). 엔진 순위 = (C1 탈락 수 ↑, *key ↑, 후보 번호 ↑)(packflow.py:833).
    # info 는 후보 장부(units 줄 nbest.candidates[])에 그대로 실림 — 다르게쓰기 rp.most_diverse = key (-다양성, 자카드)(소수 6자리, 자카드 None = 1.0)
def verify(answer: str, expected: Any, args: Mapping[str, Any]) -> VerifyResult  # 검증기 표(§E6) — PluginCtx 없음(rl·eval 이 같은 함수를 씀)
def filter(ctx: PluginCtx, results: Sequence[SolveResult], args: Mapping[str, Any]) -> FilterResult   # {keep, pass_rate, reason} → 거름이면 f.<reason>
def breaker(ctx: PluginCtx, text: str, per_kind: Mapping[str, int]) -> tuple[str, str] | None
    # (망침 갈래, 망친 글) | None(망칠 수 없음 — unbreakable 로 셈). per_kind = 지금까지 갈래별 수(갈래 고르게)
def record(ctx: PluginCtx, outcome: UnitOutcome) -> list[Mapping[str, Any]]
    # 〔판 3〕 skipped 를 뺀 **모든 단위**에서 불림 — outcome.extra(단위 장부 부가 칸)를 채우고 채택분만 레코드를 돌려줌
def llm_tool(ctx: PluginCtx) -> ToolSpec | None
    # 〔판 3〕 이 단위에 붙일 도구(ToolSpec{name, description, parameters, fn, self_check}) — **None 을 내면 이 단위에는 붙지 않음**
    #   (예: 법령 층에서만 쓰는 law_full_name, 켰을 때만 쓰는 자기 점검 도구). 정의 바이트는 묶음 tools/<name>.json. 결과가 대화에 들어가므로 요청 쪽
```

- 플러그인은 **결정적**이어야 한다(같은 입력 → 같은 출력, 시각·난수·파일·네트워크 없음). `PluginCtx` 는 이 단위가 볼 수 있는 읽기 전용 자료(같은 문서 조각 색인·법령 이름 표 등)만 준다.
- **플러그인 지문 = import 닫힘** 〔GE5〕: 기술자 `{kind, name, version, closure_sha256}` 의 `closure_sha256` = 그 함수를 정의한 모듈에서 시작해 **같은 도구 패키지 안 상대 import 를 따라 닿는 모든 모듈**(도구 `src` 의 `.py` 와 `_vendor/` 사본 포함)의 `[상대 경로, sha256]` 목록(경로 순)의 sha256. 표준 라이브러리·외부 꾸러미는 세지 않는다(판은 `engine_versions` 가 기록). 계산은 정적(AST 의 `from . import …`·`from .x import …`) — 함수 안 늦은 import 도 센다. 그래서 `rp.most_diverse` 가 쓰는 `diversity.py`, `check_draft` 가 쓰는 `rpcheck`·`sentcheck`·`factcheck`, 문답 플러그인이 쓰는 `qakit` 이 바뀌면 지문이 바뀐다.
- **`reads_params`**: 플러그인이 읽는 파라미터 이름 목록. 요청 쪽 플러그인이 읽는 파라미터는 그 파라미터의 열쇠 쪽 표지가 `check` 여도 `unit_key` 에 든다(예: 맥락 플러그인이 `fact_checks` 를 읽으면 `fact_checks` 가 요청 쪽이 됨). 시험 `test_plugin_reads_params`: 플러그인을 가짜 파라미터 객체로 부르고, 적지 않은 칸을 읽으면 실패 — ~~〔판 3〕 이 시험은 아직 없다~~ → 〔판 4〕 **있다**: 엔진 `pmodel_gen/testing/params_spy.py`(사본에 싣지 않음)가 `Resolved` 의 모든 플러그인을 「호출되는 동안 `ctx.params`·`ctx.shared.p` 읽기를 기록하는 감싸개」로 바꾼 사본을 짓고 `violations()` 가 위반을 가린다. 시험 셋 — `packages/pmodel-gen/tests/test_plugin_reads_params.py`·`tools/rephrase/tests/test_plugin_reads_params.py`·`tools/qagen/tests/test_plugin_reads_params.py` ㉠. 첫 실행에서 qagen `qg.cpt_record` 가 `purpose` 를 선언 없이 읽는 결함을 잡았다(→ `reads_params` 추가·플러그인 판 2→3, 검사 쪽 기술자라 `checker_version` 만 바뀜 — `docs/tools/qagen.md` 단계 3 회차 메모).
  - **위반의 정의**(params_spy.py 머리 글 ㉡ — 이 판이 설계 규칙으로 올림 〔판 4〕): 플러그인 P 가 칸 X 를 읽었는데 ⓐ X 가 P 의 `reads_params` 에 없고 ⓑ X 의 열쇠 쪽 표지가 P 의 쪽(요청 쪽 플러그인 = request · 검사 쪽 = check)과 다르며 — **검사 쪽 플러그인이 request 칸을 읽는 것은 허용**(그 칸은 이미 요청 열쇠에 듦) — ⓒ 칸 이름 읽기(`model_fields`·`model_dump` 같은 전부 읽기 길이 아님).
  - **면제 둘 — 설계 규칙으로 받아들임** 〔판 4〕: ① **`feedback`** — 이 플러그인이 짓는 재요청 글의 sha256 이 시도 열쇠에 들어가므로(`ukey(attempt, sha(fb))` — 생성 공통 §G4.1 의 피드백 예외) 어느 칸을 읽든 그 영향은 글을 거쳐 열쇠에 잡힌다. ② **`units` 가 run 쪽 칸을 읽는 것** — run 쪽 칸(`limit`·`min_chars` …)은 어느 단위가 있는지만 바꾸고, 지어진 단위의 글·배정은 `unit_key` 입력(`chunk_sha256`·`assignment` — `runenv.unit_key`)으로 따로 잡힌다. 이 칸을 `reads_params` 에 적으면 오히려 모든 단위 열쇠가 흔들린다(실행 범위만 바꿨는데 캐시 전부 빗나감).
  - **면제가 성립하는 조건(새 생성기가 지킬 것)** 〔판 4〕: run 쪽 표지는 「단위가 있고 없음·실행 범위만 바꾸는 칸」에만 붙인다(§E7.3 분류 한 줄에 덧붙임). 단위의 글·배정·`expected`·`verify_args` 를 바꾸는 칸은 run 쪽이 될 수 없다 — RL·평가 생성기의 `units` 가 파라미터로 기대 답·검증 인수를 정하면 그 칸은 request(글·배정) 또는 check(`expected`·`verify_args`) 쪽 표지를 달아야 하고, 그러면 면제 ② 밖이라 `reads_params` 선언 대상이 된다. `feedback` 면제는 「영향이 글로만 나간다」에 기댄다 — `feedback` 이 상태(`UnitState.memo`)에 써서 다른 칸이 읽게 하면 면제가 깨진다(지금 두 도구는 그러지 않음 — 시험이 바뀌면 이 조건을 다시 본다).

### E5.2 등록 방식 — 명시 import + 이름 등록표

- 도구 코드가 자기 플러그인 모듈과 공용 플러그인 모듈을 **보통 import** 하고, 모듈 안 `@registry.register(...)` 가 이름을 올린다(조사 P §3.4 방식 ①). 묶음·설정은 **이름만** 적는다 — 문자열로 모듈을 불러오는 길(entry point·`모듈:함수`)은 두지 않는다(설치 상태나 설정이 실행 코드를 정하지 않게).
- **이름 = 지금 검사·규칙 id 그대로** 〔GE1〕: 엔진 내장 C1 `c1.*` · 다르게쓰기 `rp.*`(공용 사실 검사 꾸러미가 내는 id 포함 ㉠) · 문답 `qg.*` ㉠ · 새 생성기는 자기 앞머리. 검사가 아닌 플러그인(units·assign·context·feedback·select·breaker·record)은 지금 이름이 없으므로 도구 앞머리(`rp.`·`qg.`)로 새로 짓는다 — 이 이름은 레코드·탈락 이유에 나오지 않으므로 기준 장부 대조에 닿지 않는다. LLM 도구는 앞머리 없이 모델이 보는 이름 그대로(지금 이름 — `read_neighbor` 등).
- 같은 이름 두 번 등록 = 시작 전 오류. 모르는 이름 = `plugin_unknown`(precheck `plugins.registered`) — 지금 `params.implemented` 처럼 run 시작 전에 막는다.
- 판(`version`)은 플러그인 동작을 바꿀 때 올리는 정수. 다만 열쇠·검사기 판은 `closure_sha256` 도 함께 쓰므로 판을 잊어도 지문은 바뀐다(판은 사람이 읽는 이름).

### E5.3 (나) LLM 도구 — 기본 끔, 켜는 조건

- 엔진 기본: 모든 모델 칸이 단일 호출. 칸에 도구를 붙이는 길은 `pack.yaml loop.<칸>` 하나.
- **켜는 조건**(계약 판에 근거를 적어야 함):
  1. 도구가 결정적·읽기 전용·단위 범위(같은 인수 두 번 → 같은 결과, 파일·네트워크 접근 없음 — 시험 `test_llm_tools_pure` 가 정적 검사 + 두 번 부르기로 확인 — 〔판 3〕 아직 없음, §E9.9 ⑤).
  2. 그 칸의 호출 상한 파라미터가 null 이 아님(null 이면 precheck 거부 — 지금 Q2-162 동작).
  3. **같은 일을 코드 칸(결정 검사 → 고쳐 쓰기, 맥락 미리 넣기, 인용 재대조)이 할 수 없음**을 보이거나, 짝 비교(같은 조각, 도구 켬/끔 — 유효 채택률·감사 결함률·채택 1건당 토큰)에서 켬이 낫다는 근거. 조사 F §0 ②③ 의 실측(자기 점검 뒤 다시 점검 없이 답함·판정 도구 대부분이 코드가 다시 하는 인용 확인)이 기본 끔의 근거.
- 이행하는 두 묶음은 **지금 동작 그대로 켬**으로 옮긴다(② 단계 재생 동등성 — §E9). 끄는 것은 이행 단계 3 판정 비교에서 비열등이면 끔(**D2-0471 ①** — 판 1 의 열린 질문 Q-E1 은 닫힘) 〔GE14〕.

## E6. 검증기 정본 — 생성 검사·RL 보상·평가 채점이 함께 씀

- **정본 자리**: `packages/pmodel-verify/`(D2-0470 ④). 표준 라이브러리만, 생성 엔진과 따로 판을 둔다(`VERIFY_VERSION`). 생성 엔진 안에 두면 rl·eval 이 생성 엔진을 사본으로 끌어와야 하고, eval 안에 두면 eval 판이 생성 열쇠를 흔들기 때문이다(조사 P §3.6).
- **이름·판 등록표**: 검증기마다 `<이름>-<판>`(정수 판, 동작을 바꾸면 새 이름) — `VerifierInfo{name, version, fn, source_sha256}`, `fn(answer: str, expected: Expected, args) -> VerifyResult{match: bool, score: float, detail}`.
  - 첫 등록: `qa-roundtrip-1` = 지금 qagen 의 왕복 일치 규칙(`qakit.roundtrip_match` ㉠ — 정규화 뒤 같음, 구절 꼴 포함 관계 허용, 객관식 보기 문자) **바이트 동작 그대로** 옮김. qakit 은 그 뒤 사본을 부르는 얇은 함수만 둔다(같은 규칙 정본 두 곳 금지). qakit 자신은 등록표를 import 하지 않는다(§E2.4) 〔GE16〕.
  - 이어서(새 생성기 계약 때): `exact-1`·`norm-ko-1`(한국어 정규화 — 숫자 표기 `numnorm-1` 규칙을 이 패키지가 정본으로 가짐)·`mcq-1`·`set-f1-1`·`number-1`.
- **실리는 곳**: 생성 도구는 `_vendor/pmodel_verify/`(기계 사본 — §E7)로, 도구 cli 가 `Registry.add_verifiers(pmodel_verify.REGISTRY)` 로 주입. rl 의 보상 서버·eval 의 생성형 채점(앞으로)도 같은 사본 규칙.
- **레코드에 남는 것**: `verifier_ref = "<이름>-<판>"` + `verifier_sha256`(그 검증기 소스 sha256). RL 과제 레코드는 설계의 `meta.reward{verifier_ref, answer}`(architecture.md §6.9.1 L 행 ㉡)에 이 값을 쓴다.
- **rl·eval 계약과의 관계**(확인이 필요한 곳은 열린 질문):
  - config `rl.rlvr_rewards` 의 이름(`set_f1`·`exact_match` ㉡)과 등록 이름의 대응 → Q-E4.
  - 타입 `verifier`(「Gym 호환 resource server — rl 보상 = eval 채점」, 정의 묶음 P, 생산자 계획 derive ㉡)와 이 패키지의 관계 → Q-E3.
  - eval 은 지금 로그 확률 채점만 있어 당장 쓰는 곳이 없다 — 생성형 채점을 열 때 이 패키지를 쓴다는 것만 eval 계약 다음 판 안건으로 넘긴다.
  - 검증기 판이 바뀌면: 생성 도구는 사본을 동기화한 도구만 `checker_version` 이 바뀜(생성 다시 안 함 — 검사만 다시). rl 은 보상이 바뀌므로 rl 계약이 정할 일.

## E7. 엔진이 보장하는 재현(② 단계)의 규약

### E7.1 정본 + 도구 안 기계 사본 + 동일성 시험(D2-0470 ② · 조사 P [2] (나))

- 사본 자리: `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_gen/`(정본 `src/pmodel_gen/` 의 `.py` 가운데 `devtools.py`·`testing/` 을 뺀 전부 〔GE17〕) · `_vendor/pmodel_verify/`(쓰는 도구만).
- 사본 꼴: 지금 `_vendor/manifest.py` 와 같은 **머리 두 줄 + 원본 바이트**(`# vendored from: packages/pmodel-gen/src/pmodel_gen/<상대 경로>` · `# sha256: <원본 sha256>`). 그리고 사본 폴더에 `VENDORED.json = {origin, version, files: {상대 경로: 원본 sha256}, tree_digest}` 한 개(동기화 명령이 씀 — 빠진 파일·남는 파일을 잡으려고).
- **판별 바이트 기록** `packages/pmodel-gen/RELEASES.json = {"gc-3": "<tree_digest>", "gc-4": …}` — **덧붙이기만**(지난 행을 고치거나 지우지 않음). `devtools vendor release` 가 정본 판을 올릴 때 한 행을 더한다. `pmodel-verify` 도 같은 파일을 가진다 〔GE8〕.
- **동일성 시험**(`packages/pmodel-testing/tests/test_contract_gen_vendor.py` + 독립 검사기 `pmodel_testing/gen_vendor.py` — **단계 1 에 함께 들어간다**(①②③ 과 두 도구 사본 동일, 음성 대조 포함) 〔GE31〕. 지금 `pmodel_testing.vendor` 를 패키지 사본까지 넓힘. 지금 `find_vendored` 는 `_vendor/` 의 이름 지정 파일 둘만 찾으므로 ㉠ 표준 라이브러리 전용 시험 `test_vendored_manifest_is_stdlib_only` 에 엔진 사본이 걸리지 않음 — 그대로 둠):
  1. 무결성(실패): 사본 파일마다 몸 sha256 = 머리 sha256, 파일 집합 = `VENDORED.json.files`, 사본 안에 손댄 파일·더한 파일 없음, `VENDORED.json.tree_digest` = 사본 몸들로 다시 센 값.
  2. **정본 = 기록**(실패): 정본의 지금 tree_digest = `RELEASES[GENCORE_VERSION]`. 그래서 정본을 고치고 판을 안 올리면(또는 행을 안 더하면) 실패 — **정본 수정 = 판 올림 + 행 추가**가 강제된다 〔GE8〕.
  3. **사본 = 그 판의 기록**(실패): 사본 `VENDORED.json` 의 `(version, tree_digest)` 가 `RELEASES` 의 그 판 행과 같음. 뒤처진 사본도 대조 기준이 있고, 같은 `gc-N` 에 다른 바이트가 있을 수 없다 〔GE8〕. (판 1 의 「사본 판 = 정본 판일 때만 바이트 대조」는 뒤처진 사본을 대조하지 못했다.)
  4. 기록 덧붙이기(실패): `RELEASES` 의 판 이름이 `gc-<정수>` 이고 정수가 빈틈없이 오름 · 값이 sha256 꼴. 지난 행을 고친 것은 그 판을 가진 사본이 있으면 3 이 잡고, 없으면 CI 의 「이전 커밋 대비 지난 행 불변」 검사(선택)가 잡는다.
  5. 뒤처짐(보고만): 사본 판이 정본보다 낮은 도구 목록을 `devtools vendor status` 와 시험 로그에 보임 — 실패가 아니다. 도구가 엔진 새 판을 언제 받을지는 그 도구 회차가 정한다(§E1 ⑧).
  6. 정적 검사(실패): 정본 안 절대 import `pmodel_gen`·`pmodel_core`·`pmodel_<도구>` 없음, `httpx` 는 `transport.HttpEngine`(판 3 이름 — 판 2 의 `HttpTransport`)·끝점 사실 읽기 안에서만.
  7. 생성 도구(폴더에 `pack/` 이 있는 도구)는 `_vendor/pmodel_gen/` 이 있어야 함.
- **지금 사본 규칙과의 관계 — 「패키지 사본」 갈래** 〔GE9〕: 지금 규칙은 「사본은 **언제나** 원본과 같다」(spine.md §3 128~129행 ㉠ — manifest·keyindex, 시험 `test_contract_vendor.py`·`pmodel_testing.vendor` ㉠; architecture.md §2.3 규칙 10 「공용 코드는 각 도구의 바이트 같은 사본」 ㉠; rephrase.md RP-10·qagen.md QG-10 「공용 사본 바이트 같음」 ㉠; qagen `test_pure.py` `test_shared_modules_identical` ㉠ 63행). 엔진 사본은 「뒤처짐 허용」이라 이 규칙과 정면으로 다르다. 그래서 갈래를 둘로 나눈다:
  - **파일 사본**(지금 그대로): spine 의 `manifest.py`·`keyindex.py`, 다섯 도구의 `_frame.py`·`toolspec.py`, 단계 1 동안의 `gencore.py`·`factcheck.py` — 언제나 원본(또는 짝 사본)과 같음.
  - **판 고정 패키지 사본**(새): `_vendor/pmodel_gen/`·`_vendor/pmodel_verify/` — 자기 판의 `RELEASES` 행과 같음, 최신 정본과는 달라도 됨.
  - 고칠 문서·시험(이행 단계 2 회차가 함께 — §E11): spine.md §3(갈래 정의 — 이 판에서 예고 문단만 더함), architecture.md §2.3 규칙 10(「바이트 같은 사본 또는 판 고정 패키지 사본」으로), rephrase.md RP-10·qagen.md QG-10(대상 파일이 `_vendor/pmodel_gen` 으로 바뀜), qagen `test_shared_modules_identical`(`gencore.py`·`factcheck.py` 를 빼고 사본 시험으로). 단계 1 은 두 도구의 `gencore.py` 호환 껍데기가 서로 같은 바이트이므로 지금 시험이 그대로 통과해야 한다.

### E7.2 동기화 명령

```
uv run python -m pmodel_gen.devtools vendor sync    --tool <도구> [--verify]   # 정본을 그 도구 _vendor 로 복사(머리 두 줄 + VENDORED.json)
uv run python -m pmodel_gen.devtools vendor check   [--tool <도구>]             # §E7.1 1~4·6 — 시험과 같은 함수
uv run python -m pmodel_gen.devtools vendor status                              # 도구별 사본 판·정본과의 차이 파일 수
uv run python -m pmodel_gen.devtools vendor release                             # 정본 판 올림 뒤 RELEASES.json 에 한 행 덧붙임 〔GE8〕
uv run python -m pmodel_gen.devtools pack extract   --from <장부> --tool <도구> # §E9.4 — pack.yaml extracted_from 을 함께 씀 〔GE26〕
```

- `pmodel_verify` 도 같은 명령(`--package verify`)으로.
- **명령의 자리** 〔GE20〕: 이것은 **개발 시점의 소스 작업 명령**이지 파이프라인 단계 실행이 아니다. 사람 지시 「실행은 pmodel 명령으로만」은 데이터 산출을 내는 단계 실행에 걸리고, 소스 파일을 짓는 이 명령(지금 `toolspec --write`·`--sync-copies` 와 같은 갈래)에는 걸리지 않는다. 도구 `tool.toml` 의 `dev_commands` 에는 넣지 않는다 — 판 1 의 이유 「도구가 자기 소스를 바꾸는 길을 두지 않음」은 틀렸다(`toolspec --sync-copies` 가 이미 도구 dev 명령으로 자기 `errors.py`·`meaning.py` 를 씀 ㉠, rephrase `tool.toml` 19행). 바른 이유: `toolspec` 은 **도구 안 파일(tool.toml)에서 도구 안 사본**을 짓지만, `vendor sync` 는 **도구 밖 정본**을 읽어 도구 소스를 바꾸므로 도구 계약(도구 독립 — §E1 ⑦)에 속하지 않는다.
- 동기화한 커밋은 그 도구의 소스 지문을 바꾸므로 **그 도구만** 새 실행 열쇠가 된다. 승인 대기·실행 중인 run 이 있을 때 동기화하지 않는다(계약 판 올림과 같은 규칙).

### E7.3 열쇠·지문이 무엇을 담나

| 열쇠·지문 | 식 | 엔진·묶음·플러그인이 들어가는 길 |
|---|---|---|
| `call_key` | `sha256(canonical({served_model, model_name, request_body_normalized}))` — **바꾸지 않음** | 엔진이 지은 본문 바이트로만. 엔진·묶음·플러그인 판은 직접 안 듦(본문이 같으면 같은 호출 — 지난 장부 재사용이 이 덕분). **캐시 열쇠는 이것 하나** — 그래서 `unit_key` 를 넉넉히 잡아도 캐시 적중은 줄지 않음 |
| `unit_key` | 이행 단계 1: 지금 식(생성 공통 §G4.1 + 조건부 칸 — rephrase `units.py` 781~835행 ㉠) 그대로, `harness.version` 값만 바뀜(§E9.5). 단계 2 부터 아래 판 2 식 | 판 2 식: `{tool, pack: {id, version, request_digest}, plugins: [요청 쪽 플러그인 기술자], gencore: {version, tree_digest}, harness: {kind, runner, version}, roles: {역할: [{name, repo, revision, served_model}]}, params: {요청 쪽 파라미터: 값}, base_seed, input: {unit_id, chunk_sha256}, assignment, attempt, feedback_sha256?}` — `skills[]`·`tools[]`·`prompt` 는 `request_digest` 에, 지금의 조건부 칸들은 `params` 에 흡수(아래 표) 〔GE4·GE5〕 |
| `checker_version` | `"ck-" + sha256(canonical({gencore: {version, tree_digest}, pack_check: check_digest, plugins: [검사 쪽 플러그인 기술자], params: {검사 쪽 파라미터: 값}, verifiers: [이름-판 · sha256]}))[:16]` — 엔진 판 문자열만이 아니라 **사본 tree_digest** 를 넣음 〔GE8〕 | `units.json` 머리·레코드 `gen.checks` 판·`compare.same_setup` 대조. 생성 열쇠에는 안 듦(검사만 바꾼 재실행은 생성을 다시 하지 않음 — §G4.1). 지금 값 ㉠ 은 `factcheck.checks_digest() + "+" + rpcheck.checks_digest_part()[:8]`(`sentcheck`·`diversity` 미포함) — 판 2 에서 닫힘 지문으로 넓어짐 |
| 도구 derivation_key | 지금 `_frame.derivation_key`(manifest 규칙) 그대로, 인자만: `source_digest = tree_digest([src, pack])` — **지금은 `[src, skills]`** ㉠(rephrase `cli.py` 618행 `M.tree_digest([F.SRC_DIR, U.SKILLS_DIR], …)`; skill 이 `pack/skills/` 로 옮겨 오므로 `skills` 대신 `pack`) 〔GE13〕. `engine_versions` 에 `{gencore: <판>, gencore_tree: <사본 tree_digest>, pack: "<id>@<판>", verify: <판>?}` 를 더하고 `deepagents`·`langchain*`·`langgraph` 를 뺌 | 엔진 사본·묶음은 `src`·`pack` 안이므로 소스 지문이 이미 덮음. **`engine_versions` 는 derivation_key 입력이다** ㉠(`_vendor/manifest.py` 355행 payload `"engine_versions"`) — 판 1 의 「사람이 읽는 기록」은 틀림 〔GE13〕. 그래서 꾸러미 판(지금 `httpx` 등 `importlib.metadata` 값 ㉠)이 바뀌면 산출 정체가 바뀐다 — 잠금(§E9.8)이 이 값을 고정하는 이유 |
| spine 실행 열쇠(run_key) | spine 이 `[source].include` 로 셈 — `["tools/<도구>/src", "tools/<도구>/pack"]` | 사본 동기화·묶음 수정이 그 도구만 낡게 함 |

**분류 기준 한 줄**(GE38 — `keys.py:6~7` 정본) 〔판 3〕: 파라미터가 **요청 본문의 바이트를 직접 짓거나 바꾸면 요청 쪽**, 같은 요청을 **다시 보낼지·몇 번 보낼지·어느 결과를 고를지만** 바꾸면 **검사 쪽**, 요청도 결과도 바꾸지 않으면 **실행(run)**. 요청 쪽 플러그인이 읽는 파라미터(`reads_params`)는 표지가 검사여도 요청 쪽에 든다. 재요청으로 생긴 요청은 자기 바이트(피드백 글 → `feedback_sha256`, 후보 j 의 「#c{j}」 시드 → `call_key`)로 정체가 남으므로 「보낼지·몇 번」은 단위 열쇠에 넣지 않아도 정보가 사라지지 않는다.

**파라미터 열쇠 쪽 표**(`GenParamsBase`·도구 파라미터 칸마다 표지 — 공통 칸 `keys.COMMON_KEY_SIDE`, 도구 고유 칸 `params.py KEY_SIDE`, 시험 `test_params_key_side_declared`·두 도구 `tests/test_pack_plugins_keys.py`) 〔GE4〕. 지금 열쇠의 칸 ㉠(rephrase `units.py` 781~835행, qagen `units.py` 1265~1300행)이 판 2 에서 어디로 가는지 하나도 빠짐없이:

| 지금 열쇠 칸 ㉠ | 파라미터 | 판 2 열쇠 쪽 | 판 2 자리 | 이유 |
|---|---|---|---|---|
| `model{name, repo, revision, served_model}` | `model` | 요청 | `roles.generator` | 그대로 |
| `judge_model`(있을 때) | `paired_models`·`paired_model_specs` | 요청 | `roles.judge` | 판정 요청 바이트 |
| `harness{kind, version}` | `harness` · `loop_runner`(판 3 새) | 요청 | `harness{kind, runner, version}`(단일 호출이면 `runner = single_call`) + `loop.gen.on` 참조 | 반복 구현마다 본문 짓는 법이 다를 수 있음 〔판 3〕 |
| (지금 열쇠 밖 ㉠ — `harness` 칸에 없음) | `agent_max_model_calls`·`judge_max_model_calls` | **요청**(새로 넣음) | `params` | 마지막 차례 강제가 몇 번째 호출인지 바꿔 요청이 달라짐 — 지금 열쇠의 구멍을 판 2 에서 막음 |
| `skills[]`·`judge_skills[]`·`prompt` | — | 요청 | `pack.request_digest` | 묶음 파일 |
| `tools[]`·`judge_tools[]`(지금 `self_check_tool` 이 `check_question` 도구를 더함 ㉠) | `self_check_tool` | 요청 | `params` + `request_digest`(도구 정의) + `llm_tool` 닫힘 지문 | 도구 목록이 요청에 실림 |
| `sampling` | `sampling` | 요청 | `params` | 그대로 |
| `base_seed` | `seed` | 요청 | `base_seed` | 그대로 |
| `judge_max_tokens`(값 줄 때) | `judge_max_tokens` | 요청 | `params` | 판정 요청 `max_tokens` |
| `boundary_terms`(값 줄 때) | `boundary_terms` | 요청 | `params`(맥락 `reads_params`) | 보존 목록 글 |
| `speech_level` | `speech_levels` | 요청 | `params`(맥락) | 프롬프트 어체 줄 |
| `c2_retry`(켰을 때) | `c2_retry` | ~~요청~~ **검사** 〔판 3 — GE38〕 | `checker_version.params` | 판정 탈락 뒤 **다시 보낼지**만 바꿈 — 다시 보낸 요청은 `feedback_sha256` 으로 단위 열쇠가 갈림(`keys.py:53`) |
| `n_candidates`(>1) | `n_candidates` | ~~요청~~ **검사** 〔판 3 — GE38〕 | `checker_version.params` | **몇 번 보낼지·고르기**만 바꿈 — 후보 0 은 옛 1 후보 호출과 같은 바이트, 후보 j ≥ 1 은 「#c{j}」 시드로 `call_key` 가 갈림(`keys.py:54`) |
| `diversity{floor, jaccard_max, mode}`(켰을 때) | `diversity_floor`·`jaccard_max`·`diversity_mode` | **검사** | `checker_version.params` | 고르기·탈락만 바꾸고, 그 결과가 요청으로 가는 길은 `feedback_sha256`·후보 글(`call_key`)이 잡음(§E4.4). 지금 코드가 열쇠에 넣은 것은 보수적 선택 — 판 2 에서 정체 = (`unit_key`, `checker_version`) 이므로 정보가 사라지지 않음 |
| `checks_rev`(rpcheck 판 ㉠) | `fact_checks` 와 검사 코드 | 요청(맥락이 읽는 부분) + 검사(나머지) | 맥락 플러그인 `reads_params = [fact_checks]` + 닫힘 지문 / `checker_version` | 지금 이 칸이 열쇠에 든 이유(「보존 목록을 바꾼다」 ㉠ 833행 주석)를 판 2 는 맥락 플러그인 지문으로 정확히 잡음 |
| `input`·`assignment`·`attempt`·`feedback_sha256` | — | 요청 | 그대로 | 그대로 |
| — | `judge_probes` | 실행(run) | (resolved_config 로 run 정체에만) | 망침 표본 호출은 자기 `call_key` 로 정체가 남음, 단위 시도와 무관 |
| — | `http_retries`·`abort_after_consecutive_failures`·`limit`·`scope`·`engine`·`reuse`·`strata`·`training_licenses` | 실행(run) | (resolved_config) | 요청 바이트를 바꾸지 않음 |

- 모든 파라미터는 지금처럼 `params_hash`·`resolved_config` 로 run·산출 정체에 든다. 열쇠 쪽 표지는 **단위 수준 두 열쇠(`unit_key`·`checker_version`) 가운데 어디에 드는지**만 정한다.
- 시험: ⓐ 표지 없는 칸이 있으면 실패 ⓑ 요청 쪽 칸을 하나씩 바꾸면 `unit_key` 가 바뀜 ⓒ 검사 쪽 칸을 하나씩 바꾸면 `checker_version` 이 바뀌고 `unit_key` 는 그대로(그 칸을 읽는 요청 쪽 플러그인이 없을 때) ⓓ 실행 쪽 칸은 둘 다 그대로.
- 레코드·단위 장부에 남는 정체(판 2 — 타입 사전 제안 §E11 ①): `gen.pack{id, version, request_digest}`·`gen.harness{kind, runner, version}`·`gen.gencore{version, tree}` — 지금 `gen.harness`·`gen.skills`·`gen.tools`·`gen.prompt` 는 판 2 에서도 그대로 남겨 옛 산출과 나란히 읽히게 함.
- 〔판 3〕 구현된 `units.json` 머리 새 칸(㉠ `testing/replay_diff.py:47`): `pack{id, version, request_digest, check_digest}`·`plugins{request, check}`(기술자)·`gencore{version, tree_digest}`·`verifiers`(검증기 `이름-판`·소스 sha256 — 문답)·`replayed_from`(재생 run). 이 칸들은 타입 사전에 아직 없다(§E11 ② — 제안 유지).
- 〔판 3〕 다르게쓰기 옛 열쇠의 「`c2_retry`·`diversity_mode` 가 열쇠를 바꾼다」 시험 둘은 「검사 쪽 — 열쇠 그대로·`checker_version` 이 갈림」으로 고쳐졌다(`docs/tools/rephrase.md` 단계 2 회차 메모).

### E7.4 엔진 판 올림

- 정본 `src/pmodel_gen/` 의 사본 대상 파일(§E7.1)을 하나라도 바꾸면 `GENCORE_VERSION` 을 올리고 `RELEASES.json` 에 행을 더한다(§E7.1 ② 가 강제). 꼴 `gc-<정수>`. `testing/`·`devtools` 만 바꾼 것은 판을 올리지 않는다(사본 밖).
- 판 올림만으로 어떤 도구의 열쇠도 바뀌지 않는다 — 동기화한 도구만.
- `pack-1` 선언 꼴을 바꾸면 `pack-2` 를 새로 두고 엔진이 둘 다 읽게 한 뒤 묶음을 옮긴다(옛 묶음을 깨지 않음).

### E7.5 판 번호 축들의 관계 〔GE24〕

| 축 | 자리 · 지금 값 ㉠ | 무엇이 바뀌면 올리나 | 들어가는 곳 |
|---|---|---|---|
| 도구 판 `TOOL_VERSION` | 도구 `__init__.py` · 두 도구 `"0.1.0"` | 배포 꾸러미 판(지금 거의 고정) | derivation_key `tool_version` |
| 계약 판 `CONTRACT_VERSION` | 도구 `__init__.py`·`tool.toml` · 두 도구 `2`(판 3 시점 ㉠ — 단계 2 에서 1 → 2) | 입출력 타입·precheck/postcheck 항목·오류 이름·열쇠 식·`[source].include` 를 **바꾸거나 지울 때**(**추가만이면 판을 올리지 않는다** — 옛 run 의 동작·열쇠가 그대로이고 새 선택지만 느는 경우: 새 `engine` 값 `replay`·새 오류 이름·새 precheck/postcheck 항목) 〔GE36〕 | run_key·derivation_key·`units.json` |
| 묶음 판 `pack.version` | `pack.yaml` · `cpt-rephrase` `"2.13"`·`cpt-qa` `"3.5"`(판 3 시점 ㉠ — 문답은 단계 2 보완에서 선언만 바꾸고 3.4 → 3.5) | 요청 쪽 묶음 파일 | `unit_key.pack`·레코드 `gen.pack` |
| 엔진 판 `GENCORE_VERSION` | `pmodel_gen/__init__.py` · `"gc-5"`(판 3 시점 ㉠ — `RELEASES.json` 에 gc-3·gc-4·gc-5, 두 도구 사본 모두 gc-5) | 사본 대상 정본 파일 하나라도 | `RELEASES.json`·`unit_key.gencore`·`checker_version`·`engine_versions` |
| 검증기 판 `VERIFY_VERSION` · 검증기 `<이름>-<판>` | `pmodel_verify` · `"vf-1"`, `qa-roundtrip-1`(판 3 시점 ㉠ — 사본은 qagen 만) | 정본 파일 / 그 검증기 동작 | `checker_version`·레코드 `verifier_ref` |
| 플러그인 판(정수) | 등록 데코레이터 | 그 플러그인 동작 | 기술자(사람이 읽음 — 지문은 닫힘 sha) |
| 검사 모듈 판 `fc-10`·`rc-1`·`sc-2` | `factcheck`·`rpcheck`·`sentcheck` 상수 | 그 모듈 규칙 | 지금 `checker_version`·`checks_rev` — 판 2 는 플러그인 닫힘 지문이 흡수하고 상수는 사람이 읽는 이름으로만 남음 |

- 축끼리는 **독립**이다 — 한 축을 올린다고 다른 축을 올리지 않는다. 다만 단계 2 처럼 열쇠 식·precheck 가 바뀌는 회차는 계약 판을 함께 올린다(§E9.7). 묶음 판은 사람이 부르는 이름이고 열쇠의 정본은 지문이다.

### E7.6 봉인된 단계의 도구는 뒤 단계에서 고치지 않는다(D2-0475) 〔판 3〕

- **규칙 한 줄**: 봉인(승인으로 고정)된 단계의 도구 `tool.toml`·`src` 는 **뒤 단계의 사정으로 고치지 않는다** — 고치면 그 도구의 코드 판(run_key 의 소스 지문)이 바뀌어 봉인 산출이 「낡음」이 되고, 이는 「뒤 단계가 앞 단계를 낡게 하지 않는다」(§E1 ⑧ · 플랫폼 원칙)를 어긴다.
- **계약 시험이 그 도구의 선언을 알아야 할 때**(예: 생성 엔진 회차가 넓힌 postcheck 이름 범위 검사 — GE29)는 도구 선언 대신 **계약 시험 쪽 표**로 맞춘다: `packages/pmodel-testing/src/pmodel_testing/toolspec.py:275` `SEALED_TOOL_CHECK_PREFIXES = {"pbench": ("suite",)}` — 봉인 단계 도구의 고유 postcheck 앞머리를 `tool.toml [tool] check_prefixes` 대신 여기서 선언한다(커밋 `1207ba6` — 단계 1 회차에 pbench `tool.toml` 에 넣었던 한 줄을 되돌림).
- 사고 이력(D2-0475): pbench 고침(`7ff9fa6`)이 봉인 뒤 `tools/pbench/src` 를 바꿔 단계 3 겹침 산출이 낡음이 됐고, 다시 실행·새 판 승인으로 복구했다. 그래서 **단계 완료 판정에 「`pmodel status` 낡음 0」을 함께 확인**한다.
- 생성 엔진에서의 뜻: 엔진 정본을 고쳐도 사본을 동기화한 도구만 열쇠가 바뀐다(§E7.1·§E7.4). 봉인 단계에 엔진 사본을 가진 도구가 생기면 그 도구의 사본은 동기화하지 않는다(뒤처짐은 보고만 — §E7.1 ⑤).

### E7.7 엔진 판 `gc-17` — 끝점 인증 꼴 `gcp_service_account`(2026-12-05 VX-auth 회차 · contract-designer · 사람 결정 D2-1243 — 계약 문안, 구현 회차 R-vx 대기)

정본은 생성 공통 §G5.5. 엔진 몫:
- 새 모듈 `gcp_auth.py`(표준 라이브러리만 — 자격 증명 읽기 · RS256 서명 · 토큰 발급 · 만료 전 갱신 · single-flight 공유). 사본 대상(§E7.1 — `.py` 가운데 `devtools.py`·`testing/` 만 빠지는 규칙 그대로).
- `endpoint.EndpointInfo` 에 `auth`(기본 `bearer_env`) · `credentials_env` · `serves_repo` · `list_models`(기본 true) — 기본값이면 지금 동작·바이트 그대로. `endpoint_from_env` 는 gcp 표(`key_env` 칸 없음)를 받음. `key` 는 bearer 에서만 값이 있고 gcp 에서는 늘 None(경로가 Bearer 로 나가는 길을 막음).
- `transport.HttpEngine`: gcp 면 인증 머리를 클라이언트 기본 머리에 넣지 않고 **요청마다** 공급자 토큰(`asyncio.to_thread`)으로 붙임 · 401 이면 한 번 갱신해 같은 요청 한 번 다시 · 그래도 401 또는 403 → `AuthFailure`(지금 `endpoint_auth_failed`) · `list_models` false 면 `get_json("models")` 대신 선언값(끝점 사실에 `models_source: "declared"` — 그때만).
- `gencheck`: `endpoint.key_present` 가 gcp 에서는 `credentials_env` 변수를 봄 + 새 항목 `endpoint.credentials`(시작 전 `load` — 발급은 하지 않음). `errors.py` 에 `endpoint_credentials_invalid`·`endpoint_token_failed`(§G5.5 ④).
- `RELEASES.json` 에 `gc-17` 기록. **도구 사본은 이 회차에 올리지 않음** — 다섯 도구의 `VENDORED.json` 판(gc-11 ~ gc-16)이 그대로라 소스 지문 불변(§E7.4 · §E7.6). gcp 끝점을 쓰려는 생성 도구는 그 도구의 다음 엔진 판 올림 회차가 따라옴.
- 시험: §G5.5 ⑥ ⓐ·ⓑ·ⓒ·ⓓ·ⓕ 를 `packages/pmodel-gen/tests/` 에(가짜 끝점은 지금 `fake` 엔진이 아니라 로컬 HTTP — 전송 길을 그대로 지나야 함).

## E8. 생성기 다섯 — 카드

각 카드의 칸 횟수·모델·검사 이름의 **값**은 config 와 도구 계약이 정본이다. 카드는 구조만 적는다.

### ① CPT 다르게쓰기 — 도구 `rephrase`, 묶음 `cpt-rephrase`(이행)

| 항목 | 내용 |
|---|---|
| 용도·산출 | `cpt` · `synthetic_text_jsonl`(조각 산출) + `generation_units`(단위 장부) — 타입 그대로 |
| skill | 생성 `rp-base` + `rp-src-<층>` + `rp-style-<문체>`(법령·행정규칙은 `rp-law-quoted-explain`) · 판정 `rj-base` + `rj-src-<층>` + `rj-law-verbatim` |
| 칸 | generate(n = 파라미터 `n_candidates`, 첫 바퀴) → check → select → rewrite(c1 ≤1) → judge(`judge` 역할 — 교차 판정 짝, 점검표, 인용 재대조) → rewrite(c2 ≤1, 파라미터 `c2_retry`) → record · probe 〔GE7〕 |
| 코드 플러그인 | `units`(조각 × 변종, 생성 전 제외) · `assign`(문체·독자, 층별 허용 문체) · `context`(보존 목록·법령 정식 이름 — `reads_params: [fact_checks, boundary_terms, speech_levels]`) · `feedback`(C1·판정 피드백) · `check`(검사 id `rp.*` 그대로 — 켬은 config `rephrase.fact_checks`, 다양성은 기록만 — D2-0469 ①) · `select`(가장 다양) · `breaker`(숫자·경계·양태·부정·단서) · `record`(CPT 글 조각) 〔GE1·GE6〕 |
| 검증기 | 없음 |
| LLM 도구 | 이행 때 생성 칸 `read_neighbor`·`check_draft`·`law_full_name`, 판정 칸 `read_source`·`read_neighbor`·`verify_quote` 켬(지금 동작) — 끔은 단계 3 비교 뒤(D2-0471 ①) |
| 레코드 꼴 | `cpt_text` |

### ② CPT 문답 — 도구 `qagen`, 묶음 `cpt-qa`(이행)

| 항목 | 내용 |
|---|---|
| 용도·산출 | `cpt` · `synthetic_jsonl`(is_a `training_jsonl`) + `generation_units` |
| skill | 생성 `qg-base` + `qg-src-<층>` + `qg-form-<꼴>` · 왕복 풀이(프롬프트 `qx`) · 판정 `qj-base` + `qj-src-<층>` + `qj-form-<꼴>` |
| 칸 | (units → span) → generate → check → rewrite(c1 ≤1) → solve(`with_source`, `judge` 역할, k = 1 — 호출 칸 이름 `roundtrip`) → verify → judge → record · probe |
| 코드 플러그인 | `units`(조각 → 문항 자리, 생성 전 제외) · `span`(qakit — 정답 구간·오답·거짓 값, 코드가 답을 고정; qakit 은 등록 없이 `plugins.py` 가 감쌈) · `assign`(꼴) · `context`(주제 이름·법령 이름 키) · `feedback`(`feedback.py`) · `check`(검사 id `qg.*` 그대로 — 질문 검사·이름 키 검사·주제 이름 기록만·`qg.fact_preserve` — D2-0469 ③⑥) · `breaker`(정답 값 바꾸기) · `record`(CPT 문답) 〔GE1·GE6·GE16〕 |
| 검증기 | `qa-roundtrip-1`(지금 규칙 그대로 — §E6) |
| LLM 도구 | 이행 때 지금 켠 것 그대로(생성 칸 자기 점검은 config 값을 따름) |
| 레코드 꼴 | `cpt_qa` |

### ③ SFT 문답 — 도구 `sftgen`, 묶음 `sft-qa`(계약 판 1.1 문안 — [`docs/tools/sftgen.md`](../tools/sftgen.md)) 〔판 4.3 · 4.3.1〕

| 항목 | 내용 |
|---|---|
| 용도·산출 | `sft` · 대화 레코드(사용자 질문 한 턴 + 근거 인용 응답 한 턴, `meta.context` = 근거 조각 · `meta.gen.core`·`evidence` = 코드 고정 핵심·근거 구간). 〔판 4.3〕 타입 = 새 `synthetic_sft_jsonl`(is_a `training_jsonl` — `synthetic_jsonl` 의 자식이 아님, Q-E6 추천대로 · 공용 타입 검사 앞머리 `sftrec.` 〔4.3.1〕) · 단위 장부 `generation_units`(조각 줄 + 자리 줄 두 층, `step?` 칸 함께 — §E11 타입 사전 제안 ③) · 감사 시트 `audit_sheet`(명령 `sheet` 〔4.3.1〕) |
| skill | 〔판 4.3〕 생성 공통 `sg-base` + 질문 `sg-q` / 응답 `sg-a` + `sg-src-<층>` + `sg-form-<꼴>` + (질문만) `sg-asker-<질문자>` · 판정 `sj-base` + `sj-src-<층>?` + `sj-form-<꼴>?`. 꼴 여섯 = 정의·이유/방법 설명·절차 순서·요건 나열·사례 적용·두 곳 비교(설명형만 코드 고정 핵심 없음 — 몫 상한 config `synth.domain_doc_qa.explanatory_max_share`; 두 곳 비교는 같은 조각 안 〔4.3.1〕) — 원천·꼴은 사람 결정 D2-0487 ①② |
| 칸 | generate[steps: 질문 → 응답] — **단계마다 check·rewrite ≤1**(§E3.1, 호출 칸 `gen.question`·`gen.answer`) → judge(〔4.3.1〕 **도구 반복** — 근거 읽기·인용 확인·C1 결과, 문답 생성기 지금 방식 D2-0486 ② · 인용 재대조) → rewrite(c2 — 응답 단계만, 질문 쪽 판정 이유면 고쳐 쓰지 않음) → record · (run 끝) after_run 중복 제거 · probe. 이번 주기 다턴·도구 사용 학습 없음(D2-0035 ㉡) 〔GE11〕 |
| 모델 역할 | `generator`·`judge` 둘 — Q-E11 과 무관 |
| 코드 플러그인 | 〔판 4.3〕 `sg.units`(조각 → (조각, 꼴, 핵심 구간) 단위 · 소관 필드 거름 · 보존 v0.1 · 재배정 없음 → `skipped(no_slot)`) · `sg.core`(span — 꼴별 핵심: 용어·단계 순서·원소 집합·규정 열쇠·두 구간, 원천 렌더 구조 먼저) · `sg.assign`(꼴·층·질문자) · `sg.context`(판정 칸에 `{question}` 을 줌 — 아래 공백 ⓑ·엔진 변경) · `check`(`sg.*` — 질문: 혼자 섬·이름·메타 금지·누설·평가 대조 / 응답: 근거 인용 축자·꼴 핵심·새 값·새 이름 0(질문 속 인물 허용 — D2-0487 ⑥)·사실 일치 — 공용 `factcheck`; 〔4.3.1〕 사람 이름 검사 삭제) · `sg.c1_feedback`·`sg.c2_feedback` · `sg.break_answer` · `sg.sft_record` · LLM 도구 셋(판정 칸) · run 끝 `sg.dedup`(`GenTool.after_run`) |
| 검증기 | 없음(자유 응답) — 근거 대조는 `check` |
| LLM 도구 | 〔4.3.1〕 생성 칸 끔(단일 호출) · 판정 칸 켬(`loop.judge` — `read_source`·`verify_quote`·`get_c1_results`) |
| 레코드 꼴 | `sft_chat` |
| 엔진 공백·변경 〔판 4.3 · 4.3.1〕 | ⓐ 묶음 `forms` 의 스키마 바꿈이 단계를 가리지 않음(`packflow.py:434`) → 이 묶음은 `forms` 열쇠를 두지 않음 · ⓑ 판정 칸 자리에 앞 단계 글이 자동으로 안 들어감(`:636`) → 맥락 플러그인이 주되, 망침 칸(`run_pack_probes` — `_make_ctx` 빈 상태 `:836`·`:1126`)·판정 다시 하기(`rejudge.py:452~473`)는 앞 단계 글을 잃으므로 **엔진 변경**(통과 단위의 `extra["steps"]`·후보 `steps` 로 `state.steps`·`state.slots` 되살림 — gc-8 다음 판, sftgen 만 새 사본, 한 단계 묶음은 바이트 같음, 여러 단계 + 판정 + 망침 엔진 시험) 〔4.3.1 — GE98〕 · ⓒ §E3.1 의 `flow.rewrite.c2_step` 은 구현에 없음 — C2 고쳐 쓰기는 마지막 단계만(`:974`, 이 생성기가 원하는 동작과 같음) · ~~ⓓ run 끝 몫 잘라내기 훅 없음~~ — 사실 아님(`GenTool.after_run` — `gencli.py:152`·`:732`), 설명형 몫을 mix 가 집행하는 이유는 분모 〔4.3.1 — GE101〕 · ⓔ 판정 점검표 항목을 꼴로 거르지 않음(`:695~697`) → 항목 문구 「해당 없음(ok=true)」 〔4.3.1 — GE104〕. §E9.9 후보 |

### ④ RL 문답 — 새 도구, 묶음 `rl-qa`

| 항목 | 내용 |
|---|---|
| 용도·산출 | `rl` · `rl_tasks`(지금 자리표시 `{prompt, verifier_ref, answer?, pass_rate?, meta}` ㉡ — 채움은 Q-E6) |
| skill | 생성 `gen-base`(문제 문장만 — 답은 코드) + `form-<집합형·정확형·수치형>` · 풀이 skill |
| 칸 | span → generate → check(답 누설 없음·한 답으로 정해짐) → rewrite ≤1 → solve(`closed_book`, `solver` 역할 × k — 호출 칸 이름 `solve.<모델>.<k>`) → verify → filter(정답률 구간 — 전부 맞힘·전부 틀림 제외, 경계 값은 파라미터 참조 → config) → judge(선택) → record |
| 모델 역할 | `generator`·`solver`(여럿이면 Q-E11 (가) 필요)·`judge`(선택) 〔GE11〕 |
| 코드 플러그인 | `span`(정답을 원천에서 고정) · `check` · `filter`(정답률) · `record`(`meta.reward{verifier_ref, answer}`) |
| 검증기 | `set-f1-1`·`exact-1` 등(config `rl.rlvr_rewards` 와 대응 — Q-E4) |
| LLM 도구 | 끔 |
| 레코드 꼴 | `rl_task` |
| spine 안건 | 한 run 안에서 끝점 여럿(풀이 모델 목록) — 지금 spine 은 생성 끝점·짝 끝점 둘만 env 로 넘김 ㉠(`PMODEL_ENDPOINT`·`PMODEL_PAIRED_ENDPOINT`). Q-E8 · Q-E11 |

### ⑤ 최종 평가 문답 — 새 도구, 묶음 `bench-qa`

| 항목 | 내용 |
|---|---|
| 용도·산출 | `bench` · pbench 입력 후보(`bench_candidates` 의 생성 문항 선택 키 `gen{…}` ㉡ — 봉인은 pbench `final_gen` 몫, D2-0446) |
| skill | 생성 `gen-base` + `form-<객관식 4지·단답>` · 판정(정답 유일성·근거 충분성·누설) · 풀이 |
| 칸 | span → generate → check(형식·보기 중복·정답 위치 고르게) → rewrite ≤1 → solve(`solver` 역할 — 기준 모델 여럿) → verify → filter(변별 — 정답률 구간, 값은 파라미터 참조 → pbench·config) → judge → record → **사람 전수 검토**(엔진 밖, D2-0445·0446) → pbench 봉인 |
| 모델 역할 | `generator`·`solver`(여럿이면 Q-E11 (가) 필요)·`judge` 〔GE11〕 |
| 코드 플러그인 | `span`(근거·정답 코드 고정) · `check` · `filter`(변별) · `record`(문항 — 출처·근거·정답·변별 지표) |
| 검증기 | `mcq-1`·`exact-1` |
| LLM 도구 | 끔(사례형이 들어오면 근거 찾기 도구가 첫 켬 후보 — §E3.5 조건) |
| 레코드 꼴 | `bench_item` |
| 제약 | 생성 모델 계열 제약(config `synth.bench_generator_family_differs` ㉡)은 이 도구 precheck 가 요구 |

## E9. 이행 계획

### E9.1 순서 — D2-0469·D2-0470·D2-0471 을 잇는 법 〔GE14〕

- D2-0469: 규칙 정리 구현 → 오프라인 재생 → 새 파일럿 → 새 표본 감사. 구현(판 2.13·3.4)은 끝났다 ㉠(커밋 `ec42514`·`ce70cc3`).
- D2-0470: 설계 문서 → 사람 확인 → 이행(지난 장부 재생으로 동등성) → 판정 방식 비교 → 새 표본 감사.
- **D2-0471 로 정해진 것**(판 1 의 열린 질문 셋이 닫힘): ① LLM 도구·판정 반복은 단계 1·2 동안 유지하고 단계 3 비교에서 비열등이면 끔(판 1 Q-E1) ② 판정 비교 조건 — 고쳐 쓰기 횟수·후보 수 양쪽 같게, 비열등 폭 채택률 −3%p·결함률 +5%p 이내이면서 비용이 줄면 채택(〔판 4.1〕 비용 감소 요구는 비용 절감 갈래 — LLM 도구 끄기 — 에만, 품질 개선 갈래는 결함률 개선 + 비용 상한: D2-0479 ① 〔GE77〕) ③ 구현 전 설계 정합 감사 1회(= 이 판 2 의 근거 감사) ④ **단계 0 기준 장부 = 판 2.13 파일럿 `output/rephrase/rephrase-pilot-units.qwen3-5-122b-a10b/e948c598febc` · 판 3.4 파일럿 `output/qagen/qagen-pilot-units.qwen3-5-122b-a10b/3ca83ba5252c` — 이미 있음**(판 1 Q-E2) ⑤ 새 표본 감사는 판정 비교 뒤(판 1 Q-E9).
- 기준 장부의 조건: 이행 직전 코드와 **같은 `checker_version`**. 생성 칸 자기 점검 도구(`check_draft`)의 결과가 검사 코드에서 나오므로, 검사기 판이 다른 장부로는 도구 결과가 달라 재생이 중간에 갈린다. 두 기준 장부의 지금 값 ㉠: 다르게쓰기 `c7ccb544c615+4b5598b7`, 문답 `b1794ae73439` — 단계 1 시작 때 지금 코드가 같은 값을 내는지 먼저 본다.
- **기준 장부의 꼴** ㉠: 도구마다 **한 갈래** — Qwen(`qwen3-5-122b-a10b`) 생성 + gpt-oss(`gpt-oss-120b`) 교차 판정(`units.json` `model`·`judge_model`). 판 1 의 「두 도구 × 두 모델 갈래」는 틀렸다 〔GE14〕.

### E9.2 단계 표

**진행 상태(판 4 — 2026-11-14 master `59608c7` ㉠)** 〔판 3·판 4〕:

| 단계 | 상태 | 근거 |
|---|---|---|
| 0 기준 장부 | **완료** | D2-0471 ④ |
| 1 엔진 뽑기(동작 보존) | **완료** — `packages/pmodel-gen` `gc-3`, deepagents 제거(`own` 반복), `replay` 엔진, 계약 시험 실패 8건 고침, 생성 환경 `envs/gen-engine`(13핀). 재생: 다르게쓰기 호출 열쇠 3,203/3,203·단위 370·레코드 127, 문답 2,214/2,214·959·330 차이 0(장부 ㉡) | 병합 `8a2abf9` · 장부 D2-0474 |
| 2 묶음·플러그인 정리 | **완료** — 묶음 `pack-1`(두 `pack/`)·플러그인 등록·`factcheck` 엔진 정본·`pmodel-verify`(`vf-1`, `qa-roundtrip-1`)·열쇠 식 판 2·도구 계약 판 2(`contract_version = 2`, `[source].include = [src, pack]`)·엔진 `gc-4` | 병합 `895bf38` · 장부 기록은 조율자 몫(D2-0474 「남은 것」 뒤 행 없음 ㉠) |
| 2 보완 | **완료** — 엔진 `gc-5` 공통 단위 흐름 `packflow`(모든 칸)·두 도구 흐름을 엔진으로 옮김(`units.py` 의 `process_unit`·`gen_attempt`·`judge_text`·`run_probes` 지움)·요청 쪽/검사 쪽 모듈 분리(GE47)·가짜 두 단계 묶음 엔진 시험(GE49)·RL 류(풀이 2모델 × k = 2 + verify + filter)·평가 류 가짜 묶음을 엔진 수정 없이 돌림. 재생 차이 0(허용 차이는 §E9.5 ⑪~⑬) | 병합 `b15ea2a`(`0f61be3`·`f23df26`·`f21f5de`) |
| 2 남은 일 — **공통 명령 틀 이전** | **완료** 〔판 4〕 — 엔진 `gc-6`: `cli.py`·`checks.py`·`params.py`·`units.RunEnv` 공통부 → 엔진 `gencli`(`GenTool` 훅)·`gencheck`(공통 precheck/postcheck 함수표)·`params.GenParamsBase`(공통 28칸)·`runenv.RunEnvMixin`, rephrase `compare.py` → 엔진 `compare`(qagen 에는 아직 열지 않음 — `compare_enabled` 기본 False, 여는 데 필요한 것은 `docs/tools/qagen.md` 단계 3 회차 메모), precheck `endpoint.roles` 두 도구 계약에 더함, §E9.9 ②③④⑥⑦ 이행·⑤ 의 `test_plugin_reads_params` 이행. 재생(원격 0): 다르게쓰기 호출 열쇠 3,203/3,203·단위 370·조각 127, 문답 2,214/2,214·959·330 차이 0, measure 차이 0(회차 메모 ㉡). 도구 소스 줄: rephrase `cli.py` 1,019→416·`checks.py` 1,066→605, qagen `cli.py` 1,084→517·`checks.py` 1,183→722(회차 메모 ㉡). §E2.3 표를 구현 꼴로 맞춤(이 판) | 병합 `59608c7`(구현 `95bf311`) · 장부 기록은 조율자 몫(병합 메시지가 D2-0476 을 인용하나 D2-0476 행은 단계 2·2 보완 기록이고 gc-6 행은 아직 없음 ㉠) |
| 3 판정·생성 칸 꼴 비교 | **시작 전** — 아래 「단계 3 시작 조건」, 준비 설계는 §E9.10 〔판 4〕 | — |
| 4·5·6 | 시작 전 | — |

| 단계 | 할 일 | 원격 호출 | 확인 방법(통과 기준) |
|---|---|---|---|
| 0 | 기준 장부 — **끝남**(D2-0471 ④, §E9.1) | — | — |
| 1 | **먼저 계약 시험 실패를 고친다**(GE28 — 단계 0 전에 있던 `test_contract_tools` 6건: rephrase·qagen `num_workers` cache_ignore 제거·`endpoint_unavailable` 끝 코드 3→1(generation-common §G3 문구 포함)·rephrase `gen_audit` consumes 정리(타입 등록은 개발 묶음 저장 회차 — GE41)·`compare.*` measure 이름에 도구 앞머리·postcheck 이름 범위(GE29)·smoke 예산 합 630s>600s(GE46) — 그리고 같은 기준선에서 잰 **다른 계약 시험 2건**: `test_fx2_…source_range_is_its_own_tree_only`(소스 범위 = 자기 트리 안, `skills` 포함 허용)·`test_sc00_manifest_and_keyindex_sources_untouched`(frozen 골든에 chunk·qagen·rephrase 사본 6줄 추가 — 값은 원본과 같음) ㉠). **그 뒤 엔진 뽑기(동작 보존)**: `packages/pmodel-gen` 정본 — `gencore.py` 의 모듈을 §E2.2 로 나누고 LangChain·deepagents 어댑터를 `own` 반복으로 바꿈. 실행 엔진 `replay` 추가(§E2.5). 두 도구에 기계 사본, 도구의 `gencore.py` 는 **호환 껍데기**(사본의 이름을 다시 내보냄 — 시험 import 그대로, 두 도구 껍데기는 같은 바이트). 생성 환경 새 잠금(§E9.8) | **0** | ① 기준 장부를 `reuse` 로 넣은 **`replay` 엔진** `generate`(도구마다 한 run)가 `calls.sent = 0`·연결 0 — `replay_miss` 가 하나라도 나면 실패 〔GE2〕 ② 산출·단위 장부·호출 기록 바이트가 기준과 같음 — §E9.5 의 미리 적은 차이만 허용(대조 스크립트 `testing/replay_diff` 가 칸별로 셈) ③ 사슬 대조 시험(§E3.5)을 `packages/pmodel-gen/tests` 로 옮겨 기준 장부 전 사슬 100% ④ 도구 시험 기준선 대비 새 실패 0(§E9.6) — **기준선 대조는 시험 함수 이름이 아니라 실패 메시지 단위**(같은 함수가 다른 이유로 실패하면 새 실패 — GE28) ⑤ GN-07(끝점 밖 연결 0) ⑥ **`packages/pmodel-testing` 실패 0**(계약 시험 전체 — GE28) ⑦ 사본 시험 §E7.1 ①②③·두 도구 사본 동일(`test_contract_gen_vendor`) 〔GE31〕 ⑧ 짝 산출(단위 장부 + `documents`/`records`) 둘 다 기준과 같고 재생 산출은 승인하지 않음(§E2.5 〔GE39〕) |
| 2 | **묶음·플러그인 정리**: `pack/` 만들기(skill·프롬프트 자리 옮김, 점검표·이유 코드를 `checklists/` 로, 스키마·LLM 도구 정의를 기준 장부 요청에서 뽑아 파일로) · 두 `units.py` 를 엔진 `flow`·`cells` + 도구 `plugins.py` 로 가름 · `cli/checks/params` 공통부 → `gencli` · `factcheck.py` → Q-E5 자리 · 왕복 일치 → `pmodel-verify` · `unit_key` 판 2 식·`checker_version` 식·`[source].include`·derivation_key 인자(§E7.3) · 파라미터 열쇠 쪽 표지 · 사본 갈래 문서·시험(§E7.1 〔GE9〕) · 계약 판 2(§E9.7). **검사 등록 이름은 지금 검사 id 그대로**(`rp.*`·`qg.*`·`c1.*`) 〔GE1〕 | **0** | 단계 1 과 같은 ①~⑤ + ⑥ 묶음 선언 검사·사본 동일성 시험·열쇠 쪽 시험 통과 ⑦ 요청 본문 바이트가 기준 장부와 같음(호출 열쇠 같음 = 스키마·도구 정의·점검표 글을 바이트 그대로 옮겼다는 증거) ⑧ 단위 상태·탈락 이유 이름·measure 키가 기준과 같음 |
| 3 | **판정·생성 칸 꼴 비교**(D2-0470 순서 「판정 방식 비교」, D2-0468 ④·D2-0471 ①②): 판정 단일 호출 + 인용 재대조 대 지금 반복(두 도구) · 다르게쓰기는 판정 방식 셋(지금·문장 맞대기·두 모델 동시 — D2-0468 ④) — 〔판 4.1〕 「두 모델 동시」는 D2-0478 ① 로 지움, 판정 갈래 = 지금·한 번 호출·문장 맞대기(다르게쓰기만), 판정 모델은 모두 gpt-oss 〔GE50〕 · 생성 단일 호출 + 고쳐 쓰기 대 지금 | 비교 갈래의 판정 호출만(생성 글은 고정) | 아래 「단계 3 측정」. 채택 = D2-0471 ② 기준을 config 값으로 대조(키 제안 Q-E12) 〔GE3〕. 〔판 4.1〕 채택 규칙은 갈래 종류 둘(비용 절감 · 품질 개선 — D2-0479 ①), 결함률은 점 추정 + 두 끝(D2-0478 ④) — §E9.10 (다) |
| 4 | 새 표본 두 감사자 감사 한 번(D2-0468 ①② 기준, ③ 단계) | 감사 | D2-0468 ① 멈출 기준(config 값 — Q-E12) |
| 5 | **새 생성기 첫 묶음**(SFT, 또는 Q-E11 (가) 뒤 RL — 그 계약 판 뒤) | 파일럿 | measure `gen_engine_change{files, lines}`(이 회차 엔진 정본 변경 — 목표 0 또는 등록 이름 추가만; 범위는 §E4.6) · 파일럿 → 새 표본 감사 |
| 6 | (선택·다음 주기) 도구 사용 생성기에 다른 반복 구현 꽂기 | 0 → 비교 | §E3.5 |

**단계 3 측정**(판 1 은 채택 기준의 결함률을 잴 자리가 없었다 〔GE3〕):
- **결함률의 출처 = 개발 묶음**(D2-0468 ②: 문답 audit4~6·9·11·13, 다르게쓰기 audit7·8·10·12 — 고치는 데만 쓰는 지난 감사 표본 · 〔판 4.1〕 + audit14·15(D2-0477), 판정 비교에서 audit4 는 재구성 불가로 빠짐 — §E9.10 (가) 〔GE54·GE62〕)의 두 감사자 라벨. 라벨은 지금 `work/p3-baseline/audit*/labels_*_{A,B}.jsonl` ㉠ 에 있고 `work/` 는 git 제외 ㉠ 이라 **고정 자료가 아니다** → 단계 3 전에 개발 묶음(글·출처 조각·두 감사자 라벨·일치 여부)을 **산출물로 저장**한다(§E1 ⑨ — 조율자 일, §E10 Q-E13).
- 방법: 개발 묶음의 생성 글을 **고정**한 채(생성 다시 안 함) 판정 갈래마다 다시 판정 → 갈래별 ⓐ 채택률(〔판 4.1〕 단위로 셈 — 단위마다 처음 통과시킨 시도 = 채택, §E9.10 (다) 〔GE56〕) ⓑ 판정 통과분 결함률(통과 ∧ 두 감사자 일치 결함 ÷ 통과) ⓒ 채택 1건당 토큰 ⓓ 망침 표본 감도. 갈래 차이는 같은 표본 짝 부트스트랩 구간(지금 `compare` 방식).
- 생성 칸 꼴 비교(생성 단일 호출 + 고쳐 쓰기 대 지금)는 생성 글이 달라지므로 개발 묶음 라벨을 쓸 수 없다 — 채택률·토큰·망침 감도만 개발 묶음 **조각**으로 재고, 결함률은 단계 4 새 표본 감사가 잰다(새 표본은 한 번만 — D2-0468 ②).
- **단계 3 시작 조건**(판 3 — 모두 충족해야 시작; 재감사 GE33·GE34·GE35·GE41 과 Q-E13) 〔판 3〕:
  1. **개발 묶음을 고정 자료로 저장**(Q-E13 · §E1 ⑨): `work/p3-baseline/audit*/`(git 제외 ㉠)의 생성 글·출처 조각·두 감사자 라벨·일치 여부를 산출물로 저장하고 단계 3 은 그 산출물만 읽는다. **등록 타입이 없다** — `gen_audit` 은 types.toml 에 없음 ㉠(GE41) → 저장 회차가 타입을 등록(계약 회차)한 뒤 저장. 〔판 4〕 타입 꼴·저장 명령·감사별 구성 = §E9.10 (가).
  2. **개발 묶음 구성의 결함률 계산 근거 정리**(GE33): 감사 묶음마다 구성이 다르다(재감사 ㉡ — audit8 감사자 1 명·C1 탈락분 포함, audit6 라벨 열쇠 없음, audit10·12 통과분만, audit4·5 만 갈래가 섞임). 결함률 분모(판정 통과분)에 넣을 묶음·뺄 묶음, **재판정에서 새로 통과한 글 가운데 라벨이 없는 것**의 처리(빼고 셈·보수 쪽으로 결함 취급·소량 추가 라벨 가운데 하나)를 저장 회차가 문서로 고정한다 — 결함률 기준이 사람 값(D2-0471 ②)과 맞닿으므로 방식 선택이 사람 확인 대상이 되는지 조율자가 판단. 〔판 4〕 결함 정의·감사별 쓰임·처리 규칙 = §E9.10 (가)·(다), 사람 확인 안건 = §E10 Q-E15. 〔판 4.1〕 D2-0478 ② 로 닫힘(두 끝 + 사이면 최대 40 추가 라벨).
  3. **판정만 다시 하는 실행 길**(GE34): 지금 엔진·도구에는 「생성 글을 고정한 채 판정 칸만 다시 돌리는」 명령·칸이 없다. 또 다르게쓰기 판정 방식 셋 가운데 「두 모델 동시」는 `ROLE_LIMITS.judge = 1`(§E3.6 — D2-0442·0453 규칙 ⓒ)과 부딪힌다. → 판정 재실행 명령(예: 입력 = 저장한 개발 묶음 + 판정 갈래 이름, 산출 = 갈래별 판정 장부)과 「두 모델 동시」 갈래를 판정 역할 상한 안에서 어떻게 셀지(판정 run 둘 + 합침, 또는 상한 예외 — 예외면 사람 결정)를 설계 회차가 정한다. 〔판 4〕 명령 `rejudge`·합침 갈래 = §E9.10 (나), 두 번째 판정 모델 = §E10 Q-E14. 〔판 4.1〕 D2-0478 ① 로 「두 모델 동시」를 지워 상한과 부딪히는 일이 없어짐 — Q-E14 닫힘 〔GE50〕.
  4. **생성 칸 꼴 비교의 결함률 자리**(GE35): 생성 글이 달라지는 비교는 개발 묶음 라벨을 쓸 수 없다(위 셋째 문단). 추천은 짝 라벨 소량(두 갈래 같은 조각 짝을 감사자가 라벨) — 표본 크기·감사 부담이 사람 값이라 researcher 제안 꼴로 올린다. 고르기 전에는 생성 칸 비교를 채택률·토큰·망침 감도만으로 「참고」로 보고하고 채택 결정은 단계 4 로 미룬다. 〔판 4〕 §E9.10 (다) 「생성 칸 비교」·§E10 Q-E16. 〔판 4.1〕 짝 라벨 도구마다 40쌍(D2-0478 ③).
  5. **채택 기준 값의 config 자리**(Q-E12): 비열등 폭(D2-0471 ②)·멈출 기준(D2-0468 ①)·정답 감사 상한과의 관계(D2-0473 ② — 둘 다 문)를 config 주석 제안 블록으로 먼저 둠(조율자). 〔판 4〕 주석 블록 제안문 = §E9.10 (라).
  6. 두 도구의 `pmodel status` 낡음 0·승인 대기 0(§E7.6·D2-0475). 판정 재실행 명령(③)을 공통 틀 위에 지으려면 공통 명령 틀 이전(위 표)이 먼저 끝나는 것이 순서상 맞다(권고 — 막음 조건은 아님). 〔판 4〕 공통 명령 틀 이전은 끝났다. 다만 gc-6 이 두 도구 소스를 바꿨으므로 기준 장부·파일럿 산출의 낡음 표시를 `pmodel status` 로 다시 본다 — 기준 장부를 `rejudge` 의 입력으로 읽을 때 낡음이 막는지가 §E9.10 (마) 첫 확인. 〔판 4.1 — GE76〕 파일럿 두 단계(`rephrase_pilot`·`qagen_pilot`)는 gc-6 뒤 「낡음: 코드 판 변경」이다 ㉡(감사 GE76) — 이 조건을 그 두 단계에는 **「낡음을 장부에 적고, 기준 장부는 판 번호 고정(`@v26`·`@v30`)으로 읽음」**으로 바꾼다(다시 돌리면 기준 장부가 바뀌어 단계 3 전체가 흔들림). 그 밖의 앞 단계는 낡음 0·승인 대기 0 그대로.
- 조건(D2-0471 ②): 고쳐 쓰기 횟수·후보 수를 양쪽 같게. 채택 = (채택률 차 ≥ −폭₁) ∧ (결함률 차 ≤ +폭₂) ∧ (비용 감소). 〔판 4.1 — GE77〕 이 식은 비용 절감 갈래의 규칙이다. 품질 개선 갈래는 (채택률 차 ≥ −폭₁) ∧ (결함률이 기준보다 낮음, 보수 끝) ∧ (비용 ≤ 상한)(D2-0479 ①) — 정본은 §E9.10 (다). 폭₁·폭₂ 는 config 값(D2-0471 ② 의 3%p·5%p ㉡ — 이 문서에 값을 복제하지 않고 키를 제안, Q-E12). 개발 묶음으로 고른 갈래가 과적합인지는 단계 4 새 표본으로 한 번 확인한다(D2-0468 ②).

### E9.3 단계 1 파일·함수 지도

| 지금 ㉠ | 갈 곳 | 비고 |
|---|---|---|
| `gencore.canonical`·`sha_hex`·`norm_cmp` | `canon` | |
| `gencore.GenError`·`TransportFailure`·`AuthFailure` | `errors` | |
| `gencore.EndpointInfo`·`endpoint_from_env`·`ENDPOINT_ENV`·`PAIRED_ENDPOINT_ENV`·`RESERVED_REQUEST_FIELDS`·`extra_body_of`·`paired_choice` · 두 `cli._endpoint_probes` | `endpoint`(`roles_from_env`) | 단계 1 은 지금 env 둘만 읽음 |
| `gencore.Engine`·`EngineResult`·`HttpEngine`·`FakeEngine`·`FakeKnobs` | `transport`(`HttpEngine`·`ReplayEngine` 새)·`fake`(`FakeEngine`·`FakeKnobs`) 〔판 3 — 구현 이름〕 | qagen `fakeqa.py` 는 도구에 남아 `QagenFakeEngine`(하위 클래스) |
| `gencore.normalize_request`·`call_key`·`http_body` · `lc_to_openai`·`raw_to_ai` 의 메시지 규칙 | `request` | LangChain 메시지 객체를 거치지 않고 OpenAI 꼴 dict 로 바로 |
| `gencore.CallCtx`·`CallResult`·`CallLedger`·`seed_for` | `ledger` | 기록 줄 꼴 그대로 |
| `gencore.make_chat_model`·`ModelTrace`·`ensure_profile`·`_lc_tool`·`run_agent`·`DEFAULT_AGENT_TOOLS`·`PROFILE_KEY` | **없앰** → `cells/tool_loop.py`(`own`) | 「마지막 차례 최종 답 강제」·「허용 밖 도구 누수 차단」은 `own` 이 함. (판 1 의 `gencore.GenChatModel` 은 코드에 없는 이름 — `make_chat_model` 이 만드는 대화 모델 ㉠) 〔GE13〕 |
| `gencore.run_single` | `cells`(단일 호출) | |
| `gencore.ToolSpec`·`AgentRun` | `registry.LlmTool`·`cells.LoopResult` | 도구 정의 바이트는 단계 1 에서는 코드 그대로(단계 2 에 파일로) |
| `gencore.Skill`·`load_skill`·`compose_system_prompt` | `pack` | 단계 1 은 지금 `skills/` 자리 그대로 읽음 |
| `gencore.clean_generated`·`is_refusal`·`is_empty_form`·`think_leak`·`_emitted_chars`·`BOILERPLATE_*` | `cleanup` | 검사 id `c1.*` 그대로 |
| `gencore.verify_quote(s)`·`snap_quote`·`snap_judge_quotes`·`find_norm`·`norm1`·`verify_quotes_tool` | `quotes` | |
| `gencore.check_judge`·`check_judge_snapped`·`JudgeResult`·`c1_summary_text` | `cells/judge` | 점검표 상수는 단계 1 에선 사본 안에 남김(단계 2 에 묶음으로) |
| `gencore.JUDGE_SAMPLING`(판정·왕복·망침 칸 샘플링 계약 상수 — 생성 공통 §G5.3) · `gencore.CELLS`(호출 칸 이름) | `cells/judge` · `cells`(칸 이름 표) | 요청 바이트를 정하는 엔진 상수 — 엔진 tree_digest 로 `unit_key` 에 듦(§E7.3) 〔GE21〕 |
| `gencore.run_state_machine`·`run_units`·`GenAttempt`·`C1Result`·`JudgeOutcome`·`UnitOutcome`·`c2_dict` | `flow` | |
| `gencore.gen_measures`·`commit_outcomes`·`secrets_problems`·`quantiles`·`usage_of`·`pct` | `measures`·`output` | |
| `gencore.PurposeSpec`·`register_purpose`·`check_purpose`·`PURPOSES_OPEN`·`PURPOSES_RESERVED` | `registry`(단계 2 에 묶음 `purpose` + 어휘 `PURPOSES` 로, 「열림」 상수 없앰) | 〔GE11〕 |
| 조사 P 실험 `chains.py`·`exp_parity_lib.py`·`exp_ownloop.py`(저장소 밖 임시 폴더 — 사라질 수 있음) | `testing/chains`·`testing/replay_diff` + `packages/pmodel-gen/tests/test_replay_chains.py` | 이행 회차 첫 일로 옮김. 사본에 안 실림 |
| 도구 `units.harness_version`(`"deepagents-<판>"`) | `own` 반복의 `version` | 값 바뀜 — §E9.5 ① |
| 도구 `cli.engine_versions`(deepagents·langchain* 판) | 그 칸을 뺌, `gencore` 판·사본 지문 더함 | §E9.5 ② — derivation_key 입력이라 산출 정체가 바뀜(§E7.3) |

### E9.4 단계 2 파일·함수 지도

조사 P §3.11 표를 그대로 따르되, 아래만 다르다.
- `_frame.py`·`toolspec.py` 는 **옮기지 않는다**(§E1 범위 밖).
- rephrase `units.py` → `plugins.py`: `assign`·`styles_for`·`Unit`·`take_spread`·`stratum_of`·`neighbor_index`·`law_name_table`·`run_fact_checks`·`diversity_of`·`c1_of`·`checklist_block`·`speech_level_of`·`pick_break_kind`·`build_cpt_piece`·`recorded_below_floor`·`neighbor_tool`·`check_draft_tool`·`law_name_tool` · **`explain_failures`·`feedback_of`·`c2_failed_items`·`c2_feedback_of` → `feedback` 플러그인** 〔GE6〕 · `rpcheck.py`·`sentcheck.py`·`textcheck.py`·`diversity.py` 는 `rp.*` 검사·고르기 플러그인 모듈로 자리만(검사 id 그대로).
- rephrase `units.py` → 엔진: `gen_attempt`·`judge_text`·`gen_nbest`(순위 규칙은 엔진, 점수는 `select` 플러그인)·`process_unit`·`run_probes`·`probe_order`·`unit_key_fn`·`RunEnv`·`user_prompt` 의 틀.
- qagen `units.py`(66 정의 ㉠) → `plugins.py`: 자리·주제·이름 키·형식 검사·응용 방향·근접 중복·망침·레코드 / 엔진: `gen_attempt`·`roundtrip`(→ `solve`+`verify`)·`judge_candidate`·`process_slot`·`run_probes`·`unit_key_fn`.
- qagen `qakit.py`·`reccheck.py`·`factmeasure.py` → `qg.*` 플러그인 모듈(qakit 은 등록표를 import 하지 않고 `plugins.py` 가 감쌈 — derive 사본은 아직 없음 ㉠) · **`feedback.py` → `feedback` 플러그인** 〔GE6·GE16〕 · `qakit.roundtrip_match` 본체 → `pmodel-verify` `qa-roundtrip-1`.
- `gencore.RJ_*`·`QJ_*` 상수 → 각 묶음 `checklists/judge.yaml`(글 바이트 그대로).
- 출력 스키마·LLM 도구 정의 → 기준 장부의 요청에서 뽑아 `schemas/`·`tools/`(뽑는 명령 `pmodel_gen.devtools pack extract --from <장부> --tool <도구>` — 개발 명령, `pack.yaml extracted_from` 에 장부 content_id·뽑은 호출 수를 씀) 〔GE26〕.
- 레코드 짓기의 꼴별 매핑은 `forms.yaml` 이 아니라 `record.yaml forms:` 로 〔GE21〕.

### E9.5 재생 동등성(② 단계) — 미리 적는 차이 목록(deepagents 를 빼면서 바뀌는 것)

**바뀌어도 되는 것**(대조 스크립트가 이 칸만 빼고 바이트 대조) 〔GE12〕:

| # | 칸 | 단계 | 왜 |
|---|---|---|---|
| ① | `unit_key` 값 — 레코드 `gen.unit_key`·단위 줄·호출 기록 줄의 `unit_key` | 1·2 | `harness.version` 이 `deepagents-0.7.32` ㉠ 에서 `own-1` 로(단계 2 에선 식 자체가 판 2 로). 호출 기록은 캐시로 재생해도 맥락 칸(`unit_key` 등)을 이번 실행 값으로 덮으므로 함께 바뀜 ㉠(`CallLedger._finish`) |
| ② | **레코드 `meta.gen.harness.version`** · 단위 장부·`units.json` 의 `harness.version` | 1·2 | 위와 같음 — 판 1 목록에서 레코드 쪽이 빠졌었음 |
| ③ | `engine_versions`(manifest·`units.json`) | 1·2 | deepagents·langchain* 판이 빠지고 `gencore` 판·사본 지문이 들어감 |
| ④ | **레코드 `gen.engine{name, version}`**(지금 레코드에 있음 ㉠ — rephrase `units.py` 1295행) · `units.json` 의 `replayed_from` | 1·2 | `openai_http` → `replay` |
| ⑤ | derivation_key·run_key·content_id·산출 경로 id | 1·2 | 소스·`engine_versions` 가 바뀜(당연) |
| ⑥ | measure 중 `calls{sent, cached_reuse}`·시간·지연 | 1·2 | 모두 캐시 재생 |
| ⑦ | (실제 끝점으로 돌릴 때만) `units.json` 끝점 사실(`endpoint`·`judge_model.endpoint` 의 `models_sha256` 등) | — | `replay` 는 기준 값을 그대로 돌려주므로 같아야 함 — 실제 끝점 재확인 run 에서만 차이 허용 |
| ⑧ | `checker_version` 꼴(`ck-…`)·`units.json` 머리의 `pack`·`skills[]` 자리 | 2 | 식이 바뀜(§E7.3) |
| ⑨ | **레코드 새 칸 `gen.pack`·`gen.gencore`** | 2 | 타입 사전 제안 §E11 ① |
| ⑩ | **`contract_version` 1 → 2**(manifest·`units.json`) | 2 | §E9.7 |
| ⑪ | **레코드 `gen.harness.runner`** · 단위 장부의 `harness.runner` 〔판 3〕 | 2 | 판 2 식 `harness{kind, runner, version}`(§E7.3) — 기준 장부에는 `runner` 칸이 없음(`replay_diff.py:40` — 단계 2 회차 요청) |
| ⑫ | **`units.json` 머리 새 칸** `pack`·`plugins`·`gencore`·**`verifiers`**(검증기 `이름-판`·소스 sha256 — 문답) · `replayed_from` 〔판 3〕 | 2 | ⑧·④ 의 구현 이름(`replay_diff.py:47`) — `verifiers` 는 검증기 정본 이동(§E6)으로 생김 |
| ⑬ | **measure `qagen.judge_probe` 의 칸 `caught_by_kind`**(망침 갈래별 잡은 수) 더해짐 · measure `<도구>.pack` 새로 〔판 3〕 | 2 보완 · 2 | 엔진 공용 망침 칸(`run_pack_probes` — `packflow.py:1019`)이 다르게쓰기와 같이 내는 값. **더해진 칸 이름만** 허용하고 나머지 칸 값은 같아야 함(`replay_diff.ALLOWED_MEASURE_ADDED`, `:59`) |

**같아야 하는 것**(하나라도 다르면 실패, 첫 차이 차례를 `ChainDiff` 로 찾음): 모든 호출의 `call_key`, 사슬 차례 수, 단위 상태·**탈락 이유 이름**(검사 id 그대로 — 〔GE1〕), 산출 레코드의 글·필드(위 칸 제외), 손실 장부, 판정 결과·인용, 망침 표본 결과, **후보 여럿의 고른 후보 번호·후보별 호출 열쇠(배정 글 「#c{j}」 시드 규약 — §E3.1)** 〔GE7〕, measure 키 이름.

**바이트를 맞추려고 구현자가 반드시 볼 곳**(LangChain 경로가 하던 일 — 기준 장부에서 확인해 그대로 재현하거나, 재현이 불가능하면 그 차례 수를 세어 차이 목록에 더하고 사람에게 보고):
- 도구 인수 직렬화(장부는 `canonical` — 조사 P §2.5 ①) · 빈 응답 글의 `None`/빈 문자열 · 도우미 차례의 `content` 칸.
- 한 차례에 도구를 둘 이상 부른 경우의 실행·메시지 순서(조사 P §2.5 ③).
- **도구가 예외를 냈거나 인수가 스키마에 안 맞을 때 모델에게 돌려준 글 꼴**(LangChain 이 짓던 글) — 기준 장부에서 그런 차례를 세고, 그 글을 `own` 이 같은 꼴로 짓게 함.
- 최종 답 도구와 다른 도구를 같은 차례에 부른 경우의 처리.
- 마지막 차례 강제·글로만 답한 뒤 강제(판 2.1)의 차례 셈.
- 판정 칸 `verify_quote` 의 결과 글(여럿 인용 한 호출 꼴 — 판 2.4).
- 생각 칸(`reasoning_content`)을 다음 요청에 되돌려 보내지 않음(지금 장부 꼴 — 조사 P §0 ② ②).
- 끝점 0번 검사 호출(칸 `probe`, `unit_id` null)이 `reuse` 에서 나오는지(§E2.5).

**precheck `env.no_tracing`**: LangSmith 를 안 쓰게 되어 뜻이 없어지지만 단계 1 에서는 이름을 남기고 언제나 통과로 두었다 — **계약 판 2(단계 2)에서 지웠다**(두 도구 `tool.toml [precheck] items` 에 없음 ㉠, 커밋 `b5952aa` 주석 정리) 〔판 3〕.

### E9.6 시험 597개를 옮기는 법

지금 두 도구 시험 함수 597개 ㉠(rephrase 319 · qagen 278 — `def test_` 셈). 파일 이름으로 가른 어림(함수 단위 분류는 이행 회차가 다시 셈):

| 갈래 | 파일 ㉠ | 수 ㉠ | 갈 곳 |
|---|---|---:|---|
| 도구 고유 규칙(순수 함수) | rephrase `test_pure`·`test_pass_rate_pure`·`test_success_pure`·`test_fc7`·`test_fc9`·`test_fc10`·`test_diversity`·`test_recheck_style`·`test_v212`·`test_v213` · qagen `test_pure`·`test_case_facts`·`test_cpt_criteria`·`test_target_selection`·`test_tuning`·`test_v31~v34` | 198 + 219 | **도구에 남음**. 단계 1 은 호환 껍데기로 import 그대로. 단계 2 에서 `factcheck` 시험(`test_fc*` 등)은 Q-E5 자리로 한 벌만 |
| 엔진 동작(장부·판정·교차 판정·출력 상한·비용·비교) | rephrase `test_engine`·`test_cross_judge`·`test_judge_max_tokens`·`test_judge_cost`·`test_compare` · qagen `test_cross_judge`·`test_judge_max_tokens` | 74 + 23 | 두 도구에 겹친 것(`test_cross_judge`·`test_judge_max_tokens`)은 **엔진 시험 한 벌**로 `packages/pmodel-gen/tests/`, 도구에는 그 도구 묶음으로 도는 종단 한 건씩만 |
| 종단(가짜 끝점) | rephrase `test_generate`·`test_pass_rate_gen`·`test_success_gen` · qagen `test_generate` | 47 + 36 | 도구에 남음 |
| 틀 고유 — **지움·고침**(목록을 이행 보고에 적음) 〔GE12〕 | ⓐ rephrase `test_engine` 의 deepagents 비공개 이름 시험(`_FS_TOOL_ORDER`) ⓑ rephrase `test_engine.py` 266~270행 `test_chat_model_refuses_tools_outside_allowed_list`(`langchain_core.tools` import·`G.make_chat_model`) ㉠ → `own` 의 「허용 밖 도구 차단」 시험으로 바꿈 ⓒ `harness.version == "deepagents-0.7.32"` 단언 — rephrase `test_generate.py` 78행 ㉠ · qagen `test_generate.py` 163행 ㉠ → `own-1` | 소수 | 지움·고침 |
| 사본 동일성 — **단계 2 에서 고침** 〔GE9〕 | qagen `test_pure.py` `test_shared_modules_identical`(63행 ㉠ — `gencore.py`·`factcheck.py` 를 두 도구 바이트 대조) · 계약 RP-10·QG-10 | 1 + 계약 둘 | `gencore.py`·`factcheck.py` 를 빼고 `_vendor/pmodel_gen` 사본 시험(§E7.1)으로 — `_frame.py`·`_vendor/manifest.py` 대조는 그대로 |

- 절차: 단계마다 시작 전에 두 도구·`packages` 시험 **기준선(통과·실패 목록)을 파일로** 떠 둔다 → 끝에 「옮긴 수 + 남은 수 + 지운 수(목록) = 597」 대사와 「기준선 대비 새 실패 0」을 보고한다.
- 시험 환경: 순수 시험은 메인 `.venv`(파이썬 3.14 — langchain 없음 ㉠)에서 돈다. 엔진 사본은 import 만으로 생성 전용 의존을 요구하지 않아야 함(`httpx` 늦은 import 규칙 — §E7.1 ⑥).

### E9.7 `tool.toml`·명령·measure·오류 이름 호환

〔판 3〕 아래 표의 **단계 1·단계 2 열은 모두 반영됨**(두 도구 `tool.toml` ㉠ — `contract_version = 2`·`[source].include = [src, pack]`·`[engines.replay]`·`[tool] check_prefixes`·`generation_engine = true`·precheck `pack.valid`·`pack.version_bumped`·`pack.output_matches`·`plugins.registered`·`replay.reuse_present`, `env.no_tracing` 없음 · 오류 `pack_invalid`·`pack_version_not_bumped`·`plugin_unknown`·`replay_needs_reuse`·`replay_miss`·`role_model_not_allowed`, `purpose_not_open` 없음 · 파라미터 `loop_runner`). **아직인 칸**: ~~명령 `compare` 의 구현이 엔진 `gencli`·`compare` 로 가는 것~~ 〔판 4 — gc-6 에서 옮김, 단 `compare.same_setup` 은 여전히 `pack.request_digest` 를 보지 않음 ㉠ 엔진 `compare.py:29~39` → §E9.9 ⑩〕, 오류 회복 문구 정본 `errors.ERRORS`(§E9.9 ⑨), 명령 `sheet` 은 두 도구 모두 아직 없음(이 설계 전부터 — `tools/rephrase/tool.toml:18` 「sheet 는 다음 회차」, 그래서 시트 머리 `pack` 칸도 없음), 레코드 새 칸의 타입 사전 반영(§E11).

| 무엇 | 단계 1 | 단계 2 |
|---|---|---|
| `contract_version` | 1 그대로(동작 보존 — 단계 1 은 **추가만**: `replay` 엔진·오류 이름 둘·precheck `replay.reuse_present`·postcheck `replay.sent_zero`. 지우거나 바꾸는 것(`env.no_tracing` 은 이름을 남겨 언제나 통과)은 없다) 〔GE36〕 | **2**(precheck 항목·`[source].include`·열쇠 식을 **바꾸거나 지움**). 승인 대기·실행 중 run 이 없을 때만 올림(run_key 에 듦) |
| `image` | `pmodel/gen-agent` **이름 유지**, 잠금은 §E9.8 | 같음 |
| `[engines]` | `[engines.replay]` 더함 · 파라미터 `engine` 닫힌 목록에 `replay`(새 선택지라 옛 run 동작 불변 — 추가만이라 계약 판 1 유지, §E7.5 〔GE36〕) · **env 로 엔진을 덮어쓰는 길을 없앰**(§E2.5 〔GE37〕) 〔GE2〕 | 같음 |
| `[source].include` | 그대로 | `["tools/<도구>/src", "tools/<도구>/pack"]` |
| `[parameters]` | `harness` 의 `agent` 값은 이름을 두고 뜻만 「LLM 도구 반복 칸(`own`)」으로 — 설명 문구만 바뀜(생성물 재생성) | `loop_runner`(닫힌 목록, 기본 `own`) 더함 · 칸마다 열쇠 쪽 표지(`[parameters]` 생성물의 설명에 함께) |
| 명령 `generate` | 그대로 | 그대로(틀은 `gencli`) |
| 명령 `compare` 〔GE23〕 | 그대로 | 이름·인자·출력 표 꼴 그대로, 구현이 `gencli`·엔진 `compare` 로. **바뀌는 것**: 「같은 설정」 대조(`compare.same_setup`)가 판 2 `checker_version`(`ck-…`)·`pack.request_digest` 를 봄 — 판 1 장부(옛 `checker_version` 꼴)와 판 2 장부를 한 표에 넣으면 `compare_setup_mismatch`(지금 오류 이름 그대로) |
| 명령 `sheet` 〔GE23〕 | 그대로 | 이름·감사 시트 열 그대로(검사 id 를 안 바꾸므로 시트 열 이름 불변 — 〔GE1〕). 시트 머리에 `pack{id, version}` 한 칸 더함 |
| measure 이름 | **그대로**(`<도구>.status`·`.c1_pass_first`·`.calls`·`.tokens_by_cell`·`.judge_probe`…) — 엔진은 앞머리를 도구 이름으로 받음 | 같음 + `<도구>.pack`(묶음 id·판·지문) |
| 오류 이름·회복 문구 | 그대로 + `replay_needs_reuse`·`replay_miss`. 공통 오류의 회복 문구 정본 = 엔진 `errors.ERRORS`, `tool.toml [errors]` 와 같은지 시험이 대조 | `pack_invalid`·`pack_version_not_bumped`·`plugin_unknown`·`role_model_not_allowed` 더함, `purpose_not_open` 지움 |
| precheck 항목 | 그대로(`env.no_tracing` 은 언제나 통과) + `replay.reuse_present` | `pack.valid`·`pack.version_bumped`·`pack.output_matches`·`plugins.registered` 더함, `env.no_tracing` 지움 |
| postcheck 항목 | 그대로 + `replay.sent_zero`. **이름 범위**(계약 시험 `postcheck_coverage`): 타입 경계 검사 ∪ 도구 이름 앞머리 ∪ `artifact.*` ∪ `[tool] check_prefixes`(도구 고유 앞머리 — rephrase `rp`·qagen `qg`·pbench `suite`) ∪ `[tool] generation_engine = true` 인 도구에 한해 엔진 공통 범위 정본 `pmodel_gen/scope.py` 의 이름. 검사 id 자체는 바꾸지 않는다(GE1) 〔GE29〕 | 같음(`calls.paired_routing` 은 이름 그대로 역할 표 대조로 — §E3.6) |
| 산출 타입 | 그대로 | 레코드 `gen.pack`·`gen.gencore` 더함 — types.toml record 문자열 변경 **제안**(§E11 ①) |

### E9.8 생성 환경 잠금 〔GE15〕

- 지금 ㉠: 잠금 파일은 `containers/gen-agent/requirements.lock` 하나(60줄), 그 안에 `deepagents==0.7.32`·`langchain==1.4.7`·`langgraph==1.2.18`·`langsmith==0.14.17` 등 LangChain 계열 12줄과 엔진 의존 넷(`httpx`·`zstandard`·`pyyaml`·`pydantic`)이 함께 있다. 이미지 이름 `pmodel/gen-agent` → 인터프리터는 `pmodel.toml [images."pmodel/gen-agent"] python = "envs/gen-agent/bin/python"` ㉠(기계 값 — spine `executor` 가 읽음, 열쇠 밖).
- 판 1 의 「잠금에서 deepagents·langchain* 만 빼기」는 그 꾸러미들이 끌어온 딸린 꾸러미가 남고, 같은 자리(`envs/gen-agent`)를 갈아 끼우면 단계 1·2 동안 **옛 코드(기준 장부를 만든 커밋)를 다시 돌릴 수 없다**.
- 판 2 절차:
  1. **새 잠금을 엔진 의존 넷에서 새로 짓는다**(빼기가 아니라 처음부터 풀기) — 딸린 꾸러미는 이 넷이 요구하는 것만. 판은 지금 잠금의 같은 꾸러미 판을 그대로 잇는다(`engine_versions` 의 `httpx` 판 등이 derivation_key 에 들어가므로 — §E7.3).
  2. 옛 잠금은 지우지 않고 `containers/gen-agent/requirements.deepagents.lock` 으로 보존, 옛 환경도 다른 경로(예: `envs/gen-agent-deepagents`)로 보존한다.
  3. 새 환경을 새 경로에 짓고 이 기계의 `pmodel.toml [images."pmodel/gen-agent"] python` 만 새 경로로 바꾼다(기계 값 한 줄 — 이미지 이름·`tool.toml` 은 그대로). 옛 커밋을 다시 돌릴 때는 그 한 줄을 옛 경로로.
  4. 옛 환경·옛 잠금은 **단계 2 통과(사람 확인)까지** 둔다. 지우는 것은 그 뒤 조율자 결정.
  5. 새 환경에서 `import deepagents`·`import langchain` 이 실패함을 시험 하나로 확인(의존이 몰래 남지 않게).

### E9.9 설계와 구현이 아직 다른 곳 — 구현이 고칠 것(판 3 · 판 4 닫음 표시) 〔판 3·판 4〕

이 판은 구현이 옳고 설계가 늦은 곳을 설계 쪽으로 고쳤다(§E13.5). 아래는 **설계 쪽 규칙이 맞고 구현이 아직 따라오지 않은 곳**이다 — 조율자가 구현자에게 통지한다. 재생 동등성(② 단계)에는 하나도 걸리지 않는다. 〔판 4〕 공통 명령 틀 이전(gc-6, 병합 `59608c7`)이 ①②③④⑥⑦ 을 이행했다 — 「닫음」 칸의 근거는 master `59608c7` 의 파일:줄 ㉠. ① 의 `errors.ERRORS` 는 이행되지 않아 ⑨ 로 나눴다.

| # | 무엇 | 판 3 때 ㉠ | 고칠 방향 | 판 4 상태 |
|---|---|---|---|---|
| ① | 공통 명령 틀 `gencli`·`compare` ~~, 공통 오류 회복 문구 정본 `errors.ERRORS`~~(→ ⑨) | 없음 — 두 도구 `cli.py`·`checks.py`·`params.py` 가 각자, `scope.py` 는 이름만 | §E2.3 `gencli` 표대로 — 공통 precheck/postcheck 를 이름 → 함수표로 | **닫음(gc-6)** — `gencli.py`·`gencheck.py:630·653`(함수표)·`params.py:110`·`runenv.py:34`·`compare.py`. §E2.3 을 구현 꼴로 맞춤 |
| ② | 모델 역할 상한 검사의 자리 | `units.runtime_of` 가 precheck **뒤**에 `check_role_limits` 를 부르고, 항목 `endpoint.roles` 가 `tool.toml [precheck] items` 에 없음 | precheck 항목 `endpoint.roles` 를 계약에 더하고(추가만 — 계약 판 유지, §E7.5) precheck 에서 같은 함수를 부름 | **닫음(gc-6)** — `gencheck.roles_findings`(`gencheck.py:244`, 함수표 `endpoint.roles`) · `tools/rephrase/tool.toml:125`·`tools/qagen/tool.toml:113` items 에 추가(계약 판 2 유지). 계약 문서 반영 = `docs/tools/rephrase.md` §5·`qagen.md` §8(이 판) |
| ③ | 풀이 칸의 도구 반복 | 선언 검사가 `loop.roundtrip`·`loop.solve` 를 받지만 풀이 칸은 언제나 단일 호출 — 선언이 조용히 무시됨 | 선언 검사가 `pack_invalid` 로 거부(추천) | **닫음(gc-6)** — `pack.LOOP_UNUSED_CELLS = ("roundtrip", "solve")`(`pack.py:65`)·거부(`pack.py:330~334`) |
| ④ | `checks.yaml args` 의 파라미터 참조 검사 | 검사 인수 참조는 실행 때 `getattr` — 오타면 실행 중 예외 | `load_pack(param_names=…)` 가 `checks.yaml args` 참조도 같은 규칙으로 검사 | **닫음(gc-6)** — `pack.py:352~362`(`args` 의 `{param: …}`·`modes_from` 이름 존재) |
| ⑤ | 설계가 이름 붙인 시험 둘 | `test_plugin_reads_params`·`test_llm_tools_pure` 없음 | 엔진 시험으로 더함 | **반 닫음** — `test_plugin_reads_params` 이행(엔진·두 도구 셋 + `testing/params_spy.py`, 면제 규칙은 §E5.1 〔판 4〕). **`test_llm_tools_pure` 는 아직 없음** ㉠(저장소 grep 0) — 단계 3 에서 LLM 도구를 끄면(D2-0471 ①) 필요가 줄지만, 켠 채 남는 도구가 있으면 그 회차에 더함 |
| ⑥ | `units`·`span` 플러그인 꼴 | 흐름 밖 — 도구 cli 가 도구 고유 인자로 부름 | 엔진이 단위 목록을 짓는 자리에서 정해진 꼴로 부르게 | **닫음(gc-6, 꼴은 설계와 다름 → 설계를 구현에 맞춤)** — 첫 인자 `PluginCtx.for_build(params)`(`packflow.py:182~198`), 부르는 자리 = `gencli.run_generate` 가 부르는 도구 훅 `GenTool.prepare`(`gencli.py:609`). 판 3 이 적은 「PluginCtx 없는 꼴」 대신 PluginCtx(rt·unit 없음)로 통일 — 새 생성기는 엔진을 고치지 않고 `prepare` 훅(도구 코드)만 쓴다(§E5.1) |
| ⑦ | 엔진 안 숨은 상한 기본값 | `packflow.DEFAULT_CALL_LIMIT = {gen: 3, judge: 4}` | 값이 비면 `pack_invalid` | **닫음(gc-6)** — `DEFAULT_CALL_LIMIT` 지움, `packflow._call_limit`(`packflow.py:211~217`)이 비면 묶음 오류(precheck `params.decided` 가 먼저 막는 자리) |
| ⑧ | 여러 끝점 읽기 | `endpoint.roles_from_env`·`PMODEL_ENDPOINTS` 없음 | Q-E8 (가) — spine 이 풀이 모델 목록을 넘길 때 | **열림** — RL·평가 생성기 계약 회차(D2-0473 ①) |
| ⑨ 〔판 4〕 | 공통 오류 회복 문구 정본 `errors.ERRORS`(① 에서 나눔) | — | 엔진 `errors.ERRORS` 를 정본으로, `tool.toml [errors]`·도구 `errors.py` 사본과 같은지 시험이 대조(§E9.7 표 「오류 이름·회복 문구」 행) | **열림** — `pmodel_gen/errors.py` 에는 예외 클래스 셋뿐 ㉠, `gencli.main` 은 `GenTool.errors`(도구 사본 — `tools/rephrase/src/pmodel_rephrase/cli.py:369`)를 씀. 다음 엔진 판(단계 3 의 새 오류 이름을 더할 때 함께 — §E9.10 (마)) · **〔판 4.2〕 닫음(gc-7)** — `errors.ERRORS` = 두 도구가 같은 문구로 가진 공통 오류 30개(새 일곱 포함 ㉠)의 정본, 시험 `test_errors_canon` 이 두 `tool.toml [errors]`·`errors.py` 사본과 대조. 도구마다 문구가 다른 다섯(`param_invalid`·`input_invalid`·`pack_invalid`·`pack_version_not_bumped`·`plugin_unknown` — 도구 계약 문서 경로를 가리킴)과 도구 고유 이름은 정본 밖 |
| ⑩ 〔판 4〕 | `compare.same_setup` 이 묶음 지문을 봄(§E9.7 표 「명령 compare」 행) | — | 같은 조건 대조 칸에 `pack.request_digest` 더함 | **열림** — 엔진 `compare.SETUP_KEYS`(`compare.py:29~39`)에 `checker_version` 은 있고 `pack` 은 없음 ㉠. 단계 3 의 `judge_compare` 를 지을 때 함께(§E9.10 (마)) · **〔판 4.2〕 닫음(gc-7)** — `SETUP_KEYS` 에 묶음 요청 지문(`pack.request_digest` — 옛 장부엔 칸이 없어 None 끼리 같음), `judge_compare.same_setup` 은 `checker_version`·`pack.request_digest`·`pack.check_digest` 대조(`variant_digest` 는 갈래마다 달라 뺌) |

### E9.10 단계 3(판정 방식 비교) 준비 설계 〔판 4 · 판 4.1 · 판 4.2〕

〔판 4.2 — GE96〕 **「단계 3」 두 뜻**: 이 절의 「단계 3」은 이행 계획 §E9.2 표의 단계 3(판정·생성 칸 꼴 비교 — D2-0470 순서)이다. 도구 계약 문서·장부의 「생성 엔진 이행 단계 3 회차(공통 명령 틀 `gencli`, 엔진 gc-6)」는 §E9.2 의 「2 남은 일 — 공통 명령 틀 이전」을 부른 회차 이름이라 뜻이 다르다(gc-6 회차 메모의 제목은 이력이라 그대로 둠). 이 절의 회차 0~4 는 단계 3 안의 회차 번호다.

D2-0468 ④(다르게쓰기 판정 방식 셋을 개발 묶음으로 고르고 새 표본으로 확인)·D2-0471 ①②(LLM 도구·판정 반복은 비열등이면 끔, 비열등 폭과 조건)·재감사 GE33·GE34·GE35·GE41·Q-E12·Q-E13 과 §E9.2 「단계 3 시작 조건」 여섯을 구체 설계로 옮긴다. 이 절의 타입·명령·config 는 **제안**이다 — 계약 회차(types.toml·tool.toml·recipe.yaml)와 구현 회차가 옮긴다(§E9.10 (마)). 수치 표기는 머리말 그대로(㉠ 이번에 잰 것 — `work/p3-baseline/audit*`·기준 장부를 파이썬 `Counter` 로 셈).

〔판 4.1〕 사람 결정 **D2-0478**(모델 역할 고정 — 생성 Qwen·판정 gpt-oss, 판정 모델을 바꾸는 갈래 「두 번째 모델」·「두 모델 동시」 삭제, Q-E14 닫힘, Q-E15~Q-E17 확정)·**D2-0479**(품질 개선 갈래 채택 규칙·네트워크 단계 상시 승인·모델 설정 한 쌍 정리)와 조율자 판단 **D2-0477**(Q-E18 닫힘), 감사 [`docs/reviews/2026-11-14_generation-engine-audit-v4.md`](../reviews/2026-11-14_generation-engine-audit-v4.md)(GE50~GE71)을 반영했다. 바뀐 곳은 〔GE번호〕, 목록은 §E13.7.

**한 줄 요약**: 지난 감사 폴더를 도구 명령 `audit_import` 로 **개발 묶음 산출(`gen_audit`)** 로 고정하고 → 명령 `rejudge` 가 기준 장부를 재생해 「판정에 들어간 글」을 뽑은 뒤 그 글과 개발 묶음 글을 **고정한 채 판정 칸만** 갈래별로 다시 돌려 `judge_rerun` 산출을 내고 → 명령 `judge_compare` 가 갈래들을 짝 비교해 채택 규칙(D2-0471 ②·D2-0478 ②④·D2-0479 ①)으로 채택·기각·라벨 더 필요를 적은 `judge_compare` 표를 낸다. **판정 모델은 모든 갈래에서 gpt-oss 하나**(D2-0478 ①) — 갈래는 판정 **방식**만 다르고, 판정 역할 상한 1(§E3.6)은 어느 단계에서도 예외가 필요 없다. 〔GE50〕

#### (가) 개발 묶음 고정 자료 — 타입 `gen_audit`, 명령 `audit_import`

**감사별 구성표**(㉠ — 줄 수·층·감사자·원본은 판 4 를 쓰며 셈. 「일치 결함」 = 두 감사자 모두 결함 — 다르게쓰기 `verdict = fail`, 문답 `strict = fail`. 이 정의로 세면 D2-0468 반성 문구의 수치가 그대로 나온다: audit10 11/40 = 27.5%·audit12 18/40 = 45%·audit9 2/40 = 5%·audit11 1/40 = 2.5%·audit13 4/40 = 10%):

| 감사 | 도구 | 줄 | 감사자 | 층 | 생성 갈래 | 원본 산출(㉠ 대조) | 라벨 꼴 | 일치 결함 | 판정 비교에 쓰는 곳 |
|---|---|---|---|---|---|---|---|---|---|
| audit4 | 다르게쓰기 60 · 문답 60 | 120 | 2 | 판정 통과 30 + 판정 탈락 30(도구마다 — C2 fail 28 · 인용 없음 2) | **섞임**: Qwen 생성·oss 판정 30 / oss 생성·Qwen 판정 30(도구마다) | 못 찾음 — 조각 집합이 다름(`k926570bd`, 나머지 감사는 모두 `k33f8de93`) → 시트 프롬프트 안 글을 그대로 고정 | 다르게쓰기 `rp-v1`(verdict) · 문답 `qa-v1`(옛 기준 — audit6 이 대체) | 다르게쓰기 Qwen 갈래: 통과 15 중 4 · 탈락 15 중 9 | **안 씀 — 재구성 불가** 〔GE54〕: 조각 집합 `k926570bd` 가 기준 장부의 `chunks` 입력에 없어 판정 요청(출처·이웃 조각)을 지을 수 없다 → 행은 산출에 남기되 전부 `buildable = false`(`chunk_absent`). oss 생성 30 은 그와 별도로 `self_judged`(지금 판정 모델이 gpt-oss — D2-0453·D2-0478) |
| audit5 | 다르게쓰기 30 · 문답 60 | 90 | 2 | 판정 통과 45 + 탈락 45 | 다르게쓰기 30 은 모두 Qwen 생성 · 문답은 Qwen 30 / oss 30 | 시트 프롬프트 안 글 | 다르게쓰기 `rp-v1` · 문답 `qa-v1`(audit6 이 대체) | 다르게쓰기: 통과 15 중 1 · 탈락 15 중 14 | 다르게쓰기 30 전부 · 문답은 audit6 라벨로 Qwen 30 만 — 둘 다 재구성 칸(아래 `request`)이 채워질 때만 |
| audit6 | 문답 | 120 | 2 | (행 없음 — audit4 문답 60 + audit5 문답 60 을 새 기준으로 다시 라벨) | 위와 같음 | — (key·시트 없음 — `(sheet, id)` 로 audit4·5 행에 붙음) | `qa-v2`(strict/soft — D2-0464 기준) | Qwen 갈래: 통과 30 중 3 · 탈락 30 중 8 | audit5 문답 행의 **라벨 정본**(옛 `qa-v1` 대신). audit4 몫은 위처럼 재구성 불가 |
| audit7 | 다르게쓰기 | 40 | 2 | 층 칸 없음 — 그룹 넷(구조요약·법령인용·판정재시도회복·기타 각 10)으로 보아 판정 통과분 | Qwen | 시트 프롬프트 안 글(저장 회차가 산출과 글 대조로 확정) | `rp-v1` | 11 | 결함 포착률·정상 통과율(재구성 칸이 채워질 때만) |
| audit8 | 다르게쓰기 | 40 | **1** | **C1 탈락**(시도 0: 29 · 시도 1: 11) | Qwen | 시트 글 | `rp-v1b`(defective/acceptable) | (감사자 1 — 일치 정의 불가) | **안 씀** — 판정에 닿지 않는 층이고 감사자 하나. C1 규칙 측정(D2-0468 ⑤)에서 이미 씀 |
| audit9 | 문답 | 40 | 2 | 판정 통과분 | Qwen | `qagen-pilot…/eebe3d977fe9`(단위 열쇠 40/40) | `qa-v2` | 2 | 결함 포착률·정상 통과율 |
| audit10 | 다르게쓰기 | 40 | 2 | 판정 통과분 | Qwen | `rephrase-pilot…/a604706897ac`(글 40/40) | `rp-v2`(ok/fail) | 11 | 같음 |
| audit11 | 문답 | 40 | 2 | 판정 통과분 | Qwen | `qagen-pilot…/cf024e437a64`(단위 열쇠 40/40) | `qa-v2` | 1 | 같음 |
| audit12 | 다르게쓰기 | 40 | 2 | 판정 통과분 | Qwen | `rephrase-pilot…/5428371705cc`(글 40/40) | `rp-v2` | 18 | 같음 |
| audit13 | 문답 | 40 | 2 | 판정 통과분 | Qwen | `qagen-pilot…/e5a655a6dd3b`(단위 열쇠 40/40) | `qa-v2` | 4 | 같음 |
| audit14 | 다르게쓰기 | 120 | 2 | **판정 통과 80 + C1 탈락 40**(D2-0469 ④ 꼴) | Qwen | **기준 장부의 짝 산출** `rephrase-pilot…/e73261bd7a58`(통과분 글 80/80) · 단위 장부 `e948c598febc` | `rp-v2` | 통과 80 중 12 · C1 탈락 40 중 13 | 통과 80 = **기준 장부 판정 통과분의 표본** → 판정 통과분 결함률의 직접 추정(아래 (다), 표집 가중 〔GE71〕). C1 탈락 40 은 판정 비교 밖 |
| audit15 | 문답 | 120 | 2 | 판정 통과 80 + C1 탈락 40 | Qwen | **기준 장부의 짝 산출** `qagen-pilot…/a8d7992581b5`(단위 열쇠 80/80) · 단위 장부 `3ca83ba5252c` | `qa-v2` | 통과 80 중 5 · C1 탈락 40 중 11 | 같음 |

- **audit14·15 의 자리 — 닫힘(D2-0477)** 〔GE62〕: 두 감사는 D2-0468 ②·D2-0469 순서의 「새 표본 두 감사자 감사 한 번」이었다(결과는 D2-0477 행 ㉡). 그래서 D2-0468 ② 「지난 감사는 고치는 데만」에 따라 **개발 묶음에 넣는다**. 단계 4 는 본 적 없는 새 표본을 다시 뽑는다(D2-0471 ⑤).
- **결함의 정의(설계 범위)**: 라벨 꼴마다 「결함」 대응표를 `gen_audit` 머리(`schemes`)에 둔다 — `rp-v1`·`rp-v2`: `verdict = fail` · `rp-v1b`: `defective` · `qa-v2`: `strict = fail`(`soft` 는 기록만 — D2-0464) · `qa-v1`: 옛 기준이라 판정 비교에 쓰지 않음(audit6 이 같은 행을 새 기준으로 다시 라벨). 「틀린 지식 결함」(D2-0468 ①)을 이유 코드로 더 좁히지 않는다 — D2-0468 반성의 수치가 이 넓은 정의로 셌고(위 ㉠), 이유 어휘가 감사마다 다르다(audit7·8 의 `term_changed`·`fact_dropped` 대 audit10·12·14 의 `fact_changed`·`legal_term_changed`). 좁히려면 사람 결정(지금 안건 없음).
- **판정 비교에 들어가는 라벨 행 수 상한**(판 4 의 260·260 에서 audit4 몫 30 을 뺀 값 — 위 표에서 셈, 저장 회차가 `audit_import` measure 로 다시 잰다) 〔GE54〕: 다르게쓰기 = audit5 30 + audit7 40 + audit10 40 + audit12 40 + audit14 통과 80 = **230 이하**(판정 탈락 층 = audit5 의 15) · 문답 = audit6 의 audit5 몫 Qwen 30 + audit9 40 + audit11 40 + audit13 40 + audit15 통과 80 = **230 이하**(판정 탈락 층 = audit5 몫 — 층별 수는 저장 회차가 잼). 아래 재구성 규칙으로 빠지는 행(`buildable = false`)과 지금 검사기로 C1 을 다시 돌려 탈락하는 행(`c1_excluded`)은 더 빠지고, 둘 다 이유별로 센다.

**재구성 가능 여부(GE54 · 출처 고침 GE75)** 〔GE75〕: 판정 요청을 다시 지으려면 판정 칸이 읽는 칸이 모두 있어야 한다 — 다르게쓰기 `axes{style, audience}`(+ 법령 변형 종류), 문답 `slot{form, answer_span, stratum}`, 그리고 엔진 `GenAttempt` 규약의 나머지 칸(시도 번호·C1 결과). 판 4.1 첫 문안은 이 칸을 「원본 단위 장부의 시도 줄」에서 가져온다고 했으나 **단위 장부에는 그 칸이 없다** ㉡(감사 GE75 — 시도 줄 칸 = `attempt`·`c1`·`c1_failed`·`c2`·`call_keys`·`cleanup`·`text_sha256`·`unit_key`, 다르게쓰기 단위 줄에 문체·대상 없음). 그래서 칸마다 출처를 순서대로 정한다(먼저 찾은 것을 쓰고 `request.sources` 에 적음 — 설계 범위):

| 칸 | 출처 순서 |
|---|---|
| 장부 위치(`unit_id`·`attempt`·`unit_key`) | 원본 단위 장부(`origin_units`)의 시도 줄 — 행의 단위 열쇠(시트 key)와 글 sha 로 찾음 |
| 다르게쓰기 `style`·`audience` | 통과분 산출(`origin_texts` 의 `metadata.gen.style`·`audience`) → 시트·열쇠 파일 칸 → 배정 재계산(`runenv` 의 배정 함수를 원본 run 의 시드·단위 id 로 — 원본 run 의 `resolved_config` 가 있을 때만) |
| 문답 `slot{form, answer_span, stratum}` | 열쇠 파일(`form`·단위 열쇠의 `@시작-끝` 구간) → 통과분 산출 `meta` → 자리 계획 재계산(같은 조건) |
| `judge_input_sha256` | 저장 때는 **비워 둘 수 있다**(`null`) — 기준 장부 항목의 값은 `rejudge` 의 판정 탭이 채우고(`judge_rerun` items), 개발 묶음 전용 항목은 `judge_candidate_of(row)` 가 지은 판정 입력에서 `rejudge` 가 계산 |

못 채우면 `buildable = false` + 이유(`no_origin`·`no_request_fields`·`chunk_absent`·`self_judged`·`label_only`)를 적는다. 감사가 센 칸 있는 곳 ㉡(GE75): audit10·12·14 시트는 문체·대상 둘 다, audit7 열쇠는 문체만, audit5 는 둘 다 없음 — 그래서 audit5·audit7 은 통과분 산출·배정 재계산이 없으면 재구성 불가로 빠질 수 있다(저장 회차가 이유별로 셈). 문답 참거짓처럼 판정 입력이 코드로 바뀐 글인 꼴은, 시트가 바뀐 뒤 글을 보였는지 바뀌기 전 글을 보였는지를 도구 훅이 꼴마다 알고 `judge_candidate_of` 가 바꿈을 두 번 하지 않게 한다 — 모르면 그 행은 `no_request_fields`. `rejudge` 는 `buildable = true` 행만 판정하고 이유별 수를 산출에 남긴다. 「저장 뒤에는 산출만으로」(§E1 ⑨)를 지키려고 재구성 칸을 **저장 때** 채운다.

**행과 기준 장부 항목을 잇는 열쇠(GE53)**: 시트의 글이 판정 칸에 들어간 글과 언제나 같지는 않다 — 문답 참거짓은 거짓 진술을 **코드가 바꾼 글**로 판정에 넣으므로 시트 글의 sha 가 시도 글 sha 와 다르다(감사 GE53 이 센 audit15 의 어긋남 수는 감사 문서를 직접 확인 ㉢). 그래서 행에 **장부 위치**(`origin.unit_id`·`origin.attempt`·`origin.unit_key` — 위 출처 표)를 두고, `rejudge` 는 **장부 위치 (단위, 시도)로 먼저** 잇고, 위치가 없으면 판정 입력 sha(탭이 기록한 기준 장부 값과 행 글로 지은 판정 입력의 sha)로, 둘 다 없으면 개발 묶음 전용 항목으로 둔다. 〔GE75〕 판정 입력 sha 는 저장 때가 아니라 `rejudge` 때 정해진다. 이은 방법별 수를 `judge_rerun` 머리 `counts.joined_by{position, sha, none}` 에 적는다.

**표집 방식(GE71)**: 판정 통과분 결함률은 표본이 통과분을 어떻게 대표하느냐에 달린다. 표집 방식은 감사 폴더에 기록이 없다 ㉠(audit14·15 `key.jsonl` 칸 = `id`·`layer`·`piece`/`key`·`form`·`reasons`). 통과 80 의 층 분포 ㉠: audit14 = 행정규칙 14·법령 10·학술논문 14·판례 13·교재 15·매뉴얼 14(층마다 고르게 — 층화로 보임) · audit15 = 행정규칙 34·매뉴얼 18·교재 15·학술논문 7·판례 4·법령 2(층화가 아님). 그래서 `audit_import` 가 판마다 `sampling{method(stratified|srs|unknown), by, strata{<층>: {sampled, population}}}` 를 적고(모집단 = 원본 단위 장부에서 그 층·그 층위(통과·C1 탈락)의 단위 수 ㉠ 로 셈), `judge_compare` 는 판정 통과분 결함률을 **층 가중**(층 h 의 몫 = 그 갈래 통과분 가운데 층 h 의 수 ÷ 전체)으로 내고 가중하지 않은 값을 나란히 적는다(층화든 단순 무작위든 같은 식이 맞음 — 사후 층화). 라벨 행이 하나도 없는 층은 전체 비율로 채우고 그 층 이름을 적는다(설계 범위).

**타입 문안의 어휘(GE72)** 〔GE72〕: 세 타입의 record·검사 이름에 spine 어휘 시험의 금지 낱말(`verdict`·`judgment`·`judgement` 등 — `packages/pmodel-testing/src/pmodel_testing/static.py:97~99` ㉠)을 쓰지 않는다 — 판정 결과 칸은 `outcome`, 감사 원 라벨은 `raw_label`, 용도는 `purpose(dev|selection)`, 비용은 `tokens_per_item`.

**타입 `gen_audit`(types.toml 제안 — GE41, 판 4.1 고침 〔GE52·GE53·GE54·GE63·GE71·GE72·GE75〕)**:

```toml
[types.gen_audit]
status = "v1-draft"   # 생산자 rephrase·qagen audit_import(엔진 설계 §E9.10 (가)). 판 1(생성 공통 §G9.5)의 같은 이름 「감사 결과 요약」은 구현·등록된 적 없음 ㉠ → 이 뜻으로 가져옴
provenance_class = "synthetic"   # 모델이 만든 글을 담음 — 학습·평가 원천이 아님(평가 원천 금지 목록이 막음). 라벨은 사람이 적었으나 글이 생성물이라 보수 쪽
summary = "사람 감사 묶음 — 고정한 생성 글·출처 조각·판정 요청 재구성 칸·감사자별 라벨·층·표집·원본 산출 계보. 판정 비교(단계 3)·규칙 측정의 개발 묶음(D2-0468 ②). 감사 판(round)마다 구성이 달라 머리에 판 목록을 둠"
files = ["audit.json", "rows/shard_{idx:06d}.jsonl.zst", "labels/shard_{idx:06d}.jsonl.zst"]
record = "audit.json = {tool, purpose(dev|selection), rounds[{round, scheme, reviewers[], n_rows, layers{<층위>: n}, arms{<생성 모델→판정 모델>: n}, chunk_set, sampling{method(stratified|srs|unknown), by|null, strata{<층>: {sampled, population|null}}}, origin[{role(texts|units), content_id|null, matched, why?}], files[{name, sha256, rows}]}], schemes{<라벨 꼴>: {defect_rule, fields[]}}, superseded[{round, by}], counts{rows, buildable, unbuildable{<이유>: n}}} · rows = {row_id, round, sheet_id, unit_id, layer(judge_pass|judge_fail|c1_fail|new_pass|pair|unknown), gen_model, judge_model, text, text_sha256, judge_input_sha256|null, source_text, source_sha256, chunk_id, stratum, style?|form?, origin{content_id|null, unit_id?, attempt?, unit_key?, c1_reasons[]?, c2_outcome?}, request{axes?, slot?, attempt_fields{…}, sources{<칸>: <출처>}}|null, buildable(bool), unbuildable_reason?} · labels = {row_id, round, scheme, reviewer, defect(bool|null), raw_label, reasons[], soft[], note}"   # 〔GE72〕 spine 어휘 시험의 금지 낱말을 쓰지 않음(위 문단)
checks = ["devaudit.fields",          # 머리·행·라벨 키 · rounds 의 n_rows 합 = 행 수 · layers 합 = n_rows · buildable 이면 request 칸이 모두 있음
          "devaudit.labels_join",     # 라벨의 row_id 가 모두 rows 에 있음 · (round, reviewer) 마다 한 행에 한 라벨
          "devaudit.text_sha",        # text_sha256·source_sha256 이 글에서 다시 계산한 값과 같음(judge_input_sha256 은 비어 있을 수 있어 대조하지 않음 — GE75)
          "devaudit.origin_matches"]  # origin.content_id 가 있으면 그 산출에서 같은 장부 위치(unit_id·attempt)의 시도를 찾고 그 시도 text_sha256 이 행과 같음(matched 와 일치)
requires = []
```

- 검사 이름 앞머리는 `audit.*` 가 아니라 **`devaudit.*`** 〔GE52〕 — 두 도구 precheck 에 이미 `audit.forbidden_in_pilot`(파일럿 감사 금지 — 뜻이 다름)이 있어 앞머리가 겹치면 이름 범위 검사가 둘을 가르지 못한다.
- **한 도구에 산출 하나**(`rephrase-dev-audit`·`qagen-dev-audit`): 감사 판이 여럿이어도 소비자는 입력 하나를 받고 판별 구성은 `rounds[]` 가 말한다. 감사가 늘면 새 판(새 content_id) — 불변 규칙 그대로. 라벨을 더 하는 판(새 통과분 추가 라벨 — 층위 `new_pass`, 생성 칸 비교 짝 라벨 — 층위 `pair`)도 같은 길로 새 판이 된다. audit4·5 처럼 두 도구가 섞인 폴더는 도구 몫만 읽는다. audit6 처럼 행 없는 라벨 판은 `(sheet, id)` 로 앞 판 행에 붙고 `superseded[{round: audit4-qa-v1, by: audit6}]` 로 적는다(audit6 「key 없음」 해결 — GE33).
- **명령 `audit_import`**(엔진 `gencli` 공통 명령 — `GenTool.audit_enabled`, 도구 훅 `audit_rows(round_dir, round) → rows, labels` 가 도구별 시트 꼴(다르게쓰기 `original/rewrite`·문답 `question/answer/chunk_text`·옛 `prompt_seen_by_judge`)을 읽음):
  - 입력: `origin_units`(generation_units, many, 선택 — 재구성 칸·판정 입력 sha·장부 위치의 출처) · `origin_texts`(다르게쓰기 `synthetic_text_jsonl`·문답 `synthetic_jsonl`, many, 선택 — 글 sha 로 원본 찾기). 두 타입을 한 역할에 둘 수 없어 역할을 나눴다(GE51 과 같은 규칙). 파라미터: 판 목록 `rounds`(config `synth.generation.dev_bundle.<도구>`) · 감사 폴더 `audit_dir` · 파일 고정 목록 `audit_pins`(아래).
  - 산출: `gen_audit`(역할 `dev_audit`). 원격 호출 0, 네트워크 없음(`[commands.audit_import] network = false`).
  - **경로 자리**: 감사 폴더는 `work/`(git 제외)라 기계 값이다. spine 이 기계 값을 도구 파라미터로 넘기는 길이 있으면 `pmodel.toml`, 없으면 config `synth.generation.dev_bundle.dir` — 계약 회차가 spine 규칙을 보고 고름(Q-E19). 어느 쪽이든 읽은 파일마다 sha256 을 `rounds[].files` 에 남기므로, 저장 뒤에는 `work/` 가 지워져도 산출만으로 판단 근거가 선다(§E1 ⑨).
  - **파일 고정(GE63)**: 감사 폴더 파일은 run_key 밖이라 파일이 바뀌어도 spine 은 같은 run 으로 본다. 그래서 파라미터 `audit_pins{<판>: {<파일 이름>: sha256}}` 를 두어(파라미터라 run_key 에 듦) precheck `devaudit.files_pinned` 가 실제 파일 sha 를 다시 계산해 대조한다 — 다르거나, 고정 목록에 없는 파일이 판 폴더에 있거나, 목록의 파일이 없으면 `audit_source_changed`. 값은 기계 값이라 경로와 같은 자리(Q-E19)에 둔다. 첫 실행 때 목록이 비어 있으면 같은 오류가 계산한 목록을 메시지에 내어 그대로 옮겨 적게 한다(잠금 파일과 같은 방식 — 설계 범위).
  - 판 1 이 적은 길(사람 판정 반입 `pmodel label import` — spine 안건 S-G2, `audit_judgments`)은 **앞으로의 새 감사**(시트 명령 `sheet` 가 생긴 뒤)의 길로 남는다. 이번 명령은 그 길이 없던 때의 지난 감사를 한 번 들이는 길이고, 도구가 시트 꼴을 알기 때문에(어느 칸이 생성 글인지) spine 이 아니라 도구에 둔다(설계 범위 안의 결정).
  - precheck: `devaudit.dir_readable`(폴더·파일 이름 꼴 — 아래) · `devaudit.rounds_declared`(config 의 판 목록이 비지 않음, 이름이 폴더와 맞음) · `devaudit.files_pinned`(위) · 공통(`params.*`·`inputs.manifest`·`upstream.revoked`·`output.*`). postcheck: 타입 checks 넷 + `gen.no_secrets` + `artifact.*`.
  - **파일 이름 꼴(GE66 — ㉠ `ls work/p3-baseline/audit*`)**: `sheet[<n>|_<몫>].jsonl` · `key[_<몫>].jsonl` · `labels[_<몫>]_<감사자>.jsonl`. `<몫>` = 두 도구가 섞인 폴더의 도구 몫 표지(audit4 의 `rp`·`qa` — `sheet_rp.jsonl`·`labels_qa_A.jsonl`). 〔GE80〕 audit5 도 두 도구가 섞였으나 파일 이름에 몫 표지가 없다 — 이때는 열쇠 파일의 `task` 칸으로 도구 몫을 가른다(다르게쓰기 30·문답 60 ㉡ 감사 GE80), `<n>` = 시트 나눔(audit14·15 의 `sheet1~3.jsonl`). 라벨만 있는 판(audit6 — `labels_A.jsonl`·`labels_B.jsonl` 뿐)은 sheet·key 가 없어도 받고 `superseded` 로 앞 판 행에 붙인다. 몫 표지와 도구의 대응(`rp` → rephrase, `qa` → qagen)은 도구 훅 상수(설계 범위).
  - 오류(회복 재료): `audit_source_unreadable`(input — 「감사 폴더 <경로> 의 <파일> 을 읽지 못했습니다: <이유>. 폴더가 지워졌으면 이미 저장한 개발 묶음 산출을 쓰고, 꼴이 다르면 도구 계약 문서의 「감사 시트 꼴」 절을 보고 파일 이름을 맞춘 뒤 같은 명령을 다시」) · `audit_join_failed`(input — 「<판> 의 라벨 <n> 줄이 시트 행과 이어지지 않습니다(id 가 시트에 없음). 감사 폴더의 key·labels 짝을 확인하고, 라벨만 있는 판이면 붙을 앞 판을 config 판 목록에 함께 적은 뒤 다시」) · **`audit_source_changed`**(config — 「감사 폴더 <판> 의 파일이 고정 목록과 다릅니다(<파일>: 고정 <sha 앞 12> → 지금 <sha 앞 12>, 또는 목록 밖 파일 <이름>). 감사를 고친 것이면 새 판 이름으로 적고 고정 목록을 새로 옮겨 적은 뒤 다시. 고정 목록이 비어 있으면 아래 목록을 그대로 옮겨 적으세요: <목록>」) 〔GE63〕.

#### (나) 판정만 다시 하는 칸·명령 — `rejudge`(GE34)

- **판정 입력 뽑기(원격 0)**: `rejudge` 는 기준 단위 장부(`base` 입력 — `generation_units`)를 다시 돌리며 판정 칸에 들어가는 순간마다 `(단위, 시도, 판정 받는 글, C1 결과, 시도 열쇠)` 를 기록한다 — 엔진 `packflow` 의 판정 탭(`PackRuntime.on_judge_input`, `run_pack_unit` 안 `judge()` 가 `_judge_call` 을 부르기 직전). 그래서 「기준 장부의 채택·탈락 글」은 장부가 실제로 판정에 넣은 글 그대로다(정리·고르기·고쳐 쓰기가 재생으로 같게 다시 계산됨 — §E1.1 ②). 기준 장부의 판정 입력 수 ㉠(판정 호출을 단위·시도·시도 열쇠로 묶은 수): 다르게쓰기 366(단위 297 — 채택 127·C2 탈락 103·C1 탈락 67) · 문답 467(자리 589 — 채택 330·C2 탈락 194·C1 탈락 65; 왕복을 통과한 글만 판정에 닿음).
- **기준 재생의 엔진과 파라미터(GE55)**: 기준 장부를 다시 도는 부분은 **언제나 `replay` 엔진**(파라미터 `engine` 과 무관 — 생성·1차 재시도 칸은 장부에서만 답을 받음, `replay_miss` 0)이고, 갈래의 **판정 칸만** 파라미터 `engine`(`openai_http`·`fake`·`replay`)의 실제 엔진으로 간다. 생성 쪽 파라미터(문체·검사 켬 목록·후보 수·판정 칸 상한·시드 등)는 rejudge 파라미터가 아니라 **기준 장부의 `resolved_config` 에서** 읽는다 — 같은 판정 조건을 구성으로 보장(그래서 `current` 가 캐시에 맞음). rejudge 파라미터는 갈래·`limit`·`engine` 과 spine 이 판정 끝점을 넘기는 데 쓰는 `paired_models`·`paired_model_specs` 뿐이고, 후자는 precheck `rejudge.base_params_match` 가 기준 장부 값과 대조한다 — **기준 장부의 생성 모델 열쇠 한 항목**(그 모델의 짝 판정 모델과 그 판정 모델의 요청 칸)만 비교하므로 config 의 짝 표에서 쓰지 않는 반대 방향 짝을 지워도(D2-0479 ③) 걸리지 않는다. 다르면 `rejudge_params_mismatch`.
- **판정 탭이 빠짐없이 뽑았는지(GE55)**: postcheck **`rejudge.base_judge_covered`** — 기준 장부 호출 기록에서 판정·망침 칸(다르게쓰기 `{judge, probe}`, 문답 `{judge, roundtrip, probe}` — 칸 이름은 호출 장부의 `cell` 값 그대로, 계약 회차가 두 도구 장부에서 확인 〔GE79〕)의 호출 열쇠 집합과, 재생 동안 탭이 지나간 판정·망침 호출의 열쇠 집합이 **같아야** 한다(남는 쪽·모자란 쪽 모두 0). 같지 않으면 탭이 어떤 판정 입력을 놓쳤거나 기준 장부와 다른 길로 간 것이다.
- **판정 대상 = 고정 글 목록**: 위 판정 입력 ∪ 개발 묶음 행(`buildable = true` 이고 지금 검사기로 C1 을 다시 돌려 통과한 것 — 탈락 행은 `c1_excluded` 로 세고 뺌). **항목 열쇠(GE53)**: 기준 장부 항목 = 장부 위치 `(unit_id, attempt)`(시도 열쇠 = 장부의 `unit_key` — GE75), `item_id = sha256(unit_id, attempt, judge_input_sha256)`(판정 입력 sha 는 탭이 기록). 개발 묶음 행은 (가) 의 잇기 규칙(장부 위치 → 판정 입력 sha → 없음)으로 기준 장부 항목에 붙고(audit14·15 통과분 — 라벨이 그 항목에 붙음), 붙지 않으면 개발 묶음 전용 항목(`item_id = sha256(unit_id, "-", judge_input_sha256)`). 고쳐 쓰기·후보 고르기는 하지 않는다 — **D2-0471 ② 「고쳐 쓰기 횟수·후보 수 양쪽 같게」는 모든 갈래가 같은 고정 글을 한 번씩 판정하는 것으로 지킨다**(precheck `judge_compare.no_rewrite`). 개발 묶음 전용 항목의 판정 요청은 행의 `request` 칸으로 짓는다(도구 훅 `judge_candidate_of(row) → GenAttempt` — GE54).
- **판정 갈래**(config `synth.generation.judge_compare.arms` — 갈래 이름 → `{mode, kind, tools?}`; (라)). **판정 모델 칸은 갈래 표에 두지 않는다** 〔GE59〕 — spine 은 판정 끝점을 `paired_models` 로만 넘기고(`compute`·env `PMODEL_PAIRED_ENDPOINT`), 판정 모델의 정본은 `synth.generation.cross_judge.pairs`(D2-0478 ① 뒤 「Qwen → gpt-oss」 한 쌍 — D2-0479 ③)다. 갈래 이름 = `mode` 값(D2-0478 뒤 갈래와 방식이 1:1).

| 갈래 | 판정 방식 | 종류(`kind`) | 도구 | 엔진에서 바뀌는 것 |
|---|---|---|---|---|
| `current` | 지금 — 판정 에이전트 반복(`loop.judge` 켬, 도구 `read_source`·`read_neighbor`·`verify_quote`(+문답 `get_c1_results`·`answer_span`)) + 코드 인용 재대조 | 기준 | 둘 다 | 없음 — 기준 장부 판정과 요청 바이트가 같아 **기준 장부 항목은 전부 캐시**(보낸 호출 0 — 탭이 맞게 뽑았는지의 시험이 됨) |
| `single` | 한 번 호출 — 같은 점검표·스키마를 구조 출력 한 번으로(`loop.judge.on = false`), 코드 인용 재대조 그대로 | 비용 절감(LLM 도구 끄기 — D2-0471 ①) | 둘 다 | 거의 없음 — `_judge_call` 의 단일 호출 갈래(`packflow.py` `run_single`)가 이미 있음. `judge_items` 가 갈래 방식이 `single` 이면 `loop.judge` 를 끈 채 부른다(묶음 파일은 그대로 — `generate` 지문 불변). 채택되면 묶음 `loop.judge` 에 `on: false` 를 적는 것이 묶음 판 올림(회차 4) |
| `aligned` | 문장 맞대기 — 코드가 원문·다르게쓴 글을 문장으로 나눠 짝 표를 짓고(결정적), 판정은 짝마다 결함 여부를 한 번 호출로 | 품질 개선(D2-0468 ④·D2-0479 ①) | 다르게쓰기만(D2-0468 ④) | 묶음 판정 변형 자리 `pack/judge_variants/aligned/`(아래 GE68) + 요청 쪽 `context` 플러그인 `rp.align`(문장 나누기는 지금 `sentcheck` 재사용) |

- **지운 갈래(D2-0478 ①)** 〔GE50〕: 판 4 의 `second`(같은 방식을 두 번째 판정 모델로)·`both`(두 모델 동시 = 둘 다 통과해야 통과)는 지웠다. 그래서 판정 역할 상한 1(`ROLE_LIMITS.judge = 1`)은 비교 단계에서도, 채택 뒤 대량 생성에서도 예외가 필요 없다. 판 4 의 「AND 합침」·`and_member`·`combine`·「단독 채택 불가」 표시와 그 근거 문단은 모두 없앴다(문안은 커밋 `b3d3cce`).
- **교차 판정 지킴(precheck `rejudge.cross_model`)** 〔GE50〕: 판정 모델(= `paired_models[기준 장부 생성 모델]`) ≠ 기준 장부의 생성 모델 — 어기면 `judge_self_judging`(config — 「판정 모델 <이름> 이 기준 장부의 생성 모델과 같습니다(교차 판정 — D2-0453·D2-0478). config 의 교차 판정 짝 표를 「생성 Qwen → 판정 gpt-oss」로 맞춘 뒤 다시」). 개발 묶음 행 가운데 생성 모델이 판정 모델과 같은 행(audit4·5 의 oss 생성분)은 오류가 아니라 `self_judged` 로 빼고 센다.
- **입력·출력**(역할 이름 — GE51) 〔GE51〕: 소비 역할 이름은 도구 `tool.toml` 의 `[[consumes]]` 안에서 **명령이 달라도 한 번만** 쓸 수 있고(계약 시험 ㉠ `packages/pmodel-testing/src/pmodel_testing/toolspec.py:210`), 산출 역할과 겹치면 spine 이 parent 를 못 푼다(㉠ `tools/rephrase/tool.toml:80~82` 주석). 지금 두 도구 역할 ㉠: 소비 `chunks`·`registry`·`blocklist`·`eval_index`·`reuse`(generation_units, generate)·`arms`(generation_units, compare — rephrase)·`covered`(qagen), 산출 `pieces`/`items`·`units`·`report`(rephrase). 그래서:

| 명령 | 역할 | 타입 | 개수·필수 | 비고 |
|---|---|---|---|---|
| `rejudge` | `base` | generation_units | 하나·필수 | 새 역할 |
| `rejudge` | `chunks`·`registry`·`blocklist` | source_chunks·id_registry·blocklist | 하나·필수 | **기존 역할에 `commands` 만 더함**(같은 타입) — 기준 장부의 입력과 같은 content_id(precheck `rejudge.base_same_inputs`). **권리 행위(GE78)**: `chunks` 의 `action` 에 `rejudge = "train"` 을 더함 — 판정 비교의 결과가 학습 재료를 고르는 규칙이 되고 원문을 `generate` 와 같은 끝점에 보내므로 `generate` 와 같은 행위로 봄(보수 쪽 — 설계 범위). `audit_import`·`judge_compare` 는 원문 조각을 읽지 않음 |
| `rejudge`·`judge_compare`·`compare` | `audits` | gen_audit | many·선택 | 한 항목(`commands` 셋) — rephrase 의 비어 있던 `audits` 파라미터를 되돌림(`tools/rephrase/tool.toml:87` 주석의 약속), qagen 은 새로(`compare` 없이 둘) |
| `rejudge` | `judge_reuse` | judge_rerun | 하나·선택 | 판 4 의 `reuse`(generation_units 또는 judge_rerun)는 **한 역할에 두 타입이라 불가** → 갈래 사이 캐시는 새 역할로. 기준 장부 캐시는 `base` 가 이미 줌 |
| `judge_compare` | `judge_arms` | judge_rerun | many·필수 | 판 4 의 `arms` 는 rephrase `compare` 의 `arms`(generation_units)와 겹침 → 새 역할 |
| `judge_compare` | `base` | generation_units | 하나·필수 | `rejudge` 와 같은 항목(`commands` 둘) |
| `audit_import` | `origin_units` · `origin_texts` | generation_units · 도구 산출 타입 | many·선택 | (가) |
| 산출 | `dev_audit` · `rerun` · `judge_report` | gen_audit · judge_rerun · judge_compare | — | 기존 산출 역할(`pieces`·`items`·`units`·`report`)과 겹치지 않음. **계보·등급(GE83)**: `dev_audit` = synthetic, parents `origin_units`·`origin_texts`(둘 다 optional, `carries_rights = false` — 감사 글은 학습으로 넘어가지 않음) · `rerun` = synthetic, parents `base`(false)·`chunks`(**true** — 원문 조각 권리를 이음)·`registry`·`blocklist`(false)·`audits`·`judge_reuse`(false, optional) · `judge_report` = derived, parents `judge_arms`·`audits`·`base`(모두 false) |

  파라미터: `judge_arm`(config `arms.<이름>` 의 `{mode, kind, tools?}` — 레시피 단계마다 경로 하나, 회차 1 의 레시피 초안) · `limit` · `engine` · `model`(spine 의 모델 갈래 펼치기 `each_model` 이 넣음 — 이 값이 있어야 spine 이 생성·짝 끝점 env 를 넘긴다 ㉡ 감사 GE74, `runner.py:221~231`) · `paired_models`·`paired_model_specs`(spine 이 `paired_models[model.name]` 으로 판정 끝점을 고름 — 위 대조). 나머지 판정 칸 값은 기준 장부에서. 〔GE74〕 precheck `rejudge.base_params_match` 는 `model.name` = 기준 장부의 생성 모델인지도 본다. 소비 역할은 모두 같은 이름의 파라미터로도 선언한다(spine 이 레시피 입력 역할을 같은 이름 파라미터로 넘김 ㉡ `recipe.py:375` — GE73).
- **호출 열쇠·캐시**: `call_key` 식은 그대로(요청 본문 바이트 — §E7.3). 기준 장부 항목의 시도 열쇠는 탭이 기록한 장부 값을 그대로 쓰고(`current` 가 캐시에 맞는 이유), 개발 묶음 전용 항목은 지금 코드의 `runenv.unit_key(unit_id, sha256(source_text), assignment)`. 시드는 기준 장부 값으로 지금 규칙(`seed_for`). `aligned` 의 변형 파일은 **`generate` 의 요청 쪽 지문(`request_digest`) 밖**에 두고 `rejudge` 열쇠에만 `variant_digest` 로 넣는다 — `generate` 요청을 짓는 길에 들지 않으므로 §E4.4 경계 규칙(「요청을 짓는 길」)과 맞고, 그래서 채택 전의 시험 변형 때문에 다르게쓰기 묶음 판을 올리지 않아도 된다(`pack.version_bumped` 가 막지 않음 — 설계 범위 안의 결정). 이를 위해 `rp.align` 은 **새 모듈**에 두고 새 등록 모듈에서 등록한다 — 지금 요청 쪽 플러그인 모듈(`plugins_request.py`·`rpreq.py`)을 고치면 그 플러그인들의 import 닫힘 지문(§E5.1)이 바뀌어 `generate` 요청 지문이 흔들린다. 채택되면 그 변형을 `flow.judge` 로 옮기는 것이 묶음 판 올림이다(회차 4). (엔진 판 `gc-7` 자체는 사본 tree_digest 로 `unit_key` 를 바꾸지만, 그것은 지금도 판마다 일어나는 일이고 재생 대조는 `unit_key` 를 허용 칸으로 본다 ㉠ `testing/replay_diff.py:32`.)
- **판정 변형 폴더의 허용 목록과 지문(GE68)** 〔GE68〕: 자리는 `pack/judge_variants/<변형 이름>/` 하나, 들어갈 수 있는 파일은 `prompt.md`·`schema.json`·`checklist.md`·`context.yaml` 넷뿐(그 밖의 파일·하위 폴더는 묶음 선언 검사가 `pack_invalid`). 변형은 `pack.yaml judge_variants.<이름>{prompt, schema, checklist, context}` 로 선언하고 선언과 폴더가 1:1 이어야 한다. `variant_digest` = 그 폴더 파일의 (상대 경로, sha256) 을 경로 순으로 이은 sha256 + 변형이 부르는 `context` 플러그인의 import 닫힘 지문. 이 폴더는 `request_digest`·`check_digest` 의 입력 목록에서 **빼고**(경로 규칙으로 — 파일 이름 열거 아님), `pack.version_bumped` 는 이 폴더만 바뀐 경우 판 올림을 요구하지 않는다. `rejudge.variant_declared`(precheck)가 `mode = aligned` 이면 선언·폴더·플러그인 등록을 함께 본다.
- **갈래 순서와 캐시 사슬**: `current` 를 먼저 돌린다. 문답의 개발 묶음 전용 항목은 왕복 풀이 결과가 장부에 없어 `current` run 이 왕복 칸을 한 번 실제로 부르고(판정 모델 = 왕복 모델 — D2-0453), 다른 갈래는 `judge_reuse = current 의 judge_rerun` 으로 같은 왕복 결과를 캐시로 받는다 — 갈래마다 왕복이 달라지지 않게(판정 칸만 다름).
- **망침 표본 감도** 〔GE65〕: 기준 장부와 같은 고르기 — 채택 단위를 **sha256(`probe:<seed>:<단위 id>`) 순**(같으면 id 순)으로 늘어놓고 앞 `judge_probes` 개(㉠ `packflow.py:1035` `probe_order` — 판 4 의 「id 순」은 틀린 문안), 시드는 기준 장부 값. 같은 망친 글을 갈래마다 판정 → `current` 는 기준 장부 망침 호출이 캐시로 맞음. 망친 글은 갈래 사이 같다(망침 플러그인 결정적).
- **`limit` 과 파일럿(GE58)** 〔GE58〕: `limit` 은 **판정 항목 수**로 정의한다 — 항목을 `item_id` 순으로 늘어놓고 기준 장부 항목·개발 묶음 전용 항목 **각각** 앞 N 개, 망침 표본도 앞 N 개(N < `judge_probes` 일 때). 그래서 `current` 파일럿(N = 20)은 기준 장부 항목 20(캐시 — 원격 0)과 개발 묶음 전용 항목 20(원격)만 보낸다. `limit` 이 걸린 산출은 머리 `limit` 칸에 N 을 적고 `judge_compare` 가 받지 않는다(precheck `judge_compare.no_limit`). 원격 첫 run 은 언제나 파일럿이다(회차 3).
- **원격 호출**: 판정 끝점 하나(`[commands.rejudge] network = true`, 끝점만 — 레시피 단계를 `compute.network_stages` 에 더하는 것은 D2-0479 ② 상시 승인, 회차 1). 갈래당 판정 항목 상한 ㉠ = 다르게쓰기 기준 366 + 개발 묶음 전용 150 = 516 · 문답 467 + 150 = 617(개발 묶음 전용 = 위 230 − audit14·15 통과 80, 재구성 불가·C1 재실행으로 더 줄어듦). 기준 장부의 판정 1회당 호출 ㉠ = 다르게쓰기 2.41(883/366) · 문답 1.77(825/467) — `single`·`aligned` 는 1. `current` 의 기준 장부 항목은 0. 〔GE79〕 문답의 1.77 은 판정 칸만의 값이고 왕복 호출(기준 장부 525 ㉡ 감사 GE79)은 따로 든다 — 개발 묶음 전용 항목의 원격 호출 어림에는 왕복을 더한다.
- **타입 `judge_rerun`(제안)** 〔GE52·GE53·GE55·GE58·GE59·GE67·GE72·GE75〕:

```toml
[types.judge_rerun]
status = "v1-draft"   # 생산자 rephrase·qagen rejudge(엔진 설계 §E9.10 (나))
provenance_class = "synthetic"   # 호출 기록이 생성 글을 담은 요청 본문을 그대로 가짐 — 학습·평가 원천이 아님(GE67)
summary = "판정만 다시 한 장부 — 고정한 생성 글(기준 장부 판정 입력 + 개발 묶음 행)마다 판정 갈래 하나의 결과·호출. 생성 호출 없음, 학습 재료 아님"
files = ["rejudge.json", "items/shard_{idx:06d}.jsonl.zst", "calls/shard_{idx:06d}.jsonl.zst"]
record = "rejudge.json = {tool, contract_version, arm{name, mode, kind}, judge_model{name, family, served_model, license, request_fields}, items_digest, limit|null, base{content_id, checker_version, gen_model}, audits[{content_id}], checker_version, pack{id, version, request_digest, check_digest, variant_digest?}, gencore{version, tree_digest}, harness, counts{judged, pass, fail, incomplete, c1_excluded, unbuildable{<이유>: n}, joined_by{position, sha, none}}, tap{base_judge_keys, seen_judge_keys}, probe{n, caught, caught_by_kind}, calls{sent, cached}} · items = {item_id, origin(base|audit|both), unit_id, attempt?, unit_key?, judge_input_sha256, text_sha256, row_ids[], c1{passed, reasons[]}, outcome(pass|fail|incomplete), reasons[], checklist[], quotes_ok, call_keys[], tokens{prompt, completion, reasoning}, latency_ms} · calls = generation_units 의 calls 꼴 그대로"
checks = ["rejudge.fields", "rejudge.items_order", "calls.fields", "calls.keys_resolve", "calls.single_model"]
requires = ["rejudge.no_gen_calls",          # 소비자(judge_compare): calls 에 cell = gen 이 하나도 없음(생성 글 고정)
            "rejudge.base_judge_covered",    # 소비자: 판정 탭이 기준 장부의 판정·망침 호출 열쇠를 빠짐없이 지남(GE55)
            "rejudge.current_matches_base"]  # 소비자: 갈래가 current 이면 **기준 장부 항목에 대해**(origin base|both — 개발 묶음 전용 항목은 원격이라 제외, GE93) 판정 결과가 장부와 100% 같고 그 항목의 호출 열쇠가 모두 기준 장부에 있음(보낸 호출 0)(다른 갈래는 해당 없음 = 통과)
```

- **postcheck 이름 범위(GE52)** 〔GE52〕: 계약 시험은 postcheck 이름이 타입 경계 검사(checks ∪ requires)·`<도구>.*`·`artifact.*`·도구 `check_prefixes`·엔진 공통 범위(`scope.py` `COMMON_POSTCHECK` 의 정확한 이름) 가운데 하나여야 받는다 ㉠(`toolspec.py:280~311`). 새 이름은 모두 **타입 사전 쪽**에 둔다 — 자기 꼴 검사는 `checks`(`devaudit.*`·`rejudge.fields`·`rejudge.items_order`·`judge_compare.fields`·`judge_compare.recompute`), 하류 소비자가 요구하는 관계 검사는 `requires`(`rejudge.no_gen_calls`·`rejudge.base_judge_covered`·`rejudge.current_matches_base`). 그러면 엔진 `scope.py` 를 고치지 않아도(엔진 사본·판이 흔들리지 않음) 회차 1 계약만으로 이름 범위 검사를 통과한다. `check_prefixes` 에 `rejudge`·`judge_compare`·`devaudit` 을 더하는 길은 쓰지 않는다 — 앞머리 허용은 그 앞머리의 오타를 못 잡는다(GE29 의 목적과 어긋남).
- `rejudge` precheck: 공통(`params.*`·`inputs.manifest`·`upstream.revoked`·`endpoint.*`(판정 역할만)·`endpoint.roles`·`network.endpoint_only`·`pack.valid`·`plugins.registered`·`replay.reuse_present`·`output.*`) + `rejudge.base_same_tool` · `rejudge.base_same_inputs`(`chunks`·`registry`·`blocklist` 가 기준 장부 입력과 같은 content_id) · `rejudge.base_params_match`(위 GE55) · `rejudge.cross_model` · `rejudge.variant_declared` · `rejudge.arm_allowed`(갈래 `tools` 에 이 도구가 있음 — 문답에 `aligned` 를 막음) · `judge_reuse` 가 있으면 `reuse.same_tool`. **실행 첫 단계 검사 `rejudge.base_replays`**: 기준 장부를 재생한 단위 상태·탈락 이유가 장부 단위 줄과 모두 같고 `replay_miss` 0 이어야 판정 탭을 믿는다 — 다르면 지금 검사기가 기준 장부 때와 다르게 판단해 탭이 다른 글을 뽑은 것(오류 `rejudge_base_mismatch`, 판정 호출 전에 멈춤). `checker_version` **문자열** 대조로는 볼 수 없다 — 엔진 사본 tree_digest 가 들어 있어 엔진 판마다 바뀌고(§E7.3), 기준 장부 값은 이행 전 꼴이다 ㉠(§E9.1 `c7ccb544c615+4b5598b7`·`b1794ae73439`). postcheck: 타입 checks + requires 셋 + `gen.no_secrets` + `artifact.*`.
- 오류: `rejudge_base_mismatch`(input — 「기준 장부 <id> 를 지금 코드로 재생했더니 단위 <n> 개의 상태·탈락 이유가 장부와 다릅니다(첫 차이 <단위>: <장부> → <지금>). 검사 규칙이 기준 장부 뒤에 바뀐 것입니다. 바뀌기 전 코드로 돌리거나, 지금 코드로 파일럿을 다시 만든 뒤 그 장부를 base 로」) · **`rejudge_params_mismatch`**(config — 「기준 장부 <id> 는 생성 모델 <이름> 의 판정을 <판정 모델>(<요청 칸>)로 했는데 지금 설정은 <판정 모델>(<요청 칸>)입니다. 판정 조건이 달라 기준 갈래가 캐시에 맞지 않습니다. config 의 교차 판정 짝·판정 모델 요청 칸을 기준 장부 때 값으로 맞춘 뒤 다시」) 〔GE55〕 · `judge_self_judging`(위).

#### (다) 비교 지표와 채택 규칙 — 명령 `judge_compare`

**셈의 단위 = 단위(unit)** 〔GE56〕: 기준 장부에서 판정 입력은 시도마다 하나라, 1차 판정 탈락 뒤 고쳐 쓴 단위는 두 번 판정됐다(다르게쓰기에서 두 번 판정된 단위 수는 감사 GE56 이 셈 — 감사 문서를 직접 확인 ㉢). 판정 입력 단위로 통과율을 내면 두 번 판정된 단위가 두 번 들어가 단위를 섞는다. 그래서 지표는 **단위**로 센다:
- 판정에 한 번 이상 닿은 기준 장부 단위 U_base. 단위 u 의 판정 입력을 기준 장부의 시도 순(a₁, a₂ …)으로 둔다.
- **갈래 X 의 단위 결과 = X 가 통과시킨 첫 시도를 「채택」으로, 하나도 없으면 탈락.** 채택 글 = 그 시도의 글. `current`(= 기준 장부 판정 A0)는 이 정의로 기준 장부 채택과 같다(시험 — `rejudge.current_matches_base`).
- **채택률 = X 가 채택한 단위 수 ÷ |U_base|** (D2-0471 ② 의 「채택률」은 이 한 줄로 정의).
- 치우침 한 가지(설계 범위 — 보고에 수를 적음): 기준 장부가 첫 시도에서 통과시킨 단위를 X 가 떨어뜨리면, 장부에 고쳐 쓴 둘째 시도가 없어 X 에게는 탈락으로 센다(실제 X 로 돌렸다면 고쳐 쓰기 기회가 있었음). 그래서 X 의 채택률은 **낮은 쪽으로** 치우친다 — 채택에 불리한 쪽이라 받아들이고 그 단위 수를 `no_rewrite_lost` 로 적는다. 판정 입력 단위의 통과 몫은 진단 칸(`items_judged{n, pass}`)으로만 남긴다.
- 짝 부트스트랩은 **단위를 재표집**한다(시도·항목이 아님 — 같은 단위의 시도들이 함께 뽑힘), `BOOT_N`·시드는 지금 `compare` 와 같음.

**지표**(갈래 X 마다; 판정 미완 `incomplete` 은 탈락으로 셈 — 지금 동작 `c2.judge_incomplete` 와 같음):

| 지표 | 정의 | 모집단 | 쓰임 |
|---|---|---|---|
| 채택률 | 위 정의 | U_base | 채택 규칙 ① |
| 결함 포착률 | 두 감사자 일치 결함 글 가운데 X 가 탈락시킨 몫 | 라벨 있는 항목(두 감사자가 갈린 글은 뺌 — 뺀 수 보고) | 진단 — 갈래가 무엇을 더 잡고 놓치나 |
| 정상 통과율 | 두 감사자 모두 정상인 글 가운데 X 가 통과시킨 몫 | 같음 | 진단 |
| 판정 통과분 결함률 | X 가 채택한 기준 장부 단위의 채택 글 가운데 일치 결함 몫 — 아래 식, 층 가중(GE71) | U_base 의 X 채택분 + audit14·15 통과분 라벨(+ 새 통과분 추가 라벨) | 채택 규칙 ② · 멈출 기준 참고 |
| 망침 감도 | 망친 글 가운데 X 가 탈락시킨 몫(갈래별·망침 갈래별) | 망침 표본 | 진단(라벨 필요 없음) |
| 비용 | 판정 1회당 토큰(입력·출력·생각 — 호출 장부 `usage`) · **채택 1건당 토큰** = (X 채택 단위들의 기준 장부 생성 토큰 + X 판정 토큰) ÷ X 채택 단위 수 · 판정 1회 시간 p50·p90 | U_base | 채택 규칙 ③ |

- **판정 통과분 결함률의 식**(GE33 「라벨 없는 새 통과분」 — D2-0478 ②④ 로 확정): A0 채택 글의 표본이 audit14·15 통과분 80 이다. X 가 채택한 단위 = (A0 도 같은 글을 채택 — **공통**) ∪ (A0 는 탈락시켰거나 다른 시도를 채택 — **새 통과분**, 수 N_new). 공통 몫의 결함률 d̂_공통 은 audit14·15 통과분 가운데 X 도 같은 글을 채택한 행의 라벨로 층 가중해 낸다(GE71). 새 통과분의 결함 수 D_new 는 라벨이 없다 → d_X = (d̂_공통 × N_공통 + D_new) ÷ N_X 를 **두 끝**으로 낸다: 낙관 끝(D_new = 0)·보수 끝(D_new = N_new). 개발 묶음의 판정 탈락 층 라벨 행(audit5 몫 — 위 (가))에서 「A0 탈락·X 통과」 행의 결함 몫을 참고 추정으로 함께 낸다(작은 n — 참고만).
- **새 통과분 추가 라벨(D2-0478 ②)**: 두 끝이 판정을 가르지 못하면(아래 「사이」) 새 통과분에서 **N_new ≤ 40 이면 전부, 넘으면 40** 을 sha256(`topup:<seed>:<item_id>`) 순으로 골라 두 감사자가 라벨 → `audit_import` 새 판(층위 `new_pass`) → `judge_compare` 다시. 다시 셀 때 D_new 는 전부 라벨했으면 그 수, 40 을 뽑았으면 점 추정 (k ÷ 40) × N_new. 도구마다·갈래마다 따로(감사자 부담 상한 = 40 × 감사자 둘 × 「사이」에 든 갈래 수).
- **결함률 판정 방식(D2-0478 ④ — Q-E17 닫힘)**: 점 추정 + 새 통과분 두 끝 — **구간 끝 규칙이 아니다**. 과적합·추정 오차의 최종 확인은 단계 4 새 표본 감사(D2-0468 ②). 근거 문장 고침 〔GE64〕: 판 4 가 든 「라벨 80 개 결함률 구간 약 ±8%p ㉠(15% 관측, Wilson)」은 **한 갈래 결함률(단일 비율)**의 구간이다. 규칙이 보는 것은 같은 글 위의 **짝 차이**라, 공통 통과분의 라벨은 두 갈래에 똑같이 들어가 상쇄되고 차이의 불확실성은 「X 만 채택」·「A0 만 채택」 글에서 나온다 — 그 몫의 라벨이 적어(새 통과분은 처음엔 라벨 0) 짝 차이의 구간 끝 규칙도 사실상 가르지 못한다. 그래서 점 추정 + 두 끝 + 사이면 라벨을 더하는 규칙이 맞다.
- **채택 규칙**(기준 갈래 = `current`, 값은 config — (라)) — 갈래 **종류**에 따라 둘(D2-0471 ②·D2-0479 ①) 〔GE57〕:
  - **비용 절감 갈래**(`kind = cost` — `single`, LLM 도구 반복을 끄는 판단 — D2-0471 ①): ① 채택률 차의 **짝 부트스트랩 95% 구간 아래 끝 ≥ −폭₁**(단위 짝) 이고 ② 결함률 차 ≤ +폭₂ — **보수 끝으로도 안이면 통과, 낙관 끝으로도 밖이면 기각, 그 사이면 「라벨 더 필요」**(위 추가 라벨 뒤 점 추정으로 판정) 이고 ③ 채택 1건당 토큰이 기준보다 작으면 → **채택**. (D2-0471 ② 의 「비용 감소 필요」는 이 종류에만 적용 — D2-0479 ①.)
  - **품질 개선 갈래**(`kind = quality` — `aligned`): ① 채택률은 위 ① 과 같은 비열등 규칙 이고 ② 판정 통과분 결함률이 **기준 갈래보다 낮음** — **보수 끝으로도 낮으면 개선, 낙관 끝으로도 낮지 않으면 기각, 그 사이면 「라벨 더 필요」**(추가 라벨 뒤 점 추정으로) 이고 ③ 채택 1건당 토큰이 **상한 이하**(상한 값 = config `quality_cost_cap`, 사람 값 — §E10 Q-E20) → **채택**(D2-0479 ①).
  - 여럿이 채택이면(설계 범위): 품질 개선 갈래가 있으면 그것(멈출 기준이 결함률이므로 — D2-0468 ①), 품질 갈래끼리는 결함률 점 추정이 낮은 갈래, 비용 갈래끼리는 채택 1건당 토큰이 작은 갈래, 같으면 결함 포착률이 높은 갈래.
  - 채택률은 단위 수가 커서(다르게쓰기 단위 297·문답 자리 589 가운데 판정에 닿은 것 ㉠) 구간 끝 규칙이 실제로 가를 수 있다.
- **D2-0468 ① 멈출 기준과의 관계**: `judge_compare` 는 갈래별 판정 통과분 결함률(두 끝·점 추정)을 config `quality_target` 과 나란히 적되 **「참고 — 개발 묶음 추정」** 으로만 표시한다. 멈출 기준의 판단은 단계 4 새 표본 두 감사자 감사 한 번(D2-0468 ②·D2-0471 ⑤). 다르게쓰기에서 어느 갈래도 단계 4 기준에 못 미치면 D2-0468 ④ 뒷 문장(과제 단순화)으로 간다.
- **D2-0471 ① 의 귀결**: `single` 이 채택되면 판정 칸의 LLM 도구 반복을 끄고(`loop.judge.on = false`), `aligned` 가 채택되면 변형을 `flow.judge` 로 옮긴다 — 둘 다 묶음 판 올림(회차 4). 판정 모델은 바뀌지 않으므로 역할 상한 예외 안건은 없다(D2-0478 ①).
- **생성 칸 꼴 비교**(생성 단일 호출 + 고쳐 쓰기 대 지금 — GE35): 판정 비교가 끝나 판정 갈래를 하나 고른 **뒤** 그 판정으로 고정하고(한 번에 하나만 바꿈) 생성 갈래 둘을 같은 파일럿 조각으로 `generate`(`harness` 파라미터만 다름) → 지금 명령 `compare`(`gen_compare`)로 채택률·토큰·망침 감도. 생성 글이 달라 개발 묶음 라벨을 쓸 수 없으므로 결함률은 **짝 라벨 도구마다 40쌍**(D2-0478 ③ — 같은 조각 두 갈래 글을 두 감사자가 라벨 → `gen_audit` 새 판, 층위 `pair`, `compare` 가 `audits` 로 읽음)으로 잰다 — 「크게 나빠짐(15%p 이상)」을 막는 안전 확인이고, 작은 차이는 단계 4 새 표본이 확인. 짝 라벨 전에는 「참고」로만 보고한다. 이 비교는 단계 3 에서 **글을 새로 생성하는 유일한 부분**(원격 — 생성·판정 둘 다).
- **명령 `judge_compare`**: 입력 `judge_arms`(judge_rerun, many) · `audits`(gen_audit, many) · `base`(generation_units — 생성 토큰) → 산출 `judge_compare`(역할 `judge_report`). 원격 0(`network = false`). precheck: `judge_compare.same_items`(갈래들의 `items_digest` 같음) · `judge_compare.same_base`(모든 갈래의 `base.content_id` 가 `base` 입력과 같음 — GE70) · `judge_compare.same_setup`(검사기 판·묶음 지문의 판정 밖 부분 같음 — §E9.9 ⑩ 도 함께 고침) · `judge_compare.no_rewrite` · `judge_compare.no_limit`(GE58) · `judge_compare.has_reference`(`kind = reference` 갈래가 정확히 하나) · `params.decided`(채택 기준 값이 비지 않음 — 품질 갈래가 있으면 `quality_cost_cap` 포함). postcheck: 타입 checks(`judge_compare.fields`·`judge_compare.recompute` — 산출만으로 다시 셈) + `artifact.*`. 〔판 4.2 — GE92〕 `recompute` 의 범위 = 산출 `judge_compare.json` 안의 값만으로 다시 셀 수 있는 것 — 갈래 지표에서 나오는 비율(`accept_rate`·포착률·정상 통과율)·두 끝 식·`diffs`(부트스트랩 구간은 산출에 남긴 단위 짝 재료로)·`decision`(criteria 사본과 함께)·`chosen`. 지표의 원천 셈(항목·라벨·기준 장부 생성 토큰)은 입력을 다시 읽어야 하므로 범위 밖이고, 그것은 생산 때 입력에서 셈한 값을 그대로 적는 것으로 지킨다(입력 경계는 precheck `inputs.boundary_recheck` — GE86). 오류: `judge_compare_setup_mismatch`(input — 「갈래 <a>·<b> 의 판정 대상 글(items_digest)이나 기준 장부가 다르거나, 갈래 <a> 가 limit 이 걸린 파일럿 산출입니다. 같은 base·같은 개발 묶음으로 limit 없이 rejudge 를 다시 돌린 뒤」).
- **타입 `judge_compare`(제안)** 〔GE50·GE56·GE57·GE71·GE72〕: `files = ["judge_compare.json", "judge_compare.md", "judge_compare.tsv"]` · `record = "judge_compare.json = {tool, reference_arm, arms[{name, kind(reference|cost|quality), metrics{n_units, accept_rate, no_rewrite_lost, items_judged{n, pass}, capture{k, n}, normal_pass{k, n}, label_split_excluded, pass_defect{common{k, n, weighted, unweighted, filled_strata[]}, new_pass_n, optimistic, conservative, topup{n, k, round}|null, point|null, dev_estimate|null}, probe{n, caught, by_kind}, tokens_per_item, tokens_per_accepted, latency_p50, latency_p90, incomplete}}], diffs[{arm, metric, est, lo, hi}], decision[{arm, outcome(adopt|reject|needs_labels), rule(cost|quality), why}], chosen|null, criteria{…config 값 사본}, quality_target_ref{…참고}, inputs[{role, content_id}]}"` · `checks = ["judge_compare.fields", "judge_compare.recompute"]` · `provenance_class = "derived"`.

#### (라) config 키 제안 — 주석 블록(Q-E12, 실키 전환은 배선 회차)

〔판 4.2〕 회차 2 가 이 블록을 `recipes/police/config/synth.yaml` 의 **실키로 옮겼다**(GE88) — 값은 아래 그대로이고, 더해진 것: `dev_bundle.dir = work/p3-baseline`(작업 폴더 기준 상대 경로 — Q-E19 결정: spine 이 기계 값을 도구 파라미터로 넘기는 길이 없어 config) · `dev_bundle.pins`(감사 판 12개 파일 sha — GE63) · `gen_cell_compare{enabled: false, harness: single_call}`(생성 칸 꼴 비교 두 생성 단계의 켜짐 스위치·하네스 — GE84). 읽는 도구가 없는 결정 값 둘(`same_rewrites_and_candidates`·`pair_labels_per_tool`)은 실키로 두지 않고 주석으로 남겼다(GE95).

`recipes/police/config/synth.yaml` 의 실키 절 `synth.generation:`(71행 ㉠) 아래에 **주석만** 더한다(주석만이면 합침·`pmodel status`·cf1 시험에 영향 없음). 값은 이미 사람 결정이므로 결정 번호를 함께 적는다(㉡ D2-0468 ①②·D2-0469 ④·D2-0471 ②·D2-0473 ②·D2-0478·D2-0479). 사람이 아직 정하지 않은 값은 `null` + 안건 번호. Q-E12 판 2 문안(§E10)을 이것으로 대체한다. 〔판 4.1 — GE50·GE57·GE59·GE62·GE63〕

```yaml
  # ── 판정 방식 비교·생성 개선 멈출 기준(제안 — 엔진 설계 판 4.1 §E9.10 (라), 2026-11-14) ── ★ 주석만 — 읽는 도구 없음(rejudge·judge_compare 구현 전)
  #   실키로 옮기는 것은 단계 3 배선 회차(그때 packages/pmodel-testing/tests/test_p1_close_te.py 의 선언 집합도 함께 — test-engineer)
  # quality_target:                       # D2-0468 ① — 생성 개선 반복을 멈추고 대량 생성 계획으로 가는 기준. 판단은 새 표본 감사 한 번(D2-0468 ② — 단계 4)
  #   defect_max_pct: {qagen: 5, rephrase: 10}   # 판정 통과분 가운데 두 감사자 일치 결함 비율 상한(결함 = 다르게쓰기 verdict fail · 문답 strict fail)
  #   sample_size: [100, 120]             # D2-0468 ② 판정 통과분 새 표본 크기
  #   c1_rejected_layer: [40, 60]         # D2-0469 ④ 새 표본에 섞는 C1 탈락 층
  #   # 대량 생성의 문은 둘이다(D2-0473 ②): 이 기준과 synth.answer_audit.max_error_pct(정답 정확성 표본 감사 — 넘으면 대량 생성 금지).
  #   #   재는 것이 다름 — 이 기준 = 판정 통과분 전체의 결함(두 감사자 일치, 개선 반복의 표본) · answer_audit = 정답 자체의 오류율(검사기 보정 표본).
  #   #   둘 다 만족해야 대량 생성. 한쪽만 만족하면 막힘. 같은 표본으로 둘을 재지 않음(표본·감사 기준이 다름)
  # judge_compare:                        # D2-0471 ②·D2-0478·D2-0479 ① — 단계 3 판정 방식 비교 채택 기준(기준 갈래 = current). 판정 모델은 모든 갈래 gpt-oss — cross_judge.pairs 가 정본(D2-0478 ①)
  #   acceptance_drop_max_pp: 3           # 채택률(단위)이 이만큼까지 떨어져도 비열등(짝 부트스트랩 95% 구간 아래 끝으로 봄) — 모든 갈래
  #   defect_rise_max_pp: 5               # 판정 통과분 결함률이 이만큼까지 올라도 비열등 — 비용 절감 갈래만
  #   require_cost_reduction: true        # 채택 1건당 토큰(생성 + 판정)이 줄어야 채택 — 비용 절감 갈래(LLM 도구 끄기)만(D2-0479 ①)
  #   quality_cost_cap: 1.5               # 사람 결정 D2-0483(Q-E20 닫힘 — Q2-168, 꼴: 기준 갈래 채택 1건당 토큰의 배수) 〔판 4.2 — GE87〕 — 품질 개선 갈래(다르게쓰기만)의 채택 1건당 토큰 상한. 품질 갈래는 결함률이 기준보다 낮으면(보수 끝) 채택(D2-0479 ①)
  #   same_rewrites_and_candidates: true  # 고쳐 쓰기 횟수·후보 수 양쪽 같게(결정 문구 — rejudge 는 고정 글 한 번 판정으로 지킴)
  #   defect_decide_on: point_with_bounds # D2-0478 ④ — 점 추정 + 새 통과분 두 끝(낙관·보수), 사이면 라벨 더(구간 끝 규칙 아님)
  #   new_pass_topup_max: 40              # D2-0478 ② — 새 통과분이 이 수 이하면 전부, 넘으면 이 수만 두 감사자 라벨(도구·갈래마다)
  #   pair_labels_per_tool: 40            # D2-0478 ③ — 생성 칸 비교의 짝 라벨 수(같은 조각 두 갈래 글, 도구마다)
  #   arms:                               # 판정 갈래 — 이름 = 방식. kind: reference(기준)·cost(비용 절감)·quality(품질 개선). 판정 모델 칸 없음(GE59)
  #     current: {mode: current, kind: reference}
  #     single:  {mode: single,  kind: cost}
  #     aligned: {mode: aligned, kind: quality, tools: [rephrase]}   # D2-0468 ④ 문장 맞대기 — 다르게쓰기만
  # dev_bundle:                           # D2-0468 ② 개발 묶음(지난 감사 — 고치는 데만) — audit_import 가 읽는 판 목록
  #   dir: null                           # 감사 폴더 자리(기계 값이면 pmodel.toml — Q-E19). 저장 뒤에는 산출만 씀
  #   pins: null                          # 파일 고정 목록 {판: {파일: sha256}} — 기계 값, dir 과 같은 자리(Q-E19). 비어 있으면 첫 실행 오류가 목록을 내어 줌(GE63)
  #   rephrase: [audit4, audit5, audit7, audit8, audit10, audit12, audit14]   # audit14 = 새 표본 감사였고 개발 묶음에 넣음(D2-0477). audit4 는 저장하되 판정 비교에서는 재구성 불가(GE54)
  #   qagen:    [audit4, audit5, audit6, audit9, audit11, audit13, audit15]   # audit6 = audit4·5 문답 행의 새 기준 라벨, audit15 는 D2-0477
```

- 이름 충돌 확인 ㉠(판 2 Q-E12 의 확인 그대로 유효): 「noninferiority」·「stop_rule」 낱말을 피함(`decision.yaml stop_rule.noninferiority_margin_pp` 와 뜻이 다름). `answer_audit`·`fact_check_fail_max_pct` 와는 키를 따로 두고 주석으로 관계를 적음(D2-0473 ②). `quality_target.sample_size` 는 `answer_audit.sample_items`(200 — 검사기 보정 표본)와 다른 표본이다. 〔판 4.1〕 `quality_cost_cap` 은 `quality_target` 과 이름이 비슷하나 뜻이 다르다(앞 = 품질 갈래의 비용 상한, 뒤 = 멈출 기준) — 둘 다 주석에 뜻을 적음.

#### (마) 구현 회차 계획

**회차 0 — 조율자(원격 0) — 끝남** 〔GE62〕: gc-6 장부 행·Q-E18 확인(D2-0477) · 사람 안건 Q-E14~Q-E17 결정(D2-0478) · GE57·GE60·GE69 결정(D2-0479). 판 4 가 회차 0 에 둔 「기준 장부 낡음 확인」은 회차 1 의 전후 확인으로 옮겼다(아래 ⑦). 기준 장부의 판 ㉠: 다르게쓰기 `rephrase-pilot-units.qwen3-5-122b-a10b` v26(`e948c598febc`) · 문답 `qagen-pilot-units.qwen3-5-122b-a10b` v30(`3ca83ba5252c`) — `output/<도구>/<이름>/_versions.jsonl`.

**회차 1 — 계약(contract-designer + 조율자, 원격 0) — 확정 목록** 〔GE51·GE52·GE60·GE61·GE69·GE70〕:
1. **types.toml**: 새 타입 셋 `gen_audit`·`judge_rerun`·`judge_compare` — 문안은 위 (가)·(나)·(다)(이 판, 금지 어휘 없음 — GE72). 생산자가 아직 없는 타입은 계약 시험에서 정보로만 보고된다 ㉠(`test_contract_types.py:92` — 실패 아님). 생성 공통 §G9.5 대체 표시는 판 4 에서 함.
2. **두 `tool.toml` — 회차 2 로 옮김** 〔GE73〕: 계약 시험 `test_parameters_match_params_model`·`test_parameters_equal_generated_table` ㉡(감사 GE73 — `test_contract_tools.py:167·223`)은 `tool.toml [parameters]` 가 도구 소스의 파라미터 모델과 같아야 통과한다. 새 소비 역할은 모두 같은 이름의 파라미터여야 하므로(spine `recipe.py:375`), tool.toml 만 먼저 넣으면 파라미터 모델(회차 2)과 어긋나 회차 1 끝 조건이 깨진다. 그래서 tool.toml 선언은 **회차 2 에서 파라미터 모델과 같은 커밋**으로 넣는다. 넣을 내용(회차 1 이 문안으로 확정 — 이 절 그대로): 명령 `[commands.audit_import] network = false`·`[commands.rejudge] network = true`·`[commands.judge_compare] network = false` · consumes/produces = (나) 역할 표(기존 `chunks`·`registry`·`blocklist` 항목에 `commands` 더함, `chunks` 의 `action` 에 `rejudge = "train"`(GE78), `audits` 한 항목, 새 역할 `base`·`judge_reuse`·`judge_arms`·`origin_units`·`origin_texts`, 산출 `dev_audit`·`rerun`·`judge_report` 와 계보(GE83)) · 산출마다 postcheck(타입 checks·requires 전부 + `gen.no_secrets`(audit_import·rejudge) + `artifact.*`) · **파라미터 전부**: 소비 역할과 같은 이름(`base`·`audits`(qagen 은 새로)·`judge_reuse`·`judge_arms`·`origin_units`·`origin_texts`) + `rounds`·`audit_dir`·`audit_pins`·`judge_arm`·`limit`·채택 기준 칸(`acceptance_drop_max_pp`·`defect_rise_max_pp`·`require_cost_reduction`·`quality_cost_cap`·`defect_decide_on`·`new_pass_topup_max`·`quality_target`) — 열쇠 쪽 표지 포함 · precheck 항목(위 (가)·(나)·(다)의 새 이름 전부) · 오류 일곱(`audit_source_unreadable`·`audit_join_failed`·`audit_source_changed`·`rejudge_base_mismatch`·`rejudge_params_mismatch`·`judge_self_judging`·`judge_compare_setup_mismatch`) · rephrase `audits` 파라미터 문서 고침. `aligned` 관련 선언은 rephrase 만. 계약 판 2 유지(추가만 — §E7.5).
3. **엔진 `scope.py`**: **고치지 않는다**(GE52 — 새 postcheck 이름은 모두 타입 사전 checks·requires 로 범위 안). 그래서 회차 1 은 엔진 판을 올리지 않는다.
4. **config 주석 블록**: 위 (라) — 조율자가 `synth.yaml` 에 넣음.
5. **모델 설정 한 쌍 정리(D2-0479 ③ — 조율자, 실키)**: `synth.generation.gen_models` → `[qwen3-5-122b-a10b]` · `bulk_model` → `qwen3-5-122b-a10b` · `cross_judge.pairs` → `{qwen3-5-122b-a10b: gpt-oss-120b}`(반대 방향 짝 지움) · `cross_judge.specs` 의 Qwen 판정 항목은 지움 권장(쓰는 곳 없음 — 남겨도 해는 없으나 「한 쌍」 문구와 맞춤) · 열린 결정 Q2-155(대량 생성 모델 = Qwen)·Q2-161(Solar 를 쓰지 않으므로 닫음) 닫기. 읽는 곳 ㉠: `gen_models`·`bulk_model` 은 레시피에서 읽는 단계가 없음(`grep synth.generation.gen_models recipes/police/recipe.yaml` 0줄), `cross_judge.pairs`·`specs` 는 `rephrase_pilot`·`qagen_pilot` 의 `paired_models`·`paired_model_specs`(recipe.yaml 2660·2661·2700·2701행) — `chunk_pilot` 은 읽지 않음.
6. **`compute.network_stages`(D2-0479 ② — 상시 승인, 조율자가 진행·장부 기록)**: 우리 `pmodel.toml` 끝점에만 닿는 단계 — `rephrase_rejudge_current`·`rephrase_rejudge_single`·`rephrase_rejudge_aligned`·`qagen_rejudge_current`·`qagen_rejudge_single` 과 생성 칸 비교 단계(이름은 그 레시피 초안 — 아래 ⑧). `audit_import`·`judge_compare` 단계는 넣지 않음(network false). spine 이 아직 레시피에 없는 단계 이름을 거부하면 단계를 실제로 푸는 회차 2 끝에 함께 넣는다(`pmodel status` 로 확인).
7. **전후 확인(D2-0475·D2-0479 ③ 조건)**: ⑤⑥ 을 넣기 **전·후**에 `pmodel status` 를 떠서 비교한다. 통과 조건 — `chunk_pilot` 과 그 앞 단계의 상태가 바뀌지 않음(낡음 표시 0 증가). 예상되는 변화 — `rephrase_pilot`·`qagen_pilot` 은 `paired_models` 값이 바뀌어 「설정이 바뀜」으로 보일 수 있다: **장부에 사실만 적고 다시 돌리지 않는다**(기준 장부는 판 번호로 고정해 읽음 — 아래 ⑧, GE70). 앞 단계에 변화가 보이면 ⑤ 를 되돌리고 보고. 같은 확인에서 gc-6 이 바꾼 도구 소스로 기준 장부가 「낡음」인지, 낡음이 `rejudge` 의 `base` 입력을 막는지 본다(막으면 spine 담당과 「판 고정 입력은 낡음이어도 읽음」 규칙을 정함).
8. **recipe.yaml 단계 초안 — 주석으로**(실행 단계로 푸는 것은 회차 2 끝, 도구가 명령을 구현한 뒤) 〔GE61·GE70〕: 레시피에는 리터럴 파라미터 자리가 없고(㉠ `pmodel_core/recipe.py:38` `RUN_KEYS` — 설계 §6.6 의 `variants` 는 `STAGE_KEYS` 에 이름만 있고 spine 구현 없음 ㉠) 값은 `params_from_config` 점 경로로만 들어가므로, **갈래마다 단계 하나**를 두고 갈래 값을 config `synth.generation.judge_compare.arms.<이름>` 에서 읽는다. 기준 장부는 `@v<N>` 으로 **판을 고정**해 읽는다 — 파일럿 단계가 실수로 다시 돌아 새 판이 생겨도 비교가 흔들리지 않게(GE70). 다르게쓰기 초안(문답은 `qagen`·`@v30`·`aligned` 없음):

```yaml
  # rephrase_dev_audit:                     # 원격 0 — 지난 감사 폴더를 개발 묶음 산출로(엔진 설계 §E9.10 (가))
  #   tool: rephrase
  #   command: audit_import
  #   runs:
  #     - id: dev
  #       consumes:
  #         origin_units: ["art://rephrase/rephrase-pilot-units.qwen3-5-122b-a10b@v26"]   # 원본 단위 장부들 — 저장 회차가 감사별 원본 판을 모두 적음
  #       params_from_config:
  #         rounds: synth.generation.dev_bundle.rephrase
  #         audit_dir: synth.generation.dev_bundle.dir        # Q-E19 결과에 따라 pmodel.toml 로
  #         audit_pins: synth.generation.dev_bundle.pins
  #       outputs:
  #         dev_audit: rephrase-dev-audit
  # rephrase_rejudge_current:               # 네트워크 단계(개발 묶음 전용 항목만 원격) — 파일럿 limit 먼저
  #   tool: rephrase
  #   command: rejudge
  #   runs:
  #     - id: current
  #       each_model: {list: rephrase.gen_models, use: generator}   # GE74 — spine 은 params.model 이 있을 때만 생성·짝(판정) 끝점 env 를 넘김(runner.py:221~231). 산출 이름에 .<모델> 이 붙음
  #       consumes:
  #         base: "art://rephrase/rephrase-pilot-units.qwen3-5-122b-a10b@v26"   # 판 고정(GE70)
  #         audits: ["art://rephrase/rephrase-dev-audit@approved"]
  #         chunks: "art://chunk/pilot-chunks@approved"                          # 기준 장부 입력과 같은 content_id(precheck)
  #         registry: "art://pbench/id-registry-study-v0@approved"
  #         blocklist: "art://pbench/blocklist-study-v0@approved"
  #       params_from_config:
  #         judge_arm: synth.generation.judge_compare.arms.current
  #         paired_models: synth.generation.cross_judge.pairs
  #         paired_model_specs: synth.generation.cross_judge.specs
  #       outputs:
  #         rerun: rephrase-rejudge-current
  # rephrase_rejudge_single:                # current 와 같은 꼴 + judge_reuse
  #   ...  judge_arm: synth.generation.judge_compare.arms.single · consumes judge_reuse: "art://rephrase/rephrase-rejudge-current.qwen3-5-122b-a10b@approved" · outputs rerun: rephrase-rejudge-single
  # rephrase_rejudge_aligned:               # 같은 꼴 — arms.aligned · outputs rerun: rephrase-rejudge-aligned
  # rephrase_judge_compare:                 # 원격 0
  #   tool: rephrase
  #   command: judge_compare
  #   runs:
  #     - id: compare
  #       consumes:
  #         judge_arms: ["art://rephrase/rephrase-rejudge-current.qwen3-5-122b-a10b@approved", "art://rephrase/rephrase-rejudge-single.qwen3-5-122b-a10b@approved", "art://rephrase/rephrase-rejudge-aligned.qwen3-5-122b-a10b@approved"]   # GE74 — 모델 갈래 이름
  #         audits: ["art://rephrase/rephrase-dev-audit@approved"]
  #         base: "art://rephrase/rephrase-pilot-units.qwen3-5-122b-a10b@v26"
  #       params_from_config:
  #         acceptance_drop_max_pp: synth.generation.judge_compare.acceptance_drop_max_pp
  #         defect_rise_max_pp: synth.generation.judge_compare.defect_rise_max_pp
  #         require_cost_reduction: synth.generation.judge_compare.require_cost_reduction
  #         quality_cost_cap: synth.generation.judge_compare.quality_cost_cap
  #         defect_decide_on: synth.generation.judge_compare.defect_decide_on
  #         new_pass_topup_max: synth.generation.judge_compare.new_pass_topup_max
  #         quality_target: synth.generation.quality_target
  #       outputs:
  #         judge_report: rephrase-judge-compare
```

   `limit`(파일럿)은 레시피 키가 아니라 `pmodel run <단계> --limit N` 의 표본 실행 인자로 넣는다(spine `SAMPLE_KEYS = ("sample", "limit")` ㉠ `pmodel_core/recipe.py:41`·`cli.py:29` — 표본 실행 산출은 `judge_compare.no_limit` 이 받지 않음). 파일럿 산출 `rephrase-pilot`·`qagen-pilot` 의 실수 재생성 방지: 회차 3 실행은 **단계 이름을 적은 `pmodel run <단계>` 로만** 하고 `pmodel next` 가 파일럿 두 단계를 「다시 돌릴 것」으로 내놓아도 돌리지 않는다(⑦ 에서 장부에 적은 사실).
9. **도구 계약 문서**: `docs/tools/rephrase.md`·`qagen.md` 에 명령 셋 절(입력·산출·precheck·오류 회복 문구·「감사 시트 꼴」 절 — 위 GE66 이름 꼴)을 더함.
10. 봉인 단계 도구(`tools/pbench` 등)의 선언은 건드리지 않는다(D2-0475 — `SEALED_TOOL_CHECK_PREFIXES` 시험이 지킴).
11. **열린 결정 정리(조율자 — GE82)** 〔GE82〕: `docs/decisions/open.md` 의 Q2-155·Q2-161 에 「닫힘(D2-0479)」 표시 · 사람 값 Q-E20(§E10)을 Q2 로 등록 · `gen_pilot_compare` 단계(recipe.yaml — Solar 장부를 참조 ㉡ 감사 GE82)는 모델 한 쌍 정리와 함께 Solar 갈래를 빼거나 「옛 비교 기록」 주석으로 돌림(조율자가 ⑦ 전후 확인 안에서).
- 회차 1 끝 조건: `pytest packages/pmodel-testing` 실패 0(회차 1 은 types.toml·문서·config·레시피 주석만 바꿈 — GE73) · 레시피 검증(주석 초안이라 영향 없음) · ⑦ 전후 확인 기록 · contract-auditor 재감사.

**회차 2 — 구현(tool-builder, 원격 0 — 가짜 엔진·재생만)**:

| 파일 | 할 일 | 확인 |
|---|---|---|
| `packages/pmodel-gen/src/pmodel_gen/audit.py`(새) | 라벨 꼴 표 `SCHEMES`(결함 대응) · 판 목록 읽기 · 파일 이름 꼴(GE66)·파일 고정 대조(GE63) · 행·라벨 짓기·sha·판정 입력 sha·장부 위치(GE53) · 원본 장부로 재구성 칸 채우기·`buildable`(GE54) · 표집 기록(GE71) · `gen_audit` 쓰기 · 타입 checks 넷 | 작은 가짜 감사 폴더 넷(옛 프롬프트 꼴·`rp-v2`·라벨만 판·도구 몫 섞인 판)으로 단위 시험, `devaudit.labels_join` 음성 대조(라벨 id 하나 지움 → 실패), 고정 목록 음성 대조(파일 한 바이트 바꿈 → `audit_source_changed`), 참거짓 꼴 행(시트 글 ≠ 판정 입력 글)이 장부 위치로 이어짐 |
| `…/packflow.py` | `PackRuntime.on_judge_input`(판정 탭) · `judge_items(rt, items)`(고정 글 목록을 `_judge_call` 로 — 고쳐 쓰기·고르기 없음) · 기준 재생은 `replay` 고정·판정 칸만 실제 엔진(GE55) · 망침을 같은 고르기(`probe_order`) · `limit` = 항목 수(GE58) | **기준 장부 재생 + 탭 = `current` 재판정 시 보낸 호출 0·판정 결과 장부와 100% 같음·탭 열쇠 집합 = 장부 판정 열쇠 집합**(두 도구 — `rejudge.current_matches_base`·`rejudge.base_judge_covered` 의 시험) · `rejudge.base_replays` 음성 대조(검사 하나를 일부러 바꾼 코드로 → `rejudge_base_mismatch`) |
| `…/pack.py` | `judge_variants` 선언 검사·허용 목록 넷·`variant_digest`(generate `request_digest`·`check_digest` 밖 — GE68) | 변형을 더해도 다르게쓰기 `request_digest`·기준 장부 재생 차이 0, 허용 밖 파일 → `pack_invalid` |
| `…/gencli.py` | `run_audit_import`·`run_rejudge`·`run_judge_compare` · `GenTool` 깃발 `audit_enabled`·`rejudge_enabled` · 훅 `audit_rows`·`judge_candidate_of(row)` | 두 도구 가짜 엔진으로 세 명령 끝까지 |
| `…/gencheck.py` | 새 precheck/postcheck 함수와 함수표 항목(`devaudit.*`·`rejudge.*`·`judge_compare.*`) | 항목마다 음성 대조 하나 |
| `…/compare.py` | 판정 비교 지표(단위 셈 — GE56)·층 가중(GE71)·두 끝 식·추가 라벨 표집(`topup` 순)·단위 짝 부트스트랩·채택 규칙 두 종류(GE57)·md/tsv · §E9.9 ⑩(`SETUP_KEYS` 에 `pack`) | 손으로 셈한 작은 표(갈래 셋·단위 20, 두 번 판정된 단위 포함)와 같음, 경계 사례 여섯(비용 갈래 통과·기각·라벨 더 필요, 품질 갈래 개선·기각·라벨 더 필요) |
| `…/params.py`·도구 파라미터 모델 | 회차 1 ② 의 파라미터 전부(소비 역할과 같은 이름 포함 — GE73) · 열쇠 쪽 표지(`judge_arm` = request) | `test_params_key_side_declared`·`test_plugin_reads_params` 통과 |
| `…/errors.py` | §E9.9 ⑨ `errors.ERRORS` 정본(새 오류 일곱 포함) — `tool.toml [errors]` 대조 시험 | 두 도구 사본·`tool.toml` 같음 |
| `tools/rephrase/pack/` · `tools/rephrase/src/…/rpalign.py`(새)·`plugins_judge.py`(새 등록 모듈) | `judge_variants/aligned/`(프롬프트·스키마·점검표·context) · `rp.align`(context 플러그인 — `sentcheck` 문장 나누기 재사용, 새 모듈). `pack.yaml` 의 다른 선언·지금 플러그인 모듈은 그대로 | 묶음 선언 검사, 문장 짝 결정성(두 번 같음), `generate` 의 `request_digest` 불변 |
| `tools/{rephrase,qagen}/src/…/cli.py`·`checks.py` | `GENTOOL` 깃발·훅(`audit_rows` — 도구 시트 꼴, 몫 표지 `rp`·`qa`, 표지 없는 섞인 폴더는 열쇠 `task` 칸 — GE80) · 감사 입력 금지 검사(`_audit_forbidden` — rephrase `checks.py:107` ㉡ 감사 GE81)를 **`generate` 명령에만** 적용하도록 고침 〔GE81〕 | 도구 시험 · `rejudge`·`judge_compare` 가 `audits` 를 받아도 막히지 않고 `generate` 는 그대로 막힘(음성 대조) |
| `tools/{rephrase,qagen}/tool.toml` | 회차 1 ② 의 확정 문안을 **파라미터 모델과 같은 커밋**으로(GE73) · `toolspec --sync-copies`·`vendor sync` | `packages/pmodel-testing` 실패 0, 두 도구 `generate` 재생 동등(3,203/3,203·2,214/2,214 — 생성 길은 안 바뀜) |
| `recipes/police/recipe.yaml` | 회차 1 주석 초안을 실행 단계로 풂(도구 명령 구현 뒤) · 필요하면 ⑥ `network_stages` | `pmodel status` 에 새 단계가 보이고 앞 단계 상태 불변 |

- 엔진 판 `gc-7`(RELEASES 기록). 도구 소스가 바뀌므로 회차 끝에 `pmodel status` 낡음 표시를 다시 본다(§E9.2 조건 ⑥).

**회차 3 — 실행(`pmodel` 명령으로만, 단계 이름을 적어서 — 파일럿 먼저)** 〔GE58〕:
1. `audit_import` 두 run(원격 0) → `gen_audit` 두 개 승인 전 사람에게 구성표(위 (가) 표와 같은지·재구성 불가 이유별 수·잇기 방법별 수·표집 기록) 보고.
2. `rejudge current` **파일럿**(`limit` 20 — 기준 장부 항목 20 은 캐시로 원격 0, 개발 묶음 전용 항목 20 만 원격) → 보낸 호출·캐시·탭 확인 결과 보고 → 사람 「진행」 뒤 `limit` 없이 전체.
3. `rejudge single`·`aligned`(다르게쓰기만) **파일럿**(`limit` 20 — 항목당 1 호출) → 결과·호출 수·시간 보고 → 사람 「진행」 뒤 전체.
4. `judge_compare` 두 run(원격 0) → 표·채택 판정 보고. 「라벨 더 필요」 갈래가 있으면 추가 라벨 시트(최대 40 — D2-0478 ②) → 두 감사자 → `audit_import` 새 판 → `judge_compare` 다시.
5. (판정 갈래가 정해진 뒤) 생성 칸 비교 — `generate` 갈래 둘(원격, 파일럿 조각) → 짝 라벨 도구마다 40쌍(D2-0478 ③) → `audit_import` 새 판 → `compare` → 보고.

**회차 4 — 채택 반영(묶음 판 올림)** 〔GE61〕: 고른 판정 갈래를 생성 길에 넣는다 — `single` 이면 묶음 `pack.yaml` 의 `loop.judge` 에 `on: false`, `aligned` 이면 변형을 `flow.judge` 로 옮기고 `rp.align` 을 요청 쪽 등록에 올림(그때부터 `generate` 요청 지문에 듦). 둘 다 **묶음 판 올림**(`pack.version_bumped` 가 요구), 계약 판은 유지(§E7.5), 엔진을 고치면 엔진 판도. `generate` 요청이 바뀌므로 기준 장부 재생 동등은 더 이상 성립하지 않는다 — 이것은 의도된 변화이고 확인은 ① 바뀐 묶음으로 가짜 엔진 시험 ② 새 파일럿 `generate`(원격 — 파일럿 먼저) ③ 그 산출이 단계 4 새 표본 감사(D2-0471 ⑤)의 모집단. `current` 가 채택되면(어느 갈래도 채택 안 됨) 묶음은 그대로.

| 부분 | 원격 호출 |
|---|---|
| `audit_import` · `judge_compare` · `rejudge current` 의 기준 장부 항목 · 모든 시험 | **0** |
| `rejudge current` 의 개발 묶음 전용 항목(문답은 왕복 포함) | 판정 끝점 — 항목당 기준 장부 평균 호출 수 정도 |
| `rejudge single`·`aligned` | 판정 끝점 — 항목당 1 |
| 생성 칸 비교 · 회차 4 새 파일럿 | 생성 + 판정 끝점(파일럿 한 번 분량씩) |


## E10. 열린 질문(사람이나 다른 담당이 정할 것)

번호는 이 문서 안 번호다. 사람 결정이 필요한 것은 `docs/decisions/open.md` Q2 등록 **제안**(번호는 조율자가 매김 — 지금 마지막 Q2-167 ㉡).

**닫힘(D2-0471)** 〔GE14〕: Q-E1(LLM 도구·판정 반복 끔 시점 → D2-0471 ① 단계 3 비열등이면 끔) · Q-E2(기준 장부 → D2-0471 ④ 이미 있음) · Q-E9(새 표본 감사 자리 → D2-0471 ⑤ 판정 비교 뒤). 판 1 의 문안은 커밋 `df7a2fc` 에 남는다.

**닫힘(D2-0473 — 사람 「추천대로 해」)** 〔판 3〕: **Q-E11** → (가) 풀이 칸만 한 run 여러 모델 허용(엔진 `ROLE_LIMITS.solver = None` 반영됨 — §E3.6) · **Q-E12 의 「이름 충돌 확인 ②」**(새 멈출 기준과 정답 감사 상한의 관계) → 둘 다 대량 생성의 문, config 키는 따로 두고 주석으로 관계를 적음. Q-E12 의 나머지(키를 config 에 두는 일)는 조율자 몫으로 열려 있다. 아래 Q-E11 블록은 결정 전 문안(이력).
**구현으로 사실상 정해짐 — 장부 기록 필요(조율자)** 〔판 3〕: **Q-E5** → (가) 쪽(엔진 판과 함께) — 다만 자리는 `pmodel_gen/plugins/fact` 가 아니라 `pmodel_gen/factcheck.py`(단계 2, `docs/tools/rephrase.md` 회차 메모 「Q-E5 (가)」). 등록 이름은 지금 검사 id 그대로(GE1 지킴).

```
── Q-E11 (사람) 풀이 칸만 한 실행 안에서 여러 모델을 써도 될까 — 「한 생성 갈래는 한 모델」(D2-0442)의 예외 〔GE11〕 ──
  변수     : RL 문제·최종 평가 문항을 만들 때, 만든 문제를 여러 모델에게 풀려 보아 「너무 쉬움·너무 어려움」을 거르는 칸에
             모델 여럿을 한 번에 쓸지
  지금 값  : 한 실행 안 모델은 생성 모델 하나 + 판정 모델 하나(교차 판정)까지. 생성 모델이 하나라는 규칙과 칸마다 모델이
             하나로 정해진다는 규칙은 살아 있음(판정 칸만 교차 판정 결정으로 바뀜)
  후보     : (가) 예외 채택 — 풀이 칸만 여러 모델. 생성·판정 칸은 지금 그대로. 만든 문제 하나의 여러 모델 풀이 결과가
                 한 곳에 모여 거르기가 그 자리에서 결정적으로 됨. 엔진은 이번 판에 정의한 기능으로 충분
             (나) 예외 없음 — 모델마다 실행을 나누고 뒤 단계가 합쳐 거름. RL·평가 문항 생성기는 「엔진을 고치지 않고
                 새 생성기를 만든다」는 목표에서 빠지고, 합치는 단계를 따로 설계해야 함
  선행 연구: 정답률로 RL 문제를 거르는 관행(여러 표본 풀이로 전부 맞힘·전부 틀림 제외)과 평가 문항 변별 거르기는 보통
             여러 모델 결과를 한 곳에서 셈 — 이 저장소 밖 같은 조건 비교는 조사하지 않음(필요하면 researcher)
  영향     : RL·평가 생성기 설계 범위, 실행기에 끝점 여럿을 넘기는 기능(Q-E8), 생성 모델 하나 규칙은 어느 쪽이든 그대로
  추천     : (가) — 생성·판정의 「섞지 않음」은 그대로 지키면서, 풀이는 판정이 아니라 측정이라 여러 모델이 오히려 목적에 맞음
  되돌리기 : 쉬움 — 역할별 상한 값 하나(풀이 1)로 (나)가 됨
  기한     : RL·평가 생성기 계약 회차 전(이행 단계 1~4 에는 영향 없음)
```

```
── Q-E12 (조율자 — config 키 제안, 값은 이미 사람 결정) 생성 개선 「멈출 기준」과 판정 비교 「비열등 폭」을 config 로 〔GE14·GE3〕 ──
  지금     : D2-0468 ① 멈출 기준(판정 통과분의 틀린 지식 결함, 두 감사자 일치 — 문답 ≤5%·다르게쓰기 ≤10%)과
             D2-0471 ② 비열등 폭(채택률 −3%p·결함률 +5%p, 비용 감소)이 장부에만 있고 config 에 없음 ㉡ — 사람 기준값이 config 밖
  제안 키  : (모두 recipes/police/config/synth.yaml 의 synth.generation 아래 — 생성 도구 공통 절, 실키 전환은 배선 회차)
     synth.generation.quality_target:                 # D2-0468 ① — 생성 개선 반복을 멈추는 기준(단계 4 새 표본 감사)
       defect_max_pct: {qagen: 5, rephrase: 10}       # 판정 통과분 중 두 감사자 일치 「틀린 지식」 결함 비율 상한
       sample_size: [100, 120]                        # D2-0468 ② 새 표본 크기(참고 — 이미 결정)
     synth.generation.judge_compare:                  # D2-0471 ② — 단계 3 판정 방식 비교 채택 기준
       acceptance_drop_max_pp: 3                      # 채택률이 이만큼까지 떨어져도 비열등
       defect_rise_max_pp: 5                          # 판정 통과분 결함률이 이만큼까지 올라도 비열등
       require_cost_reduction: true                   # 비용(채택 1건당 토큰)이 줄어야 채택
       same_rewrites_and_candidates: true             # 고쳐 쓰기 횟수·후보 수 양쪽 같게(조건 — 결정 문구 그대로)
  이름 충돌 확인 ㉠:
     ① stop_rule.noninferiority_margin_pp(decision.yaml — CPT 시스템 비교의 비열등 여유, D2-0420 으로 판정에서 빠짐)와
        뜻이 다른 양 → 「noninferiority」·「stop_rule」 낱말을 피해 judge_compare·quality_target 으로 지음
     ② 같은 뜻에 가까운 기존 키 둘: synth.answer_audit.max_error_pct: 2(정답 정확성 감사 200 표본 — 「넘으면 대량 생성 금지」)·
        synth.fact_check_fail_max_pct: 2. 재는 양(정답 정확성 오류율 대 판정 통과분 두 감사자 일치 결함)과 표본이 달라
        별개 키로 두되 주석에 관계를 적기를 추천 — 두 기준이 함께 대량 생성의 문인지는 사람 확인(Q2 등록 제안)
     ③ 검사 모드: 지금 「켬 목록」(rephrase.fact_checks·synth.fact_checks)과 개별 모드 키(rephrase.diversity_mode) — 판 2 는
        그대로 읽음. 「기록만」 검사가 더 늘면 <도구>.record_checks(이름 목록) 하나로 모으기를 다음 config 회차에 제안
  읽기 확인: D2-0468 ① 문구 「넘으면 고치기를 멈추고 대량 생성 계획으로」의 「넘으면」은 「기준을 만족하면(결함률이 상한
             이하가 되면)」으로 읽음 — 조율자가 장부 문구로 확인
  추천     : 위 두 블록을 주석 제안 블록으로 먼저 두고(합침·status 무영향), 실키 전환은 단계 3 배선과 함께
```

〔판 4〕 위 Q-E12 블록은 판 2 문안(이력)이다. **제안문 정본은 §E9.10 (라)** — 판정 갈래 표·개발 묶음 판 목록·사람 값 자리를 더했고, 정답 감사 상한과의 관계 주석은 D2-0473 ② 결정 문구대로 「둘 다 문」으로 적었다. 〔판 4.1〕 판정 갈래는 셋(지금·한 번 호출·문장 맞대기)으로 줄고 두 모델 합침은 지웠으며(D2-0478), 결정된 값(D2-0478 ②③④)과 사람 값 자리 Q-E20 을 채웠다.

- **Q-E13 (조율자)** 개발 묶음(D2-0468 ② 지난 감사 표본)을 고정 자료로 저장: 지금 `work/p3-baseline/audit*/`(git 제외 ㉠)의 글·출처 조각·두 감사자 라벨·일치 여부를 산출물로 저장하고 단계 3 은 그 산출물만 읽음(§E1 ⑨). **추천**: 단계 3 전에 한 번 — 등록 길(기존 `gen_audit` 타입 재사용 여부)은 조율자가 정함. 〔판 3〕 아직 열림 — `gen_audit` 은 types.toml 에 없다 ㉠(GE41), 단계 3 시작 조건 ①② 의 자리(§E9.2). 〔판 4〕 등록 길을 설계함 — 도구 명령 `audit_import` 가 지난 감사 폴더를 `gen_audit`(이름은 판 1 의 「감사 결과 요약」 뜻이 아니라 개발 묶음 뜻으로 다시 정의)으로 저장(§E9.10 (가)). 타입 등록·명령 계약은 계약 회차, 저장 실행은 조율자.
**닫힘(D2-0478 — 사람 「두 모델 동시 판정은 삭제하자. 생성은 qwen, 판정은 gpt 로 정한 것으로 하자. 나머지는 추천대로」)** 〔판 4.1 — GE50〕: **Q-E14**(두 번째 판정 모델) → 질문 자체가 없어짐 — 판정 모델을 바꾸는 갈래(`second`·`both`)를 지움, 판정은 모든 갈래 gpt-oss(§E9.10 (나)) · **Q-E15**(라벨 없는 새 통과분) → 두 끝으로 세고 사이면 추가 라벨(40 이하면 전부, 넘으면 40)(§E9.10 (다)) · **Q-E16**(생성 칸 비교 짝 라벨) → 도구마다 40쌍(§E9.10 (다)) · **Q-E17**(결함률 비열등 판정 방식) → 점 추정 + 새 통과분 두 끝, 최종 확인은 새 표본 감사(§E9.10 (다) — 판 4 의 근거 문장은 GE64 로 고침). 판 4 의 안건 문안 넷은 커밋 `b3d3cce` 에 남는다.

**닫힘(D2-0477 — 조율자 확인)** 〔판 4.1 — GE62〕: **Q-E18**(audit14·15 의 자리) → 두 감사는 「새 표본 두 감사자 감사 한 번」이었고 결과(통과분 일치 결함 다르게쓰기 12/80·문답 5/80 — 둘 다 D2-0468 ① 기준 미달)를 장부에 적음, D2-0468 ② 에 따라 개발 묶음에 넣음(§E9.10 (가)·(라)).

**닫힘(D2-0479 — 사람 「1,3 은 추천대로, 2 는 항상 승인하니까 확인받지 말고 진행」)** 〔판 4.1 — GE57·GE60·GE69〕: ① 품질 개선 갈래(문장 맞대기 등)는 판정 통과분 결함률이 기준보다 낮으면(보수 끝 기준) 채택, 비용은 상한만 — D2-0471 ② 의 비용 감소 요구는 LLM 도구 끄기 판단에만(§E9.10 (다) 채택 규칙 두 종류) · ② 우리 끝점에만 닿는 생성·판정 단계를 `compute.network_stages` 에 더하는 일은 상시 승인 — 조율자가 진행하고 장부에 기록(§E9.10 (마) 회차 1 ⑥) · ③ 모델 설정을 「생성 Qwen·판정 gpt-oss」 한 쌍으로 정리(`synth.generation.gen_models`·`bulk_model`·`cross_judge.pairs`), 열린 결정 Q2-155(대량 생성 모델 = Qwen)·Q2-161 닫음 — 앞 단계를 낡게 하지 않는지 `pmodel status` 전후 확인 조건(§E9.10 (마) 회차 1 ⑤⑦).

```
── Q-E20 (사람 값) 품질 개선 판정 방식(문장 맞대기)을 채택할 때 비용 상한을 얼마로 둘까 〔판 4.1 — GE57·D2-0479 ①〕 ── 〔판 4.2 — 닫힘: 사람 결정 D2-0483(Q2-168) — 후보 (가) 배수 r = 1.5, config synth.generation.judge_compare.quality_cost_cap(GE87)〕
  변수     : 결함을 줄이는 판정 방식은 비용이 줄지 않아도 채택한다(D2-0479 ①). 다만 비용이 끝없이 늘어도 되는 것은
             아니라서 「채택된 글 한 건을 얻는 데 드는 계산량」의 상한을 둔다
  지금 값  : 정한 적 없음(config 주석 제안 quality_cost_cap = null — 비어 있으면 판정 비교표 계산이 시작 전에 멈춤)
  후보     : (가) 지금 판정 방식의 「채택 1건당 토큰」에 대한 배수 r 로 둠(배수 값은 사람) — 판정 방식끼리 같은 자로 비교됨
             (나) 대량 생성 전체의 GPU 시간 예산으로 둠 — 대량 생성 계획이 서야 값이 생김
             (다) 상한 없음, 기록만
  셈 ㉠    : 지금 방식의 판정 1회당 호출 다르게쓰기 2.41·문답 1.77, 문장 맞대기는 짝마다 한 번이지만 짝이 글의 문장 수만큼이라
             비용이 오를 수도 내릴 수도 있음 — 실측은 판정 재실행 파일럿(§E9.10 (마) 회차 3 ③)이 처음 냄
  범위     : 문장 맞대기는 다르게쓰기에만 있으므로 이 상한은 다르게쓰기에만 걸림(문답은 영향 없음). 토큰 배수보다 GPU 시간이
             더 늘 수 있음 — 판정 칸은 출력(생각) 토큰 몫이 커서(조사 문서 ㉢ — 아래 경로 직접 확인)
  조사     : docs/research/2026-11-14_quality-judge-cost-cap.md — 기준 장부 다르게쓰기 v26 의 채택 1건당 토큰·판정 칸 몫과
             배수 후보(1.25·1.5·2.0)마다 허용되는 판정 토큰 배수·GPU 시간 증가를 셈. 값 자체의 선행 연구는 없음(우리가
             처음 정하는 값), 문장 단위 판정은 비용이 늘고 이득이 불분명할 수 있다는 반대 근거가 있음(MiniCheck — 영어 벤치)
  추천     : (가) 배수 1.5 — researcher 추천. 아직 재지 않은 문장 맞대기를 미리 막지 않으면서 다르게쓰기 대량 생성 시간
             증가를 2배 미만으로 묶음. 같은 자(채택 1건당 토큰)로 이미 비용 절감 갈래를 재므로 새 측정이 필요 없음
  되돌리기 : 쉬움(설정 값 하나)
  기한     : 판정 비교표 첫 계산 전(파일럿 결과를 본 뒤 정해도 됨)
```

- **Q-E19 (조율자·spine 담당)** `audit_import` 의 감사 폴더 경로 자리 〔판 4〕(〔판 4.1〕 파일 고정 목록 `pins` 도 같은 자리 — GE63): 기계 값이라 `pmodel.toml` 이 맞으나 spine 이 그 값을 도구 파라미터로 넘기는 길이 있는지 확인 — 없으면 config `synth.generation.dev_bundle.dir`. **추천**: 길이 없으면 config(한 번 쓰는 값이고, 저장 뒤에는 산출만 씀).
- **Q-E3 (rl·eval 계약 담당 + 조율자)** 타입 `verifier`(정의 묶음 P, 생산자 계획 derive)와 `packages/pmodel-verify` 의 관계. 후보: (가) `verifier` 산출 = 검증기 `이름-판`·sha256 목록과 설정을 담은 작은 묶음, rl 은 자기 사본 sha 와 대조 (나) 산출 없이 레코드의 `verifier_ref` 만 두고 rl 이 사본으로 (다) Gym 호환 서버 실행물을 산출로. **추천 (가)** — 「rl 보상 = eval 채점」을 산출 계보로 확인할 수 있고, 코드는 사본 규칙 하나로 실림. 생산자(derive 또는 생성 도구)는 rl 계약이 정함.
- **Q-E4 (rl 담당)** config `rl.rlvr_rewards` 이름(`set_f1`·`exact_match` ㉡)과 등록 이름(`set-f1-1`·`exact-1`)의 대응. 후보: (가) `pmodel-verify` 별칭표(설정 안 고침) (나) config 를 등록 이름으로 바꿈. **추천 (가)** — 사람 설정을 건드리지 않고, 판 붙은 이름은 레코드에만.
- **Q-E5 (조율자)** 공용 사실 검사 `factcheck` 의 정본 자리. 후보: (가) `pmodel_gen/plugins/fact`(엔진 판과 함께) (나) 별도 `packages/pmodel-factcheck`(자기 판, 사본 하나 더). **추천 (가)** — 규칙 정리 회차마다 엔진 판이 오르는 비용은 동기화 명령 하나이고, 사본 묶음이 하나 줄어듦. 어느 쪽이든 등록 이름은 지금 검사 id 그대로(§E2.2 〔GE1〕).
- **Q-E6 (각 생성기 계약 회차 — 타입 사전)** 새 생성기 산출 타입: SFT 문답(`synthetic_jsonl` 에 `meta.gen.purpose = sft` 를 둘지, `training_jsonl` 아래 새 타입을 둘지 — mix 가 용도를 갈라 읽어야 함), RL(`rl_tasks` 자리표시를 `training_jsonl` 꼴 + `meta.reward` 로 채움 — architecture.md §6.9.1 L 행 ㉡), 평가(`bench_candidates` 의 `gen{…}` 선택 키). **추천**: SFT 는 새 타입(is_a `training_jsonl`) — CPT 문답과 섞여 mix 가 잘못 읽을 위험을 타입으로 막음.
- **Q-E7 (조율자·spine 담당)** 다섯 도구가 공유하는 `_frame.py`·`toolspec.py` 도 정본 패키지 + 기계 사본으로 올릴지. 이 설계 범위 밖(생성 전용 아님). **추천**: 별도 회차 — 지금 동일성 시험이 지키고 있어 급하지 않음.
- **Q-E8 (spine 담당)** 한 run 안에서 끝점 여럿. 지금 env 는 생성·짝 두 끝점 ㉠. 후보: (가) `PMODEL_ENDPOINTS`(이름 → 끝점 JSON) 하나로 넓힘 (나) 모델마다 run 을 나눠 풀이 결과를 뒤 단계가 합침. **추천 (가)** — 엔진 쪽 읽기(`roles_from_env`)는 판 2 에서 정의했고, (가)는 Q-E11 (가) 일 때만 필요(그 전에는 지금 env 둘로 충분).
- **Q-E10 (사람 — 각 계약 회차)** RL 정답률 거름 경계·평가 변별 구간 **값**: 이 설계는 자리(`filter` 플러그인 + 파라미터 참조 + config)만 두고 값을 고르지 않는다. 그 계약 회차에서 researcher 제안 꼴로 올림.

## E11. 설계 범위 안의 결정 · 타입 사전 제안 · 영향받는 것

**설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 장부에 올림)**:
1. 엔진 모듈 경계·공개 인터페이스(§E2), 엔진 의존 목록(§E1 ①), 상대 import 규칙, `testing/*`·`devtools` 사본 제외(§E2.2).
2. `_frame.py`·`toolspec.py` 는 엔진에 넣지 않고 주입(조사 P §3.2·§3.11 정정 — 다섯 도구 공유 ㉠).
3. 칸 목록·고정 순서(후보 여럿은 첫 바퀴에서 고른 뒤 고쳐 쓰기 — 코드 순서)·단계별 검사·호출 칸 이름(지금 값 유지 + `gen.<단계>`·`solve.<모델>.<k>`)(§E3) 〔판 2〕.
4. 모델 역할 닫힌 목록·칸 → 역할 표·역할별 상한·postcheck 일반화(§E3.6) — solver 상한 값만 사람 결정 Q-E11 〔판 2〕.
5. 실행 엔진 `replay`(§E2.5) 〔판 2〕.
6. 반복 구현 자리 `ToolLoopRunner`, 기본 `own`, 다른 틀을 꽂는 조건·동등성 확인(§E3.4·§E3.5).
7. 묶음 꼴 `pack-1`·skill 이름 유지·묶음 안 사람 값 금지(파라미터 참조)·닫힌 변환표·요청 쪽/검사 쪽 경계(「요청을 짓는 길」)·`pack.version_bumped`(§E4) 〔판 2〕.
8. 플러그인 등록 = 명시 import + 이름 등록표, **등록 이름 = 지금 검사 id**, 플러그인 지문 = import 닫힘, `reads_params`, `feedback` 종류(§E5) 〔판 2〕.
9. 검증기 정본 `packages/pmodel-verify`, 첫 등록 `qa-roundtrip-1`(§E6).
10. 사본 규칙(머리 두 줄 + `VENDORED.json` + `RELEASES.json`)·「정본 = 기록」「사본 = 그 판 기록」 시험·사본 두 갈래·동기화 명령·`checker_version` 식·파라미터 열쇠 쪽 표·derivation_key 인자 변경(§E7) 〔판 2〕.
11. 재현성 세 단계의 용어(§E1.1 — 사람 확인 2026-11-14)·생성 산출 고정 원칙(§E1 ⑨).
12. 이행 단계·단계 3 측정·차이 목록·시험 이전 절차·환경 잠금 절차·계약 판 2 내용(§E9) 〔판 2〕.
13. 〔판 3 — 구현 회차가 정하고 이 판이 정본으로 옮김〕 플러그인 꼴 = `PluginCtx` 첫 인자·검사 목록 결과·`Scored` 정렬 열쇠·`llm_tool` None = 붙이지 않음·`record` 는 skipped 밖 모든 단위(§E5.1) · 묶음 새 선언 키(`flow.solve.prompt/cell/c2_key/answer_field`·`flow.verify.reason`·`flow.judge.record_fields`·`flow.rewrite.c1_feedback/c2_feedback`·`text_field` 추정·`checks.yaml always/table_when_enabled`·`flow.solve.k` 참조 자리)(§E4.2·§E4.3) · 열쇠 쪽 분류 기준 한 줄(GE38 — `c2_retry`·`n_candidates`·`diversity_*` 검사 쪽)(§E7.3) · 판정·풀이 칸 전송 결함 → 단위 `c2.judge_incomplete`(§E3.1) · `ToolLoopRunner`·`Transport` 추상·`LOOP_RUNNERS` 닫힌 목록(§E3.4·§E2.3) · 봉인 단계 도구 불변의 엔진 쪽 뜻(§E7.6 — 규칙 자체는 D2-0475).
14. 〔판 4〕 공통 명령 틀의 구현 이름(`GenTool` = 판 2 `ToolContext`, `Prepared`·`RunCtx`·`RunEnvMixin`·`bound.bind`)과 `units` 플러그인 꼴(`PluginCtx.for_build`, `prepare` 훅에서 부름)을 정본으로 받음(§E2.3·§E5.1) · `reads_params` 위반 정의와 면제 둘(`feedback`·`units` 의 run 쪽 칸) + 면제 조건(run 쪽 표지는 단위가 있고 없음만 바꾸는 칸에만)(§E5.1).
15. 〔판 4〕 단계 3 준비(§E9.10): 개발 묶음 = 도구마다 `gen_audit` 산출 하나(판 목록 `rounds[]`, 라벨 꼴별 결함 대응표, 결함 = 두 감사자 일치) · 지난 감사 반입은 도구 명령 `audit_import`(spine 반입 길 S-G2 는 앞으로의 새 감사용) · 판정 비교에서 다른 모델이 만든 글(oss 생성)·감사자 하나인 판(audit8)·C1 탈락 층을 뺌 · 판정만 다시 = `rejudge`(기준 장부 재생 + 판정 탭, 고정 글 한 번 판정 — D2-0471 ② 조건을 이것으로 지킴) · 「두 모델 동시」 = 판정 run 둘의 AND 합침(역할 상한 1 유지, 채택 시에만 예외를 사람에게) · 교차 판정 지킴 precheck · 판정 변형 파일은 `generate` 요청 지문 밖(`variant_digest`) · 지표 여섯과 판정 통과분 결함률의 두 끝 식 · 채택 규칙의 순서·여럿 채택 시 고르기 · 생성 칸 비교는 판정 갈래를 정한 뒤 한 번에 하나. 〔판 4.1〕 「두 모델 동시」 합침은 D2-0478 로 지움.
16. 〔판 4.1 — 감사 GE50~GE71〕 단계 3 준비 설계 고침: 새 소비·산출 역할 이름(`base`·`judge_reuse`·`judge_arms`·`origin_units`·`origin_texts`·`dev_audit`·`rerun`·`judge_report` — GE51) · 새 postcheck 이름은 타입 사전 checks·requires 에만 두고 엔진 `scope.py`·`check_prefixes` 는 고치지 않음, 개발 묶음 검사 앞머리 `devaudit.*`(GE52) · 행과 기준 장부 항목은 장부 위치 → 판정 입력 sha 순으로 이음(GE53) · 재구성 칸을 저장 때 원본 단위 장부에서 채우고 못 채우면 `buildable = false` 로 빼고 셈, audit4 는 재구성 불가(GE54) · 기준 재생은 언제나 `replay`·판정 칸만 실제 엔진·생성 쪽 파라미터는 기준 장부 `resolved_config`·탭 완전성 postcheck(GE55) · 지표는 단위로 셈(처음 통과시킨 시도 = 채택), 부트스트랩은 단위 재표집(GE56) · 갈래 종류(기준·비용 절감·품질 개선)별 채택 규칙(GE57·D2-0479 ①) · `limit` = 판정 항목 수, 파일럿 먼저, 파일럿 산출은 비교에 못 씀(GE58) · 갈래 표에 판정 모델 칸 없음(GE59) · 갈래마다 레시피 단계·config 경로·기준 장부 판 고정 읽기·채택 뒤 묶음 판 올림 회차(GE61·GE70) · 감사 파일 고정 목록(GE63) · 망침 고르기 순서 정정(GE65) · 감사 파일 이름 꼴(GE66) · `judge_rerun` 출처 등급 synthetic(GE67) · 판정 변형 폴더 허용 목록·지문(GE68) · 표집 기록과 사후 층 가중(GE71).

**타입 사전 제안(이 회차에 쓰지 않음 — 계약 판 2·각 생성기 계약 회차가 반영)** — 〔판 3 상태〕 **넷 모두 아직 types.toml 에 반영되지 않음 → 제안 유지**(㉠ `packages/pmodel-core/src/pmodel_core/spec/types.toml` 309행 `synthetic_text_jsonl` record·333~335행 `generation_units` record·`units.json` 주석에 `pack`·`gencore`·`runner`·`filter` 없음, 이 파일의 마지막 변경은 `bb53038`). 지금 산출은 이 칸들을 이미 내고 있고 postcheck `gen.fields` 가 허용한다(`docs/tools/rephrase.md` 단계 2 회차 메모) — record 문자열과 산출이 어긋난 채이므로 다음 계약 회차의 첫 일로 올린다:
1. `synthetic_jsonl`·`synthetic_text_jsonl` 레코드 `meta.gen` 에 `pack{id, version, request_digest}`·`gencore{version, tree}`·**`harness.runner`**(〔판 3〕 — `harness{kind, runner, version}`) 더함 — record 문자열은 시험 오라클이 파싱하므로 계약 판 올림과 함께.
2. `generation_units` 의 `units.json` 머리에 `pack{id, version, request_digest, check_digest}`·**`plugins{request, check}`·`gencore{version, tree_digest}`·`verifiers[]`**(〔판 3〕 — 구현이 이미 씀, §E9.5 ⑫)·`replayed_from?` 더함.
3. `generation_units` 의 `stage` 닫힌 목록에 `filter` 더함, `check_failed` 에 선택 칸 `step`(새 생성기부터 — 엔진은 이미 냄: `flow.py` 의 `stage: filter`·`packflow.run_pack_unit` 의 `extra.step`). 단위 줄 `solve[{model, k, answer, match, score, call_keys}]`·`filter{pass_rate, reason}` 부가 칸도 함께(〔판 3〕 — 새 생성기용).
4. `rl_tasks` 채움·SFT 생성 타입·`verifier` 묶음 꼴 — Q-E3·Q-E6 뒤.
5. 〔판 3〕 개발 묶음 저장 타입(`gen_audit` 또는 새 타입 — GE41·Q-E13) — 단계 3 시작 조건(§E9.2). 〔판 4〕 꼴을 정함 — `gen_audit`(개발 묶음)·`judge_rerun`(판정 재실행 장부)·`judge_compare`(판정 비교표) 셋, 문안은 §E9.10 (가)·(나)·(다). 〔판 4.1〕 세 문안을 감사 GE52~GE71 에 맞춰 고침(`devaudit.*` 검사·재구성 칸·판정 입력 sha·표집·`judge_rerun` synthetic·requires 셋·갈래 종류) — 회차 1 이 그대로 옮김. `gen_audit` 이름은 생성 공통 §G9.5 판 1 의 「감사 결과 요약」 뜻을 대체(그 문서에 대체 표시).

**영향받는 도구(이행 회차가 구현자에게 통지)**: 〔판 4.1〕 판 4 목록과 같고, 엔진 `scope.py` 는 **영향 없음**으로 바뀜(GE52), 레시피·config 는 회차 1(주석 초안·주석 블록·모델 설정 한 쌍 정리·`network_stages` — D2-0479), `docs/tools/rephrase.md`·`qagen.md` 에 명령 셋 절. 〔판 4 — 단계 3 준비〕 `rephrase`·`qagen`(명령 셋 `audit_import`·`rejudge`·`judge_compare` 추가 — 계약 판 2 유지, 다르게쓰기 묶음 판정 변형·`rp.align`) · `packages/pmodel-gen`(`audit.py` 새, `packflow` 판정 탭·`judge_items`, `pack` 변형 선언, `gencli`·`gencheck`·`compare`·`params`, `errors.ERRORS` — 엔진 `gc-7`) · `packages/pmodel-core` spine 타입 사전(새 타입 셋)·Q-E19 확인 · `packages/pmodel-testing`(새 타입·`scope.py` 이름) · 봉인 단계 도구(`tools/pbench` 등)는 **영향 없음**(D2-0475 — 선언 불변). 판 3 까지: `rephrase`·`qagen`(단계 1·2 전부 — `replay` 엔진, 열쇠 식, 사본) · `packages/pmodel-testing`(사본 검사 넓힘 — `RELEASES` 대조) · `packages/pmodel-core` spine(Q-E8 이 (가)로 정해지면 `PMODEL_ENDPOINTS` — Q-E11 뒤) · 생성 환경 잠금 `containers/gen-agent/`(§E9.8) · `derive`(qakit 사본이 생기면 `pmodel-verify` 사본도 함께 — 지금은 qakit 사본 없음 ㉠) · (앞으로) `rl`·`eval`(검증기 사본).

**영향받는 문서(이행 회차가 고침)**: `docs/tools/rephrase.md`·`docs/tools/qagen.md` 의 하네스·skill 자리 절(이 문서를 가리키게) + RP-10·QG-10(사본 대상) · `tools/{rephrase,qagen}/README.md`(deepagents 언급) · `tools/{rephrase,qagen}/pyproject.toml` 의 deepagents 주석(rephrase 13행 ㉠) · `docs/design/architecture.md` §2.3 규칙 10(사본 두 갈래 — §E7.1)·verifier 줄(Q-E3 뒤) · `docs/tools/spine.md` §3(사본 두 갈래 — 이 판에서 예고 문단만) · `docs/overview/status.md`(조율자).

## E12. 조사 문서와 달라진 곳

| 조사 P 의 문안 | 이 문서 | 이유 |
|---|---|---|
| §3.2·§3.11 「`_frame`·`toolspec` → 엔진 `frame`·`cli`」 | 옮기지 않음, 주입 | 다섯 도구 공유 사본 ㉠ — 옮기면 `chunk`·`derive`·`pbench` 와 갈라짐 |
| §3.3 skill 자리 `gen/base`·`gen/src/<층>` 처럼 축 폴더 | skill 폴더 이름 그대로(`rp-base` …), 축은 이름 틀로 | 이름이 열쇠·레코드에 들어 있어 바꾸면 판 잇기가 끊김 |
| §3.3 `defaults.yaml`(설정 기본값) | 두지 않음 — 묶음은 계약 상수만, 사람 값은 config, 묶음은 파라미터 **이름**으로 가리킴(판 1 의 `overrides` 표도 지움) | 같은 값을 두 곳에 두지 않음(D2-0282 ⑤·D2-0285 ①) 〔GE10〕 |
| §3.3 `pack.yaml plugins: [모듈 이름]` | 도구 코드가 보통 import, 묶음은 이름만 | 묶음 파일이 실행 코드를 고르는 길을 없앰(`_target_` 금지와 같은 선) |
| §3.1 ⑤ 「묶음의 모든 파일 digest 가 `unit_key` 에」 | 요청 쪽 지문만 `unit_key`, 검사 쪽은 `checker_version` — 경계는 「요청을 짓는 길」 | §G4.1 「검사기는 열쇠 밖」 유지 + 판 1 경계의 구멍 막음 〔GE5〕 |
| §3.6 `exact-span-1` | `qa-roundtrip-1`(지금 규칙 그대로) | 이행이 동작 보존이어야 함 |
| §4.2 단계 0(지금 진행 그대로 → 새 표본 감사 → 이행) | 기준 장부는 이미 있고(D2-0471 ④), 새 표본 감사는 판정 비교 뒤(D2-0471 ⑤) | D2-0470·D2-0471 순서 |

## E13. 판 2 고침 목록(감사 GE1~GE27)

### E13.1 막음·고쳐야 함

| GE | 무엇을 고쳤나 | 절 |
|---|---|---|
| GE1 | 검사 등록 이름 = 지금 검사 id(`rp.*`·`qg.*`·`c1.*`), 새 앞머리 `fact.*`·`qa.*`·`gen.*` 없앰, 이름 바꾸기는 별도 회차 | §E2.2·§E3.2·§E4.3·§E5.2·§E8·§E9.2·§E9.5·§E9.7 |
| GE2 | 실행 엔진 `replay` 정의, 단계 1 ① 을 `replay` 로 | §E2.5·§E2.3·§E9.2·§E9.7 |
| GE3 | 단계 3 결함률 출처 = 개발 묶음 라벨(고정 자료로 저장), 비열등 폭은 config | §E9.2 「단계 3 측정」·Q-E12·Q-E13 |
| GE4 | 파라미터 열쇠 쪽 표지·지금 열쇠 칸 전부의 판 2 자리 표·시험 | §E7.3·§E2.3 |
| GE5 | 경계 = 「요청을 짓는 길」, 플러그인 지문 = import 닫힘, `reads_params` | §E4.4·§E5.1 |
| GE6 | 플러그인 종류 `feedback` | §E2.3·§E3.2·§E5.1·§E9.4 |
| GE7 | 후보 여럿 순서를 코드대로, `#c{j}` 시드 규약 | §E3.1·§E9.5 |
| GE8 | `RELEASES.json`·사본 대조·`checker_version` 에 tree_digest | §E7.1·§E7.3 |
| GE9 | 사본 두 갈래(파일 사본·판 고정 패키지 사본), 고칠 문서·시험 목록 | §E7.1·§E9.6·spine.md §3 예고 |
| GE10 | 묶음 안 사람 값 금지 → 파라미터 이름 참조, 모드는 파라미터 | §E4.2·§E4.3·§E4.5 |
| GE11 | 여러 끝점(역할 표)·단계별 검사·호출 칸 이름·용도 어휘·거름 값 경로 정의, D2-0442 와 교차 판정 관계 정리, 예외는 사람 결정 Q-E11, §E4.6 범위 조건부 | §E3.6·§E3.1·§E4.2·§E4.5·§E4.6·§E10 |
| GE12 | 차이 목록에 레코드 `harness.version`·`gen.engine`·`gen.pack/gencore`·`contract_version`·끝점 사실, 틀 고유 시험 줄 | §E9.5·§E9.6 |
| GE13 | `source_digest` 지금 값 `[src, skills]`, `engine_versions` 는 derivation_key 입력, `GenChatModel` 정정 | §E7.3·§E9.3 |
| GE14 | Q-E1·E2·E9 닫힘(D2-0471), 단계 0 끝남, 기준 장부 꼴(도구마다 한 갈래), 사람 기준값 config 키 제안 | §E9.1·§E9.2·§E10 |
| GE15 | 잠금 새로 짓기·옛 환경 보존 절차 | §E9.8 |

### E13.2 권고 — 이 판에 반영

| GE | 반영 | 절 |
|---|---|---|
| GE16 | derive 에 qakit 사본 없음 명시, qakit 은 등록 없이 `plugins.py` 가 감쌈 | §E2.4·§E6·§E9.4·§E11 |
| GE17 | `testing/*` 사본 제외, 실행 엔진(`fake`·`replay`)은 `transport` 로 | §E2.2·§E7.1 |
| GE18 | `checks.yaml` 의 `config_key` 지움 — 파라미터 이름만 | §E4.3 |
| GE19 | 생성 공통 §G4.1 에 「검사기」 범위 정의(날짜·GE 표시 — 그 문서의 판 번호는 올리지 않음) · 같은 문서 §G3 「에이전트」 낱말·§G6.3 「한 run = 한 모델」 뜻에 대체 표시 | generation-common.md 머리·§G3·§G4.1·§G6.3 |
| GE20 | 「자기 소스를 바꾸는 길 없음」 이유 고침, 개발 명령과 「실행은 pmodel 으로만」의 관계 | §E7.2 |
| GE21 | `JUDGE_SAMPLING`·`CELLS` 이행 지도, `forms.yaml` 레코드 매핑 → `record.yaml` | §E9.3·§E4.1·§E4.3 |
| GE22 | D2-0049 인용 → D2-0282 ⑤·D2-0285 ① | 머리·§E1 ⑥·§E4.5·§E12 |
| GE23 | `compare`·`sheet` 명령 변화 | §E9.7 |
| GE24 | 판 축 관계 표 | §E7.5 |
| GE26 | `pack extract` 출처 기록(`extracted_from`) | §E4.2·§E7.2·§E9.4 |
| GE27 | 파라미터 참조 닫힌 변환표 | §E4.5 |

### E13.3 해당 회차로 넘김

| GE | 무엇 | 넘기는 곳 |
|---|---|---|
| GE25 | `docs/overview/status.md` 갱신(이 설계 판 2·감사 반영 상태) | 조율자(지금) |
| GE25 | 도구 `pyproject.toml` 의 deepagents 주석 정리(rephrase 13행 ㉠ 등) | 이행 단계 1 구현 회차(코드 쪽 파일) |
| GE9 일부 | architecture.md §2.3 규칙 10 문구, rephrase.md RP-10·qagen.md QG-10, qagen `test_shared_modules_identical` | 이행 단계 2 회차(이 판은 목록과 spine.md 예고만) |

### E13.4 판 2.1 — 재감사 GE28~GE49 가운데 이 회차(단계 1 첫 일)에 반영한 것

| GE | 반영 | 절 |
|---|---|---|
| GE28 | 단계 1 첫 줄에 계약 시험 고침, 기준선 대조 = 실패 메시지 단위, `packages/pmodel-testing` 실패 0 이 통과 조건. **실제 기준선은 8건**(재감사가 센 6건 + fx2·sc00 골든 2건 ㉠) | §E9.2 |
| GE29 | postcheck 이름 범위 — 엔진 공통 범위 정본 `scope.py` + 도구 `tool.toml [tool] check_prefixes`·`generation_engine` | §E2.3·§E9.7 |
| GE30 | replay: 끝점 사실 = units.json(env 무시)·건너뛰는 precheck 목록·spine 네트워크 선언 권고·실행 길 | §E2.5 |
| GE31 | 단계 1 에 사본 시험(①②③ + 두 도구 동일) | §E7.1·§E9.2 |
| GE36 | 계약 판 규칙 — 추가만이면 유지, 바꾸거나 지우면 올림 | §E7.5·§E9.7 |
| GE37 | env 로 엔진 덮어쓰기를 없앰 — 시험은 파라미터 | §E2.5·§E9.7 |
| GE39 | 짝 산출 기준·재생 산출은 승인하지 않고 대조 뒤 은퇴 | §E2.5·§E9.2 |

### E13.5 판 3 — 단계 1·2·2 보완 구현에 맞춘 곳(2026-11-14) 〔판 3〕

| 무엇 | 근거 | 절 |
|---|---|---|
| 판 표시·근거 결정(D2-0473·0474·0475) | 장부 | 머리 |
| 모듈 구성(`keys`·`packflow`·`fake`·`scope`·`factcheck` 엔진 정본, 아직 없는 `gencli`·`compare`·`errors.ERRORS`·`roles_from_env`) | `packages/pmodel-gen/src/pmodel_gen/` ㉠ | §E0·§E2.2·§E2.3 |
| 구현 이름: `GenError(error, message, item)`·`Transport`(`chat`·`get_json`·`models_fingerprint`·`close`·`replay_only`)·`HttpEngine`/`FakeEngine`/`ReplayEngine`·`LoopSpec`/`AgentRun`/`ToolLoopRunner.run(spec, ledger, ctx)`·`LOOP_RUNNERS` | `errors.py`·`transport.py`·`fake.py`·`cells/tool_loop.py` | §E2.3·§E2.4·§E2.5·§E3.4·§E7.1·§E9.3 |
| `ROLE_LIMITS.solver = None`·`CELL_ROLE`·`check_role_limits`, Q-E11 닫힘 | `endpoint.py:146·157` · D2-0473 ① | §E2.3·§E3.6·§E10 |
| 칸 실행 꼴(`PackRuntime`·`PluginCtx`·`validate_runtime`), 칸 표의 풀이·검증·판정·레코드 행 | `packflow.py` | §E3.2·§E3.3 |
| 판정·풀이 칸 전송 결함 → `c2.judge_incomplete`(run 계속, 연속 실패 상한 유지) | `packflow.py:643·759`·`ledger.py:137` · 커밋 `0f61be3` | §E3.1 · 생성 공통 §G3 대체 표시 |
| `loop` 열쇠 = 호출 칸 이름, 없는 `on` = 켬, 엔진 안 시험용 상한 기본값 | `pack.py` `LOOP_CELLS`·`packflow.py:77` | §E3.4·§E4.2 |
| 묶음 새 선언 키 표·`engine.min`·`flow.solve.k` 참조 자리·축 값 = skill 이름 | 두 `pack.yaml`·`pack.py:218·270·303`·`packflow.py` | §E4.2 |
| `checks.yaml` `always`·`table_when_enabled`·순서·같은 이름 `c1.form_parse`·내장 항목 걸린 글 건너뜀 | 두 `checks.yaml`·`packflow.py:335~357` | §E4.3 |
| 플러그인 프로토콜(`PluginCtx` 첫 인자·검사 목록·`Scored`·`llm_tool` None·`record` 모든 단위·`units`/`span` 흐름 밖) | `packflow.py:14~17` · 커밋 `0f61be3` | §E5.1 |
| 열쇠 쪽 분류 기준 한 줄(GE38)·`c2_retry`/`n_candidates` 검사 쪽·`harness.runner`·`units.json` 새 칸 | `keys.py:6·53·54`·`replay_diff.py:47` | §E7.3 |
| 봉인 단계 도구 불변(D2-0475)·`SEALED_TOOL_CHECK_PREFIXES` | `pmodel_testing/toolspec.py:275` · 커밋 `1207ba6` | §E7.6 |
| 진행 상태 표·단계 3 시작 조건(GE33·34·35·41·Q-E13·Q-E12) | 병합 `8a2abf9`·`895bf38`·`b15ea2a` · 재감사 | §E9.2 |
| 허용 차이 ⑪ `gen.harness.runner` ⑫ `units.json` `verifiers` 등 ⑬ `qagen.judge_probe.caught_by_kind`·`<도구>.pack` · `env.no_tracing` 지움 | `testing/replay_diff.py:40·47·59` · 커밋 `b5952aa` | §E9.5 · 생성 공통 §G4.3 |
| 계약 판 2 반영 상태·아직인 칸(`compare` 이전·`sheet` 없음) | 두 `tool.toml` | §E9.7 |
| 설계와 구현이 아직 다른 곳 ①~⑧ | — | §E9.9(새) |
| Q-E5 구현 자리·Q-E12 ② 닫힘·Q-E13 열림 | D2-0473 ② · `docs/tools/rephrase.md` 회차 메모 | §E10 |
| 타입 사전 제안 넷 미반영 확인·제안 보강(`harness.runner`·`plugins`·`verifiers`·`solve`/`filter` 부가 칸·개발 묶음 타입) | `types.toml` 309·333~335행 ㉠ | §E11 |
| 설계 시험 둘(`test_plugin_reads_params`·`test_llm_tools_pure`) 없음 표시 | grep ㉠ | §E5.1·§E5.3·§E9.9 |

### E13.6 판 4 — 공통 명령 틀 이전 반영·단계 3 준비 설계(2026-11-14) 〔판 4〕

| 무엇 | 근거 | 절 |
|---|---|---|
| 판 표시·머리말 | 병합 `59608c7`(구현 `95bf311`) | 제목·머리 |
| 모듈 구성에 `gencli`·`gencheck`·`params`·`runenv`·`compare`·`bound`·`testing/params_spy` 더함, 「아직 없는 모듈」에서 `gencli`·`compare` 지움(`errors.ERRORS`·`roles_from_env` 남음) | `packages/pmodel-gen/src/pmodel_gen/` ㉠ · `RELEASES.json` `gc-6` | §E0·§E2.2 |
| `gencli` 표를 구현 꼴로 — `GenTool`(= `ToolContext` 별칭)·`Prepared`·`RunCtx`·`run_generate`·`precheck`·`main`·`GenParamsBase` 28칸·`RunEnvMixin`·`gencheck` 함수표·`bound` | `gencli.py:52·66·102·506·881·929` · `params.py:110` · `runenv.py:34` · `gencheck.py:630·653` · `bound.py` | §E2.3·§E2.4·§E4.6 |
| `units` 플러그인 꼴 `PluginCtx.for_build`·`prepare` 훅에서 부름 | `packflow.py:182~198` · `gencli.py:609` · rephrase `cli.py:165`·qagen `cli.py:175` | §E5.1 |
| `test_plugin_reads_params` 있음·위반 정의·면제 둘과 조건 | `testing/params_spy.py` 머리 글 · 시험 셋 · `docs/tools/qagen.md` 단계 3 회차 메모(`qg.cpt_record` 결함) | §E5.1 |
| 진행 표 「공통 명령 틀 이전」 완료, 단계 3 조건에 §E9.10 가리킴, 조건 ⑥ 에 낡음 재확인 | 두 도구 계약 문서 「단계 3 회차 메모」 | §E9.2 |
| §E9.9 ①②③④⑥⑦ 닫음·⑤ 반 닫음·⑨ `errors.ERRORS`·⑩ `compare.same_setup` 묶음 지문 새로 | `gencheck.py:244` · 두 `tool.toml`(113·125행) · `pack.py:65·330~334·352~362` · `packflow.py:211~217` · `compare.py:29~39` · `errors.py` | §E9.9·§E9.7 |
| 단계 3 준비 설계 — 개발 묶음 구성표·`gen_audit`·`audit_import`·`rejudge`·`judge_rerun`·지표·채택 규칙·`judge_compare`·config 주석 블록·구현 회차 계획 | `work/p3-baseline/audit4~15` ㉠ · 기준 장부 `e948c598febc`·`3ca83ba5252c` ㉠ · D2-0468·0469·0471·0473 · 재감사 GE33·34·35·41 | §E9.10(새) |
| Q-E12 제안문 정본을 §E9.10 (라)로, Q-E13 등록 길 설계, 새 안건 Q-E14~Q-E17(사람)·Q-E18·Q-E19(조율자) | — | §E10 |
| 설계 범위 안의 결정 14·15, 타입 제안 ⑤ 갱신, 영향받는 도구 | — | §E11 |
| 생성 공통 §G9.5 의 `gen_audit` 뜻 대체 표시 | — | `generation-common.md` §G9.5 |
| 도구 계약 precheck 목록에 엔진 공통 항목(`pack.*`·`plugins.registered`·`replay.reuse_present`·`endpoint.roles`) | 두 `tool.toml [precheck] items` ㉠ | `docs/tools/rephrase.md` §5 · `qagen.md` §8 |

### E13.7 판 4.1 — 판 4 감사(GE50~GE71)·D2-0477~D2-0479 반영(2026-11-14) 〔판 4.1〕

감사 원문 [`docs/reviews/2026-11-14_generation-engine-audit-v4.md`](../reviews/2026-11-14_generation-engine-audit-v4.md). 처리 = 반영(이 판 문안) · 결정(사람 결정으로 확정한 것을 적음) · 회차 1(계약 회차가 옮길 것).

| GE | 등급 | 처리 | 절 |
|---|---|---|---|
| GE50 | 막음 | 반영 — 갈래 `second`·`both`·`and_member`·`combine`·「단독 채택 불가」 지움, 판정 모델 = gpt-oss 하나(D2-0478 ①), Q-E14~Q-E17 닫힘, 결정 값(40·40쌍·점 추정 + 두 끝) 채움 | 머리·§E9.2·§E9.10 전체·§E10·§E11 |
| GE51 | 막음 | 반영 — 새 역할 이름 표(`base`·`judge_reuse`·`judge_arms`·`origin_units`·`origin_texts`, 산출 `dev_audit`·`rerun`·`judge_report`), 기존 `chunks`·`registry`·`blocklist` 는 `commands` 만 더함, `audits` 한 항목 | §E9.10 (나) 「입력·출력」 |
| GE52 | 고쳐야 함 | 반영(감사 방향 가운데 「타입 checks」 쪽) — 관계 검사는 소비자 `requires`, 자기 꼴 검사는 `checks`, `scope.py`·`check_prefixes` 는 안 고침, `audit.*` → `devaudit.*` | §E9.10 (가)·(나) 「postcheck 이름 범위」 |
| GE53 | 고쳐야 함 | 반영 — 행에 `judge_input_sha256`·장부 위치(`unit_id`·`attempt`·`attempt_key`), 장부 위치 우선 잇기, `joined_by` 수 | §E9.10 (가)·(나) |
| GE54 | 고쳐야 함 | 반영 — 재구성 칸 `request` 를 저장 때 원본 단위 장부에서 채움, 못 채우면 `buildable = false`·이유, audit4 는 조각 집합이 기준에 없어 재구성 불가, 라벨 행 수 상한 230·230 으로 고침 | §E9.10 (가) |
| GE55 | 고쳐야 함 | 반영 — postcheck `rejudge.base_judge_covered`(소비자 requires), 기준 재생 = 언제나 `replay`, 생성 쪽 파라미터는 기준 `resolved_config`, precheck `rejudge.base_params_match`·오류 `rejudge_params_mismatch` | §E9.10 (나) |
| GE56 | 고쳐야 함 | 반영 — 단위로 셈(처음 통과시킨 시도 = 채택), 채택률 정의 한 줄, 단위 재표집 부트스트랩, 치우침 `no_rewrite_lost` 기록 | §E9.10 (다) |
| GE57 | 고쳐야 함 | 결정(D2-0479 ①) — 채택 규칙을 갈래 종류 둘(비용 절감·품질 개선)로, 품질 갈래 비용 상한 값은 사람 값 Q-E20 | §E9.10 (다)·(라)·§E10 |
| GE58 | 고쳐야 함 | 반영 — `limit` = 판정 항목 수(기준·개발 묶음 각각 앞 N), 파일럿 먼저, `judge_compare.no_limit` | §E9.10 (나)·(다)·(마) 회차 3 |
| GE59 | 고쳐야 함 | 반영 — 갈래 표·config 갈래에서 판정 모델 칸 지움, 정본 = `cross_judge.pairs`(spine 은 `paired_models` 로 전달) | §E9.10 (나)·(라) |
| GE60 | 고쳐야 함 | 결정(D2-0479 ② 상시 승인) — 회차 1 에서 조율자가 `network_stages` 에 더하고 장부 기록 | §E9.10 (마) 회차 1 ⑥ |
| GE61 | 고쳐야 함 | 반영 — 갈래마다 레시피 단계·`params_from_config` 경로(`synth.generation.judge_compare.arms.<이름>` 등) 초안, 회차 4(채택 뒤 묶음 판 올림) 더함 | §E9.10 (마) 회차 1 ⑧·회차 4 |
| GE62 | 고쳐야 함 | 반영 — Q-E18 닫힘(D2-0477) 표시, config 주석의 「Q-E18 확인 뒤」 지움 | §E9.10 (가)·(라)·§E10 |
| GE63 | 고쳐야 함 | 반영 — 파라미터 `audit_pins` + precheck `devaudit.files_pinned` + 오류 `audit_source_changed` | §E9.10 (가)·(라) |
| GE64 | 권고 | 반영 — Q-E17 근거를 「단일 비율 구간」과 「짝 차이」로 나눠 고침 | §E9.10 (다) |
| GE65 | 권고 | 반영 — 망침 고르기 = sha256(`probe:<seed>:<id>`) 순 ㉠ `packflow.py:1035` | §E9.10 (나) |
| GE66 | 권고 | 반영 — 파일 이름 꼴 `sheet[<n>\|_<몫>]`·`key[_<몫>]`·`labels[_<몫>]_<감사자>`, 라벨만 판 허용 ㉠ | §E9.10 (가) |
| GE67 | 권고 | 반영 — `judge_rerun` 출처 등급 synthetic | §E9.10 (나) |
| GE68 | 권고 | 반영 — `judge_variants/<이름>/` 허용 파일 넷·지문 규칙·판 올림 면제 범위 | §E9.10 (나) |
| GE69 | 권고 | 결정(D2-0479 ③) — 회차 1 에서 조율자가 모델 설정 한 쌍 정리·Q2-155·Q2-161 닫음, `pmodel status` 전후 확인 조건 | §E9.10 (마) 회차 1 ⑤⑦·§E10 |
| GE70 | 권고 | 반영 — 기준 장부는 `@v26`·`@v30` 판 고정으로 읽음, 파일럿 단계는 다시 돌리지 않음(단계 이름 지정 실행만), `judge_compare.same_base`·`no_limit` | §E9.10 (다)·(마) 회차 1 ⑦⑧ |
| GE71 | 권고 | 반영 — 판마다 `sampling` 기록(audit14 층화로 보임·audit15 아님 ㉠), 판정 통과분 결함률은 사후 층 가중 + 가중 안 한 값 나란히 | §E9.10 (가)·(다) |

**판 4.1 재감사(GE72~GE83, contract-auditor 2026-11-14 — 원문은 조율자가 `docs/reviews/2026-11-14_generation-engine-audit-v4.1.md` 로 저장) 처리** 〔판 4.1〕:

| GE | 등급 | 처리 | 절 |
|---|---|---|---|
| GE72 | 막음 | 반영 — 세 타입 문안에서 spine 금지 어휘(`verdict`·`judgment`·`judgement`) 제거: `outcome`·`raw_label`·`purpose(dev\|selection)`·`items_judged`·`tokens_per_item` | §E9.10 (가)·(나)·(다) |
| GE73 | 막음 | 반영 — 두 `tool.toml` 선언을 회차 2(파라미터 모델과 같은 커밋)로 옮김, 회차 1 = types.toml·문서·config·레시피 주석, 파라미터 목록에 소비 역할 이름 전부 | §E9.10 (마) 회차 1 ②·끝 조건·회차 2 표 |
| GE74 | 고쳐야 함 | 반영 — `rejudge` 레시피 초안에 `each_model`, 산출 이름 `.qwen3-5-122b-a10b`·`judge_compare` 참조 고침, 파라미터 `model`, `base_params_match` 가 모델 이름도 봄 | §E9.10 (나)·(마) ⑧ |
| GE75 | 고쳐야 함 | 반영 — 칸별 출처 표(장부 위치 = 단위 장부, 문체·대상 = 통과분 산출 → 시트 → 배정 재계산, 판정 입력 sha = `rejudge` 탭), `attempt_key` → `unit_key`, `devaudit.text_sha` 의 장부 대조 지움 | §E9.10 (가)·(나) |
| GE76 | 고쳐야 함 | 반영 — 시작 조건 ⑥ 을 파일럿 두 단계에 한해 「낡음을 장부에 적고 판 고정으로 읽음」으로 | §E9.2 |
| GE77 | 고쳐야 함 | 반영 — §E9.2 의 「비용 감소」 두 곳에 갈래 종류 구분(D2-0479 ①) | §E9.2 |
| GE78 | 고쳐야 함 | 반영 — `chunks` 권리 행위 `rejudge = "train"`(보수 쪽 — 설계 범위) | §E9.10 (나) 역할 표 |
| GE79 | 권고 | 반영 — 탭 완전성 칸 집합에 문답 왕복, 왕복 호출을 원격 어림에 더함 | §E9.10 (나) |
| GE80 | 권고 | 반영 — audit5 처럼 표지 없는 섞인 폴더는 열쇠 `task` 칸으로 가름 | §E9.10 (가)·회차 2 표 |
| GE81 | 권고 | 반영 — 회차 2 표에 감사 입력 금지 검사를 `generate` 에만 적용 | §E9.10 (마) 회차 2 |
| GE82 | 권고 | 반영(조율자 일로) — Q2-155·Q2-161 닫힘 표시·Q-E20 등록·`gen_pilot_compare` 의 Solar 참조 정리 | §E9.10 (마) 회차 1 ⑪ |
| GE83 | 권고 | 반영 — 새 산출 셋의 계보·출처 등급·권리 전달 | §E9.10 (나) 역할 표 |

### E13.8 판 4.2 — 판정 방식 비교 회차 2 구현(엔진 gc-7)·회차 1 감사(GE84~GE97) 반영(2026-11-15) 〔판 4.2〕

| GE | 처리 | 어디 |
|---|---|---|
| GE84 | 구현 — `compare` 가 같은 도구 갈래를 **모델 또는 하네스**로 가름(같은 모델이면 하네스만 달라야, 하네스 밖 설정은 같아야), `audits`(층위 `pair`) 짝 라벨 결함률을 참고 칸으로 · 레시피 `rephrase_/qagen_gen_single_call`(켜짐 스위치 배포 값 false)·`gen_cell_compare` | `compare.py` · recipe.yaml |
| GE85 | 구현 — 개발 묶음 전용 항목은 `chunks` 입력에서 조각 id 로 원문을 찾아 `source_sha256` 대조, 없으면 `chunk_absent` 로 빼고 셈 | `rejudge.audit_items` |
| GE86·GE94 | 구현 — `rejudge`·`judge_compare` precheck 에 `inputs.boundary_recheck`(입력 타입 checks 를 산출만으로 다시), `judge_compare` 의 `audits` 필수 | `rejudge.py`·`judgecmp.py`·두 도구 `validate` |
| GE87·GE92·GE93·GE96 | 문서 — 위 각 절 〔판 4.2〕 | §E9.10·§E10 |
| GE88·GE90·GE91 | 배선 — config 실키·`test_p1_close_te` 선언 집합·레시피 실행 단계(기준 장부 @v26·@v30, 원본 통과분 vN ↔ 단위 장부 vN+1, chunks·registry·blocklist @v3·@v7·@v2)·`compute.network_stages` 일곱(D2-0479 ②) | recipes/police |
| GE89 | 배선 — `gen_pilot_compare` 는 옛 기록 주석, 흐름 `research` 의 끝을 판정 비교 둘·생성 칸 비교로 | recipe.yaml·flows/research.yaml |
| GE95 | 읽는 도구 없는 결정 값 둘은 실키로 두지 않음 | synth.yaml 주석 |

**구현이 타입 record 에 더한 칸**(types.toml 은 계약 담당 — 반영 요청): `judge_rerun` items 의 `stratum`(층 가중 GE71 의 층 — 기준 장부 단위의 원천 갈래)·`rejudge.json` 의 `tap.base_digest`·`tap.seen_digest`(탭 열쇠 집합 지문 — `base_judge_covered` 를 산출만으로 다시 봄)·`probe.by_kind` · `gen_audit` 행 `origin.matched`·`origin.how`(장부 위치를 찾은 방법) · `judge_compare` 지표의 몇 칸(`accept_rate{n, accepted, rate}`·포착률·정상 통과율의 rate·`pass_defect.common.units`·`topup_pick`·`dev_estimate{k, n, rate}`·diffs 의 `n_pairs`).

**구현 범위 안의 결정**: `judge_input_sha256` = sha256(canonical{unit_id, assignment, text}) · `item_id` = sha256(unit_id ␟ attempt|`-` ␟ judge_input_sha256) · 기준 재생 중 기준에 없는 요청(`replay_miss`)도 `rejudge_base_mismatch`(`rejudge.base_replays`)로 판정 전에 멈춤 · 갈래 판정 실행기는 기준 재생 실행기에서 판정 쪽 장부·도구 반복 설정·판정 변형만 바꾼 것(생성 칸은 부르면 멈추는 엔진) · 판정 변형 점검표 `checklist.md` 는 머리 YAML 블록에 {reasons, items} · `rp.align`(다르게쓰기 `rpalign.py`, 새 등록 모듈 `plugins_judge.py`) — 문장 나누기는 엔진 사실 검사기의 문장 조각, 맞대기는 순서를 지키는 동적 계획(1:1·2:1·1:2·빠짐·덧붙음, 2-그램 자카드 문턱 0.15) · 감사 폴더의 숨은 항목·하위 폴더는 읽기·고정 대상이 아님 · 개발 묶음(`gen_audit`)은 synthetic 등급으로 확정(`commit_outcomes`).

