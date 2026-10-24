"""119 QA 보충 — 지문이 말뭉치 본문 발췌인가, 말뭉치에 없는 source_id, 출력 조건(글자·문장 수·접두) 준수율, 말투(persona) 준수 근사. 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
R = ROOT['aihub_national_archives']
def sents(s): return [x for x in re.split(r'(?<=[.?!])\s+', s.strip()) if x.strip()]
def main():
    corp = {}
    for m in members(R):
        if m['kind'] == '원천' and m['path'].endswith('.json'):
            x = load_json(f'{R}/{m["path"]}')['data'][0]; corp[x['source_id']] = (nospace(x['corpus']), m['split'], x['title'])
    qa = []
    for fn in ('training(의문사).json', 'training(yes,no).json', 'validation(의문사).json', 'validation(yes,no).json'):
        for x in load_json(f'{R}/{fn}')['data']:
            lb = x['labels'][0]; ins = {}
            for i in lb['instructs']:
                for mm in i['meta']: ins[mm['category']] = (mm['type'], i['text'])
            qa.append((fn, x, ins, lb['response']))
    out = {}; inc = collections.Counter(); miss = collections.Counter(); missdoc = {}
    for fn, x, ins, resp in qa:
        c = corp.get(x['source_id'])
        if not c: inc['source_id 말뭉치에 없음'] += 1; miss[x['source_id']] += 1; missdoc[x['source_id']] = (x.get('title'), x.get('publisher'), x.get('raw_filename')); continue
        ctx = nospace(x['context'])
        if ctx and ctx in c[0]: inc['지문 = 말뭉치 발췌(공백 무시 부분문자열)'] += 1
        else:
            # 앞 60자 / 뒤 60자 기준
            inc['지문 앞 40자 있음' if ctx[:40] in c[0] else '지문 앞 40자도 없음'] += 1
    out['ctx_in_corpus'] = dict(inc); out['missing_sources'] = len(miss); out['missing_examples'] = [(k, v, missdoc[k]) for k, v in miss.most_common(8)]
    # 출력 조건 준수
    comp = collections.Counter(); ex = []
    NUMK = {'한': 1, '두': 2, '세': 3, '네': 4, '다섯': 5, '여섯': 6}
    for fn, x, ins, resp in qa:
        t, txt = ins.get('output', (None, ''))
        r = resp.strip()
        if t == 1:
            nums = [int(n) for n in re.findall(r'(\d+)\s*자', txt)]
            if re.search(r'이하|최대|넘기지|넘지', txt) and len(nums) == 1: ok = len(r) <= nums[0]
            elif re.search(r'이상|최소', txt) and len(nums) == 1: ok = len(r) >= nums[0]
            elif len(nums) >= 2: ok = min(nums) <= len(r) <= max(nums)
            else: comp['글자 조건 해석 불가'] += 1; continue
            comp[f'글자 수 조건 {"준수" if ok else "위반"}'] += 1
            if not ok and len(ex) < 4: ex.append((txt, len(r), r[:120]))
        elif t == 2:
            m = re.search(r'(\d+|한|두|세|네|다섯|여섯)\s*문장', txt)
            if not m: comp['문장 조건 해석 불가'] += 1; continue
            n = int(m.group(1)) if m.group(1).isdigit() else NUMK[m.group(1)]
            k = len(sents(r))
            if re.search(r'이하|최대|넘기지|넘지|까지|이내', txt): ok = k <= n
            elif re.search(r'이상|최소', txt): ok = k >= n
            else: ok = k == n
            comp[f'문장 수 조건 {"준수" if ok else "위반"}'] += 1
        elif t == 3:
            m = re.search(r"['‘\"“]([^'’\"”]{1,15})['’\"”]", txt)
            if m and re.search(r'시작|앞에|붙여|달아', txt):
                pre = m.group(1).strip()
                comp[f'접두 조건 {"준수" if r.startswith(pre) or r.startswith(pre.rstrip()) else "위반"}'] += 1
            else: comp['형식 조건(기타)'] += 1
    out['output_compliance'] = dict(comp); out['output_violation_examples'] = ex
    # 말투 근사: 존댓말 지시(1,2) 응답이 「요/니다/세요」로 끝나는가, 반말(3,4) 응답이 그렇지 않은가
    tone = collections.Counter()
    for fn, x, ins, resp in qa:
        p = ins.get('persona', (None,))[0]; r = re.sub(r'[\s.!?"\')\]]+$', '', resp.strip())
        polite = bool(re.search(r'(요|니다|세요|죠|까)$', r))
        tone[(('존댓말' if p in (1, 2) else '반말'), '존댓말 끝' if polite else '그 밖의 끝')] += 1
    out['persona_tone'] = [[list(k), v] for k, v in sorted(tone.items())]
    write_part('x_119_qa', out); print(json.dumps(out, ensure_ascii=False, indent=1))
if __name__ == '__main__': main()
