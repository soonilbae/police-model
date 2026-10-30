---
name: ingest-r3-extrap-accept
description: ingest 회차 3(판 11) 외삽 합격 판정 2026-10-29 — T30 불합격(qa 메모리·Aya 시간), 큰 표본 두 점 직접 추정(FineWeb-2 3.9h·YiSang STEM 66~81GB), 판 11 회귀 통과
metadata:
  type: project
---

work/ingest-r3/de/ — regress·ledgerdiff(판 10→11 비교)·bigrun.sh/bigrun2.sh(큰 표본, scratchpad out)·bigcollect.py. T30 은 work/ingest-r3/te/t30_accept.py --root <scratch> --workers N (사본 레시피, 저장소 불변 확인됨; 4원천 3분).

- 판 11 회귀: 12원천 샤드 sha 판 10 과 동일(resolved_config 만 다름), smoltalk2 만 5500→5000(aya 500 전부 등록만, 독립 재계산 499 단일언어+1 복수, 한·영 0).
- T30 불합격(워커 1): qa 메모리 dolly −39%·nemo −36%·oasst2 −70%·Aya −48%, Aya text +83%, Aya 시간 qa +141%·전체 +93%. 워커 8: nemo 통과(+2%)·oasst2 −35%. 시간은 dolly·nemo·oasst2 ±10% 통과.
- 원인: ① qa 증가분 = 병합 직후 기록 목록만 → 실제 증가는 2.2~8.7배(work_factor 1.3 로 못 맞춤) ② Aya 시간 = wall_seconds 0.1초 반올림 × 배율 65, 워커 8 에선 풀 기동 시간 × 배율 ③ text id 몫 delta 가 문서 수에 비례하지 않고 상수(≈4MB) → 배율에 따라 FineWeb-2 37.6GB(2천행)→0.67GB(80만행) ④ Aya text docs=0 인데 shard_mb×배율.
- 큰 표본 직접(워커 16, 두 점 선형): text 단계는 직렬 병합이 지배(CPU 67~99%). FineWeb-2 19.76M행: ≈13,900s·주 프로세스 6~14GB·디스크 26GB(1.32KB/행). FW-Edu 9.67M행 ≈8,400s·3~7GB·15.8GB. FineMath 6.70M행 ≈7,900~9,300s·2~5GB·10.2GB. YiSang STEM 1.116M행 ≈2,000s·66~81GB(72KB/행)·2GB. smoltalk2 pref 216,385 ≈900s·16~18GB. 
- 로그 이름 함정: 조율자 메시지가 FineWeb-Edu/FineMath 숫자를 맞바꿈(로그: Edu 17,416s/17.5GB, FineMath 12,915s/48.6GB).

**Why:** 사람이 전체 실행 승인 전 용량·시간·메모리 판단. **How to apply:** 다음 회차에서 delta 정의·반올림이 고쳐졌는지 같은 T30 + 큰 표본 두 점으로 재대조; 기본 표본(rows:2000)의 큰 원천 외삽은 믿지 말고 20만 행 이상 두 점.
