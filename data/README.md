# glsearch 데이터

수집일: 2026-11-29. 원본은 `raw/`, 정리본은 `processed/`, 변환 스크립트는 `../scripts/`에 있다.

## 한눈에 보기

| 파일 | 건수 | 내용 |
|---|---|---|
| `processed/gi_all.csv` | 24,740 | 모든 GI 출처를 한 스키마로 합친 표 |
| `processed/atkinson2021_gi.csv` | 4,016 | 2021 International Tables 원문 파싱 (ISO 기준 2,091 + 비표준 1,925) |
| `processed/song2012_korean_gi.csv` | 209 | 한국인 상용식품 GI (국민건강영양조사 식품코드) |
| `processed/mfds/processed_foods.csv` | 329,378 | 식약처 가공식품 DB, 브랜드 제품별 영양성분 (GI 없음) |
| `processed/mfds/dishes.csv` | 19,617 | 식약처 음식 DB, 한식/외식 메뉴별 영양성분 (GI 없음) |
| `processed/mfds/*_full.csv.gz` | 위와 같음 | 166개 영양성분 컬럼 전체 |

## gi_all.csv 컬럼

- `source`: 출처 (아래 표)
- `gi_basis`: GI 값의 성격
  - `measured_iso`: ISO 26642:2010 기준 측정값. 가장 신뢰할 만함
  - `measured_nonstandard`: 측정값이지만 방법이 ISO와 다르거나 편차가 큼
  - `measured`: 시드니 GI DB 측정값 (ISO 여부 미구분)
  - `matched_from_tables`: 한국 식품에 국제 표의 유사 식품 값을 대응시킴
  - `assigned` / `imputed`: 측정 없이 유사 식품에서 추정한 값
- `gi`, `gi_sem`: 포도당 = 100 기준 GI와 표준오차
- `carb_g_per_100g`: 가용 탄수화물 g/100g. 섭취량별 GL 계산에 쓴다
- `serve_g`, `carb_g_per_serve`, `gl_per_serve`, `gl_basis`: 1회 제공량 기준 값과 그 기준
- `brand_or_detail`: 괄호 안 제조사/브랜드 (Atkinson, 시드니 DB)

섭취량 x g의 GL = `gi × carb_g_per_100g × x / 100 / 100`

## 출처

| source | 원본 | 비고 |
|---|---|---|
| `atkinson2021_t1/t2` | Atkinson FS et al. *Am J Clin Nutr* 2021;114:1625–32, Supplemental Tables 1·2 (`raw/atkinson2021/`) | 현행 국제 표준 GI 표. GL은 카테고리별 표준 탄수화물량 기준(nominal). 탄수화물 밀도는 시험 분량에서 역산 |
| `sydney_gidb_serving` | 시드니대 GI DB 사본 2,710건 (github.com/amoutonbrady/gi-database) | 실제 1회 제공량과 GL 포함, 2008판 표 기반 |
| `sydney_gidb_xlsx` | 시드니대 GI DB 4,017건 (github.com/dellacortelab/nhanes_gigl) | GI±SD, 시험연도 |
| `sydney_gidb_scrape2025` | 시드니대 GI DB 검색 결과 3,839건, 2025-11 수집 (github.com/dawn012/glycemic_index_api) | 이름과 GI만 |
| `diogenes_eu` | DioGenes 프로젝트, 유럽 각국 식품성분표에 GI를 배정한 DB (nhanes_gigl 저장소의 gi_full.json) | 측정값 아님. 영국 마트 브랜드 일부 포함. 원어 이름 일부 깨짐 |
| `song2012_kr` | 송수진 외. 한국영양학회지 2012;45(1):80–93 부록 (`raw/korean_papers/`) | 653개 중 GI ≠ 0인 209개 |
| 식약처 | K-FIND 식품영양성분 데이터베이스(various.foodsafetykorea.go.kr/nutrient), 가공식품 DB 2026-10-29판, 음식 DB 2026-08-28판 | 활용 시 출처 표기 필수: "식품영양성분 데이터베이스" / "Korean Food Composition Database system (K-FCDB)" |

`raw/korean_papers/koreascience_JAKO201506565684482.pdf`(김도연 외 2015, 한국 간식 조리법별 GI/GL)의 측정값은 Atkinson 2021 표에 한국 항목으로 이미 들어 있어서 따로 파싱하지 않았다.

## 주의할 점

- 시드니 DB 계열 3개와 Atkinson 표는 같은 연구를 많이 공유한다. 합칠 때 중복 제거가 필요하다.
- 식약처 DB에는 GI가 없다. 브랜드 제품의 GL은 카테고리 GI(예: 아이스크림)와 제품별 탄수화물·당류·지방 값을 조합해서 추정해야 한다.
- 식약처 가공식품은 `영양성분함량기준량`이 100g 또는 100ml다. 아이스크림, 음료는 ml 기준이라 g 환산 시 비중을 고려해야 한다.
- 식약처 가공식품의 식이섬유는 3%만 채워져 있고, 당 종류별(과당·포도당·자당) 값은 1% 미만만 있다.
- GitHub 사본(시드니 DB, DioGenes)은 원 저작권자의 이용 조건을 확인한 뒤 서비스에 써야 한다. 시드니 GI DB 원본은 glycemicindex.com이다.

## 재생성

```bash
python3 scripts/parse_atkinson2021.py data/processed/atkinson2021_gi.csv data/raw/atkinson2021/AtkinsonGI2021_Tabela1_IG.pdf data/raw/atkinson2021/AtkinsonGI2021_Tabela2_IG.pdf
python3 scripts/parse_song2012.py data/raw/korean_papers/koreascience_JAKO201212961957705.pdf data/processed/song2012_korean_gi.csv
python3 scripts/normalize_gi.py
python3 scripts/convert_mfds.py <가공식품DB.xlsx> data/processed/mfds/processed_foods_full.csv.gz data/processed/mfds/processed_foods.csv   # 메모리 4GB 이상, 3분 정도
```
