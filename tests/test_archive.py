"""아카이브 변환 검사 — 새 칸 이름을 옛 화면이 찾는 이름으로 옮기는 자리.

사이트(ribosome-paper)는 아직 옛 칸 이름으로 화면을 그린다.
여기서 한 칸이라도 빠지면 그 꼭지가 "자료를 준비 중입니다"로 비어 보인다.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('build_archive', ROOT / 'tools/build_archive.py')
ba = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ba)


def article(**extra):
    base = {
        'id': '2026-06-01-1', 'date': '2026-06-01', 'title': '제목', 'kind': '풀이 글',
        'bio_field': '후성유전학', 'what_happened': '무슨 일이 있었나.',
        'why_it_matters': '왜 눈여겨볼까.', 'science_story': '과학 이야기.',
        'related_study_topics': '함께 공부할 것.', 'teacher_note': '교사용.',
        'attribution': {'journal_or_publisher': 'Nature', 'url': 'https://doi.org/x'},
        'fact_check': {'verified_claims': ['가'], 'uncertain_claims': ['나'],
                       'requires_verification': '다'},
        'ethical_issues': {'main_issue': '쟁점', 'perspectives': [], 'related_principles': '',
                           'discussion_question': ''},
        'career_exploration': {'related_jobs': [{'job': '직업', 'description': '설명',
                                                 'works_with': '함께'}],
                               'university_departments': '학과', 'teamwork': '협업'},
        'student_checklist': {'key_points': ['핵심'], 'common_misconceptions': ['헷갈림'],
                              'self_check': '스스로 확인'},
        'industry_map': {'ecosystem': '생태', 'organizations': ['가기관', '나기관'],
                         'money_and_scale': '규모'},
        'achievement_standards': {
            'primary_subject': '생물의 유전 > 유전자와 유전물질 / 생명과학 > 생명의 연속성',
            'standards': ['성취기준 하나'],
            'cross_subject': [{'subject': '수학', 'course': '확률과 통계', 'connection': '확률'},
                              {'subject': '도덕', 'course': '없는과목이름', 'connection': '윤리'}]},
    }
    base.update(extra)
    return base


class FeedItemTest(unittest.TestCase):
    def test_old_screen_fields_are_filled_from_new_fields(self):
        item = ba.to_feed_item(article())
        self.assertEqual(item['seq'], 1)
        self.assertEqual(item['source'], 'Nature')
        self.assertEqual(item['url'], 'https://doi.org/x')
        # 목록 카드 미리보기: 언론 기사 요약이 아니라 원자료에서 쓴 '무슨 소식인가'
        self.assertEqual(item['summary'], '무슨 일이 있었나.')
        self.assertEqual(item['historical_story'], '과학 이야기.')
        self.assertEqual(item['fact_check'], {'verified': ['가'], 'uncertain': ['나'],
                                              'requires_verification': '다'})
        self.assertEqual(item['ethics']['main_issue'], '쟁점')
        self.assertEqual(item['career']['jobs'], [{'job': '직업', 'description': '설명'}])
        self.assertEqual(item['career']['departments'], '학과')
        self.assertEqual(item['career']['researcher_story'], '협업')
        self.assertEqual(item['checklist'], {'key_points': ['핵심'],
                                             'misconceptions': ['헷갈림'],
                                             'self_check': '스스로 확인'})
        self.assertEqual(item['industry'], {'overview': '생태', 'companies': '가기관, 나기관',
                                            'market_insight': '규모'})
        self.assertEqual(item['bio_field_group'], '유전자·세포 기술')

    def test_new_fields_are_kept_as_they_are(self):
        item = ba.to_feed_item(article())
        for key in ('kind', 'what_happened', 'why_it_matters', 'attribution',
                    'achievement_standards', 'student_checklist', 'career_exploration'):
            self.assertIn(key, item, key)

    def test_curriculum_uses_only_real_2022_course_names(self):
        rows = ba.curriculum_2022(article()['achievement_standards'])
        self.assertEqual([r['subject'] for r in rows], ['생물의 유전', '생명과학'])
        self.assertEqual([r['track'] for r in rows], ['진로선택', '일반선택'])
        self.assertEqual(rows[0]['area'], '유전자와 유전물질')
        # 내용요소는 끼워 맞추지 않고 비워 둔다
        self.assertEqual(rows[0]['element'], '')

    def test_unknown_course_name_is_dropped_not_guessed(self):
        courses, subjects = ba.cross(article()['achievement_standards'])
        self.assertEqual(courses, ['확률과 통계'])
        self.assertEqual([s['subject'] for s in subjects], ['수학', '도덕'])

    def test_subject_without_area_still_connects(self):
        rows = ba.curriculum_2022({'primary_subject': '기후변화와 환경생태'})
        self.assertEqual(rows, [{'subject': '기후변화와 환경생태', 'track': '융합선택',
                                 'area': '', 'element': ''}])

    def test_missing_pieces_do_not_crash(self):
        item = ba.to_feed_item({'id': '2026-06-01-9', 'date': '2026-06-01', 'title': '제목',
                                'bio_field': '없는분야'})
        self.assertEqual(item['summary'], None)
        self.assertEqual(item['source'], '')
        self.assertEqual(item['curriculum_2022'], [])
        self.assertEqual(item['bio_field_group'], '아직 갈래 없음')


if __name__ == '__main__':
    unittest.main()
