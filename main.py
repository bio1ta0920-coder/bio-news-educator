"""
생명과학 뉴스 교육자료 자동 생성 메인 스크립트

실행 방법:
  python main.py
  python main.py --dry-run   (드라이런: Drive 업로드 생략)
  python main.py --limit 3   (처리할 최대 기사 수 지정)
"""
import sys
import time
import argparse
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta

from config import MAX_ARTICLES_TO_PROCESS
from curation import BIO_FIELDS, load_archive_counts
from scraper import collect_articles, save_seen_articles
from processor import is_curriculum_relevant
import source_first as sf
from pipeline import locate, process_item


def parse_args():
    parser = argparse.ArgumentParser(description="생명과학 뉴스 교육자료 자동 생성")
    parser.add_argument("--dry-run", action="store_true", help="Drive 업로드 없이 테스트")
    parser.add_argument("--limit", type=int, default=MAX_ARTICLES_TO_PROCESS,
                        help="기본 편수(꼭 잡을 소식은 더해 최대 %d편)" % sf.DAILY_MAX)
    parser.add_argument("--date", type=str, default=None,
                        help="백필용 날짜 지정 (YYYY-MM-DD). 해당 날짜 발행 기사만 수집")
    args = parser.parse_args()
    if not 1 <= args.limit <= MAX_ARTICLES_TO_PROCESS:
        parser.error(f"--limit은 1~{MAX_ARTICLES_TO_PROCESS} 사이여야 합니다")
    return args


def main():
    args = parse_args()
    KST = timezone(timedelta(hours=9))

    if args.date:
        # 백필 모드: 지정 날짜로 고정
        date_str = args.date
        dt = datetime.strptime(args.date, "%Y-%m-%d")
        today_str = dt.strftime("%Y년 %m월 %d일")
        is_backfill = True
    else:
        now_kst = datetime.now(KST)
        today_str = now_kst.strftime("%Y년 %m월 %d일")
        date_str = now_kst.strftime("%Y-%m-%d")
        is_backfill = False
    print(f"\n{'='*60}")
    print(f"  생명과학 뉴스 교육자료 생성 시작 - {today_str}")
    print(f"{'='*60}\n")

    # The publisher numbers articles from 1; never overwrite existing student IDs.
    out_path = Path("docs/source_first") / f"{date_str}.json"
    if out_path.exists() and not args.dry_run:
        print("이미 게시된 날짜입니다. 기존 기사 ID 보호를 위해 재생성을 중단합니다.")
        return
    counts = load_archive_counts(before_date=date_str if is_backfill else None)
    counts_before = dict(counts)

    # ── 1단계: RSS 수집 ────────────────────────────────────────────
    articles, seen = collect_articles(
        target_date=date_str if is_backfill else None,
        bypass_seen=is_backfill,
    )
    if not articles:
        print("\n새로운 기사가 없습니다. 종료합니다.")
        return

    # ── 2단계: 관련성 필터링 ───────────────────────────────────────
    print(f"\n=== 관련성 필터링 (총 {len(articles)}건) ===")
    relevant_articles = []
    rejected_urls = set()

    for i, article in enumerate(articles):
        print(f"  [{i+1}/{len(articles)}] {article['title'][:55]}...")
        is_relevant, score, reason, field = is_curriculum_relevant(article)
        if is_relevant:
            article["bio_field"] = field
            article["relevance_score"] = score
            article["relevance_reason"] = reason
            relevant_articles.append(article)
            print(f"    ✓ 관련 (점수: {score}/10) | {reason}")
        else:
            if reason:  # API/parse failures stay retryable.
                rejected_urls.add(article["url"])
            print(f"    ✗ 제외 (점수: {score}/10)")
        time.sleep(0.2)

    print(f"\n  → {len(relevant_articles)}건 관련 기사 선별")

    if not relevant_articles:
        print("오늘은 관련 기사가 없습니다.")
        if not is_backfill and not args.dry_run:
            save_seen_articles(seen | rejected_urls)
        return

    # ── 3단계: 고르기 — 기본 편수는 분야 고르게, 꼭 잡을 소식은 더해 최대 8편 ──
    coverage = sf.coverage_counts(articles)
    for a in relevant_articles:
        a["coverage"] = coverage.get(a["url"], 1)
    picks = sf.select_daily(relevant_articles, counts, base=args.limit, maximum=sf.DAILY_MAX)
    print(f"\n=== 고른 소식 {len(picks)}건 (기본 {args.limit}, 최대 {sf.DAILY_MAX}) ===")

    # ── 4단계: 뿌리 찾기 → 이용 조건 → 글 종류 → 생성 또는 소식 카드 ──
    published, decisions, dropped = [], [], []
    for i, item in enumerate(picks, 1):
        print(f"  [{i}] {item['bio_field']} | {item['title'][:55]}")
        located = locate(item)
        print(f"    → {located['kind']} ({located['kind_reason']})")
        content = process_item(item, located)
        content.setdefault("published_date", item.get("published_date"))
        if content.get("kind") == sf.KIND_CARD and not sf.PUBLISH_CARDS:
            print("    → 글로 내보내지 않음 (뿌리 없음)")
            dropped.append({"url": item["url"], "press_title": item["title"],
                            "reason": located["kind_reason"]})
        else:
            published.append(content)
        decisions.append({"url": item["url"], "press_title": item["title"], "field": item["bio_field"],
                          "selected_because": item.get("selected_because"), "must_catch": item.get("must_catch", ""),
                          "kind": content.get("kind"), "root": (located["root"] or {}).get("landing_url") or (located["root"] or {}).get("url"),
                          "pointer_how": located["pointers"].get("how")})
        if content.get("kind") != sf.KIND_CARD and content.get("bio_field") in BIO_FIELDS:
            counts[content["bio_field"]] += 1
        time.sleep(1.0)
    published_urls = {d["url"] for d in decisions}

    # 새 양식 자료는 docs/source_first/ 에 쓴다. 옛 HTML·노션 발행은 사이트가 새 칸을 읽게 된 뒤에 다시 잇는다.
    if published and not args.dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n  완료! 새 양식 자료 저장: {out_path}")
    elif args.dry_run:
        print(f"\n[드라이런] {len(published)}건 처리 (저장 생략)")
        for c in published:
            print(f"  - [{c.get('kind')}] {c.get('title','')}")

    if not args.dry_run:
        directory = Path("private_reports/selection")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{date_str}.json").write_text(json.dumps({
            "date": date_str, "policy": "source-first-v1 (기본 %d, 최대 %d, 분야 고르게)" % (args.limit, sf.DAILY_MAX),
            "eligible_candidates": len(relevant_articles), "published_count": len(published),
            "dropped_no_root": dropped,
            "kinds": {k: sum(c.get("kind") == k for c in published) for k in (sf.KIND_EXPLAINED, sf.KIND_TOPIC, sf.KIND_CARD)},
            "counts_before": counts_before, "counts_after": dict(counts), "selected": decisions,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    # ── 5단계: 처리된 기사 URL 저장 (중복 방지, 백필 모드 제외) ──
    if not is_backfill and not args.dry_run:
        processed_urls = rejected_urls | published_urls
        save_seen_articles(seen | processed_urls)
        print(f"\n중복 방지 목록 업데이트 완료 (총 {len(seen) + len(processed_urls)}건)")
    else:
        print("\n[백필/드라이런] seen_articles 업데이트 생략")


if __name__ == "__main__":
    main()
