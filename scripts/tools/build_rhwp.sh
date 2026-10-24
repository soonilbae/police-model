#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# rhwp(hwp2md 엔진)를 이 기계에서 소스로 빌드한다 — 그 기계의 glibc 에 맞춰 빌드되므로 릴리스 바이너리(glibc 2.39 필요) 문제가 없다.
#
# 전제(이 스크립트가 설치하지 않는 것):
#   - **인터넷**: Rust 설치(rustup — https://sh.rustup.rs), rhwp 소스(git clone github.com/edwardkim/rhwp), crate 내려받기(cargo).
#     폐쇄망에서는 돌지 않는다(오프라인 번들은 아직 없음).
#   - **C 링커와 기본 빌드 도구**: `cc`(gcc 또는 clang) — Rust 가 최종 링크에 씀. 그리고 `git`·`curl`.
#   - sudo 불필요: Rust 는 사용자 홈(~/.cargo)에. 기본 빌드에는 skia 렌더러가 없어 폰트 개발 패키지도 필요 없다.
#
# 산출 자리: <work_dir>/tools/bin/rhwp — hwp2md 가 찾는 자리와 같다(docs/tools/hwp2md.md §4.1). work_dir 은
#   ① 인자 --work-dir <경로>  ② env PMODEL_WORK  ③ 저장소 루트 pmodel.toml 의 work_dir(상대경로면 pmodel.toml 기준)  ④ <저장소>/work
#   순서로 정한다(도구의 경로 규칙과 같음). 소스는 <work_dir>/tools/rhwp-src(git 밖).
# 판 고정: 아래 TAG·COMMIT 을 바꿀 때는 표본 회귀(같은 표본 → 같은 출력)와 hwp2md 행동 대조 탐침 digest 를 다시 확인한다.
#   근거: docs/research/2026-10-15_rhwp-review.md, D2-0017. 빌드 결과 해시는 기계마다 다를 수 있다(판 + 행동 대조로 고정 — §4.1).
set -euo pipefail
TAG=v0.8.7
COMMIT=1a76570e833917d15817415a53c09ad61ab3203f
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

WORK=""
while [ $# -gt 0 ]; do
  case "$1" in
    --work-dir) WORK="$2"; shift 2 ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "모르는 인자: $1 (쓸 수 있는 것: --work-dir <경로>)" >&2; exit 2 ;;
  esac
done
if [ -z "$WORK" ] && [ -n "${PMODEL_WORK:-}" ]; then WORK="$PMODEL_WORK"; fi
if [ -z "$WORK" ] && [ -f "$ROOT/pmodel.toml" ]; then
  WORK="$(python3 -I -c 'import sys, tomllib, pathlib
p = pathlib.Path(sys.argv[1]); d = tomllib.loads(p.read_text(encoding="utf-8")).get("work_dir")
print("" if not isinstance(d, str) else (d if pathlib.Path(d).is_absolute() else str(p.parent / d)))' "$ROOT/pmodel.toml")"
fi
[ -n "$WORK" ] || WORK="$ROOT/work"
WORK="$(mkdir -p "$WORK" && cd "$WORK" && pwd)"
DEST="$WORK/tools"
mkdir -p "$DEST/bin"
echo "rhwp 빌드: work_dir = $WORK → $DEST/bin/rhwp"

command -v cc >/dev/null || { echo "C 링커(cc)가 없다 — gcc 또는 clang 을 설치한 뒤 다시 돌린다" >&2; exit 1; }
command -v git >/dev/null || { echo "git 이 없다" >&2; exit 1; }
command -v "$HOME/.cargo/bin/cargo" >/dev/null || { curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --no-modify-path; }
export PATH="$HOME/.cargo/bin:$PATH"
[ -d "$DEST/rhwp-src" ] || git clone --depth 1 --branch "$TAG" https://github.com/edwardkim/rhwp.git "$DEST/rhwp-src"
test "$(git -C "$DEST/rhwp-src" rev-parse HEAD)" = "$COMMIT" || { echo "커밋 불일치: 기대 $COMMIT" >&2; exit 1; }
(cd "$DEST/rhwp-src" && cargo build --release --bin rhwp)
cp "$DEST/rhwp-src/target/release/rhwp" "$DEST/bin/rhwp"
"$DEST/bin/rhwp" --version
sha256sum "$DEST/bin/rhwp"
