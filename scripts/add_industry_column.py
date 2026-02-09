#!/usr/bin/env python3
"""
Adds an `industry` column to SGJobData.csv by extracting the first entry
from the `categories` (or similar) field. Writes output to
`SGJobData_with_industry.csv` by default.

Usage:
    python scripts/add_industry_column.py [--input SGJobData.csv] [--output SGJobData_with_industry.csv]

The script reads in chunks to handle large files.
"""
import argparse
import pandas as pd
import os
import ast


def find_categories_col(cols):
    candidates = [c for c in cols if c.lower() in ('categories', 'category', 'tags')]
    if candidates:
        return candidates[0]
    # fallback: look for 'cat' substring
    for c in cols:
        if 'cat' in c.lower():
            return c
    return None


def extract_industry(val):
    if pd.isna(val):
        return ''
    if isinstance(val, (list, tuple)) and val:
        return str(val[0]).strip()
    if isinstance(val, str):
        s = val.strip()
        if s == '':
            return ''
        # Try to parse as Python list or JSON-like list
        try:
            parsed = ast.literal_eval(s)
            if isinstance(parsed, (list, tuple)) and parsed:
                return str(parsed[0]).strip()
        except Exception:
            pass
        # split by common separators
        for sep in ['|', ';', ',', '/']:
            if sep in s:
                parts = [p.strip() for p in s.split(sep) if p.strip()]
                if parts:
                    return parts[0]
        # fallback: return the string as-is
        return s
    # other types
    return str(val)


def process_file(input_path, output_path, chunksize=100000):
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    reader = pd.read_csv(input_path, chunksize=chunksize, iterator=True, dtype=str)

    first_chunk = True
    categories_col = None
    total = 0
    for chunk in reader:
        if categories_col is None:
            categories_col = find_categories_col(chunk.columns)
        if categories_col is None:
            # create empty industry column
            chunk['industry'] = ''
        else:
            chunk['industry'] = chunk[categories_col].apply(extract_industry)

        # write
        if first_chunk:
            chunk.to_csv(output_path, index=False, mode='w')
            first_chunk = False
        else:
            chunk.to_csv(output_path, index=False, header=False, mode='a')

        total += len(chunk)

    print(f"Processed {total} rows. Wrote {output_path}. (Categories column used: {categories_col})")


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', '-i', default='SGJobData.csv', help='Input CSV path')
    p.add_argument('--output', '-o', default='SGJobData_with_industry.csv', help='Output CSV path')
    p.add_argument('--chunksize', '-c', type=int, default=100000, help='Rows per chunk')
    args = p.parse_args()

    process_file(args.input, args.output, chunksize=args.chunksize)


if __name__ == '__main__':
    main()
