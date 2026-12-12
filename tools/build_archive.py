"""원자료 중심 글 448편을 사이트가 읽는 꼴로 바꿔 아카이브로 모은다 (2026-12-12).

리보솜 페이퍼는 날짜마다 글 목록 파일 하나(`data/<날짜>.json`)를 받아 읽는다.
  · 맨 위 칸 id·date·title·source·url·bio_field·summary 만 따로 쓰이고
    (ribosome-paper `src/lib/article-feed.mjs` 의 validItems·toArticle)
  · 나머지는 통째로 `data` 로 넘어가 화면이 칸 이름으로 찾아 쓴다
    (`src/app/today/EducationMaterial.tsx`, `src/app/archive/ArchiveBrowser.tsx`).

새 글의 칸 이름은 원자료 중심으로 새로 지었다. 그래서 새 이름은 그대로 두고,
지금 화면이 찾는 옛 이름을 같은 내용으로 하나 더 넣는다. 글자는 바꾸지 않는다.
없는 것은 만들지 않는다(없던 칸은 넣지 않는다).

`docs/` 는 건드리지 않는다. 결과는 `source_first_out/archive/` 에만 쓴다.
"""
import json
import re
from collections import Counter
from pathlib import Path

from curation import FIELD_GROUPS, group_of

OUT = Path("source_first_out")
ARCHIVE = OUT / "archive"
REGEN = OUT / "regenerated"

# 2022 개정 과목명 (ribosome-paper src/lib/curriculum2022.mjs 와 같은 목록)
COURSES = {
    "과학": {
        "공통": ["통합과학1", "통합과학2", "과학탐구실험1", "과학탐구실험2"],
        "일반선택": ["물리학", "화학", "생명과학", "지구과학"],
        "진로선택": ["역학과 에너지", "전자기와 양자", "물질과 에너지", "화학 반응의 세계",
                     "세포와 물질대사", "생물의 유전", "지구시스템과학", "행성우주과학"],
        "융합선택": ["과학의 역사와 문화", "기후변화와 환경생태", "융합과학 탐구"],
        "과학계열선택": ["고급 물리학", "고급 화학", "고급 생명과학", "고급 지구과학",
                         "물리학 실험", "화학 실험", "생명과학 실험", "지구과학 실험",
                         "정보과학", "과학과제 연구"],
    },
    "수학": {
        "공통": ["공통수학1", "공통수학2", "기본수학1", "기본수학2"],
        "일반선택": ["대수", "미적분Ⅰ", "확률과 통계"],
        "진로선택": ["미적분Ⅱ", "기하", "경제 수학", "인공지능 수학", "직무 수학",
                     "전문 수학", "이산 수학", "고급 대수", "고급 미적분", "고급 기하"],
        "융합선택": ["수학과 문화", "실용 통계", "수학과제 탐구"],
    },
}
TRACK_OF = {name: track for tracks in COURSES.values()
            for track, names in tracks.items() for name in names}


def text(v):
    return v.strip() if isinstance(v, str) and v.strip() else None


def curriculum_2022(std):
    """'생물의 유전 > 유전자와 유전물질 / 생명과학 > …' → 화면이 읽는 목록.

    내용요소(element)는 새 글에 없다. 성취기준 문장을 끼워 맞추면 어느 영역의
    것인지 틀릴 수 있으므로 비워 둔다. 성취기준은 achievement_standards 에 그대로 있다.
    """
    rows, seen = [], set()
    for part in (text(std.get("primary_subject")) or "").split(" / "):
        bits = [b.strip() for b in part.split(">")]
        subject = bits[0] if bits else ""
        if subject not in TRACK_OF or (subject, bits[1] if len(bits) > 1 else "") in seen:
            continue
        seen.add((subject, bits[1] if len(bits) > 1 else ""))
        rows.append({"subject": subject, "track": TRACK_OF[subject],
                     "area": bits[1] if len(bits) > 1 else "", "element": ""})
    return rows


def cross(std):
    """타교과 연결 → 과목 이름 목록과 {교과, 연결} 목록."""
    courses, subjects = [], []
    for c in std.get("cross_subject") or []:
        name = text(c.get("course"))
        if name in TRACK_OF and name not in courses:
            courses.append(name)
        subject, connection = text(c.get("subject")), text(c.get("connection"))
        if subject and connection:
            subjects.append({"subject": subject, "connection": connection})
    return courses, subjects


def joined(names):
    return ", ".join(n for n in (names or []) if text(n))


def to_feed_item(d):
    """새 글 한 편 → 날짜 파일에 들어가는 한 줄. 새 칸은 그대로 두고 옛 칸을 덧붙인다."""
    item = dict(d)                                  # 새 칸 전부 그대로
    att = d.get("attribution") or {}
    std = d.get("achievement_standards") or {}
    fc = d.get("fact_check") or {}
    cx = d.get("career_exploration") or {}
    ck = d.get("student_checklist") or {}
    im = d.get("industry_map") or {}

    item["seq"] = int(d["id"].rsplit("-", 1)[1])
    item["source"] = text(att.get("journal_or_publisher")) or ""
    item["url"] = text(att.get("url"))
    # 목록 카드에 서는 두세 문장. 옛 summary(언론 기사 요약)와 달리 원자료에서 쓴 '무슨 소식인가'다.
    item["summary"] = text(d.get("what_happened"))
    item["bio_field_group"] = group_of(d.get("bio_field", ""))

    item["historical_story"] = d.get("science_story")
    item["fact_check"] = {"verified": fc.get("verified_claims") or [],
                          "uncertain": fc.get("uncertain_claims") or [],
                          "requires_verification": fc.get("requires_verification") or ""}
    item["ethics"] = d.get("ethical_issues")
    item["career"] = {"jobs": [{"job": j.get("job", ""), "description": j.get("description", "")}
                               for j in cx.get("related_jobs") or []],
                      "departments": cx.get("university_departments") or "",
                      "researcher_story": cx.get("teamwork") or ""}
    item["checklist"] = {"key_points": ck.get("key_points") or [],
                         "misconceptions": ck.get("common_misconceptions") or [],
                         "self_check": ck.get("self_check") or ""}
    item["industry"] = {"overview": im.get("ecosystem") or "",
                        "companies": joined(im.get("organizations")),
                        "market_insight": im.get("money_and_scale") or ""}
    item["curriculum_2022"] = curriculum_2022(std)
    item["cross_courses"], item["cross_subject"] = cross(std)
    return item


def E(v):
    return (str(v) if v is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def write_page(index):
    """살구쌤이 아카이브를 훑어볼 한 쪽. 큰 갈래 → 세부 분야 → 날짜 순으로 줄 세운다."""
    order = {f: (gi, fi) for gi, (g, fields) in enumerate(FIELD_GROUPS.items())
             for fi, f in enumerate(fields)}
    rows = sorted(index, key=lambda r: (order.get(r["bio_field"], (99, 99)), r["date"], r["id"]))
    by_group = {}
    for r in rows:
        by_group.setdefault(r["group"], []).append(r)

    out = ["<!doctype html><html lang=ko><meta charset=utf-8>",
           "<title>리보솜 페이퍼 원자료 중심 글 아카이브</title>",
           "<style>body{font:16px/1.65 -apple-system,'Apple SD Gothic Neo',sans-serif;"
           "max-width:860px;margin:0 auto;padding:24px;color:#111}"
           "h1{font-size:22px}h2{font-size:18px;margin-top:36px;border-top:2px solid #111;padding-top:12px}"
           "h3{font-size:15px;color:#555;margin:22px 0 8px}"
           "ul{list-style:none;padding:0}li{margin:0 0 14px;padding-left:12px;border-left:3px solid #e5e5e5}"
           ".t{font-weight:600}.m{font-size:12px;color:#777}.s{font-size:13px;color:#444;margin-top:2px}"
           "a{color:#0645ad}nav a{margin-right:14px;white-space:nowrap}</style>",
           f"<h1>원자료 중심 글 아카이브 — {len(rows)}편</h1>",
           "<p class=m>글마다 뿌리가 되는 원자료(논문·공식 기록)가 하나씩 붙어 있습니다. "
           "제목을 누르면 그 원자료로 갑니다.</p><nav class=m>"]
    for g, items in by_group.items():
        out.append(f"<a href='#{E(g)}'>{E(g)} {len(items)}</a>")
    out.append("</nav>")
    for g, items in by_group.items():
        out.append(f"<h2 id='{E(g)}'>{E(g)} · {len(items)}편</h2>")
        field = None
        for r in items:
            if r["bio_field"] != field:
                field = r["bio_field"]
                n = sum(1 for x in items if x["bio_field"] == field)
                out.append(f"<h3>{E(field)} · {n}편</h3><ul>")
            link = f"<a href='{E(r['url'])}'>{E(r['title'])}</a>" if r["url"] else E(r["title"])
            out.append(f"<li><div class=t>{link}</div>"
                       f"<div class=m>{E(r['date'])} · {E(r['kind'])} · {E(r['id'])}"
                       + (f" · {E(r['source'])}" if r["source"] else "") + "</div>"
                       f"<div class=s>{E(r['summary'])}</div></li>")
        out.append("</ul>")
    (ARCHIVE / "index.html").write_text("\n".join(out), encoding="utf-8")


def main():
    ids = json.loads((OUT / "all_ids.json").read_text(encoding="utf-8"))
    by_date, kinds, groups = {}, Counter(), Counter()
    index = []
    for rid in sorted(ids):
        d = json.loads((REGEN / f"{rid}.json").read_text(encoding="utf-8"))
        item = to_feed_item(d)
        by_date.setdefault(item["date"], []).append(item)
        kinds[d.get("kind")] += 1
        groups[item["bio_field_group"]] += 1
        index.append({"id": rid, "date": item["date"], "title": d["title"],
                      "kind": d.get("kind"), "group": item["bio_field_group"],
                      "bio_field": d.get("bio_field"), "summary": item["summary"],
                      "source": item["source"], "url": item["url"]})

    data_dir = ARCHIVE / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    for old in data_dir.glob("*.json"):
        old.unlink()

    # 글이 있는 날 + 사이 빈 날(빈 목록). 빈 날에 파일이 없으면 사이트가 그 날짜를 받기 실패로 센다.
    days = sorted(by_date)
    first, last = days[0], days[-1]
    from datetime import date, timedelta
    d0 = date.fromisoformat(first)
    d1 = date.fromisoformat(last)
    empty = 0
    while d0 <= d1:
        key = d0.isoformat()
        rows = sorted(by_date.get(key, []), key=lambda r: r["seq"])
        if not rows:
            empty += 1
        (data_dir / f"{key}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        d0 += timedelta(days=1)

    (ARCHIVE / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")

    write_page(index)

    print(f"글 {len(index)}편 · 글 있는 날 {len(days)}일 · 빈 날 {empty}일 ({first} ~ {last})")
    print("종류:", dict(kinds))
    print("큰 갈래:", dict(groups.most_common()))
    print("쓴 곳:", data_dir, "·", ARCHIVE / "index.json", "·", ARCHIVE / "index.html")


if __name__ == "__main__":
    main()
