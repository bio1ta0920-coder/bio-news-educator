"""글마다 붙는 꼬리표 — 학생의 개념 지도에서 글과 글을 잇는 열쇠.

사람이 읽는 말(`key_concepts[].term`)은 글마다 표기가 흔들린다.
'자가면역 질환' / '자가 면역질환' / '자가면역질환(autoimmune disease)' 은
사람에게는 같은 말이지만 컴퓨터에게는 다른 말이라, 학생 지도에서 점이 흩어진다.
그래서 표기를 하나로 맞춘 꼬리표를 따로 붙인다. 화면에는 보이지 않는다.

    data["tags"] = {"concepts": [...], "field": "...", "areas": [...], "jobs": [...]}

`orgs`는 기관·회사 이름이다 — 학생이 여러 글에서 같은 이름을 다시 만나 스며들게 하려고 따로 모은다.
`concepts`는 글을 쓴 쪽이 `concept_tags`로 직접 적어 주면 그것을 쓰고,
없으면 `key_concepts`의 개념어에서 만든다.
"""
from __future__ import annotations

import re
import unicodedata

TAG_MIN, TAG_MAX = 2, 24
CONCEPTS_MAX = 8
_PAREN = re.compile(r"[（(\[][^）)\]]*[）)\]]")
_KEEP = re.compile(r"[^0-9A-Za-z가-힣]")
# 꼬리표에서 떼어 내는 꼬리말 (뜻이 같은데 표기만 늘어나는 것들)
_TAIL = ("에대하여", "에대한", "하는것", "되는것")


def normalize_tag(text: str) -> str:
    """표기를 하나로 맞춘다: 괄호 속 설명·띄어쓰기·기호를 뗀다. 영문 약어는 원래 대소문자 그대로 둔다."""
    if not text:
        return ""
    t = unicodedata.normalize("NFC", str(text))
    t = _PAREN.sub("", t)          # '크리스퍼(CRISPR)' → '크리스퍼'
    t = t.split("—")[0].split(" - ")[0]
    t = _KEEP.sub("", t)           # 띄어쓰기·가운뎃점·쉼표 떼기
    for tail in _TAIL:
        if t.endswith(tail) and len(t) > len(tail) + 1:
            t = t[: -len(tail)]
    return t if TAG_MIN <= len(t) <= TAG_MAX else ""


def _uniq(items) -> list:
    out = []
    for x in items:
        if x and x not in out:
            out.append(x)
    return out


def concept_tags(data: dict) -> list:
    """글을 쓴 쪽이 적어 준 꼬리표를 쓰고, 없으면 개념어에서 만든다."""
    given = data.get("concept_tags")
    source = given if isinstance(given, list) and given else [
        k.get("term", "") for k in data.get("key_concepts", []) if isinstance(k, dict)
    ]
    return _uniq(normalize_tag(x) for x in source)[:CONCEPTS_MAX]


def attach_tags(data: dict) -> dict:
    """글에 `tags`를 붙인다(이미 있으면 다시 만든다). 원래 자료는 건드리지 않는다."""
    ach = data.get("achievement_standards") or {}
    car = data.get("career_exploration") or {}
    areas = [a.strip() for a in str(ach.get("primary_subject", "")).split("/") if a.strip()]
    for cs in ach.get("cross_subject") or []:
        if isinstance(cs, dict) and cs.get("subject"):
            areas.append(str(cs["subject"]).strip())
    jobs = [normalize_tag(j.get("job", "")) for j in car.get("related_jobs") or []
            if isinstance(j, dict)]
    ind = data.get("industry_map") or {}
    orgs = [normalize_tag(o) for o in ind.get("organizations") or [] if isinstance(o, str)]
    data["tags"] = {
        "concepts": concept_tags(data),
        "field": data.get("bio_field", ""),
        "areas": _uniq(areas),
        "jobs": _uniq(jobs),
        "orgs": _uniq(orgs),
    }
    data.pop("concept_tags", None)
    return data
