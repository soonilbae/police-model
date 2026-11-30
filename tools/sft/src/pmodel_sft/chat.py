# SPDX-License-Identifier: Apache-2.0
"""채팅 틀 렌더 · 생각 끔 · 손실 가림(docs/tools/sft.md §4 — 구현 회차 S1).

- 공식 렌더 R = 틀 출처 토크나이저의 `apply_chat_template`(transformers — 평가 render-7 과 같은 함수, 생각 끔 인자 `<off_value>=False`, add_generation_prompt 거짓).
- **정본 = 표시 틀**(D2-0045 `{% generation %}`): 계약 상수 표 `tpl-marks-2`(rules/tpl_marks_v2.json — 열쇠 = 공식 틀 글 sha256, 값 = 표시 틀 파일·턴 끝 토큰 글·생성 머리 덧붙임 gen_head_extra).
  표시 틀은 이 모듈의 판 고정 jinja 샌드박스(transformers 와 같은 설정)로 렌더하고, 생성 표시 구간(응답 글 + 턴 끝 토큰)을 문자 구간으로 기록한다.
- **이중 대조**(기록마다): ① 표시 틀 렌더 글(표시는 글을 내지 않음) = 공식 렌더 R(바이트 같음) ② 표시 구간에서 턴 끝 토큰 글을 뺀 응답 문자 구간 =
  **자리표 차분**(공식 틀만 — 응답 하나만 U+E000·턴 번호·U+E001 로 바꾼 기록 **전체**를 렌더해 자리 p_i·뒤 글 F_i 를 얻음)의 구간. 어긋나면 mask_mismatch.
- 〔판 2 — sft.md §42.2〕 **학습 렌더 R′** = R 의 마지막 응답 문자 시작 p 에 표의 `gen_head_extra`(생각 끔 생성 머리의 덧붙임 — 없으면 빈 글)를 끼운 글
  R′ = R[:p] + extra + R[p:] (끼운 글은 손실 밖 — 프롬프트 쪽). 이중 대조 ①② 는 R 위에서, §4.2 접두 검사·토큰화는 R′ 위에서. 판정자 = 틀 sha 열쇠의 표 칸(모델 이름 분기 없음).
- §4.2 접두 검사: 마지막 assistant 턴을 뺀 기록을 add_generation_prompt 참으로 렌더한 글 G 가 R′ 의 접두이고, 마지막 응답 구간이 len(G) 에서 시작.
- 손실 토큰 = 오프셋 대응에서 응답 문자 구간과 한 글자라도 겹치는 토큰 + 그 바로 뒤 턴 끝 토큰(**두 자가 함께 쓰는 한 함수** `loss_mask` — 대조는 문자 구간에서 끝남).
- 〔판 2 — §42.3〕 BOS: R′ 를 add_special_tokens=False 로 인코딩한 id 가 틀 출처 `bos.prefix_ids` 로 시작하지 않을 때만 맨 앞에 한 번 붙임(eval.md §41 ① 같은 규칙) ·
  `template.bos_once` — 첫 len(접두) 개 = 접두이고 그다음이 접두로 다시 시작하지 않음. 〔§42.4 ㉳-나 (ⅱ)〕 `alt_tok_dir`(출발 토크나이저)를 주면 쓰는 기록의 R′ 를
  그 토크나이저로도 인코딩해 id 열이 같은지 잼(`alt_first_diff`). 〔§42.15 ⑩〕 `oracle_labels` — 캐시 가림과 다른 길(자리표 차분 구간 + 자기 오프셋 겹침)의 라벨 오라클.

torch 를 쓰지 않는다. transformers·jinja2 는 함수 안에서만 import 한다(시작 전 검사가 train-hf 인터프리터에서 부름).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RULE = "tpl-marks-2"
RULES_DIR = Path(__file__).resolve().parent / "rules"
MARKS_TABLE = RULES_DIR / "tpl_marks_v2.json"
#: 자리표 표지(사용 영역 밖 — sft.md §4.3 판 2). 기록 글에 있으면 input_invalid
PH_OPEN, PH_CLOSE = "", ""
#: 생각 구간 표지(설계 §5 — 지시학습 자료에 생각 흔적 없음). 판정자 = 이 두 문자열
THINK_MARKS = ("<think>", "</think>")
ROLES = ("system", "user", "assistant")
MESSAGE_KEYS = frozenset({"role", "content"})


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def marks_table() -> dict[str, Any]:
    """TPL_MARKS_V2(tpl-marks-2 — sft.md §42.2) — {rule, entries{공식 틀 sha256: {marked_file, marked_sha256, turn_end, gen_head_extra, covers}}}. 파일 sha 를 대조해 읽음."""
    doc = json.loads(MARKS_TABLE.read_text(encoding="utf-8"))
    for k, e in doc["entries"].items():
        text = (RULES_DIR / e["marked_file"]).read_text(encoding="utf-8")
        if sha256_text(text) != e["marked_sha256"]:
            raise ValueError(f"{RULE} {k[:12]} 의 표시 틀 파일 sha 가 표와 다름")
        if not isinstance(e.get("gen_head_extra"), str):
            raise ValueError(f"{RULE} {k[:12]} 의 gen_head_extra 칸(문자열)이 없음")
    return doc


def marks_ref() -> str:
    """표 전체의 지문(산출 checkpoint.json training.template.marks_ref — 표 파일 + 표시 틀 파일들의 sha256)."""
    doc = json.loads(MARKS_TABLE.read_text(encoding="utf-8"))
    parts = {"table": hashlib.sha256(MARKS_TABLE.read_bytes()).hexdigest()}
    for e in doc["entries"].values():
        parts[e["marked_file"]] = hashlib.sha256(
            (RULES_DIR / e["marked_file"]).read_bytes()
        ).hexdigest()
    return f"{RULE}:" + hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def official_template(tok_dir: Path) -> str | None:
    """틀 출처 토크나이저의 채팅 틀 글 — `chat_template.jinja` 파일(transformers 5 저장 꼴)이 있으면 그것, 아니면 tokenizer_config.json 의 chat_template 문자열.
    없거나 문자열이 아니면(이름 붙은 틀 여럿 등) None."""
    f = tok_dir / "chat_template.jinja"
    if f.is_file():
        return f.read_text(encoding="utf-8")
    try:
        cfg = json.loads((tok_dir / "tokenizer_config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    t = cfg.get("chat_template")
    return t if isinstance(t, str) else None


def thinking_kwargs(thinking: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """생각 끔 틀 인자(sft.md §4.2) — off_method = template_kwarg 면 {off_value: False}, none 이면 {}(생각 모드 없음), 그 밖(system_prompt)은 None(판 1 미구현)."""
    th = thinking or {}
    m = th.get("off_method", "none")
    if m == "template_kwarg" and isinstance(th.get("off_value"), str) and th["off_value"]:
        return {th["off_value"]: False}
    if m in ("none", None):
        return {}
    return None


def structure_problem(rec: Mapping[str, Any]) -> tuple[str, str] | None:
    """기록 꼴(전수 — 렌더 전): (검사 이름, 오류 이름) 또는 None. 글은 돌려주지 않는다(기록 id 만 보고)."""
    msgs = rec.get("messages")
    if not isinstance(msgs, list) or not msgs:
        return ("records.roles", "input_invalid")
    roles = []
    for m in msgs:
        if (
            not isinstance(m, Mapping)
            or not set(m) <= MESSAGE_KEYS
            or not isinstance(m.get("content"), str)
        ):
            return ("records.roles", "input_invalid")
        roles.append(m.get("role"))
    body = roles[1:] if roles[0] == "system" else roles
    if not body or any(r not in ROLES for r in roles) or "system" in body:
        return ("records.roles", "input_invalid")
    for i, r in enumerate(body):
        if r != ("user" if i % 2 == 0 else "assistant"):
            return ("records.roles", "input_invalid")
    if body[-1] != "assistant":
        return ("records.roles", "input_invalid")
    for m in msgs:
        if any(t in m["content"] for t in THINK_MARKS):
            return ("records.no_think", "input_invalid")
    for m in msgs:
        if PH_OPEN in m["content"] or PH_CLOSE in m["content"]:
            return ("template.mask_agrees", "input_invalid")
    for m in msgs:
        if m["role"] == "assistant" and not m["content"].strip():
            return ("records.response_nonempty", "input_invalid")
    return None


def loss_mask(
    offsets: Sequence[tuple[int, int]],
    ids: Sequence[int],
    spans: Sequence[tuple[int, int]],
    turn_end_id: int,
) -> tuple[list[int], int] | None:
    """응답 문자 구간 → 손실 토큰 가림(두 자가 함께 쓰는 한 함수 — sft.md §4.3). 구간과 한 글자라도 겹치는 토큰 + 구간 끝 글자 자리에서 시작하는
    턴 끝 토큰. 반환 (mask, 구간 경계를 걸친 토큰 수) 또는 None(구간 끝 바로 뒤가 턴 끝 토큰이 아님 — mask_mismatch)."""
    mask = [0] * len(ids)
    straddle = 0
    for a, b in spans:
        end_tok = None
        for k, (s, e) in enumerate(offsets):
            if e > s and s < b and e > a:
                mask[k] = 1
                if s < a or e > b:
                    straddle += 1
            if s == b and e > s and end_tok is None:
                end_tok = k
        if end_tok is None or ids[end_tok] != turn_end_id:
            return None
        mask[end_tok] = 1
    return mask, straddle


def bos_once_problem(ids: Sequence[int], prefix: Sequence[int] | None) -> bool:
    """`template.bos_once`(sft.md §42.3): 첫 len(접두) 개 = 접두이고 그다음이 접두로 다시 시작하지 않음([2, 2] 금지). 참 = 문제.
    접두 기록이 없거나(None) 빈 접두면 거짓(대조할 것 없음)."""
    if not prefix:
        return False
    k = len(prefix)
    return list(ids[:k]) != list(prefix) or list(ids[k : 2 * k]) == list(prefix)


def with_bos(ids: list[int], prefix: Sequence[int] | None) -> tuple[list[int], int]:
    """BOS 규칙(eval.md §41 ① · sft.md §42.3): id 가 접두로 시작하지 않을 때만 맨 앞에 한 번 붙임. 반환 (id, 붙인 수)."""
    if not prefix or list(ids[: len(prefix)]) == list(prefix):
        return ids, 0
    return [*prefix, *ids], len(prefix)


@dataclass
class Analysis:
    """기록 하나의 렌더·가림 결과. problem = (검사 이름, 오류 이름) 이면 학습에 쓰지 않음.
    text = 학습 렌더 R′ · raw_ids = R′ 를 add_special_tokens=False 로 인코딩한 그대로(BOS 규칙 전) — ㉳-나 (ⅱ) 재료(산출에 싣지 않음)."""

    problem: tuple[str, str] | None = None
    ids: list[int] | None = None
    mask: list[int] | None = None
    n_loss: int = 0
    straddle: int = 0
    trimmed: bool = False
    text: str | None = None
    raw_ids: list[int] | None = None

    @property
    def n_tokens(self) -> int:
        return len(self.ids or ())


class Renderer:
    """틀 출처 토크나이저 하나의 렌더·가림. tok_dir = 틀 출처의 tokenizer/, thinking = 틀 출처 선언의 thinking, entry = 틀 표(tpl-marks-2)의 그 틀 줄.
    marked_text 를 주면 표 파일 대신 그 표시 틀로(시험 — 표시를 옮긴 사본 음성 대조) · gen_head_extra 를 주면 표 칸 대신(시험 — 빈 글 음성 대조).
    bos_prefix = 틀 출처 checkpoint.json bos.prefix_ids(None = 기록 없음 — 붙이지도 대조하지도 않음, sft.md §42.3) ·
    alt_tok_dir = ㉳-나 (ⅱ) 의 출발(init) 토크나이저(병합 규칙이 틀 출처와 다를 때만 — sft.md §42.4) ·
    always_bos = 시험 손잡이 bos_twice(「늘 접두를 붙이는」 대역 — template.bos_once 음성 대조)."""

    def __init__(
        self,
        tok_dir: Path,
        thinking: Mapping[str, Any] | None,
        entry: Mapping[str, Any],
        *,
        marked_text: str | None = None,
        gen_head_extra: str | None = None,
        bos_prefix: Sequence[int] | None = None,
        alt_tok_dir: Path | None = None,
        always_bos: bool = False,
    ) -> None:
        from transformers import AutoTokenizer  # noqa: PLC0415 — train-hf 이미지에만 있는 의존

        self.tok = AutoTokenizer.from_pretrained(str(tok_dir))
        extra = entry.get("gen_head_extra", "") if gen_head_extra is None else gen_head_extra
        self.extra = str(extra)
        self.bos_prefix = [int(x) for x in bos_prefix] if bos_prefix is not None else None
        self.always_bos = always_bos
        self.alt_tok = (
            AutoTokenizer.from_pretrained(str(alt_tok_dir)) if alt_tok_dir is not None else None
        )
        kw = thinking_kwargs(thinking)
        if kw is None:
            raise ValueError("생각 끄는 법이 template_kwarg·none 이 아님(판 1 미구현)")
        self.kwargs = kw
        self.turn_end = str(entry["turn_end"])
        tid = self.tok.convert_tokens_to_ids(self.turn_end)
        if not isinstance(tid, int) or tid < 0 or tid == self.tok.unk_token_id:
            raise ValueError(f"턴 끝 토큰 글 {self.turn_end!r} 이 토크나이저의 토큰 하나가 아님")
        self.turn_end_id = tid
        #: 특수 토큰 글(special = true 인 추가 토큰 — <|im_start|>·<|im_end|>·<|endoftext|> …). 기록 글에 있으면 진짜 특수 토큰으로 토큰화돼
        #: 응답 중간 턴 끝을 가르치거나 턴을 주입하므로 거부(records.no_special_tokens — 2026-11-21 data-engineer 검증 지적, 설계 범위 안 더함)
        self.special_texts = sorted(
            {
                str(t.content)
                for t in self.tok.added_tokens_decoder.values()
                if getattr(t, "special", False)
            }
        )
        text = (
            marked_text
            if marked_text is not None
            else (RULES_DIR / str(entry["marked_file"])).read_text(encoding="utf-8")
        )
        self._marked, self._tracker = _compile_marked(text)

    # ── 렌더 ──
    def official(self, msgs: Sequence[Mapping[str, Any]], gen: bool) -> str:
        return str(
            self.tok.apply_chat_template(
                list(msgs), tokenize=False, add_generation_prompt=gen, **self.kwargs
            )
        )

    def marked(self, msgs: Sequence[Mapping[str, Any]]) -> tuple[str, list[tuple[int, int]]]:
        """표시 틀 렌더 → (글, 생성 표시 구간[(시작, 끝)] — 문자 자리). 틀 인자는 공식 렌더와 같게(특수 토큰 이름 · 생각 끔)."""
        blocks: list[str] = []
        spans: list[tuple[int, int]] = []
        kw = {
            **{k: v for k, v in self.tok.special_tokens_map.items()},
            **self.kwargs,
        }
        with self._tracker(blocks, spans):
            for b in self._marked.generate(
                messages=list(msgs), tools=None, documents=None, add_generation_prompt=False, **kw
            ):
                blocks.append(b)
        return "".join(blocks), spans

    def placeholder_spans(
        self, msgs: Sequence[Mapping[str, Any]], full: str
    ) -> list[tuple[int, int]] | None:
        """자리표 차분(sft.md §4.3 판 2 — 공식 틀만): assistant 턴 i 마다 응답만 U+E000·i·U+E001 로 바꾼 기록 전체를 렌더해 응답 문자 구간을 얻음.
        조건 하나라도 어기면 None."""
        out = []
        for i, m in enumerate(msgs):
            if m["role"] != "assistant":
                continue
            z = f"{PH_OPEN}{i}{PH_CLOSE}"
            alt = [dict(x) for x in msgs]
            alt[i]["content"] = z
            zr = self.official(alt, False)
            if zr.count(z) != 1:
                return None
            p = zr.index(z)
            tail = zr[p + len(z) :]
            if full[:p] != zr[:p] or not full.endswith(tail) or len(full) - len(tail) < p:
                return None
            end = len(full) - len(tail)
            if full[end : end + len(self.turn_end)] != self.turn_end:
                return None
            out.append((p, end))
        return out

    # ── 기록 하나 ──
    def analyze(self, rec: Mapping[str, Any]) -> Analysis:
        sp = structure_problem(rec)
        if sp is not None:
            return Analysis(problem=sp)
        if any(t in m["content"] for m in rec["messages"] for t in self.special_texts):
            return Analysis(problem=("records.no_special_tokens", "input_invalid"))
        msgs = [{"role": m["role"], "content": m["content"]} for m in rec["messages"]]
        r = self.official(msgs, False)
        mtext, mspans = self.marked(msgs)
        n_asst = sum(1 for m in msgs if m["role"] == "assistant")
        te = len(self.turn_end)
        # ① 표시가 글을 바꾸지 않음 · 표시 구간 = assistant 턴마다 하나 · 구간 끝이 턴 끝 토큰 글
        if (
            mtext != r
            or len(mspans) != n_asst
            or any(r[b - te : b] != self.turn_end for _a, b in mspans)
        ):
            return Analysis(problem=("template.mask_agrees", "mask_mismatch"))
        resp = [(a, b - te) for a, b in mspans]
        # 학습 렌더 R′(§42.2) — 마지막 응답 앞에 gen_head_extra 를 손실 밖으로 끼움(마지막 구간만 그 길이만큼 밂)
        rp, resp_p = self.prime(r, resp)
        # §4.2 — 학습 렌더의 손실 밖 머리 = 평가 render-7 의 생성 직전 프롬프트(마지막 응답이 len(G) 에서 시작) — R′ 위에서
        g = self.official(msgs[:-1], True)
        if not rp.startswith(g) or resp_p[-1][0] != len(g):
            return Analysis(problem=("template.prefix_consistent", "template_not_prefix"))
        # ② 자리표 차분 = 표시 구간(R 위에서)
        if self.placeholder_spans(msgs, r) != resp:
            return Analysis(problem=("template.mask_agrees", "mask_mismatch"))
        enc = self.tok(rp, add_special_tokens=False, return_offsets_mapping=True)
        raw = [int(t) for t in enc["input_ids"]]
        offs = [(int(s), int(e)) for s, e in enc["offset_mapping"]]
        lm = loss_mask(offs, raw, resp_p, self.turn_end_id)
        if lm is None:
            return Analysis(problem=("template.mask_agrees", "mask_mismatch"))
        mask, straddle = lm
        # BOS(§42.3) — 접두로 시작하지 않을 때만 한 번(붙인 자리는 손실 밖) · template.bos_once
        ids, added = with_bos(raw, self.bos_prefix)
        if self.always_bos and self.bos_prefix:  # 시험 손잡이 bos_twice — 늘 붙이는 대역
            ids, added = [*self.bos_prefix, *raw], len(self.bos_prefix)
        mask = [0] * added + mask
        if bos_once_problem(ids, self.bos_prefix):
            return Analysis(problem=("template.bos_once", "template_not_prefix"))
        n_loss = sum(mask[1:])  # 위치 0 은 표지 없음(한 칸 밀기)
        if n_loss == 0:
            return Analysis(problem=("records.response_nonempty", "input_invalid"))
        orig = [m["content"] for m in msgs if m["role"] == "assistant"]
        trimmed = any(r[a:b] != o for (a, b), o in zip(resp, orig, strict=True))
        return Analysis(
            ids=ids,
            mask=mask,
            n_loss=n_loss,
            straddle=straddle,
            trimmed=trimmed,
            text=rp,
            raw_ids=raw,
        )

    def prime(self, r: str, resp: Sequence[tuple[int, int]]) -> tuple[str, list[tuple[int, int]]]:
        """R′ = R[:p] + gen_head_extra + R[p:](p = 마지막 응답 문자 시작) · 응답 구간(마지막만 끼운 길이만큼 밂). 덧붙임이 빈 글이면 R 그대로(sft.md §42.2)."""
        out = [(int(a), int(b)) for a, b in resp]
        if not self.extra or not out:
            return r, out
        p = out[-1][0]
        n = len(self.extra)
        out[-1] = (p + n, out[-1][1] + n)
        return r[:p] + self.extra + r[p:], out

    def prompt_text(self, msgs: Sequence[Mapping[str, Any]]) -> str:
        """생성 프롬프트 G(평가 render-7 꼴 — 마지막 응답 앞까지, add_generation_prompt 참 · 생각 끔). R′ 의 손실 밖 접두와 같은 글(§4.2)."""
        return self.official(list(msgs)[:-1], True)

    def alt_first_diff(self, a: Analysis) -> int | None:
        """㉳-나 (ⅱ)(sft.md §42.4): R′ 를 출발 토크나이저로 인코딩한 id 열이 틀 출처 것과 같으면 None, 다르면 다른 첫 자리(글은 돌려주지 않음)."""
        assert self.alt_tok is not None and a.text is not None and a.raw_ids is not None
        other = [int(t) for t in self.alt_tok(a.text, add_special_tokens=False)["input_ids"]]
        if other == a.raw_ids:
            return None
        return next(
            (i for i, (x, y) in enumerate(zip(other, a.raw_ids, strict=False)) if x != y),
            min(len(other), len(a.raw_ids)),
        )

    def oracle_labels(self, rec: Mapping[str, Any]) -> dict[str, Any] | None:
        """점검 ⑩ 의 독립 오라클(sft.md §42.15 (나)) — 캐시 가림을 만든 길(표시 틀 구간 + loss_mask)과 **다른 길**: 공식 틀 렌더 R 의 자리표 차분 구간을
        R′ 로 옮기고, 토크나이저 오프셋에서 그 구간과 겹치는 토큰 + 구간 끝 글자에서 시작하는 턴 끝 토큰을 라벨 자리로 둔다(loss_mask 를 부르지 않음).
        반환 {ids(BOS 규칙 뒤), labels(라벨 자리 — 기록 첫 자리 제외), extra(gen_head_extra 토큰 자리), prefix(BOS 접두 자리)} 또는 None(구간을 못 얻음)."""
        msgs = [{"role": m["role"], "content": m["content"]} for m in rec["messages"]]
        r = self.official(msgs, False)
        spans = self.placeholder_spans(msgs, r)
        if not spans:
            return None
        rp, sp = self.prime(r, spans)
        enc = self.tok(rp, add_special_tokens=False, return_offsets_mapping=True)
        raw = [int(t) for t in enc["input_ids"]]
        offs = [(int(s), int(e)) for s, e in enc["offset_mapping"]]
        ids, added = with_bos(raw, self.bos_prefix)
        lab: set[int] = set()
        for a, b in sp:
            for k, (s0, e0) in enumerate(offs):
                overlap = e0 > s0 and s0 < b and e0 > a  # 응답 글과 한 글자라도 겹침
                turn_end = (
                    s0 == b and e0 > s0 and raw[k] == self.turn_end_id
                )  # 구간 끝에서 시작하는 턴 끝
                if overlap or turn_end:
                    lab.add(k + added)
        extra: set[int] = set()
        if self.extra:
            p1 = sp[-1][0]
            p0 = p1 - len(self.extra)
            extra = {
                k + added for k, (s0, e0) in enumerate(offs) if e0 > s0 and s0 < p1 and e0 > p0
            }
        lab.discard(0)
        k = len(self.bos_prefix or [])
        return {
            "ids": ids,
            "labels": sorted(lab),
            "extra": sorted(extra),
            "prefix": list(range(k)) if k and ids[:k] == self.bos_prefix else [],
        }


def _compile_marked(text: str) -> tuple[Any, Any]:
    """표시 틀을 transformers apply_chat_template 와 같은 jinja 설정(ImmutableSandboxedEnvironment · trim_blocks · lstrip_blocks · loopcontrols ·
    tojson · raise_exception · strftime_now)으로 컴파일하고, `{% generation %}` 구간을 문자 자리로 기록하는 확장을 붙인다(판 고정 — 이 도구의 사본)."""
    import json as _json  # noqa: PLC0415
    from contextlib import contextmanager  # noqa: PLC0415
    from datetime import datetime  # noqa: PLC0415

    import jinja2  # noqa: PLC0415
    import jinja2.ext  # noqa: PLC0415
    import jinja2.nodes  # noqa: PLC0415
    from jinja2.sandbox import ImmutableSandboxedEnvironment  # noqa: PLC0415

    state: dict[str, Any] = {"blocks": None, "spans": None}

    class Gen(jinja2.ext.Extension):
        tags = {"generation"}  # noqa: RUF012

        def parse(self, parser: Any) -> Any:
            lineno = next(parser.stream).lineno
            body = parser.parse_statements(("name:endgeneration",), drop_needle=True)
            return jinja2.nodes.CallBlock(self.call_method("_mark"), [], [], body).set_lineno(
                lineno
            )

        def _mark(self, caller: Any) -> str:
            rv = caller()
            if state["spans"] is not None:
                start = len("".join(state["blocks"]))
                state["spans"].append((start, start + len(rv)))
            return rv

    def raise_exception(message: str) -> None:
        raise jinja2.exceptions.TemplateError(message)

    def tojson(
        x: Any,
        ensure_ascii: bool = False,
        indent: Any = None,
        separators: Any = None,
        sort_keys: bool = False,
    ) -> str:
        return _json.dumps(
            x, ensure_ascii=ensure_ascii, indent=indent, separators=separators, sort_keys=sort_keys
        )

    def strftime_now(fmt: str) -> str:
        return datetime.now().strftime(fmt)

    env = ImmutableSandboxedEnvironment(
        trim_blocks=True, lstrip_blocks=True, extensions=[Gen, jinja2.ext.loopcontrols]
    )
    env.filters["tojson"] = tojson
    env.globals["raise_exception"] = raise_exception
    env.globals["strftime_now"] = strftime_now

    @contextmanager
    def tracker(blocks: list[str], spans: list[tuple[int, int]]) -> Any:
        state["blocks"], state["spans"] = blocks, spans
        try:
            yield
        finally:
            state["blocks"], state["spans"] = None, None

    return env.from_string(text), tracker
