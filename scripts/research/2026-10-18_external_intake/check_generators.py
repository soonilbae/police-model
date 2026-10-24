"""금지 모델 확인(절차 §5.5) — 대화 데이터 목적지의 레코드 생성 모델 필드·하위셋 이름·카드 표기를 대조한다. 읽기만.

  ① 레코드의 모델 필드(source·model·model_name·generator·generated_by 중 있는 것) 값 분포 전수 + 금지 모델 표지 정규식 대조
  ② 하위셋 이름의 금지 모델 표지
  ③ 카드·manifest 의 생성 모델 표기(source_manifest.json)를 함께 적음
  ④ (참고) 응답 본문의 자기소개 표지 — 금지 모델(ChatGPT·Claude·Gemini·OpenAI 개발 등)과 Qwen — 개수·예시. 질문이 그 모델을
     언급한 경우도 걸리므로 판정에 쓰지 않고 사람이 예시를 본다. 응답 열이 없는 하위셋은 text_scan 에 「미검사」.
판정 ok = ①·② 금지 표지 0 이고 members.tsv 의 데이터 파일을 전부 읽음(읽지 못한 형식이 있으면 실패 — files_unread).
결과: <dest>/_intake/generator_check.json

실행(scan venv, 목적지 밖): /DATA/police-model/work/venvs/scan/bin/python -I check_generators.py <dest>
"""
from __future__ import annotations

import collections
import csv
import json
import re
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

MODEL_FIELDS = ("source", "model", "model_name", "generator", "generated_by")
FORBIDDEN = r"(?i)(chat-?gpt|gpt-?(3|4|o\d)|gpt4|openai|claude|anthropic|gemini|\bbard\b|\bpalm\b|llama)"
SELF_FORBIDDEN = (r"(?i)(I am|I'm) (ChatGPT|Claude|Gemini|Bard)\b|(trained|developed|created|made) by (OpenAI|Anthropic|Google DeepMind)"
                  r"|저는 (ChatGPT|챗GPT|챗지피티|클로드|Claude|제미나이|Gemini|바드)|(OpenAI|오픈AI|Anthropic|앤트로픽)(가|에서|이) (개발|만든|훈련)")
SELF_QWEN = r"(?i)(I am|I'm) Qwen|저는 Qwen|(Alibaba Cloud|알리바바 클라우드)(에서|가)? ?(만든|개발|created)"
RESPONSE_COLS = ("response", "responses", "answer", "targets", "output")
CHAT_COLS = ("messages", "chosen", "rejected", "conversations")


def assistant_text(col: pa.ChunkedArray) -> pa.Array:
    flat = pc.list_flatten(col)
    if isinstance(flat, pa.ChunkedArray):
        flat = flat.combine_chunks()
    if pa.types.is_struct(flat.type) and flat.type.get_field_index("role") >= 0:
        role = flat.field("role")
        content = flat.field("content")
        return pc.filter(content, pc.equal(role, "assistant"))
    return flat


def read_json_array(p: Path) -> pa.Table:
    recs = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(recs, list) or not all(isinstance(x, dict) for x in recs):
        raise ValueError(f"json 배열(객체 목록)이 아님: {p}")
    keys = list(dict.fromkeys(k for x in recs for k in x))
    cols = {}
    for k in keys:
        vals = [x.get(k) for x in recs]
        if all(v is None or isinstance(v, str) for v in vals):
            cols[k] = pa.array(vals, pa.string())
    return pa.table(cols) if cols else pa.table({"_rows": pa.array([None] * len(recs), pa.string())})


def main() -> None:
    dest = Path(sys.argv[1]).resolve()
    intake = dest / "_intake"
    t0 = time.time()
    with open(intake / "members.tsv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    SM = json.loads((intake / "source_manifest.json").read_text(encoding="utf-8"))
    subs = collections.OrderedDict()
    for r in rows:
        s = subs.setdefault(r["subset"], dict(files=0, rows=0, files_unread=[], model_fields={}, forbidden_value_hits={}, self_forbidden=0,
                                              self_qwen=0, texts_scanned=0, examples_forbidden=[], examples_qwen=[]))
        p = dest / r["path"]
        suf = p.suffix.lower()
        if suf == ".parquet":
            t = pq.read_table(p)
        elif suf == ".jsonl":
            import pyarrow.json as pj
            t = pj.read_json(p)
        elif suf == ".json":
            t = read_json_array(p)
        elif suf == ".csv":
            import pyarrow.csv as pcsv
            t = pcsv.read_csv(p)
        else:
            s["files_unread"].append(r["path"])
            continue
        s["files"] += 1
        s["rows"] += t.num_rows
        for c in MODEL_FIELDS:
            if c in t.column_names:
                vc = s["model_fields"].setdefault(c, collections.Counter())
                for d in pc.value_counts(t[c]).to_pylist():
                    vc[str(d["values"])] += d["counts"]
        texts = []
        for c in t.column_names:
            if c in CHAT_COLS and pa.types.is_list(t[c].type):
                texts.append(assistant_text(t[c]))
            elif c in RESPONSE_COLS and pa.types.is_string(t[c].type) or c in RESPONSE_COLS and pa.types.is_large_string(t[c].type):
                texts.append(t[c].combine_chunks())
        if not texts and {"text", "role"} <= set(t.column_names):
            texts.append(pc.filter(t["text"], pc.equal(t["role"], "assistant")).combine_chunks())
        for arr in texts:
            s["texts_scanned"] += len(arr)
            for rx, key, ex in ((SELF_FORBIDDEN, "self_forbidden", "examples_forbidden"), (SELF_QWEN, "self_qwen", "examples_qwen")):
                m = pc.match_substring_regex(arr, rx)
                n = pc.sum(m).as_py() or 0
                s[key] += n
                if n and len(s[ex]) < 5:
                    hits = pc.filter(arr, m).slice(0, 5 - len(s[ex])).to_pylist()
                    for h in hits:
                        mm = re.search(rx, h)
                        a = max(0, mm.start() - 60)
                        s[ex].append(f"{r['path']}: …{h[a:mm.end() + 60]}…".replace("\n", " "))
        del t
        print(f"[{time.time()-t0:.0f}s] {r['path']}", file=sys.stderr, flush=True)
    forb = re.compile(FORBIDDEN)
    for k, s in subs.items():
        for c, vc in s["model_fields"].items():
            hits = {v: n for v, n in vc.items() if forb.search(v)}
            if hits:
                s["forbidden_value_hits"][c] = hits
            s["model_fields"][c] = dict(vc.most_common(20))
        s["subset_name_forbidden"] = bool(forb.search(k))
        s["text_scan"] = "검사함" if s["texts_scanned"] else "미검사(응답 열 없음)"
        s["ok"] = not s["forbidden_value_hits"] and not s["subset_name_forbidden"] and not s["files_unread"]
    out = dict(dest=str(dest), checked=time.strftime("%Y-%m-%dT%H:%M:%S%z"), seconds=round(time.time() - t0, 1),
               forbidden_regex=FORBIDDEN, self_forbidden_regex=SELF_FORBIDDEN, self_qwen_regex=SELF_QWEN,
               card_generator=SM.get("generator"), manifest_subsets={x["subset"]: x.get("manifest") for x in SM.get("subsets_imported", [])},
               record_model_field_present=any(s["model_fields"] for s in subs.values()),
               subsets=subs, ok=all(s["ok"] for s in subs.values()),
               note="판정은 ①모델 필드 값 ②하위셋 이름의 금지 표지 + 데이터 파일 전부 읽음. 자기소개 표지(④)는 참고 — 예시를 사람이 확인")
    (intake / "generator_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ("examples_forbidden", "examples_qwen")} for k, v in subs.items()}, ensure_ascii=False)[:3000])
    print("ok", out["ok"])
    sys.exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
