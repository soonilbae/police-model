# SPDX-License-Identifier: Apache-2.0
"""blend(판 7 M2, mix.md §19.4.1) 시험 재료 — **손으로 짓는 작은 합성 입력**(실제 output/·실제 모델을 읽지 않음, 네트워크 없음).

- 도메인: 법령 8(조 셋 — 조각 = 조 하나씩, 문서 하나는 v0.1 exclude_doc)·판례 6(저관련 2 — src.데이터출처명)·학술논문 2.
- 되새김: ko(aihub_books)·en(aihub_pes2o 1순위·hf_fineweb_edu_10bt·aihub_gutenberg)·math(hf_finemath_4plus)·code(원천 없음 — 빈 채널).
- 문답: qagen 꼴(value_question·application·reverse_question) 생성 문항 — 법령 조각마다 셋 + 규칙 문답(trainset cpt_qa_jsonl — 조 제목·조문 번호 4지·기간 빈칸·기간 참거짓) 법령 조마다 셋(판 8 §23 — 회차 M5).
- 설정 보기: 저장소 config 의 혼합 소유 부분 트리를 그대로 읽고 blend 값 몇 개만 덮는다(장르·회의록 판정 표가 없어 비움, 꼴 몫 상한을 풀어
  정상 경로를 봄 — 저장소 값 그대로의 결과는 음성 대조 시험이 봄).
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import norm as N
from pmodel_mix.shards import write_sharded

PAD = CF.PAD_TEXT
LAW_N = 8
#: blend 값(설정 보기와 파라미터 양쪽에 같은 값 — 배선 흉내). 예산은 World.budget() 이 계획 총 토큰으로 채움
BLEND_VALUES: dict[str, Any] = {
    "replay.genre_caps": {},  # 장르 판정 표가 생기기 전(정상 경로용 — 저장소 값은 음성 대조)
    "replay.aihub121_council_max_share": None,
    "cpt.qa_type_caps": {
        "per_form_max": 0.6,
        "judged_task_like_max": 0.5,
        "structural_2hop_max": 0.15,
        "model_generated_max": 0.7,
    },
    "mix.seed": "mix-blend-1",
    # 되새김이 있는 갈래(대리 탐침 0.25 — §31.6 ⑤)의 규칙을 시험하는 재료 — 저장소 값은 사람 결정 D2-0603 ① 로 0.0(되새김 0 은 test_mix_rw 가 따로 봄).
    # 저장소 값을 그대로 읽으면 되새김 원천 입력이 replay_not_allowed 로 막히고, 판 8 골든(test_scale_golden)이 만들어진 값과도 달라짐(회차 MX-rw — mix.md §32)
    "cpt.replay_ratio": 0.25,
    # 판 11 §38(cb-1): 저장소 값은 사람 결정 D2-0671 ①·D2-0672 로 true. 기존 시험·골든은 판 9 동작(끔)을 박제하므로 끔으로 덮음 —
    # 켬은 닫힌 책 시험이 이 값을 덮어 따로 봄(MX-cb)
    "cpt.closed_book_qa": False,
}
WIRING = {
    "excluded_sources": "mix.excluded_sources",
    "context_to_cpt": "qa.context_to_cpt",
    "budget_tokens": "cpt.budget_tokens",
    "replay_ratio": "cpt.replay_ratio",
    "epochs_max": "cpt.epochs_max",
    "epochs_group": "cpt.epochs_group",
    "instruction_mix_status": "cpt.instruction_mix_status",
    "instruction_mix_placement": "cpt.instruction_mix_placement",
    "instruction_mix_per_1k": "cpt.instruction_mix_per_1k_source_tokens",
    "instruction_mix_distinct_per_occurrence": "cpt.instruction_mix_distinct_per_occurrence",
    "instruction_mix_max_repeats": "cpt.instruction_mix_max_repeats",
    "instruction_mix_attach_to_rephrase": "cpt.instruction_mix_attach_to_rephrase",
    "instruction_mix_denominator": "cpt.instruction_mix_denominator",
    "anneal_share": "cpt.anneal_share",
    "kci_gate": "cpt.kci_gate",
    "qa_answer_render": "cpt.qa_answer_render",
    "qa_type_caps": "cpt.qa_type_caps",
    "precedent_low_relevance_max_share": "cpt.precedent_low_relevance_max_share",
    "closed_book_qa": "cpt.closed_book_qa",
    "rephrase_replace_repeat_share": "synth.rephrase_replace_repeat_share.core",
    "rephrase_epoch_assignment": "synth.rephrase_epoch_assignment",
    "rephrase_min_original_occurrences": "synth.rephrase_min_original_occurrences",
    "cpt_forms_removed": "synth.domain_doc_qa.cpt_forms_removed",
    "cpt_forms_start_share_zero": "synth.domain_doc_qa.cpt_forms_start_share_zero",
    "qa_share_unit": "synth.qa_share_unit",
    "channel_ratio": "replay.channel_ratio",
    "empty_channel": "replay.empty_channel",
    "genre_caps": "replay.genre_caps",
    "council_max_share": "replay.aihub121_council_max_share",
    "english_channel": "replay.english_channel",
    "channel_sources": "replay.channel_sources",
    "share_tolerance": "mix.share_tolerance",
    "seed": "mix.seed",
}


def config_views(over: dict[str, Any] | None = None) -> dict[str, Any]:
    return S.config_views({**BLEND_VALUES, **(over or {})})


def wired_params(views: dict[str, Any]) -> dict[str, Any]:
    cfg = {top: views[p] for p, top in S.VIEW_TOPS.items()}
    out = {}
    for p, k in WIRING.items():
        d: Any = cfg
        for part in k.split("."):
            d = d.get(part) if isinstance(d, dict) else None
        out[p] = copy.deepcopy(d)
    return out


def law_text(n: int) -> tuple[str, list[str]]:
    """법령 글(조 셋) — 조각 = 「# 제목」 머리 + 제1조, 제2조, 제3조(조 하나가 조각 하나, 이은 글 = 문서 글)."""
    head = f"# 경찰법령{n}\n\n"
    arts = [
        f"## 제{k}조(조문{k})\n\n"
        + "".join(
            f"{k}항 {j}호: 야간 순찰차량 운행기록과 출동 시각을 매일 대조하여 보관한다. "
            for j in range(16 + (n + k) % 3)
        )
        + f"제{k}조의 기간은 {k + n}일 이내로 한다.\n\n"
        for k in (1, 2, 3)
    ]
    pieces = [head + arts[0], arts[1], arts[2]]
    return "".join(pieces), pieces


def make_domain(out: Path, reg: Path) -> tuple[Path, Path, dict[str, list[dict[str, Any]]]]:
    docs, chunks = [], []
    per: dict[str, list[dict[str, Any]]] = {}
    for n in range(LAW_N):
        text, pieces = law_text(n)
        d = CF.make_doc("law", n)
        d["text"] = text
        docs.append(d)
        pos = 0
        for k, ptxt in enumerate(pieces, 1):
            cid = f"law:{n:04d}#kfixture-{k:05d}"
            row = {
                "id": cid,
                "text": ptxt,
                "source": "law",
                "metadata": {
                    "source_doc_id": d["id"],
                    "chunk": {
                        "rule": "chunk-1",
                        "rule_digest": "fixture",
                        "doc_id": d["id"],
                        "n": k,
                        "start": pos,
                        "end": pos + len(ptxt),
                        "sha256": hashlib.sha256(ptxt.encode()).hexdigest(),
                        "chars": len(ptxt),
                        "boundary": "article",
                        "short": False,
                    },
                },
            }
            pos += len(ptxt)
            chunks.append(row)
            per.setdefault(d["id"], []).append(row)
    for n in range(6):
        d = CF.make_doc("precedent", n)
        d["text"] = PAD * (3 + n % 2) + f"판결 {n}."
        d["metadata"]["src"] = {
            "데이터출처명": "근로복지공단산재판례" if n < 2 else "대법원",
            "사건종류명": "일반행정" if n < 2 else "형사",
        }
        docs.append(d)
    for n in range(2):
        d = CF.make_doc("kci", n)
        d["text"] = PAD * 3 + f"논문 {n}."
        docs.append(d)
    clean = CF.make_clean(out, "blend-domain-clean", docs, reg, per_shard=50)
    ch = CF.commit_art(
        out,
        tool="chunk",
        name="blend-chunks",
        type_="source_chunks",
        parents=[{"role": "clean", "content_id": mf.read_manifest(clean)["content_id"]}],
        write=lambda p: write_sharded(p / "documents", sorted(chunks, key=lambda r: r["id"]), 50),
        params={"clean": X.ref(out, clean, "c")},
    )
    return clean, ch, per


def make_replay(out: Path, reg: Path) -> Path:
    docs = []
    for src, k in (
        ("aihub_books", 400),
        ("aihub_pes2o", 40),
        ("hf_fineweb_edu_10bt", 200),
        ("aihub_gutenberg", 60),
        ("hf_finemath_4plus", 200),
    ):
        for n in range(k):
            d = CF.make_doc(src, n)
            d["text"] = (PAD if src == "aihub_books" else "The patrol record is kept. ") * (
                2 + n % 3
            ) + f"{src} {n}."
            docs.append(d)
    return CF.make_clean(out, "blend-replay-clean", docs, reg, per_shard=60)


def make_qa(
    out: Path,
    chunks: Path,
    reg01: Path,
    per: dict[str, list[dict[str, Any]]],
    *,
    refiltered: bool = True,
) -> Path:
    rows = []
    for did, cs in sorted(per.items()):
        for c in cs:
            k = c["metadata"]["chunk"]["n"]
            for form in ("value_question", "application", "reverse_question"):
                q = f"{did} 제{k}조에서 정한 기간은 며칠입니까? ({form})"
                a = f"{k}일 이내"
                rows.append(
                    {
                        "id": f"{form}:{c['id']}",
                        "task_name": f"qagen.{form}",
                        "messages": [
                            {"role": "user", "content": q},
                            {"role": "assistant", "content": a},
                        ],
                        "meta": {
                            "source": "law",
                            "source_doc_id": did,
                            "unit_key": f"{c['id']}~{form}",
                            "group_id": f"doc:{did}",
                            "split": "train",
                            "rule_version": "qagen-1",
                            "qa": {"question": q, "answer": a},
                            "gen": {
                                "unit_id": c["id"],
                                "chunk_sha256": c["metadata"]["chunk"]["sha256"],
                                "form": form,
                                "generator": {"name": "qwen3-5-122b-a10b", "family": "qwen"},
                                "answer": {
                                    "span": a,
                                    "sentence": f"제{k}조의 기간은 {k}일 이내로 한다.",
                                },
                                "flags": ["eval_similar:q"]
                                if k == 2 and form == "application"
                                else [],
                            },
                        },
                    }
                )
    rows.sort(key=lambda r: r["id"])
    meas = (
        {
            "qagen.answer_shape": {
                "checked": len(rows),
                "dropped": 0,
                "by_rule": {},
                "first_rule": {},
            }
        }
        if refiltered
        else {}
    )
    return CF.commit_art(
        out,
        tool="qagen",
        name="blend-qagen" + ("" if refiltered else "-raw"),
        type_="synthetic_jsonl",
        parents=[
            {"role": "chunks", "content_id": mf.read_manifest(chunks)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(reg01)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={"refs": [X.ref(out, chunks, "c"), X.ref(out, reg01, "r")]},
        measures=meas,
    )


def _rule_rec(
    did: str,
    form: str,
    unit_key: str | None,
    ev: tuple[int, int, str],
    chunk: dict[str, Any],
    q: str,
    a: str,
    **extra: Any,
) -> dict[str, Any]:
    """trainset cpt_qa_jsonl 레코드 하나(생산자 계약 trainset.md §19 — 타입 사전 cpt_qa_jsonl 의 record 모양)."""
    s_, e_, t_ = ev
    tf = form.endswith("_truefalse")
    fact = t_ if tf else a
    judged, two_hop = {"article_number": (True, False), "cross_ref_title": (False, True)}.get(
        form, (False, False)
    )
    pos = f"{s_}-{e_}" + (
        f":{extra['target']['start']}-{extra['target']['end']}:{'t' if a == '참' else 'f'}"
        if tf
        else ""
    )
    qa: dict[str, Any] = {
        "form": form,
        "question": q,
        "answer": a,
        "evidence": {"start": s_, "end": e_, "text": t_},
    }
    qa.update(extra)
    return {
        "id": f"cpt:{form}:{did}:{unit_key or ''}:{pos}",
        "qa": qa,
        "flags": {"judged_task_like": judged, "structural_2hop": two_hop, "model_generated": False},
        "attach": {
            "doc_id": did,
            "chunk_id": chunk["id"],
            "chunk_sha256": chunk["metadata"]["chunk"]["sha256"],
            "at": e_,
        },
        "meta": {
            "source": "law",
            "source_doc_id": did,
            "unit_key": unit_key,
            "group_id": f"doc:{did}",
            "split": "train",
            "rule_version": "cpt-rule-1",
            "exposure_key": f"{did}#{unit_key or ''}",
            "fact_key": f"{did}|" + N.norm(fact),
            "qa": {
                "question": q,
                "answer": a,
                **({"title": extra["title_"]} if "title_" in extra else {}),
            },
        },
    }


def rule_rows(per: dict[str, list[dict[str, Any]]], texts: dict[str, str]) -> list[dict[str, Any]]:
    """법령 문서마다 규칙 문답 — 조 제목(제1·3조)·조문 번호 4지(제2조, 판정 과제 꼴)·기간 빈칸·기간 참거짓(거짓 진술, 근거 줄 늘)."""
    rows = []
    for did, cs in sorted(per.items()):
        text = texts[did]
        n = int(did.split(":")[1])

        def at_chunk(e: int, cs: list[dict[str, Any]] = cs) -> dict[str, Any]:
            return next(
                x
                for x in cs
                if x["metadata"]["chunk"]["start"] < e <= x["metadata"]["chunk"]["end"]
            )

        for k in range(1, len(cs) + 1):
            head = f"제{k}조(조문{k})"
            hs = text.index(head)
            ev_h = (hs, hs + len(head), head)
            if k == 2:
                rows.append(
                    _rule_rec(
                        did,
                        "article_number",
                        f"제{k}조",
                        ev_h,
                        at_chunk(ev_h[1]),
                        f"「경찰법령{n}」에서 「조문{k}」을(를) 정한 조문은 무엇입니까?",
                        f"제{k}조",
                        options=["제1조", f"제{k}조", "제3조", "제9조"],
                        key="B",
                    )
                )
            else:
                rows.append(
                    _rule_rec(
                        did,
                        "article_title",
                        f"제{k}조",
                        ev_h,
                        at_chunk(ev_h[1]),
                        f"「경찰법령{n}」 제{k}조의 제목은 무엇입니까?",
                        f"조문{k}",
                    )
                )
            sent = f"제{k}조의 기간은 {k + n}일 이내로 한다."
            ss = text.index(sent)
            ev_s = (ss, ss + len(sent), sent)
            vs = ss + sent.index(f"{k + n}일")
            rows.append(
                _rule_rec(
                    did,
                    "value_cloze",
                    f"제{k}조",
                    ev_s,
                    at_chunk(ev_s[1]),
                    f"「경찰법령{n}」의 다음 문장에서 빈칸에 들어갈 말은 무엇입니까?\n제{k}조의 기간은 ___ 이내로 한다.",
                    f"{k + n}일",
                    target={"start": vs, "end": vs + len(f"{k + n}일")},
                )
            )
            rows.append(
                _rule_rec(
                    did,
                    "value_truefalse",
                    f"제{k}조",
                    ev_s,
                    at_chunk(ev_s[1]),
                    f"「경찰법령{n}」에 따르면 다음 진술이 맞습니까?\n제{k}조의 기간은 {k + n + 30}일 이내로 한다.",
                    "거짓",
                    target={"start": vs, "end": vs + len(f"{k + n}일")},
                )
            )
    rows.sort(key=lambda r: r["id"])
    return rows


def make_rule_qa(
    out: Path,
    clean: Path,
    chunks: Path,
    reg: Path,
    per: dict[str, list[dict[str, Any]]],
    texts: dict[str, str],
    *,
    rows: list[dict[str, Any]] | None = None,
    name: str = "blend-cptqa",
) -> Path:
    rows = rule_rows(per, texts) if rows is None else rows
    return CF.commit_art(
        out,
        tool="trainset",
        name=name,
        type_="cpt_qa_jsonl",
        parents=[
            {"role": "clean", "content_id": mf.read_manifest(clean)["content_id"]},
            {"role": "chunks", "content_id": mf.read_manifest(chunks)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(reg)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={"refs": [X.ref(out, clean, "c"), X.ref(out, chunks, "k"), X.ref(out, reg, "r")]},
    )


class World:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.out = root / "out"
        self.out.mkdir(parents=True)
        self.snap = CF.tiny_tokenizer_dir(root / "snap")
        self.tok = X.make_tokenizer_line(self.out, self.snap, name="blend-tokenizer")
        self.reg0 = CF.make_registry(self.out, [("law", "law:0099")])
        self.reg01 = S.make_registry_v01(
            self.out, self.reg0, [S.unit("doc", "law", "law:0007", None, "exclude_doc")]
        )
        self.blocklist = X.make_blocklist(
            self.out,
            self.reg01,
            [],
            items=[("e1", "차단 질문", "차단 답")],
            name="blend-blocklist-v01",
        )
        self.blocklist_add = X.make_blocklist(
            self.out,
            self.reg01,
            [],
            items=[("g1", "덧붙는 차단 질문", "답")],
            name="blend-blocklist-gen-v01",
        )
        self.domain, self.chunks, self.per = make_domain(self.out, self.reg0)
        self.replay = make_replay(self.out, self.reg0)
        self.qa = make_qa(self.out, self.chunks, self.reg01, self.per)
        self.texts = {did: "".join(c["text"] for c in cs) for did, cs in self.per.items()}
        self.rule_qa = make_rule_qa(
            self.out, self.domain, self.chunks, self.reg0, self.per, self.texts
        )

    def ref(self, d: Path) -> dict[str, str]:
        return X.ref(self.out, d, "a")

    def params(self, views: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
        v = views if views is not None else config_views()
        p = {
            "corpus": [self.ref(self.domain), self.ref(self.replay)],
            "chunks": [self.ref(self.chunks)],
            "qa": [self.ref(self.qa)],
            "rule_qa": [self.ref(self.rule_qa)],
            "registry": self.ref(self.reg0),
            "registry_v01": self.ref(self.reg01),
            "blocklist": self.ref(self.blocklist),
            "blocklist_add": [self.ref(self.blocklist_add)],
            "tokenizer": self.ref(self.tok),
            **wired_params(v),
            **v,
        }
        p.update(over)
        return p

    def with_budget(
        self, over: dict[str, Any] | None = None
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """계획 총 토큰을 예산으로 둔 (보기, 파라미터) — 예산 null 로 precheck 를 돌려 실현 총 토큰을 얻음(param_value_missing 메시지와 같은 값)."""
        from pmodel_mix import blendmix  # noqa: PLC0415

        v = config_views(over)
        f, ctx = blendmix.precheck(self.params(v), self.out)
        assert ctx.plan is not None, [x.message for x in f]
        total = sum(u.tokens for u in ctx.plan.units)
        v = config_views({**(over or {}), "cpt.budget_tokens": total})
        return v, self.params(v)


def run_blend(
    w: World,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str = "blend-cpt",
    env: dict[str, str] | None = None,
    command: str | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    """mix blend 계열 명령을 하위 프로세스로 돌림. command 를 주지 않으면 params 에 relevance 가 있을 때 blend-relevance(판 14 §46.10 ① —
    관련성 파라미터는 그 명령 전용), 아니면 blend. 명령 분기 자체를 시험할 때는 command 를 직접 줌."""
    import os  # noqa: PLC0415

    if command is None:
        command = "blend-relevance" if params.get("relevance") is not None else "blend"
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {"binidx": name},
                "stage": "blend_main",
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pp = os.pathsep.join(filter(None, (str(X.MIX_SRC), os.environ.get("PYTHONPATH"))))
    e = {**os.environ, "PYTHONPATH": pp, **(env or {})}
    argv = [
        sys.executable,
        "-m",
        "pmodel_mix",
        command,
        "--params",
        str(pf),
        "--out",
        str(w.out),
        "--run-dir",
        str(run_dir),
    ]
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=600, cwd=X.REPO)
    st = None
    for nm in (
        "status.sample.json" if params.get("limit") is not None else "status.json",
        "precheck.json",
    ):
        if (run_dir / nm).is_file():
            st = json.loads((run_dir / nm).read_text(encoding="utf-8"))
            break
    return r.returncode, st, r.stderr
