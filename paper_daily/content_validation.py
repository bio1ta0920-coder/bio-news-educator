"""Reject missing source text and incomplete lessons before publication."""


def has_article_body(text):
    # A headline/RSS teaser is not enough evidence for a full lesson.
    return isinstance(text, str) and len(text.strip()) >= 200


def validate_lesson(data):
    if not isinstance(data, dict) or data.get("parse_error"):
        raise ValueError("교육자료 JSON 파싱 실패")
    for key in ("article_summary", "teacher_note", "concept_map"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"교육자료 필수 항목 누락: {key}")
    for key in ("key_concepts", "inquiry_questions", "inquiry_answers"):
        if not isinstance(data.get(key), list) or not data[key]:
            raise ValueError(f"교육자료 필수 항목 누락: {key}")
    fc = data.get("fact_check")
    if not isinstance(fc, dict) or not fc.get("verified_claims"):
        raise ValueError("팩트체크 근거 누락")
    if len(data["inquiry_questions"]) != len(data["inquiry_answers"]):
        raise ValueError("탐구 질문과 길잡이 개수 불일치")
    for i, answer in enumerate(data["inquiry_answers"]):
        if not isinstance(answer, dict) or answer.get("q_index") != i or not all(
            isinstance(answer.get(k), str) and answer[k].strip()
            for k in ("approach", "needs", "extend")
        ):
            raise ValueError("탐구 길잡이 누락 또는 순서 불일치")


def response_text(response):
    """Thinking may precede text in newer Claude responses; never parse it as JSON."""
    if response.stop_reason == "refusal":
        # 거절은 안전장치가 막은 것이다. 이유의 갈래(bio 등)를 남겨야 무엇에 걸렸는지 안다 (2026-12-17).
        d = getattr(response, "stop_details", None)
        get = d.get if isinstance(d, dict) else lambda k: getattr(d, k, None)
        raise ValueError(f"AI 응답이 정상 완료되지 않았습니다: refusal (갈래: {get('category') or '알려 주지 않음'}, 설명: {get('explanation') or '없음'})")
    if response.stop_reason != "end_turn":
        raise ValueError(f"AI 응답이 정상 완료되지 않았습니다: {response.stop_reason}")
    text = "\n".join(block.text for block in response.content
                     if getattr(block, "type", None) == "text").strip()
    if not text:
        raise ValueError("AI 응답에 텍스트가 없습니다")
    return text


# ── 원자료 중심 양식 (2026-12-10) ─────────────────────────────────────────────
WHAT_HAPPENED_MAX = 220
WHY_IT_MATTERS_MAX = 120
TITLE_MAX = 40
WEAK_QUESTION_MARKERS = ("조사해 보자", "조사해보자", "알아보자", "알아 보자", "정리해 보자", "장단점은")


def _same_title(a, b):
    import re
    norm = lambda t: re.sub(r"[\W_]+", "", (t or "").lower())
    return bool(norm(a)) and norm(a) == norm(b)


def validate_source_lesson(data, press_title="", root_title=""):
    """새 양식 검사: 요약 칸 없음, 새 제목, 사실 두세 문장, 질문마다 '왜 좋은 질문인지'."""
    if not isinstance(data, dict):
        raise ValueError("교육자료 JSON 파싱 실패")
    if "concept_map" in data:
        raise ValueError("개념 지도 칸(concept_map)은 쓰지 않습니다")
    if "article_summary" in data:
        raise ValueError("요약 칸(article_summary)은 쓰지 않습니다")
    for key in ("title", "what_happened", "why_it_matters", "science_story", "teacher_note"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"교육자료 필수 항목 누락: {key}")
    if len(data["title"]) > TITLE_MAX + 10:
        raise ValueError("제목이 너무 깁니다")
    if _same_title(data["title"], press_title) or _same_title(data["title"], root_title):
        raise ValueError("제목을 새로 짓지 않았습니다")
    if len(data["what_happened"]) > WHAT_HAPPENED_MAX + 40:
        raise ValueError("what_happened가 너무 깁니다")
    if len(data["why_it_matters"]) > WHY_IT_MATTERS_MAX + 40:
        raise ValueError("why_it_matters가 너무 깁니다")
    if len(data["science_story"]) < 200:
        raise ValueError("과학 이야기(science_story)가 너무 짧습니다")
    ind = data.get("industry_map")
    if not isinstance(ind, dict) or not str(ind.get("who_made_it", "")).strip() \
            or not str(ind.get("ecosystem", "")).strip():
        raise ValueError("기업 생태계(industry_map) 누락: who_made_it·ecosystem은 채워야 합니다")
    for key in ("key_concepts", "inquiry_questions", "inquiry_answers", "question_design"):
        if not isinstance(data.get(key), list) or not data[key]:
            raise ValueError(f"교육자료 필수 항목 누락: {key}")
    fc = data.get("fact_check")
    if not isinstance(fc, dict) or not fc.get("verified_claims"):
        raise ValueError("팩트체크 근거 누락")
    qs = data["inquiry_questions"]
    if not (len(qs) == len(data["inquiry_answers"]) == len(data["question_design"])):
        raise ValueError("탐구 질문·길잡이·질문 설계 개수 불일치")
    for i, q in enumerate(qs):
        if not isinstance(q, str) or not q.strip().endswith("?"):
            raise ValueError(f"탐구 질문 {i}이 물음표로 끝나지 않습니다")
        if any(m in q for m in WEAK_QUESTION_MARKERS):
            raise ValueError(f"탐구 질문 {i}이 나열형입니다")
    for i, (answer, design) in enumerate(zip(data["inquiry_answers"], data["question_design"])):
        if not isinstance(answer, dict) or answer.get("q_index") != i or not all(
            isinstance(answer.get(k), str) and answer[k].strip() for k in ("approach", "needs", "extend")):
            raise ValueError("탐구 길잡이 누락 또는 순서 불일치")
        if not isinstance(design, dict) or design.get("q_index") != i or not str(design.get("why_good", "")).strip():
            raise ValueError("'왜 좋은 질문인지' 누락 또는 순서 불일치")
