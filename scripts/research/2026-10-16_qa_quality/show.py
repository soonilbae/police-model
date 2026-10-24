"""검토 묶음을 사람이 읽기 좋게 출력. 사용: show.py <review.jsonl> [필드당 최대 글자]"""
import sys, json
p = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 400
for i, l in enumerate(open(p, encoding='utf-8')):
    d = json.loads(l)
    print(f'--- [{i}] pick={d.get("pick")}')
    for k, v in d.items():
        if k in ('source', 'pick'): continue
        s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
        s = s.replace('\n', ' / ')
        print(f'  {k}: {s[:n]}')
