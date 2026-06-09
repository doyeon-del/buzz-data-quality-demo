# -*- coding: utf-8 -*-
"""
버즈 데이터 품질 점검 + 키워드 추출 Before/After (재현 데모)

BigQuery 없이도 돌아가도록 CSV를 직접 읽어 동일 로직을 재현합니다.
(실무에서는 BigQuery에 적재해 sql/quality_check.sql 로 점검)

산출:
  1) QC 요약 — NULL/완전중복/URL근접중복/타임스탬프 실측치
  2) 불용어 사전 — 정규표현식 자동 추출 + 수기 사전 병합
  3) TF-IDF 키워드 Top-N — 불용어 사전 적용 '전 / 후' 실제 계산
모든 수치는 합성 데이터에 대해 실제로 계산된 값이며, docs/results.json 으로 저장됩니다.
"""
import re
import json
import datetime as dt
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "synthetic_buzz.csv"
DICT_CSV = ROOT / "data" / "stopword_dict_sample.csv"
OUT = ROOT / "docs" / "results.json"

TOP_N = 12
PRESS_REGEX = re.compile(r".+(신문|뉴스)$")   # '…신문 / …뉴스' 패턴


def quality_check(df: pd.DataFrame) -> dict:
    total = len(df)
    null_kw = int((df["matched_keyword"].fillna("").str.strip() == "").sum())
    null_ts = int((df["collected_at"].fillna("").str.strip() == "").sum())

    # 완전중복: 채널+작성자+본문이 동일한 그룹에서 1건 초과분
    dup_mask = df.duplicated(subset=["channel", "author_id", "doc_body"], keep="first")
    full_dup = int(dup_mask.sum())

    # URL 근접중복: 동일 url 2건 이상
    url_counts = df["url"].value_counts()
    url_dup = int((url_counts[url_counts > 1] - 1).sum())

    # 타임스탬프 정합성
    ts = pd.to_datetime(df["collected_at"], errors="coerce", format="%Y-%m-%d %H:%M:%S")
    nonempty = df["collected_at"].fillna("").str.strip() != ""
    unparsable = int((ts.isna() & nonempty).sum())

    return {
        "total_rows": total,
        "null_keyword": null_kw,
        "null_keyword_pct": round(null_kw / total * 100, 2),
        "null_timestamp": null_ts,
        "full_duplicate_rows": full_dup,
        "url_near_duplicate_rows": url_dup,
        "unparsable_timestamp": unparsable,
        "clean_rows": total - full_dup,
    }


def build_stopwords(df: pd.DataFrame, dict_csv: Path) -> dict:
    # 1) 정규식 자동 추출: 코퍼스 토큰 중 '…신문/…뉴스' 패턴 후보
    vocab = set()
    for body in df["doc_body"].fillna(""):
        vocab.update(body.split())
    auto = sorted(t for t in vocab if PRESS_REGEX.match(t))

    # 2) 수기 사전 병합 (운영 중 누적된 boilerplate/noise 포함)
    manual = pd.read_csv(dict_csv)["term"].dropna().astype(str).tolist()

    merged = sorted(set(auto) | set(manual))
    return {
        "auto_extracted": auto,
        "auto_count": len(auto),
        "manual_count": len(manual),
        "merged": merged,
        "merged_count": len(merged),
    }


def top_tfidf(corpus, stopwords=None, top_n=TOP_N):
    vec = TfidfVectorizer(
        token_pattern=r"(?u)\b\w+\b",
        stop_words=stopwords,
        lowercase=False,
    )
    mat = vec.fit_transform(corpus)
    terms = vec.get_feature_names_out()
    scores = mat.mean(axis=0).A1            # 문서 평균 TF-IDF
    order = scores.argsort()[::-1][:top_n]
    return [{"term": terms[i], "score": round(float(scores[i]), 4)} for i in order]


def main():
    df = pd.read_csv(CSV, dtype=str).fillna("")
    corpus = df["doc_body"].tolist()

    qc = quality_check(df)
    sw = build_stopwords(df, DICT_CSV)

    before = top_tfidf(corpus, stopwords=None)
    after = top_tfidf(corpus, stopwords=sw["merged"])

    # Before Top-N 중 언론사명 비중 (오염도 지표)
    press_in_before = [t["term"] for t in before if PRESS_REGEX.match(t["term"])]
    # Before Top-N 중 사전에 걸리는 '비토픽' 항목 (언론사명 + 범용어)
    sw_set = set(sw["merged"])
    nontopic_in_before = [t["term"] for t in before if t["term"] in sw_set]
    nontopic_in_after = [t["term"] for t in after if t["term"] in sw_set]

    result = {
        "generated_at": dt.datetime(2024, 4, 1).strftime("%Y-%m-%d"),
        "note": "합성 데이터 기반 재현 데모 — 실제 고객사 데이터 아님",
        "qc": qc,
        "stopwords": {
            "auto_count": sw["auto_count"],
            "manual_count": sw["manual_count"],
            "merged_count": sw["merged_count"],
            "auto_sample": sw["auto_extracted"][:10],
        },
        "top_n": TOP_N,
        "tfidf_before": before,
        "tfidf_after": after,
        "press_terms_in_before_topN": press_in_before,
        "press_count_in_before_topN": len(press_in_before),
        "nontopic_in_before_topN": nontopic_in_before,
        "nontopic_count_before": len(nontopic_in_before),
        "nontopic_count_after": len(nontopic_in_after),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # 결과 페이지에 데이터 주입 (page가 항상 최신 수치와 동기화되도록)
    page = OUT.parent / "index.html"
    if page.exists():
        html = page.read_text(encoding="utf-8")
        injected = re.sub(
            r"const DATA = /\*__RESULTS__\*/.*?;",
            "const DATA = /*__RESULTS__*/" + json.dumps(result, ensure_ascii=False) + ";",
            html, count=1,
        )
        page.write_text(injected, encoding="utf-8")
        print(f"injected -> {page}")

    # 콘솔 리포트
    print(f"[QC] total={qc['total_rows']}  null_kw={qc['null_keyword']} "
          f"({qc['null_keyword_pct']}%)  full_dup={qc['full_duplicate_rows']}  "
          f"url_dup={qc['url_near_duplicate_rows']}  bad_ts={qc['unparsable_timestamp']}")
    print(f"[STOPWORD] auto_regex={sw['auto_count']}  manual={sw['manual_count']}  "
          f"merged={sw['merged_count']}")
    print(f"[BEFORE] non-topic in Top-{TOP_N}: {len(nontopic_in_before)} "
          f"(press {len(press_in_before)}) -> {nontopic_in_before}")
    print(f"[AFTER]  non-topic in Top-{TOP_N}: {len(nontopic_in_after)}")
    print("  before:", [t["term"] for t in before])
    print("  after :", [t["term"] for t in after])
    print(f"wrote -> {OUT}")


if __name__ == "__main__":
    main()
