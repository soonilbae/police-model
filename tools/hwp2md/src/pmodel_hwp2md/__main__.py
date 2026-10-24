# SPDX-License-Identifier: Apache-2.0
from .cli import main

if __name__ == "__main__":  # forkserver·spawn 이 __main__ 을 다시 불러올 때 명령을 다시 돌리지 않게
    raise SystemExit(main())
