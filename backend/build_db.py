"""Build glsearch.db (SQLite) for the 혈당체크 API.

Usage: python3 build_db.py <processed_foods.csv> <dishes_full.csv.gz> [out.db]
"""
import gzip, json, os, shutil, sqlite3, sys, time
from collections import defaultdict
from statistics import median

from pipeline import build
from glcore import norm, detail


def main():
    src_p, src_d = sys.argv[1:3]
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glsearch.db')
    t0 = time.time()
    items, _, _ = build(src_p, src_d)
    print(f'{len(items)} items in {time.time() - t0:.0f}s')

    cats, srcs = {}, {}
    cid = lambda t, table: table.setdefault(t, len(table))
    for it in items:
        it['c'] = cid(it['c'], cats)
        it['src'] = cid(it['src'], srcs)
    cat_list, src_list = list(cats), list(srcs)

    # Group items that share a name. Many makers register a product called just "떡볶이",
    # and a basic food absorbs its aliases (쌀밥, 공기밥 -> 흰쌀밥).
    alias_of = {}
    for it in items:
        if it['k'] == 0:
            for a in [it['n']] + it['a']:
                alias_of.setdefault(norm(a), norm(it['n']))
    groups = defaultdict(list)
    for it in items:  # 음식DB variants "떡볶이_카레" share the base name "떡볶이"
        key = norm(it.get('base') or it['n'])
        groups[alias_of.get(key, key)].append(it)

    rows, grows = [], []
    for gid, (key, members) in enumerate(sorted(groups.items())):
        d = {it['id']: detail(it, cat_list, src_list) for it in members}
        kind = min(it['k'] for it in members)
        best = [it for it in members if it['k'] == kind]
        if kind == 1:  # prefer the plain dish ("떡볶이" over "떡볶이 카레"), then no franchise
            rep = min(best, key=lambda it: (norm(it['n']) != key, it['b'] != '', it['id']))
        elif kind == 2 and len(best) > 2:  # the product closest to the median carbohydrate
            mid = median(d[it['id']]['avail'] for it in best)
            rep = min(best, key=lambda it: (abs(d[it['id']]['avail'] - mid), it['id']))
        else:
            rep = best[0]
        r = d[rep['id']]
        gname = rep.get('base') or rep['n']
        grows.append((gid, gname, key, kind, len(members), rep['id'], r['gl_main'], r['level'],
                      r['servings'][r['main']]['label'], r['brand'] if len(members) == 1 else '',
                      '|'.join(norm(a) for a in rep.get('a', []))))
        for it in members:
            raw = {k: v for k, v in it.items() if k not in ('id', 'a', 'base') and v not in (None, '', [])}
            raw['m'] = [None if x is None else round(x, 2) for x in it['m']]
            if 'sa' in raw and not any(raw['sa']):
                del raw['sa']
            rows.append((it['id'], gid, it['k'], it['n'], it['b'], d[it['id']]['gl_main'], d[it['id']]['level'],
                         d[it['id']]['servings'][d[it['id']]['main']]['label'],
                         json.dumps(raw, ensure_ascii=False, separators=(',', ':'))))

    if os.path.exists(out):
        os.remove(out)
    db = sqlite3.connect(out)
    db.executescript('''
      CREATE TABLE groups(gid INTEGER PRIMARY KEY, name TEXT, nname TEXT, kind INT, n INT, rep INT,
                          gl REAL, level TEXT, main_label TEXT, brand TEXT, aliases TEXT);
      CREATE TABLE items(id INTEGER PRIMARY KEY, gid INT, kind INT, name TEXT, brand TEXT,
                         gl REAL, level TEXT, main_label TEXT, raw TEXT);
      CREATE INDEX items_gid ON items(gid);
      CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
    ''')
    db.executemany('INSERT INTO groups VALUES (?,?,?,?,?,?,?,?,?,?,?)', grows)
    db.executemany('INSERT INTO items VALUES (?,?,?,?,?,?,?,?,?)', rows)
    db.executemany('INSERT INTO meta VALUES (?,?)', [('cats', json.dumps(cat_list, ensure_ascii=False)),
                                                    ('srcs', json.dumps(src_list, ensure_ascii=False)),
                                                    ('built', time.strftime('%Y-%m-%d'))])
    db.commit()
    db.execute('VACUUM')
    db.close()
    with open(out, 'rb') as f, gzip.open(out + '.gz', 'wb', compresslevel=6) as g:  # deploy copy (Vercel upload limit)
        shutil.copyfileobj(f, g, 1 << 20)
    print(f'{len(grows)} groups, {len(rows)} items -> {out} ({os.path.getsize(out) / 1e6:.0f} MB, '
          f'gz {os.path.getsize(out + ".gz") / 1e6:.0f} MB) in {time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
