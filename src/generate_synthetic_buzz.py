# -*- coding: utf-8 -*-
"""
합성 버즈 데이터 생성기 (재현 데모용)

데이터마케팅코리아 데이터컨설팅팀 인턴 당시 다루던 버즈 데이터의 '구조'와
'품질 이슈 패턴'을 재현하기 위해 만든 더미 데이터 생성기입니다.
실제 고객사 데이터는 일절 포함하지 않으며, 모든 텍스트는 규칙 기반으로 합성합니다.

- 채널: 네이버 검색 / 카페 / 블로그 / BigKinds(뉴스) 를 모사
- 도메인: ETF·금융 버즈 (한국투자신탁운용 ETF 플랫폼 맥락 재현)
- 의도적 품질 이슈: NULL, 중복(완전중복+근접중복), 결측 키, 깨진 타임스탬프
"""
import csv
import random
import datetime as dt
from pathlib import Path

SEED = 20240315          # 재현성 고정 (Date/random 결정성)
N_ROWS = 1500
OUT = Path(__file__).resolve().parent.parent / "data" / "synthetic_buzz.csv"

rng = random.Random(SEED)

CHANNELS = ["naver_search", "naver_cafe", "naver_blog", "bigkinds_news"]
CHANNEL_W = [0.34, 0.22, 0.24, 0.20]

# 실제로 분석가들이 잡아내고 싶은 '진짜 신호' 키워드 (ETF/금융 도메인).
# 문서마다 2~4개가 흩어져 들어가 개별 빈도는 적당히 분산된다.
SIGNAL = [
    "ACE", "KODEX", "TIGER", "배당", "반도체", "2차전지", "금리", "환율",
    "월배당", "리츠", "채권", "나스닥", "분배금", "추종오차",
]
# TF-IDF를 오염시키는 노이즈: 언론사명.
# 소수의 언론사명이 버즈 전반에 반복 인용되며 등장 → 빈도가 한곳에 쏠려
# 키워드 추출 시 상위를 잠식한다. (실제 버즈 데이터의 대표적 골칫거리)
PRESS = ["한국경제신문", "머니투데이뉴스", "서울경제신문",
         "이데일리뉴스", "아시아경제신문"]
PRESS_W = [0.34, 0.24, 0.20, 0.13, 0.09]
# 경량 연결어 — 소량만 섞여 상위를 지배하지 않게 한다.
CONNECT = ["시장", "전망", "투자"]

def make_text(channel):
    """채널 특성을 반영해 한 건의 버즈 텍스트를 합성."""
    n_sig = rng.randint(2, 4)
    tokens = rng.sample(SIGNAL, n_sig)
    tokens += [rng.choice(CONNECT) for _ in range(rng.randint(0, 2))]
    # 언론사명 인용: 뉴스 채널은 대부분, 그 외 채널도 상당수에 1개가 2회 반복되어 박힌다
    #  (제목·본문에 사명이 거듭 노출되는 실제 패턴 재현 → 토큰 빈도 집중)
    p_press = 0.95 if channel == "bigkinds_news" else 0.55
    if rng.random() < p_press:
        press = rng.choices(PRESS, weights=PRESS_W, k=1)[0]
        tokens += [press, press]
    rng.shuffle(tokens)
    return " ".join(tokens)

def make_row(i):
    channel = rng.choices(CHANNELS, weights=CHANNEL_W, k=1)[0]
    base = dt.datetime(2024, 3, 1) + dt.timedelta(
        minutes=rng.randint(0, 60 * 24 * 30)
    )
    text = make_text(channel)
    return {
        "buzz_id": f"BZ{i:06d}",
        "channel": channel,
        "collected_at": base.strftime("%Y-%m-%d %H:%M:%S"),
        "doc_title": text[:30],
        "doc_body": text,
        "matched_keyword": rng.choice(SIGNAL),
        "author_id": f"U{rng.randint(1, 600):04d}",
        "url": f"https://buzz.example.com/{channel}/{i}",
    }

def inject_quality_issues(rows):
    """실제 운영 적재에서 흔히 터지던 품질 이슈를 의도적으로 주입."""
    n = len(rows)

    # 1) NULL: matched_keyword 누락 (수집 파서 실패) — 약 4%
    for idx in rng.sample(range(n), int(n * 0.04)):
        rows[idx]["matched_keyword"] = ""

    # 2) NULL: collected_at 깨짐 (타임스탬프 파싱 실패) — 약 1.5%
    for idx in rng.sample(range(n), int(n * 0.015)):
        rows[idx]["collected_at"] = ""

    # 3) 완전 중복: 동일 문서가 buzz_id만 다르게 재적재 — 약 3%
    dups = []
    for src in rng.sample(range(n), int(n * 0.03)):
        clone = dict(rows[src])
        clone["buzz_id"] = f"BZ{n + len(dups):06d}"
        dups.append(clone)
    rows.extend(dups)

    # 4) 근접 중복: 동일 url 재수집(본문 동일, 수집시각만 다름) — 약 2%
    near = []
    base_n = len(rows)
    for src in rng.sample(range(n), int(n * 0.02)):
        clone = dict(rows[src])
        clone["buzz_id"] = f"BZ{base_n + len(near):06d}"
        clone["collected_at"] = "2024-03-31 23:59:59"
        near.append(clone)
    rows.extend(near)

    rng.shuffle(rows)
    return rows

def main():
    rows = [make_row(i) for i in range(N_ROWS)]
    rows = inject_quality_issues(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys())
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {OUT}")

if __name__ == "__main__":
    main()
