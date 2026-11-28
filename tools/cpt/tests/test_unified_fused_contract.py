"""CPT §15.9·§15.20 독립 계약 시험. 입력은 모두 합성한다."""

import json
from types import SimpleNamespace

import pytest

from pmodel_cpt import checks, preflight
from pmodel_cpt.engines import lossfn


def test_unified_text_admission():
    assert "gemma4_unified_text" in checks.FUSED_LOSS_MODEL_TYPES
    assert "synthetic_unknown" not in checks.FUSED_LOSS_MODEL_TYPES


@pytest.mark.parametrize("omit_softcap", [False, True])
def test_fused_loss_and_gradients(monkeypatch, omit_softcap):
    torch = pytest.importorskip("torch")
    from transformers import Gemma4UnifiedForCausalLM, Gemma4UnifiedTextConfig

    config = Gemma4UnifiedTextConfig(
        vocab_size=16,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        num_key_value_heads=1,
        head_dim=8,
        layer_types=["full_attention"],
        final_logit_softcapping=0.05,
    )
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(17)
        model = Gemma4UnifiedForCausalLM(config).float().eval()
    tokens = torch.tensor([[2, 5, 9, 3, 7]])
    labels = torch.tensor([[5, 9, -100, 7, 1]])
    logits = model(tokens, use_cache=False).logits
    reference = torch.nn.functional.cross_entropy(
        logits[:, :-1].flatten(0, 1), labels[:, 1:].flatten(), reduction="sum"
    )
    parameters = tuple(model.parameters())
    gradients = torch.autograd.grad(reference, parameters)
    initial_bytes = [p.detach().numpy().tobytes() for p in parameters]

    def compare():
        loss = lossfn.loss_sum(
            model, tokens, labels, None, fused=True, chunk=2, softcap=lossfn.softcap_of(model)
        )
        actual = torch.autograd.grad(loss, parameters)
        assert [p.detach().numpy().tobytes() for p in parameters] == initial_bytes
        for measured, expected in [(loss, reference), *zip(actual, gradients, strict=True)]:
            assert (measured - expected).norm() <= 1e-5 * expected.norm(), "손실·기울기 불일치"

    if not omit_softcap:
        compare()
        return
    monkeypatch.setattr(lossfn, "softcap_of", lambda model: None)
    with pytest.raises(AssertionError, match="손실·기울기 불일치"):
        compare()


@pytest.mark.parametrize(
    "field", ["forgetting_watch", "domain_watch", "avg_diff_pp", "domain_diff_pp"]
)
def test_probe_postcheck_recounts(tmp_path, field):
    equipment = dict(
        seq_len=8,
        micro_batch=1,
        grad_accum=1,
        num_gpus=1,
        doc_mask=False,
        seq_start_bos=None,
        fused_loss=True,
        activation_checkpointing=False,
        dtype="fp32",
        training_method="full",
        lora=None,
    )
    params = SimpleNamespace(
        model_dump=lambda **kwargs: {},
        **equipment,
        schedule=SimpleNamespace(model_dump=lambda **kwargs: {}, **equipment),
        train=SimpleNamespace(model_dump=lambda **kwargs: {}, content_id="t"),
        init=SimpleNamespace(model_dump=lambda **kwargs: {}, content_id="i"),
    )
    detail = {
        "①": {"rel_diff": 0},
        "②": {"max_rel_diff": 0},
        "③": {"early_window": {"ok": True}, "recount": {"ok": True}},
        "④": {"ok": True},
        "⑤a": {"problems": []},
        "⑤b": {
            "status": "run",
            "agree_share": 1.0,
            "avg_diff_pp": 0,
            "ties": 0,
            "domain_diff_pp": 0,
            "problems": [],
            "by_part": {
                part: {"agree_share": 1.0} for part in ("forgetting_watch", "domain_watch")
            },
            # 〔PT5-impl — cpt.md §15.38〕 (ⅱ) 학습 경로 기록(통과) — 두 겹 판정은 train_path 가 없으면 통과가 아님(없음 ≠ 통과)
            "train_path": {
                "by_part": {
                    part: {"lines": 100, "agree_share": 0.95, "flips_big_gap": 0}
                    for part in ("forgetting_watch", "domain_watch")
                }
            },
        },
    }
    expected = {k: "pass" for k in detail}
    expected.update({"⑥": "report", "⑦": "pass", "⑧": "pass"})
    report = dict(
        checks=expected,
        measures=detail,
        inputs=dict(train="t", init="i"),
        equipment=equipment,
        params_digest="8511b40da3440d3d04ff52f3621d1eaca802bf3edbfa62eeb52a16f5e967161f",
    )
    measures = {"cpt.preflight": {"detail": detail, "checks": expected}, "cpt.plan": {}}

    def write_artifact():
        for name, value in [("report", report), ("measures", measures), ("plan", {})]:
            (tmp_path / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")

    write_artifact()
    assert preflight.recompute_problems(tmp_path, params) == []
    if field in detail["⑤b"]["by_part"]:
        detail["⑤b"]["by_part"][field]["agree_share"] = 0.98
    else:
        detail["⑤b"][field] = -0.21
    write_artifact()
    problems = preflight.recompute_problems(tmp_path, params)
    assert any("⑤b" in problem for problem in problems), problems
