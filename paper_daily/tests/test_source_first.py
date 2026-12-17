"""원자료 중심 글 만들기 시험 (2026-12-10). 모두 인터넷 없이 돈다.

이 시험들은 실패할 수 있다: 막는 장치를 빼면 해당 시험이 떨어지는지 손으로 확인했다
(SOURCE_FIRST.md '시험이 실패할 수 있음을 확인한 방법').
"""
import copy
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_first as sf
import scraper
import processor
import pipeline
from content_validation import validate_source_lesson

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
MOHW_TEXT = (FIX / "mohw_156785324.txt").read_text(encoding="utf-8")
EXAMPLE = json.loads((FIX / "example_explained_mohw.json").read_text(encoding="utf-8"))
SENTINEL = "이문장은언론기사본문에만있는표지문장입니다"
PRESS_URL = "https://www.sciencedaily.com/releases/2026/11/261104000001.htm"
DOI = "10.1098/rspb.2026.2436"

PRESS_HTML = f"""<html><body><article><p>{SENTINEL} 연구진은 작은 개체군의 회복을 보고했다.</p>
<p>Journal Reference: Smith D. et al. Proc R Soc B. DOI: <a href="https://doi.org/{DOI}">{DOI}</a></p>
</article></body></html>"""
CROSSREF = {"message": {"type": "journal-article", "title": ["Inevitable fates? The recovery potential of small populations"],
                        "author": [{"given": "Donal", "family": "Smith"}], "container-title": ["Proceedings of the Royal Society B"],
                        "published": {"date-parts": [[2026, 11, 4]]},
                        "license": [{"URL": "http://creativecommons.org/licenses/by/4.0/"}],
                        "abstract": "<jats:p>Small populations can recover from very low numbers.</jats:p>"}}
EPMC = {"resultList": {"result": [{"license": "cc by", "isOpenAccess": "Y", "pmcid": "PMC13730801", "abstractText": "abs"}]}}


class FakeResp:
    def __init__(self, url, status=200, text="", js=None):
        self.url, self.status_code, self.text, self._js, self.headers = url, status, text, js, {}
        self.content = text.encode()

    def json(self):
        return self._js

    def raise_for_status(self):
        pass


def fake_get(url, **kw):
    if "sciencedaily.com" in url:
        return FakeResp(url, text=PRESS_HTML)
    if "api.crossref.org" in url:
        return FakeResp(url, js=CROSSREF)
    if "europepmc" in url:
        return FakeResp(url, js=EPMC)
    if "korea.kr" in url:
        html = ("<html><head><meta property='og:title' content='배아 또는 태아 대상유전자검사 가능 유전질환 7개 추가 선정'></head>"
                "<body><div class='view_cont'>" + MOHW_TEXT.replace("\n", "<br>") + "</div>"
                "<p>이 자료는 텍스트에 한하여 공공누리 제1유형(출처표시)의 조건 에 따라 이용할 수 있습니다.</p>"
                "<img src='/images/open_type_01.png'><p>공공누리가 부착되지 않은 자료는 협의 후 사용</p></body></html>")
        return FakeResp(url, text=html)
    return FakeResp(url, status=404)


def valid_ai_response(data):
    return lambda **kw: SimpleNamespace(stop_reason="end_turn", usage=None,
                                        content=[SimpleNamespace(type="text", text=json.dumps(data, ensure_ascii=False))])


class GradeBNeverSendsBody(unittest.TestCase):
    """'나' 출처(언론 기사)에서 본문 요청·본문 사용이 없다."""

    def setUp(self):
        sf.REQUEST_LOG.clear()

    def test_scrape_article_content_makes_no_request_for_press(self):
        calls = []
        with mock.patch.object(scraper.requests, "get", side_effect=lambda *a, **k: calls.append(a) or FakeResp(a[0], text="본문" * 300)):
            for url in (PRESS_URL, "https://www.bioin.or.kr/board.do?num=1", "https://news.example.com/a"):
                self.assertEqual(scraper.scrape_article_content(url, "ko"), "")
        self.assertEqual(calls, [], "'나'·'다' 출처에 본문 요청이 나갔습니다")

    def test_press_body_never_reaches_ai_or_output(self):
        prompts = []

        def generate(item, root, kind):
            prompts.append(processor.build_source_input(item, root, kind))
            return processor.generate_source_first_content(item, root, kind, call=lambda **kw: (
                prompts.append(json.dumps(kw, ensure_ascii=False)) or valid_ai_response(
                    dict(EXAMPLE, title="작은 개체군도 다시 늘어날 수 있을까", what_happened="연구진이 작은 개체군의 회복 가능성을 살폈다."))(**kw)))

        item = {"title": "Tiny bird populations bounce back", "url": PRESS_URL, "source": "ScienceDaily-생물",
                "published_date": "2026-11-05", "bio_field": "생태학·환경과학"}
        with mock.patch.object(sf.requests, "get", side_effect=fake_get):
            located = pipeline.locate(item)
            out = pipeline.process_item(item, located, generate=generate, card_title=lambda i: None)
        press_requests = [(p, u) for p, u in sf.REQUEST_LOG if "sciencedaily" in u]
        self.assertEqual(press_requests, [("pointer", PRESS_URL)], "'나' 쪽 요청은 가리킴 찾기 한 번뿐이어야 합니다")
        self.assertEqual(located["pointers"]["dois"], [DOI])
        self.assertNotIn("text", located["root"] or {})
        self.assertTrue(prompts, "생성이 불리지 않았습니다")
        for p in prompts:
            self.assertNotIn(SENTINEL, p, "언론 기사 본문이 인공지능 입력에 들어갔습니다")
            self.assertNotIn(item["title"], p, "언론 기사 제목이 인공지능 입력에 들어갔습니다")
        self.assertNotIn(SENTINEL, json.dumps(out, ensure_ascii=False))
        self.assertEqual(out["kind"], sf.KIND_EXPLAINED)
        self.assertEqual(out["attribution"]["doi"], DOI)

    def test_find_pointers_returns_no_page_text(self):
        with mock.patch.object(sf.requests, "get", side_effect=fake_get):
            p = sf.find_pointers(PRESS_URL)
        self.assertEqual(set(p), {"dois", "press_urls"})
        self.assertNotIn(SENTINEL, json.dumps(p, ensure_ascii=False))

    def test_agency_homepage_link_is_not_a_press_release(self):
        html = ("<a href='https://www.mohw.go.kr/'>보건복지부</a>"
                "<a href='https://www.mohw.go.kr/board.es?mid=a10503&bid=0027&act=view&list_no=1'>보도자료</a>")
        p = sf.extract_pointers_from_html(html, PRESS_URL)
        self.assertEqual(p["press_urls"], ["https://www.mohw.go.kr/board.es?mid=a10503&bid=0027&act=view&list_no=1"])

    def test_root_request_to_press_host_is_refused(self):
        with self.assertRaises(PermissionError):
            sf._get(PRESS_URL, "root")

    def test_generator_refuses_press_url_as_root(self):
        root = {"url": PRESS_URL, "rights_status": "verified", "text": "본문" * 200}
        self.assertEqual(processor.generate_source_first_content({}, root, sf.KIND_EXPLAINED,
                                                                 call=lambda **kw: self.fail("AI 호출됨")), {})

    def test_headline_only_drops_rss_teaser(self):
        e = sf.headline_only({"title": "t", "url": PRESS_URL, "summary": SENTINEL, "source": "s"})
        self.assertNotIn("summary", e)


class TwoCases(unittest.TestCase):
    """지시서의 통과·탈락 사례. 쪽 표시는 2026-12-10 실제 쪽에서 읽은 문구로 흉내 낸다."""

    def test_mohw_press_release_becomes_explained_article(self):
        with mock.patch.object(sf.requests, "get", side_effect=fake_get):
            root = sf.check_gov_press("https://www.korea.kr/briefing/pressReleaseView.do?newsId=156785324")
        self.assertEqual(root["rights_status"], "verified")
        self.assertIn("텍스트 한정", root["license"])
        kind, _ = sf.decide_kind(root)
        self.assertEqual(kind, sf.KIND_EXPLAINED)
        item = {"title": "배아 또는 태아 대상 유전자검사 가능 유전질환 7개 추가 선정", "url": root["url"], "source": "정책브리핑"}
        out = processor.generate_source_first_content(item, root, kind, call=valid_ai_response(EXAMPLE))
        self.assertEqual(out.get("kind"), sf.KIND_EXPLAINED, out)
        self.assertTrue(out["overlap"]["passed"])
        self.assertIn("공공누리 제1유형", out["attribution"]["license"])
        self.assertEqual(out["attribution"]["notice"], sf.REWRITE_NOTICE)

    def test_kogl_type4_and_guidance_text_do_not_pass(self):
        self.assertEqual(sf.kogl_type("<p>공공누리가 부착되지 않은 자료는 담당자와 협의</p>")["types"], [])
        self.assertEqual(sf.kogl_type("<img src='/img/open_type_04.png'>")["types"], [4])

    def test_paper_with_blocked_page_and_no_open_copy_is_not_explained(self):
        cr = copy.deepcopy(CROSSREF)
        cr["message"]["license"] = []

        def get(url, **kw):
            if "crossref" in url:
                return FakeResp(url, js=cr)
            if "europepmc" in url:
                return FakeResp(url, js={"resultList": {"result": []}})
            return FakeResp(url, status=403)
        with mock.patch.object(sf.requests, "get", side_effect=get):
            root = sf.check_paper(DOI)
        self.assertEqual(root["rights_status"], "not_allowed")  # 등록처에도 조건이 없을 때
        self.assertIn("논문 쪽 접속 실패: HTTP 403", root["evidence"])
        self.assertEqual(sf.decide_kind(root)[0], sf.KIND_TOPIC)  # 초록이 있으므로 소재 글
        root["abstract"] = ""
        self.assertEqual(sf.decide_kind(root)[0], sf.KIND_CARD)

    def test_registry_cc_by_passes_when_page_blocked(self):
        """Founder 결정 (a): 쪽이 막혀도 Crossref에 CC BY만 적혀 있으면 통과, 근거에 조건 주소를 남긴다."""
        def get(url, **kw):
            if "crossref" in url:
                return FakeResp(url, js=CROSSREF)
            if "europepmc" in url:
                return FakeResp(url, js={"resultList": {"result": []}})
            return FakeResp(url, status=403)
        with mock.patch.object(sf.requests, "get", side_effect=get):
            root = sf.check_paper(DOI)
        self.assertEqual(root["rights_status"], "verified")
        self.assertIn("creativecommons.org/licenses/by/4.0", root["verified_by"])
        nc = copy.deepcopy(CROSSREF)
        nc["message"]["license"].append({"URL": "https://creativecommons.org/licenses/by-nc/4.0/"})
        with mock.patch.object(sf.requests, "get", side_effect=lambda url, **kw: FakeResp(url, js=nc) if "crossref" in url else get(url)):
            self.assertNotEqual(sf.check_paper(DOI)["rights_status"], "verified")

    def test_registry_cc_by_for_manuscript_or_future_start_does_not_pass(self):
        for lic in ({"URL": "http://creativecommons.org/licenses/by/4.0/", "content-version": "am"},
                    {"URL": "http://creativecommons.org/licenses/by/4.0/", "content-version": "vor",
                     "start": {"date-parts": [[2099, 1, 1]]}}):
            cr = copy.deepcopy(CROSSREF)
            cr["message"]["license"] = [lic, {"URL": "https://www.elsevier.com/tdm/userlicense/1.0/", "content-version": "tdm"}]
            def get(url, **kw):
                if "crossref" in url:
                    return FakeResp(url, js=cr)
                if "europepmc" in url:
                    return FakeResp(url, js={"resultList": {"result": []}})
                return FakeResp(url, status=403)
            with mock.patch.object(sf.requests, "get", side_effect=get):
                self.assertNotEqual(sf.check_paper(DOI)["rights_status"], "verified", lic)

    def test_europe_pmc_500_is_retried(self):
        calls = []
        def get(url, **kw):
            if "europepmc" in url:
                calls.append(url)
                return FakeResp(url, status=500) if len(calls) == 1 else FakeResp(url, js=EPMC)
            return fake_get(url)
        with mock.patch.object(sf.requests, "get", side_effect=get), mock.patch.object(sf.time, "sleep"):
            self.assertEqual(sf.europepmc_record(DOI)["license"], "cc by")
        self.assertEqual(len(calls), 2)

    def test_models_and_effort_follow_founder_decision(self):
        import config
        self.assertEqual(config.MODEL_FILTER, "claude-sonnet-5-5")
        self.assertEqual(config.MODEL_CONTENT, "claude-opus-5-5")
        self.assertEqual(processor.EFFORT_BODY, {"output_config": {"effort": "high"}})
        seen = []
        processor.generate_source_first_content({}, {"url": "https://www.korea.kr/x", "rights_status": "verified", "text": MOHW_TEXT, "title": "t"},
                                                sf.KIND_EXPLAINED, call=lambda **kw: seen.append(kw) or valid_ai_response(EXAMPLE)(**kw))
        self.assertEqual(seen[0]["model"], "claude-opus-5-5")
        self.assertEqual(seen[0]["extra_body"], {"output_config": {"effort": "high"}, "fallbacks": "default"})
        self.assertIn("server-side-fallback", seen[0]["extra_headers"]["anthropic-beta"])

    def test_europe_pmc_cc_by_open_copy_is_explained(self):
        with mock.patch.object(sf.requests, "get", side_effect=fake_get):
            root = sf.check_paper(DOI)
        self.assertEqual(root["rights_status"], "verified")
        self.assertIn("PMC13730801", root["verified_by"])

    def test_nc_license_is_not_allowed(self):
        self.assertFalse(sf.license_allowed("https://creativecommons.org/licenses/by-nc/4.0/"))
        self.assertFalse(sf.license_allowed("https://creativecommons.org/licenses/by-nd/4.0/"))
        self.assertTrue(sf.license_allowed("http://creativecommons.org/licenses/by/4.0/legalcode"))


class OverlapGate(unittest.TestCase):
    def test_copied_text_is_blocked(self):
        copied = dict(EXAMPLE, what_happened=MOHW_TEXT.split("\n")[2])
        self.assertFalse(sf.overlap_report(sf.lesson_texts(copied), [MOHW_TEXT])["passed"])
        root = {"url": "https://www.korea.kr/x", "rights_status": "verified", "text": MOHW_TEXT, "title": "t"}
        out = processor.generate_source_first_content({"title": "p"}, root, sf.KIND_EXPLAINED, call=valid_ai_response(copied))
        self.assertIn("겹침", out.get("_error", ""))

    def test_copied_question_is_blocked_too(self):
        copied = copy.deepcopy(EXAMPLE)
        copied["inquiry_answers"][1]["approach"] = MOHW_TEXT.split("\n")[5][:90]
        self.assertFalse(sf.overlap_report(sf.lesson_texts(copied), [MOHW_TEXT])["passed"])

    def test_paraphrase_passes(self):
        r = sf.overlap_report(sf.lesson_texts(EXAMPLE), [MOHW_TEXT])
        self.assertTrue(r["passed"], r)


class NewForm(unittest.TestCase):
    def test_example_is_valid(self):
        validate_source_lesson(EXAMPLE, press_title="배아 또는 태아 대상 유전자검사 가능 유전질환 7개 추가 선정")

    def test_rejects_summary_copied_title_and_list_questions(self):
        bad = dict(EXAMPLE, article_summary="요약")
        with self.assertRaises(ValueError):
            validate_source_lesson(bad)
        with self.assertRaises(ValueError):
            validate_source_lesson(EXAMPLE, press_title=EXAMPLE["title"])
        bad = copy.deepcopy(EXAMPLE)
        bad["inquiry_questions"][0] = "유전자검사의 장단점을 조사해 보자?"
        with self.assertRaises(ValueError):
            validate_source_lesson(bad)
        bad = copy.deepcopy(EXAMPLE)
        bad["question_design"][1]["why_good"] = ""
        with self.assertRaises(ValueError):
            validate_source_lesson(bad)

    def test_prompt_has_no_summary_field_and_has_guides(self):
        self.assertNotIn("article_summary", processor.STATIC_CONTENT_SYSTEM_PROMPT)
        for key in ("what_happened", "why_it_matters", "question_design", "왜 눈여겨볼까 지침", "좋은 질문 지침"):
            self.assertIn(key, processor.STATIC_CONTENT_SYSTEM_PROMPT)

    def test_card_has_new_title_and_what_happened(self):
        item = {"title": "언론사 제목 그대로", "url": PRESS_URL, "source": "ScienceDaily-생물",
                "published_date": "2026-11-05", "bio_field": "생태학·환경과학"}
        card = sf.card_record(item, None, "뿌리 없음")
        self.assertNotEqual(card["title"], item["title"])
        self.assertTrue(card["what_happened"])
        self.assertNotIn(item["title"], card["what_happened"], "카드에 언론 제목을 옮기면 안 됩니다")
        card = sf.card_record(item, None, "뿌리 없음", "새 제목", fact="새로 쓴 사실 한 문장.")
        self.assertTrue(card["what_happened"].startswith("새로 쓴 사실 한 문장."))
        self.assertEqual(card["kind"], sf.KIND_CARD)
        self.assertNotIn("inquiry_questions", card)


class Selection(unittest.TestCase):
    def cand(self, i, field, score=7, coverage=1):
        return {"url": f"u{i}", "title": f"t{i}", "bio_field": field, "relevance_score": score, "coverage": coverage}

    def test_base_five_distinct_fields_then_must_catch_up_to_eight(self):
        fields = ["암·종양학", "신경과학", "감염병·백신", "RNA치료제", "신약개발·제약", "신경과학"]
        cands = [self.cand(i, f) for i, f in enumerate(fields)]
        cands += [self.cand(10 + i, "암·종양학", score=9) for i in range(5)]  # 중요도 높은 같은 분야 5편
        picks = sf.select_daily(cands, {})
        self.assertEqual(len(picks), 8)
        base = [p for p in picks if p["selected_because"] != "꼭 잡을 소식"]
        self.assertEqual(len(base), 5)
        self.assertEqual(len({p["bio_field"] for p in base}), 5, "기본 5편은 분야가 겹치지 않아야 합니다")
        self.assertTrue(all(p.get("must_catch") for p in picks if p["selected_because"] == "꼭 잡을 소식"))

    def test_no_must_catch_means_five(self):
        cands = [self.cand(i, f) for i, f in enumerate(["암·종양학", "신경과학", "감염병·백신", "RNA치료제", "신약개발·제약", "영양학·대사", "신경과학"])]
        self.assertEqual(len(sf.select_daily(cands, {})), 5)

    def test_coverage_counts_other_sources(self):
        es = [{"url": "a", "source": "A", "title": "CRISPR therapy cures sickle cell disease in trial"},
              {"url": "b", "source": "B", "title": "CRISPR therapy cures sickle cell disease, trial shows"},
              {"url": "c", "source": "C", "title": "Bird song learning in finches"}]
        c = sf.coverage_counts(es)
        self.assertEqual(c["a"], 2)
        self.assertEqual(c["c"], 1)


if __name__ == "__main__":
    unittest.main()
