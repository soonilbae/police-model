"""/DATA/raw-data-agent/MANIFEST.md 에 2026-10-23 평가 벤치 절을 덧붙인다(같은 표지 사이를 갈아 끼움 — 다시 돌려도 한 번만).

사용: python3 -I manifest_md.py /DATA/raw-data-agent
근거: <raw-root>/manifest.eval-2026-10-23.json 과 각 디렉터리의 _download_status.json(읽기만).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BEGIN, END = "<!-- eval-bench-2026-10-23 BEGIN -->", "<!-- eval-bench-2026-10-23 END -->"


def main() -> int:
    raw = Path(sys.argv[1])
    m = json.loads((raw / "manifest.eval-2026-10-23.json").read_text(encoding="utf-8"))
    L = [BEGIN, "", "## 외부 평가 벤치(2026-10-23, 게시판 22번 — 사람 승인 D2-0168 ②)", "",
         f"계획 `manifest.eval-2026-10-23.json`(작성 {m['created']}) · 스크립트 `{m['scripts']}` · 로그 `_logs/download_eval_2026-10-23.log`.",
         "규칙: 평가 벤치 7종만, 공개 14일 미만 리비전 금지, 게이트·라이선스 없음은 받지 않음, 받은 뒤 디렉터리 읽기 전용(chmod -R a-w). "
         "내려받기는 표준 라이브러리 urllib(고정 리비전 URL) — `.cache/` 없음.", "",
         "| 데이터셋 | 벤치(config) | 저장소 | 리비전 | 라이선스 | 파일 | 크기 | 상태 |", "|---|---|---|---|---|---|---|---|"]
    for d in m["datasets"]:
        st = json.loads((raw / d["name"] / "_download_status.json").read_text(encoding="utf-8"))
        repos = " + ".join(f"`{s['repo']}`({s['kind']})" for s in d["sources"])
        revs = " + ".join(f"`{s['revision'][:10]}`" for s in d["sources"])
        L.append(f"| {d['name']} | {d['bench']} | {repos} | {revs} | {d['license_tag']} | {st['ok_files']}/{st['planned_files']} "
                 f"(+extras {sum(e['ok'] for e in st['extras'])}) | {st['ok_bytes']/1e6:.2f} MB | {st['status']} |")
    L += ["", "받지 않음:", ""]
    for n in m["not_downloaded"]:
        L.append(f"- **{n['name']}**(`{n['repo']}` @`{n['revision'][:10]}`, 라이선스 {n['license_tag']}, 게이트 {n['gated']}): {n['reason']}")
    L += ["", "데이터셋별 리비전 전체 sha·출처 판단·생성 출처는 계획 파일의 `datasets[].sources`·`notes`.", "", END]
    p = raw / "MANIFEST.md"
    t = p.read_text(encoding="utf-8")
    if BEGIN in t:
        t = t[: t.index(BEGIN)] + t[t.index(END) + len(END):].lstrip("\n")
    p.write_text(t.rstrip("\n") + "\n\n" + "\n".join(L) + "\n", encoding="utf-8")
    print(f"갱신: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
