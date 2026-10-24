"""중단 규칙 작동특성 v2 — D2-0096 구성(검수 인력 ≈ 0): G1 = 기출 1,000 + 사람 저작 채점형 3과제(각 1,000, 동일 가중),
G3 CaseQA 는 참고(advisory) → GO 조건에서 제외. 파일럿 절대량 0.5B·시드 2. 나머지 가정은 v1(stop_rule_oc.py)과 같음(정규근사·대비 독립).
유효 n: 군집 보정(지문 공유·ICC 0.2·군집당 3문항 → SE ×1.18 ≈ n/1.4)을 보수적으로 적용한 값도 같이 냄.
"""
import numpy as np
rng = np.random.default_rng(0)
DELTA, MARGIN_POLQA = 5.0, 4.0

def ci(true, psi, n, size):
    se = np.sqrt((psi - (true / 100) ** 2) / n) * 100
    est = true + rng.normal(0, se, size)
    return est, est - 1.96 * se, est + 1.96 * se

def run(e, s, rho=0.6, n_g1=4000, n_sys=1000, psi1=.15, psi2=.25, R=200_000):
    _, l1, u1 = ci(e, psi1, n_g1, R)      # G1: 기출+3과제 합산(동일 가중) B1−B0
    _, l2, u2 = ci(s, psi2, n_sys, R)     # 시스템 비교(B2−A1)는 기출 1,000 기준 유지
    n1 = u1 < DELTA * rho
    n2 = (~n1) & (u2 < 0)
    go = (~n1) & (~n2) & (l1 > 0) & (l2 > -MARGIN_POLQA)
    ind = ~(n1 | n2 | go)
    return n1.mean(), n2.mean(), go.mean(), ind.mean()

SCEN = [(0, 0), (0, -3), (1.5, -1), (3, -2), (3, 0), (5, -2), (5, 0), (5, 2), (5, -6)]
if __name__ == "__main__":
    for label, n_g1 in (("G1 유효 n 4,000(기출+3과제, 군집 보정 전)", 4000), ("G1 유효 n 2,860(군집 보정 n/1.4)", 2860), ("기출만 1,000(과제 감사 실패 시 최소 구성)", 1000)):
        for rho in (0.5, 0.6, 0.8):
            print(f"\n=== {label}, rho={rho} (파일럿 문턱 상한 < {DELTA*rho:.1f}%p), CaseQA 참고 ===")
            print("  e    s | NO-GO SWITCH  GO   IND")
            for e, s in SCEN:
                a, b, g, i = run(e, s, rho=rho, n_g1=n_g1)
                print(f"{e:>4} {s:>4} | {a:.2f}  {b:.2f}   {g:.2f} {i:.2f}")
