"""Remove rows this generator appended earlier (keys absent from the pre-run
backup, prefixed with one of our quest sids, flag id ours) so build.py can
re-append the current version."""
import csv, re, sys, os
ROOT = '/Users/cmarshall/Desktop/7million-src/data/texts/'
BK = os.path.dirname(os.path.abspath(__file__)) + '/csv_backup/'
SIDS = set(int(x) for x in open(os.path.dirname(os.path.abspath(__file__)) + '/my_sids.txt').read().split())
FIDS = set(int(x) for x in open(os.path.dirname(os.path.abspath(__file__)) + '/my_fids.txt').read().split())
NEWQ = {41310, 41320, 41330}


def keys_of(path):
    ks = set()
    with open(path, encoding='utf-8') as f:
        for row in csv.reader(f, delimiter=';', quotechar='"'):
            if len(row) >= 2:
                ks.add(row[1])
    return ks


def mine(key, topic):
    p = key.split('.')
    if topic == 'quest':
        return p[0].isdigit() and int(p[0]) in NEWQ
    return len(p) >= 2 and p[0].isdigit() and p[1].isdigit() and int(p[0]) in SIDS and int(p[1]) in FIDS


for lang in ('eng', 'ger'):
    for topic in ('flag', 'quest'):
        fn = '%s_%s.csv' % (lang, topic)
        old = keys_of(BK + fn)
        text = open(ROOT + fn, encoding='utf-8').read()
        # walk logical CSV records keeping raw text
        out, removed = [], 0
        buf = ''
        for line in text.splitlines(keepends=True):
            buf += line
            if buf.count('"') % 2:      # inside a quoted multi-line field
                continue
            rec = buf; buf = ''
            parts = rec.split(';', 2)
            key = parts[1] if len(parts) >= 2 else ''
            if key and key not in old and mine(key, topic):
                removed += 1
                continue
            out.append(rec)
        if buf:
            out.append(buf)
        if removed:
            open(ROOT + fn, 'w', encoding='utf-8').write(''.join(out))
        print(fn, 'removed', removed)
