"""sft §42.19의 원천별 집계와 걸음 분모를 기록별 고정값에 대조한다."""

import sft_fx
from pmodel_sft import chat, checks, data, preflight
from pmodel_sft.params import Schedule, SftParams


def test_source_totals_include_missing_metadata(tmp_path):
    rows = [sft_fx.record(i) for i in range(3)]
    counts = {}
    for row, source, count in zip(rows, ["left", "right", None], [1, 2, 3], strict=True):
        if source is None:
            row["meta"].pop("source", None)
        else:
            row["meta"]["source"] = source
        counts[row["id"]] = count

    class Renderer:
        def analyze(self, row):
            count = counts[row["id"]]
            return chat.Analysis(
                ids=[2, 4, 8, 9, 106], mask=[0] * (5 - count) + [1] * count, n_loss=count
            )

    survey = data.survey(
        sft_fx.make_records(tmp_path, rows), Renderer(), seq_len=32, share=1.0, seed=5
    )
    assert not survey.problems and len(survey.used) == 3
    params = SftParams.model_construct(
        lr=0.01,
        schedule=Schedule.model_construct(),
        seed=5,
        seq_len=32,
        records_per_step=1,
        epochs=1,
    )
    doc = preflight._plan_doc(params, checks.Plan(steps_total=3), survey, 1, None, {})
    by_source = doc["by_source"]
    assert set(by_source) == {"left", "right", "none"}
    for key, count in (("left", 1), ("right", 2), ("none", 3)):
        actual = by_source[key]
        assert actual["records"] == 1
        assert actual["dropped_long"] == 0
        assert actual["response_share"] == count / 5
        for stat in ("p50", "p90", "max"):
            assert actual["tokens"][stat] == 5
            assert actual["prompt_tokens"][stat] == 5 - count
            assert actual["response_tokens"][stat] == count
        assert actual["response_tokens"]["sum"] == count
    denominator = doc["step_denominator"]
    for key, expected in (
        ("steps", 3),
        ("records_per_step", 1),
        ("epochs", 1),
        ("loss_tokens_total", 6),
        ("loss_tokens_per_step_mean", 2),
    ):
        assert denominator[key] == expected
