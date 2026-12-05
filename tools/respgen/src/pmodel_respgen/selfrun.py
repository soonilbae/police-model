# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, C901, PLR0912, PLR0915 — 모듈 한 글자 별칭(F·M·K·I·SR·KX), Loaded 를 L 로, 명령 흐름 한 함수(절차를 한눈에)
"""판 3 명령 `selfrw`(docs/tools/respgen.md §22) · `selfgen`(§21 · §22.8) — 덩이 단위 생성(장마다 엔진 하나) → 채택 → 산출 둘 commit.

덩이(§22.4 ④): 고른 기록을 id 순 SRW_CHUNK_V1(256) 기록씩 자른다. 덩이 k 의 생성 결과(엔진 출력·토큰 셈)는
`<output>/_partial/<key hex>/<명령>/chunk_{k:06d}.jsonl.zst` 에 원자적으로 쓰고, 다시 돌리면 다 쓴 덩이는 건너뛴다(v1 16.6 GPU-h 사고).
덩이 안 배치 구성(덩이 안 생성 대상을 id 순으로 batch 개씩)은 엔진 수와 무관하므로 엔진 수(num_engines — cache_ignore)는 출력 글을 바꾸지 않는다.
엔진은 덩이 번호 순으로 일감을 가져가는 일꾼(장마다 하나 — 실제 수 = min(num_engines, 보이는 장 수); 가짜 엔진은 num_engines 그대로).
채택은 모든 덩이가 끝난 뒤 한 줄로(id 순) — 덩이 파일만 읽으므로 엔진 수·재개 여부와 무관하게 같은 산출.
"""

from __future__ import annotations

import copy
import json
import shutil
import threading
import time
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import SELFGEN_CONTRACT_VERSION, SELFRW_CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import _frame as F
from . import consts as K
from . import inputs as I
from . import qathink as QT
from . import rewrite as R
from . import selfrules as SR
from ._vendor import keyindex as KX
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE_SELF, ArtRef, SelfgenParams, SelfrwParams, ServedModel

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
COMMON_MEASURES = (
    "respgen.think_leak",
    "respgen.engine",
    "respgen.sample",
    "respgen.extrapolated_full",
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
)
SRW_MEASURES = (
    "respgen.selfrw.counts",
    "respgen.selfrw.len_tokens",
    "respgen.selfrw.hit_max_share",
    "respgen.selfrw.facts",
    "respgen.selfrw.citation_new_rate",
    "respgen.selfrw.hidden_cite",
    "respgen.selfrw.answer_check",
    *COMMON_MEASURES,
)
#: 모드 rejection(판 4 보강 §26.5)의 산출만 요구하는 이름 — 모드 없는 selfrw 산출(판 4 로 끝난 것 포함)의 단독 재검사 artifact.measures_present 를
#: 바꾸지 않으려고 SRW_MEASURES 에 넣지 않음(새 이름은 모든 산출에 null 로 실리지만 요구는 rejection 만)
SRJ_MEASURES = (*SRW_MEASURES, "respgen.selfrw.rejection")
#: 교사 모드(판 4 보강 2 §28.5 — 학생 입력이 있는 rejection)의 산출만 요구하는 이름(같은 까닭 — 학생 없는 산출의 단독 재검사를 바꾸지 않음)
TCH_MEASURES = (*SRJ_MEASURES, "respgen.selfrw.teacher")
#: 모드 rejection_rewrite(판 4 보강 3 §32.5)의 산출만 요구하는 이름 — 같은 까닭(다른 모드 산출의 단독 재검사 불변). respgen.selfrw.rejection 은
#: 이 모드에서 null(1차 셈은 fill.pass1)이라 SRJ_MEASURES 를 잇지 않음 · 교사 모드면 teacher 도
SRJR_MEASURES = (*SRW_MEASURES, "respgen.selfrw.fill", "respgen.selfrw.rationale")
SRJR_TCH_MEASURES = (*SRJR_MEASURES, "respgen.selfrw.teacher")
#: 판 4 보강 4(§34.5 — srt-1) 교사 생각 켬 갈래 산출만 더 요구하는 이름(같은 까닭 — 생각 끔 산출의 단독 재검사 불변) · rationale 은 mode 와 무관하게 값
THINK_MEASURES = ("respgen.selfrw.think", "respgen.selfrw.rationale")
SG_MEASURES = (
    "respgen.selfgen.counts",
    "respgen.selfgen.len_tokens",
    "respgen.selfgen.len_tokens_original",
    "respgen.selfgen.hit_max_share",
    "respgen.selfgen.truncated_turns",
    "respgen.selfgen.forms",
    *COMMON_MEASURES,
)
SRW = {"command": "selfrw", "records": "selfrw", "report": "srw_report",
       "type_records": "selfrw_jsonl", "type_report": "selfrw_report", "main": "mixed"}  # fmt: skip
SG = {"command": "selfgen", "records": "selfgen", "report": "sg_report",
      "type_records": "general_selfgen_jsonl", "type_report": "selfgen_report", "main": "records"}  # fmt: skip
MAIN_TYPE = {"selfrw": "mixed_training_jsonl", "selfgen": "general_sft_jsonl"}


# ───────────────────────────── 입력 ─────────────────────────────


@dataclass
class SelfLoaded:
    """selfrw·selfgen 의 입력. `records` = 주 입력(selfrw = mixed, selfgen = records) — rewrite 의 검사 함수(근거 찾기·검증기 묶음·환경)를
    같은 이름으로 쓰려고 같은 칸 이름을 씀."""

    p: Any
    command: str
    records: F.Input
    model: F.Input | None  # 판 4 보강 2 — 끝점 교사(파라미터 model 이 등록부 항목)면 None
    verifier: F.Input | None = None
    evidence: list[F.Input] = field(default_factory=list)
    ckpt: dict[str, Any] = field(
        default_factory=dict
    )  # 생성 모델(학생 없는 run = 출발 모델 · 교사 모드 = 지역 교사)의 checkpoint.json
    bundle: dict[str, Any] = field(default_factory=dict)
    student: F.Input | None = None  # 판 4 보강 2 §28.2 — 학생 체크포인트(교사 모드 표지)
    student_ckpt: dict[str, Any] = field(default_factory=dict)

    @property
    def records_is_sample(self) -> bool:
        return M.is_sample_artifact(self.records.manifest, self.records.dir)

    @property
    def think_on(self) -> bool:
        """판 4 보강 4(§34.3 ① — srt-1): selfrw 교사 생각 켬 갈래면 엔진 렌더를 생각 켬 틀 인자로(_make_generator). selfgen·생각 끔은 거짓."""
        return bool(getattr(self.p, "think", False))

    @property
    def engine_max_new(self) -> int | None:
        """생각 켬 갈래의 엔진 출력 상한 = think_max_new(§34.3 ② — max_new_of 가 읽음). 그 밖은 None(지금 상한 그대로)."""
        return int(self.p.think_max_new) if self.think_on else None


def _input(
    out: Path,
    role: str,
    ref: Mapping[str, Any],
    want: str,
    sample: bool,
    *,
    item: str = "inputs.types",
) -> F.Input:
    """타입은 정확히 want(하위 타입 아님 — selfgen 은 inputs.selfgen_source, selfrw 는 inputs.types 이름으로)."""
    d = F.art_dir(out, str(ref["path"]))
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except M.ManifestError:
        m = None
    if m is not None and m.get("type") != want:
        raise F.Fail(
            "input_invalid",
            f"입력 {role}({ref['ref']})의 타입이 {m.get('type')!r} 입니다 — 이 역할은 {want!r} 하나만 받습니다"
            + (
                " — selfgen 은 일반 지시 원천의 general_sft_jsonl 만 받습니다(trainset general)"
                if item == "inputs.selfgen_source"
                else ""
            ),
            item,
        )
    return F.load_input(out, role, ref, expect_type=want, consumer_is_sample=sample)


def load(command: str, p: Any, out: Path) -> tuple[SelfLoaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · inputs.types(·inputs.selfgen_source) — 모든 입력을 한 번에 보고 실패를 모두 모음."""
    found: list[F.Finding] = []
    s = p.limit is not None
    got: dict[str, F.Input] = {}
    main_role = SRW["main"] if command == "selfrw" else SG["main"]
    roles = [
        (
            main_role,
            MAIN_TYPE[command],
            "inputs.types" if command == "selfrw" else "inputs.selfgen_source",
        )
    ]
    if isinstance(
        p.model, ArtRef
    ):  # 끝점 교사(ServedModel)·생성 모델 없음(inputs.generator_one 이 잡음)은 입력이 아님
        roles.append(("model", "checkpoint_hf", "inputs.types"))
    if command == "selfrw":
        roles.append(("verifier", "verifier", "inputs.types"))
        if p.student is not None:
            roles.append(("student", "checkpoint_hf", "inputs.types"))
    for role, want, item in roles:
        try:
            got[role] = _input(out, role, getattr(p, role).model_dump(), want, s, item=item)
        except F.Fail as e:
            found += e.findings
    ev: list[F.Input] = []
    for i, ref in enumerate(getattr(p, "evidence", None) or []):
        try:
            ev.append(_input(out, f"evidence[{i}]", ref.model_dump(), I.EVIDENCE_TYPE, s))
        except F.Fail as e:
            found += e.findings
    if found:
        return None, found
    L = SelfLoaded(p, command, got[main_role], got.get("model"), got.get("verifier"), ev)
    L.student = got.get("student")
    for role, inp in (("model", L.model), ("student", L.student)):
        if inp is None:
            continue
        try:
            ck = F.read_json(inp.dir / "checkpoint.json")
        except (OSError, ValueError) as e:
            found.append(
                F.Finding(
                    "inputs.types",
                    "input_invalid",
                    f"{role} 의 checkpoint.json 을 읽지 못합니다: {e}",
                )
            )
            continue
        if role == "model":
            L.ckpt = ck
        else:
            L.student_ckpt = ck
    if L.verifier is not None:
        try:
            L.bundle = F.read_json(L.verifier.dir / "verifiers.json")
        except (OSError, ValueError) as e:
            found.append(
                F.Finding(
                    "inputs.types",
                    "input_invalid",
                    f"verifier 의 verifiers.json 을 읽지 못합니다: {e}",
                )
            )
    return (None if found else L), found


def read_all(inp: F.Input) -> list[dict[str, Any]]:
    return [r for _k, r in I.iter_records(inp)]


def srw_selected(L: SelfLoaded) -> list[dict[str, Any]]:
    """selfrw 가 다룰 기록 — 표본 실행이면 sha256(rw:<seed>:<id>) 순 앞 limit(입력이 표본이면 전부), id 순."""
    ids = I.selected_ids(L.records, L.p.limit, L.p.seed, L.records_is_sample)
    if ids is None:
        return read_all(L.records)
    return [
        r for _k, r in I.iter_records(L.records) if r["id"] in ids
    ]  # 표본은 고른 기록만 메모리에


def sg_selected(L: SelfLoaded) -> tuple[list[dict[str, Any]], int]:
    """selfgen 이 다룰 기록 — sg-take-1 앞 take(K) 개 → 표본이면 그 안 sha 순 앞 limit → id 순. (기록, 입력 기록 수)."""
    rows = read_all(L.records)
    p = L.p
    order = sorted(rows, key=lambda r: SR.take_key(p.seed, r["id"]))
    take = order[: int(p.take)] if isinstance(p.take, int) else order
    if p.limit is not None and not L.records_is_sample:
        take = take[: p.limit]
    ids = {r["id"] for r in take}
    return [r for r in rows if r["id"] in ids], len(rows)


def model_identity(name: str | None, entry: Any, L: SelfLoaded) -> dict[str, Any]:
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    match = bool(repo) and entry is not None and entry.repo == repo and entry.revision == rev
    assert L.model is not None
    return {
        "name": name if match else None,
        "repo": repo,
        "revision": rev,
        "content_id": L.model.content_id,
    }


def served_identity(m: ServedModel, info: Mapping[str, Any]) -> dict[str, Any]:
    """끝점 교사의 meta.selfrw.model(§28.3 ⑥) — content_id null · revision 등록부 값(서버 판과 대조하지 못함 → revision_verified false) ·
    served{endpoint_model, max_len}(/v1/models 가 돌려준 값 — url·키·호스트는 적지 않음)."""
    return {
        "name": m.name,
        "repo": m.repo,
        "revision": m.revision,
        "content_id": None,
        "served": {"endpoint_model": info.get("endpoint_model"), "max_len": info.get("max_len")},
        "revision_verified": False,
    }


def student_identity(L: SelfLoaded) -> dict[str, Any]:
    """meta.selfrw.student(§28.3 ⑥) — 학생 체크포인트 산출 이름·content_id."""
    assert L.student is not None
    return {"name": L.student.name, "content_id": L.student.content_id}


def bos_prefix(ckpt: Mapping[str, Any]) -> list[int]:
    """checkpoint.json bos.prefix_ids — 프롬프트 머리에 한 번(Gemma = [BOS], Qwen = []). 기록이 없으면 빈 접두(eval hf.bos_prefix 와 같은 규칙)."""
    b = ckpt.get("bos")
    ids = b.get("prefix_ids") if isinstance(b, Mapping) else None
    return [int(i) for i in ids] if isinstance(ids, list) else []


# ───────────────────────────── 엔진 ─────────────────────────────


def max_new_of(L: SelfLoaded) -> int:
    """엔진 출력 상한 — selfrw = max_new · selfgen = SG_MAX_NEW_V1. 판 5 qanswer(R-qg3)는 L.engine_max_new(생각 켬 — think_max_new)를 줌."""
    over = getattr(L, "engine_max_new", None)
    if over is not None:
        return int(over)
    return int(L.p.max_new) if L.command == "selfrw" else K.SG_MAX_NEW_V1


def engine_slots(L: SelfLoaded) -> list[str | None]:
    """엔진 자리 — 장마다 하나. 가짜 = num_engines 개(장 없음). 실엔진 = min(num_engines, 보이는 장 수)(하나면 장 지정 없이 — 부모 환경 그대로).
    끝점 교사(판 4 보강 2) = 자리 하나(동시 요청은 덩이 안에서 min(batch, 끝점 max_concurrency))."""
    p = L.p
    if p.engine == "openai_http":
        return [None]
    if p.engine == "fake":
        return [None] * p.num_engines
    from . import checks as C  # noqa: PLC0415 — 순환 import 피함

    gpus = (C.GPU_INFO or C.gpu_info)()
    n = max(1, min(p.num_engines, len(gpus)))
    if n == 1:
        return [None]
    return [str(g["index"]) for g in gpus[:n]]


def fake_student_knob() -> bool:
    """시험 손잡이 PMODEL_RESPGEN_FAKE_STUDENT=1 — 실엔진 교사 run 의 학생 토크나이저를 가짜로(engines/fake.py 머리말)."""
    import os  # noqa: PLC0415

    from .engines.fake import FAKE_STUDENT_ENV  # noqa: PLC0415

    return os.environ.get(FAKE_STUDENT_ENV) == "1"


def make_student(L: SelfLoaded) -> Any:
    """교사 모드의 학생 토크나이저(§28.2) — 가짜 엔진·손잡이면 FakeStudent, 아니면 학생 체크포인트의 토크나이저 작업 프로세스(GPU 없음)."""
    assert L.student is not None
    if L.p.engine == "fake" or fake_student_knob():
        from .engines.fake import FakeStudent  # noqa: PLC0415

        return FakeStudent()
    from .engines import vllm as EV  # noqa: PLC0415

    mode = EV.network_mode()
    if mode is None:  # pragma: no cover — 시작 전 검사 env.engine_offline 이 먼저 막음
        raise F.Fail(
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
            "env.engine_offline",
        )
    return EV.StudentTokenizer(
        model_dir=L.student.dir / "model",
        tokenizer_dir=L.student.dir / "tokenizer",
        declaration=L.student_ckpt.get("declaration") or {},
        bos_prefix=bos_prefix(L.student_ckpt),
        mode=mode,
    )


class TeacherPair:
    """지역 교사(§28.1 (가)) — 렌더·생성·문맥 상한은 교사 엔진, 토큰 셈(len_tokens)·학습 렌더 길이(seq_over)는 학생 토크나이저(§28.3 ④)."""

    def __init__(self, gen: Any, student: Any) -> None:
        self.gen, self.student = gen, student
        self.name = gen.name

    def info(self) -> dict[str, Any]:
        return {**self.gen.info(), "student_tokenizer": self.student.version()}

    def render_ids(self, conversations: Any) -> list[list[int]]:
        return self.gen.render_ids(conversations)  # type: ignore[no-any-return]

    def max_model_len(self) -> int:
        return int(self.gen.max_model_len())

    def generate_ids(self, items: Any) -> Any:
        return self.gen.generate_ids(items)

    def generate_ids_n(self, items: Any, n: int, temperature: float) -> Any:
        return self.gen.generate_ids_n(items, n, temperature)

    def count_many(self, texts: Any) -> list[int]:
        return self.student.count_many(texts)  # type: ignore[no-any-return]

    def chat_lens(self, conversations: Any) -> list[int]:
        return self.student.chat_lens(conversations)  # type: ignore[no-any-return]

    def close(self) -> None:
        try:
            self.gen.close()
        finally:
            self.student.close()


class ServedTeacher:
    """끝점 교사(§28.1 (나)) — 우리 끝점의 채팅 API(served.Client). 요청 꼴 §28.3 ② · 토큰 셈은 학생 토크나이저."""

    served = True
    name = "openai_http"

    def __init__(self, L: SelfLoaded) -> None:
        from . import served as SV  # noqa: PLC0415

        self.SV = SV
        p = L.p
        assert isinstance(p.model, ServedModel)
        self.p, self.entry = p, p.model
        from . import served_auth as SA  # noqa: PLC0415

        try:
            self.ep = SA.endpoint_from_env("selfrw")  # gcp 끝점 표는 끝점 교사가 받지 않음(§35.34 ③ — endpoint_not_declared)
            self.client = SA.client(self.ep)
            models = self.client.models()
        except SV.ServedError as e:
            raise F.Fail(e.error, e.message, e.item) from e
        row = next(
            (
                r
                for r in models.get("data") or []
                if isinstance(r, Mapping) and r.get("id") == self.ep.model
            ),
            {},
        )
        self.max_len = row.get("max_model_len", self.ep.max_len)
        self.student = make_student(L)

    def info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.SV.CLIENT_VERSION,
            "batch": self.p.batch,
            "max_new_tokens": int(self.p.max_new),
            "batch_invariant": None,
            "endpoint_model": self.ep.model,
            "max_len": self.max_len,
            "student_tokenizer": self.student.version(),
        }

    def generate_messages(
        self, items: Sequence[tuple[str, str]], k: int, temperature: float | None
    ) -> list[dict[str, Any]]:
        """문항마다 {samples[{raw, think, n_tokens, truncated}], prompt_tokens, http{tries, latency_ms}} — 문맥 초과(HTTP 400)는 {skipped: prompt_too_long, http}."""
        SV, p = self.SV, self.p
        bodies = [
            SV.chat_body(self.ep.model, [{"role": "user", "content": prompt}], max_tokens=int(p.max_new), seed=p.seed, n=k,
                         temperature=0.0 if k == 1 else float(temperature or 0.0),
                         chat_template_kwargs=self.entry.chat_template_kwargs, request_fields=self.entry.request_fields)
            for _rid, prompt in items
        ]  # fmt: skip
        try:
            got = self.client.chat_many(bodies, workers=p.batch)
        except SV.ServedError as e:
            raise F.Fail(e.error, e.message, e.item) from e
        out: list[dict[str, Any]] = []
        for r in got:
            if isinstance(r, SV.PromptTooLongError):  # 보낸 요청이므로 전송 셈은 남김
                out.append(
                    {
                        "skipped": "prompt_too_long",
                        "http": {"tries": r.tries, "latency_ms": r.latency_ms},
                    }
                )
                continue
            usage = r.raw.get("usage") or {}
            cs = SV.choices(r.raw)
            if len(cs) != k:
                raise F.Fail(
                    "endpoint_unavailable",
                    f"끝점이 선택지 {len(cs)} 개를 돌려줬습니다(요청 n = {k})",
                    "endpoint.transport",
                )
            out.append({
                "samples": [{"raw": c.text, "think": None if c.think is None else [c.think],
                             "n_tokens": usage.get("completion_tokens") if k == 1 else None, "truncated": c.truncated} for c in cs],
                "prompt_tokens": usage.get("prompt_tokens"),
                "http": {"tries": r.tries, "latency_ms": r.latency_ms},
            })  # fmt: skip
        return out

    def count_many(self, texts: Any) -> list[int]:
        return self.student.count_many(texts)  # type: ignore[no-any-return]

    def chat_lens(self, conversations: Any) -> list[int]:
        return self.student.chat_lens(conversations)  # type: ignore[no-any-return]

    def close(self) -> None:
        self.student.close()


def make_engine(L: SelfLoaded, device: str | None) -> Any:
    p = L.p
    if getattr(p, "served", False):
        return ServedTeacher(L)
    gen = _make_generator(L, device)
    return TeacherPair(gen, make_student(L)) if getattr(p, "teacher", False) else gen


def _make_generator(L: SelfLoaded, device: str | None) -> Any:
    p = L.p
    if p.engine == "fake":
        from .engines.fake import FakeEngine  # noqa: PLC0415

        return FakeEngine(
            batch=p.batch,
            seed=p.seed,
            max_new=max_new_of(L),
            max_model_len=getattr(p, "engine_max_model_len", None),
        )
    from .engines import vllm as EV  # noqa: PLC0415

    mode = EV.network_mode()
    if mode is None:  # pragma: no cover — 시작 전 검사 env.engine_offline 이 먼저 막음
        raise F.Fail(
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
            "env.engine_offline",
        )
    assert L.model is not None
    # 판 5 qanswer(R-qg3 — srt-1 ①): L.think_on 이면 선언의 끄는 틀 인자를 참으로(생각 켬). 다른 명령은 칸이 없어 init 요청 글 그대로
    think = {"think_on": True} if getattr(L, "think_on", False) else {}
    return EV.VllmEngine(
        model_dir=L.model.dir / "model",
        tokenizer_dir=L.model.dir / "tokenizer",
        declaration=L.ckpt.get("declaration") or {},
        batch=p.batch,
        seed=p.seed,
        mode=mode,
        ids_mode={"max_new": max_new_of(L), "bos_prefix": bos_prefix(L.ckpt)},
        cuda_device=device,
        # RG-ctx — None 이면 init 요청에 칸 없음(모델 config 값)
        max_model_len=getattr(p, "engine_max_model_len", None),
        **think,
    )


def engine_info_no_start(L: SelfLoaded) -> dict[str, Any]:
    v = I.engine_versions(L.p)
    eng = L.p.engine
    d = {
        "name": eng,
        "version": v.get("fake")
        if eng == "fake"
        else v.get("openai_http")
        if eng == "openai_http"
        else v.get("vllm"),
        "batch": L.p.batch,
        "max_new_tokens": max_new_of(L),
        "batch_invariant": True if eng == "fake" else None,
    }
    if getattr(
        L.p, "served", False
    ):  # 엔진을 띄우지 않았을 때(부분 산출의 engine.json 이 없음) — 끝점 표 env 의 값
        from . import served as SV  # noqa: PLC0415
        from . import served_auth as SA  # noqa: PLC0415

        try:
            ep = SA.endpoint_from_env("selfrw")
            d.update(endpoint_model=ep.model, max_len=ep.max_len)
        except SV.ServedError:
            d.update(endpoint_model=None, max_len=None)
    if getattr(L.p, "teacher", False):
        d["student_tokenizer"] = v.get("student") or f"transformers-{v.get('transformers')}"
    return d


def _read_chunk(path: Path, ids: list[str]) -> list[dict[str, Any]] | None:
    if not path.is_file():
        return None
    try:
        got = [json.loads(x) for _, x in F.read_lines(path)]
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    return got if [x.get("id") for x in got] == ids else None


def run_chunks(
    L: SelfLoaded,
    chunks: list[list[dict[str, Any]]],
    partial: Path,
    work: Callable[[Any, list[dict[str, Any]]], list[dict[str, Any]]],
    engine_seconds: list[float] | None = None,
    tap: Callable[[str, list[dict[str, Any]] | None], None] | None = None,
) -> tuple[list[list[dict[str, Any]]], list[str], int, float | None]:
    """덩이 생성 — 다 쓴 덩이는 부분 산출에서 읽고, 남은 덩이를 엔진 일꾼들이 덩이 번호 순으로 가져가 처리. → (덩이별 줄, 이어 받은 덩이 이름, 띄운 엔진 수).
    engine_seconds 를 주면 엔진마다 「뜬 뒤 닫힐 때까지」 초를 더함(엔진별 GPU 초 합 — 판 5 qanswer · §35.21).
    tap 을 주면 덩이 사건(resumed·dispatch·returned·recorded)을 알림(판 5 실행 기록 비용 줄 rg-runcost-1 — 산출에는 영향 없음)."""
    paths = [partial / f"chunk_{k:06d}.jsonl.zst" for k in range(len(chunks))]
    done: list[list[dict[str, Any]] | None] = []
    resumed: list[str] = []
    for k, ch in enumerate(chunks):
        got = _read_chunk(paths[k], [it["id"] for it in ch])
        done.append(got)
        if got is not None:
            resumed.append(paths[k].name)
            if tap is not None:
                tap("resumed", got)
    pending = [k for k, d in enumerate(done) if d is None]
    started = 0
    ready: list[
        float
    ] = []  # 처음 엔진이 뜬 시각(monotonic) — 표본 외삽의 고정 몫(엔진 기동은 기록 수와 무관)
    if pending:
        slots = engine_slots(L)[: len(pending)]
        started = len(slots)
        lock = threading.Lock()
        queue = list(pending)
        errors: list[BaseException] = []

        def worker(device: str | None) -> None:
            e = None
            t_up: float | None = None
            try:
                while True:
                    with lock:
                        if errors or not queue:
                            return
                        k = queue.pop(0)
                    if e is None:
                        e = make_engine(L, device)
                        t_up = time.monotonic()
                        with lock:
                            ready.append(t_up)
                        info = {**e.info(), "num_engines": started}
                        with lock:
                            ej = partial / "engine.json"
                            if not ej.is_file():
                                F.write_json(ej.with_name("engine.json.tmp"), info)
                                ej.with_name("engine.json.tmp").replace(ej)
                    if tap is not None:
                        tap("dispatch", None)
                    rows = work(e, chunks[k])
                    if tap is not None:
                        tap("returned", rows)
                    F.write_jsonl_zst(paths[k], rows)  # 원자적(임시 파일 → 이름 바꾸기)
                    if tap is not None:
                        tap("recorded", None)
                    with lock:
                        done[k] = rows
            except BaseException as x:  # noqa: BLE001 — 일꾼의 실패를 부르는 쪽으로 넘김(다른 일꾼은 다음 덩이를 가져가지 않음)
                with lock:
                    errors.append(x)
            finally:
                if e is not None:
                    e.close()
                if t_up is not None and engine_seconds is not None:
                    with lock:
                        engine_seconds.append(time.monotonic() - t_up)

        if len(slots) == 1:
            worker(slots[0])
        else:
            ts = [
                threading.Thread(target=worker, args=(d,), name=f"engine-{i}")
                for i, d in enumerate(slots)
            ]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
        if errors:
            raise errors[0]
    assert all(d is not None for d in done)
    return [d for d in done if d is not None], resumed, started, (min(ready) if ready else None)


def chunked(rows: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    return [rows[i : i + K.SRW_CHUNK_V1] for i in range(0, len(rows), K.SRW_CHUNK_V1)]


def partition_keys(keys: Iterable[str], n: int) -> dict[str, int]:
    """§35.21 덩이 균등 묶음(〔D2-1134 · D2-1136〕 — 판 5 qgen·qanswer): 열쇠(청크 id — qanswer 는 문항의 원 청크)를 코드포인트 순으로 세워
    `n`(= 파라미터 num_engines — 실행 열쇠 안)개 묶음에 **연속 균등 분할**(앞 묶음부터 하나씩 더 — 크기 차 ≤ 1). 열쇠가 n 보다 적으면 열쇠마다 한 묶음.
    → 열쇠 → 묶음 번호. 실제로 뜬 엔진 수(보이는 장 수)와 무관하게 파라미터로만 정해지므로 같은 파라미터면 같은 덩이 구성."""
    ks = sorted(set(keys))
    m = max(1, min(int(n), len(ks))) if ks else 1
    q, r = divmod(len(ks), m)
    out: dict[str, int] = {}
    i = 0
    for g in range(m):
        size = q + (1 if g < r else 0)
        for k in ks[i : i + size]:
            out[k] = g
        i += size
    return out


def grouped(
    rows: Sequence[Any], key: Callable[[Any], str], part: Mapping[str, int]
) -> list[list[Any]]:
    """덩이 나눔(§35.21): 묶음 번호 순 · 묶음 안 = 열쇠(청크 id) 순, 같은 열쇠 안은 들어온 순서 그대로 · 한 묶음의 줄이 SRW_CHUNK_V1(256)을
    넘으면 그 묶음 안에서 그 수씩 더 자름 · 줄이 없는 묶음은 덩이를 만들지 않음. 덩이 안 요청은 일꾼이 batch 개씩 배치로 처리."""
    by: dict[int, dict[str, list[Any]]] = {}
    for r in rows:
        k = key(r)
        if k not in part:
            raise KeyError(f"덩이 열쇠 {k!r} 가 묶음 표에 없음(입력 청크 밖)")
        by.setdefault(part[k], {}).setdefault(k, []).append(r)
    out: list[list[Any]] = []
    for g in sorted(by):
        flat = [r for k in sorted(by[g]) for r in by[g][k]]
        out += [flat[i : i + K.SRW_CHUNK_V1] for i in range(0, len(flat), K.SRW_CHUNK_V1)]
    return out


# ───────────────────────────── 정체·commit ─────────────────────────────


def body_for(
    command: str, role: str, p: Any, parents_in_run: Mapping[str, str] | None = None
) -> dict[str, Any]:
    params = p.model_dump(mode="json")
    if params.get("evidence", "x") is None:
        params.pop("evidence")
    # 판 4 보강 §26.2 — mode 의 기본값(rewrite)·null 은 본문에서 빠짐(모드 없는 run 의 열쇠·바이트 불변)
    if params.get("mode", "x") in (None, "rewrite"):
        params.pop("mode")
    elif params.get("mode") == "rejection" and params.get("facts_keep_min", "x") is None:
        params.pop(
            "facts_keep_min"
        )  # §26.2 — rejection 은 facts_keep_min 을 받지 않음(본문에도 칸 없음)
    # 판 4 보강 2 §28.2 — student·sample_temperature 의 null, samples 의 null·1 은 본문에서 빠짐(학생 없는 run·k = 1 run 의 열쇠·바이트 불변)
    for k in ("student", "sample_temperature"):
        if params.get(k, "x") is None:
            params.pop(k)
    if params.get("samples", "x") in (None, 1):
        params.pop("samples")
    # RG-ctx(D2-0960) — 엔진 문맥 상한의 null 은 본문에서 빠짐(selfrw·selfgen — 상한을 주지 않은 run 의 열쇠·바이트 불변)
    if params.get("engine_max_model_len", "x") is None:
        params.pop("engine_max_model_len")
    # 판 4 보강 4 §34.8 — 교사 생각 켬 두 칸의 null 은 본문에서 빠짐(생각 끔 run 의 열쇠·바이트 불변)
    for k in (
        "teacher_thinking",
        "think_max_new",
        "think_rule",
    ):  # §34.13 ⑧ — think_rule 의 null 도(srt-1 run 바이트 불변)
        if params.get(k, "x") is None:
            params.pop(k)
    b = F.resolved_body(role=role, command=command, params=params, cache_ignore=CACHE_IGNORE_SELF)
    b["parents_in_run"] = dict(parents_in_run or {})
    return b


def derivation_key(body: Mapping[str, Any], parents: list[dict[str, str]], p: Any) -> str:
    return M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=p.engine,
        engine_versions=I.engine_versions(p),
        contract_version=F.CONTRACT_VERSION,  # 명령별 고정 판(selfgen = 3 — run_selfgen) · selfrw = 지금 판
        source_digest=M.tree_digest([F.SRC_DIR], F.ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=p.seed,
    )


def _commit(
    out: Path, w: Any, command: str, type_: str, name: str, body: dict[str, Any], parents: list[dict[str, str]], key: str,
    L: SelfLoaded, measures: Mapping[str, Any], argv: list[str], bundle: Mapping[str, Any], raw: Mapping[str, Any],
    postcheck: Callable[[Path], list[F.Finding]], resumed_from: str | None, logs: Mapping[str, Any],
) -> Path:  # fmt: skip
    """rewrite 의 _commit 과 같은 순서(내용 → resolved_config → measures → postcheck → run_context → manifest) — 계약 판 3."""
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, dict(measures))
    found = postcheck(w.path)
    if found:
        raise F.Fail(
            "postcheck_failed",
            "; ".join(f"{x.item}: {x.message}" for x in found[:8]),
            findings=found,
        )
    recipe = bundle.get("recipe")
    recipe = recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
    origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=recipe,
        origin=origin,
        paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: raw[k] for k in CACHE_IGNORE_SELF if k in raw} or None,
    )
    F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(MEASURES_MEANING))
    for fname, doc in logs.items():
        F.write_json(w.path / M.LOGS_DIR / fname, doc)
    final = w.commit(
        {
            "contract_version": F.CONTRACT_VERSION,
            "resumed_from": resumed_from,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": L.p.engine,
                "engine_versions": I.engine_versions(L.p),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": F.rights_min([L.records.manifest]),
            "measures": M.MEASURES_NAME,
        }
    )
    KX.record(out, key, final)
    return final


def pctl(xs: Sequence[int | float]) -> dict[str, Any]:
    """{p50, p90, p99, max} — 없으면 넷 다 null(재지 않음 ≠ 0)."""
    if not xs:
        return {"p50": None, "p90": None, "p99": None, "max": None}
    s = sorted(xs)

    def at(q: float) -> Any:
        return s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))]

    return {"p50": s[(len(s) - 1) // 2], "p90": at(0.9), "p99": at(0.99), "max": s[-1]}


def _names(
    bundle: Mapping[str, Any], names: Mapping[str, str], default_rec: str, default_rep: str
) -> tuple[str, str]:
    o = bundle.get("outputs") or {}
    return str(o.get(names["records"]) or default_rec), str(o.get(names["report"]) or default_rep)


def _sample(L: SelfLoaded, units_in: int, taken: int) -> dict[str, Any] | None:
    return (
        {"limit": L.p.limit, "units_in": units_in, "units_taken": taken}
        if L.p.limit is not None
        else None
    )


# ═════════════════════════════ selfrw ═════════════════════════════


def srw_items(L: SelfLoaded, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """덩이 일감 — {id, rec, kind(None = multi_turn), prompt(None = 생성하지 않음)}. 근거(조 글)는 답 줄 기록만 찾음.
    모드 rejection(§26.3): 답 줄 기록만 prompt = 사용자 턴 그대로(srj-prompt-1) · 자유 글은 prompt None(not_answer_record) · 근거를 찾지 않음."""
    items: list[dict[str, Any]] = []
    kinds = {r["id"]: SR.split_kind(r) for r in rows}
    if L.p.rejection:
        for r in rows:
            kind = kinds[r["id"]]
            prompt = SR.prompt_rejection(SR.turns(r)[0]) if kind == "answer_line" else None  # type: ignore[index]
            items.append({"id": r["id"], "rec": r, "kind": kind, "prompt": prompt})
        return items
    need: dict[str, set[str]] = {}
    for r in rows:
        if (
            kinds[r["id"]] == "answer_line"
            and R.spec_of(r) is not None
            and R.evidence_kind(r) == "lookup"
        ):
            doc, uk = R.lookup_key(r)
            need.setdefault(doc, set()).add(uk)
    texts = I.article_texts(L, need) if need else {}  # type: ignore[arg-type] — 같은 칸(records·evidence)을 가진 SelfLoaded
    for r in rows:
        kind = kinds[r["id"]]
        prompt = None
        if kind is not None:
            user, asst = SR.turns(r) or ("", "")
            if kind == "answer_line":
                ev = SR.evidence_for(r, texts.get(R.lookup_key(r)))
                prompt = SR.prompt_answer(user, SR.answer_ref(asst), ev, R.evidence_kind(r))
            else:
                prompt = SR.prompt_free(user, asst)
        items.append({"id": r["id"], "rec": r, "kind": kind, "prompt": prompt})
    return items


def _gen_row(o: Any) -> dict[str, Any]:
    d = {
        "raw": o.text,
        "think": None if o.think is None else list(o.think),
        "n_tokens": o.n_tokens,
        "truncated": o.truncated,
    }
    if getattr(
        o, "think_unclosed", False
    ):  # 판 4 보강 4(R-srt) — 닫히지 않은 생각 칸이 있을 때만 칸(다른 줄 꼴 그대로)
        d["think_unclosed"] = True
    return d


def samples_of(x: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """덩이 줄의 생성 결과 — k = 1 은 줄 자신(판 4 꼴 그대로), k > 1(srj-2)·끝점 교사는 samples 목록(표본 번호 순)."""
    s = x.get("samples")
    return list(s) if isinstance(s, list) else [x]


def srw_work(L: SelfLoaded) -> Callable[[Any, list[dict[str, Any]]], list[dict[str, Any]]]:
    p = L.p
    k = int(getattr(p, "k", 1))

    def work(e: Any, chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = {it["id"]: {"id": it["id"]} for it in chunk}
        gen = [
            it for it in chunk if it["prompt"] is not None
        ]  # rewrite = multi_turn 밖 전부 · rejection = 답 줄 기록만
        if p.think:  # 판 4 보강 4 §34.5 — rationale(rsn-1)은 mode 와 무관하게 값: 원 응답의 풀이 글 토큰(다턴 밖 전부 — 자유 글 포함)
            tgt = [it for it in chunk if it["kind"] is not None]
            if tgt:
                rl = e.count_many(
                    [SR.rationale_text(SR.turns(it["rec"])[1], it["kind"]) for it in tgt]
                )  # type: ignore[index]
                for it, q in zip(tgt, rl, strict=True):
                    rows[it["id"]]["rsn_orig"] = int(q)
        if gen:
            ol = e.count_many([SR.turns(it["rec"])[1] for it in gen])  # type: ignore[index]  # 교사 모드 = 학생 토크나이저
            for it, n in zip(gen, ol, strict=True):
                rows[it["id"]]["orig_len"] = int(n)
            fit: list[dict[str, Any]] = []
            if getattr(
                e, "served", False
            ):  # 끝점 교사(§28.3 ②) — 문맥 초과는 끝점이 HTTP 400 으로 알림
                for a in range(0, len(gen), K.SRW_CHUNK_V1):
                    part = gen[a : a + K.SRW_CHUNK_V1]
                    outs = e.generate_messages(
                        [(it["id"], it["prompt"]) for it in part], k, p.sample_temperature
                    )
                    for it, o in zip(part, outs, strict=True):
                        rows[it["id"]].update(o)
                        if "skipped" not in o:
                            fit.append(it)
            else:
                ids = e.render_ids([[{"role": "user", "content": it["prompt"]}] for it in gen])
                limit = (
                    e.max_model_len() - p.gen_max_new
                )  # rw-ctx-1 과 같은 셈(교사 모드 = 교사 문맥 · 생각 켬 = think_max_new §34.2)
                ready: list[tuple[dict[str, Any], list[int]]] = []
                for it, x in zip(gen, ids, strict=True):
                    rows[it["id"]]["prompt_tokens"] = len(x)
                    if len(x) > limit:
                        rows[it["id"]]["skipped"] = "prompt_too_long"
                    else:
                        ready.append((it, x))
                for a in range(0, len(ready), p.batch):
                    part = ready[a : a + p.batch]
                    if k == 1:
                        outs = e.generate_ids([(it["id"], x) for it, x in part])
                        for (it, _x), o in zip(part, outs, strict=True):
                            rows[it["id"]].update(_gen_row(o))
                    else:  # srj-2 — 문항마다 k 개(표본 번호 순)
                        outs_n = e.generate_ids_n(
                            [(it["id"], x) for it, x in part], k, float(p.sample_temperature)
                        )
                        for (it, _x), os_ in zip(part, outs_n, strict=True):
                            rows[it["id"]]["samples"] = [_gen_row(o) for o in os_]
                fit = [it for it, _x in ready]
            if p.think:  # 판 4 보강 4 — srt-1 학생 토큰 셈(채택 판정은 종합 단계에서 think_verdict)
                think_score(e, p, [(it, rows[it["id"]], 1) for it in fit])
                fit = []
            cand: list[tuple[dict[str, Any], dict[str, Any], str]] = []
            for it in fit:
                for sx in samples_of(rows[it["id"]]):
                    v = srw_verdict(p, it, sx)
                    if v.ok and v.text is not None:
                        cand.append((it, sx, v.text))  # type: ignore[arg-type]
            if cand:
                nl = e.count_many([t for _it, _sx, t in cand])
                tl = e.chat_lens([[{"role": "user", "content": SR.turns(it["rec"])[0]}, {"role": "assistant", "content": t}]  # type: ignore[index]
                                  for it, _sx, t in cand])  # fmt: skip
                for (_it, sx, _t), n, m in zip(cand, nl, tl, strict=True):
                    sx.update(new_len=int(n), train_tokens=int(m))
        return [rows[it["id"]] for it in chunk]

    return work


def srw_verdict(
    p: SelfrwParams, it: Mapping[str, Any], x: Mapping[str, Any], *, seq: bool = False
) -> SR.SrwVerdict:
    """모드별 채택 — rewrite = SR.accept(§22.4 ⑤ · §24.3) · rejection = SR.accept_rejection(§26.3 ⑤). seq = seq_over 까지 봄(train_tokens 가 있을 때)."""
    if p.think:  # 판 4 보강 4 §34.3 — srt-1(seq_over 까지 언제나 — 셈은 think_score 가 실음)
        return think_verdict(p, it, x, 1)
    extra: dict[str, Any] = (
        {"train_tokens": x.get("train_tokens"), "seq_len": int(p.seq_len)} if seq else {}  # type: ignore[arg-type]
    )
    if p.rejection:
        return SR.accept_rejection(
            it["rec"], x["raw"], x.get("think"), truncated=bool(x["truncated"]), **extra
        )
    return SR.accept(it["rec"], it["kind"], x["raw"], x.get("think"), truncated=bool(x["truncated"]),
                     facts_keep_min=float(p.facts_keep_min), **extra)  # type: ignore[arg-type]  # fmt: skip


def srw_record(
    r: Mapping[str, Any],
    new: str,
    kind: str,
    *,
    model: Mapping[str, Any],
    engine: Mapping[str, Any],
    p: SelfrwParams,
    student: Mapping[str, Any] | None = None,
    sample_index: int | None = None,
    route: str | None = None,
    think: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    out = copy.deepcopy(dict(r))
    out["messages"] = [copy.deepcopy(r["messages"][0]), {"role": "assistant", "content": new}]
    task = out["meta"].get("task")
    if isinstance(task, dict) and task.get("evidence_span") is not None:
        task["evidence_span"] = None
    rej = p.rejection  # 판 4 보강 §26.3 ⑥ — 새 meta 칸 없음(모드는 rule_ref 가 품음)
    k = p.k
    gen: dict[str, Any] = {"temperature": 0, "seed": p.seed, "max_new": int(p.max_new)}
    if k > 1:  # 판 4 보강 2 §28.3 ⑤ — srj-2: 표집 온도·표집 수·채택 번호(k = 1 이면 칸 없음)
        gen = {
            "temperature": p.sample_temperature,
            "seed": p.seed,
            "max_new": int(p.max_new),
            "samples": k,
            "sample_index": sample_index,
        }
    out["meta"]["selfrw"] = {
        "applied": True,
        "model": dict(model),
        "rule_ref": (K.SRJ2_RULE_ID if k > 1 else K.SRJ_RULE_ID) if rej else K.SRW_RULE_ID,
        "prompt_ref": K.SRJ_PROMPT_ID if rej else K.SRW_PROMPT_ID,
        "facts_ref": None if rej else K.SRW_FACTS_ID,
        "kind": kind,
        "gen": gen,
        "original_sha256": SR.sha(str(r["messages"][1]["content"])),
        "engine": dict(engine),
    }
    if student is not None:  # 판 4 보강 2 §28.3 ⑥ — 교사 모드에서만(학생 없는 기록 바이트 불변)
        out["meta"]["selfrw"]["student"] = dict(student)
    if (
        route is not None
    ):  # 판 4 보강 3 §32.3 ⑤ — rejection_rewrite 에서만(다른 모드 기록 바이트 불변): 규칙 srjr-1 · 경로별 prompt_ref·facts_ref
        sr = out["meta"]["selfrw"]
        sr["rule_ref"] = K.SRJR_RULE_ID
        sr["prompt_ref"], sr["facts_ref"], _kind = K.SRJR_ROUTE_REFS[route]
        sr["route"] = route
    if think is not None:  # 판 4 보강 4 §34.3 ⑦ — 생각 켬 갈래에서만(다른 기록 바이트 불변)
        out["meta"]["selfrw"]["think"] = dict(think)
        out["meta"]["selfrw"]["gen"]["max_new_think"] = int(p.think_max_new)  # type: ignore[arg-type]
    return out


def srw_kept(
    r: Mapping[str, Any], reason: str, *, first_reason: str | None = None
) -> dict[str, Any]:
    """원 응답 유지 기록 — {applied: false, reason}(+ rejection_rewrite 의 답 줄 기록만 first_reason = 1차에서 처음 걸린 사유 §32.3 ⑤)."""
    out = copy.deepcopy(dict(r))
    out["meta"]["selfrw"] = {"applied": False, "reason": reason}
    if first_reason is not None:
        out["meta"]["selfrw"]["first_reason"] = first_reason
    return out


def _srw_counts(reasons: Sequence[str] = K.SRW_DROP_REASONS) -> dict[str, Any]:
    """사유 칸 = 그 모드가 낼 수 있는 사유만(§26.5 — rewrite 는 판 4 열하나 그대로, 0 건도 칸)."""
    return {
        "in": 0,
        "applied": 0,
        "kept_original": dict.fromkeys(reasons, 0),
        "dropped": dict.fromkeys(reasons, 0),
    }


def _rej_cell() -> dict[str, int]:
    return {"targets": 0, "accepted": 0}


# ═════════════════════════════ 교사 생각 켬 srt-1(판 4 보강 4 §34 — qathink 재사용) ═════════════════════════════
# 생성 줄(덩이 파일)에 학생 토큰 셈(a_tokens · resp_tokens · thought_tokens · rsn_tokens · train_tokens)을 싣고(QT.annotate), 채택은 QT.judge
# (34.3 ③ 앞 판정 → 지금 채택 함수 → ④ 옮겨 담기 → ⑤ 이어 판정). 지금 셈 칸 이름(new_len · rsn)은 같은 값을 따로 둠(len_tokens · rationale 셈이 그대로 읽게).
THINK_PASSES = ("pass1", "pass2_answer", "pass2_free")


def think_judge(
    p: SelfrwParams, it: Mapping[str, Any], x: Mapping[str, Any], stage: int
) -> QT.Composed:
    """srt-1 판정 하나 — 꼴 P(숨은 근거 인용)·lang 기준 글은 지금 규칙: 답 줄 기록 = 근거 종류 ≠ turn 일 때 P · 기준 = 원 응답의 풀이,
    자유 글 = P 언제나 · 기준 = 원 응답(기준 글에 글자가 없으면 사용자 턴 — QT.judge)."""
    fk = float(p.facts_keep_min) if it["kind"] == "free" else 1.0  # type: ignore[arg-type]
    return srt_judge(it["rec"], str(it["kind"]), x, stage, max_new=int(p.max_new), seq_len=int(p.seq_len),  # type: ignore[arg-type]
                     facts_keep_min=fk, rule=p.srt_rule)  # fmt: skip


def think_refs(rec: Mapping[str, Any], kind: str) -> tuple[str, bool]:
    """(lang 기준 글, 꼴 P 를 볼지) — 지금 규칙: 답 줄 기록 = 원 응답의 풀이 · 근거 종류 ≠ turn · 자유 글 = 원 응답 · 언제나."""
    _user, asst = SR.turns(rec)  # type: ignore[misc]
    if kind == "answer_line":
        return SR.answer_ref(asst).reference, R.evidence_kind(rec) != "turn"
    return asst, True


def srt_judge(
    rec: Mapping[str, Any], kind: str, x: Mapping[str, Any], stage: int, *, max_new: int, seq_len: int, facts_keep_min: float,
    rule: str = QT.SRT_RULE_ID,
) -> QT.Composed:  # fmt: skip
    """think_judge 의 몸통(파라미터 대신 값) — 사후 검사(selfchecks · srt-2 생성 장부 재판정)가 같은 함수를 부름."""
    ref, passage = think_refs(rec, kind)
    return QT.judge(rec, x, stage, max_new=max_new, seq_len=seq_len, kind=kind, facts_keep_min=facts_keep_min,
                    passage=passage, lang_ref=ref, rule=rule)  # fmt: skip


def think_diag(it: Mapping[str, Any], x: Mapping[str, Any]) -> dict[str, Any] | None:
    """srt-2 진단 셈 재료 하나(QT.thought_diag — 꼴 P 는 그 기록의 지금 규칙)."""
    _ref, passage = think_refs(it["rec"], str(it["kind"]))
    return QT.thought_diag(it["rec"], x, passage=passage)


def think_verdict(
    p: SelfrwParams, it: Mapping[str, Any], x: Mapping[str, Any], stage: int
) -> SR.SrwVerdict:
    """think_judge 를 지금 셈 꼴(SrwVerdict)로 — 대조 방법·사실 보존·숨은 근거 인용 셈이 생각 끔 갈래와 같은 칸으로 모임.
    think_marker = 보이는 글 A 에 생각 표지(<think>)가 남아 think_leak 로 떨어진 것만(생각 칸 자체는 이 갈래의 정상 꼴이라 셈 밖)."""
    c = think_judge(p, it, x, stage)
    v = c.verdict
    return SR.SrwVerdict(c.reason is None, c.reason, c.new if c.reason is None else None, "visible_marker" in c.flags,
                         int(v.facts_checked) if v is not None else 0, v.facts_kept if v is not None else None,
                         v.check if v is not None else None, c.cite_checked, tuple(c.cite_groups))  # fmt: skip


def think_score(
    e: Any, p: SelfrwParams, rows: Sequence[tuple[Mapping[str, Any], dict[str, Any], int]]
) -> None:
    """한 차 생성 줄에 학생 토큰 셈을 실음(제자리 — QT.annotate) + 지금 셈 칸 이름(new_len · rsn)에 같은 값."""
    QT.annotate([(it["rec"], x, st) for it, x, st in rows], max_new=int(p.max_new), count=e.count_many, chat_lens=e.chat_lens,
                kind_of=SR.split_kind, facts_keep_min=float(p.facts_keep_min) if p.facts_keep_min is not None else 1.0,
                rule=p.srt_rule)  # fmt: skip
    for _it, x, _st in rows:
        if "resp_tokens" in x:
            x.update(new_len=int(x["resp_tokens"]), rsn=int(x["rsn_tokens"]))


#: §34.13 ⑥ diag.by_reason_stage 의 열쇠(차례 3~9 — 0~2 는 unclosed·multi_channel 등 지금 칸이 셈)
SRT2_DIAG_STAGES = tuple(str(i) for i in range(3, 10))


class ThinkTally:
    """measure respgen.selfrw.think(§34.5) — 생성 하나마다 gen(), 채택 기록마다 accepted(), 경로 대상마다 target().
    rule = srt-2(§34.13 ⑥)면 같은 칸에 rule 값과 진단 하위 칸 diag 를 더함(gen 의 diag 인자 — think_diag)."""

    def __init__(self, rule: str = QT.SRT_RULE_ID) -> None:
        self.rule = rule
        self.dg: dict[str, Any] = {
            "thoughts": {"all": 0, "with_letters": 0},
            "v3": 0,
            "v3_by_group": dict.fromkeys((*K.SRW_CITE_GROUPS,), 0),
            "lang_low": 0,
            "special": 0,
            "stage": dict.fromkeys(SRT2_DIAG_STAGES, 0),
        }
        self.n = dict.fromkeys(
            (
                "targets",
                "closed",
                "unclosed",
                "multi_channel",
                "thought_empty",
                "special_left",
                "too_long_response",
            ),
            0,
        )
        self.hangul: list[float] = []
        self.th: list[int] = []
        self.rp: list[int] = []
        self.by_pass = {
            k: {"targets": 0, "closed": 0, "unclosed": 0, "accepted": 0} for k in THINK_PASSES
        }
        self.route: dict[str, dict[str, Any]] = {
            r: {"targets": 0, "accepted": 0, "rsn": [], "th": [], "rp": []} for r in K.SRJR_ROUTES
        }

    def gen(
        self,
        pass_key: str,
        x: Mapping[str, Any],
        c: QT.Composed,
        diag: Mapping[str, Any] | None = None,
    ) -> None:
        if self.rule == QT.SRT2_RULE_ID:  # §34.13 ⑥ — 판정 아님(셈만)
            if c.stage is not None and str(c.stage) in self.dg["stage"]:
                self.dg["stage"][str(c.stage)] += 1
            if diag is not None:
                self.dg["thoughts"]["all"] += 1
                self.dg["thoughts"]["with_letters"] += int(diag["lang_low"] is not None)
                self.dg["v3"] += int(bool(diag["v3"]))
                for g in diag["v3"]:
                    self.dg["v3_by_group"][g] = self.dg["v3_by_group"].get(g, 0) + 1
                self.dg["lang_low"] += int(bool(diag["lang_low"]))
                self.dg["special"] += int(bool(diag["special"]))
        think = list(x.get("think") or [])
        unclosed = bool(x.get("think_unclosed"))
        closed = bool(think) and not unclosed
        self.n["targets"] += 1
        self.n["closed"] += int(closed)
        self.n["unclosed"] += int(unclosed)
        self.n["multi_channel"] += int(len(think) > 1)
        for fl in ("thought_empty", "special_left", "too_long_response"):
            self.n[fl] += int(fl in c.flags)
        bp = self.by_pass[pass_key]
        bp["targets"] += 1
        bp["closed"] += int(closed)
        bp["unclosed"] += int(unclosed)
        if closed and len(think) == 1:
            s = R.hangul_share(QT.trim_thought(str(think[0])))
            if s is not None:
                self.hangul.append(s)

    def target(self, route: str) -> None:
        self.route[route]["targets"] += 1

    def accepted(self, pass_key: str, route: str, xd: Mapping[str, Any]) -> None:
        self.by_pass[pass_key]["accepted"] += 1
        cell = self.route[route]
        cell["accepted"] += 1
        th, rp = int(xd.get("thought_tokens") or 0), int(xd.get("resp_tokens") or 0)
        cell["th"].append(th)
        cell["rp"].append(rp)
        cell["rsn"].append(int(xd.get("rsn_tokens") or 0))
        self.th.append(th)
        self.rp.append(rp)

    def measure(self) -> dict[str, Any]:
        hs = sorted(self.hangul)

        def q2(xs: list[int]) -> dict[str, Any]:
            s = pctl(xs)
            return {"p50": s["p50"], "p90": s["p90"]}

        out = {
            "form": "visible", "rule": self.rule, **self.n,
            "thought_tokens": pctl(self.th), "response_tokens": pctl(self.rp),
            "thought_hangul_share": {"p10": round(hs[int(0.1 * (len(hs) - 1) + 0.5)], 6) if hs else None,
                                     "p50": round(hs[(len(hs) - 1) // 2], 6) if hs else None},
            "by_pass": copy.deepcopy(self.by_pass),
            "by_route": {
                r: {"targets": c["targets"], "accepted": c["accepted"],
                    "accept_share": round(c["accepted"] / c["targets"], 6) if c["targets"] else None,
                    "rationale_share_ge32": (round(sum(1 for v in c["rsn"] if v >= 32) / len(c["rsn"]), 6) if c["rsn"] else None)
                    if r != "facts_rewrite" else None,
                    "thought_tokens": q2(c["th"]), "response_tokens": q2(c["rp"])}
                for r, c in self.route.items()
            },
        }  # fmt: skip
        if (
            self.rule == QT.SRT2_RULE_ID
        ):  # §34.13 ⑥ diag(판정 아님 — srt-1·생각 끔 measure 는 칸 없음)
            out["diag"] = {
                "thought_v3_hits": {"n": self.dg["v3"], "by_group": dict(self.dg["v3_by_group"])},
                "thought_lang_low": self.dg["lang_low"],
                "thought_special": self.dg["special"],
                "thoughts": dict(self.dg["thoughts"]),
                "a_rationale_tokens": {
                    r: q2(c["rsn"]) for r, c in self.route.items()
                },  # 채택 기록의 A′ 풀이 부분(rsn-1)
                "by_reason_stage": dict(self.dg["stage"]),
            }
        return out


def think_meta(xd: Mapping[str, Any], c: QT.Composed, rule: str = QT.SRT_RULE_ID) -> dict[str, Any]:
    """기록 meta.selfrw.think(§34.3 ⑦ — 학생 토크나이저 셈 · thought_empty = 생각 글 P 가 비어 새 응답 = A′).
    srt-2(§34.13 ③)는 칸 집합 같음 — rule_ref = srt-2 · response_tokens = A′."""
    return {"form": "visible", "rule_ref": rule, "thought_tokens": int(xd.get("thought_tokens") or 0),
            "response_tokens": int(xd.get("resp_tokens") or 0), "thought_empty": "thought_empty" in c.flags}  # fmt: skip


#: §34.13 ⑧ — srt-2 run 의 생성 장부(logs/ — content_id 밖 · 사후 검사가 같은 판정·같은 A′ 바이트를 다시 냄 · 생각 끔·srt-1 run 은 쓰지 않음)
THINK_LEDGER = "think_ledger.jsonl.zst"


def srt2_outcome(it: Mapping[str, Any], tried: Sequence[tuple[str, QT.Composed]]) -> dict[str, Any]:
    """§34.13 ⑥ 보고 outcomes(원 응답 유지 줄 · srt-2 run 만) — cand = 차마다 떨어진 글(A′ 가 섰으면 A′ · 아니면 없음 — NFC) · hit = 걸린 조각
    (차례 7 숨은 근거 V3 · 차례 5 지금 채택의 V2 · 차례 3 A 의 생각 표지·특수 글자)."""
    cand = [{"pass": k, "stage": c.stage, "reason": c.reason, "text": unicodedata.normalize("NFC", c.new) if c.new is not None else None}
            for k, c in tried]  # fmt: skip
    hit = [
        {"pass": k, "stage": st, "group": g, "text": unicodedata.normalize("NFC", t)}
        for k, c in tried
        for st, g, t in c.hits
    ]
    return {"cand": cand, "hit": hit}


#: §34.12 ① 지문 목록 전달 기록의 정본 measure(모든 selfrw 갈래 — 생각 켬 보고의 같은 이름 칸은 이 값의 사본)
LEAK_PASSTHROUGH_MEASURE = "respgen.selfrw.leak_list_passthrough"


def leak_passthrough_of(records_dir: Path) -> dict[str, Any]:
    """§34.9 · §34.12 ① 지문 목록 전달 기록 — 입력 혼합 산출 measure mix.near_block.list_content_id(없으면 null). selfrw 는 근접 차단을 검사하지 않음."""
    try:
        m = F.read_json(Path(records_dir) / M.MEASURES_NAME)
    except (OSError, ValueError):
        m = {}
    nb = m.get("mix.near_block") if isinstance(m, Mapping) else None
    cid = nb.get("list_content_id") if isinstance(nb, Mapping) else None
    return {"input_list_content_id": cid if isinstance(cid, str) else None, "checked_here": False}


def leak_passthrough(L: SelfLoaded) -> dict[str, Any]:
    return leak_passthrough_of(L.records.dir)


# ═════════════════════════════ selfrw 모드 rejection_rewrite(판 4 보강 3 §32 — srjr-1) ═════════════════════════════
# 덩이 안에서 1차(답 줄 기록만 — 모드 rejection 과 같은 배치 구성) → 2차(1차에서 떨어진 답 줄 기록 전부 + 자유 글 전부 — id 순 batch 단위) →
# 덩이 파일은 두 차가 다 끝난 뒤 씀(§22.4 ④ 이어 받기 그대로). 채택은 모든 덩이가 끝난 뒤 한 줄로(srjr_finish — 덩이 파일만 읽음).
# 덩이 줄 꼴: {id, orig_len, rsn_orig, p1?{…생성 한 차}, p2?{…}} — 한 차 = {prompt_tokens, raw, think, n_tokens, truncated, (http)} | {prompt_tokens?, skipped, (http)}
#   + 채택 후보면 {new_len, train_tokens, rsn}(학생 토크나이저 — 교사 모드).


def srjr_items(L: SelfLoaded, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """{id, rec, kind, prompt(1차 — 답 줄 기록만 srj-prompt-1 · 나머지 None), prompt2(2차 — 답 줄 = srw-prompt-2 답 줄 꼴 · 자유 글 = 자유 글 꼴 · 다턴 None)}.
    근거(조 글)는 rewrite 모드와 같이 답 줄 기록의 지문 없는 조문 과제만 찾음 — 어느 기록이 1차에서 떨어질지 미리 모르므로 전부(§32.2)."""
    kinds = {r["id"]: SR.split_kind(r) for r in rows}
    need: dict[str, set[str]] = {}
    for r in rows:
        if (
            kinds[r["id"]] == "answer_line"
            and R.spec_of(r) is not None
            and R.evidence_kind(r) == "lookup"
        ):
            doc, uk = R.lookup_key(r)
            need.setdefault(doc, set()).add(uk)
    texts = I.article_texts(L, need) if need else {}  # type: ignore[arg-type] — 같은 칸(records·evidence)을 가진 SelfLoaded
    items: list[dict[str, Any]] = []
    for r in rows:
        kind = kinds[r["id"]]
        p1 = p2 = None
        if kind is not None:
            user, asst = SR.turns(r) or ("", "")
            if kind == "answer_line":
                p1 = SR.prompt_rejection(user)
                ev = SR.evidence_for(r, texts.get(R.lookup_key(r)))
                p2 = SR.prompt_answer(user, SR.answer_ref(asst), ev, R.evidence_kind(r))
            else:
                p2 = SR.prompt_free(user, asst)
        items.append({"id": r["id"], "rec": r, "kind": kind, "prompt": p1, "prompt2": p2})
    return items


def srjr_verdict(
    p: SelfrwParams, it: Mapping[str, Any], x: Mapping[str, Any], stage: int, *, seq: bool = False
) -> SR.SrwVerdict:
    """1차 = accept_rejection(srj-1 — §26.3 ⑤ 그대로) · 2차 = accept(srw-3 — §22.4 ⑤ · §24.3 그대로, facts_keep_min). seq = seq_over 까지(train_tokens 가 있을 때).
    판 4 보강 4 생각 켬 = srt-1(think_verdict — seq_over 까지 언제나)."""
    if p.think:
        return think_verdict(p, it, x, stage)
    extra: dict[str, Any] = (
        {"train_tokens": x.get("train_tokens"), "seq_len": int(p.seq_len)} if seq else {}
    )  # type: ignore[arg-type]
    if stage == 1:
        return SR.accept_rejection(
            it["rec"], x["raw"], x.get("think"), truncated=bool(x["truncated"]), **extra
        )
    return SR.accept(it["rec"], it["kind"], x["raw"], x.get("think"), truncated=bool(x["truncated"]),
                     facts_keep_min=float(p.facts_keep_min), **extra)  # type: ignore[arg-type]  # fmt: skip


def _flat(o: Mapping[str, Any]) -> dict[str, Any]:
    """끝점 교사 줄 {samples[하나], prompt_tokens, http} → 한 차 꼴로 편다(k = 1 만 — §32.2)."""
    d = {k: v for k, v in o.items() if k != "samples"}
    s = o.get("samples")
    if isinstance(s, list) and s:
        d.update(s[0])
    return d


def _srjr_generate(
    e: Any, p: SelfrwParams, gen: list[dict[str, Any]], key: str
) -> dict[str, dict[str, Any]]:
    """한 차 생성 — gen(id 순)의 it[key] 를 사용자 턴 하나로. 지역 엔진 = 렌더 → 문맥 상한(rw-ctx-1) → batch 단위(모드 rejection 의 srw_work 와 같은 구성) ·
    끝점 교사 = 덩이 크기 단위 요청(문맥 초과는 끝점이 HTTP 400)."""
    res: dict[str, dict[str, Any]] = {it["id"]: {} for it in gen}
    if getattr(e, "served", False):
        for a in range(0, len(gen), K.SRW_CHUNK_V1):
            part = gen[a : a + K.SRW_CHUNK_V1]
            outs = e.generate_messages([(it["id"], it[key]) for it in part], 1, None)
            for it, o in zip(part, outs, strict=True):
                res[it["id"]] = _flat(o)
        return res
    ids = e.render_ids([[{"role": "user", "content": it[key]}] for it in gen])
    limit = (
        e.max_model_len() - p.gen_max_new
    )  # rw-ctx-1(교사 모드 = 교사 문맥 · 생각 켬 = think_max_new §34.2)
    ready: list[tuple[dict[str, Any], list[int]]] = []
    for it, x in zip(gen, ids, strict=True):
        res[it["id"]]["prompt_tokens"] = len(x)
        if len(x) > limit:
            res[it["id"]]["skipped"] = "prompt_too_long"
        else:
            ready.append((it, x))
    for a in range(0, len(ready), p.batch):
        part = ready[a : a + p.batch]
        outs = e.generate_ids([(it["id"], x) for it, x in part])
        for (it, _x), o in zip(part, outs, strict=True):
            res[it["id"]].update(_gen_row(o))
    return res


def _srjr_score(
    e: Any, p: SelfrwParams, gen: list[dict[str, Any]], res: dict[str, dict[str, Any]], stage: int
) -> None:
    """채택 후보(seq_over 앞까지 통과)의 새 응답 토큰·학습 렌더 길이·풀이 글 토큰(rsn-1) — 학생 토크나이저(교사 모드)."""
    cand: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    for it in gen:
        x = res[it["id"]]
        if "skipped" in x:
            continue
        v = srjr_verdict(p, it, x, stage)
        if v.ok and v.text is not None:
            cand.append((it, x, v.text))
    if not cand:
        return
    nl = e.count_many([t for _it, _x, t in cand])
    tl = e.chat_lens([[{"role": "user", "content": SR.turns(it["rec"])[0]}, {"role": "assistant", "content": t}]  # type: ignore[index]
                      for it, _x, t in cand])  # fmt: skip
    rl = e.count_many([SR.rationale_text(t, it["kind"]) for it, _x, t in cand])
    for (_it, x, _t), n, m, q in zip(cand, nl, tl, rl, strict=True):
        x.update(new_len=int(n), train_tokens=int(m), rsn=int(q))


def srjr_work(L: SelfLoaded) -> Callable[[Any, list[dict[str, Any]]], list[dict[str, Any]]]:
    p = L.p

    def work(e: Any, chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows: dict[str, dict[str, Any]] = {it["id"]: {"id": it["id"]} for it in chunk}
        tgt = [it for it in chunk if it["kind"] is not None]
        if tgt:
            asst = [SR.turns(it["rec"])[1] for it in tgt]  # type: ignore[index]
            ol = e.count_many(asst)
            rl = e.count_many(
                [SR.rationale_text(a, it["kind"]) for it, a in zip(tgt, asst, strict=True)]
            )
            for it, n, q in zip(tgt, ol, rl, strict=True):
                rows[it["id"]].update(orig_len=int(n), rsn_orig=int(q))
        # 1차 — 답 줄 기록만(id 순 · batch 단위 — mode rejection 의 덩이 안 배치 구성과 같음 §32.3 ②)
        g1 = [it for it in chunk if it["prompt"] is not None]
        r1 = _srjr_generate(e, p, g1, "prompt") if g1 else {}
        if p.think:  # 판 4 보강 4 — srt-1 학생 토큰 셈(1차·2차 모두 생각 켬 §34.4)
            think_score(e, p, [(it, r1[it["id"]], 1) for it in g1])
        else:
            _srjr_score(e, p, g1, r1, 1)
        # 2차 — 1차가 채택하지 않은 답 줄 기록 전부(사유 무관) + 자유 글 전부(id 순 · batch 단위 §32.3 ③)
        g2: list[dict[str, Any]] = []
        for it in tgt:
            x1 = r1.get(it["id"])
            if x1 is not None and "skipped" not in x1 and srjr_verdict(p, it, x1, 1, seq=True).ok:
                continue
            g2.append(it)
        r2 = _srjr_generate(e, p, g2, "prompt2") if g2 else {}
        if p.think:
            think_score(e, p, [(it, r2[it["id"]], 2) for it in g2])
        else:
            _srjr_score(e, p, g2, r2, 2)
        for rid, x in r1.items():
            rows[rid]["p1"] = x
        for rid, x in r2.items():
            rows[rid]["p2"] = x
        return [rows[it["id"]] for it in chunk]

    return work


def _rsn_cell(xs: Sequence[int]) -> dict[str, Any]:
    """rsn-1 한 칸 {n, tokens{p50, p90}, share_ge{눈금: 몫}} — 없으면 n 0 · 나머지 null(재지 않음 ≠ 0)."""
    s = pctl(xs)
    return {
        "n": len(xs),
        "tokens": {"p50": s["p50"], "p90": s["p90"]},
        "share_ge": {
            str(c): (round(sum(1 for v in xs if v >= c) / len(xs), 6) if xs else None)
            for c in K.RSN_CUTS_V1
        },
    }


def srjr_finish(
    L: SelfLoaded, items: list[dict[str, Any]], gens: Mapping[str, Mapping[str, Any]], *, info: Mapping[str, Any],
    model_id: Mapping[str, Any], student_id: Mapping[str, Any] | None, rec_engine: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any], dict[str, Any]]:  # fmt: skip
    """채택(id 순) → (산출 기록, outcomes, measures(공통 셈 빼고), report, logs). 마지막 처분 = on_fail(사유 = 2차에서 처음 걸린 사유 · 다턴은 multi_turn)."""
    p = L.p
    reasons = (
        K.SRW_DROP_REASONS
    )  # §32.3 ⑥ — rewrite 와 같은 열하나(not_answer_record 는 나오지 않음)
    counts = _srw_counts(reasons)
    by_kind = {k: _srw_counts(reasons) for k in K.SRW_KINDS}
    by_source: dict[str, dict[str, Any]] = {}
    routes = dict.fromkeys((*K.SRJR_ROUTES, "kept_original", "dropped"), 0)
    pass1: dict[str, Any] = {
        "targets": 0,
        "accepted": 0,
        "failed": dict.fromkeys(K.SRJ_TARGET_REASONS, 0),
    }
    pass2: dict[str, Any] = {
        "answer_line": {
            "targets": 0,
            "accepted": 0,
            "failed": dict.fromkeys(K.SRJR_PASS2_ANSWER_REASONS, 0),
        },
        "free": {
            "targets": 0,
            "accepted": 0,
            "failed": dict.fromkeys(K.SRJR_PASS2_FREE_REASONS, 0),
        },
    }
    f_form: dict[str, dict[str, int]] = {}
    f_source: dict[str, dict[str, int]] = {}
    route_lens: dict[str, list[int]] = {r: [] for r in K.SRJR_ROUTES}
    rsn_ans: dict[str, list[int]] = {
        "teacher_correct": [],
        "rewritten_with_answer": [],
        "kept_original": [],
    }
    rsn_free: list[int] = []
    outcomes: list[dict[str, Any]] = []
    out_rows: list[dict[str, Any]] = []
    new_lens: list[int] = []
    orig_lens: list[int] = []
    facts_seen: list[float] = []
    facts_checked = facts_no_keys = 0
    cites = [0, 0]
    tally = {"generated": 0, "truncated": 0, "think": 0}
    checks_used: Counter[str] = Counter()
    hidden = {
        "checked": 0,
        "hits": 0,
        "by_group": dict.fromkeys(K.SRW_CITE_GROUPS, 0),
        "by_kind": dict.fromkeys(K.SRW_KINDS, 0),
        "by_evidence": dict.fromkeys(K.SRW_EVIDENCE_KINDS, 0),
    }
    http = {"calls": 0, "resent": 0, "lat": []}  # type: dict[str, Any]
    disposition = "kept_original" if p.on_fail == "keep_original" else "dropped"
    tt = ThinkTally(p.srt_rule) if p.think else None  # 판 4 보강 4 §34.5 · §34.13 ⑥(srt-2 — diag)
    srt2 = tt is not None and p.srt_rule == QT.SRT2_RULE_ID
    acc_c: QT.Composed | None = None
    ledger: list[dict[str, Any]] = []  # §34.13 ⑧ — srt-2 생성 장부(logs — 사후 검사가 다시 판정)

    def seen(r: Mapping[str, Any], kind: str, x: Mapping[str, Any], v: SR.SrwVerdict) -> None:
        """생성한 한 차의 공통 셈(잘림·생각 표지·대조 방법·숨은 근거 인용 — 두 차의 합 §32.5)."""
        tally["generated"] += 1
        tally["truncated"] += int(bool(x["truncated"]))
        tally["think"] += int(v.think_marker)
        if v.check:
            checks_used[v.check] += 1
        hidden["checked"] += int(v.cite_checked)
        if v.reason == "cites_hidden_context":
            hidden["hits"] += 1
            hidden["by_kind"][kind] += 1
            for grp in v.cite_groups:
                hidden["by_group"][grp] += 1
            if kind == "answer_line":
                hidden["by_evidence"][R.evidence_kind(r)] += 1

    def sent(x: Mapping[str, Any] | None) -> None:
        if x is not None and isinstance(x.get("http"), Mapping):  # 끝점 교사 — 전송 셈(두 차 모두)
            http["calls"] += 1
            http["resent"] += int(x["http"].get("tries", 1)) - 1
            http["lat"].append(float(x["http"].get("latency_ms") or 0.0))

    for it in items:
        r, kind = it["rec"], it["kind"]
        x = gens[r["id"]]
        src = str((r.get("meta") or {}).get("source"))
        bs = by_source.setdefault(src, _srw_counts(reasons))
        groups = [counts, bs] + ([by_kind[kind]] if kind is not None else [])
        for g in groups:
            g["in"] += 1
        fs = f_source.setdefault(src, {"in": 0, **dict.fromkeys(K.SRJR_ROUTES, 0), "kept": 0})
        fs["in"] += 1
        if "orig_len" in x:
            orig_lens.append(int(x["orig_len"]))
        ff: dict[str, int] | None = None
        if kind == "answer_line":
            form = str(((r.get("meta") or {}).get("task") or {}).get("form"))
            ff = f_form.setdefault(
                form, {"targets": 0, "teacher_correct": 0, "rewritten_with_answer": 0, "kept": 0}
            )
            ff["targets"] += 1
        route: str | None = None
        reason: str | None = None
        first: str | None = None
        new: str | None = None
        xd: Mapping[str, Any] = {}
        used_prompt = ""
        tried: list[tuple[str, QT.Composed]] = []  # srt-2 보고 cand·hit 재료(차 · 판정)
        if srt2:
            ledger.append(copy.deepcopy(dict(x)))
        if kind is None:
            reason = "multi_turn"
        else:
            if kind == "answer_line":  # 1차(srj-1)
                pass1["targets"] += 1
                x1 = x["p1"]
                sent(x.get("p1"))
                if tt is not None:
                    tt.target("teacher_correct")
                if x1.get("skipped") == "prompt_too_long":
                    first = "prompt_too_long"
                else:
                    v1 = srjr_verdict(p, it, x1, 1, seq=True)
                    seen(r, kind, x1, v1)
                    if tt is not None:
                        acc_c = think_judge(p, it, x1, 1)
                        tt.gen("pass1", x1, acc_c, think_diag(it, x1) if srt2 else None)
                        tried.append(("p1", acc_c))
                    if v1.ok:
                        new, route, xd, used_prompt = (
                            v1.text,
                            "teacher_correct",
                            x1,
                            str(it["prompt"]),
                        )
                    else:
                        first = v1.reason
                if route is None:
                    pass1["failed"][first] += 1
                else:
                    pass1["accepted"] += 1
            if route is None:  # 2차(srw-3 — srw-prompt-2)
                br = pass2[kind]
                br["targets"] += 1
                x2 = x["p2"]
                sent(x.get("p2"))
                if tt is not None:
                    tt.target("rewritten_with_answer" if kind == "answer_line" else "facts_rewrite")
                if x2.get("skipped") == "prompt_too_long":
                    reason = "prompt_too_long"
                else:
                    v2 = srjr_verdict(p, it, x2, 2, seq=True)
                    seen(r, kind, x2, v2)
                    if tt is not None:
                        acc_c = think_judge(p, it, x2, 2)
                        tt.gen("pass2_answer" if kind == "answer_line" else "pass2_free", x2, acc_c,
                               think_diag(it, x2) if srt2 else None)  # fmt: skip
                        tried.append(("p2", acc_c))
                    if (
                        kind == "free"
                        and v2.reason not in ("think_leak", "too_long", "empty")
                        and not SR.facts(str(r["messages"][-1]["content"]))
                    ):
                        facts_no_keys += 1
                    if v2.facts_checked:
                        facts_checked += 1
                        if v2.facts_kept is not None:
                            facts_seen.append(v2.facts_kept)
                    if v2.ok:
                        new, xd, used_prompt = v2.text, x2, str(it["prompt2"])
                        route = (
                            "rewritten_with_answer" if kind == "answer_line" else "facts_rewrite"
                        )
                    else:
                        reason = v2.reason
                if route is None:
                    br["failed"][reason] += 1
                else:
                    br["accepted"] += 1
        if new is not None and route is not None:
            for g in groups:
                g["applied"] += 1
            routes[route] += 1
            fs[route] += 1
            if ff is not None:
                ff[route] += 1
            tm = None
            if tt is not None:
                assert acc_c is not None
                tt.accepted(
                    "pass1"
                    if route == "teacher_correct"
                    else "pass2_answer"
                    if kind == "answer_line"
                    else "pass2_free",
                    route,
                    xd,
                )
                tm = think_meta(xd, acc_c, p.srt_rule)
            out_rows.append(srw_record(r, new, kind, model=model_id, engine=rec_engine, p=p,  # type: ignore[arg-type]
                                       student=student_id, route=route, think=tm))  # fmt: skip
            outcomes.append({"id": r["id"], "kind": kind, "applied": True, "route": route})
            if "new_len" in xd:
                new_lens.append(int(xd["new_len"]))
                route_lens[route].append(int(xd["new_len"]))
            if "rsn" in xd:
                (rsn_ans[route] if kind == "answer_line" else rsn_free).append(int(xd["rsn"]))
            user, asst = SR.turns(r)  # type: ignore[misc]
            n, bad = SR.new_citations(new, [asst, user, used_prompt])
            cites[0] += n
            cites[1] += bad
            continue
        assert reason is not None
        for g in groups:
            g[disposition][reason] += 1
        routes[disposition] += 1
        # 다턴(multi_turn)도 셈 — by_source 는 in = 세 경로 + kept(by_form 은 답 줄 기록만)
        fs["kept"] += 1
        if ff is not None:
            ff["kept"] += 1
        o: dict[str, Any] = {"id": r["id"], "kind": kind, "applied": False, "reason": reason}
        if disposition == "kept_original":
            if kind == "answer_line":
                o["first_reason"] = first
            if (
                srt2 and kind is not None
            ):  # §34.13 ⑥ — 원 응답 유지 줄에만(진단용 — 받는 쪽 없음 · 다턴은 생성 없음)
                o.update(srt2_outcome(it, tried))
            out_rows.append(
                srw_kept(r, reason, first_reason=first if kind == "answer_line" else None)
            )
            if kind == "answer_line" and "rsn_orig" in x:
                rsn_ans["kept_original"].append(int(x["rsn_orig"]))
            elif kind == "free" and "rsn_orig" in x:
                rsn_free.append(int(x["rsn_orig"]))
        outcomes.append(o)
    meas: dict[str, Any] = {}
    meas["respgen.selfrw.counts"] = {
        **counts,
        "by_kind": by_kind,
        "by_source": dict(sorted(by_source.items())),
    }
    meas["respgen.selfrw.len_tokens"] = {"new": pctl(new_lens), "original": pctl(orig_lens)}
    meas["respgen.selfrw.hit_max_share"] = (
        round(tally["truncated"] / tally["generated"], 6) if tally["generated"] else None
    )
    fsr = sorted(facts_seen)
    meas["respgen.selfrw.facts"] = {
        "checked": facts_checked,
        "kept_share": {
            "p10": fsr[int(0.1 * (len(fsr) - 1) + 0.5)] if fsr else None,
            "p50": fsr[(len(fsr) - 1) // 2] if fsr else None,
        },
        "no_keys": facts_no_keys,
    }
    meas["respgen.selfrw.fill"] = {
        "routes": routes,
        "pass1": pass1,
        "pass2": pass2,
        "by_form": dict(sorted(f_form.items())),
        "by_source": dict(sorted(f_source.items())),
        "len_tokens": {r: pctl(route_lens[r]) for r in K.SRJR_ROUTES},
    }
    ans_all = [
        v for k in ("teacher_correct", "rewritten_with_answer", "kept_original") for v in rsn_ans[k]
    ]
    sf = pctl(rsn_free)
    meas["respgen.selfrw.rationale"] = {
        "answer_line": {
            **_rsn_cell(ans_all),
            "by_route": {k: _rsn_cell(v) for k, v in rsn_ans.items()},
        },
        "free": {"n": len(rsn_free), "tokens": {"p50": sf["p50"], "p90": sf["p90"]}},
    }
    if p.teacher:  # §28.5 — 교사 모드가 아니면 null(공통 셈 — §32.5)
        lat = sorted(http["lat"])
        meas["respgen.selfrw.teacher"] = {
            "mode": "served" if p.served else "local",
            "name": model_id.get("name"),
            "student": student_id["name"] if student_id else None,
            "samples": 1,
            "served": {
                "endpoint_model": info.get("endpoint_model"),
                "calls": http["calls"],
                "resent": http["resent"],
                "latency_ms": {
                    "p50": lat[(len(lat) - 1) // 2] if lat else None,
                    "p90": lat[min(len(lat) - 1, int(0.9 * (len(lat) - 1) + 0.5))] if lat else None,
                },
            }
            if p.served
            else None,
        }
    meas["respgen.selfrw.hidden_cite"] = hidden
    meas["respgen.selfrw.answer_check"] = {
        "verifier": checks_used["verifier"],
        "fallback": checks_used["verifier_fallback"],
        "normalized": checks_used["norm"],
    }
    meas["respgen.selfrw.citation_new_rate"] = round(cites[1] / cites[0], 6) if cites[0] else None
    meas["respgen.think_leak"] = tally["think"]
    report: dict[str, Any] = {
        "counts": meas["respgen.selfrw.counts"],
        "len_tokens": meas["respgen.selfrw.len_tokens"],
        "hit_max_share": meas["respgen.selfrw.hit_max_share"],
        "facts": copy.deepcopy(meas["respgen.selfrw.facts"]),
        "citation_new_rate": meas["respgen.selfrw.citation_new_rate"],
        "engine": {
            k: v for k, v in info.items() if k != "num_engines"
        },  # 엔진 수는 실행 열쇠 밖 — measure 에만
        "mode": "rejection_rewrite",
        "fill": copy.deepcopy(meas["respgen.selfrw.fill"]),
        "rationale": copy.deepcopy(meas["respgen.selfrw.rationale"]),
    }
    if p.teacher:
        report["teacher"] = {
            "mode": "served" if p.served else "local",
            "name": model_id.get("name"),
            "student": student_id["name"] if student_id else None,
        }
    if tt is not None:  # 판 4 보강 4 §34.5 · §34.9 — 생각 켬 갈래에서만(생각 끔 보고 바이트 불변)
        meas["respgen.selfrw.think"] = tt.measure()
        report["teacher_thinking"] = "visible"
        report["think"] = copy.deepcopy(meas["respgen.selfrw.think"])
        report["leak_list_passthrough"] = leak_passthrough(L)
    logs = {
        "contract_constants.json": (
            {**K.SRJR_CONST_VERSIONS, "srt": dict(QT.const_versions(p.srt_rule))}
            if tt is not None
            else dict(K.SRJR_CONST_VERSIONS)
        ),
        "disposition.json": {
            "mode": "rejection_rewrite",
            "on_fail": p.on_fail,
            "facts_keep_min": p.facts_keep_min,
            "max_new": p.max_new,
            "seq_len": p.seq_len,
            **({"teacher": "served" if p.served else "local"} if p.teacher else {}),
            **(
                {"teacher_thinking": p.teacher_thinking, "think_max_new": p.think_max_new}
                if tt is not None
                else {}
            ),
            **({"think_rule": p.think_rule} if srt2 else {}),
        },
    }
    if srt2:
        logs[THINK_LEDGER] = ledger
    return out_rows, outcomes, meas, report, logs


def run_selfrw(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """selfrw 는 판 5 에서도 산출 본문·manifest·도구 키에 판 4 를 적는다(출력 규칙 불변 — tool.toml [compat] 증거, §35.20)."""
    from .run import frozen_contract  # noqa: PLC0415

    with frozen_contract(SELFRW_CONTRACT_VERSION):
        return _run_selfrw(raw=raw, out=out, bundle=bundle, argv=argv, t0=t0)


def _run_selfrw(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:

    p = SelfrwParams.model_validate(raw)
    L, found = load("selfrw", p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    parents = [{"role": "mixed", "content_id": L.records.content_id}]
    if L.model is not None:  # 끝점 교사는 부모 model 없음(§28.6)
        parents.append({"role": "model", "content_id": L.model.content_id})
    if L.student is not None:  # 판 4 보강 2 — 학생(선택 부모)
        parents.append({"role": "student", "content_id": L.student.content_id})
    body_rec = body_for("selfrw", SRW["records"], p)
    key_rec = derivation_key(body_rec, parents, p)
    name_rec, name_rep = _names(
        bundle, SRW, f"{L.records.name}-srw", f"{L.records.name}-srw-report"
    )
    hit_rec = F.cached(out, key_rec, name_rec)
    if hit_rec is not None:
        cid = M.read_manifest(hit_rec)["content_id"]
        body_rep = body_for("selfrw", SRW["report"], p, {SRW["records"]: cid})
        hit_rep = F.cached(
            out,
            derivation_key(body_rep, [{"role": SRW["records"], "content_id": cid}], p),
            name_rep,
        )
        if hit_rep is not None:
            return {SRW["records"]: hit_rec.relative_to(out).as_posix(), SRW["report"]: hit_rep.relative_to(out).as_posix(),
                    "cached": {SRW["records"]: True, SRW["report"]: True}}  # fmt: skip
    t_read = time.monotonic()
    rows = srw_selected(L)
    units_in = sum(1 for _ in I.iter_records(L.records))
    partial = Path(out) / "_partial" / key_rec.split(":", 1)[1] / "selfrw"
    partial.mkdir(parents=True, exist_ok=True)
    items = srjr_items(L, rows) if p.fill else srw_items(L, rows)
    chunks = chunked(items)
    got, resumed, started, t_ready = run_chunks(
        L, chunks, partial, srjr_work(L) if p.fill else srw_work(L)
    )
    gens = {x["id"]: x for ch in got for x in ch}
    ej = partial / "engine.json"
    info = F.read_json(ej) if ej.is_file() else {**engine_info_no_start(L), "num_engines": 0}
    info["num_engines"] = started if started else info.get("num_engines", 0)
    rec_engine = {"name": info["name"], "version": info["version"], "batch": p.batch}
    model_id = (
        served_identity(p.model, info)
        if p.served
        else model_identity(p.rewriter, p.rewriter_entry, L)
    )  # type: ignore[arg-type]
    student_id = student_identity(L) if p.teacher else None
    resumed_from = "sha256:" + SR.sha("\n".join(sorted(resumed))) if resumed else None
    common = F.sample_measures(
        prefix="respgen", sample=_sample(L, units_in, len(items)), inputs=[L.records], by="기록", memory_rule="streaming", t0=t0,
        fixed_seconds=round((t_ready or t_read) - t0, 3),  # 입력 읽기 + 엔진 기동(기록 수와 무관)
    ) if p.fill else {}  # fmt: skip
    if p.fill:  # 판 4 보강 3 §32 — 1차·2차 채택과 셈(다른 모드는 아래 그대로)
        out_rows, outcomes, fm, report, logs = srjr_finish(
            L,
            items,
            gens,
            info=info,
            model_id=model_id,
            student_id=student_id,
            rec_engine=rec_engine,
        )
        meas = dict.fromkeys(MEASURE_NAMES)
        meas.update(fm)
        meas["respgen.engine"] = info
        meas.update(common)
        return _srw_commit(out, L, partial, bundle, argv, raw, out_rows, outcomes, meas, report, logs, resumed_from,
                           body_rec=body_rec, parents=parents, key_rec=key_rec, name_rec=name_rec, name_rep=name_rep)  # fmt: skip
    k = p.k
    accepted_at: Counter[int] = Counter()  # srj-2 — 채택된 표본 번호
    http_calls = http_resent = 0
    http_lat: list[float] = []
    # 채택(id 순)
    rej = p.rejection
    reasons = K.srw_reasons(p.mode)
    counts = _srw_counts(reasons)
    by_kind = {k: _srw_counts(reasons) for k in K.SRW_KINDS}
    # 판 4 보강 §26.5 — measure respgen.selfrw.rejection(답 줄 기록 = 생성 대상만)
    rj: dict[str, Any] = {
        "targets": 0,
        "accepted": 0,
        "kept_original": dict.fromkeys(K.SRJ_TARGET_REASONS, 0),
    }
    rj_form: dict[str, dict[str, int]] = {}
    rj_source: dict[str, dict[str, int]] = {}
    by_source: dict[str, dict[str, Any]] = {}
    outcomes: list[dict[str, Any]] = []
    out_rows: list[dict[str, Any]] = []
    new_lens: list[int] = []
    orig_lens: list[int] = []
    facts_seen: list[float] = []
    facts_checked = 0
    facts_no_keys = 0  # srw-facts-1 까지 온 자유 글 기록 가운데 참고 답에 사실 열쇠(수치·조문)가 없어 잴 것이 없던 수(통과로 셈 — §24.4 · §24.8 ⑥)
    cites = [0, 0]
    think = 0
    generated = truncated = 0
    checks_used: Counter[str] = Counter()
    hidden = {  # srw-cite-1(§24.4) — checked = 검사까지 온 후보, 나머지 = cites_hidden_context 로 처분한 기록의 셈
        "checked": 0,
        "hits": 0,
        "by_group": dict.fromkeys(K.SRW_CITE_GROUPS, 0),
        "by_kind": dict.fromkeys(K.SRW_KINDS, 0),
        "by_evidence": dict.fromkeys(K.SRW_EVIDENCE_KINDS, 0),
    }
    disposition = "kept_original" if p.on_fail == "keep_original" else "dropped"
    tt = (
        ThinkTally(p.srt_rule) if p.think else None
    )  # 판 4 보강 4 §34.5 — 이 모드는 1차만(by_pass.pass2_* · 경로 둘은 0) · §34.13 ⑥ srt-2 diag
    srt2 = tt is not None and p.srt_rule == QT.SRT2_RULE_ID
    ledger: list[dict[str, Any]] = []  # §34.13 ⑧ — srt-2 생성 장부(logs)
    rsn_ans: dict[str, list[int]] = {
        "teacher_correct": [],
        "rewritten_with_answer": [],
        "kept_original": [],
    }
    rsn_free: list[int] = []
    for it in items:
        r, kind = it["rec"], it["kind"]
        x = gens[r["id"]]
        src = str((r.get("meta") or {}).get("source"))
        bs = by_source.setdefault(src, _srw_counts(reasons))
        groups = [counts, bs] + ([by_kind[kind]] if kind is not None else [])
        for g in groups:
            g["in"] += 1
        if "orig_len" in x:
            orig_lens.append(int(x["orig_len"]))
        target = rej and kind == "answer_line"
        rj_cells: list[dict[str, int]] = []
        if target:
            form = str(((r.get("meta") or {}).get("task") or {}).get("form"))
            rj_cells = [
                rj,
                rj_form.setdefault(form, _rej_cell()),
                rj_source.setdefault(src, _rej_cell()),
            ]
            for c in rj_cells:
                c["targets"] += 1
        reason: str | None = None
        new: str | None = None
        chosen: int | None = None
        tc: QT.Composed | None = None
        if srt2:
            ledger.append(copy.deepcopy(dict(x)))
        if isinstance(
            x.get("http"), Mapping
        ):  # 끝점 교사 — 전송 셈(measure respgen.selfrw.teacher.served)
            http_calls += 1
            http_resent += int(x["http"].get("tries", 1)) - 1
            http_lat.append(float(x["http"].get("latency_ms") or 0.0))
        if kind is None:
            reason = "multi_turn"
        elif rej and kind != "answer_line":
            reason = "not_answer_record"  # §26.3 ② — 자유 글은 생성하지 않음
        elif x.get("skipped") == "prompt_too_long":
            reason = "prompt_too_long"
            if tt is not None:
                tt.target("teacher_correct")
        else:
            generated += 1
            # srj-2(§28.3 ⑤) — 표본 번호 순으로 처음 통과한 하나 · 모두 실패면 표본 0 의 첫 실패 사유. k = 1 은 표본 하나(판 4 그대로)
            xs = samples_of(x)
            v = srw_verdict(p, it, xs[0], seq=True)
            xd: Mapping[str, Any] = xs[0]
            if v.ok:
                chosen = 0
            else:
                for j, sx in enumerate(xs[1:], start=1):
                    vj = srw_verdict(p, it, sx, seq=True)
                    if vj.ok:
                        v, xd, chosen = vj, sx, j
                        break
            x = {**x, **xd}  # 셈(잘림·길이)은 정한 표본(채택 또는 표본 0)으로
            if tt is not None:  # 생각 켬은 k = 1 만(params.teacher_mode) — 표본 하나
                tt.target("teacher_correct")
                tc = think_judge(p, it, x, 1)
                tt.gen("pass1", x, tc, think_diag(it, x) if srt2 else None)
            truncated += int(bool(x["truncated"]))
            think += int(v.think_marker)
            if v.check:
                checks_used[v.check] += 1
            reached_facts = kind == "free" and v.reason not in ("think_leak", "too_long", "empty")
            if reached_facts and not SR.facts(str(r["messages"][-1]["content"])):
                facts_no_keys += 1
            hidden["checked"] += int(v.cite_checked)
            if v.reason == "cites_hidden_context":
                hidden["hits"] += 1
                hidden["by_kind"][kind] += 1
                for grp in v.cite_groups:
                    hidden["by_group"][grp] += 1
                if kind == "answer_line":
                    hidden["by_evidence"][R.evidence_kind(r)] += 1
            if v.facts_checked:
                facts_checked += 1
                if v.facts_kept is not None:
                    facts_seen.append(v.facts_kept)
            if v.ok:
                new = v.text
            else:
                reason = v.reason
        if new is not None:
            for g in groups:
                g["applied"] += 1
            for c in rj_cells:
                c["accepted"] += 1
            if k > 1 and chosen is not None:
                accepted_at[chosen] += 1
            tm = None
            if tt is not None:
                assert tc is not None
                tt.accepted("pass1", "teacher_correct", x)
                tm = think_meta(x, tc, p.srt_rule)
                rsn_ans["teacher_correct"].append(int(x.get("rsn_tokens") or 0))
            out_rows.append(srw_record(r, new, kind, model=model_id, engine=rec_engine, p=p,  # type: ignore[arg-type]
                                       student=student_id, sample_index=chosen if k > 1 else None, think=tm))  # fmt: skip
            outcomes.append({"id": r["id"], "kind": kind, "applied": True})
            if "new_len" in x:
                new_lens.append(int(x["new_len"]))
            user, asst = SR.turns(r)  # type: ignore[misc]
            n, bad = SR.new_citations(new, [asst, user, it["prompt"] or ""])
            cites[0] += n
            cites[1] += bad
            continue
        assert reason is not None
        # §26.3 ② — not_answer_record 는 on_fail 과 무관하게 언제나 원 응답 유지
        disp = "kept_original" if reason in K.SRJ_ALWAYS_KEPT else disposition
        for g in groups:
            g[disp][reason] += 1
        if target and disp == "kept_original":
            rj["kept_original"][reason] += 1
        oc: dict[str, Any] = {"id": r["id"], "kind": kind, "applied": False, "reason": reason}
        if (
            srt2 and disp == "kept_original" and kind == "answer_line"
        ):  # §34.13 ⑥ — 원 응답 유지 줄에만
            oc.update(srt2_outcome(it, [("p1", tc)] if tc is not None else []))
        outcomes.append(oc)
        if disp == "kept_original":
            out_rows.append(srw_kept(r, reason))
            if (
                tt is not None and "rsn_orig" in x
            ):  # rsn-1 — 산출 기록 전부(원 응답 유지 포함 · 다턴 밖)
                (rsn_ans["kept_original"] if kind == "answer_line" else rsn_free).append(
                    int(x["rsn_orig"])
                )
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas["respgen.selfrw.counts"] = {
        **counts,
        "by_kind": by_kind,
        "by_source": dict(sorted(by_source.items())),
    }
    meas["respgen.selfrw.len_tokens"] = {"new": pctl(new_lens), "original": pctl(orig_lens)}
    meas["respgen.selfrw.hit_max_share"] = round(truncated / generated, 6) if generated else None
    fs = sorted(facts_seen)
    meas["respgen.selfrw.facts"] = (
        {
            "checked": 0,
            "kept_share": None,
            "no_keys": 0,
        }  # §26.5 — rejection 은 자유 글을 생성하지 않음(사실 검사 없음)
        if rej
        else {
            "checked": facts_checked,
            "kept_share": {
                "p10": fs[int(0.1 * (len(fs) - 1) + 0.5)] if fs else None,
                "p50": fs[(len(fs) - 1) // 2] if fs else None,
            },
            "no_keys": facts_no_keys,
        }
    )
    if rej:
        meas["respgen.selfrw.rejection"] = {
            **rj,
            "accept_share": round(rj["accepted"] / rj["targets"], 6) if rj["targets"] else None,
            "by_form": dict(sorted(rj_form.items())),
            "by_source": dict(sorted(rj_source.items())),
        }
        if k > 1:  # §28.5 — k > 1 일 때만 칸(k = 1 바이트 불변)
            meas["respgen.selfrw.rejection"]["accepted_at"] = {
                str(j): accepted_at[j] for j in range(k)
            }
    if p.teacher:  # §28.5 — 교사 모드가 아니면 null
        lat = sorted(http_lat)
        meas["respgen.selfrw.teacher"] = {
            "mode": "served" if p.served else "local",
            "name": model_id.get("name"),
            "student": student_id["name"] if student_id else None,
            "samples": k,
            "served": {
                "endpoint_model": info.get("endpoint_model"),
                "calls": http_calls,
                "resent": http_resent,
                "latency_ms": {
                    "p50": lat[(len(lat) - 1) // 2] if lat else None,
                    "p90": lat[min(len(lat) - 1, int(0.9 * (len(lat) - 1) + 0.5))] if lat else None,
                },
            }
            if p.served
            else None,
        }
    meas["respgen.selfrw.hidden_cite"] = hidden
    meas["respgen.selfrw.answer_check"] = {
        "verifier": checks_used["verifier"],
        "fallback": checks_used["verifier_fallback"],
        "normalized": checks_used["norm"],
    }
    meas["respgen.selfrw.citation_new_rate"] = round(cites[1] / cites[0], 6) if cites[0] else None
    meas["respgen.think_leak"] = think
    meas["respgen.engine"] = info
    if (
        tt is not None
    ):  # 판 4 보강 4 §34.5 — think · rationale(mode 와 무관하게 값 — rejection 은 경로 teacher_correct·kept_original 만)
        meas["respgen.selfrw.think"] = tt.measure()
        ans_all = [
            v
            for kk in ("teacher_correct", "rewritten_with_answer", "kept_original")
            for v in rsn_ans[kk]
        ]
        sf = pctl(rsn_free)
        meas["respgen.selfrw.rationale"] = {
            "answer_line": {
                **_rsn_cell(ans_all),
                "by_route": {kk: _rsn_cell(v) for kk, v in rsn_ans.items()},
            },
            "free": {"n": len(rsn_free), "tokens": {"p50": sf["p50"], "p90": sf["p90"]}},
        }
    meas.update(
        F.sample_measures(
            prefix="respgen",
            sample=_sample(L, units_in, counts["in"]),
            inputs=[L.records],
            by="기록",
            memory_rule="streaming",
            t0=t0,
            fixed_seconds=round(
                (t_ready or t_read) - t0, 3
            ),  # 입력 읽기 + 엔진 기동(기록 수와 무관)
        )  # fmt: skip
    )
    report = {
        "counts": meas["respgen.selfrw.counts"],
        "len_tokens": meas["respgen.selfrw.len_tokens"],
        "hit_max_share": meas["respgen.selfrw.hit_max_share"],
        "facts": copy.deepcopy(
            meas["respgen.selfrw.facts"]
        ),  # measure 와 같은 꼴 {checked, kept_share{p10, p50}, no_keys}(§24.4)
        "citation_new_rate": meas["respgen.selfrw.citation_new_rate"],
        "engine": {
            k: v for k, v in info.items() if k != "num_engines"
        },  # 엔진 수는 실행 열쇠 밖 — 내용(content_id)에 넣지 않음(measure 에만)
    }
    if rej:  # §26.5 — rejection 보고에만 두 칸(rewrite 보고는 칸 없음 — 바이트 불변)
        report["mode"] = "rejection"
        report["rejection"] = copy.deepcopy(meas["respgen.selfrw.rejection"])
    if p.teacher:  # §28.5 — 교사 모드 보고에만 칸 teacher(학생 없는 보고 바이트 불변)
        report["teacher"] = {
            "mode": "served" if p.served else "local",
            "name": model_id.get("name"),
            "student": student_id["name"] if student_id else None,
        }
    if tt is not None:  # 판 4 보강 4 §34.5 · §34.9 — 생각 켬 갈래에서만(생각 끔 보고 바이트 불변)
        report["teacher_thinking"] = "visible"
        report["think"] = copy.deepcopy(meas["respgen.selfrw.think"])
        report["leak_list_passthrough"] = leak_passthrough(L)
    logs = {
        "contract_constants.json": (
            {**K.SRJ_CONST_VERSIONS, "rule": K.SRJ2_RULE_ID}
            if rej and k > 1
            else {**K.SRJ_CONST_VERSIONS, "srt": dict(QT.const_versions(p.srt_rule))}
            if tt is not None
            else dict(K.SRJ_CONST_VERSIONS if rej else K.SRW_CONST_VERSIONS)
        ),  # §28.6 — srj-2 는 k > 1 일 때만 · §34.8 — 생각 켬은 srt 사전을 더함
        # 판 3 의 answer_check.json·facts.json 은 판 4 에서 measure(respgen.selfrw.answer_check · respgen.selfrw.facts.no_keys)로 올림(§24.4)
        "disposition.json": (
            {
                "mode": "rejection",
                "on_fail": p.on_fail,
                "max_new": p.max_new,
                "seq_len": p.seq_len,
                **(
                    {
                        "teacher": "served" if p.served else "local",
                        "samples": k,
                        "sample_temperature": p.sample_temperature,
                    }
                    if p.teacher or k > 1
                    else {}
                ),
                **(
                    {"teacher_thinking": p.teacher_thinking, "think_max_new": p.think_max_new}
                    if tt is not None
                    else {}
                ),
                **({"think_rule": p.think_rule} if srt2 else {}),
            }
            if rej
            else {
                "on_fail": p.on_fail,
                "facts_keep_min": p.facts_keep_min,
                "max_new": p.max_new,
                "seq_len": p.seq_len,
            }
        ),
    }
    if srt2:
        logs[THINK_LEDGER] = ledger
    return _srw_commit(out, L, partial, bundle, argv, raw, out_rows, outcomes, meas, report, logs, resumed_from,
                       body_rec=body_rec, parents=parents, key_rec=key_rec, name_rec=name_rec, name_rep=name_rep)  # fmt: skip


def _srw_commit(
    out: Path, L: SelfLoaded, partial: Path, bundle: dict[str, Any], argv: list[str], raw: dict[str, Any],
    out_rows: list[dict[str, Any]], outcomes: list[dict[str, Any]], meas: Mapping[str, Any], report: Mapping[str, Any],
    logs: Mapping[str, Any], resumed_from: str | None, *, body_rec: dict[str, Any], parents: list[dict[str, str]], key_rec: str,
    name_rec: str, name_rep: str,
) -> dict[str, Any]:  # fmt: skip
    """selfrw 산출 둘 commit(기록 → 보고) — 모든 모드 같은 순서(판 4 보강 3 에서 run_selfrw 끝을 함수로 뺌 — 바이트 같음)."""
    from . import selfchecks as SC  # noqa: PLC0415

    p = L.p
    # §34.12 ① — 모든 selfrw 갈래의 measure(measures.json 은 content_id 밖 — 기록·보고 바이트 불변)
    meas = {**meas, LEAK_PASSTHROUGH_MEASURE: leak_passthrough(L)}
    rec_dir = partial.parent / "records_out"
    shutil.rmtree(rec_dir, ignore_errors=True)
    F.write_sharded(rec_dir, out_rows)
    w = M.ArtifactWriter(out, tool=TOOL, name=name_rec)
    if rec_dir.is_dir():  # 기록 0 이면 샤드 0 개(types 공통)
        shutil.move(str(rec_dir), str(w.path / "records"))
    logs = dict(logs)
    ledger = logs.pop(THINK_LEDGER, None)
    if ledger is not None:  # §34.13 ⑧ — srt-2 생성 장부(logs/ — content_id 밖)를 사후 검사 전에 씀
        F.write_jsonl_zst(w.path / M.LOGS_DIR / THINK_LEDGER, ledger)
    final_rec = _commit(out, w, "selfrw", SRW["type_records"], name_rec, body_rec, parents, key_rec, L, meas, argv, bundle, raw,
                        lambda d: SC.srw_records_postcheck(d, Path(out)), resumed_from, logs)  # fmt: skip
    rec_cid = M.read_manifest(final_rec)["content_id"]
    rep_parents = [{"role": SRW["records"], "content_id": rec_cid}]
    body_rep = body_for("selfrw", SRW["report"], p, {SRW["records"]: rec_cid})
    key_rep = derivation_key(body_rep, rep_parents, p)
    w2 = M.ArtifactWriter(out, tool=TOOL, name=name_rep)
    F.write_json(w2.path / "report.json", report)
    F.write_jsonl_zst(w2.path / "outcomes.jsonl.zst", outcomes)
    final_rep = _commit(out, w2, "selfrw", SRW["type_report"], name_rep, body_rep, rep_parents, key_rep, L, meas, argv, bundle, raw,
                        lambda d: SC.srw_report_postcheck(d, Path(out)), resumed_from, {})  # fmt: skip
    shutil.rmtree(partial.parent, ignore_errors=True)
    return {SRW["records"]: final_rec.relative_to(out).as_posix(), SRW["report"]: final_rep.relative_to(out).as_posix(),
            "cached": {SRW["records"]: False, SRW["report"]: False}}  # fmt: skip


# ═════════════════════════════ selfgen ═════════════════════════════


def sg_items(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for r in rows:
        h = SR.prompt_head(r)
        assert h is not None  # 시작 전 검사 inputs.selfgen_source 가 막음
        head, orig, dropped = h
        items.append(
            {"id": r["id"], "rec": r, "head": head, "orig": orig, "dropped_turns": dropped}
        )
    return items


def sg_work(L: SelfLoaded) -> Callable[[Any, list[dict[str, Any]]], list[dict[str, Any]]]:
    p = L.p

    def work(e: Any, chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = {it["id"]: {"id": it["id"]} for it in chunk}
        ol = e.count_many([it["orig"] for it in chunk])
        for it, n in zip(chunk, ol, strict=True):
            rows[it["id"]]["orig_len"] = int(n)
        ids = e.render_ids([it["head"] for it in chunk])
        limit = e.max_model_len() - K.SG_MAX_NEW_V1
        fit: list[tuple[dict[str, Any], list[int]]] = []
        for it, x in zip(chunk, ids, strict=True):
            rows[it["id"]]["prompt_tokens"] = len(x)
            if len(x) > limit:
                rows[it["id"]]["skipped"] = "prompt_too_long"
            else:
                fit.append((it, x))
        for a in range(0, len(fit), p.batch):
            part = fit[a : a + p.batch]
            outs = e.generate_ids([(it["id"], x) for it, x in part])
            for (it, _x), o in zip(part, outs, strict=True):
                rows[it["id"]].update(raw=o.text, think=None if o.think is None else list(o.think), n_tokens=o.n_tokens, truncated=o.truncated)  # fmt: skip
        cand = []
        for it, _x in fit:
            x = rows[it["id"]]
            v = SR.accept_gen(x["raw"], x["think"], truncated=bool(x["truncated"]))
            if v.ok and v.text is not None:
                cand.append((it, v.text))
        if cand:
            for (it, _t), n in zip(cand, e.count_many([t for _it, t in cand]), strict=True):
                rows[it["id"]]["new_len"] = int(n)
        return [rows[it["id"]] for it in chunk]

    return work


def sg_record(
    it: Mapping[str, Any],
    new: str,
    *,
    model: Mapping[str, Any],
    engine: Mapping[str, Any],
    p: SelfgenParams,
) -> dict[str, Any]:
    r = it["rec"]
    out = copy.deepcopy(dict(r))
    out["messages"] = [*copy.deepcopy(it["head"]), {"role": "assistant", "content": new}]
    task = out["meta"].get("task")
    if isinstance(task, dict) and task.get("evidence_span") is not None:
        task["evidence_span"] = None
    out["meta"]["selfgen"] = {
        "model": dict(model),
        "rule_ref": K.SG_RULE_ID,
        "turns_ref": K.SG_TURNS_ID,
        "take_ref": K.SG_TAKE_ID,
        "gen": {"temperature": 0, "seed": p.seed, "max_new": K.SG_MAX_NEW_V1},
        "original_sha256": SR.sha(str(it["orig"])),
        "truncated_turns": int(it["dropped_turns"]),
        "engine": dict(engine),
    }
    return out


def _share(n: int, d: int) -> float | None:
    return round(n / d, 6) if d else None


def run_selfgen(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """selfgen 은 판 4 에서도 산출 본문·manifest·도구 키에 판 3 을 적는다(출력 규칙 불변 — tool.toml [compat] 증거, §24.5)."""
    from .run import frozen_contract  # noqa: PLC0415

    with frozen_contract(SELFGEN_CONTRACT_VERSION):
        return _run_selfgen(raw=raw, out=out, bundle=bundle, argv=argv, t0=t0)


def _run_selfgen(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    from . import selfchecks as SC  # noqa: PLC0415

    p = SelfgenParams.model_validate(raw)
    L, found = load("selfgen", p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    parents = [
        {"role": "records", "content_id": L.records.content_id},
        {"role": "model", "content_id": L.model.content_id},
    ]
    body_rec = body_for("selfgen", SG["records"], p)
    key_rec = derivation_key(body_rec, parents, p)
    rows, n_in = sg_selected(L)
    src = str((rows[0].get("meta") or {}).get("source")) if rows else "empty"
    base = src.replace("_", "-")
    name_rec, name_rep = _names(bundle, SG, f"{base}-general-selfgen", f"{base}-selfgen-report")
    hit_rec = F.cached(out, key_rec, name_rec)
    if hit_rec is not None:
        cid = M.read_manifest(hit_rec)["content_id"]
        body_rep = body_for("selfgen", SG["report"], p, {SG["records"]: cid})
        hit_rep = F.cached(
            out, derivation_key(body_rep, [{"role": SG["records"], "content_id": cid}], p), name_rep
        )
        if hit_rep is not None:
            return {SG["records"]: hit_rec.relative_to(out).as_posix(), SG["report"]: hit_rep.relative_to(out).as_posix(),
                    "cached": {SG["records"]: True, SG["report"]: True}}  # fmt: skip
    t_read = time.monotonic()
    partial = Path(out) / "_partial" / key_rec.split(":", 1)[1] / "selfgen"
    partial.mkdir(parents=True, exist_ok=True)
    items = sg_items(rows)
    got, resumed, started, t_ready = run_chunks(L, chunked(items), partial, sg_work(L))
    gens = {x["id"]: x for ch in got for x in ch}
    ej = partial / "engine.json"
    info = F.read_json(ej) if ej.is_file() else {**engine_info_no_start(L), "num_engines": 0}
    info["num_engines"] = started if started else info.get("num_engines", 0)
    rec_engine = {"name": info["name"], "version": info["version"], "batch": p.batch}
    model_id = model_identity(p.generator, p.generator_entry, L)
    dropped = dict.fromkeys(K.SG_DROP_REASONS, 0)
    dropped_rows: list[dict[str, str]] = []
    out_rows: list[dict[str, Any]] = []
    new_lens: list[int] = []
    orig_lens: list[int] = []
    think = generated_n = truncated = 0
    tt = {"records": 0, "turns": 0}
    form_new: Counter[str] = Counter()
    form_old: Counter[str] = Counter()
    for it in items:
        x = gens[it["id"]]
        if it["dropped_turns"]:
            tt["records"] += 1
            tt["turns"] += int(it["dropped_turns"])
        if x.get("skipped") == "prompt_too_long":
            dropped["prompt_too_long"] += 1
            dropped_rows.append({"id": it["id"], "reason": "prompt_too_long"})
            continue
        generated_n += 1
        truncated += int(bool(x["truncated"]))
        v = SR.accept_gen(x["raw"], x.get("think"), truncated=bool(x["truncated"]))
        think += int(v.think_marker)
        if not v.ok:
            assert v.reason is not None
            dropped[v.reason] += 1
            dropped_rows.append({"id": it["id"], "reason": v.reason})
            continue
        assert v.text is not None
        out_rows.append(sg_record(it, v.text, model=model_id, engine=rec_engine, p=p))
        new_lens.append(int(x["new_len"]))
        orig_lens.append(
            int(x["orig_len"])
        )  # 같은 기록의 원 첫 응답(생성 통과 기록만 — 새 응답과 같은 기록 집합)
        for k, b in SR.forms(v.text).items():
            form_new[k] += int(b)
        for k, b in SR.forms(it["orig"]).items():
            form_old[k] += int(b)
    n_ok = len(out_rows)
    counts = {"in": n_in, "taken": len(items), "generated": n_ok, "dropped": dropped}
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas["respgen.selfgen.counts"] = counts
    meas["respgen.selfgen.len_tokens"] = pctl(new_lens)
    meas["respgen.selfgen.len_tokens_original"] = pctl(orig_lens)
    meas["respgen.selfgen.hit_max_share"] = _share(truncated, generated_n)
    meas["respgen.selfgen.truncated_turns"] = tt
    meas["respgen.selfgen.forms"] = {
        "rule": K.GP_RULE_ID,
        "records": n_ok,
        "original": {
            k: _share(form_old[k], n_ok) for k in ("code_fence", "latin_major", "multi_sentence")
        },
        "new": {
            k: _share(form_new[k], n_ok) for k in ("code_fence", "latin_major", "multi_sentence")
        },
    }
    meas["respgen.think_leak"] = think
    meas["respgen.engine"] = info
    meas.update(
        F.sample_measures(
            prefix="respgen",
            sample=_sample(L, n_in, len(items)),
            inputs=[L.records],
            by="기록",
            memory_rule="streaming",
            t0=t0,
            fixed_seconds=round(
                (t_ready or t_read) - t0, 3
            ),  # 입력 읽기 + 엔진 기동(기록 수와 무관)
        )  # fmt: skip
    )
    report = {
        "source": src,
        "counts": counts,
        "truncated_turns": tt,
        "len_tokens": meas["respgen.selfgen.len_tokens"],
        "hit_max_share": meas["respgen.selfgen.hit_max_share"],
        "engine": {
            k: v for k, v in info.items() if k != "num_engines"
        },  # 엔진 수는 실행 열쇠 밖 — 내용(content_id)에 넣지 않음(measure 에만)
    }
    resumed_from = "sha256:" + SR.sha("\n".join(sorted(resumed))) if resumed else None
    logs = {"contract_constants.json": dict(K.SG_CONST_VERSIONS)}
    rec_dir = partial.parent / "records_out"
    shutil.rmtree(rec_dir, ignore_errors=True)
    F.write_sharded(rec_dir, out_rows)
    w = M.ArtifactWriter(out, tool=TOOL, name=name_rec)
    if rec_dir.is_dir():  # 기록 0 이면 샤드 0 개(types 공통)
        shutil.move(str(rec_dir), str(w.path / "records"))
    final_rec = _commit(out, w, "selfgen", SG["type_records"], name_rec, body_rec, parents, key_rec, L, meas, argv, bundle, raw,
                        lambda d: SC.sg_records_postcheck(d, Path(out)), resumed_from, logs)  # fmt: skip
    rec_cid = M.read_manifest(final_rec)["content_id"]
    rep_parents = [{"role": SG["records"], "content_id": rec_cid}]
    body_rep = body_for("selfgen", SG["report"], p, {SG["records"]: rec_cid})
    key_rep = derivation_key(body_rep, rep_parents, p)
    w2 = M.ArtifactWriter(out, tool=TOOL, name=name_rep)
    F.write_json(w2.path / "report.json", report)
    F.write_jsonl_zst(w2.path / "dropped.jsonl.zst", dropped_rows)
    final_rep = _commit(out, w2, "selfgen", SG["type_report"], name_rep, body_rep, rep_parents, key_rep, L, meas, argv, bundle, raw,
                        lambda d: SC.sg_report_postcheck(d, Path(out)), resumed_from, {})  # fmt: skip
    shutil.rmtree(partial.parent, ignore_errors=True)
    return {SG["records"]: final_rec.relative_to(out).as_posix(), SG["report"]: final_rep.relative_to(out).as_posix(),
            "cached": {SG["records"]: False, SG["report"]: False}}  # fmt: skip
