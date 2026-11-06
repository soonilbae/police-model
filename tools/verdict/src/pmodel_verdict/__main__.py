# SPDX-License-Identifier: Apache-2.0
"""`python -m pmodel_verdict <명령> …` — 네트워크를 쓰지 않는 CPU 도구(tool.toml network = false). 모델 라이브러리를 부르지 않는다."""

from .cli import main

raise SystemExit(main())
