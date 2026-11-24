---
name: blend-format-check
description: blend 표본(2dd8eddc82e8) 검증 2026-11-23 — 수지·경계 독립 일치, 표본 편중, 표본판 차단목록 사용, 문답 꼴(물음/답/근거 100%·열린 책 99%·4지 7%)·1차 원인 대조, 스크립트 위치
metadata:
  type: project
---

output/mix/blend-main-qwen3-4b/2dd8eddc82e8 (blend_main --limit 1000). 스크립트 scripts/research/2026-11-24_blend-format/ (커밋 c21db66), 임시 /home/knpu/.claude/jobs/e23e1d7f/tmp/bf/.

- 수지·EOS·문서 끝 독립 일치(9,091→7,565 문서→14,924 시퀀스, 93,347,050 토큰). domain_text 는 EOS 14,924 포함(이름과 어긋남). 상류 제외 555 = law/admrul 의 annex_form(전체 56.7%·54.5%)로 전체도 같음.
- 표본 편중: --limit 은 입력마다 앞 1,000 → 경찰 문서 32%(전체 ≈1%)·판례 39%(≈63%)·행정규칙 3.5%(≈12.5%). 꼴 몫은 원천 가중으로 다시 계산해야 함(e1_reweight.py).
- ★ blend 가 쓴 blocklist_add 가 표본판 14894d1d729c(질문 5,965)이지 승인판 c71b6c19fac7(29,841)이 아님 — 「차단 0」은 약한 증거.
- 문답 꼴: 물음/답/근거 틀 100%, 근거가 앞 본문에 그대로 96%·정답 글 99.3%(열린 책), 4지(A~D)=블록 7.1%(article_number, judged_task_like_max 0.15 상한), 「정답」 표기 0, 재서술 0, 1차 방식(음절 2-gram Jaccard>0.5) 14.8%(본문 12.5 + 문답 2.3).
- 함정: c3_forms.py 는 norm(t[:s]) 이차라 약 5분. 보존 registry 의 doc 정책 exclude_item 은 문서 본문 허용(문항만 제외) — 겹침 22 문서는 정상.
