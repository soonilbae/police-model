# SPDX-License-Identifier: Apache-2.0
"""Keep real wiring selection separate from explicit P2 consumer control fixtures."""

import make_upstream as mu
import pytest
import vslice_lib as V

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("limit", [None, 1])
def test_real_wiring_producer_preserved_and_study_fixture_explicit(tmp_path, limit):
    chain = V.Chain(mu.build(tmp_path / "up"), limit=limit)
    assert chain.fixture_registry is False
    wiring = chain.ids()
    assert V.read_json(wiring / "registry.json")["purpose"] == "wiring"
    assert V.manifest(wiring)["producer"]["tool"] == "pbench"
    assert (
        "fixture"
        not in V.mf.read_resolved_config(wiring / V.mf.RESOLVED_CONFIG_NAME)["body"]["params"]
    )
    before = {p.name: p.read_bytes() for p in (wiring / "units").glob("*.zst")}
    registry_json = (wiring / "registry.json").read_bytes()
    control = chain.consumer_registry()
    assert V.manifest(control)["producer"]["tool"] == "fixture"
    assert V.read_json(control / "registry.json")["purpose"] == "study"
    body = V.mf.read_resolved_config(control / V.mf.RESOLVED_CONFIG_NAME)["body"]
    assert "synthetic study control" in body["params"]["fixture"]
    assert body["params"]["wiring"]["content_id"] == V.manifest(wiring)["content_id"]
    assert before == {p.name: p.read_bytes() for p in (control / "units").glob("*.zst")}
    assert (wiring / "registry.json").read_bytes() == registry_json
    assert before == {p.name: p.read_bytes() for p in (wiring / "units").glob("*.zst")}
    params = chain.clean_params("law", limit=100000)
    assert params["registry"]["content_id"] == V.manifest(control)["content_id"]
    positive = V.run_tool(
        "prep",
        "clean",
        params,
        out=chain.out,
        outputs={"clean": "split-positive"},
        run_id="split-positive",
        precheck_only=True,
    )
    assert positive.rc == 0, positive.brief()
    negative = V.run_tool(
        "prep",
        "clean",
        {**params, "registry": V.art(wiring)},
        out=chain.out,
        outputs={"clean": "split-negative"},
        run_id="split-negative",
        precheck_only=True,
    )
    assert negative.rc == 2 and negative.says("inputs.registry_study"), (
        negative.brief()
    )
