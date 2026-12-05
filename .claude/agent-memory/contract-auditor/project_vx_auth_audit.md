---
name: project-vx-auth-audit
description: 2026-12-05 VX-auth(D2-1248 Vertex 끝점 인증 계약) 감사 지적 VA1~VA13 — 다음 번호 VA14
metadata:
  type: project
---
2026-12-05 감사 대상: generation-common §G5.5 · spine §5.24 · engine §E7.7 · respgen §35.34 · Q2-293(커밋 ba250a44, 뒤 D2-1249 리뷰·D2-1250 동시 64 결정).
- VA1 높음: §E7.7 이 엔진 errors.ERRORS 정본에 새 오류 둘 → test_errors_canon(rephrase·qagen tool.toml·errors.py 바이트 같음) 실패, 고치면 「소스 지문 불변」 깨짐
- VA2 높음: §G5.5 ⑦ 「model 바뀌어도 열쇠 그대로」는 respgen 만 참 — pmodel-gen call_key 에 served_model(=끝점 표 model) 듦
- VA3 중: Q2-293 「넘치면 같은 요청 재전송·결과 불변」 거짓 — served MAX_RESEND 3 뒤 connect 결측 → 다음 씨앗 재시도
- VA4 중: 장부 D2-1239·1243 에 자격 증명 경로·project 이름 앞부분(비밀/준비밀 규칙과 충돌)
- VA5 중: gencheck.secret_scan(gen.no_secrets) 이 gcp 비밀 못 봄, respgen 엔 출력 비밀 검사 없음
- VA6 중: §G5.5 ⑨ 영향 도구를 rephrase·qagen 만 — 실제 교차 판정 짝 쓰는 도구 다섯; paired 정지 문구가 짝 빼라 권함
- VA7 respgen gcp_auth 사본 동일성 시험 없음 · VA8 httpx 예외 url 노출 자리(gencheck._get_models·gencli:382)
- VA9 시험 손잡이(TOKEN_URIS·시계) env 손잡이 금지 명시 필요 · VA10 precheck 발급 비대칭·declared 지문 꼴
- VA11 되돌리기 줄 max_len 32768 낡음(지역 서빙 131072, D2-1217)·변경안 32 → 64 결정 반영 · VA12 env_file 저장소 안(.env) vs §G5.2 거부 규칙 · VA13 ⓔ 시험이 gc-16 사본만
**Why:** 재감사가 VA 번호로 올 수 있음. **How to apply:** 바뀐 축만 다시 보고 다음 번호 VA14 부터.
