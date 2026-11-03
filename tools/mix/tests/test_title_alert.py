# SPDX-License-Identifier: Apache-2.0
"""제목 열쇠 제외 알림: 경계·분모·재사용에서 같은 판정."""

import pytest
from pmodel_mix.cli import title_alert
from pmodel_mix.params import CACHE_IGNORE, MixParams


@pytest.mark.parametrize(
    ("dropped", "total", "expected"),
    [(11, 100, True), (10, 100, False), (9, 100, False), (0, 0, False)],
)
def test_title_alert_boundary(dropped, total, expected):
    measures = {
        "mix.title_coverage": {"a": {"records": total, "with_title": total}},
        "mix.blocklist_dropped_by_kind": {"title_answer": dropped, "question": 800},
    }
    assert bool(title_alert(measures, 0.1)) is expected
    assert title_alert(measures, 1) is None


def test_title_alert_sums_training_inputs_only():
    measures = {
        "mix.title_coverage": {
            "a": {"records": 40, "with_title": 40},
            "b": {"records": 60, "with_title": 60},
            "polarity": {"records": 900, "with_title": 0},
        },
        "mix.blocklist_dropped_by_kind": {"title_answer": 11},
        "mix.ledger": {"in": 10000},
    }
    assert "11/100" in title_alert(measures, 0.1)
    assert "title_answer_alert_share" in CACHE_IGNORE
    assert MixParams.model_fields["title_answer_alert_share"].default == 0.1
