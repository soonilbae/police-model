# SPDX-License-Identifier: Apache-2.0
"""rl(판 7, mix.md §19.4.3) 시험 재료 — **손으로 짓는 작은 합성 입력**(실제 output/·실제 모델을 읽지 않음, 네트워크 없음).

레코드 꼴은 types.toml rl_tasks·preference_jsonl·verifier 의 record 문자열대로(trainset 실산출 표본의 꼴을 눈으로 확인해 맞춤 — 2026-11-18).
정답표: 입력별 레코드 수·거름 표본·외부 쌍 수를 이 파일이 정하므로 시험이 계획을 손으로 다시 셀 수 있다.
설정 보기는 sft_fixture.config_views(저장소 config 의 혼합 소유 부분 트리)에 rl 값만 이 파일 상수로 덮는다.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix.shards import write_sharded

REPO = X.REPO
#: rl 값(설정 보기와 파라미터 양쪽에 같은 값을 넣음 — 배선 흉내)
RL_VALUES: dict[str, Any] = {
    "rl.external_preference.max_share": 0.3,
    "rl.external_preference.thinking_span_in_loss": False,
    "mix.seed": "mix-rl-1",
    "mix.excluded_sources": ["web_x"],
    "rl.mix.max_tasks_per_exposure_key": 30,
}
WIRING = {
    "external_preference_max_share": "rl.external_preference.max_share",
    "thinking_span_in_loss": "rl.external_preference.thinking_span_in_loss",
    "excluded_sources": "mix.excluded_sources",
    "seed": "mix.seed",
    "max_tasks_per_exposure_key": "rl.mix.max_tasks_per_exposure_key",
}
#: 검증기 묶음(trainset verifiers 의 verifiers.json 꼴 — 실산출 d69f9a41842a 를 보고 맞춤)
REFS = {
    "exact-1": "exact_match",
    "mrc-1": "exact_match",
    "set-f1-1": "set_f1",
    "issue-1": "set_f1",
    "format-1": None,
}


def sha_of(ref: str) -> str:
    return hashlib.sha256(f"fixture-verifier:{ref}".encode()).hexdigest()


def config_views(over: dict[str, Any] | None = None) -> dict[str, Any]:
    return S.config_views({**RL_VALUES, **(over or {})})


def wired_params(views: dict[str, Any]) -> dict[str, Any]:
    cfg = {top: views[p] for p, top in S.VIEW_TOPS.items()}
    return {p: S._get(cfg, k) for p, k in WIRING.items()}


def task_record(
    src: str,
    n: int,
    *,
    family: str = "norm",
    form: str = "open",
    chance: float = 0.0,
    ref: str = "exact-1",
    sha: str | None = None,
    rfam: str | None = None,
    doc: str | None = None,
    unit_key: str | None = None,
    qa_id: str | None = None,
    q: str | None = None,
    a: str | None = None,
    rid: str | None = None,
) -> dict[str, Any]:
    """types.toml rl_tasks record 꼴 하나 — 질문·답 글은 결정적(원천·번호로)."""
    doc = doc or f"{src}:{n % 20:04d}"
    q = q or f"[{src}:{n:03d}] 다음 글을 읽고 질문에 답하십시오. 순찰 근거는 무엇인가?"
    a = a or f"답 {n}: 경찰관직무집행법 제{n % 9 + 1}조"
    return {
        "id": rid or f"task:{src}:{n:04d}",
        "task_name": f"fixture_{family}",
        "messages": [{"role": "user", "content": q}],
        "meta": {
            "source": src,
            "source_doc_id": doc,
            "unit_key": unit_key,
            "group_id": f"group:{doc}",
            "split": "train",
            "rule_version": "fixture-1",
            "qa": {"question": q, "answer": a},
            "task": {"family": family, "form": form, "share_tags": [], "chance": chance},
            "qa_ref": {"qa_id": qa_id, "source": src} if qa_id else None,
            "context": None,
            "exposure_key": f"qa:{qa_id}" if qa_id else f"{doc}#{unit_key or ''}",
            "reward": {
                "verifier_ref": ref,
                "verifier_sha256": sha or sha_of(ref),
                "family": rfam or REFS[ref],
                "expected": [a],
                "args": {},
            },
        },
    }


def pair_record(
    src: str,
    n: int,
    kind: str = "answer_preferred",
    *,
    doc: str | None = None,
    qa_id: str | None = None,
    q: str | None = None,
    a: str | None = None,
    rid: str | None = None,
) -> dict[str, Any]:
    """types.toml preference_jsonl record 꼴(규칙 쌍) — 답 있음 쌍은 chosen = 답·rejected = 「답 없음」, 기권 쌍은 반대."""
    doc = doc or f"{src}:{n % 20:04d}"
    q = q or f"[{src}:{n:03d}] 다음 글을 읽고 질문에 답하십시오. 근거는 무엇인가?"
    a = a or f"쌍 답 {n}: 보호조치"
    ans, abst = a, "답 없음"
    chosen, rejected = (ans, abst) if kind == "answer_preferred" else (abst, ans)
    return {
        "id": rid or f"pair:{src}:{n:04d}:{kind[:3]}",
        "task_name": "mrc_unanswerable_pair",
        "prompt": [{"role": "user", "content": q}],
        "chosen": [{"role": "assistant", "content": chosen}],
        "rejected": [{"role": "assistant", "content": rejected}],
        "meta": {
            "source": src,
            "source_doc_id": doc,
            "unit_key": None,
            "group_id": f"group:{doc}",
            "split": "train",
            "rule_version": "fixture-1",
            "pair": {
                "kind": kind,
                "chosen_from": "answer.spans" if kind == "answer_preferred" else "abstain-1",
                "rejected_from": "abstain-1" if kind == "answer_preferred" else "answer.spans",
            },
            "qa": {"question": q, "answer": a},
            "qa_ref": {"qa_id": qa_id, "source": src} if qa_id else None,
            "exposure_key": f"qa:{qa_id}" if qa_id else f"{doc}#",
        },
    }


def ext_pair(n: int, *, think: str | None = None, rid: str | None = None) -> dict[str, Any]:
    """외부 선호 쌍(smoltalk2 tulu 변환분 가상 — 변환기 계약이 없어 최소 칸만: 계보·qa 칸 없음)."""
    ch = f"좋은 답 {n}: 신고 접수 절차를 안내합니다."
    if think is not None:
        ch = think + ch
    return {
        "id": rid or f"ext:tulu:{n:04d}",
        "task_name": "external_preference",
        "prompt": [{"role": "user", "content": f"외부 질문 {n}: 112 신고는 어떻게 하나요?"}],
        "chosen": [{"role": "assistant", "content": ch}],
        "rejected": [{"role": "assistant", "content": f"나쁜 답 {n}: 모릅니다."}],
        "meta": {
            "source": "hf_smoltalk2_tulu",
            "pair": {
                "kind": "answer_preferred",
                "chosen_from": "chosen",
                "rejected_from": "rejected",
            },
            "exposure_key": f"ext:tulu:{n:04d}#",
        },
    }


def make_bundle(out: Path, *, bad_probe: bool = False, drop_ref: str | None = None) -> Path:
    vs = [
        {
            "ref": r,
            "family": f,
            "sha256": sha_of(r),
            "deps": ["norms.py"],
            "answer_format": "답: <값>",
        }
        for r, f in REFS.items()
        if r != drop_ref
    ]
    probes = {
        v["ref"]: {
            "n": 4,
            "by_kind": {
                k: {
                    "n": 1,
                    "pass": 0 if (bad_probe and v["ref"] == "exact-1" and k == "wrong") else 1,
                }
                for k in ("correct", "wrong", "boundary", "adversarial")
            },
        }
        for v in vs
    }
    head = {
        "verify_version": "vf-fixture",
        "tree_digest": "sha256:" + "0" * 64,
        "verifiers": vs,
        "aliases": {"exact_match": ["exact-1", "mrc-1"], "set_f1": ["set-f1-1", "issue-1"]},
        "probes": probes,
    }

    def write(p: Path) -> None:
        (p / "verifiers.json").write_text(
            json.dumps(head, ensure_ascii=False, sort_keys=True) + "\n"
        )

    return CF.commit_art(
        out,
        tool="trainset",
        name="rl-verifiers" + ("-bad" if bad_probe else "") + ("-drop" if drop_ref else ""),
        type_="verifier",
        parents=[],
        write=write,
        params={"fixture": "verifiers", "bad": bad_probe, "drop": drop_ref},
    )


def make_art(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    rows: list[dict[str, Any]],
    parents: list[dict[str, str]],
    params: dict[str, Any] | None = None,
    rights: dict[str, str] | None = None,
) -> Path:
    rows = sorted(rows, key=lambda r: r["id"])
    return CF.commit_art(
        out,
        tool=tool,
        name=name,
        type_=type_,
        parents=parents,
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={"name": name, **(params or {})},
        rights=rights,
    )


def task_rows() -> dict[str, list[dict[str, Any]]]:
    """입력 둘 — tasks[0] 법령(손 셈: 정상 20 + 거름 표본 5), tasks[1] 독해·라벨(정상 18 + 답 없음 3)."""
    law = [task_record("law", n) for n in range(20)]
    law += [
        task_record("web_x", 1),  # 원천 제외 → excluded_source
        task_record(
            "law", 201, doc="law:0001", unit_key="제2조"
        ),  # v0.1 item 단위 → registered_unit_v01
        task_record("law", 202, qa_id="qa-rec-7"),  # v0.1 record 단위 → registered_unit_v01
        task_record("admrul", 203, doc="admrul:0003"),  # v0.1 exclude_doc → exclude_doc_v01
        task_record(
            "law", 77, q="[law:077] 차단될 질문은 무엇인가?", a="차단될 답"
        ),  # 차단목록 v0.1
        task_record(
            "law", 78, q="[law:078] 덧붙는 차단목록과 같은 질문은?", a="같은 답"
        ),  # 덧붙는 차단목록
    ]
    mrc = [
        task_record(
            "aihub_mrc016",
            n,
            family="reading",
            form="span",
            chance=0.05,
            ref="mrc-1",
            qa_id=f"qa-mrc-{n:02d}",
        )
        for n in range(15)
    ]
    mrc += [
        task_record(
            "aihub_mrc016",
            100 + n,
            family="reading",
            form="unanswerable",
            chance=0.05,
            ref="mrc-1",
            qa_id=f"qa-mrc-{100 + n}",
        )
        for n in range(3)
    ]
    lab = [
        task_record("aihub_019", n, family="label", form="set", chance=0.2, ref="set-f1-1")
        for n in range(3)
    ]
    return {"tasks[0]": law, "tasks[1]": mrc + lab}


def pair_rows() -> dict[str, list[dict[str, Any]]]:
    """pairs[0] = 규칙 쌍 — 답 있음 6 + 기권 6(같은 지문 qa id 를 과제와 공유해 노출 열쇠가 겹치게) + 차단 1."""
    rule = [
        pair_record("aihub_mrc016", n, "answer_preferred", qa_id=f"qa-mrc-{n:02d}")
        for n in range(6)
    ]
    rule += [
        pair_record("aihub_mrc016", 20 + n, "abstain_preferred", qa_id=f"qa-mrc-{20 + n}")
        for n in range(6)
    ]
    rule.append(
        pair_record(
            "aihub_mrc016",
            77,
            q="[law:077] 차단될 질문은 무엇인가?",
            a="차단될 답",
            qa_id="qa-mrc-77",
        )
    )
    return {"pairs[0]": rule}


class RlWorld:
    """합성 입력 한 벌 — 입력별 레코드는 task_rows()·pair_rows()·ext_rows 대로."""

    def __init__(
        self,
        root: Path,
        *,
        n_ext: int = 4,
        ext_think: str | None = None,
        add_ids: bool = False,
        bad_probe: bool = False,
        drop_ref: str | None = None,
        task_extra: list[dict[str, Any]] | None = None,
        tasks_rights: dict[str, str] | None = None,
    ) -> None:
        self.root = root
        self.out = root / "out"
        self.out.mkdir(parents=True)
        self.reg0 = CF.make_registry(self.out, [("law", "law:0099")])
        srcs = ["law", "admrul", "aihub_mrc016", "aihub_019", "web_x"]
        docs = [CF.make_doc(s, n) for s in srcs for n in range(20)]
        self.clean = CF.make_clean(self.out, "rl-clean", docs, self.reg0, per_shard=60)
        self.added = [
            S.unit("item", "law", "law:0001", "제2조", "exclude_item"),
            S.unit("record", "law", "qa-rec-7", None, "exclude_item"),
            S.unit("doc", "admrul", "admrul:0003", None, "exclude_doc"),
        ]
        self.reg01 = S.make_registry_v01(self.out, self.reg0, self.added)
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
        self.blocklist = X.make_blocklist(
            self.out,
            self.reg01,
            [{**u} for u in r01 if u["kind"] != "record"],
            items=[("e1", "[law:077] 차단될 질문은 무엇인가?", "차단될 답")],
            name="rl-blocklist-v01",
        )
        self.blocklist_add = X.make_blocklist(
            self.out,
            self.reg01,
            [{**r01[0]}] if add_ids else [],
            items=[("g1", "[law:078] 덧붙는 차단목록과 같은 질문은?", "같은 답")],
            name="rl-blocklist-gen-v01",
        )
        self.bundle = make_bundle(self.out, bad_probe=bad_probe, drop_ref=drop_ref)
        par = [
            {"role": "clean", "content_id": mf.read_manifest(self.clean)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(self.reg0)["content_id"]},
        ]
        refs = [X.ref(self.out, self.clean, "c"), X.ref(self.out, self.reg0, "r")]
        self.task_rows = task_rows()
        if task_extra:
            self.task_rows["tasks[1]"] = [*self.task_rows["tasks[1]"], *task_extra]
        self.tasks = [
            make_art(
                self.out,
                tool="trainset",
                name=f"rl-tasks-{i}",
                type_="rl_tasks",
                rows=self.task_rows[f"tasks[{i}]"],
                parents=[
                    *par,
                    {
                        "role": "verifiers",
                        "content_id": mf.read_manifest(self.bundle)["content_id"],
                    },
                ],
                params={"refs": [*refs, X.ref(self.out, self.bundle, "v")]},
                rights=tasks_rights,
            )
            for i in range(2)
        ]
        self.pair_rows = pair_rows()
        self.pairs = [
            make_art(
                self.out,
                tool="trainset",
                name="rl-pairs-0",
                type_="preference_jsonl",
                rows=self.pair_rows["pairs[0]"],
                parents=par,
                params={"refs": refs},
            )
        ]
        self.ext_rows = [
            ext_pair(n, think="<think>생각</think>" if (ext_think and n == 0) else None)
            for n in range(n_ext)
        ]
        if ext_think == "open":
            self.ext_rows[0] = ext_pair(0, think="<think>닫지 않음 ")
        self.pairs_external = (
            [
                make_art(
                    self.out,
                    tool="trainset",
                    name="rl-pairs-ext",
                    type_="preference_jsonl",
                    rows=self.ext_rows,
                    parents=[],
                )
            ]
            if n_ext
            else []
        )

    def ref(self, d: Path, kind: str = "a") -> dict[str, str]:
        return X.ref(self.out, d, kind)

    def params(
        self, views: dict[str, Any] | None = None, *, external: bool = True, **over: Any
    ) -> dict[str, Any]:
        v = views if views is not None else config_views()
        p = {
            "tasks": [self.ref(d) for d in self.tasks],
            "pairs": [self.ref(d) for d in self.pairs],
            "pairs_external": [self.ref(d) for d in self.pairs_external] if external else [],
            "verifier": self.ref(self.bundle),
            "registry": self.ref(self.reg0),
            "registry_v01": self.ref(self.reg01),
            "blocklist": self.ref(self.blocklist),
            "blocklist_add": [self.ref(self.blocklist_add)],
            **wired_params(v),
            **v,
        }
        p.update(over)
        return p


def run_rl(
    w: RlWorld,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str = "rl",
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
    src: Path | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    """`python -m pmodel_mix rl` 을 하위 프로세스로 — (끝 코드, status(없으면 precheck.json), stderr)."""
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
                "outputs": {"tasks_mixed": f"{name}-tasks", "pairs_mixed": f"{name}-pairs"},
                "stage": "rl_mix",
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
        "rl",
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
