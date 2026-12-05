# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0912 — 모듈 한 글자 별칭(F·SV·QP), 응답 갈래를 한 함수에서
"""`qverify` 끝점 층(respgen.md §35.11 ① ⑤ ⑥ — 구현 회차 R-qg2): 형식 사전 점검 · 요청 몸통 · 덩이 단위 전송과 부분 산출(이어 받기).

- 전송은 `served.py`(§29 — eval 과 같은 바이트의 사본, 이 회차에 고치지 않음)의 `Client.chat` 하나를 요청마다 부름. 문맥 초과(400) = 결측 `length` ·
  전송 실패(재요청을 다 씀·그 밖 4xx) = 결측 `connect` · 401/403 = 실행을 멈춤(endpoint_auth_failed). 연속 결측 `connect` 가
  `abort_after_consecutive_failures` 에 닿으면 endpoint_unavailable(다 쓴 덩이는 부분 산출에 남아 같은 명령이 이어 받음).
- 장부 줄(산출 calls 샤드 — 내용)은 결정적 칸만: 요청(끝점 서빙 이름 `model` 뺀 몸통 — 기계 값) · 그 sha256 · 원응답(본문·추론 글·종료 사유·도구 인자) · 사용량.
  전송 재요청 수·지연 시간은 기계에 따라 달라 장부에 넣지 않음.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import _frame as F
from . import qvprompt as QP
from . import runcost as RC
from . import served as SV
from . import served_auth as SA

#: 덩이 크기(요청 수) — 다 쓴 덩이 단위로 부분 산출에 원자적으로 씀
QV_CHUNK_V1 = 64
#: 결측 다시 보내기의 씨앗 걸음(같은 요청을 「다음 씨앗」으로 — §35.11 ⑤): 씨앗 = 원 씨앗 + 걸음 × (시도 − 1)
RETRY_SEED_STEP = 1000
MISSING_STATUSES = ("length", "empty", "form", "connect")


@dataclass(frozen=True)
class Req:
    id: str
    kind: str  # blind | uniq | axis.<축> | probe
    unit: str  # 후보 id(probe 는 "probe")
    attempt: int
    seed: int
    prompt: str


def request_core(req: Req, *, p: Any, structured: str, pack: Any = None) -> dict[str, Any]:
    """요청 몸통에서 기계 값(끝점 서빙 이름)을 뺀 칸 — 장부·sha 의 재료(사후 검사가 끝점 없이 다시 지음).
    pack = 구조 출력 이름·스키마 묶음(SCHEMA_NAME·SCHEMAS 를 가진 모듈) — 없으면 qverify 의 qvprompt(R-qg3 qanswer 는 qaprompt)."""
    pk = QP if pack is None else pack
    m = p.model
    body: dict[str, Any] = {
        "messages": [{"role": "user", "content": req.prompt}],
        "temperature": float(p.verify.temperature),
        "top_p": 1.0,
        "max_tokens": int(p.verify.max_tokens),
        "seed": int(req.seed),
        "n": 1,
    }
    rf = {
        k: v
        for k, v in dict((m.request_fields if m is not None else None) or {}).items()
        if k != "reasoning_effort"
    }
    body.update(SV.extra_body(m.chat_template_kwargs if m is not None else None, rf))
    body["reasoning_effort"] = p.verify.effort  # 등록부 값을 덮음(§35.11 ① ②)
    name = pk.SCHEMA_NAME[req.kind]
    schema = pk.SCHEMAS[req.kind]
    if structured == "json_schema":
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": name, "schema": schema, "strict": True},
        }
    elif structured == "tool":
        body["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": "검토 결과를 이 꼴로 냄",
                    "parameters": schema,
                },
            }
        ]
        body["tool_choice"] = {"type": "function", "function": {"name": name}}
    else:  # pragma: no cover — 형식 사전 점검이 둘 가운데 하나로 고정
        raise ValueError(f"모르는 구조 출력 꼴 {structured!r}")
    return body


def core_sha(core: Mapping[str, Any]) -> str:
    return QP.sha(QP.canon(core))


def _usage(raw: Mapping[str, Any]) -> dict[str, Any] | None:
    u = raw.get("usage")
    if not isinstance(u, Mapping):
        return None
    det = (
        u.get("completion_tokens_details")
        if isinstance(u.get("completion_tokens_details"), Mapping)
        else {}
    )
    rt = det.get("reasoning_tokens") if det else None
    return {
        "prompt_tokens": u.get("prompt_tokens"),
        "completion_tokens": u.get("completion_tokens"),
        "reasoning_tokens": rt,
    }


def response_of(raw: Mapping[str, Any]) -> dict[str, Any]:
    ch = sorted(raw.get("choices") or [], key=lambda c: int(c.get("index") or 0))
    c = ch[0] if ch else {}
    m = c.get("message") or {}
    th = m.get("reasoning_content")
    if th is None:
        th = m.get("reasoning")
    tc = m.get("tool_calls") or []
    args = None
    if tc and isinstance(tc[0], Mapping):
        fn = tc[0].get("function") or {}
        args = fn.get("arguments")
        if args is not None and not isinstance(args, str):
            args = json.dumps(args, ensure_ascii=False)
    return {
        "content": str(m.get("content") or ""),
        "reasoning": th if isinstance(th, str) and th.strip() else None,
        "finish_reason": c.get("finish_reason"),
        "tool_arguments": args,
    }


def payload_text(row: Mapping[str, Any], structured: str) -> str:
    r = row.get("response") or {}
    if structured == "tool":
        return str(r.get("tool_arguments") or "")
    return str(r.get("content") or "")


def transport_status(resp: Mapping[str, Any], structured: str) -> str:
    if resp.get("finish_reason") == "length":
        return "length"
    if not payload_text({"response": resp}, structured).strip():
        return "empty"
    return "ok"


def parse_payload(
    row: Mapping[str, Any], structured: str, pack: Any = None
) -> dict[str, Any] | None:
    """장부 줄 → 구조 출력 객체(스키마의 필수 칸이 문자열·목록인지까지) — 실패면 None(결측 `form`). pack = request_core 와 같음."""
    if row.get("status") != "ok":
        return None
    t = payload_text(row, structured).strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("{") :] if "{" in t else t
    try:
        v = json.loads(t)
    except (ValueError, TypeError):
        return None
    if not isinstance(v, dict):
        return None
    sc = (QP if pack is None else pack).SCHEMAS[str(row.get("kind"))]
    for k in sc["required"]:
        want = sc["properties"][k]["type"]
        if want == "string" and not isinstance(v.get(k), str):
            return None
        if want == "array" and not isinstance(v.get(k), list):
            return None
    return v


class Sender:
    """끝점 하나 — 요청 몸통을 짓고 보내 장부 줄을 냄(스레드 안전). abort 는 연속 `connect` 결측 상한."""

    def __init__(
        self, client: Any, ep: SV.Endpoint, p: Any, structured: str, pack: Any = None
    ) -> None:
        self.client, self.ep, self.p, self.structured, self.pack = client, ep, p, structured, pack
        self.lock = threading.Lock()
        self.streak = 0
        self.aborted = False

    def body(self, req: Req) -> tuple[dict[str, Any], dict[str, Any]]:
        core = request_core(req, p=self.p, structured=self.structured, pack=self.pack)
        return core, {"model": self.ep.model, **core}

    def one(self, req: Req) -> dict[str, Any]:
        if req.kind == "probe":
            RC.ATTEMPT.probe()  # 형식 사전 점검 호출(장부 밖 — 실행 기록 비용 줄 probe_calls)
        core, body = self.body(req)
        row: dict[str, Any] = {"id": req.id, "kind": req.kind, "unit": req.unit, "attempt": req.attempt, "seed": req.seed,
                               "request": core, "request_sha256": core_sha(core)}  # fmt: skip
        try:
            res = self.client.chat(body)
        except SV.PromptTooLongError:
            row.update(status="length", response=None, usage=None, transport="prompt_too_long")
            self._ok()
            return row
        except SV.ServedError as e:
            if SA.stops_run(e):  # 인증 거부(+ gcp 끝점의 토큰 발급 거부·자격 증명 — §35.34)는 실행을 세움
                raise
            row.update(status="connect", response=None, usage=None, transport=e.error)
            self._bad()
            return row
        resp = response_of(res.raw)
        row.update(
            status=transport_status(resp, self.structured),
            response=resp,
            usage=_usage(res.raw),
            transport="ok",
        )
        self._ok()
        return row

    def _ok(self) -> None:
        with self.lock:
            self.streak = 0

    def _bad(self) -> None:
        with self.lock:
            self.streak += 1
            if self.streak >= int(self.p.verify.abort_after_consecutive_failures):
                self.aborted = True

    def many(self, reqs: Sequence[Req]) -> list[dict[str, Any]]:
        n = max(1, min(self.ep.max_concurrency, len(reqs) or 1))
        if n == 1:
            return [self.one(r) for r in reqs]
        with ThreadPoolExecutor(max_workers=n) as ex:
            return list(ex.map(self.one, reqs))


def run_phase(
    sender: Sender, reqs: Sequence[Req], partial: Path
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """덩이 단위 전송 — 다 쓴 덩이는 부분 산출에서 읽음(요청 sha 까지 같아야 — 아니면 다시 보냄). → (호출 id → 장부 줄, 이어 받은 덩이 이름)."""
    groups = [list(reqs[i : i + QV_CHUNK_V1]) for i in range(0, len(reqs), QV_CHUNK_V1)]
    partial.mkdir(parents=True, exist_ok=True)
    out: dict[str, dict[str, Any]] = {}
    resumed: list[str] = []
    for k, g in enumerate(groups):
        path = partial / f"chunk_{k:06d}.jsonl.zst"
        got = _read(path, g, sender)
        if got is not None:
            resumed.append(f"{partial.name}/{path.name}")
            RC.ATTEMPT.verify_resumed(got)
        else:
            RC.ATTEMPT.verify_dispatch()
            got = sender.many(g)
            RC.ATTEMPT.verify_returned(
                got
            )  # 끊겨도 보낸 호출은 셈(부분 산출에 안 적혀 recorded 가 모자람 → complete false)
            if sender.aborted:
                raise F.Fail("endpoint_unavailable",
                             f"끝점 전송이 연속 {sender.p.verify.abort_after_consecutive_failures} 번 실패했습니다(연결·요청 거부) — 서버를 확인한 뒤 같은 명령"
                             "(다 쓴 덩이는 부분 산출에 남아 다시 보내지 않음)", "endpoint.transport")  # fmt: skip
            F.write_jsonl_zst(path, got)
            RC.ATTEMPT.verify_recorded()
        out.update({x["id"]: x for x in got})
    return out, resumed


def _read(path: Path, g: Sequence[Req], sender: Sender) -> list[dict[str, Any]] | None:
    if not path.is_file():
        return None
    try:
        rows = [json.loads(x) for _, x in F.read_lines(path)]
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if [x.get("id") for x in rows] != [r.id for r in g]:
        return None
    if any(
        x.get("request_sha256") != core_sha(sender.body(r)[0]) for x, r in zip(rows, g, strict=True)
    ):
        return None
    return rows


# ───────────────────────────── 형식 사전 점검 ─────────────────────────────


@dataclass
class Probe:
    structured: str
    served: dict[str, Any]


def probe(p: Any, *, env: Mapping[str, str] | None = None, client_factory: Callable[[SV.Endpoint], Any] | None = None,
          command: str = "qverify") -> tuple[Probe | None, list[F.Finding]]:  # fmt: skip
    """§35.11 ① — 실호출 probe_calls 개. ① 모델 ID = 등록부 repo · 문맥 상한 = 끝점 표 max_len ② reasoning_effort 최상위(요청 몸통이 늘 넣음)
    ③ 추론 글과 본문이 갈림(reasoning 이 비지 않고 구조 출력 본문이 비지 않음) ④ 구조 출력 = json_schema → 안 되면 tool(되는 것 하나로 고정)
    ⑤ max_tokens = verify_max_tokens(요청 몸통) ⑥ served{endpoint_model, max_len, models_sha256}. 하나라도 실패 → verify_probe_failed.
    〔§35.34 ④ · qv-vx-1〕 gcp 끝점: ① 의 대조 이름 = 끝점 표 serves_repo(있으면) · 목록은 선언값(models 를 부르지 않음) · served 에 auth·models_source·endpoint_fp·auth_lib."""

    def fail(what: str) -> tuple[None, list[F.Finding]]:
        return None, [F.Finding("verify.probe", "verify_probe_failed",
                                f"끝점 형식 점검 실패: {what} — 끝점 모델 ID·문맥 상한·추론 분리·구조 출력을 확인하고 pmodel.toml 끝점 표를 맞춘 뒤 같은 명령")]  # fmt: skip

    try:
        ep = SA.endpoint_from_env(command, env)
    except SV.ServedError as e:
        return None, [F.Finding(e.item, e.error, e.message)]
    c = client_factory(ep) if client_factory else SA.client(ep)
    try:
        models = c.models()
    except SV.ServedError as e:
        return None, [F.Finding(e.item, e.error, e.message)]
    rows = [r for r in (models.get("data") or []) if isinstance(r, Mapping)]
    repo = p.model.repo if p.model is not None else None
    if SA.repo_of(ep) != repo:
        return fail(f"① 끝점 표 {'serves_repo' if SA.is_gcp(ep) else 'model'} {SA.repo_of(ep)!r} ≠ 등록부 repo {repo!r}")
    row = next((r for r in rows if r.get("id") == ep.model), None)
    if row is None:
        return fail(f"① /v1/models 에 {ep.model!r} 이 없음(받은 {[r.get('id') for r in rows][:3]})")
    if row.get("max_model_len") != ep.max_len:
        return fail(f"① 문맥 상한 {row.get('max_model_len')!r} ≠ 끝점 표 max_len {ep.max_len}")
    models_sha = QP.sha(
        QP.canon(sorted([[r.get("id"), r.get("max_model_len")] for r in rows], key=str))
    )
    why = []
    for mode in QP.STRUCTURED_MODES:
        s = Sender(c, ep, p, mode)
        bad = None
        for i in range(int(p.verify.probe_calls)):
            req = Req(
                f"probe:{mode}#{i + 1}",
                "probe",
                "probe",
                1,
                7 + i,
                QP.prompt("probe", QP.PROBE_VISIBLE, QP.PROBE_SOURCE),
            )
            try:
                row_ = s.one(req)
            except SV.ServedError as e:
                return None, [F.Finding("verify.probe", e.error, e.message)]
            resp = row_.get("response") or {}
            if row_["status"] != "ok":
                bad = f"{mode} 호출 {i + 1}: {row_['status']}({row_.get('transport')})"
                break
            if not resp.get("reasoning"):
                bad = f"③ {mode} 호출 {i + 1}: 추론 글(reasoning_content)이 비었음 — 추론이 본문과 갈리지 않음"
                break
            v = parse_payload(row_, mode)
            if v is None or not str(v.get("answer") or "").strip():
                bad = f"④ {mode} 호출 {i + 1}: 구조 출력이 스키마에 맞지 않음"
                break
        if bad is None:
            return Probe(
                mode,
                {"endpoint_model": ep.model, "max_len": ep.max_len, "models_sha256": models_sha, **SA.served_extra(ep)},
            ), []
        why.append(bad)
    return fail("; ".join(why))
