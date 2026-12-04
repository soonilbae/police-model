# SPDX-License-Identifier: Apache-2.0
"""pbench 근접 판정 함수 사본 여섯(norm·mhash·qaunits·near·final·gen) — respgen `qverify` 의 `ndb-1`(docs/tools/respgen.md §35.13 ③).

이 꾸러미의 모듈 여섯은 mix `tools/mix/src/pmodel_mix/nearcopy/` 의 같은 이름 파일과 **바이트가 같다**(이 `__init__.py` 하나만 respgen 것 —
mix 의 `__init__.py` 는 생성기라 출처 자리 계산이 mix 폴더 깊이에 묶여 옮기지 않음). mix 사본은 pbench 소스에서 지은 것이고(`toolspec --sync-copies`),
대조는 둘 다 함: 바이트 = mix 사본(`pmodel_respgen._ndb.COPY_FILES` 의 sha256) · 옮긴 조각 = pbench 출처(tests/test_qverify_ndb.py).
"""
