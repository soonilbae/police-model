blend 표본(output/mix/blend-main-qwen3-4b/2dd8eddc82e8) 검증 — 읽기만. 실행: .venv/bin/python -I <스크립트> ...
순서: b1_decode.py <out docs_text.jsonl>  (bin/idx → 문서 글, 28초)
      a2_ledger.py(수지·경계) b2_upstream.py(상류 제외 원인) b3_share.py(표본 대 전체 원천 몫) g1_registry.py(보존분)
      c3_forms.py <docs_text> <rows.json>(문답 블록 꼴; 느림 약 5분) → c4_tables.py·e1_reweight.py·e2_classes.py(rows.json 경로는 임시 폴더 고정)
      c5_misc.py c6_open_book.py d3_samefact.py (문답 구조·열린 책·같은 사실)
      d1b_similar_v1.py(1차 방식: 음절 2-gram Jaccard>0.5 단락 짝) d1_similar.py(어절 Jaccard 변형) d2_pair_examples.py(짝 예시)
      f1_blockcheck.py f2_ext_v1_v2.py (표본판 차단 목록 대 승인판)
