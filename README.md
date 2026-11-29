# 혈당체크 (glsearch)

음식 이름을 치면 먹어도 되는지, 얼마까지 괜찮은지 혈당부하(GL)로 보여 준다.

```
backend/    FastAPI + SQLite. 검색, 음식 상세 API
frontend/   정적 HTML/CSS/JS. 빌드 없음
data/       데이터 설명 (data/README.md). 원본·정리 데이터는 용량과 출처 문제로 저장소에 넣지 않는다
archive/    예전 정적 사이트 버전
```

## 실행

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload        # http://localhost:8000 (glsearch.db.gz를 /tmp에 풀어서 씀)

# 데이터를 다시 만들 때 (data/processed가 있어야 함)
python3 build_db.py ../data/processed/mfds/processed_foods.csv ../data/processed/mfds/dishes_full.csv.gz
```

백엔드가 `../frontend`를 `/`에 같이 띄운다. 프론트를 따로 올릴 때는 `frontend/index.html`의
`<meta name="api-base" content="">`에 API 주소를 넣고, 백엔드에 `GLSEARCH_CORS=https://프론트주소`를 준다.

## Render 배포

1. Render 대시보드 → New → Blueprint → 이 저장소 선택. `render.yaml`대로 무료 웹 서비스 하나가 생긴다.
2. 한 서비스가 `/api/*`와 프런트엔드를 같이 띄운다. 처음 뜰 때 `backend/glsearch.db.gz`를 `/tmp`에 푼다.
3. 무료 플랜은 15분 동안 요청이 없으면 잠들고, 다음 요청 때 1분쯤 걸려 깨어난다. 메모리는 220MB쯤 쓴다(한도 512MB).

## Vercel 배포

```bash
npx vercel login            # 처음 한 번
npx vercel deploy --prod    # 프로젝트 루트에서
```

- `frontend/`는 CDN, `api/index.py`가 `backend/app.py`를 `/api/*`로 띄운다 (`vercel.json`).
- Hobby CLI 업로드 한도가 100MB라 DB는 `backend/glsearch.db.gz`(32MB)만 올린다. 함수가 처음 뜰 때 `/tmp`에 푼다(0.3초).
- `data/`, `archive/`는 `.vercelignore`로 뺀다.
- 데이터를 바꾸면 `build_db.py`를 다시 돌리고(`.gz`도 같이 생김) 다시 배포.

## API

- `GET /api/search?q=떡볶이&limit=8`: 이름이 같은 음식을 묶은 결과. `count`가 묶인 개수
- `GET /api/food/{id}`: 상세. 분량별 혈당부하, 괜찮은 양(`t_low`), 같은 묶음의 다른 종류
- `GET /api/health`

## 판정

혈당부하 = GI × (탄수화물 − 식이섬유 − 당알코올) × 먹는 양 / 10000

| 혈당부하 | 화면 |
|---|---|
| 10 이하 | 괜찮아요 |
| 11–19 | 조금 많아요 |
| 20 이상 | 많아요 |

기준 분량은 1개, 1인분, 1잔, 1공기 순으로 고르고, 없으면 1회 섭취참고량을 쓴다.

## 묶음 규칙

- 식약처 가공식품 DB에는 회사마다 같은 이름 제품이 따로 있다("떡볶이" 15개사). 정규화한 이름이 같으면 한 묶음.
- 음식 DB의 "떡볶이_카레", "떡볶이_치즈"는 "떡볶이" 묶음. 프랜차이즈 메뉴는 메뉴 이름으로 따로 둔다.
- 기본 식품의 별칭(쌀밥, 공기밥)은 기본 식품(흰쌀밥) 묶음으로.
- 묶음의 대표: 기본 식품 > 일반 음식 > 탄수화물이 중간값인 제품.

## GI 기준값

`backend/gi_reference.py`. 우선순위: 한국 측정값(Atkinson 2021 국제 GI표) > 한국인 상용식품 GI표(송수진 외 2012) > Atkinson 2021 하위분류 중앙값.
제품별 GI는 분류 대표값이라 같은 분류면 일반·저당 제품의 GI가 같다. 차이는 탄수화물 양으로만 난다.
