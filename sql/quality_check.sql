-- =============================================================================
-- 버즈 데이터 일일 품질 점검 (재현 데모)
--
-- 데이터컨설팅팀 인턴 당시, 매일 적재되는 버즈 데이터를 분석에 넘기기 전에
-- 돌리던 점검 쿼리의 구조를 재현한 것입니다. 실제 운영 쿼리/스키마가 아니라
-- 합성 데이터(synthetic_buzz)에 맞춰 다시 쓴 버전입니다.
--
-- 점검 항목: ① 필수값 NULL  ② 완전중복  ③ URL 근접중복  ④ 타임스탬프 정합성
-- 방언: BigQuery Standard SQL 기준 (실무에서 BigQuery 사용)
-- =============================================================================

-- 0) 적재 총량 — 일자별 건수로 적재 누락/폭증 1차 감지
SELECT
  DATE(collected_at)            AS load_date,
  channel,
  COUNT(*)                      AS row_cnt
FROM `buzz.synthetic_buzz`
GROUP BY load_date, channel
ORDER BY load_date, channel;

-- 1) 필수값 NULL 비율 — matched_keyword / collected_at 누락 탐지
--    키워드 매칭이 비면 분석 집계에서 통째로 누락되므로 가장 먼저 본다.
SELECT
  COUNTIF(matched_keyword IS NULL OR matched_keyword = '') AS null_keyword,
  COUNTIF(collected_at   IS NULL OR collected_at   = '')   AS null_collected_at,
  COUNT(*)                                                 AS total,
  ROUND(COUNTIF(matched_keyword IS NULL OR matched_keyword = '') / COUNT(*) * 100, 2)
                                                           AS null_keyword_pct
FROM `buzz.synthetic_buzz`;

-- 2) 완전중복 — 본문/채널/작성자가 같은데 buzz_id만 다르게 재적재된 건
WITH dup AS (
  SELECT
    channel, author_id, doc_body,
    COUNT(*)                       AS dup_cnt,
    ARRAY_AGG(buzz_id ORDER BY buzz_id) AS ids
  FROM `buzz.synthetic_buzz`
  GROUP BY channel, author_id, doc_body
  HAVING COUNT(*) > 1
)
SELECT
  COUNT(*)                 AS dup_groups,
  SUM(dup_cnt - 1)         AS removable_rows   -- 그룹당 1건만 남기고 제거 가능한 수
FROM dup;

-- 3) URL 근접중복 — 같은 url이 수집시각만 다르게 여러 번 들어온 경우
SELECT
  COUNT(*) AS url_dup_rows
FROM (
  SELECT url, COUNT(*) AS c
  FROM `buzz.synthetic_buzz`
  GROUP BY url
  HAVING COUNT(*) > 1
);

-- 4) 타임스탬프 정합성 — 파싱 불가/범위 밖(수집월 외) 값 탐지
SELECT
  COUNTIF(SAFE_CAST(collected_at AS TIMESTAMP) IS NULL
          AND collected_at <> '')                       AS unparsable_ts,
  COUNTIF(DATE(SAFE_CAST(collected_at AS TIMESTAMP))
          NOT BETWEEN '2024-03-01' AND '2024-03-31')     AS out_of_range_ts
FROM `buzz.synthetic_buzz`;
