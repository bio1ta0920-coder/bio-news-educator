"""매일 만들기 시험. 인터넷도 AI도 쓰지 않는다."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import content_validation as cv  # noqa: E402
import daily  # noqa: E402
import source_first as sf  # noqa: E402
from tagging import attach_tags  # noqa: E402

LESSON = json.loads((HERE / "tests/fixtures/example_explained_mohw.json").read_text(encoding="utf-8"))
FIELDS = ["신경과학", "암·종양학", "동물행동", "유전체학", "구조생물학", "발생생물학", "감염병·백신", "진화·고생물학", "RNA치료제"]


def news(n, **kw):
    return dict({"title": f"소식 {n}", "url": f"https://news.test/{n}", "source": f"곳{n}", "published_date": "2026-12-17"}, **kw)


def find(item):
    n = item.get("doi_no", item["url"].rsplit("/", 1)[1])
    if item.get("no_root"):
        return {"kind": sf.KIND_CARD, "root": None, "kind_reason": "뿌리 자료를 찾지 못함"}
    return {"kind": sf.KIND_TOPIC, "kind_reason": "", "root": {
        "doi": f"10.1234/{n}", "landing_url": f"https://doi.org/10.1234/{n}", "title": f"Paper {n}", "journal": "J",
        "published": "2026-12-16", "abstract": f"abstract {n}", "rights_status": "not_allowed", "checked_on": "2026-12-17"}}


def assess(item):
    n = int(item["url"].rsplit("/", 1)[1])
    return True, 8, "적격", FIELDS[n % len(FIELDS)]


def write(item, root, kind):
    data = dict(LESSON)
    attach_tags(data)  # 실제 쓰기(processor)와 같은 차례
    data.update(title=f"새 글 {root['doi']}", kind=kind, overlap={"passed": True}, attribution=sf.attribution(root, kind),
                press={"title": item["title"], "url": item["url"], "source": item["source"]}, usage={"model": "m"})
    return data


class Daily(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.feed = Path(tmp.name)

    def go(self, articles, **kw):
        kw = dict(dict(find=find, assess=assess, generate=write), **kw)
        return daily.run("2026-12-17", articles=articles, feed=self.feed, made="2026-12-17", **kw)

    def test_rows_have_same_fields_as_published_feed(self):
        rows, _ = self.go([news(1)])
        published = json.loads((HERE.parent / "paper_feed/data/2026-12-09.json").read_text(encoding="utf-8"))
        self.assertEqual(set(published[1]) - set(rows[0]), set(), "먼저 올린 글에 있는 칸이 빠졌습니다")
        self.assertEqual(rows[0]["id"], "2026-12-17-1")
        self.assertTrue(rows[0]["attribution"]["rights_label"])
        for private in ("overlap", "usage", "teacher_note"):
            self.assertNotIn(private, rows[0])

    def test_rootless_news_never_costs_ai(self):
        asked = []
        rows, _ = self.go([news(1), news(2, no_root=True)], assess=lambda a: asked.append(a["url"]) or assess(a))
        self.assertEqual(asked, ["https://news.test/1"])
        self.assertEqual(len(rows), 1)

    def test_refused_article_is_replaced_by_next_candidate(self):
        refused = []

        def gen(item, root, kind):
            if not refused:
                refused.append(item["url"])
                return {"_error": "refusal (갈래: bio)"}
            return write(item, root, kind)
        rows, later = self.go([news(n) for n in range(9)], generate=gen)
        self.assertEqual([r["seq"] for r in rows], [1, 2, 3, 4, 5])
        self.assertNotIn(refused[0], {r["press"]["url"] for r in rows} | later)
        self.assertEqual(len(later), 3)

    def test_all_refused_day_fails_instead_of_looking_empty(self):
        with self.assertRaises(daily.AllFailed):
            self.go([news(1), news(2)], generate=lambda *a: {"_error": "refusal"})
        with self.assertRaises(daily.AllFailed):
            self.go([news(1)], assess=lambda a: (False, 0, "", ""))

    def test_day_without_good_news_is_empty(self):
        self.assertEqual(self.go([news(1, no_root=True)])[0], [])
        self.assertEqual(self.go([news(1)], assess=lambda a: (False, 2, "무관", ""))[0], [])

    def test_limit_caps_cost(self):
        asked = []
        rows, _ = self.go([news(n) for n in range(9)], limit=2, assess=lambda a: asked.append(1) or assess(a))
        self.assertEqual((len(asked), len(rows)), (8, 2))

    def test_same_press_release_found_on_another_day_is_not_written_twice(self):
        old = "https://www.korea.kr/briefing/pressReleaseView.do?newsId=156794157&startDate=2025-12-18&endDate=2026-12-18&srchWord=a"
        new = "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156794157&startDate=2025-12-19&endDate=2026-12-19&srchWord=b"
        (self.feed / "2026-12-01.json").write_text(json.dumps([{"attribution": {"doi": "", "url": old}}]))

        def gov(item):
            return {"kind": sf.KIND_TOPIC, "kind_reason": "", "root": {"doi": "", "url": new, "title": "보도자료"}}
        self.assertEqual(self.go([news(1)], find=gov)[0], [])

    def test_same_paper_is_not_written_twice(self):
        (self.feed / "2026-12-01.json").write_text(json.dumps([{"attribution": {"doi": "10.1234/1", "url": "x"}}]))
        rows, _ = self.go([news(1), news(2), news(3, doi_no=2)])
        self.assertEqual([r["attribution"]["doi"] for r in rows], ["10.1234/2"])


class Root(unittest.TestCase):
    """2026-12-12에 정한 '뿌리 잘못 고르기' 방지 선."""

    def pick(self, papers, day="2026-12-10"):
        with mock.patch.object(sf, "check_paper", side_effect=lambda doi, **k: dict(papers[doi], doi=doi)):
            return sf.resolve_root({"dois": list(papers), "press_urls": []}, news_date=day)

    def test_first_paper_wins_even_when_not_allowed(self):
        root = self.pick({"a": {"rights_status": "not_allowed", "published": "2026-12-09"},
                          "b": {"rights_status": "verified", "published": "2026-01-01"}})
        self.assertEqual(root["doi"], "a")

    def test_paper_newer_than_news_is_skipped(self):
        root = self.pick({"a": {"rights_status": "verified", "published": "2026-12-15"},
                          "b": {"rights_status": "verified", "published": "2026-12"}})
        self.assertEqual(root["doi"], "b")


class Refusal(unittest.TestCase):
    def test_reason_is_kept(self):
        r = SimpleNamespace(stop_reason="refusal", content=[], stop_details=SimpleNamespace(category="bio", explanation="설명"))
        with self.assertRaisesRegex(ValueError, "bio.*설명"):
            cv.response_text(r)


if __name__ == "__main__":
    unittest.main()
