"""cpt §15.52 독립 시험. 임시 산출의 통과 표시를 둔 채 근거만 바꾼다."""

import json
from types import SimpleNamespace

import pytest

from pmodel_cpt import preflight


#: 〔C-fp — cpt.md §15.54〕 손실 겹만 보는 합성 대조에 넘기는 「저장·되살린 지문 같음」(지문 겹 자체는 test_cpt_cfp.py)
_FP_DOC = {
    "fp": "state-fp-1",
    "rank": 0,
    "world": 1,
    "step": 0,
    "categories": dict.fromkeys(("weights", "optim", "optim_groups", "rng", "data", "data_next"), "h"),
    "n_tensors": {"weights": 1, "optim": 3},
}
FP_SAME = {"saved": {"0": _FP_DOC}, "restored": {"0": _FP_DOC}, "problems": []}


def traces():
    rows = [dict(step=i, loss=1.0, grad_norm=2.0, tokens=16, lr=0.125) for i in (2, 3)]
    return rows, [row.copy() for row in rows]


def test_byte_comparison():
    baseline, resumed = traces()
    check = preflight._resume_check
    assert check(baseline, resumed, 1, 3, exact=True, state_fp=FP_SAME)["problems"] == []
    resumed[1]["loss"] += 2**-40
    assert check(baseline, resumed, 1, 3, exact=True, state_fp=FP_SAME)["problems"]


def check_later_loss():
    baseline, resumed = traces()
    resumed[1]["loss"] += 0.02
    assert preflight._resume_check(baseline, resumed, 1, 3, exact=False, state_fp=FP_SAME)["problems"]


def test_later_loss_rule(monkeypatch):
    check_later_loss()
    monkeypatch.setattr(preflight, "RESUME_LATER_TOL", float("inf"))
    with pytest.raises(AssertionError):
        check_later_loss()


def test_legacy_verdict():
    for ok, expected in [(True, "pass"), (False, "fail")]:
        assert preflight.judge({"④": {"ok": ok}})[0]["④"] == expected


class Params(SimpleNamespace):
    def model_dump(self, **kwargs):
        # 재개 판정과 독립인 파라미터 지문의 합성 입력
        return {}


@pytest.fixture
def artifact(tmp_path):
    baseline, resumed = traces()
    resumed[1]["loss"] += 0.005
    comparison = preflight._resume_check(baseline, resumed, 1, 3, exact=False, state_fp=FP_SAME)
    assert comparison["problems"] == []
    # 〔C-fp — §15.54 ⑦-2〕 지문 내용 문서는 산출의 state_fp.json(report.json 이 이름·sha256 으로 가리킴)
    fp_doc = comparison.pop("_state_fp_doc")
    (tmp_path / "state_fp.json").write_bytes(preflight.RC.state_fp_bytes(fp_doc))
    detail = {
        "①": {"rel_diff": 0}, "②": {"max_rel_diff": 0},
        "③": {"early_window": {"ok": True}, "recount": {"ok": True}},
        "④": dict(comparison, ok=True), "⑤a": {"problems": []},
    }
    verdict = dict.fromkeys(("①", "②", "③", "④", "⑤a", "⑦", "⑧"), "pass")
    verdict.update(dict.fromkeys(("⑤b", "⑥"), "report"))
    inputs = {"init": "init", "train": "train"}
    equipment = dict(seq_len=8, micro_batch=1, grad_accum=1, num_gpus=2, doc_mask=False,
                     seq_start_bos=True, fused_loss=False, activation_checkpointing=False,
                     dtype="bf16", training_method="full", lora=None, kernel_determinism="tolerance")
    params = Params(**equipment, schedule=Params(**equipment), init=Params(content_id="init"),
                    train=Params(content_id="train"))
    measures = {"cpt.preflight": {"detail": detail, "checks": verdict}, "cpt.plan": {}}
    report = dict(inputs=inputs, checks=verdict, equipment=equipment, measures=measures,
                  params_digest="8511b40da3440d3d04ff52f3621d1eaca802bf3edbfa62eeb52a16f5e967161f")
    for name, value in [("report", report), ("measures", measures), ("plan", {})]:
        (tmp_path / f"{name}.json").write_text(json.dumps(value))
    assert preflight.recompute_problems(tmp_path, params) == []
    return tmp_path, params


def test_valid_artifact_is_read_only(artifact):
    directory, params = artifact
    golden = {path: path.read_bytes() for path in directory.iterdir()}
    assert preflight.recompute_problems(directory, params) == []
    assert {path: path.read_bytes() for path in directory.iterdir()} == golden


@pytest.mark.parametrize(("step", "field", "value"), [
    ("2", "loss_resumed", 1.001), ("3", "loss_run", 1.04),
    ("2", "tokens_same", False), ("3", "lr_rel", 0.00001), ("2", None, None),
])
def test_forged_evidence(artifact, step, field, value):
    directory, params = artifact
    # 측정과 보고 사본을 함께 조작해 단순 사본 대조로는 발견할 수 없게 한다.
    for name in ("report", "measures"):
        path = directory / f"{name}.json"
        payload = json.loads(path.read_bytes())
        measures = payload["measures"] if name == "report" else payload
        rows = measures["cpt.preflight"]["detail"]["④"]["per_step"]
        if field is None:
            del rows[step]
        else:
            rows[step][field] = value
        path.write_text(json.dumps(payload))
    problems = preflight.recompute_problems(directory, params)
    assert any("④" in problem for problem in problems), problems


@pytest.mark.parametrize(("row", "field", "value"), [
    (0, "loss", 1.001), (1, "loss", 1.02), (0, "lr", 0.126),
    (1, "tokens", 0), (0, "tokens", None), (1, None, None),
])
def test_resume_refuses_invalid_trace(row, field, value):
    baseline, resumed = traces()
    if field is None:
        del resumed[row]
    elif value is None:
        del resumed[row][field]
    else:
        resumed[row][field] = value
    assert preflight._resume_check(baseline, resumed, 1, 3, exact=False, state_fp=FP_SAME)["problems"]
