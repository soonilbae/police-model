import sys, json, glob, os
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
import pandas as pd, csv
def load_rows():
    cache = f'{OUT}/rows.parquet'
    if os.path.exists(cache):
        return pd.read_parquet(cache)
    idx = json.load(open(f'{PARTS}/c1_index.json'))
    cols = idx['cols']
    dfs = []
    for name, n in sorted(idx['files']):
        df = pd.read_csv(f'{OUT}/rows/{name}.tsv', sep='\t', header=None, names=cols, dtype=str, quoting=csv.QUOTE_NONE, keep_default_na=False)
        assert len(df) == n, (name, len(df), n)
        df['rowfile'] = name
        dfs.append(df)
    df = pd.concat(dfs, ignore_index=True)
    for c in ['aug_id', 'n_chars', 'n_eoj', 'n_hangul', 'n_jamo', 'n_case', 'n_lawcite', 'n_lawq', 'n_police', 'n_safety']:
        df[c] = df[c].astype('int64')
    df['avg_hw'] = df['avg_hw'].astype(float)
    df['data_count_n'] = pd.to_numeric(df['data_count'], errors='coerce')
    df.to_parquet(cache)
    return df
def load_sigs():
    idx = json.load(open(f'{PARTS}/c1_index.json'))
    import numpy as np
    return np.concatenate([np.load(f'{OUT}/sig/{name}.npy') for name, n in sorted(idx['files'])])
