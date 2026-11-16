import zstandard, json, glob, re
d = zstandard.ZstdDecompressor()
for f in sorted(glob.glob('/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents/shard_000000.jsonl.zst')):
    with open(f, 'rb') as fh:
        buf = d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r = json.loads(line)
        if r['id'] in ('prec:100006', 'prec:100005'):
            t = r['text']
            print(r['id'], r['metadata']['src'].get('사건명'), r['metadata']['src'].get('사건번호'))
            print(t[:900].replace('\n\n', '\n'))
            print('---')
