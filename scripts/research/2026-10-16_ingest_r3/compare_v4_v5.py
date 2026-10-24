"""세 원천(law·precedent·admrul) 수지 대조: 회차 2 판 4 산출물 vs 회차 3 판 5 산출물(measures.json).
사용: python3 -I compare_v4_v5.py <output> <원천=판4 text id,판5 text id> …"""
import json, sys
out = sys.argv[1]
KEYS = ("ingest.records_read", "ingest.records_parse_error", "ingest.records_history_excluded", "ingest.documents",
        "ingest.documents_by_kind", "ingest.source_text_chars", "ingest.text_chars", "ingest.text_chars_by_kind",
        "ingest.exclude_reason_counts", "ingest.triage_flag_counts", "ingest.nfc_changed_records", "ingest.dup_groups",
        "ingest.render_box_table_fallback", "ingest.render_html_table_flattened")
for arg in sys.argv[2:]:
    src, ids = arg.split("=")
    a, b = ids.split(",")
    ma = json.load(open(f"{out}/ingest/{src}-text/{a}/measures.json"))
    mb = json.load(open(f"{out}/ingest/{src}-text/{b}/measures.json"))
    print(f"== {src}: 판4 {a} → 판5 {b}  documents_by_role={mb.get('ingest.documents_by_role')}")
    for k in KEYS:
        va, vb = ma.get(k), mb.get(k)
        if isinstance(va, dict) or isinstance(vb, dict):
            ks = sorted(set(va or {}) | set(vb or {}))
            diff = {x: ((va or {}).get(x), (vb or {}).get(x)) for x in ks if (va or {}).get(x) != (vb or {}).get(x)}
            print(f"  {k}: {'같음' if not diff else diff}")
        else:
            print(f"  {k}: {va} → {vb}{'' if va == vb else f'  (차이 {(vb or 0) - (va or 0):+})'}")
