# tool-builder 기억 색인

## 교훈(feedback)
- [dont-cite-coordinator-as-contract](feedback-dont-cite-coordinator-as-contract.md) — 조율자 메시지의 부연을 계약 문장으로 인용하지 마라 — 코드에 근거를 적기 전에 계약 원문과 ADR 본문을 직접 열어라
- [id-overlap-namespace](feedback-id-overlap-namespace.md) — ID 겹침·중복은 네임스페이스 안에서만 세라 — 계약에 적힌 겹침 수치를 그대로 믿지 말고 방법까지 재현해 보라
- [missing-is-not-zero](feedback-missing-is-not-zero.md) — 아직 재지 않은 칸에 0 을 적지 마라 — null 과 왜 비었는지를 함께 적는다. 집계·감사 산출에서 반복해 나는 결함이다
- [negative-control](feedback-negative-control.md) — 게이트 PASS 만으로 완료가 아니다 — 일부러 망가뜨려 FAIL 하는지 보이고 되돌린 출력까지 보고에 넣는다
- [numbers-explain-themselves](feedback-numbers-explain-themselves.md) — 산출의 숫자는 자기 뜻을 스스로 밝혀야 한다 — rows_meaning·scope·status 같은 옆칸을 붙이라는 확인된 선호
- [report-dont-fix-contracts](feedback-report-dont-fix-contracts.md) — 계약·다른 단위의 결함은 고치지 말고 선택지와 근거를 붙여 보고한다 — 특히 계약과 구현이 말이 다를 때
- [sandbox-not-real-root](feedback-sandbox-not-real-root.md) — 산출이 바뀌는 수정은 DSM_ARTIFACT_ROOT 샌드박스에서만 검증한다 — 진짜 루트 재실행은 사람이 잡는다
- [suspect-your-own-metric](feedback-suspect-your-own-metric.md) — 새로 만든 지표가 0% 나 100% 에 붙으면 규칙이 아니라 자를 잰 것이다 — 보고 전에 자를 먼저 의심하라
- [independent-ruler-before-done](feedback-independent-ruler-before-done.md) — PASS·재현 일치여도 독립 자(원천 한글 수 vs 산출)로 보존을 재라 — 중첩 HTML 표 유실을 이것만 잡음
- [postcheck-catches-contract-gap](feedback-postcheck-catches-contract-gap.md) — 선언된 postcheck 를 먼저 짓고 경계 사례 합성 fixture 로 돌려라 — 계약 두 문장 충돌을 실행 전에 잡음
- [measure-memory-as-process-tree](feedback-measure-memory-as-process-tree.md) — 메모리는 프로세스 나무 PSS 합으로 재라(time 최대 RSS 는 하나뿐) — 판례 0.8 vs 18.9 GB, 워커 효과도 재 보고 적기
- [unit-test-every-render-branch](feedback-unit-test-every-render-branch.md) — 종단 fixture 가 안 지나는 갈래(표 등)는 렌더·되돌림 왕복 단위 시험으로 — pdf2md unrender 표 결함을 이것만 잡음
- [tool-input-unicode-escapes](feedback-tool-input-unicode-escapes.md) — 도구 입력의 \uXXXX 는 소스에 글자로 풀린다 — 정규식 쓴 뒤 비인쇄 글자 0 인지 세라
- [worker-process-orphans](feedback-worker-process-orphans.md) — 작업 프로세스는 subprocess+PDEATHSIG(forkserver 풀은 고아·__main__ 재실행) · ruff unsafe fix 가 print 를 지
- [verify-v1-golden-exists](feedback-verify-v1-golden-exists.md) — 계약이 가리키는 v1 golden 이 실제로 있는지 grep 먼저 — mix MMIDIDX 는 v1 에 없었음
- [rule-table-dead-category](feedback-rule-table-dead-category.md) — 우선순위 규칙 표는 범주마다 합성 1건으로 「항상 0」 죽은 범주 확인 — prep 차량 번호 사례
- [contract-literal-over-interpretation](feedback-contract-literal-over-interpretation.md) — 애매한 계약 문안도 글자 그대로 구현, 더 나은 해석은 계약 질문으로(시험 오라클이 문안대로 읽음)
- [gpu-negative-control-forward](feedback-gpu-negative-control-forward.md) — 결정 조건 끄기 음성 대조: 학습은 실제로 갈리나 순전파 평가는 안 갈림 — 두 번 돌려 확인, 필요하면 시각 파일
- [abs-path-check-roots](feedback-abs-path-check-roots.md) — 절대경로 검사에 /tmp 같은 한 조각 경로 넣지 마라(어휘 파일 오탐), scratchpad 의 profile.py 가 stdlib 가로챔
- [ruff-format-vendor](feedback-ruff-format-vendor.md) — ruff format 을 src 통째로 돌리면 _vendor 사본이 어긋남 — 파일 지정, 지문 전 v3 와 diff
- [declared-measure-text-vs-impl](feedback-declared-measure-text-vs-impl.md) — tool.toml measure 문안이 구현보다 넓을 수 있다(graded·preference 위치 히스토그램) — 새 kind 를 낼 때 문안을 한 줄씩 대 보
- [new-type-needs-types-block](feedback-new-type-needs-types-block.md) — tool.toml 새 타입은 types 블록 없으면 레시피 전체 recipe_invalid — 짝 병합, types.toml 임시 패치도 금지
- [conftest-negative-control](feedback-conftest-negative-control.md) — trainset conftest 가 worktree src 를 앞에 넣어 PYTHONPATH 사본 무시 — 음성 대조는 사본 디렉터리에 시험+conftest
- [bf16-batch-shape-noise](feedback-bf16-batch-shape-noise.md) — bf16 몸통은 배치 모양마다 비트가 달라 — 머리·자리 계산 대조는 같은 배치 모양 위에서, 음성 대조와 함께
- [baseline-from-archive](feedback-baseline-from-archive.md) — 고치기 전 시험 기준선은 git archive HEAD 사본에서 — 작업 사본에서 돌리며 고치면 하위 프로세스가 새 코드를 읽어 오염
- [vendor-hand-edit-needs-release](feedback-vendor-hand-edit-needs-release.md) — 공용 엔진 정본 한 줄 변경도 판 올림+vendor sync — 손 고친 사본은 머리 sha256 낡아 check 실패
- [golden-includes-derivation-key](feedback-golden-includes-derivation-key.md) — 바이트 골든에 derivation_key 가 들면 소스 변경마다 깨짐 — 주석 한 줄 음성 대조로 증명, worktree 에서 stash 금지
- [mandatory-param-vs-tester-files](feedback-mandatory-param-vs-tester-files.md) — 필수 칸을 더하기 전 시험자 파일이 params 를 직접 짓는지 grep — 모순이면 사본 증거와 함께 보고

## 참고(reference)
- [review-findings-in-transcripts](reference-review-findings-in-transcripts.md) — 브리프의 ux·감사 번호(N4 등) 원문은 세션 transcript subagents/*.jsonl 에 — 찾는 법

## 회차 기록(project) — 도구별, 이름이 곧 회차

- **train**: [train-hf-determinism](project-train-hf-determinism.md) [train-hf-zstd-missing](project-train-hf-zstd-missing.md) [train-tr6](project-train-tr6.md)
- **pdfium**: [pdfium-quirks](project-pdfium-quirks.md)
- **uv**: [uv-offline-hfxet](project-uv-offline-hfxet.md)
- **ingest**: [ingest-v11-lock-and-index](project-ingest-v11-lock-and-index.md) [ingest-v12-chunk-fail-and-full-sample](project-ingest-v12-chunk-fail-and-full-sample.md)
- **ingest**(이어): [ingest-v14-json-records](project-ingest-v14-json-records.md) [ingest-v16-qa-dialogue-mrc](project-ingest-v16-qa-dialogue-mrc.md) [ingest-v17-protocol-bykey](project-ingest-v17-protocol-bykey.md)
- **ingest**(이어): [ingest-v18-authored-items](project-ingest-v18-authored-items.md) [ingest-v19-bench-fetch](project-ingest-v19-bench-fetch.md)
- **v18**: [v18-blocked-points-round](project-v18-blocked-points-round.md)
- **pbench**: [pbench-v4-study-registry](project-pbench-v4-study-registry.md) [pbench-v4-contract-fix-round](project-pbench-v4-contract-fix-round.md) [pbench-holdout-dev](project-pbench-holdout-dev.md)
- **pbench**(이어): [pbench-final-s1](project-pbench-final-s1.md) [pbench-s2-near-dup](project-pbench-s2-near-dup.md)
- **pdf2md**: [pdf2md-v3-digits](project-pdf2md-v3-digits.md)
- **verdict**: [verdict-v1-build](project-verdict-v1-build.md)
- **ckpt**: [ckpt-v2-gate-chain](project-ckpt-v2-gate-chain.md) [ckpt-verdict-d2-0398-fixes](project-ckpt-verdict-d2-0398-fixes.md) [ckpt-gemma4-adapter](project-ckpt-gemma4-adapter.md)
- **ckpt**(이어): [ckpt-d2-0675-instruct-nll](project-ckpt-d2-0675-instruct-nll.md) [ckpt-mix-bos-template-gb](project-ckpt-mix-bos-template-gb.md)
- **prep**: [prep-regroup-spool](project-prep-regroup-spool.md) [prep-cross-parallel](project-prep-cross-parallel.md)
- **mix**: [mix-count-census](project-mix-count-census.md) [mix-bos-prefix](project-mix-bos-prefix.md) [mix-v7-sft-configreads](project-mix-v7-sft-configreads.md) [mix-v7-m2-blend](project-mix-v7-m2-blend.md)
- **mix**(이어): [mix-v7-m3-rl](project-mix-v7-m3-rl.md) [mix-scale-d2-0532](project-mix-scale-d2-0532.md) [mix-v8-m4](project-mix-v8-m4.md) [mix-m5-ruleqa](project-mix-m5-ruleqa.md)
- **mix**(이어): [mix-m6-floor-samefact](project-mix-m6-floor-samefact.md) [mix-v9-mxrw](project-mix-v9-mxrw.md) [mix-ps-calc](project-mix-ps-calc.md) [mix-ov1-13gram](project-mix-ov1-13gram.md)
- **mix**(이어): [mix-corpus-dir-argv](project-mix-corpus-dir-argv.md) [mix-cb-closed-book](project-mix-cb-closed-book.md) [mix-sq1-sft-filters](project-mix-sq1-sft-filters.md) [mix-cb2-one-item](project-mix-cb2-one-item.md)
- **mix**(이어): [mix-ex3-eg4](project-mix-ex3-eg4.md) [sft-impl-b-balance-judge](project-sft-impl-b-balance-judge.md) [mix-ov-pick-overlay](project-mix-ov-pick-overlay.md) [mix-ov2-ov2rule](project-mix-ov2-ov2rule.md) [mix-rel-v14](project-mix-rel-v14.md) [mix-rel2-blend-relevance](project-mix-rel2-blend-relevance.md)
- **eval**: [eval-fewshot-fs1](project-eval-fewshot-fs1.md) [eval-forms-f1f2](project-eval-forms-f1f2.md) [eval-heldsuite-h1](project-eval-heldsuite-h1.md) [eval-heldsuite-h2](project-eval-heldsuite-h2.md)
- **eval**(이어): [eval-finalqc-qc1-qc2](project-eval-finalqc-qc1-qc2.md) [eval-qc3-d2-0571](project-eval-qc3-d2-0571.md) [eval-gen-v1v2](project-eval-gen-v1v2.md) [eval-probe-efp](project-eval-probe-efp.md)
- **eval**(이어): [eval-watchsuite-fwgen](project-eval-watchsuite-fwgen.md) [eval-trainblock-tb1](project-eval-trainblock-tb1.md) [eval-batch-invariant-policy](project-eval-batch-invariant-policy.md)
- **eval**(이어): [eval-gemma-turn-end-stop](project-eval-gemma-turn-end-stop.md) [eval-compat-probe](project-eval-compat-probe.md) [eval-t3e-adapter](project-eval-t3e-adapter.md) [eval-ctx-engine-len](project-eval-ctx-engine-len.md)
- **qagen**: [qagen-v2-build](project-qagen-v2-build.md) [qagen-v23-tuning](project-qagen-v23-tuning.md) [qagen-v26-target-selection](project-qagen-v26-target-selection.md) [qagen-v28-case-facts](project-qagen-v28-case-facts.md)
- **qagen**(이어): [qagen-v33-ident-topics](project-qagen-v33-ident-topics.md) [qagen-v34-rule-cleanup](project-qagen-v34-rule-cleanup.md) [qagen-v35-align-topic](project-qagen-v35-align-topic.md)
- **qagen**(이어): [qagen-recheck-unswap](project-qagen-recheck-unswap.md) [qagen-d2-0496-forms-addenda](project-qagen-d2-0496-forms-addenda.md) [qagen-held-items-d2-0497](project-qagen-held-items-d2-0497.md)
- **qagen**(이어): [qagen-bulk-gc11](project-qagen-bulk-gc11.md) [qagen-v37-answer-shape-refilter](project-qagen-v37-answer-shape-refilter.md) [qagen-bm25-speed](project-qagen-bm25-speed.md)
- **qagen**(이어): [qagen-kci-speed-2](project-qagen-kci-speed-2.md)
- **fluency**: [fluency-fc3](project-fluency-fc3.md)
- **gen**: [gen-v25-cross-judge](project-gen-v25-cross-judge.md) [gen-engine-step1](project-gen-engine-step1.md) [gen-engine-step2](project-gen-engine-step2.md) [gen-engine-step2b-flow](project-gen-engine-step2b-flow.md)
- **gen**(이어): [gen-engine-step3-gencli](project-gen-engine-step3-gencli.md) [gen-bulk-gc11](project-gen-bulk-gc11.md) [gen-nosecrets-gc12](project-gen-nosecrets-gc12.md)
- **rephrase**: [rephrase-v29-pass-rate](project-rephrase-v29-pass-rate.md) [rephrase-v211-diversity](project-rephrase-v211-diversity.md) [rephrase-v212-defect-checks](project-rephrase-v212-defect-checks.md)
- **rephrase**(이어): [rephrase-v213-consolidation](project-rephrase-v213-consolidation.md)
- **judge**: [judge-compare-round2](project-judge-compare-round2.md) [judge-compare-round4](project-judge-compare-round4.md)
- **sftgen**: [sftgen-v1-build](project-sftgen-v1-build.md) [sftgen-firstlook-fix](project-sftgen-firstlook-fix.md) [sftgen-held-items-gc10](project-sftgen-held-items-gc10.md)
- **sftgen**(이어): [sftgen-v12-audit28-fixes](project-sftgen-v12-audit28-fixes.md)
- **trainset**: [trainset-r1-verify](project-trainset-r1-verify.md) [trainset-r2-build](project-trainset-r2-build.md) [trainset-r3-qa](project-trainset-r3-qa.md) [trainset-d2-0505](project-trainset-d2-0505.md)
- **trainset**(이어): [trainset-d2-0510](project-trainset-d2-0510.md) [trainset-r4-019-interp-sheet](project-trainset-r4-019-interp-sheet.md) [trainset-r5-calc](project-trainset-r5-calc.md)
- **trainset**(이어): [trainset-r7-cpt](project-trainset-r7-cpt.md) [trainset-r8-cpt-docs](project-trainset-r8-cpt-docs.md) [trainset-r9-wiring](project-trainset-r9-wiring.md)
- **trainset**(이어): [trainset-t8-leak-d2-0555](project-trainset-t8-leak-d2-0555.md) [trainset-t8-leak-d2-0557](project-trainset-t8-leak-d2-0557.md) [trainset-mcq-d2-0679](project-trainset-mcq-d2-0679.md)
- **trainset**(이어): [project-trainset-exam-ex1](project-trainset-exam-ex1.md) [trainset-ex2](project-trainset-ex2.md) [trainset-ex4-impl](project-trainset-ex4-impl.md) [trainset-ex5-impl](project-trainset-ex5-impl.md) [trainset-general-ts](project-trainset-general-ts.md)
- **casegen**: [casegen-cg1](project-casegen-cg1.md) [casegen-cg2](project-casegen-cg2.md) [casegen-cg4](project-casegen-cg4.md) [casegen-bl-m](project-casegen-bl-m.md) [casegen-bl-p](project-casegen-bl-p.md)
- **casegen**(이어): [casegen-firstlook-fix](project-casegen-firstlook-fix.md) [casegen-k6-victim](project-casegen-k6-victim.md) [casegen-q-stage-cg5](project-casegen-q-stage-cg5.md)
- **casegen**(이어): [casegen-firstlook-sibling](project-casegen-firstlook-sibling.md)
- **cpt**: [cpt-c1-schedule](project-cpt-c1-schedule.md) [cpt-c2-engine](project-cpt-c2-engine.md) [cpt-c3-resume](project-cpt-c3-resume.md) [cpt-c4-preflight](project-cpt-c4-preflight.md) [cpt-c5-alarms](project-cpt-c5-alarms.md)
- **cpt**(이어): [cpt-clora](project-cpt-clora.md) [cpt-c6-ln](project-cpt-c6-ln.md) [cpt-ccb-closed-book-order](project-cpt-ccb-closed-book-order.md) [cpt-fused-unified-text](project-cpt-fused-unified-text.md)
- **cpt**(이어): [cpt-full-resume-noise](project-cpt-full-resume-noise.md) [cpt-pt5-impl](project-cpt-pt5-impl.md) [cpt-tp-impl](project-cpt-tp-impl.md) [cpt-graft-r2](project-cpt-graft-r2.md) [cpt-graft-delta](project-cpt-graft-delta.md) [cpt-delta2-breakdown](project-cpt-delta2-breakdown.md)
- **respgen**: [respgen-r1](project-respgen-r1.md) [respgen-r1b-mix-ps](project-respgen-r1b-mix-ps.md) [respgen-registry-entry](project-respgen-registry-entry.md) [respgen-d2-0654-quality](project-respgen-d2-0654-quality.md) [respgen-rsrw](project-respgen-rsrw-selfrw-selfgen.md) [respgen-srw2-v4](project-respgen-srw2-v4.md) [respgen-srj](project-respgen-srj-rejection.md) [respgen-tch-eval-srv](project-respgen-tch-eval-srv.md)
- **sft**: [sft-probe5b-it-bf16-noise](project-sft-probe5b-it-bf16-noise.md) [sft-s1-build](project-sft-s1-build.md) [sft-s2-preflight](project-sft-s2-preflight.md) [sft-s3-lora](project-sft-s3-lora.md) [sft-s4-segments](project-sft-s4-segments.md) [sft-v7-impl-a](project-sft-v7-impl-a.md) [sft-a2-train-keep](project-sft-a2-train-keep.md) [sft-t3s-adapter](project-sft-t3s-adapter.md)
- **rm1**: [rm1-device-cache-ignore](project-rm1-device-cache-ignore.md)
- **training**: [training-audit-tt-fixes](project-training-audit-tt-fixes.md)
- **qw1**: [qw1-qw2-shape-and-rewriter-key](project-qw1-qw2-shape-and-rewriter-key.md)
- **vllm**: [vllm-worker-ckpt-view](project-vllm-worker-ckpt-view.md) [vllm-flashinfer-jit-ninja](project-vllm-flashinfer-jit-ninja.md)
- **exam**: [exam-ex1b](project-exam-ex1b.md) [exam-ex1c](project-exam-ex1c.md) [exam-ex1d](project-exam-ex1d.md) [exam-eg1-pool-gen](project-exam-eg1-pool-gen.md) [examgen-eg2b](project-examgen-eg2b.md) [exam-ex1e](project-exam-ex1e.md) [examgen-eg2c](project-examgen-eg2c.md)

## 그 밖(옛 평면 목록에서 옮김)
- [examgen-ej1b-limit-basis](project-examgen-ej1b-limit-basis.md) — examgen EJ1b: calibrate limit·basis 빈칸 · worktree 에서 precheck-only 원격 0(끝점 127.0.0.1:9) · uv offline 우회
- [examgen-ej1-calibrate](project-examgen-ej1-calibrate.md) — examgen EJ1 calibrate·codes: 판정 파일 B 빈 근거 97행·egj-3·엔진 사적 함수 재사용·status 그림자 루트
- [examgen-ej2-impl](project-examgen-ej2-impl.md) — EJ2 묶음 고침: calls 장부 request 는 키 정렬·gen 호출 차례는 call_key 로 뒤집힘·그림자 루트
- [examgen-ej3-accept2](project-examgen-ej3-accept2.md) — EJ3 판 2·gc-16: call_key 에 unit_key 없음 → 판 바뀌어도 재생 대조 · 설계자 셈 반복 짝짓기 오류 · eg.vetted 충돌
- [examgen-eg2](project-examgen-eg2.md) — examgen EG2: 엔진 gc-14 판정 꼴 단계 장치·내장 빈 양식이 도구 검사 가림·types checks∩requires 금지
- [ux-d2-0845-messages](project-ux-d2-0845-messages.md) — 문구 회차: trainset 기준선 기존 실패 11건·general 그림자 건조 실행 요령·Nemotron 해시는 경로만 다름
- [egfix-pool2-compat](project-egfix-pool2-compat.md) — EG-fix: trainset [compat] 교환(exam_pool 빼고 exam 더함)·시제품 정규식 비용 부풀림·worktree pmodel.toml status
