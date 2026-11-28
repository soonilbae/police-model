# SPDX-License-Identifier: Apache-2.0
"""판 3 손실 경로(docs/tools/cpt.md §15.5·§15.6 — 구현 회차 C2): 문서 경계 마스킹 · 융합 손실(로짓 소프트캡 포함) · 마스킹 자기 점검.

한 장 경로(`hf.train`)와 분할 경로(`fsdp._worker`)가 **같은 함수**를 부른다 — 두 경로의 손실 정의가 갈라지지 않게.
torch·transformers 는 함수 안에서만 import 한다(공통 §A2 — checks 가 이 모듈의 상수를 torch 없이 읽음).

손실 정의(판 3 경로 — `loss_mode = "sum"`): 한 걸음의 손실 = Σ(표지별 교차 엔트로피) ÷ 그 걸음의 유효 표지 수(무시 표지 −100 제외).
마스킹을 켜면 시퀀스마다 유효 표지 수가 달라 「조각 평균의 평균」이 장 수·조각 크기에 따라 달라지므로, 걸음 전체 표지 수로 나눠 장 수와 무관하게 한다(§13.2).
마스킹·융합 손실이 모두 꺼진 판 2·C1 경로는 이 모듈을 쓰지 않는다(`model(labels=x).loss` 그대로 — 바이트 보존).

문서 경계 마스킹은 transformers 의 「위치 번호가 다시 0 부터 시작하면 묶인 시퀀스로 보고 블록 대각 인과 마스크를 만든다」 경로를 쓴다
(masking_utils.find_packed_sequence_indices — attention_mask 없음·캐시 없음일 때만). **캐시가 켜져 있으면 조용히 꺼진다**(2026-11-21 실측 —
eval 모드·use_cache 기본값에서 앞 문서를 바꾸면 뒤 문서 로짓이 달라짐). 그래서 모든 순전파에 `use_cache=False` 를 주고, 학습 전에
같은 호출로 자기 점검(`doc_mask_selfcheck`)을 해 마스킹이 실제로 걸리는지 확인한다(선형 주의 층처럼 위치 번호로 끊기지 않는 구조는 여기서 거부).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

#: 융합 손실의 조각 길이(토큰) — 설계 범위 상수(cpt.md §15.6 「조각 크기 × 어휘 × 12」의 조각 크기). 실측 전 잠정값(GPU 시험 대기 — 처리량·메모리)
FUSED_LOSS_CHUNK_TOKENS = 1024
#: 융합 손실을 받는 구조(config.json 최상위 model_type) — 융합/일반 손실·기울기 동일성 시험을 통과한 것만(tests/test_cpt_c2.py).
#: 다른 구조는 precheck params.implemented 가 param_value_not_implemented 로 거부(소프트캡·로짓 배율 같은 머리 쪽 처리를 빠뜨리지 않게 — v1 사고).
#: gemma4_unified_text = ckpt 가 google/gemma-4-12b(gemma4_unified)에서 떼어 낸 글자 모델(Gemma4UnifiedForCausalLM — D2-0769 ①, cpt.md §15.36):
#: 머리 경로가 gemma4_text 와 같음(몸통 마지막 norm → lm_head → final_logit_softcapping 나누기·tanh·곱하기, transformers 5.19 소스 대조)
FUSED_LOSS_MODEL_TYPES = ("qwen3", "gemma4", "gemma4_text", "gemma4_unified_text")
#: 마스킹 자기 점검: 앞 문서를 바꿨을 때 뒤 문서 로짓 변화(마스킹 켬)가 마스킹 끔 변화의 이 몫 이하여야 통과
SELFCHECK_RATIO = 1e-3
SELFCHECK_TOKENS = 64
IGNORE = -100


def softcap_of(model: Any) -> float | None:
    """로짓 소프트캡(Gemma 계열 `final_logit_softcapping`) — 다중모달 래퍼는 글자 설정 안에 있음. 없으면 None."""
    cfg = model.config
    tc = cfg.get_text_config() if hasattr(cfg, "get_text_config") else cfg
    v = getattr(tc, "final_logit_softcapping", None)
    if v is None:
        v = getattr(cfg, "final_logit_softcapping", None)
    return float(v) if v else None


def seq_inputs(
    tokens: Any, doc_starts: Any | None, seq_index: Any, seq_len: int
) -> tuple[Any, Any | None, int]:
    """시퀀스 묶음(tokens [b, L] long)의 표지·위치 번호. doc_starts = 학습 열 좌표의 문서 머리(int64 텐서, 오름차순) 또는 None(마스킹 끔).
    seq_index = 각 행의 학습 열 시퀀스 번호(long [b]). 반환: (labels, position_ids 또는 None, 이 묶음의 유효 표지 수).

    마스킹 켬: 시퀀스 안 위치 ≥ 1 인 문서 머리마다 위치 번호를 0 부터 다시 세고, 그 자리 표지를 −100(앞 문서 끝 → 다음 문서 첫 토큰을 맞히라는 표지를 뺌).
    위치 0 은 원래 표지가 없음(시프트) — 그래서 유효 표지 = b × (L − 1) − 뺀 수."""
    import torch  # noqa: PLC0415

    b = tokens.shape[0]
    labels = tokens.clone()
    if doc_starts is None:
        return labels, None, b * (seq_len - 1)
    pos = torch.arange(seq_len, dtype=torch.long).repeat(b, 1)
    dropped = 0
    for r in range(b):
        lo = int(seq_index[r]) * seq_len
        a = int(torch.searchsorted(doc_starts, lo + 1))
        z = int(torch.searchsorted(doc_starts, lo + seq_len))
        if z > a:
            inner = (doc_starts[a:z] - lo).to(torch.long)
            mark = torch.zeros(seq_len, dtype=torch.long)
            mark[inner] = inner
            pos[r] = torch.arange(seq_len, dtype=torch.long) - torch.cummax(mark, dim=0).values
            labels[r, inner] = IGNORE
            dropped += z - a
    return labels, pos.to(tokens.device), b * (seq_len - 1) - dropped


def _forward_kw(x: Any, pos: Any | None) -> dict[str, Any]:
    kw: dict[str, Any] = {"input_ids": x, "use_cache": False}
    if pos is not None:
        kw["position_ids"] = pos
    return kw


def ce_sum(logits: Any, labels: Any) -> Any:
    """일반 손실의 합 — transformers ForCausalLMLoss 와 같은 꼴(로짓 fp32 로 올림 · 한 칸 밀기 · −100 무시)이되 평균 대신 합."""
    import torch  # noqa: PLC0415

    v = logits.shape[-1]
    sl = logits[:, :-1, :].float().reshape(-1, v)
    tl = labels[:, 1:].reshape(-1).to(sl.device)
    return torch.nn.functional.cross_entropy(sl, tl, ignore_index=IGNORE, reduction="sum")


def _chunk_ce(lm_head: Any, softcap: float | None) -> Callable[[Any, Any], Any]:
    import torch  # noqa: PLC0415

    def f(h: Any, t: Any) -> Any:
        logits = lm_head(h)
        # Gemma 계열 머리와 같은 순서·같은 자료형(transformers Gemma*ForCausalLM.forward)
        if softcap is not None:
            logits = logits / softcap
            logits = torch.tanh(logits)
            logits = logits * softcap
        return torch.nn.functional.cross_entropy(
            logits.float(), t, ignore_index=IGNORE, reduction="sum"
        )

    return f


def fused_ce_sum(
    model: Any, x: Any, labels: Any, pos: Any | None, *, chunk: int, softcap: float | None
) -> Any:
    """융합 손실의 합 — 몸통의 마지막 은닉 상태만 만들고, 조각(chunk 토큰)마다 lm_head·소프트캡·교차 엔트로피를 계산한 뒤
    조각을 활성값 재계산(checkpoint)으로 감싸 로짓을 역전파까지 들고 있지 않는다. 같은 식을 다른 시점에 다시 계산할 뿐(정확 계산 — §15.6)."""
    import torch  # noqa: PLC0415
    from torch.utils.checkpoint import checkpoint  # noqa: PLC0415

    h = model.model(**_forward_kw(x, pos)).last_hidden_state
    hs = h[:, :-1, :].reshape(-1, h.shape[-1])
    tl = labels[:, 1:].reshape(-1).to(hs.device)
    f = _chunk_ce(model.get_output_embeddings(), softcap)
    total = torch.zeros((), dtype=torch.float32, device=hs.device)
    for i in range(0, hs.shape[0], chunk):
        total = total + checkpoint(f, hs[i : i + chunk], tl[i : i + chunk], use_reentrant=False)
    return total


def loss_sum(
    model: Any,
    x: Any,
    labels: Any,
    pos: Any | None,
    *,
    fused: bool,
    softcap: float | None,
    chunk: int = FUSED_LOSS_CHUNK_TOKENS,
) -> Any:
    """판 3 손실 경로의 표지 손실 합(fp32 스칼라). fused = False 면 모델 순전파 로짓 전체 → ce_sum(일반 손실)."""
    if fused:
        return fused_ce_sum(model, x, labels, pos, chunk=chunk, softcap=softcap)
    return ce_sum(model(**_forward_kw(x, pos)).logits, labels)


def make_lm(
    model: Any, *, fused: bool, softcap: float | None, chunk: int = FUSED_LOSS_CHUNK_TOKENS
) -> Any:
    """판 3 손실 경로의 감싼 모듈 — 분할 경로에서 FSDP2 뿌리 묶음이 되어 임베딩·lm_head·마지막 노름을 순전파 앞에 모으게 한다
    (lm_head 를 따로 부르는 융합 손실이 뿌리 모듈의 순전파 훅을 건너뛰지 않게). 가중치 저장은 감싼 모듈이 아니라 안의 모델(`.lm`)에서."""
    import torch  # noqa: PLC0415

    class LossLM(torch.nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.lm = model

        def forward(
            self,
            x: Any,
            labels: Any | None = None,
            pos: Any | None = None,
            probe: bool = False,
            ref: bool = False,
            logits: bool = False,
            keep: Any | None = None,
        ) -> Any:
            if logits:  # 망각 문항 채점(engines/watch — 구현 회차 C5) — 모델 순전파 로짓(머리 처리·소프트캡 그대로), keep = logits_to_keep 위치
                return self.lm(
                    **_forward_kw(x, pos), **({} if keep is None else {"logits_to_keep": keep})
                ).logits
            if probe:  # 마스킹 자기 점검 — 학습과 같은 몸통 호출(use_cache=False·위치 번호)로 마지막 은닉 상태
                return self.lm.model(**_forward_kw(x, pos)).last_hidden_state
            if ref:  # 출발 점검 ① — 모델 자신의 손실(transformers 순전파 + 머리 처리·소프트캡 그대로, 표지 평균). 융합 손실을 거치지 않음
                return self.lm(**_forward_kw(x, pos), labels=labels).loss
            return loss_sum(self.lm, x, labels, pos, fused=fused, softcap=softcap, chunk=chunk)

    return LossLM()


def doc_mask_selfcheck(lm: Any, tokens: Any, vocab: int) -> dict[str, Any]:
    """문서 경계 마스킹이 실제로 걸리는지 학습 전에 확인 — 한 시퀀스 앞 SELFCHECK_TOKENS 토큰을 두 문서(반씩)로 보고,
    앞 문서 토큰을 바꿔도 뒤 문서의 마지막 은닉 상태가 그대로인지(마스킹 켬)를 마스킹 끔(위치 번호 없음)의 변화와 견줌.
    통과 = 끔 변화 > 0 이고 켬 변화 ≤ SELFCHECK_RATIO × 끔 변화. 난수를 쓰지 않음(eval 모드 — 드롭아웃 없음)·기울기 없음.
    분할 경로에서는 모든 순위가 같은 입력으로 부름(순전파 집합 연산에 함께 참여)."""
    import torch  # noqa: PLC0415

    n = min(SELFCHECK_TOKENS, int(tokens.shape[-1]))
    h = n // 2
    a = tokens[:n].reshape(1, n).to(torch.long)
    b = a.clone()
    b[0, :h] = (b[0, :h] + 1) % vocab
    pos = torch.cat([torch.arange(h), torch.arange(n - h)]).reshape(1, n).to(a.device)
    was = lm.training
    lm.eval()
    try:
        with torch.no_grad():
            ma = lm(a, pos=pos, probe=True)[0, h:].float()
            mb = lm(b, pos=pos, probe=True)[0, h:].float()
            ua = lm(a, probe=True)[0, h:].float()
            ub = lm(b, probe=True)[0, h:].float()
    finally:
        lm.train(was)
    masked = float((ma - mb).abs().max())
    leak = float((ua - ub).abs().max())
    return {
        "tokens": n,
        "masked_change": masked,
        "unmasked_change": leak,
        "ok": leak > 0 and masked <= SELFCHECK_RATIO * leak,
    }


def ref_loss_sums(
    root: Any,
    chunks: list[tuple[Any, Any]],
    starts: Any | None,
    seq_len: int,
    dev: Any,
    *,
    wrapped: bool,
    autocast: bool,
) -> tuple[float, int]:
    """출발 점검 ①(cpt.md §15.9) — 첫 걸음 시퀀스를 학습 전 모델 **자신의** 손실(transformers 순전파 + labels, 머리 처리·소프트캡 그대로)로 재서
    (표지 손실 합, 유효 표지 수). chunks = [(토큰 [b, L] long, 학습 열 시퀀스 번호 [b])]. 학습과 같은 표지·위치 번호(seq_inputs)를 쓰고,
    융합 손실·표지 합 경로를 거치지 않으므로 학습 손실 경로가 모델의 정의와 같은 값을 내는지 대조할 기준이 된다.
    eval 모드·기울기 없음(드롭아웃·난수 소비 없음 — 학습 결정성에 영향 없음). wrapped = root 가 make_lm 의 감싼 모듈(분할 경로의 FSDP 뿌리)."""
    import torch  # noqa: PLC0415

    was = root.training
    root.eval()
    tot, cnt = 0.0, 0
    try:
        with torch.no_grad():
            for x, idx in chunks:
                lab, pos, nv = seq_inputs(x, starts, idx, seq_len)
                xd, ld = x.to(dev), lab.to(dev)
                pd = None if pos is None else pos.to(dev)
                with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                    if wrapped:
                        loss = root(xd, labels=ld, pos=pd, ref=True)
                    else:
                        loss = root(**_forward_kw(xd, pd), labels=ld).loss
                tot += float(loss.float()) * nv
                cnt += nv
    finally:
        root.train(was)
    return tot, cnt
