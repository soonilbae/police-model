"""Whitespace-only edit offset map (porting target: shared lib used by pdf2md + prep).
Invariant checked: dst differs from src only in whitespace (non-whitespace chars identical, same order).
Map = sorted anchors (dst_off, src_off) at every point where the delta changes; between anchors the
mapping is a constant shift. dst->src and src->dst lookups are O(log n) via bisect."""
import bisect

class SpaceEditMap:
    def __init__(self, src: str, dst: str):
        self.anchors_d = []; self.anchors_s = []
        i = j = 0; n, m = len(src), len(dst)
        last_delta = None
        while j < m or i < n:
            if j < m and i < n and src[i] == dst[j]:
                d = i - j
                if d != last_delta:
                    self.anchors_d.append(j); self.anchors_s.append(i); last_delta = d
                i += 1; j += 1
            elif j < m and dst[j].isspace():
                j += 1; last_delta = None          # inserted whitespace (maps to next src char)
            elif i < n and src[i].isspace():
                i += 1; last_delta = None          # deleted whitespace
            else:
                raise ValueError(f'non-whitespace mismatch at src {i} dst {j}: {src[i:i+10]!r} vs {dst[j:j+10]!r}')
        self.n_src, self.n_dst = n, m

    def to_src(self, dpos: int) -> int:
        k = bisect.bisect_right(self.anchors_d, dpos) - 1
        if k < 0: return 0
        return min(self.anchors_s[k] + (dpos - self.anchors_d[k]), self.n_src)

    def to_dst(self, spos: int) -> int:
        k = bisect.bisect_right(self.anchors_s, spos) - 1
        if k < 0: return 0
        return min(self.anchors_d[k] + (spos - self.anchors_s[k]), self.n_dst)

    def to_json(self):
        return {"n_src": self.n_src, "n_dst": self.n_dst, "anchors": list(zip(self.anchors_d, self.anchors_s))}
