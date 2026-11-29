"""혈당체크 API.

Run:  uvicorn app:app --reload        (from backend/)
Env:  GLSEARCH_DB       path to glsearch.db (default: next to this file; falls back to glsearch.db.gz unpacked into /tmp)
      GLSEARCH_FRONTEND path to the frontend folder to serve at / (default: ../frontend, skipped if missing)
      GLSEARCH_CORS     comma-separated allowed origins for a separately hosted frontend (default: *)
"""
import gzip, heapq, json, os, shutil, sqlite3, tempfile
from bisect import bisect_right
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from glcore import norm, detail

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.environ.get('GLSEARCH_FRONTEND', os.path.join(HERE, '..', 'frontend'))


def find_db():
    """glsearch.db next to this file, or glsearch.db.gz unpacked into /tmp (Vercel ships only the .gz)."""
    path = os.environ.get('GLSEARCH_DB', os.path.join(HERE, 'glsearch.db'))
    if os.path.exists(path):
        return path
    gz = path + '.gz'
    tmp = os.path.join(tempfile.gettempdir(), 'glsearch.db')
    if not os.path.exists(tmp) and os.path.exists(gz):
        part = tmp + f'.{os.getpid()}'
        with gzip.open(gz, 'rb') as f, open(part, 'wb') as g:
            shutil.copyfileobj(f, g, 1 << 20)
        os.replace(part, tmp)
    if not os.path.exists(tmp):
        raise RuntimeError(f'no database at {path} or {gz}; run build_db.py')
    return tmp


DB_PATH = find_db()
db = sqlite3.connect(f'file:{DB_PATH}?mode=ro&immutable=1', uri=True, check_same_thread=False)
CATS = json.loads(db.execute("SELECT value FROM meta WHERE key='cats'").fetchone()[0])
SRCS = json.loads(db.execute("SELECT value FROM meta WHERE key='srcs'").fetchone()[0])

# Search index: every group's normalised name joined into one string, so str.find does the scanning in C.
G = db.execute('SELECT gid, name, nname, kind, n, rep, gl, level, main_label, brand, aliases FROM groups ORDER BY gid').fetchall()
STARTS, parts, pos = [], [], 0
for g in G:
    STARTS.append(pos)
    parts.append(g[2])
    pos += len(g[2]) + 1
BIG = '\n'.join(parts)
ALIASES = [(i, g[10].split('|')) for i, g in enumerate(G) if g[10]]

app = FastAPI(title='혈당체크 API')
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get('GLSEARCH_CORS', '*').split(','), allow_methods=['GET'])


def group_json(i):
    gid, name, _, kind, n, rep, gl, lv, main_label, brand, _ = G[i]
    return {'id': rep, 'name': name, 'count': n, 'brand': brand, 'gl': gl, 'level': lv, 'serving': main_label}


@lru_cache(maxsize=2048)
def search(q, limit):
    q = norm(q)
    if not q:
        return []
    scores = {}
    start, hits = 0, 0
    while hits < 40000:
        p = BIG.find(q, start)
        if p < 0:
            break
        i = bisect_right(STARTS, p) - 1
        at = p - STARTS[i]
        nn = G[i][2]
        base = 1000 if len(nn) == len(q) else 800 if at == 0 else 600 - 4 * min(at, 40)
        if base > scores.get(i, -1):
            scores[i] = base
        start, hits = p + 1, hits + 1
    for i, al in ALIASES:
        for a in al:
            if a == q:
                scores[i] = max(scores.get(i, -1), 960)
            elif a.startswith(q):
                scores[i] = max(scores.get(i, -1), 760)
    def total(i):
        kind, n, nn = G[i][3], G[i][4], G[i][2]
        return scores[i] + (150 if kind == 0 else 70 if kind == 1 else 0) + min(n, 30) - min(len(nn), 60)
    return [group_json(i) for i in heapq.nlargest(limit, scores, key=total)]


@app.get('/api/search')
def api_search(q: str = Query('', max_length=60), limit: int = Query(8, ge=1, le=30)):
    return {'q': q, 'results': search(q, limit)}


@app.get('/api/food/{item_id}')
def api_food(item_id: int):
    row = db.execute('SELECT gid, raw FROM items WHERE id=?', (item_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'not found')
    gid, raw = row
    d = detail(json.loads(raw), CATS, SRCS)
    d['id'] = item_id
    others = db.execute('SELECT id, name, brand, gl, level, main_label FROM items WHERE gid=? ORDER BY kind, name, brand LIMIT 120',
                        (gid,)).fetchall()
    d['group'] = {'name': G[gid][1], 'total': G[gid][4],
                  'items': [{'id': i, 'name': n, 'brand': b, 'gl': gl, 'level': lv, 'serving': ml}
                            for i, n, b, gl, lv, ml in others]}
    return d


@app.get('/api/health')
def health():
    return {'ok': True, 'groups': len(G)}


if os.path.isdir(FRONTEND):
    app.mount('/', StaticFiles(directory=FRONTEND, html=True), name='frontend')
