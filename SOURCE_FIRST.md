# 원자료 중심 글 만들기 (2026-12-10)

결정: 하네스 `mu/decisions/2026-12-10-ribosome-source-first-redesign.md`, 지시서 `mu/inbox/2026-12-10-ribosome-source-first-packet.md`.

## 흐름
소식 알아채기(제목·주소·날짜) → 고르기(기본 5편 분야 고르게 + 꼭 잡을 소식, 최대 8편) → 뿌리 찾기 → 이용 조건 검사 → 글 종류 → (풀이·소재) 생성 → 겹침 검사 → 실패하면 소식 카드.

| 파일 | 하는 일 |
|---|---|
| `source_policy.json` | 출처 등급 가/나/다. 미등록은 다 |
| `source_first.py` | 등급, 요청 문지기 `_get`, 뿌리 찾기, 논문·공공누리 검사, 글 종류, 겹침 검사, 소식 카드, 고르기 |
| `pipeline.py` | 한 편 처리(`locate`, `process_item`) — 매일 실행과 다시 만들기가 같이 씀 |
| `processor.py` | 새 양식 지침(`STATIC_CONTENT_SYSTEM_PROMPT`), `generate_source_first_content`, `make_card_title` |
| `content_validation.py` | `validate_source_lesson` (요약 칸 금지, 새 제목, 나열형 질문 금지, 질문마다 '왜 좋은 질문인지') |
| `scraper.py` | `scrape_article_content`는 '가' 주소가 아니면 요청 전에 빈 글을 돌려줌. '나' 피드는 RSS 요약문도 버림 |
| `main.py` | 새 순서. 결과는 `docs/source_first/DATE.json` (옛 HTML·노션 발행은 사이트가 새 칸을 읽게 된 뒤 다시 잇는다) |
| `rebuild_archive.py` | 944편 다시 만들기 (roots → table → sample → generate 또는 세션 직접 쓰기 → finalize → view → review) |
| `config.py` | 고르기 모델 `claude-sonnet-5-5`, 쓰기 모델 `claude-opus-5-5`, 노력 `high`. 환경 변수 `BIO_FILTER_MODEL`·`BIO_CONTENT_MODEL`·`BIO_MODEL_EFFORT`로 덮어쓸 수 있다 — 깃허브 쪽에 `BIO_CONTENT_MODEL` 값이 남아 있으면 코드 기본값보다 그것이 이긴다 |

## 새 자료의 칸 (사이트 세션용)
카드는 세 종류 모두 `title` + `what_happened`만으로 선다.

| 칸 | 풀이 글 | 소재 글 | 소식 카드 |
|---|---|---|---|
| `kind` | "풀이 글" | "소재 글" | "소식 카드" |
| `title` (새로 지은 제목) | ○ | ○ | ○ |
| `what_happened` (사실 2~3문장, 220자 안) | ○ | ○ | ○ (제목에서 알 수 있는 사실 한 문장 + "출처: 매체 (날짜). 자세한 내용은 기사 원문에서 확인하세요.") |
| `why_it_matters` (120자 안) | ○ | ○ | 빈 글 |
| `bio_field` | ○ | ○ | ○ |
| `science_story` (과학 이야기, 2~3문단) | ○ | ○ | 없음 |
| `fact_check`, `ethical_issues`, `achievement_standards`, `key_concepts`, `inquiry_questions`, `question_design`, `inquiry_answers`, `career_exploration`, `related_study_topics`, `student_record_tip`, `teacher_note`, `student_checklist` | ○ | ○ | 없음 |
| `attribution` {title, authors, journal_or_publisher, published, url, doi, license, rights_evidence, checked_on, notice} | ○ | ○ (license="이용 조건 미확인 — 서지 정보와 초록의 사실만 사용") | 뿌리가 있으면 일부 |
| `links` [{label, url}] ("원자료", "기사 원문") | — | — | ○ |
| `press` {title, url, source} / 카드는 `press_title` | ○ | ○ | ○ |
| `overlap` (겹침 검사 결과) | ○ | ○ | — |
| `reason` (카드가 된 까닭) | — | — | ○ |

사이트에서 그릴 때 주의 — 칸마다 생김새가 다르다. 문자열을 목록으로 돌리면 글자 하나씩 쪼개지고, 묶음을 그대로 찍으면 `{'q_index': 0, …}` 같은 코드가 화면에 나온다.

| 생김새 | 칸 |
|---|---|
| 문장 한 덩이 (문자열) | `title`, `what_happened`, `why_it_matters`, `science_story`(문단은 빈 줄로), `bio_field`, `fact_check.requires_verification`, `related_study_topics`, `teacher_note` |
| 문장들의 목록 | `fact_check.verified_claims`, `fact_check.uncertain_claims`, `inquiry_questions`, `achievement_standards.standards`, `student_checklist.key_points`·`common_misconceptions`, `student_record_tip.deepening_ideas` |
| 묶음의 목록 (풀어 써야 함) | `key_concepts`{term, definition}, `question_design`{q_index, why_good, weak_version}, `inquiry_answers`{q_index, approach, needs, extend}, `ethical_issues.perspectives`{stance, reasoning}, `achievement_standards.cross_subject`{subject, course, connection}, `career_exploration.related_jobs`{job, description, works_with} |
| 묶음 하나 | `achievement_standards`, `ethical_issues`, `career_exploration`{related_jobs, teamwork, university_departments}, `student_record_tip`{angle, deepening_ideas, sample_reflection}, `student_checklist`{key_points, common_misconceptions, self_check}, `attribution`, `press`, `overlap` |

`question_design`과 `inquiry_answers`의 `q_index`는 몇 번째 질문인지 잇는 번호일 뿐이다. 화면에 보이면 안 되고, 질문 옆에 짝지어 붙이는 데만 쓴다. 사람이 읽는 꼴로 푸는 보기: `tools/make_compare.py`.

없어진 칸: `article_summary`, `industry_connection`, `future_prospects`, `historical_story`. 새 칸: `question_design[]` = {q_index, why_good, weak_version} — 질문 옆에 "왜 좋은 질문인지"와 "흔한 덜 좋은 질문"을 나란히 보여 줄 수 있다. `attribution.notice`를 글마다 보여 준다("원자료를 한국어로 풀어 쓴 글입니다…").

소식 카드는 언론 제목·첫 문장을 그대로 옮기지 않는다. 제목을 새로 짓고(`press_title`에 원제목을 따로 보관), 제목에서 알 수 있는 사실만 한 문장으로 적는다. 바이오스펙테이터처럼 '제목'이 사실은 기사 첫 문장인 매체가 있어 그렇게 했다. 기관 첫 화면 주소(예: `mohw.go.kr/`)는 보도자료로 보지 않는다(`_is_document_url`).

예시 한 편: `tests/fixtures/example_explained_mohw.json` (복지부 보도자료로 사람이 새 양식에 맞춰 쓴 견본. `attribution`·`kind`는 생성 때 붙으므로 견본에는 없다). 944편 생성 결과는 `source_first_out/regenerated/<글번호>.json`.

## 탐구 질문 지침 — 앞뒤 비교
- 앞: "탐구 질문 1: 관찰·측정 가능한 기초 수준 / 2: 비교·분석 / 3: 설계·적용 / 4: 사회·윤리 / 5: 비판적 사고" — 단계 이름만 있어 "~에 대해 조사해 보자" 꼴 나열이 나왔다(예: 기존 2026-12-09-5의 "…단계별로 어떻게 설명되는가?").
- 뒤(`QUESTION_GUIDE`): 좋은 질문의 세 조건(답을 찾아 나설 수 있다 / 무엇을 비교·측정할지 보인다 / 까닭을 따지게 한다), 질문마다 다른 생각의 움직임(변인 나누기·비교 기준·규모 바꾸기·반례·원자료의 한계·다른 맥락), 금지 꼴(조사해 보자·알아보자·장단점은?·예/아니오·다시 읽으면 답 나오는 질문), 그리고 `question_design`에 '왜 좋은 질문인지'와 '덜 좋은 질문'을 나란히 적게 함. 검사기가 물음표 없는 질문·나열형 표현·`why_good` 누락을 막는다.
- 견본 비교: 덜 좋은 "유전자검사의 장단점을 조사해 보자" → 좋은 "증상이 늦게 나타나는 질환과 어릴 때 나타나는 질환을 같은 기준으로 판단해도 될까?" (왜: 기준 하나를 떼어 변인처럼 비교하게 함).

## 진로 지침 — 앞뒤 비교 (Founder 의견 2026-12-10)
- 앞: 양식에 "관련 대학 학과 2~3개와 연결 이유"만 있고 지침이 없었다. 그래서 의사·대학 연구자·의예과·약학과만 되풀이됐다(예: 2026-06-01-3의 류마티스내과 의사 / 임상시험 통계 전문가 / 면역학 연구자).
- 뒤(`CAREER_GUIDE`): 직업 4~6개 가운데 **절반 이상은 의사·대학 연구자가 아닌 직업**(임상병리사·간호사·방사선사·의료기기 개발자·임상시험 코디네이터·인허가 담당·실험동물 수의사·메디컬 라이터 등), 직업마다 `works_with`("누구의 일을 받아 누구에게 넘기는지"), 새 칸 `teamwork`(검체 채취 → 검사 → 판독 → 설명 → 기록 → 분석 → 심사처럼 사람으로 잇는 흐름), 학과는 4~6개로 보건계열·공학·통계까지.
- 사람을 마주하는 자리(조건부, Founder 결정 2026-12-10): 글마다 환자·시민·학생을 직접 마주하는 자리를 적어도 하나. 소식이 진료·치료·진단·임상시험과 닿으면 그 자리는 의사여야 한다. 실험실·도구 소식이면 간호사·유전상담사·보건 교사 같은 다른 자리로 채우고, 정말 닿는 자리가 없으면 `teamwork` 끝에 까닭을 한 줄 밝힌다. '의사를 무조건 한 자리' 규칙은 일부러 두지 않았다 — 도구·모형 소식에 억지로 넣으면 지침이 금지한 '상관없는 직업 채우기'가 되고, 다시 의사 중심으로 좁아지기 때문.
- 뜻: "의사가 되면 이런 사람들과 함께 일하겠구나"를 느끼게 하고, 생각지도 못한 자리를 보여 준다. 연봉·취업률·'유망하다'는 말은 금지.

## 화면 요구 — 지면 아끼기 (Founder 의견 2026-12-10)
- **단어 먼저, 눌러야 설명**: `career_exploration.related_jobs`와 `key_concepts`는 처음에 **이름(직업명·개념어)만 알약 모양으로** 보여 주고, 학생이 누르면 그때 설명(`description`+`works_with`, `definition`)이 펼쳐진다. 자료가 이미 이름과 설명이 나뉜 꼴이라 그대로 쓸 수 있다. 보기 구현: `tools/make_compare.py`의 `chips()`와 `.chip` 스타일(`<details>` 기반, 자바스크립트 없음).
- **글마다 넣던 `concept_map`은 뺐다 (Founder 결정 2026-12-10)**. 까닭: 화살표에 연결말이 없고(→ 만 있어 원인인지 순서인지 포함인지 알 수 없음) 줄마다 따로라 같은 개념이 여러 번 나왔다. 그래서 지식의 구조가 아니라 줄 몇 개를 상자에 담은 그림이었다. 제대로 된 개념 지도는 선마다 연결말('원인이 된다', '포함한다')이 붙고 같은 개념이 한 상자로 모여야 한다. 그 꼴로 고치는 대신 칸 자체를 뺐다. `processor.py` 양식·`content_validation.py`·화면 모두에서 뺐고, 검사기는 이 칸이 있으면 떨어뜨린다. (옛 글에는 남아 있으므로 비교 화면의 '옛 글' 쪽에서는 계속 보여 준다. 안 쓰게 된 `tools/concept_map_svg.py`는 지우지 않고 두었다.)
- **그림은 당분간 없다**: 언론 사진은 처음부터 가져오지 않고(재료 원칙 7), 공공누리 제1유형도 '텍스트에 한하여'가 많아 보도자료 사진을 못 쓴다. 남은 길은 CC BY 논문의 그림을 출처를 밝혀 쓰는 것(라이선스상 가능, `rights_evidence`가 CC BY인 글에 한함)뿐이다. 아직 쓰지 않는다.

## 다음 구상 — 학생의 개념 지도 (Founder 2026-12-10, 아직 안 만듦)
개념 지도는 글 하나가 아니라 **한 학생의 머릿속**을 그릴 때 뜻이 산다. 학생이 '좋아요'를 누른 글과 자기가 남긴 기록이 쌓이면, 그것들을 개념으로 이어 **세컨드 브레인**처럼 보여 주자는 구상이다. 이 세션이 만들지는 않았고, 화면·서비스 쪽에서 할 일이다.
- **꼬리표 칸을 넣었다 (Founder 결정 2026-12-10)**. 글마다 `tags`가 붙는다. 화면에는 보이지 않고, 글과 글을 잇는 데만 쓴다.
  `{"concepts": [...], "field": "...", "areas": [...], "jobs": [...]}` — `tagging.py`가 만든다.
  - `concepts`: 글을 쓴 쪽이 `concept_tags`로 적어 주면 그것을, 없으면 `key_concepts`의 개념어에서 만든다.
    표기를 하나로 맞춘다 — 괄호 속 설명·띄어쓰기·기호를 떼고 붙여 쓴다('자가면역 질환'·'자가면역질환(autoimmune disease)' → `자가면역질환`). 영문 약어는 원래 대소문자 그대로(mRNA).
  - `areas`는 `achievement_standards`에서, `jobs`는 `career_exploration.related_jobs`에서 코드가 자동으로 뽑는다.
  - 쓰기 지침은 `processor.py`의 `[꼬리표 지침]`. **넓은 개념 1~2개를 꼭 섞게** 했다 — 그 글에만 있는 좁은 말만 적으면 다른 글과 만나지 못한다.
  - 자동 생성(`processor.generate_source_first_content`)과 세션이 쓴 글(`rebuild_archive.py finalize`) 양쪽에서 붙인다.
- 맛보기 그림: `python tools/student_map_demo.py` → `source_first_out/student_map_demo.html`. 한 학생이 글을 하나씩 누를 때마다 지도를 다시 그린 것. 샘플 16편으로 재어 보니 6편을 누르면 점 59개가 되고, 분야·직업 꼬리표에서 글과 글이 이어졌다.
- **한 개부터 보여 준다 (Founder 결정 2026-12-10)**: 몇 개가 모일 때까지 기다리지 않는다. 글 한 편을 눌렀으면 점 하나로 시작하고, 쌓일수록 점이 늘고 선이 이어지며 **구조가 자라나는 것을 학생이 눈으로 보게** 한다. 초라해 보여도 괜찮다 — 자라는 과정이 보이는 쪽이 중요하다. 그러므로 화면은 '지도가 생기기 전' 상태를 따로 두지 않고, 점 하나부터 같은 화면으로 그린다.
- 함께 생각할 것: 기록·반응은 개인정보이므로 어디에 얼마나 두는지, 학생이 직접 선을 긋고 연결말을 적게 할지(그러면 그때는 진짜 개념 지도가 된다).

- 글밥을 줄이는 다른 장치: 카드 단계는 `title`+`what_happened`만, 그 아래는 모두 접어 두기.

## 과학 이야기 (Founder 요청 2026-12-10)
옛 글의 `historical_story`를 새 양식에 `science_story`로 되살렸다. 빼 두었던 것을 Founder가 되돌리게 했다 — **학생의 흥미를 끌고 배경 지식을 깔아 주는 칸**이기 때문이다.
- 내용: 이 소식의 개념이 어디서 왔는지. 무엇을 믿고 있었고 무엇을 보고 생각이 바뀌었는지, 이름의 유래, 뜻밖의 발견.
- 원자료 밖의 배경 지식이므로 겹침 검사와는 상관없다. 대신 **지어내면 안 된다** — 인물·연도가 확실하지 않으면 이름을 빼고 흐름으로만 쓴다.
- 검사기: 없거나 200자 미만이면 떨어뜨린다. 쓰기 지침은 `processor.py`의 `[과학 이야기 지침]`.
- 16편은 두 바퀴로 썼다. 초안(오푸스·높음) → **옛 이야기와 견주며 다듬기**(오푸스·최대). 다듬기에서 고친 것: 설명만 늘어놓던 자리에 장면 넣기, 열여섯 편이 모두 "이번 연구는 그 흐름의 어디쯤"으로 끝나던 단조로움 없애기. 결과 778~882자, 끝문장 겹침 없음, 쓰인 실명은 교과서 수준 다섯뿐.

## 소식 카드를 없앰 (Founder 결정 2026-12-11)
뿌리(논문·공공 보도자료)를 찾지 못한 소식은 **글로 내보내지 않는다.** 제목과 링크만 남은 글은 읽을 것이 없어 아카이브를 묽게 만든다.
- 스위치: `source_first.PUBLISH_CARDS = False`. 갈래 판정(`decide_kind`)은 그대로 둬서 "왜 못 썼는지"는 기록에 남는다.
- 매일 돌 때는 `main.py`가 버리고 그 까닭을 `dropped_no_root`에 적는다. 944편 다시 만들기도 카드는 건너뛴다.
- **대가**: 944편 가운데 292편만 남는다(31%). 190일 중 55일은 글이 하나도 없고, 하루 평균 1.5편이다.

### 모으는 곳을 고침
| 뺀 곳 | 전체 | 글이 된 것 |
|---|---|---|
| 바이오스펙테이터 | 81편 | 1편 (1%) |
| BioIN-동향 | 73편 | 1편 (1%) |

기업 계약·투자 소식과 산업 동향 보고서는 원자료가 아예 없다. 남긴 곳의 수확률: ScienceDaily 69~70%, Nature 59%, 한겨레과학 30%, BioIN-뉴스 8%(373편 중 30편 — 수확률은 낮지만 국내 연구 소식이 여기서 나온다).

### 뿌리 찾기를 더 해 봤으나 (2026-12-11)
`reports/root-retry-30.md`(논문 검색, 30편 중 0편 맞음), `reports/gov-press-retry-30.md`(공공 보도자료, 30편 중 1~2편). 둘 다 품에 비해 건지는 것이 적어 **292편으로 가기로 했다.**

### 남는 292편의 분야
14가지 분야에 고르게 흩어져 있다(신경과학 14.7% ~ RNA치료제 1.0%). 다만 **의료정책·규제는 28편 전부가 사라지고**(기업·정책 뉴스였다), 신약개발·제약 72→5편, RNA치료제 35→3편으로 크게 준다.
→ 정책·규제 소식을 살리려면 뉴스가 아니라 **부처 보도자료(복지부·식약처·질병관리청, 공공누리)에서 바로 모으면 된다.** 아직 안 함.

## 정책브리핑 보도자료를 바로 모음 (Founder 결정 2026-12-11)
의료정책·규제 분야가 통째로 사라지는 것을 메우려고, 뉴스를 거치지 않고 **정책브리핑(korea.kr) 보도자료를 바로 모은다.**
- 이 글들은 '가' 등급이라 **기사가 아니라 원자료 그 자체**다. 뿌리를 찾을 필요가 없다.
- 생명과학과 닿는 낱말 여섯으로 찾아 온다: 유전자·감염병·백신·임상시험·세포치료·의약품 허가 (`config.URL_SCRAPERS`).
- 시험(2026-12-11): 여섯 낱말로 120건을 모았고, 공공누리가 확인된 글은 바로 본문까지 읽혔다(1,280자·1,676자). 공공누리 표시가 없는 글은 평소대로 떨어진다.

## 기업 생태계 칸 (Founder 결정 2026-12-11)
`industry_map`: `who_made_it`(누가 했나) · `ecosystem`(맞물리는 자리) · `money_and_scale`(돈과 규모) · `national_programs`(국책 사업) · `organizations`(기관·회사 이름).
앞의 둘은 비우면 검사에서 떨어진다. 옛 양식의 `industry` 칸이 하던 일을 되살린 것이다.

목적은 **스며들게 하는 것**이다. 일반고 학생은 회사 이름이 나와도 자기가 거기서 일할 수 있다는 생각 자체를 못 한다.
그래서 지침이 **회사 이름을 처음 보는 학생을 기준으로** 쓰게 하고, 이름마다 "무엇을 하는 곳인지" 한 조각을 붙이게 한다.
근거 있는 숫자만 쓰고(연구비 출처·보도자료 예산·임상 단계와 환자 수), 회사 이름을 지어내지 않고, "유망하다" 같은 부추김은 금지다.

`organizations`는 꼬리표 `tags.orgs`가 된다. 학생이 여러 글에서 같은 이름을 다시 만나면 개념 지도에서 한 점으로 모여 커진다.
AI 에이전트가 "이 회사는 뭐야?"에 답할 근거도 이 칸이다 — 글 안에 있는 것만, 글 밖으로는 넘어가지 않는다.

## 「선생님께」를 「발표를 준비한다면」으로 (Founder 지시 2026-12-11)
`teacher_note` 칸은 교사에게 하는 말이 아니라 **학생에게 하는 말**이다. 글을 읽는 사람이 학생이기 때문이다.
꼴은 **발표 준비**다 — ① 꼭 설명해 줘야 할 것(이걸 모르면 듣는 사람이 못 따라오는 대목), ② 주의할 것(발표에서 틀리기 쉬운 대목, 흔한 오개념 하나).
"수업에 활용하면 좋다", "짚어 주세요" 같은 말투는 쓰지 않는다.
칸 이름(`teacher_note`)은 그대로 둔다 — 화면 쪽(다른 세션)이 쓰고 있어 바꾸면 깨진다. 보이는 이름만 바꿨다.

## 겹침 검사 선의 근거
공백·문장부호를 뺀 글자로 잰다. 칸마다 가장 긴 연속 일치 < 30자, 글 전체 12자 조각 가운데 원자료에도 있는 비율 ≤ 0.15.
- 복지부 보도자료로 풀어 쓴 견본: 10자 / 0.0 → 통과
- 원자료 한 문장 그대로: 94자 → 막힘, 120자 옮김: 82자 → 막힘, 질문 길잡이 한 칸에 90자 옮김 → 막힘
- 긴 질환 이름(20자 안팎)은 그대로 써야 하므로 그보다 넉넉한 30자. 35자쯤 되는 짧은 구절 베끼기는 통과할 수 있다(알려진 한계).

## 두 사례 직접 확인 (2026-12-10)
- 보건복지부 보도자료 newsId=156785324: m.korea.kr 쪽에 "이 자료는 텍스트에 한하여 공공누리 제1유형(출처표시)의 조건에 따라 이용할 수 있습니다. 단, 텍스트를 제외한 사진·이미지…" 문구와 `open_type_01.png` 그림 → 판정 verified, 글만 사용 → 풀이 글.
- DOI 10.1098/rspb.2026.2436: 출판사 쪽 자동 접속은 막힘. Crossref 등록 조건 CC BY 4.0. Europe PMC 공개본 PMC13730801 전문 XML의 `<license>`: "Published by the Royal Society under the terms of the Creative Commons Attribution License http://creativecommons.org/licenses/by/4.0/, which permits unrestricted use, provided the original author and source are credited." → verified → 풀이 글. (지시서의 '탈락 사례'는 공개본을 찾기 전 판단이었다. 공개본이 없을 때 소재 글/카드로 떨어지는 것은 시험 `test_paper_with_blocked_page_and_no_open_copy_is_not_explained`가 보인다.)

## 논문 이용 조건 판정 (Founder 결정 반영)
- 출판사 쪽 페이지를 열 수 없어도 Crossref 등록 조건에 CC BY/CC0가 있으면 통과시키고, 그 라이선스 주소를 근거로 적는다(`source_policy.json`의 `paper_license_rule`).
- 다만 Crossref 조건 가운데 `content-version`이 `vor`(출판본)나 지정 없음인 것만 본다. `am`(저자 원고)은 쓰지 않고, 적용 시작일이 아직 오지 않은 조건도 쓰지 않는다.
- CC BY로 확인된 글은 Europe PMC 공개본 본문을 12,000자까지 받아 근거로 쓴다(`europepmc_fulltext`). Europe PMC가 500을 돌려주면 3번까지 다시 묻는다.
- 글자 겹침 검사로는 영어 초록을 한국어로 번역해 옮기는 것을 잡을 수 없다. 그래서 지침에서 문장 단위 번역과 초록 순서 따라가기를 금지했다(알려진 한계).

## 944편 다시 만들기 결과 (2026-12-10)
- 목록: `source_first_out/roots_944.jsonl`, `source_first_out/roots_944.csv` — 글 번호마다 글 종류·뿌리·이용 조건 근거.
- 글 종류: 풀이 글 175 / 소재 글 117 / 소식 카드 652.
- 카드가 된 까닭: 뿌리 없음 526, 이용 조건 미확인 + 초록 없음 102, 확인됐지만 쓸 본문 없음 24.
- 풀이 글의 확인 경로: 페이지 표시 71, Europe PMC 65, Crossref 등록 조건 39.
- 정부 보도자료로 만든 풀이 글은 0편. 한국 언론 기사가 보도자료 주소를 걸지 않아서다(남은 일: 제목으로 korea.kr 검색).

## 시험이 실패할 수 있음을 확인한 방법
`reports/test-mutation-check.txt`: 막는 장치를 하나씩 빼면 해당 시험이 떨어진다(본문 요청 검사 제거, 겹침 선 제거, AI 입력에 언론 제목 넣기, '나' 쪽 root 요청 허용). 원래대로 두면 모두 통과(`reports/test-results-step1.txt`).

## 유료 구독 데이터베이스는 쓰지 않는다 (Founder 질문에 답, 2026-12-11)
살구쌤이 "논문이 무료로 안 보이면 DBpia를 연결해 줄까" 물으셨다. 답은 **필요 없다**다. 두 가지 이유.

1. **없다.** 본문을 못 받은 213편은 Nature 54 · Science 23 · Nature Communications 10 · PNAS 9 ·
   Cell · NEJM 같은 국제 학술지다. DBpia는 국내 학술지(KCI) 중심이라 이 논문들이 아예 없다.
2. **써도 안 된다.** 이 글들의 뿌리 규칙은 "공개 이용 허락(CC BY)이 붙은 원본만 근거로 쓴다"다.
   유료 구독으로 읽은 논문을 근거로 글을 만들어 공개하면 그 조건을 어긴다.

대신 공짜이고 조건도 깨끗한 길이 있다.
- **초록**: Crossref에 초록을 안 싣는 학술지가 많다(Nature 계열). 같은 논문의 초록이
  펍메드(미국 국립의학도서관)·오픈알렉스에 공개돼 있다 → `tools/backfill_abstract.py`
- **본문**: 사전 공개본(bioRxiv·medRxiv)은 대개 자유 이용이다. 아직 안 해 봤음(다음 할 일)

## 버려진 651건 가운데 살릴 수 있는 것 (2026-12-11)
| 왜 버려졌나 | 건수 | 살릴 수 있나 |
|---|---|---|
| 뿌리 논문을 못 찾음 | 526 | 논문이 아예 없는 기업·산업 소식(BioIN-뉴스 325·바이오스펙테이터 79·BioIN-동향 61·한겨레과학 27, '다' 등급 71). 원자료를 **회사 공식 발표·허가 공고·임상시험 등록**까지 넓히면 살릴 수 있다 → Founder 판단 대기 |
| 이용 조건 미확인 + 초록 없음 | 105 | **살릴 수 있다.** 뿌리 논문을 찾아 놨고 DOI도 있다 |
| 조건 확인됐는데 쓸 글 없음 | 20 | 같음 |

뿌리를 찾은 125건은 Nature 45 · Cell 5 · Nature Biotechnology 5 · NEJM 3,
국내로는 식품의약품안전평가원 5 · 한국화학연구원 4 · 한국생명공학연구원 4 가 있다.
초록만 채우면 「소재 글」이 되고, 빈 날짜 57일 중 20일이 메워진다.

## 새 종류 「산업 소식」 — 원자료를 공식 기록까지 넓힘 (2026-12-11, Founder 지시)

모은 944건 가운데 540건은 뿌리 논문이 없어 버려졌다. 거의 다 기업·산업 소식이다.
살구쌤이 말씀하신 "어떤 회사가 있고 돈이 얼마나 오가는지 알게 하기"의 본체가 여기 있었다.

**논문이 없을 뿐, 그 소식에도 당사자나 규제기관이 스스로 낸 공식 기록이 있다.**
그래서 원자료의 범위를 '논문'에서 다음까지 넓혔다. 모두 열쇠값 없이 쓰는 공개 자료다.

| 원자료 | 무엇을 얻나 | 이용 조건 |
|---|---|---|
| ClinicalTrials.gov API v2 | 의뢰 회사·단계·계획 참여자 수·협력 기관·대상 질환·평가 지표·등록번호 | 미국 국립의학도서관 공개 기록 |
| openFDA drugsfda | 신청 회사·신청 번호·허가 날짜·성분·제형·판매 상태 | 미국 정부 공개 자료 |
| 정책브리핑(korea.kr) | 부처·출연연이 스스로 낸 보도자료 전문 | 공공누리 제1유형 |

금융감독원 전자공시(DART)는 인수·투자 소식의 1차 자료이지만 **열쇠값이 필요해 쓰지 않았다.**
살구쌤이 열쇠값을 내 주시면 거래 소식 28건도 공시 기준으로 살릴 수 있다.

### 산업 소식 글에서 가장 중요한 규칙 — 등록 기록은 '계획'이지 '결과'가 아니다
임상시험 등록 기록에는 효과가 있었다는 말이 없다. 시작할 때 낸 계획이기 때문이다.
언론 제목은 "반응률 50%"라고 쓰지만 등록 기록에는 그런 숫자가 없다.
그래서 글에는 "3상을 시작했고 2029년 3월까지 400명에게서 무엇을 재기로 했다"까지만 쓰고,
`fact_check.uncertain_claims`에 "이 기록은 계획이고 결과가 아니다"를 반드시 적는다.
**이 분별 자체가 학생에게 가르칠 것이다** — 신문 기사와 등록 기록을 가려 읽는 눈.

지침: `source_first_out/cache/INDUSTRY_BRIEF.md`
도구: `tools/industry_source.py`(찾기) · `tools/merge_terms.py`(검색어 합치기) · `tools/mark_industry.py`(표 올리기)

## 분야를 15개 → 26개로 늘림 (2026-12-11)

담을 칸이 없어 억지로 밀어 넣은 글이 많았다. 특히 「세포생물학·이미징」과
「합성생물학·AI생물정보학」이 '담을 곳 없는 글'의 임시 칸처럼 쓰였다.

더한 칸: 심혈관·순환계 · 유전자 발현·전사조절 · 발생생물학 · 유전체학 · 해부·형태학 ·
미생물학·장내미생물 · 후성유전학 · 생물모방·바이오소재 · 동물행동 · 정신의학·역학 · 구조생물학

386편을 전수로 다시 매겨 59편을 옮겼다. 기준 하나를 세웠다 —
**쓰인 방법이 아니라 밝혀낸 것으로 정한다.** (인공지능으로 분석한 대사 연구는 대사 쪽,
단일세포로 본 배아 모형은 발생생물학.)

## 글과 안 맞는 「언론 보도」 링크는 뗀다 (2026-12-11)

언론 기사 하나가 논문을 여러 편 가리킬 때 엉뚱한 논문이 뿌리로 붙었다. 글은 뿌리 논문을 보고
제대로 썼지만, 함께 붙는 언론 링크를 학생이 누르면 글과 다른 내용이 나온다.
그래서 42편에서 링크만 뗐다(`press` → `press_removed`, 까닭 포함). 지우지 않았다.
도구: `tools/fix_press_links.py` · 목록: `source_first_out/press_links_removed.json`

## 같은 논문으로 쓴 글은 서로 잇는다 (2026-12-11)

같은 뿌리 논문이 서로 다른 날짜의 소식에 걸려, 한 논문으로 쓴 글이 62편(논문 30개) 생겼다.
각도를 달리해 썼으니 지우지 않고, `related_by_root` 칸으로 "같은 논문을 다룬 다른 글"을 잇는다.
한 연구를 두 각도로 보는 것도 공부가 된다는 쪽(가 3)을 골랐다.
도구: `tools/link_duplicates.py` · 목록: `source_first_out/duplicate_roots.json`

## "언제 기준의 글인가"를 글마다 박아 둔다 (2026-12-11, 살구쌤 지시)

글을 쓴 때는 임상 3상이었는데 지금은 허가가 났을 수 있다. 소식 날짜만 보이면 학생이
지금 상황으로 잘못 읽는다. 그래서 글마다 `as_of` 칸을 둔다.

| 칸 | 뜻 |
|---|---|
| `made_on` | 글을 만든 날 |
| `source_published` | 원자료가 나온 날(등록·게재·발표) |
| `source_checked_on` | 원자료를 확인한 날 |
| `status_then` | **그때 원자료에 적혀 있던 상태**(임상 단계·모집 상태·완료 예정) |
| `lookup` | **다시 찾아볼 열쇠** — 임상시험 등록번호 47 · 논문 DOI 381 · 미국 허가 신청번호 1 · 원자료 주소 20 |
| `안내` | 학생에게 보일 한 줄 |

화면에는 "이 글은 ○○에 만들었습니다. 원자료는 ○○ 기준이라, 그 뒤로 상황이 바뀌었을 수 있습니다"와
그때 상태, 다시 찾아볼 번호가 함께 나온다.

### 옆에 붙을 대화 도움이가 쓸 자리
학생이 "이거 지금은 어떻게 됐어요?"라고 물으면, 도움이는 `as_of.lookup` 의 번호로 **원자료를 다시
조회해** 그때와 지금을 견주어 답할 수 있다. 번호가 열쇠이므로 **454편 모두 열쇠를 갖고 있다**(빠짐 0).
- 임상시험 등록번호 → ClinicalTrials.gov API v2 로 지금 상태를 다시 읽는다. `status_then` 과 견주면
  "그때는 3상 모집 중이었고 지금은 완료로 바뀌었다"처럼 말할 수 있다.
- 논문 DOI → 인용 수·후속 논문을 찾는다.
- 미국 허가 신청번호 → openFDA 로 허가 여부를 다시 읽는다.

도구: `tools/add_as_of.py`

## 분야를 두 층으로 — 큰 갈래 7개 + 세부 분야 26개 (2026-12-12, 살구쌤 결정)

**왜.** 26개 분야만 두면 학생이 레포트를 뽑을 때 양쪽이 다 불편하다. 구조생물학 3편·동물행동 2편처럼 **혼자서는 묶음이 안 되는 분야가 8개**였고, 반대로 암·종양학 55편은 너무 커서 또 손으로 골라야 했다. 게다가 학생은 "면역학"에서 시작하지 않는다. "의대", "생명공학과"에서 시작한다. 그래서 **고르는 입구는 큰 갈래**로 두고, **좁히기는 세부 분야**가 맡는다.

**어디에 있나.** `curation.py` 의 `FIELD_GROUPS` 표 하나뿐이다. 글 파일(`regenerated/*.json`)에는 큰 갈래를 적지 않는다. 화면에서 `group_of(bio_field)` 로 그때그때 끌어낸다.
- 그래서 갈래를 바꾸거나 묶음을 다시 짜도 **448편을 다시 건드릴 일이 없다.**
- 표에 없는 분야가 와도 터지지 않고 `아직 갈래 없음` 으로 떨어진다.

**지금 모습** (`python tools/field_report.py`, 448편 기준)

| 큰 갈래 | 모두 | 소재 글 | 풀이 글 | 산업 소식 |
|---|---|---|---|---|
| 유전자·세포 기술 | 105 | 50 | 47 | 8 |
| 암과 치료제 | 79 | 29 | 23 | 27 |
| 면역과 감염병 | 78 | 37 | 31 | 10 |
| 진화·생태·환경 | 63 | 27 | 36 | 0 |
| 뇌와 신경 | 56 | 21 | 29 | 6 |
| 몸·대사와 건강 | 51 | 25 | 23 | 3 |
| 생명과학과 사회 | 16 | 5 | 2 | 9 |

**늘릴 때.** 글이 쌓이면 분야도 갈래도 늘어난다. 이렇게 한다.
1. 새 **분야**: `BIO_FIELDS` 에 더하고, `FIELD_GROUPS` 의 갈래 하나에도 같이 적는다. 한쪽만 고치면 `tests/test_curation.py` 의 `FieldGroupTest` 가 막는다.
2. 새 **큰 갈래**: `FIELD_GROUPS` 에 줄을 하나 더한다. 분야가 둘 이상이어야 한다(시험이 막는다). 보기 — '생명과학과 사회'가 16편으로 가장 작으니, 의료정책 글이 쌓이면 거기서 갈라 나오는 것이 자연스럽다.
3. 글 파일은 **고치지 않는다.** 분야 이름만 그대로면 갈래는 저절로 따라온다.
4. 분야 **이름을 바꿀 때만** 글 파일의 `bio_field` 를 함께 고쳐야 한다. 안 고치면 그 글이 `아직 갈래 없음` 으로 떨어지고, `tools/field_report.py` 맨 아래 줄에 드러난다.

**레포트를 뽑을 때.** 분야만 쪼개는 것보다 **큰 갈래 × 글 종류**가 쓸모 있다. 소재 글은 탐구 거리, 풀이 글은 개념, 산업 소식은 진로·산업 쪽이다. 위 표의 세 숫자가 그 칸이다.

## 아카이브 — 448편을 사이트가 읽는 꼴로 (2026-12-12)

새 글의 칸 이름은 원자료 중심으로 새로 지었지만, 사이트(ribosome-paper)는 아직 옛 이름으로
화면을 그린다. 그래서 **새 이름은 그대로 두고, 지금 화면이 찾는 옛 이름을 같은 내용으로 하나 더
넣는다.** 글자는 바꾸지 않고, 없던 것은 만들지 않는다.

```
PYTHONPATH=. python tools/build_archive.py
```

| 만드는 것 | 무엇 |
|---|---|
| `source_first_out/archive/data/<날짜>.json` | 사이트가 날마다 받아 읽는 글 목록 (192개 — 글 없는 날은 빈 목록) |
| `source_first_out/archive/index.json` | 448편 한 줄 목록 (갈래·분야·종류·미리보기) |
| `source_first_out/archive/index.html` | 살구쌤이 훑어볼 한 쪽 (큰 갈래 → 세부 분야 → 날짜) |

날짜별 파일은 19MB라 git에 넣지 않는다(`.gitignore`). 위 한 줄로 언제든 다시 만든다.

### 옮긴 칸

| 새 이름 | 옛 이름 (화면이 찾는 것) |
|---|---|
| `what_happened` | `summary` — 목록 카드 미리보기. 언론 기사 요약이 아니라 원자료에서 쓴 글이다 |
| `science_story` | `historical_story` |
| `fact_check.verified_claims / uncertain_claims` | `fact_check.verified / uncertain` |
| `ethical_issues` | `ethics` |
| `career_exploration.related_jobs / university_departments / teamwork` | `career.jobs / departments / researcher_story` |
| `student_checklist.common_misconceptions` | `checklist.misconceptions` |
| `industry_map.ecosystem / organizations / money_and_scale` | `industry.overview / companies / market_insight` |
| `achievement_standards.primary_subject` | `curriculum_2022[]` (과목·영역. 내용요소는 끼워 맞추지 않고 비워 둠) |
| `achievement_standards.cross_subject` | `cross_courses[]`, `cross_subject[]` |
| `attribution.journal_or_publisher / url` | 맨 위 칸 `source` / `url` |

`tests/test_archive.py` 가 이 표를 지킨다. 한 칸이라도 빠지면 그 꼭지가 화면에서
"자료를 준비 중입니다"로 비어 보이므로, 칸 이름을 바꿀 때는 이 검사를 먼저 고친다.

### 아직 사이트 쪽 일 (여기서 고치지 않음)

`src/lib/source-first.mjs` 의 종류 목록에 **`산업 소식`이 없다.** 63편이 종류 표가 없는
채로 나온다. 내용·링크·교과 연결은 모두 정상이다.
