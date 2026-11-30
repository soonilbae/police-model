# SPDX-License-Identifier: Apache-2.0
"""sft(판 7, mix.md §19.4.2) 시험 재료 — **손으로 짓는 작은 합성 입력**(실제 output/·실제 모델을 읽지 않음, 네트워크 없음).

trainset 은 회차 5 진행 중이라 실제 sft_jsonl 산출이 없다 — 레코드 꼴은 types.toml sft_jsonl·synthetic_sft_jsonl 의 record 문자열대로 짓는다.
일반·안전 원천 변환(trainset 판 2)도 아직 없어 여기서 같은 꼴로 짓는다(안전 라벨 칸 meta.task.safety 는 계약 질문 — 회차 메모).

정답표: 원천별 레코드 수·경찰·생성·독해·설명형 표시를 이 파일이 정하므로 시험이 계획을 손으로 다시 셀 수 있다(`oracle_counts`).
설정 보기: 저장소 config 의 혼합 소유 부분 트리를 그대로 읽고(구조가 바뀌면 처분 검사가 먼저 알림), 지울 키(§19.1 표 F)를 빼고
sft 값만 이 파일의 상수로 덮는다 — 값 변경이 시험을 흔들지 않게.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
from pmodel_core import manifest as mf
from pmodel_core.recipe import read_base_config
from pmodel_mix.shards import write_sharded

REPO = X.REPO
RECIPE = REPO / "recipes" / "police"
VIEW_TOPS = {
    "cfg_mix": "mix",
    "cfg_replay": "replay",
    "cfg_sft": "sft",
    "cfg_cpt": "cpt",
    "cfg_synth": "synth",
    "cfg_rl": "rl",
    "cfg_qa": "qa",
    "cfg_experiments": "experiments",
}
#: 지울 키(mix.md §19.1 표 F) — 처분을 주지 않음. 2026-11-18(D2-0525 후속)에 config 에서 지움 — 남은 사본(config.local 등)이 있어도 보기에서 뺌
REMOVE_KEYS = (
    "cpt.instruction_mix_ratio",
    "synth.rephrase_replace_repeat_share.with_generated",
    "synth.rephrase_k_default",
    "synth.rephrase_k_candidates",
)
DOMAIN_SOURCES = ["law", "admrul", "aihub_mrc016", "aihub_mrc151"]
GENERAL_SOURCES = ["hf_oasst2", "aihub_knowledge_dialog", "aihub_news_mrc"]
SAFETY_SOURCES = ["hf_square"]
POLICE_TAGS = ["criminal_statute_qa", "sftgen_law"]
#: sft 값(설정 보기와 파라미터 양쪽에 같은 값을 넣음 — 배선 흉내)
SFT_VALUES: dict[str, Any] = {
    "sft.general_ratio": 0.3,
    "sft.general_sources": GENERAL_SOURCES,
    "sft.general_safety": 0.03,
    "sft.general_safety_sources": SAFETY_SOURCES,
    "sft.mix.general_source_caps": {"hf_magpie_ko_reasoning": 0.5},
    "sft.mix.denominator": "records",
    "sft.mix.long_response_max_tokens": "none",
    "sft.mix.police_share_min": 0.4,
    "sft.mix.police_share_targets": POLICE_TAGS,
    "sft.mix.generated_share_max": 0.5,
    "sft.mix.domain_reading_max": 0.3,
    "sft.mix.admin_doc_reading_max": 0.15,
    "sft.mix.news_mrc_share": "general",
    "sft.mix.cpt_qa_overlap": "allowed_with_exposure_count",
    "sft.mix.safety_refuse_share": 0.5,
    "sft.mix.domain_sources": DOMAIN_SOURCES,
    "synth.domain_doc_qa.explanatory_max_share": 0.3,
    "qa.knowledge_dialog_reference_loss": "expert_utterances_only",
    "mix.excluded_sources": ["web_x"],
    "mix.sft_total_records": 100,
    "mix.sft_max_repeats": 2,
    "mix.share_tolerance": {"share_abs": 0.01, "budget_rel": 0.02},
    "mix.seed": "mix-sft-1",
    # 저장소 config 에 실키가 있는 혼합 소유 값 — 끈 값으로 덮어 옛 시험이 흔들리지 않게(시험이 켤 때는 over 로 줌).
    # 경찰 몫 덧붙임·출제 법령 목록(MX-w 2026-11-22) · 섞기 거름 넷 sq-1(2026-11-25 배선, D2-0696 남은 일)
    "sft.mix.police_share_extra_targets": [],
    "sft.mix.police_statute_ids_path": None,
    "sft.mix.police_statute_ids_sha256": None,
    "sft.mix.excluded_tasks": {},
    "sft.mix.drop_foreign_script": False,
    "sft.mix.drop_span_answer_not_in_rationale": False,
    "sft.mix.addenda_question_sources": [],
}
#: 파라미터 이름 ← 설정 키(레시피 params_from_config 흉내)
WIRING = {
    "general_ratio": "sft.general_ratio",
    "general_sources": "sft.general_sources",
    "general_safety": "sft.general_safety",
    "general_safety_sources": "sft.general_safety_sources",
    "denominator": "sft.mix.denominator",
    "long_response_max_tokens": "sft.mix.long_response_max_tokens",
    "police_share_min": "sft.mix.police_share_min",
    "police_share_targets": "sft.mix.police_share_targets",
    "generated_share_max": "sft.mix.generated_share_max",
    "domain_reading_max": "sft.mix.domain_reading_max",
    "admin_doc_reading_max": "sft.mix.admin_doc_reading_max",
    "news_mrc_share": "sft.mix.news_mrc_share",
    "cpt_qa_overlap": "sft.mix.cpt_qa_overlap",
    "safety_refuse_share": "sft.mix.safety_refuse_share",
    "domain_sources": "sft.mix.domain_sources",
    "general_source_caps": "sft.mix.general_source_caps",  # 실키 2026-11-18(D2-0525 ④ — Magpie-Ko 0.5)
    "explanatory_max_share": "synth.domain_doc_qa.explanatory_max_share",
    "knowledge_dialog_reference_loss": "qa.knowledge_dialog_reference_loss",
    "excluded_sources": "mix.excluded_sources",
    "sft_total_records": "mix.sft_total_records",
    "sft_max_repeats": "mix.sft_max_repeats",
    "share_tolerance": "mix.share_tolerance",
    "seed": "mix.seed",
    "police_share_extra": "sft.mix.police_share_extra_targets",
    "police_statute_ids_path": "sft.mix.police_statute_ids_path",
    "police_statute_ids_sha256": "sft.mix.police_statute_ids_sha256",
    "excluded_tasks": "sft.mix.excluded_tasks",
    "drop_foreign_script": "sft.mix.drop_foreign_script",
    "drop_span_answer_not_in_rationale": "sft.mix.drop_span_answer_not_in_rationale",
    "addenda_question_sources": "sft.mix.addenda_question_sources",
}


def _set(d: dict[str, Any], dotted: str, v: Any) -> None:
    ks = dotted.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = copy.deepcopy(v)


def _del(d: dict[str, Any], dotted: str) -> None:
    ks = dotted.split(".")
    for k in ks[:-1]:
        d = d.get(k) or {}
    d.pop(ks[-1], None)


def _get(d: dict[str, Any], dotted: str) -> Any:
    for k in dotted.split("."):
        d = d[k]
    return d


def config_views(over: dict[str, Any] | None = None) -> dict[str, Any]:
    """저장소 config 의 혼합 소유 부분 트리 여덟 — 지울 키를 빼고 sft 값을 이 파일 상수(+ over)로 덮음."""
    cfg = copy.deepcopy(read_base_config(RECIPE))
    for k in REMOVE_KEYS:
        _del(cfg, k)
    for k, v in {**SFT_VALUES, **(over or {})}.items():
        _set(cfg, k, v)
    return {p: copy.deepcopy(cfg.get(top, {})) for p, top in VIEW_TOPS.items()}


def wired_params(views: dict[str, Any]) -> dict[str, Any]:
    """보기에서 값 파라미터를 읽어 옴(레시피가 같은 키를 가리키는 배선)."""
    cfg = {top: views[p] for p, top in VIEW_TOPS.items()}
    return {p: copy.deepcopy(_get(cfg, k)) for p, k in WIRING.items()}


def sft_record(
    src: str,
    n: int,
    *,
    family: str = "norm",
    form: str = "open",
    tags: list[str] | None = None,
    safety: str | None = None,
    unit_key: str | None = None,
    qa_id: str | None = None,
    doc: str | None = None,
    q: str | None = None,
    a: str | None = None,
    evidence: list[int] | None = None,
) -> dict[str, Any]:
    """types.toml sft_jsonl record 꼴 하나 — 질문·답 글은 결정적(원천·번호로)."""
    doc = doc or f"{src}:{n % 20:04d}"
    q = q or f"[{src}:{n:03d}] 경찰관 직무에 관한 질문 {n} 은 무엇인가?"
    a = a or f"답 {n}: 경찰관은 국민의 생명과 신체를 보호한다. 근거 조문을 따른다 {src}."
    task: dict[str, Any] = {
        "family": family,
        "form": form,
        "share_tags": tags or [],
        "evidence_span": evidence,
    }
    if safety is not None:
        task["safety"] = safety
    return {
        "id": f"sft:{src}:{n:04d}",
        "task_name": f"fixture_{family}",
        "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}],
        "meta": {
            "source": src,
            "source_doc_id": doc,
            "unit_key": unit_key,
            "group_id": f"group:{doc}",
            "split": "train",
            "rule_version": "fixture-1",
            "qa": {"question": q, "answer": a},
            "task": task,
            "qa_ref": {"qa_id": qa_id, "source": src} if qa_id else None,
            "context": None,
            "exposure_key": f"qa:{qa_id}" if qa_id else f"{doc}#{unit_key or ''}",
        },
    }


def gen_record(
    n: int,
    chunks: dict[str, str],
    *,
    form: str = "definition",
    police: bool = True,
    generator: str = "qwen3-5-122b-a10b",
) -> dict[str, Any]:
    """types.toml synthetic_sft_jsonl record 꼴(필요한 칸만 — gen.unit_id·chunk_sha256·generator·flags)."""
    doc = f"law:{n % 20:04d}"
    cid = f"{doc}#c1"
    r = sft_record(
        "law",
        500 + n,
        family="regulation",
        form=form,
        tags=["sftgen_law"] if police else [],
        doc=doc,
    )
    r["id"] = f"gen:law:{n:04d}"
    r["meta"]["gen"] = {
        "unit_id": cid,
        "unit_key": None,
        "chunk_sha256": chunks[cid],
        "generator": {"name": generator, "family": "qwen"},
        "form": form,
        "flags": ["eval_similar:q"] if n % 7 == 0 else [],
    }
    return r


def make_registry_v01(out: Path, reg0: Path, added: list[dict[str, Any]]) -> Path:
    """보존 목록 v0.1 — v0 단위 + 더해진 단위, registry.json version v0.1·inputs 에 v0 content_id."""
    v0 = _units(reg0)
    rows = sorted([*v0, *added], key=lambda r: r["unit_id"])
    c0 = mf.read_manifest(reg0)["content_id"]

    def write(p: Path) -> None:
        head = {
            "version": "v0.1",
            "purpose": "study",
            "rules_version": 1,
            "seed": 0,
            "regroup_keys": ["doc_id"],
            "sources": sorted({r["source"] for r in rows} | {"alpha"}),
            "inputs": [{"role": "registry", "content_id": c0}],
            "counts": {"final_reserve": len(rows)},
        }
        (p / "registry.json").write_text(json.dumps(head, sort_keys=True) + "\n")
        write_sharded(p / "units", rows, 50_000, allow_empty=True)

    return CF.commit_art(
        out,
        tool="pbench",
        name="sft-registry-v01",
        type_="id_registry",
        parents=[{"role": "registry", "content_id": c0}],
        write=write,
        params={"registry": X.ref(out, reg0, "r")},
    )


def _units(reg: Path) -> list[dict[str, Any]]:
    from pmodel_mix.shards import iter_shards  # noqa: PLC0415

    return list(iter_shards(reg / "units"))


def unit(kind: str, src: str, doc_id: str, item_key: str | None, policy: str) -> dict[str, Any]:
    uid = f"{kind}:{doc_id}" if kind in ("doc", "record") else f"item:{doc_id}#{item_key}"
    return {
        "unit_id": uid,
        "kind": kind,
        "source": src,
        "doc_id": doc_id,
        "item_key": item_key,
        "group_id": f"group:{doc_id}",
        "reason": "final_reserve",
        "train_policy": policy,
    }


class World:
    """합성 입력 한 벌 — 원천별 레코드 수는 `MATERIAL` 대로."""

    def __init__(
        self,
        root: Path,
        *,
        generator_names: tuple[str, ...] = ("qwen3-5-122b-a10b",),
        human_extra: list[dict[str, Any]] | None = None,
        add_ids: bool = False,
    ) -> None:
        self.root = root
        self.out = root / "out"
        self.out.mkdir(parents=True)
        self.snap = CF.tiny_tokenizer_dir(root / "snap")
        self.tok = X.make_tokenizer_line(self.out, self.snap, name="sft-tokenizer")
        self.reg0 = CF.make_registry(self.out, [("law", "law:0099")])
        srcs = [*DOMAIN_SOURCES, *GENERAL_SOURCES, *SAFETY_SOURCES, "web_x"]
        docs = [CF.make_doc(s, n) for s in srcs for n in range(20)]
        self.clean = CF.make_clean(self.out, "sft-clean", docs, self.reg0, per_shard=60)
        self.added = [
            unit("item", "law", "law:0001", "제2조", "exclude_item"),
            unit("record", "law", "qa-rec-7", None, "exclude_item"),
            unit("doc", "admrul", "admrul:0003", None, "exclude_doc"),
        ]
        self.reg01 = make_registry_v01(self.out, self.reg0, self.added)
        r01 = [
            {
                "doc_id": u["doc_id"],
                "item_key": u["item_key"],
                "train_policy": u["train_policy"],
                "kind": u["kind"],
                "source": u["source"],
            }
            for u in self.added
        ]
        self.blocked_q = ("[law:077] 차단될 질문은 무엇인가?", "차단될 답")
        self.blocked_add_q = ("[law:078] 생성 갈래 문항과 같은 질문은?", "같은 답")
        self.blocklist = X.make_blocklist(
            self.out,
            self.reg01,
            [{**u} for u in r01 if u["kind"] != "record"],
            items=[("e1", *self.blocked_q)],
            name="sft-blocklist-v01",
        )
        self.blocklist_add = X.make_blocklist(
            self.out,
            self.reg01,
            [{**r01[0]}] if add_ids else [],
            items=[("g1", *self.blocked_add_q)],
            name="sft-blocklist-gen-v01",
        )
        self.human_rows = human_rows() + (human_extra or [])
        self.human = make_sft(self.out, "trainset-sft", self.human_rows, self.clean, self.reg0)
        self.chunks, self.chunk_sha = make_chunks(self.out, self.clean, self.reg0)
        gens = [
            gen_record(
                n,
                self.chunk_sha,
                form="explanatory" if n % 3 == 0 else "definition",
                generator=generator_names[n % len(generator_names)],
            )
            for n in range(20)
        ]
        self.gen_rows = gens
        self.generated = make_gen(self.out, "sftgen-law", gens, self.chunks, self.reg01)

    def ref(self, d: Path, kind: str = "a") -> dict[str, str]:
        return X.ref(self.out, d, kind)

    def params(self, views: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
        v = views if views is not None else config_views()
        p = {
            "human": [self.ref(self.human)],
            "generated": [self.ref(self.generated)],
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


def human_rows() -> list[dict[str, Any]]:
    """사람 저작 쪽 — 안전 4(거절 2·수행 2) · 일반 30(045 5·oasst2 15·뉴스 MRC 10) · 도메인(경찰 법령 20·법령 20·016 독해 15·151 독해 10)
    + 거름 표본(제외 원천 1·v0.1 추가 단위 셋·차단 1)."""
    rows = []
    rows += [
        sft_record("hf_square", n, safety="refuse" if n < 2 else "comply", form="open")
        for n in range(4)
    ]
    rows += [sft_record("aihub_knowledge_dialog", n) for n in range(5)]
    rows += [sft_record("hf_oasst2", n) for n in range(15)]
    rows += [sft_record("aihub_news_mrc", n, family="reading", form="span") for n in range(10)]
    rows += [sft_record("law", n, tags=["criminal_statute_qa"], evidence=[0, 4]) for n in range(20)]
    rows += [sft_record("law", 100 + n) for n in range(20)]
    rows += [sft_record("aihub_mrc016", n, family="reading", form="span") for n in range(15)]
    rows += [sft_record("aihub_mrc151", n, family="reading", form="span") for n in range(10)]
    # 거름 표본
    rows.append(sft_record("web_x", 1))
    rows.append(
        sft_record("law", 201, doc="law:0001", unit_key="제2조")
    )  # v0.1 item 단위 → registered_unit_v01
    rows.append(sft_record("law", 202, qa_id="qa-rec-7"))  # v0.1 record 단위 → registered_unit_v01
    rows.append(sft_record("admrul", 203, doc="admrul:0003"))  # v0.1 exclude_doc → exclude_doc_v01
    rows.append(
        sft_record("law", 77, q="[law:077] 차단될 질문은 무엇인가?", a="차단될 답")
    )  # 차단목록 v0.1
    rows.append(
        sft_record("law", 78, q="[law:078] 생성 갈래 문항과 같은 질문은?", a="같은 답")
    )  # 덧붙는 차단목록
    return sorted(rows, key=lambda r: r["id"])


def make_sft(
    out: Path,
    name: str,
    rows: list[dict[str, Any]],
    clean: Path,
    reg: Path,
    *,
    params: dict[str, Any] | None = None,
) -> Path:
    rows = sorted(rows, key=lambda r: r["id"])
    return CF.commit_art(
        out,
        tool="trainset",
        name=name,
        type_="sft_jsonl",
        parents=[
            {"role": "clean", "content_id": mf.read_manifest(clean)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(reg)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={
            "share_tags_known": POLICE_TAGS,
            "refs": [X.ref(out, clean, "c"), X.ref(out, reg, "r")],
            **(params or {}),
        },
    )


def make_chunks(out: Path, clean: Path, reg: Path) -> tuple[Path, dict[str, str]]:
    rows, sha = [], {}
    for n in range(20):
        doc = f"law:{n:04d}"
        text = CF.doc_text("law", n)
        h = hashlib.sha256(text.encode()).hexdigest()
        sha[f"{doc}#c1"] = h
        rows.append(
            {
                "id": f"{doc}#c1",
                "text": text,
                "source": "law",
                "metadata": {"source_doc_id": doc, "chunk": {"doc_id": doc, "n": 1, "sha256": h}},
            }
        )
    d = CF.commit_art(
        out,
        tool="chunk",
        name="sft-chunks",
        type_="source_chunks",
        parents=[{"role": "clean", "content_id": mf.read_manifest(clean)["content_id"]}],
        write=lambda p: write_sharded(p / "documents", rows, 50),
        params={"clean": X.ref(out, clean, "c")},
    )
    return d, sha


def make_gen(
    out: Path,
    name: str,
    rows: list[dict[str, Any]],
    chunks: Path,
    reg: Path,
    *,
    params: dict[str, Any] | None = None,
) -> Path:
    rows = sorted(rows, key=lambda r: r["id"])
    return CF.commit_art(
        out,
        tool="sftgen",
        name=name,
        type_="synthetic_sft_jsonl",
        parents=[
            {"role": "chunks", "content_id": mf.read_manifest(chunks)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(reg)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={
            "share_tags_known": POLICE_TAGS,
            "explanatory_max_share": 0.3,
            "refs": [X.ref(out, chunks, "c"), X.ref(out, reg, "r")],
            **(params or {}),
        },
    )


def run_sft(
    w: World,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str = "sft-mixed",
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
    src: Path | None = None,
    command: str = "sft",
) -> tuple[int, dict[str, Any] | None, str]:
    """`python -m pmodel_mix sft`(또는 판 9 의 sft-instruct-start)를 하위 프로세스로 — (끝 코드, status(없으면 precheck.json), stderr)."""
    import os  # noqa: PLC0415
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
                "outputs": {"mixed": name},
                "stage": "sft_mix",
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pp = os.pathsep.join(filter(None, (str(src or X.MIX_SRC), os.environ.get("PYTHONPATH"))))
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
    if precheck_only:
        argv.append("--precheck-only")
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=600, cwd=REPO)
    st = None
    for nm in (
        "status.sample.json" if params.get("limit") is not None else "status.json",
        "precheck.json",
    ):
        if (run_dir / nm).is_file():
            st = json.loads((run_dir / nm).read_text(encoding="utf-8"))
            break
    return r.returncode, st, r.stderr
