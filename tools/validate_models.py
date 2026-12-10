"""Small opt-in API comparison. Never publishes lessons or changes seen URLs."""
import json
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import processor
import source_first as sf

samples = [
    ('진화', '진화·고생물학', '섬 조류의 부리 모양 변화와 자연선택', '교육 검증용 가상 기사: 서로 다른 먹이 환경에서 부리 형태별 생존과 번식 비율을 관찰했다. 학생은 유전적 변이와 자연선택 개념으로 자료를 비교하고 인과 해석의 한계를 탐구할 수 있다.'),
    ('생태', '생태학·환경과학', '습지 복원이 생물다양성에 미치는 영향', '교육 검증용 가상 기사: 복원한 습지와 비교 지역에서 종수와 개체수를 측정했다. 생태계 상호작용과 생물다양성 개념을 연결하고 표본 크기와 교란 변수를 분석할 수 있다.'),
    ('암', '암·종양학', '암세포의 세포주기 조절 연구', '교육 검증용 가상 기사: 암세포의 세포주기 조절 단백질 변화와 분열 빈도를 배양 세포에서 비교했다. 학생은 체세포 분열과 세포주기 조절 개념을 적용하고 배양 세포 결과를 사람에게 적용할 때의 한계를 탐구할 수 있다.'),
    ('신경', '신경과학', '뉴런의 시냅스 전달과 학습 연구', '교육 검증용 가상 기사: 뉴런 사이 시냅스 전달 변화와 학습 과제 수행의 관계를 관찰했다. 신경계 정보 전달과 학습을 연결하고 상관관계와 인과관계를 구분할 수 있다.'),
]
for label, expected, title, summary in samples:
    result = processor.is_curriculum_relevant({'title':title,'source':'비게시 검증용 합성 사례','summary':summary})
    print(json.dumps({'filter_case':label,'eligible':result[0],'score':result[1],'field':result[3],'reason':result[2]},ensure_ascii=False),flush=True)
    if not result[0] or result[3] != expected:
        raise RuntimeError('선별용 모델의 분야 분류 검토가 필요합니다')

for lesson_id in ['20# 2026-12-10: 원자료 중심 양식으로 쓰기 모델 확인 (복지부 보도자료, 공공누리 제1유형 텍스트)
root = {'url': 'https://www.korea.kr/briefing/pressReleaseView.do?newsId=156785324', 'rights_status': 'verified',
        'title': '배아 또는 태아 대상유전자검사 가능 유전질환 7개 추가 선정', 'publisher': '대한민국 정책브리핑',
        'license': '공공누리 제1유형(출처표시) — 텍스트 한정',
        'text': (ROOT/'tests'/'fixtures'/'mohw_156785324.txt').read_text(encoding='utf-8')}
item = {'title': root['title'], 'url': root['url'], 'source': '정책브리핑', 'published_date': '2026-10-15'}
start = time.monotonic()
content = processor.generate_source_first_content(item, root, sf.KIND_EXPLAINED)
if not content.get('title'):
    raise RuntimeError('쓰기 모델 생성 실패: ' + content.get('_error', ''))
print(json.dumps({'model': processor.MODEL_CONTENT, 'effort': processor.MODEL_EFFORT, 'seconds': round(time.monotonic()-start, 1),
    'usage': content.get('usage'), 'title': content['title'], 'what_happened': content['what_happened'],
    'why_it_matters': content['why_it_matters'], 'questions': content['inquiry_questions'],
    'overlap': content['overlap']}, ensure_ascii=False), flush=True)
print('PASS: 고르기 모델 4개 분야 선별, 쓰기 모델 새 양식 생성·검사 통과', flush=True)
