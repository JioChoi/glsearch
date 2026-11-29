"""Shared rules for 혈당체크: name normalisation, GL bands, item detail."""
import re

from gi_reference import REF

LOW, HIGH = 10, 20          # GL bands: <=10 low, 11-19 mid, >=20 high
DEFAULT_GI = 50             # used when a category has too little carbohydrate for GI
MAIN_RE = re.compile(r'1개|1인분|1잔|1공기')   # what people actually eat in one go
ONE_RE = re.compile(r'^1(?!\d)(?!회분)')            # 1송이, 1티스푼 ... but not 1회분
RENAME = {'1회 섭취참고량': '1회분', '포장 1개': '1개'}


def norm(s):
    return re.sub(r'[\s·_\-(),./\'"\[\]+&]', '', (s or '').lower())


def level(gl):
    return 'l' if gl <= LOW else ('m' if gl < HIGH else 'h')


def detail(raw, cats, srcs):
    """raw: compact item as stored in the db. Returns everything the page needs."""
    carb, sugar, fiber, fat, prot, kcal, na = raw['m']
    sa = sum(x or 0 for x in raw.get('sa') or [])
    avail = max(0.0, (carb or 0) - (fiber or 0) - sa)
    if raw['k'] == 0:
        gi, gi_est, gi_label, basis = raw['gi'], False, None, raw['gb']
    else:
        gi, gi_label, basis = REF[raw['r']]
        gi_est = True
    gi_used = gi if gi is not None else DEFAULT_GI
    servs = [{'label': RENAME.get(l, l), 'amount': round(a, 1)} for l, a in raw['s']]
    main = next((i for i, s in enumerate(servs) if MAIN_RE.search(s['label'])), None)
    if main is None:
        main = next((i for i, s in enumerate(servs) if ONE_RE.search(s['label'])), None)
    if main is None:
        main = next((i for i, s in enumerate(servs) if s['label'] == '1회분'), len(servs) - 1)
    for s in servs:
        s['gl'] = round(gi_used * avail * s['amount'] / 10000, 1)
        s['level'] = level(s['gl'])
    t_low = round(LOW * 10000 / (gi_used * avail), 1) if avail > 0 else None
    return {
        'name': raw['n'], 'brand': raw.get('b', ''), 'kind': raw['k'], 'cat': cats[raw['c']], 'unit': raw['u'],
        'gi': gi, 'gi_used': gi_used, 'gi_est': gi_est, 'gi_label': gi_label, 'gi_basis': basis,
        'carb_basis': raw.get('cb'), 'source': srcs[raw['src']],
        'nutr': {'carb': carb, 'sugar': sugar, 'fiber': fiber, 'fat': fat, 'protein': prot, 'kcal': kcal, 'sodium': na},
        'sugar_alcohol': round(sa, 2) or None, 'avail': round(avail, 2),
        'servings': servs, 'main': main, 'gl_main': servs[main]['gl'], 'level': servs[main]['level'],
        't_low': t_low, 't_high': round(t_low * HIGH / LOW, 1) if t_low else None,
    }
