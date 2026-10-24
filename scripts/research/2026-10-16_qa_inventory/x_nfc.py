"""원천 JSON 파일 단위 NFC 여부·NFC 변경 문자 종류 계수. 사용: x_nfc.py <outdir> <dir>..."""
import sys, os, unicodedata, collections, json
from multiprocessing import Pool
def one(p):
    b = open(p, 'rb').read()
    if b[:3] == b'\xef\xbb\xbf': b = b[3:]
    try: t = b.decode('utf-8')
    except UnicodeDecodeError: return (p, 'undecodable', 0, 0)
    if unicodedata.is_normalized('NFC', t): return (p, 'nfc', 0, 0)
    n = unicodedata.normalize('NFC', t)
    # 바뀐 글자 종류: 한글 자모(NFD 한글) / CJK 호환 한자 / 기타
    hj = sum(1 for ch in t if 0x1100 <= ord(ch) <= 0x11FF)
    cjk = sum(1 for ch in t if 0xF900 <= ord(ch) <= 0xFAFF or 0x2F800 <= ord(ch) <= 0x2FA1F)
    return (p, 'not_nfc', hj, cjk)
if __name__ == '__main__':
    outdir = sys.argv[1]; res = {}
    for d in sys.argv[2:]:
        fs = [os.path.join(d, f) for f in os.listdir(d) if f.endswith('.json')]
        c = collections.Counter(); hj = cjk = 0; ex = []
        with Pool(32) as pool:
            for p, st, a, b in pool.imap_unordered(one, fs, chunksize=200):
                c[st] += 1; hj += a; cjk += b
                if st != 'nfc' and len(ex) < 5: ex.append(os.path.basename(p))
        res[os.path.basename(d)] = {'files': len(fs), **c, 'jamo_chars': hj, 'cjk_compat_chars': cjk, 'examples': ex}
        print(os.path.basename(d), res[os.path.basename(d)], flush=True)
    json.dump(res, open(os.path.join(outdir, 'parts', 'nfc.json'), 'w'), ensure_ascii=False, indent=1)
