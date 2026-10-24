"""재현성 보조: 두 출력 루트의 같은 이름 산출물을 content_id·files[](path·sha256·size)·derivation_key·params_hash·measures 로 비교.
실행: cd /tmp && python3 -I repro_compare.py <루트A> <루트B> [--names law-raw,law-text,...] [--ids-a <6개>] [--ids-b <6개>] [--verify-disk]
  루트 = output 디렉터리(그 아래 ingest/<이름>/<id>/) 또는 output/ingest 자체.
  --ids-* 가 없으면 이름마다 manifest.created 가 가장 새로운 것을 고르고, 고른 id 를 출력한다.
  --verify-disk: 디스크 파일 sha256 을 다시 재 manifest.files[] 와 대조(느림).
판정: 마지막 줄 REPRO_DIFF=<다른 이름 수>, 종료 코드 0(전부 같음)/1(다름)/2(못 찾음).
measures 는 wall_seconds 를 빼고 비교하며 정보로만 적는다(content_id 밖).
"""
import sys, os, json, glob, hashlib, argparse

NAMES = ("law-raw", "law-text", "precedent-raw", "precedent-text", "admrul-raw", "admrul-text")


def root_ing(r):
    return os.path.join(r, "ingest") if os.path.isdir(os.path.join(r, "ingest")) else r


def pick(ing, name, ids):
    if ids and name in ids:
        c = [p for p in glob.glob(os.path.join(ing, name, ids[name] + "*")) if os.path.isfile(os.path.join(p, "manifest.json"))]
        return c[0] if len(c) == 1 else None
    c = [p for p in glob.glob(os.path.join(ing, name, "*")) if os.path.isfile(os.path.join(p, "manifest.json"))]
    return max(c, key=lambda p: json.load(open(os.path.join(p, "manifest.json")))["created"]) if c else None


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""): h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("--names", default=",".join(NAMES))
    ap.add_argument("--ids-a"); ap.add_argument("--ids-b"); ap.add_argument("--verify-disk", action="store_true")
    x = ap.parse_args()
    ia = dict(s.split("=", 1) for s in x.ids_a.split(",")) if x.ids_a else {}
    ib = dict(s.split("=", 1) for s in x.ids_b.split(",")) if x.ids_b else {}
    A, Bn = root_ing(x.a), root_ing(x.b); ndiff = 0; missing = 0
    for name in x.names.split(","):
        pa, pb = pick(A, name, ia), pick(Bn, name, ib)
        if not pa or not pb:
            print(f"{name}: 못 찾음 A={pa} B={pb}"); missing += 1; continue
        ma, mb = (json.load(open(os.path.join(p, "manifest.json"))) for p in (pa, pb))
        diffs = []
        for k in ("content_id", "derivation_key", "params_hash", "type", "contract_version"):
            if ma.get(k) != mb.get(k): diffs.append(f"{k}: {ma.get(k)} ≠ {mb.get(k)}")
        fa = {f["path"]: (f["sha256"], f["size"]) for f in ma["files"]}; fb = {f["path"]: (f["sha256"], f["size"]) for f in mb["files"]}
        for p in sorted(set(fa) | set(fb)):
            if fa.get(p) != fb.get(p): diffs.append(f"files[{p}]: {fa.get(p)} ≠ {fb.get(p)}")
        if x.verify_disk:
            for root, ff in ((pa, ma["files"]), (pb, mb["files"])):
                for f in ff:
                    d = os.path.join(root, f["path"])
                    if not os.path.exists(d) or sha(d) != f["sha256"]: diffs.append(f"디스크 ≠ manifest: {d}")
        sa = json.load(open(os.path.join(pa, "measures.json"))); sb = json.load(open(os.path.join(pb, "measures.json")))
        mdiff = sorted(k for k in set(sa) | set(sb) if not k.endswith("wall_seconds") and sa.get(k) != sb.get(k))
        same = not diffs
        ndiff += not same
        print(f"{name:15s} A={os.path.basename(pa)} B={os.path.basename(pb)} {'같음' if same else '다름'}"
              f"{'' if not mdiff else ' (measures 다름: ' + ', '.join(mdiff[:8]) + ')'}")
        for d in diffs[:12]: print("   ", d)
    print(f"REPRO_DIFF={ndiff} MISSING={missing}")
    sys.exit(2 if missing else (1 if ndiff else 0))


if __name__ == "__main__":
    main()
