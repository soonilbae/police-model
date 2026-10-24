"""중단 규칙 작동특성 v3 — D2-0102 ① 구성: G1 = 기출 1,000 + 지문 없는 채점형 2과제(115 쟁점 극성·법령 QA 조문번호, 각 1,000, 동일 가중).
행정문서 MRC 독해는 G1 에서 빠짐(main 보조). 새 규칙: 「어느 과제든 B1−B0 의 95% CI 상한 < 0 이면 판단 불가」 — 본 CPT 토큰을 그대로 두는 두 판정
(계속 GO·방향 전환 SWITCH)을 판단 불가로 돌리는 조건으로 해석. 중단(NO-GO)은 이미 본 CPT 를 줄이는 쪽이라 그대로.
그 밖의 가정은 v2(stop_rule_oc_v2.py)와 같음: 정규근사, 대비 독립, 시스템 비교(B2−A1)는 기출 1,000 기준, CaseQA 참고(GO 조건 밖), 시드 결합 미반영.
과제별 효과가 같은 경우와 한 과제만 나쁜 경우를 함께 냄. 지문 없는 과제만 남아 군집 보정은 기본 1.0, 보수 판 1.2 를 병기.
규칙 유무는 같은 표본에서 비교함.
"""
import numpy as np
rng = np.random.default_rng(0)
DELTA, MARGIN_POLQA = 5.0, 4.0
N_TASK, N_SYS = 1000, 1000

def draw(true, psi, n, size):
    se = np.sqrt((psi - (true / 100) ** 2) / n) * 100
    est = true + rng.normal(0, se, size)
    return est, se

def run(effects, s, rho=0.6, deff=1.0, psi1=.15, psi2=.25, R=200_000):
    ests, ses = zip(*(draw(e, psi1, N_TASK / deff, R) for e in effects))
    k = len(effects)
    pooled = sum(ests) / k
    se_p = np.sqrt(sum(se ** 2 for se in ses)) / k
    l1, u1 = pooled - 1.96 * se_p, pooled + 1.96 * se_p
    est2, se2 = draw(s, psi2, N_SYS, R)
    l2, u2 = est2 - 1.96 * se2, est2 + 1.96 * se2
    n1 = u1 < DELTA * rho
    n2 = (~n1) & (u2 < 0)
    go = (~n1) & (~n2) & (l1 > 0) & (l2 > -MARGIN_POLQA)
    task_neg = np.zeros(R, dtype=bool)
    for est, se in zip(ests, ses):
        task_neg |= (est + 1.96 * se) < 0
    base = (n1.mean(), n2.mean(), go.mean(), (~(n1 | n2 | go)).mean())
    n2r, gor = n2 & ~task_neg, go & ~task_neg
    ruled = (n1.mean(), n2r.mean(), gor.mean(), (~(n1 | n2r | gor)).mean())
    return ruled, base

SCEN = [((0, 0, 0), 0), ((1.5, 1.5, 1.5), -1), ((3, 3, 3), 0), ((5, 5, 5), 0), ((5, 5, 5), 2),
        ((6, 6, -3), 0), ((7, 7, -2), 2), ((6, 6, -3), -3), ((8, 8, -4), -4)]
if __name__ == "__main__":
    for deff in (1.0, 1.2):
        for rho in (0.5, 0.6, 0.8):
            print(f"\n=== G1 = 기출+2과제(각 1,000, 설계효과 {deff}), rho={rho} (문턱 상한 < {DELTA*rho:.1f}%p), CaseQA 참고 ===")
            print("  과제별 효과(기출,극성,조문)  s | NO-GO SWITCH  GO   IND | 과제 규칙 없을 때: SWITCH  GO")
            for eff, s in SCEN:
                (a, b, g, i), (_, b0, g0, _) = run(eff, s, rho=rho, deff=deff)
                print(f"  {str(eff):>14} {s:>4} | {a:.2f}  {b:.2f}   {g:.2f} {i:.2f} | {b0:.2f}  {g0:.2f}")
