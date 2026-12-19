"""리보솜 페이퍼 매일 글 만들기 (2026-12-17). 원자료에서 쓰고 paper_feed/data/<날짜>.json 하나만 만든다.

  python paper_daily/daily.py                    오늘 글
  python paper_daily/daily.py --date 2026-12-12  지난 날(그날 나온 소식만)
  python paper_daily/daily.py --dry-run          만들어 보기만 하고 저장하지 않음

차례: 소식 모으기 → 원자료 찾기(AI 안 씀) → 고르기(소넷) → 쓰기(오푸스) → 검사 → 저장.
원자료를 먼저 찾으므로, 글로 쓸 수 없는 소식에는 AI 비용을 쓰지 않는다.

끝나는 꼴
  · 글이 1편 이상: 날짜 파일을 쓴다.
  · 쓸 만한 소식이 없는 날: 빈 목록([])을 쓴다(2026-12-12 결정: 억지로 채우지 않는다).
  · AI가 모두 실패한 날: 아무것도 쓰지 않고 실패로 끝낸다. 다시 돌릴 수 있고 깃허브가 알린다.

나침반이 쓰는 docs/ 와 옛 생성(main.py)은 건드리지 않는다.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import source_first as sf  # noqa: E402
from curation import BIO_FIELDS, load_archive_counts  # noqa: E402
from feed_item import build  # noqa: E402
from pipeline import locate, with_open_fulltext  # noqa: E402

FEED = HERE.parent / "paper_feed" / "data"
WRITABLE = (sf.KIND_EXPLAINED, sf.KIND_TOPIC)
KEEP_DAYS = 10  # 이보다 오래된 소식은 매일 글로 쓰지 않는다
MAX_ATTEMPTS = 12  # 실패한 자리를 다음 후보로 채우되 비용이 끝없이 늘지 않게


class AllFailed(RuntimeError):
    """AI 호출이 모두 실패했다. 빈 날로 적으면 안 된다."""


NEWS_ID = re.compile(r"korea\.kr/.*[?&]newsid=(\d+)")


def same_root(key):
    """같은 원자료면 같은 글자가 되게 한다. 정책브리핑 주소는 찾은 날짜가 붙어 날마다 달라지므로 글 번호만 본다."""
    key = (key or "").lower()
    hit = NEWS_ID.search(key)
    return f"korea.kr/newsid={hit.group(1)}" if hit else key


def root_key(att):
    return same_root(att.get("doi") or att.get("landing_url") or att.get("url"))


def used_roots(feed):
    """이미 실은 원자료. 같은 논문으로 두 번 쓰지 않는다."""
    keys = set()
    for path in feed.glob("????-??-??.json"):
        for row in json.loads(path.read_text(encoding="utf-8")):
            att = row.get("attribution") or {}
            keys |= {same_root(k) for k in (att.get("doi"), att.get("url")) if k}
    return keys


def with_roots(articles, used, find=locate):
    """원자료를 찾은 소식만 남긴다. 같은 원자료를 다룬 소식은 첫 편만, 몇 곳이 다뤘는지는 세어 둔다."""
    by_root, skipped = {}, {"원자료 없음": 0, "이미 실은 원자료": 0}
    for item in articles:
        try:
            located = find(item)
        except Exception as e:  # noqa: BLE001 — 한 편의 접속 문제로 하루 전체가 멈추지 않게
            print(f"  [찾기 실패] {type(e).__name__}: {item['title'][:40]}")
            located = {"kind": sf.KIND_CARD, "root": None}
        key = root_key(located["root"] or {})
        if located["kind"] not in WRITABLE or not key:
            skipped["원자료 없음"] += 1
        elif key in used or sf.doi_from_url(key) in used:
            skipped["이미 실은 원자료"] += 1
        elif key in by_root:
            by_root[key]["sources"].add(item["source"])
        else:
            by_root[key] = {"item": item, "located": located, "sources": {item["source"]}}
    out = []
    for c in by_root.values():
        root = c["located"]["root"]
        # 고르기에는 언론 요약 대신 원자료의 초록·본문 앞부분을 보여 준다
        out.append(dict(c["item"], located=c["located"], coverage=len(c["sources"]),
                        summary=(root.get("abstract") or root.get("text") or "")[:800]))
    return out, skipped


def judge(candidates, assess):
    """AI가 교과 관련성과 분야를 본다."""
    good, errors = [], 0
    for c in candidates:
        ok, score, reason, field = assess(c)
        if not reason:
            errors += 1
        if ok:
            good.append(dict(c, bio_field=field, relevance_score=score, relevance_reason=reason))
    if candidates and errors == len(candidates):
        raise AllFailed("고르기가 모두 실패했습니다")
    return good


def write_lessons(candidates, counts, day, made, generate, limit=sf.DAILY_MAX):
    """뽑힌 만큼 쓴다. 거절·검사 실패가 나면 다음 후보로 채운다."""
    picks = sf.select_daily(candidates, counts, base=min(sf.DAILY_BASE, limit), maximum=min(sf.DAILY_MAX, limit))
    chosen = {p["url"] for p in picks}
    spare = sorted((c for c in candidates if c["url"] not in chosen),
                   key=lambda c: (-c["relevance_score"], c["url"]))
    rows, failed, models = [], [], []
    for item in (picks + spare)[:MAX_ATTEMPTS]:
        if len(rows) == len(picks):
            break
        kind, root = item["located"]["kind"], item["located"]["root"]
        if kind == sf.KIND_EXPLAINED:
            root = with_open_fulltext(root)
        content = generate(item, root, kind)
        why = (content or {}).get("_error") or ("" if (content or {}).get("title") else "응답 없음")
        if not why:
            content["bio_field"] = content["bio_field"] if content.get("bio_field") in BIO_FIELDS else item["bio_field"]
            try:
                rows.append(build(content, day, len(rows) + 1, made))
                models.append((content.get("usage") or {}))
                print(f"  [{len(rows)}] {kind} · {content['title']}")
                continue
            except ValueError as e:
                why = str(e)
        failed.append({"url": item["url"], "why": why})
        print(f"  [못 씀] {why[:200]}")
    if picks and not rows:
        raise AllFailed("쓰기가 모두 실패했습니다: " + failed[0]["why"])
    return rows, failed, models


def run(day, *, articles, feed=FEED, made, find=locate, assess=None, generate=None, limit=None):
    """(하루치 글 목록, 다음 날 다시 볼 소식 주소). 저장은 하지 않는다."""
    if assess is None or generate is None:
        import processor
        assess = assess or processor.is_curriculum_relevant
        generate = generate or processor.generate_source_first_content
    candidates, skipped = with_roots(articles, used_roots(feed), find)
    print(f"소식 {len(articles)}건 → 쓸 수 있는 원자료 {len(candidates)}건 {skipped}")
    if limit:  # 시험: 비용을 줄이려고 몇 건만 본다
        candidates = candidates[:limit * 4]
    good = judge(candidates, assess)
    print(f"고르기 통과 {len(good)}건")
    rows, failed, usage = write_lessons(good, load_archive_counts(feed, before_date=day), day, made, generate,
                                        limit or sf.DAILY_MAX) if good else ([], [], [])
    print(f"글 {len(rows)}편, 못 쓴 것 {len(failed)}건")
    for u in usage:
        print(f"  쓴 모델 {u.get('model')} · 넣은 양 {u.get('input_tokens')} · 나온 양 {u.get('output_tokens')}")
    tried = {r["press"]["url"] for r in rows} | {f["url"] for f in failed}
    return rows, {c["url"] for c in good} - tried


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--limit", type=int, help="시험용: 이만큼만 쓴다(--dry-run 과 함께)")
    args = p.parse_args()
    if args.limit and not args.dry_run:
        raise SystemExit("--limit 은 --dry-run 과 함께만 씁니다.")
    today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    day = args.date or today
    datetime.strptime(day, "%Y-%m-%d")
    if day > today:
        raise SystemExit("앞날의 글은 만들지 않습니다.")
    out = FEED / f"{day}.json"
    if out.exists() and not args.dry_run:
        print("이미 만든 날입니다. 학생 기록이 글 번호에 묶여 있어 다시 만들지 않습니다.")
        return
    from scraper import collect_articles, save_seen_articles
    os.chdir(HERE.parent)  # 본 소식 목록(paper_seen.json)은 저장소 맨 위에 둔다
    past = day != today
    articles, seen = collect_articles(target_date=day if past else None, bypass_seen=past)
    if not articles and not past:
        raise SystemExit("소식을 하나도 모으지 못했습니다. 빈 날로 적지 않고 멈춥니다.")
    oldest = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=KEEP_DAYS)).date().isoformat()
    articles = [a for a in articles if (a.get("published_date") or day) >= oldest]
    for a in articles:
        a["published_date"] = a.get("published_date") or day
    try:
        rows, later = run(day, articles=articles, made=today, limit=args.limit)
    except AllFailed as e:
        raise SystemExit(f"실패: {e}")
    if args.dry_run:
        Path("paper_dry_run.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[시험] 사이트용 파일은 쓰지 않았습니다. 결과: paper_dry_run.json")
        return
    out.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    if not past:
        save_seen_articles(seen | ({a["url"] for a in articles} - later))
    print(f"저장: {out}")


if __name__ == "__main__":
    main()
