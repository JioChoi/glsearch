"""Turn MFDS nutrition data + GI reference table into food items for 혈당체크."""
import csv, gzip, os, re, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gi_reference import REF, BASIC


def f(x):
    try:
        v = float(str(x).replace(',', '').strip())
        return v if v == v else None
    except Exception:
        return None

def amount(s):
    m = re.match(r'\s*([\d.,]+)\s*(g|ml|mL|ML|G|kg|L|l)?', str(s or ''))
    if not m: return None, None
    v = f(m.group(1)); u = (m.group(2) or '').lower()
    if v is None: return None, None
    if u == 'kg': v, u = v * 1000, 'g'
    if u == 'l': v, u = v * 1000, 'ml'
    return v, u or None

def clean_name(n):
    n = re.sub(r'[\u200b\ufeff]', '', n or '')
    n = re.sub(r'^[\s"\'!?？*·.,~\-]+', '', n)
    n = re.sub(r'["\']{2,}', '', n)
    return re.sub(r'\s+', ' ', n).strip(' "\'')

def clean_brand(b):
    b = re.sub(r'\(주\)|㈜|주식회사|\(유\)|유한회사|농업회사법인|영농조합법인', '', b or '').strip(' ,')
    return '' if b in ('', '해당없음') else b

# ---------------- rules ----------------
P = {  # 가공식품 대표식품명 -> ref
 '강냉이/팝콘':'popcorn','곡물빵':'bread_grain','기타 빵':'bread_other','기타 사탕':'candy','껌':'gum','단팥빵':'bread_filled','도넛':'doughnut',
 '떡':'rice_cake','또띠아/난':'bread_other','마들렌':'cake','마시멜로':'marshmallow','마카롱/다쿠아즈':'cake','만쥬':'manju','머핀':'muffin','모닝빵':'bread_white',
 '바게트/치아바타':'baguette','반제품/생지':'bread_other','베이글':'bagel','브라우니':'cake','비스킷/쿠키/크래커':'cookie','사탕':'candy','소금빵':'bread_other',
 '소보로빵':'bread_filled','스낵과자':'snack','스콘':'bread_other','식빵':'bread_white','앙금빵':'bread_filled','양갱':'yanggaeng','와플':'pancake','웨이퍼':'cookie',
 '일반과자':'snack','전통과자':'hangwa','젤리':'jelly','카스텔라':'castella','캐러멜':'caramel','케이크':'cake','크로켓':'croquette','크림빵':'bread_filled',
 '토스트/샌드위치':'sandwich','파이/타르트':'pie','팬케이크/크레이프':'pancake','페이스트리':'pastry','푸딩':'pudding','풀빵':'bread_filled','프레즐':'bread_other',
 '피자':'pizza','핫도그':'hotdog','호두과자':'bread_filled','호떡':'bread_filled','호빵/찐빵':'bread_filled','휘낭시에':'cake','기타가공품':'default',
 '건조과일(건과류)':'fruit_dried','견과류':'nuts','견과류 가공품':'nuts','과일가공품':'fruit_syrup','기타 농산가공품':'default','냉동과일':'fruit','두류가공품':'legume',
 '땅콩버터':'peanut','밀가루':'flour','부침가루/튀김가루/믹스':'flour','빵가루':'flour','서류가공품':'potato','시리얼':'cereal','옥수수':'corn','채소가공품':'veg',
 '호박씨분말':'nuts','당류가공품':'sugar','덩어리엿':'syrup','물엿':'syrup','설탕':'sugar','시럽':'syrup','곤충가공식품':'lowcarb','식용곤충':'lowcarb','추출가공식품':'lowcarb',
 '기타 두부 가공품':'tofu','기타 묵 가공품':'muk','두부':'tofu','묵':'muk','유부':'tofu','국수':'noodle_wheat','기타 라면':'ramen','기타면':'noodle_wheat','당면':'glass_noodle',
 '라면':'ramen','라면과자':'snack','라이스페이퍼':'rice_noodle','메밀국수/냉면국수':'naengmyeon','볶음/비빔라면':'ramen','쌀국수':'rice_noodle','우동면':'udon',
 '자장라면':'ramen','쫄면':'jjolmyeon','칼국수':'kalguksu','파스타':'pasta','꿀':'honey','로열젤리제품':'honey','빙과':'ice_bar','샤베트':'sherbet','아이스밀크':'ice_milk',
 '아이스크림':'ice_cream','고등어':'lowcarb','골뱅이':'lowcarb','기타 수산가공품':'mixed','김':'lowcarb','김자반':'lowcarb','꽁치':'lowcarb','어묵':'fried_food',
 '어육가공품':'mixed','연어':'lowcarb','원재료성 수산가공품':'lowcarb','젓갈/액젓':'lowcarb','정어리':'lowcarb','조미건어포':'sweet_sauce','참치':'lowcarb',
 '식물성크림':'default','모조치즈':'default','기타 식육가공품':'lowcarb','베이컨':'lowcarb','분쇄가공육':'mixed','소시지':'lowcarb','식육간편조리':'mixed',
 '양념육':'sweet_sauce','육포':'sweet_sauce','햄':'lowcarb','달걀/메추리알':'lowcarb','알함유가공품':'lowcarb','가공우유':'milk_flavored','가공우유(멸균)':'milk_flavored',
 '강화우유':'milk','농후발효유':'yogurt','발효유':'yogurt_drink','버터':'lowcarb','분유':'milk_powder','연유':'condensed_milk','우유':'milk','우유(멸균)':'milk',
 '유당분해우유':'milk','유크림':'lowcarb','유함유가공품':'milk_flavored','전지/탈지분유':'milk_powder','치즈':'lowcarb','크림발효유':'yogurt','고형차':'sweet_drink',
 '과·채음료':'juice','과·채주스':'juice','농축음료/베이스':'sweet_drink','두유':'soy_milk','발효음료':'yogurt_drink','액상음료':'sweet_drink','액상차':'sweet_drink',
 '액상커피':'coffee_mix','원두/원두분말':'lowcarb','유산균음료':'yogurt_drink','인삼/홍삼음료':'sweet_drink','인스턴트커피':'coffee_mix','침출차':'lowcarb','탄산수':'lowcarb',
 '탄산음료':'soda','효모음료':'sweet_drink','간장':'lowcarb','고추장':'sweet_sauce','나토':'legume','된장':'legume','메주':'legume','청국장':'legume','춘장':'sweet_sauce',
 '혼합장':'sweet_sauce','잼':'jam','과·채당절임':'fruit_syrup','기타 조림':'sweet_sauce','기타김치':'veg','김칫속':'veg','단무지/피클':'veg','물김치':'veg','배추김치':'veg',
 '장아찌':'veg','절임식품':'veg','고춧가루':'veg','기타 소스류':'sweet_sauce','드레싱':'sweet_sauce','마요네즈':'lowcarb','복합조미식품':'sweet_sauce','분말스프':'mixed',
 '소금':'lowcarb','식초':'sweet_drink','카레':'curry','토마토케첩':'sweet_sauce','향신료':'lowcarb','맥주':'beer','막걸리':'default','감자튀김':'french_fries','국/탕류':'mixed',
 '기타 시리얼':'cereal','기타 음료':'sweet_drink','기타 즉석식품':'mixed','누룽지':'nurungji','도시락':'rice_dish','떡볶이':'tteokbokki','만두':'dumpling','만두피':'flour',
 '미숫가루/선식':'grain_powder','반찬':'mixed','밥류':'rice_dish','버거':'hamburger','샌드위치':'sandwich','샐러드':'veg','성장기 즉석식품':'mixed','소스/드레싱':'sweet_sauce',
 '순대':'sundae','스프':'mixed','시리얼바/에너지바/영양바':'cereal_bar','육수':'lowcarb','전':'fried_food','조림/찜':'mixed','주먹밥/김밥/초밥':'sushi_gimbap','죽':'rice_porridge',
 '즉석 면요리':'noodle_wheat','즉석 빵':'bread_other','즉석 피자':'pizza','찌개/전골류':'mixed','체중조절용 즉석식품':'meal_replacement','치킨':'fried_food','튀김':'fried_food',
 '함박스테이크/미트볼':'mixed','기타 코코아가공품':'chocolate','초코파이':'chocopie','초콜릿':'chocolate','초콜릿과자':'cookie','코코아':'cocoa','코코아매스':'chocolate',
 '고령자용 영양조제식품':'meal_replacement','성장기용 조제식':'milk_powder','영·유아용 이유식':'baby_food','영아용 조제식':'milk_powder','임산·수유부용 식품':'meal_replacement',
 '조제유류':'milk_powder','체중조절용 조제식품':'meal_replacement','환자용 식품':'meal_replacement',
}
OIL_GROUP = '식용유지류'
ALCOHOL_LOW = {'고량주', '과실주', '리큐르', '소주', '위스키', '증류주', '청주'}

NAME_RULES = [  # applied to product/dish names after category mapping; (regex, ref, only_if_ref_in)
 (r'현미', 'rice_brown', {'rice_dish', 'rice_white'}),
 (r'잡곡|오곡|흑미|보리밥|귀리밥', 'rice_mixed', {'rice_dish', 'rice_white'}),
 (r'찹쌀|찰밥|약밥|약식', 'rice_glutinous', {'rice_dish', 'rice_white'}),
 (r'볶음밥|덮밥|오므라이스|카레라이스|짜장밥|짬뽕밥|라이스', 'fried_rice', {'rice_dish'}),
 (r'김밥|초밥|롤$|유부초밥', 'sushi_gimbap', {'rice_dish'}),
 (r'햇반|흰밥|백미|쌀밥|공기밥', 'rice_white', {'rice_dish'}),
 (r'팥|시루', 'rice_cake_bean', {'rice_cake'}),
 (r'크래커|참크래커|아이비|제크', 'cracker', {'cookie'}),
 (r'건빵', 'geonppang', {'cookie', 'snack'}),
 (r'통밀|호밀|곡물|잡곡|귀리|오트', 'bread_grain', {'bread_white', 'bread_other'}),
 (r'고구마', 'sweet_potato', {'potato'}),
 (r'땅콩', 'peanut', {'nuts'}),
 (r'밤', 'chestnut', {'nuts'}),
 (r'토마토|야채|채소|당근|양배추|케일|녹즙', 'veg_juice', {'juice'}),
 (r'이온|스포츠|포카리|파워에이드|게토레이', 'sports_drink', {'soda', 'sweet_drink'}),
 (r'식혜', 'sikhye', {'sweet_drink', 'juice'}),
 (r'드링크|마시는', 'yogurt_drink', {'yogurt'}),
 (r'라면|컵누들', 'ramen', {'noodle_wheat'}),
 (r'우동', 'udon', {'noodle_wheat'}),
 (r'파스타|스파게티|마카로니|라자냐|뇨끼', 'pasta', {'noodle_wheat'}),
 (r'쌀국수|팟타이|분짜', 'rice_noodle', {'noodle_wheat'}),
 (r'냉면|메밀|막국수|소바', 'naengmyeon', {'noodle_wheat'}),
 (r'잡채|당면', 'glass_noodle', {'noodle_wheat', 'mixed'}),
 (r'주먹밥|삼각김밥', 'rice_dish', {'sushi_gimbap'}),
 (r'아메리카노|콜드브루|에스프레소|블랙', 'lowcarb', {'coffee_mix'}),
]

DISH_GROUP = {  # 음식DB 대분류 -> default ref
 '밥류':'rice_dish','죽 및 스프류':'rice_porridge','면 및 만두류':'noodle_wheat','빵 및 과자류':'bread_other','음료 및 차류':'sweet_drink',
 '유제품류 및 빙과류':'ice_cream','튀김류':'fried_food','국 및 탕류':'mixed','볶음류':'mixed','생채·무침류':'veg','구이류':'mixed','나물·숙채류':'veg',
 '조림류':'mixed','전·적 및 부침류':'fried_food','찜류':'mixed','찌개 및 전골류':'mixed','김치류':'veg','장류, 양념류':'sweet_sauce','장아찌·절임류':'veg',
 '젓갈류':'lowcarb','수·조·어·육류':'lowcarb','곡류, 서류 제품':'rice_cake','채소, 해조류':'veg','과일류':'fruit','두류, 견과 및 종실류':'legume',
}
DISH_RULES = [  # (regex on name, ref) checked in order before group default
 (r'^쌀밥|^흰밥|^공기밥', 'rice_white'), (r'현미', 'rice_brown'), (r'찹쌀|찰밥|약밥|약식', 'rice_glutinous'),
 (r'잡곡|보리밥|흑미|오곡|콩밥|수수밥|기장밥', 'rice_mixed'), (r'볶음밥|덮밥|오므라이스|카레라이스|짜장밥|짬뽕밥|리조또|필라프', 'fried_rice'),
 (r'김밥|초밥|유부초밥|캘리포니아롤', 'sushi_gimbap'), (r'^죽|죽_|죽$|미음', 'rice_porridge'), (r'떡볶이|떡볶기', 'tteokbokki'),
 (r'떡국|떡만두국|떡꼬치|^떡', 'rice_cake'), (r'만두', 'dumpling'), (r'라면|라볶이', 'ramen'), (r'냉면|막국수|메밀|소바', 'naengmyeon'),
 (r'칼국수|수제비', 'kalguksu'), (r'우동', 'udon'), (r'쫄면', 'jjolmyeon'), (r'쌀국수|팟타이', 'rice_noodle'), (r'잡채|당면', 'glass_noodle'),
 (r'스파게티|파스타|마카로니|라자냐|뇨끼|알리오', 'pasta'), (r'순대', 'sundae'), (r'고구마튀김|고구마 튀김', 'sweet_potato_fried'),
 (r'감자튀김|프렌치프라이|포테이토', 'french_fries'), (r'군고구마', 'sweet_potato_baked'), (r'고구마', 'sweet_potato'), (r'감자', 'potato'),
 (r'옥수수', 'corn'), (r'도토리묵|청포묵|메밀묵|^묵', 'muk'), (r'식빵|토스트', 'bread_white'), (r'베이글', 'bagel'), (r'바게트|치아바타', 'baguette'),
 (r'크루아상|크로와상|크로아상|페이스트리|데니쉬|패스츄리|크로플', 'pastry'), (r'도넛|도너츠|도나쓰', 'doughnut'),
 (r'카스테라|카스텔라', 'castella'), (r'머핀', 'muffin'), (r'와플|팬케이크|핫케이크|크레페|크레이프', 'pancake'),
 (r'케이크|케익|티라미수|치즈케', 'cake'), (r'마카롱|휘낭시에|마들렌|다쿠아즈|브라우니', 'cake'), (r'쿠키|비스킷|비스켓', 'cookie'),
 (r'피자', 'pizza'), (r'버거', 'hamburger'), (r'샌드위치|샌드|파니니|랩$', 'sandwich'), (r'핫도그', 'hotdog'), (r'고로케|크로켓', 'croquette'),
 (r'파이|타르트', 'pie'), (r'단팥|팥빵|크림빵|소보로|앙금|호떡|붕어빵|찐빵|호빵', 'bread_filled'), (r'빙수', 'ice_bar'),
 (r'아메리카노|콜드브루|에스프레소|롱블랙', 'lowcarb'), (r'식혜', 'sikhye'), (r'셰이크|쉐이크', 'milk_flavored'),
 (r'라떼|카페|모카|마끼아또|마키아토|카푸치노|프라푸치노|커피', 'coffee_mix'), (r'스무디|에이드|주스|쥬스', 'juice'),
 (r'초코|초콜릿|코코아', 'cocoa'), (r'요거트|요구르트|요플레', 'yogurt'), (r'우유|밀크', 'milk_flavored'),
 (r'아이스크림|소프트콘|선데|파르페|젤라또', 'ice_cream'), (r'셔벗|샤베트|소르베', 'sherbet'),
 (r'전$|전_|부침개|빈대떡|파전|김치전', 'fried_food'), (r'튀김|까스|커틀릿|강정|치킨|탕수', 'fried_food'),
]

def apply_name_rules(name, ref):
    for pat, r, only in NAME_RULES:
        if ref in only and re.search(pat, name):
            return r
    return ref

def map_product(row):
    rep, grp = row['대표식품명'], row['식품대분류명']
    if grp == OIL_GROUP and rep not in P: return 'lowcarb'
    if rep in ALCOHOL_LOW: return 'lowcarb'
    return apply_name_rules(row['식품명'], P.get(rep, 'default'))

def map_dish(name, grp):
    for pat, r in DISH_RULES:
        if re.search(pat, name): return r
    return DISH_GROUP.get(grp, 'mixed')


def build(src_products, src_dishes):
    """Return list of item dicts (k: 0 basic, 1 dish, 2 product)."""
    items = []   # dicts
    def add(item):
        item['id'] = len(items); items.append(item)

    for name, aliases, gi, gib, carb, cb, unit, servs in BASIC:
        add({'n': name, 'a': aliases, 'b': '', 'k': 0, 'c': '기본 식품', 'u': unit,
             'm': [carb, None, None, None, None, None, None], 'gi': gi, 'gb': gib, 'cb': cb, 'r': None,
             's': [list(x) for x in servs], 'src': '혈당체크 기본 식품표'})

    # dishes
    PRIO = ['가정식(분석 함량)', '외식(분석함량)', '외식(재료량 기반 산출함량)', '산업체급식(재료량 기반 산출 함량)',
            '중고등학교급식(재료량 기반 산출함량)', '초등학교급식(재료량 기반 산출 함량)', '외식(프랜차이즈 등 업체 제공 영양정보)']
    dish_best = {}
    with gzip.open(src_dishes, 'rt', encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            carb = f(r['탄수화물(g)'])
            if carb is None: continue
            nm = clean_name(r['식품명']); brand = clean_brand(r.get('업체명', ''))
            key = (nm, brand)
            pr = PRIO.index(r['식품기원명']) if r['식품기원명'] in PRIO else 99
            if key not in dish_best or pr < dish_best[key][0]:
                dish_best[key] = (pr, r)
    basic_names = {b[0] for b in BASIC} | {a for b in BASIC for a in b[1]}
    dish_stats = Counter()
    for (nm, brand), (_, r) in sorted(dish_best.items()):
        unit = 'ml' if r['영양성분함량기준량'].strip().lower().endswith('ml') else 'g'
        w, wu = amount(r['식품중량'])
        grp = r['식품대분류명']
        carb = f(r['탄수화물(g)'])
        ref = map_dish(nm, grp)
        dish_stats[ref] += 1
        lab = '1잔' if grp == '음료 및 차류' else ('1개' if grp in ('빵 및 과자류', '유제품류 및 빙과류') and brand else '1인분')
        servs = []
        if w and w > 0 and w <= 3000:
            if w > 150: servs.append(['반' + (' 인분' if lab == '1인분' else (' 잔' if lab == '1잔' else ' 개')), round(w / 2, 1)])
            servs.append([lab, w])
        if not any(abs(x - 100) < 0.5 for _, x in servs):
            servs.append(['100' + unit, 100])
        servs.sort(key=lambda x: x[1])
        if brand and '_' in nm:  # franchise menu: "떡볶이_마늘 떡볶이" -> "마늘 떡볶이"
            display = nm.split('_', 1)[1].replace('_', ' · ')
        else:
            display = nm.replace('_', ' ', 1).replace('_', ' · ')
        add({'n': display, 'a': [], 'b': brand, 'k': 1, 'base': None if brand else nm.split('_')[0].strip(), 'c': ' › '.join(x for x in [grp, r['대표식품명']] if x and x != '해당없음'), 'u': unit,
             'm': [carb, f(r['당류(g)']), f(r['식이섬유(g)']), f(r['지방(g)']), f(r['단백질(g)']), f(r['에너지(kcal)']), f(r['나트륨(mg)'])],
             'r': ref, 's': servs, 'src': '식약처 음식DB · ' + r['식품기원명']})

    # products
    prod_best = {}
    with open(src_products, encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            carb = f(r['탄수화물(g)'])
            if carb is None: continue
            nm = clean_name(r['식품명'])
            if not nm: continue
            brand = clean_brand(r['제조사명']) or clean_brand(r['유통업체명']) or clean_brand(r['수입업체명'])
            key = (nm, brand)
            sug = f(r['당류(g)']) or 0
            ok = sug <= carb + 0.5  # rows where sugar > carbohydrate are source errors
            rank = (ok, r['데이터생성일자'])
            if key not in prod_best or rank > prod_best[key][0]:
                prod_best[key] = (rank, r)
    prod_stats = Counter()
    for (nm, brand), (_, r) in sorted(prod_best.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        unit = 'ml' if r['영양성분함량기준량'].strip().lower().endswith('ml') else 'g'
        ref = map_product(r)
        prod_stats[ref] += 1
        servs = []
        pk, pku = amount(r['식품중량'])
        ss, ssu = amount(r['1회 섭취참고량'])
        if ss and 0 < ss <= 1000:
            servs.append(['1회 섭취참고량', ss])
        if pk and 0 < pk <= 2000 and (not ss or abs(pk - ss) > 1):
            servs.append(['포장 1개' if pk <= 600 else '포장 전체', pk])
        if not any(abs(a - 100) < 0.5 for _, a in servs):
            servs.append(['100' + unit, 100])
        servs.sort(key=lambda x: x[1])
        cat = ' › '.join(x for x in [r['식품대분류명'], r['대표식품명'], r['식품소분류명']] if x and x != '해당없음')
        carb = max(f(r['탄수화물(g)']), f(r['당류(g)']) or 0)
        add({'n': nm, 'a': [], 'b': brand, 'k': 2, 'c': cat, 'u': unit,
             'm': [carb, f(r['당류(g)']), f(r['식이섬유(g)']), f(r['지방(g)']), f(r['단백질(g)']), f(r['에너지(kcal)']), f(r['나트륨(mg)'])],
             'sa': [f(r[c]) for c in ['당알콜(g)', '알룰로오스(g)', '에리스리톨(g)']],
             'r': ref, 's': servs, 'src': '식약처 가공식품DB'})

    return items, dish_stats, prod_stats
