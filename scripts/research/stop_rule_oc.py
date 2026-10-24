"""중단 규칙(D2-0015, 수정 D2-0025·0026·0032·0033·0036) 작동특성 — 정규근사 단순 모형.

⚠ 잠정. 등록 검정 코드(T-12: Tango CI·McNemar mid-p·BPB 방향·회차 클러스터·2시드 결합·대비 간 상관)가 아니다.
가정: 정규근사, 대비 간 독립(B1 공유로 실제는 양의 상관), 타당도·안전장치 통과, 문항 독립.

판정(우선순위, 위에서 처음 걸리는 하나만):
  N1  투영 상한 < +5  ⇔  파일럿 CI 상한(B1−B0) < 5·ρ        → NO-GO-CPT
  N2  시스템(B2−A1, PolQA) CI 상한 < 0                       → SWITCH
  GO  CI 하한: (B1−B0) > 0, (B2−A1 PolQA) > −4, (B2−A1 CaseQA) > −3
  그 밖 → 판단 불가
"""
import numpy as np

rng = np.random.default_rng(0)
DELTA = 5.0          # 최종 기준 δ(%p)
MARGIN_POLQA = 4.0   # 파일럿 단계 중간 여유
MARGIN_CASEQA = 3.0


def ci(true, psi, n, size):
    se = np.sqrt((psi - (true / 100) ** 2) / n) * 100
    est = true + rng.normal(0, se, size)
    return est, est - 1.96 * se, est + 1.96 * se


def run(e, s, c, rho=0.6, n_gate=1000, n_case=1100, psi1=.15, psi2=.25, psi3=.25, R=200_000):
    _, l1, u1 = ci(e, psi1, n_gate, R)
    _, l2, u2 = ci(s, psi2, n_gate, R)
    _, l3, _ = ci(c, psi3, n_case, R)
    n1 = u1 < DELTA * rho
    n2 = (~n1) & (u2 < 0)
    go = (~n1) & (~n2) & (l1 > 0) & (l2 > -MARGIN_POLQA) & (l3 > -MARGIN_CASEQA)
    ind = ~(n1 | n2 | go)
    assert (n1.astype(int) + n2 + go + ind == 1).all()   # 판정은 정확히 하나
    return n1.mean(), n2.mean(), go.mean(), ind.mean()


SCEN = [(0, 0, 0), (0, -3, -1), (1.5, -1, 1), (3, -2, 0), (3, 0, 2), (5, -2, 0), (5, 0, 2), (5, 2, 4), (5, -6, -4)]

if __name__ == "__main__":
    for rho in (0.5, 0.6, 0.8):
        print(f"\n=== rho={rho}  (파일럿 문턱 = 상한 < {DELTA*rho:.1f}%p), gate 1,000, CaseQA n 1,100 ===")
        print("  e    s    c | NO-GO SWITCH  GO   IND")
        for e, s, c in SCEN:
            a, b, g, i = run(e, s, c, rho=rho)
            print(f"{e:>4} {s:>4} {c:>4} | {a:.2f}  {b:.2f}   {g:.2f} {i:.2f}")
    print("\n=== rho=0.6, CaseQA 유효 n=400 (gate 용 문항 축소 시) ===")
    for e, s, c in [(3, 0, 2), (5, 0, 2), (5, 2, 4)]:
        a, b, g, i = run(e, s, c, rho=0.6, n_case=400)
        print(f"{e:>4} {s:>4} {c:>4} | {a:.2f}  {b:.2f}   {g:.2f} {i:.2f}")
    print("\n=== rho=0.6, gate 문항 수 효과 (e=5,s=0,c=2 → GO / e=0 → NO-GO) ===")
    for n in (500, 1000, 1300):
        _, _, g, _ = run(5, 0, 2, n_gate=n)
        a, _, _, _ = run(0, 0, 0, n_gate=n)
        print(f"n_gate={n}: GO {g:.2f}  NO-GO {a:.2f}")
