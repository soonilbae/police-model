# SPDX-License-Identifier: Apache-2.0
"""합성 청크의 qgen 머리·후보 압축 바이트 골든 생성기."""

from pathlib import Path
from tempfile import TemporaryDirectory

import qgen_fx as Q

GOLDEN = Path(__file__).with_name("fixtures") / "qgen"


def generate(work: Path) -> dict[str, bytes]:
    out = work / "out"
    params = Q.world(out, rows=Q.chunks()[:1])
    code, status, log = Q.run(params, out, work / "run")
    if code:
        raise RuntimeError(log)
    directory = out / status["qgen"]
    paths = [directory / "qgen.json", *sorted((directory / "candidates").glob("*.jsonl.zst"))]
    if len(paths) < 2:
        raise ValueError("후보 샤드가 없습니다")
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in paths}


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        for name, data in generate(Path(tmp)).items():
            path = GOLDEN / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
