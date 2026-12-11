import argparse
from collections import Counter
from contextlib import contextmanager, redirect_stdout
from datetime import datetime, timezone, timedelta
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from curation import BIO_FIELDS, interleave_sources, load_archive_counts, next_candidate, parse_assessment
from test_recovery import function_namespace

EVOLUTION = '진화·고생물학'
CANCER = '암·종양학'


def candidate(url, field=CANCER, score=10):
    return {'url': url, 'title': url, 'source': 'news', 'lang': 'ko',
            'bio_field': field, 'relevance_score': score}


@contextmanager
def temporary_working_directory():
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        os.chdir(directory)
        try:
            yield Path(directory)
        finally:
            os.chdir(previous)


class CurationTests(unittest.TestCase):
    def run_pipeline(self, articles, generate, dry_run=False, existing=False, assessment=None, limit=5):
        """새 흐름(2026-12-10): 고르기 → 뿌리 찾기(locate) → 생성 또는 소식 카드(process_item)."""
        import source_first as sf
        saved, published, attempts = [], [], []
        counts = Counter({field: 20 for field in BIO_FIELDS})
        counts[EVOLUTION] = 2
        def process(item, located):
            attempts.append(item['url'])
            content = generate(item)
            if content and content.get('bio_field'):
                return dict(content, kind=sf.KIND_EXPLAINED, title='새 제목')
            return {'kind': sf.KIND_CARD, 'title': '카드', 'bio_field': item['bio_field']}
        namespace = function_namespace('main.py', {'main'}, {
            'parse_args': lambda: SimpleNamespace(date=None, limit=limit, dry_run=dry_run),
            'timezone': timezone, 'timedelta': timedelta, 'datetime': datetime,
            'Path': Path, 'json': json, 'BIO_FIELDS': BIO_FIELDS, 'sf': sf,
            'load_archive_counts': lambda **kwargs: counts.copy(),
            'collect_articles': lambda **kwargs: ([dict(a) for a in articles], {'old'}),
            'is_curriculum_relevant': assessment or (lambda a: (True, a['relevance_score'], '교과·탐구 적격', a['bio_field'])),
            'locate': lambda item: {'root': None, 'kind': sf.KIND_EXPLAINED, 'kind_reason': '', 'pointers': {'how': 'test'}},
            'process_item': process,
            'save_seen_articles': saved.append, 'time': SimpleNamespace(sleep=lambda n: None),
        })
        with temporary_working_directory() as directory, redirect_stdout(io.StringIO()):
            if existing:
                day = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
                (directory / 'docs' / 'source_first').mkdir(parents=True)
                (directory / 'docs' / 'source_first' / (day + '.json')).write_text('preserve')
            namespace['main']()
            for path in directory.glob('docs/source_first/*.json'):
                if existing:
                    self.assertEqual(path.read_text(), 'preserve')  # 있던 날짜 파일은 덮어쓰지 않는다
                else:
                    published += json.loads(path.read_text())
            reports = [json.loads(path.read_text()) for path in directory.glob('private_reports/selection/*.json')]
            return saved, published, attempts, reports

    def test_underserved_field_precedes_high_score_common_field(self):
        articles = [candidate('cancer'), candidate('evolution', EVOLUTION, 6)]
        self.assertEqual(next_candidate(articles, Counter(dict.fromkeys(BIO_FIELDS, 50) | {CANCER: 100, EVOLUTION: 26}))['url'], 'evolution')
        self.assertEqual(next_candidate(articles[:1], Counter({CANCER: 100, EVOLUTION: 0}))['url'], 'cancer')

    def test_quality_gate_cannot_be_bypassed_by_rare_field(self):
        good = {'relevant': True, 'curation_suitable': True, 'score': 6, 'reason': '자연선택 개념과 근거 비교', 'bio_field': EVOLUTION}
        self.assertTrue(parse_assessment(good, 6)[0])
        for change in ({'score': 5}, {'relevant': False}, {'curation_suitable': False}):
            self.assertFalse(parse_assessment(good | change, 6)[0])
        for change in ({'bio_field': '알 수 없음'}, {'score': True}, {'score': 11}, {'curation_suitable': 'true'}, {'reason': ''}):
            with self.assertRaises(ValueError):
                parse_assessment(good | change, 6)

    def test_relevance_breaks_ties_and_same_field_can_fill_day(self):
        candidates = [candidate(str(i), score=6+i) for i in range(5)]
        counts = Counter({CANCER: 0})
        order = []
        while candidates:
            chosen = next_candidate(candidates, counts)
            order.append(chosen['url'])
            candidates.remove(chosen)
            counts[chosen['bio_field']] += 1
        self.assertEqual(order, ['4', '3', '2', '1', '0'])

    def test_source_round_robin_and_deduplication(self):
        rows = [candidate(str(i)) for i in range(100)]
        rows += [candidate('rare', EVOLUTION) | {'source': 'late-feed'}]
        selected = interleave_sources(rows, 80)
        self.assertEqual(selected[1]['url'], 'rare')
        self.assertEqual(len(selected), 80)
        self.assertEqual(len(interleave_sources(rows + rows, 200)), 101)
        self.assertEqual(interleave_sources(rows, 0), [])

    def test_archive_daily_files_only_dedup_and_backfill_cutoff(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            row = {'id': 'a', 'url': 'same', 'summary': '본문', 'bio_field': CANCER, 'bio_field_norm': EVOLUTION}
            (root / '2026-10-01.json').write_text(json.dumps([row, row]))
            (root / '2026-10-02.json').write_text(json.dumps([row | {'url': 'new'}]))
            (root / 'articles.json').write_text(json.dumps([row] * 100))
            self.assertEqual(load_archive_counts(root)[EVOLUTION], 2)
            self.assertEqual(load_archive_counts(root, '2026-10-02')[EVOLUTION], 1)
            (root / '2026-10-03.json').write_text('broken')
            with self.assertRaises(json.JSONDecodeError):
                load_archive_counts(root)

    def test_failed_generation_is_dropped_not_published(self):
        """뿌리가 없어 글이 안 되면 소식 카드로 내보내지 않고 버린다 (Founder 결정 2026-12-11)."""
        articles = [candidate('bad', EVOLUTION, 7)] + [candidate(str(i), f, 7) for i, f in enumerate(BIO_FIELDS[:6])]
        saved, published, attempts, reports = self.run_pipeline(articles, lambda a: {} if a['url'] == 'bad' else {'bio_field': a['bio_field']})
        self.assertIn('bad', attempts)
        self.assertNotIn('소식 카드', [p['kind'] for p in published])
        self.assertEqual([p for p in published if p['bio_field'] == EVOLUTION], [])
        self.assertEqual(len(published), 4)                       # 5편 고르고 1편은 버려짐
        self.assertEqual(reports[0]['counts_after'][EVOLUTION], 2)  # 버린 글은 분야 누적에 세지 않는다
        self.assertEqual([d['press_title'] for d in reports[0]['dropped_no_root']],
                         [a['title'] for a in articles if a['url'] == 'bad'])
        self.assertIn('bad', saved[0])                            # 다시 보지 않게 기록은 남긴다

    def test_base_five_and_must_catch_up_to_eight(self):
        articles = [candidate('e'+str(i), EVOLUTION, 7) for i in range(8)] + [candidate('c'+str(i), CANCER, 10) for i in range(8)]
        _, published, attempts, reports = self.run_pipeline(articles, lambda a: {'bio_field': a['bio_field']})
        self.assertEqual(len(published), 8)
        self.assertEqual(reports[0]['published_count'], 8)
        must = [d for d in reports[0]['selected'] if d['selected_because'] == '꼭 잡을 소식']
        self.assertTrue(must and all(d['must_catch'] for d in must))

    def test_actual_generated_field_updates_counts(self):
        _, _, _, reports = self.run_pipeline([candidate('a', EVOLUTION)], lambda a: {'bio_field': CANCER})
        self.assertEqual(reports[0]['counts_after'][EVOLUTION], 2)
        self.assertEqual(reports[0]['counts_after'][CANCER], 21)

    def test_dry_run_and_existing_date_do_not_write_or_overwrite(self):
        for options in ({'dry_run': True}, {'existing': True}):
            saved, published, attempts, reports = self.run_pipeline([candidate('a')], lambda a: {'bio_field': CANCER}, **options)
            self.assertEqual((saved, published, reports), ([], [], []))
            if options.get('existing'):
                self.assertEqual(attempts, [])

    def test_filter_errors_remain_retryable_rejections_marked_seen(self):
        assessment = lambda a: (False, 0, '' if a['url'] == 'error' else '교육 소재 없음', '')
        saved, published, attempts, _ = self.run_pipeline([candidate('error'), candidate('rejected')], lambda a: {}, assessment=assessment)
        self.assertEqual(saved, [{'old', 'rejected'}])
        self.assertEqual(attempts, [])

    def test_invalid_limits_rejected(self):
        import source_first as sf
        namespace = function_namespace('main.py', {'parse_args'}, {'argparse': argparse, 'MAX_ARTICLES_TO_PROCESS': 5, 'sf': sf})
        for limit in ('0', '-1', '6'):
            with patch('sys.argv', ['main.py', '--limit', limit]), redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                namespace['parse_args']()


class FieldGroupTest(unittest.TestCase):
    """분야를 늘리거나 큰 갈래를 바꿀 때 한쪽만 고치고 넘어가지 못하게 막는다."""

    def test_every_field_belongs_to_exactly_one_group(self):
        from curation import BIO_FIELDS, FIELD_GROUPS
        listed = [f for fields in FIELD_GROUPS.values() for f in fields]
        self.assertEqual(sorted(listed), sorted(set(listed)), '한 분야가 두 갈래에 들어 있습니다')
        self.assertEqual(set(listed), set(BIO_FIELDS),
                         f'갈래 표에 없는 분야: {set(BIO_FIELDS) - set(listed)} / '
                         f'분야 목록에 없는 이름: {set(listed) - set(BIO_FIELDS)}')

    def test_no_group_is_too_small_to_make_a_report(self):
        """큰 갈래는 레포트 한 편 거리가 되게 분야를 둘 이상 품는다."""
        from curation import FIELD_GROUPS
        thin = {g: fs for g, fs in FIELD_GROUPS.items() if len(fs) < 2}
        self.assertEqual(thin, {}, f'분야가 하나뿐인 갈래: {thin}')

    def test_group_of_does_not_crash_on_unknown_field(self):
        from curation import NO_GROUP, group_of
        self.assertEqual(group_of('없는 분야'), NO_GROUP)


if __name__ == '__main__':
    unittest.main()
