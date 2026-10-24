# SPDX-License-Identifier: Apache-2.0
"""pmodel-testing — 계약 테스트와 독립 검사기(test-engineer 소유).

여기 있는 검사기는 **제품 코드(tools/*/src)를 import 하지 않는다.** 제품의 postcheck 와 다른 손으로
같은 계약(types.toml·설계 §6.8)을 읽어 짠 오라클이라야 「안 될 때 잡힌다」를 보일 수 있기 때문이다.
"""

__version__ = "0.1.0"
