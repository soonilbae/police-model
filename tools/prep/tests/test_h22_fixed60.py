# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 보호 본문 없이 판정 수만 증거 출력
"""기존 보존60을 파일에서 메모리로만 읽고 사전 판정 수만 비교한다."""

from __future__ import annotations

import csv
import re

import prep_v2_world as W
from pmodel_prep.pagejoin import load_dictionary
from pmodel_prep.params import PageJoin


def test_existing_fixed60_dictionary_accuracy():
    review = W.REPO / "work/prep-v2/human-review"
    with (review / "agent-labels-page-joins.csv").open() as stream:
        labels = {int(row["number"]): row["label"] for row in csv.DictReader(stream)}
    with (review / "REVIEW-CHECK-pagejoin.csv").open() as stream:
        labels.update(
            {
                int(row["number"]): row["human_label"]
                for row in csv.DictReader(stream)
                if row["human_label"]
            }
        )
    examples = re.findall(
        r"## (\d+)\. [^\n]+.*?공백 있음[^\n]*\n```text\n(.*?)\n```",
        (review / "page-joins.md").read_text(),
        re.S,
    )
    policy = PageJoin.model_validate(W.cfg("page_join"))
    dictionary = load_dictionary(policy.dictionary, W.REPO)
    correct = 0
    wrong_numbers = []
    for number, text in examples:
        before, after = text.split("␠")
        left = re.search(r"[가-힣]+$", before)
        right = re.match(r"[가-힣]+", after)
        predicted = (
            "붙임"
            if left and right and dictionary.should_join(left.group(), right.group(), policy)
            else "띄움"
        )
        if predicted == labels[int(number)]:
            correct += 1
        else:
            wrong_numbers.append(int(number))
    assert len(examples) == len(labels) == 60
    assert correct >= 55, {
        "correct": correct,
        "total": len(examples),
        "wrong_numbers": wrong_numbers,
    }
    print(
        {
            "correct": correct,
            "total": len(examples),
            "wrong_numbers": wrong_numbers,
            "human_new_review": 0,
        }
    )
