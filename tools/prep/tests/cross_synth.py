# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, S311 — 시험 재료: 필요한 자리의 늦은 import, 결정적 가짜 글을 위한 random
"""`cross` 동일성 시험용 합성 세계 — 가짜 문서·QA·평가 문항만(원천 발췌·실제 기출 글 없음).

한 세계에 다음이 모두 생기도록 짠다(시험이 서로 다른 갈래를 실제로 지나는지 따로 센다 — `test_cross_parallel.py`):
정확 중복(원천 안·원천 사이·세 사본·보존 문서 낀 묶음) · 근접 중복(문턱 위·밑) · guard 거부(사건번호 다름·길이 비·끼어든 구간) ·
큰 묶음(>30 → 별 모양 + 이웃 사슬, 성분 상한 32 초과) · 평가 겹침(줄기·답·본문, 인용 11 문서) · 가림 표지·위생·라벨러 지시 · 광고 반복 줄.
같은 `seed` → 같은 세계(바이트까지)."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

import prep_v2_world as W

SYL = [chr(0xAC00 + 13 * i + (i % 7)) for i in range(160)]


def _word(r: random.Random, n: int | None = None) -> str:
    return "".join(r.choice(SYL) for _ in range(n or r.randint(2, 4)))


def sentence(r: random.Random) -> str:
    return " ".join(_word(r) for _ in range(r.randint(7, 12))) + "."


def para(r: random.Random, n: int) -> str:
    return " ".join(sentence(r) for _ in range(n))


def text(r: random.Random, sentences: int) -> str:
    out, left = [], sentences
    while left > 0:
        k = min(left, r.randint(2, 4))
        out.append(para(r, k))
        left -= k
    return "\n\n".join(out)


def edit(r: random.Random, s: str, k: int) -> str:
    """단어 k 개를 같은 길이의 다른 낱말로 바꾼 사본."""
    toks = s.split(" ")
    pos = [i for i, t in enumerate(toks) if len(t.rstrip(".\n")) >= 2]
    for i in r.sample(pos, k):
        core = toks[i].rstrip(".")
        tail = toks[i][len(core) :]
        nl = len(core.split("\n")[-1])
        pre = core[: len(core) - nl]
        toks[i] = pre + _word(r, nl) + tail
    return " ".join(toks)


def insert_block(r: random.Random, s: str, n_chars: int) -> str:
    """가운데에 끼어든 구간(글자 n_chars 이상)."""
    block = ""
    while len(block) < n_chars:
        block += sentence(r) + " "
    mid = len(s) // 2
    cut = s.find(" ", mid)
    return s[:cut] + " " + block.strip() + s[cut:]


def eval_item(i: int, stem: str, answer: str, passage: str | None) -> dict[str, Any]:
    return {
        "id": f"qa:evalsrc:{i}",
        "source": "evalsrc",
        "prompt": {
            "question": stem,
            "instruction": None,
            "options": [{"text": answer, "src_pos": 0}, {"text": "오답 보기", "src_pos": 1}],
            "context_mode": "none",
        },
        "answer": {"text": None, "choice_index": 0},
        "evidence": ([{"text": passage}] if passage else []),
        "metadata": {},
    }


def qa_rec(i: int, question: str, **kw: Any) -> dict[str, Any]:
    return {
        "id": f"qa:pqa:{i}",
        "source": "pqa",
        "prompt": {
            "question": question,
            "instruction": kw.get("instruction"),
            "options": [],
            "context_mode": "none",
        },
        "answer": {"text": kw.get("answer", "정답입니다 길이가 충분한 답")},
        "evidence": kw.get("evidence", []),
        "metadata": {},
    }


def build_docs(seed: int = 11) -> dict[str, Any]:
    r = random.Random(seed)
    docs: dict[str, list[dict[str, Any]]] = {
        "precedent": [],
        "aihub_019": [],
        "aihub_books": [],
        "hf_web": [],
    }

    def add(source: str, did: str, body: str, **meta: Any) -> None:
        docs[source].append(W.text_doc(did, body, source, **meta))

    def case(n: int) -> dict[str, Any]:
        return {
            "src": {
                "사건번호": f"2010고단{1000 + n}",
                "법원명": "가상지방법원",
                "선고일자": f"2010030{n % 9 + 1}",
            }
        }

    # 1) 판례(정본) ↔ 가공본: 근접 + guard 갈래
    base = {}
    for i in range(40):
        base[i] = text(r, 70)
        add("precedent", f"prec:{i:03d}", base[i], **case(i))
    for i in range(16):  # 문턱 위·guard 통과
        add("aihub_019", f"j019:{i:03d}", edit(r, base[i], 2), **case(i))
    for i in range(16, 20):  # 사건번호 다름 → guard 거부(legal)
        add("aihub_019", f"j019:{i:03d}", edit(r, base[i], 2), **case(i + 500))
    for i in range(20, 24):  # 끼어든 구간 120자 → guard 거부(unmatched)
        add("aihub_019", f"j019:{i:03d}", insert_block(r, edit(r, base[i], 1), 120), **case(i))
    for i in range(24, 28):  # 문턱 밑(후보였다가 검증에서 빠짐)
        add("aihub_019", f"j019:{i:03d}", edit(r, base[i], 28), **case(i))
    for i in range(28, 32):  # 정확 중복(공백만 다름)
        add("aihub_019", f"j019:{i:03d}", " " + base[i].replace(" ", "  ", 3) + " ", **case(i))
    for i in range(30):
        add("aihub_019", f"j019:u{i:03d}", text(r, 30), **case(100 + i))
    for i in range(30):
        add("precedent", f"prec:u{i:03d}", text(r, 40), **case(200 + i))

    # 2) 책: 큰 묶음(70 문서, 낱말 하나씩만 다름) + 원천 안 근접 + 정확 중복
    tmpl = text(r, 40)
    for i in range(70):
        add("aihub_books", f"book:t{i:03d}", edit(r, tmpl, 1))
    chain = text(r, 40)
    prev = chain
    for i in range(12):  # 사슬: 이웃끼리만 가까움
        prev = edit(r, prev, 6)
        add("aihub_books", f"book:c{i:03d}", prev)
    uniq_books = []
    for i in range(150):
        t = text(r, r.randint(8, 25))
        uniq_books.append(t)
        add("aihub_books", f"book:u{i:03d}", t)
    for i in range(0, 20, 2):  # 원천 안 정확 중복
        add("aihub_books", f"book:d{i:03d}", uniq_books[i])
    add("aihub_books", "book:short1", "짧은 글")
    add("aihub_books", "book:short2", "짧은 글")

    # 3) 웹: 광고 반복 줄 + 책과의 정확 중복(대표는 책) + 세 사본
    ad = "지금 바로 전화 주세요 문의 환영 010-0000-0000"
    for i in range(160):
        body = text(r, r.randint(6, 18))
        if i % 3 == 0:
            body = ad + "\n\n" + body
        add("hf_web", f"web:u{i:03d}", body)
    for i in range(1, 21, 2):
        add("hf_web", f"web:dupbook{i:03d}", uniq_books[i])
    for k in range(3):
        add("hf_web", f"web:tri{k}", uniq_books[41])
    for k in range(3):
        add("aihub_books", f"book:tri{k}", uniq_books[41])  # 같은 글 6 사본(책 3 + 웹 3)
    add("hf_web", "web:nearbook", edit(r, uniq_books[60], 2))

    # 4) 평가 겹침에 쓰일 문장들(정규화 하한 12자보다 훨씬 길게)
    stems = [para(r, 1) for _ in range(30)]
    passages = [para(r, 2) for _ in range(30)]
    answers = [_word(r, 5) + " " + _word(r, 6) for _ in range(30)]
    # 본문에 평가 지문을 심은 학습 문서
    for i in range(6):
        add(
            "aihub_books", f"book:p{i:03d}", text(r, 8) + "\n\n" + passages[i] + "\n\n" + text(r, 5)
        )
    for i in range(12):  # 같은 지문이 11+ 문서에 → 원천 인용으로 셈
        add("hf_web", f"web:cite{i:03d}", text(r, 4) + "\n\n" + passages[10] + "\n\n" + text(r, 3))
    add(
        "precedent",
        "prec:cites",
        text(r, 5) + "\n\n" + passages[11] + "\n\n" + text(r, 3),
        **case(300),
    )
    add("aihub_books", "book:uses_canon", text(r, 5) + "\n\n" + passages[11] + "\n\n" + text(r, 2))

    # 한 문서가 여러 평가 문항(서로 다른 대조 조각)에 걸리고, 그 문서가 정확·근접 중복이기도 함(D·E 표시 줄 합치기)
    multi = "\n\n".join(
        [
            text(r, 6),
            passages[2],
            text(r, 2),
            passages[4],
            text(r, 2),
            passages[6],
            passages[8],
            text(r, 3),
        ]
    )
    add("aihub_books", "book:multi", multi)
    add("hf_web", "web:multi_dup", multi)
    add("hf_web", "web:multi_near", edit(r, multi, 2))

    ev = []
    for i in range(30):
        ev.append(eval_item(i, stems[i], answers[i], passages[i] if i % 2 == 0 else None))

    # 학습 QA
    qs = []
    for i in range(10):  # 줄기 그대로 + 정답
        qs.append(qa_rec(i, "다음 물음에 답하라 " + stems[i], answer="보기 " + answers[i]))
    for i in range(10, 16):  # 줄기에서 낱말 하나만 달라진 질문(Jaccard 겹침)
        qs.append(qa_rec(i, edit(r, stems[i], 1)))
    for i in range(16, 20):  # 평가 지문이 근거에
        qs.append(qa_rec(i, "질문 " + _word(r, 6), evidence=[{"text": passages[i]}]))
    qs.append(
        qa_rec(
            20, "다음 물음 " + stems[12], evidence=[{"text": passages[14]}, {"text": passages[16]}]
        )
    )
    qs += [
        qa_rec(100, "깨진 글자 � 있는 질문 <NAME>", instruction="질의응답을 작성할 때"),
        qa_rec(101, "<div>x</div> ■ 마크업 기호 질문"),
        qa_rec(102, "공백   많은   질문"),
        qa_rec(103, "빈 답", answer=""),
    ]
    for i in range(104, 400):
        qs.append(qa_rec(i, "일반 질문 " + _word(r, 5) + " " + _word(r, 4) + "?"))

    units = [
        W.unit("doc", "aihub_books", "book:u000", policy="exclude_doc"),
        W.unit("doc", "hf_web", "web:dupbook001", policy="exclude_doc"),
        W.unit("doc", "aihub_019", "j019:028", policy="exclude_doc"),
        W.unit("doc", "precedent", "prec:001", policy="exclude_doc"),
        W.unit("doc", "aihub_books", "book:t005", policy="exclude_doc"),
    ]
    return {"docs": docs, "eval": ev, "qa": qs, "units": units}


RULES = {
    "precedent": {"edition": "canonical"},
    "aihub_019": {"edition": "processed"},
    "aihub_books": {"edition": "processed"},
    "hf_web": {"edition": "web", "ad": True},
    "pqa": {"edition": "processed", "labeler_instructions": "mark", "mask_tags": True},
}


def build_world(tmp: Path, *, seed: int = 11, clean_shard_docs: int = 64) -> dict[str, Any]:
    """합성 입력을 짓고 원천별 clean 을 돌려(하위 프로세스) cross 파라미터를 낸다. 반환: out·cp(cross 파라미터)·cleans."""
    spec = build_docs(seed)
    out = tmp / "output"
    out.mkdir()
    texts = {}
    for src, ds in spec["docs"].items():
        texts[src] = W.text_art(out, f"{src}-text".replace("_", "-"), src, ds)
    cid = lambda d: W.mf.read_manifest(d)["content_id"]  # noqa: E731
    reg = W.registry_art(
        out,
        "reg-study",
        spec["units"],
        sorted(texts),
        [{"role": "text", "content_id": cid(t)} for t in texts.values()],
    )
    cleans = []
    for src, t in texts.items():
        p = W.clean_raw(
            dict(RULES[src]),
            text=W.put(t, f"art://ingest/{src}-text@a", out),
            registry=W.put(reg, "art://pbench/reg@a", out),
            limit=100000,
            shard_docs=clean_shard_docs,
        )
        rc, st, err = W.run_prep(
            out, tmp / f"rc_{src}", "clean", p, name=f"{src}-clean".replace("_", "-")
        )
        assert rc == 0, err
        cleans.append(out / st["clean"])
    eq = W.qa_art(
        out,
        "eval-qa",
        "evalsrc",
        spec["eval"],
        rights={**dict.fromkeys(W.mf.RIGHT_ACTIONS, "allow"), "train": "deny"},
    )
    ereg = W.registry_art(
        out,
        "reg-eval",
        [W.unit("record", "evalsrc", e["id"], reason="eval_source") for e in spec["eval"]],
        ["evalsrc"],
        [{"role": "qa", "content_id": cid(eq)}],
    )
    tqa = W.qa_art(out, "pqa-qa", "pqa", spec["qa"])
    cp = W.cross_raw(
        RULES,
        cleans=[W.put(d, f"art://prep/{d.parent.name}@a", out) for d in cleans],
        qa=[W.put(tqa, "art://ingest/pqa-qa@a", out)],
        registry=W.put(reg, "art://pbench/reg@a", out),
        registry_eval=W.put(ereg, "art://pbench/reg-eval@a", out),
        eval_qa=[W.put(eq, "art://ingest/eval-qa@a", out)],
        limit=100000,
    )
    return {"out": out, "cp": cp, "cleans": cleans, "tmp": tmp}


# ───────────────────────────── 실행·수집(동일성 시험과 golden 생성이 같이 씀) ─────────────────────────────

_VOLATILE = (
    "prep.test_knobs",
    "prep.extrapolated_full",
    "prep.wall_seconds",
    "prep.peak_rss_mb",
    "prep.memory_mb",
)


def run_inproc(
    world: dict[str, Any], name: str, *, workers: int = 1, **over: Any
) -> dict[str, Any]:
    """같은 프로세스에서 `cross` 를 돌리고 산출을 모은다(바이트 비교용 줄·measures·marks.json·D 단계 셈·표본 쌍 로그)."""
    import json
    import shutil
    import time

    from pmodel_prep import cross as CX
    from pmodel_prep import cross_run
    from pmodel_prep.shards import read_jsonl_zst, shard_paths

    out = world["out"]
    rd = world["tmp"] / f"rx_{name}"
    shutil.rmtree(rd, ignore_errors=True)
    rd.mkdir(parents=True)
    got: dict[str, Any] = {}
    orig = CX.phase_dedup

    def spy(*a: Any, **k: Any) -> Any:
        r = orig(*a, **k)
        got["dedup_st"] = dict(r["st"])
        got["biggest"] = r["biggest_partition_rows"]
        return r

    CX.phase_dedup = spy  # type: ignore[assignment]
    try:
        cp = {**world["cp"], "num_workers": workers, **over}
        res = cross_run.run_cross(
            {"params": cp, "outputs": {"marks": name}}, out, rd, time.monotonic()
        )
    finally:
        CX.phase_dedup = orig  # type: ignore[assignment]
    d = out / res["marks"]
    rows = [r for sp in shard_paths(d / "marks") for r in read_jsonl_zst(sp)]
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    for k in _VOLATILE:
        meas.pop(k, None)
    sp_log = d / "logs" / "near_dup_sample_pairs.jsonl"
    got.update(
        dir=d,
        rows=rows,
        measures=meas,
        marks_json=json.loads((d / "marks.json").read_text(encoding="utf-8")),
        sample_pairs=[json.loads(x) for x in sp_log.read_text(encoding="utf-8").splitlines()]
        if sp_log.is_file()
        else None,
        shard_lines=[sum(1 for _ in read_jsonl_zst(sp)) for sp in shard_paths(d / "marks")],
    )
    return got


def golden_doc(got: dict[str, Any]) -> dict[str, Any]:
    return {
        k: got[k]
        for k in (
            "rows",
            "measures",
            "marks_json",
            "sample_pairs",
            "shard_lines",
            "dedup_st",
            "biggest",
        )
    }


def phase_dump(
    world: dict[str, Any], tag: str, *, subset_mod: int | None = None, **kw: Any
) -> dict[str, Any]:
    """네 단계(A·Q·D·E)를 한 번에 돌려 중간 산출까지 모은다 — 조각 파일은 분할(partition)별로 이어 붙인 바이트의 줄 수·sha256 으로 비교.
    `subset_mod` 가 있으면 문서·기록 id 의 crc32 % 값 == 0 인 것만 처리(표본 실행 경로: 건너뛴 문서도 번호는 센다)."""
    import hashlib
    import zlib

    from pmodel_prep import checks
    from pmodel_prep import cross as CX
    from pmodel_prep.shards import iter_shards

    findings, ctx = checks.precheck(world["cp"], world["out"], command="cross")
    assert not findings, findings
    cp = CX.prepare(ctx)
    wd = world["tmp"] / f"wd_{tag}"
    wd.mkdir()

    def pick(ids: Any) -> set[str] | None:
        if subset_mod is None:
            return None
        return {i for i in ids if zlib.crc32(i.encode()) % subset_mod == 0}

    docs = pick(r["id"] for a in cp.cleans for r in iter_shards(a.dir / "documents"))
    recs = pick(r["id"] for a in cp.qas for r in iter_shards(a.dir / "records"))
    st, loc, n = CX.phase_docs(cp, wd, docs, **kw)
    rq = CX.phase_qa(cp, wd, recs, **kw)
    rd = CX.phase_dedup(cp, wd, loc, n, **kw)
    re_ = CX.phase_eval(cp, wd, **kw)
    parts: dict[str, list[Any]] = {}
    for sub, pfs in (("A", ("docinfo", "bands", "matches")), ("Q", ("matches",))):
        for pf in pfs:
            for k in range(CX.P_PART):
                data = b"".join(
                    f.read_bytes() for f in sorted((wd / sub).glob(f"{pf}_{k:03d}*.jsonl"))
                )
                parts[f"{sub}/{pf}_{k:03d}"] = [
                    len(data.splitlines()),
                    hashlib.sha256(data).hexdigest(),
                ]
    return {
        "A": {"st": st, "starts": loc.starts, "where": [list(x) for x in loc.where], "n": n},
        "Q": {"st": rq["st"], "stem_hist": rq["stem_hist"]},
        "D": {
            "st": rd["st"],
            "biggest": rd["biggest_partition_rows"],
            "sample_pairs": rd["sample_pairs"],
        },
        "E": {"st": re_["st"], "by_eval_source": re_["by_eval_source"]},
        "parts": parts,
        "rows": list(CX.merged_rows(wd)),
    }
