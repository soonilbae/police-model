# tests/vslice — 세로 한 줄 합성 상류(가짜 ingest 산출물)와 수용 시험 하네스

법령·판례·행정규칙(+ 권리 deny 원천 `synth_denied`)의 ingest 꼴 산출물(raw_files·text_jsonl)을 임시 루트에 만듭니다. manifest 는 spine API(`pmodel_core.manifest.ArtifactWriter`)로 쓰고, 문장은 모두 지어낸 것(「가상…」·번호 99xxxx)입니다. 같은 씨앗이면 같은 바이트입니다.

1. 이 디렉터리 시험에서: fixture `vslice_upstream`(세션 한 벌, 읽기만) · `make_vslice_upstream(seed=…, sources=(…), denied_rights={…})`(새 루트 — 고쳐 쓰는 음성 대조용).
2. 다른 시험(tools/<도구>/tests)에서: `spec = importlib.util.spec_from_file_location("vslice_upstream", REPO / "tests/vslice/make_upstream.py")` → `mu = sys.modules["vslice_upstream"] = importlib.util.module_from_spec(spec); spec.loader.exec_module(mu)`(sys.modules 등록은 dataclass 가 요구) → `up = mu.build(tmp_path)`.
3. 명령 줄: `uv run --offline python tests/vslice/make_upstream.py <root>` → `<root>/output/ingest/{law,precedent,admrul,synth-denied}-{raw,text}/<id12>/`·`<root>/corpus/`(가짜 원천 파일)·`<root>/recipe/sources.toml`(원천 레지스트리 fixture), 요약 JSON 을 stdout 에.
4. 참조: `up.arts[<원천>]["text_ref"]` = `art://ingest/<이름>-text@v1`(spine resolver 로 해석됨), 경로·content_id 는 `["text"]`·`["text_cid"]`. 판례 원천 파일은 parquet 대신 JSON 입니다.
5. 특이점(조문 헤딩 변형·한 줄 다항목 극성·같은 번호 다른 법원·원심 연결·별표 사본 dup_group·선고일자 null·단기 연호·긴 문서·빈 본문·PII 꼴·qa_context 문서 …)은 `mu.QUIRKS` = (키, 원천, 문서 id, 뜻) — 하류 시험은 이 id 로 기대값을 고정합니다. 자체 시험: `uv run --offline pytest -q tests/vslice`.

## 수용 시험 하네스(게시판 27번 2단계)

- `vslice_lib.py` — 도구 단독 실행(protocol 1: `python -m pmodel_<도구> <명령> --params … --out … --run-dir …`, ckpt·cpt·eval 은 `envs/train-hf` 인터프리터, 하위 프로세스는 netblock 으로 네트워크 차단)·`Chain`(열 단계를 필요한 것만 한 번씩, `limit=` 이면 표본 사슬)·계약 문안 독립 재계산(norm-1·조문 헤딩·적격·판시사항 분절·보존 규칙·MMIDIDX)·`recommit`(내용만 틀린 변조 사본을 spine 쓰기 규약으로 확정 — postcheck 음성 대조 재료)·`make_fixture_registry`(계약 문안으로 계산한 보존 ID 판 — prep·derive 를 pbench 와 떼어 시험).
- `fixtures/make_tokenizer.py` + `fixtures/tiny-tokenizer/` — 시험용 작은 토크나이저(어휘 1,024, 원천 발췌 없음) 생성 스크립트와 기대 출력. `envs/train-hf/bin/python -I tests/vslice/fixtures/make_tokenizer.py --check` 로 바이트 대조(fixture 문장을 바꾸면 다시 생성).
- 시험: 도구별 `tools/<도구>/tests/test_<도구>_te.py`(PB·PR·DV·MX·CK·CP·EV — 시험 이름에 번호), 한 줄 종단 `test_vslice_chain.py`(VL-01~12). 모두 `slow`(하위 프로세스) 또는 `gpu` — 기본 빠른 묶음에서 빠짐. 돌리기: `uv run --offline pytest -q -m "slow or gpu or not slow" tests/vslice tools/{pbench,prep,derive,mix,ckpt,cpt,eval}/tests/test_*_te.py`.
- spine 실제 경로: `vslice_spine.py`(켜진 레시피 블록 + fixture 출력 루트 + 기계 설정 파일 하나로 `pmodel run <단계> --limit` — 참조는 레시피 그대로 `@approved`, 사람 승인은 `approve()` 가 승격 장부에 적어 흉내) · 시험 `test_vslice_spine_path.py`(VL-10 S1·VL-06 plan_stage·S1b·S6·S7·precheck.json·show 표지 — 파일 이름은 packages/pmodel-core/tests/test_vslice_spine.py 와 겹치지 않게).
- 음성 대조는 `Chain.fork(dest)` 로 루트를 통째 복사한 별도 출력 루트에서만(`recommit(..., out=ch.out)`), 시험 손잡이(가짜 엔진 등) 산출물도 마찬가지.

### 정제 판 2 이후 registry 역할 분리

`Chain()`의 기본 `fixture_registry=False`는 그대로이며 `ids()`는 실제 pbench ids의 **배선판**을 실행하고 반환한다. pbench 선택·표본 바닥·원장·재현성 검증을 합성 registry로 대체하지 않는다.

정제 판2는 purpose=study인 제어 목록만 받으므로 `consumer_registry()`는 배선판의 선택 단위/입력 coverage를 유지한 **명시적인 합성 study-control fixture**를 별도로 만든다. 이 artifact는 `producer.tool=fixture`와 `params.fixture`로 합성임을 표시한다. 실제 pbench study 생성·승인을 검증했다고 주장하지 않는다. 원래 wiring artifact는 바꾸지 않는다. clean·derive·holdout·mix는 이 제어 fixture를 함께 사용하고, prep2 marks는 별도의 명시적 empty synthetic marks로 배선한다. 표시 정책 자체는 전용 marks 음성시험과 H20 실제 cross→소비자 검증으로 확인한다.

`test_vslice_registry_split.py`는 기본 실제 producer 유지, 단위 bytes 보존, 명시적 fixture 출처, study 제어 입력 양성 및 실제 wiring을 prep2에 직접 주면 거부하는 음성 대조를 함께 검증한다. 실제 보호 문항이나 원본 corpus를 이 fixture에 복사하지 않는다.
