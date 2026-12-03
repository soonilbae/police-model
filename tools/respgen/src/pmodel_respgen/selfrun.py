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
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import SELFGEN_CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import _frame as F
from . import consts as K
from . import inputs as I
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
        try:
            self.ep = SV.endpoint_from_env()
            self.client = SV.Client(self.ep)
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
                out.append({"skipped": "prompt_too_long", "http": {"tries": r.tries, "latency_ms": r.latency_ms}})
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

        try:
            ep = SV.endpoint_from_env()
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
) -> tuple[list[list[dict[str, Any]]], list[str], int, float | None]:
    """덩이 생성 — 다 쓴 덩이는 부분 산출에서 읽고, 남은 덩이를 엔진 일꾼들이 덩이 번호 순으로 가져가 처리. → (덩이별 줄, 이어 받은 덩이 이름, 띄운 엔진 수)."""
    paths = [partial / f"chunk_{k:06d}.jsonl.zst" for k in range(len(chunks))]
    done: list[list[dict[str, Any]] | None] = []
    resumed: list[str] = []
    for k, ch in enumerate(chunks):
        got = _read_chunk(paths[k], [it["id"] for it in ch])
        done.append(got)
        if got is not None:
            resumed.append(paths[k].name)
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
            try:
                while True:
                    with lock:
                        if errors or not queue:
                            return
                        k = queue.pop(0)
                    if e is None:
                        e = make_engine(L, device)
                        with lock:
                            ready.append(time.monotonic())
                        info = {**e.info(), "num_engines": started}
                        with lock:
                            ej = partial / "engine.json"
                            if not ej.is_file():
                                F.write_json(ej.with_name("engine.json.tmp"), info)
                                ej.with_name("engine.json.tmp").replace(ej)
                    rows = work(e, chunks[k])
                    F.write_jsonl_zst(paths[k], rows)  # 원자적(임시 파일 → 이름 바꾸기)
                    with lock:
                        done[k] = rows
            except BaseException as x:  # noqa: BLE001 — 일꾼의 실패를 부르는 쪽으로 넘김(다른 일꾼은 다음 덩이를 가져가지 않음)
                with lock:
                    errors.append(x)
            finally:
                if e is not None:
                    e.close()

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
    return {
        "raw": o.text,
        "think": None if o.think is None else list(o.think),
        "n_tokens": o.n_tokens,
        "truncated": o.truncated,
    }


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
                limit = e.max_model_len() - int(
                    p.max_new
                )  # rw-ctx-1 과 같은 셈(교사 모드 = 교사 문맥)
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
    return out


def srw_kept(r: Mapping[str, Any], reason: str) -> dict[str, Any]:
    out = copy.deepcopy(dict(r))
    out["meta"]["selfrw"] = {"applied": False, "reason": reason}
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


def run_selfrw(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    from . import selfchecks as SC  # noqa: PLC0415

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
    items = srw_items(L, rows)
    chunks = chunked(items)
    got, resumed, started, t_ready = run_chunks(L, chunks, partial, srw_work(L))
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
            out_rows.append(srw_record(r, new, kind, model=model_id, engine=rec_engine, p=p,  # type: ignore[arg-type]
                                       student=student_id, sample_index=chosen if k > 1 else None))  # fmt: skip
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
        outcomes.append({"id": r["id"], "kind": kind, "applied": False, "reason": reason})
        if disp == "kept_original":
            out_rows.append(srw_kept(r, reason))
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
    resumed_from = "sha256:" + SR.sha("\n".join(sorted(resumed))) if resumed else None
    logs = {
        "contract_constants.json": (
            {**K.SRJ_CONST_VERSIONS, "rule": K.SRJ2_RULE_ID}
            if rej and k > 1
            else dict(K.SRJ_CONST_VERSIONS if rej else K.SRW_CONST_VERSIONS)
        ),  # §28.6 — srj-2 는 k > 1 일 때만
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
    rec_dir = partial.parent / "records_out"
    shutil.rmtree(rec_dir, ignore_errors=True)
    F.write_sharded(rec_dir, out_rows)
    w = M.ArtifactWriter(out, tool=TOOL, name=name_rec)
    if rec_dir.is_dir():  # 기록 0 이면 샤드 0 개(types 공통)
        shutil.move(str(rec_dir), str(w.path / "records"))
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
