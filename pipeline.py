"""소식 하나를 원자료 중심으로 처리한다 (2026-12-10 결정).

소식(제목·주소) → 뿌리 찾기 → 이용 조건 검사 → 글 종류 → (풀이·소재) 생성 + 겹침 검사 → 실패하면 소식 카드.
매일 실행(main.py)과 기존 글 다시 만들기(rebuild_archive.py)가 같은 함수를 쓴다.
"""
from __future__ import annotations

import source_first as sf


def find_root_pointers(item: dict) -> dict:
    """주소 자체가 논문·'가' 원자료면 그대로, 아니면 '나' 쪽에서 가리킴 정보만 얻는다."""
    url = item.get("url", "")
    doi = sf.doi_from_url(url)
    if doi:
        return {"dois": [doi], "press_urls": [], "how": "주소가 논문 DOI를 가리킴"}
    rule = sf.grade_a_rule(url)
    if rule and rule["kind"] == "gov_press":
        return {"dois": [], "press_urls": [url], "how": "주소가 '가' 등급 원자료"}
    if sf.grade_of(url, item.get("title", "")) == sf.GRADE_C:
        return {"dois": [], "press_urls": [], "how": "'다' 등급 출처라 열지 않음"}
    p = sf.find_pointers(url)
    p["how"] = "언론 쪽에서 가리킴 정보(DOI·보도자료 주소)만 찾음" + (" — " + p["error"] if p.get("error") else "")
    return p


def locate(item: dict, *, fetch_page: bool = True) -> dict:
    """뿌리 자료와 글 종류를 정한다. 인공지능을 쓰지 않는다."""
    pointers = find_root_pointers(item)
    root = sf.resolve_root(pointers, fetch_page=fetch_page) if (pointers["dois"] or pointers["press_urls"]) else None
    kind, why = sf.decide_kind(root)
    return {"pointers": pointers, "root": root, "kind": kind, "kind_reason": why}


def with_open_fulltext(root: dict) -> dict:
    """이용 조건이 확인된 논문에 Europe PMC 공개본이 있으면 본문 글을 붙인다(초록만보다 풍부한 풀이)."""
    if root and root.get("doi") and root.get("rights_status") == "verified" and root.get("pmcid") and not root.get("text"):
        text = sf.europepmc_fulltext(root["pmcid"])
        if text:
            return dict(root, text=text)
    return root


def process_item(item: dict, located: dict | None = None, *, generate=None, card_title=None) -> dict:
    """한 편을 만든다. generate(item, root, kind) / card_title(item)은 바꿔 끼울 수 있다(시험용)."""
    if generate is None:
        from processor import generate_source_first_content as generate
    if card_title is None:
        from processor import make_card_text as card_title
    located = located or locate(item)
    root, kind = located["root"], located["kind"]
    if kind == sf.KIND_EXPLAINED:
        root = with_open_fulltext(root)
    if kind in (sf.KIND_EXPLAINED, sf.KIND_TOPIC):
        content = generate(item, root, kind)
        if content and content.get("title"):
            content["bio_field"] = content.get("bio_field") or item.get("bio_field")
            return content
        reason = "생성 또는 검사 실패: " + (content or {}).get("_error", "응답 없음")
    else:
        reason = located["kind_reason"]
    made = card_title(item)
    title, fact = made if isinstance(made, tuple) else (made, None)
    card = sf.card_record(item, root, reason, new_title=title, fact=fact)
    card["bio_field"] = item.get("bio_field", "")
    return card
