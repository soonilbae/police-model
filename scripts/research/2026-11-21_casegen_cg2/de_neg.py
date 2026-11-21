"""CG2 항목 6: 음성 대조 — 산출 사본(진짜 output/ 밖, tmp/cg2/neg/<case>)을 망가뜨리고 postcheck 가 FAIL 하는지.
사용: de_neg.py <case>  (case 이름은 아래 CASES). 사본 루트는 필요한 폴더만(심볼릭 링크 유지)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import zstandard

sys.path.insert(0, WT_SRC := "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/tools/casegen/src")
from pmodel_casegen._vendor import manifest as M

WT = "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755"
DRY = Path("/home/knpu/.claude/jobs/e23e1d7f/tmp/cg2/dry")
NEG = Path("/home/knpu/.claude/jobs/e23e1d7f/tmp/cg2/neg")
PY = "/DATA/police-model/.venv/bin/python"
GEN, UNI, SHT, RL = ("casegen-pilot/12f0d672d55c", "casegen-pilot-units/463a9d58244d",
                     "casegen-first-look-sheet/b203145075ff", "casegen-rl-tasks/a7c154c788d6")


def make_root(case):
    root = NEG / case
    out = root / "out"
    if out.exists():
        for p in out.iterdir():
            if p.is_symlink():
                p.unlink()
            else:
                shutil.rmtree(p)
    out.mkdir(parents=True, exist_ok=True)
    for p in (DRY / "out").iterdir():
        if p.name in ("casegen", "_registry", "_index", "_partial"):
            continue
        os.symlink(os.readlink(p), out / p.name)
    shutil.copytree(DRY / "out" / "_registry", out / "_registry")
    shutil.copytree(DRY / "out" / "_index", out / "_index")
    for rel in (GEN, UNI, SHT, RL):
        shutil.copytree(DRY / "out" / "casegen" / rel, out / "casegen" / rel)
    return out


def read_shard(d, sub):
    f = d / sub / "shard_000000.jsonl.zst"
    raw = zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read().decode()
    return [json.loads(x) for x in raw.splitlines() if x.strip()]


def write_shard(d, sub, rows):
    f = d / sub / "shard_000000.jsonl.zst"
    data = ("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n").encode()
    f.write_bytes(zstandard.ZstdCompressor(level=10).compress(data))
    mf = d / "manifest.json"
    m = json.loads(mf.read_text())
    for e in m["files"]:
        if e["path"] == f"{sub}/shard_000000.jsonl.zst":
            e["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
            e["size"] = f.stat().st_size
    mf.write_text(json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    if os.environ.get("FIX_CID"):
        m["content_id"] = M.content_id(d)
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def postcheck(out, rel):
    r = subprocess.run(
        [PY, "-m", "pmodel_casegen", "postcheck", str(out / "casegen" / rel), "--out", str(out)],
        cwd=str(DRY), env={**os.environ, "PYTHONPATH": WT + "/tools/casegen/src"}, capture_output=True, text=True, timeout=900,
    )
    return r.returncode, (r.stdout + r.stderr)


def mut_rl_expected(out):
    d = out / "casegen" / RL
    rows = read_shard(d, "records")
    t = [r for r in rows if r["meta"]["task"]["form"] == "amount_lookup"][0]
    e = t["meta"]["reward"]["expected"]
    t["meta"]["reward"]["expected"] = str(int(e[:-1]) + 1000) + "원"
    t["meta"]["qa"]["answer"] = "답: " + t["meta"]["reward"]["expected"]  # gold_passes 는 통과하게 — 뼈대 대조만 잡아야 함
    write_shard(d, "records", rows)
    return "rl: expected +1000(qa.answer 도 맞춰 렌더 통과)", RL


def mut_rl_chance(out):
    d = out / "casegen" / RL
    rows = read_shard(d, "records")
    rows[0]["meta"]["task"]["chance"] = 0.4
    write_shard(d, "records", rows)
    return "rl: task.chance 0.4", RL


def mut_rl_dropone(out):
    d = out / "casegen" / RL
    rows = read_shard(d, "records")
    rows.pop(0)
    write_shard(d, "records", rows)
    return "rl: 과제 하나 삭제(measure 는 6 그대로)", RL


def mut_rl_choice(out):
    """객관식 레코드를 과제로 끼워 넣기(verifier/expected 는 억지로)."""
    d = out / "casegen" / RL
    rows = read_shard(d, "records")
    gen = read_shard(out / "casegen" / GEN, "records")
    r = [x for x in gen if x["meta"]["case"]["answer_kind"] == "choice"][0]
    t = json.loads(json.dumps(rows[0]))
    t["id"] = r["id"]; t["messages"] = [r["messages"][0]]
    t["meta"]["task"]["form"] = r["meta"]["case"]["form"]
    rows.append(t)
    rows.sort(key=lambda x: x["id"])
    write_shard(d, "records", rows)
    return "rl: 객관식 레코드를 과제로 끼움", RL


def mut_gen_gold(out):
    d = out / "casegen" / GEN
    rows = read_shard(d, "records")
    r = [x for x in rows if x["meta"]["case"]["answer_kind"] == "amount"][0]
    r["meta"]["case"]["gold"]["value"] += 1
    write_shard(d, "records", rows)
    return "generate: meta.case.gold 금액 +1", GEN


def mut_gen_gold_null(out):
    d = out / "casegen" / GEN
    rows = read_shard(d, "records")
    r = [x for x in rows if x["meta"]["case"]["answer_kind"] == "amount"][0]
    r["meta"]["case"]["gold"] = None
    write_shard(d, "records", rows)
    return "generate: skeleton 꼴 gold 를 null 로", GEN


def mut_gen_swapopt(out):
    """보기 두 개 순서만 바꾸고 정답 번호는 그대로 — 정답이 다른 보기를 가리키게(user 턴·meta.options 같이)."""
    d = out / "casegen" / GEN
    rows = read_shard(d, "records")
    r = [x for x in rows if x["meta"]["case"]["answer_kind"] == "choice"][0]
    c = r["meta"]["case"]
    a = int(c["answer"]) - 1
    j = (a + 1) % 4
    o = c["options"]
    o[a], o[j] = o[j], o[a]
    u = r["messages"][0]["content"]
    la, lj = "①②③④"[a], "①②③④"[j]
    lines = u.split("\n")
    ia = [i for i, l in enumerate(lines) if l.startswith(la + " ")][0]
    ij = [i for i, l in enumerate(lines) if l.startswith(lj + " ")][0]
    lines[ia], lines[ij] = la + lines[ij][1:], lj + lines[ia][1:]
    r["messages"][0]["content"] = "\n".join(lines)
    r["meta"]["qa"]["question"] = r["messages"][0]["content"]
    write_shard(d, "records", rows)
    return "generate: 정답 보기와 이웃 보기 글 맞바꿈(정답 번호 그대로)", GEN


def mut_gen_answerline(out):
    """답 줄 번호만 바꿈(meta.case.answer 는 그대로)."""
    d = out / "casegen" / GEN
    rows = read_shard(d, "records")
    r = [x for x in rows if x["meta"]["case"]["answer_kind"] == "choice"][0]
    a = int(r["meta"]["case"]["answer"]) - 1
    asst = r["messages"][1]["content"]
    r["messages"][1]["content"] = asst[:-1] + "①②③④"[(a + 1) % 4]
    r["meta"]["qa"]["answer"] = r["messages"][1]["content"]
    write_shard(d, "records", rows)
    return "generate: 답 줄 원문자만 바꿈", GEN


def mut_sht_sig(out):
    d = out / "casegen" / SHT
    rows = read_shard(d, "rows")
    rows[0]["facts"] += "\n\n판사 김상일"
    write_shard(d, "rows", rows)
    return "sheet: facts 끝에 판사 서명 줄 삽입", SHT


def mut_sht_resp(out):
    d = out / "casegen" / SHT
    rows = read_shard(d, "rows")
    r = [x for x in rows if x["kind"] == "accepted"][3]
    r["response"] += " 추가"
    write_shard(d, "rows", rows)
    return "sheet: accepted 행 응답 글 변조", SHT


def mut_sht_droprow(out):
    d = out / "casegen" / SHT
    rows = read_shard(d, "rows")
    rows.pop(5)
    write_shard(d, "rows", rows)
    return "sheet: 행 하나 삭제(key·sheet.json 은 그대로)", SHT


def mut_sht_rejected(out):
    d = out / "casegen" / SHT
    rows = read_shard(d, "rows")
    r = [x for x in rows if x["kind"] == "rejected_c1"][0]
    r["question"] = r["question"].replace("Q2", "Q9", 1)
    write_shard(d, "rows", rows)
    return "sheet: 탈락 사건 행 질문 글 변조", SHT


CASES = {k[4:]: v for k, v in globals().items() if k.startswith("mut_")}
CASES["baseline_gen"] = lambda out: ("변조 없음 generate", GEN)
CASES["baseline_sht"] = lambda out: ("변조 없음 sheet", SHT)
CASES["baseline_rl"] = lambda out: ("변조 없음 rl", RL)

if __name__ == "__main__":
    for case in sys.argv[1:]:
        out = make_root(case)
        what, rel = CASES[case](out)
        rc, log = postcheck(out, rel)
        print(f"=== {case}: {what}\n  postcheck rc={rc}")
        lines = [l for l in log.splitlines() if l.strip()]
        for l in lines[:14]:
            print("  |", l[:300])
