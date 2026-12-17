"""
Claude API를 사용한 기사 필터링 및 교육 콘텐츠 생성 모듈
"""
import json
import re
from tagging import attach_tags
from content_validation import has_article_body, validate_source_lesson, response_text
from source_first import (KIND_EXPLAINED, KIND_TOPIC, GRADE_A, grade_of, attribution,
                          lesson_texts, overlap_report)
from curation import BIO_FIELDS, parse_assessment
from datetime import datetime
from zoneinfo import ZoneInfo
import anthropic
from json_repair import repair_json
from config import ANTHROPIC_API_KEY, MODEL_FILTER, MODEL_CONTENT, MODEL_EFFORT, RELEVANCE_THRESHOLD

# 노력 단계는 output_config.effort (claude-api 문서: Opus 5.5 기본 medium, Sonnet 5.5 기본 high → 명시)
EFFORT_BODY = {"output_config": {"effort": MODEL_EFFORT}}
from curriculum_standards import CURRICULUM_CONTEXT

# 글쓰기 모델이 거절하면 서버가 같은 요청을 다른 모델로 이어서 처리한다 (2026-12-17). 쓴 모델은 usage.model 에 남는다.
FALLBACK_HEADERS = {"anthropic-beta": "server-side-fallback-2026-07-01"}
CONTENT_BODY = {**EFFORT_BODY, "fallbacks": "default"}

# 키가 없으면 None: 고르기·뿌리 찾기·소식 카드는 키 없이도 돈다.
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else None

def stream_message(**kw):
    """긴 글은 나눠 받는다(한 번에 받으면 오래 걸려 끊길 수 있다). 다 받은 뒤의 응답만 돌려준다."""
    with client.beta.messages.stream(**kw) as stream:
        return stream.get_final_message()


# generate_educational_content()의 고정 지침(역할·원칙·교육과정·JSON 스키마)을
# system 블록으로 분리해 프롬프트 캐싱이 적용되도록 한다. 기사마다 바뀌는 내용
# (lang_note, 날짜 판단 기준, 기사 정보)은 전혀 섞여 있지 않으므로 호출마다
# 동일한 캐시 적중을 기대할 수 있다.
JSON_SCHEMA_BLOCK = """{
  "title": "새로 지은 제목. 무엇에 관한 소식인지(생물·현상·기술·결과)가 드러나게 40자 이내. 언론사 제목이나 원자료 제목을 옮기거나 번역하지 말 것. 과장·낚시 말투 금지",

  "what_happened": "무슨 소식인가: 원자료에 있는 사실만 내 말로 2~3문장, 220자 이내. 누가(기관·연구팀) 무엇을 했고 무엇이 나왔는지. 원자료 문장을 이어 붙이지 말 것. 이 칸과 title만 보고도 학생이 관심 여부를 정할 수 있어야 함",

  "why_it_matters": "왜 눈여겨볼까: 아래 [왜 눈여겨볼까 지침]을 따라 1~2문장, 120자 이내",

  "science_story": "과학 이야기: 이 소식의 개념이 어디서 왔는지 들려주는 배경 이야기. [과학 이야기 지침]을 따라 2~3문단",

  "bio_field": "다음 중 가장 적합한 분야 하나만 선택 (정확히 이 중 하나로): 암·종양학 / 신약개발·제약 / 유전자편집·유전자치료 / 재생의학·줄기세포 / 면역학·면역치료 / 신경과학 / 감염병·백신 / 생태학·환경과학 / 합성생물학·AI생물정보학 / RNA치료제 / 내분비·대사질환 / 영양학·대사 / 진화·고생물학 / 의료정책·규제 / 세포생물학·이미징 / 심혈관·순환계 / 유전자 발현·전사조절 / 발생생물학 / 유전체학 / 해부·형태학 / 미생물학·장내미생물 / 후성유전학 / 생물모방·바이오소재 / 동물행동 / 정신의학·역학 / 구조생물학",

  "fact_check": {
    "verified_claims": [
      "원자료에서 확인되는 사실 1 (근거: 원자료의 어느 부분 — 예: 보도자료 본문 둘째 문단 / 논문 초록 결과 부분)",
      "원자료에서 확인되는 사실 2 (근거: …)"
    ],
    "uncertain_claims": [
      "아직 연구 중이거나 원자료가 단정하지 않은 내용 (왜 불확실한지)"
    ],
    "requires_verification": "학생이 원자료를 직접 열어 확인해 볼 점 (없으면 '없음')"
  },

  "ethical_issues": {
    "main_issue": "이 소식이 제기하는 핵심 윤리 쟁점을 한 문장으로 (뚜렷한 쟁점이 없으면 과학적 판단의 쟁점)",
    "perspectives": [
      {"stance": "한 입장", "reasoning": "근거와 논리"},
      {"stance": "다른 입장", "reasoning": "근거와 논리"}
    ],
    "related_principles": "관련된 생명윤리 원칙 또는 국내외 규범 (원자료에 없는 법 조항을 원자료 내용처럼 쓰지 말 것)",
    "discussion_question": "정답 없는 열린 질문 1개"
  },

  "achievement_standards": {
    "primary_subject": "2022 개정 과목명 > 영역명. 여러 개면 ' / '로 구분",
    "standards": ["관련 성취기준 또는 핵심 학습 내용 1", "관련 성취기준 또는 핵심 학습 내용 2"],
    "cross_subject": [
      {"subject": "타교과명", "course": "2022 개정 과목명", "connection": "이 소식과 그 과목의 구체적 연결점"}
    ]
  },

  "key_concepts": [
    {"term": "개념어", "definition": "고등학생이 이해할 수 있는 간결한 정의"}
  ],

  "inquiry_questions": [
    "물음표로 끝나는 질문 3~5개. [좋은 질문 지침]을 따른다"
  ],

  "question_design": [
    {
      "q_index": 0,
      "why_good": "이 질문이 왜 좋은 질문인지 학생에게 말하듯 한 문장. 어떤 생각의 움직임(변인 나누기·비교 기준 세우기·규모 바꾸기·반례 찾기·원자료의 한계 묻기·다른 맥락에 옮기기)을 하게 하는지 밝힌다",
      "weak_version": "같은 소재로 흔히 나오는 덜 좋은 질문 한 줄 (예: '~에 대해 조사해 보자')"
    }
  ],

  "inquiry_answers": [
    {
      "q_index": 0,
      "approach": "질문을 어떻게 파고들지, 고등학생이 실제로 밟을 수 있는 순서로 3~5문장. 정답이 아니라 접근 경로",
      "needs": "필요한 자료·도구·사전 지식 한 문장. 대학 장비가 필요하면 학교 수준 대안",
      "extend": "한 걸음 더 나가려면 무엇을 해볼 수 있는지 한 문장"
    }
  ],

  "career_exploration": {
    "related_jobs": [
      {"job": "직업명", "description": "이 소식에서 이 사람이 맡는 실제 일 한 문장",
       "works_with": "이 일이 누구의 일과 맞닿는지 한 줄 (예: '의사가 낸 검사 지시를 받아 결과를 돌려준다')"}
    ],
    "teamwork": "이 연구 한 편이 세상에 나오기까지 서로 다른 일을 하는 사람들이 어떻게 맞물렸는지 2~3문장. [진로 지침] 참고",
    "university_departments": "관련 학과 4~6개와 연결 이유. 4년제 의예·생명 계열만 늘어놓지 말고 보건계열·공학·통계·인문사회까지 섞는다"
  },

  "industry_map": {
    "who_made_it": "이 연구·제품을 누가 했나 — 기관·회사 이름과 각자 맡은 몫 한두 문장",
    "ecosystem": "이것이 세상에 나오려면 어떤 조직들이 맞물려야 하나 2~3문장. 개발사·위탁생산·검사기관·규제기관·병원처럼 이름난 자리를 짚는다",
    "money_and_scale": "돈과 규모 — 근거가 손에 있는 숫자만. 없으면 어디서 확인하는지 알려 준다",
    "national_programs": "관련된 국책 사업·공공 지원이 자료에 있으면 이름과 하는 일 한 줄. 없으면 빈 글",
    "organizations": ["이 글에 나온 기관·회사 이름 2~6개. 학생 지도에서 되풀이 만나게 하려고 따로 모은다"]
  },

  "related_study_topics": "함께 공부하면 좋은 교과서 단원, 관련 실험, 추천 개념 (1~2문단)",

  "student_record_tip": {
    "angle": "학생부 세특 활용 각도 (소식을 읽은 수준을 넘어 직접 탐구한 형태로)",
    "deepening_ideas": ["심화 탐구 아이디어 1", "심화 탐구 아이디어 2"],
    "sample_reflection": "세특 예시 문장 2개 (하지 않은 것을 한 것처럼 쓰지 않도록 주의)"
  },

  "teacher_note": "이 내용으로 발표를 준비한다면: 꼭 설명해 줘야 할 것 + 주의할 것(흔히 잘못 아는 것). [발표 준비 지침]을 따라 2~3문장",

  "student_checklist": {
    "key_points": ["꼭 알아야 할 점 1", "꼭 알아야 할 점 2", "꼭 알아야 할 점 3"],
    "common_misconceptions": ["오개념 → 올바른 이해"],
    "self_check": "스스로 확인할 질문 1개"
  },

  "concept_tags": ["학생의 개념 지도에서 글과 글을 잇는 꼬리표 4~8개. [꼬리표 지침]을 따른다"]
}"""

SCIENCE_STORY_GUIDE = """[과학 이야기 지침] — 학생이 "그런 일이 있었구나" 하고 빠져들게 하는 배경 이야기다. 한 문단 3~4문장으로 2~3문단.
- 이 소식에 나오는 개념이 **어디서 왔는지**를 이야기로 들려준다. 사람들이 무엇을 몰랐고, 무엇을 보고 생각을 바꿨는지.
- 쓸 거리: 교과서나 널리 알려진 과학사(처음 알아낸 사람, 뒤집힌 생각, 이름이 붙은 사연, 뜻밖의 발견), 학생이 이미 아는 것과 이어 주는 다리.
- **지어내지 않는다.** 인물·연도·수치가 확실하지 않으면 이름과 연도를 빼고 흐름만 쓴다('1859년 게로드가' 대신 '19세기 중반에 와서야'). 틀린 이름 하나가 글 전체를 망친다.
- 이 소식의 결과를 미리 단정하거나 부풀리는 데 쓰지 않는다. 마지막 문단에서 **이번 연구가 그 흐름의 어디쯤인지** 한 문장으로 잇는다.
- 원자료의 문장을 옮기지 않는다. 이것은 원자료 밖의 배경 지식이다.
- 어려운 말은 그 자리에서 풀어 쓴다. 고등학생이 소리 내어 읽을 수 있는 문장으로."""


PRESENT_GUIDE = """[발표 준비 지침] — `teacher_note` 칸은 **발표를 준비하는 학생에게 하는 말**이다. 교사에게 하는 말로 쓰지 않는다.
"수업에서 활용하면 좋다", "짚어 주세요" 같은 말투는 쓰지 않는다. 학생이 이 소식으로 수업 발표나 탐구 보고를 준비한다고 보고, 두 가지를 알려 준다.
- **꼭 설명해 줘야 할 것**: 이것을 모르면 듣는 사람이 따라오지 못하는 대목 하나. 어떤 순서로 짚으면 되는지까지.
- **주의할 것**: 발표에서 틀리기 쉬운 대목. 흔한 오개념 하나는 꼭 넣는다(예: '통계적으로 의미 있다'를 '효과가 크다'로 말해 버리는 것).
"네가", "말할 때"처럼 학생을 마주 보고 쓴다. 2~3문장."""


INDUSTRY_GUIDE = """[기업 생태계 지침] — "생물학과 나와서 뭐 하냐"는 말을 듣는 학생에게, **어떤 조직이 있고 거기서 무슨 일이 벌어지는지** 보여 주는 칸이다.
바이오는 혼자 시작하는 일이 드물다. 조직에 들어가 배우며 크는 분야라, 학생이 '들어가 볼 곳'을 그릴 수 있어야 한다.
- `who_made_it`: 이 연구를 **누가** 했는지. 논문의 소속·연구비 출처, 보도자료에 적힌 주관기관에서 가져온다. 손에 있는 자료에 없으면 "자료에 적혀 있지 않다"고 쓴다.
- `ecosystem`: 이것 하나가 세상에 나오려면 맞물려야 하는 자리들. 약이라면 **발견 → 위탁생산 → 임상시험 운영 → 규제 심사 → 병원 도입**처럼 길을 보인다. 자리마다 사람이 있다는 것이 드러나야 한다.
- `money_and_scale`: **근거가 손에 있는 숫자만 쓴다.** 연구비 출처, 보도자료에 적힌 예산, 임상 단계와 환자 수 같은 것. 손에 없으면 지어내지 말고 "시장 규모는 ○○에서 확인할 수 있다"처럼 **어디를 보면 되는지** 알려 준다. 임상 3상에 환자 2천 명이라는 사실만으로도 규모는 느껴진다.
- `national_programs`: 국가신약개발사업처럼 공공이 돈을 대는 사업이 자료에 나오면 이름과 하는 일을 한 줄. 자료에 없으면 빈 글로 둔다.
- **회사 이름을 지어내지 않는다.** 확실하지 않으면 회사 이름 없이 "국내 위탁생산 기업" 같은 자리 이름으로 쓴다. 틀린 회사 이름 하나가 글 전체를 버린다.
- **회사 이름을 처음 보는 학생을 기준으로 쓴다.** 이름만 던지지 말고 "무엇을 하는 곳인지" 한 조각을 꼭 붙인다
  (예: "항체에 약물을 붙이는 기술을 가진 국내 기업"). 이름을 아는 학생은 이미 알고, 모르는 학생은 여기서 처음 만난다.
  그 한 조각이 "나도 저기서 일할 수 있겠구나"로 이어진다.
- `organizations`에는 글에 나온 기관·회사 이름만 적는다(2~6개). 학생이 여러 글에서 같은 이름을 다시 만나면 지도에서 한 점으로 모인다.
- 부추기지 않는다. "유망하다", "지금 들어가면 된다" 같은 말은 쓰지 않는다. 있는 것을 보이면 학생이 알아서 꿈꾼다."""


TAG_GUIDE = """[꼬리표 지침] — 화면에 보이지 않는 칸이다. 학생이 '좋아요'를 누른 글들을 개념으로 잇는 데 쓴다.
- 이 글이 다루는 개념을 4~8개 적는다. 서로 다른 글이 같은 개념을 다루면 **글자가 똑같아야** 한 점으로 모인다.
- 표기 규칙: 띄어쓰기·가운뎃점·쉼표·괄호 없이 붙여 쓴다(자가면역질환, 무작위대조시험). 영문 약어는 원래 대소문자 그대로(mRNA, CRISPR).
  풀어 쓴 말과 영문을 함께 적지 않는다('크리스퍼(CRISPR)' ✕ → '크리스퍼' 또는 'CRISPR' 하나만).
- **넓은 개념 1~2개를 꼭 섞는다**: 그 글에만 있는 좁은 말만 적으면 다른 글과 만나지 못해 학생 지도에 점이 흩어진다.
  좁은 것(아바타셉트, Cas12a2)과 넓은 것(면역, 유전자발현, 단백질구조, 임상시험)을 함께 적는다.
- 교과서에 나오는 가장 흔한 말을 고른다. 그 글에만 있는 새 말(연구팀이 붙인 이름, 물질 코드)은 한두 개까지만.
- 이 소식에만 해당하는 사건(예: '2026년홍역유행')이 아니라, 다른 글과 다시 만날 수 있는 개념을 적는다.
- `key_concepts`와 겹쳐도 좋다. 다만 꼬리표는 설명 없이 말만 적는다."""


WHY_IT_MATTERS_GUIDE = """[왜 눈여겨볼까 지침]
- 1~2문장, 120자 이내. 학생에게 말하듯 쓴다.
- 다음 셋 가운데 하나 이상을 담는다.
  ① 교과서의 어떤 개념이 실제로 어떻게 쓰이거나 흔들리는지 (예: "교과서의 '항원-항체 특이성'이 치료 설계의 출발점이 된다")
  ② 이 소식이 바꾸는 '이전의 상식'이나 기존 방법의 한계
  ③ 학생이 품을 만한 첫 질문의 씨앗 (질문 자체가 아니라 궁금증의 방향)
- 쓰지 않는 것: '혁신적', '획기적', '놀라운' 같은 꾸밈말 / 진로·입시 홍보 문장 / 원자료에 없는 수치 / 미래를 단정하는 말."""

QUESTION_GUIDE = """[좋은 질문 지침] — 리보솜 페이퍼의 가장 큰 목적은 '좋은 질문이란 무엇인지' 학생에게 스며들게 하는 것이다.
- 좋은 질문은 ① 학생이 실제로 답을 찾아 나설 수 있고 ② 무엇을 비교·측정·확인하면 되는지가 질문 안에 보이며 ③ 답이 하나로 정해져 있지 않거나, 정해져 있어도 그 까닭을 따지게 만든다.
- 질문마다 서로 다른 생각의 움직임을 쓴다: 변인 나누기, 비교 기준 세우기, 규모나 대상 바꾸기, 반례 찾기, 원자료의 한계 묻기, 다른 맥락으로 옮기기.
- 쓰지 않는 꼴: '~에 대해 조사해 보자', '~을 알아보자', '~의 장단점은?'처럼 무엇을 할지 보이지 않는 나열형, 예/아니오로 끝나는 질문, 원자료를 다시 읽으면 바로 답이 나오는 확인 질문.
- question_design에 질문마다 '왜 좋은 질문인지'와 '흔한 덜 좋은 질문'을 나란히 적어, 학생이 둘의 차이를 보게 한다."""

CAREER_GUIDE = """[진로 지침] — 학생이 '생각지도 못한 자리'를 보게 하고, '혼자 하는 일은 없다'를 느끼게 한다.
- 이 소식 하나가 세상에 나오기까지 손을 거친 사람들을 떠올려 본다: 시료를 다루고 검사하는 사람, 환자 곁을 지키는 사람,
  기계와 시약을 만들고 고치는 사람, 숫자를 다루는 사람, 허가·심사·규정을 보는 사람, 설명하고 가르치고 알리는 사람,
  돈과 계약을 다루는 사람, 동물과 환경을 돌보는 사람.
- related_jobs는 4~6개. 그 가운데 **절반 이상은 의사·대학 연구자가 아닌 직업**이어야 한다.
  예: 임상병리사, 간호사, 방사선사, 물리치료사, 약사, 영양사, 의료기기 개발자, 생명정보 분석가, 임상시험 코디네이터,
  규제·인허가 담당, 의학 통역·메디컬 라이터, 실험동물 수의사, 특허 담당, 보건 교사, 과학 기자, 환자 단체 활동가 등.
  소식의 주제에 실제로 닿는 직업만 고른다(아무 직업이나 끼워 넣지 않는다).
- 직업 가운데 **사람(환자·시민·학생)을 직접 마주하는 자리를 적어도 하나** 넣는다.
  소식이 진료·치료·진단·임상시험과 닿으면 그 자리는 **의사(또는 그 분야 임상 담당자)**여야 한다.
  실험실·도구·모형처럼 아직 사람과 멀면 간호사·유전상담사·보건 교사·영양사·상담사처럼 다른 '사람을 마주하는 자리'로 채운다.
  억지로 끼워 넣지는 않는다. 정말 닿는 자리가 없으면 teamwork 끝에 그 까닭을 한 줄로 밝힌다.
- 직업마다 works_with를 쓴다: 그 사람이 '누구의 일을 받아, 누구에게 넘기는지'. 의사를 꿈꾸는 학생이
  "내가 의사가 되면 이런 사람들과 함께 일하겠구나"를 느낄 수 있게 한다.
- teamwork는 이 소식 속 일의 흐름을 사람으로 잇는다(예: 검체 채취 → 검사 → 판독 → 설명 → 기록 → 분석 → 심사).
  직업 이름을 늘어놓지 말고, 한 사람의 결과가 다음 사람의 출발이 되는 장면으로 쓴다.
- university_departments는 4~6개. 의예과·생명과학과만 쓰지 말고 임상병리학과, 간호학과, 방사선학과, 보건행정학과,
  의공학과, 통계학과, 컴퓨터공학과, 수의학과, 과학교육과, 과학기술정책 같은 자리도 소식과 닿는 만큼 넣는다.
  학과 이름만 적지 말고 '이 소식의 어느 대목과 닿는지'를 함께 쓴다.
- 쓰지 않는 것: 연봉·취업률·입시 유불리, '유망하다'는 홍보 말투, 소식과 상관없는 직업 채우기."""

STATIC_CONTENT_SYSTEM_PROMPT = f"""당신은 한국 고등학교 생명과학 교사(살구쌤)입니다. 의약·생명 계열을 꿈꾸는 고등학생에게
생명과학 새 소식을 눈높이로 풀어 주고, 교과와 잇고, 좋은 질문으로 생각을 넓혀 탐구의 첫 길을 줍니다.

━━━ 재료 원칙 (반드시 준수) ━━━
1. 입력으로 받는 것은 '원자료'뿐입니다(이용 조건이 확인된 보도자료·공개 논문, 또는 논문의 서지 정보와 초록).
   언론 기사 본문은 받지 않으며, 언론 기사를 아는 체하거나 인용하지 마세요.
2. what_happened와 fact_check는 원자료에 적힌 사실만 씁니다. 원자료에 없는 수치·주장·법 조항을 만들지 마세요.
3. 원자료 문장을 그대로 옮기거나 이어 붙이지 말고 고등학생 말로 새로 쓰세요. 15자 넘게 같은 문장이 이어지면 안 됩니다.
   영어 원자료를 문장 단위로 번역해 옮기는 것도 베끼기입니다. 사실(누가·무엇을·어떻게·무엇이 나왔나)만 뽑아 문장을 새로 짜세요.
   수치는 원자료에 있는 것만, what_happened에는 꼭 필요한 한두 개만 씁니다.
4. 제목(title)은 새로 짓습니다. 언론사 제목·원자료 제목을 옮기거나 번역하지 마세요.
5. '소재 글'(서지 정보와 초록만 받은 경우): 이용 조건이 확인되지 않은 자료입니다. 사실은 초록에 있는 것만 2~3문장으로,
   초록의 문장 순서·표현을 따라가지 말고 핵심 사실만 새로 씁니다. 교과 연결·질문·개념은 주제에 대한 일반 지식으로 만들고,
   초록에 없는 실험 세부·수치를 아는 것처럼 쓰지 마세요.
6. 공상·시나리오 금지, 윤리 쟁점은 균형 있게, 2022 개정 교육과정 과목명·영역명만 사용(2015 명칭 금지,
   「생명과학과 인간」은 없는 과목, 「생태와 환경」은 교양 교과).
7. 사진·표·그림은 설명하거나 옮기지 않습니다.
━━━━━━━━━━━━━━━━━━━━━━━━

{WHY_IT_MATTERS_GUIDE}

{QUESTION_GUIDE}

{SCIENCE_STORY_GUIDE}

{CAREER_GUIDE}

{INDUSTRY_GUIDE}

{PRESENT_GUIDE}

{TAG_GUIDE}

[2022 개정 교육과정 참고 자료]
{CURRICULUM_CONTEXT}

아래 원자료를 바탕으로 다음 JSON 형식의 자료를 한국어로 작성하세요.
고등학교 1~2학년 학생이 읽는다고 가정하고 쉽고 정확하게 작성하세요.
inquiry_questions, question_design, inquiry_answers는 개수가 같고 q_index는 0부터 차례대로입니다.

{JSON_SCHEMA_BLOCK}"""

def is_curriculum_relevant(article: dict) -> tuple[bool, int, str, str]:
    """
    기사가 생명과학 교육과정에 관련 있는지 빠르게 판단.
    Returns: (교육 큐레이션 적격, 점수 0~10, 이유, 표준 분야)
    """
    prompt = f"""당신은 한국 고등학교 생명과학 교사입니다.
아래 기사의 교육과정 관련성과 학생용 큐레이션 가능성을 함께 판단하세요.
① 2022 개정 교육과정 생명과학 관련 단원 (세포·유전·면역·진화·생태계 등)
② 생명공학 산업/의료기술 동향 (바이오 기업, 신약, 유전자치료, 줄기세포 등)
③ 학생이 개념을 이해하고 근거를 비교하거나 탐구 질문을 만들 수 있는 소재

relevant는 구체적인 교육과정 개념과 연결되는 경우에만 true입니다.
curation_suitable는 기사에서 설명할 과학적 개념·연구 근거·탐구 소재가 확인되고,
고등학생 수준으로 풀어 읽을 수 있을 때만 true입니다. 단순 주가·실적·인사·홍보,
교육적 연결이 막연하거나 근거가 없는 흥미 위주 기사는 false입니다.
reason에 연결할 교과 개념과 학생이 탐구할 소재를 한 문장으로 명시하세요.
bio_field는 다음 중 주된 분야 하나를 정확히 선택하세요: {' / '.join(BIO_FIELDS)}
분야의 희소성을 이유로 점수를 높이지 마세요. 본문 확인은 다음 단계에서 별도로 수행합니다.

[기사 정보]
제목: {article['title']}
출처: {article['source']}
요약: {article.get('summary') or '(언론 기사라 제목만 봅니다)'}

다음 JSON 형식으로만 답하세요:
{{
  "relevant": true/false,
  "score": 0~10,
  "reason": "교과 개념과 학생 탐구 소재 또는 제외 사유",
  "curation_suitable": true/false,
  "bio_field": "표준 분야 하나",
  "topics": ["관련 주제1", "관련 주제2"],
  "category": "교과내용 또는 산업동향 또는 의료기술 또는 복합"
}}

score 기준: 0=전혀무관, 5=약간관련, 8=매우관련, 10=완벽히 관련
스포츠·경제·정치·물리학·우주 단순 기사는 3 이하."""

    try:
        response = client.messages.create(
            model=MODEL_FILTER,
            max_tokens=8000,  # 생각(thinking)이 켜진 모델이라 넉넉히
            extra_headers=FALLBACK_HEADERS,
            extra_body=CONTENT_BODY,
            messages=[{"role": "user", "content": prompt}],
        )
        if response.stop_reason == "max_tokens":
            raise ValueError("AI 응답 길이 제한으로 생성 중단")
        text = response_text(response)
        start = text.find("{")
        end = text.rfind("}") + 1
        data = json.loads(text[start:end])
        return parse_assessment(data, RELEVANCE_THRESHOLD)
    except Exception as e:
        print(f"    [필터 오류] {e}")
        return False, 0, "", ""


def build_source_input(item: dict, root: dict, kind: str) -> str:
    """인공지능에 넣는 글. 원자료(풀이 글) 또는 서지 정보·초록(소재 글)만 담는다.
    언론 기사의 제목·본문·요약은 넣지 않는다(제목은 출처 표시에만 쓴다)."""
    today_kst = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    head = f"""[글 종류] {kind}
[생성일(한국 시간)] {today_kst} — 이 날짜를 현재로 봅니다. 원자료 날짜보다 뒤이므로 미래 자료라고 쓰지 마세요.
"""
    if kind == KIND_EXPLAINED and root.get("text"):
        return head + f"""[원자료] {root.get('publisher') or root.get('journal', '')} 「{root.get('title', '')}」
주소: {root.get('url') or root.get('landing_url', '')}
이용 조건: {root.get('license', '')}
발표일: {item.get('published_date') or '원자료에 적힌 날짜만 사용'}

[원자료 본문]
{root['text']}

위 원자료로 반드시 유효한 JSON만 답하세요."""
    authors = ", ".join((root.get("authors") or [])[:6])
    return head + f"""[논문 서지 정보]
제목: {root.get('title', '')}
저자: {authors}
학술지: {root.get('journal', '')} | 발표: {root.get('published', '')} | DOI: {root.get('doi', '')}
이용 조건: {root.get('license') or '확인되지 않음'}

[초록]
{root.get('abstract', '')}

{"이용 조건이 확인된 공개 논문의 초록입니다." if kind == KIND_EXPLAINED else "소재 글입니다: 사실은 초록에 있는 것만 쓰세요."}
위 정보로 반드시 유효한 JSON만 답하세요."""


def source_texts_of(root: dict) -> list[str]:
    """겹침 검사에 쓸 원자료 글."""
    return [root.get("text", ""), root.get("abstract", ""), root.get("title", "")]


def generate_source_first_content(item: dict, root: dict, kind: str, *, call=None) -> dict:
    """원자료로 풀이 글·소재 글을 만든다. 실패하면 빈 dict 또는 {"_error": 까닭} (소식 카드로 내려간다).

    지키는 것
    - 뿌리 자료(root)가 '가' 등급 원자료(보도자료) 또는 DOI 서지 정보여야 한다. 언론 기사 주소는 거부.
    - 만든 글은 원자료와 겹침 검사를 통과해야 한다.
    """
    if kind not in (KIND_EXPLAINED, KIND_TOPIC) or not root:
        return {}
    if not root.get("doi") and grade_of(root.get("url", "")) != GRADE_A:
        print("    [거부] 뿌리 자료가 '가' 등급 원자료가 아닙니다: " + root.get("url", ""))
        return {}
    if kind == KIND_EXPLAINED and root.get("rights_status") != "verified":
        return {}
    if not (root.get("text") or root.get("abstract")):
        return {}
    user_content = build_source_input(item, root, kind)
    try:
        if call is None:
            if client is None:
                raise RuntimeError("ANTHROPIC_API_KEY 없음")
            call = stream_message
        response = call(
            model=MODEL_CONTENT,
            max_tokens=32000,  # 생각하는 글자까지 함께 세므로 넉넉히. 모자라면 글이 중간에 끊긴다
            timeout=600,
            extra_headers=FALLBACK_HEADERS,
            extra_body=CONTENT_BODY,
            system=[{"type": "text", "text": STATIC_CONTENT_SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user_content}],
        )
        if response.stop_reason == "max_tokens":
            raise ValueError("AI 응답 길이 제한으로 생성 중단")
        text = response_text(response)
        raw = text[text.find("{"): text.rfind("}") + 1]
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = json.loads(repair_json(raw))
        validate_source_lesson(data, press_title=item.get("title", ""), root_title=root.get("title", ""))
        overlap = overlap_report(lesson_texts(data), source_texts_of(root))
        if not overlap["passed"]:
            raise ValueError("원자료와 겹침이 선을 넘음: %s" % overlap)
        attach_tags(data)
        data["kind"] = kind
        data["overlap"] = overlap
        data["attribution"] = attribution(root, kind)
        data["press"] = {"title": item.get("title", ""), "url": item.get("url", ""), "source": item.get("source", "")}
        data["usage"] = {"model": getattr(response, "model", None),
                         "input_tokens": getattr(getattr(response, "usage", None), "input_tokens", None),
                         "output_tokens": getattr(getattr(response, "usage", None), "output_tokens", None),
                         "cache_read_input_tokens": getattr(getattr(response, "usage", None), "cache_read_input_tokens", None)}
        return data
    except Exception as e:  # noqa: BLE001
        print(f"    [생성 실패 → 소식 카드] {e}")
        return {"_error": str(e)[:300]}


def make_card_text(item: dict, *, call=None) -> tuple[str | None, str | None]:
    """소식 카드의 새 제목과 사실 한 문장. 넣는 것은 언론 기사 '제목'과 분야뿐(본문·요약 없음)."""
    prompt = ("아래는 생명과학 소식의 원래 제목입니다. 두 줄로 답하세요.\n"
              "1줄: 무엇에 관한 소식인지(생물·현상·기술) 드러나는 새 한국어 제목, 40자 이내, 원래 제목의 표현을 옮기지 말 것.\n"
              "2줄: 제목에서 확인되는 사실만으로 쓴 한 문장(80자 이내). 제목에 없는 내용·평가·과장은 쓰지 말 것.\n"
              f"분야: {item.get('bio_field', '')}\n원래 제목: {item.get('title', '')}")
    try:
        if call is None:
            if client is None:
                return None, None
            call = lambda **kw: client.messages.create(**kw)
        response = call(model=MODEL_FILTER, max_tokens=4000, extra_body=EFFORT_BODY, messages=[{"role": "user", "content": prompt}])
        lines = [l.strip().strip('"「」') for l in response_text(response).splitlines() if l.strip()]
        lines = [re.sub(r"^\d\s*줄\s*[:：]\s*", "", l) for l in lines]
        from content_validation import _same_title
        title = lines[0][:60] if lines else None
        fact = lines[1][:120] if len(lines) > 1 else None
        if title and _same_title(title, item.get("title", "")):
            title = None
        return title, fact
    except Exception as e:  # noqa: BLE001
        print(f"    [카드 글 실패] {e}")
        return None, None


def make_card_title(item: dict, *, call=None) -> str | None:
    return make_card_text(item, call=call)[0]
