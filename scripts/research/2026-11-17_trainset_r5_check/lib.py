"""r5 검증 공용 — 독립 구현(제품 코드 import 없음; 공휴일 표 데이터만 holidays.py 를 파일로 읽음)."""
import datetime as dt, io, json, re, unicodedata, importlib.util
import zstandard

WT = "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b"
OUT = "/tmp/ts5r5/root/output/trainset"
LAWDIR = "/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/"
SRC = WT + "/tools/trainset/src/pmodel_trainset/"


def zjson(path):
    with open(path, "rb") as f:
        r = zstandard.ZstdDecompressor().stream_reader(f)
        return [json.loads(l) for l in io.TextIOWrapper(r, encoding="utf-8") if l.strip()]


def load_holidays_table():
    spec = importlib.util.spec_from_file_location("hd_ro", SRC + "holidays.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---- 내가 기억으로 적은 공휴일(독립 대조용 — 이것도 원문 대조는 아님) ----
MINE = {
    "2021-01-01", "2021-02-11", "2021-02-12", "2021-02-13", "2021-03-01", "2021-05-05", "2021-05-19", "2021-06-06",
    "2021-08-15", "2021-08-16", "2021-09-20", "2021-09-21", "2021-09-22", "2021-10-03", "2021-10-04", "2021-10-09",
    "2021-10-11", "2021-12-25",
    "2022-01-01", "2022-01-31", "2022-02-01", "2022-02-02", "2022-03-01", "2022-03-09", "2022-05-05", "2022-05-08",
    "2022-06-01", "2022-06-06", "2022-08-15", "2022-09-09", "2022-09-10", "2022-09-11", "2022-09-12", "2022-10-03",
    "2022-10-09", "2022-10-10", "2022-12-25",
    "2023-01-01", "2023-01-21", "2023-01-22", "2023-01-23", "2023-01-24", "2023-03-01", "2023-05-05", "2023-05-27",
    "2023-05-29", "2023-06-06", "2023-08-15", "2023-09-28", "2023-09-29", "2023-09-30", "2023-10-02", "2023-10-03",
    "2023-10-09", "2023-12-25",
    "2024-01-01", "2024-02-09", "2024-02-10", "2024-02-11", "2024-02-12", "2024-03-01", "2024-04-10", "2024-05-05",
    "2024-05-06", "2024-05-15", "2024-06-06", "2024-08-15", "2024-09-16", "2024-09-17", "2024-09-18", "2024-10-01",
    "2024-10-03", "2024-10-09", "2024-12-25",
}


def holiday_set():
    hd = load_holidays_table()
    return {d for rows in hd.TABLE.values() for d, _n, _s in rows}


# ---- 규칙(내 지식으로 독립 기재: value, unit) — 전부 초일 불산입·연장 ----
RULE_IND = {
    "crim_appeal_7d": (7, "day"), "crim_final_appeal_7d": (7, "day"), "crim_immediate_kogo_7d": (7, "day"),
    "crim_summary_order_7d": (7, "day"), "crim_appeal_brief_20d": (20, "day"), "crim_final_appeal_brief_20d": (20, "day"),
    "crim_jaejeong_10d": (10, "day"), "summary_trial_7d": (7, "day"), "admin_suit_known_90d": (90, "day"),
    "admin_suit_made_1y": (1, "year"), "admin_appeal_known_90d": (90, "day"), "admin_appeal_made_180d": (180, "day"),
    "fine_objection_60d": (60, "day"), "traffic_fine_10d": (10, "day"), "minor_offense_fine_10d": (10, "day"),
}


def closed(d, hs):
    return d.weekday() >= 5 or d.isoformat() in hs


def ind_calc(rid, start, hs):
    n, unit = RULE_IND[rid]
    s = start + dt.timedelta(days=1)  # 초일 불산입 → 센 첫날
    if unit == "day":
        end = s + dt.timedelta(days=n - 1)
    else:  # 민법 160: 연 = (센 첫날의) n 년 뒤 같은 날의 전날
        ty = s.year + n
        try:
            end = dt.date(ty, s.month, s.day) - dt.timedelta(days=1)
        except ValueError:
            end = dt.date(ty, s.month + 1, 1) - dt.timedelta(days=1)
    ext = 0
    while closed(end, hs):
        end += dt.timedelta(days=1)
        ext += 1
    return end, ext


def law_docs():
    import glob
    docs = [d for p in sorted(glob.glob(LAWDIR + 'shard_*.jsonl.zst')) for d in zjson(p)]
    by = {}
    for d in sorted(docs, key=lambda x: x["id"]):
        if (d.get("metadata") or {}).get("doc_kind") != "law_main":
            continue
        nm = unicodedata.normalize("NFC", (((d.get("metadata") or {}).get("src") or {}).get("법령명_한글") or "").strip())
        by.setdefault(nm, []).append(d)
    return by


H = re.compile(r"^## (제\s*\d+\s*조(?:\s*의\s*\d+)?)")


def articles(text):
    """조 열쇠 → 조 글(첫 것만; 중복은 '#dup' 접미)."""
    out = {}
    cur = None
    for ln in text.split("\n"):
        if ln.startswith("## "):
            m = H.match(ln)
            cur = re.sub(r"\s+", "", m.group(1)) if m else None
            if cur and cur in out:
                cur = cur + "#dup"
            if cur:
                out[cur] = []
            continue
        if cur is not None:
            out[cur].append(ln)
    return {k: unicodedata.normalize("NFC", "\n".join(v).strip()) for k, v in out.items()}
