# 버즈 데이터 품질 점검 · 키워드 추출 (재현 데모)

> **재현 데모입니다.** 데이터마케팅코리아 데이터컨설팅팀 인턴 당시 다루던 버즈 데이터 작업의
> *구조와 품질 이슈 패턴*을, 공개 가능한 **합성 데이터**로 다시 만들어 보여줍니다.
> 실제 고객사 데이터·운영 코드는 일절 포함하지 않습니다.

🔗 **결과 화면:** https://doyeon-del.github.io/buzz-data-quality-demo/

![결과 페이지](assets/result_page.png)

---

## 무엇을 재현했나

네이버 검색·카페·블로그·BigKinds에서 매일 적재되던 버즈 데이터를 **분석가에게 넘기기 전에**
점검하고, 키워드 추출을 망치는 **언론사명 노이즈**를 불용어 사전으로 걸러내던 작업입니다.

1. **데이터 품질 점검 (SQL)** — 필수값 NULL · 완전중복 · URL 근접중복 · 타임스탬프 정합성
2. **불용어 사전** — `…신문 / …뉴스` 패턴 정규식 자동 추출 + 수기 사전 병합
3. **키워드 추출 Before/After** — 같은 코퍼스에 사전을 적용하기 전·후의 TF-IDF Top-12 비교

> 데이터만 합성이고, **QC 수치와 TF-IDF 순위는 합성 데이터에 대해 실제로 계산된 값**입니다.
> 숫자를 손으로 적지 않았습니다.

## 핵심 결과 (합성 데이터 1,575행)

| 항목 | 결과 |
|---|---|
| 적재 총 행수 | 1,575 |
| 키워드 NULL | 61건 (3.87%) |
| 완전중복 / URL 근접중복 | 75건 / 75건 |
| 분석에 넘긴 정합 행 | 1,500 |
| **키워드 추출 Top-12 중 비토픽 항목** | **Before 5개 (1·2위가 언론사명) → After 0개** |

사전을 적용하기 전에는 TF-IDF Top-12의 1·2위가 `한국경제신문`·`머니투데이뉴스`였습니다.
언론사명·범용어를 사전으로 걷어내자 Top-12가 전부 ETF 토픽(`2차전지`·`TIGER`·`리츠`·`채권`…)으로 채워졌습니다.

## 재현하기

```bash
# 1) 합성 버즈 데이터 생성 (1,575행, 품질 이슈 주입)
python3 src/generate_synthetic_buzz.py

# 2) 품질 점검 + TF-IDF Before/After 계산 → docs/results.json, 결과 페이지 갱신
python3 src/run_analysis.py

# (선택) BigQuery에 적재해 점검하려면
#   sql/quality_check.sql 실행
```

의존성: `python3`, `pandas`, `scikit-learn`

## 구조

```
buzz-data-quality-demo/
├─ src/
│  ├─ generate_synthetic_buzz.py   # 합성 데이터 생성 (시드 고정, 품질 이슈 주입)
│  └─ run_analysis.py              # QC + 불용어 사전 + TF-IDF Before/After
├─ sql/
│  └─ quality_check.sql            # BigQuery 일일 품질 점검 쿼리
├─ data/
│  ├─ synthetic_buzz.csv           # 생성된 합성 버즈 데이터
│  └─ stopword_dict_sample.csv     # 불용어 사전 샘플 (실무 사전은 1만 행 규모)
└─ docs/
   ├─ index.html                   # 결과 화면 (GitHub Pages)
   └─ results.json                 # 실제 계산된 산출물
```

---
*합성 데이터 기반 재현 데모 · 실제 고객사 데이터 아님 · 이도연 (Doyeon Lee)*
