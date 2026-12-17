"""새로 쓴 글 한 편을 사이트가 읽는 꼴(paper_feed/data/<날짜>.json 의 한 줄)로 바꾼다 (2026-12-17).

먼저 올린 448편과 똑같은 칸 이름을 쓴다. 이용 조건·겹침·주소 검사는 tools/build_paper_feed.py 의 convert 를 그대로 쓴다.
없는 내용은 만들지 않는다.
"""
import sys
from pathlib import Path

from curation import group_of

sys.path.append(str(Path(__file__).resolve().parent.parent / "tools"))
from build_paper_feed import convert  # noqa: E402

NOTE = "이 글은 {made}에 만들었습니다. 원자료는 {src} 기준이라, 그 뒤로 상황이 바뀌었을 수 있습니다."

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


def as_of(content, made):
    """언제 기준의 글인가. 다시 찾아볼 열쇠(논문 DOI 또는 원자료 주소)를 함께 남긴다."""
    att = content["attribution"]
    src = att.get("published") or att.get("checked_on") or ""
    lookup = {"논문 DOI": att["doi"]} if att.get("doi") else {"원자료 주소": att.get("url", "")}
    return {"made_on": made, "source_published": src, "source_checked_on": att.get("checked_on", ""),
            "status_then": "", "lookup": lookup, "안내": NOTE.format(made=made, src=src or "확인한 날")}


def build(content, day, seq, made):
    """검사에 걸리면 ValueError. 부르는 쪽이 그 글을 싣지 않고 다음 후보로 넘어간다."""
    row = {k: v for k, v in content.items() if k != "usage"}
    row.update(id=f"{day}-{seq}", date=day, as_of=as_of(content, made))
    return convert(to_feed_item(row))
