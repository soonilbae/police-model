# SPDX-License-Identifier: Apache-2.0
"""함께 받는 파생 입력과 원본의 표본 판 선택 회귀(분야 중립 합성 입력)."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_core import recipe as R
from pmodel_core import resolver as V
from pmodel_core.errors import Problem


def art(name, cid, parents=()):
    return V.Resolved(
        f"art://t/{name}@approved",
        cid,
        Path(f"/output/t/{name}/{cid}"),
        {"content_id": cid, "parents": [{"content_id": p, "role": "source"} for p in parents]},
    )


def resolve(monkeypatch, tmp_path, selected, current, *, order=None, chain=True):
    smi = {}
    cons = {key: value.ref for key, value in selected.items()}
    if order:
        cons = {key: cons[key] for key in order}

    def pick(bundle, ref, key, kw, chain, marks, opt, prefer_full=False):
        value = selected[key]
        if value.content_id.startswith("sample"):
            marks[key] = str(value.path)
        return value

    def alias(root, ref, **kw):
        if ref not in current:
            raise V.RefError(Problem("ref_unresolved", "승인 별칭 없음", "fixture", ""))
        return current[ref]

    monkeypatch.setattr(R, "_input", pick)
    monkeypatch.setattr(V, "resolve", alias)
    bundle = SimpleNamespace(settings=SimpleNamespace(output_dir=tmp_path))
    result = R._consume_inputs(
        bundle,
        cons,
        {key: SimpleNamespace(many=False) for key in cons},
        {},
        (frozenset(), {}) if chain else None,
        smi,
        "--limit",
    )
    return result, smi


@pytest.mark.parametrize("order", [("source", "derived"), ("derived", "source")])
def test_current_parent_replaces_unrelated_old_sample(monkeypatch, tmp_path, order):
    old = art("source", "sample-old")
    current = art("source", "full-current")
    derived = art("derived", "full-derived", [current.content_id])
    # 고치기 전의 독립 선택은 부모 검사에 실패한다(음성 대조).
    assert old.content_id != derived.manifest["parents"][0]["content_id"]
    result, marks = resolve(
        monkeypatch, tmp_path, {"source": old, "derived": derived}, {old.ref: current}, order=order
    )
    assert result["source"].content_id == derived.manifest["parents"][0]["content_id"]
    assert marks == {}


def test_matching_sample_chain_stays_selected(monkeypatch, tmp_path):
    old = art("source", "sample-source")
    derived = art("derived", "sample-derived", [old.content_id])
    result, marks = resolve(
        monkeypatch,
        tmp_path,
        {"source": old, "derived": derived},
        {old.ref: art("source", "full-current")},
    )
    assert result == {"source": old, "derived": derived}
    assert set(marks) == {"source", "derived"}


def test_missing_alias_does_not_break_a_valid_sample_chain(monkeypatch, tmp_path):
    old = art("source", "sample-source")
    result, marks = resolve(monkeypatch, tmp_path, {"source": old}, {})
    assert result["source"] == old and marks


def test_does_not_find_or_select_unapproved_historical_parent(monkeypatch, tmp_path):
    old = art("source", "sample-source")
    derived = art("derived", "full-derived", ["historical-parent"])
    result, _ = resolve(
        monkeypatch,
        tmp_path,
        {"source": old, "derived": derived},
        {old.ref: art("source", "full-current")},
    )
    assert result["source"] == old


def test_conflicting_consumers_are_not_silently_realigned(monkeypatch, tmp_path):
    old = art("source", "sample-source")
    current = art("source", "full-current")
    result, _ = resolve(
        monkeypatch,
        tmp_path,
        {
            "source": old,
            "a": art("a", "full-a", [old.content_id]),
            "b": art("b", "full-b", [current.content_id]),
        },
        {old.ref: current},
    )
    assert result["source"] == old  # 모순은 도구의 부모 검사에서 계속 거부한다.


def test_selected_input_guard_errors_propagate(monkeypatch, tmp_path):
    def blocked(*args, **kwargs):
        raise V.UpstreamRevoked(Problem("upstream_revoked", "철회됨", "fixture", ""))

    monkeypatch.setattr(R, "_input", blocked)
    bundle = SimpleNamespace(settings=SimpleNamespace(output_dir=tmp_path))
    with pytest.raises(V.UpstreamRevoked):
        R._consume_inputs(
            bundle,
            {"source": "art://t/source@approved"},
            {"source": SimpleNamespace(many=False)},
            {},
            (frozenset(), {}),
            {},
            "--limit",
        )


def test_full_input_selection_does_not_resolve_extra_aliases(monkeypatch, tmp_path):
    source = art("source", "full-source")
    result, marks = resolve(monkeypatch, tmp_path, {"source": source}, {}, chain=False)
    assert result["source"] == source and not marks
