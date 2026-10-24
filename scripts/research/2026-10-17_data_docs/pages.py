"""compact 출력처럼 쪽별로 한 줄씩, 지정 쪽만 잘라 보여줌(JSON 예시는 생략). 인자: <md> <쪽 목록 예: 2-5,9> [쪽당 최대 글자]"""
import re, sys
t = open(sys.argv[1], encoding="utf-8").read()
want = set()
for part in sys.argv[2].split(","):
    a, _, b = part.partition("-"); want |= set(range(int(a), int(b or a) + 1))
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 4000
for blk in re.split(r"(?m)^## 쪽 ", t)[1:]:
    head, _, body = blk.partition("\n")
    n = int(head.split()[0])
    if n in want:
        body = re.sub(r"\s*\n\s*", " ", body.strip())
        body = re.sub(r"\{[^{}]{300,}\}", "{…JSON 생략…}", body)
        body = re.sub(r"^‘2\d년[^v]*v\d\.\d+\s*", "", body)
        print(f"## 쪽 {n} :: {body[:lim]}")
