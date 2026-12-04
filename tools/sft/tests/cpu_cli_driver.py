# SPDX-License-Identifier: Apache-2.0
"""CPU 전 경로 구동기(시험 전용) — train-hf 인터프리터로 `python cpu_cli_driver.py train --params … --out … --run-dir …`.

GPU 없이 cli 의 train 전 경로(시작 전 검사 → 학습 → 산출 쓰기 → 종료 검사 → manifest)를 돌리려고 기본 실행은 엔진 두 자리를 바꾼다:
  ① engine.gpu_status → 「장 N 개 있음」(시작 전 검사 env.gpu 통과용 — N = env PMODEL_SFT_TEST_GPUS, 기본 1)
  ② engine.train → spec["device"] = "cpu" 로 바꿔 부름(num_gpus ≥ 2 면 CPU gloo 순위 프로세스 — 분할 학습 경로 그대로).
G-11은 실제 호출 입력을 임시 폴더에 복사하고 G-13은 내보낸 토크나이저에 BOS 후처리를 더해 음성 대조한다.
학습률 일정·데이터 순서·가림·기록·검사는 제품 코드 그대로다. 제품 코드에는 이 바꿔치기 손잡이가 없다(시험이 import 해서 바꿈).
결정 조건 ①(CUBLAS)은 CPU 에서 뜻이 없어 넣지 않는다(__main__ 을 거치지 않음).
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path


def main() -> int:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from pmodel_sft import cli  # noqa: PLC0415
    from pmodel_sft import engine as E  # noqa: PLC0415

    real = E.train
    n = int(os.environ.get("PMODEL_SFT_TEST_GPUS", "1"))

    def cpu_train(spec, *, num_gpus, log=print):  # noqa: ANN001, ANN202
        from unittest.mock import patch

        from pmodel_sft import data

        spec = {**spec, "device": "cpu"}
        if target := os.environ.get("PMODEL_SFT_TEST_BATCH_IDS"):
            original_slice = data.rank_slice

            def record_batch(records, rank, world):
                batch = original_slice(records, rank, world)
                with Path(target).open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(batch) + "\n")
                return batch

            with patch.object(data, "rank_slice", record_batch):
                result = real(spec, num_gpus=num_gpus, log=log)
        else:
            result = real(spec, num_gpus=num_gpus, log=log)
        saved = os.environ.get("PMODEL_SFT_TEST_SAVE_TAP")
        if saved and spec.get("label_tap"):
            shutil.copyfile(spec["label_tap"], saved)
        return result

    if os.environ.get("PMODEL_SFT_TEST_DOUBLE_BOS"):
        from tokenizers import Tokenizer, processors  # noqa: PLC0415 — 음성 대조에서만 불러옴
        from transformers import AutoTokenizer  # noqa: PLC0415

        original = cli._break_exports

        def double_bos(model_dir):
            original(model_dir)
            tok_dir = model_dir.parent / "tokenizer"
            path = tok_dir / "tokenizer.json"
            backend = Tokenizer.from_file(str(path))
            backend.post_processor = processors.TemplateProcessing(
                single="<bos> $A", pair="<bos> $A $B", special_tokens=[("<bos>", 2)]
            )
            mutated = path.with_suffix(".tmp")
            backend.save(str(mutated))
            mutated.replace(path)
            # 설정만 바뀌고 id가 그대로인 손잡이는 대조가 될 수 없다.
            tok = AutoTokenizer.from_pretrained(tok_dir, local_files_only=True)
            text = tok.bos_token + "합성"
            assert tok(text, add_special_tokens=False)["input_ids"][:2].count(2) == 1
            assert tok(text, add_special_tokens=True)["input_ids"][:2] == [2, 2]

        cli._break_exports = double_bos

    E.gpu_status = lambda: (True, n, "CPU 대역(시험 구동기)")
    E.train = cpu_train
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
