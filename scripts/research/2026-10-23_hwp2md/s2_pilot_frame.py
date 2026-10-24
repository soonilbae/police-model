"""파일럿 표본 틀(결정적 — 시드 없음). 입력 cand_rows.jsonl(s1 산출) → pilot_frame.jsonl
규칙(select_frame 순수 함수):
  공통 자격: canonical=True, exclude_reason 없음. 같은 sha256 은 틀 전체에서 한 번만(먼저 뽑힌 칸이 가짐).
  칸 안 정렬: sha256 오름차순(거대 칸만 size 내림차순, 같으면 sha256).
  HWP 50 (format=hwp·magic=ole): A 경찰청·해경 ∩ 본문이 첨부에만 있는 문서에 연결 → 전부(상한 20)
                                 B 경찰청·해경 나머지 → A+B 가 20 이 되도록
                                 C 본문이 첨부에만(경찰 외) 20, D 나머지 10
  HWPX 50 (format=hwpx·magic=zip): 같은 칸 구조
  덤(50 밖): magic 불일치 칸 4종 각 3(hwp·HWP3 / hwp·HWPML / hwp·zip / hwpx·ole),
            DRM(magic unknown·DRMONE·SCDSA) 전부, hml 전부(3), docx 5(본문이 첨부에만 먼저), xlsx 5,
            거대(size 상위) hwp 3·hwpx 3
"""
import json, sys

POL = {"경찰청", "해양경찰청"}

def _eligible(r):
    return r["canonical"] and not r["exclude_reason"]

def select_frame(rows, drm_ids=frozenset(), hwp3_ids=frozenset(), hml_text_ids=frozenset()):
    rows = [r for r in rows if _eligible(r)]
    used = set(); out = []
    def take(stratum, pool, k, key=lambda r: r["sha256"]):
        n = 0
        for r in sorted(pool, key=key):
            if n >= k: break
            if r["sha256"] in used: continue
            used.add(r["sha256"]); n += 1
            out.append(dict(r, stratum=stratum, rank=n))
        return n
    for fmt, magic in (("hwp", "ole"), ("hwpx", "zip")):
        base = [r for r in rows if r["format"] == fmt and r["magic"] == magic]
        pol = [r for r in base if POL & set(r["orgs"])]
        a = take(f"{fmt}.A_police_biA", [r for r in pol if r["biA_docs"]], 20)
        take(f"{fmt}.B_police", [r for r in pol if not r["biA_docs"]], 20 - a)
        take(f"{fmt}.C_biA", [r for r in base if r["biA_docs"] and not (POL & set(r["orgs"]))], 20)
        take(f"{fmt}.D_rest", [r for r in base if not r["biA_docs"] and not (POL & set(r["orgs"]))], 10)
    take("x.hwp_is_hwp3", [r for r in rows if r["id"] in hwp3_ids], 3)
    take("x.hwp_is_hml", [r for r in rows if r["id"] in hml_text_ids], 3)
    take("x.hwp_is_zip", [r for r in rows if r["format"] == "hwp" and r["magic"] == "zip"], 3)
    take("x.hwpx_is_ole", [r for r in rows if r["format"] == "hwpx" and r["magic"] == "ole"], 3)
    take("x.drm", [r for r in rows if r["id"] in drm_ids], 99)
    take("x.hml", [r for r in rows if r["format"] == "hml"], 99)
    take("x.docx", [r for r in rows if r["format"] == "docx"], 5, key=lambda r: (not r["biA_docs"], r["sha256"]))
    take("x.xlsx", [r for r in rows if r["format"] == "xlsx" and r["id"] not in drm_ids], 5)
    for fmt, magic in (("hwp", "ole"), ("hwpx", "zip")):
        take(f"x.{fmt}_largest", [r for r in rows if r["format"] == fmt and r["magic"] == magic], 3, key=lambda r: (-r["size"], r["sha256"]))
    return out

if __name__ == "__main__":
    W = "/DATA/police-model/work/research/2026-10-23_hwp2md"
    C = "/DATA/police-model/corpus/"
    rows = [json.loads(l) for l in open(f"{W}/cand_rows.jsonl", encoding="utf-8")]
    drm, hwp3, hmlt = set(), set(), set()
    for r in rows:
        if r["magic"] in ("unknown", "text"):
            h = open(C + r["path"], "rb").read(400)
            if b"DRMONE" in h[:16] or h[:8] == b"SCDSA002": drm.add(r["id"])
            elif h[:20] == b"HWP Document File V3": hwp3.add(r["id"])
            elif b"<HWPML" in h and r["format"] == "hwp": hmlt.add(r["id"])
    fr = select_frame(rows, frozenset(drm), frozenset(hwp3), frozenset(hmlt))
    with open(f"{W}/pilot_frame.jsonl", "w", encoding="utf-8") as w:
        for r in fr:
            w.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print(Counter(r["stratum"] for r in fr), len(fr), "drm", len(drm), "hwp3", len(hwp3), "hml_in_hwp", len(hmlt), file=sys.stderr)
