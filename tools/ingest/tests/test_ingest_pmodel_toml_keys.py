# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
"""pmodel.toml 키 검사 회귀 — ingest 가 받는 키 집합이 spine(pmodel_core.config.KNOWN_KEYS)과 같아야 한다.

사고: spine 이 endpoints·env_file 을 받게 된 뒤에도 ingest read_config 가 거부해 `pmodel run intake_bench` 가 전부 실패.
"""

from __future__ import annotations

import pytest

from pmodel_ingest import cli
from pmodel_ingest.cli import CliError, read_config

_BASE = 'corpus_dir = "c"\noutput_dir = "o"\n'


def test_known_keys_equal_spine():
    from pmodel_core import config as spine

    assert cli.KNOWN_KEYS | cli._SPINE_TOLERATED_KEYS == spine.KNOWN_KEYS


def test_endpoints_and_env_file_accepted(tmp_path):
    p = tmp_path / "pmodel.toml"
    p.write_text(
        _BASE + 'env_file = ".env"\nrecipe = "recipes/police"\n'
        '[endpoints."m"]\nurl = "http://x"\nkey_env = "K"\nmodel = "m"\nmax_len = 8\n'
        '[hosts.h]\nssh = "a"\nroot = "/r"\npython = "p"\noutput_dir = "/o"\n',
        encoding="utf-8",
    )
    doc = read_config(p)
    assert "endpoints" in doc and doc["env_file"] == ".env"


@pytest.mark.parametrize("typo", ["endpoint", "env_files", "corpus_dri"])
def test_typo_key_still_rejected(tmp_path, typo):
    p = tmp_path / "pmodel.toml"
    p.write_text(_BASE + f'{typo} = "x"\n', encoding="utf-8")
    with pytest.raises(CliError) as e:
        read_config(p)
    assert e.value.error == "paths_unknown" and typo in e.value.message
