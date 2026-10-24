# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N818 — 계약·fixture 예외 이름
"""하위 프로세스(도구) 네트워크 차단 — 이 디렉터리를 `PYTHONPATH` 앞에 두면 인터프리터가 시작할 때 읽는다(docs/tools/spine.md §5.13).

시험 프로세스 자신은 pytest-socket(`--disable-socket`)으로 막고, 그 프로세스가 띄우는 도구(spine 실행기 → stub)는 이 파일로 막는다.
spine 실행기는 바깥 env 의 PYTHONPATH 를 지우지 않고 앞에 도구 src 만 더하므로 차단이 그대로 이어진다.

막는 것: AF_UNIX 밖의 `socket.connect`·`connect_ex`·`sendto`·`sendmsg`, 그리고 `socket.getaddrinfo`(이름 풀이). 막히면
`NetworkBlocked`(OSError 하위 — 도구의 보통 네트워크 오류 처리로 흘러가되 메시지 머리 `pmodel-netblock:` 로 구별)를 올린다.
차단이 실제로 걸렸는지는 env `PMODEL_NETBLOCK_LOG=<파일>` 를 주면 막을 때마다 한 줄을 덧붙여 남긴다(음성 대조가 읽음).
"""

from __future__ import annotations

import os
import socket

MARK = "pmodel-netblock:"


class NetworkBlocked(OSError):
    """시험 환경의 네트워크 차단(pmodel_testing.netblock)."""


def _log(what: str) -> None:
    p = os.environ.get("PMODEL_NETBLOCK_LOG")
    if p:
        try:
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"{os.getpid()}\t{what}\n")
        except OSError:
            pass


def _blocked(what: str) -> NetworkBlocked:
    _log(what)
    return NetworkBlocked(f"{MARK} 시험 환경에서 네트워크가 차단됨({what})")


_orig = {
    name: getattr(socket.socket, name) for name in ("connect", "connect_ex", "sendto", "sendmsg")
}


def _guard(name: str):
    orig = _orig[name]

    def wrapped(self, *args, **kwargs):
        if getattr(self, "family", None) != getattr(socket, "AF_UNIX", object()):
            raise _blocked(f"socket.{name}")
        return orig(self, *args, **kwargs)

    wrapped.__name__ = name
    return wrapped


for _name in _orig:
    setattr(socket.socket, _name, _guard(_name))

_orig_getaddrinfo = socket.getaddrinfo


def _getaddrinfo(*args, **kwargs):
    raise _blocked("socket.getaddrinfo")


socket.getaddrinfo = _getaddrinfo
socket.pmodel_netblock = True  # 차단이 실린 프로세스 표지(시험이 하위 프로세스에서 확인)
