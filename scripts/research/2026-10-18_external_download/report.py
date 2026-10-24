"""manifest.json + 각 데이터셋 _download_status.json → manifest.json(결과 병합) 과 MANIFEST.md 작성.

사용: python -I report.py --dest /DATA/raw-data-agent
내려받은 데이터 파일은 읽지 않는다(상태 json·checksums 만).
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

RESUME = ("cd /DATA/police-model/scripts/research/2026-10-18_external_download && "
          "nohup /DATA/police-model/work/venvs/scan/bin/python -I download.py --dest /DATA/raw-data-agent "
          ">> /DATA/raw-data-agent/_logs/download_resume.log 2>&1 &")


def gb(x):
    return f"{x/1e9:.2f} GB" if x >= 1e8 else f"{x/1e6:.1f} MB"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    a = ap.parse_args()
    dest = Path(a.dest)
    m = json.loads((dest / "manifest.json").read_text())
    rows, sect = [], []
    for d in m["datasets"]:
        sp = dest / d["name"] / "_download_status.json"
        st = json.loads(sp.read_text()) if sp.exists() else {"status": "not_run"}
        d["result"] = {k: st.get(k) for k in ("status", "ok_files", "failed_files", "ok_bytes", "retried", "extras", "finished")}
        d["result"]["checksums"] = f"{d['name']}/checksums.sha256"
        n = d["notes"]
        status = st["status"]
        if d["name"] == "stack-edu" and status == "complete":
            status = "complete(메타데이터만) — 본문 보류"
        if d["name"] == "YiSang-HighQuality" and status == "complete":
            status = "complete(하위셋 분리 불가 — 전체 수신)"
        rows.append(f"| {d['name']} | `{d['repo']}` | `{d['revision'][:10]}` | {d['license_tag']} | "
                    f"{st.get('ok_files', 0)}/{d['planned_files']} | {gb(st.get('ok_bytes', 0) or 0)} | {status} |")
        s = [f"### {d['name']}", "",
             f"- 저장소: `{d['repo']}` ({d['kind']}) — 리비전 `{d['revision']}`" + (f", 최종 수정 {d.get('last_modified')}" if d.get("last_modified") else ""),
             f"- 게이트: {d['gated']}  ·  라이선스 표기: {d['license_tag']}",
             f"- 상태: **{st['status']}** — 파일 {st.get('ok_files', 0)}/{d['planned_files']}, {gb(st.get('ok_bytes', 0) or 0)} (계획 {gb(d['planned_bytes'])})"]
        for k, v in n.items():
            if isinstance(v, dict):
                s.append(f"- {k}:")
                for kk, vv in v.items():
                    s.append(f"  - `{kk}`: {vv if not isinstance(vv, dict) else '; '.join(f'{a}={b}' for a, b in vv.items())}")
            else:
                s.append(f"- {k}: {v}")
        if d["name"] == "fineweb-2":
            s.append("- 선택 샤드(결정적): " + ", ".join(f"`{f['path'].split('/')[-1]}`" for f in d["files"] if f["path"].endswith(".parquet")))
        exs = st.get("extras") or []
        if exs:
            s.append("- 동봉 사본: " + ", ".join(f"`{e['dest']}`" + ("" if e["ok"] else "(실패)") for e in exs))
        rt = st.get("retried") or []
        s.append(f"- 재시도/실패: {len(rt)}건" + ("" if not rt else " — " + "; ".join(f"{r['path']} {r['attempts']}회" for r in rt[:10])))
        sect.append("\n".join(s))
    m["reported"] = datetime.now(timezone.utc).isoformat()
    tmp = dest / "manifest.json.tmp"
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1))
    tmp.replace(dest / "manifest.json")
    tot = sum((d["result"].get("ok_bytes") or 0) for d in m["datasets"])
    md = [
        "# raw-data-agent MANIFEST", "",
        f"작성: {m['reported']} (계획 {m['created']})  ·  근거: `{m['basis']}`  ·  스크립트: `{m['scripts']}`", "",
        f"규칙: {m['policy']} `/DATA/raw-data` 는 건드리지 않음. 각 디렉터리: README.md(카드 원문)·LICENSE 사본·`checksums.sha256`(`sha256sum -c` 로 검사)·`_download_status.json`. "
        "`.cache/huggingface/` 는 hf_hub 이어받기용 메타데이터.", "",
        f"합계 {gb(tot)}", "",
        "| 데이터셋 | 저장소 | 리비전 | 라이선스 | 파일 | 크기 | 상태 |", "|---|---|---|---|---|---|---|", *rows, "",
        "## 사람 확인·결정 필요", "",
        "- **stack-edu 본문**: 받지 않음. `blob_id` 로 `s3://softwareheritage/content/<blob_id>`(gzip). the-stack-v2 카드: 대량 수신은 Software Heritage·INRIA 와의 협약 필요 + AWS 자격 증명; the-stack-v2 HF 게이트(이용약관 동의) — 사람 동의·자격 증명 필요. 허용 라이선스 파일만 걸러야 함.",
        "- **YiSang-HighQuality**: 하위셋 표시 열이 없어(instruction/response 만) Code·Science 만 파일 단위로 고를 수 없음 → 전체 수신. Exams·Gemini 번역분 제외를 어떻게 할지 결정 필요. 대안으로 같은 조직의 `YiSang-STEM_Code-Unfiltered`(STEM·코딩 전용, Qwen3-32B, Apache 태그)를 함께 받음. 카드 Apache-2.0 대 논문 MIT 불일치.",
        "- **smoltalk2**: Qwen 생성 하위셋 9개만 받음(목록·제외 사유는 아래). 프롬프트 출처가 금지 모델(GPT-4o·Llama-405B·Claude 2.1[추론])인 하위셋이 있음 — 프롬프트까지 금지 범위인지 결정 필요. `smoltalk_multilingual_8languages_lang_5_no_think` 는 Qwen(버전 미표기)이고 카드의 Apache 목록에 없음.",
        "- **Magpie-Ko-Qwen2.5**: 답이 Qwen2.5-72B(Qwen License) — 배포 시 「Built with Qwen」.",
        "",
        "## 이어받기", "", "중단·실패 시 같은 명령을 다시 돌리면 검증된 파일은 건너뛰고 나머지를 이어받는다:", "", "```", RESUME, "```", "",
        "## 데이터셋별", "", *[x + "\n" for x in sect],
    ]
    (dest / "MANIFEST.md").write_text("\n".join(md))
    print("\n".join(rows))


if __name__ == "__main__":
    main()
